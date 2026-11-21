"""task_results/<task_id>.yaml (docs/data-task-results.md, ADR 0016).

One file per task id whose results are an Origin. Extraction writes it from
`evidence/tasks/<task_id>/<environment>.yaml`. An environment-scoped task keys its
entries by target environment under `environments`.
"""

from pydantic import Field

from .base import Meta, Model
from .target_state import Destination  # ruff: ignore[typing-only-first-party-import] - pydantic resolves field types at runtime


class EntraOnboardingEnvironment(Model):
    """The Entra onboarding result for one environment."""

    client_id: str = Field(
        description="Client ID of the API's app registration. It is the `aud` of a v2.0 access token.",
        examples=["11111111-2222-3333-4444-555555555555"],
    )
    ticket: str = Field(
        description="URL of the ticket that produced this result.",
        examples=["https://github.com/example/replatforming/issues/88"],
    )


class EntraOnboarding(Model):
    """task_results/entra_onboarding.yaml: the app registration created per environment."""

    meta: Meta = Field(description="Standard metadata section carrying the schema version.")
    environments: dict[str, EntraOnboardingEnvironment] = Field(
        description=(
            "Map of target environment name to its result. An environment without an entry is not onboarded yet."
        )
    )


class DeployedAzureNetwork(Model):
    """An `azure` network record as deployed. It confirms the matching `tla_info.deployed_networks` record."""

    name: str = Field(description="The name flows use to refer to the network.", examples=["tst-dev-vnet"])
    subscription: str = Field(description="The Azure subscription.", examples=["tst-dev-sub"])
    vnet: str = Field(description="The virtual network.", examples=["tst-dev-vnet"])
    subnets: list[str] = Field(description="Subnets of the virtual network.", examples=[["tst-dev-data-subnet"]])
    ranges: list[str] = Field(description="Address ranges of the network.", examples=[["10.20.2.0/24"]])


class InfrastructureDeployedEnvironment(Model):
    """The post-deployment result for one environment."""

    networks: list[DeployedAzureNetwork] = Field(
        description="The deployed `azure` network records. They confirm `tla_info.deployed_networks` and are not "
        "an Origin."
    )
    data_stores: dict[str, Destination] = Field(
        default_factory=dict,
        description="Map of migrated data store name to its deployed endpoint. Kept stores are not listed.",
        examples=[{"tst-orders": {"ip": "10.20.2.10", "ports": [5432]}}],
    )
    ticket: str = Field(
        description="URL of the ticket that produced this result.",
        examples=["https://github.com/example/replatforming/issues/91"],
    )


class InfrastructureDeployed(Model):
    """task_results/infrastructure_deployed.yaml: the deployed values per environment."""

    meta: Meta = Field(description="Standard metadata section carrying the schema version.")
    environments: dict[str, InfrastructureDeployedEnvironment] = Field(
        description="Map of target environment name to its result. An environment without an entry is not deployed "
        "yet."
    )


# task id -> model of task_results/<task_id>.yaml
TASK_RESULTS = {"entra_onboarding": EntraOnboarding, "infrastructure_deployed": InfrastructureDeployed}
