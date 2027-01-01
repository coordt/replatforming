# Phase gate

One tool in `tools/` reports each stage below per layer and environment.
People run it to see whether a stage is complete.
CI doesn't run it, because CI fails on malformed data, not on unfinished work: `rp-schema check` covers the former.
Run it as `rp-schema gate [<tla>...]`: it prints each section as `pass` or `FAIL` with its failures,
and exits non-zero on any failure.
It stores nothing: every run recomputes each layer's result.
Each catalog check has a stable `id:` that names a Python function in `tools/rp-schema/rp_schema/checks.py`.
`rp-schema check` fails for a function with no catalog check.
A catalog check with no function yet fails the gate as `unimplemented`,
but does not hold back a Decision's `made` in the planner.
It reads the data files, `decisions/`, and the catalogs.
It does not hold back `target_state.yaml`: the target-state agent writes that file on every run,
with `pending_decision` for whatever is outstanding, so a target field can never block the decision it depends on.
Gate checks that need `will_migrate` or the environments read them from `answers`.
A gate check that reads `will_migrate` skips a repository until its `will_migrate` item is `decided`:
an undecided repository gets no investigation requirements and no `runtime_profile` items,
and `target_state` shows `pending_decision` for its `will_migrate`.

## Gate scope

The gate is evaluated per [layer](data-target-state.md#layers) and environment.
For example, the infrastructure layer of DEV can pass while its application layer
and every later environment stay blocked.
A layer passes in an environment when its [Decisions](#decisions-stage) and [Readiness](#readiness-stage) stages pass
and its slices are [settled](#decisions-stage) apart from `pending_task_result` values,
which only exist after migration work.
The TLA-level gate passes only when every layer has passed in every environment.
A layer's result is its completion record: when `reference/` changes, only the layers whose result changes reopen.

## Decisions stage

A Decision passes, and so is `made`, when its file validates against its catalog schema, no item is `open` or `stale`,
and its catalog `checks` pass.
Every suggestion must also validate against that schema, with absent fields allowed.
`obsolete` items are ignored.
A Decision with no items also needs every investigation and every node it requires to be `complete`;
until then the gate fails it and names what it waits on.
See [Decision status](data-decisions.md#decision-status).

`will_migrate` is the first Decision.
While any of its items is not `decided`, the gate reports it as `proposed` for the whole TLA,
and no later stage can finish.

A [slice](data-target-state.md#slices-and-fingerprints) is settled when every Decision that feeds it is `made`,
it has no empty, `unknown`, `pending_decision`, or `pending_task_result` values,
and rerunning the target-state agent changes nothing.
A slice is settled for a node when it is settled once the fields sourced from the node's own task are ignored.
Planning counts any other `pending_task_result` value as unsettled,
while [layer results](#gate-scope) and [discovery completion](#discovery-complete) ignore them.
A run applies cascades for at most 3 rounds.
If the cap is reached, the run stops, leaves the fields still changing as `pending_decision`,
and exits non-zero naming the items, so a rerun always terminates and the gate fails on those fields.
`create` passes.
Layers of a TLA can move ahead while other Decisions are `proposed`.

## Readiness stage

A check passes when, if it applies:

1. `readiness.yaml` has a result for the check,
   for each environment in `target_state.environments` if the check is environment-scoped,
   for each application repository with `will_migrate` true if it is repository-scoped,
   and for each such environment and repository pair if it is `environment_repository`-scoped.
2. No result has status `unknown`.
3. `detail` satisfies the catalog's allowed values.
   For example, `infrastructure_repo` has a `strategy` from the catalog list.

`requested` passes: the status is known, and planning adopts the outstanding request as the ticket of the check's task.
Passing this stage is not completion: a task's node is complete only when its checks are `done` or `not_needed`.
Passing this stage orders nothing.
A check decides whether its task is needed and finished, and only the tasks that `require` that task wait for it.
See [Relationship to planning](data-readiness.md#relationship-to-planning).

## Discovery complete

Discovery is complete for the TLA when:

1. Every Decision that is not `obsolete` is `made`, including `will_migrate` for every repository.
2. `target_state.yaml` has no empty, `unknown`, or `pending_decision` values,
   and every layer has passed in every environment.
   `pending_task_result` values are allowed, because they only exist after migration work.
3. Every capability evidence file `evidence/capability-<id-with-dashes>.md` has an evidence block with no `unknown`
   `applicability` or `activation` (ADR 0022, [Capability evidence](flow-discovery.md#capability-evidence)).
   A missing or malformed block is a gate failure.
4. `tla_info.cost_center` is not `unknown`.
   Add [evidence that contains it](data-tla-info.md) and run extraction again.

## Malformed input

The tool must treat a missing or malformed file, or a missing, null, scalar, or non-mapping item or check result,
as a gate failure rather than an error, and it needs a malformed-input test case.
Each gate check does the same for the values it reads, such as an absent, null, scalar,
or non-mapping `attributes_consumed`, `permissions`, `actions`, or `representable_as_role`,
and each needs its own malformed-input test case.
