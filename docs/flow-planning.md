# Planning and orchestration phase

Planning turns everything that needs doing for a TLA into an ordered set of tickets. A deterministic planner computes the plan, a dependency graph (DAG) of task nodes, and writes it to `data/<tla>/plan.yaml`. Ariad syncs tickets to that plan, and tickets are the hand-off to the humans and agents who carry out the work. See ADR 0017.

## The big picture

Planning does four things:

1. Decide which tasks the TLA needs, from the [task catalog](#the-task-catalog) and the data.
2. Expand each task into nodes, one per environment and repository its scope covers.
3. Connect the nodes with the edges their tasks' `requires` produce.
4. Merge the result into `plan.yaml`, then create tickets for the nodes whose inputs are settled.

Planning starts at TLA intake, not after discovery. Access requests and investigations are tasks too, so the plan grows as evidence, decisions, and readiness results arrive.

Planning is done when every node is complete or `obsolete`.

## The task catalog

Everything that needs doing is a task: access and tooling requests, capability investigations, decisions, readiness work, transformations, and verification. A human or an agent does each one. `reference/tasks.yaml` is the only list of task ids. Each task has:

- **scope:** `tla`, `environment`, `repository`, or `environment` × `repository`.
- **executor:** exactly one of `skill` (the subskill; its parent investigation or transformation skill runs it) or `human` (an owning `role` and an `instructions` document). A human task's ticket gets that owner and how-to.
- **trigger:** what brings the task into the plan:
  - `always`, such as access to the TLA's repositories.
  - `applies_when`, a condition on data in the same shape readiness checks use, such as `{item: "directory_lookup.*"}`.
  - A difference: a capability outcome lists the task in its `transformations` (see [`capabilities.yaml`](../reference/capabilities.yaml)), the task is the task of a readiness check that has not passed, or the task is an open decision item.
- **requires:** the task ids it depends on, each optionally limited by a named condition.
- **environments_in_order:** when true, the task's node for an environment requires its node for the previous environment in `target_state.environments`. Deployment, verification, and `entra_onboarding` set it. Tasks without it run across environments in parallel.

`rp-schema check` rejects an unknown task id anywhere one is referenced and a cycle in the `requires` graph.

## Nodes

A node is one instance of a task and becomes one ticket. Its key is `(task_id, environment?, repository?, n)`, with only the dimensions the task's scope has. `n` is 0 for the original and counts [follow-ups](#the-plan-never-forgets).

Each open decision item is a human task node. The nodes that depend on a decision's outcome appear only after it is decided, because `replace` and `retire` plan different work.

## Ordering the work

`requires` is the only source of edges. When task A requires task B:

- Dimensions both scopes have must match. `app_deploy(UAT, repo1)` requires `infrastructure_deploy(UAT)`.
- A dimension only B has expands to all of B's nodes. The TLA-scoped final verification requires every `app_deploy(environment, repository)`.
- A dimension only A has adds no constraint. `java17_upgrade(repo1)` requires the single `tla_access` node.

What used to be implicit is written out in the catalog:

- **Infrastructure before application.** The application tasks of an environment `require` its infrastructure deployment. See [Parts](data-target-state.md#parts).
- **Environment order.** `environments_in_order` chains a task's nodes environment by environment.
- **Producer-consumer links.** The runtime [producer-consumer links](data-target-state.md#producer-consumer-links) add no nodes. They are named conditions on a `requires` edge, such as `consumes_secret`: a repository's deployment waits for secret migration in an environment only if it consumes a secret delivered there.
- **Values marked `create`.** A `create` value means its readiness check is `not_started`, so the check's task is planned, and whatever needs the result `requires` that task.
- **One repository at a time.** Code transformations on the same repository are chained by `requires`, in catalog order, so each leaves the repository stable for the next. Different repositories run in parallel.

Readiness does not order anything. A check decides whether its task is needed and whether it is finished. See [Readiness and completion](#readiness-and-completion).

> **TODO (diagram): sample plan DAG.** Draw a small DAG for one application with one repository and two environments (DEV then UAT). Include: `tla_access` ahead of the investigation and the code transformations; the `capability.directory_lookup` decision node ahead of the transformation it plans; two code transformations on the repository chained one after the other; `infrastructure_deploy(DEV)` ahead of `app_deploy(DEV, repo1)`; `app_deploy(UAT, repo1)` after `app_deploy(DEV, repo1)` through `environments_in_order`; `migrate_secrets(DEV)` ahead of `app_deploy(DEV, repo1)` through `consumes_secret`; a node `satisfied_externally` because its check was already `done`; and the final verification depending on every deployment. Label each edge `requires`, `environments_in_order`, or the named condition that produced it.

## Readiness and completion

Each readiness check names the task that does its work, and a task may be satisfied by several checks. The check's result decides the node:

- `done` or `not_needed`: the node is satisfied. With no ticket it is `satisfied_externally`, such as an Isolation Zone another team built.
- `not_started`: the node is planned.
- `requested`: the node is planned and adopts the ticket URL in the result instead of creating a ticket.
- A node whose ticket is closed but whose check is not `done` stays incomplete, such as a certificate issued for the wrong hostname.

See [Relationship to planning](data-readiness.md#relationship-to-planning).

## The plan file

`data/<tla>/plan.yaml` holds the nodes, their edges, each node's status and ticket URL, and the fingerprints of the sections each node reads. It has the standard meta section and a model in `rp-schema`, and it is migrated like the other versioned files. The planner generates it and nobody edits it by hand.

A node's status is one of:

- `waiting_on_inputs`: a section it reads is not settled, so it has no ticket yet.
- `blocked`: it has a ticket, and a node it requires is not complete.
- `ready`: it has a ticket, and every node it requires is complete.
- `in_progress`: its ticket evidence says work has started.
- `stale`: its fingerprints changed while its ticket is open.
- `done`: its ticket is closed, and its check, if any, is `done`.
- `satisfied_externally`: its check is `done` or `not_needed`, and it has no ticket.
- `obsolete`: its trigger no longer holds.

A node is complete for its dependents when it is `done` or `satisfied_externally`. The planner learns ticket state from `evidence/tasks/`, written by the agent watching the ticket. It never queries the ticketing system, so the plan is a function of the repository's data.

### The plan never forgets

Regenerating the plan merges by node key. It never deletes a node:

- A node whose trigger goes away, for example when a capability decision changes from `replace` to `retire`, is kept as `obsolete`.
- A `done` node whose fingerprints change gets a follow-up node with the next `n`. The follow-up requires its predecessor, and dependents wait on the latest follow-up that is not `obsolete`.

### When the planner runs

The planner runs last in the shared-context pass, after extraction and the decision agent, on every change to `data/<tla>/` or `reference/`. CI runs it too, and fails when the committed `plan.yaml` is out of date.

## Creating tickets

Ariad creates a node's ticket when every target-state section the node reads is settled. Until then the node is `waiting_on_inputs`. Ariad adds a ticket relationship for each edge once both of its nodes have tickets, so the ticket relationships are a projection of `plan.yaml`.

Each ticket records the sections of `target_state.yaml` that it reads, which are per part and environment, together with their fingerprints. The fingerprints let the flow detect later that a ticket's inputs have changed. A ticket's fingerprints exclude the fields sourced from its own task id, so completing the task does not make the ticket stale (see [Task Results](data-task-results.md)). See [Sections and fingerprints](data-target-state.md#sections-and-fingerprints) and [When the target state changes](flow-transformation.md#when-the-target-state-changes).

A ticket's scope is its target repository and the sections it reads. It does not list files or exclusions, because the transformation skill defines what it changes. Validation criteria also live in the skill. See [The transformation contract](flow-transformation.md#the-transformation-contract).

## What is not built yet

`reference/tasks.yaml`, the `plan.yaml` model, the planner, and Ariad's ticket sync do not exist yet. See [Deferred items](data-deferred.md).
