# Reference docs from the models: spec

How the rp-schema models keep the reference documentation in `docs/*.md` current.
This page is the working reference for the decisions below.
Terms are defined in `../../GLOSSARY.md`.

## Tickets

| Slice | Ticket | Blocked by |
|---|---|---|
| `rp-schema docs` command, renderer, description and coverage checks, CI, proven on `data-readiness.md` | [#137](https://github.com/coordt/replatforming/issues/137) | — |
| Remaining `data-*.md` pages moved to generated regions | [#138](https://github.com/coordt/replatforming/issues/138) | #137 |
| Example key-path check | [#139](https://github.com/coordt/replatforming/issues/139) | #137 |
| Catalog lint and task-page lint | [#140](https://github.com/coordt/replatforming/issues/140) | #137 |

## Scope

- **In:** the `## Fields` lists and record sub-sections in `docs/data-*.md`, the YAML examples in those pages,
  hand-written listings of `reference/readiness-checks.yaml` and `reference/capabilities.yaml`,
  and the existence of `docs/tasks/*.md` pages.
- **Out:** the content of `docs/tasks/*.md` (human how-tos), `build/lineage.html` and `build/tasks.html`
  (already generated from the models),
  listings of `tasks.yaml` and `decisions.yaml`, and `docs/adr/`, `docs/specs/`, `docs/research/` and `docs/proposals/`.

## Source of truth

- `Field(description=...)` in `tools/rp-schema/rp_schema/models/` and the catalogs in `reference/*.yaml` are the source.
  The docs never restate a field's meaning in their own words; a wording fix is made in the model.
  This tightens the line in the [schema versioning spec](schema-versioning-spec.md)
  that `docs/data-*.md` explains meaning: field meaning now lives in the models,
  and the pages keep only the surrounding narrative.
- Descriptions contain no markdown links, because they are also exported to `schemas/data-model.json`.
  A cross-reference is a backticked name, such as the `` `infrastructure_repo` `` readiness check.
  The surrounding hand-written prose may link freely.
- Description edits are additive (`IGNORED` in `rp_schema/migrate/check.py`), so they never bump `SCHEMA_VERSION`.
  They still require `rp-schema generate`, and `rp-schema check` fails on a stale `schemas/data-model.json`.

## Generated field regions ([#137](https://github.com/coordt/replatforming/issues/137), [#138](https://github.com/coordt/replatforming/issues/138))

- A region is hand-placed under the page's own heading and prose:
  `<!-- rp-schema:fields <ClassName> -->` … `<!-- /rp-schema -->`.
- One region per model class, holding only its direct fields, in model declaration order.
  Regions are keyed by class name, so model class names must be unique across the data models.
  `test_model_class_names_are_unique` guards this.
- Each field renders as `- **name:** description`, plus facts derived from its type:
  - `Literal` adds the allowed values, so descriptions stop listing them;
  - `Maybe[...]` adds "may be `unknown`";
  - `Opt[...]` adds "optional";
  - a nested model type links to that class's region.
- The pages are moved over by a one-time manual merge, field by field.
  Doc-only facts move into the description, with links rewritten as backticked names.
  Context about the section rather than the field moves into the prose above the region.
  The PR diff is the review.
- While pages are being moved, a temporary pending list exempts unmoved classes from the coverage check. #138 empties
  and removes it.

## YAML examples ([#139](https://github.com/coordt/replatforming/issues/139))

- Examples stay hand-written: they tell a story across fields that generated output can't.
- Only key paths are checked: every key in a fenced `yaml` example must exist on the model at that path.
  Values, `...` placeholders and omitted fields are ignored.
  A map-typed field accepts any key at that level and continues into the value model.
- The check scans fenced `yaml` blocks in `docs/data-*.md`.
  A block is checked against the class named by an `<!-- rp-schema:example Class -->` line directly above its fence,
  else against the page's file model (`data-current-state.md` is `CurrentState`, `data-plan.md` is `PlanFile`).
  A block with neither is a problem.
- Full value validation is rejected: it needs a partial-validation mode that fights the placeholders.

## Catalog listings and task pages ([#140](https://github.com/coordt/replatforming/issues/140))

- Catalog listings stay hand-written, because their thematic grouping is editorial.
  No `group` field is added to a catalog only to drive the docs.
- Hand-placed markers wrap each listing: `<!-- rp-schema:catalog <catalog-name> -->` … `<!-- /rp-schema -->`.
  Inside a block, each list item's leading backticked id must exist in that catalog.
  Across all blocks for a catalog, every catalog id must appear at least once.
- Catalogs covered: `readiness-checks` and `capabilities`.
- Every human-executor task in `reference/tasks.yaml` has a page `docs/tasks/<task_id>.md`.
  Skill tasks need no page: their skill file documents them.
  Every page there must match some task, of any executor.
  Only file names are checked.

## Commands and CI

- `uv run --project tools/rp-schema rp-schema docs` rewrites every region in place.
  It does not regenerate the schema; `rp-schema generate` stays separate.
- `rp-schema docs --check` changes nothing and fails on any of:
  - a region that a rewrite would change;
  - a model field with no `description`;
  - a model class reachable from a top-level data file with no region, or with more than one
    (shared plumbing such as `Meta` is on a short skip list);
  - an example key the model doesn't have;
  - an unknown catalog id in a catalog block, or a catalog id that no block mentions;
  - a task with no page, or a page with no task.
- It scans `docs/*.md` only; the task-page lint reads file names in `docs/tasks/`.
- CI runs `docs --check` next to `plan --check`.
  There is no prek hook: it would need the uv project environment inside prek, and CI catches the same drift.
- Every parser tolerates malformed input
  (unclosed markers, non-mapping YAML, missing or null catalog keys) and reports it as a problem instead of crashing.
