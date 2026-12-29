# ZZT database findings

## Scope and provenance

First run, observed 2026-12-28.
Repository scope comes from `tla_info.yaml` [source:tla-artifact|path:data/zzt/tla_info.yaml|ref:18-27|observed:2026-12-28].
Citation paths are relative to `workspace/`.

| Repository | Checkout | Database access |
| --- | --- | --- |
| `apm9999999-zzt-api` | present | yes, JPA on Oracle |
| `apm9999999-zzt-eureka-server` | present | none found in source |
| `apm9999999-zzt-facade-api` | present | yes, JPA on Oracle |
| `apm9999999-zzt-restapi-client` | present, wrapper only | none found in source |
| `apm9999999-zzt-ui` | present | none found in source |
| `apm9999999-zzt-zuul-server` | present | none found in source |
| `apm9999999-zzt-infrastructure` | doesn't exist yet, skipped | not assessed |
| `apm9999999-zzt-isolation-zone` | doesn't exist yet, skipped | not assessed |

The last two are not in the organization's repository listing [source:tla-artifact|path:data/zzt/evidence/inventory-repositories.md|ref:21|observed:2026-12-28].

Existing evidence used: the solution design (SDD), the CMDB extract and the repository inventory.
The SDD names Azure Database for PostgreSQL Flexible Server for application data [source:sdd|path:data/zzt/evidence/zzt-sdd.md|ref:112|observed:2026-12-28]
and lists the ZZT Oracle database as decommissioned [source:sdd|path:data/zzt/evidence/zzt-sdd.md|ref:132|observed:2026-12-28].
Observations about PostgreSQL below refer to that document; they are not a design choice.
The `data_storage` decision has no answer yet [source:tla-artifact|path:data/zzt/decisions/data_storage.json|ref:answers|observed:2026-12-28].

Everything here is source evidence. No database, bound service or running application was inspected.
"Consumers" counts production classes that import the repository, not tests.

## apm9999999-zzt-api

### Notable observations

Harder to migrate:

