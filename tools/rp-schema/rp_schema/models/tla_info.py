"""tla_info.yaml (docs/data-tla-info.md).

Static facts about the TLA and the work scope, taken from documents such as a Solution
Design Document, a ServiceNow CMDB entry, or a meeting summary.
"""

from typing import Literal

from pydantic import Field

from .base import Maybe, Meta, Model, Opt


class HealthNotification(Model):
    """A recipient of health notifications."""

    name: str = Field(description="Recipient name.", examples=["Alice Smith"])
    email: str = Field(description="Recipient email address.", examples=["alicesmith@example.com"])


class DeployedNetwork(Model):
    """An `azure` network record known from the documents.

    Seeds the `azure` records of `target_state.networks`; the `infrastructure_deployed` task result confirms it.
    """

    name: str = Field(description="The name flows use to refer to the network.", examples=["tst-dev-vnet"])
    kind: Literal["azure"] = Field(description="Network kind. Only `azure` records are known from the documents.")
    subscription: Opt[Maybe[str]] = Field(
        default=None, description="The Azure subscription.", examples=["tst-dev-sub"]
    )
    vnet: Opt[Maybe[str]] = Field(default=None, description="The virtual network.", examples=["tst-dev-vnet"])
    subnets: Opt[Maybe[list[str]]] = Field(
        default=None, description="Subnets of the virtual network.", examples=[["tst-dev-data-subnet"]]
    )
    ranges: Opt[Maybe[list[str]]] = Field(
        default=None, description="Address ranges of the network.", examples=[["10.20.2.0/24"]]
    )


class TlaInfo(Model):
    """Describes the TLA and the work scope, from static documents."""

    meta: Meta = Field(description="Standard metadata section carrying the schema version.")
    tla: str = Field(description="Three-letter acronym for the application portfolio.", examples=["TST"])
    apm_id: str = Field(description="Application portfolio identifier.", examples=["apm0000001"])
    business_unit: str = Field(description="Owning business unit.", examples=["Testing"])
    business_unit_abbr: str = Field(
        description=(
            "Business unit abbreviation, used in tagging and CKP cluster assignment. The sources disagree, "
            "so a human always confirms it in the business unit decision; consumers read the decision, "
            "not this field."
        ),
        examples=["TEST"],
    )
    cost_center: int | str = Field(description="Cost center code.", examples=[1234])
    dr_tier: Literal[0, 1, 2, 3, 4] = Field(description="Disaster recovery tier, from 0 to 4.")
    app_owner: str = Field(description="Application owner.", examples=["Alice Smith"])
    app_architect: str = Field(description="Application architect.", examples=["Bob Chambers"])
    open_questions_url: str = Field(
        description=(
            "URL of the ticket whose linked tickets are the questions that must be resolved before the target "
            "state can be fully populated. The phase gate checks that they are closed."
        ),
        examples=["https://github.com/example/replatforming/issues/30"],
    )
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
    deployed_networks: Opt[dict[str, list[DeployedNetwork]]] = Field(
        default=None,
        description=(
            "Map of environment name to the `azure` network records the application is deployed into, "
            "known from the documents. Holds no `on_prem` or `ckp_cluster` records."
        ),
    )
