# Replatforming

Per-application (TLA) data files that record discovery, decisions,
and readiness for moving applications to a new platform.

## Language

### Schema and versioning

**Schema version**: The number in a data file's `meta.schema_version` naming the version of the schema it conforms to.
It goes up by one with each breaking change.
_Avoid_: Format version, data version

**Additive change**: A schema change after which every previously valid data file is still valid.
It needs no new schema version.
_Avoid_: Minor version, compatible change

**Breaking change**: Any schema change that is not additive.
It needs a new schema version and a migration.
_Avoid_: Major version, breaking release

**Migration**: A forward-only step that rewrites a data file from one schema version to the next.
_Avoid_: Upgrade, conversion

**Sentinel**: A reserved value (`unknown`, `pending_decision`, `pending_task_result`, `create`) that stands in
for a value a tool needs but the data does not yet hold.
It is never a finding such as `none` or `absent`.
_Avoid_: Placeholder, null, default

**Reference file**: A file under `reference/` that guides or configures one tool or skill.
It is not versioned by the schema version.
_Avoid_: Catalog file, config file

### Lineage

**Current state**: What discovery finds about the legacy system as it is now.
Target networks already deployed before the move go in `tla_info.deployed_networks`,
and values deployed by the migration go in task results (ADR 0021).
_Avoid_: Before state, source state

**Current environment**: A deployed place named in `current_state.environments`, such as `DEV`, `UAT`, or `PROD`.
_Avoid_: Environment (alone, where a target environment could be meant), source environment

**Target environment**: An environment named in `target_platform.environments`,
mapped from current environments by `environment_mapping`.
Every environment name in a decision item is a target environment.
_Avoid_: Environment (alone, where a current environment could be meant), new environment

**Config record**: One entry in a repository's `current_state` `config_items`: a config key the code reads,
as discovery found it.
A `config` decision item is a config item, never a config record.
_Avoid_: Config item

**Lineage map**: The record of how every target-state field gets its value, one row per field,
grouped for human reading.
_Avoid_: Data flow map, field mapping, traceability matrix

**Origin**: Where a target-state field's value comes from: Direct (a current-state or TLA info path), Decision
(one item field of a decision type, `<decision type>.<item_field>`, read from the matching item's answer,
never its suggestion), Rule (a rule in `reference/`), Derived (other target-state fields), or Task (a task result).
_Avoid_: Source, provenance, lineage

**Rule**: A definition in a `reference/` data file that computes or looks up a target-state value from its inputs,
such as the on-prem network table or the capability catalog `capabilities.yaml`.
Prose guidance, and a file that only suggests an item's answer, are not Rules.
_Avoid_: Policy, mapping

**Gap**: A target-state field with no defined Origin.
A field waiting on an item that is not `decided` is not a Gap.
_Avoid_: Missing mapping, orphan field

**Blocked field**: A target-state field whose Origin is Derived, directly or through other Derived fields, from a Gap.
It has an Origin, so it is not itself a Gap, but it can't be filled until the Gap is closed.
_Avoid_: Transitive Gap, derived Gap

**Layer**: One of the three parts of the target state for one environment, `infrastructure`, `application`,
or `provisioned`.
Each layer is gated separately.
_Avoid_: Part, tier, half

**Provisioned layer**: The layer holding the target-state values that can't be known
until an environment's infrastructure or app registration exists, and the values derived from them: `flows`,
each token `audience`, each data store's `deployed_endpoint`, and each `from_deployment` `azure` network.
A task waits for them only if it reads this layer.
_Avoid_: Deployed layer, results layer, runtime layer

**Slice**: The fields of one layer for one environment and, in the application layer, one repository,
named `infrastructure.<environment>`, `provisioned.<environment>`, or `application.<environment>.<repository>`.
TLA-level fields such as `environments` belong to every slice.
A slice is the unit a fingerprint covers.
_Avoid_: Section, part, cell

**Settled**: A slice is settled when every Decision that feeds it is `made`, it has no empty, `unknown`,
`pending_decision`, or `pending_task_result` value, and rerunning the target-state agent changes nothing.
A slice is settled for a node when it is settled once the fields sourced from the node's own task are ignored.
Planning counts other `pending_task_result` values as unsettled; whether a layer passes,
and so whether discovery is complete, ignores them.
_Avoid_: Ready, resolved, final

### Decisions

**Decision type**: An entry in the decision catalog `reference/decisions.yaml`: its question, decision trigger,
item schema, suggestion method, the target-state fields it feeds, its gate checks, and its duration.
It is the same for every TLA.
_Avoid_: Catalog entry, potential decision, decision point, decision definition, decision model

**Decision trigger**: A decision type's rule for which items exist:
one item per member of its `for_each` while every `when` condition holds.
Each decision type has exactly one, so it has no name of its own.
_Avoid_: Trigger (alone)

