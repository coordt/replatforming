# Replatforming

Per-application (TLA) data files that record discovery, decisions, and readiness for moving applications to a new platform.

## Language

**Schema version**:
The quoted string in a data file's `meta.schema_version` naming the version of the schema it conforms to.
_Avoid_: Format version, data version

**Frozen schema**:
The schema of a released schema version, kept unchanged so files at that version can still be validated.
_Avoid_: Legacy schema, archived schema

**Migration**:
A forward-only step that rewrites a data file from one schema version to the next.
_Avoid_: Upgrade, conversion

**Minor version**:
A schema version change that is additive: files at earlier minor versions of the same major version remain valid.
_Avoid_: Patch, compatible change

**Major version**:
A schema version change that is breaking: files at an earlier major version must be migrated before tools accept them.
_Avoid_: Breaking release

**Dataset migration**:
A migration step that rewrites more than one file of a dataset at once.
_Avoid_: Cross-file upgrade, bulk migration

**Populate**:
Copying a value a dataset already holds into a newly added field during a migration. A missing source yields a sentinel, not a guess.
_Avoid_: Backfill, default

**Sentinel**:
A reserved value (`unknown`, `pending_decision`, `create`) that stands in for a value a tool needs but the data does not yet hold. It is never a finding such as `none` or `absent`.
_Avoid_: Placeholder, null, default

**Reference file**:
A file under `reference/` that guides or configures one tool or skill. It is not versioned by the schema version.
_Avoid_: Catalog file, config file

**Hop fixture**:
A worked example of one migration: a small dataset at the source schema version paired with the dataset it must become at the target version. It is optional, written only for a branch of the hop that no real dataset exercises.
_Avoid_: Test data, sample data, golden file
