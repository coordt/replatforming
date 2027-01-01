"""decisions/*.json (docs/data-decisions.md).

Item fields vary per decision type and are defined by reference/decisions.yaml. The models
carry the union of every catalog item property, all optional; the catalog schemas (run
by the phase gate) enforce which are required for which decision type.
"""

from typing import Annotated, Any, Literal

from pydantic import Field, model_validator

from .base import Maybe, Meta, Model, Opt


class RaisedBy(Model):
    """The inputs behind a suggestion. The decision trigger that fired is implied by the item's decision type."""

    inputs: list[str] = Field(
        description="Inputs behind the suggestion: other item IDs, current-state fields, or evidence files.",
        examples=[["current_state.repositories.reponame1.ldap_lookups.find-user-by-sam"]],
    )


class Destination(Model):
    """An endpoint address and ports."""

    ip: Maybe[Annotated[str, Field(min_length=1)]] = Field(
        description="Endpoint IP address. `unknown` when only the host name is known.", examples=["10.20.1.5"]
    )
    host: Opt[Annotated[str, Field(min_length=1)]] = Field(
        default=None,
        description="Host name, as repositories give it. Required when `ip` is `unknown`.",
        examples=["mail.example.com"],
    )
    ports: list[int] = Field(description="Ports used at the endpoint.", examples=[[22]])

    @model_validator(mode="after")
    def _addressable(self) -> Destination:
        if self.ip == "unknown" and self.host is None:
            raise ValueError("a destination needs a host or a known ip")
        return self


class Autoscaling(Model):
    """Instance-count bounds for autoscaling."""

    min: int = Field(description="Minimum instance count.", examples=[4])
    max: int = Field(description="Maximum instance count.", examples=[8])


class CallingIdentity(Model):
    """The identity the API uses as its credential to call the directory and other Azure services."""

    type: Literal["workload_identity", "system_assigned", "user_assigned"] = Field(
        description="Kind of Azure identity the caller uses."
    )


class NotCovered(Model):
    """Something the old edge does that no route's mechanism does, and the Decision that settles it."""

    name: str = Field(
        min_length=1, description="What the old edge does.", examples=["Removes cookies from requests and responses"]
    )
    decision: Literal["edge_routing", "security"] = Field(
        description="`security` for browser and sign-in protections, `edge_routing` for the rest."
    )


def replacements(capability: str, mechanism: Any, routes: Any) -> list[Any]:
    """The mechanisms a `replace` chooses: each route's for `edge_routing` with `routes`, else `[mechanism]`."""
    if capability == "edge_routing" and isinstance(routes, dict) and routes:
        return sorted({m for m in routes.values() if isinstance(m, str)})
    return [mechanism]


