"""current_state.yaml (docs/data-current-state.md).

`unknown` (Maybe) is accepted where the data docs say a field or record accepts it.
Fields are optional because investigation passes fill a repository in over time.
"""

from typing import Literal

from .base import Maybe, Meta, Model, Opt

# ---- repositories ----


class Description(Model):
    type: Opt[Maybe[str]] = None
    runtime: Opt[str] = None
    framework: Opt[str] = None
    summary: Opt[str] = None


class Probe(Model):
    port: int
    path: str


ProbeValue = Maybe[Probe | Literal["absent"]]


class RuntimeBehavior(Model):
    logging_destination: Opt[Maybe[Literal["stdout", "file", "both", "other"]]] = None
    liveness_probe: Opt[ProbeValue] = None
    readiness_probe: Opt[ProbeValue] = None
    startup_probe: Opt[ProbeValue] = None
    graceful_shutdown: Opt[Maybe[Literal["handled", "not_handled"]]] = None
    local_filesystem_state: Opt[Maybe[bool]] = None
    is_container_ready: Opt[bool | Literal["not_applicable"]] = None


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
    summary: Opt[str] = None
    checked_files: Opt[list[str]] = None
    # coupling found
    notable_observations: Opt[list[str]] = None
    configuration: Opt[str] = None
    db_entry_points: Opt[list[str]] = None
    other_db_use: Opt[list[OtherDbUse]] = None
    discovery_methodology: Opt[list[str]] = None


class ConfigSource(Model):
    source: Literal["vcap_services", "vcap_application", "cf_env_library", "other"]
    description: str


class ConfigBehavior(Model):
    sources: Opt[Maybe[Literal["none"] | list[ConfigSource]]] = None
    bootstrap: Opt[Maybe[str]] = None
    profile_resolution: Opt[Maybe[str]] = None
    precedence: Opt[Maybe[list[str]]] = None
    refresh: Opt[Maybe[Literal["none", "restart", "dynamic"]]] = None
    defaults: Opt[Maybe[str]] = None
    missing_required: Opt[Maybe[Literal["fail_fast", "silent_default"]]] = None


class Consumer(Model):
    file: str
    capability: Opt[str] = None


class Binding(Model):
    service: str
    is_user_provided: bool


class ConfigItem(Model):
    name: str
    kind: Maybe[Literal["env_var", "file", "config_server", "vault", "cyberark", "service_binding", "other"]]
    location: Maybe[str]
    locations: Opt[dict[str, str]] = None
    access: Maybe[Literal["env_var", "property_injection", "file_read", "sdk_call", "service_binding"]]
    consumers: Opt[list[Consumer]] = None
    is_secret: Maybe[bool]
    environments: list[str]
    profiles: Opt[list[str]] = None
    data_store: Opt[str | dict[str, str]] = None
    binding: Opt[Binding] = None


class Capability(Model):
    capability: str
    consumers: list[Consumer]


class Outcomes(Model):
    match: Opt[Maybe[str]] = None
    no_match: Opt[Maybe[str]] = None
    multiple: Opt[Maybe[str]] = None
    truncated: Opt[Maybe[str]] = None
    missing_attributes: Opt[Maybe[str]] = None
    failure: Opt[Maybe[str]] = None


class LdapLookup(Model):
    name: str
    entrypoint: Opt[Maybe[str]] = None
    caller: Opt[Maybe[str]] = None
    purpose: Opt[Maybe[str]] = None
    search_key: Opt[Maybe[str]] = None
    filter: Opt[Maybe[str]] = None
    scope: Opt[Maybe[str]] = None
    base_dn: Opt[Maybe[str]] = None
    bind_identity: Opt[Maybe[str]] = None
    config_source: Opt[Maybe[str]] = None
    subject: Opt[Maybe[Literal["current_user", "supplied_id", "both"]]] = None
    authorization_check: Opt[Maybe[str]] = None  # a description, or `none`
    attributes_requested: Opt[Maybe[list[str]]] = None
    attributes_consumed: Opt[Maybe[list[str]]] = None
    result_limit: Opt[Maybe[int]] = None
    reads_past_first_page: Opt[Maybe[bool]] = None
    ordering: Opt[Maybe[str]] = None
    paging: Opt[Maybe[str]] = None
    input_handling: Opt[Maybe[str]] = None
    outcomes: Opt[Outcomes] = None
    tests: Opt[Maybe[list[str]]] = None
    consumers: Opt[list[Consumer]] = None


