---
status: accepted
consolidates: [0003, 0004, 0007, 0008, 0010, 0011]
---

# Migrations

## Per-file hops

Each bump (ADR 0019) has one hop module, `migrations/v{N}_to_v{N+1}.py`,
which defines `migrate(file_type, doc) -> doc` over one parsed file.
A hop may return a file type it doesn't change as it is.
Hops work on plain dicts and never import the Pydantic models, because the models describe only the current version.

The unit is one file rather than one dataset, because a dataset can be mixed.
Suppose a branch edited a dataset before a bump merged.
After merging main, its old-version files sit next to files that main already migrated.
Each file carries its own `meta.schema_version` and hops from there.

A change that moves a value between files must be split across bumps, or handled by hand in the bump PR.
Add a cross-file mechanism only when a real change needs one.

## Runner

`uv run --project tools/rp-schema rp-schema migrate [--dataset ...]`:

- Migrates each dataset's versioned files: `tla_info.yaml`, `current_state.yaml`, `readiness.yaml`, `decisions/*.json`,
  `task_results/*.yaml` and `plan.yaml`.
  `plan.yaml` is migrated rather than regenerated, because it holds state that regeneration can't recover: tickets,
  frozen fingerprints and `withdrawn` nodes (ADR 0023).
  `target_state.yaml` is regenerated at the current version instead of migrated.
  `evidence/` and `reports/` are left untouched, and `reference/` is outside the schema version.
- Applies each file's hops in order, from its version up to `SCHEMA_VERSION`, then stamps the file.
  A version newer than `SCHEMA_VERSION`, or a missing hop, is an error.
- Validates every result against the models.
  A dataset is written only if all of its files pass, so a failure leaves it as it was.
- Skips files that are already current, so running it again changes nothing.
  There is no state file.
  Migrations only go forward, and git is the rollback.

All reads and writes go through one shared I/O module, which agents use too.
It uses PyYAML `safe_load` and `safe_dump(sort_keys=False)`, and stdlib `json` with a fixed indent.
Nobody edits data files by hand, so there are no comments to preserve,
and a single dump format keeps migration diffs down to real changes.

## Missing data

A hop fixes shape.
It can't supply a value.
A hop never guesses.
A real default is allowed only when the bump PR's author writes it into the hop, where it gets reviewed.

When a hop adds a field it can't fill from the same file, and writes no default, it writes the sentinel:
`unknown` in `tla_info`, `current_state` and `readiness`.
In `decisions` it adds an item, or reopens one, with status `open`.

`task_results/*.yaml` and `plan.yaml` have no sentinel, and none is added.
There the hop writes a real default, or the field is added as optional and left unset.
The tool that owns the file fills it later, where it can:

- **`task_results/*.yaml`:** extraction re-derives the value from `evidence/tasks/<task_id>/<environment>.yaml`,
  which migration leaves untouched.
  If the evidence doesn't hold the value, the field stays unset.
  A hop never removes an environment entry to stand for missing data: an absent entry means "not done yet",
  so the task would run again.
- **`plan.yaml`:** on its next run, the planner fills the fields it owns on the nodes it recomputes.
  It runs after every data change, and CI fails while the committed plan is out of date (ADR 0023).
  On a node it keeps as recorded, the field stays unset: a `complete` node, a follow-up's predecessor,
  or a node the data no longer makes (`withdrawn`, or `waiting_on_inputs` while the planner can't tell).
  A hop never fills `ticket`, or any other field the orchestrator owns.
  Such a field is optional and stays unset until the orchestrator sets it, or, for `ticket`,
  until the planner copies it from a check result (ADR 0023).

## Bump PR

The bump PR holds the model change, the new export, the hop module and every dataset migrated, and a human merges it.
Reviewers read the migrated-data diff for guessed values and lost data.
A hop branch that no real dataset exercises, typically the sentinel path, gets an ordinary pytest test.
The hop's docstring says what changed and names any sentinels or defaults it writes,
so `migrations/` serves as the changelog.
The PR template's bump checklist covers what CI can't check: sentinel support, explicit defaults, the diff read,
tests for unexercised branches, and changes in meaning that keep the same shape.

## Agents migrate before working

Before working on a dataset, the extraction agent
and the target-state agent check each versioned file's `meta.schema_version`:

- **Current:** proceed.
- **Older:** run `rp-schema migrate --dataset <tla>`, commit the result on its own as `Migrate <tla> to schema v<N>`,
  then proceed.
  If the migration fails, stop and report it.
- **Newer than the tooling, or not a number:** refuse.
  The branch needs main merged, or the tooling needs updating.

Humans change the models, bump `SCHEMA_VERSION` and write hops.
Agents only invoke the runner, and they never edit a version stamp, a model or a hop.
Sentinels left behind by a migration need nothing new: extraction already treats `unknown` as evidence to find,
and the gate already fails a stage that has `unknown` values.

The phase gate is read-only and never migrates.
A file not at `SCHEMA_VERSION` fails the affected stage with the message "run `rp-schema migrate`".
CI's `rp-schema check` fails any PR containing such a file.
Each dataset is judged on its own.

## Considered Options

- **Tools refuse on a version mismatch and wait for a human to migrate:** rejected.
  Branches routinely lag after a bump, and the migration is deterministic.
  The separate commit already gives the review a human step would add.
- **Dataset-level hops with declared cross-file field moves:** rejected
  because a dataset-level hop fails on the mixed datasets that branch merges produce,
  and no cross-file change is planned.
- **A schema-diff `generate` command:** rejected because a human writes and confirms every hop anyway.
- **`ruamel.yaml` round-trip:** rejected because no file is edited by hand,
  so there are no comments or formatting to preserve.
- **A fixture directory convention and a separate changelog:** rejected because a plain test
  and the hop docstring cover the same ground.
- **Migration in its own stacked PR:** rejected
  because a separate commit can be reviewed on its own without a second branch.