- 14 native queries in 8 repositories hardcode the `ZZTDBO` schema.
  12 of them use Oracle functions or syntax; 3 of those 12 use only functions that PostgreSQL also has.
  See [Dialect-specific constructs](#dialect-specific-constructs-in-the-api).
- The connection pool is configured but not used. The profiles set `spring.datasource.hikari.*`
  [source:repo-file|path:apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml|ref:33-36|observed:2026-12-28], but the application's own `DataSource` bean is a
  `DriverManagerDataSource`, which opens a new connection each time one is requested
  [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java|ref:26-35|observed:2026-12-28].
  The declared pool sizes are therefore not evidence of current connection counts.
- The database password is decrypted in code by `TripleKeyDecoder` from the internal library `acme-db-util`
  [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java|ref:28-33|observed:2026-12-28] [source:repo-file|path:apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:39|observed:2026-12-28].
  An unencrypted password from another secret source may not pass through it.
  The library source isn't in scope, so its behavior is unverified.
- Kafka Connect JDBC sink definitions also write to `ZZTDBO.ZZT_WIDGET` from outside the application.
  See "Non-repository DB wiring/use" below.
- The tests exercise no native query. The H2 test covers only `save` and `findByStatus` on widgets
  [source:repo-file|path:apm9999999-zzt-api/src/test/java/com/acme/zzt/ApplicationContextTest.java|ref:28-35|observed:2026-12-28], and the service tests mock the repository
  (for example [source:repo-file|path:apm9999999-zzt-api/src/test/java/com/acme/zzt/service/WidgetServiceTest.java|ref:13-21|observed:2026-12-28]).

Easier to migrate:

- No production or test code calls any of the 14 native queries.
  The services call only `findByStatus` and `save`
  (for example [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/service/OrderService.java|ref:19-28|observed:2026-12-28]).
  The Oracle SQL is declared but has no caller in source.
- No `JdbcTemplate`, `EntityManager`, `java.sql` or stored procedure use was found, and no explicit `@Transactional`.
- The 20 entities have the same simple shape: `ID`, `NAME`, `STATUS`, `CREATED_ON`, with no associations or large objects
  (for example [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/entity/WidgetEntity.java|ref:13-29|observed:2026-12-28]).
- Hibernate doesn't manage the schema: `ddl-auto` is `none` [source:repo-file|path:apm9999999-zzt-api/src/main/resources/bootstrap.yml|ref:13-16|observed:2026-12-28].

Migration artifacts and conversion progress:

- No Flyway or Liquibase dependency, configuration or migration file was found.
  The only DDL is an H2 test fixture packaged in main resources [source:repo-file|path:apm9999999-zzt-api/src/main/resources/database/h2/schema.sql|ref:1-41|observed:2026-12-28].
  It uses Oracle types (`NUMBER`, `VARCHAR2`) and only the context test loads it
  [source:repo-file|path:apm9999999-zzt-api/src/test/java/com/acme/zzt/ApplicationContextTest.java|ref:19-20|observed:2026-12-28]. It is not proof of the production schema.
- No conversion has started. The driver is `ojdbc8` [source:repo-file|path:apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:34|observed:2026-12-28], every Oracle profile sets
  `Oracle12cDialect`, and there is no PostgreSQL driver, dialect or URL.

#### Dialect-specific constructs in the API

All queries are `nativeQuery = true`. File names are under `src/main/java/com/acme/zzt/dao/repository/`.

| File | Method | Construct | Dialect | Evidence |
| --- | --- | --- | --- | --- |
| `AuditEventRepository.java` | `findForDay` | `TO_CHAR` on a date | Oracle; also exists in PostgreSQL | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/AuditEventRepository.java\|ref:15\|observed:2026-12-28] |
| `ExportJobRepository.java` | `findExpired` | `ADD_MONTHS`, `SYSDATE` | Oracle | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/ExportJobRepository.java\|ref:12\|observed:2026-12-28] |
| `LedgerEntryRepository.java` | `findMonthEnd` | `LAST_DAY` | Oracle | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/LedgerEntryRepository.java\|ref:12\|observed:2026-12-28] |
| `LedgerEntryRepository.java` | `findRecentQuarter` | `ADD_MONTHS`, `TRUNC(SYSDATE)` | Oracle | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/LedgerEntryRepository.java\|ref:15\|observed:2026-12-28] |
| `NativeQueryOne.java` | `findActive` | `NVL` | Oracle | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/NativeQueryOne.java\|ref:12\|observed:2026-12-28] |
| `NativeQueryOne.java` | `findCreatedToday` | `TRUNC` on dates, `SYSDATE` | Oracle | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/NativeQueryOne.java\|ref:15\|observed:2026-12-28] |
| `NativeQueryOne.java` | `nextBatchId` | `SEQ.NEXTVAL`, `FROM DUAL` | Oracle | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/NativeQueryOne.java\|ref:18\|observed:2026-12-28] |
| `NotificationRepository.java` | `findDue` | `SYSDATE`, `NVL` | Oracle | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/NotificationRepository.java\|ref:12\|observed:2026-12-28] |
| `OrderRepository.java` | `findOlderThanMonths` | `MONTHS_BETWEEN`, `SYSDATE` | Oracle | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/OrderRepository.java\|ref:13\|observed:2026-12-28] |
| `OrderRepository.java` | `findLatest` | `FETCH FIRST n ROWS ONLY` | standard SQL | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/OrderRepository.java\|ref:16\|observed:2026-12-28] |
| `ReportRepository.java` | `findReportMonths` | `TO_CHAR` on a date | Oracle; also exists in PostgreSQL | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/ReportRepository.java\|ref:13\|observed:2026-12-28] |
| `ReportRepository.java` | `findTopPending` | `NVL`; its CTE and `FETCH FIRST` are standard | Oracle | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/ReportRepository.java\|ref:16\|observed:2026-12-28] |
| `WorkflowRunRepository.java` | `findSince` | `TO_DATE` with a format | Oracle; also exists in PostgreSQL | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/WorkflowRunRepository.java\|ref:13\|observed:2026-12-28] |
| `WorkflowRunRepository.java` | `findStalled` | CTE | standard SQL | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/WorkflowRunRepository.java\|ref:16\|observed:2026-12-28] |

