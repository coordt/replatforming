# ZZT database findings

## Scope and provenance

- Scope is the six `apm9999999-zzt-*` application repositories. The infrastructure and isolation-zone repositories don't exist yet.
- Commits read, all on `main`: api `1c5251d`, eureka-server `ebb8c2e`, facade-api `561616c`, restapi-client `b9cd4ef`, ui `4609a90`, zuul-server `e3450c5`.
- Library source was read only to understand dependency behaviour: `acme-db-util`, and a text search of some other `acme-*` libraries.
- Nothing was built or run, and no database was reached. `cgc` was not used: discovery was by file listing, text search and reading.

## apm9999999-zzt-api

### Notable observations

- The database is Oracle in every deployed profile. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-system.yml|ref:28-41|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-uat.yml|ref:28-41|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml|ref:28-41|observed:2027-01-01]
- No Flyway or Liquibase dependency, configuration or changelog was found. Hibernate DDL is off (`ddl-auto: none`), so the production schema is managed outside this repository. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap.yml|ref:13-16|observed:2027-01-01]
- The only SQL DDL is an H2 test script with Oracle types (`VARCHAR2`, `NUMBER`), 20 tables and 20 sequences. It is not a migration artifact. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/database/h2/schema.sql|ref:1-41|observed:2027-01-01]
- The application declares its own `DriverManagerDataSource` bean, which does not pool connections. The `spring.datasource.hikari.*` settings in the profiles (pool sizes 5 to 30) therefore have no effect (inference from how Spring Boot auto-configuration backs off). [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java|ref:26-34|observed:2027-01-01]
- A Kafka Connect JDBC sink definition also writes to `ZZTDBO.ZZT_WIDGET`. Its key field `batchId` is not a column of that table in the entity or the test DDL, and the Avro record's fields (`batchId`, `widgetNames`, `createdAt`) do not match the columns (inference: it would fail against this schema). [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/nform/prod/jdbc-sink.json|ref:4-13|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/avro/WidgetBatch.avdl|ref:3-7|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/entity/WidgetEntity.java|ref:13|observed:2027-01-01]
- No native query is executed by a test. Service tests mock the repositories, and the one context test calls only `save` and `findByStatus` on H2 in Oracle mode. [source:repo-file|path:workspace/apm9999999-zzt-api/src/test/java/com/acme/zzt/ApplicationContextTest.java|ref:25-34|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/application-test.properties|ref:1-5|observed:2027-01-01]
- No progress on converting the database: no non-Oracle production driver, dialect or URL, and no alternative SQL.
- Easier: all 20 entities have the same four columns (`ID`, `NAME`, `STATUS`, `CREATED_ON`) and no associations. Harder: Oracle-specific native SQL, Oracle sequences, and the hard-coded `ZZTDBO` schema in entities and native queries.

Dialect-specific constructs (all Oracle):

| File (under `src/main/java/com/acme/zzt/dao/repository/`) | Constructs |
|---|---|
| `AuditEventRepository.java` | `TO_CHAR` date format |
| `ExportJobRepository.java` | `ADD_MONTHS`, `SYSDATE` |
| `LedgerEntryRepository.java` | `LAST_DAY`, `ADD_MONTHS`, `TRUNC`, `SYSDATE` |
| `NativeQueryOne.java` | `NVL`, `TRUNC`, `SYSDATE`, `ZZT_WIDGET_SEQ.NEXTVAL FROM DUAL` |
| `NotificationRepository.java` | `SYSDATE`, `NVL` |
| `OrderRepository.java` | `MONTHS_BETWEEN`, `SYSDATE`; `FETCH FIRST n ROWS ONLY` (ANSI form, Oracle 12c or later) |
| `ReportRepository.java` | `TO_CHAR`, `NVL`; `WITH` and `FETCH FIRST` (ANSI forms) |
| `WorkflowRunRepository.java` | `TO_DATE`; `WITH` (ANSI) |

A `ROWNUM` query in `NativeQueryOne.java` is commented out and is not live. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/NativeQueryOne.java|ref:21-23|observed:2027-01-01]

