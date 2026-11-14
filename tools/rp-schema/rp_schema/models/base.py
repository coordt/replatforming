"""Shared base model and sentinels (ADR 0006).

Sentinels are single-member enums, so the export defines each once under `$defs`.
Optional fields are annotated with their plain type and default to None: an absent
key is allowed, an explicit null is not. Dump with `exclude_none=True`.
"""

from enum import Enum
from typing import TYPE_CHECKING, Annotated, TypeVar

from pydantic import BaseModel, ConfigDict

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


class Create(str, Enum):
    """The repository does not exist and must be created. Three repo fields only."""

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

    schema_version: int  # unquoted integer; strict so "1" and "1.0" are rejected

    model_config = ConfigDict(extra="forbid", strict=True)


class TargetMeta(Meta):
    """
    Stores metadata associated with a target.

    Provides a structured container for target-related metadata that may include
    fingerprint information used to identify, verify, or compare the target across
    metadata processing workflows.
    """

    fingerprints: Opt[dict[str, str]] = None
