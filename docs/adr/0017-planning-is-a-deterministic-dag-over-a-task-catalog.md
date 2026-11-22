---
status: accepted
---

# Planning is a deterministic DAG over a task catalog

Amends ADR 0016. Amended by ADR 0018: a trigger decides whether a node exists and readiness checks decide where it stands, checks lose `applies_when`, the `difference` trigger is `capability_outcome`, transformations chain per repository changed, and edges record their kind.

Planning was described as Ariad mapping target-state differences to transformations and ordering them from four sources: parts and environment order, producer-consumer links, `create` values, and readiness `blocks`. No vocabulary of units of work existed beyond `entra_onboarding`, the capability catalog's `transformations` lists pointed at nothing, and work that is not a target-state difference (access requests, investigations, decisions) had no place in the order even though it blocks everything after it.

- **Everything that needs doing is a task.** Access and tooling requests, capability investigations, decisions, readiness work, transformations, and verification are all task ids, done by a human or an agent. There are no phases in the plan.
- **One task catalog.** `reference/tasks.yaml` is a reference file and the only list of task ids other than decision tasks. Each task has:
  - **scope:** `tla`, `environment`, `repository`, or `environment` × `repository`.
  - **executor:** exactly one of `skill` (the subskill; its parent investigation or transformation skill runs it) or `human` (an owning `role` and an `instructions` document).
  - **trigger:** `always`, `applies_when` (the condition shape readiness checks use), or a difference (named in a capability outcome's `transformations`, or the task of a readiness check whose status is `not_started` or `requested`).
  - **requires:** the task ids it depends on, each optionally limited by a named condition.
  - **environments_in_order:** when true, the task's node for an environment requires its node for the previous environment.

  Capability `transformations`, readiness checks, and `task` Origins refer to these ids. `rp-schema check` rejects an unknown task id and a cycle in the `requires` graph.
- **Decision tasks come from the decision catalog.** Each decision type in `reference/decisions.yaml` is one decision task, with the decision type's id. Its one node is the TLA's Decision, TLA-scoped whatever the type's `for_each` is, and it is in the plan while the Decision is `proposed`. Its `requires` are derived: the decision type ids its `when` references, plus the task ids in the decision type's optional `requires`, for prerequisites `when` cannot express, such as the investigation that produces the data `for_each` reads. `rp-schema check` rejects a declared `requires` that could be derived, and a task id that is also a decision type id. The nodes that depend on a Decision's outcome appear only after it is `made`, because `replace` and `retire` plan different work.
- **A node is a unit of planned work.** A node's key is `(task_id, environment?, repository?, n)`, with only the dimensions the task's scope has. `n` is 0 for the original and counts follow-ups. A node has at most one ticket.
- **`requires` is the only declared ordering.** When A requires B and their scopes differ, the shared dimensions match, a dimension only B has expands to all of B's nodes, and a dimension only A has adds no constraint. Parts, environment order, and `create` values stop being implicit sources: infrastructure-before-application is a `requires`, the environment chain is `environments_in_order`, and a `create` value is planned through the readiness check that reports it as `not_started`. Producer-consumer links add no nodes. They are named conditions on a `requires` edge, such as `consumes_secret`, so a repository that consumes nothing does not wait. The planner generates two kinds of edge from the catalog without a `requires`: `environments_in_order`, and `same_repository`, which chains the code transformations triggered for each repository in their `reference/tasks.yaml` order so they run one at a time. Different repositories run in parallel.
- **A required task with no node is an error.** For an edge A → B, the planner evaluates B's trigger:
  - it holds: the edge is created.
  - it cannot be evaluated yet (a `pending_decision` or `unknown` input): A is `waiting_on_inputs`.
  - it is false, or B's node is `withdrawn` while A is live: the planner fails, and so does CI. The catalog is wrong, and the message names the edge. A dependency that may legitimately be absent needs a named edge condition.

  `rp-schema check` catches the static cases: an unconditional `requires` needs B's trigger to be `always` or the same as A's, and the scopes must be compatible. Anything else must carry an edge condition. Plan time is the complete check, because whether one `applies_when` implies another cannot be decided in general.
- **Readiness decides need and completion, not order.** The readiness catalog drops `blocks`. Each check names the one task that does its work and has the same scope as that task. Every task except a decision task is named by at least one check. The check results are authoritative:
  - any check `not_started` or `requested`: the node is in the plan. With `requested`, the plan copies the result's `ticket` URL into the node and Ariad creates no ticket.
  - every check `done` or `not_needed`: the node is complete, with or without a ticket.
  - a check `unknown`: the node is `waiting_on_inputs`.
  - A closed ticket whose check is not `done` leaves the node incomplete. For example, `java17_upgrade(repo1)` is complete when its check, the repo1 mirror building green on Java 17, is `done`, not when its ticket closes.
- **The plan is a generated, versioned file.** A deterministic planner in `tools/` writes `data/<tla>/plan.yaml`: the nodes, their edges, each node's status, ticket, and the fingerprints of the sections it reads. It has a Pydantic model in `rp-schema` and a schema version (ADR 0001, 0009). Nobody edits it by hand. The planner owns every field except `ticket`. Ariad writes `ticket` once when it creates the node's ticket, and the planner carries it through every regeneration. Ticket relationships are a projection of the plan, so Ariad syncs tickets and does not decide order.
- **Status comes from data.** A node is `waiting_on_inputs` (a section it reads is not settled, or its trigger or check cannot be evaluated yet), `planned` (in the plan with settled inputs), `complete` (its checks are `done` or `not_needed`, or its Decision is `made`), or `withdrawn` (its trigger went away). Whether a planned node is blocked follows from its edges and is not stored. The planner never reads ticket state and never queries the ticketing system, so the plan is a function of the repository's data. ADR 0016's evidence-first flow applies only to task results that are Origins.
- **The plan never forgets.** Regenerating merges by node key and never deletes a node. A node whose trigger goes away is `withdrawn`. A node's fingerprints track the current ones until it is complete, then freeze. A complete node whose frozen fingerprints no longer match, or whose check regresses, gets a follow-up node with the next `n`, which requires its predecessor; dependents wait on the latest follow-up that is not `withdrawn`.
- **Tickets follow settled inputs.** A node is in the plan as soon as its trigger fires. Ariad creates its ticket when it becomes `planned`, unless the plan already has its `ticket`, and adds a ticket relationship for each edge once both ends have tickets. A ticket also records the fingerprints it was written against, so a run can tell that its inputs moved.
- **When it runs.** The planner runs last in the shared-context pass, after extraction and the target-state agent, on every change to `data/<tla>/` other than `plan.yaml` and `reports/`, and on every change to `reference/`. CI runs it and fails when the committed `plan.yaml` is out of date.

## Considered Options

- **Ariad reasons out the order each run:** rejected. The order would not be reproducible, testable, or diffable.
- **Record the order only as ticket relationships:** rejected. The plan would live in a system that varies by customer, and could not be checked in CI.
- **Rebuild the plan from scratch each run:** rejected. It forgets done and externally satisfied work as soon as a trigger changes.
- **Keep readiness `blocks` beside task `requires`:** rejected. Two places would express the same dependency. A check observes the world; a task does work.
- **Declare a decision task's `requires` in `tasks.yaml` as well as in `when`:** rejected for the same reason. The derived edges are coarser than `when`, which works item by item: the `config` node waits for the whole `will_migrate` Decision. Items are still raised one by one, so a human can answer early; the edge only orders tickets.
- **Learn ticket state from `evidence/tasks/`:** rejected. A closed ticket with a red build is not done, so completion comes from readiness checks, which validate state. Statuses that only ticket state could give (`in_progress`, `stale`, `satisfied_externally`) are dropped.
- **Fan one check result out to several nodes:** rejected. The planner would parse free-form `detail` lists. A check shares its task's scope instead, so `mirror_repo` is per repository.
- **Phases (discovery, planning, transformation) in the plan:** rejected. The executor already says what kind of work a task is, and phases add no edge.
- **A node per secret or config key:** rejected. Producer-consumer links only decide whether a repository waits.
- **Run code transformations on one repository in parallel:** rejected. Each must leave the repository stable, and concurrent changes conflict.
- **Order transformations by `requires` between transformation tasks:** rejected. Which transformations apply differs by repository, so the edges would point at missing nodes.

## Consequences

- ADR 0016's "The check keeps `blocks`" no longer holds. A readiness check names the task that does its work, and `task` is required on every check.
- Transformations and verification get readiness checks, because a check is how a task's completion is known.
- `reference/capabilities.yaml` transformation lists are sets; their order is `reference/tasks.yaml` order.
- `docs/flow-planning.md`, `docs/data-readiness.md`, `docs/data-phase-gate.md`, `docs/data-target-state.md`, and `docs/flow-transformation.md` describe ordering through `requires` only.
- New work: the `tasks.yaml` model and its checks, a first catalog drafted from the migration checklist, `task` values on every readiness check, the decision catalog's `requires` field and its checks, the `plan.yaml` model, the planner, and Ariad's ticket sync.
