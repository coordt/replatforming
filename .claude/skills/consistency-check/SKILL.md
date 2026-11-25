---
name: consistency-check
description: Audit this repo's docs, reference files and tooling for contradictions, and suggest ways to prevent them.
argument-hint: "[area]"
disable-model-invocation: true
---

# Consistency check

Find places where this repo disagrees with itself, and report them.
The run is read-only: fix a finding or file an issue only after the user picks it.

`$ARGUMENTS` names one area from the table below.
With no argument, run all of them.

## 1. Run the deterministic checks

From the repo root:

```bash
uv run --project tools/rp-schema rp-schema check --base origin/main
uv run --project tools/rp-schema rp-schema plan --check
uv run --project tools/rp-schema rp-schema docs --check
uv run prek run rumdl --all-files
```

Report each failure as a finding.
What these checks cover is settled: spend the audit on meaning, vocabulary and stale claims.

Done when all four have an exit status.

## 2. Audit the areas

Spawn one `general-purpose` agent per area, all in parallel; invoking this skill is the user's permission to do so.
Give each agent its table row, the notes under the table, and everything in [Agent brief](#agent-brief).

Paths under `rp_schema/` are in `tools/rp-schema/`.

| Area | Authority (besides ADRs) | Checked against it |
| --- | --- | --- |
| `data-model` | ADRs 0019–0021, `rp_schema/models/`, `rp_schema/migrate/`, `schemas/` | `docs/data-{overview,conventions,tla-info,current-state,target-state,task-results,deferred}.md`, `docs/specs/` |
| `planning` | ADR 0023, `reference/tasks.yaml`, `rp_schema/planner.py`, `rp_schema/task_*.py`, `rp_schema/models/plan.py` | `docs/flow-{overview,planning,communication}.md`, `docs/data-plan.md`, `docs/tasks/`, `reference/ariad.md` |
| `discovery` | ADR 0022, `reference/capabilities.yaml` | `investigation/`, `docs/flow-{discovery,shared-context}.md`, `docs/adding-a-capability.md` |
| `decisions-gates` | `reference/{decisions,readiness-checks,infrastructure-configurations}.yaml` and their models | `docs/data-{decisions,readiness,phase-gate}.md`, `docs/flow-transformation.md` |
| `platform` | every other `reference/*.yaml` | every other `reference/*.md`, and whatever cites a file in `reference/` for these |
| `tooling` | `rp_schema/cli.py`, `tools/rp-schema/pyproject.toml`, `.github/`, both `prek.toml` files, `.rumdl.toml`, `.ruff.toml`, `.pydoclint-config.toml` | both READMEs (`docs/`, `tools/rp-schema/`), `CLAUDE.md`, `CODING_STANDARDS.md`, `docs/agents/` |

- Excluded: `docs/research/`, `docs/proposals/`, `scratch/`, `.claude/skills/ia-test-audit/`,
  and `reference/ldap-entra-reference.md` (vendored text; citations of it are still checked).
- Historical: `docs/migration-checklist.md` and `transformations.md`.
  The task catalog has moved on from them, so their differences from it are expected.
  The `planning` area suggests once that they be labelled historical or removed.

On a full run, list the tracked files
(`git ls-files`)
that no row, exclusion or historical note covers, leaving out source and tests under `tools/rp-schema/`,
lockfiles and repo dotfiles.
Report them as unclaimed so the table can be updated.

Done when every spawned agent has reported.

## Agent brief

Read every file in your row, in full, plus `GLOSSARY.md`.
Edit nothing.
Look for:

- two passages that cannot both be true;
- a claim about code, commands, flags, paths, ids or enforced rules that the repo does not bear out;
- a term used against its `GLOSSARY.md` definition, or a synonym the glossary says to avoid;
- a file or section describing something that no longer exists.

Code is evidence for what is written about it; bugs and code quality belong to other reviews.

When two sources disagree, the higher one wins: ADRs, then models and `reference/*.yaml` catalogs, then `GLOSSARY.md`
(for wording), then specs, then narrative docs.
If the higher source looks like the outdated one, mark the finding **you decide** and say why.

Return:

- findings, each with both passages quoted at `file:line`
  (for a missing thing, the claim and the search that came up empty),
  the winner or **you decide**, and a severity: **high** (someone following it would do the wrong thing), **medium**
  (contradiction or false claim), **low** (wording drift);
- suggestions that would prevent future inconsistency or confusion
  (generate instead of hand-copy, add a check, merge duplicate sources, define a missing term),
  each tied to findings or files;
- the files you read, and any in your row you did not.

## 3. Verify

Open both sides of every finding yourself and confirm the quotes and the conflict.
Drop whatever you cannot confirm, merge duplicates,
and drop anything listed in [exceptions.md](exceptions.md) whose reason still holds.

Done when every finding is confirmed or dropped.

## 4. Report

Answer in chat; save no report file.

1. **Inconsistencies:** every verified finding, numbered, highest severity first.
2. **Suggestions:** at most 5.
   A mechanical problem that recurs is a suggestion for a new check in `rp-schema` or prek.
3. **Coverage:** areas run, deterministic check results, unread and unclaimed files, count of findings dropped.

Ask which findings to fix or file.
When the user says one is intentional, add it to [exceptions.md](exceptions.md) with their reason.
