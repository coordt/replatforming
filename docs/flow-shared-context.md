# A shared context

## The problem

Moving an application from an on-prem platform to Azure involves a large set of data and tasks,
and the team's understanding of that "replatforming problem" is still changing.
Several teams are discovering new aspects of it at the same time, so they need one place to collaborate.

They also need to work in parallel.
In Ariad, workflows can be developed in parallel, but they share no context and each workflow has one developer.
Workspaces do share context, but only one person can manage one.

## The approach

The flow uses Ariad and moves collaboration and shared context into a Git repository.
The repository stores evidence, data, tools, reference material, skills,
and any other instructions that humans and agents use.
Workflows take this shared context as input.
Because it is a Git repository, people can work on it together as their understanding of the problem improves.

## Repository structure

| Path | Contents |
|---|---|
| `data/<tla>/` | One directory per TLA (the application's three-letter identifier). |
| `data/<tla>/evidence/` | Application-specific evidence submitted by humans or agents. |
| `data/<tla>/reports/` | Reserved for future reports for humans. Nothing writes it yet. Anything put here must be possible to regenerate, and no agent, gate, or ticket reads it. |
| `data/<tla>/decisions/` | The Decisions about the discovered current state, one JSON file per decision type (for example `graph_access.json` or `config.json`). See [Decisions](flow-discovery.md#decisions). |
| `data/<tla>/*.yaml` | Structured data extracted from evidence. |
| `docs/` | Documentation for agents and humans about how things work. |
| `reference` | Material used by skills and agents: the capability catalog `capabilities.yaml` with its configuration contracts, the other Rules that determine the target state, and the decision catalog. A human or an automated process can update it. |
| `skills/investigation` | Agent skills for the investigations. Transformation skills are [not built yet](flow-planning.md#what-is-not-built-yet). |
| `skills/discovery` | Agent skills for the judgment steps of discovery, such as the [target-state judgment](../skills/discovery/target-state.md). |
| `skills/` | Agent skills that other skills use, such as [`cgc-cli`](../skills/cgc-cli/SKILL.md). |
| `tools/` | Custom tools that complete some tasks deterministically. |
| `workspace/` | A directory whose contents Git ignores, meant for temporarily cloning other repositories. |

![Repository tree: who writes each path and which paths trigger which agent](images/repository-tree.drawio.svg)

## The shared context agents

Two agents maintain the shared context.
Both use the deterministic tools in `tools/` to validate, merge, and compute.

**The extraction agent** extracts data from evidence into data files.
It runs on commits that touch `evidence/` and writes `tla_info.yaml`, `current_state.yaml`, `readiness.yaml`,
and the [task results](data-task-results.md) in `task_results/`.
It also runs for `readiness.yaml` when `target_state.environments` or a repository's `will_migrate` changes,
because results are keyed by environment and migrating repository.
Its commits are not marked `[skip agents]`, because they are the target-state agent's input.

The deterministic part of extraction is `rp-schema extract <tla> [FILE...] [--all]`.
It maps evidence paths with a fixed format to one slice of one output each:

- `evidence/capability-<id>.md`: the `current_state` capabilities entries for that capability,
  copied from the report's trailing YAML block (see [Capability evidence](flow-discovery.md#capability-evidence)).
  While `current_state.yaml` doesn't exist, the reports stay pending:
  the run still succeeds and writes `readiness.yaml`, and a later run picks them up.
- `evidence/tasks/<task_id>/<environment>.yaml`: `task_results/<task_id>.yaml` `environments[<environment>]`
  (see [How results are populated](data-task-results.md#how-results-are-populated)).
- `evidence/readiness/`: the check's result in `readiness.yaml`
  (see [Readiness findings](data-readiness.md#readiness-findings)).
  Every run rebuilds this file whole, whichever `FILE` it names, because its results also depend on the target state,
  the investigation reports and the task results.

Every other evidence file is the extraction skill's.
With no `FILE`, the command extracts the files that are new, changed or deleted according to the `meta.sources` ledger
(see [Metadata](data-conventions.md#metadata)); `--all` ignores the ledger.
It checks everything before writing anything, never commits, and refuses data whose schema version is not current:
run `rp-schema migrate` first and commit the migration separately ([ADR 0020](adr/0020-migrations.md)).

**The target-state agent** suggests answers for decision items and computes the target state.
It never answers an item: only humans decide.
It starts at TLA intake: a missing `current_state.yaml` reads as one with no records,
and a missing `readiness.yaml` as one with no results.
It writes neither.
Until the investigations are complete, a Decision with no items isn't `made`
(see [Decision status](data-decisions.md#decision-status)).
It runs on commits that touch the three data files above, `task_results/`, `decisions/`, or `../reference`.
It writes the `suggestions` in each decision file and writes `target_state.yaml`.
Its own commits carry `[skip agents]`, because it writes to paths it watches.

As its last step, the target-state agent runs the planner in `tools/`,
which regenerates `plan.yaml` from `target_state.yaml`, `readiness.yaml`, `decisions/`, the previous `plan.yaml`,
and the catalogs in `reference/`.
Task results reach the plan only through `target_state.yaml`.
It never reads ticket state.
CI runs the planner too, and fails when the committed `plan.yaml` is out of date.
A TLA with neither `target_state.yaml` nor `plan.yaml` is still in discovery and passes;
one with only one of the two fails.
The orchestrator (Ariad) syncs tickets from the plan: it reads ticket specs with `rp-schema tickets <tla>`,
which refuses while `plan.yaml` is out of date,
and records each new ticket's URL with `rp-schema ticket set <tla> <node> <url>`.
See [Planning and orchestration](flow-planning.md#the-plan-file)
and [Creating tickets](flow-planning.md#creating-tickets).

```mermaid
flowchart LR
    EV["evidence/"] --> EA["Extraction agent"]
    EA --> TLA["tla_info.yaml"]
    EA --> CUR["current_state.yaml"]
    EA --> RDY["readiness.yaml"]
    EA --> TR["task_results/"]
    TLA --> DA["Target-state agent"]
    CUR --> DA
    RDY --> DA
    TR --> DA
    DEC["decisions/ (human decides)"] --> DA
    REF["reference/"] --> DA
    DA --> SUG["decisions/ (ai suggestions)"]
    SUG --> DEC
    DA --> TS["target_state.yaml"]
    TS --> PL["Planner"]
    PL --> PLAN["plan.yaml"]
    TS -.->|"environments changed"| EA
```

### How runs behave

- Only one run happens at a time per TLA.
  A commit that arrives during a run waits for it, and the next run reads the latest state.
- A run that changes nothing makes no commit.
- A commit whose message contains `[skip agents]` triggers no run, in the same way that `[skip ci]` works on GitHub.
  The next run still reads the whole tree, so it picks up the skipped changes.
