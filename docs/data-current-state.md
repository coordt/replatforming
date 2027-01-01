# Current State

Example:
```yaml
meta:
  schema_version: 1
repositories: 
  reponame1: ...
  reponame2: ...
dependency_lifecycles: 
  - ...
data_storage:
  - ...
integrations:
  - ...
environments:
  - DEV
  - UAT
  - PROD
runtime_profile:
  DEV: ...
  UAT: ...
  PROD: ...
deployment:
  DEV: ...
  UAT: ...
  PROD: ...
```

<!-- rp-schema:fields CurrentState -->
<!-- rumdl-disable MD013 -->
<a id="currentstate"></a>

- **meta:** Standard metadata section: the schema version and the evidence used. See `ExtractedMeta`.
- **repositories:** Map of application repository name to repository information from deep investigations. The key is the name used for all repository lookups. See [`Repository`](data-current-state.md#repository).
- **dependency_lifecycles:** Analysis of all the repository dependencies, their current lifecycle state, and current versions. See [`DependencyLifecycle`](data-current-state.md#dependencylifecycle).
- **data_storage:** Data stores used by the application. See [`CurrentDataStore`](data-current-state.md#currentdatastore).
- **integrations:** Inbound and outbound connections the migration must preserve or re-route. See [`CurrentIntegration`](data-current-state.md#currentintegration).
- **environments:** The current environments used by the app.
- **runtime_profile:** Map of environment name to a map of repository name to runtime profile. See [`RuntimeProfile`](data-current-state.md#runtimeprofile).
- **deployment:** Map of environment name to a map of repository name to a list of deployment app records, read from manifests, build files and workflows. One source can hold more than one application. See [`DeploymentApp`](data-current-state.md#deploymentapp).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

See [Repositories](#repositories), [Dependency Lifecycle](#dependency-lifecycle), [Data Stores](#data-stores),
[Integrations](#integrations), [Runtime Profile](#runtime-profile) and [Deployment](#deployment).

## Repositories

Example
```yaml
repositories:
  reponame1:
    url: https://github.com/example/reponame1
    description: ...
    dependencies: ...
    runtime_behavior: ...
    vulnerability_scan: ...
    data_coupling: ...
    config_behavior: ...
    config_items: ...
    capabilities: ...
    ldap_lookups: ...
    ntappsec: ...
    authorization: ...
```

This information comes from focused investigation passes into each repository.
The key is the name of the repository for all repository lookups.

<!-- rp-schema:fields Repository -->
<!-- rumdl-disable MD013 -->
<a id="repository"></a>

- **url:** The URL to the repository.
- **description:** High-level summary of the repository. Optional. See [`Description`](data-current-state.md#description).
- **dependencies:** Mapping of dependency name to version, for every dependency the repository requires. Optional.
- **runtime_behavior:** Structured cloud-readiness answers: logging, probes, shutdown, and filesystem state. Optional. See [`RuntimeBehavior`](data-current-state.md#runtimebehavior).
- **vulnerability_scan:** Finding counts by severity from the scan report provided as evidence, or `unknown` if none was provided. May be `unknown`. Optional. See [`VulnerabilityCounts`](data-current-state.md#vulnerabilitycounts).
- **data_coupling:** Evidence for database coupling in code and configuration. Optional. See [`DataCoupling`](data-current-state.md#datacoupling).
- **config_behavior:** How the repository loads configuration. Optional. See [`ConfigBehavior`](data-current-state.md#configbehavior).
- **config_items:** Where runtime configuration and secrets come from today. Optional. See [`ConfigItem`](data-current-state.md#configitem).
- **capabilities:** The capabilities present and active in the repository. Absent capabilities are not listed. Optional. See [`Capability`](data-current-state.md#capability).
- **ldap_lookups:** The LDAP lookups the repository makes. `none`: inspected, nothing found. `unknown`: not inspected. One of `none`. May be `unknown`. Optional. See [`LdapLookup`](data-current-state.md#ldaplookup).
- **ntappsec:** Whether the repository uses the NTAppSec Java library. `present`: source code confirms use (a document or source default alone never qualifies). `none`: inspected, not used. `unknown`: not inspected, or documented but not confirmed in source. When `present`, it is retired completely in the target state. One of `present`, `none`. May be `unknown`. Optional.
- **authorization:** The authorization rules the repository enforces or depends on. `none`: nothing found. `unknown`: not inspected. One of `none`. May be `unknown`. Optional. See [`CurrentAuthorization`](data-current-state.md#currentauthorization).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

`ldap_lookups`, `ntappsec`, and `authorization` each accept `none` (inspected, nothing found) or `unknown`
(not inspected) as the whole value.
There is no separate accounting record.
The [phase gate](data-phase-gate.md#phase-gate) requires a value for every repository with `will_migrate: true`.
The records are [description](#repository-description), [dependencies](#repository-dependencies),
[runtime behavior](#repository-runtime-behavior), [vulnerability scan](#repository-vulnerability-scan),
[data coupling](#repository-data-coupling), [config behavior](#repository-config-behavior),
[config records](#repository-config-records), [capabilities](#repository-capabilities),
[LDAP lookups](#repository-ldap-lookups),
[NTAppSec](#repository-ntappsec) and [authorization](#repository-authorization).

### Repository Description

Example:
```yaml
repositories:
  reponame1:
    description:
      type: app_service
      runtime: Java 8
      framework: Spring Boot 3.2
      summary: This is an app service.
```

A record from the description inventory investigation (`skills/investigation`) during discovery.
Its purpose is to provide a high-level summary of the repository.

Runtime behavior records logging, probe, shutdown, and local filesystem behavior;
how config is loaded is in [config behavior](#repository-config-behavior)
and the config records are in [config records](#repository-config-records), not in `summary`.

<!-- rp-schema:fields Description -->
<!-- rumdl-disable MD013 -->
<a id="description"></a>

- **type:** Classification of the repository, such as `app_service`, `infrastructure`, `library`, or `configuration`. May be `unknown`. Optional.
- **runtime:** Java/Typescript/Python/etc. and the targeted version, if applicable. Optional.
- **framework:** Spring Boot/Django/React/etc. and the targeted version, if applicable. Optional.
- **summary:** Short description of the repository's use. Highlights anything that could impact deploying in the cloud, including libraries dedicated to running in PCF. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

### Repository Runtime Behavior

Example:
```yaml
repositories:
  reponame1:
    runtime_behavior:
      logging_destination: stdout
      liveness_probe:
        port: 443
        path: /health
      readiness_probe: absent
      startup_probe: absent
      graceful_shutdown: unknown
      local_filesystem_state: false
      is_container_ready: false
```

A record from doing a "runtime behavior" investigation pass during discovery.
It answers, in structured form, the cloud-readiness questions that `description.summary` otherwise covers only
as free text.
A field accepts `unknown` only where the list below says so.

<!-- rp-schema:fields RuntimeBehavior -->
<!-- rumdl-disable MD013 -->
<a id="runtimebehavior"></a>

- **logging_destination:** Where logs are written. One of `stdout`, `file`, `both`, `other`. May be `unknown`. Optional.
- **liveness_probe:** The liveness endpoint or equivalent evident in source: a record with `port` and `path`, or `absent`. One of `absent`. May be `unknown`. Optional. See [`ProbeEndpoint`](data-current-state.md#probeendpoint).
- **readiness_probe:** The readiness endpoint or equivalent evident in source: a record with `port` and `path`, or `absent`. One of `absent`. May be `unknown`. Optional. See [`ProbeEndpoint`](data-current-state.md#probeendpoint).
- **startup_probe:** The startup endpoint or equivalent evident in source: a record with `port` and `path`, or `absent`. One of `absent`. May be `unknown`. Optional. See [`ProbeEndpoint`](data-current-state.md#probeendpoint).
- **graceful_shutdown:** Whether the application handles shutdown signals and drains work. One of `handled`, `not_handled`. May be `unknown`. Optional.
- **local_filesystem_state:** Whether the application relies on local filesystem state that would not survive a restart or reschedule. May be `unknown`. Optional.
- **is_container_ready:** Whether there is a Dockerfile, if applicable. One of `not_applicable`. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields ProbeEndpoint -->
<!-- rumdl-disable MD013 -->
<a id="probeendpoint"></a>

- **port:** Port the probe listens on.
- **path:** Path of the probe endpoint.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

### Repository Vulnerability Scan

Example:
```yaml
repositories:
  reponame1:
    vulnerability_scan:
      critical: 0
      high: 2
      medium: 5
      low: 11
```

Vulnerability scanning is not performed by discovery.
Discovery records the findings shown in the scan report provided as evidence.

The value is a record of finding counts by severity, or `unknown` if no scan report has been provided.

<!-- rp-schema:fields VulnerabilityCounts -->
<!-- rumdl-disable MD013 -->
<a id="vulnerabilitycounts"></a>

- **critical:** Count of critical findings.
- **high:** Count of high findings.
- **medium:** Count of medium findings.
- **low:** Count of low findings.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

### Repository Dependencies

Example:
```yaml
repositories:
  reponame1:
    dependencies:
      org.projectlombok:lombok: "1.18.22"
```

A mapping of dependency name to version, showing all dependencies this repo requires.
The dependency inventory, `skills/investigation`, produces it.

### Repository Data Coupling

Example when no coupling is found:
```yaml
repositories:
  reponame1:
    data_coupling:
      summary: No DB access points were found via cgc for repository/JPA/JDBC/DataSource/EntityManager patterns in this module.
      checked_files:
        - path/to/the/Application.java
```

Example when coupling is found:
```yaml
repositories:
  reponame2:
    data_coupling:
      notable_observations:
        - "`ExampleRepository` is the most used Repository"
      configuration: Datasources are declared in `application.yml`.
      db_entry_points:
        - path/to/the/dao/repository/ExampleRepository.java
      other_db_use:
        - description: Datasource config
          file: path/to/the/dao/DataSourceConfig.java
      discovery_methodology:
        - cgc searches were run for `Repository`, `JpaRepository`, `CrudRepository`, `JdbcTemplate`, `EntityManager`, `spring.datasource`, `spring.jpa`, `@Entity`, `@repository`
        - Importer paths for specific repositories were derived with `cgc analyze deps <fully.qualified.Repository>`
```

A record from doing a "database coupling" investigation pass during discovery.
Its purpose is to provide detailed evidence for database coupling in code and configuration.
The record has two forms.
The first shows no database coupling.
The second describes where database coupling was found.

The no-coupling form has `summary` and `checked_files`.
The other form has the remaining fields.

<!-- rp-schema:fields DataCoupling -->
<!-- rumdl-disable MD013 -->
<a id="datacoupling"></a>

- **summary:** No coupling form: that nothing was found and how it was looked for. Optional.
- **checked_files:** No coupling form: the files checked. Optional.
- **notable_observations:** Coupling form: observations that would make migrating easier or more difficult, including dialect-specific constructs and Flyway/Liquibase migration artifacts. Optional.
- **configuration:** Coupling form: a summary of configuration discoveries. Optional.
- **db_entry_points:** Coupling form: files that access a database. Optional.
- **other_db_use:** Coupling form: other ways code or configuration access a database. Optional. See [`OtherDbUse`](data-current-state.md#otherdbuse).
- **discovery_methodology:** Coupling form: descriptions of how the discoveries were found. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields OtherDbUse -->
<!-- rumdl-disable MD013 -->
<a id="otherdbuse"></a>

- **description:** What the access is.
- **file:** File containing the access.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

### Repository Config Behavior

Example:
```yaml
repositories:
  reponame1:
    config_behavior:
      bootstrap: Spring Boot reads application.yml, then PCF service bindings through java-cfenv.
      profile_resolution: SPRING_PROFILES_ACTIVE is set in the PCF manifest.
      precedence:
        - vcap_services
        - env_var
        - application-{profile}.yml
        - application.yml
      refresh: restart
      defaults: Defaults for log-level and pool size are in application.yml.
      missing_required: fail_fast
      sources:
        - source: vcap_services
          description: Reads the tst-orders-db binding in DataSourceConfig.
```

A record from doing a "config behavior" investigation pass during discovery.
It describes how the repository loads configuration,
so a reviewer can build a mental model of the loading chain before deciding on individual items.
Every field accepts `unknown`.

<!-- rp-schema:fields ConfigBehavior -->
<!-- rumdl-disable MD013 -->
<a id="configbehavior"></a>

- **sources:** PCF-specific ways the code obtains configuration, which must be replaced on the target platform. Each item found should have a matching config record. One of `none`. May be `unknown`. Optional. See [`ConfigSource`](data-current-state.md#configsource).
- **bootstrap:** How configuration is loaded at startup. May be `unknown`. Optional.
- **profile_resolution:** How the active profile is chosen. May be `unknown`. Optional.
- **precedence:** Ordered list of sources, highest priority first. May be `unknown`. Optional.
- **refresh:** How configuration changes take effect. One of `none`, `restart`, `dynamic`. May be `unknown`. Optional.
- **defaults:** Whether and where in-code or packaged defaults exist. May be `unknown`. Optional.
- **missing_required:** What happens when a required setting is absent. One of `fail_fast`, `silent_default`. May be `unknown`. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields ConfigSource -->
<!-- rumdl-disable MD013 -->
<a id="configsource"></a>

- **source:** Kind of PCF configuration source. One of `vcap_services`, `vcap_application`, `cf_env_library`, `other`.
- **description:** What the code reads from the source.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

### Repository Config Records

Example:
```yaml
repositories:
  reponame1:
    config_items:
      - name: db-password
        kind: service_binding
        location: VCAP_SERVICES/tst-orders-db/credentials/password
        access: property_injection
        consumers:
          - file: src/main/java/example/DataSourceConfig.java
            capability: data_access
        is_secret: true
        environments: [DEV, UAT, PROD]
        profiles: [prod]
        data_store: tst-orders
        binding:
          service: tst-orders-db
          is_user_provided: true
      - name: log-level
        kind: file
        location: src/main/resources/application.yml
        locations:
          PROD: src/main/resources/application-prod.yml
        access: property_injection
        is_secret: false
        environments: [DEV, UAT, PROD]
```

Where runtime configuration and secrets come from today,
found by the [configuration inventory investigation](../skills/investigation/inventory-configuration.md).
A record is identified by the repository and `name`, and it covers every environment and profile where the item is used.
On the target platform configuration comes only from Helm values, App Config, and Key Vault,
so a field a service binding exposes is recorded as its own item.

<!-- rp-schema:fields ConfigItem -->
<!-- rumdl-disable MD013 -->
<a id="configitem"></a>

- **name:** Name of the item. A config decision refers to it with the repository name.
- **kind:** Kind of source. When several sources define the key, the one in effect under config behavior `precedence`. A repository may mix kinds, so `config_server` identifies each key its config server serves. One of `env_var`, `file`, `config_server`, `vault`, `cyberark`, `service_binding`, `other`. May be `unknown`.
- **location:** Where the item is read from today, such as the environment variable name, file path, or vault path. Never the value. May be `unknown`.
- **locations:** Map of environment name to `location`, only when it differs by environment. Optional.
- **access:** How the code consumes the item. One of `env_var`, `property_injection`, `file_read`, `sdk_call`, `service_binding`. May be `unknown`.
- **consumers:** Records tracing the item to the code that consumes it and the capability that code provides. A key is suggested for removal in a config decision only when it has at least one consumer and every consumer has a capability that is retiring; a consumer with no capability blocks the suggestion. Optional. See [`CodeConsumer`](data-current-state.md#codeconsumer).
- **is_secret:** What the investigation observed. The human ruling is the `destination` in a decision. May be `unknown`.
- **environments:** Names in `current_state.environments` where the item is used.
- **profiles:** Profile names the item is defined in. Optional.
- **data_store:** Name of the data store this item provides a connection or credentials for. When the data store differs by environment, a map of environment name to data store name, each matching that data store's `hosting.environment`. Optional.
- **binding:** Binding details, only when `kind` is `service_binding`. Optional. See [`Binding`](data-current-state.md#binding).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields CodeConsumer -->
<!-- rumdl-disable MD013 -->
<a id="codeconsumer"></a>

- **file:** The code that consumes the item or provides or relies on the capability.
- **capability:** Id of the capability that code provides. Traces each consumer to its capability. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Binding -->
<!-- rumdl-disable MD013 -->
<a id="binding"></a>

- **service:** The bound service name.
- **is_user_provided:** `true` for a user-provided service, which holds credentials registered by hand rather than a managed service.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

### Repository Capabilities

Example:
```yaml
repositories:
  reponame1:
    capabilities:
      - capability: security
        mechanisms: [ntappsec, oes]
        consumers:
          - file: src/main/java/example/SecurityConfig.java
      - capability: directory_lookup
        mechanisms: [ldap]
        consumers:
          - file: src/main/java/example/UserService.java
```

The capabilities present and active in the repository (ADR 0022).
A capability is what the code does, never the mechanism that does it.
Each capability investigation (`skills/investigation`) writes `data/<tla>/evidence/capability-<id-with-dashes>.md`,
and discovery copies an entry here only when that evidence says it is `present` and `active`.
An absent or inactive capability is not listed.
Each listed capability raises one [`capability_disposition`](../reference/decisions.yaml) item for the TLA.

<!-- rp-schema:fields Capability -->
<!-- rumdl-disable MD013 -->
<a id="capability"></a>

- **capability:** A capability id from `reference/capabilities.yaml`.
- **mechanisms:** The mechanisms the code uses today, each from the capability's `detects` in the catalog.
- **consumers:** Records with `file`: the code that provides or relies on the capability. See [`CodeConsumer`](data-current-state.md#codeconsumer).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

[Adding a capability](adding-a-capability.md) is a catalog change.

The capability ids are the ids in [`reference/capabilities.yaml`](../reference/capabilities.yaml):

<!-- rp-schema:catalog capabilities -->
- `security` (NTAppSec, OES, token authentication, mTLS, service-to-service authentication,
  principal attributes and emulation, policy caching, browser and session protections, HTTP and JSON/XML validation).
- `directory_lookup`.
- `data_access`.
- `edge_routing` (Zuul 1, PCF route services).
- `service_discovery` (Eureka client, Ribbon).
- `configuration_loading` (Config Server client, VCAP_SERVICES, PCF user-provided services, Spring Cloud Connectors,
  Conjur).
- `resilience` (Hystrix, Spring Retry).
- `application_logging`.
- `health_reporting`.
- `messaging`.
- `schema_migration`.
<!-- /rp-schema -->

[LDAP lookups](#repository-ldap-lookups) and [authorization](#repository-authorization) are the detail records
for the matching capabilities.

### Repository LDAP Lookups

Example:
```yaml
repositories:
  reponame1:
    ldap_lookups:
      - name: find-user-by-sam
        entrypoint: UserService.findUser
        caller: OrderController
        purpose: Resolve display name and email for an order owner
        search_key: sAMAccountName
        filter: "(&(objectClass=user)(sAMAccountName={id}))"
        scope: subtree
        base_dn: OU=Users,DC=example,DC=com
        bind_identity: svc-tst-ldap
        config_source: ldap-url
        subject: supplied_id
        authorization_check: none
        attributes_requested: [displayName, mail, department]
        attributes_consumed: [displayName, mail]
        result_limit: 1
        reads_past_first_page: false
        ordering: none
        paging: none
        input_handling: Escapes filter characters before searching.
        outcomes:
          match: Returns the user.
          no_match: Throws UserNotFound.
          multiple: Uses the first result.
          truncated: unknown
          missing_attributes: Returns null fields.
          failure: Propagates the exception.
        tests: [src/test/java/example/UserServiceTest.java]
        consumers:
          - file: src/main/java/example/UserService.java
            capability: directory_lookup
```

One record per directory lookup the repository makes, found by an "LDAP lookup" investigation pass.
A lookup is the contract the target replacement must preserve.
A value is `none` for the whole list when the repository makes no lookups.
A field accepts `unknown` only where the list below says so.

<!-- rp-schema:fields LdapLookup -->
<!-- rumdl-disable MD013 -->
<a id="ldaplookup"></a>

- **name:** Name of the lookup. Unique within the repository.
- **entrypoint:** The method or endpoint that starts the lookup. May be `unknown`. Optional.
- **caller:** The code or service that calls it. May be `unknown`. Optional.
- **purpose:** Why the lookup is made. May be `unknown`. Optional.
- **search_key:** The attribute the search is keyed on. May be `unknown`. Optional.
- **filter:** The search filter. May be `unknown`. Optional.
- **scope:** The search scope. May be `unknown`. Optional.
- **base_dn:** The base DN. May be `unknown`. Optional.
- **bind_identity:** The name of the identity the lookup binds as. Never a credential. May be `unknown`. Optional.
- **config_source:** The name of the config record that supplies the connection settings. May be `unknown`. Optional.
- **subject:** Whose data is read. One of `current_user`, `supplied_id`, `both`. May be `unknown`. Optional.
- **authorization_check:** The authorization check made before or after the lookup, or `none`. May be `unknown`. Optional.
- **attributes_requested:** The attributes the query asks for. May be `unknown`. Optional.
- **attributes_consumed:** The attributes the code actually uses. May be `unknown`. Optional.
- **result_limit:** How the result set is bounded: the maximum results. May be `unknown`. Optional.
- **reads_past_first_page:** Whether the code reads past the first page of results. May be `unknown`. Optional.
- **ordering:** How the result set is ordered. May be `unknown`. Optional.
- **paging:** How the result set is paged. May be `unknown`. Optional.
- **input_handling:** How input is validated or escaped. May be `unknown`. Optional.
- **outcomes:** What the code does in each outcome. Optional. See [`Outcomes`](data-current-state.md#outcomes).
- **tests:** Test files that cover the lookup. May be `unknown`. Optional.
- **consumers:** Records with `file` and `capability`. Optional. See [`CodeConsumer`](data-current-state.md#codeconsumer).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Outcomes -->
<!-- rumdl-disable MD013 -->
<a id="outcomes"></a>

- **match:** What the code does when one entry matches. May be `unknown`. Optional.
- **no_match:** What the code does when nothing matches. May be `unknown`. Optional.
- **multiple:** What the code does when several entries match. May be `unknown`. Optional.
- **truncated:** What the code does when the result set is truncated. May be `unknown`. Optional.
- **missing_attributes:** What the code does when requested attributes are missing. May be `unknown`. Optional.
- **failure:** What the code does when the lookup fails. May be `unknown`. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

The LDAP decommission list (dependencies, keys, bindings, and code to remove) is derived from these records
and the config record `consumers`.
It is never stored.

### Repository NTAppSec

Example:
```yaml
repositories:
  reponame1:
    ntappsec: present
```

NTAppSec is a Java library, so use is identified from source code.
Whenever it is `present`, it is retired completely in the target state,
and the record says nothing about what replaces it.
The reason is always that it is unnecessary.

### Repository Authorization

Example:
```yaml
repositories:
  reponame1:
    authorization:
      resources:
        - resource: /orders/{id}
          actions:
            - action: DELETE
              effect: allow
              subjects: [order-admin]
              exemptions: []
              bypasses: []
              attribute_dependent: true
              representable_as_role: false
              enforcement_point: api
              check_level: method
              role_mapping: unknown
              profiles: [prod]
              tests: []
              caller_type: internal_user
```

The authorization rules the repository enforces or depends on, such as OES policy,
found by an "authorization" investigation pass.
A value is `none` when nothing is found.
The whole record may be `unknown` (not inspected).
Within it, a field accepts `unknown` only where the field lists below say so.

<!-- rp-schema:fields CurrentAuthorization -->
<!-- rumdl-disable MD013 -->
<a id="currentauthorization"></a>

- **oes_resource_url_map:** Records copied from the `oesResourceUrlMap` application property: each URL path and the OES authorization path it maps to. The one place authorization keeps a configuration value, because the `app_roles` decision type needs the OES paths. Optional. See [`UrlMapping`](data-current-state.md#urlmapping).
- **resources:** Resources and their rules. Evidence only. Optional. See [`AuthzResource`](data-current-state.md#authzresource).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields UrlMapping -->
<!-- rumdl-disable MD013 -->
<a id="urlmapping"></a>

- **path:** URL path.
- **oes_path:** The OES authorization path the URL maps to. Each distinct `oes_path` becomes an App Role.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields AuthzResource -->
<!-- rumdl-disable MD013 -->
<a id="authzresource"></a>

- **resource:** The protected resource.
- **actions:** Authorization rules on the resource. See [`AuthzAction`](data-current-state.md#authzaction).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields AuthzAction -->
<!-- rumdl-disable MD013 -->
<a id="authzaction"></a>

- **action:** The operation, such as an HTTP method or an OES action name. May be `unknown`.
- **effect:** Whether the rule allows or denies. One of `allow`, `deny`. May be `unknown`.
- **subjects:** Who the rule applies to, such as roles, groups, or users. May be `unknown`.
- **exemptions:** Subjects or conditions that skip the rule. May be `unknown`. Optional.
- **bypasses:** Subjects or conditions that skip the rule. May be `unknown`. Optional.
- **attribute_dependent:** Whether the decision depends on user or resource attributes. May be `unknown`. Optional.
- **representable_as_role:** Whether the rule can be expressed as an Entra role. May be `unknown`. Optional.
- **enforcement_point:** Where the rule is enforced. One of `gateway`, `api`. May be `unknown`. Optional.
- **check_level:** The level at which the check is made. One of `url_resource`, `method`, `calling_service`, `user_interface`. May be `unknown`. Optional.
- **role_mapping:** The role or group the subjects map to today, if any. May be `unknown`. Optional.
- **profiles:** Profiles in which the rule applies. May be `unknown`. Optional.
- **tests:** Test files that cover the rule. May be `unknown`. Optional.
- **caller_type:** The type of caller the rule applies to. One of `internal_user`, `service`, `external_user`. May be `unknown`. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

## Dependency Lifecycle

Example
```yaml
dependency_lifecycles:
  - name: org.projectlombok:lombok
    version: "1.18.22"
    repositories_affected:
      - reponame1
      - reponame2
    lifecycle: outdated
    target_version: "1.18.48"
```

An analysis of all the repository dependencies, their current lifecycle state, and current versions.
It builds on each repository's [dependency list](#repository-dependencies), and the dependency inventory produces both.
The analysis includes:

- Aggregating all the repositories that contain the unique dependency names and version combinations.
- Researching trusted sources for the current lifecycle of the version.
- Documenting the target version and evidence for each combination.

Dependencies can have multiple entries in the list based on differing version requirements in the repositories.

<!-- rp-schema:fields DependencyLifecycle -->
<!-- rumdl-disable MD013 -->
<a id="dependencylifecycle"></a>

- **name:** The name of the dependency.
- **version:** The pinned version from the repository dependency list.
- **repositories_affected:** Repository names impacted by this dependency.
- **lifecycle:** Current lifecycle state of the version. One of `end_of_life`, `end_of_support`, `outdated`, `current`. May be `unknown`.
- **target_version:** The latest supported version or the organization's targeted version. May be `unknown`.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

## Data Stores

Example:
```yaml
data_storage:
  - name: tst-orders
    category: relational
    engine: PostgreSQL
    engine_version: "12.4"
    hosting:
      provider: on-prem
      location: dbhost01.example.com:5433
      environment: PROD
    purpose: Order records
    owner: Database Services
    access:
      reponame1: read_write
      reponame2: read_only
    schema_migration: liquibase
```

Detailed information regarding the data stores used by the application.
Consumers link back to repositories by name; coupling evidence lives with each repository.

<!-- rp-schema:fields CurrentDataStore -->
<!-- rumdl-disable MD013 -->
<a id="currentdatastore"></a>

- **name:** Name of the data store.
- **category:** Type of data store. One of `relational`, `key_value`, `document`, `object`, `file`, `search`, `other`.
- **engine:** The data engine being used.
- **engine_version:** The version of the data engine. May be `unknown`.
- **hosting:** Where to access the database. See [`Hosting`](data-current-state.md#hosting).
- **purpose:** A brief description of what the data store is used for.
- **owner:** The team responsible for managing the data store.
- **access:** Map of repository name to data access pattern. One of `read_only`, `read_write`. May be `unknown`.
- **schema_migration:** How the schema is migrated, for example `liquibase` or `none`. May be `unknown`.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Hosting -->
<!-- rumdl-disable MD013 -->
<a id="hosting"></a>

- **provider:** Hosting provider.
- **location:** Host name or IP address, and port if non-default. May be `unknown`.
- **environment:** One of the names in `current_state.environments`. A data store that differs by environment is recorded as one data store record per environment.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

## Integrations

Example:
```yaml
integrations:
  - name: Nightly settlement file
    direction: outbound
    counterparty: Finance Reporting
    protocol: sftp
    repositories_affected:
      - reponame2
    destinations:
      DEV:
        ip: unknown
        host: sftp.finance.example.com
        ports:
          - 22
```

Inbound and outbound connections that the migration must preserve or re-route.

Repositories name hosts, not addresses.
Record the host name of each destination in `host`, and `ip: unknown` when nobody has given the address.
A destination needs a `host` or a known `ip`.
Discovery doesn't ask the network team for addresses.

Every inbound route is a record with `direction: inbound`.
Its `counterparty` is the caller, which is the repository name when the caller is one of the TLA's own repositories,
and its first `repositories_affected` entry is the target.
Only an inbound record whose `protocol` is `http`, `https` or `unknown` is a route; others, such as `sftp` or `mq`,
get no gateway mechanism.
Two records whose names give the same route key must have the same target, or the agent run fails.
Set `own_route: true` on traffic between the TLA's own repositories, or from its users to them,
such as browser to UI or UI to API.
`edge_routing` decides these routes, so the `integrations` Decision raises no item for them.
Don't set it on a call from another TLA, which is still asked about.
Only a route (`inbound`, with `http`, `https` or `unknown`) can have it.

The `capability_disposition.edge_routing` suggestion reads these records to choose a mechanism for each route:

| Route | Mechanism |
| --- | --- |
| Into a user interface (`description.type: web_frontend`) | `kubernetes_ingress` |
| Into an API that a user interface or another TLA calls | `central_apim` |
| Into an API that only the same TLA calls | `cluster_internal` |

<!-- rp-schema:fields CurrentIntegration -->
<!-- rumdl-disable MD013 -->
<a id="currentintegration"></a>

- **name:** Name of the integration.
- **direction:** Direction of the connection. One of `inbound`, `outbound`.
- **counterparty:** The system, team, or service on the other side.
- **protocol:** For example `https`, `jdbc`, `mq`, or `sftp`. May be `unknown`.
- **repositories_affected:** Repository names that use this integration.
- **destinations:** Per-environment map of `ip` and `ports`. See [`Destination`](data-decisions.md#destination).
- **own_route:** True for traffic between the TLA's own repositories, or from its users to them. `edge_routing` decides it, so the `integrations` Decision raises no item for it. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

## Runtime Profile

Example:
```yaml
runtime_profile:
  PROD:
    reponame1:
      instances: 4
      cpu: 2 vCPU
      memory: 4 GB
      disk_quota: 1 GB
      utilization: CPU typical 30%, peak 65%; memory typical 55%, peak 70%
      peak_load: unknown
      assumptions: Peak load was not measured.
      notes: Instances are spread across two data centers.
    reponame2:
      instances: 2
      cpu: 1 vCPU
      memory: 2 GB
```

Per-environment sizing and topology, used to size the target infrastructure.
It is always keyed by environment, then repository, even when the TLA has one deployable repository.

<!-- rp-schema:fields RuntimeProfile -->
<!-- rumdl-disable MD013 -->
<a id="runtimeprofile"></a>

- **instances:** Number of running instances.
- **cpu:** CPU allocation. May be `unknown`.
- **memory:** Memory allocation. May be `unknown`.
- **disk_quota:** Disk allocation. May be `unknown`. Optional.
- **utilization:** Observed CPU and memory use, such as typical and peak percentages. May be `unknown`. Optional.
- **peak_load:** Observed peak load, such as requests per second or batch volume. May be `unknown`. Optional.
- **assumptions:** Performance assumptions made when sizing and anything that was not measured. Optional.
- **notes:** Anything else notable about the environment. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

## Deployment

Example:
```yaml
deployment:
  PROD:
    reponame1:
      - app_name: my-app
        manifest_path: manifest-prod.yml
        normalized_from: [hosts, buildpack]
        buildpacks: [java_buildpack]
        stack: cflinuxfs4
        command: exec java -jar app.jar
        health_check:
          type: http
          http_endpoint: /health
          invocation_timeout: 10
          interval: 15
          timeout: 120
        readiness_health_check:
          type: http
          http_endpoint: /ready
        routes:
          - route: my-app.example.com/api
            protocol: http1
        processes:
          - type: worker
            health_check_type: process
            command: start-worker.sh
            instances: 2
            memory: 256M
        sidecars:
          - name: authenticator
            process_types: [web]
            command: ./run-authenticator
            memory: 800M
        metadata:
          labels: {tier: backend}
          annotations: {contact: team@example.com}
        config_refs: [log-level, db-binding]
```

The deployment facts declared for each environment,
found by the [deployment inventory](../skills/investigation/inventory-deployment.md).
They come from whichever source the deployment uses: a manifest, a build file or a workflow.
The record does not try to detect drift from the running app.
It is always keyed by environment, then repository, then a list of app records,
because one source can hold more than one application.
A repository with one app has a one-item list.

Only attributes the deployment source declares are recorded, after `vars-file` substitution.
An attribute it does not declare is absent,
and its PCF default lives in [`reference/pcf-to-k8s-mapping.yaml`](../reference/pcf-to-k8s-mapping.yaml).
Neither a record nor any of its fields accepts `unknown`.

<!-- rp-schema:fields DeploymentApp -->
<!-- rumdl-disable MD013 -->
<a id="deploymentapp"></a>

- **app_name:** The app name the deployment source declares.
- **manifest_path:** The path in the repository to the manifest, build file or workflow that the deployment uses. The `vars-file` path, if any, goes in the evidence file.
- **normalized_from:** Deprecated attributes (`host`, `hosts`, `domain`, `domains`, `no-hostname`, `buildpack`, top-level attributes, inheritance) that were rewritten into the current forms. Optional.
- **lifecycle:** App lifecycle, as declared. One of `buildpack`, `cnb`, `docker`. Optional.
- **buildpacks:** Buildpacks, as declared. Optional.
- **stack:** Stack, as declared. Optional.
- **command:** Start command, as declared. `null` means "use the buildpack start command".
- **path:** Path, as declared. Optional.
- **version:** Version, as declared. Optional.
- **docker:** Docker image and username. Never the password. Optional. See [`DockerSpec`](data-current-state.md#dockerspec).
- **health_check:** From the `health-check-*` attributes and `timeout`. Optional. See [`HealthCheck`](data-current-state.md#healthcheck).
- **readiness_health_check:** From the `readiness-health-check-*` attributes. Optional. See [`HealthCheck`](data-current-state.md#healthcheck).
- **routes:** Routes declared for the app. Optional. See [`Route`](data-current-state.md#route).
- **no_route:** When declared. Optional.
- **random_route:** When declared. Optional.
- **processes:** Process records. App-level `instances`, `memory`, and `disk_quota` are recorded in `runtime_profile` only, not here. Optional. See [`Process`](data-current-state.md#process).
- **sidecars:** Sidecars declared for the app. Optional. See [`Sidecar`](data-current-state.md#sidecar).
- **features:** Map of feature name to boolean, as declared. Optional.
- **metadata:** Labels and annotations, as declared. Optional. See [`Metadata`](data-current-state.md#metadata).
- **log_rate_limit_per_second:** As declared. Optional.
- **config_refs:** Names of the config records that came from this app's `env` and `services`. Values and binding details stay in `config_items`; this record never copies manifest `env` or `services`. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields DockerSpec -->
<!-- rumdl-disable MD013 -->
<a id="dockerspec"></a>

- **image:** The Docker image.
- **username:** Registry username. Never the password. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields HealthCheck -->
<!-- rumdl-disable MD013 -->
<a id="healthcheck"></a>

- **http_endpoint:** Endpoint the health check calls. Optional.
- **invocation_timeout:** Invocation timeout, as declared. Optional.
- **interval:** Interval between checks, as declared. Optional.
- **timeout:** Timeout, as declared. Optional.
- **type:** Health check type. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Route -->
<!-- rumdl-disable MD013 -->
<a id="route"></a>

- **route:** The route.
- **protocol:** Route protocol. Optional.
- **options:** Route options: `loadbalancing`, `hash_header`, `hash_balance`. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Process -->
<!-- rumdl-disable MD013 -->
<a id="process"></a>

- **http_endpoint:** Endpoint the health check calls. Optional.
- **invocation_timeout:** Invocation timeout, as declared. Optional.
- **interval:** Interval between checks, as declared. Optional.
- **timeout:** Timeout, as declared. Optional.
- **type:** The PCF process type, such as `web` or `worker`.
- **health_check_type:** Health check type. Optional.
- **command:** Process start command.
- **instances:** Instances, when declared on the process. Optional.
- **memory:** Memory, when declared on the process. Optional.
- **disk_quota:** Disk quota, when declared on the process. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Sidecar -->
<!-- rumdl-disable MD013 -->
<a id="sidecar"></a>

- **name:** Sidecar name.
- **process_types:** Process types the sidecar attaches to.
- **command:** Sidecar start command.
- **memory:** Sidecar memory. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Metadata -->
<!-- rumdl-disable MD013 -->
<a id="metadata"></a>

- **labels:** Labels, as declared. Optional.
- **annotations:** Annotations, as declared. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->
