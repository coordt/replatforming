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

- **repositories:** A map of application repository names to repository information records resulting from deep
  investigations into each repository.
  See [Repositories](#repositories).
- **dependency_lifecycles:** An analysis of all the repository dependencies, their current lifecycle state,
  and current versions.
  It is a list of [dependency lifecycle](#dependency-lifecycle) records.
- **data_storage:** A list of [data store](#data-stores) records.
- **integrations:** A list of [integration](#integrations) records.
- **environments:** A list of the current environments used by the app.
  For example, `DEV`, `UAT`, `PROD`.
- **runtime_profile:** A map of an environment name to a map of repository name to a [runtime profile](#runtime-profile)
  record.
- **deployment:** A map of an environment name to a map of repository name to a list of [deployment](#deployment) app
  records, read from the PCF app manifests.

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

- **url:** The URL to the repository
- **description:** A [repository description](#repository-description) record.
- **dependencies:** A [repository dependencies](#repository-dependencies) mapping.
- **runtime_behavior:** A [repository runtime behavior](#repository-runtime-behavior) record.
- **vulnerability_scan:** A [repository vulnerability scan](#repository-vulnerability-scan) value.
- **data_coupling:** A [repository data coupling](#repository-data-coupling) record.
- **config_behavior:** A [repository config behavior](#repository-config-behavior) record.
- **config_items:** A list of [repository config records](#repository-config-records).
- **capabilities:** A list of [repository capabilities](#repository-capabilities).
- **ldap_lookups:** The [LDAP lookups](#repository-ldap-lookups) the repository makes, or `none` or `unknown`.
- **ntappsec:** Whether the repository uses the [NTAppSec](#repository-ntappsec) library.
- **authorization:** The [authorization](#repository-authorization) rules the repository enforces or depends on,
  or `none` or `unknown`.

`ldap_lookups`, `ntappsec`, and `authorization` each accept `none` (inspected, nothing found) or `unknown`
(not inspected) as the whole value.
There is no separate accounting record.
The [phase gate](data-phase-gate.md#phase-gate) requires a value for every repository with `will_migrate: true`.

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

A record from the description inventory investigation (`investigation/inventory-description.md`) during discovery.
Its purpose is to provide a high-level summary of the repository.

- **type:** The classification of this repository, such as `app_service`, `infrastructure`, `library`,
  or `configuration`.
  If uncertain, use `unknown`.
- **runtime:** Java/Typescript/Python/etc. and the targeted version, if applicable.
- **framework:** Spring Boot/Django/React/etc. and the targeted version, if applicable.
- **summary:** A short description of the repository's use.
  Highlight anything that could impact deploying in the cloud, including libraries dedicated to running in PCF.
  Runtime behavior records logging, probe, shutdown, and local filesystem behavior;
  how config is loaded is in [config behavior](#repository-config-behavior)
  and the config records are in [config records](#repository-config-records), not here.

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
Every field accepts `unknown`.

- **logging_destination:** Where logs are written: `stdout`, `file`, `both`, `other`, or `unknown`.
- **liveness_probe:** The liveness endpoint or equivalent is evident in source.
  If it is present, it should be a record with `port` and `path` fields.
  Otherwise, use  `absent` or `unknown`.
- **readiness_probe:** The readiness endpoint or equivalent is evident in source.
  If it is present, it should be a record with `port` and `path` fields.
  Otherwise, use  `absent` or `unknown`.
- **startup_probe:** The startup endpoint or equivalent is evident in the source.
  If it is present, it should be a record with `port` and `path` fields.
  Otherwise, use  `absent` or `unknown`.
- **graceful_shutdown:** Whether the application handles shutdown signals and drains work: `handled`, `not_handled`,
  or `unknown`.
- **local_filesystem_state:** Whether the application relies on local filesystem state that would not survive a restart
  or reschedule: `true`, `false`, or `unknown`.
- **is_container_ready:** Is there a Dockerfile, if applicable?
  Use `true`, `false`, or `not_applicable`.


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

The value is a record of finding counts by severity
(`critical`, `high`, `medium`, `low`), or `unknown` if no scan report has been provided.

### Repository Dependencies

Example:
```yaml
repositories:
  reponame1:
    dependencies:
      lombok: "1.18.22"
```

A mapping of dependency name to value from doing a "dependency" investigation pass during discovery.
It shows all dependencies this repo requires and their versions.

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
      configuration:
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

#### No database coupling found

- **summary:** A summary that nothing was found and how you looked.
- **checked_files:** A list of the files checked.

#### Database coupling found

- **notable_observations:** A list of observations that would make migrating this easier or more difficult.
  Include any dialect-specific constructs and Flyway/Liquibase migration artifacts.
- **configuration:** A summary of configuration discoveries.
- **db_entry_points:** A list of files that access a database.
- **other_db_use:** A list of `description` and `file` records describing other ways code
  or configuration access a database.
- **discovery_methodology:** A list of descriptions of how the above discoveries were found.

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

- **sources:** PCF-specific ways the code obtains configuration, which must be replaced on the target platform.
  Use `none`, `unknown`, or a list of records with a `source`
  (`vcap_services`, `vcap_application`, `cf_env_library`, or `other`) and a `description`.
  Each item found here should have a matching [config record](#repository-config-records).
- **bootstrap:** How configuration is loaded at startup.
- **profile_resolution:** How the active profile is chosen.
- **precedence:** An ordered list of sources, highest priority first.
- **refresh:** `none`, `restart`, `dynamic`, or `unknown`.
- **defaults:** Whether and where in-code or packaged defaults exist.
- **missing_required:** What happens when a required setting is absent: `fail_fast`, `silent_default`, or `unknown`.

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

Where runtime configuration and secrets come from today, found by a "config items" investigation pass.
A record is identified by the repository and `name`, and it covers every environment and profile where the item is used.
On the target platform configuration comes only from Helm values, App Config, and Key Vault,
so a field a service binding exposes is recorded as its own item.

- **name:** Name of the item.
  A [config decision](../reference/decisions.yaml) refers to it with the repository name.
- **kind:** `env_var`, `file`, `config_server`, `vault`, `cyberark`, `service_binding`, `other`, or `unknown`.
  When several sources define the key,
  `kind` is the one in effect under [config behavior](#repository-config-behavior) `precedence`.
  A repository may mix kinds, so `config_server` identifies each key its config server serves.
- **location:** Where the item is read from today, such as the environment variable name, file path, or vault path,
  or `unknown`.
  Never the value.
- **locations:** Optional map of environment name to `location`, only when it differs by environment.
- **access:** How the code consumes it: `env_var`, `property_injection`, `file_read`, `sdk_call`, `service_binding`,
  or `unknown`.
- **consumers:** Optional list of records with `file` (the code that consumes the item) and `capability`
  (the id of the [capability](#repository-capabilities) that code provides).
  This is the trace from each key to its consumers and from each consumer to its capability.
  A key whose only consumers belong to capabilities decided `retire` is suggested
  for removal in a [config decision](../reference/decisions.yaml).
- **is_secret:** `true`, `false`, or `unknown`.
  This is what the investigation observed.
  The human ruling is the `destination` in a [decision](../reference/decisions.yaml).
- **environments:** A list of names in `current_state.environments` where the item is used.
- **profiles:** Optional list of profile names the item is defined in.
  See [Environments and profiles](data-conventions.md#environments-and-profiles).
- **data_store:** Optional name of the [data store](#data-stores) this item provides a connection or credentials for.
  When the data store differs by environment, a map of environment name to data store name,
  each matching that data store's `hosting.environment`.
- **binding:** Only when `kind` is `service_binding`.
  A record with `service` (the bound service name) and `is_user_provided`
  (`true` for a user-provided service, which holds credentials registered by hand rather than a managed service).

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
Each capability investigation (`investigation/capability-<id>.md`) writes `data/<tla>/evidence/capability-<id>.md`,
and discovery copies an entry here only when that evidence says it is `present` and `active`.
An absent or inactive capability is not listed.
Each listed capability raises one [`capability_disposition`](../reference/decisions.yaml) item for the TLA.

- **capability:** An id from [`reference/capabilities.yaml`](../reference/capabilities.yaml): one of the following.
  [Adding a capability](adding-a-capability.md) is a catalog change.

  <!-- rp-schema:catalog capabilities -->
  - `security` (NTAppSec, OES, token authentication, mTLS, service-to-service authentication,
    principal attributes and emulation, policy caching, browser and session protections, HTTP and JSON/XML validation).
  - `directory_lookup`.
  - `data_access`.
  - `edge_routing` (Zuul 1, PCF route services).
  - `service_discovery` (Eureka client, Ribbon).
  - `configuration_loading` (Config Server client, VCAP_SERVICES, PCF user-provided services, Spring Cloud Connectors).
  - `resilience` (Hystrix).
  - `application_logging`.
  - `health_reporting`.
  - `messaging`.
  - `schema_migration`.
  <!-- /rp-schema -->

- **mechanisms:** The mechanisms the code uses today, at least one, each from the capability's `detects` in the catalog.
- **consumers:** A list of records with `file`, the code that provides or relies on the capability.
  At least one.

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
Every field accepts `unknown`.

- **name:** Name of the lookup.
  Unique within the repository.
- **entrypoint:** The method or endpoint that starts the lookup.
- **caller:** The code or service that calls it.
- **purpose:** Why the lookup is made.
- **search_key:** The attribute the search is keyed on.
- **filter, scope, base_dn:** The search filter, scope, and base DN.
- **bind_identity:** The name of the identity the lookup binds as.
  Never a credential.
- **config_source:** The name of the [config record](#repository-config-records) that supplies the connection settings.
- **subject:** Whose data is read: `current_user`, `supplied_id`, or `both`.
- **authorization_check:** The authorization check made before or after the lookup, or `none`.
- **attributes_requested, attributes_consumed:** The attributes the query asks for and the ones the code actually uses.
- **result_limit, reads_past_first_page, ordering, paging:** How the result set is bounded and read.
- **input_handling:** How input is validated or escaped.
- **outcomes:** A map with `match`, `no_match`, `multiple`, `truncated`, `missing_attributes`, and `failure`,
  each a description of what the code does.
- **tests:** Test files that cover the lookup.
- **consumers:** Records with `file` and `capability`, as in [config records](#repository-config-records).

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

The value is one of:

- `present`: the findings confirm use in source code.
  A document or a source default alone never qualifies.
- `none`: the repository was inspected and the library is not used.
- `unknown`: not inspected, or documented but not confirmed in source.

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
Every field accepts `unknown`.

- **oes_resource_url_map:** A list of `{path, oes_path}` records,
  copied from the `oesResourceUrlMap` application property: each URL path and the OES authorization path it maps to.
  It is the one place authorization keeps a configuration value,
  because the `authorization` decision needs the OES paths and cannot derive them otherwise.
  Each distinct `oes_path` becomes an App Role.
- **resources:** A list of records with `resource` and `actions`.
  Evidence only.
- **actions:** A list of records with these fields:
  - **action:** The operation, such as an HTTP method or an OES action name.
  - **effect:** `allow` or `deny`.
  - **subjects:** Who the rule applies to, such as roles, groups, or users.
  - **exemptions, bypasses:** Subjects or conditions that skip the rule.
  - **attribute_dependent:** Whether the decision depends on user or resource attributes.
  - **representable_as_role:** `true`, `false`, or `unknown`.
    Whether the rule can be expressed as an Entra role.
  - **enforcement_point:** `gateway` or `api`.
  - **check_level:** `url_resource`, `method`, `calling_service`, or `user_interface`.
  - **role_mapping:** The role or group the subjects map to today, if any.
  - **profiles:** Profiles in which the rule applies.
    See [Environments and profiles](data-conventions.md#environments-and-profiles).
  - **tests:** Test files that cover the rule.
  - **caller_type:** `internal_user`, `service`, or `external_user`.

## Dependency Lifecycle

Example
```yaml
dependency_lifecycles:
  - name: lombok
    version: "1.18.22"
    repositories_affected:
      - reponame1
      - reponame2
    lifecycle: outdated
    target_version: "1.18.48"
```

An analysis of all the repository dependencies, their current lifecycle state, and current versions.
The analysis includes:

- Aggregating all the repositories that contain the unique dependency names and version combinations.
- Researching trusted sources for the current lifecycle of the version.
- Documenting the target version and evidence for each combination.

Dependencies can have multiple entries in the list based on differing version requirements in the repositories.

- **name:** The name of the dependency.
- **version:** The pinned version from the repository dependency list.
- **repositories_affected:** A list of repository names that are impacted by this dependency.
- **lifecycle:** `end_of_life`, `end_of_support`, `outdated`, `current`, or `unknown`. 
- **target_version:** Either the latest supported version, the organization's targeted version, or `unknown`. 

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

- **name:** Name of the data store.
- **category:** Type of data store: `relational`, `key_value`, `document`, `object`, `file`, `search`, `other`.
- **engine:** The data engine being used.
  For example, Oracle, PostgreSQL, MSSQL.
- **engine_version:** The version of the data engine or `unknown`.
- **hosting:** A record with `provider`, `location`, and `environment` describing where to access the database.
  `location` is the host name or IP address (and port, if non-default), or `unknown`.
  `environment` is one of the names in `current_state.environments`.
  A data store that differs by environment, such as separate DEV, UAT, and PROD servers,
  is recorded as one data store record per environment, each with its own `hosting.environment`.
- **purpose:** A brief description of what the data store is used for.
- **owner:** The team responsible for managing the data store.
- **access:** A map of repository names to data access patterns (`read_only`, `read_write`, or `unknown`).
- **schema_migration:** Information about how the schema is migrated, for example `liquibase`, `none`, or `unknown`.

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
        ip: 192.168.1.1
        ports:
          - 22
```

Inbound and outbound connections that the migration must preserve or re-route.

- **name:** Name of the integration.
- **direction:** `inbound` or `outbound`.
- **counterparty:** The system, team, or service on the other side.
- **protocol:** For example, `https`, `jdbc`, `mq`, `sftp`, or `unknown`.
- **repositories_affected:** A list of repository names that use this integration.
- **destinations:** A per-environment map of `ip` and `ports`.

## Runtime Profile

Example:
```yaml
runtime_profile:
  PROD:
    reponame1:
      instances: 4
      cpu: 2 vCPU
      memory: 4 GB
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

- **instances:** Number of running instances.
- **cpu:** CPU allocation, or `unknown`.
- **memory:** Memory allocation, or `unknown`.
- **utilization:** Observed CPU and memory use, such as typical and peak percentages, or `unknown`.
- **peak_load:** Observed peak load, such as requests per second or batch volume, or `unknown`.
- **assumptions:** Performance assumptions made when sizing and anything that was not measured.
- **notes:** Anything else notable about the environment.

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

The deployment facts the PCF manifests declare for each environment, found by reading the manifest files.
The manifests are the only source; the record does not try to detect drift from the running app.
It is always keyed by environment, then repository, then a list of app records,
because a manifest can hold more than one application.
A repository with one app has a one-item list.

Only attributes the manifest declares are recorded, after `vars-file` substitution.
An attribute the manifest does not declare is absent,
and its PCF default lives in [`reference/pcf-to-k8s-mapping.yaml`](../reference/pcf-to-k8s-mapping.yaml).
The `unknown` convention applies to a whole record only when the manifest could not be found.

- **app_name:** The `name` in the manifest.
- **manifest_path:** The path to the manifest in the repository.
  The `vars-file` path, if any, goes in the evidence file.
- **normalized_from:** Optional list of deprecated attributes
  (`host`, `hosts`, `domain`, `domains`, `no-hostname`, `buildpack`, top-level attributes, inheritance)
  that were rewritten into the current forms below.
- **lifecycle:** `buildpack`, `cnb`, or `docker`.
- **buildpacks, stack, command, path, version:** As declared.
  `command` may be `null`, meaning "use the buildpack start command".
- **docker:** `image` and `username`.
  Never the password.
- **health_check:** `type`, `http_endpoint`, `invocation_timeout`, `interval`, and `timeout`,
  from the `health-check-*` attributes and `timeout`.
- **readiness_health_check:** `type`, `http_endpoint`, `invocation_timeout`, and `interval`,
  from the `readiness-health-check-*` attributes.
- **routes:** A list of `route`, optional `protocol`, and optional `options`
  (`loadbalancing`, `hash_header`, `hash_balance`).
  Also `no_route` and `random_route` when declared.
  Route hostnames are metadata, not configuration values.
- **processes:** A list of process records with `type`, `command`, the same health check fields as above, `timeout`,
  and any of `instances`, `memory`, `disk_quota` declared on the process.
  App-level `instances`, `memory`, and `disk_quota` are recorded in [`runtime_profile`](#runtime-profile) only,
  not here.
- **sidecars:** A list of `name`, `process_types`, `command`, and optional `memory`.
- **features:** A map of feature name to boolean, as declared.
- **metadata:** `labels` and `annotations`, as declared.
- **log_rate_limit_per_second:** As declared.
- **config_refs:** Names of the [config records](#repository-config-records) that came from this app's `env`
  and `services`.
  The values and the binding details stay in `config_items`; this record never copies manifest `env` or `services`.
