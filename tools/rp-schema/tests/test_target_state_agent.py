"""Seams: `rp-schema target-state <tla> [--check]`, `planner.slices`, and the TargetState models (#216)."""

from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from rp_schema.lineage import holder, walk
from rp_schema.lineage_report import lineage_report
from rp_schema.models import CurrentState, TargetState, TlaInfo

REFERENCE = Path(__file__).parents[3] / "reference"


def test_every_decision_sourced_leaf_accepts_pending_decision():
    """A leaf whose Lineage map row waits on a decision can hold `pending_decision` (discriminators aside)."""
    waits = {r["path"] for r in lineage_report(TargetState, CurrentState, TlaInfo, REFERENCE)["rows"] if r["waits"]}
    refused = []
    for row in walk(TargetState).rows:
        cls, name = holder(row) or row.fields[-1]
        if row.path not in waits or name == "kind":  # `kind` picks the record type; the record is pending instead
            continue
        try:
            TypeAdapter(cls.model_fields[name].annotation).validate_python("pending_decision")
        except ValidationError:
            refused.append(f"{cls.__name__}.{name}")
    assert sorted(set(refused)) == []
