# Target State

`target_state.yaml` is fully computed by the target-state agent and never edited by hand.
Where each field comes from is recorded in the [Lineage map](specs/lineage-map-spec.md),
which `uv run --project tools/rp-schema rp-schema lineage` renders.
Fields come from [decisions](data-decisions.md#decisions), `tla_info.yaml`, rules and catalogs in `reference/`,
and evidence.
The file is rewritten on every run from the current `reference/`,
so a rule change applies on the next run and may reopen the layers it affects.
Completion is tracked per [layer](#layers) and environment by the [phase gate](data-phase-gate.md#gate-scope).
A field that depends on an `open` or `stale` item is `pending_decision`.
A list built from many items can instead keep its decided values:
see [Target Configuration](#target-configuration) for the lists that do.

The target state is rolled out in [layers](#layers), per environment, so its fields are not all available at once.

Example:
```yaml
meta:
  schema_version: 1
  fingerprints:
    infrastructure.DEV: 3a91c0e2
    infrastructure.PROD: 5d2e7f10
    provisioned.DEV: 9b40d6a1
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
          image: pending_task_result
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

`meta` has `schema_version` and `fingerprints`, a map of slice name to fingerprint written by the target-state agent.
See [Slices and fingerprints](#slices-and-fingerprints).
Network, configuration, capability, identity, deployment and infrastructure fields are in the sections below.

<!-- rp-schema:fields TargetState -->
<!-- rumdl-disable MD013 -->
<a id="targetstate"></a>

- **meta:** Standard metadata section, plus section fingerprints. See `TargetMeta`.
- **infrastructure_repos:** Infrastructure repository URLs. Whether each exists is the `infrastructure_repo` readiness check.
- **isolation_zone_repo:** The isolation zone repository URL. Whether it exists is the `isolation_zone` readiness check.
- **on_prem_access_required:** `true` when the target state needs access to the on-prem network, in which case `networks` includes the `on_prem` record. May be `unknown`.
- **networks:** Map of environment name to a list of network records. Keys must match `environments`, and `name` is unique within an environment. Unknown keys are rejected, and a missing key is unsettled for that environment. May be `unknown`. See [`AzureNetwork`](data-target-state.md#azurenetwork), [`OnPremNetwork`](data-target-state.md#onpremnetwork), [`CkpClusterNetwork`](data-target-state.md#ckpclusternetwork).
- **application_repos:** Mapping of application repository name to application repo record. See [`ApplicationRepo`](data-target-state.md#applicationrepo).
- **target_platform:** The target platform. One of `aca`, `ckp`. May be `unknown`.
- **environments:** Environments used in the target state. Also the rollout order. May be `unknown`.
- **environment_mapping:** Map of each target environment name to the `current_state.environments` name it replaces, or `new`. Every other file (`networks`, `readiness`, `runtime_profile`, `key_vault_secrets`, and the `environments` lists) uses the target names, and the gate fails on a name that matches no target environment. Unknown keys are rejected, and a missing key is unsettled for that environment. May be `unknown`.
- **regions:** Target regions. May be `unknown`.
- **infrastructure:** Requirements for building the infrastructure. May be `unknown`. See [`Infrastructure`](data-target-state.md#infrastructure).
- **key_vault_secrets:** The Key Vault secrets the target state needs. May be `unknown`. See [`KeyVaultSecret`](data-target-state.md#keyvaultsecret).
- **app_config_keys:** The App Config keys the target state needs. May be `unknown`. See [`AppConfigKey`](data-target-state.md#appconfigkey).
- **retired_config:** The config items removed in the target state. May be `unknown`. See [`RetiredConfig`](data-target-state.md#retiredconfig).
- **capabilities:** What the code does in the target state, one record per capability. May be `unknown`. See [`TargetCapability`](data-target-state.md#targetcapability).
- **data_storage:** The target data stores. May be `unknown`. See [`DataStore`](data-target-state.md#datastore).
- **integrations:** The target integrations. May be `unknown`. See [`Integration`](data-target-state.md#integration).
- **flows:** Map of environment name to the network flows covering the integrations and data stores that cross networks. Keys match `environments`. An environment is `pending_task_result` until `task_results/infrastructure_deployed.yaml` has an entry for it. Unknown keys are rejected, and a missing key is unsettled for that environment. May be `unknown`. See [`Flow`](data-target-state.md#flow).
- **workload_identity:** Map of environment name to the identity the API uses as its credential to call the directory. Keys match `environments`. Always present, with no entries when no attribute is an `approved_directory_lookup`. Unknown keys are rejected, and a missing key is unsettled for that environment unless the map is empty. May be `unknown`. See [`WorkloadIdentity`](data-target-state.md#workloadidentity).
- **authorization:** The token contract, roles, claims, APIM policy references, identity crosswalk, and external user identity. May be `unknown`. See [`Authorization`](data-target-state.md#authorization).
- **runtime_profile:** Map of environment name to a map of repository name to a target runtime profile. Unknown keys are rejected, and a missing key is unsettled for that environment. May be `unknown`. See [`TargetRuntimeProfile`](data-target-state.md#targetruntimeprofile).
- **deployment:** Map of environment name to a map of repository name to a deployment record. Present only when `target_platform` is `ckp`. Sizing stays in `runtime_profile`. Unknown keys are rejected, and a missing key is unsettled for that environment. May be `unknown`. Optional. See [`TargetDeployment`](data-target-state.md#targetdeployment).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

### Target Runtime Profile

A target runtime profile has the same `instances`, `cpu`, `memory`,
`assumptions` and `notes` fields as the current state [runtime profile](data-current-state.md#runtime-profile),
and its `assumptions` explain how the sizing was derived from the current state.
It also has the target-only `storage`, `autoscaling` and `by_region` fields.

<!-- rp-schema:fields TargetRuntimeProfile -->
<!-- rumdl-disable MD013 -->
<a id="targetruntimeprofile"></a>

- **instances:** Number of running instances. May be `unknown`.
- **cpu:** CPU allocation. May be `unknown`.
- **memory:** Memory allocation. May be `unknown`.
- **storage:** Disk or persistent storage required. May be `unknown`.
- **autoscaling:** Instance-count bounds. If absent, `instances` is fixed. May be `unknown`. Optional. See [`Autoscaling`](data-decisions.md#autoscaling).
- **by_region:** Map of region name to a record with `instances` and `autoscaling`. Keys must match `regions`. If absent, the values apply to each region. May be `unknown`. Optional. See [`RegionProfile`](data-target-state.md#regionprofile).
- **assumptions:** How the sizing was derived from the current state. Optional.
- **notes:** Anything else notable about the environment. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields RegionProfile -->
<!-- rumdl-disable MD013 -->
<a id="regionprofile"></a>

- **instances:** Number of running instances in the region. Optional.
- **autoscaling:** Instance-count bounds in the region. Optional. See [`Autoscaling`](data-decisions.md#autoscaling).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

## Slices and fingerprints

A **slice** is one [layer](#layers) cut by environment and, in the application layer, by repository.
Each environment has one infrastructure slice, named `infrastructure.<environment>`, one provisioned slice,
named `provisioned.<environment>`, and one application slice per repository,
named `application.<environment>.<repository>`.
A slice covers the fields of its layer, limited to that environment and repository,
so a change in one environment's infrastructure does not change another environment's fingerprints.
A `data_storage` record belongs to the target environment that ends its `item` ID, not to its `source_environment`,
which two target environments can share.
A record whose `item` ends in no target environment is in every environment's slices.
The TLA-level fields `target_platform`, `environments`, `environment_mapping`, and `regions` are in no layer.
They belong to every slice, of every layer.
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
and the done task's checks would have to be looked up again each time.
The planner computes these fingerprints itself with the same hash; it does not read `meta.fingerprints`.

A slice is **settled** when the [phase gate](data-phase-gate.md#decisions-stage) reports it settled.
A slice is settled for a node when it is settled once the fields sourced from the node's own task are ignored,
so `entra_onboarding(DEV)` does not wait for its own `client_id`.

Maps keyed by environment name only `environments`: an unknown key fails validation.
A key may be missing while the flow runs, but the map is then unsettled for that environment,
the same as if the value under that key were `pending_task_result`.
An empty `workload_identity` is the exception: it is settled for every environment.
An absent optional map, such as `deployment` off `ckp`, holds nothing back.

There is no version pin on `reference/`.
Every run uses the current `reference/`, so a rule or catalog change applies on the next run.

## Layers

The target state has three layers per environment.
Each layer is tracked and gated separately, see the [phase gate](data-phase-gate.md#gate-scope).

- **Infrastructure layer:** `infrastructure_repos`, `isolation_zone_repo`, `on_prem_access_required`, `infrastructure`,
  `data_storage`, `networks`, `workload_identity`, and `key_vault_secrets`.
  Its `networks` leave out the records marked `from_deployment`.
- **Application layer:** `application_repos`, `app_config_keys`, `retired_config`, `capabilities`, `integrations`,
  `authorization`, `runtime_profile`, and `deployment`.
- **Provisioned layer:** the values that can't be known until an environment's infrastructure
  or app registration exists, and the values derived from them: `flows`,
  each `authorization.token_contract.by_environment.<environment>.audience`, and the `name`, `item`,
  and `deployed_endpoint` of each store that has a `deployed_endpoint`.
  So are the `networks` records marked `from_deployment`: the `azure` records that come from the deployment.
  An `azure` record from `tla_info`, and every `on_prem` and `ckp_cluster` record, is in the infrastructure layer,
  so early infrastructure work sees the networks the documents name.
  A task that needs a deployed network must name `provisioned` in its `reads`.

`data_storage` and `authorization` are split.
The infrastructure layer has the `data_storage` records without `deployed_endpoint`.
The application layer has `authorization` without `audience`; `issuer` and `tenant` stay in it.

A task waits for the provisioned values, and fingerprints them, only if its `reads` names `provisioned`.
So a pending `flows`, `audience`, or `deployed_endpoint` holds back readers of its environment's provisioned slice,
and no other task.
No repository-scoped task reads the layer, because it would then wait for every environment.
A `proposed` `data_storage` Decision holds back readers of the infrastructure and provisioned layers,
and an `integrations` Decision, readers of the application and provisioned layers, because both also feed `flows`.

Environments are ordered by `target_state.environments`.
`app_deploy_ckp`, `app_deploy_aca`, `firewall_requests`, `identity_egress`,
and `apim_onboarding` `require` their environment's infrastructure deployment; application transformations don't.
A task marked `environments_in_order` waits for its node in the previous environment.
Both orderings are declared in the task catalog, not implied by the layers.
See [Ordering the work](flow-planning.md#ordering-the-work).

### Deployed evidence

Once an environment's infrastructure is deployed,
the BSC team closes the `infrastructure_deployed` ticket with the deployed values.
The agent watching it copies them to `evidence/tasks/infrastructure_deployed/<environment>.yaml`,
and extraction writes the [`infrastructure_deployed` task result](data-task-results.md#infrastructure_deployed) from it.
That result is the only source of the migrated data store endpoints that `flows` needs,
and it supplies the `azure` records of `networks` when `tla_info.deployed_networks` has no entry for the environment.
Until it has an entry for the target environment, `flows` for that environment is `pending_task_result`,
and the application layer is computed as usual.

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

- `azure`: the environment's VNets in `tla_info.deployed_networks`, in the infrastructure layer.
  When it has none, the VNets of the
  [`infrastructure_deployed` task result](data-task-results.md#infrastructure_deployed), marked `from_deployment` and in
  the provisioned layer, absent until the environment is deployed.
  When both name one, `tla_info` is used and the two are not compared.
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

<!-- rp-schema:fields AzureNetwork -->
<!-- rumdl-disable MD013 -->
<a id="azurenetwork"></a>

- **name:** The name flows use to refer to the network. The VNet name.
- **kind:** Network kind. One of `azure`.
- **subscription:** The Azure subscription. May be `unknown`. Optional.
- **cidr:** The address range of the VNet. May be `unknown`. Optional.
- **subnets:** Map of subnet name to subnet. May be `unknown`. Optional. See [`AzureSubnet`](data-target-state.md#azuresubnet).
- **from_deployment:** `true` when the record comes from the deployment, which puts it in the `provisioned` layer. Absent on a VNet the documents name. One of `True`. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields AzureSubnet -->
<!-- rumdl-disable MD013 -->
<a id="azuresubnet"></a>

- **cidr:** The address range of the subnet. May be `unknown`. Optional.
- **delegation:** The Azure service the subnet is delegated to. `aca` runs in the subnet delegated to `Microsoft.App/environments`. Optional.
- **description:** What the subnet is for. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields OnPremNetwork -->
<!-- rumdl-disable MD013 -->
<a id="onpremnetwork"></a>

- **name:** The name flows use to refer to the network.
- **kind:** Network kind. One of `on_prem`.
- **ranges:** The address ranges of the network. May be `unknown`. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields CkpClusterNetwork -->
<!-- rumdl-disable MD013 -->
<a id="ckpclusternetwork"></a>

- **name:** The name flows use to refer to the network.
- **kind:** Network kind. One of `ckp_cluster`.
- **namespace:** The cluster namespace. May be `unknown`. Optional.
- **subscription:** The Azure subscription. May be `unknown`. Optional.
- **hostnames:** The hostnames the application is reached at, which are the certificate subjects. May be `unknown`. Optional.
- **egress_ranges:** The addresses the application's traffic comes from. They are the source of firewall flows. May be `unknown`. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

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
The exception is a `config` Decision that has answers and whose `open` or `stale` items each name a repository.
Then only those repositories' `helm_values` are `pending_decision`,
and the three lists otherwise keep what the decided items give.
The same applies to `authorization.roles` and `authorization.claims`,
which keep the values of the decided `app_roles` and `ldap_attributes` items.
See [An open question about one repository](flow-planning.md#an-open-question-about-one-repository).

<!-- rp-schema:fields HelmValue -->
<!-- rumdl-disable MD013 -->
<a id="helmvalue"></a>

- **key:** The decision's `target_name`. May be `unknown`.
- **item:** The decision item ID.
- **environments:** Target environments the value applies to. May be `unknown`.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields KeyVaultSecret -->
<!-- rumdl-disable MD013 -->
<a id="keyvaultsecret"></a>

- **name:** The secret name.
- **delivery:** How the secret is delivered to the application. One of `env_var`, `mounted_file`, `app_reads_vault`. May be `unknown`.
- **items:** Decision item IDs. More than one when repositories share a secret.
- **environments:** Target environments the secret applies to. May be `unknown`.
- **consumers:** Runtime producer-to-consumer links: the secret is the producer. Planning orders tickets only from these links. Optional. See [`Consumer`](data-target-state.md#consumer).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields AppConfigKey -->
<!-- rumdl-disable MD013 -->
<a id="appconfigkey"></a>

- **key:** The decision's `target_name`.
- **items:** Decision item IDs. More than one when repositories share a key.
- **environments:** Target environments the key applies to. May be `unknown`.
- **consumers:** Runtime producer-to-consumer links: the key is the producer. Planning orders tickets only from these links. Optional. See [`Consumer`](data-target-state.md#consumer).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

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

<!-- rp-schema:fields Consumer -->
<!-- rumdl-disable MD013 -->
<a id="consumer"></a>

- **repository:** Repository that reads the secret or key.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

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

<!-- rp-schema:fields RetiredConfig -->
<!-- rumdl-disable MD013 -->
<a id="retiredconfig"></a>

- **item:** The config decision item ID.
- **retired_capabilities:** The capabilities that justify the removal.
- **consumers:** The `file` and `capability` records of the code that uses the config item, so a removal transformation knows which code to change. See [`FileConsumer`](data-target-state.md#fileconsumer).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields FileConsumer -->
<!-- rumdl-disable MD013 -->
<a id="fileconsumer"></a>

- **file:** The code that consumed the item.
- **capability:** The capability that code provides.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

The target-state agent suggests `remove` only when the item has at least one consumer
and every consumer has a `capability` that is retiring (decided `retire`).
A consumer with no capability blocks the suggestion, and an item with no recorded consumers is never suggested,
because either may be a gap in discovery.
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
        item: config.reponame1.graph_host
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

The records cover every capability some investigated repository has, whether or not it migrates.
`repositories` lists only the migrating ones.
A capability that only non-migrating repositories have has an empty `repositories`,
an empty `from_mechanisms` and no `contract`, and produces no transformation work.
Its replacement may still need infrastructure, such as an ingress.

`edge_routing` can be replaced one route at a time.
Its record then has `routes`, the mechanism of each inbound route, instead of one `mechanism`.
APIM enforces only the token contract ([`authorization.apim_policies`](data-target-state.md#authorization)).
The rest of what the old gateway did is listed in `not_covered` on the `capability_disposition.edge_routing`
[decision item](data-decisions.md).

<!-- rp-schema:fields TargetCapability -->
<!-- rumdl-disable MD013 -->
<a id="targetcapability"></a>

- **capability:** The capability id from `reference/capabilities.yaml`.
- **status:** What happens to the capability: keep its mechanisms, move it to `mechanism`, or remove it. One of `retain`, `replace`, `retire`. May be `unknown`.
- **mechanism:** For `replace`, the target mechanism, a key of the capability's `mechanisms` in the catalog. Optional.
- **routes:** For `edge_routing` replaced one route at a time: each inbound route's target mechanism. May be `unknown`. Optional.
- **from_mechanisms:** The mechanisms the migrating repositories' code uses today. Empty when only repositories that don't migrate have the capability.
- **repositories:** Migrating repositories that provide or rely on the capability. Empty when only repositories that don't migrate have it.
- **reason:** Required for `retire`. Optional.
- **contract:** The configuration contract: the logical settings the capability needs. Absent when it needs none. Optional. See [`ContractSetting`](data-target-state.md#contractsetting).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields ContractSetting -->
<!-- rumdl-disable MD013 -->
<a id="contractsetting"></a>

- **setting:** The logical name of the setting.
- **purpose:** What the setting is for.
- **sensitivity:** A hint, not a ruling: the human decides the destination in a config decision. One of `secret`, `not_secret`. May be `unknown`.
- **required:** Whether the capability needs the setting. A required setting with no `item` fails the gate.
- **item:** The ID of the `new` config item that binds the setting to a concrete name and store. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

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
    method: graph_attribute_match
    graph_property: employeeId
  external_user_identity:
    subject_claim: sub
```

Both are computed and are not edited by hand.
While any item they depend on is `open` or `stale`, they are `pending_decision`.
Each field of `authorization` comes from its own decision type, not from a single authorization file.

The token version is always 2.0, so it is not recorded.
`audience` comes from the [`entra_onboarding` task result](data-task-results.md#entra_onboarding).
`authorization.roles` are role definitions only:
assigning principals to roles happens in Entra after deployment and is a readiness concern.
The external user identity provider is always Okta, and its `subject_claim` is minimal and incomplete.
`workload_identity` is always present, with no entries when no attribute is an `approved_directory_lookup`.

<!-- rp-schema:fields WorkloadIdentity -->
<!-- rumdl-disable MD013 -->
<a id="workloadidentity"></a>

- **type:** Kind of identity.
- **permissions:** Delegated Graph permissions the API's app registration needs. May be `unknown`.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Authorization -->
<!-- rumdl-disable MD013 -->
<a id="authorization"></a>

- **token_contract:** The token contract. May be `unknown`. Optional. See [`TokenContract`](data-target-state.md#tokencontract).
- **roles:** The app roles of the authorization items. Role definitions only: assigning principals to roles happens in Entra after deployment. May be `unknown`. Optional.
- **claims:** The claims the token carries. May be `unknown`. Optional.
- **apim_policies:** The checks APIM enforces: issuer, audience, tenant, `allowed_callers`, and `required_roles` when set. There is no decision for it, and APIM enforces nothing else. May be `unknown`. Optional.
- **identity_crosswalk:** The identity crosswalk. Absent when no lookup consumes the old directory key. May be `unknown`. Optional. See [`IdentityCrosswalk`](data-target-state.md#identitycrosswalk).
- **external_user_identity:** The external user identity. Absent when no action has `caller_type: external_user`. May be `unknown`. Optional. See [`ExternalUserIdentity`](data-target-state.md#externaluseridentity).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields TokenContract -->
<!-- rumdl-disable MD013 -->
<a id="tokencontract"></a>

- **token_type:** Type of token. One of `access_token`, `id_token`. May be `unknown`.
- **allowed_callers:** Callers allowed to use the token contract. May be `unknown`.
- **required_roles:** Roles the token must carry. May be `unknown`. Optional.
- **required_scopes:** Scopes the token must carry. May be `unknown`. Optional.
- **by_environment:** Map of environment name to the `issuer`, `audience`, and `tenant`, with a key for every target environment. Unknown keys are rejected, and a missing key is unsettled for that environment. Optional. See [`EnvironmentToken`](data-target-state.md#environmenttoken).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields EnvironmentToken -->
<!-- rumdl-disable MD013 -->
<a id="environmenttoken"></a>

- **issuer:** Token issuer, in the form `https://login.microsoftonline.com/{tenant}/v2.0`.
- **audience:** Token audience: the client ID of the API's app registration, the `aud` of a v2.0 access token. `pending_task_result` until the target environment is onboarded to Entra.
- **tenant:** Tenant ID, from `reference/entra-tenants.yaml`.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields IdentityCrosswalk -->
<!-- rumdl-disable MD013 -->
<a id="identitycrosswalk"></a>

- **from:** The old directory key.
- **to:** The target claims it maps to. Optional.
- **method:** How the crosswalk is performed. One of `graph_attribute_match`, `mapping_table`. May be `unknown`. Optional.
- **graph_property:** The Graph property matched against. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields ExternalUserIdentity -->
<!-- rumdl-disable MD013 -->
<a id="externaluseridentity"></a>

- **subject_claim:** Claim that carries the external user's subject.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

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

<!-- rp-schema:fields ApplicationRepo -->
<!-- rumdl-disable MD013 -->
<a id="applicationrepo"></a>

- **will_migrate:** Whether this repository will be migrated. `pending_decision` until the will migrate decision is decided, for every repository. Some repositories are for old or replaced infrastructure or dependencies and do not require migration. A repository decided false stays in `application_repos`, with no `mirror_repo_url`. May be `unknown`.
- **mirror_repo_url:** The URL of the mirrored repository, or `create`. Absent when `will_migrate` is false. May be `unknown`. Optional.
- **helm_values:** The Helm values for this repository. May be `unknown`. Optional. See [`HelmValue`](data-target-state.md#helmvalue).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

## Deployment

Example: see `deployment` under [Fields](#fields).

Standard Kubernetes workloads for each repository in each environment, replacing the PCF manifest.
It does not hold sizing (`runtime_profile`), configuration
(`helm_values`, App Config, Key Vault),
or the chart's value key paths; the Transformation phase maps this record to the chart.
Each workload renders to a Deployment, plus a Service and Ingress when it has `ingress`.
While the decision item is `open` or `stale`, the record is `pending_decision`.

<!-- rp-schema:fields TargetDeployment -->
<!-- rumdl-disable MD013 -->
<a id="targetdeployment"></a>

- **workloads:** The workloads for the repository. May be `unknown`. See [`Workload`](data-target-state.md#workload).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Workload -->
<!-- rumdl-disable MD013 -->
<a id="workload"></a>

- **name:** Unique within the repository.
- **process_type:** The PCF process type, such as `web` or `worker`.
- **image:** The container image path, registry and name without a tag, the same in every environment. `pending_task_result` until `mirror_repo` records it. The `deployment` answer's `image` is not used.
- **command:** Container command. Absent when the image entrypoint runs. Optional.
- **args:** Container arguments. Absent when the image entrypoint runs. Optional.
- **ports:** Container ports. Defaults to `[8080]`. Optional.
- **probes:** Liveness, readiness, and startup probes. Optional. See [`Probes`](data-target-state.md#probes).
- **containers:** Extra (sidecar) containers. Absent unless a human decided to keep a sidecar. Optional. See [`Container`](data-target-state.md#container).
- **ingress:** Absent for a workload with no routes. Optional. See [`Ingress`](data-target-state.md#ingress).
- **termination_grace_seconds:** Termination grace period in seconds. Optional.
- **labels:** Labels. Optional.
- **annotations:** Annotations. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Probes -->
<!-- rumdl-disable MD013 -->
<a id="probes"></a>

- **liveness:** Liveness probe. Optional. See [`Probe`](data-target-state.md#probe).
- **readiness:** Readiness probe. Optional. See [`Probe`](data-target-state.md#probe).
- **startup:** Startup probe. Optional. See [`Probe`](data-target-state.md#probe).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Probe -->
<!-- rumdl-disable MD013 -->
<a id="probe"></a>

- **type:** Probe type. One of `http`, `tcp`.
- **port:** Port to probe.
- **path:** Path to probe. http only. Optional.
- **period_seconds:** Seconds between probes. Optional.
- **timeout_seconds:** Probe timeout in seconds. Optional.
- **failure_threshold:** Consecutive failures before the probe fails. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Container -->
<!-- rumdl-disable MD013 -->
<a id="container"></a>

- **name:** Container name.
- **image:** Container image.
- **command:** Container command. Optional.
- **memory:** Container memory. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Ingress -->
<!-- rumdl-disable MD013 -->
<a id="ingress"></a>

- **host:** Ingress host.
- **service_port:** Service port the ingress targets.
- **path:** Ingress path. Optional.
- **annotations:** Ingress annotations. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

## Infrastructure

Example:
```yaml
infrastructure:
  configurations:
    core:
      needed: true
      rationale: Holds the secrets listed in `key_vault_secrets`.
    aks:
      needed: false
      rationale: The target platform is aca.
```

Configurations are based on the
[Opinionated Core Infra repository](https://github.com/companyname-internal/apm0003302-azr-opinionated-core-infra).

<!-- rp-schema:fields Infrastructure -->
<!-- rumdl-disable MD013 -->
<a id="infrastructure"></a>

- **configurations:** Map of configuration name to configuration record, indicating if and why the configuration is needed. Based on the Opinionated Core Infra repository. See [`InfraConfiguration`](data-target-state.md#infraconfiguration).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

### Infrastructure Configuration

<!-- rp-schema:fields InfraConfiguration -->
<!-- rumdl-disable MD013 -->
<a id="infraconfiguration"></a>

- **needed:** Whether this configuration is required by the infrastructure. May be `unknown`.
- **rationale:** Any notes on why `needed` is true or false. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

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

<!-- rp-schema:fields DataStore -->
<!-- rumdl-disable MD013 -->
<a id="datastore"></a>

- **name:** Name of the data store.
- **source_environment:** The environment of the current data store record.
- **disposition:** Whether the data moves or stays where it is. One of `migrate`, `keep`. May be `unknown`.
- **target_service:** The service the data moves to. Optional.
- **target_engine_version:** The engine version in the target service. Optional.
- **migration_approach:** How the data moves. Optional.
- **destination:** The endpoint of a kept store. Required when `disposition` is `keep`. May be `unknown`. Optional. See [`Destination`](data-decisions.md#destination).
- **deployed_endpoint:** The deployed endpoint of a migrated store. `pending_task_result` until the infrastructure is deployed in the target environment that ends `item`. Absent for a kept store. Optional. See [`Destination`](data-decisions.md#destination).
- **item:** The decision item ID.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

## Target Integrations

Example:
```yaml
integrations:
  - name: Nightly settlement file
    direction: outbound
    counterparty: Finance Reporting
    protocol: sftp
    disposition: reroute
    destinations:
      DEV:
        ip: 10.20.1.5
        ports:
          - 22
    item: integrations.nightly-settlement-file
```

One record per [integration](data-current-state.md#integrations) that is not retired.
`name`, `direction`, `counterparty` and `protocol` come from the current record,
or from the answer of an item added by hand, which needs at least a `name`.
`destinations` is optional, has the same shape as the current state record,
and its keys match `target_state.environments`.
When `destinations` is present, an environment with no entry in it is [unsettled](#slices-and-fingerprints).

<!-- rp-schema:fields Integration -->
<!-- rumdl-disable MD013 -->
<a id="integration"></a>

- **name:** Name of the integration.
- **direction:** Direction of the connection. One of `inbound`, `outbound`. Optional.
- **counterparty:** The system, team, or service on the other side. Optional.
- **protocol:** For example `https`, `jdbc`, `mq`, or `sftp`. May be `unknown`. Optional.
- **disposition:** Whether the connection is kept as is or re-routed. One of `keep`, `reroute`. May be `unknown`.
- **destinations:** Per-environment map of `ip` and `ports`. Keys match `environments`. Unknown keys are rejected, and a missing key is unsettled for that environment. May be `unknown`. Optional. See [`Destination`](data-decisions.md#destination).
- **item:** The decision item ID.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

## Network Flows

Example:
```yaml
flows:
  DEV:
    - kind: integration
      item: integrations.nightly-settlement-file
      source_network: tst-dev-cluster
      destination_network: corp-datacenter
      destination:
        ip: 10.20.1.5
        ports: [22]
  UAT: pending_task_result
```

The input to the `firewall_requests` readiness check.
It is computed, never edited by hand, and keyed by environment.
Each environment lists one record for each target integration and each target data store that is not retired,
and only where the source and destination networks differ.

<!-- rp-schema:fields Flow -->
<!-- rumdl-disable MD013 -->
<a id="flow"></a>

- **kind:** What the flow serves. One of `integration`, `data_store`.
- **item:** The decision item ID of the integration or data store.
- **source_network:** The name of the network record the flow comes from. On `ckp` it is the `ckp_cluster` record, whose `egress_ranges` are the source. On `aca` it is the `azure` record containing the subnet delegated to `Microsoft.App/environments`, whose `cidr` is the source. `unknown` when there is no such subnet.
- **destination_network:** The name of the network record containing the destination. For an on-prem destination, the record whose `ranges` contain the endpoint address. For an `azure` destination, the VNet whose `cidr` contains it.
- **destination:** The endpoint address and ports the flow reaches. See [`Destination`](data-decisions.md#destination).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

Until `task_results/infrastructure_deployed.yaml` has an entry for a target environment,
that environment's entry is `pending_task_result`.
