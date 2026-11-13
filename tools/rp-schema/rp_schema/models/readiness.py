"""readiness.yaml (docs/data-readiness.md)."""

from typing import Any, Literal

from .base import Maybe, Meta, Model, Opt


class CheckResult(Model):
    # `unknown` is the shared sentinel, never a member of this enum (ADR 0006).
    status: Maybe[Literal["not_needed", "not_started", "requested", "done"]]
    # ponytail: detail is free-form here; reference/readiness-checks.yaml owns its allowed values.
    detail: Opt[dict[str, Any]] = None
    ticket: Opt[str] = None


class Readiness(Model):
    meta: Meta
    # tla-scoped check: one result; environment-scoped: map of environment name to result.
    checks: dict[str, CheckResult | dict[str, CheckResult]]
