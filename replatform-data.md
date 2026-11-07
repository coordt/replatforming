# Replatform discovery data model proposal

This document proposes the canonical model for replatforming on-prem applications to Azure.

## Evidence-First Architecture

The core principle is that all migration decisions must be evidence-based.

- Evidence is gathered first and stored in `evidence/`.
- Structured data is extracted from that evidence.
- Decisions evolve the target state from that data.
- Rendered summaries are views of this data.

This information is stored per TLA in the following files under `data/<tla>/`:

| File | Contents |
| --- | --- |
| `tla_info.yaml` | Metadata about the TLA that can be derived from existing static sources such as ServiceNow and a Solution Design Document. It also holds the target regions and networks those sources name. See [TLA Info](#tla-info) |
| `current_state.yaml` | Data found from deep dives on the existing infrastructure and code. It should provide a comprehensive description of the current state, including hints on where replatforming work is required. See [Current State](#current-state) |
| `target_state.yaml` | Data representing the desired target state when the replatforming is complete. Fully computed, never edited by hand. See [Target State](#target-state) |
| `decisions/` | Human decisions about the discovered current state, one JSON file per decision, such as `config.json`. Each item has a suggestion written by the decision agent and a decision written by a human. The target state evolves as they are made. See [Decisions](#decisions) |
| `readiness.yaml` | Investigated status of external prerequisites for the target state, such as the Isolation Zone, app registration, certificates, and firewall requests. See [Readiness](#readiness) |

The files are split by group because different actors (the extraction agent, the decision agent, humans) write them at different times. Splitting avoids merge conflicts between parallel writers and keeps each file small as the number of repositories grows.

## Conventions

### Unknown values

`unknown` (lowercase) is a valid value for any field in `current_state` unless stated otherwise. The evidence files say where the value was looked for. Enumerated values are lowercase snake_case.

`pending_decision` (lowercase) is a valid value for a `target_state` field that depends on a decision item that is `open` or `stale`. It is not unknown: the fact is known, and a human choice is outstanding. See [Decisions](#decisions).

`create` (lowercase) is a valid value for a `target_state` repository field when the decision is that the repository doesn't exist and must be created. Planning creates a ticket for it.

A `target_state` field is never empty. It holds a value of `pending_decision` while waiting on a human, `unknown` while waiting on evidence, or `create`. A field is absent only when it is optional and doesn't apply, such as `autoscaling`.

### Repository identity

A repository's *name* is its identity. `tla_info.application_repos` seeds the list of repositories from static sources. `current_state.repositories` and `target_state.application_repos` are keyed by the same repository name. Other groups refer to repositories by that name and do not repeat repository details. The exception is `current_state.repositories.<name>.url`, kept so nobody has to work out how to reach the repository.

### Value-free data

`current_state`, `decisions/`, and `readiness.yaml` never contain configuration or secret values. They record names, locations (a file path, environment variable name, or vault path), and metadata only. A vault path such as `kv/tst/prod/db-password` is fine; the password is not. The Helm values files, App Config stores, and Key Vaults are the source of truth for values.

### Environments and profiles

An **environment** is a deployed place named in `current_state.environments`, such as `DEV`, `UAT`, or `PROD`. A **profile** is an application-level selector the code uses to choose a set of configuration, such as a Spring profile. A profile may be used in several environments, and an environment may use several profiles. Config items record both as lists: the environment says where the item is used, and the profile says which configuration set the application loads it from.

### Evidence

Data files hold normalized values only. They exist for reporting and to supply the values transformations need. The support for a value lives in the files under `evidence/`, not beside the value. When findings conflict, the evidence keeps both and flags the conflict rather than overwriting either side.

### Metadata

Every file has a `meta` section with a **schema_version** field: the version number of the schema used to generate the file. Git records when a file changed.

## TLA Info
Example:
```yaml
meta:
  schema_version: 1.0
tla: TST
apm_id: apm0000001
business_unit: Testing
business_unit_abbr: TEST
cost_center: 1234
dr_tier: 4
app_owner: Alice Smith
app_architect: Bob Chambers
open_questions_url: https://github.com/example/replatforming/issues/30
health_notifications:
  - name: Alice Smith
    email: alicesmith@example.com
application_repos:
  reponame1: https://github.com/example/reponame1
  reponame2: https://github.com/example/reponame2
target_regions:
  - centralus
  - eastus2
target_networks: ...
```

This data comes from static documents and describes the TLA and the work scope.

- **tla:** Three-letter acronym for the application portfolio.
- **apm_id:** Application portfolio identifier.
- **business_unit:** Owning business unit.
- **business_unit_abbr:** Business unit abbreviation. This is used in tagging and CKP cluster assignment.
- **cost_center:** Cost center code.
- **dr_tier:** Disaster recovery tier from 0 to 4.
- **app_owner:** Application owner.
- **app_architect:** Application architect.
- **open_questions_url:** Questions that require resolution before the target state can be fully populated and work can continue. The questions are tickets linked to the ticket at this URL. The [phase gate](#phase-gate) checks that they are closed. Open question management is still experimental and will be addressed in a separate proposal.
- **health_notifications:** Name and email records for recipients of health notifications.
- **application_repos:** A mapping of repository name to URL. The repository name is used in other sections.
- **target_regions:** A list of target regions, or `unknown`. For example, `centralus`, `eastus2`. Copied to `target_state.regions`.
- **target_networks:** A [network and naming](#network-and-naming) record. Copied to `target_state.networks`.

Typical sources of evidence for this section are:

- A Solution Design Document
- A ServiceNow CMDB entry
- A summary of a meeting

## Current State
Example:
```yaml
meta:
  schema_version: 1.0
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
```

- **repositories:** A map of application repository names to repository information records resulting from deep investigations into each repository. See [Repositories](#repositories).
- **dependency_lifecycles:** An analysis of all the repository dependencies, their current lifecycle state, and current versions. It is a list of [dependency lifecycle](#dependency-lifecycle) records.
- **data_storage:** A list of [data store](#data-stores) records.
- **integrations:** A list of [integration](#integrations) records.
- **environments:** A list of the current environments used by the app. For example, `DEV`, `UAT`, `PROD`.
- **runtime_profile:** A map of an environment name to a map of repository name to a [runtime profile](#runtime-profile) record.

### Repositories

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

This information comes from focused investigation passes into each repository. The key is the name of the repository for all repository lookups.

- **url:** The URL to the repository
- **description:** A [repository description](#repository-description) record.
- **dependencies:** A [repository dependencies](#repository-dependencies) mapping.
- **runtime_behavior:** A [repository runtime behavior](#repository-runtime-behavior) record.
- **vulnerability_scan:** A [repository vulnerability scan](#repository-vulnerability-scan) value.
- **data_coupling:** A [repository data coupling](#repository-data-coupling) record.
- **config_behavior:** A [repository config behavior](#repository-config-behavior) record.
- **config_items:** A list of [repository config items](#repository-config-items).
- **capabilities:** A list of [repository capabilities](#repository-capabilities).
- **ldap_lookups:** The [LDAP lookups](#repository-ldap-lookups) the repository makes, or `none` or `unknown`.
- **ntappsec:** Whether the repository uses the [NTAppSec](#repository-ntappsec) library.
- **authorization:** The [authorization](#repository-authorization) rules the repository enforces or depends on, or `none` or `unknown`.

`ldap_lookups`, `ntappsec`, and `authorization` each accept `none` (inspected, nothing found) or `unknown` (not inspected) as the whole value. There is no separate accounting record. The [phase gate](#phase-gate) requires a value for every repository with `will_migrate: true`.

#### Repository Description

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

A record from doing a "description" investigation pass during discovery. Its purpose is to provide a high-level summary of the repository.

- **type:** The classification of this repository, such as `app_service`, `infrastructure`, `library`, or `configuration`. If uncertain, use `unknown`.
- **runtime:** Java/Typescript/Python/etc. and the targeted version, if applicable.
- **framework:** Spring Boot/Django/React/etc. and the targeted version, if applicable.
- **summary:** A short description of the repository's use. Highlight anything that could impact deploying in the cloud, including libraries dedicated to running in PCF. Runtime behavior records logging, probe, shutdown, and local filesystem behavior; how config is loaded is in [config behavior](#repository-config-behavior) and the config items are in [config items](#repository-config-items), not here.

#### Repository Runtime Behavior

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

A record from doing a "runtime behavior" investigation pass during discovery. It answers, in structured form, the cloud-readiness questions that `description.summary` otherwise covers only as free text. Every field accepts `unknown`.

- **logging_destination:** Where logs are written: `stdout`, `file`, `both`, `other`, or `unknown`.
- **liveness_probe:** The liveness endpoint or equivalent is evident in source. If it is present, it should be a record with `port` and `path` fields. Otherwise, use  `absent` or `unknown`.
- **readiness_probe:** The readiness endpoint or equivalent is evident in source. If it is present, it should be a record with `port` and `path` fields. Otherwise, use  `absent` or `unknown`.
- **startup_probe:** The startup endpoint or equivalent is evident in the source. If it is present, it should be a record with `port` and `path` fields. Otherwise, use  `absent` or `unknown`.
- **graceful_shutdown:** Whether the application handles shutdown signals and drains work: `handled`, `not_handled`, or `unknown`.
- **local_filesystem_state:** Whether the application relies on local filesystem state that would not survive a restart or reschedule: `true`, `false`, or `unknown`.
- **is_container_ready:** Is there a Dockerfile, if applicable? Use `true`, `false`, or `not_applicable`.


#### Repository Vulnerability Scan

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

Vulnerability scanning is not performed by discovery. Discovery records the findings shown in the scan report provided as evidence.

The value is a record of finding counts by severity (`critical`, `high`, `medium`, `low`), or `unknown` if no scan report has been provided.

#### Repository Dependencies

Example:
```yaml
repositories:
  reponame1:
    dependencies:
      lombok: "1.18.22"
```

A mapping of dependency name to value from doing a "dependency" investigation pass during discovery. It shows all dependencies this repo requires and their versions.

#### Repository Data Coupling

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

A record from doing a "database coupling" investigation pass during discovery. Its purpose is to provide detailed evidence for database coupling in code and configuration. The record has two forms. The first shows no database coupling. The second describes where database coupling was found.

##### No database coupling found

- **summary:** A summary that nothing was found and how you looked.
- **checked_files:** A list of the files checked.

##### Database coupling found

- **notable_observations:** A list of observations that would make migrating this easier or more difficult. Include any dialect-specific constructs and Flyway/Liquibase migration artifacts.
- **configuration:** A summary of configuration discoveries.
- **db_entry_points:** A list of files that access a database.
- **other_db_use:** A list of `description` and `file` records describing other ways code or configuration access a database.
- **discovery_methodology:** A list of descriptions of how the above discoveries were found.

#### Repository Config Behavior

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

A record from doing a "config behavior" investigation pass during discovery. It describes how the repository loads configuration, so a reviewer can build a mental model of the loading chain before deciding on individual items. Every field accepts `unknown`.

- **sources:** PCF-specific ways the code obtains configuration, which must be replaced on the target platform. Use `none`, `unknown`, or a list of records with a `source` (`vcap_services`, `vcap_application`, `cf_env_library`, or `other`) and a `description`. Each item found here should have a matching [config item](#repository-config-items).
- **bootstrap:** How configuration is loaded at startup.
- **profile_resolution:** How the active profile is chosen.
- **precedence:** An ordered list of sources, highest priority first.
- **refresh:** `none`, `restart`, `dynamic`, or `unknown`.
- **defaults:** Whether and where in-code or packaged defaults exist.
- **missing_required:** What happens when a required setting is absent: `fail_fast`, `silent_default`, or `unknown`.

#### Repository Config Items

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

Where runtime configuration and secrets come from today, found by a "config items" investigation pass. A record is identified by the repository and `name`, and it covers every environment and profile where the item is used. On the target platform configuration comes only from Helm values, App Config, and Key Vault, so a field a service binding exposes is recorded as its own item.

- **name:** Name of the item. A [config decision](#config-decisions) refers to it with the repository name.
- **kind:** `env_var`, `file`, `config_server`, `vault`, `cyberark`, `service_binding`, `other`, or `unknown`. When several sources define the key, `kind` is the one in effect under [config behavior](#repository-config-behavior) `precedence`. A repository may mix kinds, so `config_server` identifies each key its config server serves.
- **location:** Where the item is read from today, such as the environment variable name, file path, or vault path, or `unknown`. Never the value.
- **locations:** Optional map of environment name to `location`, only when it differs by environment.
- **access:** How the code consumes it: `env_var`, `property_injection`, `file_read`, `sdk_call`, `service_binding`, or `unknown`.
- **consumers:** Optional list of records with `file` (the code that consumes the item) and `capability` (the id of the [capability](#repository-capabilities) that code provides). This is the trace from each key to its consumers and from each consumer to its capability. A key whose only consumers belong to retired capabilities is suggested for removal in a [config decision](#config-decisions).
- **is_secret:** `true`, `false`, or `unknown`. This is what the investigation observed. The human ruling is the `destination` in a [decision](#config-decisions).
- **environments:** A list of names in `current_state.environments` where the item is used.
- **profiles:** Optional list of profile names the item is defined in. See [Environments and profiles](#environments-and-profiles).
- **data_store:** Optional name of the [data store](#data-stores) this item provides a connection or credentials for. When the data store differs by environment, a map of environment name to data store name, each matching that data store's `hosting.environment`.
- **binding:** Only when `kind` is `service_binding`. A record with `service` (the bound service name) and `is_user_provided` (`true` for a user-provided service, which holds credentials registered by hand rather than a managed service).

#### Repository Capabilities

Example:
```yaml
repositories:
  reponame1:
    capabilities:
      - capability: token_authentication
        consumers:
          - file: src/main/java/example/SecurityConfig.java
      - capability: directory_lookup
        consumers:
          - file: src/main/java/example/UserService.java
```

The capabilities the repository provides or relies on, found by a "capabilities" investigation pass. A capability is what the code does, not the library that does it. The rules in `reference/` use capabilities to decide which are retired or replaced in the target state.

- **capability:** An id from the capability catalog in `reference/`. The seed catalog has nine areas: token authentication, transport security and mTLS, service-to-service authentication, principal attributes and emulation, OES/NES checks, policy caching and fallback, browser and session protections, HTTP request and response validation, and application-level JSON/XML validation. Each has a `category` of `authn`, `authz`, `http_controls`, or `data_controls`. Other capabilities, such as `directory_lookup` and `data_access`, are added to the catalog as needed.
- **consumers:** A list of records with `file`, the code that provides or relies on the capability.

[LDAP lookups](#repository-ldap-lookups) and [authorization](#repository-authorization) are the detail records for the matching capabilities.

#### Repository LDAP Lookups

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

One record per directory lookup the repository makes, found by an "LDAP lookup" investigation pass. A lookup is the contract the target replacement must preserve. A value is `none` for the whole list when the repository makes no lookups. Every field accepts `unknown`.

- **name:** Name of the lookup. Unique within the repository.
- **entrypoint:** The method or endpoint that starts the lookup.
- **caller:** The code or service that calls it.
- **purpose:** Why the lookup is made.
- **search_key:** The attribute the search is keyed on.
- **filter, scope, base_dn:** The search filter, scope, and base DN.
- **bind_identity:** The name of the identity the lookup binds as. Never a credential.
- **config_source:** The name of the [config item](#repository-config-items) that supplies the connection settings.
- **subject:** Whose data is read: `current_user`, `supplied_id`, or `both`.
- **authorization_check:** The authorization check made before or after the lookup, or `none`.
- **attributes_requested, attributes_consumed:** The attributes the query asks for and the ones the code actually uses.
- **result_limit, reads_past_first_page, ordering, paging:** How the result set is bounded and read.
- **input_handling:** How input is validated or escaped.
- **outcomes:** A map with `match`, `no_match`, `multiple`, `truncated`, `missing_attributes`, and `failure`, each a description of what the code does.
- **tests:** Test files that cover the lookup.
- **consumers:** Records with `file` and `capability`, as in [config items](#repository-config-items).

The LDAP decommission list (dependencies, keys, bindings, and code to remove) is derived from these records and the config item `consumers`. It is never stored.

#### Repository NTAppSec

Example:
```yaml
repositories:
  reponame1:
    ntappsec: present
```

NTAppSec is a Java library, so use is identified from source code. Whenever it is `present`, it is retired completely in the target state, and the record says nothing about what replaces it. The reason is always that it is unnecessary.

The value is one of:

- `present`: the findings confirm use in source code. A document or a source default alone never qualifies.
- `none`: the repository was inspected and the library is not used.
- `unknown`: not inspected, or documented but not confirmed in source.

#### Repository Authorization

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

The authorization rules the repository enforces or depends on, such as OES policy, found by an "authorization" investigation pass. A value is `none` when nothing is found. Every field accepts `unknown`.

- **resources:** A list of records with `resource` and `actions`.
- **actions:** A list of records with these fields:
  - **action:** The operation, such as an HTTP method or an OES action name.
  - **effect:** `allow` or `deny`.
  - **subjects:** Who the rule applies to, such as roles, groups, or users.
  - **exemptions, bypasses:** Subjects or conditions that skip the rule.
  - **attribute_dependent:** Whether the decision depends on user or resource attributes.
  - **representable_as_role:** `true`, `false`, or `unknown`. Whether the rule can be expressed as an Entra role.
  - **enforcement_point:** `gateway` or `api`.
  - **check_level:** `url_resource`, `method`, `calling_service`, or `user_interface`.
  - **role_mapping:** The role or group the subjects map to today, if any.
  - **profiles:** Profiles in which the rule applies. See [Environments and profiles](#environments-and-profiles).
  - **tests:** Test files that cover the rule.
  - **caller_type:** `internal_user`, `service`, or `external_user`.

### Dependency Lifecycle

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

An analysis of all the repository dependencies, their current lifecycle state, and current versions. The analysis includes:

- Aggregating all the repositories that contain the unique dependency names and version combinations.
- Researching trusted sources for the current lifecycle of the version.
- Documenting the target version and evidence for each combination.

Dependencies can have multiple entries in the list based on differing version requirements in the repositories.

- **name:** The name of the dependency.
- **version:** The pinned version from the repository dependency list.
- **repositories_affected:** A list of repository names that are impacted by this dependency.
- **lifecycle:** `end_of_life`, `end_of_support`, `outdated`, `current`, or `unknown`. 
- **target_version:** Either the latest supported version, the organization's targeted version, or `unknown`. 

### Data Stores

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

Detailed information regarding the data stores used by the application. Consumers link back to repositories by name; coupling evidence lives with each repository.

- **name:** Name of the data store.
- **category:** Type of data store: `relational`, `key_value`, `document`, `object`, `file`, `search`, `other`.
- **engine:** The data engine being used. For example, Oracle, PostgreSQL, MSSQL.
- **engine_version:** The version of the data engine or `unknown`.
- **hosting:** A record with `provider`, `location`, and `environment` describing where to access the database. `location` is the host name or IP address (and port, if non-default), or `unknown`. `environment` is one of the names in `current_state.environments`. A data store that differs by environment, such as separate DEV, UAT, and PROD servers, is recorded as one data store record per environment, each with its own `hosting.environment`.
- **purpose:** A brief description of what the data store is used for.
- **owner:** The team responsible for managing the data store.
- **access:** A map of repository names to data access patterns (`read_only`, `read_write`, or `unknown`).
- **schema_migration:** Information about how the schema is migrated, for example `liquibase`, `none`, or `unknown`.

### Integrations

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

### Runtime Profile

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

Per-environment sizing and topology, used to size the target infrastructure. It is always keyed by environment, then repository, even when the TLA has one deployable repository.

- **instances:** Number of running instances.
- **cpu:** CPU allocation, or `unknown`.
- **memory:** Memory allocation, or `unknown`.
- **utilization:** Observed CPU and memory use, such as typical and peak percentages, or `unknown`.
- **peak_load:** Observed peak load, such as requests per second or batch volume, or `unknown`.
- **assumptions:** Performance assumptions made when sizing and anything that was not measured.
- **notes:** Anything else notable about the environment.

## Target State

`target_state.yaml` is fully computed by the decision agent and never edited by hand. Every field comes from a [decision](#decisions) or from `tla_info.yaml`. The file is rewritten on every run, and a field that depends on an `open` or `stale` item is `pending_decision`.

Example:
```yaml
meta:
  schema_version: 1.0
  reference_version: 1.0
  fingerprints:
    infrastructure_repos: 3a91c0e2
    application_repos.reponame1: 71d4b8fa
    application_repos.reponame2: c05e19b3
    key_vault_secrets: 5d2e7f10
    # ...one entry per section
infrastructure_repos:
  - https://github.com/example/tst-infra
isolation_zone_repo: create
networks: ...
application_repos:
  reponame1:
    will_migrate: true
    mirror_repo_url: create
    helm_values: ...
  reponame2:
    will_migrate: false
target_platform: ckp
environments:
  - DEV
  - UAT
  - PROD
regions:
  - centralus
  - eastus2
infrastructure:
  configurations: ...
key_vault_secrets:
  - name: tst-db-password
    ...
app_config_keys:
  - key: orders/feature-flags/new-checkout
    ...
retired_config:
  - item: config.reponame1.ldap-url
    ...
capabilities:
  - ...
data_storage:
  - name: tst-orders
    ...
integrations:
  - name: Nightly settlement file
    ...
workload_identity: ...
authorization: ...
runtime_profile:
  PROD:
    reponame1:
      instances: 4
      cpu: 2 vCPU
      memory: 4 GB
      storage: 20 GB
      autoscaling:
        min: 4
        max: 8
      assumptions: Sized from observed PROD utilization with 30% headroom.
      by_region:
        eastus2:
          instances: 2
          autoscaling:
            min: 2
            max: 4
```

- **meta.reference_version:** The version of `reference/` the decision agent applied. See [Sections and fingerprints](#sections-and-fingerprints).
- **meta.fingerprints:** A map of section name to fingerprint, written by the decision agent. See [Sections and fingerprints](#sections-and-fingerprints).
- **infrastructure_repos:** A list of infrastructure repository URLs, or `create`, from the [infrastructure decision](#infrastructure-decision).
- **isolation_zone_repo:** The isolation zone repository URL, or `create`, from the [infrastructure decision](#infrastructure-decision).
- **networks:** A [network and naming](#network-and-naming) record, copied from `tla_info.target_networks`.
- **application_repos:** A mapping of application repository names to [application repo records](#application-repo-records).
- **target_platform:** `aca` or `ckp`, from the [target platform decision](#target-platform-decision).
- **environments:** A list of environments used in the target state, from the [target platform decision](#target-platform-decision). For example, `DEV`, `UAT`, `PROD`.
- **regions:** A list of target regions, copied from `tla_info.target_regions`.
- **infrastructure:** Requirements for building the [infrastructure](#infrastructure), from the [infrastructure decision](#infrastructure-decision).
- **key_vault_secrets:** A list of [Key Vault secret](#target-configuration) records, computed from [config decisions](#config-decisions).
- **app_config_keys:** A list of [App Config key](#target-configuration) records, computed from [config decisions](#config-decisions).
- **retired_config:** A list of [retired configuration](#retired-configuration) records, computed from the `remove` [config decisions](#config-decisions).
- **capabilities:** A list of [target capability](#target-capabilities) records, computed by applying the capability rules in `reference/` to the current state and the decisions.
- **data_storage:** A list of [target data store](#target-data-stores) records, from the [data storage decision](#data-storage-decision).
- **integrations:** A list of [target integration](#target-integrations) records, from the [integrations decision](#integrations-decision).
- **workload_identity:** A map of environment name to the identity that calls the directory and other Azure services, from the [directory lookup decision](#identity-and-authorization-decisions). See [Target identity and authorization](#target-identity-and-authorization).
- **authorization:** Roles, claims, and APIM policy references, from `decisions/authorization.json`. See [Target identity and authorization](#target-identity-and-authorization).
- **runtime_profile:** A map of an environment name to a map of repository name to a target runtime profile record, from the [runtime profile decision](#runtime-profile-decision). It has the same `instances`, `cpu`, `memory`, `assumptions`, and `notes` fields as the current state [runtime profile](#runtime-profile), and its `assumptions` explain how the sizing was derived from the current state. It also has these target-only fields:
  - **storage:** Disk or persistent storage required, or `unknown`.
  - **autoscaling:** Optional record with `min` and `max` instance counts. If absent, `instances` is fixed.
  - **by_region:** Optional map of region name to a record with `instances` and `autoscaling`. Keys must match `regions`. If absent, the values apply to each region.

### Sections and fingerprints

A **section** is a top-level `target_state` field, except `application_repos`, where each repository is its own section, named `application_repos.<repository>`. The decision agent writes each section's fingerprint to `meta.fingerprints` on every run. Tickets copy the fingerprints of the sections they read, which is how the [Transformation phase](replatform-flow.md#transformation-phase) tells a stale ticket from a current one.

A section fingerprint is the hash of the section's canonical YAML. It includes `pending_decision` values, so a section that settles gets a new fingerprint.

`meta.reference_version` records the version of `reference/` the decision agent applied. A TLA pins its version: a run uses the pinned version, and moving the pin is a decision for that TLA. A rule change in `reference/` therefore does not rerun finished TLAs until their pin moves.

### Network and Naming

Example:
```yaml
networks:
  DEV:
    subscription: tst-dev-sub
    hostnames:
      - orders.dev.example.com
    vnet: tst-dev-vnet
    subnets: 
        - tst-dev-app-subnet
```

The target names and locations that [readiness](#readiness) checks derive from. A value not yet found in the evidence is `unknown`, and any check that depends on it cannot be investigated.
This is a map of environment name to a record. Keys must match `target_state.environments`.

- **subscription:** The target Azure subscription.
- **hostnames:** Hostnames the application is reached at, which are the certificate subjects.
- **vnet:** The target virtual network.
- **subnets:** The target subnet, used as the source or destination of firewall flows.

### Target Configuration

Example:
```yaml
application_repos:
  reponame1:
    will_migrate: true
    helm_values:
      - key: app.logLevel
        item: config.reponame1.log-level
        environments: [DEV, UAT, PROD]
key_vault_secrets:
  - name: tst-db-password
    delivery: app_reads_vault
    items:
      - config.reponame1.db-password
    environments: [DEV, UAT, PROD]
app_config_keys:
  - key: orders/feature-flags/new-checkout
    items:
      - config.reponame1.new-checkout
    environments: [DEV, UAT, PROD]
```

All three lists are computed from the [config decisions](#config-decisions) and are not edited by hand. `key_vault_secrets` and `app_config_keys` also record their [consumers](#producer-consumer-links). Each environment has its own Key Vault, App Config store, and Helm values, so a record applies to every environment in its `environments` list and keeps the same name in each. Environment names are matched to `target_state.environments`. A `remove` decision produces a [retired configuration](#retired-configuration) record instead. While any config item is `open` or `stale`, `key_vault_secrets`, `app_config_keys`, and each `helm_values` are `pending_decision`.

- **helm_values:** Under each application repo. A list of records with `key` (the decision's `target_name`), `item` (the decision item ID), and `environments`.
- **key_vault_secrets:** A TLA-level list of records with `name` (the decision's `target_name`), `delivery`, `items` (a list of decision item IDs, more than one when repositories share a secret), `environments`, and `consumers`.
- **app_config_keys:** A TLA-level list of records with `key` (the decision's `target_name`), `items` (a list of decision item IDs, more than one when repositories share a key), `environments`, and `consumers`.

#### Producer-consumer links

```yaml
key_vault_secrets:
  - name: tst-db-password
    delivery: app_reads_vault
    items: [config.reponame1.db-password]
    environments: [DEV, UAT, PROD]
    consumers:
      - repository: reponame1
        capability: data_access
```

`consumers` is the runtime producer→consumer link: the secret or key is the producer, and each record names a `repository` and the target `capability` that reads it. It is computed from the `consumers` of the config items in `items`, mapped to target capabilities, and from the [configuration contracts](#target-capabilities) for `new` items. Planning orders tickets only from these links, for example, a secret must exist before deployment verification of its consumer. Helm values ship with the repository's own deployment, so they need no link.

#### Retired configuration

```yaml
retired_config:
  - item: config.reponame1.ldap-url
    retired_capabilities: [directory_lookup]
    consumers:
      - file: src/main/java/example/UserService.java
        capability: directory_lookup
```

One record per `remove` config decision, computed from the decision.

- **item:** The config decision item ID.
- **retired_capabilities:** The capabilities that justify the removal.
- **consumers:** The `file` and `capability` records copied from the config item, so a removal transformation knows which code to change.

The decision agent suggests `remove` only when the item has at least one consumer with a `capability` and every such capability is retired. An item with no recorded consumers, or a consumer with no capability, is never suggested for removal, because it may be a gap in discovery. A human can still decide `remove`, with a `reason`.

### Target Capabilities

Example:
```yaml
capabilities:
  - capability: directory_lookup
    status: replaced
    replaces: ldap_lookup
    repositories: [reponame1]
    decisions:
      - directory_lookup.TST
    contract:
      - setting: graph_host
        purpose: Microsoft Graph endpoint
        sensitivity: not_secret
        required: true
        item: config.reponame1.graph-host
  - capability: token_authentication
    status: retired
    repositories: [reponame1]
    reason: Replaced by platform-validated Entra tokens.
```

What the code does in the target state, one record per capability. It is computed from the repository [capabilities](#repository-capabilities), the capability rules in `reference/`, and the decisions.

- **capability:** An id from the capability catalog in `reference/`.
- **status:** `retained`, `replaced`, `retired`, or `new`.
- **replaces:** For `replaced` and `new` capabilities, the current capability it takes over from. Optional.
- **repositories:** Repositories that provide or rely on the capability.
- **decisions:** IDs of the decisions the status depends on. Optional.
- **reason:** Required for `retired`.
- **contract:** The configuration contract: the logical settings the capability needs, never values. Absent when the capability needs none. Each record has:
  - **setting:** The logical name, from the capability rule in `reference/`.
  - **purpose:** What it is for.
  - **sensitivity:** `secret`, `not_secret`, or `unknown`. A hint, not a ruling: the human decides the destination in a [config decision](#config-decisions).
  - **required:** `true` or `false`.
  - **item:** The ID of the `new` config item that binds the setting to a concrete name and store.

A required setting with no `item` is a gate failure, so a setting cannot be forgotten. Retired capabilities drive [retired configuration](#retired-configuration).

### Target Identity and Authorization

Example:
```yaml
workload_identity:
  PROD:
    type: workload_identity
    permissions: [User.ReadBasic.All]
authorization:
  token_contract:
    token_type: access_token
    token_version: "2.0"
    allowed_callers: [reponame2]
    required_roles: [Orders.Admin]
    by_environment:
      PROD:
        issuer: https://login.microsoftonline.com/<tenant-id>/v2.0
        audience: api://tst-orders
        tenant: <tenant-id>
  roles: [Orders.Admin]
  claims: [oid, tid]
  apim_policies:
    - authorization.reponame1.orders-id.delete
```

Both are computed from decisions and are not edited by hand. While any item they depend on is `open` or `stale`, they are `pending_decision`.

- **workload_identity:** A map of environment name to a record with `type` and `permissions`, from the `directory_lookup` decision. Keys match `target_state.environments`. Absent when no attribute is an `approved_directory_lookup`.
- **authorization.token_contract:** From the `token_contract` item. `issuer`, `audience`, and `tenant` are computed per environment.
- **authorization.roles, claims, apim_policies:** Roles and claims from the `authorization` items. `apim_policies` lists the IDs of the items whose rules are enforced by an APIM policy.

### Application Repo Records

Example:
```yaml
application_repos:
  reponame1:
    will_migrate: true
    mirror_repo_url: https://github.com/example/reponame1-mirror
    helm_values:
      - key: app.logLevel
        item: config.reponame1.log-level
        environments: [DEV, UAT, PROD]
```

- **will_migrate:** true/false on whether this repository will be migrated, from the [will migrate decision](#will-migrate-decision). Some repos are for old or replaced infrastructure or dependencies and do not require migration.
- **mirror_repo_url:** The URL of the mirrored repository, or `create`, from the [will migrate decision](#will-migrate-decision). Absent when `will_migrate` is false.
- **helm_values:** The Helm values for this repository, from [target configuration](#target-configuration).

### Infrastructure

Example:
```yaml
infrastructure:
  configurations:
    key_vault:
      needed: true
      rationale: Holds the secrets listed in `key_vault_secrets`.
    service_bus:
      needed: false
      rationale: No messaging integrations were found.
```

- **configurations:** A mapping of configuration names to configuration records. Indicates if and why the configuration is needed. Configurations are based on the [Opinionated Core Infra repository](https://github.com/northerntrust-internal/apm0003302-azr-opinionated-core-infra).

#### Infrastructure Configuration

- **needed:** true/false on whether this configuration is required by the infrastructure.
- **rationale:** Any notes on the decision of why `needed` is true or false.

### Target Data Stores

Example:
```yaml
data_storage:
  - name: tst-orders
    source_environment: PROD
    disposition: migrate
    target_service: Azure Database for PostgreSQL
    target_engine_version: "16"
    migration_approach: Dump and restore during the cutover window.
    item: data_storage.tst-orders.PROD
```

One record per [data store](#data-stores) record that is not retired, computed from the [data storage decision](#data-storage-decision).

### Target Integrations

Example:
```yaml
integrations:
  - name: Nightly settlement file
    disposition: reroute
    destinations:
      DEV:
        ip: 10.20.1.5
        ports:
          - 22
    item: integrations.nightly-settlement-file
```

One record per [integration](#integrations) that is not retired, computed from the [integrations decision](#integrations-decision). `destinations` has the same shape as the current state record, with keys matching `target_state.environments`.

## Decisions

### Why decisions exist

Some aspects of the current state need a human choice before the target state can be specified, for example, which configuration keys hold sensitive values. The decision agent may suggest an answer, but the human has the final say. Decisions are recorded in `decisions/` so they can be tracked, reviewed, and used as inputs to the target state and to transformations.

A decision is a choice about something discovered. A gap in discovery or investigation is an open question (`open_questions_url`), not a decision.

### Decision files

`data/<tla>/decisions/<decision>.json`. There is one decision per file and one ticket per decision: the ticket says a decision must be made and points to the file where it is made. A decision may hold many items, such as one item per config key. JSON lets a browser-based decision tool read and write the files natively. Each decision's item fields are defined by the [catalog](#decision-catalog) in `reference/`.

Each file has the standard `meta` section and two maps keyed by item ID. The ID is stable, and `target_state` records cite it.

```json
{
  "meta": { "schema_version": "1.0" },
  "suggestions": {
    "ldap.reponame1.department": {
      "disposition": "token_claim",
      "target": "department",
      "raised_by": {
        "trigger": "attribute_consumed",
        "inputs": [
          "current_state.repositories.reponame1.ldap_lookups.find-user-by-sam",
          "evidence/ldap-lookup-findings.md"
        ]
      }
    }
  },
  "decisions": {
    "ldap.reponame1.department": {
      "disposition": "approved_directory_lookup",
      "target": "department",
      "decided_by": "Alice Smith",
      "fingerprint": "9f2c41d7"
    }
  }
}
```

- **suggestions:** Owned by the decision agent, which rewrites this map on every run and never writes to `decisions`. A suggestion has the item's fields plus `raised_by`: the catalog trigger that fired and the inputs behind it (other item IDs, current-state fields, evidence files). A suggestion may leave the item's fields absent when there is no recommendation.
- **decisions:** Owned by humans and the decision tool. An entry has the item's fields plus:
  - **decided_by:** The person who made the decision. A BSC team member records it by committing, so the commit author may be someone else. When it was made comes from Git history.
  - **fingerprint:** The fingerprint of the suggestion it answers.
  - **added_by_hand:** `true` for an item a human added, which has no suggestion and no `fingerprint`.

Accepting a suggestion means copying its fields into `decisions`. Consumers read only `decisions`.

### Item status

Status is derived by comparing the two maps. It is never stored.

| Status | Condition |
| --- | --- |
| `open` | A suggestion with no decision. |
| `decided` | A decision whose `fingerprint` matches its suggestion, or one with `added_by_hand: true`. |
| `stale` | A decision whose `fingerprint` does not match its suggestion. A human clears it by confirming or changing the decision, which records the current fingerprint. |
| `obsolete` | A decision with no suggestion and no `added_by_hand`: the trigger no longer fires, for example because the attribute is no longer consumed. It stays as a record, is not required, and consumers ignore it. |

If a trigger fires again, the suggestion returns and the same comparison applies. A changed decision changes the inputs of downstream suggestions, so revisions cascade the same way.

A **fingerprint** is a hash of a record's canonical JSON. A suggestion's fingerprint covers every field except `raised_by`, so only a change in what is suggested can make an item stale. The same mechanism fingerprints `target_state` sections for tickets. See [Sections and fingerprints](#sections-and-fingerprints).

A decision is made when every item that is not `obsolete` is `decided`. One ticket is opened per decision with `open` or `stale` items. It closes when none remain, or as "no longer required" when every item is `obsolete`. The Git commit, not the ticket, is the decision.

Decisions may also be raised during planning and transformation, for example from readiness results. They use the same files, block the dependent tickets until decided, and re-open the gate only for the dependent sections.

### Will migrate decision

`decisions/will_migrate.json` holds one item per repository in `tla_info.application_repos`, id `will_migrate.<repository>`.

- **will_migrate:** `true` or `false`.
- **mirror_repo_url:** The URL of the mirrored repository, or `create`. Required when `will_migrate` is `true`.
- **reason:** Required when `will_migrate` is `false`.

### Target platform decision

`decisions/target_platform.json` holds one TLA-level item, id `target_platform.<tla>`.

- **target_platform:** `aca` or `ckp`. The suggestion is `ckp` unless the evidence rules it out.
- **environments:** The target environments. The suggestion is `current_state.environments`.

### Infrastructure decision

`decisions/infrastructure.json` holds these items:

- **`infrastructure.repositories`**, TLA-level, with `infrastructure_repos` and `isolation_zone_repo`. Each is a repository location or `create`.
- **One per configuration**, id `infrastructure.<configuration>`, with `needed` and `rationale`. See [Infrastructure](#infrastructure).

### Runtime profile decision

`decisions/runtime_profile.json` holds one item per environment and repository with `will_migrate: true`, id `runtime_profile.<environment>.<repository>`, with the target [runtime profile](#target-state) fields. The suggestion is sized from `current_state.runtime_profile`, which is extracted from evidence such as PCF configurations.

### Data storage decision

`decisions/data_storage.json` holds one item per [data store](#data-stores) record, id `data_storage.<name>.<environment>`.

- **disposition:** `migrate`, `keep` (stays where it is and is reached from the target platform), or `retire`.
- **target_service, target_engine_version:** The target for a `migrate` item.
- **migration_approach:** How the data moves. Required for `migrate`.
- **reason:** Required for `keep` and `retire`.

### Integrations decision

`decisions/integrations.json` holds one item per [integration](#integrations), id `integrations.<name>` with the name in lowercase kebab case.

- **disposition:** `keep`, `reroute`, or `retire`.
- **destinations:** The target per-environment map of `ip` and `ports`. Required unless `disposition` is `retire`.
- **reason:** Required for `retire`.

### Config decisions

`decisions/config.json` holds one item for each [config item](#repository-config-items), plus any new items. The human answers "what is this key, and where does it go on the target platform?" once per repository and key. The answer spans every environment and profile where the key is used, and the name is the same in each environment.

```json
{
  "meta": { "schema_version": "1.0" },
  "suggestions": {
    "config.reponame1.db-password": {
      "origin": "discovered",
      "repository": "reponame1",
      "name": "db-password",
      "environments": ["DEV", "UAT", "PROD"],
      "destination": "key_vault_secret",
      "target_name": "tst-db-password",
      "delivery": "app_reads_vault",
      "raised_by": {
        "trigger": "config_item",
        "inputs": [
          "current_state.repositories.reponame1.config_items.db-password",
          "evidence/configuration-findings.md"
        ]
      }
    },
    "config.reponame1.log-level": {
      "origin": "discovered",
      "repository": "reponame1",
      "name": "log-level",
      "environments": ["DEV", "UAT", "PROD"],
      "destination": "helm_value",
      "target_name": "app.logLevel",
      "raised_by": {
        "trigger": "config_item",
        "inputs": [
          "current_state.repositories.reponame1.config_items.log-level",
          "evidence/configuration-findings.md"
        ]
      }
    }
  },
  "decisions": {
    "config.reponame1.db-password": {
      "origin": "discovered",
      "repository": "reponame1",
      "name": "db-password",
      "environments": ["DEV", "UAT", "PROD"],
      "destination": "key_vault_secret",
      "target_name": "tst-db-password",
      "delivery": "app_reads_vault",
      "decided_by": "Alice Smith",
      "fingerprint": "4be07a13"
    },
    "config.reponame1.app-registration-secret": {
      "origin": "new",
      "repository": "reponame1",
      "name": "app-registration-secret",
      "environments": ["DEV", "UAT", "PROD"],
      "destination": "key_vault_secret",
      "target_name": "tst-app-registration-secret",
      "delivery": "env_var",
      "reason": "Client secret for the app registration.",
      "decided_by": "Alice Smith",
      "added_by_hand": true
    }
  }
}
```

The ID is `config.<repository>.<name>`. Every item has these fields, whatever its origin:

- **origin:** `discovered` for an item that matches a current state config item, or `new` for an item with no current equivalent, such as an app registration client secret or a certificate. Humans add `new` items by hand, and the decision agent suggests them from capability configuration contracts. Every current state config item must have a suggestion, so a discovered item with no decision fails the gate.
- **repository, name:** The repository the item belongs to and the key name. For a `discovered` item, this is the current state key.
- **environments:** The environments the item applies to. For a `discovered` item, the suggestion copies them from the current state item.
- **destination:** `helm_value`, `app_config`, `key_vault_secret`, or `remove`. `key_vault_secret` means the item is a secret.
- **target_name:** The Helm value key path, the App Config key, or the Key Vault secret name. Required unless `destination` is `remove`.
- **delivery:** Required for `key_vault_secret`: `env_var`, `mounted_file`, or `app_reads_vault` (the default). It replaces the injection that PCF service bindings provided.
- **reason:** Required for `remove` and for `new` items. Explains why the item has no target equivalent or why it is added.

The rule is applied per key, because a repository may use both a config server and files. The suggestion is `key_vault_secret` when `is_secret` is `true`. Otherwise, it is `app_config` when `kind` is `config_server`, and `helm_value` for any other kind. An item with `is_secret: unknown` gets no `destination` suggestion.

Each environment has its own Key Vault, App Config store, and Helm values, so a decision does not vary by environment.

The decision tool is a basic HTML page. The user opens a decision file, reviews the items, and downloads an updated file to replace it. The page needs no server and changes only `decisions`. If the decision agent ran in the meantime, its next run rewrites `suggestions` and status is derived again, so nothing is lost. A decision counts only once the file is committed and passes the [phase gate](#phase-gate). For each config item the page shows the current source (`kind`, `location`, `access`, `consumers`), what happens when the item is missing and how config is loaded (from [config behavior](#repository-config-behavior)), the suggestion with its `raised_by` inputs, and the resulting target in plain language, such as a Helm key path, an App Config key, or a Key Vault secret name and its delivery.

### Identity and authorization decisions

Three decisions hold the human choices about identity and authorization. The decision agent raises each item from the [LDAP lookups](#repository-ldap-lookups) and [authorization](#repository-authorization) records.

#### LDAP attributes

`decisions/ldap_attributes.json` holds one item per consumed LDAP attribute, id `ldap.<repository>.<attribute>`. Every attribute in a lookup's `attributes_consumed` needs one.

- **disposition:** `token_claim`, `approved_directory_lookup`, or `not_needed`.
- **target:** The token claim or Microsoft Graph property. Not required for `not_needed`.

#### Directory lookup

`decisions/directory_lookup.json` holds one TLA-level item, id `directory_lookup.<tla>`. It is required only when at least one attribute is `approved_directory_lookup`.

- **mechanism:** `graph_users_api`.
- **calling_identity.type:** Depends on the target platform: `workload_identity` for `ckp`, or `system_assigned` or `user_assigned` for `aca`.
- **permissions:** Only `User.ReadBasic.All` and `User.Read.All`. `User.ReadBasic.All` covers only `id`, `displayName`, `givenName`, `surname`, `mail`, and `userPrincipalName`. Any other consumed property needs `User.Read.All`. The property-to-permission map lives in `reference/`.

Once this item is decided, the decision agent suggests the new settings as `origin: new` [config items](#config-decisions), one set per repository with an approved lookup: the Graph host, authority, and scope, and the client ID only for `user_assigned`. They come from the target capability's configuration contract, and each has a `reason` naming `directory_lookup`.

#### Authorization

`decisions/authorization.json` holds these items:

- **One per resource and action**, id `authorization.<repository>.<resource>.<action>`, with `target_role` or `target_claim`, `apim_policy`, and `reason`. `reason` is required for any action that is not `representable_as_role: true`.
- **`authorization.token_contract`**, TLA-level, with `token_type`, `token_version`, `allowed_callers`, and `required_roles` or `required_scopes`. `target_state` computes the per-environment `issuer`, `audience`, and `tenant`.
- **`authorization.identity_crosswalk`**, TLA-level, mapping the old directory key to `oid` plus `tid`. Required only when a lookup consumes the directory key.
- **`authorization.external_user_identity`**, TLA-level. Required only when some action has `caller_type: external_user`. Its fields are defined in the catalog.

### Decision catalog

The decisions are defined in `reference/`, so the target-state rules can name the decisions they depend on. Each catalog entry has:

- **trigger:** What indicates the decision is required.
- **schema:** The fields of each item.
- **suggestion:** How the decision agent computes the suggestion.
- **sections:** The `target_state` sections the decision feeds.
- **rules:** Checks the [phase gate](#phase-gate) runs for this decision, so a new capability needs no gate code change.

The seed catalog has these rules:

- `config`: two items share a `target_name` and disagree on `destination` or `delivery`, so a secret shared by repositories cannot be ruled two ways.
- `config`: a `discovered` item decided `remove` has no consumer with a `capability` and no `reason`.
- `config`: a required setting in a target capability contract has no config item.
- `will_migrate`: a repository with `will_migrate: true` has no value for `ldap_lookups`, `ntappsec`, or `authorization`.
- `ldap_attributes`: an attribute in a lookup's `attributes_consumed` has no decision.
- `directory_lookup`: a consumed attribute outside the `User.ReadBasic.All` set is `approved_directory_lookup` and `User.Read.All` is not in `permissions`, or `permissions` lists `Directory.Read.All` or any write permission.
- `authorization`: an item that is not `representable_as_role: true` has no `reason`.

## Readiness

### Why readiness is tracked

Before any transformation is planned, discovery must establish the *status* of the external prerequisites the target state depends on, such as whether the Isolation Zone exists or whether certificates have been requested. These are facts about the world, so they follow the evidence-first principle: investigate them, record the findings in `evidence/`, and then use them in planning.

### Readiness file

`readiness.yaml` is in the [file list](#evidence-first-architecture). It has the standard meta section and is generated by the extraction agent from the readiness findings in `evidence/`; it's not computed from any other files.

### Readiness check catalog

The catalog defines which checks exist and how to investigate each. It is shared by all TLAs, not stored per TLA, and is versioned with the schema in `reference/readiness-checks.yaml`.

Each catalog entry has:

- **id:** Stable snake_case identifier. It is the key used in `readiness.yaml`.
- **question:** The question the check answers.
- **scope:** `tla` (one result) or `environment` (one result per environment in `target_state.environments`). Region scope is not supported.
- **discovery:** How the answer is found: `source` (the source of truth), `lookup` (the query or lookup to perform), and `performer` (`agent` or `human`).
- **detail:** Optional check-specific fields to record, with allowed values.
- **applies_when:** Optional condition. The check applies only when at least one item that is not `obsolete` matches `item`, an ID pattern, and any other fields named. For example, `{item: "config.*", destination: app_config}`. Without it, the check always applies.

Adding a check means adding a catalog entry. Existing `readiness.yaml` files then fail the gate until the new check is investigated.

#### Identity and authorization checks

These checks are in `readiness-checks.yaml`. All are scope `environment`:

- `workload_identity`, with `detail.type`.
- `graph_permission_grant`, with `detail.permissions` and `detail.admin_consent`.
- `role_assignments`.
- `entra_sync_scope`.
- `identity_egress`.

`workload_identity`, `graph_permission_grant`, and `identity_egress` apply when a `directory_lookup` item exists. For TLAs with external users, the catalog also has `ping_client_registration`, `oes_onboarding`, and `directory_test_identities`. They apply when the `authorization.external_user_identity` item exists.

#### Connectivity and configuration checks

These checks are in `readiness-checks.yaml`. All are scope `environment`:

- `certificates`, for the `target_state.networks` hostnames.
- `firewall_requests`, for the `target_state.integrations` and `data_storage` flows.
- `app_config`, which applies when a config item has `destination: app_config`.

### Readiness results

```yaml
meta:
  schema_version: 1.0
checks:
  infrastructure_repo:            # scope: tla
    status: done
    detail:
      strategy: brownfield
  app_registration:               # scope: environment
    DEV:
      status: done
    UAT:
      status: requested
      ticket: https://github.com/example/replatforming/issues/41
    PROD:
      status: unknown
```

A result has:

- **status:** `unknown`, `not_needed`, `not_started`, `requested`, or `done`.
- **detail:** Check-specific fields defined by the catalog entry.
- **ticket:** Optional URL of the request tracking the work. Expected when status is `requested`.

The evidence files say why a result is `unknown` or `not_needed`.

For `environment`-scoped checks, the result is a map keyed by environment name. The keys must match `target_state.environments`.

### Relationship to planning

Planning maps the difference between `current_state` and `target_state` to transformations, and `readiness` tells it what to do about each prerequisite. For example, `app_registration.UAT: requested` produces a "follow up on request" ticket, and `not_started` produces a "create" ticket. A `create` value in `target_state` means the matching repository check is `not_started`.

## Phase gate

One tool in `tools/` runs locally and in CI, and reports each stage below per `target_state` section. It reads the data files, `decisions/`, and the catalogs. It does not hold back `target_state.yaml`: the decision agent writes that file on every run, with `pending_decision` for whatever is outstanding, so a target field can never block the decision it depends on. Rules that need `will_migrate` or the environments read them from `decisions`, and a repository with no decided `will_migrate` counts as migrating.

### Decisions stage

A decision passes when its file validates against its catalog schema, no item is `open` or `stale`, and its catalog `rules` pass. `obsolete` items are ignored.

A `target_state` section is settled when every decision that feeds it passes, it has no empty, `unknown`, or `pending_decision` values, and rerunning the decision agent changes nothing. `create` passes. Parts of a TLA can move ahead while other decisions are open.

### Readiness stage

A check passes when, if it applies:

1. `readiness.yaml` has a result for the check, and for each environment in `target_state.environments` if the check is environment-scoped.
2. No result has status `unknown`.
3. `detail` satisfies the catalog's allowed values. For example, `infrastructure_repo` has a `strategy` from the catalog list.

`requested` passes: the status is known, and the outstanding request becomes a follow-up ticket. A check that has not passed blocks only the transformations that depend on it.

### Discovery complete

Discovery is complete for the TLA when:

1. Every decision is made.
2. `target_state.yaml` has no empty, `unknown`, or `pending_decision` values.
3. Every open question linked from `open_questions_url` is closed.

### Malformed input

The tool must treat a missing or malformed file, or a missing, null, scalar, or non-mapping item or check result, as a gate failure rather than an error, and it needs a malformed-input test case. Each rule does the same for the values it reads, such as an absent, null, scalar, or non-mapping `attributes_consumed`, `permissions`, `actions`, or `representable_as_role`, and each needs its own malformed-input test case.

## Deferred

These were considered and intentionally left for a later revision:

- `current_state` coverage for batch or scheduled jobs, observability, and CI/CD pipelines.

