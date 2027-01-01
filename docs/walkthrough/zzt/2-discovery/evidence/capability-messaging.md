# ZZT messaging evidence

## Scope and provenance

First run, observed 2026-12-28.
Scope comes from `tla_info.yaml`: six application repositories, one infrastructure repository
and one isolation-zone repository
[source:tla-artifact|path:workspace/data/zzt/tla_info.yaml|ref:application_repos|observed:2026-12-28].
Citation paths are relative to the root of the `replatforming` repository.

| Repository | Checkout | Messaging result |
| --- | --- | --- |
| `apm9999999-zzt-api` | present | Kafka Connect sink definitions; no broker client in the application |
| `apm9999999-zzt-eureka-server` | present | none found in source |
| `apm9999999-zzt-facade-api` | present | none found in source |
| `apm9999999-zzt-restapi-client` | present, wrapper only | none found in source |
| `apm9999999-zzt-ui` | present | none found in source |
| `apm9999999-zzt-zuul-server` | present | none found in source |
| `apm9999999-zzt-infrastructure` | doesn't exist yet, skipped | not assessed |
| `apm9999999-zzt-isolation-zone` | doesn't exist yet, skipped | not assessed |

The last two are not in the organization's repository listing
[source:tla-artifact|path:workspace/data/zzt/evidence/inventory-repositories.md|ref:not-in-the-listing|observed:2026-12-28].

- Method: text search of source, tests, build files, configuration, manifests and workflows for Kafka, Solace, JMS
  and other brokers (RabbitMQ, IBM MQ, Azure Service Bus and similar). Nothing was built or run.
- "None found in source" covers directly declared dependencies only. No transitive dependency tree was resolved
  [source:tla-artifact|path:workspace/data/zzt/evidence/inventory-dependencies.md|ref:L3|observed:2026-12-28],
  and the source of the internal `com.acme`, `@acme` and `acme-zzt-*` packages was not available.
- Effective environment values, bound service contents and any running Kafka Connect cluster were not inspected.
- The SDD and the CMDB extract don't mention Kafka, Solace, a broker, a topic or a queue.
- No Solace mechanism and no test or embedded broker was found in any repository.

## apm9999999-zzt-api

Backend API. The repository holds Kafka Connect sink definitions that describe a topic being written to a ZZT table.
The application itself declares no Kafka or JMS dependency
[source:repo-file|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:L31-L57|observed:2026-12-28],
and no producer, listener or `spring.kafka.*` setting was found.

| Broker | Direction | Topic or queue | Group or subscription | Evidence |
| --- | --- | --- | --- | --- |
| Kafka (Kafka Connect sink) | consumes, by a Connect worker outside the application | `zzt.dev.widget-batch` | not set in the file | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/resources/nform/dev/jdbc-sink.json\|ref:L2-L13\|observed:2026-12-28] |
| Kafka (Kafka Connect sink) | consumes, by a Connect worker outside the application | `zzt.uat.widget-batch` | not set in the file | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/resources/nform/uat/jdbc-sink.json\|ref:L2-L13\|observed:2026-12-28] |
| Kafka (Kafka Connect sink) | consumes, by a Connect worker outside the application | `zzt.prod.widget-batch` | not set in the file | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/resources/nform/prod/jdbc-sink.json\|ref:L2-L13\|observed:2026-12-28] |

- **What it does:** each file configures the Confluent JDBC sink connector to upsert records into `ZZTDBO.ZZT_WIDGET`
  on Oracle, keyed on `batchId`. The application maps the same table
  [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/entity/WidgetEntity.java|ref:WidgetEntity|observed:2026-12-28],
  so if the connectors run, data reaches the application through the database, not through a broker client.
- **Environments:** definitions exist for `dev`, `uat` and `prod`. There is none for `system`,
  although the application has a `system` profile and manifest
  [source:repo-file|path:workspace/apm9999999-zzt-api/manifest-system.yml|ref:SPRING_PROFILES_ACTIVE|observed:2026-12-28].
- **Deployment:** no code, build file or workflow in the repository refers to these files.
  Whether they are loaded anywhere is unknown.
- **Publisher:** no code in the six repositories publishes to these topics.
- **Serialization:** the files set no converter, so the format is not established here.
  An Avro record named `WidgetBatch` (`batchId`, `widgetNames`, `createdAt`) is a likely match by name
  [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/avro/WidgetBatch.avdl|ref:L3-L7|observed:2026-12-28].
  Nothing in the repository links it to the topics, and no Java source uses it.
- **Credentials:** the files hold a user and a password as literal text, not as references to a secret store.
  Whether the password is a real value or a placeholder was not established; the value is not recorded here.
- **Tests:** none cover the connector files or the Avro record.

## apm9999999-zzt-eureka-server

Service registry. None found in source
[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/gradlebuild/dependencies.gradle|ref:L1-L7|observed:2026-12-28].

## apm9999999-zzt-facade-api

Facade API. None found in source
[source:repo-file|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:dependencies|observed:2026-12-28].

## apm9999999-zzt-restapi-client

Deployment wrapper around the internal library `acme-restapi-client`; it has no source of its own.
None found in source
[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/gradlebuild/dependencies.gradle|ref:L2-L4|observed:2026-12-28].

## apm9999999-zzt-ui

Browser client. None found in source
[source:repo-file|path:workspace/apm9999999-zzt-ui/package.json|ref:dependencies|observed:2026-12-28].

## apm9999999-zzt-zuul-server

Edge gateway. None found in source
[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle|ref:L1-L8|observed:2026-12-28].

## Unknowns and conflicts

The first row is the reason for `activation: unknown` in the evidence block, and it fails the discovery phase gate.

| Unknown | Needed to resolve it |
| --- | --- |
| Whether the three connectors are deployed and running, and who operates them | Connector list and status from the Kafka Connect cluster. The evidence doesn't name its operating team; ask Morgan Chen (application owner) |
| Who publishes to the three `widget-batch` topics | Topic ownership and producer list from the Kafka platform team |
| Consumer group and serialization format | Kafka Connect worker configuration; schema registry entry for the topics, if there is one |
| How a record keyed on `batchId` fits `ZZT_WIDGET`. The mapped entity has only `ID`, `NAME`, `STATUS` and `CREATED_ON` | The Oracle table definition from the database owner |
| Whether the internal libraries use a broker | Resolved dependency trees, and confirmation from the library owners |
| Whether the literal connector password is real | Morgan Chen, or the Kafka Connect operating team |

No conflict between sources was found.
The SDD and CMDB are silent on Kafka, which neither confirms nor rules out the connectors.

## Settled after the first run

Updated 2027-01-11 from `discovery-answers.md`.
The sections above are unchanged and show what the source alone said.

| Repository | Why the evidence block changed |
| --- | --- |
| `apm9999999-zzt-api` | Answer 2: no connector is running. |

## Evidence block

```yaml
capability: messaging
repositories:
  apm9999999-zzt-api: {applicability: present, activation: inactive, mechanisms: [kafka]}
  apm9999999-zzt-eureka-server: {applicability: absent}
  apm9999999-zzt-facade-api: {applicability: absent}
  apm9999999-zzt-restapi-client: {applicability: absent}
  apm9999999-zzt-ui: {applicability: absent}
  apm9999999-zzt-zuul-server: {applicability: absent}
```
