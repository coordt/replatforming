"""current_state.yaml (docs/data-current-state.md).

`unknown` (Maybe) is accepted where the data docs say a field or record accepts it.
Fields are optional because investigation passes fill a repository in over time.
"""

from typing import Literal

from pydantic import Field, StrictBool, model_validator

from .base import ExtractedMeta, Maybe, Model, Opt
from .decisions import Destination  # ruff: ignore[typing-only-first-party-import] -- pydantic needs it at runtime

# ---- repositories ----


class Description(Model):
    """High-level summary of a repository, from the "description" investigation pass."""

    type: Opt[Maybe[str]] = Field(
        default=None,
        description=(
            "Classification of the repository, such as `app_service`, `infrastructure`, `library`, or `configuration`."
        ),
        examples=["app_service"],
    )
    runtime: Opt[str] = Field(
        default=None,
        description="Java/Typescript/Python/etc. and the targeted version, if applicable.",
        examples=["Java 8"],
    )
    framework: Opt[str] = Field(
        default=None,
        description="Spring Boot/Django/React/etc. and the targeted version, if applicable.",
        examples=["Spring Boot 3.2"],
    )
    summary: Opt[str] = Field(
        default=None,
        description=(
            "Short description of the repository's use. Highlights anything that could impact deploying in the "
            "cloud, including libraries dedicated to running in PCF."
        ),
    )


class ProbeEndpoint(Model):
    """A health probe endpoint evident in source."""

    port: int = Field(description="Port the probe listens on.", examples=[443])
    path: str = Field(description="Path of the probe endpoint.", examples=["/health"])


ProbeValue = Maybe[ProbeEndpoint | Literal["absent"]]


class RuntimeBehavior(Model):
    """Cloud-readiness facts from the "runtime behavior" investigation pass."""

    logging_destination: Opt[Maybe[Literal["stdout", "file", "both", "other"]]] = Field(
        default=None, description="Where logs are written."
    )
    liveness_probe: Opt[ProbeValue] = Field(
        default=None,
        description=(
            "The liveness endpoint or equivalent evident in source: a record with `port` and `path`, or `absent`."
        ),
    )
    readiness_probe: Opt[ProbeValue] = Field(
        default=None,
        description=(
            "The readiness endpoint or equivalent evident in source: a record with `port` and `path`, or `absent`."
        ),
    )
    startup_probe: Opt[ProbeValue] = Field(
        default=None,
        description=(
            "The startup endpoint or equivalent evident in source: a record with `port` and `path`, or `absent`."
        ),
    )
    graceful_shutdown: Opt[Maybe[Literal["handled", "not_handled"]]] = Field(
        default=None, description="Whether the application handles shutdown signals and drains work."
    )
    local_filesystem_state: Opt[Maybe[bool]] = Field(
        default=None,
        description=(
            "Whether the application relies on local filesystem state that would not survive a restart or reschedule."
        ),
    )
    is_container_ready: Opt[bool | Literal["not_applicable"]] = Field(
        default=None, description="Whether there is a Dockerfile, if applicable."
    )


class VulnerabilityCounts(Model):
    """Finding counts by severity, as shown in the scan report provided as evidence.

    Discovery does not perform scanning.
    """

    critical: int = Field(description="Count of critical findings.", examples=[0])
    high: int = Field(description="Count of high findings.", examples=[2])
    medium: int = Field(description="Count of medium findings.", examples=[5])
    low: int = Field(description="Count of low findings.", examples=[11])


class OtherDbUse(Model):
    """Another way code or configuration accesses a database."""

    description: str = Field(description="What the access is.", examples=["Datasource config"])
    file: str = Field(description="File containing the access.", examples=["path/to/the/dao/DataSourceConfig.java"])


