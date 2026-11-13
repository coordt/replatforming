# Schema versioning and migration: spec

Summary of how the data model's JSON Schema is versioned, changed and migrated. The ADRs hold the reasoning; this page is the working reference. On disagreement, the ADR wins. Terms are defined in `GLOSSARY.md`.

## Scope

- **Versioned and migrated:** `tla_info.yaml`, `current_state.yaml`, `decisions/*.json`, `readiness.yaml`.
- **Regenerated, never migrated:** `target_state.yaml` (written at the tooling's latest version).
- **Untouched:** `evidence/`, `reports/`.
- **Outside the schema version:** `reference/` files, versioned by their consuming tool (ADR 0005).
- **Out of this effort:** building the migration CLI, authoring the JSON Schema, migrating data to a first version.

## Schema source (ADR 0001)

- Pydantic models are the source of truth. JSON Schema is exported from them, committed, one file per file type, version in the file name.
- Each released schema is frozen. CI fails on drift in the current schema and on any change to an older one.
- Migrations work on parsed dicts, never import the models, and validate against frozen schemas.
- `docs/data-*.md` explains meaning; the schema defines structure and wins on disagreement.

## Version scheme (ADR 0002)

- `meta.schema_version` is a quoted `major.minor` string, compared as integers (`"1.10"` > `"1.9"`). One version covers the whole data model.
- Every schema change bumps; `additionalProperties: false` throughout.

| Bump | Changes |
|---|---|
| Minor | new optional field, new enum value, loosened constraint, new file type, sentinel added to a field |
| Major | optional made required, field removed or renamed, type changed, enum value removed, constraint tightened, sentinel removed or swapped |
| None | new items under `decisions/` |

- Tools accept files on the current major, validated against the file's own frozen schema, and refuse other majors. A tool may require a minimum minor.
- Datasets may sit at different versions; no tool assumes they share one.

## Sentinels (ADR 0004, 0006)

- `unknown`, `pending_decision` and `create` are shared single-member enums composed into field types (`Maybe[T]`, `Pending[T]`) and defined once under `$defs`.
- `unknown` is allowed only where the data docs say so, and is never a member of a field's own enum. `pending_decision` appears only in `target_state`; `create` only on three repo fields.
- A migration never guesses. A value it cannot copy becomes the sentinel (an `open` item in `decisions`). A real default must be chosen explicitly in the migration and reviewed.
- A field introduced as required must accept its sentinel.

## Compatibility check (ADR 0004)

One shared check for the extraction agent, decision agent, phase gate and CI:

| Result | When |
|---|---|
| OK | same major, known version, at or above the tool's minimum minor |
| Refuse | other major, unknown version, or newer than the tooling knows |
| Blocked | same major, below the tool's minimum minor |

Agents never migrate or re-stamp. The gate fails the affected stage rather than erroring; a blocked rule counts as not passed.

## Migration mechanism (ADR 0003, 0007)

- One module per hop in `migrations/` (`v1_0_to_v1_1.py`); the hop chain is the order. A minor bump gets a stamp-only hop.
- A hop provides `migrate(file_type, doc) -> doc`, and may declare `add_field(..., populate_from=...)`, `drop_field(...)` and `migrate_dataset(files)`.
- Per hop, the runner applies: per-file `migrate`, then populates, then `migrate_dataset`, then drops, then stamps and validates every file.
- The runner owns I/O (`ruamel.yaml` round-trip so comments and key order survive; stdlib `json`), reads each file's version, and validates on entry and after every hop.
- Datasets migrate all-or-nothing in memory, idempotently, with no state file. Forward-only; git is the rollback.
- A rename of a repository is a data edit, not a migration.
- CLI: `uv run migrate generate|run|check`. `generate` diffs the frozen schema against the models and proposes a hop for human confirmation. `check --strict` fails on any lag. The tool never bumps `SCHEMA_VERSION` or exports schemas.

## Testing and release (ADR 0008)

- **Testing:** runner validation and idempotence, plus the reviewed diff of real datasets in the bump PR. Hop fixtures (`migrations/fixtures/<hop>/<case>/{in,expected}/`) are optional, for branches no real dataset hits.
- **Required CI gates:**
  1. drift
  2. immutability
  3. schema change without bump
  4. bump without migration
  5. changelog entry
  6. `migrate check` (`--strict` on bump PRs)
  7. fixture harness
- **Bump PR:** model change, frozen schema, hop module, changelog entry, fixtures if any, and every dataset migrated. A human merges it. The PR-template checklist covers sentinel support, explicit defaults, confirmed moves, a diff read for guessed or lost data, and fixtures for unexercised branches.
- **Changelog:** one hand-written `docs/schema-changelog.md`, newest first.

## Reference files (ADR 0005)

- `reference/` files may carry an optional tool-owned `meta.version`. The runner and compatibility check ignore them.
- No reference change is a schema bump. Fingerprints, the `target_state.yaml` rewrite and gate revalidation carry the effect; a human re-confirms invalid decision items.

## Prior art

`docs/research/schema-migration-tools.md`: no off-the-shelf tool fits; plain Python step functions with `ruamel.yaml` and our own runner is the closest fit.

## Follow-up work (separate efforts)

1. Build the migration CLI and runner.
2. Author the Pydantic models and export the first frozen schema.
3. Migrate existing datasets to the first version, and rename `meta.schema_version` to `meta.version` in `reference/` files (ADR 0005).
4. Update `docs/data-readiness.md`, which still says the readiness catalog is "versioned with the schema".
