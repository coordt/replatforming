"""decisions/*.json (docs/data-decisions.md).

Item fields vary per decision and are defined by reference/decisions.yaml. The models
carry the union of every catalog item property, all optional; the catalog schemas (run
by the phase gate) enforce which are required for which decision.
"""

from typing import Any, Literal

from pydantic import Field

from .base import Meta, Model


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
    raised_by: RaisedBy = None  # suggestions only
    decided_by: str = None  # decisions only
    fingerprint: str = None
    added_by_hand: bool = None
    reason: str = None
    # will_migrate
    will_migrate: bool = None
    mirror_repo_url: str = None  # https URL or the literal `create`, checked by the catalog
    # target_platform
    target_platform: Literal["aca", "ckp"] = None
    environments: list[str] = None
    environment_mapping: dict[str, str] = None
    # business_unit, ckp_cluster
    business_unit_abbr: str = None
    ckp_cluster: str = None
    hostnames: list[str] = None
    namespace: str = None
    # config
    origin: Literal["discovered", "new"] = None
    repository: str = None
    name: str = None
    destination: Literal["helm_value", "app_config", "key_vault_secret", "remove"] = None
    target_name: str = None
    delivery: Literal["env_var", "mounted_file", "app_reads_vault"] = None
    # ldap_attributes, data_storage, integrations
    disposition: Literal[
        "token_claim", "approved_directory_lookup", "not_needed",
        "app_role", "drop", "migrate", "keep", "retire", "reroute",
    ] = None
    target: str = None
    # directory_lookup
    calling_identity: CallingIdentity = None
    permissions: list[Literal["User.ReadBasic.All", "User.Read.All"]] = None
    # authorization, token_contract
    oes_path: str = None
    app_role: str = None
    token_type: Literal["access_token", "id_token"] = None
    token_version: Literal["1.0", "2.0"] = None
    allowed_callers: list[str] = None
    required_roles: list[str] = None
    required_scopes: list[str] = None
    # identity_crosswalk, external_user_identity
    from_: str = Field(default=None, alias="from")  # `from` is a Python keyword
    method: Literal["graph_attribute_match", "mapping_table"] = None
    graph_property: str = None
    provider: str = None
    subject_claim: str = None
    # runtime_profile, deployment, data_storage, integrations: nested and catalog-validated
    instances: int = None
    cpu: str = None
    memory: str = None
    storage: str = None
    autoscaling: Autoscaling = None
    by_region: dict[str, Any] = None
    assumptions: str = None
    notes: str = None
    workloads: list[dict[str, Any]] = None
    target_service: str = None
    target_engine_version: str = None
    migration_approach: str = None
    destinations: dict[str, Destination] = None


class DecisionFile(Model):
    meta: Meta
    suggestions: dict[str, DecisionItem]
    decisions: dict[str, DecisionItem]
