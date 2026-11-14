"""target_state.yaml (docs/data-target-state.md).

Fully computed by the decision agent and never edited by hand. Fields that depend on a
decision accept `Pending` (unknown or pending_decision). `create` appears only on
infrastructure_repos, isolation_zone_repo and mirror_repo_url.
"""

from typing import Annotated, Any, Literal

from pydantic import Field

from .base import Create, Maybe, Model, Opt, Pending, TargetMeta

# ---- networks ----


class AzureNetwork(Model):
    """An `azure` network record. From `tla_info.deployed_networks`, confirmed by the deployed evidence."""

    name: str = Field(description="The name flows use to refer to the network.", examples=["tst-dev-vnet"])
    kind: Literal["azure"] = Field(description="Network kind.")
    subscription: Opt[Pending[str]] = Field(
        default=None, description="The Azure subscription.", examples=["tst-dev-sub"]
    )
    vnet: Opt[Pending[str]] = Field(default=None, description="The virtual network.", examples=["tst-dev-vnet"])
    subnets: Opt[Pending[list[str]]] = Field(
        default=None, description="Subnets of the virtual network.", examples=[["tst-dev-data-subnet"]]
    )
    ranges: Opt[Pending[list[str]]] = Field(
        default=None, description="The address ranges of the network.", examples=[["10.20.2.0/24"]]
    )


class OnPremNetwork(Model):
    """An `on_prem` network record.

    From `reference/networks.yaml`, present only when `on_prem_access_required` is true.
    """

    name: str = Field(description="The name flows use to refer to the network.", examples=["corp-datacenter"])
    kind: Literal["on_prem"] = Field(description="Network kind.")
    ranges: Opt[Pending[list[str]]] = Field(
        default=None, description="The address ranges of the network.", examples=[["10.20.1.0/24"]]
    )


class CkpClusterNetwork(Model):
    """A `ckp_cluster` network record.

    From `reference/networks.yaml` and the human `ckp_cluster` decision, made when `target_platform` is `ckp`.
    """

    name: str = Field(description="The name flows use to refer to the network.", examples=["tst-dev-cluster"])
    kind: Literal["ckp_cluster"] = Field(description="Network kind.")
    namespace: Opt[Pending[str]] = Field(
        default=None, description="The cluster namespace. From the `ckp_cluster` decision.", examples=["orders"]
    )
    subscription: Opt[Pending[str]] = Field(
        default=None, description="The Azure subscription.", examples=["tst-dev-sub"]
    )
    hostnames: Opt[Pending[list[str]]] = Field(
        default=None,
        description=(
            "The hostnames the application is reached at, which are the certificate subjects. From the "
            "`ckp_cluster` decision."
        ),
        examples=[["orders.dev.example.com"]],
    )
    egress_ranges: Opt[Pending[list[str]]] = Field(
        default=None,
        description="The addresses the application's traffic comes from. They are the source of firewall flows.",
        examples=[["10.30.0.0/24"]],
    )


Network = Annotated[AzureNetwork | OnPremNetwork | CkpClusterNetwork, Field(discriminator="kind")]

# ---- configuration ----


class HelmValue(Model):
    """A Helm value for one repository."""

    key: Pending[str] = Field(description="The decision's `target_name`.", examples=["app.logLevel"])
    item: str = Field(description="The decision item ID.", examples=["config.reponame1.log-level"])
    environments: list[str] = Field(
        description="Target environments the value applies to.", examples=[["DEV", "UAT", "PROD"]]
    )


class Consumer(Model):
    """The runtime consumer of a secret or key."""

    repository: str = Field(description="Repository that reads the secret or key.", examples=["reponame1"])
    capability: str = Field(description="The target capability that reads it.", examples=["data_access"])


class KeyVaultSecret(Model):
    """A Key Vault secret, computed from config decisions.

    Applies to every environment in `environments` and keeps the same name in each.
    """

    name: str = Field(description="The decision's `target_name`.", examples=["tst-db-password"])
    delivery: Literal["env_var", "mounted_file", "app_reads_vault"] = Field(
        description="How the secret is delivered to the application."
    )
    items: list[str] = Field(
        description="Decision item IDs. More than one when repositories share a secret.",
        examples=[["config.reponame1.db-password"]],
    )
    environments: list[str] = Field(
        description="Target environments the secret applies to.", examples=[["DEV", "UAT", "PROD"]]
    )
    consumers: Opt[list[Consumer]] = Field(
        default=None,
        description=(
            "Runtime producer-to-consumer links: the secret is the producer. Planning orders tickets only from "
            "these links."
        ),
    )