class DataCoupling(Model):
    """Evidence for database coupling in code and configuration.

    Two forms: the first shows no coupling (`summary`, `checked_files`); the second describes
    where coupling was found (the remaining fields).
    """

    # no coupling found
    summary: Opt[str] = Field(
        default=None, description="No coupling form: that nothing was found and how it was looked for."
    )
    checked_files: Opt[list[str]] = Field(
        default=None, description="No coupling form: the files checked.", examples=[["path/to/the/Application.java"]]
    )
    # coupling found
    notable_observations: Opt[list[str]] = Field(
        default=None,
        description=(
            "Coupling form: observations that would make migrating easier or more difficult, including "
            "dialect-specific constructs and Flyway/Liquibase migration artifacts."
        ),
    )
    configuration: Opt[str] = Field(default=None, description="Coupling form: a summary of configuration discoveries.")
    db_entry_points: Opt[list[str]] = Field(
        default=None,
        description="Coupling form: files that access a database.",
        examples=[["path/to/the/dao/repository/ExampleRepository.java"]],
    )
    other_db_use: Opt[list[OtherDbUse]] = Field(
        default=None, description="Coupling form: other ways code or configuration access a database."
    )
    discovery_methodology: Opt[list[str]] = Field(
        default=None, description="Coupling form: descriptions of how the discoveries were found."
    )


class ConfigSource(Model):
    """A PCF-specific way the code obtains configuration."""

    source: Literal["vcap_services", "vcap_application", "cf_env_library", "other"] = Field(
        description="Kind of PCF configuration source."
    )
    description: str = Field(
        description="What the code reads from the source.",
        examples=["Reads the tst-orders-db binding in DataSourceConfig."],
    )


class ConfigBehavior(Model):
    """How the repository loads configuration, from the "config behavior" pass.

    Lets a reviewer build a mental model of the loading chain before deciding on individual items.
    """

    sources: Opt[Maybe[Literal["none"] | list[ConfigSource]]] = Field(
        default=None,
        description=(
            "PCF-specific ways the code obtains configuration, which must be replaced on the target platform. "
            "Each item found should have a matching config record."
        ),
    )
    bootstrap: Opt[Maybe[str]] = Field(
        default=None,
        description="How configuration is loaded at startup.",
        examples=["Spring Boot reads application.yml, then PCF service bindings through java-cfenv."],
    )
    profile_resolution: Opt[Maybe[str]] = Field(
        default=None,
        description="How the active profile is chosen.",
        examples=["SPRING_PROFILES_ACTIVE is set in the PCF manifest."],
    )
    precedence: Opt[Maybe[list[str]]] = Field(
        default=None,
        description="Ordered list of sources, highest priority first.",
        examples=[["vcap_services", "env_var", "application-{profile}.yml", "application.yml"]],
    )
    refresh: Opt[Maybe[Literal["none", "restart", "dynamic"]]] = Field(
        default=None, description="How configuration changes take effect."
    )
    defaults: Opt[Maybe[str]] = Field(
        default=None, description="Whether and where in-code or packaged defaults exist."
    )
    missing_required: Opt[Maybe[Literal["fail_fast", "silent_default"]]] = Field(
        default=None, description="What happens when a required setting is absent."
    )


class CodeConsumer(Model):
    """Code that consumes a config record or provides a capability."""

    file: str = Field(
        description="The code that consumes the item or provides or relies on the capability.",
        examples=["src/main/java/example/DataSourceConfig.java"],
    )
    capability: Opt[str] = Field(
        default=None,
        description="Id of the capability that code provides. Traces each consumer to its capability.",
        examples=["data_access"],
    )


class Binding(Model):
    """Details of a service binding. Only for config records of kind `service_binding`."""

    service: str = Field(description="The bound service name.", examples=["tst-orders-db"])
    is_user_provided: bool = Field(
        description=(
            "`true` for a user-provided service, which holds credentials registered by hand "
            "rather than a managed service."
        )
    )


