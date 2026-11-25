# Plan

`data/<tla>/plan.yaml` is the DAG of task nodes, their edges and their statuses.
The planner generates it and nobody edits it by hand.
This page owns the file: its shape, what each status means, and who writes which field.
How the planner decides which nodes and edges exist, and when it runs,
is in [Planning and orchestration](flow-planning.md) and ADR 0023.

## File

`plan.yaml` has the standard meta section and `nodes`, a list of nodes.
Its model is `PlanFile` in `rp-schema` (`rp_schema/models/plan.py`),
and the file is migrated like the other versioned files.
The plan is generated, so no field takes the `unknown` or `pending_*` sentinels.

```yaml
meta:
  schema_version: 1
nodes:
  - task_id: migrate_secrets
    environment: DEV
    status: complete
    ticket: https://github.com/example/replatforming/issues/41
  - task_id: app_deploy_ckp
    environment: DEV
    repository: repo1
    status: planned
    requires:
      - node: {task_id: migrate_secrets, environment: DEV}
        kind: requires
        when: consumes_secret
    fingerprints:
      application.DEV.repo1: 71d4b8fa
```

<!-- rp-schema:fields PlanFile -->
<!-- rumdl-disable MD013 -->
<a id="planfile"></a>

- **meta:** Standard metadata section carrying the schema version. See `Meta`.
- **nodes:** Every node, including `withdrawn` ones: the plan never deletes a node. See [`Node`](data-plan.md#node).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

## Nodes

A node is one unit of planned work and has at most one ticket.
Its **key** is its `task_id`, its `environment` and `repository` where its task's scope has them, and `n`,
the follow-up number.
`n` is an integer, 0 or more, and defaults to 0 for the original node.
A [follow-up](flow-planning.md#the-plan-never-forgets) has the next `n` of the same task, environment and repository.
No two nodes have the same key.

A node also has a status, a ticket, edges and fingerprints.
See [Status](#status), [Tickets](#tickets) and [Edges](#edges).
Fingerprint slice names follow [Slices and fingerprints](data-target-state.md#slices-and-fingerprints).
See [The plan never forgets](flow-planning.md#the-plan-never-forgets).

<!-- rp-schema:fields NodeKey -->
<!-- rumdl-disable MD013 -->
<a id="nodekey"></a>

- **task_id:** Task id from `reference/tasks.yaml`, or a decision task.
- **environment:** Environment the node covers, for an `environment` or `environment_repository` scoped task. Optional.
- **repository:** Repository the node covers, for a `repository` or `environment_repository` scoped task. Optional.
- **n:** Follow-up number: 0 for the first node, then one more for each follow-up.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Node -->
<!-- rumdl-disable MD013 -->
<a id="node"></a>

- **task_id:** Task id from `reference/tasks.yaml`, or a decision task.
- **environment:** Environment the node covers, for an `environment` or `environment_repository` scoped task. Optional.
- **repository:** Repository the node covers, for a `repository` or `environment_repository` scoped task. Optional.
- **n:** Follow-up number: 0 for the first node, then one more for each follow-up.
- **status:** Where the node stands. Blocked is not stored: it follows from the edges. One of `waiting_on_inputs`, `planned`, `complete`, `withdrawn`.
- **ticket:** URL of the node's ticket. Written once by the orchestrator, or copied from a `requested` check result. Optional.
- **requires:** The nodes this node waits on. See [`Edge`](data-plan.md#edge).
- **fingerprints:** Map of slice name to hash for the slices of `target_state.yaml` the node reads, which come from the task's `reads`. Tracks the current values until the node is complete, then freezes. Excludes the fields sourced from the node's own task id.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

## Edges

An edge is one entry in a node's `requires`: `{node, kind, when?}`.

The `requires` kind is described in [Ordering the work](flow-planning.md#ordering-the-work),
and the `same_repository` kind in [transformation chains](flow-planning.md#transformation-chains).

<!-- rp-schema:fields Edge -->
<!-- rumdl-disable MD013 -->
<a id="edge"></a>

- **node:** Key of the required node, in the same shape as a node's key. It must be a node in the same file, and not the node itself. See [`NodeKey`](data-plan.md#nodekey).
- **kind:** What produced the edge. `requires` is a `requires` declared in `reference/tasks.yaml`; `environments_in_order` is the task's node for the previous environment; `same_repository` is the previous transformation in a transformation chain; `follow_up` is a follow-up waiting on its predecessor. One of `requires`, `environments_in_order`, `same_repository`, `follow_up`.
- **when:** Edge condition of a conditional `requires`. Only a `requires` edge may have one. The set is the same one the task catalog's `requires` uses. One of `consumes_secret`, `consumes_app_config_key`. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

The edges form a DAG: a cycle is an error, and the error names every node in it.

## Status

The planner decides a node's status from data alone, taking the first rule that matches (ADR 0023):

1. The task trigger is false: `withdrawn`.
2. The task trigger can't be evaluated yet because it reads a `pending_decision` or `unknown` input:
   `waiting_on_inputs`.
3. Every readiness check is `done` or `not_needed`, or, for a decision task, the Decision is `made`: `complete`.
   A node can be `complete` with no ticket, such as an Isolation Zone another team built.
4. Some check is `unknown`, or a slice the node reads isn't [settled](data-target-state.md#slices-and-fingerprints)
   for it: `waiting_on_inputs`.
5. Otherwise, where some check is `not_started` or `requested`: `planned`.

How task triggers and gate checks are evaluated is in [The task catalog](flow-planning.md#the-task-catalog)
and [Readiness and completion](flow-planning.md#readiness-and-completion).

Whether a `planned` node is blocked follows from its edges and the status of the nodes it requires, so it is not stored.
The planner never reads ticket state and never queries the ticketing system,
so the plan is a function of the repository's data.

## Tickets

The planner owns every field except `ticket`.

- The orchestrator (Ariad) sets a node's `ticket` once with `rp-schema ticket set <tla> <node> <url>`,
  when it creates the ticket for a `planned` node that has none.
  `ticket set` changes nothing else in the file, refuses an unknown node or an empty URL,
  and refuses to overwrite a different `ticket`.
- For an adopted node, whose check is `requested`, the planner copies `ticket` from the check result,
  and the orchestrator creates no ticket.
- `rp-schema tickets <tla>` prints what each `planned` node with no `ticket` should hold, as ticket specs,
  and `--all` prints every node's; it refuses while `plan.yaml` is out of date.
- The planner carries `ticket` through every regeneration.
  Once set it never changes, whatever the node's status becomes.
  A node that goes back to `waiting_on_inputs` keeps its ticket.
- A follow-up is a new node and gets its own ticket.

See [Creating tickets](flow-planning.md#creating-tickets).

## What the model checks

The model checks only what one file can show: the shapes above, unique keys,
edges to known nodes other than the node itself, no cycles, and `when` only on `requires`.
It checks nothing against `status`, `reference/tasks.yaml`, the decisions or readiness.
Those rules belong to the planner.
