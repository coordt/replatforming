# Planning and orchestration phase

Planning turns everything that needs doing for a TLA into an ordered set of tickets.
A deterministic planner computes the plan, a dependency graph (DAG) of task nodes,
and writes it to `data/<tla>/plan.yaml`.
Ariad syncs tickets to that plan, and tickets are the hand-off to the humans and agents who carry out the work.
See ADR 0023.

## The big picture

Planning does four things:

1. Decide which tasks the TLA needs, from the [task catalog](#the-task-catalog) and the data.
2. Expand each task into nodes, one per environment and repository its scope covers.
3. Connect the nodes with the edges their tasks' `requires` produce, plus the edges the planner generates.
4. Merge the result into `plan.yaml`, then create tickets for the nodes whose inputs are settled.

Planning starts at TLA intake, not after discovery.
Access requests and investigations are tasks too, so the plan grows as evidence, decisions,
and readiness results arrive.

Planning is done when every node is `complete` or `withdrawn`.

## The task catalog

Everything that needs doing is a task: access and tooling requests, capability investigations, decisions,
readiness work, transformations, and verification.
A human or an agent does each one.
A **transformation** is an agent-run task that makes a change;
an **investigation** is an agent-run task that only reads; every other task is a human task.
`reference/tasks.yaml` is the only list of task ids other than [decision tasks](#decision-tasks).
Each task has:

- **scope:** `tla`, `environment`, `repository`, or `environment` × `repository`.
- **executor:** exactly one of `skill`
  (the subskill; its parent investigation or transformation skill runs it)
  or `human` (an owning `role` and an `instructions` document).
  A human task's ticket gets that owner and how-to.
- **trigger:** what decides whether the task has a node (ADR 0023):
  - `always`, such as access to the TLA's repositories.
  - `applies_when`, a condition on data, such as `{item: "graph_access.*"}`:
    at least one item that is not `obsolete` matches `item`, an ID pattern, and any other fields named.
    Readiness checks have no `applies_when` of their own; a check applies wherever its task has a node.
  - `capability_outcome`: a capability outcome lists the task in its `transformations`
    (see [`capabilities.yaml`](../reference/capabilities.yaml)).

  A readiness check's status is not a trigger.
  It decides where an existing node stands.
  See [Readiness and completion](#readiness-and-completion).
- **requires:** the task ids it depends on, each optionally limited by a named condition.
  A decision type id is not allowed here:
  a task depends on a Decision only through its trigger or the sections it reads.
- **changes_repository:** for a transformation that changes a repository, `application`
  (the repository of its node) or `infrastructure` (the TLA's infrastructure repository).
  It places the task in a [transformation chain](#transformation-chains).
- **environments_in_order:** when true,
  the task's node for an environment requires its node for the previous environment in `target_state.environments`.
  Deployment, verification, and `entra_onboarding` set it.
  Tasks without it run across environments in parallel.

`rp-schema check` rejects an unknown task id anywhere one is referenced, a decision type id in a task's `requires`,
and a cycle in the `requires` graph.

### Decision tasks

Each decision type in [`reference/decisions.yaml`](../reference/decisions.yaml) is one decision task,
with the decision type's id, so `tasks.yaml` does not list it.
A task id that is also a decision type id is an error.

- Its one node is the TLA's Decision, TLA-scoped whatever the decision type's `for_each` is.
  It is in the plan while the Decision is `proposed`, `complete` when the Decision is `made`,
  and `withdrawn` when the Decision is `obsolete`.
- Its `requires` are derived from the decision type ids its `when` references, so `capability_disposition`,
  with `when: [*repo_migrates]`, requires `will_migrate`.
  A prerequisite `when` cannot express, such as the investigation that produces the data `for_each` reads,
  goes in the decision type's optional `requires`.
  `rp-schema check` rejects a declared `requires` that could be derived.
- The edge is coarser than `when`, which works item by item:
  the `config` node waits for the whole `will_migrate` Decision.
  Items are still raised one by one, so a human can answer `config.repo1.*` early.
  The edge only orders tickets.

Other tasks never `require` a decision task.
They depend on a Decision in two ways:

- A task whose trigger reads an item has no node until the Decision is `made`,
  because `replace` and `retire` plan different work.
  The nodes that require it are `waiting_on_inputs` until then.
- A node that reads a section the Decision feeds is `waiting_on_inputs` until the section is settled.

So a task's ticket has no relationship to the decision ticket.

## Nodes

A node is one unit of planned work and has at most one ticket.
Its key is `(task_id, environment?, repository?, n)`, with only the dimensions the task's scope has.
`n` is 0 for the original and counts [follow-ups](#the-plan-never-forgets).

## Ordering the work

`requires` is the only declared source of edges.
When task A requires task B:

- Dimensions both scopes have must match.
  `app_deploy(UAT, repo1)` requires `infrastructure_deploy(UAT)`.
- A dimension only B has expands to all of B's nodes.
  The TLA-scoped final verification requires every `app_deploy(environment, repository)`.
- A dimension only A has adds no constraint.
  `java17_upgrade(repo1)` requires the single `tla_access` node.

What used to be implicit is written out in the catalog:

- **Infrastructure before application.**
  The application tasks of an environment `require` its infrastructure deployment.
  See [Parts](data-target-state.md#parts).
- **Environment order.**
  `environments_in_order` chains a task's nodes environment by environment.
- **Producer-consumer links.**
  The runtime [producer-consumer links](data-target-state.md#producer-consumer-links) add no nodes.
  They are named conditions on a `requires` edge, such as `consumes_secret`:
  a repository's deployment waits for secret migration in an environment only if it consumes a secret delivered there.
- **Values marked `create`.**
  A `create` value means its readiness check is `not_started`, so the check's task's node is `planned`,
  and whatever needs the result `requires` that task.
- **One repository at a time.**
  The planner generates a [transformation chain](#transformation-chains) for each repository
  that transformations change.

Every edge is in `plan.yaml`, and each one records the kind that produced it.
See [The plan file](#the-plan-file).

### Transformation chains

A transformation chain runs the transformations that change one repository one at a time,
so each leaves the repository stable for the next (ADR 0023).
It is a total order, not a DAG: two transformations on one repository at once would conflict.

- A transformation with `changes_repository: application` joins the chain of its node's repository.
  One with `changes_repository: infrastructure` joins the chain of the TLA's infrastructure repository,
  whatever its scope.
  A transformation without `changes_repository` is not chained.
- The chain orders the triggered transformations by their `reference/tasks.yaml` order,
  then by `target_state.environments` order for the nodes of one task,
  such as `helm_values(DEV, repo1)` before `helm_values(UAT, repo1)`.
  Its edges have kind `same_repository`.
- `mirror_repo` is first in `tasks.yaml`, so it heads its repository's chain.
  An existing mirror is a `complete` node, so the chain never points at a missing node.
- The chain is keyed on the repository changed, not on scope,
  and covers only the transformations triggered for that repository.
  That is why transformations do not order each other by `requires`.
  A real dependency, such as `java21_upgrade` on `java17_upgrade`, is still a `requires`.

Different repositories' chains run in parallel.

Readiness does not order anything.
A check decides whether its task is needed and whether it is finished.
See [Readiness and completion](#readiness-and-completion).

### A required task with no node

For an edge A → B, the planner evaluates B's trigger:

- It holds: the edge is created.
- It cannot be evaluated yet, because an input is `pending_decision` or `unknown`: A is `waiting_on_inputs`.
  This is not an error.
- It is false, or B's node is `withdrawn` while A is live: the planner fails, and so does CI.
  The catalog is wrong, and the error names the edge.
  A dependency that may legitimately be absent needs a named edge condition, such as `consumes_secret`.

`rp-schema check` catches the static cases:
an unconditional `requires` needs B's trigger to be `always` or the same as A's, and the two scopes must be compatible.
Anything else must carry an edge condition.
Plan time is the complete check, because whether one `applies_when` implies another cannot be decided in general.

> **TODO (diagram): sample plan DAG.**
> Draw a small DAG for one application with one repository and two environments (DEV then UAT).
> Include: `tla_access` ahead of the investigation and the transformations; the repo1 transformation chain,
> headed by `mirror_repo(repo1)` and followed by two transformations through `same_repository` edges;
> the `capability_disposition` decision node, made, and the transformation its outcome triggered;
> `infrastructure_deploy(DEV)` ahead of `app_deploy(DEV, repo1)`;
> `app_deploy(UAT, repo1)` after `app_deploy(DEV, repo1)` through `environments_in_order`;
> `migrate_secrets(DEV)` ahead of `app_deploy(DEV, repo1)` through `consumes_secret`;
> a `complete` node with no `ticket`, because its check was already `done`;
> and the final verification depending on every deployment.
> Label each edge with its kind (`requires`, `environments_in_order`, `same_repository`, `follow_up`) and,
> for a conditional `requires`, its edge condition.

## Readiness and completion

Each readiness check names the task that does its work and has the same scope as that task.
Every task except a decision task is named by at least one check, because the check is how its completion is known.
A task may have several checks.
The task's trigger decides whether its node exists; while it does, the check results decide its status (ADR 0023):

- Any check `not_started` or `requested`: the node is `planned`.
  With `requested`, the plan copies the result's `ticket` URL into the node,
  and Ariad uses that request instead of creating a ticket.
- Every check `done` or `not_needed`: the node is `complete`, even with no ticket,
  such as an Isolation Zone another team built.
  The node exists, so a task that requires it does not fail the plan.
- A check `unknown`: the node is `waiting_on_inputs`.
- A node whose ticket is closed but whose check is not `done` stays incomplete,
  such as a certificate issued for the wrong hostname,
  or `java17_upgrade(repo1)` while the repo1 mirror does not build green on Java 17.

See [Relationship to planning](data-readiness.md#relationship-to-planning).

## The plan file

`data/<tla>/plan.yaml` holds the nodes, their edges, each node's status and `ticket`,
and the fingerprints of the sections each node reads.

An edge is one entry in a node's `requires`: `{node, kind, when?}`.
`node` is the required node's key.
`kind` says what produced the edge: `requires` (declared in `tasks.yaml`), `environments_in_order`, `same_repository`
(a transformation chain), or `follow_up` (a follow-up waiting on its predecessor).
`when` is the edge condition of a conditional `requires`, such as `consumes_secret`.
It has the standard meta section and a model in `rp-schema`, and it is migrated like the other versioned files.
Nobody edits it by hand.

The planner owns every field except `ticket`.
Ariad writes a node's `ticket` once, when it creates the ticket,
and the planner carries the value through every regeneration.
For an adopted node, the planner copies `ticket` from the `requested` check result.
Once set, a node's `ticket` never changes; a follow-up is a new node and gets its own ticket.

A node's status is one of:

- `waiting_on_inputs`: a section it reads is not settled, or its trigger or a check cannot be evaluated yet,
  so it has no ticket yet.
- `planned`: it is in the plan and its inputs are settled.
- `complete`: its checks are `done` or `not_needed`, or, for a decision task, its Decision is `made`.
- `withdrawn`: its trigger no longer holds.

Whether a planned node is blocked follows from its edges and the status of the nodes it requires, so it is not stored.
The planner never reads ticket state and never queries the ticketing system,
so the plan is a function of the repository's data.

### The plan never forgets

Regenerating the plan merges by node key.
It never deletes a node:

- A node whose trigger goes away, for example
  when the `capability_disposition.directory_lookup` item changes from `replace` to `retire`, is kept as `withdrawn`.
- A node's fingerprints track the current ones until it is complete, then freeze.
  They exclude the fields sourced from the node's own task id, so completing a task does not make its own follow-up.
  A `complete` node whose frozen fingerprints no longer match, or whose check regresses,
  gets a follow-up node with the next `n`.
  The follow-up requires its predecessor, and dependents wait on the latest follow-up that is not `withdrawn`.

### When the planner runs

The planner runs last in the shared-context pass, after extraction and the target-state agent,
on every change to `data/<tla>/` other than `plan.yaml` and `reports/`, and on every change to `reference/`.
CI runs it too, and fails when the committed `plan.yaml` is out of date.

## Creating tickets

Ariad creates a node's ticket when the node becomes `planned`, unless the node already has a `ticket`.
Until then the node is `waiting_on_inputs`.
Ariad adds a ticket relationship for each edge once both of its nodes have tickets,
so the ticket relationships are a projection of `plan.yaml`.

Each ticket records the sections of `target_state.yaml` that it reads, which are per part and environment,
together with the fingerprints it was written against.
They differ from the node's fingerprints in `plan.yaml`, which track the current ones until the node is complete.
When a planned node's fingerprints change, Ariad rewrites its ticket,
and a run that finds the ticket's fingerprints out of date stops.
A ticket's fingerprints, like its node's, exclude the fields sourced from its own task id,
so completing the task does not move them (see [Task Results](data-task-results.md)).
See [Sections and fingerprints](data-target-state.md#sections-and-fingerprints)
and [When the target state changes](flow-transformation.md#when-the-target-state-changes).

A ticket's scope is its target repository and the sections it reads.
It does not list files or exclusions, because the transformation skill defines what it changes.
Validation criteria also live in the skill.
See [The transformation contract](flow-transformation.md#the-transformation-contract).

## What is not built yet

`reference/tasks.yaml`, the `task` values on readiness checks, the decision catalog's `requires` field,
the `plan.yaml` model, the planner, and Ariad's ticket sync do not exist yet.
See [Deferred items](data-deferred.md).