### Summary table

Consumers are production classes that inject the repository. "Routed" means a controller reaches that service.

| Entity / table (`ZZTDBO.`) | Repository | Custom queries (besides `findByStatus`) | Consumers | Routed |
|---|---|---|---|---|
| AccessRole / ZZT_ACCESS_ROLE | AccessRoleRepository | none | 1 | yes |
| AuditEvent / ZZT_AUDIT_EVENT | AuditEventRepository | findForDay (native) | 1 | yes |
| Department / ZZT_DEPARTMENT | DepartmentRepository | none | 1 | yes |
| ExportJob / ZZT_EXPORT_JOB | ExportJobRepository | findExpired (native) | 1 | yes |
| LedgerEntry / ZZT_LEDGER_ENTRY | LedgerEntryRepository | findMonthEnd, findRecentQuarter (native) | 1 | yes (the two native queries only) |
| Ledger / ZZT_LEDGER | LedgerRepository | none | 1 | yes |
| Widget / ZZT_WIDGET | NativeQueryOne | findActive, findCreatedToday, nextBatchId (native) | 1 | yes (no route for create) |
| Notification / ZZT_NOTIFICATION | NotificationRepository | findDue (native) | 1 | yes |
| NotificationTemplate / ZZT_NOTIFICATION_TEMPLATE | NotificationTemplateRepository | none | 1 | no |
| Order / ZZT_ORDER | OrderRepository | findOlderThanMonths, findLatest (native) | 1 | yes |
| ReferenceCategory / ZZT_REFERENCE_CATEGORY | ReferenceCategoryRepository | none | 1 | no |
| ReferenceCode / ZZT_REFERENCE_CODE | ReferenceCodeRepository | none | 1 | yes |
| Report / ZZT_REPORT | ReportRepository | findReportMonths, findTopPending (native); Specification executor | 1 | yes |
| ReportRequest / ZZT_REPORT_REQUEST | ReportRequestRepository | none | 1 | no |
| ScheduledTask / ZZT_SCHEDULED_TASK | ScheduledTaskRepository | none | 1 | yes |
| UserProfile / ZZT_USER_PROFILE | UserProfileRepository | none | 1 | yes |
| Workflow / ZZT_WORKFLOW | WorkflowRepository | Specification executor | 1 | yes |
| WorkflowRun / ZZT_WORKFLOW_RUN | WorkflowRunRepository | findSince, findStalled (native) | 1 | yes |
| WorkflowStep / ZZT_WORKFLOW_STEP | WorkflowStepRepository | none | 1 | no |
| OrderLine / ZZT_ORDER_LINE | (no repository) | none | 0 | no |

### Configuration

- Dependencies: `spring-boot-starter-data-jpa`, Oracle `ojdbc8:19.3.0.0`, `acme-db-util:1.0.6`, and H2 for tests. [source:repo-file|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:32-56|observed:2027-01-01]

| Profile | Driver and URL | Credentials | Dialect, schema | Pool size (ineffective) |
|---|---|---|---|---|
| local | Oracle, `oracle.local.acme.example:1521/ZZTSVC` | literal user, placeholder password | Oracle12c, ZZTDBO | 5 |
| system | Oracle, `oracle.system.acme.example:1521/ZZTSVC` | `vcap.services.zzt-credential-service` `dbUser`, `dbPassword` | Oracle12c, ZZTDBO | 10 |
| uat | Oracle, `oracle.uat.acme.example:1521/ZZTSVC` | same | Oracle12c, ZZTDBO | 15 |
| prod | Oracle, `oracle.prod.acme.example:1521/ZZTSVC` | same | Oracle12c, ZZTDBO | 30 |
| test | H2 in memory, `MODE=Oracle` | `sa`, empty | H2 | none |

