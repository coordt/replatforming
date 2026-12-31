---
status: accepted
consolidates: [0012, 0013, 0014, 0016]
---

# Lineage and Origins

## Origins live on the models

Each `TargetState` field records its Origin on its Pydantic field as `json_schema_extra={"x-origin": ...}`,
and the Lineage map is generated from the models.
Keeping the Origin next to the field means a new field and its Origin appear in the same diff,
and renames and moves carry the Origin with them.
`x-origin` is exported into `schemas/data-model.json`, so Origin changes get reviewed through that diff.
An Origin says where a value comes from, not what shape it has, so changing an Origin is additive (ADR 0019).

A sub-model shared by several parents, such as `Autoscaling`, `Consumer` or `Destination`,
gets its Origin on each parent's field, and that Origin applies to every path under it.
A field on the shared class carries its own `x-origin` only when every parent agrees.
Origin sentences don't belong in field descriptions,
and a decision catalog change that renames a decision or item also needs an `x-origin` edit.

## One entry per field

Each field has exactly one `x-origin` entry, either its own or one inherited from an ancestor field.
The entry is a single-key mapping whose key is the Origin kind, with an optional `note`:

| Kind | Form | Meaning |
|---|---|---|
| Direct | `{direct: <current-state or TLA info path>}` | A fact about the legacy system |
| Decision | `{decision: <decision>.<item_field>}` | A human choice |
| Rule | `{rule: <file>#<path>}` | A value in a YAML file under `reference/` |
| Derived | `{derived: <target path>}` | Computed from another target field |
| Task | `{task: <task_id>.{environment}.<field>}`, `{task: <task_id>.{repository}.<field>}` or `{task: <task_id>.<field>}` | A value that exists only after migration work |
| Gap | `{gap: "<what is missing>"}` | A known missing Origin |

- **Dict keys.**
  A dict field records where its keys come from in `x-keys`, a list with one entry per dict level, outermost first.
  An example is target environments × migrating repositories.
  A dict whose keys are a fixed, documented set should become a model instead.
- **No conditions.**
  `x-origin` never says when a field exists.
  A condition on asking a decision is its decision trigger, the `trigger` key in `decisions.yaml`.
  A condition on another target field makes that field a Derived input.
- **Suggestions are not Origins.**
  A field set by a decision has only that decision as its Origin.
  Whatever pre-fills the suggestion stays in `decisions.yaml`.
- **Gaps are declared.**
  A field with an Origin for only some cases is a whole-field Gap, and its note names the missing case.
  A field that is absent because its condition isn't met is never a Gap.
  A field Derived from a Gap, directly or through other Derived fields, is a Blocked field.
  It has an Origin, so it isn't a Gap.
- **Rule citations point at data.**
  `<file>` is relative to `reference/`.
  `<path>` points at the value the field takes, using `.` for keys,
  `[*]` for list items and `{name}` for a key that the field's row supplies.
  `{name}` is a wildcard, and its name is documentation only.
  A Rule may cite a template that the row's own fields fill in, such
  as a decision type's `item_id` (`decisions.yaml#decisions.config.trigger.item_id`), as well as a literal value.
  Nobody chooses an item ID: the template generates it, so it is a Rule, not a Decision.
  A bare file with no `#path` is malformed.
  A Rule is nameable exactly when a path resolves to it,
  and the only structure a Rule file must have is a top-level `meta.version`.
  A Rule written only in prose moves into YAML before anything cites it.

`rp-schema check` fails on a missing or malformed `x-origin` or `x-keys`.
It also fails on a `rule` path that doesn't resolve under every `{name}` and `[*]` entry,
and on a `task` Origin that doesn't resolve against the `task_results` models.
It counts declared Gaps rather than failing on them.

## Task results

Some target values exist only after someone completes work during the migration.
Examples are the client ID Entra generates when an application is onboarded,
and the endpoints of deployed infrastructure.
`current_state` describes only the legacy system, so those values don't go there.

- **Decide before observe.**
  A value comes from a task result only when it can't be known before the task runs.
  A value that can be chosen in advance is a Decision or a Rule, and the task implements and verifies it.
- **A results file exists only for results that are Origins.**
  Most tasks finish with validation information, which stays on the ticket.
  A task id has a results file only when a target field takes its Origin from it.
- **One file per task id.**
  Results live in `task_results/<task_id>.yaml`, a versioned file type,
  keyed by target environment when the task is environment-scoped, and by repository when it is repository-scoped.
  Each entry records the URL of the ticket that produced it.
  Each task id's result shape is a Pydantic model.
