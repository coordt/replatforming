# Schema versioning and migration: spec

Summary of how the data model's schema is versioned, changed and migrated.
The ADRs hold the reasoning; this page is the working reference.
On disagreement, the ADR wins.
Terms are defined in `../../GLOSSARY.md`.

## Scope

- **Versioned and migrated:** `tla_info.yaml`, `current_state.yaml`, `decisions/*.json`, `readiness.yaml`,
  `task_results/*.yaml`, `plan.yaml`.
- **Regenerated, never migrated:** `target_state.yaml` (written at the current version).
- **Untouched:** `evidence/`, `reports/`.
- **Outside the schema version:** `../../reference` files, versioned by their consuming tool (ADR 0019).
- **Assumptions:** every dataset lives in this repo; data files are written only by tools, never by hand;
  nothing outside the repo reads the schema.
- **Out of this effort:** building the migration CLI, writing the models, migrating data to a first version.

## Schema and versions (ADR 0019)

- Pydantic models are the source of truth.
  Their JSON Schema export is committed as one file, `schemas/data-model.json`, for the current version only.
  Older versions live in git history.
- `SCHEMA_VERSION` is an integer in the models package.
  Each versioned file stamps it as `meta.schema_version` (unquoted integer).
- `docs/data-*.md` explains meaning; the models define structure and win on disagreement.
- `additionalProperties: false` throughout.

| Change | Examples | Bump |
|---|---|---|
| Additive | new optional property, new enum value, sentinel added to a field, new definition or file type, title or description change | No |
| Breaking | anything else, including changes CI doesn't recognise | `SCHEMA_VERSION` + 1, with a hop, once released |
| Data | new items under `decisions/` | No |

## Migrations (ADR 0020)

- One hop per bump: `migrations/v{N}_to_v{N+1}.py` defining `migrate(file_type, doc) -> doc` on plain dicts.
  Hops never import the models.
- Per file, not per dataset: after a branch merge a dataset can hold files at different versions,
  and each hops from its own.
- No cross-file mechanism until a real cross-file change needs one.
- `uv run --project tools/rp-schema rp-schema migrate [--dataset ...]` applies hops to each file, stamps it,
  validates the result against the models, and writes a dataset only if all its files pass.
  Idempotent, no state file, forward only; git is the rollback.
  A version newer than `SCHEMA_VERSION` or a missing hop is an error.
- One shared I/O module for the runner and agents: PyYAML `safe_load`/`safe_dump(sort_keys=False)`,
  stdlib `json` with a fixed indent.

## Sentinels (ADR 0019, ADR 0020)

- `unknown`, `pending_decision`, `pending_task_result`
  and `create` are shared single-member enums composed into field types (such as `Maybe[T]` and `Pending[T]`).
- `unknown` is allowed only where the data docs say so, and is never a member of a field's own enum.
  `pending_decision` appears only in `target_state`; `create` only on `mirror_repo_url`.
- A hop never guesses.
  A real default must be written explicitly in the hop and reviewed.
- Without a default, a field a hop cannot fill becomes `unknown`
  (`tla_info`, `current_state`, `readiness`) or an `open` item (`decisions`).
- `task_results/*.yaml` and `plan.yaml` have no sentinel.
  Without a default, the new field is optional and left unset.
  - `task_results`: extraction fills it from `evidence/tasks/<task_id>/<environment>.yaml`.
    It stays unset if the evidence lacks it.
    A hop never removes an environment entry, because an absent entry means "not done yet".
  - `plan.yaml`: the planner fills the fields it owns on the nodes it recomputes.
    They stay unset on nodes it keeps as recorded: `complete` nodes, follow-ups' predecessors,
    and nodes the data no longer makes (`withdrawn`, or `waiting_on_inputs` while the planner can't tell).
    A hop never fills `ticket` or another orchestrator-owned field.
    Such a field is optional and stays unset until the orchestrator sets it, or, for `ticket`,
    until the planner copies it from a check result.
- In a file with sentinels (`tla_info`, `current_state`, `readiness`, `target_state`),
  a field introduced as required must accept its sentinel.
- Every file type under [Scope](#scope) as versioned and migrated is in ADR 0020's runner list and has a rule above.
  `target_state` has sentinels but is regenerated, so no hop writes to it.

## Agents and the gate (ADR 0020)

| File version | Agent does |
|---|---|
| Current | Proceeds |
| Older | Runs `rp-schema migrate --dataset <tla>`, commits it on its own, then proceeds; stops if it fails |
| Newer than the tooling, or not a number | Refuses |

- Agents never bump `SCHEMA_VERSION`, edit models, write hops, or edit a stamp by hand.
- After a migration, sentinels are handled as usual: the extraction agent looks for evidence,
  the gate fails stages with `unknown`.
  An agent that needs a value it cannot find stops and reports.
- The phase gate does not migrate.
  A file not at `SCHEMA_VERSION` fails the affected stage rather than erroring.

## CI and the bump PR (ADR 0019, ADR 0020)

`uv run --project tools/rp-schema rp-schema check` is the one required CI step for the schema checks:

1. **Drift:** the models' export equals `schemas/data-model.json`.
2. **Breaking change without a bump:** a non-additive difference from the base branch's export requires
   `SCHEMA_VERSION` + 1.
   This is skipped while `RELEASED` in `rp_schema/migrate/check.py` is `False`:
   an unreleased version is redefined in place.
   The schema is released when the first real TLA data is committed under `data/`; set it to `True` then.
   `check` fails while `data/` holds a versioned file and it is still `False`.
3. **Bump without a migration:** every version up to `SCHEMA_VERSION` has its hop.
4. **Data:** every versioned file is at `SCHEMA_VERSION` and valid against the models.

Hop tests are ordinary pytest tests, written only for branches no real dataset exercises.

**Bump PR:** model change, new export, hop module
(its docstring says what changed and names sentinels or defaults), any tests, and every dataset migrated.
A human merges it.
The PR-template checklist covers what CI cannot: sentinel support, explicit defaults,
the migrated-data diff read for guessed or lost values, tests for unexercised branches,
and changes in meaning that keep the same shape.

## Reference files (ADR 0019)

- `../../reference` files may carry an optional tool-owned `meta.version`.
  The runner and `rp-schema check` ignore them.
- No reference change is a schema bump.
  Fingerprints, the `target_state.yaml` rewrite and gate revalidation carry the effect;
  a human re-confirms invalid decision items.

## Prior art

`../research/schema-migration-tools.md`: no off-the-shelf tool fits;
plain Python step functions and our own runner are the closest fit.
The research assumed `ruamel.yaml` round-trip; ADR 0020 drops it because no data file is hand-edited.
