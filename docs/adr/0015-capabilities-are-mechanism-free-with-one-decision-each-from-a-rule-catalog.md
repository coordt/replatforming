---
status: accepted
---

# Capabilities are mechanism-free, with one decision each, from a Rule catalog

The data docs named "the capability rules in `reference/`" as the source of `target_state.capabilities`, but no such file existed, so every capability field was a declared Gap (ADR 0013). This ADR settles what a capability is and where its target comes from.

- **Ids are mechanism-free.** A capability is what code does, never the mechanism that does it: `directory_lookup`, not `ldap_lookup`. The mechanism is data: `current_state` records the **mechanisms** in use today (`mechanisms: [ldap]`) and the target names one (`mechanism: microsoft_graph`). `replace` means the same capability with a new mechanism.
- **Evidence decides presence.** Each capability has one investigation subskill (`investigation/capability-<id>.md`) that writes `data/<tla>/evidence/capability-<id>.md`, ending with a fixed YAML block. Discovery copies a capability into `current_state` only when the block says it is `present` and `active` in a repository, with at least one consumer file. Any `unknown` applicability or activation fails the discovery phase gate.
- **One item per capability, per TLA.** Every discovered capability raises one `capability_disposition` item, `capability_disposition.{capability}`, whatever the number of repositories: `retain`, `replace` (with `mechanism`) or `retire` (with `reason`). The target record keeps `repositories`.
- **The catalog is one Rule file.** `reference/capabilities.yaml` lists each capability's description, investigation subskill, the mechanisms it `detects`, the item's suggestion, the valid target mechanisms, and the transformations for each outcome (ordered by `reference/tasks.yaml`, ADR 0017) (each target mechanism, and retire). Each mechanism's configuration contract sits under `contracts.{capability}.{mechanism}`, and is the Rule Origin of `capabilities[*].contract[*]`. There is no `category` field.
- **`new` is dropped.** A capability is in the target only because the code has it today. A capability the target needs regardless of current code waits for a real case.
- **`Consumer.capability` is removed from the target state.** Planning orders the runtime producer-to-consumer links (`key_vault_secrets[*].consumers`, `app_config_keys[*].consumers`) only by repository, and the capability link is recoverable from `contract[*].item` and the current-state consumers. `retired_config[*].consumers[*].capability` stays: a removal transformation needs it.

## Considered Options

- **Mechanism in the id (`ldap_lookup` replaced by `graph_lookup`):** rejected. Two ids for one capability make `replaces` a cross-id link, and the catalog would grow by one entry per mechanism.
- **One decision per capability per repository:** rejected. The target mechanism is a TLA choice, and per-repository items repeat the same answer.
- **A capability catalog in prose, or split per capability:** rejected. A Rule must be data that `rp-schema check` can resolve, and one file keeps the `contracts` addresses short.
- **Contracts nested under each mechanism:** rejected. A Rule path needs an entry under every `{name}`, so every mechanism would need a contract, even one with no settings.

## Consequences

- `rp-schema check` checks the catalog's shape and that every `contracts` key names a known capability mechanism. The `capability_disposition` decision type's `resolves_in` is `capabilities.yaml#capabilities.{capability}.mechanisms`.
- The `ldap_attributes` and `graph_access` items wait for `capability_disposition.directory_lookup`; `app_roles` items wait for `capability_disposition.security`.
- The existing identity, LDAP and database investigation phases become the `security`, `directory_lookup` and `data_access` subskills. Adding a capability follows `docs/adding-a-capability.md`.
- The capability Gaps close; the transformation lists start empty and are filled as the transformation skills are written.
