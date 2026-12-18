"""readiness.yaml (docs/data-readiness.md).

Whether the work each readiness check names is needed and done, such as whether the
Isolation Zone exists or a repository builds on Java 17. Every task except a decision task
is named by a readiness check. Generated from the readiness findings in `evidence/`.
"""

from typing import Any, Literal

from pydantic import Field

from .base import ExtractedMeta, Maybe, Model, Opt


class CheckResult(Model):
    """The result of one readiness check."""

    # `unknown` is the shared sentinel, never a member of this enum (ADR 0019).
    status: Maybe[Literal["not_needed", "not_started", "requested", "done"]] = Field(
        description=(
            "Whether the task's work is needed and how far it has got. "
            "The evidence files say why a result is `unknown` or `not_needed`."
        )
    )
    # ponytail: detail is free-form here; reference/readiness-checks.yaml owns its allowed values.
    detail: Opt[dict[str, Any]] = Field(
        default=None,
        description="Check-specific fields defined by the catalog entry in `reference/readiness-checks.yaml`.",
        examples=[{"strategy": "brownfield"}],
    )
    ticket: Opt[str] = Field(
        default=None,
        description="URL of the request tracking the work. Expected when status is `requested`.",
        examples=["https://github.com/example/replatforming/issues/41"],
    )


class Readiness(Model):
    """Readiness results keyed by check id."""

    meta: ExtractedMeta = Field(description="Standard metadata section: the schema version and the evidence used.")
    # tla-scoped check: one result; environment- or repository-scoped: map of name to result;
    # environment_repository-scoped: environment, then repository.
    checks: dict[str, CheckResult | dict[str, CheckResult | dict[str, CheckResult]]] = Field(
        description=(
            "Map of check id, from the readiness check catalog, to its result. A `tla`-scoped check has one "
            "result. An `environment`-scoped check is a map of environment name to result, with keys matching "
            "`target_state.environments`. A `repository`-scoped check is a map of repository name to result, "
            "one per application repository with `will_migrate` true. An `environment_repository`-scoped check "
            "is a map of environment name to a map of repository name to result."
        )
    )