class UrlMapping(Model):
    path: str
    oes_path: str


class AuthzAction(Model):
    action: Maybe[str]
    effect: Maybe[Literal["allow", "deny"]]
    subjects: Maybe[list[str]]
    exemptions: Opt[Maybe[list[str]]] = None
    bypasses: Opt[Maybe[list[str]]] = None
    attribute_dependent: Opt[Maybe[bool]] = None
    representable_as_role: Opt[Maybe[bool]] = None
    enforcement_point: Opt[Maybe[Literal["gateway", "api"]]] = None
    check_level: Opt[Maybe[Literal["url_resource", "method", "calling_service", "user_interface"]]] = None
    role_mapping: Opt[Maybe[str]] = None
    profiles: Opt[Maybe[list[str]]] = None
    tests: Opt[Maybe[list[str]]] = None
    caller_type: Opt[Maybe[Literal["internal_user", "service", "external_user"]]] = None


class AuthzResource(Model):
    resource: str
    actions: list[AuthzAction]


class Authorization(Model):
    oes_resource_url_map: Opt[list[UrlMapping]] = None
    resources: Opt[list[AuthzResource]] = None


class Repository(Model):
    url: str
    description: Opt[Description] = None
    dependencies: Opt[dict[str, str]] = None
    runtime_behavior: Opt[RuntimeBehavior] = None
    vulnerability_scan: Opt[Maybe[VulnerabilityCounts]] = None
    data_coupling: Opt[DataCoupling] = None
    config_behavior: Opt[ConfigBehavior] = None
    config_items: Opt[list[ConfigItem]] = None
    capabilities: Opt[list[Capability]] = None
    ldap_lookups: Opt[Maybe[Literal["none"] | list[LdapLookup]]] = None
    ntappsec: Opt[Maybe[Literal["present", "none"]]] = None
    authorization: Opt[Maybe[Literal["none"] | Authorization]] = None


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
    utilization: Opt[Maybe[str]] = None
    peak_load: Opt[Maybe[str]] = None
    assumptions: Opt[str] = None
    notes: Opt[str] = None


class HealthCheck(Model):
    type: Opt[str] = None
    http_endpoint: Opt[str] = None
    invocation_timeout: Opt[int] = None
    interval: Opt[int] = None
    timeout: Opt[int] = None


class Route(Model):
    route: str
    protocol: Opt[str] = None
    options: Opt[dict[str, str]] = None


class Process(HealthCheck):
    command: str | None = None
    instances: Opt[int] = None
    memory: Opt[str] = None
    disk_quota: Opt[str] = None


class Sidecar(Model):
    name: str
    process_types: list[str]
    command: str
    memory: Opt[str] = None


class DockerSpec(Model):
    image: str
    username: Opt[str] = None  # never the password


class Metadata(Model):
    labels: Opt[dict[str, str]] = None
    annotations: Opt[dict[str, str]] = None


class DeploymentApp(Model):
    app_name: str
    manifest_path: str
    normalized_from: Opt[list[str]] = None
    lifecycle: Opt[Literal["buildpack", "cnb", "docker"]] = None
    buildpacks: Opt[list[str]] = None
    stack: Opt[str] = None
    command: str | None = None  # null means "use the buildpack start command"
    path: Opt[str] = None
    version: Opt[str] = None
    docker: Opt[DockerSpec] = None
    health_check: Opt[HealthCheck] = None
    readiness_health_check: Opt[HealthCheck] = None
    routes: Opt[list[Route]] = None
    no_route: Opt[bool] = None
    random_route: Opt[bool] = None
    processes: Opt[list[Process]] = None
    sidecars: Opt[list[Sidecar]] = None
    features: Opt[dict[str, bool]] = None
    metadata: Opt[Metadata] = None
    log_rate_limit_per_second: Opt[str | int] = None
    config_refs: Opt[list[str]] = None


class CurrentState(Model):
    meta: Meta
    repositories: dict[str, Repository]
    dependency_lifecycles: list[DependencyLifecycle]
    data_storage: list[DataStore]
    integrations: list[Integration]
    environments: list[str]
    runtime_profile: dict[str, dict[str, RuntimeProfile]]
    deployment: dict[str, dict[str, list[DeploymentApp]]]
