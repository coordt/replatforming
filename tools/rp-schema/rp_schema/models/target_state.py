"""target_state.yaml (docs/data-target-state.md).

Fully computed by the target-state agent and never edited by hand. Fields that depend on a
decision accept `Pending` (unknown or pending_decision). `create` appears only on
mirror_repo_url.
"""

from typing import TYPE_CHECKING, Annotated, Any, Literal, Self

from pydantic import BaseModel, Field, JsonValue, model_validator

from .base import Create, Maybe, Model, Opt, Pending, PendingTaskResult, TargetMeta
from .decisions import Autoscaling, Destination  # ruff: ignore[typing-only-first-party-import] -- pydantic needs it at runtime

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pydantic.fields import FieldInfo

# ---- environment keys ----

_KEY_RULE = "Unknown keys are rejected, and a missing key is unsettled for that environment."


def keyed_by_environment(field: "FieldInfo") -> bool:
    """Is the field a map whose first `x-keys` level is the target environments?"""
    extra = field.json_schema_extra
    keys = extra.get("x-keys") if isinstance(extra, dict) else None
    return isinstance(keys, list) and keys[:1] == [{"derived": "environments"}]


def _environment_maps(value: Any, path: str) -> "Iterator[tuple[str, dict]]":
    """Yields (path, map) for every environment-keyed map at or under `value`, skipping pending and absent maps."""
    if isinstance(value, BaseModel):
        for name, field in type(value).model_fields.items():
            child, key = getattr(value, name), field.alias or name
            at = f"{path}.{key}" if path else key
            if keyed_by_environment(field) and isinstance(child, dict):
                yield at, child
            else:
                yield from _environment_maps(child, at)
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from _environment_maps(child, f"{path}[{i}]")
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from _environment_maps(child, f"{path}.{key}")


# ---- networks ----

_MIGRATING_REPOS: dict[str, JsonValue] = {
    "derived": "application_repos",
    "note": "Only the repositories decided `will_migrate` true.",
}
ACA_DELEGATION = "Microsoft.App/environments"
_DEPLOYED = "tla_info.deployed_networks.*.*"
_OR_RESULT = "When tla_info has no VNet for the environment, the `infrastructure_deployed` task result's."
_ON_PREM = "networks.yaml#on_prem.{environment}[*]"
_CKP_RECORD: dict[str, JsonValue] = {
    "decision": "ckp_cluster.ckp_cluster",
    "note": "The record is the `networks.yaml#ckp_cluster` entry the decided cluster names (`resolves_in`).",
}


class AzureSubnet(Model):
    """A subnet of an `azure` network record, keyed by its name."""

    cidr: Opt[Pending[str]] = Field(
        default=None,
        description="The address range of the subnet.",
        examples=["10.1.1.0/27"],
        json_schema_extra={"x-origin": {"direct": f"{_DEPLOYED}.subnets.*.cidr", "note": _OR_RESULT}},
    )
    delegation: Opt[str] = Field(
        default=None,
        description="The Azure service the subnet is delegated to. `aca` runs in the subnet delegated to "
        "`Microsoft.App/environments`.",
        examples=["Microsoft.App/environments"],
        json_schema_extra={"x-origin": {"direct": f"{_DEPLOYED}.subnets.*.delegation", "note": _OR_RESULT}},
    )
    description: Opt[str] = Field(
        default=None,
        description="What the subnet is for.",
        examples=["ACA environment"],
        json_schema_extra={"x-origin": {"direct": f"{_DEPLOYED}.subnets.*.description", "note": _OR_RESULT}},
    )


class AzureNetwork(Model):
    """An `azure` network record, from the documents or, failing them, the `infrastructure_deployed` task result."""

    name: str = Field(
        description="The name flows use to refer to the network. The VNet name.",
        examples=["tst-dev-vnet"],
        json_schema_extra={
            "x-origin": {"direct": "tla_info.deployed_networks.*", "note": f"The map key. {_OR_RESULT}"}
        },
    )
    kind: Literal["azure"] = Field(
        description="Network kind.",
        json_schema_extra={
            "x-origin": {"direct": "tla_info.deployed_networks.*", "note": f"Always `azure`. {_OR_RESULT}"}
        },
    )
    subscription: Opt[Pending[str]] = Field(
        default=None,
        description="The Azure subscription.",
        examples=["tst-dev-sub"],
        json_schema_extra={"x-origin": {"direct": f"{_DEPLOYED}.subscription", "note": _OR_RESULT}},
    )
    cidr: Opt[Pending[str]] = Field(
        default=None,
        description="The address range of the VNet.",
        examples=["10.1.1.0/25"],
        json_schema_extra={"x-origin": {"direct": f"{_DEPLOYED}.cidr", "note": _OR_RESULT}},
    )
    subnets: Opt[Pending[dict[str, AzureSubnet]]] = Field(
        default=None,
        description="Map of subnet name to subnet.",
        json_schema_extra={
            "x-origin": {"direct": f"{_DEPLOYED}.subnets", "note": _OR_RESULT},
            "x-keys": [{"direct": f"{_DEPLOYED}.subnets", "note": _OR_RESULT}],
        },
    )
    from_deployment: Opt[Literal[True]] = Field(
        default=None,
        description="`true` when the record comes from the deployment, which puts it in the `provisioned` layer. "
        "Absent on a VNet the documents name.",
        json_schema_extra={"x-origin": {"task": "infrastructure_deployed.{environment}.networks"}},
    )


