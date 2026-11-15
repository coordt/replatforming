---
status: accepted (shape decided by ADR 0013, rows by ADR 0014)
---

# Field Origins are `x-origin` model metadata, and changing one is additive

Each `TargetState` field's Origin is recorded on its Pydantic field as `json_schema_extra={"x-origin": ...}`, and the Lineage map is generated from the models. The Lineage map has one row per model leaf path, so the Origin belongs next to the field: a new field and its Origin appear in the same diff, and renames and field moves carry the Origin with them. The `x-` prefix marks an extension keyword that no validator acts on.

`x-origin` is exported into `schemas/data-model.json`, so Origin changes are reviewed through its diff. An Origin describes where a value comes from, not the shape of the value, so no change to it can invalidate a data file. `rp-schema check` therefore ignores it the way it ignores `title` and `description`, and ADR 0009's additive allowlist gains "a change to a field's Origin". Version 1 is redefined in place to add the Origins, with no bump.

## Considered Options

- **`reference/lineage.yaml` keyed by field path:** outside the schema version (ADR 0005), and paths under shared sub-models are explicit. Rejected because it is a second, path-keyed copy of the models' structure that goes stale on every rename or move.
- **Hand-written Markdown table:** rejected because nothing can check it.

## Consequences

- A sub-model shared by several parents (`Autoscaling`, `Consumer`, `Destination`) gets its Origin on each parent's field, which applies to every path under it. A field on the shared class carries its own `x-origin` only when every parent agrees.
- The Origin is recorded once. Origin sentences ("From the `ckp_cluster` decision.") come out of field descriptions, and `docs/data-target-state.md` links to the Lineage map instead of stating Origins, once its disagreements with the models are settled.
- A change to the decision catalog that renames a decision or item also needs a model edit to its `x-origin`.
- The shape of the `x-origin` value is decided in ADR 0013.
- What counts as a leaf path, and how it is written, is decided in ADR 0014.
