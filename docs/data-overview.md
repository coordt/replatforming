# Replatform discovery data model proposal

This document proposes the canonical model for replatforming on-prem applications to Azure.

## Evidence-First Architecture

The core principle is that all migration decisions must be evidence-based.

- Evidence is gathered first and stored in `evidence/`.
- Structured data is extracted from that evidence.
- Decisions evolve the target state from that data.
- Rendered summaries are views of this data.

This information is stored per TLA in the following files under `data/<tla>/`:

| File | Contents |
| --- | --- |
| `tla_info.yaml` | Metadata about the TLA that can be derived from existing static sources such as ServiceNow and a Solution Design Document. It also holds the target regions and networks those sources name. See [TLA Info](data-tla-info.md#tla-info) |
| `current_state.yaml` | Data found from deep dives on the existing infrastructure and code. It should provide a comprehensive description of the current state, including hints on where replatforming work is required. See [Current State](data-current-state.md#current-state) |
| `target_state.yaml` | Data representing the desired target state when the replatforming is complete. Fully computed, never edited by hand. See [Target State](data-target-state.md#target-state) |
| `decisions/` | Human decisions about the discovered current state, one JSON file per decision, such as `config.json`. Each item has a suggestion written by the decision agent and a decision written by a human. The target state evolves as they are made. See [Decisions](data-decisions.md#decisions) |
| `readiness.yaml` | Investigated status of external prerequisites for the target state, such as the Isolation Zone, app registration, certificates, and firewall requests. See [Readiness](data-readiness.md#readiness) |
| `task_results/` | Values that exist only after a migration task runs, such as the Entra client ID, one file per task id. Extracted from `evidence/tasks/`. See [Task Results](data-task-results.md#task-results) |
| `evidence/` | application-specific evidence submitted by humans or agents |
| `reports/` | Output for humans, written by the planning agent from `target_state` and the gate results. You can regenerate these files if needed. No agent, gate, or ticket reads them. |

The files are split by group because different actors (the extraction agent, the decision agent, humans) write them at different times. Splitting avoids merge conflicts between parallel writers and keeps each file small as the number of repositories grows.
