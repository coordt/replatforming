"""task_results/<task_id>.yaml (docs/data-task-results.md, ADR 0021).

One file per task id whose results are an Origin. Extraction writes it from
`evidence/tasks/<task_id>/<environment>.yaml`. An environment-scoped task keys its
entries by target environment under `environments`, a repository-scoped one by repository under `repositories`.
"""

from pydantic import Field

from .base import ExtractedMeta, Model, Opt
from .decisions import Destination  # ruff: ignore[typing-only-first-party-import] - pydantic resolves field types at runtime


class EntraOnboardingEnvironment(Model):
    """The Entra onboarding result for one environment."""

    client_id: str = Field(
        description="Client ID of the API's app registration. It is the `aud` of a v2.0 access token, so it sources "
        "`authorization.token_contract.by_environment.*.audience`. The App ID URI is left at its default.",
        examples=["11111111-2222-3333-4444-555555555555"],
    )
    ticket: str = Field(
        description="URL of the ticket that produced this result.",
        examples=["https://github.com/example/replatforming/issues/88"],
    )


class EntraOnboarding(Model):
    """task_results/entra_onboarding.yaml: the app registration created per environment."""

    meta: ExtractedMeta = Field(description="Standard metadata section: the schema version and the evidence used.")
    environments: dict[str, EntraOnboardingEnvironment] = Field(
        description=(
            "Map of target environment name to its result. An environment without an entry is not onboarded yet."
        )
    )


class DeployedAzureSubnet(Model):
    """A deployed subnet, keyed by its name."""

    cidr: str = Field(description="Address range of the subnet.", examples=["10.1.1.0/27"])
    delegation: Opt[str] = Field(
        default=None,
        description="The Azure service the subnet is delegated to.",
        examples=["Microsoft.App/environments"],
    )
    description: Opt[str] = Field(default=None, description="What the subnet is for.", examples=["ACA environment"])


class DeployedAzureNetwork(Model):
    """An `azure` VNet as deployed, keyed by its name. It confirms the matching `tla_info.deployed_networks` VNet."""

    subscription: str = Field(description="The Azure subscription.", examples=["tst-dev-sub"])
    # ponytail: `cidr` is one string; it becomes a list if a multi-prefix VNet appears.
    cidr: str = Field(description="Address range of the VNet.", examples=["10.1.1.0/25"])
    subnets: dict[str, DeployedAzureSubnet] = Field(description="Map of subnet name to subnet.")


class InfrastructureDeployedEnvironment(Model):
    """The deployed values for one environment."""

    networks: dict[str, DeployedAzureNetwork] = Field(
        description="Map of VNet name to the deployed `azure` VNet. They are not an Origin: the `azure` records of "
        "`target_state.networks` stay Direct from `tla_info.deployed_networks`, which is known before deployment. "
        "The target-state agent compares the two and confirms the seed."
    )
    data_stores: dict[str, Destination] = Field(
        default_factory=dict,
        description="Map of migrated data store name to its deployed endpoint. It sources "
        "`data_storage[*].deployed_endpoint`, which `flows.*[*].destination` is Derived from. "
        "Kept stores are not listed, because their endpoint is decided.",
        examples=[{"tst-orders": {"ip": "10.20.2.10", "ports": [5432]}}],
    )
    ticket: str = Field(
        description="URL of the ticket that produced this result.",
        examples=["https://github.com/example/replatforming/issues/91"],
    )


class InfrastructureDeployed(Model):
    """task_results/infrastructure_deployed.yaml: the deployed values per environment."""

    meta: ExtractedMeta = Field(description="Standard metadata section: the schema version and the evidence used.")
    environments: dict[str, InfrastructureDeployedEnvironment] = Field(
        description="Map of target environment name to its result. An environment without an entry is not deployed "
        "yet."
    )


class MirrorRepoRepository(Model):
    """The mirror repository result for one repository."""

    image: str = Field(
        pattern=r"^[^\s@]+/[^\s@:/]+$",
        description="The container image path: registry and name, without a tag or digest. It sources "
        "`deployment.*.*.workloads[*].image` in every target environment. The tag is chosen at each deployment.",
        examples=["registry.example.com/tst/reponame1"],
    )
    ticket: str = Field(
        description="URL of the ticket that produced this result.",
        examples=["https://github.com/example/replatforming/issues/79"],
    )


class MirrorRepo(Model):
    """task_results/mirror_repo.yaml: the image path per repository."""

    meta: ExtractedMeta = Field(description="Standard metadata section: the schema version and the evidence used.")
    repositories: dict[str, MirrorRepoRepository] = Field(
        description="Map of repository name to its result. A repository without an entry has no recorded image path."
    )


# task id -> model of task_results/<task_id>.yaml
TASK_RESULTS = {
    "entra_onboarding": EntraOnboarding,
    "infrastructure_deployed": InfrastructureDeployed,
    "mirror_repo": MirrorRepo,
}