class DecisionItem(Model):
    """One decision item: the union of every catalog item property.

    Which fields apply depends on the decision; `reference/decisions.yaml` defines them and
    the phase gate enforces which are required.
    """

    # envelope
    raised_by: Opt[RaisedBy] = Field(
        default=None,
        description="Suggestions only: the inputs behind it. Its decision type implies which decision trigger fired.",
    )
    decided_by: Opt[str] = Field(
        default=None,
        description=(
            "Answers only: the person who answered the item. A BSC team member records it by committing, "
            "so the commit author may be someone else. When it was answered comes from Git history."
        ),
        examples=["Alice Smith"],
    )
    fingerprint: Opt[str] = Field(
        default=None,
        description="Fingerprint of the suggestion that was answered. Absent when `added_by_hand` is true.",
        examples=["9f2c41d7"],
    )
    added_by_hand: Opt[bool] = Field(
        default=None,
        description="`true` for an item a human added, which has no suggestion and no `fingerprint`.",
    )
    reason: Opt[str] = Field(default=None, description="Why the choice was made, for example a human `remove`.")
    # will_migrate
    will_migrate: Opt[bool] = Field(default=None, description="Whether the repository will be migrated.")
    mirror_repo_url: Opt[str] = Field(
        default=None,
        description="The URL of the mirrored repository, or the literal `create`. Checked by the catalog.",
        examples=["https://github.com/example/reponame1-mirror", "create"],
    )
    # target_platform
    target_platform: Opt[Literal["aca", "ckp"]] = Field(default=None, description="The target platform.")
    environments: Opt[list[str]] = Field(default=None, description="Environment names the item applies to.")
    environment_mapping: Opt[dict[str, str]] = Field(
        default=None,
        description="Map of each target environment name to the current environment it replaces, or `new`.",
        examples=[{"DEV": "DEV", "UAT": "UAT", "PROD": "PROD"}],
    )
    # business_unit, ckp_cluster
    business_unit_abbr: Opt[str] = Field(
        default=None, description="Confirmed business unit abbreviation.", examples=["TEST"]
    )
    ckp_cluster: Opt[str] = Field(default=None, description="The CKP cluster chosen from the candidates.")
    hostnames: Opt[list[str]] = Field(
        default=None,
        description="Hostnames the application is reached at, which are the certificate subjects.",
        examples=[["orders.dev.example.com"]],
    )
    namespace: Opt[str] = Field(default=None, description="The cluster namespace.", examples=["orders"])
    # config
    is_new: Opt[bool] = Field(
        default=None,
        description="True when the config item is new, false when it was discovered in the current state.",
    )
    repository: Opt[str] = Field(default=None, description="Repository name the item belongs to.")
    name: Opt[str] = Field(default=None, description="Name of the item.")
    destination: Opt[Literal["helm_value", "app_config", "key_vault_secret", "remove"] | Destination] = Field(
        default=None,
        description=(
            "For `config`: where the item goes in the target state, or `remove`. "
            "For `data_storage`: the endpoint of a kept store."
        ),
    )
    target_name: Opt[str] = Field(default=None, description="The item's name in the target store.")
    delivery: Opt[Literal["env_var", "mounted_file", "app_reads_vault"]] = Field(
        default=None, description="How a Key Vault secret is delivered to the application."
    )
    # capability_disposition, ldap_attributes, app_roles, data_storage, integrations
    disposition: Opt[
        Literal[
            "token_claim",
            "approved_directory_lookup",
            "not_needed",
            "app_role",
            "drop",
            "migrate",
            "keep",
            "retire",
            "reroute",
            "retain",
            "replace",
        ]
    ] = Field(default=None, description="What happens to the item. Allowed values depend on the decision type.")
    mechanism: Opt[str] = Field(default=None, description="The mechanism that replaces the capability's current one.")
    routes: Opt[dict[str, str]] = Field(
        default=None,
        description=(
            "For `capability_disposition.edge_routing`, instead of `mechanism`: "
            "map of each inbound route to the mechanism that replaces the gateway for it."
        ),
        examples=[{"browser-to-ui": "kubernetes_ingress"}],
    )
    not_covered: Opt[list[NotCovered]] = Field(
        default=None,
        description="For `capability_disposition.edge_routing`: what the old edge does that no route covers.",
    )
    # infrastructure_configurations
    needed: Opt[bool] = Field(default=None, description="Whether the infrastructure configuration is needed.")
    rationale: Opt[str] = Field(default=None, description="Why the configuration is or isn't needed.")
    target: Opt[str] = Field(
        default=None, description="The target the disposition points at.", examples=["department"]
    )
    # graph_access
    calling_identity: Opt[CallingIdentity] = Field(
        default=None,
        description="The identity the API uses as its credential to call the directory and other Azure services.",
    )
    permissions: Opt[list[Literal["User.ReadBasic.All", "User.Read.All"]]] = Field(
        default=None, description="Delegated Graph permissions the API's app registration needs, with admin consent."
    )
    # app_roles, token_contract
    oes_path: Opt[str] = Field(default=None, description="The OES authorization path.")
    app_role: Opt[str] = Field(
        default=None,
        description="App Role name, from App Role naming or a human override.",
        examples=["MMD.Admin"],
    )
    token_type: Opt[Literal["access_token", "id_token"]] = Field(default=None, description="Type of token.")
    allowed_callers: Opt[list[str]] = Field(default=None, description="Callers allowed to use the token contract.")
    required_roles: Opt[list[str]] = Field(default=None, description="Roles the token must carry.")
    required_scopes: Opt[list[str]] = Field(default=None, description="Scopes the token must carry.")
    # identity_crosswalk, external_user_identity
    from_: Opt[str] = Field(
        default=None,
        alias="from",
        description="The old directory key the crosswalk maps from.",
        examples=["employee_id"],
    )  # `from` is a Python keyword
    method: Opt[Literal["graph_attribute_match", "mapping_table"]] = Field(
        default=None, description="How the crosswalk is performed."
    )
    graph_property: Opt[str] = Field(default=None, description="The Graph property matched against.")
    subject_claim: Opt[str] = Field(
        default=None, description="Claim that carries the external user's subject.", examples=["sub"]
    )
    # runtime_profile, deployment, data_storage, integrations: nested and catalog-validated
    instances: Opt[int] = Field(default=None, description="Number of running instances.")
    cpu: Opt[str] = Field(default=None, description="CPU allocation.", examples=["2 vCPU"])
    memory: Opt[str] = Field(default=None, description="Memory allocation.", examples=["4 GB"])
    storage: Opt[str] = Field(default=None, description="Disk or persistent storage required.", examples=["20 GB"])
    autoscaling: Opt[Autoscaling] = Field(
        default=None, description="Instance-count bounds. If absent, instances are fixed."
    )
    by_region: Opt[dict[str, Any]] = Field(
        default=None, description="Map of region name to per-region sizing. Validated by the catalog."
    )
    assumptions: Opt[str] = Field(default=None, description="Assumptions made when sizing.")
    notes: Opt[str] = Field(default=None, description="Anything else notable.")
    workloads: Opt[list[dict[str, Any]]] = Field(
        default=None, description="Kubernetes workload records for the deployment. Validated by the catalog."
    )
    target_service: Opt[str] = Field(
        default=None, description="Target service for a data store.", examples=["Azure Database for PostgreSQL"]
    )
    target_engine_version: Opt[str] = Field(default=None, description="Target engine version.", examples=["16"])
    migration_approach: Opt[str] = Field(
        default=None, description="How the data moves.", examples=["Dump and restore during the cutover window."]
    )
    direction: Opt[Literal["inbound", "outbound"]] = Field(
        default=None, description="Direction of an integration added by hand."
    )
    counterparty: Opt[str] = Field(default=None, description="The other side of an integration added by hand.")
    protocol: Opt[str] = Field(default=None, description="Protocol of an integration added by hand.")
    destinations: Opt[dict[str, Destination]] = Field(
        default=None, description="Map of environment name to the endpoint `ip` and `ports`."
    )


class DecisionFile(Model):
    """One decision: a ticket-sized file holding many items keyed by stable item ID."""

    meta: Meta = Field(description="Standard metadata section carrying the schema version.")
    suggestions: dict[str, DecisionItem] = Field(
        description=(
            "Owned by the target-state agent, which rewrites this map on every run and never writes to `answers`. "
            "Keyed by stable item ID. A suggestion may leave item fields absent when there is no recommendation."
        ),
        examples=[
            {
                "ldap_attributes.reponame1.department": {
                    "disposition": "approved_directory_lookup",
                    "target": "department",
                }
            }
        ],
    )
    answers: dict[str, DecisionItem] = Field(
        description=(
            "Owned by humans and the decision tool. Keyed by the same item ID as `suggestions`. "
            "Accepting a suggestion means copying its fields here. Consumers read only this map."
        )
    )
