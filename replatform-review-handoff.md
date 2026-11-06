# Replatforming docs review: handoff

Date: 2026-11-06

## Status

- `replatform-flow.md` (Flow) and `replatform-data.md` (Data) were reviewed for inconsistencies, needless complexity, and process improvements.
- Sibling files were checked too: `decisions.md`, `transformations.md`, `readiness-checks.yaml`, `investigation/`, and `ldap/`. `ariad.md` was used to compare against Ariad's stated controls.
- **Nothing has been fixed.** This file is the only change from the review.
- The repository is on `main` with no commits yet. `replatform-data.md`, `decisions.md`, and `transformations.md` are untracked, and `replatform-flow.md` has unstaged changes.
- Create a branch before editing. Do not commit to `main`.
- Line numbers below refer to the unedited docs and will drift once editing starts.

## Answers from the owner

| Topic | Answer | What it means for the docs |
|---|---|---|
| Config targets | App Config is the target if the app repo already uses a config server. Otherwise the target is Helm values files. Key Vault is always the target for secrets. | Add `app_config` to `destination`. Add a matching computed list to `target_state`. Remove workload identity as a config store from Flow line 95. Correct Data line 395, which says only Helm and Key Vault inject config. |
| Unit of work | TLA | Rename `{app}`, `{tla/app}`, and `app_info.yaml` in Flow to `<tla>` and `tla_info.yaml`. |
| Shared context manager | A deterministic tool. Flow runs a "pass" of it on every commit. | "Pass" means one run of the tool, not a separate component. See [New issues](#new-issues-from-the-answers). |
| Scope of "done" | Includes data migration, cutover, and decommissioning | These need defining in Flow, and `target_state` needs data store and integration sections. |
| Ticket system | Varies by customer, but always supports dependencies and webhooks. GitHub Issues is the fallback. | Ticket relationships can carry plan order. Describe tickets generically, and keep GitHub only as an example or the fallback. |
| Recording the decider | Must be recorded; Ariad's system may not cover it | Add `decided_by` to the repo data so the record doesn't depend on Ariad. |
| Partial progress | Allowed: parts of a TLA can move while other decisions are open | Replace the global `settled` gate with per-section settling. |

## New issues from the answers

These need an owner decision or confirmation before the affected text is rewritten.

1. **A deterministic tool can't do everything the docs give it.**
   - Flow lines 62 and 67 have the shared context manager extract data from evidence, including SDDs and scan PDFs.
   - The investigation docs produce Markdown findings, which a deterministic tool can't reliably parse.
   - Flow line 108 and Data line 897 call `suggested` "the agent's suggestion", but the tool raises the items.
   - **Recommended:** agents write structured findings and suggestions into `evidence/`. The tool only validates, merges, and computes. This also means changing the investigation output contract.
2. **Scope of the config-server rule.** This handoff assumes it applies per repository, so one repo's non-secret keys all go to App Config. Confirm it isn't per key. The tool can then derive the suggestion from `kind: config_server` items, but the rule should say how to treat a repo that has both config server keys and file-based keys.
3. **Concurrency is still unstated.** Being deterministic doesn't stop two commits from starting overlapping passes. **Recommended:** one run at a time per TLA.
4. **Pass commits can retrigger the pass.** The tool writes to watched paths. It must make no commit when nothing changed, and `last_modified` must go or the tool will always see a change.
5. **`decided_by` doesn't settle the proof question.** The field records who decided. Whether commits must also be signed is still open.

## Contradictions between the docs

| # | Topic | Flow | Data | Resolution |
|---|---|---|---|---|
| 1 | Config targets | App Config, Key Vault, workload identity (95) | `helm_value`, `key_vault_secret`, `remove` (964, 395) | **Decided:** see the config targets answer. |
| 2 | What a config decision binds | Logical settings from capability contracts (95) | Current keys, `config.<repo>.<name>` (960) | Recommended: keep Data, with contract settings as `new` items. |
| 3 | Staleness | Whole decision goes stale when the fingerprint changes (114) | Only items whose fresh suggestion differs (900) | Recommended: use Data. |
| 4 | Ticket unit | One per decision (118) | One per domain file (1030) | Recommended: one per file. Define "decision" as an item and "decision file" as the file. |
| 5 | Unit of work | `{app}`, `app_info.yaml` (21, 83) | `<tla>`, `tla_info.yaml` | **Decided:** TLA. The investigation docs also still use `discovery-data/<tla>/discovery.yaml`. |
| 6 | Sequence | Decisions evolve the target state (87) | Decisions come before `target_state` (20); "computed from evidence" (10) | Recommended: use Flow and fix both Data lines. |
| 7 | Readiness | Extracted after settling; findings can reopen decisions (97-99) | Written directly by investigators and humans (1042) | Recommended: add `readiness.yaml` and `current_state.yaml` to the pass triggers (88). |
| 8 | Planning output | Ticket relationships; readiness isn't an input (128-131) | `transitions.yaml`, computed using readiness (22, 1129) | Recommended: delete `transitions.yaml` and make readiness a planning input. |
| 9 | Who adds `new` items | Not stated | Humans (961) and the pass (1002) | Recommended: both can; fix line 961. |
| 10 | Discovery done | "No unknowns" (100) | `unknown` is valid almost everywhere (31) | Recommended: gate on a named list of required fields. |
| 11 | Gates | `settled: true` (96, 127) | Two "Phase gate" sections, one a tool and one a lint (1017, 1112) | Recommended: one tool reporting each stage, per section. |
| 12 | Catalog location | `reference/` (27) | Repo root (1046) | Recommended: `reference/`. |
| 13 | Ticket system | Customer's system (46) | GitHub issues (124, 1092) | **Decided:** see the ticket system answer. |

Also found after the first review: Data line 890 says discovery skills and rules raise decisions, and line 900 says "re-running discovery" recomputes fingerprints. Both should say the pass does this.

## Gaps

- **Not in the schema, but Flow relies on them:** target capabilities, configuration contracts, producer→consumer links, retired keys, and `settled` with its fingerprint.
- **Target fields with no owner:** `will_migrate` and `target_platform` are decisions in `decisions.md` but have no decision file. `networks`, `regions`, `infrastructure`, `substitutions`, and `runtime_profile` have no stated source.
- **Deadlock:** the gate needs `will_migrate` from `target_state`, but `target_state` can't complete until the gate passes.
- **Missing target sections:** `data_storage` and `integrations` have no target equivalent. Both are now required, because data migration is in scope.
- **`new` config items:** they have no `environments` field, despite Data line 969. They also have no repository, so a new Helm value has nowhere to land under `application_repos`.
- **Readiness catalog:**
  - Certificates and firewall requests are promised (Data 21) but have no checks.
  - App Config has no check either, and now needs one.
  - Conditional checks are prose ("Not needed when...") while the gate requires every check. Add `applies_when`.
- **Empty values mean three things:** not decided (778), create one (747), or `pending_decision`.
- **Open questions:** Data line 124 says they must be resolved before the target state can be populated, but no gate checks them.

## Design risks

- **Lost updates:** the decision tool replaces the whole file (971), so a pass that ran in between gets overwritten. The pass and humans also share a file, which undercuts the rationale at Data line 25.
- **False staleness:** if `date_checked` feeds a fingerprint, re-running an investigation marks decisions stale with no real change. Fingerprint values only.
- **Accidental removal:** a key with no recorded consumers technically satisfies "only consumers are retired" (403). Require at least one consumer with a capability. The `file` shorthand makes this more likely.
- **Secrets in evidence:** the value-free rule (41) doesn't cover `evidence/`, which stores raw material. Add a secret scan before commit.
- **`reference/` changes:** a rule change reruns the pass for every TLA, including finished ones. Pin a reference version per TLA.
- **Drift:** applications keep changing during a migration. Record the commit SHA in the evidence, and re-run investigations when it moves.

## Simplifications

1. **Derive decision status instead of storing it (biggest win).** The tool owns a suggestions file, and humans own a file of `{id, decided, decided_by, fingerprint}`. Open, stale, and obsolete come from comparing the two. This removes `stale`, `new_suggestion`, `obsolete`, and the revival rules, and it fixes lost updates. The decision tool would need to read both files.
2. **Make `target_state.yaml` fully computed.** Turn every hand-set field into a decision. This clears the deadlock and leaves one rule: never edit it by hand.
3. **Give each doc one job.** Flow owns the process and links to Data for the schema. Most of the contradictions come from describing the decision rules twice.
4. **Delete what Git or other fields already cover:**
   - `history.jsonl`
   - `meta.last_modified`
   - `transitions.yaml`
   - `repositories.url`, which breaks the rule at Data line 37
   - The `file` shorthand on config items
5. **Use one way to say each thing:**
   - `ntappsec: none` and `status: absent` mean the same thing.
   - Merge `upstream_data_flows` and `downstream_data_flows` into `access`.
   - Always key `runtime_profile` by repository.
   - Normalize plain and evidence-wrapped values in one loader.
6. **Move hard-coded gate rules into the catalog.** The rules at Data lines 1021-1026 belong there, so a new capability doesn't require a code change.
7. **Use one fingerprint mechanism.** Decisions, tickets, and `settled` each describe their own. Per-section fingerprints can serve all three.

## Process improvements

- **Prove it on a thin slice first.** The tool, rules, and catalogs don't exist yet (Flow 120). Run config only, on one TLA, end to end before finalizing the LDAP and authorization schemas.
- **Settle by section.** Tickets already track the sections they read, and Data line 1032 already assumes partial gates.
- **Define the back half.** Add environment promotion, data migration, cutover, rollback, and decommissioning. Reconsider deferring CI/CD and batch jobs (Data 1139), since both can block a migration.
- **Make verification concrete.** Each capability rule should define its own check. LDAP records are already a contract, so they could generate tests.
- **Make discovery visible.** Investigations have no tickets. Add a ticket per investigation or a generated status report.
- **Add bulk accept to the decision tool,** excluding any `is_secret: unknown` item.
- **Start with Ariad's signed definition of done.** Ariad requires one before agents start, but Flow has no such step.

## Mechanical fixes

None of these depend on open questions.

- Fix 14 broken links in Data: 13 to `#evidence` (should be `#evidence-wrapper`) and 1 to `#discovery` (should be `#tla-info`).
- Rename the duplicate "Phase gate" heading. Links meant for the readiness gate land on the decisions gate. "Purpose" and "File layout" are duplicated too.
- Fix the typos `EmtityManager` (293) and `JbdcTemplate` (312).
- Remove the repeated text at Flow lines 135 and 145.
- Make date examples consistent. `last_modified` examples aren't timestamps, and `date_checked` is unquoted at line 567. Skip `last_modified` if it's being deleted.
- Align enums with the lowercase snake_case rule, such as `n/a` and `App Service`.
- Replace `discovery.yaml` in `readiness-checks.yaml` line 14. The catalog field is `performer`, so name it in the Data catalog description.
- `infrastructure_repo.strategy` allows `unknown` in the catalog, but the gate rejects it (1119). Remove it from the allowed values or note why it's there.

## Suggested order of work

1. Get owner answers on [New issues](#new-issues-from-the-answers) items 1-3.
2. Create a branch and apply the mechanical fixes.
3. Apply the decided items: TLA naming, config targets, generic tickets, and `decided_by`.
4. Get approval for simplifications 1 and 2, then apply them, because they rewrite the decision and target state sections.
5. Resolve the remaining contradictions and cut Flow's duplicated rules.
6. Add the missing target sections and the new phases.
7. Update `readiness-checks.yaml`, `decisions.md`, and the investigation docs to match.
