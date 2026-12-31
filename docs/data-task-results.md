# Task Results

Some target values exist only after a person or an agent does work during the migration,
such as the client ID Entra generates when an application is onboarded.
Those values are recorded in `task_results/`, one versioned file per task id,
and target-state fields cite them with the `task` Origin kind.
See ADR 0021.

## Task ids and tickets

A **task id** is a stable name for a unit of work, for example `entra_onboarding`.
A **ticket** is one instance of it.
An environment-scoped task has one ticket per environment, and a repository-scoped one has one per repository.

Only a task whose result is an Origin of some target field has a results file.
That file may also hold results that are not Origins, such as the `ticket` of each result.
Every other task keeps its validation information on the ticket.
A value that can be chosen before the task runs is a Decision or a Rule, not a task result:
the task implements it and verifies it.

## Files

`task_results/<task_id>.yaml` has the standard meta section.
An environment-scoped task keys its entries by target environment under `environments`,
and a repository-scoped one by repository name under `repositories`.
Each entry records the URL of the ticket that produced it.
The shape of each task id's file is a model in `rp-schema` (`rp_schema/models/task_results.py`),
and the file is migrated like the other versioned files.
It has no sentinels ([ADR 0020](adr/0020-migrations.md#missing-data) covers a field a migration can't fill).

<!-- rp-schema:example EntraOnboarding -->
```yaml
meta:
  schema_version: 1
environments:
  DEV:
    client_id: 11111111-2222-3333-4444-555555555555
    ticket: https://github.com/example/replatforming/issues/88
```

A target field cites a result as `{task: <task_id>.{environment}.<field>}`,
`{task: <task_id>.{repository}.<field>}` for a repository-scoped task,
or `{task: <task_id>.<field>}` for a TLA-scoped task.
Until a task's result exists for a target environment,
the fields it sources are `pending_task_result` in that target environment.
The environment keeps its key, so a TLA onboarded in DEV only reads as DEV done and the rest pending.

## How results are populated

Results follow the evidence-first principle, the same way `readiness.yaml` is generated from evidence:

1. The ticket is closed with the values the task produced.
2. The agent watching the ticket copies those values, with the ticket link,
   to `evidence/tasks/<task_id>/<environment>.yaml`,
   or `evidence/tasks/<task_id>/<repository>.yaml` for a repository-scoped task.
3. Extraction writes `task_results/<task_id>.yaml` from that evidence.

The [readiness check](data-readiness.md#infrastructure-and-registration-checks) whose work is the task passes
when the task's result exists for the environment.

A ticket's own results never make it stale:
the fingerprints a ticket records exclude the fields sourced from its own task id.
See [Slices and fingerprints](data-target-state.md#slices-and-fingerprints).

## Task ids

### `mirror_repo`

Copies a repository to the new organization and gets its first build green.
Scope `repository`.
The ticket is closed with the container image path the repository's pipeline publishes to: registry and name,
without a tag or digest.
The path is the same in every target environment.
The tag is chosen at each deployment and isn't in the target state.
It sources `deployment.*.*.workloads[*].image` for that repository.

<!-- rp-schema:example MirrorRepo -->
```yaml
meta:
  schema_version: 1
repositories:
  reponame1:
    image: registry.example.com/tst/reponame1
    ticket: https://github.com/example/replatforming/issues/79
```

<!-- rp-schema:fields MirrorRepo -->
<!-- rumdl-disable MD013 -->
<a id="mirrorrepo"></a>

- **meta:** Standard metadata section: the schema version and the evidence used. See `ExtractedMeta`.
- **repositories:** Map of repository name to its result. A repository without an entry has no recorded image path. See [`MirrorRepoRepository`](data-task-results.md#mirrorreporepository).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields MirrorRepoRepository -->
<!-- rumdl-disable MD013 -->
<a id="mirrorreporepository"></a>

- **image:** The container image path: registry and name, without a tag or digest. It sources `deployment.*.*.workloads[*].image` in every target environment. The tag is chosen at each deployment.
- **ticket:** URL of the ticket that produced this result.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

A mirror that already exists has its readiness check `done` and gets no ticket, so nothing records its path.
Its images stay `pending_task_result` until someone writes `evidence/tasks/mirror_repo/<repository>.yaml`,
with the link of a ticket that gives the path.

### `entra_onboarding`

Creates the API's app registration in Entra, in each target environment.
Scope `environment`.
Environments are onboarded in order: DEV, then UAT, then PROD.

<!-- rp-schema:fields EntraOnboarding -->
<!-- rumdl-disable MD013 -->
<a id="entraonboarding"></a>

- **meta:** Standard metadata section: the schema version and the evidence used. See `ExtractedMeta`.
- **environments:** Map of target environment name to its result. An environment without an entry is not onboarded yet. See [`EntraOnboardingEnvironment`](data-task-results.md#entraonboardingenvironment).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields EntraOnboardingEnvironment -->
<!-- rumdl-disable MD013 -->
<a id="entraonboardingenvironment"></a>

- **client_id:** Client ID of the API's app registration. It is the `aud` of a v2.0 access token, so it sources `authorization.token_contract.by_environment.*.audience`. The App ID URI is left at its default.
- **ticket:** URL of the ticket that produced this result.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

The `app_registration` readiness check passes for an environment when `task_results/entra_onboarding.yaml` has an entry
for it.

### `infrastructure_deployed`

The deployed networks and data store endpoints of an environment.
Scope `environment`.
The BSC team's `infrastructure_deployed` ticket is closed with these values, and the agent watching it copies them,
with the ticket link, to `evidence/tasks/infrastructure_deployed/<environment>.yaml`.
Extraction writes this result from that evidence (see [Deployed values](flow-discovery.md#deployed-values)).
The result is the source of the environment's `azure` records of `target_state.networks`
when `tla_info.deployed_networks` names no VNet for it, and of each migrated data store's `deployed_endpoint`.

<!-- rp-schema:example InfrastructureDeployed -->
```yaml
meta:
  schema_version: 1
environments:
  DEV:
    networks:
      tst-dev-vnet:
        subscription: tst-dev-sub
        cidr: 10.1.1.0/25
        subnets:
          aca-subnet:
            cidr: 10.1.1.0/27
            delegation: Microsoft.App/environments
            description: ACA environment
    data_stores:
      tst-orders:
        ip: 10.20.2.10
        ports: [5432]
    ticket: https://github.com/example/replatforming/issues/91
```

<!-- rp-schema:fields InfrastructureDeployed -->
<!-- rumdl-disable MD013 -->
<a id="infrastructuredeployed"></a>

- **meta:** Standard metadata section: the schema version and the evidence used. See `ExtractedMeta`.
- **environments:** Map of target environment name to its result. An environment without an entry is not deployed yet. See [`InfrastructureDeployedEnvironment`](data-task-results.md#infrastructuredeployedenvironment).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields InfrastructureDeployedEnvironment -->
<!-- rumdl-disable MD013 -->
<a id="infrastructuredeployedenvironment"></a>

- **networks:** Map of VNet name to the deployed `azure` VNet. It sources the environment's `azure` records of `target_state.networks` when `tla_info.deployed_networks` has none for it. When it has, those are used and this is ignored. See [`DeployedAzureNetwork`](data-task-results.md#deployedazurenetwork).
- **data_stores:** Map of migrated data store name to its deployed endpoint. It sources `data_storage[*].deployed_endpoint`, which `flows.*[*].destination` is Derived from. Kept stores are not listed, because their endpoint is decided. See [`Destination`](data-decisions.md#destination).
- **ticket:** URL of the ticket that produced this result.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields DeployedAzureNetwork -->
<!-- rumdl-disable MD013 -->
<a id="deployedazurenetwork"></a>

- **subscription:** The Azure subscription.
- **cidr:** Address range of the VNet.
- **subnets:** Map of subnet name to subnet. See [`DeployedAzureSubnet`](data-task-results.md#deployedazuresubnet).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields DeployedAzureSubnet -->
<!-- rumdl-disable MD013 -->
<a id="deployedazuresubnet"></a>

- **cidr:** Address range of the subnet.
- **delegation:** The Azure service the subnet is delegated to. Optional.
- **description:** What the subnet is for. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

The `infrastructure_endpoints` readiness check passes for an environment
when `task_results/infrastructure_deployed.yaml` has an entry for it.
Until then, that environment's entry in `target_state.flows` is `pending_task_result`.