class AppConfigKey(Model):
    """An App Config key, computed from config decisions.

    Applies to every environment in `environments` and keeps the same name in each.
    """

    key: str = Field(description="The decision's `target_name`.", examples=["orders/feature-flags/new-checkout"])
    items: list[str] = Field(
        description="Decision item IDs. More than one when repositories share a key.",
        examples=[["config.reponame1.new-checkout"]],
    )
    environments: list[str] = Field(
        description="Target environments the key applies to.", examples=[["DEV", "UAT", "PROD"]]
    )
    consumers: Opt[list[Consumer]] = Field(
        default=None,
        description=(
            "Runtime producer-to-consumer links: the key is the producer. Planning orders tickets only from "
            "these links."
        ),
    )


class FileConsumer(Model):
    """Code that consumed a retired config item."""

    file: str = Field(
        description="The code that consumed the item.", examples=["src/main/java/example/UserService.java"]
    )
    capability: str = Field(description="The capability that code provides.", examples=["directory_lookup"])


class RetiredConfig(Model):
    """A config item removed in the target state. One record per `remove` config decision."""

    item: str = Field(description="The config decision item ID.", examples=["config.reponame1.ldap-url"])
    retired_capabilities: list[str] = Field(
        description="The capabilities that justify the removal.", examples=[["directory_lookup"]]
    )
    consumers: list[FileConsumer] = Field(
        description=(
            "The `file` and `capability` records copied from the config item, "
            "so a removal transformation knows which code to change."
        )
    )


class ContractSetting(Model):
    """A logical setting a capability needs. Never a value."""

    setting: str = Field(
        description="The logical name, from the capability rule in `reference/`.", examples=["graph_host"]
    )
    purpose: str = Field(description="What the setting is for.", examples=["Microsoft Graph endpoint"])
    sensitivity: Maybe[Literal["secret", "not_secret"]] = Field(
        description="A hint, not a ruling: the human decides the destination in a config decision."
    )  # a hint, not a ruling
    required: bool = Field(
        description="Whether the capability needs the setting. A required setting with no `item` fails the gate."
    )
    item: Opt[str] = Field(
        default=None,
        description="The ID of the `new` config item that binds the setting to a concrete name and store.",
        examples=["config.reponame1.graph-host"],
    )


class TargetCapability(Model):
    """What the code does in the target state, one record per capability.

    Computed from the repository capabilities, the capability rules in `reference/`, and the decisions.
    """

    capability: str = Field(
        description="An id from the capability catalog in `reference/`.", examples=["directory_lookup"]
    )
    status: Literal["retained", "replaced", "retired", "new"] = Field(description="What happens to the capability.")
    replaces: Opt[str] = Field(
        default=None,
        description="For `replaced` and `new` capabilities, the current capability it takes over from.",
        examples=["ldap_lookup"],
    )
    repositories: list[str] = Field(
        description="Repositories that provide or rely on the capability.", examples=[["reponame1"]]
    )
    decisions: Opt[list[str]] = Field(
        default=None, description="IDs of the decisions the status depends on.", examples=[["directory_lookup.TST"]]
    )
    reason: Opt[str] = Field(
        default=None,
        description="Required for `retired`.",
        examples=["Replaced by platform-validated Entra tokens."],
    )
    contract: Opt[list[ContractSetting]] = Field(
        default=None,
        description=(
            "The configuration contract: the logical settings the capability needs. Absent when it needs none."
        ),
    )


class ApplicationRepo(Model):
    """Target state for one application repository."""

    will_migrate: Pending[bool] = Field(
        description=(
            "Whether this repository will be migrated, from the will migrate decision. `pending_decision` until "
            "that decision is decided. Some repositories are for old or replaced infrastructure or dependencies "
            "and do not require migration."
        )
    )
    mirror_repo_url: Opt[Pending[str] | Create] = Field(
        default=None,
        description=(
            "The URL of the mirrored repository, or `create`, from the will migrate decision. Absent when "
            "`will_migrate` is false."
        ),
        examples=["https://github.com/example/reponame1-mirror"],
    )
    helm_values: Opt[Pending[list[HelmValue]]] = Field(
        default=None, description="The Helm values for this repository, from target configuration."
    )