class OnPremNetwork(Model):
    """An `on_prem` network record, present only when `on_prem_access_required` is true."""

    name: str = Field(
        description="The name flows use to refer to the network.",
        examples=["corp-datacenter"],
        json_schema_extra={"x-origin": {"rule": f"{_ON_PREM}.name"}},
    )
    kind: Literal["on_prem"] = Field(
        description="Network kind.", json_schema_extra={"x-origin": {"rule": f"{_ON_PREM}.kind"}}
    )
    ranges: Opt[Pending[list[str]]] = Field(
        default=None,
        description="The address ranges of the network.",
        examples=[["10.20.1.0/24"]],
        json_schema_extra={"x-origin": {"rule": f"{_ON_PREM}.ranges"}},
    )


class CkpClusterNetwork(Model):
    """A `ckp_cluster` network record, present only when `target_platform` is `ckp`."""

    name: str = Field(
        description="The name flows use to refer to the network.",
        examples=["tst-dev-cluster"],
        json_schema_extra={"x-origin": _CKP_RECORD},
    )
    kind: Literal["ckp_cluster"] = Field(description="Network kind.", json_schema_extra={"x-origin": _CKP_RECORD})
    namespace: Opt[Pending[str]] = Field(
        default=None,
        description="The cluster namespace.",
        examples=["orders"],
        json_schema_extra={"x-origin": {"decision": "ckp_cluster.namespace"}},
    )
    subscription: Opt[Pending[str]] = Field(
        default=None,
        description="The Azure subscription.",
        examples=["tst-dev-sub"],
        json_schema_extra={"x-origin": _CKP_RECORD},
    )
    hostnames: Opt[Pending[list[str]]] = Field(
        default=None,
        description="The hostnames the application is reached at, which are the certificate subjects.",
        examples=[["orders.dev.example.com"]],
        json_schema_extra={"x-origin": {"decision": "ckp_cluster.hostnames"}},
    )
    egress_ranges: Opt[Pending[list[str]]] = Field(
        default=None,
        description="The addresses the application's traffic comes from. They are the source of firewall flows.",
        examples=[["10.30.0.0/24"]],
        json_schema_extra={"x-origin": _CKP_RECORD},
    )


Network = Annotated[AzureNetwork | OnPremNetwork | CkpClusterNetwork, Field(discriminator="kind")]

# ---- configuration ----


_CONFIG_ITEM_ID: dict[str, JsonValue] = {"rule": "decisions.yaml#decisions.config.trigger.item_id"}


class HelmValue(Model):
    """A Helm value for one repository."""

    key: Pending[str] = Field(
        description="The decision's `target_name`.",
        examples=["app.logLevel"],
        json_schema_extra={"x-origin": {"decision": "config.target_name"}},
    )
    item: str = Field(
        description="The decision item ID.",
        examples=["config.reponame1.log-level"],
        json_schema_extra={"x-origin": _CONFIG_ITEM_ID},
    )
    environments: Pending[list[str]] = Field(
        description="Target environments the value applies to.",
        examples=[["DEV", "UAT", "PROD"]],
        json_schema_extra={"x-origin": {"decision": "config.environments"}},
    )


class Consumer(Model):
    """The runtime consumer of a secret or key."""

    repository: str = Field(
        description="Repository that reads the secret or key.",
        examples=["reponame1"],
        json_schema_extra={"x-origin": {"decision": "config.repository"}},
    )


class KeyVaultSecret(Model):
    """A Key Vault secret.

    Applies to every environment in `environments` and keeps the same name in each.
    """

    name: str = Field(
        description="The secret name.",
        examples=["tst-db-password"],
        json_schema_extra={"x-origin": {"decision": "config.target_name"}},
    )
    delivery: Pending[Literal["env_var", "mounted_file", "app_reads_vault"]] = Field(
        description="How the secret is delivered to the application.",
        json_schema_extra={"x-origin": {"decision": "config.delivery"}},
    )
    items: list[str] = Field(
        description="Decision item IDs. More than one when repositories share a secret.",
        examples=[["config.reponame1.db-password"]],
        json_schema_extra={
            "x-origin": _CONFIG_ITEM_ID | {"note": "The IDs of the config items that share the `target_name`."}
        },
    )
    environments: Pending[list[str]] = Field(
        description="Target environments the secret applies to.",
        examples=[["DEV", "UAT", "PROD"]],
        json_schema_extra={
            "x-origin": {
                "decision": "config.environments",
                "note": "How differing environments merge across items that share a secret is not stated.",
            }
        },
    )
    consumers: Opt[list[Consumer]] = Field(
        default=None,
        description=(
            "Runtime producer-to-consumer links: the secret is the producer. Planning orders tickets only from "
            "these links."
        ),
    )


