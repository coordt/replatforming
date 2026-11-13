"""tla_info.yaml (docs/data-tla-info.md)."""

from typing import Literal

from .base import Maybe, Meta, Model, Opt


class HealthNotification(Model):
    name: str
    email: str


class DeployedNetwork(Model):
    """An `azure` network record known from the documents."""

    name: str
    kind: Literal["azure"]
    subscription: Opt[Maybe[str]] = None
    vnet: Opt[Maybe[str]] = None
    subnets: Opt[Maybe[list[str]]] = None
    ranges: Opt[Maybe[list[str]]] = None


class TlaInfo(Model):
    meta: Meta
    tla: str
    apm_id: str
    business_unit: str
    business_unit_abbr: str
    cost_center: int | str
    dr_tier: Literal[0, 1, 2, 3, 4]
    app_owner: str
    app_architect: str
    open_questions_url: str
    health_notifications: list[HealthNotification]
    application_repos: dict[str, str]
    target_regions: Maybe[list[str]]
    deployed_networks: Opt[dict[str, list[DeployedNetwork]]] = None
