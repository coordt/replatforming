# rp-schema

Run from the repo root:

```bash
uv run --project tools/rp-schema rp-schema check --base origin/main
uv run --project tools/rp-schema rp-schema migrate [--dataset TLA]...
uv run --project tools/rp-schema rp-schema generate [--output PATH]
uv run --project tools/rp-schema rp-schema docs [--check]
uv run --project tools/rp-schema rp-schema plan [TLA]... [--check]
uv run --project tools/rp-schema rp-schema tickets TLA [--all]
uv run --project tools/rp-schema rp-schema ticket set TLA NODE URL
uv run --project tools/rp-schema rp-schema lineage [--output PATH]
uv run --project tools/rp-schema rp-schema lineage apply PATCH
uv run --project tools/rp-schema rp-schema tasks [--output PATH]
uv run --project tools/rp-schema rp-schema decisions [--port N]
uv run --project tools/rp-schema rp-schema schedule [--port N]
```

- `check`: CI check for schema drift, breaking changes without a bump, data, evidence, catalogs and cited paths.
- `migrate`: migrate datasets to the current schema version.
- `generate`: write the data model JSON schema to `schemas/data-model.json`.
- `docs`: rewrite the generated regions in `docs/*.md` from the models; `--check` fails when one is stale.
- `plan`: generate `data/<tla>/plan.yaml`; `--check` fails on a stale or half-present plan.
- `tickets`: print a plan's ticket specs as JSON.
- `ticket set`: record a node's ticket URL in `plan.yaml`.
- `lineage`: write the Lineage map explorer to `build/lineage.html`;
  `lineage apply` applies Origin choices from a patch.
- `tasks`: write the task catalog explorer to `build/tasks.html`.
- `schedule`: serve the catalogs as a Gantt chart on 127.0.0.1, where durations and `requires` can be edited
  (see [the schedule chart](../../docs/flow-planning.md#the-schedule-chart)).
