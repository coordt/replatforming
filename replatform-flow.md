# Replatforming Flow

## Purpose

- Goal: move an application from an on-prem platform to Azure, using Ariad to orchestrate people and agents working together.
- End state: the application's target state has been reached and verified, and every ticket for the effort is closed with results recorded.

## A shared context

- Problem
    - What data and tasks are required to completely move an application from an on-prem platform to an Azure platform?
    - Our understanding of the "replatforming problem" is still evolving.
    - Multiple teams are discovering new aspects of the problem at the same time, so we need a place to collaborate.
    - We also want to work in parallel. In Ariad, workflows can be developed in parallel but have no shared context, and each workflow has one developer. Workspaces have shared context but can be managed by only one person.
- Proposal: use Ariad, and open up collaboration and shared context by storing them in a Git repository.
- A Git repository is used to store evidence, data, tools, reference material, skills, and any other instructions for use by humans and agents.
    - This shared context is used as input for workflows.
    - It provides an easy method of collaboration as our understanding of the replatforming problem deepens.
- Structure:
    - `data/`
        - `{tla/app}/` one directory per Application Team's application
            - `evidence/` application-specific evidence submitted by humans or agents
            - `reports/` Agent-generated reports. You can regenerate these files if needed.
            - `decisions/` Human decisions about the discovered current state, one JSON file per decision type (for example `directory_lookup.json`, `config.json`). See [Decisions](#decisions).
            - `{structured data files}` Structured data extracted from evidence.
    - `docs/` Agent and human documentation about how things work
    - `reference/` Reference material used by skills or agents, including the capability rules used to determine the target state, their configuration contracts, and the decision catalog. A human or automated process can update it.
    - `skills/` Agent skills to provide guidance on how to perform specific tasks, including readiness checks and transformations
    - `tools/` Custom tools to deterministically accomplish some tasks
    - `workspace/` A directory whose contents Git ignores. Meant to be used as a place to clone other repositories temporarily.

## Observable communication

- Parties involved
    - BSC engineers: do the work and write the skills and automation.
    - BSC delivery owners: manage delivery and need to see what is done and what is left.
    - Application Team: the customer team that owns the application.
    - Customer project managers: need to see the status of the effort.
    - Ariad: requires a method for others to communicate with it, and it needs to communicate its progress and feedback. Webhooks and tickets can trigger Ariad, and tickets carry its status updates.
- Requirements
    - BSC delivery owners and customer project managers can see the status of what is done and what is left to do across multiple workflows and tasks that need both human and agent completion.
    - Humans and agents can both record what work was completed.
    - Humans and agents can both do work in the same flow.
    - Ariad can trigger a workflow when work is available.
- Two-pronged approach: Git webhooks and the customer's ticketing system
    - The customer's ticketing system provides a common method for scheduling work, providing proof of work, assigning work, and providing visibility into the status of a replatforming effort.
    - Git webhooks trigger the shared context manager to determine whether the changes require tickets that trigger workflows.

## Phases

- Discovery: gather evidence of the current state, then evolve the target state through decisions until it settles
- Planning & orchestration: map the difference between the current and target state to transformations, order them, and create the tickets for them
- Transformation: carry out the transformations and verify the target state was reached

### Principles

- Coordinate only through data. Transformations never reference or call each other; they coordinate through `evidence/`, `decisions/`, `target_state.yaml`, and ticket relationships.
- Configuration is a concept separate from the configuration transformation. Capability rules declare the configuration they need, decisions bind it to concrete names and stores, and transformations only apply the result.

## Discovery phase

- Actors: the Application Team and automated investigations provide evidence; the shared context manager extracts data from it; BSC engineers run and maintain the investigations.
- Output: structured data files in `data/{app}/` describing the application, its current state, its readiness, and its target state.
- Process
    - Evidence is stored raw in `data/{app}/evidence`.
    - Evidence comes from known external sources and automated investigations.
    - The shared context manager extracts data from the evidence into structured data files.
- Current state discovery
    - Ingest external evidence, for example
        - Solution Design Document (SDD)
        - ServiceNow CMDB record
        - Permit to Build
        - Configuration keys for App Config
        - Vulnerability Scan
    - Trigger repo investigations, for example
        - Description and summary
        - Dependencies
        - Database coupling
        - Configuration keys
        - Runtime behavior
    - Repository investigations write their findings into `data/{app}/evidence`.
    - Data is extracted into
        - `data/{app}/app_info.yaml`
        - `data/{app}/current_state.yaml`, including a trace from each configuration key to its consumers and from each consumer to its capability
- Readiness investigations. What parts have already been done?
    - Readiness investigations are skills in `skills/`. They can run at any time; their findings are evidence and may be cited by decision suggestions.
- Target state evolution. The target state evolves as decisions are made; each decision can alter the target state and open new decisions. See [Decisions](#decisions).
    - The shared context manager runs one idempotent pass on every commit that touches `evidence/`, `decisions/`, or `reference/`. The pass:
        - applies the capability rules in `reference/` to the current state and `decided` values to produce target capabilities (for example, "directory lookup: LDAP → Microsoft Graph")
        - collects the configuration contracts of the target capabilities: logical settings with purpose, sensitivity hint, and required flag, never values
        - derives retired keys: keys whose only consumers belong to retired capabilities are suggested for removal
        - raises, refreshes, marks stale or obsolete, and revives decisions using the triggers in the decision catalog
        - writes `data/{app}/target_state.yaml`; values derived from a decision cite its id
        - opens and closes decision tickets
    - The config-mapping decision binds every logical setting to a concrete name, store (App Config, Key Vault, or workload identity), and sensitivity, and confirms removals. `target_state.yaml` is the single source of these names for every transformation.
    - Settled when no decision is open or stale and rerunning the pass changes nothing. The pass then records `settled: true` and the fingerprint of its inputs.
- Readiness assessment. Once the target state is settled, compare readiness evidence against it.
    - Data is extracted into `data/{app}/readiness.yaml`
    - A finding that changes a decision's inputs makes it stale and returns discovery to the loop.
- Done when: `app_info.yaml`, `current_state.yaml`, `readiness.yaml`, and `target_state.yaml` exist for the application and have no unknowns, and the target state is settled.

### Decisions

- A decision is a choice a human must make about a discovered current state, for example, which configuration key holds a sensitive value. Discovery may suggest an answer; the human has the final say.
- Not the same as an open question (`open_questions_url`): open questions are gaps in discovery or investigation; decisions are choices about what was discovered.
- Types of decisions are predictable and are defined in a catalog in `reference/`. Each catalog entry has a trigger (what indicates the decision is required) and a schema. The pass raises each instance as an item in one file per decision type, `data/{app}/decisions/{decision}.json`. Decision files are JSON, unlike the YAML data files, so the browser-based decision tool can read and write them natively without a server. Humans may add decisions by hand.
- A decision file may hold many items (for example, a table of config keys, each with a suggestion), but every decidable item shares one rule:
    - `suggested`: the agent's suggestion, with the evidence for it.
    - `decided`: the human's answer. Absent until set, an item with no `decided` is open. Accepting a suggestion means writing its value into `decided`. Consumers read only `decided`.
- A decision is settled when every item has a `decided` value, and the decision is not stale.
- Who decided and when comes from Git history. The decider may vary; a BSC team member records the decision by committing it.
- Cause and effect: each decision records `raised_by`: the catalog trigger ID, the inputs that fired it (other decision IDs, current-state fields, evidence references), and a fingerprint of those inputs. On each pass:
    - Same fingerprint: no change. Open items get a refreshed `suggested`.
    - Different fingerprint: the decision is marked `stale`. A decided item whose fresh suggestion differs gets `new_suggestion`; `decided` is never overwritten. A human clears `stale` by confirming or changing `decided`.
    - Trigger no longer fires: the decision is marked `obsolete`. It stays as a record, is not required, and consumers ignore its `decided` values.
    - Trigger fires again on an obsolete decision: the same file is revived as `stale`, keeping the earlier `decided` for a human to confirm or change.
    - A changed decision changes the inputs of downstream decisions, so revisions cascade through the same mechanism.
- Tickets are the request channel: the pass opens one ticket per open or stale decision. The ticket closes when the decision is settled, or as "no longer required" when it becomes obsolete. The Git commit, not the ticket, is the decision.
- A tool in `tools/` is the single implementation of the pass's decision handling. It validates each file against its catalog schema, tolerates missing or malformed fields by reporting them as errors, and reports open, stale, and obsolete decisions.
- TODO: The capability rules with configuration contracts and the decision catalog in `reference/`, and the pass tool in `tools/`, still need to be written.
- Decisions can also arise in Planning and Transformation (including from readiness results). They use the same files and mechanism and return discovery to the loop; affected tickets are handled as described in the [Transformation phase](#transformation-phase).

## Planning & orchestration phase

- Actors: Ariad (an agent or workflow) plans; tickets are the hand-off to humans and agents.
- Output: tickets for the transformations, each with a human or agent target and its relationships to other tickets.
- Requires a settled target state (`settled: true`).
- Map the difference between current and target capabilities to transformations.
- Determine the order of operations. Dependencies come only from runtime producer→consumer links recorded in `target_state.yaml` (for example, a Key Vault secret must exist before deployment verification of its consumer). Code transformations otherwise run in parallel, and a final verification ticket depends on all of them.
- Create tickets for the transformations that include human or agent targets and the ticket relationships. Each ticket records the `target_state.yaml` sections it reads and their fingerprint.
- Done when: every required transformation has a ticket, and the order is recorded as ticket relationships.

## Transformation phase

- Actors: an agent or workflow orchestrates each transformation; individual steps are completed by humans and agents.
- Output: updated tickets with results, and new evidence or data written to `data/{app}/`.
- A transformation is a series of steps to complete a specific outcome using the data in the `data/{app}/` directory as inputs. Transformations are skills in `skills/`.
- A transformation is triggered when a ticket is available for work (all blockers are done).
- Transformations read concrete configuration names and stores from `target_state.yaml` and never invent them. Capability transformations (for example, LDAP → Microsoft Graph) and configuration or secret transformations read the same entries.
- A transformation never extends the target state. A newly discovered need (for example, a consumer discovery missed) is written to `data/{app}/evidence/` and returned as a blocker; the pass handles it through decisions.
- When the target-state sections a ticket reads change, using the same fingerprint mechanism as decisions:
    - an open ticket is marked stale and blocked
    - a done ticket gets a follow-up ticket
    - a ticket whose transformation is no longer required is marked obsolete
- A transformation is orchestrated by an agent or workflow, and individual steps are completed by humans and agents.
    - Tickets are used to hand off between an agent and a human.
    - When an agent requires a human to complete a step, it creates a ticket.
    - The human completes the ticket and adds any required information to the ticket if necessary.
    - The agent monitors the ticket and continues when the ticket is closed.
- At completion, the triggering ticket is updated with the results, and any new evidence or data is written to `data/{app}/`.
- Verification: confirm the target state in `target_state.yaml` was reached.
- Done when: all transformation tickets are closed, and the target state is verified.
