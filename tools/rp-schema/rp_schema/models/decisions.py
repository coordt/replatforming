"""decisions/*.json (docs/data-decisions.md).

Item fields vary per decision and are defined by reference/decisions.yaml. The models
carry the union of every catalog item property, all optional; the catalog schemas (run
by the phase gate) enforce which are required for which decision.
"""

from typing import Any, Literal

from pydantic import Field

from .base import Meta, Model, Opt


class RaisedBy(Model):
    trigger: str
    inputs: list[str]


class Destination(Model):
    ip: str
    ports: list[int]


class Autoscaling(Model):
    min: int
    max: int


class CallingIdentity(Model):
    type: Literal["workload_identity", "system_assigned", "user_assigned"]


class DecisionItem(Model):
    # envelope
    raised_by: Opt[RaisedBy] = None  # suggestions only
    decided_by: Opt[str] = None  # decisions only
    fingerprint: Opt[str] = None
    added_by_hand: Opt[bool] = None
    reason: Opt[str] = None
    # will_migrate
    will_migrate: Opt[bool] = None
    mirror_repo_url: Opt[str] = None  # https URL or the literal `create`, checked by the catalog
    # target_platform
    target_platform: Opt[Literal["aca", "ckp"]] = None
    environments: Opt[list[str]] = None
    environment_mapping: Opt[dict[str, str]] = None
    # business_unit, ckp_cluster
    business_unit_abbr: Opt[str] = None
    ckp_cluster: Opt[str] = None
    hostnames: Opt[list[str]] = None
    namespace: Opt[str] = None
    # config
    origin: Opt[Literal["discovered", "new"]] = None
    repository: Opt[str] = None
    name: Opt[str] = None
    destination: Opt[Literal["helm_value", "app_config", "key_vault_secret", "remove"]] = None
    target_name: Opt[str] = None
    delivery: Opt[Literal["env_var", "mounted_file", "app_reads_vault"]] = None
    # ldap_attributes, data_storage, integrations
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
        ]
    ] = None
    target: Opt[str] = None
    # directory_lookup
    calling_identity: Opt[CallingIdentity] = None
    permissions: Opt[list[Literal["User.ReadBasic.All", "User.Read.All"]]] = None
    # authorization, token_contract
    oes_path: Opt[str] = None
    app_role: Opt[str] = None
    token_type: Opt[Literal["access_token", "id_token"]] = None
    token_version: Opt[Literal["1.0", "2.0"]] = None
    allowed_callers: Opt[list[str]] = None
    required_roles: Opt[list[str]] = None
    required_scopes: Opt[list[str]] = None
    # identity_crosswalk, external_user_identity
    from_: Opt[str] = Field(default=None, alias="from")  # `from` is a Python keyword
    method: Opt[Literal["graph_attribute_match", "mapping_table"]] = None
    graph_property: Opt[str] = None
    provider: Opt[str] = None
    subject_claim: Opt[str] = None
    # runtime_profile, deployment, data_storage, integrations: nested and catalog-validated
    instances: Opt[int] = None
    cpu: Opt[str] = None
    memory: Opt[str] = None
    storage: Opt[str] = None
    autoscaling: Opt[Autoscaling] = None
    by_region: Opt[dict[str, Any]] = None
    assumptions: Opt[str] = None
    notes: Opt[str] = None
    workloads: Opt[list[dict[str, Any]]] = None
    target_service: Opt[str] = None
    target_engine_version: Opt[str] = None
    migration_approach: Opt[str] = None
    destinations: Opt[dict[str, Destination]] = None


class DecisionFile(Model):
    meta: Meta
    suggestions: dict[str, DecisionItem]
    decisions: dict[str, DecisionItem]
