# Phase gate

One tool in `tools/` runs locally and in CI, and reports each stage below per `target_state` section. It reads the data files, `decisions/`, and the catalogs. It does not hold back `target_state.yaml`: the decision agent writes that file on every run, with `pending_decision` for whatever is outstanding, so a target field can never block the decision it depends on. Rules that need `will_migrate` or the environments read them from `decisions`, and a repository with no decided `will_migrate` counts as migrating.

## Decisions stage

A decision passes when its file validates against its catalog schema, no item is `open` or `stale`, and its catalog `rules` pass. `obsolete` items are ignored.

A `target_state` section is settled when every decision that feeds it passes, it has no empty, `unknown`, or `pending_decision` values, and rerunning the decision agent changes nothing. `create` passes. Parts of a TLA can move ahead while other decisions are open.

## Readiness stage

A check passes when, if it applies:

1. `readiness.yaml` has a result for the check, and for each environment in `target_state.environments` if the check is environment-scoped.
2. No result has status `unknown`.
3. `detail` satisfies the catalog's allowed values. For example, `infrastructure_repo` has a `strategy` from the catalog list.

`requested` passes: the status is known, and the outstanding request becomes a follow-up ticket. A check that has not passed blocks only the transformations that depend on it.

## Discovery complete

Discovery is complete for the TLA when:

1. Every decision is made.
2. `target_state.yaml` has no empty, `unknown`, or `pending_decision` values.
3. Every open question linked from `open_questions_url` is closed.

## Malformed input

The tool must treat a missing or malformed file, or a missing, null, scalar, or non-mapping item or check result, as a gate failure rather than an error, and it needs a malformed-input test case. Each rule does the same for the values it reads, such as an absent, null, scalar, or non-mapping `attributes_consumed`, `permissions`, `actions`, or `representable_as_role`, and each needs its own malformed-input test case.
