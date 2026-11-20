"""task_results/<task_id>.yaml (docs/data-task-results.md, ADR 0016).

One file per task id whose results are an Origin. Extraction writes it from
`evidence/tasks/<task_id>/<environment>.yaml`. An environment-scoped task keys its
entries by target environment under `environments`.
"""

from pydantic import Field

from .base import Meta, Model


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


# task id -> model of task_results/<task_id>.yaml
TASK_RESULTS = {"entra_onboarding": EntraOnboarding}
