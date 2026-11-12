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
