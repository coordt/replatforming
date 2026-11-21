---
status: accepted
---

# Agents migrate a dataset before working on it, in a separate commit

Supersedes ADR 0004.

Before working on a dataset, the extraction agent and the target-state agent check each versioned file's `meta.schema_version`:

- **Current:** proceed.
- **Older:** run `uv run --project tools/rp-schema rp-schema migrate --dataset <tla>`, commit the result on its own (`Migrate <tla> to schema v<N>`), then proceed. If the migration fails, stop and report it.
- **Newer than the tooling, or not a number:** refuse; the branch needs main merged or the tooling updated.

Duties stay separate. Humans change models, bump `SCHEMA_VERSION` and write hops in a bump PR (ADR 0009, ADR 0010). The runner is deterministic. Agents only invoke it, and never edit a version stamp, a model or a hop.

A migration can leave sentinels behind (ADR 0010). Agents need no new mechanism for them: the extraction agent already treats `unknown` as evidence to find, and the gate already fails a stage that has `unknown` values. An agent that needs a value it cannot find stops and reports it.

## Gate and CI

- The phase gate is read-only and does not migrate. A file not at `SCHEMA_VERSION` fails the affected stage with "run `rp-schema migrate`" instead of raising an error.
- CI's `rp-schema check` fails any PR with a file not at `SCHEMA_VERSION`, so a branch merged after a bump is migrated before it lands.
- Each dataset is judged on its own.

## Considered Options

- **Agents refuse and wait for a human to migrate (ADR 0004):** rejected; branch lag after a bump is routine and the migration is deterministic, so the human step adds delay without adding review that the separate commit doesn't already give.
- **Migration in its own stacked PR:** rejected; a separate commit is reviewable on its own without a second branch.
