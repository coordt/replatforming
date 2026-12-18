"""Shared base model and sentinels (ADR 0019).

Sentinels are single-member enums, so the export defines each once under `$defs`.
Optional fields are annotated with their plain type and default to None: an absent
key is allowed, an explicit null is not. Dump with `exclude_none=True`.
"""

from enum import Enum
from typing import TYPE_CHECKING, Annotated, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class Model(BaseModel):
    """Shared base model for RP Schema models."""

    model_config = ConfigDict(extra="forbid")


class Unknown(str, Enum):
    """Not found or not inspected. Allowed only where the data docs say so."""

    unknown = "unknown"


class PendingDecision(str, Enum):
    """A human choice is outstanding. Appears only in target_state."""

    pending_decision = "pending_decision"


class PendingTaskResult(str, Enum):
    """A task result has not landed yet. Appears only in target_state, on task-sourced fields."""

    pending_task_result = "pending_task_result"


class Create(str, Enum):
    """The repository does not exist and must be created. Only on `mirror_repo_url`."""

    create = "create"


if TYPE_CHECKING:
    Opt = T | None
else:
    # Runtime type is plain T: the key may be absent, an explicit null is rejected,
    # and the exported schema has no null branch. Checkers see `T | None`.
    Opt = Annotated[T, "optional"]
Maybe = T | Unknown
Pending = T | Unknown | PendingDecision


class Meta(Model):
    """Represents metadata that identifies the schema version for a model."""

    schema_version: int = Field(
        description="Integer version of the schema used to generate the file. A bare integer, not a string.",
        examples=[1],
    )  # strict so "1" and "1.0" are rejected

    model_config = ConfigDict(extra="forbid", strict=True)


class ExtractedMeta(Meta):
    """Metadata of a file the extraction agent writes, plus the evidence it used."""

    sources: Opt[dict[str, str]] = Field(
        default=None,
        description=(
            "Map of evidence path, relative to `data/<tla>/`, to the sha256 of the content the extraction used. "
            "`rp-schema extract` compares it with the evidence on disk to find what is new, changed or deleted."
        ),
        examples=[{"evidence/capability-resilience.md": "9f86d081884c7d659a2feaa0c55ad015"}],
    )


class TargetMeta(Meta):
    """
    Stores metadata associated with a target.

    Provides a structured container for target-related metadata that may include
    fingerprint information used to identify, verify, or compare the target across
    metadata processing workflows.
    """

    fingerprints: Opt[dict[str, str]] = Field(
        default=None,
        description=(
            "Map of section name to fingerprint, written by the target-state agent on every run. "
            "Sections are `infrastructure.<environment>` and `application.<environment>.<repository>`. "
            "Tickets copy these to tell a stale ticket from a current one."
        ),
        examples=[{"infrastructure.DEV": "3a91c0e2", "application.DEV.reponame1": "71d4b8fa"}],
    )