# ---- data, integrations, flows ----


class DataStore(Model):
    """A target data store. One record per current data store that is not retired.

    Computed from the data storage decision.
    """

    name: str = Field(description="Name of the data store.", examples=["tst-orders"])
    source_environment: str = Field(description="The environment of the current data store record.", examples=["PROD"])
    disposition: Literal["migrate", "keep"] = Field(description="Whether the data moves or stays where it is.")
    target_service: Opt[str] = Field(
        default=None, description="The service the data moves to.", examples=["Azure Database for PostgreSQL"]
    )
    target_engine_version: Opt[str] = Field(
        default=None, description="The engine version in the target service.", examples=["16"]
    )
    migration_approach: Opt[str] = Field(
        default=None, description="How the data moves.", examples=["Dump and restore during the cutover window."]
    )
    item: str = Field(description="The decision item ID.", examples=["data_storage.tst-orders.PROD"])


class Destination(Model):
    """An endpoint address and ports."""

    ip: str = Field(description="Endpoint IP address.", examples=["10.20.1.5"])
    ports: list[int] = Field(description="Ports used at the endpoint.", examples=[[22]])


class Integration(Model):
    """A target integration. One record per current integration that is not retired.

    Computed from the integrations decision.
    """

    name: str = Field(description="Name of the integration.", examples=["Nightly settlement file"])
    disposition: Literal["keep", "reroute"] = Field(description="Whether the connection is kept as is or re-routed.")
    destinations: Opt[dict[str, Destination]] = Field(
        default=None,
        description="Per-environment map of `ip` and `ports`, with keys matching `target_state.environments`.",
    )
    item: str = Field(description="The decision item ID.", examples=["integrations.nightly-settlement-file"])


class Flow(Model):
    """A network flow for the `firewall_requests` readiness check.

    One record per environment for each target integration and each target data store that is not
    retired, and only where the source and destination networks differ.
    """

    environment: str = Field(description="Target environment.", examples=["DEV"])
    kind: Literal["integration", "data_store"] = Field(description="What the flow serves.")
    item: str = Field(
        description="The decision item ID of the integration or data store.",
        examples=["integrations.nightly-settlement-file"],
    )
    source_network: str = Field(
        description="The name of the `ckp_cluster` network record, whose `egress_ranges` are the source.",
        examples=["tst-dev-cluster"],
    )
    destination_network: str = Field(
        description=(
            "The name of the network record containing the destination. For an on-prem destination, the record "
            "whose `ranges` contain the endpoint address."
        ),
        examples=["corp-datacenter"],
    )
    destination: Destination = Field(
        description=(
            "For an integration, the record in its `destinations`. For a data store moving to Azure, the endpoint "
            "and port from the deployed evidence. For a data store that stays on-prem, "
            "the endpoint from a human decision."
        )
    )


# ---- identity and authorization ----


class WorkloadIdentity(Model):
    """The identity that calls the directory and other Azure services, from the `directory_lookup` decision."""

    type: str = Field(description="Kind of identity.", examples=["workload_identity"])
    permissions: list[str] = Field(description="Permissions the identity needs.", examples=[["User.ReadBasic.All"]])


class TokenContract(Model):
    """From the `token_contract` item."""

    token_type: Literal["access_token", "id_token"] = Field(description="Type of token.")
    token_version: Literal["1.0", "2.0"] = Field(description="Token version.")
    allowed_callers: list[str] = Field(
        description="Callers allowed to use the token contract.", examples=[["reponame2"]]
    )
    required_roles: Opt[list[str]] = Field(
        default=None, description="Roles the token must carry.", examples=[["MMD.Admin"]]
    )
    required_scopes: Opt[list[str]] = Field(default=None, description="Scopes the token must carry.")
    by_environment: Opt[dict[str, dict[str, str]]] = Field(
        default=None,
        description=(
            "Map of environment name to the `issuer`, `audience`, and `tenant`, which are computed per environment."
        ),
        examples=[
            {
                "PROD": {
                    "issuer": "https://login.microsoftonline.com/<tenant-id>/v2.0",
                    "audience": "api://tst-orders",
                    "tenant": "<tenant-id>",
                }
            }
        ],
    )  # issuer, audience, tenant


