# Lineage map: spec

This spec covers how each target-state field's Origin is recorded, checked and viewed,
so that every field has a defined path from current state and decisions.
The ADRs (0012, 0013, 0014) hold the reasoning, and this page is the working reference.
Where they disagree, the ADR wins.
Terms (Lineage map, Origin, Rule, Gap, Blocked field) are defined in `../../GLOSSARY.md`.

## Scope

- **Rows (ADR 0021):** one for each `TargetState` leaf path, taken from the Pydantic models (ADR 0019).
  A leaf is a leaf of the field's **real type**: sentinel members
  (`Unknown`, `PendingDecision`, `Create`, `PendingTaskResult`)
  and `Opt` are removed first, so a sentinel never makes a row.
- **Path syntax:** `.` between fields, `*` for a map key, `[*]` for a list item,
  and `[kind=<value>]` for one branch of a discriminated union, for example `networks.*[kind=azure].name`.
  Derived paths use the same syntax.
- **`meta` is outside lineage.**
  `meta.schema_version` and `meta.fingerprints` make no rows and carry no `x-origin`.
- **Direction:** target-first only.
  Current-state data and decisions that feed no target field are out of scope.
- **Not a Gap:** a field that is `pending_decision`, or a field that is absent because its condition isn't met.
  A Gap is only a field with no defined path.
- **Groups:** grouping the target-state fields is for readability only.
  They are not rules.
- **Out of this effort:** turning Gaps and model findings into work (see Follow-up work).

## Where Origins live (ADR 0021)

- Each field's Origin is written as `json_schema_extra={"x-origin": ...}` on its `TargetState` Pydantic field,
  and the Lineage map is generated from the models.
  Datasets never contain an Origin.
- **Shared sub-models** (`Autoscaling`, `Consumer`, `Destination`) get their Origin on each parent's field,
  and it applies to every path under that field.
  A field on the shared class carries its own `x-origin` only when every parent agrees.
- **Union classes** (`AzureNetwork`, `OnPremNetwork`, `CkpClusterNetwork`) carry `x-origin` on their own fields,
  one row per `[kind=…]` branch.
- **Export and versioning:** `x-origin` is exported into `schemas/data-model.json` and reviewed through
  that file's diff.
  A change to an Origin is additive: `IGNORED` in `migrate/check.py` gains `x-origin` and `x-keys`.
  Version 1 is redefined in place, with no bump.
- **One copy:** the "From X" Origin sentences are removed from field descriptions.
  `../data-target-state.md` stops stating Origins and links to the Lineage map instead,
  once its disagreements with the models are settled.

## The `x-origin` shape (ADR 0021)

Each field has exactly one entry, either its own or inherited from an ancestor field.
The entry is a single-key mapping, optionally with a `note`:

| Kind | Entry | Points at |
|---|---|---|
| Direct | `{direct: <path>}` | A field in the `CurrentState` or `TlaInfo` models. `<path>` starts with `current_state.` or `tla_info.`, then uses the row path syntax, for example `tla_info.application_repos` |
| Decision | `{decision: <decision type>.<item_field>}` | A decision type and item field in `reference/decisions.yaml`, read from the matching item's answer, never its suggestion |
| Rule | `{rule: <file>#<path>}` | A value in a YAML file in `reference/` |
| Derived | `{derived: <target path>}` | Another `TargetState` field, in the row path syntax, including `[kind=…]` |
| Task | `{task: <task_id>.{environment}.<field>}` or `{task: <task_id>.<field>}` | A field of the `task_results/<task_id>.yaml` model (ADR 0021). `{environment}` reads its `environments` map |
| Gap | `{gap: "<what is missing>"}` | Nothing. This declares a known Gap |

- **Dict fields** are fields whose real type is a `dict` (`networks`, `runtime_profile`, `application_repos`, …).
  They also carry `x-keys`: a list of entries in the same syntax that says where the keys come from.
  `x-keys` has one entry per dict level, outermost first
  (for `runtime_profile`: environments, then migrating repositories).
  A dict whose keys are a fixed, documented set is a model finding.
- **No conditions.**
  A condition on an item being raised lives in the `decisions.yaml` `trigger`.
  A condition on another target field makes that field a Derived input.
- **Suggestions are not Origins.**
  A field set by an answer has only that decision type and item field as its Origin.
- **A field that seems to need two Origins** is a model finding to fix, not a reason to allow a list.
- **Partial Origins:** a field with an Origin for only some cases is a whole-field Gap,
  and its note names the missing case.
- **Task results (ADR 0021):** a value that exists only after a migration task runs,
  such as a generated client ID or a deployed endpoint, is a `task` Origin read from `task_results/<task_id>.yaml`.
  `current_state` describes only the legacy system.
  Until a task's file is modelled, the fields that depend on it are declared Gaps.