- Sources: [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-local.yml|ref:6-19|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-system.yml|ref:28-41|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-uat.yml|ref:28-41|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml|ref:28-41|observed:2027-01-01]
- `enable_lazy_load_no_trans=true` is set; no entity has an association. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/application.properties|ref:2|observed:2027-01-01]
- `bootstrap.yml` defines no datasource and `manifest.yml` sets no profile, so that manifest alone would not start the application unless configuration comes from elsewhere (inference). [source:repo-file|path:workspace/apm9999999-zzt-api/manifest.yml|ref:1-12|observed:2027-01-01]
- `conjur/*/secrets.yml` names `AcmeZztDatabaseSecret` and `AcmeZztDevDatabaseSecret`. No configuration or code here references either name; the datasource reads `vcap` values. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/conjur/prod/secrets.yml|ref:1-3|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/conjur/uat/secrets.yml|ref:1-3|observed:2027-01-01]

### Repository interfaces (DB entry points)

19 interfaces extending `JpaRepository`:

- `src/main/java/com/acme/zzt/dao/repository/AccessRoleRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/AuditEventRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/DepartmentRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/ExportJobRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/LedgerEntryRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/LedgerRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/NativeQueryOne.java`
- `src/main/java/com/acme/zzt/dao/repository/NotificationRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/NotificationTemplateRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/OrderRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/ReferenceCategoryRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/ReferenceCodeRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/ReportRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/ReportRequestRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/ScheduledTaskRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/UserProfileRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/WorkflowRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/WorkflowRunRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/WorkflowStepRepository.java`

Two helpers, `ReportSpecifications.java` and `WorkflowSpecifications.java`, are never called. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/ReportSpecifications.java|ref:11-13|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/WorkflowSpecifications.java|ref:11-13|observed:2027-01-01]

### Non-repository DB wiring/use

- `DataSourceConfig` builds the datasource and passes the password through `TripleKeyDecoder.decrypt`. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java|ref:26-34|observed:2027-01-01] In the available `acme-db-util` source that class is a stand-in that returns its input unchanged, so the real decryption behaviour is unknown.
- Kafka Connect JDBC sink definitions for dev, uat and prod, each upserting into `ZZTDBO.ZZT_WIDGET` with placeholder credentials. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/nform/dev/jdbc-sink.json|ref:4-13|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/nform/uat/jdbc-sink.json|ref:4-13|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/nform/prod/jdbc-sink.json|ref:4-13|observed:2027-01-01] No build or workflow file here was found to deploy them, and no production code here publishes to the topic. The application has no `dev` profile to match the dev sink.
- No `JdbcTemplate` or `EntityManager` use was found.

### Representative production classes importing repositories

One per repository:

- `src/main/java/com/acme/zzt/service/AccessRoleService.java`
- `src/main/java/com/acme/zzt/service/AuditEventService.java`
- `src/main/java/com/acme/zzt/service/DepartmentService.java`
- `src/main/java/com/acme/zzt/service/ExportJobService.java`
- `src/main/java/com/acme/zzt/service/LedgerEntryService.java`
- `src/main/java/com/acme/zzt/service/LedgerService.java`
- `src/main/java/com/acme/zzt/service/NotificationService.java`
- `src/main/java/com/acme/zzt/service/NotificationTemplateService.java`
- `src/main/java/com/acme/zzt/service/OrderService.java`
- `src/main/java/com/acme/zzt/service/ReferenceCategoryService.java`
- `src/main/java/com/acme/zzt/service/ReferenceCodeService.java`
- `src/main/java/com/acme/zzt/service/ReportRequestService.java`
- `src/main/java/com/acme/zzt/service/ReportService.java`
- `src/main/java/com/acme/zzt/service/ScheduledTaskService.java`
- `src/main/java/com/acme/zzt/service/UserProfileService.java`
- `src/main/java/com/acme/zzt/service/WidgetService.java`
- `src/main/java/com/acme/zzt/service/WorkflowRunService.java`
- `src/main/java/com/acme/zzt/service/WorkflowService.java`
- `src/main/java/com/acme/zzt/service/WorkflowStepService.java`

### Detailed repository analysis

