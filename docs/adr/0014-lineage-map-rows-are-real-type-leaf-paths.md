---
status: accepted
---

# Lineage map rows are real-type leaf paths

ADR 0012 gives the Lineage map one row per model leaf path, but no document said what a leaf is or how its path is written. A row is a leaf of the field's **real type**: the type left after removing every sentinel member (`Unknown`, `PendingDecision`, `Create`, a `Literal` sentinel such as `pending_evidence`) and the `Opt` wrapper. A sentinel is a state of the field, not a path, so it never makes a row.

- **Path syntax.** `.` separates fields, `*` stands for a map key, `[*]` for a list item, and `[kind=<value>]` for one branch of a discriminated union, using the union's discriminator field and one of its literal values. For example, `networks.*[kind=azure].name` and `networks.*[kind=ckp_cluster].name` are two rows. Each union class carries `x-origin` on its own fields. Derived paths use the same syntax, so a Derived entry can name one branch.
- **Dict fields.** A dict field is any field whose real type is a `dict`. Its `x-keys` has one entry per dict level, outermost first, as in ADR 0013's environments × migrating repositories. A dict whose keys are a fixed, documented set is a model finding: it becomes a model.
- **`meta` is outside lineage.** The tooling sets `meta.schema_version`, and `meta.fingerprints` hashes whole sections. Neither has a field-level path from current state or decisions, so `meta` makes no rows and carries no `x-origin`.
- **Rule paths don't change.** `[kind=…]` is only for target paths. Rule paths keep the `.`, `[*]` and `{name}` syntax of ADR 0013.

## Considered Options

- **Class names as the union segment (`[AzureNetwork]`):** rejected because a reader of the data knows `kind`, not the Python class.
- **One row per union path, with Origins on each class:** rejected because the Origins of the different branches then share one row, and a Derived path can't name one branch.
- **Giving `meta` an Origin (Direct from the dataset's `meta`, or a tooling Rule):** rejected. Neither points at anything a person decides or the evidence records.

## Consequences

- `rp-schema check` checks that a `[kind=…]` value in a Derived path is one of the union's discriminator values.
- The first-pass inventory's 135 leaf paths become 133 rows once `meta.schema_version` and `meta.fingerprints` are dropped. That is arithmetic, not a walk. The walker over the real models gives more (141 at the time of writing: the network kinds are 15 rows, not 9, and later model findings add rows). The walker's count is the row count, and tests derive it from `walk(TargetState)`.
- The check and the explorer walk the models with the same path walker.