A `ROWNUM` query in `NativeQueryOne.java` is commented out [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/NativeQueryOne.java|ref:21-23|observed:2026-12-28].
Outside the queries, every entity names the `ZZTDBO` schema and takes its key from its own sequence in that schema,
with `allocationSize = 1` (for example [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/entity/OrderEntity.java|ref:13-20|observed:2026-12-28]).

### Summary table

Every table is in schema `ZZTDBO`. Every repository also has the derived query `findByStatus`.
"Reached by a controller" means a controller uses the consuming service.

| Entity | Table | Repository | Custom native queries | Consumers | Reached by a controller |
| --- | --- | --- | --- | --- | --- |
| `AccessRoleEntity` | `ZZT_ACCESS_ROLE` | `AccessRoleRepository` | 0 | 1 | yes |
| `AuditEventEntity` | `ZZT_AUDIT_EVENT` | `AuditEventRepository` | 1 | 1 | yes |
| `DepartmentEntity` | `ZZT_DEPARTMENT` | `DepartmentRepository` | 0 | 1 | yes |
| `ExportJobEntity` | `ZZT_EXPORT_JOB` | `ExportJobRepository` | 1 | 1 | yes |
| `LedgerEntity` | `ZZT_LEDGER` | `LedgerRepository` | 0 | 1 | yes |
| `LedgerEntryEntity` | `ZZT_LEDGER_ENTRY` | `LedgerEntryRepository` | 2 | 1 | no |
| `NotificationEntity` | `ZZT_NOTIFICATION` | `NotificationRepository` | 1 | 1 | yes |
| `NotificationTemplateEntity` | `ZZT_NOTIFICATION_TEMPLATE` | `NotificationTemplateRepository` | 0 | 1 | no |
| `OrderEntity` | `ZZT_ORDER` | `OrderRepository` | 2 | 1 | yes |
| `OrderLineEntity` | `ZZT_ORDER_LINE` | none | 0 | 0 | no |
| `ReferenceCategoryEntity` | `ZZT_REFERENCE_CATEGORY` | `ReferenceCategoryRepository` | 0 | 1 | no |
| `ReferenceCodeEntity` | `ZZT_REFERENCE_CODE` | `ReferenceCodeRepository` | 0 | 1 | yes |
| `ReportEntity` | `ZZT_REPORT` | `ReportRepository` | 2 | 1 | yes |
| `ReportRequestEntity` | `ZZT_REPORT_REQUEST` | `ReportRequestRepository` | 0 | 1 | no |
| `ScheduledTaskEntity` | `ZZT_SCHEDULED_TASK` | `ScheduledTaskRepository` | 0 | 1 | yes |
| `UserProfileEntity` | `ZZT_USER_PROFILE` | `UserProfileRepository` | 0 | 1 | yes |
| `WidgetEntity` | `ZZT_WIDGET` | `NativeQueryOne` | 3 | 1 | yes |
| `WorkflowEntity` | `ZZT_WORKFLOW` | `WorkflowRepository` | 0 | 1 | yes |
| `WorkflowRunEntity` | `ZZT_WORKFLOW_RUN` | `WorkflowRunRepository` | 2 | 1 | yes |
| `WorkflowStepEntity` | `ZZT_WORKFLOW_STEP` | `WorkflowStepRepository` | 0 | 1 | no |

### Configuration

| Profile | URL host and service | Credentials | Unused Hikari maximum | Evidence |
| --- | --- | --- | --- | --- |
| `local` | `oracle.local.acme.example`, `ZZTSVC` | user in the file, password placeholder | 5 | [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap-local.yml\|ref:6-19\|observed:2026-12-28] |
| `system` | `oracle.system.acme.example`, `ZZTSVC` | `dbUser` and `dbPassword` from the `zzt-credential-service` binding | 10 | [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap-system.yml\|ref:28-41\|observed:2026-12-28] |
| `uat` | `oracle.uat.acme.example`, `ZZTSVC` | same binding | 15 | [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap-uat.yml\|ref:28-41\|observed:2026-12-28] |
| `prod` | `oracle.prod.acme.example`, `ZZTSVC` | same binding | 30 | [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml\|ref:28-41\|observed:2026-12-28] |
| `test` | in-memory H2, `MODE=Oracle` | H2 default user | none | [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/application-test.properties\|ref:1-5\|observed:2026-12-28] |