### Rule addresses

- `<file>` is relative to `reference/` and must be YAML.
  Markdown is guidance and can never be cited as a Rule.
  A bare file with no `#path` is malformed.
- `<path>` points at the **value the field takes**, using `.` for keys, `[*]` for list items,
  and `{name}` for a key that the field's row supplies.
  A `{name}` is a wildcard, and its name is documentation only.
  `[kind=…]` is not allowed in a Rule path.
- Example: `{rule: networks.yaml#on_prem.{environment}[*].ranges}`.
- An `x-keys` Rule entry points at the mapping whose keys it supplies,
  for example `{rule: infrastructure-configurations.yaml#configurations}`.
- The only structure a Rule file must have is a top-level `meta.version`.
  There is no per-rule envelope.

## The check

The Lineage map check is one more problem class in `uv run --project tools/rp-schema rp-schema check`,
which is already the one required CI step.
It needs no new subcommand, CI job or hook, and it is not part of the phase gate.
It reads the models and `reference/` only, never TLA data.
It walks the models with the same path walker as the explorer.

It fails on:

1. A `TargetState` leaf field with no `x-origin` of its own and none inherited from an ancestor.
2. A malformed `x-origin`: not exactly one entry, an unknown kind, missing keys, null, a scalar, or not a mapping.
   Each case is reported as a problem rather than a crash, and each has its own malformed-input test.
3. A dangling `direct`: the path doesn't resolve in the `CurrentState` or `TlaInfo` models.
4. A dangling `decision`: the decision type or item field isn't in `reference/decisions.yaml`.
5. A dangling `derived`: the path isn't a `TargetState` field,
   or a `[kind=…]` value isn't one of that union's discriminator values.
6. A bad `rule`: the file is missing, isn't YAML, or doesn't parse, or the path doesn't resolve.
   A literal key must exist.
   At a `{name}` or `[*]` segment there must be at least one entry,
   and the rest of the path must resolve under **every** entry.
   Value types are not checked against the model.
7. A dict field with no `x-keys`, or with a different number of `x-keys` entries than it has dict levels.
   Each `x-keys` entry gets checks 2 to 6, and an `x-keys` Rule must resolve to a mapping.
8. A cycle among `derived` entries.

Declared Gaps are counted, never failed, and there is no ratchet against `--base`.
On every run, including a passing one, the check prints one summary line to stderr,
for example `lineage: 133 fields, 11 gaps, 23 blocked by gap`.

It does not check catalog-internal references in `decisions.yaml`, such as `resolves_in` and `trigger`.
The catalog check does (Follow-up work).

## The human view

The human view is a generated HTML explorer report that is **never committed**.
It is an on-demand diagnostic built from `x-origin`, and also a picker for authoring Origins.
It has nothing left to show once every field is mapped and there are no Gaps.
It is built by `uv run --project tools/rp-schema rp-schema lineage`,
which writes one self-contained HTML file to a gitignored path under `build/`, overridable with `--output`.
The throwaway prototype on branch `prototype/issue-33-lineage-view`
(`docs/prototypes/lineage-map-view.prototype.html`, never merged) shows the intended shape:

- **A tree of field paths**, grouped by the path itself.
  It can be filtered by group, by Origin kind, and to "Gaps and blocked by Gap", and searched by path.
- **One badge per row** for the Origin kind
  (Direct / Decision / Rule / Derived / Task / GAP), plus a **blocked by Gap** badge on Blocked fields.
- **A detail panel** showing:
  - the field's Origin and `x-keys`
  - what the field waits on: a decision, with its "When" taken from that decision's `decisions.yaml` `trigger`
  - the fields it feeds
- **For a Blocked field**, the panel names each root Gap, that Gap's note, and the path from the field back to the Gap.
- **For a Gap**, the panel says "To fix: give this field an Origin" and lists every field that fixing it would unblock.
  That count is how Gaps are ranked.

### Picking an Origin

For any row that already has an `x-origin`, the panel has an Origin picker.
The report embeds the candidate sources, and the picker shows them with one tab per Origin kind,
a search box and each source's description.
It never ranks or suggests matches.

- **Direct:** the `current_state.*` and `tla_info.*` row paths, from the same walker over `CurrentState` and `TlaInfo`.
- **Decision:** every `decision_type.item_field` pair in `reference/decisions.yaml`.
- **Rule:** every node path (`[*]` for list items) in each `reference/*.yaml` file that has a top-level `meta.version`.
  Only paths the check accepts are offered, so a key that is missing from some `[*]` entry is not a candidate.
  The file's `meta` is not a candidate, and a file that does not parse is skipped.
  Clicking a concrete key in the picked address turns it into a `{name}` wildcard, and you type the name.
- **Derived:** every `TargetState` row path and parent path,
  except paths at or above the rows the entry covers and paths that would create a `derived` cycle.