class ConfigItem(Model):
    """Where one runtime configuration value or secret comes from today. Never the value.

    Identified by the repository and `name`, and covers every environment and profile where the item is used.
    """

    name: str = Field(
        description="Name of the item. A config decision refers to it with the repository name.",
        examples=["db-password"],
    )
    kind: Maybe[Literal["env_var", "file", "config_server", "vault", "cyberark", "service_binding", "other"]] = Field(
        description=(
            "Kind of source. When several sources define the key, the one in effect under config behavior "
            "`precedence`. A repository may mix kinds, so `config_server` identifies each key "
            "its config server serves."
        )
    )
    location: Maybe[str] = Field(
        description=(
            "Where the item is read from today, such as the environment variable name, file path, or vault path. "
            "Never the value."
        ),
        examples=["VCAP_SERVICES/tst-orders-db/credentials/password", "src/main/resources/application.yml"],
    )
    locations: Opt[dict[str, str]] = Field(
        default=None,
        description="Map of environment name to `location`, only when it differs by environment.",
        examples=[{"PROD": "src/main/resources/application-prod.yml"}],
    )
    access: Maybe[Literal["env_var", "property_injection", "file_read", "sdk_call", "service_binding"]] = Field(
        description="How the code consumes the item."
    )
    consumers: Opt[list[CodeConsumer]] = Field(
        default=None,
        description=(
            "Records tracing the item to the code that consumes it and the capability that code provides. A key "
            "is suggested for removal in a config decision only when it has at least one consumer and every "
            "consumer has a capability that is retiring; a consumer with no capability blocks the suggestion."
        ),
    )
    is_secret: Maybe[bool] = Field(
        description="What the investigation observed. The human ruling is the `destination` in a decision."
    )
    environments: list[str] = Field(
        description="Names in `current_state.environments` where the item is used.", examples=[["DEV", "UAT", "PROD"]]
    )
    profiles: Opt[list[str]] = Field(
        default=None, description="Profile names the item is defined in.", examples=[["prod"]]
    )
    data_store: Opt[str | dict[str, str]] = Field(
        default=None,
        description=(
            "Name of the data store this item provides a connection or credentials for. When the data store "
            "differs by environment, a map of environment name to data store name, each matching that data "
            "store's `hosting.environment`."
        ),
        examples=["tst-orders"],
    )
    binding: Opt[Binding] = Field(default=None, description="Binding details, only when `kind` is `service_binding`.")


class Capability(Model):
    """A capability the repository has, present and active, with the mechanisms it uses today.

    A capability is what the code does, never the mechanism that does it (ADR 0022).
    """

    capability: str = Field(
        description="A capability id from `reference/capabilities.yaml`.",
        examples=["directory_lookup", "security"],
    )
    mechanisms: list[str] = Field(
        min_length=1,
        description="The mechanisms the code uses today, each from the capability's `detects` in the catalog.",
        examples=[["ldap"]],
    )
    consumers: list[CodeConsumer] = Field(
        min_length=1, description="Records with `file`: the code that provides or relies on the capability."
    )


class Outcomes(Model):
    """What the code does in each lookup outcome, each a description."""

    match: Opt[Maybe[str]] = Field(
        default=None, description="What the code does when one entry matches.", examples=["Returns the user."]
    )
    no_match: Opt[Maybe[str]] = Field(
        default=None, description="What the code does when nothing matches.", examples=["Throws UserNotFound."]
    )
    multiple: Opt[Maybe[str]] = Field(
        default=None, description="What the code does when several entries match.", examples=["Uses the first result."]
    )
    truncated: Opt[Maybe[str]] = Field(
        default=None, description="What the code does when the result set is truncated."
    )
    missing_attributes: Opt[Maybe[str]] = Field(
        default=None,
        description="What the code does when requested attributes are missing.",
        examples=["Returns null fields."],
    )
    failure: Opt[Maybe[str]] = Field(
        default=None, description="What the code does when the lookup fails.", examples=["Propagates the exception."]
    )


