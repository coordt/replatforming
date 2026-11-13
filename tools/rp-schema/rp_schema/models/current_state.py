"""current_state.yaml (docs/data-current-state.md).

`unknown` (Maybe) is accepted where the data docs say a field or record accepts it.
Fields are optional because investigation passes fill a repository in over time.
"""

from typing import Literal

from .base import Maybe, Meta, Model

# ---- repositories ----


class Description(Model):
    type: Maybe[str] = None
    runtime: str = None
    framework: str = None
    summary: str = None


class Probe(Model):
    port: int
    path: str


ProbeValue = Maybe[Probe | Literal["absent"]]


class RuntimeBehavior(Model):
    logging_destination: Maybe[Literal["stdout", "file", "both", "other"]] = None
    liveness_probe: ProbeValue = None
    readiness_probe: ProbeValue = None
    startup_probe: ProbeValue = None
    graceful_shutdown: Maybe[Literal["handled", "not_handled"]] = None
    local_filesystem_state: Maybe[bool] = None
    is_container_ready: bool | Literal["not_applicable"] = None


class VulnerabilityCounts(Model):
    critical: int
    high: int
    medium: int
    low: int


class OtherDbUse(Model):
    description: str
    file: str


class DataCoupling(Model):
    # no coupling found
    summary: str = None
    checked_files: list[str] = None
    # coupling found
    notable_observations: list[str] = None
    configuration: str = None
    db_entry_points: list[str] = None
    other_db_use: list[OtherDbUse] = None
    discovery_methodology: list[str] = None


class ConfigSource(Model):
    source: Literal["vcap_services", "vcap_application", "cf_env_library", "other"]
    description: str


class ConfigBehavior(Model):
    sources: Maybe[Literal["none"] | list[ConfigSource]] = None
    bootstrap: Maybe[str] = None
    profile_resolution: Maybe[str] = None
    precedence: Maybe[list[str]] = None
    refresh: Maybe[Literal["none", "restart", "dynamic"]] = None
    defaults: Maybe[str] = None
    missing_required: Maybe[Literal["fail_fast", "silent_default"]] = None


class Consumer(Model):
    file: str
    capability: str = None


class Binding(Model):
    service: str
    is_user_provided: bool


class ConfigItem(Model):
    name: str
    kind: Maybe[
        Literal["env_var", "file", "config_server", "vault", "cyberark", "service_binding", "other"]
    ]
    location: Maybe[str]
    locations: dict[str, str] = None
    access: Maybe[
        Literal["env_var", "property_injection", "file_read", "sdk_call", "service_binding"]
    ]
    consumers: list[Consumer] = None
    is_secret: Maybe[bool]
    environments: list[str]
    profiles: list[str] = None
    data_store: str | dict[str, str] = None
    binding: Binding = None


class Capability(Model):
    capability: str
    consumers: list[Consumer]


class Outcomes(Model):
    match: Maybe[str] = None
    no_match: Maybe[str] = None
    multiple: Maybe[str] = None
    truncated: Maybe[str] = None
    missing_attributes: Maybe[str] = None
    failure: Maybe[str] = None


class LdapLookup(Model):
    name: str
    entrypoint: Maybe[str] = None
    caller: Maybe[str] = None
    purpose: Maybe[str] = None
    search_key: Maybe[str] = None
    filter: Maybe[str] = None
    scope: Maybe[str] = None
    base_dn: Maybe[str] = None
    bind_identity: Maybe[str] = None
    config_source: Maybe[str] = None
    subject: Maybe[Literal["current_user", "supplied_id", "both"]] = None
    authorization_check: Maybe[str] = None  # a description, or `none`
    attributes_requested: Maybe[list[str]] = None
    attributes_consumed: Maybe[list[str]] = None
    result_limit: Maybe[int] = None
    reads_past_first_page: Maybe[bool] = None
    ordering: Maybe[str] = None
    paging: Maybe[str] = None
    input_handling: Maybe[str] = None
    outcomes: Outcomes = None
    tests: Maybe[list[str]] = None
    consumers: list[Consumer] = None


class UrlMapping(Model):
    path: str
    oes_path: str


