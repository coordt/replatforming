---
status: accepted
---

# Planning is a deterministic DAG over a task catalog

Amends ADR 0016.

Planning was described as Ariad mapping target-state differences to transformations and ordering them from four sources: parts and environment order, producer-consumer links, `create` values, and readiness `blocks`. No vocabulary of units of work existed beyond `entra_onboarding`, the capability catalog's `transformations` lists pointed at nothing, and work that is not a target-state difference (access requests, investigations, decisions) had no place in the order even though it blocks everything after it.

- **Everything that needs doing is a task.** Access and tooling requests, capability investigations, decisions, readiness work, transformations, and verification are all task ids, done by a human or an agent. There are no phases in the plan.
- **One task catalog.** `reference/tasks.yaml` is a Rule-style reference file and the only list of task ids. Each task has:
  - **scope:** `tla`, `environment`, `repository`, or `environment` × `repository`.
  - **executor:** exactly one of `skill` (the subskill; its parent investigation or transformation skill runs it) or `human` (an owning `role` and an `instructions` document).
  - **trigger:** `always`, `applies_when` (the condition shape readiness checks use), or a difference (named in a capability outcome's `transformations`, or the task of a readiness check that has not passed).
  - **requires:** the task ids it depends on, each optionally limited by a named condition.
  - **environments_in_order:** when true, the task's node for an environment requires its node for the previous environment.

  Capability `transformations`, readiness checks, and `task` Origins refer to these ids. `rp-schema check` rejects an unknown task id and a cycle in the `requires` graph.
- **A node is a task instance.** A node's key is `(task_id, environment?, repository?, n)`, with only the dimensions the task's scope has. `n` is 0 for the original and counts follow-ups. One node is one ticket.
- **`requires` is the only ordering.** When A requires B and their scopes differ, the shared dimensions match, a dimension only B has expands to all of B's nodes, and a dimension only A has adds no constraint. Parts, environment order, and `create` values stop being implicit sources: infrastructure-before-application is a `requires`, the environment chain is `environments_in_order`, and a `create` value is planned through the readiness check that reports it as `not_started`. Producer-consumer links add no nodes. They are named conditions on a `requires` edge, such as `consumes_secret`, so a repository that consumes nothing does not wait. Code transformations on one repository are chained by `requires` and run one at a time. Different repositories run in parallel.
- **Readiness decides need and completion, not order.** The readiness catalog drops `blocks`. Each check names the one task that does its work, and a task may be satisfied by several checks. The check's result is authoritative:
  - `done` or `not_needed`: the node is satisfied, with or without a ticket.
  - `not_started`: the node is planned.
  - `requested`: the node is planned and adopts the ticket URL.
  - A closed ticket whose check is not `done` leaves the node incomplete.
- **Decisions are nodes.** Each open decision item is a human task node. The nodes that depend on its outcome appear only after it is decided, because `replace` and `retire` plan different work.
- **The plan is a generated, versioned file.** A deterministic planner in `tools/` writes `data/<tla>/plan.yaml`: the nodes, their edges, each node's status, and the fingerprints of the sections it reads. It has a Pydantic model in `rp-schema` and a schema version (ADR 0001, 0009). It is never edited by hand. Ticket relationships are a projection of it, so Ariad syncs tickets and does not decide order.
- **The plan never forgets.** Regenerating merges by node key and never deletes a node. A node whose trigger goes away is `obsolete`. A done node whose fingerprints change gets a follow-up node with the next `n`, which requires its predecessor; dependents wait on the latest follow-up that is not `obsolete`.
- **Status comes from data.** A node is `waiting_on_inputs`, `blocked`, `ready`, `in_progress`, `stale`, `done`, `satisfied_externally`, or `obsolete`. It is complete for its dependents when `done` or `satisfied_externally`. The planner learns ticket state from `evidence/tasks/`, written by the agent watching the ticket (ADR 0016). It never queries the ticketing system.
- **Tickets follow settled inputs.** A node is in the plan as soon as its trigger fires. Ariad creates its ticket only when every target-state section it reads is settled, and adds a ticket relationship for each edge once both ends have tickets.
- **When it runs.** The planner runs last in the shared-context pass, after extraction and the decision agent, on every change to `data/<tla>/` or `reference/`. CI runs it and fails when the committed `plan.yaml` is out of date.

## Considered Options

- **Ariad reasons out the order each run:** rejected. The order would not be reproducible, testable, or diffable.
- **Record the order only as ticket relationships:** rejected. The plan would live in a system that varies by customer, and could not be checked in CI.
- **Rebuild the plan from scratch each run:** rejected. It forgets done and externally satisfied work as soon as a trigger changes.
- **Keep readiness `blocks` beside task `requires`:** rejected. Two places would express the same dependency. A check observes the world; a task does work.
- **Phases (discovery, planning, transformation) in the plan:** rejected. The executor already says what kind of work a task is, and phases add no edge.
- **A node per secret or config key:** rejected. Producer-consumer links only decide whether a repository waits.
- **Run code transformations on one repository in parallel:** rejected. Each must leave the repository stable, and concurrent changes conflict.

## Consequences

- ADR 0016's "The check keeps `blocks`" no longer holds. A readiness check whose work is a task names that task instead.
- `docs/flow-planning.md`, `docs/data-readiness.md`, `docs/data-phase-gate.md`, `docs/data-target-state.md`, and `docs/flow-transformation.md` describe ordering through `requires` only.
- New work: the `tasks.yaml` model and its checks, a first catalog drafted from the migration checklist, the `plan.yaml` model, the planner, and Ariad's ticket sync.