class LdapLookup(Model):
    """One directory lookup the repository makes.

    A lookup is the contract the target replacement must preserve.
    """

    name: str = Field(description="Name of the lookup. Unique within the repository.", examples=["find-user-by-sam"])
    entrypoint: Opt[Maybe[str]] = Field(
        default=None, description="The method or endpoint that starts the lookup.", examples=["UserService.findUser"]
    )
    caller: Opt[Maybe[str]] = Field(
        default=None, description="The code or service that calls it.", examples=["OrderController"]
    )
    purpose: Opt[Maybe[str]] = Field(
        default=None,
        description="Why the lookup is made.",
        examples=["Resolve display name and email for an order owner"],
    )
    search_key: Opt[Maybe[str]] = Field(
        default=None, description="The attribute the search is keyed on.", examples=["sAMAccountName"]
    )
    filter: Opt[Maybe[str]] = Field(
        default=None, description="The search filter.", examples=["(&(objectClass=user)(sAMAccountName={id}))"]
    )
    scope: Opt[Maybe[str]] = Field(default=None, description="The search scope.", examples=["subtree"])
    base_dn: Opt[Maybe[str]] = Field(default=None, description="The base DN.", examples=["OU=Users,DC=example,DC=com"])
    bind_identity: Opt[Maybe[str]] = Field(
        default=None,
        description="The name of the identity the lookup binds as. Never a credential.",
        examples=["svc-tst-ldap"],
    )
    config_source: Opt[Maybe[str]] = Field(
        default=None,
        description="The name of the config record that supplies the connection settings.",
        examples=["ldap-url"],
    )
    subject: Opt[Maybe[Literal["current_user", "supplied_id", "both"]]] = Field(
        default=None, description="Whose data is read."
    )
    authorization_check: Opt[Maybe[str]] = Field(
        default=None, description="The authorization check made before or after the lookup, or `none`."
    )  # a description, or `none`
    attributes_requested: Opt[Maybe[list[str]]] = Field(
        default=None,
        description="The attributes the query asks for.",
        examples=[["displayName", "mail", "department"]],
    )
    attributes_consumed: Opt[Maybe[list[str]]] = Field(
        default=None, description="The attributes the code actually uses.", examples=[["displayName", "mail"]]
    )
    result_limit: Opt[Maybe[int]] = Field(
        default=None, description="How the result set is bounded: the maximum results."
    )
    reads_past_first_page: Opt[Maybe[bool]] = Field(
        default=None, description="Whether the code reads past the first page of results."
    )
    ordering: Opt[Maybe[str]] = Field(default=None, description="How the result set is ordered.", examples=["none"])
    paging: Opt[Maybe[str]] = Field(default=None, description="How the result set is paged.", examples=["none"])
    input_handling: Opt[Maybe[str]] = Field(
        default=None,
        description="How input is validated or escaped.",
        examples=["Escapes filter characters before searching."],
    )
    outcomes: Opt[Outcomes] = Field(default=None, description="What the code does in each outcome.")
    tests: Opt[Maybe[list[str]]] = Field(
        default=None,
        description="Test files that cover the lookup.",
        examples=[["src/test/java/example/UserServiceTest.java"]],
    )
    consumers: Opt[list[CodeConsumer]] = Field(default=None, description="Records with `file` and `capability`.")


class UrlMapping(Model):
    """One entry of the `oesResourceUrlMap` application property."""

    path: str = Field(description="URL path.", examples=["/orders/{id}"])
    oes_path: str = Field(
        description="The OES authorization path the URL maps to. Each distinct `oes_path` becomes an App Role."
    )


class AuthzAction(Model):
    """One authorization rule for an action on a resource."""

    action: Maybe[str] = Field(
        description="The operation, such as an HTTP method or an OES action name.", examples=["DELETE"]
    )
    effect: Maybe[Literal["allow", "deny"]] = Field(description="Whether the rule allows or denies.")
    subjects: Maybe[list[str]] = Field(
        description="Who the rule applies to, such as roles, groups, or users.", examples=[["order-admin"]]
    )
    exemptions: Opt[Maybe[list[str]]] = Field(default=None, description="Subjects or conditions that skip the rule.")
    bypasses: Opt[Maybe[list[str]]] = Field(default=None, description="Subjects or conditions that skip the rule.")
    attribute_dependent: Opt[Maybe[bool]] = Field(
        default=None, description="Whether the decision depends on user or resource attributes."
    )
    representable_as_role: Opt[Maybe[bool]] = Field(
        default=None, description="Whether the rule can be expressed as an Entra role."
    )
    enforcement_point: Opt[Maybe[Literal["gateway", "api"]]] = Field(
        default=None, description="Where the rule is enforced."
    )
    check_level: Opt[Maybe[Literal["url_resource", "method", "calling_service", "user_interface"]]] = Field(
        default=None, description="The level at which the check is made."
    )
    role_mapping: Opt[Maybe[str]] = Field(
        default=None, description="The role or group the subjects map to today, if any."
    )
    profiles: Opt[Maybe[list[str]]] = Field(
        default=None, description="Profiles in which the rule applies.", examples=[["prod"]]
    )
    tests: Opt[Maybe[list[str]]] = Field(default=None, description="Test files that cover the rule.")
    caller_type: Opt[Maybe[Literal["internal_user", "service", "external_user"]]] = Field(
        default=None, description="The type of caller the rule applies to."
    )