- Every repository declares the derived query `findByStatus`. Every entity maps to `ZZTDBO` with an Oracle sequence (`allocationSize = 1`). [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/entity/WidgetEntity.java|ref:12-20|observed:2027-01-01]
- Writes are `save` calls from service `create` methods; no `@Transactional` or `@Modifying` was found. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/AccessRoleService.java|ref:27-32|observed:2027-01-01]
- Native queries, by consumer:
  - `findForDay`: AuditEventService. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/AuditEventRepository.java|ref:15-16|observed:2027-01-01]
  - `findExpired`: ExportJobService. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/ExportJobRepository.java|ref:12-13|observed:2027-01-01]
  - `findMonthEnd`, `findRecentQuarter`: LedgerEntryService. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/LedgerEntryRepository.java|ref:12-16|observed:2027-01-01]
  - `findActive`, `findCreatedToday`, `nextBatchId`: WidgetService. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/NativeQueryOne.java|ref:12-19|observed:2027-01-01]
  - `findDue`: NotificationService. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/NotificationRepository.java|ref:12-13|observed:2027-01-01]
  - `findOlderThanMonths`, `findLatest`: OrderService. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/OrderRepository.java|ref:13-17|observed:2027-01-01]
  - `findReportMonths`, `findTopPending`: ReportService. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/ReportRepository.java|ref:13-17|observed:2027-01-01]
  - `findSince`, `findStalled`: WorkflowRunService. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/WorkflowRunRepository.java|ref:13-17|observed:2027-01-01]
- Wired but never called: no class injects NotificationTemplateService, ReferenceCategoryService, ReportRequestService or WorkflowStepService. `OrderLineEntity` has no repository and no reference. [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/NotificationTemplateService.java|ref:13|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/ReferenceCategoryService.java|ref:13|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/ReportRequestService.java|ref:13|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/WorkflowStepService.java|ref:13|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/entity/OrderLineEntity.java|ref:13|observed:2027-01-01]

### Method and evidence notes

Listed tracked files; searched for JDBC, JPA, Hibernate, Flyway, Liquibase, database product names, SQL and datasource keys; read the profile files, manifests, `DataSourceConfig`, every repository, the services' members, the test DDL and the sink definitions; compared entity mappings by extracting their annotations and fields; searched for callers of the custom queries and unrouted services.

## apm9999999-zzt-eureka-server

### Finding

No database access found. Tracked files were searched for JDBC, JPA, datasource, SQL, migration tools and database product names, and the dependencies were reviewed. The only matches are `vcap` keys unrelated to a database. A search of the `acme-registry-bootstrap` library source found no database use.

### Checked files

- `build.gradle`, `gradlebuild/dependencies.gradle`, `manifest.yml` [source:repo-file|path:workspace/apm9999999-zzt-eureka-server/gradlebuild/dependencies.gradle|ref:1-7|observed:2027-01-01]
- `src/main/resources/application*.yml`, `bootstrap*.yml`, `*.properties`, `appsec/*.properties` (text search)
- `src/main/java/com/acme/zzt/*.java` (text search)
- `.github/workflows/*` (text search)

## apm9999999-zzt-facade-api

### Notable observations

- Oracle in the local, system, uat and prod profiles. [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml|ref:6-19|observed:2027-01-01]
- The facade only reads: no production call to `save`, `delete` or a modifying query was found, and entity IDs have no generator. [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/dao/entity/Widget.java|ref:17-18|observed:2027-01-01]
- No Flyway or Liquibase was found. `ddl-auto: none`. [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml|ref:13-17|observed:2027-01-01] The only DDL is an H2 test fixture with 13 tables and generic types. [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/database/h2/test-schema.sql|ref:1-93|observed:2027-01-01]
- The datasource is a non-pooled `DriverManagerDataSource` although the profiles declare Hikari (pool size and a `SELECT 1 FROM DUAL` test query); the class comment says so. Those settings have no effect (inference). [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java|ref:11-13|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml|ref:12-14|observed:2027-01-01]
- A base64 literal is committed as the local database password. [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap-local.yml|ref:11|observed:2027-01-01]
- Repository tests run on H2 for `Ledger` and `Widget` only; no native query is executed by a test. [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/test/java/com/acme/zzt/dao/repository/LedgerRepositoryTest.java|ref:16-33|observed:2027-01-01]
- No progress on converting the database: no non-Oracle production driver, dialect or URL, and no alternative SQL.
- Easier: 13 uniform four-column entities with no associations, read-only use, and only four native queries.

