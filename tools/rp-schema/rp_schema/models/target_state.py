"""target_state.yaml (docs/data-target-state.md).

Fields that depend on a decision accept `Pending` (unknown or pending_decision). `create`
appears only on infrastructure_repos, isolation_zone_repo and mirror_repo_url.
"""

from typing import Annotated, Any, Literal

from pydantic import Field

from .base import Create, Maybe, Model, Opt, Pending, TargetMeta

# ---- networks ----


class AzureNetwork(Model):
    name: str
    kind: Literal["azure"]
    subscription: Opt[Pending[str]] = None
    vnet: Opt[Pending[str]] = None
    subnets: Opt[Pending[list[str]]] = None
    ranges: Opt[Pending[list[str]]] = None


class OnPremNetwork(Model):
    name: str
    kind: Literal["on_prem"]
    ranges: Opt[Pending[list[str]]] = None


class CkpClusterNetwork(Model):
    name: str
    kind: Literal["ckp_cluster"]
    namespace: Opt[Pending[str]] = None
    subscription: Opt[Pending[str]] = None
    hostnames: Opt[Pending[list[str]]] = None
    egress_ranges: Opt[Pending[list[str]]] = None


Network = Annotated[AzureNetwork | OnPremNetwork | CkpClusterNetwork, Field(discriminator="kind")]

# ---- configuration ----


class HelmValue(Model):
    key: Pending[str]
    item: str
    environments: list[str]


class Consumer(Model):
    repository: str
    capability: str


class KeyVaultSecret(Model):
    name: str
    delivery: Literal["env_var", "mounted_file", "app_reads_vault"]
    items: list[str]
    environments: list[str]
    consumers: Opt[list[Consumer]] = None


class AppConfigKey(Model):
    key: str
    items: list[str]
    environments: list[str]
    consumers: Opt[list[Consumer]] = None


class FileConsumer(Model):
    file: str
    capability: str


class RetiredConfig(Model):
    item: str
    retired_capabilities: list[str]
    consumers: list[FileConsumer]


class ContractSetting(Model):
    setting: str
    purpose: str
    sensitivity: Maybe[Literal["secret", "not_secret"]]  # a hint, not a ruling
    required: bool
    item: Opt[str] = None


class TargetCapability(Model):
    capability: str
    status: Literal["retained", "replaced", "retired", "new"]
    replaces: Opt[str] = None
    repositories: list[str]
    decisions: Opt[list[str]] = None
    reason: Opt[str] = None
    contract: Opt[list[ContractSetting]] = None


class ApplicationRepo(Model):
    will_migrate: Pending[bool]
    mirror_repo_url: Opt[Pending[str] | Create] = None
    helm_values: Opt[Pending[list[HelmValue]]] = None


# ---- data, integrations, flows ----


class DataStore(Model):
    name: str
    source_environment: str
    disposition: Literal["migrate", "keep"]
    target_service: Opt[str] = None
    target_engine_version: Opt[str] = None
    migration_approach: Opt[str] = None
    item: str


class Destination(Model):
    ip: str
    ports: list[int]


class Integration(Model):
    name: str
    disposition: Literal["keep", "reroute"]
    destinations: Opt[dict[str, Destination]] = None
    item: str


class Flow(Model):
    environment: str
    kind: Literal["integration", "data_store"]
    item: str
    source_network: str
    destination_network: str
    destination: Destination


# ---- identity and authorization ----


class WorkloadIdentity(Model):
    type: str
    permissions: list[str]


class TokenContract(Model):
    token_type: Literal["access_token", "id_token"]
    token_version: Literal["1.0", "2.0"]
    allowed_callers: list[str]
    required_roles: Opt[list[str]] = None
    required_scopes: Opt[list[str]] = None
    by_environment: Opt[dict[str, dict[str, str]]] = None  # issuer, audience, tenant


class IdentityCrosswalk(Model):
    from_: str = Field(alias="from")
    to: Opt[list[str]] = None
    method: Opt[Literal["graph_attribute_match", "mapping_table"]] = None
    graph_property: Opt[str] = None


class ExternalUserIdentity(Model):
    provider: str
    subject_claim: str


class Authorization(Model):
    token_contract: Opt[Pending[TokenContract]] = None
    roles: Opt[Pending[list[str]]] = None
    claims: Opt[Pending[list[str]]] = None
    apim_policies: Opt[Pending[list[str]]] = None
    identity_crosswalk: Opt[Pending[IdentityCrosswalk]] = None
    external_user_identity: Opt[Pending[ExternalUserIdentity]] = None


# ---- sizing and deployment ----


class Autoscaling(Model):
    min: int
    max: int


class RegionProfile(Model):
    instances: Opt[int] = None
    autoscaling: Opt[Autoscaling] = None


class TargetRuntimeProfile(Model):
    instances: Pending[int]
    cpu: Pending[str]
    memory: Pending[str]
    storage: Pending[str]
    autoscaling: Opt[Autoscaling] = None
    by_region: Opt[dict[str, RegionProfile]] = None
    assumptions: Opt[str] = None
    notes: Opt[str] = None


class Probe(Model):
    type: Literal["http", "tcp"]
    port: int
    path: Opt[str] = None
    period_seconds: Opt[int] = None
    timeout_seconds: Opt[int] = None
    failure_threshold: Opt[int] = None


class Probes(Model):
    liveness: Opt[Probe] = None
    readiness: Opt[Probe] = None
    startup: Opt[Probe] = None


class Container(Model):
    name: str
    image: str
    command: Opt[list[str]] = None
    memory: Opt[str] = None


class Ingress(Model):
    host: str
    service_port: int
    path: Opt[str] = None
    annotations: Opt[dict[str, Any]] = None


class Workload(Model):
    name: str
    process_type: str
    image: Pending[str]
    command: Opt[list[str]] = None
    args: Opt[list[str]] = None
    ports: Opt[list[int]] = None
    probes: Opt[Probes] = None
    containers: Opt[list[Container]] = None
    ingress: Opt[Ingress] = None
    termination_grace_seconds: Opt[int] = None
    labels: Opt[dict[str, str]] = None
    annotations: Opt[dict[str, str]] = None


class TargetDeployment(Model):
    workloads: Pending[list[Workload]]


class InfraConfiguration(Model):
    needed: bool
    rationale: Opt[str] = None


class Infrastructure(Model):
    configurations: dict[str, InfraConfiguration]


class TargetState(Model):
    meta: TargetMeta
    infrastructure_repos: Pending[list[str]] | Create
    isolation_zone_repo: Pending[str] | Create
    on_prem_access_required: Pending[bool]
    networks: Pending[dict[str, list[Network]]]
    application_repos: dict[str, ApplicationRepo]
    target_platform: Pending[Literal["aca", "ckp"]]
    environments: Pending[list[str]]
    environment_mapping: Pending[dict[str, str]]
    regions: Pending[list[str]]
    infrastructure: Pending[Infrastructure]
    key_vault_secrets: Pending[list[KeyVaultSecret]]
    app_config_keys: Pending[list[AppConfigKey]]
    retired_config: Pending[list[RetiredConfig]]
    capabilities: Pending[list[TargetCapability]]
    data_storage: Pending[list[DataStore]]
    integrations: Pending[list[Integration]]
    flows: Pending[list[Flow]] | Literal["pending_evidence"]
    workload_identity: Pending[dict[str, WorkloadIdentity]]
    authorization: Pending[Authorization]
    runtime_profile: Pending[dict[str, dict[str, TargetRuntimeProfile]]]
    deployment: Opt[Pending[dict[str, dict[str, TargetDeployment]]]] = None