class IdentityCrosswalk(Model):
    """From the `identity_crosswalk` item. Absent when no lookup consumes the old directory key."""

    from_: str = Field(alias="from", description="The old directory key.", examples=["employee_id"])
    to: Opt[list[str]] = Field(default=None, description="The target claims it maps to.", examples=[["oid", "tid"]])
    method: Opt[Literal["graph_attribute_match", "mapping_table"]] = Field(
        default=None, description="How the crosswalk is performed."
    )
    graph_property: Opt[str] = Field(default=None, description="The Graph property matched against.")


class ExternalUserIdentity(Model):
    """From the `external_user_identity` item. Absent when no action has `caller_type: external_user`."""

    provider: str = Field(description="External identity provider.", examples=["ping"])
    subject_claim: str = Field(description="Claim that carries the external user's subject.", examples=["sub"])


class Authorization(Model):
    """The token contract, roles, claims, APIM policy references, identity crosswalk, and external user identity.

    Computed from `decisions/authorization.json`. While any item they depend on is `open` or
    `stale`, a field is `pending_decision`.
    """

    token_contract: Opt[Pending[TokenContract]] = Field(default=None, description="From the `token_contract` item.")
    roles: Opt[Pending[list[str]]] = Field(
        default=None,
        description=(
            "The `app_role` of every `authorization` item decided `app_role`, from App Role naming or a human "
            "override. Role definitions only: assigning principals to roles happens in Entra after deployment."
        ),
        examples=[["MMD.Admin"]],
    )
    claims: Opt[Pending[list[str]]] = Field(
        default=None,
        description=(
            "Fed by the `token_claim` targets of the LDAP attributes decision and by the `oid` and `tid` claims "
            "that `identity_crosswalk` requires."
        ),
        examples=[["oid", "tid"]],
    )
    apim_policies: Opt[Pending[list[str]]] = Field(
        default=None,
        description=(
            "The checks APIM enforces, computed from `token_contract`: issuer, audience, tenant, `allowed_callers`, "
            "and `required_roles` when set. There is no decision for it, and APIM enforces nothing else."
        ),
        examples=[["issuer", "audience", "tenant", "allowed_callers", "required_roles"]],
    )
    identity_crosswalk: Opt[Pending[IdentityCrosswalk]] = Field(
        default=None,
        description="From the `identity_crosswalk` item. Absent when no lookup consumes the old directory key.",
    )
    external_user_identity: Opt[Pending[ExternalUserIdentity]] = Field(
        default=None,
        description=(
            "From the `external_user_identity` item, with fields defined in the decision catalog. Absent when "
            "no action has `caller_type: external_user`."
        ),
    )


# ---- sizing and deployment ----


class Autoscaling(Model):
    """Instance-count bounds. If absent on the parent, instances are fixed."""

    min: int = Field(description="Minimum instance count.", examples=[4])
    max: int = Field(description="Maximum instance count.", examples=[8])


class RegionProfile(Model):
    """Sizing for one region. Keys of the parent map must match `regions`."""

    instances: Opt[int] = Field(default=None, description="Number of running instances in the region.", examples=[2])
    autoscaling: Opt[Autoscaling] = Field(default=None, description="Instance-count bounds in the region.")


class TargetRuntimeProfile(Model):
    """Target sizing for one repository in one environment, from the runtime profile decision.

    Has the same `instances`, `cpu`, `memory`, `assumptions`, and `notes` fields as the current
    state runtime profile, plus target-only fields.
    """

    instances: Pending[int] = Field(description="Number of running instances.", examples=[4])
    cpu: Pending[str] = Field(description="CPU allocation.", examples=["2 vCPU"])
    memory: Pending[str] = Field(description="Memory allocation.", examples=["4 GB"])
    storage: Pending[str] = Field(description="Disk or persistent storage required.", examples=["20 GB"])
    autoscaling: Opt[Autoscaling] = Field(
        default=None, description="Instance-count bounds. If absent, `instances` is fixed."
    )
    by_region: Opt[dict[str, RegionProfile]] = Field(
        default=None,
        description=(
            "Map of region name to a record with `instances` and `autoscaling`. If absent, the values apply to "
            "each region."
        ),
    )
    assumptions: Opt[str] = Field(
        default=None,
        description="How the sizing was derived from the current state.",
        examples=["Sized from observed PROD utilization with 30% headroom."],
    )
    notes: Opt[str] = Field(default=None, description="Anything else notable about the environment.")