Dialect-specific constructs (all in `src/main/java/com/acme/zzt/dao/repository/NativeQueryRepository.java`):

| Query | Constructs |
|---|---|
| findWidgetCreatedDate | `TO_CHAR` |
| findOrderStatusLabel | `DECODE` |
| findRecentEvents | `FETCH FIRST n ROWS ONLY` (ANSI form, Oracle 12c or later) |
| findDatabaseTime | `SYSDATE`, `TO_CHAR` with `HH24:MI:SS`, `FROM DUAL` |

The profiles' connection test query `SELECT 1 FROM DUAL` is also Oracle.

### Summary table

| Entity / table (`ZZTDBO.`) | Repository | Custom queries | Consumers | Methods used |
|---|---|---|---|---|
| AuditEvent / AUDIT_EVENT | NativeQueryRepository | 4 native | 3 (AuditService, OrderService, WidgetService) | the 4 native queries |
| Ledger / LEDGER | LedgerRepository | findByStatus | 1 | findAll |
| Widget / WIDGET | WidgetRepository | findByStatus | 1 | findById |
| WidgetOrder / WIDGET_ORDER | WidgetOrderRepository | findByStatus | 1 | findByStatus |
| Customer / CUSTOMER | CustomerRepository | findByStatus | 0 | none |
| JobRun / JOB_RUN | JobRunRepository | findByStatus | 0 | none |
| JobSchedule / JOB_SCHEDULE | JobScheduleRepository | findByStatus | 0 | none |
| LedgerEntry / LEDGER_ENTRY | LedgerEntryRepository | findByStatus | 0 | none |
| OrderLine / ORDER_LINE | OrderLineRepository | findByStatus | 0 | none |
| Warehouse / WAREHOUSE | WarehouseRepository | findByStatus | 0 | none |
| StockLevel / STOCK_LEVEL | (no repository) | none | 0 | none |
| Supplier / SUPPLIER | (no repository) | none | 0 | none |
| WidgetType / WIDGET_TYPE | (no repository) | none | 0 | none |

### Configuration

- Dependencies: `spring-boot-starter-data-jpa`, Oracle `ojdbc8:19.3.0.0`, `acme-db-util:1.0.6`, and H2 for tests. [source:repo-file|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:24-49|observed:2027-01-01]

| Profile | URL | User | Password |
|---|---|---|---|
| local | `oracle-local.acme.example:1521/ZZTLOCAL` | literal | committed base64 literal |
| system | `oracle-system.acme.example:1521/ZZTSYSTEM` | `vcap.services.zzt-credentials` `db-username` | `${ConjurSystemZztDbPassword}` |
| uat | `oracle-uat.acme.example:1521/ZZTUAT` | same | `${ConjurZztDbPassword}` |
| prod | `oracle-prod.acme.example:1521/ZZTPROD` | same | `${ConjurZztDbPassword}` |

- All four use `Oracle12cDialect` and default schema `ZZTDBO`. [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap-local.yml|ref:6-22|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap-system.yml|ref:6-19|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap-uat.yml|ref:6-19|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml|ref:6-19|observed:2027-01-01]
- The Conjur names come from the file named by `SECRETS_FILE` in the manifests (system uses the uat file, which holds the system secret). [source:repo-file|path:workspace/apm9999999-zzt-facade-api/manifest-system.yml|ref:13|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/conjur/uat/secrets.yml|ref:1-2|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/conjur/prod/secrets.yml|ref:1|observed:2027-01-01]
- The base `manifest.yml` sets profile `default`, which defines no datasource (inference: it would not start from this manifest alone). [source:repo-file|path:workspace/apm9999999-zzt-facade-api/manifest.yml|ref:1-14|observed:2027-01-01]

### Repository interfaces (DB entry points)

