# Lineage map: spec

This spec covers how each target-state field's Origin is recorded, checked and viewed, so that every field has a defined path from current state and decisions. The ADRs hold the reasoning, and this page is the working reference. Where they disagree, the ADR wins. Terms (Lineage map, Origin, Rule, Gap, Blocked field) are defined in `../../GLOSSARY.md`.

## Scope

- **Rows:** one for each `TargetState` leaf field path, taken from the Pydantic models (ADR 0001). Map keys and list items are written as `*`.
- **Direction:** target-first only. Current-state data and decisions that feed no target field are out of scope.
- **Not a Gap:** a field that is `pending_decision`, or a field that is absent because its condition isn't met. A Gap is only a field with no defined path.
- **Groups:** the target-state sections are for readability only. They are not rules.
- **Out of this effort:** turning Gaps and model findings into work (see Follow-up work).

## Where Origins live (ADR 0012)

- Each field's Origin is written as `json_schema_extra={"x-origin": ...}` on its `TargetState` Pydantic field, and the Lineage map is generated from the models. Datasets never contain an Origin.
- **Shared sub-models** (`Autoscaling`, `Consumer`, `Destination`) get their Origin on each parent's field, and it applies to every path under that field. A field on the shared class carries its own `x-origin` only when every parent agrees.
- **Export and versioning:** `x-origin` is exported into `schemas/data-model.json` and reviewed through that file's diff. A change to an Origin is additive: `IGNORED` in `migrate/check.py` gains `x-origin` and `x-keys`. Version 1 is redefined in place, with no bump.
- **One copy:** the "From X" Origin sentences are removed from field descriptions. `../data-target-state.md` stops stating Origins and links to the Lineage map instead, once its disagreements with the models are settled.

## The `x-origin` shape (ADR 0013)

Each field has exactly one entry, either its own or inherited from an ancestor field. The entry is a single-key mapping, optionally with a `note`:

| Kind | Entry | Points at |
|---|---|---|
| Direct | `{direct: <path>}` | A field in the `CurrentState` or `TlaInfo` models |
| Decision | `{decision: <decision>.<item_field>}` | A decision and item in `reference/decisions.yaml` |
| Rule | `{rule: <file>#<path>}` | A value in a YAML file in `reference/` |
| Derived | `{derived: <target path>}` | Another `TargetState` field |
| Gap | `{gap: "<what is missing>"}` | Nothing. This declares a known Gap |

- **Dict fields** (`networks`, `runtime_profile`, `application_repos`, …) also carry `x-keys`: a list of entries in the same syntax that says where the keys come from.
- **No conditions.** A condition on a decision being asked lives in the `decisions.yaml` `trigger`. A condition on another target field makes that field a Derived input.
- **Suggestions are not Origins.** A field set by a decision has only that decision as its Origin.
- **A field that seems to need two Origins** is a model finding to fix, not a reason to allow a list.
- **Partial Origins:** a field with an Origin for only some cases is a whole-field Gap, and its note names the missing case.
- **Evidence:** values from the post-deployment investigation are written into `current_state`, so they become Direct Origins. Until `current_state` models them, the fields that depend on them are declared Gaps.

### Rule addresses

- `<file>` is relative to `reference/` and must be YAML. Markdown is guidance and can never be cited as a Rule. A bare file with no `#path` is malformed.
- `<path>` points at the **value the field takes**, using `.` for keys, `[*]` for list items, and `{name}` for a key that the field's row supplies. A `{name}` is a wildcard, and its name is documentation only.
- Example: `{rule: networks.yaml#on_prem.{environment}[*].ranges}`.
- An `x-keys` Rule entry points at the mapping whose keys it supplies, for example `{rule: infrastructure-configurations.yaml#configurations}`.
- The only structure a Rule file must have is a top-level `meta.version`. There is no per-rule envelope.

## The check

The Lineage map check is one more problem class in `uv run --project tools/rp-schema rp-schema check`, which is already the one required CI step. It needs no new subcommand, CI job or hook, and it is not part of the phase gate. It reads the models and `reference/` only, never TLA data.

It fails on:

1. A `TargetState` leaf field with no `x-origin` of its own and none inherited from an ancestor.
2. A malformed `x-origin`: not exactly one entry, an unknown kind, missing keys, null, a scalar, or not a mapping. Each case is reported as a problem rather than a crash, and each has its own malformed-input test.
3. A dangling `direct`: the path doesn't resolve in the `CurrentState` or `TlaInfo` models.
4. A dangling `decision`: the decision or item field isn't in `reference/decisions.yaml`.
5. A dangling `derived`: the path isn't a `TargetState` field.
6. A bad `rule`: the file is missing, isn't YAML, or doesn't parse, or the path doesn't resolve. A literal key must exist. At a `{name}` or `[*]` segment there must be at least one entry, and the rest of the path must resolve under **every** entry. Value types are not checked against the model.
7. A dict field with no `x-keys`. Each `x-keys` entry gets checks 2 to 6, and an `x-keys` Rule must resolve to a mapping.
8. A cycle among `derived` entries.

Declared Gaps are counted, never failed, and there is no ratchet against `--base`. On every run, including a passing one, the check prints one summary line to stderr, for example `lineage: 135 fields, 11 gaps, 23 blocked by gap`.

It does not check catalog-internal references in `decisions.yaml`, such as `resolves_in` and `trigger`.

## The human view

The human view is a generated HTML explorer report that is **never committed**. It is an on-demand diagnostic built from `x-origin`, and it has nothing left to show once every field is mapped and there are no Gaps. The throwaway prototype on branch `prototype/issue-33-lineage-view` (`docs/prototypes/lineage-map-view.prototype.html`, never merged) shows the intended shape:

- **A tree of field paths**, grouped by the path itself. It can be filtered by group, by Origin kind, and to "Gaps and blocked by Gap", and searched by path.
- **One badge per row** for the Origin kind (Direct / Decision / Rule / Derived / GAP), plus a **blocked by Gap** badge on Blocked fields.
- **A detail panel** showing:
  - the field's Origin and `x-keys`
  - what the field waits on: a decision, with its "When" taken from that decision's `decisions.yaml` `trigger`
  - the fields it feeds
- **For a Blocked field**, the panel names each root Gap, that Gap's note, and the path from the field back to the Gap.
- **For a Gap**, the panel says "To fix: give this field an Origin" and lists every field that fixing it would unblock. That count is how Gaps are ranked.

## Known starting state

The first-pass inventory (`../research/target-state-origin-inventory.md` on branch `research/target-state-origin-inventory`, never merged) found:
- 135 leaf paths
- 11 Gaps and 7 partial Gaps
- 8 prose/model disagreements
- 5 dangling references

The largest Gap is `capabilities[*]`. Every field in it has Origin Rule (the capability rules), and those rules don't exist yet, so each is a declared Gap. Other Gaps include `on_prem_access_required`, `authorization.token_contract.by_environment.*`, and `flows[*].source_network` for `aca`.

## Follow-up work (separate efforts)

1. **Check:** add the problem class to `rp-schema check`, extend `IGNORED`, and print the summary line. Write the malformed-input tests.
2. **Annotate:** add `x-origin`/`x-keys` to every `TargetState` field, declaring known Gaps. Regenerate `schemas/data-model.json`. Remove the Origin prose from descriptions.
3. **Explorer:** build the generated HTML report from the prototype's shape.
4. **Model findings** (the model wins, ADR 0001):
   - `CkpClusterNetwork` is Decision `ckp_cluster.ckp_cluster`, plus a catalog `resolves_in` pointing at `reference/networks.yaml`.
   - `authorization.claims` stops copying `oid`/`tid` and is Decision `ldap_attributes.target` alone.
   - `DataStore` gains `destinations`, and a kept store's endpoint becomes a `data_storage` decision field, so `Flow.destination` is Derived.
   - `consumers[*].capability` is Derived from `capabilities`.
   - Move `identity_crosswalk.to` from prose into a YAML value.
   - Settle `meta.schema_version`: either Direct from the dataset's `meta`, or outside lineage.
5. **Docs:** fix the 8 prose/model disagreements in `../data-target-state.md`, then replace its Origin statements with a link to the Lineage map.
6. **Capability rules and catalog:** write them in `reference/`. This closes the `capabilities` Gaps.
7. **Catalog check:** validate `decisions.yaml` internal references (`resolves_in`, `trigger`).
