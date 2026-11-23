# Plan

`data/<tla>/plan.yaml` is the DAG of task nodes, their edges and their statuses.
The planner generates it and nobody edits it by hand.
How the planner builds it, and what each status and edge kind means for the process,
is in [The plan file](flow-planning.md#the-plan-file) and ADR 0023.
This page describes the file's shape.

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
  - task_id: app_deploy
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

## Nodes

A node's **key** is its `task_id`, its `environment` and `repository` where its task's scope has them, and `n`,
the follow-up number.
`n` is an integer, 0 or more, and defaults to 0; a follow-up has the next `n` of the same task,
environment and repository.
No two nodes have the same key.

Each node also has:

- **status:** `waiting_on_inputs`, `planned`, `complete`, or `withdrawn`.
- **ticket:** Optional URL of the node's ticket.
- **requires:** A list of edges, empty by default.
- **fingerprints:** A map of section name to hash, empty by default.

## Edges

An edge is `{node, kind, when?}`:

- **node:** The required node's key, in the same shape as a node's key.
  It must be a node in the same file, and not the node itself.
- **kind:** `requires`, `environments_in_order`, `same_repository`, or `follow_up`.
- **when:** Optional edge condition, `consumes_secret` or `consumes_app_config_key`.
  Only a `requires` edge may have one.
  The set is the same one the task catalog's `requires` uses.

The edges form a DAG: a cycle is an error, and the error names every node in it.

## What the model checks

The model checks only what one file can show: the shapes above, unique keys,
edges to known nodes other than the node itself, no cycles, and `when` only on `requires`.
It checks nothing against `status`, `reference/tasks.yaml`, the decisions or readiness.
Those rules belong to the planner.
