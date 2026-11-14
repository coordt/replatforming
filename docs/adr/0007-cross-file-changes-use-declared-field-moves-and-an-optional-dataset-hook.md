---
status: superseded by ADR 0010
---

# Cross-file changes use declared field moves and an optional dataset hook

Amends ADR 0003, which left cross-file migrations open.

A repository rename is a data edit, not a migration: files still validate against the same frozen schema, so it gets no version bump and is outside this mechanism. A schema change that spans files is a migration, and a hop module may express it in two ways, alongside the per-file `migrate(file_type, doc)`.

## Declared field moves

A hop declares moves as data, and the runner executes them:

- `add_field(file_type, path, populate_from=...)` adds a field and copies its value from the named path in any versioned file of the same dataset. If the source is empty or absent, the runner writes the target's sentinel (ADR 0004), never a guess.
- `drop_field(file_type, path)` removes the old field. It is explicit: the new schema has `additionalProperties: false`, so a leftover field fails validation and a forgotten drop cannot pass silently.
- The runner applies every `populate_from` before any `drop_field` on its source. Copying a value the dataset already holds is shape work; supplying a value it does not hold is not, and gets a sentinel.
- A field added without `populate_from` gets its sentinel.

## Dataset hook

For what declarations can't express (key renames, restructures), a hop module may define `migrate_dataset(files) -> None`. It receives one dataset's versioned files (`tla_info`, `current_state`, `readiness`, each decision file) as parsed `CommentedMap`s and mutates them in place. It does no I/O, imports no Pydantic models, and never sees another dataset.

## Runner order and checks

Per hop: per-file `migrate`, then `add_field`/`populate_from`, then `migrate_dataset`, then `drop_field`; then stamp and validate every file against the hop's target schema. All of it happens in memory under the existing all-or-nothing write, so the intermediate states are never written and need no frozen schema. If a dataset's versioned files are not all at the hop's source version, the runner errors naming them, and `rp-schema check` reports the mismatch. `target_state.yaml` is outside the hook's input (regenerated).

## `generate`

`generate` diffs the latest frozen schema against the in-memory export of the current models (it still writes no schema; ADR 0003) and proposes the hop:

- An added field gives a stamp-only hop.
- A removed field or narrowed type gives a per-file stub.
- A field removed from one file type and added to another with a compatible type gives an `add_field(..., populate_from=...)` and `drop_field` pair marked for human confirmation.
- A rename within one file is reported as an ambiguous add plus remove.

`--minor`/`--major` stay as overrides. A human always edits and confirms the proposal.

## Fixtures

A hop using `populate_from` or `migrate_dataset` has fixtures laid out as whole datasets (`in/`, `expected/`). `run` and `check` gain no flags.

## Considered Options

- **Forbid cross-file changes (expand-then-contract across bumps):** rejected; one logical change would take several released versions, with intermediate states nobody uses.
- **Replace the per-file signature with a dataset-level one:** rejected; it would rewrite every hop and fixture for a minority of changes.
- **Three bumps (add, copy, drop):** rejected; datasets migrate all-or-nothing, so the middle state is never persisted.

## Consequences

- Most moves are reviewable data, not code; the hook is the escape hatch.
- `generate` can propose but never silently perform a move.
