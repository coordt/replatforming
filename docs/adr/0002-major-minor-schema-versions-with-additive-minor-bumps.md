---
status: superseded by ADR 0009
---

# Schema versions are `major.minor`; every schema change bumps, and minor bumps are additive

`meta.schema_version` is a quoted `major.minor` string, compared as integers (`"1.10"` is newer than `"1.9"`). Frozen schemas are never edited, so every schema change bumps the version. A minor bump is additive: old files still validate against the new schema. A major bump is breaking and needs a real migration. Tools accept any file on the current major version, validated against that file's own frozen schema, and refuse any other major version.

## Classification

- **Minor:** new optional field, new enum value, loosened constraint, new versioned file type.
- **Major:** optional field made required, field removed or renamed, type changed, enum value removed, constraint tightened.
- **No bump:** new items under `decisions/` (data, not schema).

## Rules

- Every exported schema sets `additionalProperties: false`.
- A bump is one PR containing the `SCHEMA_VERSION` change, the new frozen schema, a migration file (stamp-only for a minor bump), a changelog line, and the migration run on every dataset it can. A human merges it. CI fails if the schema changes without a bump. Agents never bump as a side effect of other work.
- A tool may require a minimum minor version because it needs a field introduced in that minor; a file below it blocks that tool.

## Considered Options

- **Plain integer, every change bumps:** simpler, but every additive change forces a real migration step and loses the signal that old files are still valid.

## Consequences

- Same-major lag between datasets is tolerated, but is a safety net: bump PRs migrate every dataset they can.
- Strict `additionalProperties` makes a new optional field a minor bump, and a file stamped with an older version cannot use it until re-stamped.