class AppConfigKey(Model):
    """An App Config key.

    Applies to every environment in `environments` and keeps the same name in each.
    """

    key: str = Field(
        description="The decision's `target_name`.",
        examples=["orders/feature-flags/new-checkout"],
        json_schema_extra={"x-origin": {"decision": "config.target_name"}},
    )
    items: list[str] = Field(
        description="Decision item IDs. More than one when repositories share a key.",
        examples=[["config.reponame1.new-checkout"]],
        json_schema_extra={
            "x-origin": _CONFIG_ITEM_ID | {"note": "The IDs of the config items that share the `target_name`."}
        },
    )
    environments: Pending[list[str]] = Field(
        description="Target environments the key applies to.",
        examples=[["DEV", "UAT", "PROD"]],
        json_schema_extra={
            "x-origin": {
                "decision": "config.environments",
                "note": "How differing environments merge across items that share a key is not stated.",
            }
        },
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
        description="The code that consumed the item.",
        examples=["src/main/java/example/UserService.java"],
        json_schema_extra={"x-origin": {"direct": "current_state.repositories.*.config_items[*].consumers[*].file"}},
    )
    capability: str = Field(
        description="The capability that code provides.",
        examples=["directory_lookup"],
        json_schema_extra={
            "x-origin": {"direct": "current_state.repositories.*.config_items[*].consumers[*].capability"}
        },
    )


class RetiredConfig(Model):
    """A config item removed in the target state. One record per `remove` config decision."""

    item: str = Field(
        description="The config decision item ID.",
        examples=["config.reponame1.ldap-url"],
        json_schema_extra={"x-origin": _CONFIG_ITEM_ID},
    )
    retired_capabilities: list[str] = Field(
        description="The capabilities that justify the removal.",
        examples=[["directory_lookup"]],
        json_schema_extra={
            "x-origin": {
                "derived": "capabilities[*].capability",
                "note": "The `retire` capabilities that match the item's consumer capabilities.",
            }
        },
    )
    consumers: list[FileConsumer] = Field(
        description=(
            "The `file` and `capability` records of the code that uses the config item, "
            "so a removal transformation knows which code to change."
        )
    )


_CONTRACT = "capabilities.yaml#contracts.{capability}.{mechanism}[*]"


class ContractSetting(Model):
    """A logical setting a capability's target mechanism needs. Never a value."""

    setting: str = Field(
        description="The logical name of the setting.",
        examples=["graph_host"],
        json_schema_extra={"x-origin": {"rule": f"{_CONTRACT}.setting"}},
    )
    purpose: str = Field(
        description="What the setting is for.",
        examples=["Microsoft Graph endpoint"],
        json_schema_extra={"x-origin": {"rule": f"{_CONTRACT}.purpose"}},
    )
    sensitivity: Maybe[Literal["secret", "not_secret"]] = Field(
        description="A hint, not a ruling: the human decides the destination in a config decision.",
        json_schema_extra={"x-origin": {"rule": f"{_CONTRACT}.sensitivity"}},
    )
    required: bool = Field(
        description="Whether the capability needs the setting. A required setting with no `item` fails the gate.",
        json_schema_extra={"x-origin": {"rule": f"{_CONTRACT}.required"}},
    )
    item: Opt[str] = Field(
        default=None,
        description="The ID of the `new` config item that binds the setting to a concrete name and store.",
        examples=["config.reponame1.graph_host"],
        json_schema_extra={"x-origin": _CONFIG_ITEM_ID},
    )


class TargetCapability(Model):
    """What the code does in the target state, one record per capability of the TLA (ADR 0022)."""

    capability: str = Field(
        description="The capability id from `reference/capabilities.yaml`.",
        examples=["directory_lookup"],
        json_schema_extra={"x-origin": {"direct": "current_state.repositories.*.capabilities[*].capability"}},
    )
    status: Pending[Literal["retain", "replace", "retire"]] = Field(
        description="What happens to the capability: keep its mechanisms, move it to `mechanism`, or remove it.",
        json_schema_extra={"x-origin": {"decision": "capability_disposition.disposition"}},
    )
    mechanism: Opt[str] = Field(
        default=None,
        description="For `replace`, the target mechanism, a key of the capability's `mechanisms` in the catalog.",
        examples=["microsoft_graph"],
        json_schema_extra={"x-origin": {"decision": "capability_disposition.mechanism"}},
    )
    routes: Opt[Pending[dict[str, str]]] = Field(
        default=None,
        description="For `edge_routing` replaced one route at a time: each inbound route's target mechanism.",
        examples=[{"browser-to-ui": "kubernetes_ingress"}],
        json_schema_extra={
            "x-origin": {"decision": "capability_disposition.routes"},
            "x-keys": [{"decision": "capability_disposition.routes"}],
        },
    )
    from_mechanisms: list[str] = Field(
        description=(
            "The mechanisms the migrating repositories' code uses today. "
            "Empty when only repositories that don't migrate have the capability."
        ),
        examples=[["ldap"]],
        json_schema_extra={"x-origin": {"direct": "current_state.repositories.*.capabilities[*].mechanisms"}},
    )
    repositories: list[str] = Field(
        description=(
            "Migrating repositories that provide or rely on the capability. "
            "Empty when only repositories that don't migrate have it."
        ),
        examples=[["reponame1"]],
        json_schema_extra={
            "x-origin": {
                "direct": "current_state.repositories",
                "note": "The keys whose `capabilities` list the id.",
            }
        },
    )
    reason: Opt[str] = Field(
        default=None,
        description="Required for `retire`.",
        examples=["Replaced by platform-validated Entra tokens."],
        json_schema_extra={"x-origin": {"decision": "capability_disposition.reason"}},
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
            "Whether this repository will be migrated. `pending_decision` until the will migrate decision is "
            "decided, for every repository. Some repositories are for old or replaced infrastructure or "
            "dependencies and do not require migration. A repository decided false stays in `application_repos`, "
            "with no `mirror_repo_url`."
        ),
        json_schema_extra={"x-origin": {"decision": "will_migrate.will_migrate"}},
    )
    mirror_repo_url: Opt[Pending[str] | Create] = Field(
        default=None,
        description=("The URL of the mirrored repository, or `create`. Absent when `will_migrate` is false."),
        examples=["https://github.com/example/reponame1-mirror"],
        json_schema_extra={"x-origin": {"decision": "will_migrate.mirror_repo_url"}},
    )
    helm_values: Opt[Pending[list[HelmValue]]] = Field(
        default=None, description="The Helm values for this repository."
    )


