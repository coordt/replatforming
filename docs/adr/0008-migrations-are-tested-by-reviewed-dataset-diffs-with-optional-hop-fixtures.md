---
status: superseded by ADR 0010
---

# Migrations are tested by the runner's checks and reviewed dataset diffs, with optional hop fixtures

Amends ADR 0007, which required whole-dataset fixtures for hops using `populate_from` or `migrate_dataset`.

A hop is tested by what the runner already does (validate on entry and after every hop, idempotent re-runs; ADR 0003) and by the bump PR itself, which migrates the real datasets (ADR 0002) so reviewers read the before/after diff. Schema validation alone cannot catch a wrong `populate_from` source, a value lost in a drop, or a guess where a sentinel belonged, and the diff review covers those. A **hop fixture** is written only for a branch of the hop that no real dataset exercises, usually a populate whose source is missing, so a sentinel is written (ADR 0004).

## Fixtures

- Layout: `migrations/fixtures/<hop>/<case>/{in,expected}/`, each holding a dataset-shaped tree. A hop has none, one or several cases.
- One parametrized pytest runs every case that exists and checks: `in/` is valid at the source schema; the hop turns `in/` into `expected/` (parsed content and key order, not comments); `expected/` is valid at the target schema; running the hop on `expected/` changes nothing.
- Fixtures are hand-written and minimal. `run` and `check` gain no flags. CI does not require a fixture for any hop.

## CI gates

All run through `uv run` and are required:

1. **Drift (ADR 0001):** regenerating the current schema produces no diff.
2. **Immutability (ADR 0001):** no older frozen schema file changed.
3. **Schema change without bump:** the models' in-memory export differs from the latest frozen schema while `SCHEMA_VERSION` is unchanged.
4. **Bump without migration:** `SCHEMA_VERSION` changed but the hop module or frozen schema is missing.
5. **Changelog entry** exists for `SCHEMA_VERSION`.
6. **`rp-schema check`**, which is `--strict` when `SCHEMA_VERSION` changes (ADR 0003).
7. **The fixture harness**, which passes when no fixtures exist.

Gates 3 and 4 are subchecks of `rp-schema check`, so there is one entry point.

## Bump PR

One PR holds the model change, the new frozen schema, the hop module, the changelog entry, any fixtures, and the migrated datasets. `.github/pull_request_template.md` carries a "Schema bump" section that the author deletes on other PRs. Its checklist covers what CI cannot:

- Every new field a tool relies on has sentinel support in the schema (ADR 0004).
- No migration-supplied default is unreviewed or unexplained.
- Every `populate_from`/`drop_field` pair that `generate` proposed was confirmed or edited by hand (ADR 0007).
- The migrated-dataset diff was read for guessed values and lost data.
- Every branch of the hop that no real dataset exercises has a fixture.

## Changelog

One hand-written `docs/schema-changelog.md`, newest first, one entry per version: version, date, minor or major, a one-line summary, field-level changes (added, removed, moved, narrowed), and a "Review notes" line for sentinels or defaults. CI checks that an entry for `SCHEMA_VERSION` exists, not its content.

## Considered Options

- **Required fixtures for every hop:** rejected as too heavy; the migrated real datasets in the same PR already give a reviewed before/after pair.
- **Schema validation only, no fixtures:** rejected; no automated coverage would exist for a branch real data never hits, such as the missing-source sentinel.
- **Changelog generated from hop-module docstrings:** rejected; it adds a generator and a second place to edit.

## Consequences

- Most hops carry no test files; the reviewer checklist is what asks whether an unexercised branch needs one.
- Older hops are tested only by their fixtures, if any, because the real datasets they migrated have moved on.
