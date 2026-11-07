# A shared context

## Problem

- What data and tasks are required to completely move an application from an on-prem platform to an Azure platform?
- Our understanding of the "replatforming problem" is still evolving.
- Multiple teams are discovering new aspects of the problem at the same time, so we need a place to collaborate.
- We also want to work in parallel. In Ariad, workflows can be developed in parallel but have no shared context, and each workflow has one developer. Workspaces have shared context but can be managed by only one person.

## Proposal

- Use Ariad, and open up collaboration and shared context by storing them in a Git repository.
- A Git repository is used to store evidence, data, tools, reference material, skills, and any other instructions for use by humans and agents.
    - This shared context is used as input for workflows.
    - It provides an easy method of collaboration as our understanding of the replatforming problem deepens.

## Structure

- `data/`
    - `<tla>/` one directory per TLA
        - `evidence/` application-specific evidence submitted by humans or agents
        - `reports/` Agent-generated reports. You can regenerate these files if needed.
        - `decisions/` Human decisions about the discovered current state, one JSON file per decision (for example `directory_lookup.json`, `config.json`). See [Decisions](flow-discovery.md#decisions).
        - `{structured data files}` Structured data extracted from evidence.
- `docs/` Agent and human documentation about how things work
- `reference/` Reference material used by skills or agents, including the capability rules used to determine the target state, their configuration contracts, and the decision catalog. A human or automated process can update it.
- `skills/` Agent skills to provide guidance on how to perform specific tasks, including readiness checks and transformations
- `tools/` Custom tools to deterministically accomplish some tasks
- `workspace/` A directory whose contents Git ignores. Meant to be used as a place to clone other repositories temporarily.

## Shared context agents

- Two agents maintain the shared context. Both use deterministic tools in `tools/` to validate, merge, and compute.
    - Extraction agent: extracts data from evidence into data files. It runs on commits that touch `evidence/`, and writes `tla_info.yaml`, `current_state.yaml`, and `readiness.yaml`. It also runs for `readiness.yaml` when `target_state.environments` changes, because environment-scoped results are keyed by it. Those commits are not marked `[skip agents]`.
    - Decision agent: manages decisions and evolves the target state. It runs on commits that touch those three data files, `decisions/`, or `reference/`, and writes the `suggestions` in each decision file and `target_state.yaml`.
- Runs
    - Only one run happens at a time per TLA. Commits that arrive during a run wait for it, and the next run reads the latest state.
    - A run that changes nothing makes no commit.
    - A commit whose message contains `[skip agents]` triggers no run, like GitHub's `[skip ci]`. The next run still reads the whole tree, so it picks up the skipped changes.
    - The decision agent's own commits carry `[skip agents]`, because it writes to paths it watches. The extraction agent's commits do not, because they are the decision agent's input.