# ---- data, integrations, flows ----


class DataStore(Model):
    """A target data store. One record per current data store that is not retired."""

    name: str = Field(
        description="Name of the data store.",
        examples=["tst-orders"],
        json_schema_extra={"x-origin": {"direct": "current_state.data_storage[*].name"}},
    )
    source_environment: str = Field(
        description="The environment of the current data store record.",
        examples=["PROD"],
        json_schema_extra={
            "x-origin": {
                "direct": "current_state.data_storage[*].hosting.environment",
                "note": "The current environment name. The decision item ID uses the target name.",
            }
        },
    )
    disposition: Pending[Literal["migrate", "keep"]] = Field(
        description="Whether the data moves or stays where it is.",
        json_schema_extra={"x-origin": {"decision": "data_storage.disposition"}},
    )
    target_service: Opt[str] = Field(
        default=None,
        description="The service the data moves to.",
        examples=["Azure Database for PostgreSQL"],
        json_schema_extra={"x-origin": {"decision": "data_storage.target_service"}},
    )
    target_engine_version: Opt[str] = Field(
        default=None,
        description="The engine version in the target service.",
        examples=["16"],
        json_schema_extra={"x-origin": {"decision": "data_storage.target_engine_version"}},
    )
    migration_approach: Opt[str] = Field(
        default=None,
        description="How the data moves.",
        examples=["Dump and restore during the cutover window."],
        json_schema_extra={"x-origin": {"decision": "data_storage.migration_approach"}},
    )
    destination: Opt[Pending[Destination]] = Field(
        default=None,
        description="The endpoint of a kept store. Required when `disposition` is `keep`.",
        json_schema_extra={
            "x-origin": {
                "decision": "data_storage.destination",
                "note": "Decided only for a kept store. A migrated store's endpoint is `deployed_endpoint`.",
            }
        },
    )
    deployed_endpoint: Opt[Destination | PendingTaskResult] = Field(
        default=None,
        description=(
            "The deployed endpoint of a migrated store. `pending_task_result` until the infrastructure is deployed "
            "in the target environment that ends `item`. Absent for a kept store."
        ),
        json_schema_extra={
            "x-origin": {
                "task": "infrastructure_deployed.{environment}.data_stores.*",
                "note": "The entry keyed by the store's `name`.",
            }
        },
    )
    item: str = Field(
        description="The decision item ID.",
        examples=["data_storage.tst-orders.PROD"],
        json_schema_extra={"x-origin": {"rule": "decisions.yaml#decisions.data_storage.trigger.item_id"}},
    )


class Integration(Model):
    """A target integration. One record per current integration that is not retired."""

    name: str = Field(
        description="Name of the integration.",
        examples=["Nightly settlement file"],
        json_schema_extra={"x-origin": {"direct": "current_state.integrations[*].name"}},
    )
    direction: Opt[Literal["inbound", "outbound"]] = Field(
        default=None,
        description="Direction of the connection.",
        json_schema_extra={
            "x-origin": {
                "direct": "current_state.integrations[*].direction",
                "note": "For an item added by hand, its answer's `direction`.",
            }
        },
    )
    counterparty: Opt[str] = Field(
        default=None,
        description="The system, team, or service on the other side.",
        json_schema_extra={
            "x-origin": {
                "direct": "current_state.integrations[*].counterparty",
                "note": "For an item added by hand, its answer's `counterparty`.",
            }
        },
    )
    protocol: Opt[Maybe[str]] = Field(
        default=None,
        description="For example `https`, `jdbc`, `mq`, or `sftp`.",
        json_schema_extra={
            "x-origin": {
                "direct": "current_state.integrations[*].protocol",
                "note": "For an item added by hand, its answer's `protocol`.",
            }
        },
    )
    disposition: Pending[Literal["keep", "reroute"]] = Field(
        description="Whether the connection is kept as is or re-routed.",
        json_schema_extra={"x-origin": {"decision": "integrations.disposition"}},
    )
    destinations: Opt[Pending[dict[str, Destination]]] = Field(
        default=None,
        description=f"Per-environment map of `ip` and `ports`. Keys match `environments`. {_KEY_RULE}",
        json_schema_extra={
            "x-origin": {"decision": "integrations.destinations"},
            "x-keys": [{"derived": "environments"}],
        },
    )
    item: str = Field(
        description="The decision item ID.",
        examples=["integrations.nightly-settlement-file"],
        json_schema_extra={"x-origin": {"rule": "decisions.yaml#decisions.integrations.trigger.item_id"}},
    )


