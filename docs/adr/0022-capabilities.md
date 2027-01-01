---
status: accepted
consolidates: [0015]
---

# Capabilities

A capability is something the code does.
Its target comes from one Rule catalog, `reference/capabilities.yaml`.

- **Ids are mechanism-free.**
  An id names what the code does, never the mechanism that does it: `directory_lookup`, not `ldap_lookup`.
  The mechanism is data.
  `current_state` records the **mechanisms** in use today, for example `mechanisms: [ldap]`, and the target names one,
  for example `mechanism: microsoft_graph`.
  `replace` means the same capability with a new mechanism.
- **Evidence decides presence.**
  Each capability has one capability investigation, `skills/investigation`,
  where `<id-with-dashes>` is the capability id with each `_` written as `-`.
  It writes `data/<tla>/evidence/capability-<id-with-dashes>.md`, which ends with a fixed YAML block.
  Discovery copies a capability into `current_state` only when that block says it is `present`
  and `active` in a repository, with at least one consumer file.
  Any `unknown` applicability or activation fails the discovery phase gate.
- **Investigations come in two kinds, split by disposition.**
  A capability investigation collects evidence for one capability's `capability_disposition` item.
  An inventory investigation, `skills/investigation`, collects inventory facts that have no disposition,
  such as the framework, the dependency list, end-of-life components or the configuration key inventory,
  and writes `data/<tla>/evidence/inventory-<id>.md`.
  A finding that would have a disposition belongs to a capability investigation;
  one that would not is an inventory fact.
  A component can appear in both: an inventory records its lifecycle status, a capability records it as a mechanism.
- **One item per capability, per TLA.**
  Every discovered capability raises one `capability_disposition.{capability}` item,
  however many repositories it appears in.
  The item's outcome is `retain`, `replace` (with `mechanism`) or `retire` (with `reason`).
  `edge_routing` is replaced one inbound route at a time, so its `replace` holds `routes`, a map of route to mechanism,
  instead of `mechanism`.
  The target record keeps `repositories`.
- **Every investigated repository counts, whether or not it migrates.**
  The item doesn't depend on `will_migrate`, so the two Decisions can be answered in either order.
  Its suggestion's `raised_by.inputs` names each repository that has the capability.
  `target_state.capabilities` lists every capability some repository has,
  and `repositories` lists only the migrating ones, so it may be empty.
  A capability that only non-migrating repositories have produces no transformation work and has no `contract`,
  though its replacement may still need infrastructure, such as an ingress.
- **The catalog is one Rule file.**
  For each capability, `reference/capabilities.yaml` lists its description, its capability investigation,
  the mechanisms it `detects`, the item's suggestion, the valid target mechanisms,
  and the transformations for each outcome.
  The transformation lists are sets of task ids, ordered by `reference/tasks.yaml`
  (ADR 0023), and naming a task there is its `capability_outcome` task trigger.
  Each mechanism's configuration contract sits under `contracts.{capability}.{mechanism}`
  and is the Rule Origin of `capabilities[*].contract[*]`.
  There is no `category` field.
- **There is no `new` disposition.**
  A capability is in the target only because the code has it today.
- **The target state has no `Consumer.capability`.**
  Planning orders producer-to-consumer links only by repository,
  and the capability link can be recovered from `contract[*].item` and the current-state consumers.
  `retired_config[*].consumers[*].capability` stays, because a removal transformation needs it.

`rp-schema check` checks the catalog's shape, and checks that every `contracts` key names a known capability mechanism.
The `capability_disposition` decision type's `resolves_in` is `capabilities.yaml#capabilities.{capability}.mechanisms`.
The `ldap_attributes` and `graph_access` items wait for `capability_disposition.directory_lookup`,
and `app_roles` items wait for `capability_disposition.security`.
Adding a capability follows `docs/adding-a-capability.md`.

## Considered Options

- **The mechanism in the id (`ldap_lookup` replaced by `graph_lookup`):** rejected.
  Two ids for one capability would make `replaces` a link across ids,
  and the catalog would grow by one entry per mechanism.
- **One decision per capability per repository:** rejected because the target mechanism is a TLA-level choice,
  and per-repository items would repeat the same answer.
- **A capability catalog in prose, or split into one file per capability:** rejected.
  A Rule must be data that `rp-schema check` can resolve, and one file keeps the `contracts` addresses short.
- **Every investigation is a capability investigation:** rejected.
  Facts such as the framework or the dependency list have no disposition,
  so as capabilities they would raise a `capability_disposition` item nobody can answer.
- **Contracts nested under each mechanism:** rejected because a Rule path needs an entry under every `{name}`,
  so every mechanism would need a contract, even one with no settings.