- All Oracle profiles use port 1521, `Oracle12cDialect` and default schema `ZZTDBO`.
- `bootstrap.yml` has no `spring.datasource` values, so without a profile the source gives no value
  for the required URL [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java|ref:14-21|observed:2026-12-28].
- Conjur files define names for database secrets [source:repo-file|path:apm9999999-zzt-api/src/main/resources/conjur/prod/secrets.yml|ref:1-3|observed:2026-12-28],
  but no profile refers to them. See `Unknowns and conflicts`.
- `enable_lazy_load_no_trans` is on [source:repo-file|path:apm9999999-zzt-api/src/main/resources/application.properties|ref:2|observed:2026-12-28], but no entity has an association that would use it.

### Repository interfaces (DB entry points)

Under `src/main/java/com/acme/zzt/dao/repository/`. All 19 extend `JpaRepository`:

- `AccessRoleRepository.java`
- `AuditEventRepository.java`
- `DepartmentRepository.java`
- `ExportJobRepository.java`
- `LedgerEntryRepository.java`
- `LedgerRepository.java`
- `NativeQueryOne.java`
- `NotificationRepository.java`
- `NotificationTemplateRepository.java`
- `OrderRepository.java`
- `ReferenceCategoryRepository.java`
- `ReferenceCodeRepository.java`
- `ReportRepository.java`
- `ReportRequestRepository.java`
- `ScheduledTaskRepository.java`
- `UserProfileRepository.java`
- `WorkflowRepository.java`
- `WorkflowRunRepository.java`
- `WorkflowStepRepository.java`

`ReportSpecifications.java` and `WorkflowSpecifications.java` are JPA criteria helpers in the same folder.
Nothing calls them [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/ReportSpecifications.java|ref:6-14|observed:2026-12-28]
[source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/WorkflowSpecifications.java|ref:6-14|observed:2026-12-28].

### Non-repository DB wiring/use

- `src/main/java/com/acme/zzt/dao/DataSourceConfig.java` builds the only `DataSource`
  [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java|ref:11-36|observed:2026-12-28].
- `src/main/resources/nform/{dev,uat,prod}/jdbc-sink.json` define a Confluent JDBC sink that upserts
  a `widget-batch` topic into `ZZTDBO.ZZT_WIDGET` over an Oracle URL, keyed on `batchId`
  [source:repo-file|path:apm9999999-zzt-api/src/main/resources/nform/dev/jdbc-sink.json|ref:1-15|observed:2026-12-28] [source:repo-file|path:apm9999999-zzt-api/src/main/resources/nform/uat/jdbc-sink.json|ref:1-15|observed:2026-12-28]
  [source:repo-file|path:apm9999999-zzt-api/src/main/resources/nform/prod/jdbc-sink.json|ref:1-15|observed:2026-12-28].
  No code, build file or workflow in the repository refers to these files, so who deploys them is unknown.
  The `WidgetBatch` record has `batchId`, an array of names and `createdAt` [source:repo-file|path:apm9999999-zzt-api/src/main/avro/WidgetBatch.avdl|ref:3-7|observed:2026-12-28];
  the widget entity has no column with any of those names.

### Representative production classes importing repositories

Under `src/main/java/com/acme/zzt/service/`. These are all 19 importers, one per repository:

- `AccessRoleService.java`
- `AuditEventService.java`
- `DepartmentService.java`
- `ExportJobService.java`
- `LedgerEntryService.java`
- `LedgerService.java`
- `NotificationService.java`
- `NotificationTemplateService.java`
- `OrderService.java`
- `ReferenceCategoryService.java`
- `ReferenceCodeService.java`
- `ReportRequestService.java`
- `ReportService.java`
- `ScheduledTaskService.java`
- `UserProfileService.java`
- `WidgetService.java`
- `WorkflowRunService.java`
- `WorkflowService.java`
- `WorkflowStepService.java`

### Detailed repository analysis

- **Access pattern:** controller, then service, then Spring Data repository. Each service lists by status and creates a row.
  Creation sets only the name and status, so this code leaves `CREATED_ON` unset
  (for example [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/service/WidgetService.java|ref:23-28|observed:2026-12-28]).
  Whether a database trigger fills it is unknown.
