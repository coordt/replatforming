# Checklist discovery questions mapped to investigation targets

Research for issue #75.
Each discovery question in [the migration checklist](../migration-checklist.md)
(Discovery → "App repo(s) current state?" and "Database") gets exactly one target per row:

- **Capability**: an id from [`reference/capabilities.yaml`](../../reference/capabilities.yaml),
  or a **missing capability**, described by what the code does (ADR 0022).
  Used only when the code behavior has a disposition: it could be retained, replaced or retired.
- **External evidence source**: the answer comes from outside the repository.
  It has no disposition.
- **Inventory fact**: a finding about the code with no disposition, produced by an inventory investigation.

A question that splits across targets has one row per part.
The `current_state` column names the fields extraction fills
(see [Current State](../data-current-state.md)), or "none yet".
`repositories.*.capabilities` is written as `capabilities`.
A missing capability's row also fills `capabilities` once the capability is in the catalog.

## Mapping

### App repo(s) current state?

| # | Question | Target | Reason | `current_state` field |
| --- | --- | --- | --- | --- |
| 1 | Framework and description | Inventory fact | The repository's type, runtime and framework are facts about it; upgrading the framework is a dependency task, not a disposition of something the code does. | `repositories.*.description` |
| 2 | Logging practices | Missing capability `application_logging` ([#102](https://github.com/coordt/replatforming/issues/102)) | The code records events for operators through a mechanism (file appender, syslog drain, stdout) that is retained, or replaced with stdout logging. | `repositories.*.runtime_behavior.logging_destination` |
| 3 | Probes | Missing capability `health_reporting` ([#103](https://github.com/coordt/replatforming/issues/103)) | The code reports its health through a mechanism (Actuator, a custom endpoint, or only a PCF port check) that is replaced with endpoints the target platform's probes call. | `repositories.*.runtime_behavior.liveness_probe`, `readiness_probe`, `startup_probe`; `deployment.*.*[].health_check`, `readiness_health_check` |
| 4 | Graceful shutdowns and restarts | Inventory fact | Whether the code drains work on a shutdown signal and survives a restart without local state is a property it has or lacks; there is no mechanism to retain, replace or retire, and a `not_handled` finding becomes work, not a disposition. | `repositories.*.runtime_behavior.graceful_shutdown`, `local_filesystem_state` |
| 5 | Current code vulnerabilities | External evidence source | Discovery does not scan; it records the counts in a vulnerability scan report supplied as evidence; a finding is fixed by a dependency upgrade, not by a disposition of something the code does. | `repositories.*.vulnerability_scan` |
| 6 | Eureka client use | Capability `service_discovery` | `detects` names `eureka_client`; the suggestion is `replace` with `kubernetes_dns`. | `capabilities` (`service_discovery`, `mechanisms: [eureka_client]`) |
| 7 | Authn/authz | Capability `security` | `detects` names `ntappsec`, `oes`, `token_auth` and `mtls`; the suggestion is `replace` with `entra_id`. | `capabilities` (`security`); `repositories.*.ntappsec`, `authorization` |
| 8 | Directory lookups | Capability `directory_lookup` | `detects` names `ldap`; the suggestion is `replace` with `microsoft_graph`. | `capabilities` (`directory_lookup`); `repositories.*.ldap_lookups` |
| 9a | App Configurations: how the code loads them | Capability `configuration_loading` | `detects` names `config_server_client`, `vcap_services`, `pcf_user_provided_service` and `spring_cloud_connectors`; the suggestion is `replace` with `platform_config`. | `capabilities` (`configuration_loading`); `repositories.*.config_behavior` |
| 9b | App Configurations: which keys exist | Inventory fact | The keys, their sources and their profiles are facts; where each key goes on the target is a `config` decision, not a disposition. | `repositories.*.config_items` |
| 10a | App Secrets: how the code loads them | Capability `configuration_loading` | Secrets arrive through the same mechanisms as other configuration (`vcap_services`, `pcf_user_provided_service`), replaced with `platform_config`. | `capabilities` (`configuration_loading`); `repositories.*.config_behavior.sources` |
| 10b | App Secrets: where they are stored | External evidence source | The store behind a secret (CyberArk, a PCF user-provided service, a vault) is outside the repository, though `location` names where the code reads it; moving it is a task, not a disposition. | `repositories.*.config_items[].kind`, `location`, `is_secret` |
| 11 | Deployment configurations | Inventory fact | The PCF manifests in the repository are facts; the `deployment` decision chooses the Kubernetes workloads, not a capability disposition. | `deployment` |
| 12 | Resource sizing and runtime performance assumptions | External evidence source | Allocations, observed utilization and peak load come from the PCF foundation and its metrics, not from the code; they inform sizing in the `deployment` decision, not a disposition. | `runtime_profile` |
| 13a | App dependencies | Inventory fact | The dependency list and versions are facts read from build files; nothing in them is retained, replaced or retired as a whole. | `repositories.*.dependencies` |
| 13b | Dependency EOL | External evidence source | Lifecycle status and target versions come from vendor support dates and organization targets outside the repository; an end-of-life finding becomes an upgrade task, not a disposition. | `dependency_lifecycles` |
| 14a | Gateway use: the code is or configures a gateway | Capability `edge_routing` | `edge_routing` covers routing inbound requests at the edge, and its `detects` names `zuul` and `pcf_route_service`; the suggestion is `replace` with `kubernetes_ingress`. | `capabilities` (`edge_routing`) |
| 14b | Gateway use: the app sits behind an enterprise API gateway | External evidence source | A gateway that fronts the app is infrastructure owned elsewhere; the code does nothing to route through it, so there is no disposition. | `integrations[]` (inbound); `deployment.*.*[].routes` |
| 15 | Kafka use | Missing capability `messaging` ([#104](https://github.com/coordt/replatforming/issues/104)) | The code publishes and consumes messages through a broker, which is retained if reachable from the target or replaced with a managed broker. | `integrations[].protocol` (free-form only) |
| 16 | Solace use | Missing capability `messaging` ([#104](https://github.com/coordt/replatforming/issues/104)) | Solace is a second mechanism of the same capability as Kafka (ADR 0022: one capability, many mechanisms), with the same dispositions. | `integrations[].protocol` (free-form only) |
| 17 | Hystrix use | Capability `resilience` | `detects` names `hystrix`; the suggestion is `replace` with `resilience4j`. | `capabilities` (`resilience`, `mechanisms: [hystrix]`) |
| 18 | Ribbon use | Capability `service_discovery` | `detects` names `ribbon`; client-side load balancing over discovered instances is replaced with `kubernetes_dns` along with Eureka. | `capabilities` (`service_discovery`, `mechanisms: [ribbon]`) |

### Database

| # | Question | Target | Reason | `current_state` field |
| --- | --- | --- | --- | --- |
| 19 | What are the DB server IP addresses? | External evidence source | Server addresses come from the CMDB, the DBA team or PCF service bindings, not from the code, so there is nothing in the code to dispose of. | `data_storage[].hosting.location`; `integrations[].destinations` |
| 20 | Where are the DB credentials? | External evidence source | The credential store (CyberArk, a PCF service instance) is outside the repository; how the code loads the credentials is row 10a. | `repositories.*.config_items[]` with `data_store`, `kind`, `location` |
| 21a | What is the DB schema migration tooling? (the code runs migrations) | Missing capability `schema_migration` ([#105](https://github.com/coordt/replatforming/issues/105)) | `data_access` reads and writes data; changing the schema is separate behavior whose tool is retained, or retired from the application when migrations move to a pipeline. | `data_storage[].schema_migration` |
| 21b | What is the DB schema migration tooling? (migrations run outside the repository) | External evidence source | DBA-run scripts or another team's tooling live outside the repository, so there is nothing in the code to dispose of. | `data_storage[].schema_migration` |

## Missing capabilities

Each has a follow-up issue with its description, the mechanisms it would detect, its likely disposition,
and the checklist question it comes from.
Add them by following [Adding a capability](../adding-a-capability.md).

- `application_logging`: records what the application does and the errors it meets,
  for operators to read. [#102](https://github.com/coordt/replatforming/issues/102)
- `health_reporting`: reports whether the application is alive, ready for traffic,
  and finished starting. [#103](https://github.com/coordt/replatforming/issues/103)
- `messaging`: publishes and consumes messages through a message broker.
  [#104](https://github.com/coordt/replatforming/issues/104)
- `schema_migration`: brings a database schema to the version the code expects.
  [#105](https://github.com/coordt/replatforming/issues/105)