class Probe(Model):
    """A Kubernetes probe."""

    type: Literal["http", "tcp"] = Field(description="Probe type.")
    port: int = Field(description="Port to probe.", examples=[8080])
    path: Opt[str] = Field(default=None, description="Path to probe. http only.", examples=["/health"])
    period_seconds: Opt[int] = Field(default=None, description="Seconds between probes.", examples=[15])
    timeout_seconds: Opt[int] = Field(default=None, description="Probe timeout in seconds.", examples=[10])
    failure_threshold: Opt[int] = Field(
        default=None, description="Consecutive failures before the probe fails.", examples=[12]
    )


class Probes(Model):
    """The probes of a workload."""

    liveness: Opt[Probe] = Field(default=None, description="Liveness probe.")
    readiness: Opt[Probe] = Field(default=None, description="Readiness probe.")
    startup: Opt[Probe] = Field(default=None, description="Startup probe.")


class Container(Model):
    """An extra (sidecar) container. Absent unless a human decided to keep a sidecar."""

    name: str = Field(description="Container name.")
    image: str = Field(description="Container image.")
    command: Opt[list[str]] = Field(default=None, description="Container command.")
    memory: Opt[str] = Field(default=None, description="Container memory.")


class Ingress(Model):
    """Ingress for a workload. Absent for a workload with no routes."""

    host: str = Field(description="Ingress host.", examples=["reponame1.example.com"])
    service_port: int = Field(description="Service port the ingress targets.", examples=[8080])
    path: Opt[str] = Field(default=None, description="Ingress path.", examples=["/api"])
    annotations: Opt[dict[str, Any]] = Field(default=None, description="Ingress annotations.")


class Workload(Model):
    """A standard Kubernetes workload.

    Renders to a Deployment, plus a Service and Ingress when it has `ingress`.
    """

    name: str = Field(description="Unique within the repository.", examples=["reponame1"])
    process_type: str = Field(description="The PCF process type, such as `web` or `worker`.", examples=["web"])
    image: Pending[str] = Field(
        description="The container image, or `pending_decision` until the mirror repository's pipeline produces it."
    )
    command: Opt[list[str]] = Field(
        default=None, description="Container command. Absent when the image entrypoint runs."
    )
    args: Opt[list[str]] = Field(
        default=None, description="Container arguments. Absent when the image entrypoint runs."
    )
    ports: Opt[list[int]] = Field(
        default=None, description="Container ports. Defaults to `[8080]`.", examples=[[8080]]
    )
    probes: Opt[Probes] = Field(default=None, description="Liveness, readiness, and startup probes.")
    containers: Opt[list[Container]] = Field(
        default=None, description="Extra (sidecar) containers. Absent unless a human decided to keep a sidecar."
    )
    ingress: Opt[Ingress] = Field(default=None, description="Absent for a workload with no routes.")
    termination_grace_seconds: Opt[int] = Field(default=None, description="Termination grace period in seconds.")
    labels: Opt[dict[str, str]] = Field(default=None, description="Labels, from the manifest `metadata`.")
    annotations: Opt[dict[str, str]] = Field(default=None, description="Annotations, from the manifest `metadata`.")


class TargetDeployment(Model):
    """Kubernetes workloads for one repository in one environment, replacing the PCF manifest.

    Holds no sizing (`runtime_profile`) or configuration (`helm_values`, App Config, Key Vault).
    """

    workloads: Pending[list[Workload]] = Field(description="The workloads for the repository.")


class InfraConfiguration(Model):
    """Whether one infrastructure configuration is needed, and why."""

    needed: bool = Field(description="Whether this configuration is required by the infrastructure.")
    rationale: Opt[str] = Field(
        default=None,
        description="Any notes on why `needed` is true or false.",
        examples=["Holds the secrets listed in `key_vault_secrets`."],
    )


class Infrastructure(Model):
    """Requirements for building the infrastructure, from the infrastructure decision."""

    configurations: dict[str, InfraConfiguration] = Field(
        description=(
            "Map of configuration name to configuration record, indicating if and why the configuration is "
            "needed. Based on the Opinionated Core Infra repository."
        ),
        examples=[{"key_vault": {"needed": True}, "service_bus": {"needed": False}}],
    )


