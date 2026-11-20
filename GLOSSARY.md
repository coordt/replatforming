# Replatforming

Per-application (TLA) data files that record discovery, decisions, and readiness for moving applications to a new platform.

## Language

**Schema version**:
The number in a data file's `meta.schema_version` naming the version of the schema it conforms to. It goes up by one with each breaking change.
_Avoid_: Format version, data version

**Migration**:
A forward-only step that rewrites a data file from one schema version to the next.
_Avoid_: Upgrade, conversion

**Additive change**:
A schema change after which every previously valid data file is still valid. It needs no new schema version.
_Avoid_: Minor version, compatible change

**Breaking change**:
Any schema change that is not additive. It needs a new schema version and a migration.
_Avoid_: Major version, breaking release

**Sentinel**:
A reserved value (`unknown`, `pending_decision`, `create`) that stands in for a value a tool needs but the data does not yet hold. It is never a finding such as `none` or `absent`.
_Avoid_: Placeholder, null, default

**Reference file**:
A file under `reference/` that guides or configures one tool or skill. It is not versioned by the schema version.
_Avoid_: Catalog file, config file

**Lineage map**:
The record of how every target-state field gets its value, one row per field, grouped for human reading.
_Avoid_: Data flow map, field mapping, traceability matrix

**Origin**:
Where a target-state field's value comes from: Direct (a current-state or TLA info path), Decision (a named decision item), Rule (a rule in `reference/`), Derived (other target-state fields), or Task (a task result).
_Avoid_: Source, provenance, lineage

**Task id**:
A stable name for a unit of migration work, such as `entra_onboarding`. Origins and results files are addressed by it, never by a ticket number.
_Avoid_: Task type, job

**Task catalog**:
`reference/tasks.yaml`, the only list of task ids. Each task has a scope, an executor (a skill or a human role), a trigger, and the task ids it `requires`.
_Avoid_: Task list, work breakdown

**Node**:
One task instance in the plan, keyed by task id, the environment and repository its scope has, and a follow-up ordinal. Each node becomes one ticket.
_Avoid_: Step, job

**Requires**:
A task's declared dependency on another task. It is the only source of edges between nodes.
_Avoid_: After, blocks, depends on

**Plan**:
`data/<tla>/plan.yaml`, the DAG of nodes and edges that a deterministic planner generates and Ariad syncs tickets to. It is never edited by hand.
_Avoid_: Schedule, roadmap

**Ticket**:
One instance of a task id, done by a human or an agent. It is the ticketing-system record of one node. An environment-scoped task has one ticket per environment.
_Avoid_: Issue, request

**Task result**:
A value that exists only after a ticket is done, such as a generated client ID, recorded with the ticket's URL in `task_results/<task_id>.yaml`. Only results that are the Origin of a target-state field are recorded.
_Avoid_: Task output, evidence

**Rule**:
A definition in a `reference/` data file that computes or looks up a target-state value from its inputs, such as the on-prem network table or the capability catalog `capabilities.yaml`. Prose guidance, and a file that only suggests a decision's answer, are not Rules.
_Avoid_: Policy, mapping

**Capability**:
What a repository's code does, never the mechanism that does it, named by an id from the capability catalog `reference/capabilities.yaml` (for example `directory_lookup`). Each capability the code has is retained, replaced (same capability, new mechanism) or retired, by one `capability` decision per TLA.
_Avoid_: Feature, function

**Mechanism**:
The library, platform feature or protocol that implements a capability, such as `ldap` or `microsoft_graph` for `directory_lookup`. The current state records the mechanisms in use; a `replace` decision names the target one.
_Avoid_: Implementation, technology

**Current state**:
What discovery finds as it is now, including infrastructure already deployed for the move.
_Avoid_: Before state, source state

**Gap**:
A target-state field with no defined Origin. A field waiting on an undecided decision is not a Gap.
_Avoid_: Missing mapping, orphan field

**Blocked field**:
A target-state field whose Origin is Derived, directly or through other Derived fields, from a Gap. It has an Origin, so it is not itself a Gap, but it can't be filled until the Gap is closed.
_Avoid_: Transitive Gap, derived Gap
