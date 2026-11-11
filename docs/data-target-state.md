# Target State

`target_state.yaml` is fully computed by the decision agent and never edited by hand. Every field comes from a [decision](data-decisions.md#decisions), from `tla_info.yaml`, or, for `capabilities`, from the rules in `reference/` applied to the current state and the decisions. The file is rewritten on every run from the current `reference/`, so a rule change applies on the next run and may reopen the parts it affects. Completion is tracked per [part](#parts) and environment by the [phase gate](data-phase-gate.md#gate-scope). A field that depends on an `open` or `stale` item is `pending_decision`.

The target state is rolled out in [parts](#parts), per environment, so its fields are not all available at once.

Example:
```yaml
meta:
  schema_version: "1.0"
  fingerprints:
    infrastructure.DEV: 3a91c0e2
    infrastructure.PROD: 5d2e7f10
    application.DEV.reponame1: 71d4b8fa
    application.DEV.reponame2: c05e19b3
    # ...one entry per part and environment, and per repository for the application part
infrastructure_repos:
  - https://github.com/example/tst-infra
isolation_zone_repo: create
on_prem_access_required: true
networks: ...
application_repos:
  reponame1:
    will_migrate: true
    mirror_repo_url: create
    helm_values: ...
  reponame2:
    will_migrate: false
  reponame3:
    will_migrate: pending_decision
target_platform: ckp
environments:
  - DEV
  - UAT
  - PROD
environment_mapping:
  DEV: DEV
  UAT: UAT
  PROD: PROD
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
flows: ...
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
deployment:
  PROD:
    reponame1:
      workloads:
        - name: reponame1
          process_type: web
          image: pending_decision
          ports: [8080]
          probes:
            liveness: {type: http, port: 8080, path: /health, period_seconds: 15, timeout_seconds: 10}
            startup: {type: http, port: 8080, path: /health, period_seconds: 10, failure_threshold: 12}
          ingress:
            host: reponame1.example.com
            path: /api
            service_port: 8080
```

## Fields

- **meta.fingerprints:** A map of section name to fingerprint, written by the decision agent. See [Sections and fingerprints](#sections-and-fingerprints).
- **infrastructure_repos:** A list of infrastructure repository URLs, or `create`, from the [infrastructure decision](../reference/decisions.yaml).
- **isolation_zone_repo:** The isolation zone repository URL, or `create`, from the [infrastructure decision](../reference/decisions.yaml).
- **on_prem_access_required:** `true` or `false`, derived from the solution design document (SDD) evidence. It is `true` when the target state needs access to the on-prem network. When `true`, `networks` includes the `on_prem` record from `reference/networks.yaml`.
- **networks:** A map of environment name to a list of [network records](#network-and-naming). Azure records come from `tla_info.deployed_networks` and the [deployed evidence](#deployed-evidence). The `on_prem` record comes from `reference/networks.yaml` when `on_prem_access_required` is `true`. The `ckp_cluster` record comes from `reference/networks.yaml` and the `ckp_cluster` decision, which a human makes when `target_platform` is `ckp`.
- **application_repos:** A mapping of application repository names to [application repo records](#application-repo-records).
- **target_platform:** `aca` or `ckp`, from the [target platform decision](../reference/decisions.yaml).
- **environments:** A list of environments used in the target state, from the [target platform decision](../reference/decisions.yaml). For example, `DEV`, `UAT`, `PROD`. This is also the rollout order.
- **environment_mapping:** A map of each target environment name to the `current_state.environments` name it replaces, or `new`. Every other file (`networks`, `readiness`, `runtime_profile`, `key_vault_secrets`, and the `environments` lists) uses the target names, and the gate fails on a name that matches no target environment.
- **regions:** A list of target regions, copied from `tla_info.target_regions`.
- **infrastructure:** Requirements for building the [infrastructure](#infrastructure), from the [infrastructure decision](../reference/decisions.yaml).
- **key_vault_secrets:** A list of [Key Vault secret](#target-configuration) records, computed from [config decisions](../reference/decisions.yaml).
- **app_config_keys:** A list of [App Config key](#target-configuration) records, computed from [config decisions](../reference/decisions.yaml).
- **retired_config:** A list of [retired configuration](#retired-configuration) records, computed from the `remove` [config decisions](../reference/decisions.yaml).
- **capabilities:** A list of [target capability](#target-capabilities) records, computed by applying the capability rules in `reference/` to the current state and the decisions.
- **data_storage:** A list of [target data store](#target-data-stores) records, from the [data storage decision](../reference/decisions.yaml).
- **integrations:** A list of [target integration](#target-integrations) records, from the [integrations decision](../reference/decisions.yaml).
- **flows:** A computed list of [network flows](#network-flows) covering the integrations and data stores that cross networks, in the [application part](#parts).
- **workload_identity:** A map of environment name to the identity that calls the directory and other Azure services, from the [directory lookup decision](../reference/decisions.yaml). See [Target identity and authorization](#target-identity-and-authorization).
- **authorization:** The token contract, roles, claims, APIM policy references, identity crosswalk, and external user identity, from `decisions/authorization.json`. See [Target identity and authorization](#target-identity-and-authorization).
- **runtime_profile:** A map of an environment name to a map of repository name to a target runtime profile record, from the [runtime profile decision](../reference/decisions.yaml). It has the same `instances`, `cpu`, `memory`, `assumptions`, and `notes` fields as the current state [runtime profile](data-current-state.md#runtime-profile), and its `assumptions` explain how the sizing was derived from the current state. It also has these target-only fields:
  - **storage:** Disk or persistent storage required, or `unknown`.
  - **autoscaling:** Optional record with `min` and `max` instance counts. If absent, `instances` is fixed.
  - **by_region:** Optional map of region name to a record with `instances` and `autoscaling`. Keys must match `regions`. If absent, the values apply to each region.
- **deployment:** A map of an environment name to a map of repository name to a [deployment record](#deployment), from the [deployment decision](../reference/decisions.yaml). Present only when `target_platform` is `ckp`. Sizing stays in `runtime_profile`.

## Sections and fingerprints

A **section** follows the [parts](#parts). Each environment has one infrastructure section, named `infrastructure.<environment>`, and one application section per repository, named `application.<environment>.<repository>`. A section covers the fields of its part, limited to that environment and repository, so a change in one environment's infrastructure does not change another environment's fingerprints. TLA-level fields such as `infrastructure_repos`, `environments`, and `regions` belong to every infrastructure section that reads them. The decision agent writes each section's fingerprint to `meta.fingerprints` on every run. Tickets copy the fingerprints of the sections they read, which is how the [Transformation phase](flow-transformation.md#transformation-phase) tells a stale ticket from a current one.

A section fingerprint is the hash of the section's canonical YAML. It includes `pending_decision` values, so a section that settles gets a new fingerprint.

There is no version pin on `reference/`. Every run uses the current `reference/`, so a rule or catalog change applies on the next run.

## Parts

The target state has two parts per environment. Each part is tracked and gated separately, see the [phase gate](data-phase-gate.md#gate-scope).

- **Infrastructure part:** `infrastructure_repos`, `isolation_zone_repo`, `infrastructure`, `data_storage`, `networks`, `workload_identity`, and `key_vault_secrets`.
- **Application part:** `application_repos`, `app_config_keys`, `retired_config`, `capabilities`, `integrations`, `flows`, `authorization`, `runtime_profile`, and `deployment`.

Environments are chained in the order of `target_state.environments`. The application part for an environment waits for that environment's infrastructure part to be deployed, and an environment waits for the previous environment to be finished. Planning takes these as dependencies. See [Planning](flow-planning.md).

### Deployed evidence

Once an environment's infrastructure is deployed, the `infrastructure_deployed` [readiness check](data-readiness.md#infrastructure-and-registration-checks) triggers a post-deployment investigation, a [discovery](flow-discovery.md) mode. It writes `evidence/deployed/<environment>.yaml` and nothing else. That file is the only source of the endpoints and the deployed Azure values for `networks` and `flows`, and it confirms the `tla_info.deployed_networks` entries. Until it exists, `flows` for that environment is `pending_evidence`, and the rest of the application part is computed as usual.

## Network and Naming

Example:
```yaml
networks:
  DEV:
    - name: tst-dev-cluster
      kind: ckp_cluster
      namespace: orders
      subscription: tst-dev-sub
      hostnames:
        - orders.dev.example.com
      egress_ranges: [10.30.0.0/24]
    - name: tst-dev-vnet
      kind: azure
      subscription: tst-dev-sub
      vnet: tst-dev-vnet
      subnets: [tst-dev-data-subnet]
      ranges: [10.20.2.0/24]
    - name: corp-datacenter
      kind: on_prem
      ranges: [10.20.1.0/24]
```

The target names and locations that [readiness](data-readiness.md#readiness) checks derive from. A value not yet found in the evidence is `unknown`, and any check that depends on it cannot be investigated.
This is a map of environment name to a list of network records. Keys must match `target_state.environments`, and `name` is unique within an environment. Sources by kind:

- `azure`: `tla_info.deployed_networks`, with values confirmed by the [deployed evidence](#deployed-evidence).
- `on_prem`: `reference/networks.yaml`, present only when `on_prem_access_required` is `true`.
- `ckp_cluster`: `reference/networks.yaml`, with the cluster, hostnames, and namespace from the human [ckp_cluster decision](../reference/decisions.yaml), which is triggered when `target_platform` is `ckp`. There is no `ckp_cluster` record for `aca`, which deploys into the `azure` networks.

`reference/networks.yaml` is a shared catalog, not stored per TLA. `on_prem` records are keyed by target environment. `ckp_cluster` records are keyed by `business_unit_abbr` from the [business unit decision](../reference/decisions.yaml), then target environment, and each key holds a list of candidate clusters. The file currently holds placeholder values only.

- **name:** The name flows use to refer to the network.
- **kind:** `ckp_cluster`, `azure`, or `on_prem`.
- **subscription:** The Azure subscription, for `ckp_cluster` and `azure`.
- **hostnames:** On the `ckp_cluster` record, the hostnames the application is reached at, which are the certificate subjects. From the `ckp_cluster` decision.
- **namespace:** On the `ckp_cluster` record, the cluster namespace. From the `ckp_cluster` decision.
- **egress_ranges:** On the `ckp_cluster` record, the addresses the application's traffic comes from. They are the source of firewall flows.
- **vnet, subnets:** For `azure`, the virtual network and its subnets.
- **ranges:** The address ranges of the network.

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

All three lists are computed from the [config decisions](../reference/decisions.yaml) and are not edited by hand. `key_vault_secrets` and `app_config_keys` also record their [consumers](#producer-consumer-links). Each environment has its own Key Vault, App Config store, and Helm values, so a record applies to every environment in its `environments` list and keeps the same name in each. Environment names are matched to `target_state.environments`. A `remove` decision produces a [retired configuration](#retired-configuration) record instead. While any config item is `open` or `stale`, `key_vault_secrets`, `app_config_keys`, and each `helm_values` are `pending_decision`.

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
  - **sensitivity:** `secret`, `not_secret`, or `unknown`. A hint, not a ruling: the human decides the destination in a [config decision](../reference/decisions.yaml).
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
    required_roles: [MMD.Admin]
    by_environment:
      PROD:
        issuer: https://login.microsoftonline.com/<tenant-id>/v2.0
        audience: api://tst-orders
        tenant: <tenant-id>
  roles: [MMD.Admin]
  claims: [oid, tid]
  apim_policies: [issuer, audience, tenant, allowed_callers, required_roles]
  identity_crosswalk:
    from: employee_id
    to: [oid, tid]
  external_user_identity:
    provider: ping
    subject_claim: sub
```

Both are computed from decisions and are not edited by hand. While any item they depend on is `open` or `stale`, they are `pending_decision`.

- **workload_identity:** A map of environment name to a record with `type` and `permissions`, from the `directory_lookup` decision. Keys match `target_state.environments`. Absent when no attribute is an `approved_directory_lookup`.
- **authorization.token_contract:** From the `token_contract` item. `issuer`, `audience`, and `tenant` are computed per environment.
- **authorization.roles:** The `app_role` of every `authorization` item decided `app_role`, from [App Role naming](../reference/app-role-naming.md) or a human override. Role definitions only. Assigning principals to roles happens in Entra after deployment and is a readiness concern.
- **authorization.claims:** Fed by the `token_claim` targets of the [LDAP attributes decision](../reference/decisions.yaml) and by the `oid` and `tid` claims that `identity_crosswalk` requires.
- **authorization.apim_policies:** The checks APIM enforces, computed from `token_contract`: issuer, audience, tenant, `allowed_callers`, and `required_roles` when set. There is no decision for it, and APIM enforces nothing else.
- **authorization.identity_crosswalk:** From the `identity_crosswalk` item. Absent when no lookup consumes the old directory key.
- **authorization.external_user_identity:** From the `external_user_identity` item, with the fields defined in the [decision catalog](../reference/decisions.yaml), which are minimal and incomplete. Absent when no action has `caller_type: external_user`.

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

- **will_migrate:** true/false on whether this repository will be migrated, from the [will migrate decision](../reference/decisions.yaml). It is `pending_decision` until that decision is `decided`, for every repository. Some repos are for old or replaced infrastructure or dependencies and do not require migration.
- **mirror_repo_url:** The URL of the mirrored repository, or `create`, from the [will migrate decision](../reference/decisions.yaml). Absent when `will_migrate` is false.
- **helm_values:** The Helm values for this repository, from [target configuration](#target-configuration).

## Deployment

Example: see `deployment` under [Fields](#fields).

Standard Kubernetes workloads for each repository in each environment, replacing the PCF manifest. It is computed from the `deployment` decision, which applies [`reference/pcf-to-k8s-mapping.yaml`](../reference/pcf-to-k8s-mapping.yaml) to the current state. It does not hold sizing (`runtime_profile`), configuration (`helm_values`, App Config, Key Vault), or the chart's value key paths; the Transformation phase maps this record to the chart. Each workload renders to a Deployment, plus a Service and Ingress when it has `ingress`. While the decision item is `open` or `stale`, the record is `pending_decision`.

- **workloads:** A list of workload records.
  - **name:** Unique within the repository.
  - **process_type:** The PCF process type, such as `web` or `worker`.
  - **image:** The container image, or `pending_decision` until the mirror repository's pipeline produces it.
  - **command, args:** Container command and arguments. Absent when the image entrypoint runs.
  - **ports:** Container ports. Defaults to `[8080]`.
  - **probes:** Optional `liveness`, `readiness`, and `startup` records with `type` (`http` or `tcp`), `port`, `path` (http only), `period_seconds`, `timeout_seconds`, and `failure_threshold`.
  - **containers:** Extra (sidecar) containers with `name`, `image`, `command`, and `memory`. Absent unless a human decided to keep a sidecar.
  - **ingress:** Optional record with `host`, `path`, `service_port`, and `annotations`. Absent for a workload with no routes.
  - **termination_grace_seconds:** Optional.
  - **labels, annotations:** Optional maps, from the manifest `metadata`.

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

One record per [data store](data-current-state.md#data-stores) record that is not retired, computed from the [data storage decision](../reference/decisions.yaml).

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

One record per [integration](data-current-state.md#integrations) that is not retired, computed from the [integrations decision](../reference/decisions.yaml). `destinations` has the same shape as the current state record, with keys matching `target_state.environments`.

## Network Flows

Example:
```yaml
flows:
  - environment: DEV
    kind: integration
    item: integrations.nightly-settlement-file
    source_network: tst-dev-cluster
    destination_network: corp-datacenter
    destination:
      ip: 10.20.1.5
      ports: [22]
```

The input to the `firewall_requests` readiness check. It is computed, never edited by hand, with one record per environment for each target integration and each target data store that is not retired, and only where the source and destination networks differ.

- **source_network:** The name of the `ckp_cluster` network record, whose `egress_ranges` are the source.
- **destination_network:** The name of the network record containing the destination. For an on-prem destination, it is the record whose `ranges` contain the endpoint address.
- **destination:** For an integration, the record in its `destinations`. For a data store moving to Azure, the endpoint and port from the [deployed evidence](#deployed-evidence). For a data store that stays on-prem, the endpoint from a human decision.

Until the deployed evidence exists for the environment, the environment's flows are `pending_evidence`.
