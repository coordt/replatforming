# Target State

`target_state.yaml` is fully computed by the decision agent and never edited by hand. Every field comes from a [decision](data-decisions.md#decisions) or from `tla_info.yaml`. The file is rewritten on every run, and a field that depends on an `open` or `stale` item is `pending_decision`.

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
- **infrastructure_repos:** A list of infrastructure repository URLs, or `create`, from the [infrastructure decision](data-decisions.md#infrastructure-decision).
- **isolation_zone_repo:** The isolation zone repository URL, or `create`, from the [infrastructure decision](data-decisions.md#infrastructure-decision).
- **networks:** A [network and naming](#network-and-naming) record, copied from `tla_info.target_networks`.
- **application_repos:** A mapping of application repository names to [application repo records](#application-repo-records).
- **target_platform:** `aca` or `ckp`, from the [target platform decision](data-decisions.md#target-platform-decision).
- **environments:** A list of environments used in the target state, from the [target platform decision](data-decisions.md#target-platform-decision). For example, `DEV`, `UAT`, `PROD`.
- **regions:** A list of target regions, copied from `tla_info.target_regions`.
- **infrastructure:** Requirements for building the [infrastructure](#infrastructure), from the [infrastructure decision](data-decisions.md#infrastructure-decision).
- **key_vault_secrets:** A list of [Key Vault secret](#target-configuration) records, computed from [config decisions](data-decisions.md#config-decisions).
- **app_config_keys:** A list of [App Config key](#target-configuration) records, computed from [config decisions](data-decisions.md#config-decisions).
- **retired_config:** A list of [retired configuration](#retired-configuration) records, computed from the `remove` [config decisions](data-decisions.md#config-decisions).
- **capabilities:** A list of [target capability](#target-capabilities) records, computed by applying the capability rules in `reference/` to the current state and the decisions.
- **data_storage:** A list of [target data store](#target-data-stores) records, from the [data storage decision](data-decisions.md#data-storage-decision).
- **integrations:** A list of [target integration](#target-integrations) records, from the [integrations decision](data-decisions.md#integrations-decision).
- **workload_identity:** A map of environment name to the identity that calls the directory and other Azure services, from the [directory lookup decision](data-decisions.md#identity-and-authorization-decisions). See [Target identity and authorization](#target-identity-and-authorization).
- **authorization:** Roles, claims, and APIM policy references, from `decisions/authorization.json`. See [Target identity and authorization](#target-identity-and-authorization).
- **runtime_profile:** A map of an environment name to a map of repository name to a target runtime profile record, from the [runtime profile decision](data-decisions.md#runtime-profile-decision). It has the same `instances`, `cpu`, `memory`, `assumptions`, and `notes` fields as the current state [runtime profile](data-current-state.md#runtime-profile), and its `assumptions` explain how the sizing was derived from the current state. It also has these target-only fields:
  - **storage:** Disk or persistent storage required, or `unknown`.
  - **autoscaling:** Optional record with `min` and `max` instance counts. If absent, `instances` is fixed.
  - **by_region:** Optional map of region name to a record with `instances` and `autoscaling`. Keys must match `regions`. If absent, the values apply to each region.

## Sections and fingerprints

A **section** is a top-level `target_state` field, except `application_repos`, where each repository is its own section, named `application_repos.<repository>`. The decision agent writes each section's fingerprint to `meta.fingerprints` on every run. Tickets copy the fingerprints of the sections they read, which is how the [Transformation phase](flow-transformation.md#transformation-phase) tells a stale ticket from a current one.

A section fingerprint is the hash of the section's canonical YAML. It includes `pending_decision` values, so a section that settles gets a new fingerprint.

`meta.reference_version` records the version of `reference/` the decision agent applied. A TLA pins its version: a run uses the pinned version, and moving the pin is a decision for that TLA. A rule change in `reference/` therefore does not rerun finished TLAs until their pin moves.

## Network and Naming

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

The target names and locations that [readiness](data-readiness.md#readiness) checks derive from. A value not yet found in the evidence is `unknown`, and any check that depends on it cannot be investigated.
This is a map of environment name to a record. Keys must match `target_state.environments`.

- **subscription:** The target Azure subscription.
- **hostnames:** Hostnames the application is reached at, which are the certificate subjects.
- **vnet:** The target virtual network.
- **subnets:** The target subnet, used as the source or destination of firewall flows.

## Target Configuration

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

All three lists are computed from the [config decisions](data-decisions.md#config-decisions) and are not edited by hand. `key_vault_secrets` and `app_config_keys` also record their [consumers](#producer-consumer-links). Each environment has its own Key Vault, App Config store, and Helm values, so a record applies to every environment in its `environments` list and keeps the same name in each. Environment names are matched to `target_state.environments`. A `remove` decision produces a [retired configuration](#retired-configuration) record instead. While any config item is `open` or `stale`, `key_vault_secrets`, `app_config_keys`, and each `helm_values` are `pending_decision`.

- **helm_values:** Under each application repo. A list of records with `key` (the decision's `target_name`), `item` (the decision item ID), and `environments`.
- **key_vault_secrets:** A TLA-level list of records with `name` (the decision's `target_name`), `delivery`, `items` (a list of decision item IDs, more than one when repositories share a secret), `environments`, and `consumers`.
- **app_config_keys:** A TLA-level list of records with `key` (the decision's `target_name`), `items` (a list of decision item IDs, more than one when repositories share a key), `environments`, and `consumers`.

### Producer-consumer links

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

### Retired configuration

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

## Target Capabilities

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

What the code does in the target state, one record per capability. It is computed from the repository [capabilities](data-current-state.md#repository-capabilities), the capability rules in `reference/`, and the decisions.

- **capability:** An id from the capability catalog in `reference/`.
- **status:** `retained`, `replaced`, `retired`, or `new`.
- **replaces:** For `replaced` and `new` capabilities, the current capability it takes over from. Optional.
- **repositories:** Repositories that provide or rely on the capability.
- **decisions:** IDs of the decisions the status depends on. Optional.
- **reason:** Required for `retired`.
- **contract:** The configuration contract: the logical settings the capability needs, never values. Absent when the capability needs none. Each record has:
  - **setting:** The logical name, from the capability rule in `reference/`.
  - **purpose:** What it is for.
  - **sensitivity:** `secret`, `not_secret`, or `unknown`. A hint, not a ruling: the human decides the destination in a [config decision](data-decisions.md#config-decisions).
  - **required:** `true` or `false`.
  - **item:** The ID of the `new` config item that binds the setting to a concrete name and store.

A required setting with no `item` is a gate failure, so a setting cannot be forgotten. Retired capabilities drive [retired configuration](#retired-configuration).

## Target Identity and Authorization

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

## Application Repo Records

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

- **will_migrate:** true/false on whether this repository will be migrated, from the [will migrate decision](data-decisions.md#will-migrate-decision). Some repos are for old or replaced infrastructure or dependencies and do not require migration.
- **mirror_repo_url:** The URL of the mirrored repository, or `create`, from the [will migrate decision](data-decisions.md#will-migrate-decision). Absent when `will_migrate` is false.
- **helm_values:** The Helm values for this repository, from [target configuration](#target-configuration).

## Infrastructure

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

### Infrastructure Configuration

- **needed:** true/false on whether this configuration is required by the infrastructure.
- **rationale:** Any notes on the decision of why `needed` is true or false.

## Target Data Stores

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

One record per [data store](data-current-state.md#data-stores) record that is not retired, computed from the [data storage decision](data-decisions.md#data-storage-decision).

## Target Integrations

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

One record per [integration](data-current-state.md#integrations) that is not retired, computed from the [integrations decision](data-decisions.md#integrations-decision). `destinations` has the same shape as the current state record, with keys matching `target_state.environments`.