class AuthzResource(Model):
    """A resource and the authorization rules on it. Evidence only."""

    resource: str = Field(description="The protected resource.", examples=["/orders/{id}"])
    actions: list[AuthzAction] = Field(description="Authorization rules on the resource.")


class CurrentAuthorization(Model):
    """The authorization rules the repository enforces or depends on, such as OES policy."""

    oes_resource_url_map: Opt[list[UrlMapping]] = Field(
        default=None,
        description=(
            "Records copied from the `oesResourceUrlMap` application property: each URL path and the OES "
            "authorization path it maps to. The one place authorization keeps a configuration value, because "
            "the `app_roles` decision type needs the OES paths."
        ),
    )
    resources: Opt[list[AuthzResource]] = Field(default=None, description="Resources and their rules. Evidence only.")


class Repository(Model):
    """Findings from focused investigation passes into one repository.

    The key in `CurrentState.repositories` is the name used for all repository lookups.
    """

    url: str = Field(description="The URL to the repository.", examples=["https://github.com/example/reponame1"])
    description: Opt[Description] = Field(default=None, description="High-level summary of the repository.")
    dependencies: Opt[dict[str, str]] = Field(
        default=None,
        description="Mapping of dependency name to version, for every dependency the repository requires.",
        examples=[{"lombok": "1.18.22"}],
    )
    runtime_behavior: Opt[RuntimeBehavior] = Field(
        default=None,
        description="Structured cloud-readiness answers: logging, probes, shutdown, and filesystem state.",
    )
    vulnerability_scan: Opt[Maybe[VulnerabilityCounts]] = Field(
        default=None,
        description=(
            "Finding counts by severity from the scan report provided as evidence, or `unknown` if none was provided."
        ),
    )
    data_coupling: Opt[DataCoupling] = Field(
        default=None, description="Evidence for database coupling in code and configuration."
    )
    config_behavior: Opt[ConfigBehavior] = Field(default=None, description="How the repository loads configuration.")
    config_items: Opt[list[ConfigItem]] = Field(
        default=None, description="Where runtime configuration and secrets come from today."
    )
    capabilities: Opt[list[Capability]] = Field(
        default=None,
        description="The capabilities present and active in the repository. Absent capabilities are not listed.",
    )
    ldap_lookups: Opt[Maybe[Literal["none"] | list[LdapLookup]]] = Field(
        default=None,
        description=(
            "The LDAP lookups the repository makes. `none`: inspected, nothing found. `unknown`: not inspected."
        ),
    )
    ntappsec: Opt[Maybe[Literal["present", "none"]]] = Field(
        default=None,
        description=(
            "Whether the repository uses the NTAppSec Java library. `present`: source code confirms use "
            "(a document or source default alone never qualifies). `none`: inspected, not used. `unknown`: "
            "not inspected, or documented but not confirmed in source. When `present`, it is retired "
            "completely in the target state."
        ),
    )
    authorization: Opt[Maybe[Literal["none"] | CurrentAuthorization]] = Field(
        default=None,
        description=(
            "The authorization rules the repository enforces or depends on. `none`: nothing found. "
            "`unknown`: not inspected."
        ),
    )


# ---- top-level lists and maps ----