class Flow(Model):
    """A network flow for the `firewall_requests` readiness check.

    Listed under its environment in `flows`: one record per environment for each target
    integration and each target data store that is not retired, and only where the source and
    destination networks differ.
    """

    kind: Literal["integration", "data_store"] = Field(
        description="What the flow serves.",
        json_schema_extra={
            "x-origin": {
                "derived": "integrations[*].item",
                "note": "`integration` when the source record is in `integrations`, `data_store` when it is "
                "in `data_storage`.",
            }
        },
    )
    item: str = Field(
        description="The decision item ID of the integration or data store.",
        examples=["integrations.nightly-settlement-file"],
        json_schema_extra={
            "x-origin": {
                "derived": "integrations[*].item",
                "note": "Or `data_storage[*].item` when `kind` is `data_store`.",
            }
        },
    )
    source_network: str = Field(
        description=(
            "The name of the network record the flow comes from. On `ckp` it is the `ckp_cluster` record, whose "
            "`egress_ranges` are the source. On `aca` it is the `azure` record containing the subnet delegated to "
            "`Microsoft.App/environments`, whose `cidr` is the source. `unknown` when there is no such subnet."
        ),
        examples=["tst-dev-cluster"],
        json_schema_extra={
            "x-origin": {
                "derived": "networks",
                "note": "`ckp`: the `ckp_cluster` record. `aca`: the `azure` record containing the subnet whose "
                "`delegation` is `Microsoft.App/environments`. `unknown` when there is no such subnet.",
            }
        },
    )
    destination_network: str = Field(
        description=(
            "The name of the network record containing the destination. For an on-prem destination, the record "
            "whose `ranges` contain the endpoint address. For an `azure` destination, the VNet whose `cidr` "
            "contains it."
        ),
        examples=["corp-datacenter"],
        json_schema_extra={
            "x-origin": {
                "derived": "networks",
                "note": "The network whose `ranges` (`on_prem`) or `cidr` (`azure`) contain `destination.ip`.",
            }
        },
    )
    destination: Destination = Field(
        description="The endpoint address and ports the flow reaches.",
        json_schema_extra={
            "x-origin": {
                "derived": "data_storage[*].deployed_endpoint",
                "note": "For a kept store the endpoint is `data_storage[*].destination`, and for an integration "
                "flow `integrations[*].destinations`.",
            }
        },
    )


# ---- identity and authorization ----


class WorkloadIdentity(Model):
    """The identity the API uses as its credential to call the directory and other Azure services."""

    type: str = Field(
        description="Kind of identity.",
        examples=["workload_identity"],
        json_schema_extra={
            "x-origin": {
                "decision": "graph_access.calling_identity",
                "note": "The `type` of the `calling_identity`. The decision item is TLA-level, and every "
                "environment gets a copy.",
            }
        },
    )
    permissions: Pending[list[str]] = Field(
        description="Delegated Graph permissions the API's app registration needs.",
        examples=[["User.ReadBasic.All"]],
        json_schema_extra={"x-origin": {"decision": "graph_access.permissions"}},
    )


class EnvironmentToken(Model):
    """The token values for one environment."""

    issuer: str = Field(
        description="Token issuer, in the form `https://login.microsoftonline.com/{tenant}/v2.0`.",
        examples=["https://login.microsoftonline.com/<tenant-id>/v2.0"],
        json_schema_extra={
            "x-origin": {
                "derived": "authorization.token_contract.by_environment.*.tenant",
                "note": "The form is `https://login.microsoftonline.com/{tenant}/v2.0`.",
            }
        },
    )
    audience: str | PendingTaskResult = Field(
        description=(
            "Token audience: the client ID of the API's app registration, the `aud` of a v2.0 access token. "
            "`pending_task_result` until the target environment is onboarded to Entra."
        ),
        examples=["11111111-2222-3333-4444-555555555555"],
        json_schema_extra={"x-origin": {"task": "entra_onboarding.{environment}.client_id"}},
    )
    tenant: str = Field(
        description="Tenant ID, from `reference/entra-tenants.yaml`.",
        examples=["<tenant-id>"],
        json_schema_extra={"x-origin": {"rule": "entra-tenants.yaml#tenants.{environment}.tenant"}},
    )


class TokenContract(Model):
    """The token contract."""

    token_type: Pending[Literal["access_token", "id_token"]] = Field(
        description="Type of token.", json_schema_extra={"x-origin": {"decision": "token_contract.token_type"}}
    )
    allowed_callers: Pending[list[str]] = Field(
        description="Callers allowed to use the token contract.",
        examples=[["reponame2"]],
        json_schema_extra={"x-origin": {"decision": "token_contract.allowed_callers"}},
    )
    required_roles: Opt[Pending[list[str]]] = Field(
        default=None,
        description="Roles the token must carry.",
        examples=[["MMD.Admin"]],
        json_schema_extra={"x-origin": {"decision": "token_contract.required_roles"}},
    )
    required_scopes: Opt[Pending[list[str]]] = Field(
        default=None,
        description="Scopes the token must carry.",
        json_schema_extra={"x-origin": {"decision": "token_contract.required_scopes"}},
    )
    by_environment: Opt[dict[str, EnvironmentToken]] = Field(
        default=None,
        description=(
            "Map of environment name to the `issuer`, `audience`, and `tenant`, with a key for every target "
            f"environment. {_KEY_RULE}"
        ),
        json_schema_extra={"x-keys": [{"derived": "environments"}]},
        examples=[
            {
                "PROD": {
                    "issuer": "https://login.microsoftonline.com/<tenant-id>/v2.0",
                    "audience": "11111111-2222-3333-4444-555555555555",
                    "tenant": "<tenant-id>",
                }
            }
        ],
    )


