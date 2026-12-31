"""tla_info.yaml (docs/data-tla-info.md).

Static facts about the TLA and the work scope, taken from documents such as a Solution
Design Document, a ServiceNow CMDB entry, or a meeting summary.
"""

from typing import Literal

from pydantic import Field

from .base import ExtractedMeta, Maybe, Model, Opt


class HealthNotification(Model):
    """A recipient of health notifications."""

    name: str = Field(description="Recipient name.", examples=["Alice Smith"])
    email: str = Field(description="Recipient email address.", examples=["alicesmith@example.com"])


class DeployedSubnet(Model):
    """A subnet of a deployed virtual network, keyed by its name."""

    cidr: Opt[Maybe[str]] = Field(default=None, description="Address range of the subnet.", examples=["10.1.1.0/27"])
    delegation: Opt[str] = Field(
        default=None,
        description="The Azure service the subnet is delegated to. A free string; the subnet delegated to "
        "`Microsoft.App/environments` is where `aca` runs.",
        examples=["Microsoft.App/environments"],
    )
    description: Opt[str] = Field(default=None, description="What the subnet is for.", examples=["ACA environment"])


class DeployedNetwork(Model):
    """An `azure` virtual network known from the documents, keyed by its name.

    Sources the `azure` records of `target_state.networks`. An environment without one takes them from the
    `infrastructure_deployed` task result.
    """

    subscription: Opt[Maybe[str]] = Field(
        default=None, description="The Azure subscription.", examples=["tst-dev-sub"]
    )
    # ponytail: `cidr` is one string; it becomes a list if a multi-prefix VNet appears.
    cidr: Opt[Maybe[str]] = Field(default=None, description="Address range of the VNet.", examples=["10.1.1.0/25"])
    subnets: Opt[dict[str, DeployedSubnet]] = Field(default=None, description="Map of subnet name to subnet.")


class TlaInfo(Model):
    """Describes the TLA and the work scope, from static documents."""

    meta: ExtractedMeta = Field(description="Standard metadata section: the schema version and the evidence used.")
    tla: str = Field(description="Three-letter acronym for the application portfolio.", examples=["TST"])
    apm_id: str = Field(description="Application portfolio identifier.", examples=["apm0000001"])
    business_unit: str = Field(description="Owning business unit.", examples=["Testing"])
    business_unit_abbr: Maybe[str] = Field(
        description=(
            "Business unit abbreviation, used in tagging and CKP cluster assignment. The sources disagree, "
            "so a human always confirms it in the business unit decision; consumers read the decision, "
            "not this field."
        ),
        examples=["TEST"],
    )
    cost_center: Maybe[int | str] = Field(description="Cost center code.", examples=[1234])
    dr_tier: Literal[0, 1, 2, 3, 4] = Field(description="Disaster recovery tier, from 0 to 4.")
    app_owner: str = Field(description="Application owner.", examples=["Alice Smith"])
    app_architect: Maybe[str] = Field(description="Application architect.", examples=["Bob Chambers"])
    health_notifications: list[HealthNotification] = Field(
        description="Name and email records for recipients of health notifications."
    )
    application_repos: dict[str, str] = Field(
        description="Map of repository name to URL. The repository name is used in other sections.",
        examples=[{"reponame1": "https://github.com/example/reponame1"}],
    )
    infrastructure_repos: list[str] = Field(
        min_length=1,
        description=(
            "Infrastructure repository URLs. Always includes the repository named by "
            "`reference/repository-naming.yaml`, plus any others the documents name."
        ),
        examples=[["https://github.com/example/apm0000001-tst-infrastructure"]],
    )
    isolation_zone_repo: str = Field(
        description="The isolation zone repository URL, named by `reference/repository-naming.yaml`.",
        examples=["https://github.com/example/apm0000001-tst-isolation-zone"],
    )
    target_regions: Maybe[list[str]] = Field(
        description="List of target regions. Copied to `target_state.regions`.",
        examples=[["centralus", "eastus2"]],
    )
    on_prem_access_required: Maybe[bool] = Field(
        description=(
            "`true` when the solution design document (SDD) shows the application needs access to the on-prem "
            "network. Copied to `target_state.on_prem_access_required`."
        ),
        examples=[True],
    )
    deployed_networks: Opt[dict[str, dict[str, DeployedNetwork]]] = Field(
        default=None,
        description=(
            "Map of environment name to a map of VNet name to the `azure` virtual network the application is "
            "deployed into, known from the documents. Holds no `on_prem` or `ckp_cluster` records."
        ),
    )