- `src/main/java/com/acme/zzt/dao/repository/CustomerRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/JobRunRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/JobScheduleRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/LedgerEntryRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/LedgerRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/NativeQueryRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/OrderLineRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/WarehouseRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/WidgetOrderRepository.java`
- `src/main/java/com/acme/zzt/dao/repository/WidgetRepository.java`

### Non-repository DB wiring/use

- `DataSourceConfig` builds the datasource and a `TripleKeyDecoder` bean that decrypts the password, including the Conjur-supplied one. The available stand-in library returns the input unchanged. [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java|ref:29-42|observed:2027-01-01]
- No `JdbcTemplate` or `EntityManager` use was found.

### Representative production classes importing repositories

- `src/main/java/com/acme/zzt/service/AuditService.java`
- `src/main/java/com/acme/zzt/service/LedgerService.java`
- `src/main/java/com/acme/zzt/service/OrderService.java`
- `src/main/java/com/acme/zzt/service/WidgetService.java`

### Detailed repository analysis

- `NativeQueryRepository` extends `JpaRepository<AuditEvent, Long>` but also queries `WIDGET` and `WIDGET_ORDER`. [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/dao/repository/NativeQueryRepository.java|ref:9-25|observed:2027-01-01]
  - findWidgetCreatedDate: WidgetService, `GET /widgets/{id}/created-date`. [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/service/WidgetService.java|ref:28|observed:2027-01-01]
  - findOrderStatusLabel: OrderService, `GET /orders/{id}/status-label`. [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/service/OrderService.java|ref:36|observed:2027-01-01]
  - findRecentEvents and findDatabaseTime: AuditService, `GET /audit/events` and `/audit/database-time`. [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/service/AuditService.java|ref:23-29|observed:2027-01-01]
- LedgerService reads `findAll` for `GET /ledgers` and `/ledgers/export`. [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/service/LedgerService.java|ref:26|observed:2027-01-01]
- OrderService reads `WidgetOrderRepository.findByStatus`; WidgetService reads `WidgetRepository.findById`. [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/service/OrderService.java|ref:30|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/service/WidgetService.java|ref:22|observed:2027-01-01]
- Six repositories are never injected and three entities have no repository (see the summary table). [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/dao/repository/CustomerRepository.java|ref:7|observed:2027-01-01]

### Method and evidence notes

Listed tracked files; searched for the same database terms as for the API; read the profile files, manifests, `DataSourceConfig`, every repository, entity (annotations and fields), service and controller, the test DDL and test datasource properties; searched for each repository's importers.

## apm9999999-zzt-restapi-client

### Finding

No database access found. The repository has no source code; it only deploys the external `com.acme.security:acme-restapi-client:3.0.5`, and its own files configure no database. The external artifact was not inspected.

### Checked files

- `gradlebuild/dependencies.gradle`, `manifest.yml` [source:repo-file|path:workspace/apm9999999-zzt-restapi-client/gradlebuild/dependencies.gradle|ref:1-4|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-restapi-client/manifest.yml|ref:1-12|observed:2027-01-01]
- `README.md`, `build.gradle`, `gradlebuild/*`, `.github/workflows/*` (text search)

## apm9999999-zzt-ui

### Finding

No database access found. It is a browser client; `package.json` has no database library, and a text search found no database use. `localStorage` is browser storage, not a database, and `__test__/fixtures/db.json` is test data.

### Checked files

- `package.json` [source:repo-file|path:workspace/apm9999999-zzt-ui/package.json|ref:1-43|observed:2027-01-01]
- `src/utils/storage.js` [source:repo-file|path:workspace/apm9999999-zzt-ui/src/utils/storage.js|ref:4-8|observed:2027-01-01]
- `src/**`, `.env.*`, `manifest.yml`, `build.gradle`, `gradle/*` (text search)
- `__test__/fixtures/db.json`

## apm9999999-zzt-zuul-server

### Finding

No database access found. Dependencies were reviewed and tracked files searched for database terms; the only matches are `vcap` credential keys for keystores, OAuth and Eureka. A search of the `acme-management-guard` library source found no database use, and of `acme-edge-starter` likewise.

