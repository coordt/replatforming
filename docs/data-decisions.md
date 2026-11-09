# Decisions

## Why decisions exist

Some aspects of the current state need a human choice before the target state can be specified, for example, which configuration keys hold sensitive values. The decision agent may suggest an answer, but the human has the final say. Decisions are recorded in `decisions/` so they can be tracked, reviewed, and used as inputs to the target state and to transformations.

A decision is a choice about something discovered. A gap in discovery or investigation is an open question (`open_questions_url`), not a decision.

## Decision files

`data/<tla>/decisions/<decision>.json`. There is one decision per file and one ticket per decision: the ticket says a decision must be made and points to the file where it is made. A decision may hold many items, such as one item per config key. JSON lets a browser-based decision tool read and write the files natively. Each decision's item fields are defined by the [catalog](#decision-catalog) in `reference/`.

Each file has the standard `meta` section and two maps keyed by item ID. The ID is stable, and `target_state` records cite it.

```json
{
  "meta": { "schema_version": "1.0" },
  "suggestions": {
    "ldap.reponame1.department": {
      "disposition": "token_claim",
      "target": "department",
      "raised_by": {
        "trigger": "attribute_consumed",
        "inputs": [
          "current_state.repositories.reponame1.ldap_lookups.find-user-by-sam",
          "evidence/ldap-lookup-findings.md"
        ]
      }
    }
  },
  "decisions": {
    "ldap.reponame1.department": {
      "disposition": "approved_directory_lookup",
      "target": "department",
      "decided_by": "Alice Smith",
      "fingerprint": "9f2c41d7"
    }
  }
}
```

- **suggestions:** Owned by the decision agent, which rewrites this map on every run and never writes to `decisions`. A suggestion has the item's fields plus `raised_by`: the catalog trigger that fired and the inputs behind it (other item IDs, current-state fields, evidence files). A suggestion may leave the item's fields absent when there is no recommendation.
- **decisions:** Owned by humans and the decision tool. An entry has the item's fields plus:
  - **decided_by:** The person who made the decision. A BSC team member records it by committing, so the commit author may be someone else. When it was made comes from Git history.
  - **fingerprint:** The fingerprint of the suggestion it answers.
  - **added_by_hand:** `true` for an item a human added, which has no suggestion and no `fingerprint`.

Accepting a suggestion means copying its fields into `decisions`. Consumers read only `decisions`.

## Item status

Status is derived by comparing the two maps. It is never stored.

| Status | Condition |
| --- | --- |
| `open` | A suggestion with no decision. |
| `decided` | A decision whose `fingerprint` matches its suggestion, or one with `added_by_hand: true`. |
| `stale` | A decision whose `fingerprint` does not match its suggestion. A human clears it by confirming or changing the decision, which records the current fingerprint. |
| `obsolete` | A decision with no suggestion and no `added_by_hand`: the trigger no longer fires, for example because the attribute is no longer consumed. It stays as a record, is not required, and consumers ignore it. |

If a trigger fires again, the suggestion returns and the same comparison applies. A changed decision changes the inputs of downstream suggestions, so revisions cascade the same way. A run applies cascades for at most 3 rounds. If the cap is reached, it stops and opens a question for a human.

An item with `added_by_hand: true` has no suggestion, so it is exempt from the rule that every current-state item needs a suggestion and from the `obsolete` check. It still follows the `will_migrate` rule below.