class TargetState(Model):
    """The computed target state, rolled out in parts per environment.

    Every field comes from a decision, from `tla_info.yaml`, or, for `capabilities`, from the rules in
    `reference/`. A field is never empty: it holds `pending_decision` while waiting on a human, `unknown`
    while waiting on evidence, or `create`. A field is absent only when it is optional and doesn't apply.
    """

    meta: TargetMeta = Field(description="Standard metadata section, plus section fingerprints.")
    infrastructure_repos: Pending[list[str]] | Create = Field(
        description="Infrastructure repository URLs, or `create`, from the infrastructure decision.",
        examples=[["https://github.com/example/tst-infra"]],
    )
    isolation_zone_repo: Pending[str] | Create = Field(
        description="The isolation zone repository URL, or `create`, from the infrastructure decision."
    )
    on_prem_access_required: Pending[bool] = Field(
        description=(
            "Derived from the solution design document (SDD) evidence. `true` when the target state needs "
            "access to the on-prem network, in which case `networks` includes the `on_prem` record."
        )
    )
    networks: Pending[dict[str, list[Network]]] = Field(
        description=(
            "Map of environment name to a list of network records. Keys must match `environments`, and `name` "
            "is unique within an environment."
        )
    )
    application_repos: dict[str, ApplicationRepo] = Field(
        description="Mapping of application repository name to application repo record."
    )
    target_platform: Pending[Literal["aca", "ckp"]] = Field(description="From the target platform decision.")
    environments: Pending[list[str]] = Field(
        description=(
            "Environments used in the target state, from the target platform decision. Also the rollout order."
        ),
        examples=[["DEV", "UAT", "PROD"]],
    )
    environment_mapping: Pending[dict[str, str]] = Field(
        description=(
            "Map of each target environment name to the `current_state.environments` name it replaces, or `new`. "
            "Every other file uses the target names."
        ),
        examples=[{"DEV": "DEV", "UAT": "UAT", "PROD": "PROD"}],
    )
    regions: Pending[list[str]] = Field(
        description="Target regions, copied from `tla_info.target_regions`.", examples=[["centralus", "eastus2"]]
    )
    infrastructure: Pending[Infrastructure] = Field(description="Requirements for building the infrastructure.")
    key_vault_secrets: Pending[list[KeyVaultSecret]] = Field(description="Computed from config decisions.")
    app_config_keys: Pending[list[AppConfigKey]] = Field(description="Computed from config decisions.")
    retired_config: Pending[list[RetiredConfig]] = Field(description="Computed from the `remove` config decisions.")
    capabilities: Pending[list[TargetCapability]] = Field(
        description=(
            "Computed by applying the capability rules in `reference/` to the current state and the decisions."
        )
    )
    data_storage: Pending[list[DataStore]] = Field(description="From the data storage decision.")
    integrations: Pending[list[Integration]] = Field(description="From the integrations decision.")
    flows: Pending[list[Flow]] | Literal["pending_evidence"] = Field(
        description=(
            "Computed network flows covering the integrations and data stores that cross networks. "
            "`pending_evidence` until the deployed evidence exists for the environment."
        )
    )
    workload_identity: Pending[dict[str, WorkloadIdentity]] = Field(
        description=(
            "Map of environment name to the identity that calls the directory and other Azure services, from "
            "the directory lookup decision. Keys match `environments`. Absent when no attribute is an "
            "`approved_directory_lookup`."
        )
    )
    authorization: Pending[Authorization] = Field(
        description=(
            "The token contract, roles, claims, APIM policy references, identity crosswalk, "
            "and external user identity."
        )
    )
    runtime_profile: Pending[dict[str, dict[str, TargetRuntimeProfile]]] = Field(
        description=(
            "Map of environment name to a map of repository name to a target runtime profile, from the runtime "
            "profile decision."
        )
    )
    deployment: Opt[Pending[dict[str, dict[str, TargetDeployment]]]] = Field(
        default=None,
        description=(
            "Map of environment name to a map of repository name to a deployment record, from the deployment "
            "decision. Present only when `target_platform` is `ckp`. Sizing stays in `runtime_profile`."
        ),
    )