class DependencyLifecycle(Model):
    """The lifecycle state of one dependency name and version combination across repositories.

    A dependency can have several entries when repositories require different versions.
    """

    name: str = Field(description="The name of the dependency.", examples=["lombok"])
    version: str = Field(description="The pinned version from the repository dependency list.", examples=["1.18.22"])
    repositories_affected: list[str] = Field(
        description="Repository names impacted by this dependency.", examples=[["reponame1", "reponame2"]]
    )
    lifecycle: Maybe[Literal["end_of_life", "end_of_support", "outdated", "current"]] = Field(
        description="Current lifecycle state of the version."
    )
    target_version: Maybe[str] = Field(
        description="The latest supported version or the organization's targeted version.", examples=["1.18.48"]
    )


class Hosting(Model):
    """Where to access a data store."""

    provider: str = Field(description="Hosting provider.", examples=["on-prem"])
    location: Maybe[str] = Field(
        description="Host name or IP address, and port if non-default.", examples=["dbhost01.example.com:5433"]
    )
    environment: str = Field(
        description=(
            "One of the names in `current_state.environments`. A data store that differs by environment is "
            "recorded as one data store record per environment."
        ),
        examples=["PROD"],
    )


class CurrentDataStore(Model):
    """A data store used by the application. Consumers link back to repositories by name."""

    name: str = Field(description="Name of the data store.", examples=["tst-orders"])
    category: Literal["relational", "key_value", "document", "object", "file", "search", "other"] = Field(
        description="Type of data store."
    )
    engine: str = Field(description="The data engine being used.", examples=["Oracle", "PostgreSQL", "MSSQL"])
    engine_version: Maybe[str] = Field(description="The version of the data engine.", examples=["12.4"])
    hosting: Hosting = Field(description="Where to access the database.")
    purpose: str = Field(
        description="A brief description of what the data store is used for.", examples=["Order records"]
    )
    owner: str = Field(description="The team responsible for managing the data store.", examples=["Database Services"])
    access: dict[str, Maybe[Literal["read_only", "read_write"]]] = Field(
        description="Map of repository name to data access pattern.", examples=[{"reponame1": "read_write"}]
    )
    schema_migration: Maybe[str] = Field(
        description="How the schema is migrated, for example `liquibase` or `none`.", examples=["liquibase"]
    )  # for example liquibase, none


ROUTE_PROTOCOLS = {"http", "https", "unknown"}  # an inbound record using one is a route


class CurrentIntegration(Model):
    """An inbound or outbound connection the migration must preserve or re-route."""

    name: str = Field(description="Name of the integration.", examples=["Nightly settlement file"])
    direction: Literal["inbound", "outbound"] = Field(description="Direction of the connection.")
    counterparty: str = Field(
        description="The system, team, or service on the other side.", examples=["Finance Reporting"]
    )
    protocol: Maybe[str] = Field(description="For example `https`, `jdbc`, `mq`, or `sftp`.", examples=["sftp"])
    repositories_affected: list[str] = Field(description="Repository names that use this integration.")
    destinations: dict[str, Destination] = Field(description="Per-environment map of `ip` and `ports`.")
    own_route: Opt[StrictBool] = Field(
        default=None,
        description=(
            "True for traffic between the TLA's own repositories, or from its users to them. "
            "`edge_routing` decides it, so the `integrations` Decision raises no item for it."
        ),
        examples=[True],
    )

    @model_validator(mode="after")
    def _own_route_is_a_route(self) -> CurrentIntegration:
        """Only a route has a decider besides `integrations`."""
        if self.own_route and (self.direction != "inbound" or self.protocol.lower() not in ROUTE_PROTOCOLS):
            raise ValueError("own_route: only an inbound http, https or unknown record is a route")
        return self