- **Widgets:** `NativeQueryOne` is the widget repository despite its name, and holds the most native queries (3)
  [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/repository/NativeQueryOne.java|ref:8-24|observed:2026-12-28].
  `nextBatchId` draws from the same sequence that generates widget keys
  [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/entity/WidgetEntity.java|ref:16-20|observed:2026-12-28].
- **Services no controller uses:** `LedgerEntryService`, `NotificationTemplateService`, `ReferenceCategoryService`,
  `ReportRequestService` and `WorkflowStepService`. No other production class refers to them.
- **Dates:** entities map `CREATED_ON` as `LocalDate`. An Oracle `DATE` also holds a time of day,
  and the queries mix truncated and untruncated comparisons. The real column types and contents need checking.

### Method and evidence notes

`cgc` isn't installed, so this used text search over the checkout, excluding `.git`:
JPA and JDBC types, `DataSource`, `EntityManager`, `@Query`, `@Table`, `spring.datasource`, `spring.jpa`,
driver names, Flyway and Liquibase, SQL files and Oracle keywords.
Consumers were found by searching for each repository name, and callers by searching for each custom method name.
Text search can miss reflective use and code in external libraries.

## apm9999999-zzt-eureka-server

### Finding

No database access found. A text search for JDBC, JPA, datasource, SQL, Oracle, PostgreSQL and database terms had no hits,
and the build declares no database dependency [source:repo-file|path:apm9999999-zzt-eureka-server/gradlebuild/dependencies.gradle|ref:1-7|observed:2026-12-28].
The external `acme-registry-bootstrap` starter wasn't inspected.

### Checked files

- `build.gradle`, `gradlebuild/*.gradle`, `gradlebuild/config.groovy`, `manifest.yml`
- `src/main/java/com/acme/zzt/RegistryApplication.java`
- `src/main/java/com/acme/zzt/WebSecurityConfig.java`
- `src/main/resources/application*.yml`, `src/main/resources/bootstrap*.yml`, `src/main/resources/**/*.properties`

## apm9999999-zzt-facade-api

### Notable observations

Harder to migrate:

- One repository has 4 native queries. 3 hardcode the `ZZTDBO` schema and 3 use Oracle functions or syntax.
  See [Dialect-specific constructs](#dialect-specific-constructs-in-the-facade).
- As in the API, the `DataSource` is an unpooled `DriverManagerDataSource` although the profiles declare Hikari,
  and `TripleKeyDecoder` decrypts the password [source:repo-file|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java|ref:11-43|observed:2026-12-28].
- The declared pool check is `SELECT 1 FROM DUAL`, which is Oracle-specific but unused without the pool
  [source:repo-file|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml|ref:12-14|observed:2026-12-28].
- The repository tests run on H2 without Oracle mode [source:repo-file|path:apm9999999-zzt-facade-api/src/test/resources/application-test.properties|ref:1-7|observed:2026-12-28]
  and don't run any native query. The audit test mocks the repository [source:repo-file|path:apm9999999-zzt-facade-api/src/test/java/com/acme/zzt/service/AuditServiceTest.java|ref:12|observed:2026-12-28].

Easier to migrate:

- Only `findRecentEvents` has a caller, `AuditService` [source:repo-file|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/service/AuditService.java|ref:22-26|observed:2026-12-28],
  and no production class uses `AuditService`. The other three native queries have no caller.
- Production code only reads: `findById`, `findByStatus`, `findAll` and `findRecentEvents`. No save or delete call was found.
- 6 of the 10 repositories have no consumer.
- No `JdbcTemplate`, `EntityManager`, `java.sql`, stored procedure or `@Transactional` use was found.

Migration artifacts and conversion progress:

- No Flyway or Liquibase dependency, configuration or migration file was found.
  The only DDL is an H2 test fixture packaged in main resources [source:repo-file|path:apm9999999-zzt-facade-api/src/main/resources/database/h2/test-schema.sql|ref:1-93|observed:2026-12-28].
- No conversion has started: the driver is `ojdbc8` [source:repo-file|path:apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:35|observed:2026-12-28] and the base profile
  sets `Oracle12cDialect` [source:repo-file|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml|ref:13-17|observed:2026-12-28].

#### Dialect-specific constructs in the facade

All in `src/main/java/com/acme/zzt/dao/repository/NativeQueryRepository.java`.

| Method | Construct | Dialect | Evidence |
| --- | --- | --- | --- |
| `findWidgetCreatedDate` | `TO_CHAR` on a date | Oracle; also exists in PostgreSQL | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/dao/repository/NativeQueryRepository.java\|ref:11-13\|observed:2026-12-28] |
| `findOrderStatusLabel` | `DECODE` as a conditional | Oracle | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/dao/repository/NativeQueryRepository.java\|ref:15-17\|observed:2026-12-28] |
| `findRecentEvents` | `FETCH FIRST n ROWS ONLY` | standard SQL | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/dao/repository/NativeQueryRepository.java\|ref:19-21\|observed:2026-12-28] |
| `findDatabaseTime` | `SYSDATE`, `FROM DUAL` | Oracle | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/dao/repository/NativeQueryRepository.java\|ref:23-24\|observed:2026-12-28] |

