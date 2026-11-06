# Replatform discovery data model proposal

This document proposes the canonical model for replatforming on-prem applications to Azure.

## Evidence-First Architecture

The core principle is that all migration decisions must be evidence-based.

- Evidence is gathered and structured first.
- Discovery decisions are computed from that evidence.
- Rendered summaries are views of the computed discovery state.

This information is stored per TLA in the following files under `data/<tla>/`:

| File | Contents |
| --- | --- |
| `tla_info.yaml` | Metadata about the TLA that can be derived from existing static sources such as ServiceNow and a Solution Design Document. See [Discovery](#discovery) |
| `current_state.yaml` | Data found from deep dives on the existing infrastructure and code. It should provide a comprehensive description of the current state, including hints on where replatforming work is required. See [Current State](#current-state) |
| `target_state.yaml` | Data representing the desired target state when the replatforming is complete. See [Target State](#target-state) |
| `decisions/` | Human decisions about the discovered current state, one JSON file per domain, such as `config.json`. Each decidable item has an agent `suggested` value and a human `decided` value. They are made after `current_state` and before `readiness` and `target_state`. See [Decisions](#decisions) |
| `readiness.yaml` | Investigated status of external prerequisites for the target state, such as the Isolation Zone, app registration, certificates, and firewall requests. See [Readiness](#readiness) |
| `transitions.yaml` | Steps required to get from the `current_state` to the `target_state`, computed using `readiness`. Cannot be populated until the readiness phase gate passes. Reserved. See [Transitions](#transitions) |
| `history.jsonl` | An append-only list of JSON records explaining the changes made to the above files |

The files are split by group because they are written by different actors (investigation passes, rules, humans) at different times. Splitting avoids merge conflicts between parallel writers and keeps each file small as the number of repositories grows.

## Conventions

### Unknown values

`unknown` (lowercase) is a valid value for any field in `current_state` unless stated otherwise. Enumerated values are lowercase snake_case.

`pending_decision` (lowercase) is a valid value for a `target_state` field that depends on a decision in `decisions/` that is `open` or `stale`. It is not an unknown: the fact is known, and a human choice is outstanding. See [Decisions](#decisions).

### Repository identity

A repository's *name* is its identity. `tla_info.application_repos` seeds the list of repositories from static sources. `current_state.repositories` and `target_state.application_repos` are keyed by the same repository name. Other groups refer to repositories by that name and do not repeat repository details.

### Value-free data

`current_state`, `decisions/`, and `readiness.yaml` never contain configuration or secret values. They record names, locations (a file path, environment variable name, or vault path), and metadata only. A vault path such as `kv/tst/prod/db-password` is fine; the password is not. An evidence `source` points to where a key was found and never quotes its value. The Helm values files and Key Vaults are the source of truth for values.

### Environments and profiles

An **environment** is a deployed place named in `current_state.environments`, such as `DEV`, `UAT`, or `PROD`. A **profile** is an application-level selector the code uses to choose a set of configuration, such as a Spring profile. A profile may be used in several environments, and an environment may use several profiles. Config items record both as lists: the environment says where the item is used, and the profile says which configuration set the application loads it from.

### Evidence Wrapper

Many `current_state` fields may be written either as a plain value or as an evidence-wrapped value:

Plain value:
```yaml
repositories:
  reponame1:
    description:
      runtime: Java 8
```

Evidence wrapped:
```yaml
repositories:
  reponame1:
    description:
      runtime:
        value: Java 8
        evidence:
        - source: pom.xml     # file path, URL, or document name
          date_checked: "2026-10-15"
```

Tools reading these files must accept both forms. A plain value means no evidence has been recorded.

- **value:** The value of the field
- **evidence:** A list of evidence records that show where evidence was found.

An **evidence record** has:

- **source:** The file path, URL, or document the finding came from.
- **date_checked:** The date the evidence was gathered in `YYYY-MM-DD` format.
- **kind:** Optional. What sort of finding the evidence is, so a reader can tell a library default from behavior that is in effect. One of `source_code` (a dependency declaration, import, call site, or literal in the repository source), `source_default` (a default value in code or a library that nothing overrides), `effective_config` (resolved configuration that applies at runtime), `test` (a test that asserts the behavior), `live_behavior` (observed in a running system), or `document` (a claim in an SDD, CMDB entry, README, or similar). Absent means unspecified. Provenance such as `sdd`, `cmdb`, or `owner-decision` stays in the `source` text. `kind` applies to every evidence record, including the ones in `decisions/` and `readiness.yaml`.

When a value is `unknown`, evidence should say where it was looked for. Re-running an investigation appends evidence and never deletes or overwrites an existing record, even when the new finding conflicts with it.

### Metadata

Every file will have a `meta` section with the following fields:

- **schema_version:** The version number of the schema used to generate this file.
- **last_modified:** The ISO 8601 UTC timestamp when the data was last modified. This is a convenience, as the file is stored in a Git repository for history tracking.

## TLA Info
Example:
```yaml
meta:
  schema_version: 1.0
  last_modified: 2027-01-01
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
- **open_questions_url:** Questions that require resolution before the target state can be fully populated and work can continue. The questions are GitHub issues and linked to the issue represented in this URL. Open question management is still experimental and will be addressed in a separate proposal.
- **health_notifications:** Name and email records for recipients of health notifications.
- **application_repos:** A mapping of repository name to URL. The repository name is used in other sections.

Typical sources of evidence for this section are:

- A Solution Design Document
- A ServiceNow CMDB entry
- A summary of a meeting

## Current State
Example:
```yaml
meta:
  schema_version: 1.0
  last_modified: 2027-01-01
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
- **runtime_profile:** A map of an environment name to a [runtime profile](#runtime-profile) record.

### Repositories

Example
```yaml
repositories:
  reponame1:
    url: https://github.com/example/repo-name-1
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

`ldap_lookups`, `ntappsec`, and `authorization` each accept `none` (inspected, nothing found) or `unknown` (not inspected) as the whole value. There is no separate accounting record. The [decisions gate](#phase-gate) requires a value for every repository with `will_migrate: true`.

#### Repository Description

Example:
```yaml
repositories:
  reponame1:
    description:
      type: App Service
      runtime: Java 8
      framework: Spring Boot 3.2
      summary: This is an app service.
```

A record from doing a "description" investigation pass during discovery. Its purpose is to provide a high-level summary of the repository.

- **type:** The classification of this repository, such as "App service", "Infrastructure", "Library", "Configuration". If uncertain, use `unknown`. Accepts an [evidence-wrapped value](#evidence).
- **runtime:** Java/Typescript/Python/etc. and the targeted version, if applicable. Accepts an [evidence-wrapped value](#evidence).
- **framework:** Spring Boot/Django/React/etc. and the targeted version, if applicable. Accepts an [evidence-wrapped value](#evidence).
- **summary:** A short description of the repository's use. Highlight anything that could impact deploying in the cloud, including libraries dedicated to running in PCF. Runtime behavior records logging, probe, shutdown, and local filesystem behavior; how config is loaded is in [config behavior](#repository-config-behavior) and the config items are in [config items](#repository-config-items), not here. Accepts an [evidence-wrapped value](#evidence).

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

A record from doing a "runtime behavior" investigation pass during discovery. It answers, in structured form, the cloud-readiness questions that `description.summary` otherwise covers only as free text. Every field accepts `unknown` and an [evidence-wrapped value](#evidence-wrapper).

- **logging_destination:** Where logs are written: `stdout`, `file`, `both`, `other`, or `unknown`.
- **liveness_probe:** The liveness endpoint or equivalent is evident in source. If it is present, it should be a record with `port` and `path` fields. Otherwise, use  `absent` or `unknown`.
- **readiness_probe:** The readiness endpoint or equivalent is evident in source. If it is present, it should be a record with `port` and `path` fields. Otherwise, use  `absent` or `unknown`.
- **startup_probe:** The startup endpoint or equivalent is evident in the source. If it is present, it should be a record with `port` and `path` fields. Otherwise, use  `absent` or `unknown`.
- **graceful_shutdown:** Whether the application handles shutdown signals and drains work: `handled`, `not_handled`, or `unknown`.
- **local_filesystem_state:** Whether the application relies on local filesystem state that would not survive a restart or reschedule: `true`, `false`, or `unknown`.
- **is_container_ready:** Is there a Dockerfile, if applicable? Use `true`, `false`, or `n/a`.


#### Repository Vulnerability Scan

Example:
```yaml
repositories:
  reponame1:
    vulnerability_scan:
      value:
        critical: 0
        high: 2
        medium: 5
        low: 11
      evidence:
        - source: scans/reponame1-2027-01-01.pdf
          date_checked: "2027-01-01"
```

Vulnerability scanning is not performed by discovery. Discovery records the scan report that was provided as evidence and the findings it shows.

- **value:** Finding counts by severity (`critical`, `high`, `medium`, `low`), or `unknown` if no scan report has been provided.
- **evidence:** The scan report. `source` is the path or URL of the report document.

#### Repository Dependencies

Example:
```yaml
repositories:
  reponame1:
    dependencies:
      lombok: "1.18.22"
```

A mapping of dependency name to value from doing a "dependency" investigation pass during discovery. It shows all dependencies this repo requires and their versions. Accepts an [evidence-wrapped value](#evidence).

#### Repository Data Coupling

Example when no coupling is found:
```yaml
repositories:
  reponame1:
    data_coupling:
      summary: No DB access points were found via cgc for repository/JPA/JDBC/DataSource/EmtityManager patterns in this module.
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
        - cgc searches were run for `Repository`, `JpaRepository`, `CrudRepository`, `JbdcTemplate`, `EntityManager`, `spring.datasource`, `spring.jpa`, `@Entity`, `@repository`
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

A record from doing a "config behavior" investigation pass during discovery. It describes how the repository loads configuration, so a reviewer can build a mental model of the loading chain before deciding on individual items. Every field accepts `unknown` and an [evidence-wrapped value](#evidence-wrapper).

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
        file: src/main/java/example/DataSourceConfig.java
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

Where runtime configuration and secrets come from today, found by a "config items" investigation pass. A record is identified by the repository and `name`, and it covers every environment and profile where the item is used. On the target platform nothing injects configuration except Helm values and Key Vault, so a field a service binding exposes is recorded as its own item.

- **name:** Name of the item. A [config decision](#config-decisions) refers to it with the repository name.
- **kind:** `env_var`, `file`, `config_server`, `vault`, `cyberark`, `service_binding`, `other`, or `unknown`.
- **location:** Where the item is read from today, such as the environment variable name, file path, or vault path, or `unknown`. Never the value.
- **locations:** Optional map of environment name to `location`, only when it differs by environment.
- **access:** How the code consumes it: `env_var`, `property_injection`, `file_read`, `sdk_call`, `service_binding`, or `unknown`.
- **file:** Optional path of the code that consumes it. Shorthand for a single entry in `consumers` with no capability.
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

One record per directory lookup the repository makes, found by an "LDAP lookup" investigation pass. A lookup is the contract the target replacement must preserve. A value is `none` for the whole list when the repository makes no lookups. Every field accepts `unknown` and an [evidence-wrapped value](#evidence-wrapper).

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
    ntappsec:
      status: present
      evidence:
        - source: pom.xml
          kind: source_code
          date_checked: "2026-10-15"
```

NTAppSec is a Java library, so use is identified from source code. Whenever it is `present`, it is retired completely in the target state, and the record says nothing about what replaces it. The reason is always that it is unnecessary. A value is `none` when the repository was inspected and the library is not used.

- **status:** `present`, `absent`, or `unknown`.
- **evidence:** [Evidence records](#evidence-wrapper). `present` requires at least one record with `kind: source_code`. `document` or `source_default` evidence alone never qualifies. A use that is documented but not confirmed in source is `unknown`, not `absent`. Any `unknown` needs evidence naming the missing artifact or owner.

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

The authorization rules the repository enforces or depends on, such as OES policy, found by an "authorization" investigation pass. A value is `none` when nothing is found. Every field accepts `unknown` and an [evidence-wrapped value](#evidence-wrapper).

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
    lifecycle:
      value: outdated
      evidence:
        - source: https://projectlombok.org/download
          date_checked: 2027-01-01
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
- **lifecycle:** `end_of_life`, `end_of_support`, `outdated`, `current`, or `unknown`.  Accepts an [evidence-wrapped value](#evidence).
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
    upstream_data_flows:
      reponame1: read_write
    downstream_data_flows:
      reponame2: read_only
    schema_migration: liquibase
```

Detailed information regarding the data stores used by the application. Consumers link back to repositories by name; coupling evidence lives with each repository.

- **name:** Name of the data store.
- **category:** Type of data store: `relational`, `key_value`, `document`, `object`, `file`, `search`, `other`.
- **engine:** The data engine being used. For example, Oracle, PostgreSQL, MSSQL. Accepts an [evidence-wrapped value](#evidence).
- **engine_version:** The version of the data engine or `unknown`. Accepts an [evidence-wrapped value](#evidence).
- **hosting:** A record with `provider`, `location`, and `environment` describing where to access the database. `location` is the host name or IP address (and port, if non-default), or `unknown`. `environment` is one of the names in `current_state.environments`. A data store that differs by environment, such as separate DEV, UAT, and PROD servers, is recorded as one data store record per environment, each with its own `hosting.environment`.
- **purpose:** A brief description of what the data store is used for. Accepts an [evidence-wrapped value](#evidence).
- **owner:** The team responsible for managing the data store. Accepts an [evidence-wrapped value](#evidence).
- **upstream_data_flows:** A map of repository names to data access patterns (`read_only`, `read_write`, or `unknown`). Accepts an [evidence-wrapped value](#evidence).
- **downstream_data_flows:** A map of repository names to data access patterns (`read_only`, `read_write`, or `unknown`). Accepts an [evidence-wrapped value](#evidence).
- **schema_migration:** Information about how the schema is migrated, for example `liquibase`, `none`, or `unknown`. Accepts an [evidence-wrapped value](#evidence).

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
    instances: 4
    cpu: 2 vCPU
    memory: 4 GB
    utilization:
      value: CPU typical 30%, peak 65%; memory typical 55%, peak 70%
      evidence:
        - source: monitoring/prod-2027-01.png
          date_checked: "2027-01-01"
    peak_load: unknown
    assumptions: Peak load was not measured.
    notes: Instances are spread across two data centers.
```

Per-environment sizing and topology, used to size the target infrastructure. An environment record sizes the TLA as a whole. When the TLA has several deployable repositories, add a `by_repository` map to the environment record. Its keys are repository names, and each value is a record with the same fields as below (without `by_repository`). Single-service TLAs omit it.

```yaml
runtime_profile:
  PROD:
    instances: 6
    by_repository:
      reponame1:
        instances: 4
        cpu: 2 vCPU
        memory: 4 GB
      reponame2:
        instances: 2
        cpu: 1 vCPU
        memory: 2 GB
```

- **instances:** Number of running instances.
- **cpu:** CPU allocation, or `unknown`.
- **memory:** Memory allocation, or `unknown`.
- **utilization:** Observed CPU and memory use, such as typical and peak percentages, or `unknown`.
- **peak_load:** Observed peak load, such as requests per second or batch volume, or `unknown`.
- **assumptions:** Performance assumptions made when sizing and anything that was not measured.
- **notes:** Anything else notable about the environment.
- **by_repository:** Optional map of repository name to a per-repository record. Fields not set there are not inherited. A per-repository record is complete in itself.

`utilization`, `peak_load`, and `assumptions` accept an [evidence-wrapped value](#evidence-wrapper).

## Target State

Example:
```yaml
meta:
  schema_version: 1.0
  last_modified: 2027-01-01
infrastructure_repos:
  - https://github.com/example/tst-infra
isolation_zone_repo:
networks: ...
application_repos:
  reponame1:
    will_migrate: true
    mirror_repo_url:
    helm_values: ...
  reponame2:
    will_migrate: false
substitutions:
  lombok: lombok-patched
target_platform: CKP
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
workload_identity: ...
authorization: ...
runtime_profile:
  PROD:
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

- **infrastructure_repos:** Optional infrastructure repository URLs. An empty value indicates we need to create one.
- **isolation_zone_repo:** Optional isolation zone repository URL. An empty value indicates we need to create one.
- **networks:** A [network and naming](#network-and-naming) record.
- **application_repos:** A mapping of application repository names to [application repo records](#application-repo-records).
- **substitutions:** A mapping of current state dependency names to the substitution required by the organization or the target state.
- **target_platform:** `ACA` or `CKP`. `CKP` is the default.
- **environments:** A list of environments used in the target state. For example, `DEV`, `UAT`, `PROD`.
- **regions:** A list of target regions. For example, `centralus`, `eastus2`.
- **infrastructure:** Requirements for building the infrastructure.
- **key_vault_secrets:** A list of [Key Vault secret](#target-helm-values-and-key-vault-secrets) records, computed from [config decisions](#config-decisions).
- **workload_identity:** A map of environment name to the identity that calls the directory and other Azure services. Computed from the [directory lookup decision](#identity-and-authorization-decisions), never edited by hand. See [Target identity and authorization](#target-identity-and-authorization).
- **authorization:** Roles, claims, and APIM policy references. Computed from `decisions/authorization.json`, never edited by hand. See [Target identity and authorization](#target-identity-and-authorization).
- **runtime_profile:** A map of an environment name to a target runtime profile record. It has the same `instances`, `cpu`, `memory`, `assumptions`, `notes`, and `by_repository` fields as the current state [runtime profile](#runtime-profile), and its `assumptions` explain how the sizing was derived from the current state. It also has these target-only fields:
  - **storage:** Disk or persistent storage required, or `unknown`.
  - **autoscaling:** Optional record with `min` and `max` instance counts. If absent, `instances` is fixed.
  - **by_region:** Optional map of region name to a record with `instances` and `autoscaling`. Keys must match `regions`. If absent, the values apply to each region.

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

The target names and locations that [readiness](#readiness) checks derive from. An absent or empty value means it hasn't been decided yet, and any check that depends on it cannot be investigated.
This is a map of environment name to a record. Keys must match `target_state.environments`.

- **subscription:** The target Azure subscription.
- **hostnames:** Hostnames the application is reached at, which are the certificate subjects.
- **vnet:** The target virtual network.
- **subnets:** The target subnet, used as the source or destination of firewall flows.

### Target Helm Values and Key Vault Secrets

Example:
```yaml
application_repos:
  reponame1:
    will_migrate: true
    helm_values:
      - key: app.logLevel
        decision: config.reponame1.log-level
        environments: [DEV, UAT, PROD]
key_vault_secrets:
  - name: tst-db-password
    delivery: app_reads_vault
    decisions:
      - config.reponame1.db-password
    environments: [DEV, UAT, PROD]
```

Both lists are computed from the [config decisions](#config-decisions) and are not edited by hand. Each environment has its own Key Vault and its own Helm values, so a record applies to every environment in its `environments` list and keeps the same name in each. Environment names are matched to `target_state.environments`. A `remove` decision produces no record. While any config decision is `open` or `stale`, `key_vault_secrets` and each `helm_values` are `pending_decision`.

- **helm_values:** Under each application repo. A list of records with `key` (the decision's `target_name`), `decision` (the decision ID), and `environments`.
- **key_vault_secrets:** A TLA-level list of records with `name` (the decision's `target_name`), `delivery`, `decisions` (a list of decision IDs, more than one when repositories share a secret), and `environments`.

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

Both are computed from decisions and are not edited by hand. While any decision they depend on is `open` or `stale`, they are `pending_decision`.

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
        decision: config.reponame1.log-level
        environments: [DEV, UAT, PROD]
```

- **will_migrate:** true/false on whether this repository will be migrated. Some repos are for old or replaced infrastructure or dependencies and do not require migration.
- **mirror_repo_url:** Optional URL for the mirrored repository. If `will_migrate` is true and this value is empty, then the mirror must be created.
- **helm_values:** Computed. The Helm values for this repository, from [target Helm values and Key Vault secrets](#target-helm-values-and-key-vault-secrets).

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

## Decisions

### Purpose

Some aspects of the current state need a human choice before the target state can be specified, for example, which configuration keys hold sensitive values. Discovery may suggest an answer, but the human has the final say. Decisions are recorded in `decisions/` so they can be tracked, reviewed, and used as inputs to the target state and to transformations.

A decision is a choice about something discovered. A gap in discovery or investigation is an open question (`open_questions_url`), not a decision.

### File layout

`data/<tla>/decisions/<domain>.json`, one JSON file per domain, with the standard `meta` section. JSON lets a browser-based decision tool read and write the files natively. Each domain file has its own shape, defined by a catalog in `reference/`. Discovery skills and rules raise decisions as open items, and humans may add items by hand. See [Config decisions](#config-decisions) for the first domain and [Identity and authorization decisions](#identity-and-authorization-decisions) for three more. The flow document describes the same rules in `replatform-flow.md`.

### Common rule

Whatever the domain shape, every decidable item has:

- **id:** Stable identifier that `target_state` records cite.
- **suggested:** The agent's suggestion, with evidence records as in the [evidence wrapper](#evidence-wrapper).
- **decided:** The human's answer. Absent until set. An item with no `decided` is `open`. Accepting a suggestion means writing its value into `decided`. Consumers read only `decided`.
- **raised_by:** What caused the item: the catalog trigger ID, the inputs that fired it (other decision IDs, current-state fields, evidence references), and a fingerprint of those inputs. Items added by hand have none.
- **stale / new_suggestion:** Optional. Re-running discovery recomputes the fingerprint. With the same fingerprint nothing changes except that open items get a refreshed `suggested`. With a different fingerprint, a decided item whose fresh suggestion differs gets `stale: true` and `new_suggestion`, and `decided` is never changed. A human clears `stale` by confirming or changing `decided`.
- **obsolete:** Optional. Set by the pass when the trigger no longer fires, for example when the attribute is no longer consumed. The gate ignores `obsolete` items. The pass revives an item if its trigger fires again.

Who decided and when comes from Git history. The decider may vary, and a BSC team member records the decision by committing it.

### Config decisions

`decisions/config.json` holds one decision for each [config item](#repository-config-items), plus any items added by hand. The human answers "what is this key, and where does it go on the target platform?" once per repository and key. The answer spans every environment and profile where the key is used, and the name is the same in each environment.

```json
{
  "meta": { "schema_version": "1.0", "last_modified": "2027-01-01" },
  "items": [
    {
      "id": "config.reponame1.db-password",
      "origin": "discovered",
      "repository": "reponame1",
      "name": "db-password",
      "suggested": {
        "destination": "key_vault_secret",
        "target_name": "tst-db-password",
        "delivery": "app_reads_vault",
        "evidence": [
          { "source": "reponame1/src/main/resources/application.yml", "date_checked": "2026-10-15" }
        ]
      },
      "decided": {
        "destination": "key_vault_secret",
        "target_name": "tst-db-password",
        "delivery": "app_reads_vault"
      }
    },
    {
      "id": "config.reponame1.log-level",
      "origin": "discovered",
      "repository": "reponame1",
      "name": "log-level",
      "suggested": {
        "destination": "helm_value",
        "target_name": "app.logLevel",
        "evidence": [
          { "source": "reponame1/src/main/resources/application.yml", "date_checked": "2026-10-15" }
        ]
      }
    },
    {
      "id": "config.new.app-registration-secret",
      "origin": "new",
      "name": "app-registration-secret",
      "decided": {
        "destination": "key_vault_secret",
        "target_name": "tst-app-registration-secret",
        "delivery": "env_var",
        "reason": "Client secret for the app registration."
      }
    }
  ]
}
```

- **id:** `config.<repository>.<name>`, or `config.new.<name>` for an item with no current source. `new` is reserved and cannot be a repository name.
- **origin:** `discovered` for an item that matches a current state config item, or `new` for an item with no current equivalent, such as an app registration client secret or a certificate. A human adds `new` items by hand. Every current state config item must have a decision, so a discovered item with no decision record fails the gate.
- **repository, name:** The current state key. Absent from `new` items except `name`.
- **suggested / decided:** Records with the fields below. `decided` is absent until a human sets it.
  - **destination:** `helm_value`, `key_vault_secret`, or `remove`. `key_vault_secret` means the item is a secret.
  - **target_name:** The Helm value key path or the Key Vault secret name. Required unless `destination` is `remove`.
  - **delivery:** Required for `key_vault_secret`: `env_var`, `mounted_file`, or `app_reads_vault` (the default). It replaces the injection that PCF service bindings provided.
  - **reason:** Required for `remove` and for `new` items. Explains why the item has no target equivalent or why it is added.

Each environment has its own Key Vault and Helm values, so a decision does not vary by environment. The environments an item applies to come from the current state item, and from the human for `new` items.

The decision tool is a basic HTML page. The user opens a `config.json`, reviews the items, and downloads an updated `config.json` to replace the file. The page needs no server. A decision counts only once the file is committed and passes the [phase gate](#phase-gate). For each item the page shows the current source (`kind`, `location`, `access`, `file`), what happens when the item is missing and how config is loaded (from [config behavior](#repository-config-behavior)), the suggestion with its evidence, and the resulting target in plain language, such as a Helm key path or a Key Vault secret name and its delivery.

### Identity and authorization decisions

Three domain files hold the human choices about identity and authorization. They use the common rule above. The pass raises each item from the [LDAP lookups](#repository-ldap-lookups) and [authorization](#repository-authorization) records.

#### LDAP attributes

`decisions/ldap_attributes.json` holds one item per consumed LDAP attribute, id `ldap.<repository>.<attribute>`. Every attribute in a lookup's `attributes_consumed` needs one.

```json
{
  "id": "ldap.reponame1.department",
  "suggested": { "disposition": "token_claim", "target": "department" },
  "decided": { "disposition": "approved_directory_lookup", "target": "department" }
}
```

- **disposition:** `token_claim`, `approved_directory_lookup`, or `not_needed`.
- **target:** The token claim or Microsoft Graph property. Not required for `not_needed`.

An attribute with no `decided` is unresolved. `suggested` may say there is no recommendation.

#### Directory lookup

`decisions/directory_lookup.json` holds one TLA-level item, id `directory_lookup.<tla>`. It is required only when at least one attribute is `approved_directory_lookup`.

- **mechanism:** `graph_users_api`.
- **calling_identity.type:** Depends on `target_state.target_platform`: `workload_identity` for `CKP`, or `system_assigned` or `user_assigned` for `ACA`.
- **permissions:** Only `User.ReadBasic.All` and `User.Read.All`. `User.ReadBasic.All` covers only `id`, `displayName`, `givenName`, `surname`, `mail`, and `userPrincipalName`. Any other consumed property needs `User.Read.All`. The property-to-permission map lives in `reference/`.

When this decision is decided, the pass raises the new settings as `origin: new` [config decisions](#config-decisions): the Graph host, authority, and scope, and the client ID only for `user_assigned`. They come from the target capability's configuration contract, and each has a `reason` naming `directory_lookup`.

#### Authorization

`decisions/authorization.json` holds these items:

- **One per resource and action**, id `authorization.<repository>.<resource>.<action>`, with `target_role` or `target_claim`, `apim_policy`, and `reason`. `reason` is required for any action that is not `representable_as_role: true`.
- **`authorization.token_contract`**, TLA-level, with `token_type`, `token_version`, `allowed_callers`, and `required_roles` or `required_scopes`. `target_state` computes the per-environment `issuer`, `audience`, and `tenant`.
- **`authorization.identity_crosswalk`**, TLA-level, mapping the old directory key to `oid` plus `tid`. Required only when a lookup consumes the directory key.
- **`authorization.external_user_identity`**, TLA-level. Required only when some action has `caller_type: external_user`. Its fields are defined in the catalog.

### Decision catalog

The types of decisions and the schema of each domain file are defined in `reference/`, so the target-state rules can name the decisions they depend on.

### Phase gate

The decisions gate passes when every file in `decisions/` validates against its catalog schema and no item is `open` or `stale`. Items that are `obsolete` are ignored. Readiness checks may read `decided` values. `readiness.yaml` and `target_state.yaml` cannot be completed until the gate passes. Fields that depend on an open or stale decision are `pending_decision`. The gate also fails when:

- two config decisions share a `target_name` and disagree on `destination` or `delivery`, so a secret shared by repositories cannot be ruled two ways.
- a repository with `will_migrate: true` has no value for `ldap_lookups`, `ntappsec`, or `authorization`.
- an attribute in a lookup's `attributes_consumed` has no `ldap_attributes` decision.
- a consumed attribute outside the `User.ReadBasic.All` set is `approved_directory_lookup` and `User.Read.All` is not in `permissions`, or `permissions` lists `Directory.Read.All` or any write permission.
- an `authorization` item that is not `representable_as_role: true` has no `reason`.
- `ntappsec.status` is `present` without evidence of `kind: source_code`.

The gate is enforced by a single tool in `tools/` that runs locally and in CI. It must treat a missing or malformed file, or a missing, null, scalar, or non-mapping item, as a gate failure rather than an error, and it needs a malformed-input test case. Each rule above does the same for the values it reads, such as an absent, null, scalar, or non-mapping `attributes_consumed`, `permissions`, `actions`, `evidence`, or `representable_as_role`, and each needs its own malformed-input test case.

One ticket is opened per domain file with open or stale items. It closes only when the file has none, and the Git commit, not the ticket, is the decision.

Decisions may also be raised during planning and transformation, for example from readiness results. They use the same files, block the dependent tickets until `decided`, and re-open the gate only for the dependent fields.

## Readiness

### Purpose

Before any transition is planned, discovery must establish the *status* of the external prerequisites the target state depends on, such as whether the Isolation Zone exists or whether certificates have been requested. These are facts about the world, so they follow the evidence-first principle: investigate them, record them with evidence, and then use them to compute transitions.

### File layout

`readiness.yaml` is listed in the [file list](#evidence-first-architecture). It has the standard `meta` section and is written by investigation passes and humans, never computed from other files. `transitions.yaml` contains only steps computed from `target_state`, `current_state`, and `readiness`, and cannot be populated until the [phase gate](#phase-gate) passes.

### Readiness check catalog

The catalog defines which checks exist and how to investigate each. It is shared by all TLAs, not stored per TLA, and is versioned with the schema (for example, `readiness-checks.yaml` at the repository root).

Each catalog entry has:

- **id:** Stable snake_case identifier. It is the key used in `readiness.yaml`.
- **question:** The question the check answers.
- **scope:** `tla` (one result) or `environment` (one result per environment in `target_state.environments`). Region scope is not supported.
- **discovery:** How the answer is found: the source of truth, the query or lookup to perform, and who performs it (`agent` or `human`).
- **detail:** Optional check-specific fields to record, with allowed values.

Adding a check means adding a catalog entry. Existing `readiness.yaml` files then fail the gate until the new check is investigated.

#### Identity and authorization checks

These checks are in `readiness-checks.yaml`. All are scope `environment`:

- `workload_identity`, with `detail.type`.
- `graph_permission_grant`, with `detail.permissions` and `detail.admin_consent`.
- `role_assignments`.
- `entra_sync_scope`.
- `identity_egress`.

For TLAs with external users, the catalog also has `ping_client_registration`, `oes_onboarding`, and `directory_test_identities`. They apply when `authorization.external_user_identity` is required.

### Readiness results

```yaml
meta:
  schema_version: 1.0
  last_modified: 2027-01-01
checks:
  infrastructure_repo:            # scope: tla
    status: done
    detail:
      strategy: brownfield
    evidence:
      - source: https://github.com/example/tst-infra
        date_checked: "2027-01-01"
  app_registration:               # scope: environment
    DEV:
      status: done
      evidence:
        - source: Entra ID app registration "tst-dev"
          date_checked: "2027-01-01"
    UAT:
      status: requested
      ticket: https://github.com/example/replatforming/issues/41
      evidence:
        - source: https://github.com/example/replatforming/issues/41
          date_checked: "2027-01-01"
    PROD:
      status: unknown
      evidence:
        - source: Entra ID app registration search, no match
          date_checked: "2027-01-01"
```

A result has:

- **status:** `unknown`, `not_needed`, `not_started`, `requested`, or `done`.
- **detail:** Check-specific fields defined by the catalog entry.
- **ticket:** Optional URL of the request tracking the work. Expected when status is `requested`.
- **evidence:** A list of [evidence records](#evidence-wrapper). Required for every status. For `unknown`, it records where the answer was looked for. For `not_needed`, it records why.

For `environment`-scoped checks, the result is a map keyed by environment name. The keys must match `target_state.environments`.

### Phase gate

`transitions.yaml` `steps` may be populated only when the gate passes for the TLA. The gate passes when, for every check in the catalog:

1. `readiness.yaml` has a result for the check, and for each environment in `target_state.environments` if the check is environment-scoped.
2. No result has status `unknown`.
3. Every result has at least one evidence record.
4. `detail` satisfies the catalog's allowed values. For example, `infrastructure_repo` has a `strategy` other than `unknown`.

`requested` passes the gate: the status is known, and the outstanding request becomes a follow-up step in `transitions.yaml`.

The gate is enforced by a lint that runs locally and in CI. It must treat a missing or malformed `readiness.yaml`, or a missing, null, scalar, or non-mapping check result, as a gate failure rather than an error, and it needs a malformed-input test case.

The gate does not check evidence age. Each result's `date_checked` remains available for reports.

### Relationship to transitions

`transitions.yaml` steps are computed from three inputs: `target_state` (what is wanted), `current_state` (what exists), and `readiness` (the status of prerequisites). For example, `app_registration.UAT: requested` produces a "follow up on request" step, and `not_started` produces a "create" step. The step format remains out of scope for this proposal.

## Transitions

Out of scope for this proposal. The `transitions.yaml` file name and `transitions` group are reserved; a separate proposal will define them. Steps are computed from `target_state`, `current_state`, and `readiness`, and may be populated only after the [phase gate](#phase-gate) passes.

## Deferred

These were considered and intentionally left for a later revision:

- `current_state` coverage for batch or scheduled jobs, observability, and CI/CD pipelines.

