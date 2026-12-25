---
name: task-catalog
description: Add, change or remove a task in this repo's task catalog (reference/tasks.yaml) by asking about the work in plain words. Use when someone says a replatforming step is missing, wrong or no longer done.
argument-hint: "[add|change|remove] [task]"
---

# Task catalog

The person knows the work; you know the catalog format.
Ask about the work in everyday words, one topic at a time, and turn the answers into fields yourself.
Show the fields you chose, with a sentence of reason for each one they did not state, and let the person correct them.

The format is owned by [The task catalog](../../../docs/flow-planning.md#the-task-catalog),
the header of `reference/tasks.yaml` and the `Task` model in `tools/rp-schema/rp_schema/models/catalogs.py`.
Read them before the first question.

`$ARGUMENTS` may name the branch and the task.
Run every command from the repo root.

## 1. Branch and measure

Work on a feature branch.
On `main`, run `git fetch origin main` and `git checkout -b feat/task-<id> origin/main`.
On another branch, ask whether the change belongs there.

Then record the schedule's total length and critical path, before any edit:

```bash
uv run --project tools/rp-schema python -c '
from pathlib import Path
from rp_schema.planner import load_catalogs
from rp_schema.schedule import schedule
catalogs = load_catalogs(Path("reference"))
for platform in ("ckp", "aca"):
    r = schedule(catalogs, platform)
    print(platform, r["total"], "days:", " > ".join(b["id"] for b in r["bars"] if b["critical"]))'
```

Done when you are off `main` and have both totals.

## 2. Make the change

Take one branch: [Add](#add), [Change](#change) or [Remove](#remove).

### Add

A **capability or inventory investigation**
(an agent that only reads code and reports)
follows [`docs/adding-a-capability.md`](../../../docs/adding-a-capability.md) instead of this list.
Every other agent task is a **transformation**: it changes a repository.
Read-only work that is neither is a person's task, or a gap to raise with the person.

Ask until each row has an answer:

| Ask | Fields |
| --- | --- |
| What is the task? | id, `group` |
| Who does it: a person (which team) or an agent? | `executor`; for an agent, `changes_repository` |
| For an agent's task: which team reviews and merges its work, if not BSC? | `responsible` (leave out for `bsc_team`) |
| Is it done once for the TLA, per environment, per repository, or per repository in each environment? Must DEV finish before UAT starts? | `scope`, `environments_in_order` |
| Does every application need it? If not, what makes it needed? | `trigger` |
| What has to be finished first? | `requires` |
| What can't start until it is finished? | the later tasks' `requires`; a decision type's `requires` in `reference/decisions.yaml` |
| Which settings does whoever does it need: Azure infrastructure, application configuration, values that exist only after deployment? | `reads` |
| How do you know it is done, and where would you look? | the readiness check's `question` and `discovery` |
| How many working days from ready to done, counting waiting and review? | `duration_days` (multiple of 0.5) |

Rules that shape the answers:

- A `trigger` is `always`, `capability_outcome`, or `applies_when` with an item pattern.
  The patterns are the `item_id` templates in `reference/decisions.yaml`.
- An unconditional `requires` works only when the required task is `always` or has the same trigger.
  Otherwise it needs `when`, and the only conditions are the `EdgeCondition` values in the model.
  When none fits, say which link can't be written and let the person choose: give the later task the same trigger,
  or leave the two unlinked.
  Check this for both directions, before editing.
- A task runs in every environment its scope covers: "only in UAT" can't be written, so say so.
- Deployment and verification differ by platform, so a task that waits for them
  (or that they wait for)
  is usually two, `<id>_ckp` and `<id>_aca`, each with its platform's trigger, like `app_verify_ckp`.
- Every `changes_repository: application` task is already waited for by `app_deploy_ckp` and `app_deploy_aca`,
  through their `{transformations: application}` entry: add no `requires` for that.
- A task never `requires` a decision type.
  It waits for one through `trigger` and `reads`.
- Place the entry with its group.
  For a transformation, its position in the file is its place in the repository's
  [transformation chain](../../../docs/flow-planning.md#transformation-chains): ask which change to the code comes just
  before it.

Then edit:

1. `reference/tasks.yaml`: the entry.
2. `reference/readiness-checks.yaml`: one check whose `task` is the id and whose `scope` matches the task's.
3. The check's id in a `<!-- rp-schema:catalog readiness-checks -->` list in `docs/data-readiness.md`.
4. For a person's task, `docs/tasks/<id>.md`, short, in the shape of `docs/tasks/app_verify_ckp.md`: what to do,
   when it starts, "Done when".
   Write only what the person told you; mark what they did not know as not written yet.
5. For a transformation, `executor: {skill: transformations/<id>.md}`,
   and that path in the [Transformation skills](../../../docs/flow-planning.md#transformation-skills) list.
   The skill itself is separate work: offer to open an issue for it (step 4 asks).
6. With a `capability_outcome` trigger, the id in the outcome's `transformations` in `reference/capabilities.yaml`.
7. Other docs that list its neighbours: `git grep -n <neighbouring id> -- docs ':!docs/adr'`.

### Change

The schedule page (`uv run --project tools/rp-schema rp-schema schedule`) is the quick way to edit durations
and plain `requires` entries.
This branch covers the rest: owner, trigger, group, scope, `reads`, order, conditional `requires`, and a task's id.

1. Show the entry, its readiness check and `git grep -nw <id>`.
2. Apply the [rules above](#add) to the new values.
3. Carry the change to what repeats it: the check's `scope` and wording, `docs/tasks/<id>.md`,
   `reference/capabilities.yaml`, the docs.
4. A new id is a removal and an addition: rename every reference,
   and say that existing plans keep the old id's nodes as `withdrawn` and get new ones.

### Remove

1. **Find every reference** and show them all, grouped by file: `git grep -nw <id>`,
   then `git grep -nw <check id>` for each readiness check whose `task` is the id,
   then `git grep -niw` for its plain name (such as "IDM group"), which finds prose that never says the id.
   That covers catalogs, docs, skills, code, tests, task result models (`TASK_RESULTS`) and their Origins.
2. **Rewire each dependent.**
   A dependent is every task or decision type whose `requires` names the id,
   and every task that waits for it through a selector without naming it:
   `{transformations: application}` selects every `changes_repository: application` task,
   so for such a task show its waiters (`git grep -n 'transformations: application' reference/tasks.yaml`).
   A selector needs no rewiring, but the removed task's own prerequisites may need adding to those waiters.
   For each, propose its `requires` without the id and with the removed task's own prerequisites
   (skipping those it already has, keeping each `when`), and get the person's confirmation for that one dependent.
3. **Say what happens to existing plans:** the next `rp-schema plan` keeps the task's nodes, with their tickets,
   as `withdrawn`.
4. After the confirmations, delete the entry, its checks, `docs/tasks/<id>.md` and the other references.
   Leave `docs/adr/` as history, and tell the person which ADRs still name the task.
   Removing a task result model changes the data model: follow `docs/specs/schema-versioning-spec.md`.

## 3. Check

```bash
uv run --project tools/rp-schema pytest
uv run --project tools/rp-schema rp-schema check --base origin/main
uv run --project tools/rp-schema rp-schema docs --check
uv run --project tools/rp-schema rp-schema plan --check
```

Fix what they report and run all four again.
Some tests pin the real catalog, such as which tasks each platform leaves out:
update the pinned value when it differs only because of the requested change, and tell the person.

Then repeat step 1's measurement and show both platforms before and after.
If a total did not move, say why: the task is off the critical path.
If a new task is missing from a path the person expects it on, recheck its `requires` with them.

Done when all four commands pass and the person has seen both totals before and after.

## 4. Hand over

Show `git status --short`, which includes new files, and summarise the change.
Ask before each of these, one at a time, and do only what gets a yes:

- commit;
- push and open a PR, with the totals before and after in its description;
- create an issue (for a missing transformation skill, or a gap found on the way).
