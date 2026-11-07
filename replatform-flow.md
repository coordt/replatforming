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
        - `<tla>/` one directory per TLA
            - `evidence/` application-specific evidence submitted by humans or agents
            - `reports/` Agent-generated reports. You can regenerate these files if needed.
            - `decisions/` Human decisions about the discovered current state, one JSON file per decision (for example `directory_lookup.json`, `config.json`). See [Decisions](#decisions).
            - `{structured data files}` Structured data extracted from evidence.
    - `docs/` Agent and human documentation about how things work
    - `reference/` Reference material used by skills or agents, including the capability rules used to determine the target state, their configuration contracts, and the decision catalog. A human or automated process can update it.
    - `skills/` Agent skills to provide guidance on how to perform specific tasks, including readiness checks and transformations
    - `tools/` Custom tools to deterministically accomplish some tasks
    - `workspace/` A directory whose contents Git ignores. Meant to be used as a place to clone other repositories temporarily.
- This document owns the process. [`replatform-data.md`](replatform-data.md) owns the schemas and the rules for data, decisions, and gates.

### Shared context agents

- Two agents maintain the shared context. Both use deterministic tools in `tools/` to validate, merge, and compute.
    - Extraction agent: extracts data from evidence into data files. It runs on commits that touch `evidence/`, and writes `tla_info.yaml`, `current_state.yaml`, and `readiness.yaml`.
    - Decision agent: manages decisions and evolves the target state. It runs on commits that touch those three data files, `decisions/`, or `reference/`, and writes the `suggestions` in each decision file and `target_state.yaml`.
- Runs
    - Only one run happens at a time per TLA. Commits that arrive during a run wait for it, and the next run reads the latest state.
    - A run that changes nothing makes no commit.
    - A commit whose message contains `[skip agents]` triggers no run, like GitHub's `[skip ci]`. The next run still reads the whole tree, so it picks up the skipped changes.
    - The decision agent's own commits carry `[skip agents]`, because it writes to paths it watches. The extraction agent's commits do not, because they are the decision agent's input.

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
    - The customer's ticketing system provides a common method for scheduling work, providing proof of work, assigning work, and providing visibility into the status of a replatforming effort. It varies by customer but always supports dependencies and webhooks. GitHub Issues is the fallback.
    - Git webhooks trigger the [shared context agents](#shared-context-agents), which determine whether the changes require tickets that trigger workflows.

## Phases

- Discovery: gather evidence of the current state, then evolve the target state through decisions, section by section, until it settles
- Planning & orchestration: map the difference between the current and target state to transformations, order them, and create the tickets for them
- Transformation: carry out the transformations and verify the target state was reached

### Principles

- Coordinate only through data. Transformations never reference or call each other; they coordinate through `evidence/`, `decisions/`, `target_state.yaml`, and ticket relationships.
- Configuration is a concept separate from the configuration transformation. Capability rules declare the configuration they need, decisions bind it to concrete names and stores, and transformations only apply the result.

## Discovery phase

- Actors: the Application Team and automated investigations provide evidence; the extraction agent extracts data from it; the decision agent manages decisions and the target state; BSC engineers run and maintain the investigations.
- Output: structured data files in `data/<tla>/` describing the application, its current state, its readiness, and its target state.
- Process
    - Evidence is stored raw in `data/<tla>/evidence`.
    - Evidence comes from known external sources and automated investigations.
    - The extraction agent extracts data from the evidence into structured data files.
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
    - Repository investigations write their findings into `data/<tla>/evidence`.
    - Data is extracted into
        - `data/<tla>/tla_info.yaml`, including the target regions and networks named in the Solution Design Document
        - `data/<tla>/current_state.yaml`, including a trace from each configuration key to its consumers and from each consumer to its capability
- Readiness investigations. What parts have already been done?
    - Readiness investigations are skills in `skills/`. They can run at any time; their findings are evidence and may be cited by decision suggestions.
- Target state evolution. The target state evolves as decisions are made; each decision can alter the target state and open new decisions. See [Decisions](#decisions).
    - Each decision agent run:
        - applies the capability rules in `reference/` to the current state and the human decisions to produce [target capabilities](replatform-data.md#target-capabilities) (for example, "directory lookup: LDAP → Microsoft Graph")
        - collects the configuration contracts of the target capabilities: logical settings with purpose, sensitivity hint, and required flag, never values
        - derives [retired configuration](replatform-data.md#retired-configuration): keys with at least one consumer, all of whose capabilities are retired, are suggested for removal
        - rewrites the suggestions in each decision file, using the triggers and suggestion definitions in the decision catalog
        - writes `data/<tla>/target_state.yaml`; values derived from a decision cite its item ID, and each section's fingerprint goes in `meta.fingerprints`
        - opens and closes decision tickets
    - The config decision binds every current key to a concrete name and store (Helm values, App Config, or Key Vault), and confirms removals. Contract settings join it as new items. `target_state.yaml` is the single source of these names for every transformation.
    - A section of the target state is settled when the [phase gate](replatform-data.md#phase-gate) reports it settled. Parts of a TLA can move ahead while other decisions are open.
- Readiness assessment. As sections settle, compare readiness evidence against them.
    - Data is extracted into `data/<tla>/readiness.yaml`
    - A finding that changes a suggestion makes the affected decisions stale and returns discovery to the loop.
- Done when: all decisions are made and the target state has no unknowns. See [Discovery complete](replatform-data.md#discovery-complete).

### Decisions

- A decision is a choice a human must make about a discovered current state, for example, which configuration key holds a sensitive value. The decision agent may suggest an answer; the human has the final say.
- Not the same as an open question (`open_questions_url`): open questions are gaps in discovery or investigation; decisions are choices about what was discovered.
- Decisions are predictable and are defined in a catalog in `reference/`. Each catalog entry has a trigger (what indicates the decision is required), a schema, and how to compute the suggestion. Humans may add items by hand.
- One decision, one file, one ticket. The ticket says a decision must be made and points to `data/<tla>/decisions/<decision>.json`, where it is made. A decision may hold many items (for example, one per config key).
- The decision agent owns the `suggestions` in a file; humans and the decision tool own the `decisions`. Status (open, decided, stale, or obsolete) is derived by comparing the two, so a changed decision cascades to downstream suggestions. See [Decisions](replatform-data.md#decisions) for the rules.
- Each decision records who made it in `decided_by`. A BSC team member commits it, and Git records when. The Git commit, not the ticket, is the decision.
- A TLA pins the version of `reference/` it uses, so a rule change doesn't rerun finished TLAs until the pin moves. See [Sections and fingerprints](replatform-data.md#sections-and-fingerprints).
- TODO: The capability rules with configuration contracts and the decision catalog in `reference/`, and the tools in `tools/`, still need to be written.
- Decisions can also arise in Planning and Transformation (including from readiness results). They use the same files and mechanism and return discovery to the loop; affected tickets are handled as described in the [Transformation phase](#transformation-phase).

## Planning & orchestration phase

- Actors: Ariad (an agent or workflow) plans; tickets are the hand-off to humans and agents.
- Output: tickets for the transformations, each with a human or agent target and its relationships to other tickets.
- A ticket can be created once every target-state section it reads is settled.
- Map the difference between current and target capabilities to transformations.
- Use `readiness.yaml` to decide what each prerequisite needs. See [Relationship to planning](replatform-data.md#relationship-to-planning).
- Determine the order of operations. Dependencies come only from the runtime [producer→consumer links](replatform-data.md#producer-consumer-links) recorded in `target_state.yaml` (for example, a Key Vault secret must exist before deployment verification of its consumer). Code transformations otherwise run in parallel, and a final verification ticket depends on all of them.
- Create tickets for the transformations that include human or agent targets and the ticket relationships. Each ticket records the `target_state.yaml` [sections](replatform-data.md#sections-and-fingerprints) it reads and their fingerprints.
- Done when: every required transformation has a ticket, and the order is recorded as ticket relationships.

## Transformation phase

- Actors: an agent or workflow orchestrates each transformation; individual steps are completed by humans and agents.
- Output: updated tickets with results, and new evidence or data written to `data/<tla>/`.
- A transformation is a series of steps to complete a specific outcome using the data in the `data/<tla>/` directory as inputs. Transformations are skills in `skills/`.
- A transformation is triggered when a ticket is available for work (all blockers are done).
- Transformations read concrete configuration names and stores from `target_state.yaml` and never invent them. Capability transformations (for example, LDAP → Microsoft Graph) and configuration or secret transformations read the same entries.
- A transformation never extends the target state. A newly discovered need (for example, a missed consumer discovery) is written to `data/<tla>/evidence/` and returned as a blocker; the agents handle it through decisions.
- When the target-state sections a ticket reads change, using the same fingerprint mechanism as decisions:
    - an open ticket is marked stale and blocked
    - a done ticket gets a follow-up ticket
    - a ticket whose transformation is no longer required is marked obsolete
- Tickets are used to hand off between an agent and a human.
    - When an agent requires a human to complete a step, it creates a ticket.
    - The human completes the ticket and adds any required information to the ticket if necessary.
    - The agent monitors the ticket and continues when the ticket is closed.
- At completion, the triggering ticket is updated with the results, and any new evidence or data is written to `data/<tla>/`.
- Verification: confirm the target state in `target_state.yaml` was reached.
- Done when: all transformation tickets are closed, and the target state is verified.