### Summary table

Every table is in schema `ZZTDBO`. Every repository except `NativeQueryRepository` also has `findByStatus`.

| Entity | Table | Repository | Custom native queries | Consumers |
| --- | --- | --- | --- | --- |
| `AuditEvent` | `AUDIT_EVENT` | `NativeQueryRepository` (also queries `WIDGET` and `WIDGET_ORDER`) | 4 | 1 |
| `Customer` | `CUSTOMER` | `CustomerRepository` | 0 | 0 |
| `JobRun` | `JOB_RUN` | `JobRunRepository` | 0 | 0 |
| `JobSchedule` | `JOB_SCHEDULE` | `JobScheduleRepository` | 0 | 0 |
| `Ledger` | `LEDGER` | `LedgerRepository` | 0 | 1 |
| `LedgerEntry` | `LEDGER_ENTRY` | `LedgerEntryRepository` | 0 | 0 |
| `OrderLine` | `ORDER_LINE` | `OrderLineRepository` | 0 | 0 |
| `StockLevel` | `STOCK_LEVEL` | none | 0 | 0 |
| `Supplier` | `SUPPLIER` | none | 0 | 0 |
| `Warehouse` | `WAREHOUSE` | `WarehouseRepository` | 0 | 0 |
| `Widget` | `WIDGET` | `WidgetRepository` | 0 | 1 |
| `WidgetOrder` | `WIDGET_ORDER` | `WidgetOrderRepository` | 0 | 1 |
| `WidgetType` | `WIDGET_TYPE` | none | 0 | 0 |

### Configuration

| Profile | URL host and service | Credentials | Evidence |
| --- | --- | --- | --- |
| `local` | `oracle-local.acme.example`, `ZZTLOCAL` | user and a literal password in the file | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-local.yml\|ref:6-22\|observed:2026-12-28] |
| `system` | `oracle-system.acme.example`, `ZZTSYSTEM` | user from the `zzt-credentials` binding, password from Conjur `ConjurSystemZztDbPassword` | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-system.yml\|ref:6-19\|observed:2026-12-28] |
| `uat` | `oracle-uat.acme.example`, `ZZTUAT` | same binding, Conjur `ConjurZztDbPassword` | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-uat.yml\|ref:6-19\|observed:2026-12-28] |
| `prod` | `oracle-prod.acme.example`, `ZZTPROD` | same binding, Conjur `ConjurZztDbPassword` | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml\|ref:6-19\|observed:2026-12-28] |
| `test` | in-memory H2 | H2 default user | [source:repo-file\|path:apm9999999-zzt-facade-api/src/test/resources/application-test.properties\|ref:1-7\|observed:2026-12-28] |

- All Oracle profiles use port 1521 and default schema `ZZTDBO`.
- The `system` manifest reads its secrets from the `uat` Conjur file, which defines both password names
  [source:repo-file|path:apm9999999-zzt-facade-api/manifest-system.yml|ref:11-13|observed:2026-12-28] [source:repo-file|path:apm9999999-zzt-facade-api/src/main/resources/conjur/uat/secrets.yml|ref:1-2|observed:2026-12-28].
- `ddl-auto` is `none` [source:repo-file|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml|ref:16-17|observed:2026-12-28].

