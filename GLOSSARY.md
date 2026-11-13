# Replatforming

Per-application (TLA) data files that record discovery, decisions, and readiness for moving applications to a new platform.

## Language

**Schema version**:
The number in a data file's `meta.schema_version` naming the version of the schema it conforms to. It goes up by one with each breaking change.
_Avoid_: Format version, data version

**Migration**:
A forward-only step that rewrites a data file from one schema version to the next.
_Avoid_: Upgrade, conversion

**Additive change**:
A schema change after which every previously valid data file is still valid. It needs no new schema version.
_Avoid_: Minor version, compatible change

**Breaking change**:
Any schema change that is not additive. It needs a new schema version and a migration.
_Avoid_: Major version, breaking release

**Sentinel**:
A reserved value (`unknown`, `pending_decision`, `create`) that stands in for a value a tool needs but the data does not yet hold. It is never a finding such as `none` or `absent`.
_Avoid_: Placeholder, null, default

**Reference file**:
A file under `reference/` that guides or configures one tool or skill. It is not versioned by the schema version.
_Avoid_: Catalog file, config file
