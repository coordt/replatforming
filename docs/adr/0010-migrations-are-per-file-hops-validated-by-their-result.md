---
status: accepted
---

# Migrations are per-file hops, validated by their result

Supersedes ADR 0003, ADR 0007 and ADR 0008.

Each bump (ADR 0009) has one hop module, `migrations/v{N}_to_v{N+1}.py`, defining `migrate(file_type, doc) -> doc` over one parsed file. It may return a file type it doesn't change as is. Hops work on plain dicts and never import the Pydantic models, which describe only the current version.

The unit is one file, not one dataset, because a dataset can be mixed. A branch that edited a dataset before a bump merged keeps its old-version files after merging main, next to files main already migrated. Each file carries its own `meta.schema_version` and hops from there.

## Runner

`uv run --project tools/rp-schema rp-schema migrate [--dataset ...]`:

- Finds the versioned files of each dataset: `tla_info.yaml`, `current_state.yaml`, `readiness.yaml` and `decisions/*.json`. `target_state.yaml` is regenerated at the current version, not migrated; `evidence/` and `reports/` are untouched; `reference/` is outside the schema version (ADR 0005).
- For each file, applies the hops from its version to `SCHEMA_VERSION` in order, then stamps it. A version newer than `SCHEMA_VERSION`, or a missing hop, is an error.
- Validates every result against the models. A dataset is written only if all of its files pass, so a failure leaves it as it was.
- Skips files already current, so re-running changes nothing. There is no state file; forward only, git is the rollback.

All reads and writes go through one shared I/O module, also used by agents: PyYAML `safe_load` and `safe_dump(sort_keys=False)`, stdlib `json` with a fixed indent. Data files are never edited by hand, so there are no comments to preserve, and one dump format keeps migration diffs to real changes.

## Missing data

A hop fixes shape; it cannot supply a value. When it adds a field it cannot fill from the same file, it writes the sentinel: `unknown` in `tla_info`, `current_state` and `readiness`. In `decisions` it adds or reopens an item with status `open`. It never guesses. A real default is allowed only when the bump PR's author writes it in the hop, where it is reviewed. A field introduced as required must accept its sentinel (ADR 0006).

## Testing and review

The bump PR holds the model change, the new export, the hop module and every dataset migrated, and a human merges it. Reviewers read the migrated-data diff for guessed values and lost data. A hop branch no real dataset exercises, typically the sentinel path, gets an ordinary pytest test. The hop's docstring says what changed and names any sentinels or defaults; `migrations/` is the changelog. The PR template's bump checklist covers what CI cannot: sentinel support, explicit defaults, the diff read, tests for unexercised branches, and changes in meaning that keep the shape (ADR 0009).

## Considered Options

- **Declared cross-file field moves and a dataset hook (ADR 0007):** rejected for now. No cross-file change is planned, and a dataset-level hop errors on the mixed datasets that branch merges produce. Add a mechanism when a real cross-file change needs one.
- **Schema-diff `generate` command:** rejected; a human writes and confirms every hop anyway, so copying the previous hop is enough.
- **`ruamel.yaml` round-trip:** rejected; it preserves comments and formatting that no hand-edited file has.
- **Fixture directory convention and a separate changelog (ADR 0008):** rejected; a plain test and the hop docstring cover the same ground without a layout or a CI gate of their own.

## Consequences

- A change that moves a value between files must, for now, be split across bumps or handled by hand in the bump PR.
- Every bump has a hop with real work, since additive changes don't bump.