### Repository interfaces (DB entry points)

Under `src/main/java/com/acme/zzt/dao/repository/`. All 10 extend `JpaRepository`:

- `CustomerRepository.java`
- `JobRunRepository.java`
- `JobScheduleRepository.java`
- `LedgerEntryRepository.java`
- `LedgerRepository.java`
- `NativeQueryRepository.java`
- `OrderLineRepository.java`
- `WarehouseRepository.java`
- `WidgetOrderRepository.java`
- `WidgetRepository.java`

### Non-repository DB wiring/use

`src/main/java/com/acme/zzt/dao/DataSourceConfig.java` builds the only `DataSource`
[source:repo-file|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java|ref:34-42|observed:2026-12-28]. No other use was found.

### Representative production classes importing repositories

These are all the importers:

- `src/main/java/com/acme/zzt/service/AuditService.java`
- `src/main/java/com/acme/zzt/service/LedgerService.java`
- `src/main/java/com/acme/zzt/service/OrderService.java`
- `src/main/java/com/acme/zzt/service/WidgetService.java`

### Detailed repository analysis

- **Access pattern:** the widget, order and ledger controllers read through their services.
  Ledger reads the whole table with `findAll` and no paging [source:repo-file|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/service/LedgerService.java|ref:19-23|observed:2026-12-28].
- **Keys:** entities have an assigned `ID` with no generator
  (for example [source:repo-file|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/dao/entity/Widget.java|ref:14-28|observed:2026-12-28]), unlike the API's sequences.
  Nothing in the repository's production code writes these tables, so their writer is unknown.
- **Relation to the API's tables:** both applications use schema `ZZTDBO`, but the API's tables carry a `ZZT_` prefix
  and the facade's don't (`ZZT_WIDGET` and `WIDGET`). The URLs also name different hosts and services.
  Source doesn't show whether they are separate databases, or whether synonyms or views connect them.

### Method and evidence notes

Same searches and limits as `apm9999999-zzt-api`.

## apm9999999-zzt-restapi-client

### Finding

No database access found. The repository has no application source: it only fetches and deploys an external client
[source:repo-file|path:apm9999999-zzt-restapi-client/gradlebuild/dependencies.gradle|ref:1-4|observed:2026-12-28]. A text search for the same database terms had no hits,
and the deployment profiles list no database service [source:repo-file|path:apm9999999-zzt-restapi-client/gradlebuild/config.groovy|ref:2-18|observed:2026-12-28].
The external `acme-restapi-client` artifact wasn't inspected.

### Checked files

- `README.md`, `build.gradle`, `settings.gradle`, `manifest.yml`
- `gradlebuild/*.gradle`, `gradlebuild/config.groovy`
- `.github/workflows/*.yml`

## apm9999999-zzt-ui

### Finding

No database access found. This is a browser application that calls HTTP APIs with `axios` [source:repo-file|path:apm9999999-zzt-ui/src/api/httpClient.js|ref:1-4|observed:2026-12-28].
A text search for JDBC, datasource, SQL, Oracle, PostgreSQL and database terms found nothing,
and `package.json` declares no database client [source:repo-file|path:apm9999999-zzt-ui/package.json|ref:16-37|observed:2026-12-28].
`__test__/fixtures/db.json` is JSON test data, not a database.

### Checked files

- `package.json`, `build.gradle`, `gradle/*.gradle`, `manifest.yml`, `.env.*`
- `src/**/*.js`, `nginx/conf/includes/ngnix.conf`
- `__test__/**`

## apm9999999-zzt-zuul-server

### Finding

No database access found. A text search for the same terms as the Eureka server had no hits,
and the build declares no database dependency [source:repo-file|path:apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle|ref:1-8|observed:2026-12-28].
The external `acme-edge-starter` wasn't inspected.

### Checked files

- `build.gradle`, `gradlebuild/*.gradle`, `manifest.yml`
- `src/main/java/com/acme/zzt/Application.java`
- `src/main/java/com/acme/zzt/config/WebSecurityConfig.java`, `src/main/java/com/acme/zzt/config/WebSecurityConfigLocal.java`
- `src/main/resources/bootstrap*.yml`, `src/main/resources/**/*.properties`