- **Evidence comes first.**
  The ticket is closed with the required values.
  The agent watching it copies them, with the ticket link, to `evidence/tasks/<task_id>/<environment>.yaml`
  (`<repository>.yaml` for a repository-scoped task), and extraction then writes the `task_results/` file.
- **Not done yet is `pending_task_result`.**
  Until a task's result exists for a target environment or repository,
  the fields it sources are `pending_task_result` there.
  Target environments keep their keys,
  so a TLA onboarded only in dev reads as dev done and the other environments pending.
- **A task's own results don't make its work stale.**
  Fingerprints recorded by a ticket or a plan node exclude the fields sourced from its own task id (ADR 0023).

Applied to `authorization.token_contract.by_environment`: the token version is always 2.0,
so `aud` is the API's client ID and the App ID URI stays at its default.
`tenant` is `{rule: entra-tenants.yaml#tenants.{environment}.tenant}`.
`audience` is `{task: entra_onboarding.{environment}.client_id}`.
`issuer` is Derived from `tenant` as `https://login.microsoftonline.com/{tenant}/v2.0`.

## Evidence with a fixed format

Evidence is raw, with one exception: a file that `rp-schema extract` copies into a data file has a fixed format,
so that extraction needs no judgment.
A readiness finding, `evidence/readiness/<check_id>[/<environment>][/<repository>].yaml`, has its own model,
`ReadinessFinding`: the check result plus `source`, `observed_at` and `basis`.

- **It stays evidence.**
  `ReadinessFinding` is not a versioned file type and is not in `schemas/data-model.json`.
  It has no `meta` section, no Origin and no Lineage map row.
- **It is never migrated (ADR 0020).**
  A change that rejects existing findings, in `ReadinessFinding` or in the `CheckResult` it extends,
  makes extraction fail and name each file until its check is looked up again.
  Prefer an additive change.
- **`detail` stays untyped.**
  The readiness check catalog owns its allowed values, and the phase gate checks them.

## Lineage map rows

The Lineage map has one row per leaf of a field's **real type**: the type that remains after removing every sentinel
(`Unknown`, `PendingDecision`, `Create`, `PendingTaskResult`) and the `Opt` wrapper.
A sentinel is a state of the field, not a path, so it never makes a row.

- **Path syntax.**
  `.` separates fields, `*` stands for a map key, `[*]` for a list item,
  and `[kind=<value>]` for one branch of a discriminated union, using the union's discriminator field.
  For example, `networks.*[kind=azure].name` and `networks.*[kind=ckp_cluster].name` are two rows.
  Each union class carries `x-origin` on its own fields.
  Derived paths use the same syntax, and `rp-schema check` checks
  that each `[kind=…]` value is one of the union's discriminator values.
  Rule paths keep their own syntax and never use `[kind=…]`.
- **`meta` is outside lineage.**
  The tooling sets `meta.schema_version`, and `meta.fingerprints` hashes whole slices,
  so `meta` makes no rows and carries no `x-origin`.
- **The walker defines the count.**
  The check and the explorer both walk the models with the same path walker,
  and tests derive the row count from `walk(TargetState)`.

## Considered Options

- **A `lineage.yaml` reference file keyed by field path:** rejected
  because it would be a second copy of the models' structure, going stale on every rename or move.
- **A hand-written Markdown table:** rejected because nothing can check it.
- **A list of Origins per field, each with a condition:** rejected.
  Every field that seemed to need one turned out to be a model problem.
- **Implicit Gaps (any field without `x-origin`):** rejected because a new field would look exactly like a known Gap.
- **Markdown headings as Rule targets:** rejected because nothing can resolve a heading to a value.
- **Task results in `current_state`:** rejected because the legacy system
  and migration output would be mixed in one file, keyed by two different sets of environment names.
- **A typed `detail` on the readiness check:** rejected because readiness is a generic status map.
- **Modelling every `evidence/` file:** rejected because evidence is raw and never migrated.
  Only the files in [Evidence with a fixed format](#evidence-with-a-fixed-format) have one.
- **Free-form readiness findings, such as one Markdown report per run:** rejected
  because extraction would need judgment, and one file would hold the results of many checks.
- **Results keyed by ticket, or one `task_results.yaml` file:** rejected.
  Ticket numbers are per instance, while an Origin needs a stable address.
  One file per task id also gives clean diffs and keeps parallel tasks from writing to the same file.
- **Class names as the union segment (`[AzureNetwork]`):** rejected because a reader of the data knows `kind`,
  not the Python class.
- **Giving `meta` an Origin:** rejected because nothing a person decides or the evidence records feeds it.
