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

**Lineage map**:
The record of how every target-state field gets its value, one row per field, grouped for human reading.
_Avoid_: Data flow map, field mapping, traceability matrix

**Origin**:
Where a target-state field's value comes from: Direct (a current-state or TLA info path), Decision (a named decision item), Rule (a rule in `reference/`), or Derived (other target-state fields).
_Avoid_: Source, provenance, lineage

**Rule**:
A definition in a `reference/` data file that computes or looks up a target-state value from its inputs, such as the on-prem network table or the capability rules. Prose guidance, and a file that only suggests a decision's answer, are not Rules.
_Avoid_: Policy, mapping

**Capability**:
What a repository's code does, not the library that does it, named by an id from the capability catalog. In the target state it is kept, retired, replaced, or new.
_Avoid_: Feature, function

**Current state**:
What discovery finds as it is now, including infrastructure already deployed for the move.
_Avoid_: Before state, source state

**Gap**:
A target-state field with no defined Origin. A field waiting on an undecided decision is not a Gap.
_Avoid_: Missing mapping, orphan field

**Blocked field**:
A target-state field whose Origin is Derived, directly or through other Derived fields, from a Gap. It has an Origin, so it is not itself a Gap, but it can't be filled until the Gap is closed.
_Avoid_: Transitive Gap, derived Gap