## Unknowns and conflicts

None of these changes whether a repository uses a database in source, so the evidence block has no `unknown`.

| Item | What is known | Missing artifact or owner |
| --- | --- | --- |
| One database or two | The API and facade use different hosts, service names and table names, but the same schema name. The SDD lists a single "ZZT Oracle Database" [source:sdd\|path:data/zzt/evidence/zzt-sdd.md\|ref:132\|observed:2026-12-28]. | Oracle schema export and synonyms for `ZZTDBO` in each environment; database administrator |
| OFSAA database | The SDD requires the ZZT API to reach an on-premises OFSAA database [source:sdd\|path:data/zzt/evidence/zzt-sdd.md\|ref:40\|observed:2026-12-28] [source:sdd\|path:data/zzt/evidence/zzt-sdd.md\|ref:290\|observed:2026-12-28]. No OFSAA reference was found in any checkout. | Application architect: which component connects, or whether it goes through a database link or a scheduled job |
| "ZZT DB (Temp)" | The SDD lists it as an on-premises dependency to reach from Azure [source:sdd\|path:data/zzt/evidence/zzt-sdd.md\|ref:291\|observed:2026-12-28], and lists the ZZT Oracle database as decommissioned [source:sdd\|path:data/zzt/evidence/zzt-sdd.md\|ref:132\|observed:2026-12-28]. No conversion work is in source. | Application architect: the purpose and duration of the temporary access |
| Source of the API database password | Profiles read it from the `zzt-credential-service` binding [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml\|ref:31-32\|observed:2026-12-28]. Conjur defines database secret names that nothing refers to, including a "Dev" secret in the prod file [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/conjur/prod/secrets.yml\|ref:1-3\|observed:2026-12-28]. | Effective PCF environment and Conjur policy; platform team |
| API datasource in the system environment | `manifest-system.yml` sets the `system` profile [source:repo-file\|path:apm9999999-zzt-api/manifest-system.yml\|ref:9-10\|observed:2026-12-28], but the workflow deploys with the Gradle `cf-push` task [source:repo-file\|path:apm9999999-zzt-api/.github/workflows/zzt-api.yml\|ref:61\|observed:2026-12-28], whose configuration block sets no profile [source:repo-file\|path:apm9999999-zzt-api/gradlebuild/deployment.gradle\|ref:2-14\|observed:2026-12-28]. | Effective PCF environment of the deployed system app |
| JDBC sinks | Definitions exist for dev, uat and prod. Unknown: whether they are deployed, by whom, and how `batchId` maps to `ZZT_WIDGET`. | Kafka Connect configuration; its operating team |
| Schema definition | There are no migration files, and the only DDL is H2 fixtures. | Production DDL (types, defaults, triggers, indexes, grants) and its change process; database administrator |
| Use of the native queries | Apart from `findRecentEvents`, none has a caller in source. | Application team: whether they are still needed |
| Writer of the facade's tables | The facade only reads them. | Database administrator: sessions or jobs that write to them |
| Password decryption | `TripleKeyDecoder` behavior with unencrypted input is unverified. | Source or documentation of `acme-db-util`; its owning team |
| Local facade password | A literal is committed [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-local.yml\|ref:11\|observed:2026-12-28]. Whether it is a live credential isn't established. | Application team |

## Evidence block

`active` means the code is wired and reachable from a controller in source; it isn't proof of live use.
`jdbc` isn't listed: no application code issues JDBC calls directly, and nothing shows that the JDBC sinks are deployed.

```yaml
capability: data_access
repositories:
  apm9999999-zzt-api:
    applicability: present
    activation: active
    mechanisms: [jpa]
    consumers:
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
    mechanisms: [jpa]
    consumers:
      - {file: src/main/java/com/acme/zzt/service/AuditService.java}
      - {file: src/main/java/com/acme/zzt/service/LedgerService.java}
      - {file: src/main/java/com/acme/zzt/service/OrderService.java}
      - {file: src/main/java/com/acme/zzt/service/WidgetService.java}
  apm9999999-zzt-restapi-client: {applicability: absent}
  apm9999999-zzt-ui: {applicability: absent}
  apm9999999-zzt-zuul-server: {applicability: absent}
```
