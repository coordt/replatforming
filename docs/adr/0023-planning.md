---
status: accepted
consolidates: [0016, 0017, 0018]
---

# Planning

Planning is a deterministic DAG over a task catalog.
A planner in `tools/` writes it to `data/<tla>/plan.yaml`.

## Tasks

Everything that needs doing is a task: access and tooling requests, capability investigations, decisions,
readiness work, transformations and verification.
A human or an agent does it.
The plan has no phases.
A task group in the task catalog is only a display label: it orders and gates nothing and never reaches `plan.yaml`.

A **task id** is a stable name for a unit of work, for example `entra_onboarding`.
A **ticket** is one instance of it.

`reference/tasks.yaml` is the only list of task ids other than decision tasks.
Each task has:

- **scope:** `tla`, `environment`, `repository`, or `environment` × `repository`.
- **executor:** exactly one of `skill` (a subskill, run by its parent investigation or transformation skill) or `human`
  (an owning `role` and an `instructions` document).
- **responsible:** optional, on a `skill` task or a decision type: the role answerable for its tickets.
  `bsc_team` when absent.
  It does not execute the task: for a transformation it reviews, pushes and merges the agent's work,
  and for a decision it gets the decision made.
  A human task can't have one, because its `role` is already answerable.
  The planner ignores it.