class AuthzAction(Model):
    action: Maybe[str]
    effect: Maybe[Literal["allow", "deny"]]
    subjects: Maybe[list[str]]
    exemptions: Maybe[list[str]] = None
    bypasses: Maybe[list[str]] = None
    attribute_dependent: Maybe[bool] = None
    representable_as_role: Maybe[bool] = None
    enforcement_point: Maybe[Literal["gateway", "api"]] = None
    check_level: Maybe[Literal["url_resource", "method", "calling_service", "user_interface"]] = None
    role_mapping: Maybe[str] = None
    profiles: Maybe[list[str]] = None
    tests: Maybe[list[str]] = None
    caller_type: Maybe[Literal["internal_user", "service", "external_user"]] = None


class AuthzResource(Model):
    resource: str
    actions: list[AuthzAction]


class Authorization(Model):
    oes_resource_url_map: list[UrlMapping] = None
    resources: list[AuthzResource] = None


class Repository(Model):
    url: str
    description: Description = None
    dependencies: dict[str, str] = None
    runtime_behavior: RuntimeBehavior = None
    vulnerability_scan: Maybe[VulnerabilityCounts] = None
    data_coupling: DataCoupling = None
    config_behavior: ConfigBehavior = None
    config_items: list[ConfigItem] = None
    capabilities: list[Capability] = None
    ldap_lookups: Maybe[Literal["none"] | list[LdapLookup]] = None
    ntappsec: Maybe[Literal["present", "none"]] = None
    authorization: Maybe[Literal["none"] | Authorization] = None


# ---- top-level lists and maps ----


class DependencyLifecycle(Model):
    name: str
    version: str
    repositories_affected: list[str]
    lifecycle: Maybe[Literal["end_of_life", "end_of_support", "outdated", "current"]]
    target_version: Maybe[str]


class Hosting(Model):
    provider: str
    location: Maybe[str]
    environment: str


class DataStore(Model):
    name: str
    category: Literal["relational", "key_value", "document", "object", "file", "search", "other"]
    engine: str
    engine_version: Maybe[str]
    hosting: Hosting
    purpose: str
    owner: str
    access: dict[str, Maybe[Literal["read_only", "read_write"]]]
    schema_migration: Maybe[str]  # for example liquibase, none


class Destination(Model):
    ip: str
    ports: list[int]


class Integration(Model):
    name: str
    direction: Literal["inbound", "outbound"]
    counterparty: str
    protocol: Maybe[str]
    repositories_affected: list[str]
    destinations: dict[str, Destination]


class RuntimeProfile(Model):
    instances: int
    cpu: Maybe[str]
    memory: Maybe[str]
    utilization: Maybe[str] = None
    peak_load: Maybe[str] = None
    assumptions: str = None
    notes: str = None


class HealthCheck(Model):
    type: str = None
    http_endpoint: str = None
    invocation_timeout: int = None
    interval: int = None
    timeout: int = None


class Route(Model):
    route: str
    protocol: str = None
    options: dict[str, str] = None


class Process(HealthCheck):
    command: str | None = None
    instances: int = None
    memory: str = None
    disk_quota: str = None


class Sidecar(Model):
    name: str
    process_types: list[str]
    command: str
    memory: str = None


class DockerSpec(Model):
    image: str
    username: str = None  # never the password


class Metadata(Model):
    labels: dict[str, str] = None
    annotations: dict[str, str] = None


class DeploymentApp(Model):
    app_name: str
    manifest_path: str
    normalized_from: list[str] = None
    lifecycle: Literal["buildpack", "cnb", "docker"] = None
    buildpacks: list[str] = None
    stack: str = None
    command: str | None = None  # null means "use the buildpack start command"
    path: str = None
    version: str = None
    docker: DockerSpec = None
    health_check: HealthCheck = None
    readiness_health_check: HealthCheck = None
    routes: list[Route] = None
    no_route: bool = None
    random_route: bool = None
    processes: list[Process] = None
    sidecars: list[Sidecar] = None
    features: dict[str, bool] = None
    metadata: Metadata = None
    log_rate_limit_per_second: str | int = None
    config_refs: list[str] = None


class CurrentState(Model):
    meta: Meta
    repositories: dict[str, Repository]
    dependency_lifecycles: list[DependencyLifecycle]
    data_storage: list[DataStore]
    integrations: list[Integration]
    environments: list[str]
    runtime_profile: dict[str, dict[str, RuntimeProfile]]
    deployment: dict[str, dict[str, list[DeploymentApp]]]