### Checked files

- `gradlebuild/dependencies.gradle`, `manifest.yml` [source:repo-file|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle|ref:1-9|observed:2027-01-01]
- `src/main/resources/*.properties`, `bootstrap*.yml`, `security/*.properties` (text search)
- `src/main/java/com/acme/zzt/**/*.java` (text search)
- `.github/workflows/*` (text search)

## Unknowns and conflicts

No evidence-block entry is `unknown`. Questions for the application team:

1. Who owns the `ZZTDBO` schema's DDL, and where are the table and sequence definitions? The API uses `ZZT_*` tables on `ZZTSVC` URLs; the facade uses unprefixed tables on other host names. Whether these are one physical database is unknown.
2. API: does anything else use the four unrouted repositories (NotificationTemplate, ReferenceCategory, ReportRequest, WorkflowStep), `ZZT_ORDER_LINE` or the two Specification helpers?
3. Facade: are the six uninjected repositories and three repository-less entities used?
4. API: are the JDBC sink connectors deployed, by what, and does `batchId` or the Avro shape match the real `ZZT_WIDGET`?
5. What does the real `acme-db-util` `TripleKeyDecoder` do? The source available is a stand-in.
6. Are the declared Hikari settings meant to apply? Both services bypass pooling.
7. API: is Conjur's `AcmeZztDatabaseSecret` or the `vcap` `dbPassword` the real credential source? The configuration uses only the latter.

## Evidence block

```yaml
capability: data_access
repositories:
  apm9999999-zzt-api:
    applicability: present
    activation: active
    mechanisms: [jpa, jdbc]
    consumers:
      - {file: src/main/java/com/acme/zzt/dao/DataSourceConfig.java}
      - {file: src/main/java/com/acme/zzt/service/AccessRoleService.java}
      - {file: src/main/java/com/acme/zzt/service/AuditEventService.java}
      - {file: src/main/java/com/acme/zzt/service/DepartmentService.java}
      - {file: src/main/java/com/acme/zzt/service/ExportJobService.java}
      - {file: src/main/java/com/acme/zzt/service/LedgerEntryService.java}
      - {file: src/main/java/com/acme/zzt/service/LedgerService.java}
      - {file: src/main/java/com/acme/zzt/service/NotificationService.java}
      - {file: src/main/java/com/acme/zzt/service/NotificationTemplateService.java}
      - {file: src/main/java/com/acme/zzt/service/OrderService.java}
      - {file: src/main/java/com/acme/zzt/service/ReferenceCategoryService.java}
      - {file: src/main/java/com/acme/zzt/service/ReferenceCodeService.java}
      - {file: src/main/java/com/acme/zzt/service/ReportRequestService.java}
      - {file: src/main/java/com/acme/zzt/service/ReportService.java}
      - {file: src/main/java/com/acme/zzt/service/ScheduledTaskService.java}
      - {file: src/main/java/com/acme/zzt/service/UserProfileService.java}
      - {file: src/main/java/com/acme/zzt/service/WidgetService.java}
      - {file: src/main/java/com/acme/zzt/service/WorkflowRunService.java}
      - {file: src/main/java/com/acme/zzt/service/WorkflowService.java}
      - {file: src/main/java/com/acme/zzt/service/WorkflowStepService.java}
  apm9999999-zzt-eureka-server: {applicability: absent}
  apm9999999-zzt-facade-api:
    applicability: present
    activation: active
    mechanisms: [jpa, jdbc]
    consumers:
      - {file: src/main/java/com/acme/zzt/dao/DataSourceConfig.java}
      - {file: src/main/java/com/acme/zzt/service/AuditService.java}
      - {file: src/main/java/com/acme/zzt/service/LedgerService.java}
      - {file: src/main/java/com/acme/zzt/service/OrderService.java}
      - {file: src/main/java/com/acme/zzt/service/WidgetService.java}
  apm9999999-zzt-restapi-client: {applicability: absent}
  apm9999999-zzt-ui: {applicability: absent}
  apm9999999-zzt-zuul-server: {applicability: absent}
```
