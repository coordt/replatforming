---
status: accepted
consolidates: [0001, 0002, 0005, 0006, 0009]
---

# Schema and versioning

## Models are the source of truth, exported to one committed file

The Pydantic models in `tools/rp-schema` are the source of truth for the data model.
Their JSON Schema export is committed as one file for the current version, `schemas/data-model.json`.
It works like a lock file: every model change shows up as a reviewed diff of it,
and CI compares it with the base branch's copy to decide whether the change needs a bump.
Older versions live only in git history.
Nothing outside this repo reads the schema, and nothing inside it needs an old one.
When the data docs and the models disagree, the models win.

`SCHEMA_VERSION` is an integer in the models package.
Every versioned file stamps it as `meta.schema_version`, an unquoted integer.
It goes up by one for each **breaking change**, and only for those, once the schema is released.
The schema is released when the first real TLA data is committed under `data/`.
Until then, a breaking change redefines the current version in place.

## Additive and breaking changes

A change is **additive** when every file that was valid before it is still valid after it.
CI recognises only these changes as additive:

- a new optional property
- a new enum value
- a sentinel added to an existing field
- a new definition, or a new versioned file type
- a change to a title or description
- a change to a field's Origin (`x-origin`, ADR 0021)
- a free-form string map (`dict[str, str]`) replaced by a reference to a model whose properties are all plain strings,
  with no length, pattern, format or enum constraint

Anything else is **breaking**.
Once the schema is released, it needs a bump and a migration (ADR 0020).
This includes removing a sentinel from a field or swapping one sentinel for another.
The list is an allowlist on purpose.
A change CI doesn't recognise counts as breaking,
so the worst a false positive can cost is a migration that changes nothing.
A change in meaning that keeps the same shape passes CI, so the bump PR checklist has to catch it.

The string-map entry breaks the rule that "every file valid before stays valid after".
The model forbids extra keys and requires its own keys, so an old value such as `{}` can fail validation.
It is allowed only for computed fields that no versioned dataset holds yet.
It trusts the author that no committed or unmerged data holds a value the model would reject.
When in doubt, bump.

## CI

`uv run --project tools/rp-schema rp-schema check` runs every schema check, so CI has one required step for them:

1. **Drift:** the models' export equals `schemas/data-model.json`.
2. **Breaking change without a bump:** if the PR's export differs from the base branch's in a way that isn't additive,
   `SCHEMA_VERSION` must have gone up by one.
   The check is off (`RELEASED = False`) until the schema is released.
   `rp-schema check` fails when `data/` holds TLA data and `RELEASED` is still `False`.
3. **Bump without a migration:** every version up to `SCHEMA_VERSION` has its hop module.
4. **Data:** every versioned file is at `SCHEMA_VERSION` and valid against the models.
5. **Evidence:** every evidence file that `rp-schema extract` reads parses on its own.

When two branches each bump to the same version, they conflict on `SCHEMA_VERSION` and the hop file name.
The second to merge renumbers.

## Sentinels

The sentinels `unknown`, `pending_decision`, `pending_task_result` and `create` are each defined once in the models,
as a single-member string `Enum`.
Fields compose them through generic aliases: `Maybe[T] = T | Unknown` in `current_state` and `readiness`,
and `Pending[T] = T | Unknown | PendingDecision` in `target_state`.
The export therefore defines each sentinel once under `$defs`, and fields reference it through `anyOf` and `$ref`,
with no custom schema generator.

- A field accepts `unknown` only where the data docs say it does.
  Lists and records keep their structural validation.
- `unknown` is always the shared sentinel and never a member of a field's own enum, including readiness `status`.
  `none`, `absent`, `not_needed` and `other` are ordinary enum members, because they are findings.
- `pending_decision` appears only in `target_state`, and `create` appears only on `mirror_repo_url`.
- `decisions/*.json` has no value-level sentinel.
  Its equivalent is an item `status` of `open`.
- `task_results/*.yaml` and `plan.yaml` have no sentinel.
  ADR 0020 says what a hop writes there.
- In a file with sentinels (`tla_info`, `current_state`, `readiness`, `target_state`),
  a field introduced as required must accept its sentinel.
  The bump PR review checks this.
- Moving an `unknown` member out of a field's own enum and onto the shared sentinel needs no bump
  when the accepted JSON values don't change.

## Reference files are outside the schema version

Files under `reference/` are either unstructured guidance,
or structured data read by one tool or skill and changed together with it.
That coupling takes the place of formal versioning.
A reference file may carry an optional `meta.version`, a quoted string whose meaning belongs to the tool that reads it.
`meta.schema_version` is reserved for the data model.
The migration runner and `rp-schema check`'s version checks ignore `reference/`.
The PR that changes a reference file's structure also changes the tool or skill that reads it.

Most reference edits need no bump: a new decision, a changed rule, or a changed suggestion.
Datasets pick up the effect through existing mechanisms:

- Suggestion fingerprints reopen affected decision items as `stale` or `open`.
- `target_state.yaml` is regenerated from the current `reference/` on every run.
- A decision item that no longer satisfies its catalog entry fails the gate until a human confirms it again
  or changes it.
  Only migration hops ever write decision items, and they only add an item or reopen one as `open`.

**Decision item fields are the exception.**
`DecisionItem` is a typed model holding every field any catalog item can have.
A catalog entry's `schema:` only selects which of those fields apply, and the phase gate enforces that selection.
Adding an item field, or changing or removing one, therefore changes the models,
and the additive and breaking rules apply.
For example, removing `token_version` was breaking and had a hop.

## Considered Options

- **A frozen exported schema per file type per version:** this would let a hop validate its input against the old
  version.
  Rejected because the runner validates the result
  (ADR 0020), and the per-version files would be bookkeeping that nothing reads.
- **`major.minor` versions:** these would let tools accept files at an older minor version.
  Rejected because every dataset lives in this repo and agents migrate before working
  (ADR 0020), so no tool ever runs on an older version.
- **Detecting breaking changes from the data alone:** rejected because this misses a change to a field
  that no dataset uses yet, and data on unmerged branches.
- **The reference catalog under the schema version:** rejected
  because a small edit to a reference document would then bump the version for the whole repo.
- **Per-field `Literal["unknown"]` unions, or `unknown` as a member of each enum:** rejected
  because either one gives a sentinel several definitions, so migrations,
  the extraction agent and the gate can't find every sentinel from one place.
- **`unknown` on every field:** rejected because it weakens structural validation.