class RuntimeProfile(Model):
    """Per-environment sizing and topology for one repository, used to size the target infrastructure."""

    instances: int = Field(description="Number of running instances.", examples=[4])
    cpu: Maybe[str] = Field(description="CPU allocation.", examples=["2 vCPU"])
    memory: Maybe[str] = Field(description="Memory allocation.", examples=["4 GB"])
    disk_quota: Opt[Maybe[str]] = Field(default=None, description="Disk allocation.", examples=["1 GB"])
    utilization: Opt[Maybe[str]] = Field(
        default=None,
        description="Observed CPU and memory use, such as typical and peak percentages.",
        examples=["CPU typical 30%, peak 65%; memory typical 55%, peak 70%"],
    )
    peak_load: Opt[Maybe[str]] = Field(
        default=None, description="Observed peak load, such as requests per second or batch volume."
    )
    assumptions: Opt[str] = Field(
        default=None,
        description="Performance assumptions made when sizing and anything that was not measured.",
        examples=["Peak load was not measured."],
    )
    notes: Opt[str] = Field(
        default=None,
        description="Anything else notable about the environment.",
        examples=["Instances are spread across two data centers."],
    )


class _HealthCheckSettings(Model):
    """The health check attributes an app and a process share, apart from the check's type."""

    http_endpoint: Opt[str] = Field(default=None, description="Endpoint the health check calls.", examples=["/health"])
    invocation_timeout: Opt[int] = Field(default=None, description="Invocation timeout, as declared.", examples=[10])
    interval: Opt[int] = Field(default=None, description="Interval between checks, as declared.", examples=[15])
    timeout: Opt[int] = Field(default=None, description="Timeout, as declared.", examples=[120])


class HealthCheck(_HealthCheckSettings):
    """A PCF health check, from the `health-check-*` attributes."""

    type: Opt[str] = Field(default=None, description="Health check type.", examples=["http"])


class Route(Model):
    """A route declared in the manifest. Hostnames are metadata, not configuration values."""

    route: str = Field(description="The route.", examples=["my-app.example.com/api"])
    protocol: Opt[str] = Field(default=None, description="Route protocol.", examples=["http1"])
    options: Opt[dict[str, str]] = Field(
        default=None, description="Route options: `loadbalancing`, `hash_header`, `hash_balance`."
    )


class Process(_HealthCheckSettings):
    """A process declared on the app. Carries the app's health check settings, with its type in `health_check_type`."""

    type: str = Field(description="The PCF process type, such as `web` or `worker`.", examples=["worker"])
    health_check_type: Opt[str] = Field(default=None, description="Health check type.", examples=["process"])
    command: str | None = Field(default=None, description="Process start command.", examples=["start-worker.sh"])
    instances: Opt[int] = Field(default=None, description="Instances, when declared on the process.", examples=[2])
    memory: Opt[str] = Field(default=None, description="Memory, when declared on the process.", examples=["256M"])
    disk_quota: Opt[str] = Field(default=None, description="Disk quota, when declared on the process.")


class Sidecar(Model):
    """A sidecar declared in the manifest."""

    name: str = Field(description="Sidecar name.", examples=["authenticator"])
    process_types: list[str] = Field(description="Process types the sidecar attaches to.", examples=[["web"]])
    command: str = Field(description="Sidecar start command.", examples=["./run-authenticator"])
    memory: Opt[str] = Field(default=None, description="Sidecar memory.", examples=["800M"])


class DockerSpec(Model):
    """Docker image details. Never the password."""

    image: str = Field(description="The Docker image.")
    username: Opt[str] = Field(
        default=None, description="Registry username. Never the password."
    )  # never the password


class Metadata(Model):
    """Manifest metadata, as declared."""

    labels: Opt[dict[str, str]] = Field(
        default=None, description="Labels, as declared.", examples=[{"tier": "backend"}]
    )
    annotations: Opt[dict[str, str]] = Field(
        default=None, description="Annotations, as declared.", examples=[{"contact": "team@example.com"}]
    )


