# Replatforming docs review: handoff

Date: 2026-11-06

## Status

- The owner's answers are applied on the branch `docs/replatform-review-answers`. **Nothing is committed yet.**
- Changed files: the `docs/flow-*.md` files (Flow), the `docs/data-*.md` files (Data), `reference/readiness-checks.yaml`, `reference/decisions.md`, and the three `investigation/` docs.
- All the mechanical fixes are done.
- Checked: every Markdown link resolves, no heading is duplicated, and the JSON and YAML examples parse.
- The [empty values](#empty-values) rule is applied.
- Still open: [choices made while applying the answers](#choices-to-review) to review, and the [deferred topics](#deferred-topics).

## Empty values

Applied. A `target_state` field is never empty. It holds a value, or one of three explicit values:

| Value | Meaning | Gate |
|---|---|---|
| `pending_decision` | Waiting on a human decision | Blocks |
| `unknown` | Waiting on evidence, such as `networks` not yet found in the SDD | Blocks |
| `create` | Decided: it doesn't exist and must be created, such as `mirror_repo_url: create` | Passes, and planning creates a ticket |

An absent field means only an optional field that doesn't apply, such as `autoscaling`. `create` applies to `infrastructure_repos`, `isolation_zone_repo`, and `mirror_repo_url`.

## Choices to review

Applying the answers needed details the answers didn't state. Each of these is in the docs and is easy to change.

**Agents and runs**

1. The two agents are named the **extraction agent** and the **decision agent**.
2. The skip marker is `[skip agents]`. The decision agent's own commits carry it, because it writes to paths it watches. The extraction agent's commits don't, because they are the decision agent's input.
3. The investigation output contract did not change. The extraction agent can read Markdown findings, so only the paths moved to `data/<tla>/evidence/`.

**Decision files**

4. A file has two top-level maps keyed by item ID: `suggestions` and `decisions`. The decision agent rewrites all of `suggestions`.
5. This also fixes lost updates. If a human's download overwrites newer suggestions, the next run restores them, and `decisions` is never touched by the agent.
6. A decision stores the `fingerprint` of the suggestion it answered. An item goes stale only when the suggested values change, not when the inputs change. As a result:
   - An item with no recommendation never goes stale.
   - An obsolete item that returns with the same suggestion comes back as decided, without a human confirming it. The old rule revived it as stale.
7. `added_by_hand: true` marks items humans add, so they aren't read as obsolete.
8. `target_state` citations were renamed from `decision`/`decisions` to `item`/`items`, because a decision is now the whole file.
9. `new` config items now have `repository`, `name`, and `environments`, and their ID is `config.<repository>.<name>`. The `config.new.` prefix is gone.

**New decisions**

10. To make `target_state` fully computed, these decision files are new: `will_migrate`, `target_platform`, `infrastructure`, `runtime_profile`, `data_storage`, and `integrations`.
11. `mirror_repo_url` lives in `will_migrate`, `environments` in `target_platform`, and the infrastructure and isolation zone repos in `infrastructure`.
12. `networks` and `regions` are extracted into `tla_info.yaml` as `target_networks` and `target_regions`, then copied to `target_state`. This keeps the decision agent as the only writer of `target_state`.
13. The `data_storage` and `integrations` fields are a first draft: `disposition` (`migrate`/`keep`/`retire` and `keep`/`reroute`/`retire`), target fields, and `reason`. They need review by someone who knows the data migration.

**Config**

14. The destination rule, applied per key: `is_secret: true` goes to Key Vault, then `kind: config_server` goes to App Config, and anything else goes to Helm.
15. `is_secret: unknown` gets no destination suggestion, so a possible secret is never suggested for Helm or App Config.
16. When several sources define a key, `kind` is the one in effect under `precedence`. For example, a key with a file default that the config server overrides is `config_server`.
17. `app_config_keys` is a TLA-level list like `key_vault_secrets`. The docs assume one App Config store per environment. **Confirm this**, because a shared store with labels would change the list.

**Gate and readiness**

18. There is now one [Phase gate](docs/data-phase-gate.md#phase-gate) section with stages for decisions, readiness, and discovery complete. It no longer holds back `target_state.yaml`, which clears the deadlock. A repository with no decided `will_migrate` counts as migrating.
19. "Discovery complete" follows the owner's wording and adds the open questions check. It doesn't require the readiness stage. A readiness check that hasn't passed blocks only the transformations that depend on it.
20. Open questions can't be tied to a section, so they block discovery complete only, not individual sections.
21. Catalog entries gained `suggestion`, `sections`, and `rules`. The gate rules are still listed in Data as the seed catalog until `reference/` exists.
22. `applies_when` matches items, for example `{item: "config.*", destination: app_config}`. This keeps conditions in the catalog rather than in gate code.
23. The new `certificates`, `firewall_requests`, and `app_config` checks are a first draft. Confirm their `performer` and `lookup` values.
24. Enum alignment also changed `CKP` and `ACA` values to `ckp` and `aca`.

### Side effects of removing evidence from data

The answer went further than wrapped values, so all evidence records came out of the data files. That removed some controls:

- `suggested.evidence` is gone. The decision tool shows `raised_by.inputs` instead, which already lists evidence files.
- The readiness rule "every result has at least one evidence record" is gone. Results also no longer say why they are `not_needed` or `unknown`; the evidence files do.
- The rule "`ntappsec: present` needs `kind: source_code` evidence" can't be checked by the gate anymore. It is now a definition the extraction agent must follow.
- The evidence `kind` list and `date_checked` are gone. The investigation docs keep their own citations.

If any of these should stay enforced, the check has to read `evidence/` directly.

### Known leftovers

- `reference/readiness-checks.yaml` is still at this repository's root. The docs now say `reference/`, which is the layout of the shared context repository, so the file should move when that repository is created.
- The LDAP and identity investigation docs read infrastructure and isolation-zone repositories from `tla_info.yaml`, which lists only application repositories. Those URLs now come from the `infrastructure` decision.
- `investigation/phase-configuration-inventory.md` and the identity doc still name older schema fields, such as `scope.shared_services.key_vault`.
- Flow's end state includes data migration, cutover, and decommissioning, but Flow doesn't define them yet. That is under Process improvements below.

## Deferred topics

The owner will come back to these. Notes in *italics* say what this round changed.

### Not in the schema, but Flow relies on them

*Picked up on 2026-11-07. See [Schema gap choices](#schema-gap-choices) below.*

Target capabilities, configuration contracts, producer→consumer links, retired keys, and section fingerprints.

*`settled` is no longer a stored field: the gate reports it. Tickets still need somewhere to read section fingerprints from.*

### Design risks

- **Accidental removal:** *Addressed by choice S4.* A key with no recorded consumers technically satisfies "only consumers are retired" (see `consumers` in [config items](docs/data-current-state.md#repository-config-items)). Require at least one consumer with a capability.
- **Secrets in evidence:** the value-free rule doesn't cover `evidence/`, which stores raw material. Add a secret scan before commit.
- **`reference/` changes:** *Addressed by choice S6.* A rule change reruns the decision agent for every TLA, including finished ones. Pin a reference version per TLA.

### Process improvements

- **Prove it on a thin slice first.** The tools, rules, and catalogs don't exist yet. Run config only, on one TLA, end to end before finalizing the LDAP and authorization schemas.
- **Define the back half.** Add environment promotion, data migration, cutover, rollback, and decommissioning. Reconsider deferring CI/CD and batch jobs ([Deferred](docs/data-deferred.md#deferred)), since both can block a migration.
- **Make verification concrete.** Each capability rule should define its own check. LDAP records are already a contract, so they could generate tests.
- **Make discovery visible.** Investigations have no tickets. Add a ticket per investigation or a generated status report.
- **Add bulk accept to the decision tool,** excluding any `is_secret: unknown` item. *Those items now have no destination suggestion, so bulk accept would skip them anyway.*
- **Start with Ariad's signed definition of done.** Ariad requires one before agents start, but Flow has no such step.

## Schema gap choices

The schema gap topic is applied in [Data](docs/data-overview.md) and Flow, and not yet committed. Each choice needs the owner's review.

**Capabilities and contracts**

- **S1.** Target capabilities are a computed `capabilities` section in `target_state.yaml`, with `status` of `retained`, `replaced`, `retired`, or `new`. See [Target capabilities](docs/data-target-state.md#target-capabilities).
- **S2.** A configuration contract is a `contract` list on a capability. Each setting has `setting`, `purpose`, `sensitivity` (`secret`, `not_secret`, `unknown`), `required`, and the `item` ID of the `new` config item that binds it. A required setting with no `item` fails the gate, through a new `config` catalog rule.

**Links and removal**

- **S3.** Producer→consumer links are `consumers` records, with `repository` and `capability`, on `key_vault_secrets` and `app_config_keys`. Helm values have none. They are computed from config item `consumers` and from contracts.
- **S4.** Retired keys are a computed `retired_config` section, one record per `remove` decision. The decision agent suggests `remove` only for a key with at least one consumer that has a capability, all of them retired. A human can still decide `remove` with a `reason`, and a `remove` with neither a capability-backed consumer nor a `reason` fails the gate. This closes the accidental-removal risk.

**Fingerprints**

- **S5.** Section fingerprints are in `target_state.yaml` under `meta.fingerprints`, written by the decision agent. A section is a top-level field, except that each `application_repos.<repository>` is its own section. The fingerprint includes `pending_decision` values, so a section that settles changes it.
- **S6.** `meta.reference_version` pins the `reference/` version a TLA uses. Moving the pin is a decision for that TLA. This closes the `reference/` risk, but a decision file for the pin isn't defined yet.

**Still open**

- The catalog entries for capabilities and the `reference/` layout don't exist yet, so `status`, `replaces`, and the contract rules are examples.
- The pin decision (S6) needs a catalog entry, probably a `reference_version` item in `target_platform.json`.

## Suggested order of work

1. Review the [choices](#choices-to-review), especially 6, 13, 17, and the evidence side effects.
2. Commit the branch and open a PR.
3. Review the [schema gap choices](#schema-gap-choices), then commit.
4. Pick up the remaining [deferred topics](#deferred-topics), starting with the back half of the process.