The pick, with an optional `note`, is always written to the field that holds the entry.
For an inherited entry, the panel names that field (for example `KeyVaultSecret.consumers`) and how many rows it covers.
Splitting it into separate Origins per leaf is a hand edit.
A Gap that no existing source can close shows "model finding, no picker" instead.
These Gaps need a new model field or Rule
(for example the decision item ID fields), and they are listed by holder in `MODEL_FINDINGS` in `lineage_report.py`.

Picks from several rows collect into one **Download patch** JSON file.
It is a list of `{path, class, field, old, new}` entries, where `old` is the holder's current entry.
`uv run --project tools/rp-schema rp-schema lineage apply <patch>` writes the patch into the model source,
all or nothing.
It refuses a stale patch, then runs `ruff format`, the lineage check and `generate`,
and restores every file if any of them fails.

## Known starting state

The first-pass inventory (`../research/target-state-origin-inventory.md`) found:

- 135 leaf paths, which are 133 rows once `meta` is excluded (ADR 0021).
  This is the inventory's arithmetic.
  The walker over the real models counts more (141 at the time of writing), and its count is the one the check prints
- 11 Gaps and 7 partial Gaps
- 8 prose/model disagreements
- 5 dangling references

At the time, the largest Gap was `capabilities[*]`, because the capability rules did not exist.
ADR 0022 closed it with the catalog `reference/capabilities.yaml`.
`tla_info.on_prem_access_required` closed the `on_prem_access_required` Gap.
Reshaping the `azure` network records closed `flows[*].source_network` for `aca`:
its source is the VNet containing the subnet delegated to `Microsoft.App/environments`.
ADR 0021 closed `authorization.token_contract.by_environment.*` with the `task` Origin kind,
and the migrated data store endpoint with the `infrastructure_deployed` task result.

## Follow-up work (separate efforts)

1. **Check.**
   It lands in an order that keeps CI green:
   1. Prefactor: a shared `TargetState` path walker (ADR 0021), and `IGNORED` gains `x-origin` and `x-keys`.
   2. The problem class, the summary line and the malformed-input tests, run against fixture models only.
   3. After Annotate, the check runs against the real `TargetState`.
2. **Annotate:** add `x-origin`/`x-keys` to every `TargetState` field, one target-state group at a time,
   declaring known Gaps.
   Annotate the models as they are now: a field affected by a model finding gets a Gap until the finding is fixed.
   Regenerate `schemas/data-model.json`.
   Remove the Origin prose from descriptions.
3. **Explorer:** the `rp-schema lineage` command, built from the prototype's shape, with `build/` gitignored.
4. **Model findings** (the model wins, ADR 0019):
   - `CkpClusterNetwork` is Decision `ckp_cluster.ckp_cluster`.
     The `ckp_cluster` catalog entry gains `resolves_in`, written as a Rule address
     (for example `networks.yaml#ckp_cluster.{business_unit}.{environment}`),
     meaning the decided value is a key in that mapping.
     The catalog's `meta.version` is not bumped while the catalog is still being settled.
   - `authorization.claims` stops copying `oid`/`tid` and is Decision `ldap_attributes.target` alone.
   - `DataStore` gains `destination: Opt[Destination]`
     (singular, since a `data_storage` item is already per environment).
     A kept store's endpoint is a new `data_storage.destination` decision field, required when `disposition` is `keep`.
     A migrated store's endpoint is `deployed_endpoint`, a `task` Origin from `infrastructure_deployed` (ADR 0021, #68).
     `Flow.destination` is Derived from it.
   - `authorization.token_contract.by_environment` becomes a dict of an `EnvironmentToken` model with `issuer`,
     `audience` and `tenant`.
   - `identity_crosswalk.to` moves from prose into `reference/ldap-attribute-map.yaml` as `identity_crosswalk.to`,
     so its Origin is `{rule: ldap-attribute-map.yaml#identity_crosswalk.to}`.
5. **Docs:** fix the 8 prose/model disagreements in `../data-target-state.md`,
   then replace its Origin statements with a link to the Lineage map.
   D2 is fixed in the `decisions.yaml` rule text, not the prose.
   D5 is fixed in `../data-deferred.md`: `runtime_behavior` is not an Origin,
   but it may inform the deployment suggestion.
6. **Capability rules and catalog:** done in ADR 0022 (`reference/capabilities.yaml`).
   Target `consumers[*].capability` was removed rather than Derived.
7. **Catalog check:** validate `decisions.yaml` internal references.
   `trigger.for_each` resolves as a `current_state` or `tla_info` path, or is `tla`.
   Each `decided:` condition names an existing decision and item field.
   Every `{placeholder}` in `item_id` is bound by `for_each`.
   `resolves_in` resolves as a Rule address.
   Prose `data:` conditions are not checked.
