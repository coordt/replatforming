"""Source of truth for the data model (ADR 0019). Bump SCHEMA_VERSION only in a bump PR."""

from pydantic.json_schema import models_json_schema

from .base import (
    Create,
    ExtractedMeta,
    Maybe,
    Meta,
    Opt,
    Pending,
    PendingDecision,
    PendingTaskResult,
    TargetMeta,
    Unknown,
)
from .current_state import CurrentState
from .decisions import DecisionFile
from .plan import PlanFile
from .readiness import Readiness, ReadinessFinding
from .target_state import TargetState
from .task_results import TASK_RESULTS
from .tla_info import TlaInfo

# ruff: file-ignore[non-empty-init-module]

SCHEMA_VERSION = 1

FILE_MODELS = [TlaInfo, CurrentState, TargetState, DecisionFile, Readiness, PlanFile, *TASK_RESULTS.values()]
# What `rp-schema docs` documents: a readiness finding is evidence, not a data file, but has a fixed format too.
DOC_MODELS = [*FILE_MODELS, ReadinessFinding]

__all__ = [
    "DOC_MODELS",
    "FILE_MODELS",
    "SCHEMA_VERSION",
    "TASK_RESULTS",
    "Create",
    "CurrentState",
    "DecisionFile",
    "ExtractedMeta",
    "Maybe",
    "Meta",
    "Opt",
    "Pending",
    "PendingDecision",
    "PendingTaskResult",
    "PlanFile",
    "Readiness",
    "TargetMeta",
    "TargetState",
    "TlaInfo",
    "Unknown",
    "export_schema",
]


def export_schema() -> dict:
    """One JSON Schema document; each file type is a named entry under `$defs`."""
    _, schema = models_json_schema(
        [(m, "validation") for m in FILE_MODELS],
        title="data-model",
        description=f"Replatforming data model, schema version {SCHEMA_VERSION}.",
    )
    return schema
