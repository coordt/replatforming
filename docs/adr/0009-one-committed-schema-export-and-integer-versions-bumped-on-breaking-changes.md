---
status: accepted
---

# One committed schema export, and integer versions bumped only on breaking changes

Supersedes ADR 0001 and ADR 0002.

Pydantic models are the source of truth for the data model. Their JSON Schema export is committed as one file for the current version, `schemas/data-model.json`, which works like a lock file: every model change shows up as a reviewed diff of it, and CI compares it with the base branch's copy to decide whether the change needs a version bump. Older versions live in git history; there are no per-version frozen files, because nothing outside this repo reads the schema and nothing inside it needs an old one.

`SCHEMA_VERSION` is an integer in the models package, and every versioned file stamps it as `meta.schema_version` (an unquoted integer). It increases by one for each **breaking change**, and only then.

## Additive and breaking changes

A schema change is **additive** when every file valid before the change is still valid after it. CI recognises only these as additive:

- a new optional property
- a new enum value
- a sentinel added to an existing field (ADR 0006)
- a new definition or a new versioned file type
- a change to a title or description
- a change to a field's Origin (`x-origin`, ADR 0012)
- a free-form string map (`dict[str, str]`) replaced by a reference to a model whose properties are all plain strings (no length, pattern, format or enum constraint)

The last entry was added for issue #54, which turned `token_contract.by_environment` from `dict[str, dict[str, str]]` into `dict[str, EnvironmentToken]`. It is not additive by the definition above: the model forbids extra keys and requires its own, so a value the old schema accepted (`{}`, or a key the model lacks) can fail the new one. A schema-only check cannot see which files hold such values, and no sound schema-only rule separates the two cases. The entry is allowed anyway because the field is a computed output that no versioned dataset yet holds, and it is as narrow as that reasoning allows: the old shape must be exactly a map of strings, and the new properties must all be unconstrained strings, so a changed value type or an added constraint stays breaking.

Anything else is **breaking** and needs a bump and a migration (ADR 0010). The list is an allowlist on purpose: a change CI doesn't recognise counts as breaking, so the worst case of a false positive is a migration that changes nothing. New items under `decisions/` are data, not schema.

## CI

`uv run --project tools/rp-schema rp-schema check` holds every check, so there is one required CI step:

1. **Drift:** the models' export equals `schemas/data-model.json`.
2. **Breaking change without a bump:** comparing the PR's export with the base branch's, a non-additive difference requires `SCHEMA_VERSION` to have gone up by one.
3. **Bump without a migration:** every version up to `SCHEMA_VERSION` has its hop module.
4. **Data:** every versioned file is at `SCHEMA_VERSION` and valid against the models.

## Considered Options

- **Frozen exported schema per file type per version (ADR 0001):** lets a migration validate its input against the old version. Rejected because the runner validates the result (ADR 0010), which catches a corrupt input at the end instead of the start, and the files would be bookkeeping nothing else reads.
- **Detect breaking changes from the data alone:** validate every dataset against the new models and bump only if one fails. Rejected because it misses a change to a field no dataset uses yet, and data on an unmerged branch that the change would break.
- **`major.minor` versions (ADR 0002):** let tools accept files at an older minor. Rejected because every dataset lives in this repo and agents migrate before working (ADR 0011), so no tool ever runs on an older version, and every minor bump still needed a stamp-only migration.

## Consequences

- An additive change needs no bump, no migration and no data change; the export diff is its only trace.
- A change in meaning that keeps the same shape passes CI. The bump PR checklist, not CI, has to catch it.
- The string-map-to-model entry trusts the author that no committed or unmerged data holds a value the model rejects. CI catches only committed data (check 4); data on another branch, or a key the model lacks, surfaces there later. It is a deliberate exception to "every file valid before is valid after", so use it only for fields with no data, and bump when in doubt.
- Two branches that each bump to the same version conflict on `SCHEMA_VERSION` and the hop file name; the second to merge renumbers.
- ADR 0006's classification of sentinel changes now reads: adding a sentinel is additive, removing or swapping one is breaking.