**Decision**: One decision type applied to one TLA: the file `data/<tla>/decisions/<decision type id>.json`,
the one node of its decision task, and at most one ticket.
It is `proposed` while some item is `open` or `stale`, `made` when it passes the phase gate,
and `obsolete` when every item is.
With no items, it is `proposed` until every investigation and everything it requires is complete.
_Avoid_: Decision file, decision instance

**Decision item**: One question inside a Decision, with a stable id that starts with its decision type id,
such as `capability_disposition.directory_lookup`.
It is `open`, `decided`, `stale`, or `obsolete`.
Short form: item.
An item is never called "a decision".
_Avoid_: Decision, question, entry

**Item field**: One field of an item's schema.
Suggestions and answers share the item fields.
_Avoid_: Decision field, property

**Suggestion**: The target-state agent's proposed values for one item.
It is never an Origin.
_Avoid_: Recommendation, default

**Answer**: A human's recorded entry for one item, with `decided_by` and `fingerprint`,
stored in the file's `answers` map.
Only humans answer.
_Avoid_: Decision, choice, response

**Target-state agent**: The agent that writes the suggestions in every Decision and computes `target_state.yaml`.
It never answers an item.
_Avoid_: Decision agent

**Phase gate**: The read-only check that reports, per layer and environment, which Decisions are `made`,
which readiness checks pass, and whether the Discovery phase is complete.
"Phase" means a phase of the flow, not of the plan, which has none.
_Avoid_: Gate, readiness gate, validation

**Gate check**: A prose check in a decision type's `checks:` that the phase gate runs across items and files.
_Avoid_: Rule, check (alone)

**Readiness check**: An entry in `reference/readiness-checks.yaml` that asks, at a scope,
whether the work of the one task it names is needed and done,
such as whether the Isolation Zone exists or a repository builds on Java 17.
Every task except a decision task is named by at least one (ADR 0023).
_Avoid_: Check (alone), readiness gate

**Readiness finding**: One observation that answers a readiness check at one scope, with its source and basis,
stored under `evidence/readiness/`.
Extraction turns it into the check result.
_Avoid_: Result, evidence (alone)

**Check result**: A readiness check's status for one scope, recorded in `readiness.yaml`.
It comes from investigation, or, while there is no finding,
from the check's `first_environment` value in the first of several environments or else its `missing_finding` default.
_Avoid_: Readiness, check (alone)

### Capabilities

**Capability**: What a repository's code does, never the mechanism that does it,
named by an id from the capability catalog `reference/capabilities.yaml` (for example `directory_lookup`).
Each capability the code has is retained, replaced
(same capability, new mechanism) or retired, by one `capability_disposition` item per TLA.
_Avoid_: Feature, function

**Mechanism**: The library, platform feature or protocol that implements a capability,
such as `ldap` or `microsoft_graph` for `directory_lookup`.
The current state records the mechanisms in use; a `replace` answer names the target one,
or for `edge_routing` one for each inbound route.
_Avoid_: Implementation, technology

**Missing capability**: A capability that code does but the capability catalog does not yet list,
described by what the code does, never by mechanism.
_Avoid_: Capability gap, Gap

### Identity

**External user**: A caller from outside the organization,
recorded as `caller_type: external_user` on a current-state authorization rule.
It describes who calls, not how they authenticate.
_Avoid_: External identity, external identity provider

### Tasks and investigations

**Task id**: A stable name for a unit of migration work, such as `entra_onboarding`.
Origins and results files are addressed by it, never by a ticket number.
Tasks and decisions both use "type" for the kind and "id" for its name.
_Avoid_: Job

**Task catalog**: `reference/tasks.yaml`, the only list of task ids other than decision tasks.
Each task has a scope, an executor (a skill or a human role), a task trigger, the task ids it `requires`,
and a duration.
_Avoid_: Task list, work breakdown

**Responsible role**: The role answerable for a ticket, whoever does the work.
A human task's is its executor's role; a skill task or decision type may name one, and `bsc_team` is the default.
For a transformation, it reviews, pushes and merges the agent's work.
_Avoid_: Assignee, owner (alone)

**Duration**: The `duration_days` of a task or decision type:
the elapsed working days from when the work is ready to start until it is done, including waiting on other teams,
human review and merge.
One number covers every environment and repository.
The planner ignores it.
_Avoid_: Effort, estimate of work, lead time

**Task trigger**: A task's rule for whether it gets nodes: always,
when its Decision is `made` and a matching item is not `obsolete`,
or when a decided capability outcome lists it among its transformations.
_Avoid_: Trigger (alone)

**Task group**: A display label for related tasks in the task catalog, such as "Onboard to CKP".
Every task in the task catalog is in exactly one group; decision tasks have none.
A group orders and gates nothing; it is not a phase.
_Avoid_: Phase, stage, section

