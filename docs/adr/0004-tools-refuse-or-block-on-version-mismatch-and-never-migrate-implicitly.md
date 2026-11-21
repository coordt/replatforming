---
status: superseded by ADR 0011
---

# Tools refuse or block on version mismatch and never migrate implicitly; migrations write sentinels, not guesses

The extraction agent, target-state agent, phase gate and CI all classify each file with one shared compatibility check before any work:

- **OK:** same major, known version, at or above the tool's minimum minor.
- **Refuse:** another major, an unknown version, or a version newer than the tooling knows. The message says to run `rp-schema migrate` or update the tooling.
- **Blocked:** same major but below the tool's minimum minor. The message names the minor needed.

Agents never migrate and never change `schema_version`. A migration is a human-merged bump PR (ADR 0002, ADR 0003).

## Missing data

A migration fixes shape; it cannot supply a value. When a migration adds a field a tool needs (a new required field in a major bump, or a new optional field in a minor bump), it writes the file type's sentinel: `unknown` in `current_state` and `readiness`, `pending_decision` in `target_state`, an `open` item in `decisions`. It never guesses. Leaving the field absent would look like "optional and doesn't apply". A real default is allowed only when the author of the bump PR chooses it explicitly in the migration, where a human reviews it. A field introduced as required must accept its sentinel in the schema; reviewers reject the bump PR if it can't.

The extraction agent and the phase gate need no new mechanism. The agent already treats `unknown` as evidence to find, and the gate already fails a stage that has `unknown` values. A migrated dataset therefore reopens exactly the fields the schema change added, and a value whose evidence can't be found stays `unknown` and keeps blocking.

## CI and the gate

- CI runs `rp-schema check` on every PR, validating each file against its own declared frozen schema. Same-major lag is a warning. A PR that changes `SCHEMA_VERSION` also runs `rp-schema check --strict`.
- The gate's result does not depend on the dataset's version beyond the compatibility check. It fails the affected stage instead of raising an error. A rule needing a newer minor than the file has reports "blocked: needs schema >= X", which counts as not passed.
- `target_state.yaml` is regenerated at the tooling's latest version, so a dataset may have a newer `target_state.yaml` than its `current_state.yaml` within the same major.
- Each dataset is judged on its own; nothing assumes all datasets share a version.

## Considered Options

- **Agents auto-migrate or warn and carry on:** convenient, but a silent schema change or a missing field the tool depends on corrupts results without anyone noticing.
- **Migrations fill defaults:** removes follow-up work, but the tool would be assuming values that matter to it.

## Consequences

- Every new field a tool relies on shows up as a sentinel the existing agent and gate already handle.
- Bump PR review has to check sentinel support in the schema and any explicit defaults.