class IdentityCrosswalk(Model):
    """The identity crosswalk. Absent when no lookup consumes the old directory key."""

    from_: str = Field(
        alias="from",
        description="The old directory key.",
        examples=["employee_id"],
        json_schema_extra={"x-origin": {"decision": "identity_crosswalk.from"}},
    )
    to: Opt[list[str]] = Field(
        default=None,
        description="The target claims it maps to.",
        examples=[["oid", "tid"]],
        json_schema_extra={"x-origin": {"rule": "ldap-attribute-map.yaml#identity_crosswalk.to"}},
    )
    method: Opt[Pending[Literal["graph_attribute_match", "mapping_table"]]] = Field(
        default=None,
        description="How the crosswalk is performed.",
        json_schema_extra={"x-origin": {"decision": "identity_crosswalk.method"}},
    )
    graph_property: Opt[str] = Field(
        default=None,
        description="The Graph property matched against.",
        json_schema_extra={"x-origin": {"decision": "identity_crosswalk.graph_property"}},
    )


class ExternalUserIdentity(Model):
    """The external user identity, always from Okta. Absent when no action has `caller_type: external_user`."""

    subject_claim: str = Field(
        description="Claim that carries the external user's subject.",
        examples=["sub"],
        json_schema_extra={"x-origin": {"decision": "external_user_identity.subject_claim"}},
    )


class Authorization(Model):
    """The token contract, roles, claims, APIM policy references, identity crosswalk, and external user identity.

    While any item they depend on is `open` or `stale`, a field is `pending_decision`.
    """

    token_contract: Opt[Pending[TokenContract]] = Field(default=None, description="The token contract.")
    roles: Opt[Pending[list[str]]] = Field(
        default=None,
        description=(
            "The app roles of the authorization items. Role definitions only: assigning principals to roles "
            "happens in Entra after deployment."
        ),
        examples=[["MMD.Admin"]],
        json_schema_extra={
            "x-origin": {
                "decision": "app_roles.app_role",
                "note": "Every item decided `app_role`.",
            }
        },
    )
    claims: Opt[Pending[list[str]]] = Field(
        default=None,
        description="The claims the token carries.",
        examples=[["oid", "tid"]],
        json_schema_extra={
            "x-origin": {
                "decision": "ldap_attributes.target",
                "note": "The targets of attributes decided `token_claim`.",
            }
        },
    )
    apim_policies: Opt[Pending[list[str]]] = Field(
        default=None,
        description=(
            "The checks APIM enforces: issuer, audience, tenant, `allowed_callers`, and `required_roles` when "
            "set. There is no decision for it, and APIM enforces nothing else."
        ),
        examples=[["issuer", "audience", "tenant", "allowed_callers", "required_roles"]],
        json_schema_extra={"x-origin": {"derived": "authorization.token_contract"}},
    )
    identity_crosswalk: Opt[Pending[IdentityCrosswalk]] = Field(
        default=None,
        description="The identity crosswalk. Absent when no lookup consumes the old directory key.",
    )
    external_user_identity: Opt[Pending[ExternalUserIdentity]] = Field(
        default=None,
        description="The external user identity. Absent when no action has `caller_type: external_user`.",
    )


# ---- sizing and deployment ----


class RegionProfile(Model):
    """Sizing for one region. Keys of the parent map must match `regions`."""

    instances: Opt[int] = Field(default=None, description="Number of running instances in the region.", examples=[2])
    autoscaling: Opt[Autoscaling] = Field(default=None, description="Instance-count bounds in the region.")


class TargetRuntimeProfile(Model):
    """Target sizing for one repository in one environment.

    Has the same `instances`, `cpu`, `memory`, `assumptions`, and `notes` fields as the current
    state runtime profile, plus target-only fields.
    """

    instances: Pending[int] = Field(
        description="Number of running instances.",
        examples=[4],
        json_schema_extra={"x-origin": {"decision": "runtime_profile.instances"}},
    )
    cpu: Pending[str] = Field(
        description="CPU allocation.",
        examples=["2 vCPU"],
        json_schema_extra={"x-origin": {"decision": "runtime_profile.cpu"}},
    )
    memory: Pending[str] = Field(
        description="Memory allocation.",
        examples=["4 GB"],
        json_schema_extra={"x-origin": {"decision": "runtime_profile.memory"}},
    )
    storage: Pending[str] = Field(
        description="Disk or persistent storage required.",
        examples=["20 GB"],
        json_schema_extra={"x-origin": {"decision": "runtime_profile.storage"}},
    )
    autoscaling: Opt[Pending[Autoscaling]] = Field(
        default=None,
        description="Instance-count bounds. If absent, `instances` is fixed.",
        json_schema_extra={"x-origin": {"decision": "runtime_profile.autoscaling"}},
    )
    by_region: Opt[Pending[dict[str, RegionProfile]]] = Field(
        default=None,
        description=(
            "Map of region name to a record with `instances` and `autoscaling`. Keys must match `regions`. "
            "If absent, the values apply to each region."
        ),
        json_schema_extra={
            "x-origin": {
                "decision": "runtime_profile.by_region",
                "note": "The catalog types `by_region` as an untyped object, so the fields under it are not declared.",
            },
            "x-keys": [{"derived": "regions"}],
        },
    )
    assumptions: Opt[str] = Field(
        default=None,
        description="How the sizing was derived from the current state.",
        examples=["Sized from observed PROD utilization with 30% headroom."],
        json_schema_extra={"x-origin": {"decision": "runtime_profile.assumptions"}},
    )
    notes: Opt[str] = Field(
        default=None,
        description="Anything else notable about the environment.",
        json_schema_extra={"x-origin": {"decision": "runtime_profile.notes"}},
    )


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
    annotations: Opt[dict[str, Any]] = Field(
        default=None,
        description="Ingress annotations.",
        json_schema_extra={"x-keys": [{"decision": "deployment.workloads"}]},
    )