class DeploymentApp(Model):
    """The deployment facts declared for one PCF app.

    Only attributes the deployment source (a manifest, build file or workflow) declares are recorded,
    after `vars-file` substitution. An attribute it does not declare is absent;
    its PCF default lives in `reference/pcf-to-k8s-mapping.yaml`.
    """

    app_name: str = Field(description="The app name the deployment source declares.", examples=["my-app"])
    manifest_path: str = Field(
        description="The path in the repository to the manifest, build file or workflow that the deployment "
        "uses. The `vars-file` path, if any, goes in the evidence file.",
        examples=["manifest-prod.yml"],
    )
    normalized_from: Opt[list[str]] = Field(
        default=None,
        description=(
            "Deprecated attributes (`host`, `hosts`, `domain`, `domains`, `no-hostname`, `buildpack`, top-level "
            "attributes, inheritance) that were rewritten into the current forms."
        ),
        examples=[["hosts", "buildpack"]],
    )
    lifecycle: Opt[Literal["buildpack", "cnb", "docker"]] = Field(
        default=None, description="App lifecycle, as declared."
    )
    buildpacks: Opt[list[str]] = Field(
        default=None, description="Buildpacks, as declared.", examples=[["java_buildpack"]]
    )
    stack: Opt[str] = Field(default=None, description="Stack, as declared.", examples=["cflinuxfs4"])
    command: str | None = Field(
        default=None,
        description='Start command, as declared. `null` means "use the buildpack start command".',
        examples=["exec java -jar app.jar"],
    )  # null means "use the buildpack start command"
    path: Opt[str] = Field(default=None, description="Path, as declared.")
    version: Opt[str] = Field(default=None, description="Version, as declared.")
    docker: Opt[DockerSpec] = Field(default=None, description="Docker image and username. Never the password.")
    health_check: Opt[HealthCheck] = Field(
        default=None, description="From the `health-check-*` attributes and `timeout`."
    )
    readiness_health_check: Opt[HealthCheck] = Field(
        default=None, description="From the `readiness-health-check-*` attributes."
    )
    routes: Opt[list[Route]] = Field(default=None, description="Routes declared for the app.")
    no_route: Opt[bool] = Field(default=None, description="When declared.")
    random_route: Opt[bool] = Field(default=None, description="When declared.")
    processes: Opt[list[Process]] = Field(
        default=None,
        description=(
            "Process records. App-level `instances`, `memory`, and `disk_quota` are recorded in `runtime_profile` "
            "only, not here."
        ),
    )
    sidecars: Opt[list[Sidecar]] = Field(default=None, description="Sidecars declared for the app.")
    features: Opt[dict[str, bool]] = Field(default=None, description="Map of feature name to boolean, as declared.")
    metadata: Opt[Metadata] = Field(default=None, description="Labels and annotations, as declared.")
    log_rate_limit_per_second: Opt[str | int] = Field(default=None, description="As declared.")
    config_refs: Opt[list[str]] = Field(
        default=None,
        description=(
            "Names of the config records that came from this app's `env` and `services`. Values and binding "
            "details stay in `config_items`; this record never copies manifest `env` or `services`."
        ),
        examples=[["log-level", "db-binding"]],
    )


class CurrentState(Model):
    """What the application looks like today, from discovery and investigation."""

    meta: ExtractedMeta = Field(description="Standard metadata section: the schema version and the evidence used.")
    repositories: dict[str, Repository] = Field(
        description=(
            "Map of application repository name to repository information from deep investigations. The key "
            "is the name used for all repository lookups."
        )
    )
    dependency_lifecycles: list[DependencyLifecycle] = Field(
        description="Analysis of all the repository dependencies, their current lifecycle state, and current versions."
    )
    data_storage: list[CurrentDataStore] = Field(description="Data stores used by the application.")
    integrations: list[CurrentIntegration] = Field(
        description="Inbound and outbound connections the migration must preserve or re-route."
    )
    environments: list[str] = Field(
        description="The current environments used by the app.", examples=[["DEV", "UAT", "PROD"]]
    )
    runtime_profile: dict[str, dict[str, RuntimeProfile]] = Field(
        description="Map of environment name to a map of repository name to runtime profile."
    )
    deployment: dict[str, dict[str, list[DeploymentApp]]] = Field(
        description=(
            "Map of environment name to a map of repository name to a list of deployment app records, read "
            "from manifests, build files and workflows. One source can hold more than one application."
        )
    )
