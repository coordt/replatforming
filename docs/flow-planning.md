# Planning and orchestration phase

Planning turns everything that needs doing for a TLA into an ordered set of tickets.
A deterministic planner computes the plan, a dependency graph (DAG) of task nodes,
and writes it to `data/<tla>/plan.yaml`.
The orchestrator (Ariad, in this repository) syncs tickets to that plan,
and tickets are the hand-off to the humans and agents who carry out the work.
See ADR 0023.

## The big picture

Planning does four things:

1. Decide which tasks the TLA needs, from the [task catalog](#the-task-catalog) and the data.
2. Expand each task into nodes, one per environment and repository its scope covers.
3. Connect the nodes with the edges their tasks' `requires` produce, plus the edges the planner generates.
4. Merge the result into `plan.yaml`, from which the orchestrator creates tickets for the settled nodes.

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
To add, change or remove one, run the `task-catalog` skill (`.claude/skills/task-catalog/SKILL.md`).
Each task has:

- **scope:** `tla`, `environment`, `repository`, or `environment` × `repository`.
- **group:** its [task group](../GLOSSARY.md), an id from the catalog's `groups` map (id to title, in display order).
  A group is a display label for people and the task explorer; the planner ignores it.
- **executor:** exactly one of `skill`
  (the subskill; its parent investigation or transformation skill runs it)
  or `human` (an owning `role` and an `instructions` document).
  A human task's ticket gets that owner and how-to.
- **responsible:** optional, on a `skill` task or a decision type: the role answerable for its tickets.
  `bsc_team` when absent.
  It does not execute the task: for a transformation it
  [reviews, pushes and merges](flow-transformation.md#who-reviews-and-merges) the agent's work.
  A human task can't have one, because its `role` is already answerable.
  A decision type can have one too: the role that gets the decision made, which need not be who answers.
  The planner ignores it, so it reaches ticket specs but never `plan.yaml`.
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
- **requires:** the task ids it depends on, each optionally limited by a named condition,
  or the [selector](#the-transformations-selector) `{transformations: application}`.
  A decision type id is not allowed here:
  a task depends on a Decision only through its task trigger or the slices it reads.
- **changes_repository:** for a transformation that changes a repository, `application`
  (the repository of its node) or `infrastructure` (the TLA's infrastructure repository).
  It places the task in a [transformation chain](#transformation-chains).
- **environments_in_order:** when true,
  the task's node for an environment requires its node for the previous environment in `target_state.environments`.
  Deployment, verification, `data_store_move`, `entra_onboarding`, `okta_onboarding`,
  and `infrastructure_deployed` set it.
  Tasks without it run across environments in parallel.
- **reads:** the [layers](data-target-state.md#layers) its nodes depend on for their content: any of `infrastructure`,
  `application`, and `provisioned`.
  A node reads the [slices](data-target-state.md#slices-and-fingerprints) of those layers for its own environment
  and repository, and for every environment or repository its scope doesn't have:
  `entra_onboarding(DEV)` reading `application` reads `application.DEV.<repository>` for every repository,
  and `mirror_repo(repo1)` reads `application.<environment>.repo1` for every environment.
  Those slices' fingerprints are the node's fingerprints,
  and the node is `waiting_on_inputs` while any of them is not [settled](data-target-state.md#slices-and-fingerprints)
  for it.
  A task without `reads` reads no slices.
- **duration_days:** required; the elapsed working days from when the work is ready to start until it is done,
  including waiting on other teams, human review and merge.
  It is not active effort.
  One number covers every environment and repository.
  A positive multiple of 0.5.
  The planner ignores it, so it never reaches `plan.yaml` or a ticket.
  Every decision type in [`reference/decisions.yaml`](../reference/decisions.yaml) has one too.
  A decision type's includes turning discovery evidence into `current_state`, which no task covers yet.

`rp-schema check` rejects an unknown task id anywhere one is referenced, a decision type id in a task's `requires`,
and a cycle in the `requires` graph.

### Decision tasks

Each decision type in [`reference/decisions.yaml`](../reference/decisions.yaml) is one decision task,
with the decision type's id, so `tasks.yaml` does not list it.
A task id that is also a decision type id is an error.

- Its one node is the TLA's Decision, TLA-scoped whatever the decision type's `for_each` is.
  It is in the plan while the Decision is `proposed`, `complete` when the Decision is `made`,
  and `withdrawn` when the Decision is `obsolete`.
- Its `requires` are derived from the decision type ids its `when` names,
  in `decided:` conditions and in the `decisions:` list of `data:` conditions.
  So `config`, with `when: [*repo_migrates, ...]`, requires `will_migrate`, and `token_contract` requires `app_roles`.
  Some also declare `requires`: `capability_disposition` every capability investigation,
  and `token_contract` `capability_security` and `inventory_configuration`.
  A `data:` condition's prose is never evaluated.
  A `data:` condition can be an "or",
  so an edge only `decisions:` names is skipped when the target Decision is `obsolete`.
  A prerequisite `when` cannot express, such as the investigation that produces the data `for_each` reads,
  goes in the decision type's optional `requires`.
  `rp-schema check` rejects a declared `requires` that could be derived.
- The edge is coarser than `when`, which works item by item:
  the `config` node waits for the whole `will_migrate` Decision.
  Items are still raised one by one, so a human can answer `config.repo1.*` early.
  The edge only orders tickets.

Other tasks never `require` a decision task.
They depend on a Decision in two ways:

- A task whose task trigger reads an item has no node until the Decision is `made`,
  because `replace` and `retire` plan different work.
  The nodes that require it are `waiting_on_inputs` until then.
- A node that reads a slice the Decision feeds is `waiting_on_inputs` until the slice is settled for it.
  See [An open question about one repository](#an-open-question-about-one-repository).

So a task's ticket has no relationship to the decision ticket.

### An open question about one repository

A `proposed` Decision normally leaves every slice it feeds unsettled, for every reader.
It holds back less when all of these are true:

- It already has answers.
- Every `open` or `stale` item names a repository of the TLA,
  in the `{repository}` position of the decision type's `item_id`, as `config.{repository}.{name}` does.
- Its catalog `checks` pass on the decided items.

Then only the nodes that read one of those repositories' `application` slices wait.
A node that reads every repository's slice is one of them.
Other work carries on, and if the answer later changes a finished node's inputs,
its checks are [looked up again](#the-plan-never-forgets).

A Decision with no answers yet, or with an open item that names no repository, such as a `data_storage` one,
still holds back every reader of the layers it feeds.
A task whose task trigger reads the Decision waits either way, because the trigger can't be evaluated.

An open or stale item ID that doesn't fit its template is reported, and the planner stops.

## Nodes

A node is one unit of planned work and has at most one ticket.
Its key is `(task_id, environment?, repository?, n)`, with only the dimensions the task's scope has.
`n` is 0 for the original and counts [follow-ups](#the-plan-never-forgets).
See [Nodes](data-plan.md#nodes) for the fields a node has in `plan.yaml`.

## Ordering the work

`requires` is the only declared source of edges.
When task A requires task B:

- Dimensions both scopes have must match.
  `app_deploy_ckp(UAT, repo1)` requires `infrastructure_deployed(UAT)`.
- A dimension only B has expands to all of B's nodes.
  A TLA-scoped task that requires `infrastructure_deployed` waits for every `infrastructure_deployed(environment)`.
- A dimension only A has adds no constraint.
  `mirror_repo(repo1)` requires the single `tla_access` node.

What used to be implicit is written out in the catalog:

- **Repositories before investigations.**
  `inventory_repositories` requires `tla_access`.
  Every other investigation, and the `will_migrate` decision, requires `inventory_repositories`,
  so none of them runs against a partial list of repositories.
- **Infrastructure before application.**
  `app_deploy_ckp`, `app_deploy_aca`, `data_store_move`, `firewall_requests`, `identity_egress`,
  and `apim_onboarding` `require` their environment's infrastructure deployment.
  Application transformations don't.
  See [Layers](data-target-state.md#layers).
- **Environment order.**
  `environments_in_order` chains a task's nodes environment by environment.
- **One environment is validated before the next is deployed.**
  In every environment after the first, `app_deploy_ckp`,
  `app_deploy_aca` and `data_store_move` wait for the previous environment's validation:
  the basic check of every repository, and the app team's verification of every repository where it applies.
  It covers the whole TLA, through the [`previous_environment` selector](#the-previous_environment-selector).
  Infrastructure, certificates, registrations and access requests don't wait, so they can still run early.
- **Producer-consumer links.**
  The runtime [producer-consumer links](data-target-state.md#producer-consumer-links) add no nodes.
  They are named conditions on a `requires` edge, such as `consumes_secret`:
  a repository's deployment waits for secret migration in an environment only if it consumes a secret delivered there.
- **Data before validation.**
  An application's basic check waits for its environment's [`data_store_move`](#the-data-store-move),
  through the edge condition `moves_data_store`; its deployment doesn't.
- **Basic check before verification.**
  BSC's `app_basic_check_ckp` or `app_basic_check_aca` shows the deployed application does its basic work.
  The app team's verification requires it.
  In the first of several environments the verification is `not_needed`, so only the basic check applies.
- **Values marked `create`.**
  A `create` value means its readiness check is `not_started`, so the check's task's node is `planned`,
  and whatever needs the result `requires` that task.
- **One repository at a time.**
  The planner generates a [transformation chain](#transformation-chains) for each repository
  that transformations change.

Every edge is in `plan.yaml`, and each one records the kind that produced it.
See [Edges](data-plan.md#edges).

### Transformation chains

A transformation chain runs the transformations that change one repository one at a time,
so each leaves the repository stable for the next (ADR 0023).
It is a total order, not a DAG: two transformations on one repository at once would conflict.

- A transformation with `changes_repository: application` joins the chain of its node's repository.
  One with `changes_repository: infrastructure` joins the chain of the TLA's infrastructure repository,
  whatever its scope.
  That chain is keyed on the fixed name `infrastructure`, not on a URL in `infrastructure_repos`,
  so it exists before the repository does.
  A transformation without `changes_repository` is not chained.
- The chain orders the triggered transformations by their `reference/tasks.yaml` order,
  then by `target_state.environments` order for the nodes of one task,
  such as `helm_values(DEV, repo1)` before `helm_values(UAT, repo1)`.
  Its edges have kind `same_repository`.
- Each node has an edge to every earlier node in its chain, not only the one before it.
  A `complete` link would otherwise release the links after it while an earlier one is still incomplete.
- While a transformation ahead in the chain has a trigger that cannot be evaluated yet, it has no node to require,
  so each node after it is `waiting_on_inputs`.
  The same holds while the environments or repositories it expands over are undecided.
- `mirror_repo` is the first application-changing task in `tasks.yaml`, so it heads its repository's chain.
  An existing mirror is a `complete` node, so the chain never points at a missing node.
- The chain is keyed on the repository changed, not on scope,
  and covers only the transformations triggered for that repository.
  That is why transformations do not order each other by `requires`.
  A real dependency, such as `java21_upgrade` on `java17_upgrade`, is still a `requires`.

Different repositories' chains run in parallel.

Readiness does not order anything.
A check decides whether its task is needed and whether it is finished.
See [Readiness and completion](#readiness-and-completion).

### The data store move

A `data_storage` item with `disposition: migrate` triggers five tasks, whatever the store's engine:

1. `data_store_assessment` records what the others need, in `data/<tla>/evidence/data-store-assessment.md`.
2. `data_store_schema` puts the target schema in the repository that owns it.
   It uses Liquibase, unless the repository already uses Flyway.
3. `database_engine_change` moves a repository's driver, dialect,
   connection settings and native queries to the new engine.
   From Oracle to PostgreSQL, the converted queries treat an empty string as null,
   for example `COALESCE(NULLIF(status, ''), 'DUE')`, and tests cover both.
   Oracle stores an empty string as null and PostgreSQL doesn't,
   so rows written before and after the move then both match.
4. `data_store_pipelines` adds the pipelines that move the data to the infrastructure repository.
5. `data_store_move` creates the schema, loads the data and reconciles it, environment by environment.
   One node covers every store that migrates in its environment.

The trigger is for the whole TLA, so a repository or environment where nothing moves still has its nodes,
and their checks report `not_needed`.

`data_store_pipelines`, `data_store_schema`
and `database_engine_change` sit apart from the rest of their group in `reference/tasks.yaml`,
because file order is chain order.
Behind `migrate_secrets` or `helm_values`, which have a node per environment,
they would hold the first environment's move until the last environment's infrastructure is deployed.
In exchange, `migrate_secrets` and `app_config_migration` wait for the pipelines, and so for the assessment.

A deployment waits for `data_store_schema` and `database_engine_change`,
through the [selector](#the-transformations-selector), but not for the data.
`data_store_connectivity_ckp` and `data_store_connectivity_aca` then prove that the deployed application can resolve,
reach and log in to its stores, kept ones included.
The basic check waits for both the connectivity check and `data_store_move`, and verification waits for it.
`moves_data_store` holds for an environment when a store migrates there, whichever repository uses it.

### The transformations selector

A `requires` entry may be `{transformations: application}`: every task with `changes_repository: application`.
`application` is the only accepted value, and the entry takes no other keys.
Both deployment tasks use it, so a deployment waits for its repository's application transformations.

- The planner turns it into ordinary `requires` edges, with no edge condition.
- The expansion rule above applies to each selected task.
  `app_deploy_ckp(DEV, repo1)` requires `java21_upgrade(repo1)` and `helm_values(DEV, repo1)`,
  not `helm_values(UAT, repo1)`.
- A selected task whose trigger is false is left out.
  This is not a missing-node error.
- A selected task whose trigger cannot be evaluated yet makes the requiring node `waiting_on_inputs`.
- Every selected node gets its own edge,
  because a later link in a transformation chain can be `complete` while an earlier one is not.

### The previous_environment selector

A `requires` entry may be `{previous_environment: [<task_id>, ...]}`.
Each listed task, and the task that requires it, has an environment in its scope.

- A node in an environment requires the listed tasks' nodes in the environment before it,
  in `target_state.environments` order, for every migrating repository.
  `app_deploy_ckp(UAT, repo1)` requires `app_basic_check_ckp(DEV, repo2)` as well as `repo1`'s.
- The first environment has no edge, so a TLA with one environment has none.
- A listed task whose trigger is false is left out.
  This is not a missing-node error.
- While a listed task's trigger can't be evaluated, or a repository's `will_migrate` is undecided,
  the requiring node in a later environment is `waiting_on_inputs`.
- A `not_needed` task's node is `complete`, so it holds nothing back.
- The edges have kind `requires`, with no edge condition.

The entry is left out of the static cycle check, which ignores environments:
a deployment requires a basic check that requires a deployment, one environment earlier.

### A required task with no node

For an edge A → B, the planner evaluates B's trigger:

- It holds: the edge is created.
- It cannot be evaluated yet, because an input is `pending_decision` or `unknown`: A is `waiting_on_inputs`.
  This is not an error.
- It is false, or B's node is `withdrawn` while A is live: the planner fails, and so does CI.
  The catalog is wrong, and the error names the edge.
  A dependency that may legitimately be absent needs a named edge condition, such as `consumes_secret`.

`rp-schema check` catches the static cases:
an unconditional `requires` needs B's task trigger to be `always` or the same as A's.
`applies_when` triggers are the same when the mappings are equal.
`capability_outcome` triggers are the same when the same capability outcomes name both tasks.
There is no scope check, because under the expansion rule above no two scopes are incompatible.
Anything else must carry an edge condition.
A task that a decision type `requires` needs the trigger `always`.
The selector is exempt, and the cycle check covers every edge it stands for.
Plan time is the complete check, because whether one `applies_when` implies another cannot be decided in general.

![Sample plan DAG for one repository in DEV and UAT: tla_access ahead of the investigation and the repo1 transformation chain, the investigation ahead of the capability_disposition decision, that decision triggering ldap_to_graph, infrastructure and secrets ahead of each deployment, and each verification after its own deployment](images/plan-dag.drawio.svg)

## Readiness and completion

Each readiness check names the task that does its work and has the same scope as that task.
Every task except a decision task is named by at least one check, because the check is how its completion is known.
A task may have several checks.
The task's task trigger decides whether its node exists; while it does, the check results decide its status.
The full order of the status rules is in [ADR 0023](adr/0023-planning.md#status).
What it means for readiness:

- Every check `done` or `not_needed` makes the node `complete`, even with no ticket,
  such as an Isolation Zone another team built.
  The node exists, so a task that requires it does not fail the plan.
- A check `requested` means the work was already asked for: the plan copies the result's `ticket` URL into the node,
  and the orchestrator uses that request instead of creating a ticket.
- A check `unknown` keeps the node `waiting_on_inputs` until it is investigated.
- A closed ticket completes nothing.
  A node whose ticket is closed but whose check is not `done` stays incomplete,
  such as a certificate issued for the wrong hostname,
  or `java17_upgrade(repo1)` while the repo1 mirror does not build green on Java 17.

See [Relationship to planning](data-readiness.md#relationship-to-planning).

## The plan file

`data/<tla>/plan.yaml` holds the nodes, their edges, each node's status and `ticket`,
and the fingerprints of the slices each node reads.
Nobody edits it by hand: the planner owns every field except `ticket`,
which the orchestrator sets once with `rp-schema ticket set`.
[Plan](data-plan.md) describes the file: its fields, the order of the status rules, and who writes `ticket`.
The planner never reads ticket state, so the plan is a function of the repository's data.

### The plan never forgets

Regenerating the plan merges by node key.
It never deletes a node:

- A node whose task trigger goes away,
  for example when the `capability_disposition.directory_lookup` item changes from `replace` to `retire`,
  is kept as `withdrawn`.
- A node's fingerprints track the current ones until it is complete.
  They exclude the fields sourced from the node's own task id, so completing a task does not make its own follow-up.
- A `complete` node whose fingerprints no longer match has its checks looked up again.
  It stays `complete` meanwhile, so what depends on it isn't held back,
  at the risk that dependent work starts shortly before a check fails.
  `rp-schema readiness` lists the checks, with the fingerprints to copy into each finding.
  Once every check is `done` or `not_needed` against the current fingerprints, the node takes them.
  A finding made before the change doesn't count.
  A result with no finding (a `performer: extraction` check, or a `first_environment` default) always counts.
- A `complete` node with a check that is no longer `done` or `not_needed` gets a follow-up node with the next `n`.
  The follow-up requires its predecessor, and dependents wait on the latest follow-up that is not `withdrawn`.
  Until it is complete, a `done` made before the inputs changed doesn't count for it either,
  and `rp-schema readiness` lists the check.
  A made Decision whose items change gets its follow-up this way, with no lookup.

### When the planner runs

The planner runs last in the shared-context pass, after extraction and the target-state agent,
on every change to `data/<tla>/` other than `plan.yaml` and `reports/`, and on every change to `reference/`.
CI runs it too, and fails when the committed `plan.yaml` is out of date.
A TLA with neither `target_state.yaml` nor `plan.yaml` is still in discovery and passes;
one with only one of the two fails.

## Creating tickets

Only the orchestrator creates tickets; no agent does.
It creates a node's ticket when the node becomes `planned`, unless the node already has a `ticket`.
It closes a decision ticket when its node is `complete` or `withdrawn`.
A node that is `waiting_on_inputs` and has no ticket gets none until it is `planned`.
A node that falls back to `waiting_on_inputs` keeps the ticket it has (see [Tickets](data-plan.md#tickets)).
The orchestrator adds a ticket relationship for each edge once both of its nodes have tickets,
so the ticket relationships are a projection of `plan.yaml`.

The orchestrator reads ticket specs, not the data.
`rp-schema tickets <tla>` prints a JSON array with a ticket spec for each node, in plan order: its `node` name,
its key fields, `status` and `ticket`, its `requires` edges each with the other node's `ticket`
(null when it has none),
the `slices` it reads with their contents and fingerprints, without the fields sourced from its own task id,
its `executor` from the task catalog: a skill path, or a human `role` and `instructions`
(null for a decision ticket),
and its `responsible` role: a human task's `role`, or the catalog entry's `responsible` or its default.
By default it prints only `planned` nodes with no `ticket`; `--all` prints every node, `withdrawn` included.
It writes nothing, and it prints nothing and fails while `plan.yaml` is missing or out of date.
Once the orchestrator creates a ticket, `rp-schema ticket set <tla> <node> <url>` records its URL in `plan.yaml`,
changing nothing else.
It refuses an unknown node, an empty URL, and a node that already has a different `ticket`;
setting the same URL again does nothing.

Each ticket records the slices of `target_state.yaml` that it reads,
together with the fingerprints it was written against.
They differ from the node's fingerprints in `plan.yaml`, which track the current ones until the node is complete.
When a planned node's fingerprints change, the orchestrator rewrites its ticket,
and a run that finds the ticket's fingerprints out of date stops.
A ticket's fingerprints, like its node's, exclude the fields sourced from its own task id,
so completing the task does not move them (see [Task Results](data-task-results.md)).
See [Slices and fingerprints](data-target-state.md#slices-and-fingerprints)
and [When the target state changes](flow-transformation.md#when-the-target-state-changes).

A ticket's scope is its target repository and the slices it reads.
It does not list files or exclusions, because the transformation skill defines what it changes.
Validation criteria also live in the skill.
See [The transformation contract](flow-transformation.md#the-transformation-contract).

## The schedule chart

`rp-schema schedule [--port N]` serves a Gantt chart of the task and decision catalogs on `127.0.0.1`.
It shows one representative application: one repository, DEV, UAT and PROD in that order, and every optional task on.
CKP is the default, with a switch for ACA.
Tasks and decision types raised only for the other platform are left out.
Each bar lasts its [`duration_days`](#the-task-catalog), and starts when everything it waits for has ended.
Durations are in working days, shown on [calendar dates](#dates-and-holidays).
Editing the catalogs and reloading the page shows the change.
The page can also [edit them](#editing-from-the-chart).

The page loads DHTMLX Gantt (the MIT edition) and BeerCSS from jsDelivr, at pinned versions,
so it needs a network connection.

Rows are in collapsible task groups, plus "Decisions", and colored by who does the work.
The critical path is marked, and selecting a bar lists what it waits for and why.
The timeline zooms by day, week or month.

The chart uses the planner's edges, with conditional `requires` entries treated as holding:
`requires` and the [transformations selector](#the-transformations-selector),
a decision type's derived and declared `requires`, `environments_in_order`, and the transformation chains.
Dimensions match as in [Ordering the work](#ordering-the-work).

These waits exist only in the chart.
They are never written to `plan.yaml`:

- **Decision, by data:** a task waits for every decision type that feeds a layer in its `reads`.
- **Decision, by trigger:** a task waits for the decision type its `applies_when` names,
  or for `capability_disposition` when its trigger is `capability_outcome`.
- **Deployed value:** a task that reads `provisioned` waits for `infrastructure_deployed`
  and `entra_onboarding` in the same environment.

### Dates and holidays

Day 0 is the first working day after today, so the dates move with the day the page is opened.
Weekends and the holidays in `reference/holidays.yaml` are not worked: they are shaded, and a bar stretches across them.
A bar that ends with a whole day ends on that day, not after a weekend that follows.

`reference/holidays.yaml` is a list of dates with names, edited by hand and not on the page.
List the weekday a holiday is observed on.
Dates exist only in the chart; `plan.yaml` has none.

### Arrows

An arrow runs from each bar to every bar that waits for it directly.
A solid arrow is a plain `requires` entry, which can be removed; a dashed one is read-only.
The selected bar's arrows are highlighted.

- **Hide arrows implied by a longer chain** is on at first.
  It hides an arrow when a chain of other visible bars already gives the same order.
  Bars in a collapsed group are not visible.
- **Only the selected bar's arrows** hides the rest.

The side panel lists every wait, whichever arrows are hidden.

### Editing from the chart

The page edits a task or decision type in two ways:

- `duration_days`: drag the end of a bar, or type it in the side panel.
  Only the working days covered count, in half days.
- Plain `requires` entries: draw an arrow from the end of one bar to the start of the bar that should wait,
  double-click a solid arrow to remove it, or use the side panel.
  A decision type can never be required ([decision tasks](#decision-tasks)).
  An arrow between two different environments is refused, because `requires` links matching ones.

Bars cannot be moved: a bar starts when what it waits for has ended.
With a keyboard, the arrow keys move between rows and Enter goes to the selected bar's side panel.

A change applies to the catalog entry, so to every environment's node of it.

Everything else is read-only and shows why: conditional `requires`, the `transformations` selector,
`environments_in_order`, transformation chains, a decision type's derived `requires`,
and the waits that exist only in the chart.

A change redraws the chart and shows the total length before and after.
Nothing is written until **Save**.
**Discard** drops the unsaved changes.
Save writes `reference/tasks.yaml` and `reference/decisions.yaml`, changing only the edited values;
review them as a normal git diff and pull request.
Save writes nothing, and shows the reason, when `rp-schema check` would reject the result, such as a cycle,
when `reference/holidays.yaml` is malformed, or when either file changed on disk after the page loaded it.
An entry that shares a `requires` list through a YAML anchor gets its own list when edited;
the others keep the shared one.

## What is not built yet

The task catalog `reference/tasks.yaml`, its `rp-schema check` rules, the `task` of every readiness check,
the decision catalog's `requires` field, the task catalog's `reads` field, the [`plan.yaml` model](data-plan.md),
and the planner exist.
`rp-schema plan [<tla>...]` merges into `data/<tla>/plan.yaml`, with `withdrawn` nodes, fingerprints and follow-ups,
and CI runs `rp-schema plan --check`.
`rp-schema tickets <tla> [--all]` prints ticket specs, and `rp-schema ticket set <tla> <node> <url>` records a ticket.
This is the only list of what the docs describe that does not exist yet:

- the extraction agent ([#182](https://github.com/coordt/replatforming/issues/182))
  and the target-state agent ([#183](https://github.com/coordt/replatforming/issues/183)),
  including writing `meta.fingerprints` with the planner's `fingerprint`;
- the phase gate ([#184](https://github.com/coordt/replatforming/issues/184)).
  Until then, the planner counts a Decision as `made` from its items and catalog `schema`, without the catalog `checks`;
  `rp-schema plan` fails on a decided answer that violates its schema;
- the orchestrator's ticket sync in Ariad ([#123](https://github.com/coordt/replatforming/issues/123));
- the agent that watches task tickets
  and copies their values to `evidence/tasks/` ([#189](https://github.com/coordt/replatforming/issues/189));
- the instructions for human tasks: every file in `docs/tasks/` is a stub,
  except those for the [data store move](#the-data-store-move) and
  for verification ([#191](https://github.com/coordt/replatforming/issues/191));
- the worked-example diagram in the [flow overview](flow-overview.md)
  ([#192](https://github.com/coordt/replatforming/issues/192));
- the transformation skills listed below,
  which the task catalog names ([#188](https://github.com/coordt/replatforming/issues/188)).

### Transformation skills

Delete a line when its file lands; `rp-schema check` fails until you do.

- `transformations/app_config_migration.md`
- `transformations/authz_replacement.md`
- `transformations/config_management.md`
- `transformations/data_store_pipelines.md`
- `transformations/data_store_schema.md`
- `transformations/database_engine_change.md`
- `transformations/eureka_replacement.md`
- `transformations/helm_values.md`
- `transformations/infrastructure_scaffold.md`
- `transformations/logging_update.md`
- `transformations/migrate_secrets.md`
- `transformations/mirror_repo.md`
- `transformations/probes_update.md`
- `transformations/repository_layout.md`
- `transformations/secret_management.md`

See [Deferred items](data-deferred.md).