class Workload(Model):
    """A standard Kubernetes workload.

    Renders to a Deployment, plus a Service and Ingress when it has `ingress`.
    """

    name: str = Field(description="Unique within the repository.", examples=["reponame1"])
    process_type: str = Field(description="The PCF process type, such as `web` or `worker`.", examples=["web"])
    image: str | PendingTaskResult = Field(
        description="The container image path, registry and name without a tag, the same in every environment. "
        "`pending_task_result` until `mirror_repo` records it. The `deployment` answer's `image` is not used.",
        examples=["registry.example.com/tst/reponame1"],
        json_schema_extra={"x-origin": {"task": "mirror_repo.{repository}.image"}},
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
    labels: Opt[dict[str, str]] = Field(
        default=None, description="Labels.", json_schema_extra={"x-keys": [{"decision": "deployment.workloads"}]}
    )
    annotations: Opt[dict[str, str]] = Field(
        default=None, description="Annotations.", json_schema_extra={"x-keys": [{"decision": "deployment.workloads"}]}
    )


class TargetDeployment(Model):
    """Kubernetes workloads for one repository in one environment, replacing the PCF manifest.

    Holds no sizing (`runtime_profile`) or configuration (`helm_values`, App Config, Key Vault).
    """

    workloads: Pending[list[Workload]] = Field(
        description="The workloads for the repository.",
        json_schema_extra={"x-origin": {"decision": "deployment.workloads"}},
    )


class InfraConfiguration(Model):
    """Whether one infrastructure configuration is needed, and why."""

    needed: Pending[bool] = Field(
        description="Whether this configuration is required by the infrastructure.",
        json_schema_extra={"x-origin": {"decision": "infrastructure_configurations.needed"}},
    )
    rationale: Opt[str] = Field(
        default=None,
        description="Any notes on why `needed` is true or false.",
        examples=["Holds the secrets listed in `key_vault_secrets`."],
        json_schema_extra={"x-origin": {"decision": "infrastructure_configurations.rationale"}},
    )


class Infrastructure(Model):
    """Requirements for building the infrastructure."""

    configurations: dict[str, InfraConfiguration] = Field(
        description=(
            "Map of configuration name to configuration record, indicating if and why the configuration is "
            "needed. Based on the Opinionated Core Infra repository."
        ),
        examples=[{"core": {"needed": True}, "aks": {"needed": False}}],
        json_schema_extra={"x-keys": [{"rule": "infrastructure-configurations.yaml#configurations"}]},
    )


class TargetState(Model):
    """The computed target state, rolled out in parts per environment.

    Each field's Origin is recorded in its `x-origin` and rendered by `rp-schema lineage` (the Lineage map).
    Origins include decisions, `tla_info.yaml`, rules in `reference/` and evidence, and a field with no
    defined Origin is a declared Gap. A field is never empty: it holds `pending_decision` while waiting on a
    human, `unknown` while waiting on evidence, or `pending_task_result` while waiting on a task result
    (`mirror_repo_url` may also hold `create`). A field is absent only when it is optional and doesn't apply.
    """

    meta: TargetMeta = Field(description="Standard metadata section, plus section fingerprints.")
    infrastructure_repos: list[str] = Field(
        description=(
            "Infrastructure repository URLs. Whether each exists is the `infrastructure_repo` readiness check."
        ),
        examples=[["https://github.com/example/apm0000001-tst-infrastructure"]],
        json_schema_extra={"x-origin": {"direct": "tla_info.infrastructure_repos"}},
    )
    isolation_zone_repo: str = Field(
        description="The isolation zone repository URL. Whether it exists is the `isolation_zone` readiness check.",
        json_schema_extra={"x-origin": {"direct": "tla_info.isolation_zone_repo"}},
    )
    on_prem_access_required: Pending[bool] = Field(
        description=(
            "`true` when the target state needs access to the on-prem network, in which case `networks` "
            "includes the `on_prem` record."
        ),
        json_schema_extra={
            "x-origin": {
                "direct": "tla_info.on_prem_access_required",
                "note": "`tla_info.on_prem_access_required` may be `unknown`, and no decision resolves it.",
            }
        },
    )
    networks: Pending[dict[str, list[Network]]] = Field(
        description=(
            "Map of environment name to a list of network records. Keys must match `environments`, and `name` "
            f"is unique within an environment. {_KEY_RULE}"
        ),
        json_schema_extra={"x-keys": [{"derived": "environments"}]},
    )
    application_repos: dict[str, ApplicationRepo] = Field(
        description="Mapping of application repository name to application repo record.",
        json_schema_extra={"x-keys": [{"direct": "tla_info.application_repos"}]},
    )
    target_platform: Pending[Literal["aca", "ckp"]] = Field(
        description="The target platform.",
        json_schema_extra={"x-origin": {"decision": "target_platform.target_platform"}},
    )
    environments: Pending[list[str]] = Field(
        description="Environments used in the target state. Also the rollout order.",
        examples=[["DEV", "UAT", "PROD"]],
        json_schema_extra={"x-origin": {"decision": "target_platform.environments"}},
    )
    environment_mapping: Pending[dict[str, str]] = Field(
        description=(
            "Map of each target environment name to the `current_state.environments` name it replaces, or `new`. "
            "Every other file (`networks`, `readiness`, `runtime_profile`, `key_vault_secrets`, and the "
            "`environments` lists) uses the target names, and the gate fails on a name that matches no target "
            f"environment. {_KEY_RULE}"
        ),
        examples=[{"DEV": "DEV", "UAT": "UAT", "PROD": "PROD"}],
        json_schema_extra={
            "x-origin": {"decision": "target_platform.environment_mapping"},
            "x-keys": [{"derived": "environments"}],
        },
    )
    regions: Pending[list[str]] = Field(
        description="Target regions.",
        examples=[["centralus", "eastus2"]],
        json_schema_extra={
            "x-origin": {
                "direct": "tla_info.target_regions",
                "note": "`tla_info.target_regions` may be `unknown`, and no decision resolves it.",
            }
        },
    )
    infrastructure: Pending[Infrastructure] = Field(description="Requirements for building the infrastructure.")
    key_vault_secrets: Pending[list[KeyVaultSecret]] = Field(
        description="The Key Vault secrets the target state needs."
    )
    app_config_keys: Pending[list[AppConfigKey]] = Field(description="The App Config keys the target state needs.")
    retired_config: Pending[list[RetiredConfig]] = Field(description="The config items removed in the target state.")
    capabilities: Pending[list[TargetCapability]] = Field(
        description="What the code does in the target state, one record per capability."
    )
    data_storage: Pending[list[DataStore]] = Field(description="The target data stores.")
    integrations: Pending[list[Integration]] = Field(description="The target integrations.")
    flows: Pending[dict[str, list[Flow] | PendingTaskResult]] = Field(
        description=(
            "Map of environment name to the network flows covering the integrations and data stores that cross "
            "networks. Keys match `environments`. An environment is `pending_task_result` until "
            f"`task_results/infrastructure_deployed.yaml` has an entry for it. {_KEY_RULE}"
        ),
        json_schema_extra={"x-keys": [{"derived": "environments"}]},
    )
    workload_identity: Pending[dict[str, WorkloadIdentity]] = Field(
        description=(
            "Map of environment name to the identity the API uses as its credential to call the directory. Keys "
            "match `environments`. Always present, with no entries when no attribute is an "
            f"`approved_directory_lookup`. {_KEY_RULE[:-1]} unless the map is empty."
        ),
        json_schema_extra={"x-keys": [{"derived": "environments"}]},
    )
    authorization: Pending[Authorization] = Field(
        description=(
            "The token contract, roles, claims, APIM policy references, identity crosswalk, "
            "and external user identity."
        )
    )
    runtime_profile: Pending[dict[str, dict[str, TargetRuntimeProfile]]] = Field(
        description=(f"Map of environment name to a map of repository name to a target runtime profile. {_KEY_RULE}"),
        json_schema_extra={"x-keys": [{"derived": "environments"}, _MIGRATING_REPOS]},
    )
    deployment: Opt[Pending[dict[str, dict[str, TargetDeployment]]]] = Field(
        default=None,
        description=(
            "Map of environment name to a map of repository name to a deployment record. Present only when "
            f"`target_platform` is `ckp`. Sizing stays in `runtime_profile`. {_KEY_RULE}"
        ),
        json_schema_extra={"x-keys": [{"derived": "environments"}, _MIGRATING_REPOS]},
    )

    @model_validator(mode="after")
    def _known_environments(self) -> Self:
        """Environment-keyed maps name only `environments`. A missing key is allowed: it is unsettled."""
        if not isinstance(self.environments, list):
            return self
        unknown = [
            f"{path}: {key!r} is not in environments"
            for path, keyed in _environment_maps(self, "")
            for key in keyed
            if key not in self.environments
        ]
        if unknown:
            raise ValueError("; ".join(unknown))
        return self

    @model_validator(mode="after")
    def _one_aca_subnet(self) -> Self:
        """On `aca`, an environment has at most one `Microsoft.App/environments` subnet: it is the flow source."""
        if self.target_platform != "aca" or not isinstance(self.networks, dict):
            return self
        for env, records in self.networks.items():
            aca_subnets = sum(
                s.delegation == ACA_DELEGATION
                for r in records
                if isinstance(r, AzureNetwork) and isinstance(r.subnets, dict)
                for s in r.subnets.values()
            )
            if aca_subnets > 1:
                raise ValueError(f"{env}: aca allows at most one {ACA_DELEGATION} subnet, found {aca_subnets}")
        return self