**Decision task**: The task for one decision type, with the decision type's id,
implied by `reference/decisions.yaml` rather than listed in the task catalog.
Its one node is the TLA's Decision, which is complete when the Decision is `made`.
Its `requires` are the decision type ids its `when` names,
in `decided:` conditions and in the `decisions:` list of `data:` conditions,
plus the decision type's optional `requires`.
An edge only `decisions:` names is skipped when the target Decision is obsolete.
_Avoid_: Decision node, decision ticket

**Transformation**: An agent-run task that makes a change:
its executor is a skill whose parent is a transformation skill.
Every task that is neither a transformation nor an investigation is a human task.
_Avoid_: Code transformation, change task

**Run outcome**: The one fixed value that says how a transformation run ended, such as `needs_review`.
It says who acts next, never that the node is complete.
_Avoid_: Outcome (alone), result, run status

**Investigation**: An agent-run task that only reads.
It is either a capability investigation or an inventory investigation,
depending on whether its findings would have a disposition.
_Avoid_: Discovery phase, analysis

**Capability investigation**: An investigation that collects the evidence for one capability,
so that its `capability_disposition` item can be decided.
_Avoid_: Repository investigation, investigation subskill

**Inventory investigation**: An investigation that collects inventory facts.
_Avoid_: Repository investigation, fact investigation, phase

**Inventory fact**: A finding about a repository that has no disposition, such as its framework or dependency list.
_Avoid_: Repository fact, fact

**External evidence source**: Where a discovery answer comes from when it lies outside the repository,
such as a scan report, the CMDB or a vendor's support dates.
No investigation produces it, and it has no disposition.
_Avoid_: External fact, outside evidence

**Data store move**: The tasks that move a `migrate` store's schema and data into its target data store,
triggered by the `data_storage` decision.
_Avoid_: Database migration, data migration

**Task result**: A value that exists only after a ticket is done, such as a generated client ID,
recorded with the ticket's URL in `task_results/<task_id>.yaml`.
A task has a results file only when some result in it is the Origin of a target-state field;
the file may also hold results that are not Origins.
_Avoid_: Task output, evidence

### Planning

**Plan**: `data/<tla>/plan.yaml`, the DAG of nodes and edges that a deterministic planner generates
and the orchestrator syncs tickets to.
Nobody edits it by hand; the orchestrator sets only each node's `ticket`.
_Avoid_: Schedule, roadmap

**Node**: One unit of planned work: a task id together with the environment and repository its scope has,
and a follow-up ordinal.
Its status is `waiting_on_inputs`, `planned`, `complete`, or `withdrawn`.
It has at most one ticket.
A node reads the slices its task's `reads` names; their fingerprints are the node's fingerprints.
_Avoid_: Step, job, task instance

**Requires**: A task's declared dependency on another task.
It is the only declared source of edges between nodes; the planner also generates `environments_in_order`,
`same_repository`, and `follow_up` edges.
A required task with no node is an error unless a named edge condition excludes it.
A task never requires a decision type; only decision types do.
_Avoid_: After, blocks, depends on

**Reads**: The layers a task's nodes depend on for their content, declared in the task catalog.
A node reads the slices of those layers for its own environment and repository,
and for every environment or repository its scope doesn't have.
_Avoid_: Inputs, consumes, uses

**Edge**: One entry in a node's `requires` in `plan.yaml`: the required node's key, the kind that produced it
(`requires`, `environments_in_order`, `same_repository`, or `follow_up`),
and the edge condition of a conditional `requires`.
_Avoid_: Link, dependency

**Edge condition**: A named condition on a `requires` edge, such as `consumes_secret`,
that lets the required task legitimately have no node, so a repository that consumes nothing does not wait.
_Avoid_: Guard, filter

**Follow-up**: The node with the next ordinal that the planner adds
when a readiness check of a `complete` node is no longer `done` or `not_needed`,
including on the new lookup that changed fingerprints call for.
A made Decision has no checks, so its node gets one when its items change.
It requires its predecessor, and dependents wait on the latest follow-up that is not `withdrawn`.
_Avoid_: Rework, reopen

**Transformation chain**: The total order the planner generates over the triggered transformations
that change one repository, application or infrastructure: `reference/tasks.yaml` order, then environment order.
Each transformation has an edge of kind `same_repository` to every earlier one,
so one repository's transformations run one at a time.
_Avoid_: Same-repository chain, transformation DAG

**Orchestrator**: The system that runs the plan's work and keeps its tickets, such as Ariad.
It reads the plan and decides no order.
_Avoid_: Executor (a task's skill or human)

**Ticket**: The ticketing-system record of one node.
_Avoid_: Issue, request

**Ticket spec**: What one node's ticket should hold: its key, status, edges,
the slices it reads with their fingerprints, its executor, and its responsible role.
_Avoid_: Ticket payload, projection