A **fingerprint** is a hash of a record's canonical JSON. A suggestion's fingerprint covers every field except `raised_by`, so only a change in what is suggested can make an item stale. The same mechanism fingerprints `target_state` sections for tickets. See [Sections and fingerprints](data-target-state.md#sections-and-fingerprints).

A decision is made when every item that is not `obsolete` is `decided`. One ticket is opened per decision with `open` or `stale` items. It closes when none remain, or as "no longer required" when every item is `obsolete`. The Git commit, not the ticket, is the decision.

Decisions may also be raised during planning and transformation, for example from readiness results. They use the same files, block the dependent tickets until decided, and re-open the gate only for the dependent sections.

Triggers fire only for repositories where `will_migrate` is not `false`. Items for a repository with `will_migrate: false` are never raised and become `obsolete`, so nothing from that repository reaches `key_vault_secrets` or the other target sections.

## Will migrate decision

`decisions/will_migrate.json` holds one item per repository in `tla_info.application_repos`, id `will_migrate.<repository>`. It is the first decision. `target_state` shows `pending_decision` for every repository's `will_migrate` until its item is `decided`.

- **will_migrate:** `true` or `false`.
- **mirror_repo_url:** The URL of the mirrored repository, or `create`. Required when `will_migrate` is `true`.
- **reason:** Required when `will_migrate` is `false`.

## Target platform decision

`decisions/target_platform.json` holds one TLA-level item, id `target_platform.<tla>`.

- **target_platform:** `aca` or `ckp` (`ckp` is the internal name for AKS). The suggestion is `ckp` unless the evidence rules it out. A value of `ckp` raises the [ckp_cluster decision](#ckp_cluster-decision). `aca` deploys into the Azure subnets in `tla_info.deployed_networks`.
- **environments:** The target environments, which is also the rollout order. The suggestion is `current_state.environments`.
- **environment_mapping:** A map of each target environment to the current environment it replaces, or `new`. The suggestion maps each current environment to itself.

## Business unit decision

`decisions/business_unit.json` holds one TLA-level item, id `business_unit.<tla>`. It is always raised, because the sources of the abbreviation disagree.

- **business_unit_abbr:** The abbreviation used in tagging and CKP cluster assignment. The suggestion is `tla_info.business_unit_abbr`, with the other values found in the evidence listed in `raised_by`. A decided value drives the infrastructure part. When `target_platform` is `ckp`, it must be a key under `ckp_cluster` in `reference/networks.yaml`. See the catalog entry in `reference/decisions.yaml`.

## ckp_cluster decision

`decisions/ckp_cluster.json` holds one item per target environment, id `ckp_cluster.<environment>`. It is raised only when `target_platform` is `ckp`, never for `aca`, and only once the `business_unit_abbr` is decided, because the candidate clusters in `reference/networks.yaml` are keyed by it. One cluster is chosen per environment; regions are checked by the `platform_onboarding` readiness check. It feeds the `networks` section of that environment's infrastructure part. See the catalog entry in `reference/decisions.yaml`.

- **ckp_cluster:** The name of the cluster the application runs on in that environment, chosen from the candidates in `reference/networks.yaml`. The suggestion is the candidate when there is exactly one, and absent when there are several.
- **hostnames:** The hostnames the application is reached at, which are the certificate subjects. Required, and must not be empty.
- **namespace:** The cluster namespace. Required.

The crosswalk and external user identity items feed `authorization.identity_crosswalk` and `authorization.external_user_identity` in `target_state`. See [Target identity and authorization](data-target-state.md#target-identity-and-authorization).

## Decision catalog

The decisions are defined in `reference/`, so the target-state rules can name the decisions they depend on. Each catalog entry has:

- **trigger:** What indicates the decision is required.
- **schema:** The fields of each item.
- **suggestion:** How the decision agent computes the suggestion.
- **sections:** The `target_state` sections the decision feeds.
- **rules:** Checks the [phase gate](data-phase-gate.md#phase-gate) runs for this decision, so a new capability needs no gate code change.

The seed catalog has these rules:

- `config`: two items share a `target_name` and disagree on `destination` or `delivery`, so a secret shared by repositories cannot be ruled two ways.
- `config`: a `discovered` item decided `remove` has no consumer with a `capability` and no `reason`.
- `config`: a required setting in a target capability contract has no config item.
- `will_migrate`: a repository whose `will_migrate` item is `decided` as `true` has no value for `ldap_lookups`, `ntappsec`, or `authorization`. An undecided repository is skipped.
- `ldap_attributes`: an attribute in a lookup's `attributes_consumed` has no decision.
- `directory_lookup`: a consumed attribute outside the `User.ReadBasic.All` set is `approved_directory_lookup` and `User.Read.All` is not in `permissions`, or `permissions` lists `Directory.Read.All` or any write permission.
- `authorization`: an item that is not `representable_as_role: true` has no `reason`.