- **trigger:** the task trigger: `always`, `applies_when` (the shared condition shape), or `capability_outcome`
  (the task is named in a capability outcome's `transformations`, ADR 0022).
- **requires:** the task ids it depends on, each optionally limited by a named condition,
  or the selector under [Edges](#edges).
- **environments_in_order:** when true, the task's node for a target environment requires its node for the previous one.
- **changes_repository:** for a transformation, either `application` (the repository of its node) or `infrastructure`
  (the TLA's infrastructure repository).
- **reads:** the layers (`infrastructure`, `application`, `provisioned`) its nodes depend on for their content.
  A node reads the slices of those layers for its own target environment and repository,
  and for every environment or repository its scope doesn't have.
  A task without `reads` reads no slices.
- **duration_days:** required, on every task and every decision type:
  the elapsed working days from when the work is ready to start until it is done, including waiting on other teams,
  human review and merge.
  It is not active effort.
  One number covers every environment and repository.
  A positive multiple of 0.5.
  The planner ignores it, so `plan.yaml` and ticket specs don't change with it.
  A decision type's duration includes turning discovery evidence into `current_state`, which no task covers yet.

A value that can't be known until an environment's infrastructure
or app registration exists is not an input to building it, and most application work doesn't need it.
So `flows`, each token `audience`, each data store's `deployed_endpoint`,
and each `azure` network that comes from the deployment are in a third layer, `provisioned`,
with one slice per environment.
Only the tasks that use those values name it in `reads`, and no repository-scoped task does.
Otherwise the tasks that deploy the infrastructure would wait for their own result,
and repository work would wait until every environment is deployed.

A **transformation** is an agent-run task that makes a change:
its executor is a `skill` whose parent is a transformation skill.
An **investigation** is an agent-run task that only reads.
Every other task is a human task.

Capability `transformations`, readiness checks and `task` Origins (ADR 0021) all refer to these ids.
`rp-schema check` rejects an unknown task id and a cycle in the `requires` graph.

**Decision tasks come from the decision catalog.**
Each decision type in `reference/decisions.yaml` is a decision task with the decision type's id.
Its one node is the TLA's Decision, TLA-scoped whatever the type's `for_each` is.
Its `requires` are derived from the decision type ids its `when` names,
in `decided:` conditions and in the `decisions:` list of `data:` conditions,
plus the task ids in the decision type's optional `requires`, for prerequisites `when` can't express.
A `data:` condition can be an "or", so an edge only `decisions:` names is skipped when the target Decision is obsolete.
`rp-schema check` rejects a declared `requires` that could be derived, and a task id that is also a decision type id.

## Nodes and existence

A node is a unit of planned work.
Its key is `(task_id, environment?, repository?, n)`, with only the dimensions the task's scope has.
`n` is 0 for the original and counts follow-ups.
A node has at most one ticket.

**A task trigger decides whether a node exists, and readiness checks decide where it stands.**
While a task's trigger holds, its node exists.
A task whose work was done elsewhere is a `complete` node with no ticket,
so a task that requires it never points at a missing node.

**A Decision gates work through task triggers and slices, never through `requires`.**
A node whose task trigger reads an item of a Decision that isn't `made` doesn't exist yet,
and nodes that require it are `waiting_on_inputs`.
A node that reads a slice a Decision feeds is `waiting_on_inputs` until that slice is settled for it.
Decision type ids are valid in `requires` only on decision types, where they are derived from `decided:` conditions.
A decision task's node is in the plan while its Decision is `proposed`, is `complete` once it is `made`,
and is `withdrawn` when it is `obsolete`.
A `proposed` Decision's node is `planned`, or `waiting_on_inputs` while an edge can't be settled.

A Decision with no items is `made` only when every investigation and every node it requires is `complete`.
Until then it is `proposed`, its node is `waiting_on_inputs`, so it gets no ticket, and each target state list it feeds
(and `workload_identity`) is `pending_decision`.
An empty list would say "none" about something nobody has looked at.

## Readiness checks

Readiness decides whether work is needed and whether it is complete, never the order.
Each readiness check names the one task that does its work, and it has that task's scope.
Every task except a decision task is named by at least one readiness check.
Readiness checks have no `applies_when`, and `rp-schema check` rejects one.
A readiness check applies wherever its task has a node.
Transformations and verification have readiness checks too,
because a check result is how anyone knows a task is complete.

When a check result is `requested`, the plan copies the result's `ticket` URL into the node,
and the orchestrator creates no ticket.
A closed ticket whose check result isn't `done` leaves the node incomplete.
For example, `java17_upgrade(repo1)` is complete when the result of its readiness check,
the repo1 mirror building green on Java 17, is `done`, not when its ticket closes.

## Status

The planner decides a node's status from data alone, taking the first rule that matches:

1. The task trigger is false: `withdrawn`.
2. The task trigger can't be evaluated yet because it reads a `pending_decision` or `unknown` input:
   `waiting_on_inputs`.
3. Every check result is `done` or `not_needed`, or, for a decision task, the Decision is `made`: `complete`.
   A Decision with no items that isn't `made` is `waiting_on_inputs`.
4. An edge can't be settled yet: `waiting_on_inputs`.
   The planner can't yet tell which nodes this one requires, because an edge condition, a required task's trigger,
   or the environments or repositories it expands over are undecided.
   It is also unsettled while a task ahead of it in its transformation chain may still join that chain,
   because that task has no node to require yet.
5. Some check result is `unknown`, or a slice the node reads isn't settled for it: `waiting_on_inputs`.
6. Otherwise: `planned`.
   For a task, some check result is `not_started` or `requested`.
   For a decision task, the Decision is `proposed`.

Whether a planned node is blocked follows from its edges and isn't stored.
The planner never reads ticket state or queries the ticketing system,
so the plan is a function of the repository's data alone.

## Edges

`requires` is the only declared ordering.
When A requires B and their scopes differ, the dimensions they share must match.
A dimension that only B has expands to all of B's nodes.
A dimension that only A has adds no constraint.
Infrastructure-before-application is a `requires`.
A `create` value is planned through the readiness check whose result reports it as `not_started`.
Producer-consumer links add no nodes.
Instead they are named conditions on a `requires` edge, such as `consumes_secret`,
so a repository that consumes nothing doesn't wait.
A real dependency between two transformations, such as Java 21 on Java 17, is a `requires` too.

A `requires` entry may also be `{previous_environment: [<task_id>, ...]}`:
the listed tasks' nodes in the environment before the node's own, for every migrating repository.
A task whose trigger is false is left out, and the first environment has no edge.
It is shorthand for ordinary `requires` edges too.
The static cycle check leaves it out, because it ignores environments and these edges go one environment back.
The plan's own cycle check covers them.
The deployment tasks and `data_store_move` use it, so an environment is validated before the next is deployed.

A `requires` entry may also be the selector `{transformations: application}`:
every task with `changes_repository: application`.
The deployment tasks, one per target platform, use it to wait for their repository's application transformations.
It is shorthand for ordinary `requires` edges, so it adds no edge kind or edge condition,
and the planner names no task id.
The scope rule applies to each selected task.
A selected task whose trigger is false is left out,
and one whose task trigger can't be evaluated yet makes the requiring node `waiting_on_inputs`.
Every selected node gets a direct edge,
because a later link in a transformation chain can be `complete` while an earlier one isn't.
`application` is the only accepted value.

The planner also generates edges that no `requires` declares:

- **`environments_in_order`:** from the task flag.
- **`same_repository`:** each repository that transformations change gets one **transformation chain**.
  The chain is a total order over the triggered transformations that change that repository:
  `reference/tasks.yaml` order first, then `target_state.environments` order for the nodes of a single task.
  Each node gets an edge to every earlier node in its chain, not only the one before it,
  because a `complete` link satisfies only itself and would otherwise release the links after it.
  `mirror_repo` is the first application-changing task in `tasks.yaml`, so it heads its repository's chain.
  A transformation without `changes_repository` isn't chained.
  Different repositories run in parallel.
- **`follow_up`:** from a follow-up node to its predecessor.

An edge is one entry in a node's `requires` in `plan.yaml`: `{node, kind, when?}`.
`node` is the required node's key, `kind` is `requires`, `environments_in_order`, `same_repository` or `follow_up`,
and `when` is the edge condition on a conditional `requires`.

**A required task with no node is an error.**
For an edge A → B, the planner evaluates B's task trigger:

- If it holds, the edge is created.
- If it can't be evaluated yet, A is `waiting_on_inputs`.
- If it's false, or B's node is `withdrawn` while A is live, the planner fails, and so does CI.
  The catalog is wrong, and the error message names the edge.
  A dependency that may legitimately be absent needs a named edge condition.
  A task the selector stands for is the exception: a false trigger leaves it out.

`rp-schema check` catches the static cases.
An unconditional `requires` needs B's task trigger to be either `always` or the same as A's.
There is no scope check: under the expansion rule no two scopes are incompatible.
Anything else must carry an edge condition.
The selector is exempt from this check, and the cycle check covers the edges it stands for.
Plan time is the complete check, because whether one `applies_when` implies another can't be decided in general.

## The plan file

`plan.yaml` holds the nodes, their edges, and each node's status, ticket and the fingerprints of the slices it reads.
It has a Pydantic model and a schema version, and it is migrated like other versioned files (ADR 0020).
Nobody edits it by hand.
The planner owns every field except `ticket`,
which the orchestrator (Ariad) sets once with `rp-schema ticket set` when it creates the node's ticket,
and which the planner carries through every regeneration.
`ticket set` refuses to overwrite a node's existing `ticket`.

**The plan never forgets.**
Regenerating it merges by node key and never deletes a node.
A node's fingerprints track the current values until the node is complete.
When a complete node's fingerprints stop matching, its checks are looked up again.
The node stays `complete` until a new lookup says otherwise, so what depends on it isn't held back,
at the risk that dependent work starts shortly before a check fails.
Each finding stores the fingerprints it was made against, which is how the planner tells a new lookup from an old one;
`observed_at` can't, because it holds only a date.

- Every check `done` or `not_needed` against the current fingerprints: the node takes them, and there is no follow-up.
- A check neither `done` nor `not_needed`: the node gets a follow-up node with the next `n`,
  which requires its predecessor.
  A regression of a check whose inputs didn't change does the same.
  Until the follow-up is complete, a `done` made before the inputs changed doesn't count for it,
  and the lookup is listed.
- Otherwise, a finding being older than the change or having no fingerprints, the node stays as recorded,
  so the lookup is still listed.

A result the tool works out itself (a `performer: extraction` check, or a `first_environment` default) has no finding
and always counts as current.
A decision node has no checks: a made Decision whose items change still gets its follow-up.
Dependents wait on the latest follow-up that isn't `withdrawn`.
Node and ticket fingerprints both exclude the fields sourced from the node's own task id,
so completing `entra_onboarding(UAT)` doesn't create a follow-up of its own.

**Tickets follow settled inputs.**
The orchestrator creates a node's ticket when the node becomes `planned`, unless the plan already has a `ticket`.
It adds a ticket relationship for each edge once both ends have tickets.
A ticket also records the fingerprints it was written against.
Ticket relationships are a projection of the plan, so the orchestrator syncs tickets but doesn't decide order.

**The orchestrator reads ticket specs, not the data.**
`rp-schema tickets <tla>` prints a ticket spec for each node: its key, status, `ticket`,
edges with the other node's `ticket`, the slices it reads with their contents and fingerprints
(without its own task's fields), its executor, and its responsible role.
By default it prints only `planned` nodes with no `ticket`; `--all` prints every node.
It describes what each ticket should hold, and the orchestrator compares that with its tickets by node key.
It refuses to print anything while `plan.yaml` is out of date.

**When the planner runs.**
It runs last in the shared-context pass, after extraction and the target-state agent.
That covers every change to `data/<tla>/` other than `plan.yaml` and `reports/`, and every change to `reference/`.
CI runs the planner and fails when the committed `plan.yaml` is out of date.
A TLA with neither `target_state.yaml` nor `plan.yaml` is still in discovery and passes;
one with only one of the two fails.

## Considered Options

- **The orchestrator reasons out the order on each run:** rejected because the order wouldn't be reproducible,
  testable or diffable.
- **The orchestrator reads `plan.yaml` and the target state itself:** rejected
  because every orchestrator would reimplement slicing and the exclusion of a node's own task fields.
- **A committed tickets file:** rejected because it would be a second derived copy of the plan that goes stale.
- **The order lives only as ticket relationships:** rejected.
  The plan would sit in a system that varies by customer, and CI couldn't check it.
- **Rebuilding the plan from scratch on each run:** rejected because it forgets done and externally satisfied work
  as soon as a task trigger changes.
- **Readiness `blocks` beside task `requires`:** rejected because two places would state the same dependency.
  A readiness check observes the world, and a task does work.
- **A check result as a task trigger:** rejected because existence would then come from two sources,
  and the same condition would be stated on both the task and the readiness check.
- **Any task may `require` a decision type:** rejected because task triggers and slice settledness already order work
  after a Decision, and at a finer grain.
  The cost is that a task's ticket shows no relationship to the decision ticket.
- **Decision task `requires` declared as well as derived from `decided:` conditions:** rejected
  because it states the same dependency twice.
- **Completion learned from ticket state:** rejected because a closed ticket with a red build isn't done.
- **Open-question tickets:** rejected because every open question is a missing fact.
  A missing fact that feeds the target state or capability evidence is already an `unknown` or empty value there,
  which the phase gate fails on, and one that feeds neither blocks nothing.
  A tracker of question tickets would only copy that state,
  and closing one would be completion learned from ticket state.
- **One check result fanned out to several nodes:** rejected
  because the planner would have to parse free-form `detail` lists.
- **Phases in the plan:** rejected because the executor already says what kind of work a task is.
- **A node per secret or config key:** rejected because producer-consumer links only decide whether a repository waits.
- **Parallel transformations on one repository, or a chain keyed on scope:** rejected.
  Concurrent changes to one repository conflict.
  Transformations of different scopes can change the same repository, and some transformations change none.
- **Ordering transformations only by `requires` between them:** rejected because
  which transformations apply differs by repository, so the edges would point at missing nodes.
- **Ignoring every field sourced from a task that comes after the reader:** rejected because a task neither upstream
  nor downstream, such as `certificates`, would still wait for deployment.
- **Edges as bare node keys:** rejected because a reader,
  the orchestrator and a plan diff couldn't tell a declared `requires` from a generated edge.
