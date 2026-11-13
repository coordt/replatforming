"""target_state.yaml (docs/data-target-state.md).

Fields that depend on a decision accept `Pending` (unknown or pending_decision). `create`
appears only on infrastructure_repos, isolation_zone_repo and mirror_repo_url.
"""

from typing import Annotated, Any, Literal

from pydantic import Field

from .base import Create, Maybe, Model, Pending, TargetMeta

# ---- networks ----


class AzureNetwork(Model):
    name: str
    kind: Literal["azure"]
    subscription: Pending[str] = None
    vnet: Pending[str] = None
    subnets: Pending[list[str]] = None
    ranges: Pending[list[str]] = None


class OnPremNetwork(Model):
    name: str
    kind: Literal["on_prem"]
    ranges: Pending[list[str]] = None


class CkpClusterNetwork(Model):
    name: str
    kind: Literal["ckp_cluster"]
    namespace: Pending[str] = None
    subscription: Pending[str] = None
    hostnames: Pending[list[str]] = None
    egress_ranges: Pending[list[str]] = None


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
    consumers: list[Consumer] = None


class AppConfigKey(Model):
    key: str
    items: list[str]
    environments: list[str]
    consumers: list[Consumer] = None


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
    item: str = None


class TargetCapability(Model):
    capability: str
    status: Literal["retained", "replaced", "retired", "new"]
    replaces: str = None
    repositories: list[str]
    decisions: list[str] = None
    reason: str = None
    contract: list[ContractSetting] = None


class ApplicationRepo(Model):
    will_migrate: Pending[bool]
    mirror_repo_url: Pending[str] | Create = None
    helm_values: Pending[list[HelmValue]] = None


# ---- data, integrations, flows ----


class DataStore(Model):
    name: str
    source_environment: str
    disposition: Literal["migrate", "keep"]
    target_service: str = None
    target_engine_version: str = None
    migration_approach: str = None
    item: str


class Destination(Model):
    ip: str
    ports: list[int]


class Integration(Model):
    name: str
    disposition: Literal["keep", "reroute"]
    destinations: dict[str, Destination] = None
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
    required_roles: list[str] = None
    required_scopes: list[str] = None
    by_environment: dict[str, dict[str, str]] = None  # issuer, audience, tenant


class IdentityCrosswalk(Model):
    from_: str = Field(alias="from")
    to: list[str] = None
    method: Literal["graph_attribute_match", "mapping_table"] = None
    graph_property: str = None


class ExternalUserIdentity(Model):
    provider: str
    subject_claim: str


class Authorization(Model):
    token_contract: Pending[TokenContract] = None
    roles: Pending[list[str]] = None
    claims: Pending[list[str]] = None
    apim_policies: Pending[list[str]] = None
    identity_crosswalk: Pending[IdentityCrosswalk] = None
    external_user_identity: Pending[ExternalUserIdentity] = None


# ---- sizing and deployment ----


class Autoscaling(Model):
    min: int
    max: int


class RegionProfile(Model):
    instances: int = None
    autoscaling: Autoscaling = None


class TargetRuntimeProfile(Model):
    instances: Pending[int]
    cpu: Pending[str]
    memory: Pending[str]
    storage: Pending[str]
    autoscaling: Autoscaling = None
    by_region: dict[str, RegionProfile] = None
    assumptions: str = None
    notes: str = None


class Probe(Model):
    type: Literal["http", "tcp"]
    port: int
    path: str = None
    period_seconds: int = None
    timeout_seconds: int = None
    failure_threshold: int = None


class Probes(Model):
    liveness: Probe = None
    readiness: Probe = None
    startup: Probe = None


class Container(Model):
    name: str
    image: str
    command: list[str] = None
    memory: str = None


class Ingress(Model):
    host: str
    service_port: int
    path: str = None
    annotations: dict[str, Any] = None


class Workload(Model):
    name: str
    process_type: str
    image: Pending[str]
    command: list[str] = None
    args: list[str] = None
    ports: list[int] = None
    probes: Probes = None
    containers: list[Container] = None
    ingress: Ingress = None
    termination_grace_seconds: int = None
    labels: dict[str, str] = None
    annotations: dict[str, str] = None


class TargetDeployment(Model):
    workloads: Pending[list[Workload]]


class InfraConfiguration(Model):
    needed: bool
    rationale: str = None


class Infrastructure(Model):
    configurations: dict[str, InfraConfiguration]


class TargetState(Model):
    meta: TargetMeta
    infrastructure_repos: Pending[list[str]] | Create = None
    isolation_zone_repo: Pending[str] | Create = None
    on_prem_access_required: Pending[bool] = None
    networks: Pending[dict[str, list[Network]]] = None
    application_repos: dict[str, ApplicationRepo] = None
    target_platform: Pending[Literal["aca", "ckp"]] = None
    environments: Pending[list[str]] = None
    environment_mapping: Pending[dict[str, str]] = None
    regions: Pending[list[str]] = None
    infrastructure: Pending[Infrastructure] = None
    key_vault_secrets: Pending[list[KeyVaultSecret]] = None
    app_config_keys: Pending[list[AppConfigKey]] = None
    retired_config: Pending[list[RetiredConfig]] = None
    capabilities: Pending[list[TargetCapability]] = None
    data_storage: Pending[list[DataStore]] = None
    integrations: Pending[list[Integration]] = None
    flows: Pending[list[Flow]] | Literal["pending_evidence"] = None
    workload_identity: Pending[dict[str, WorkloadIdentity]] = None
    authorization: Pending[Authorization] = None
    runtime_profile: Pending[dict[str, dict[str, TargetRuntimeProfile]]] = None
    deployment: Pending[dict[str, dict[str, TargetDeployment]]] = None
