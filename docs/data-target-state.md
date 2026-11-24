# Target State

`target_state.yaml` is fully computed by the target-state agent and never edited by hand.
Where each field comes from is recorded in the [Lineage map](specs/lineage-map-spec.md),
which `uv run --project tools/rp-schema rp-schema lineage` renders.
Fields come from [decisions](data-decisions.md#decisions), `tla_info.yaml`, rules and catalogs in `reference/`,
and evidence, and some have no defined source yet.
The file is rewritten on every run from the current `reference/`,
so a rule change applies on the next run and may reopen the layers it affects.
Completion is tracked per [layer](#layers) and environment by the [phase gate](data-phase-gate.md#gate-scope).
A field that depends on an `open` or `stale` item is `pending_decision`.

The target state is rolled out in [layers](#layers), per environment, so its fields are not all available at once.

Example:
```yaml
meta:
  schema_version: 1
  fingerprints:
    infrastructure.DEV: 3a91c0e2
    infrastructure.PROD: 5d2e7f10
    application.DEV.reponame1: 71d4b8fa
    application.DEV.reponame2: c05e19b3
    # ...one entry per layer and environment, and per repository for the application layer
infrastructure_repos:
  - https://github.com/example/apm0000001-tst-infrastructure
isolation_zone_repo: https://github.com/example/apm0000001-tst-isolation-zone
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

- **meta.schema_version:** The schema version of the file.
- **meta.fingerprints:** A map of slice name to fingerprint, written by the target-state agent.
  See [Slices and fingerprints](#slices-and-fingerprints).
- **infrastructure_repos:** A list of infrastructure repository URLs, copied from `tla_info.infrastructure_repos`.
  Whether each exists is the `infrastructure_repo` [readiness check](data-readiness.md).
- **isolation_zone_repo:** The isolation zone repository URL, copied from `tla_info.isolation_zone_repo`.
  Whether it exists is the `isolation_zone` [readiness check](data-readiness.md).
- **on_prem_access_required:** `true` or `false`, copied from `tla_info.on_prem_access_required`.
  It is `true` when the target state needs access to the on-prem network.
  When `true`, `networks` includes the `on_prem` record from `reference/networks.yaml`.
- **networks:** A map of environment name to a list of [network records](#network-and-naming).
- **application_repos:** A mapping of application repository names to
  [application repo records](#application-repo-records).
- **target_platform:** `aca` or `ckp`.
- **environments:** A list of environments used in the target state.
  For example, `DEV`, `UAT`, `PROD`.
  This is also the rollout order.
- **environment_mapping:** A map of each target environment name to the `current_state.environments` name it replaces,
  or `new`.
  Every other file (`networks`, `readiness`, `runtime_profile`, `key_vault_secrets`, and the `environments` lists) uses
  the target names, and the gate fails on a name that matches no target environment.
- **regions:** A list of target regions.
- **infrastructure:** Requirements for building the [infrastructure](#infrastructure).
- **key_vault_secrets:** A list of [Key Vault secret](#target-configuration) records.
- **app_config_keys:** A list of [App Config key](#target-configuration) records.
- **retired_config:** A list of [retired configuration](#retired-configuration) records.
- **capabilities:** A list of [target capability](#target-capabilities) records.
- **data_storage:** A list of [target data store](#target-data-stores) records.
- **integrations:** A list of [target integration](#target-integrations) records.
- **flows:** A list of [network flows](#network-flows) covering the integrations and data stores that cross networks,
  in the [application layer](#layers).
- **workload_identity:** A map of environment name to the identity that calls the directory and other Azure services.
  Always present, with no entries when no attribute is an `approved_directory_lookup`.
  See [Target identity and authorization](#target-identity-and-authorization).
- **authorization:** The token contract, roles, claims, APIM policy references, identity crosswalk,
  and external user identity.
  See [Target identity and authorization](#target-identity-and-authorization).
- **runtime_profile:** A map of an environment name to a map of repository name to a target runtime profile record.
  It has the same `instances`, `cpu`, `memory`, `assumptions`,
  and `notes` fields as the current state [runtime profile](data-current-state.md#runtime-profile),
  and its `assumptions` explain how the sizing was derived from the current state.
  It also has these target-only fields:
  - **storage:** Required.
    Disk or persistent storage required, or `unknown`.
  - **autoscaling:** Optional record with `min` and `max` instance counts.
    If absent, `instances` is fixed.
  - **by_region:** Optional map of region name to a record with `instances` and `autoscaling`.
    Keys must match `regions`.
    If absent, the values apply to each region.
- **deployment:** A map of an environment name to a map of repository name to a [deployment record](#deployment).
  Present only when `target_platform` is `ckp`.
  Sizing stays in `runtime_profile`.

## Slices and fingerprints

A **slice** is one [layer](#layers) cut by environment and, in the application layer, by repository.
Each environment has one infrastructure slice, named `infrastructure.<environment>`,
and one application slice per repository, named `application.<environment>.<repository>`.
A slice covers the fields of its layer, limited to that environment and repository,
so a change in one environment's infrastructure does not change another environment's fingerprints.
The TLA-level fields `target_platform`, `environments`, `environment_mapping`, and `regions` are in no layer.
They belong to every slice, infrastructure or application.
`meta` is in no layer either: it holds the fingerprints of the slices.
The target-state agent writes each slice's fingerprint to `meta.fingerprints` on every run.
Tickets copy the fingerprints of the slices they read,
which is how the [Transformation phase](flow-transformation.md#transformation-phase) tells a stale ticket from a current
one.
A node reads the slices its task's `reads` names (see [The task catalog](flow-planning.md#the-task-catalog)).

A slice fingerprint is the first 8 hex digits of the SHA-256 of the slice's canonical JSON,
the same hash as a Decision's.
It includes `pending_decision` values, so a slice that settles gets a new fingerprint.

The fingerprints a ticket or a plan node records exclude the fields sourced from its own task id
(`{task: <task_id>...}`, see [Task Results](data-task-results.md)).
Otherwise completing the task would change a slice the ticket read,
and the done ticket would get a follow-up ticket each time.
The planner computes these fingerprints itself with the same hash; it does not read `meta.fingerprints`.

A slice is **settled** when the [phase gate](data-phase-gate.md#decisions-stage) reports it settled.
A slice is settled for a node when it is settled once the fields sourced from the node's own task are ignored,
so `entra_onboarding(DEV)` does not wait for its own `client_id`.

There is no version pin on `reference/`.
Every run uses the current `reference/`, so a rule or catalog change applies on the next run.

## Layers

The target state has two layers per environment.
Each layer is tracked and gated separately, see the [phase gate](data-phase-gate.md#gate-scope).

- **Infrastructure layer:** `infrastructure_repos`, `isolation_zone_repo`, `on_prem_access_required`, `infrastructure`,
  `data_storage`, `networks`, `workload_identity`, and `key_vault_secrets`.
- **Application layer:** `application_repos`, `app_config_keys`, `retired_config`, `capabilities`, `integrations`,
  `flows`, `authorization`, `runtime_profile`, and `deployment`.

Environments are ordered by `target_state.environments`.
The application tasks for an environment `require` that environment's infrastructure deployment,
and a task marked `environments_in_order` waits for its node in the previous environment.
Both are declared in the task catalog, not implied by the layers.
See [Ordering the work](flow-planning.md#ordering-the-work).

### Deployed evidence

Once an environment's infrastructure is deployed,
the `infrastructure_deployed` [readiness check](data-readiness.md#infrastructure-and-registration-checks) triggers a
post-deployment investigation, a [discovery](flow-discovery.md) mode.
It writes `evidence/tasks/infrastructure_deployed/<environment>.yaml` and nothing else,
and extraction writes the [`infrastructure_deployed` task result](data-task-results.md#infrastructure_deployed) from it.
That result is the only source of the migrated data store endpoints that `flows` needs,
and it confirms the `tla_info.deployed_networks` entries for `networks`.
Until it has an entry for the target environment, `flows` for that environment is `pending_task_result`,
and the rest of the application layer is computed as usual.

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
      cidr: 10.1.1.0/25
      subnets:
        aca-subnet:
          cidr: 10.1.1.0/27
          delegation: Microsoft.App/environments
          description: ACA environment
    - name: corp-datacenter
      kind: on_prem
      ranges: [10.20.1.0/24]
```

The target names and locations that [readiness](data-readiness.md#readiness) checks derive from.
A value not yet found in the evidence is `unknown`, and any check that depends on it cannot be investigated.
This is a map of environment name to a list of network records.
Keys must match `target_state.environments`, and `name` is unique within an environment.
The kinds:

- `azure`: confirmed by the [`infrastructure_deployed` task result](data-task-results.md#infrastructure_deployed).
- `on_prem`: present only when `on_prem_access_required` is `true`.
- `ckp_cluster`: present only when `target_platform` is `ckp`.
  There is no `ckp_cluster` record for `aca`, which deploys into the `azure` networks.
  The subnet delegated to `Microsoft.App/environments` is where `aca` runs, so its VNet is the `aca` flow source.
  On `aca` an environment has at most one such subnet, across all its `azure` records, and validation rejects more.
  On `ckp` delegations are ignored.

`reference/networks.yaml` is a shared catalog, not stored per TLA.
`on_prem` records are keyed by target environment.
`ckp_cluster` records are keyed by `business_unit_abbr`, then target environment,
and each key holds a list of candidate clusters.
The file currently holds placeholder values only.

- **name:** The name flows use to refer to the network.
- **kind:** `ckp_cluster`, `azure`, or `on_prem`.
- **subscription:** The Azure subscription, for `ckp_cluster` and `azure`.
- **hostnames:** On the `ckp_cluster` record, the hostnames the application is reached at,
  which are the certificate subjects.
- **namespace:** On the `ckp_cluster` record, the cluster namespace.
- **egress_ranges:** On the `ckp_cluster` record, the addresses the application's traffic comes from.
  They are the source of firewall flows.
- **cidr:** For `azure`, the address range of the VNet.
- **subnets:** For `azure`, a map of subnet name to `cidr`, optional `delegation`
  (the Azure service the subnet is delegated to, a free string) and optional `description`.
- **ranges:** For `on_prem`, the address ranges of the network.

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

All three lists are computed and are not edited by hand.
`key_vault_secrets` and `app_config_keys` also record their [consumers](#producer-consumer-links).
Each environment has its own Key Vault, App Config store, and Helm values,
so a record applies to every environment in its `environments` list and keeps the same name in each.
Environment names are matched to `target_state.environments`.
A `remove` decision produces a [retired configuration](#retired-configuration) record instead.
While any config item is `open` or `stale`, `key_vault_secrets`, `app_config_keys`,
and each `helm_values` are `pending_decision`.

- **helm_values:** Under each application repo.
  A list of records with `key` (the decision's `target_name`), `item` (the decision item ID), and `environments`.
- **key_vault_secrets:** A TLA-level list of records with `name` (the decision's `target_name`), `delivery`, `items`
  (a list of decision item IDs, more than one when repositories share a secret), `environments`, and `consumers`.
- **app_config_keys:** A TLA-level list of records with `key` (the decision's `target_name`), `items`
  (a list of decision item IDs, more than one when repositories share a key), `environments`, and `consumers`.

### Producer-consumer links

```yaml
key_vault_secrets:
  - name: tst-db-password
    delivery: app_reads_vault
    items: [config.reponame1.db-password]
    environments: [DEV, UAT, PROD]
    consumers:
      - repository: reponame1
```

`consumers` is the runtime producer→consumer link: the secret or key is the producer,
and each record names the `repository` that reads it.
Planning uses these links only as conditions on `requires` edges, and they add no nodes:
a repository's deployment waits for secret migration in an environment only if it consumes a secret delivered there.
Helm values ship with the repository's own deployment, so they need no link.

### Retired configuration

```yaml
retired_config:
  - item: config.reponame1.ldap-url
    retired_capabilities: [directory_lookup]
    consumers:
      - file: src/main/java/example/UserService.java
        capability: directory_lookup
```

One record per `remove` config decision.

- **item:** The config decision item ID.
- **retired_capabilities:** The capabilities that justify the removal.
- **consumers:** The `file` and `capability` records copied from the config record,
  so a removal transformation knows which code to change.

The target-state agent suggests `remove` only when the item has at least one consumer with a `capability`
and every such capability is decided `retire`.
An item with no recorded consumers, or a consumer with no capability, is never suggested for removal,
because it may be a gap in discovery.
A human can still decide `remove`, with a `reason`.

## Target Capabilities

Example:
```yaml
capabilities:
  - capability: directory_lookup
    status: replace
    mechanism: microsoft_graph
    from_mechanisms: [ldap]
    repositories: [reponame1]
    contract:
      - setting: graph_host
        purpose: Microsoft Graph endpoint
        sensitivity: not_secret
        required: true
        item: config.reponame1.graph-host
  - capability: resilience
    status: retire
    from_mechanisms: [hystrix]
    repositories: [reponame1]
    reason: The only protected call is to a service that is retired.
```

What the code does in the target state, one record per capability of the TLA (ADR 0022).
Each record is the TLA's [`capability_disposition`](../reference/decisions.yaml) item
`capability_disposition.{capability}` applied to the
[current capabilities](data-current-state.md#repository-capabilities), with the catalog
[`reference/capabilities.yaml`](../reference/capabilities.yaml) supplying the contract.
Planning diffs current against target capabilities and emits the catalog's transformations for each outcome,
per repository.

- **capability:** The capability id, from the current state.
- **status:** `retain`, `replace`, or `retire`: the decision's `disposition`.
  `replace` means the same capability with a new mechanism.
- **mechanism:** For `replace`, the target mechanism: the decision's `mechanism`,
  a key of the capability's `mechanisms` in the catalog.
- **from_mechanisms:** The mechanisms the code uses today, from the current state.
- **repositories:** Repositories whose current `capabilities` list the id.
- **reason:** Required for `retire`: the decision's `reason`.
- **contract:** The configuration contract of the target mechanism,
  from `capabilities.yaml#contracts.{capability}.{mechanism}`: the logical settings it needs, never values.
  Absent when it needs none.
  Each record has:
  - **setting:** The logical name.
  - **purpose:** What it is for.
  - **sensitivity:** `secret`, `not_secret`, or `unknown`.
    A hint, not a ruling: the human decides the destination in a [config decision](../reference/decisions.yaml).
  - **required:** `true` or `false`.
  - **item:** The ID of the `new` config item that binds the setting to a concrete name and store.

A required setting with no `item` is a gate failure, so a setting cannot be forgotten.
Capabilities with status `retire` drive [retired configuration](#retired-configuration).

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
    allowed_callers: [reponame2]
    required_roles: [MMD.Admin]
    by_environment:
      DEV:
        issuer: https://login.microsoftonline.com/<tenant-id>/v2.0
        audience: 11111111-2222-3333-4444-555555555555
        tenant: <tenant-id>
      UAT:
        issuer: https://login.microsoftonline.com/<tenant-id>/v2.0
        audience: pending_task_result
        tenant: <tenant-id>
      PROD:
        issuer: https://login.microsoftonline.com/<tenant-id>/v2.0
        audience: pending_task_result
        tenant: <tenant-id>
  roles: [MMD.Admin]
  claims: [oid, tid]
  apim_policies: [issuer, audience, tenant, allowed_callers, required_roles]
  identity_crosswalk:
    from: employee_id
    to: [oid, tid]
  external_user_identity:
    subject_claim: sub
```

Both are computed and are not edited by hand.
While any item they depend on is `open` or `stale`, they are `pending_decision`.
Each field of `authorization` comes from its own decision type, not from a single authorization file.

- **workload_identity:** A map of environment name to a record with `type` and `permissions`.
  Keys match `target_state.environments`.
  Always present, with no entries when no attribute is an `approved_directory_lookup`.
- **authorization.token_contract:** `token_type`, `allowed_callers`, `required_roles`, and `required_scopes`.
  The token version is always 2.0, so it is not recorded.
  `issuer`, `audience`, and `tenant` are computed per environment under `by_environment`,
  a map of environment name to an `EnvironmentToken` with all three, with a key for every target environment.
  `tenant` comes from `reference/entra-tenants.yaml`.
  `audience` is the client ID of the API's app registration, the `aud` of a v2.0 access token,
  from the [`entra_onboarding` task result](data-task-results.md#entra_onboarding).
  It is `pending_task_result` until the target environment is onboarded.
  `issuer` is `https://login.microsoftonline.com/{tenant}/v2.0`.
- **authorization.roles:** The `app_role` of every `app_roles` item decided `app_role`.
  Role definitions only.
  Assigning principals to roles happens in Entra after deployment and is a readiness concern.
- **authorization.claims:** The token claims: the targets of attributes decided `token_claim`.
- **authorization.apim_policies:** The checks APIM enforces, computed from `token_contract`: issuer, audience, tenant,
  `allowed_callers`, and `required_roles` when set.
  There is no decision for it, and APIM enforces nothing else.
- **authorization.identity_crosswalk:** `from` and `to`, plus the optional `method`
  (`graph_attribute_match` or `mapping_table`) and, for `graph_attribute_match`, `graph_property`.
  Absent when no lookup consumes the old directory key.
- **authorization.external_user_identity:** `subject_claim`, which is minimal and incomplete.
  The provider is always Okta.
  Absent when no action has `caller_type: external_user`.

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

- **will_migrate:** true/false on whether this repository will be migrated.
  It is `pending_decision` until that decision is `decided`, for every repository.
  A repository decided `will_migrate: false` stays in `application_repos`,
  with `will_migrate: false` and no `mirror_repo_url`.
  Some repos are for old or replaced infrastructure or dependencies and do not require migration.
- **mirror_repo_url:** The URL of the mirrored repository, or `create`.
  Absent when `will_migrate` is false.
- **helm_values:** The Helm values for this repository, see [target configuration](#target-configuration).

## Deployment

Example: see `deployment` under [Fields](#fields).

Standard Kubernetes workloads for each repository in each environment, replacing the PCF manifest.
It does not hold sizing (`runtime_profile`), configuration
(`helm_values`, App Config, Key Vault),
or the chart's value key paths; the Transformation phase maps this record to the chart.
Each workload renders to a Deployment, plus a Service and Ingress when it has `ingress`.
While the decision item is `open` or `stale`, the record is `pending_decision`.

- **workloads:** A list of workload records.
  - **name:** Unique within the repository.
  - **process_type:** The PCF process type, such as `web` or `worker`.
  - **image:** The container image, or `pending_decision` until the mirror repository's pipeline produces it.
  - **command, args:** Container command and arguments.
    Absent when the image entrypoint runs.
  - **ports:** Optional.
    Container ports.
  - **probes:** Optional `liveness`, `readiness`, and `startup` records with `type` (`http` or `tcp`), `port`, `path`
    (optional, http only), `period_seconds`, `timeout_seconds`, and `failure_threshold`.
  - **containers:** Extra (sidecar) containers with `name`, `image`, `command`, and `memory`.
    Absent unless a human decided to keep a sidecar.
  - **ingress:** Optional record with `host`, `path`, `service_port`, and `annotations`.
    Absent for a workload with no routes.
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

- **configurations:** A mapping of configuration names to configuration records.
  Indicates if and why the configuration is needed.
  Configurations are based on the
  [Opinionated Core Infra repository](https://github.com/northerntrust-internal/apm0003302-azr-opinionated-core-infra).

### Infrastructure Configuration

- **needed:** true/false on whether this configuration is required by the infrastructure.
- **rationale:** Optional.
  Any notes on why `needed` is true or false.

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
    deployed_endpoint:
      ip: 10.20.2.10
      ports: [5432]
    item: data_storage.tst-orders.PROD
```

One record per [data store](data-current-state.md#data-stores) record that is not retired.
A kept store (`disposition: keep`) has a `destination` (`ip` and `ports`), its endpoint where it stays.
A migrated store (`disposition: migrate`) has a `deployed_endpoint` instead,
from the [`infrastructure_deployed` task result](data-task-results.md#infrastructure_deployed),
and it is `pending_task_result` until the target environment is deployed.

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

One record per [integration](data-current-state.md#integrations) that is not retired.
`destinations` is optional, has the same shape as the current state record,
and its keys match `target_state.environments`.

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

The input to the `firewall_requests` readiness check.
It is computed, never edited by hand,
with one record per environment for each target integration and each target data store that is not retired,
and only where the source and destination networks differ.

- **source_network:** The name of the network record the flow comes from, Derived from `networks`.
  On `ckp` it is the `ckp_cluster` record, and the source addresses are its `egress_ranges`.
  On `aca` it is the `azure` record containing the subnet delegated to `Microsoft.App/environments`,
  and the source address is that subnet's `cidr`.
  It is `unknown` when there is no such subnet.
- **destination_network:** The name of the network record containing the destination.
  For an on-prem destination, it is the record whose `ranges` contain the endpoint address.
  For an `azure` destination, it is the VNet whose `cidr` contains it.
  A destination inside the application's own VNet yields no flow.
- **destination:** The endpoint and ports of the flow: a migrated store's `deployed_endpoint`,
  a kept store's `destination`, or the integration's `destinations` entry.

Until `task_results/infrastructure_deployed.yaml` has an entry for the target environment,
the target environment's flows are `pending_task_result`.
