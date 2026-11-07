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

- **target_platform:** `aca`, `ckp`, or `aks`. The suggestion is `ckp` unless the evidence rules it out. A value of `ckp` or `aks` raises the [cluster decision](#cluster-decision).
- **environments:** The target environments, which is also the rollout order. The suggestion is `current_state.environments`.
- **environment_mapping:** A map of each target environment to the current environment it replaces, or `new`. The suggestion maps each current environment to itself.

## Business unit decision

`decisions/business_unit.json` holds one TLA-level item, id `business_unit.<tla>`. It is always raised, because the sources of the abbreviation disagree.

- **business_unit_abbr:** The abbreviation used in tagging and CKP cluster assignment. The suggestion is `tla_info.business_unit_abbr`, with the other values found in the evidence listed in `raised_by`.

## Cluster decision

`decisions/cluster.json` holds one item per target environment, id `cluster.<environment>`. It is raised only when `target_platform` is `ckp` or `aks`, never for `aca`. The `cluster` network record comes from `reference/networks.yaml`, chosen using the [business unit decision](#business-unit-decision), so this decision waits for it.

- **cluster:** The cluster the application runs on in that environment, supplied by a human.

## Infrastructure decision

`decisions/infrastructure.json` holds these items:

- **`infrastructure.repositories`**, TLA-level, with `infrastructure_repos` and `isolation_zone_repo`. Each is a repository location or `create`.
- **One per configuration**, id `infrastructure.<configuration>`, with `needed` and `rationale`. See [Infrastructure](data-target-state.md#infrastructure).

## Runtime profile decision

`decisions/runtime_profile.json` holds one item per environment and repository with `will_migrate: true`, id `runtime_profile.<environment>.<repository>`, with the target [runtime profile](data-target-state.md#fields) fields. The suggestion is sized from `current_state.runtime_profile`, which is extracted from evidence such as PCF configurations.

## Data storage decision

`decisions/data_storage.json` holds one item per [data store](data-current-state.md#data-stores) record, id `data_storage.<name>.<environment>`.

- **disposition:** `migrate`, `keep` (stays where it is and is reached from the target platform), or `retire`.
- **target_service, target_engine_version:** The target for a `migrate` item.
- **migration_approach:** How the data moves. Required for `migrate`.
- **reason:** Required for `keep` and `retire`.

## Integrations decision

`decisions/integrations.json` holds one item per [integration](data-current-state.md#integrations), id `integrations.<name>` with the name in lowercase kebab case.

- **disposition:** `keep`, `reroute`, or `retire`.
- **destinations:** The target per-environment map of `ip` and `ports`. Required unless `disposition` is `retire`.
- **reason:** Required for `retire`.

## Config decisions

`decisions/config.json` holds one item for each [config item](data-current-state.md#repository-config-items), plus any new items. The human answers "what is this key, and where does it go on the target platform?" once per repository and key. The answer spans every environment and profile where the key is used, and the name is the same in each environment.

```json
{
  "meta": { "schema_version": "1.0" },
  "suggestions": {
    "config.reponame1.db-password": {
      "origin": "discovered",
      "repository": "reponame1",
      "name": "db-password",
      "environments": ["DEV", "UAT", "PROD"],
      "destination": "key_vault_secret",
      "target_name": "tst-db-password",
      "delivery": "app_reads_vault",
      "raised_by": {
        "trigger": "config_item",
        "inputs": [
          "current_state.repositories.reponame1.config_items.db-password",
          "evidence/configuration-findings.md"
        ]
      }
    },
    "config.reponame1.log-level": {
      "origin": "discovered",
      "repository": "reponame1",
      "name": "log-level",
      "environments": ["DEV", "UAT", "PROD"],
      "destination": "helm_value",
      "target_name": "app.logLevel",
      "raised_by": {
        "trigger": "config_item",
        "inputs": [
          "current_state.repositories.reponame1.config_items.log-level",
          "evidence/configuration-findings.md"
        ]
      }
    }
  },
  "decisions": {
    "config.reponame1.db-password": {
      "origin": "discovered",
      "repository": "reponame1",
      "name": "db-password",
      "environments": ["DEV", "UAT", "PROD"],
      "destination": "key_vault_secret",
      "target_name": "tst-db-password",
      "delivery": "app_reads_vault",
      "decided_by": "Alice Smith",
      "fingerprint": "4be07a13"
    },
    "config.reponame1.app-registration-secret": {
      "origin": "new",
      "repository": "reponame1",
      "name": "app-registration-secret",
      "environments": ["DEV", "UAT", "PROD"],
      "destination": "key_vault_secret",
      "target_name": "tst-app-registration-secret",
      "delivery": "env_var",
      "reason": "Client secret for the app registration.",
      "decided_by": "Alice Smith",
      "added_by_hand": true
    }
  }
}
```

The ID is `config.<repository>.<name>`. Every item has these fields, whatever its origin:

- **origin:** `discovered` for an item that matches a current state config item, or `new` for an item with no current equivalent, such as an app registration client secret or a certificate. Humans add `new` items by hand, and the decision agent suggests them from capability configuration contracts. Every current state config item must have a suggestion, so a discovered item with no decision fails the gate.
- **repository, name:** The repository the item belongs to and the key name. For a `discovered` item, this is the current state key.
- **environments:** The environments the item applies to. For a `discovered` item, the suggestion copies them from the current state item.
- **destination:** `helm_value`, `app_config`, `key_vault_secret`, or `remove`. `key_vault_secret` means the item is a secret.
- **target_name:** The Helm value key path, the App Config key, or the Key Vault secret name. Required unless `destination` is `remove`.
- **delivery:** Required for `key_vault_secret`: `env_var`, `mounted_file`, or `app_reads_vault` (the default). It replaces the injection that PCF service bindings provided.
- **reason:** Required for `remove` and for `new` items. Explains why the item has no target equivalent or why it is added.

The rule is applied per key, because a repository may use both a config server and files. The suggestion is `key_vault_secret` when `is_secret` is `true`. Otherwise, it is `app_config` when `kind` is `config_server`, and `helm_value` for any other kind. An item with `is_secret: unknown` gets no `destination` suggestion.

Each environment has its own Key Vault, App Config store, and Helm values, so a decision does not vary by environment.

The decision tool is a basic HTML page. The user opens a decision file, reviews the items, and downloads an updated file to replace it. The page needs no server and changes only `decisions`. If the decision agent ran in the meantime, its next run rewrites `suggestions` and status is derived again, so nothing is lost. A decision counts only once the file is committed and passes the [phase gate](data-phase-gate.md#phase-gate). For each config item the page shows the current source (`kind`, `location`, `access`, `consumers`), what happens when the item is missing and how config is loaded (from [config behavior](data-current-state.md#repository-config-behavior)), the suggestion with its `raised_by` inputs, and the resulting target in plain language, such as a Helm key path, an App Config key, or a Key Vault secret name and its delivery.

## Identity and authorization decisions

Three decisions hold the human choices about identity and authorization. The decision agent raises each item from the [LDAP lookups](data-current-state.md#repository-ldap-lookups) and [authorization](data-current-state.md#repository-authorization) records.

### LDAP attributes

`decisions/ldap_attributes.json` holds one item per consumed LDAP attribute, id `ldap.<repository>.<attribute>`. Every attribute in a lookup's `attributes_consumed` needs one.

- **disposition:** `token_claim`, `approved_directory_lookup`, or `not_needed`.
- **target:** The token claim or Microsoft Graph property. Not required for `not_needed`.

### Directory lookup

`decisions/directory_lookup.json` holds one TLA-level item, id `directory_lookup.<tla>`. It is required only when at least one attribute is `approved_directory_lookup`.

- **mechanism:** `graph_users_api`.
- **calling_identity.type:** Depends on the target platform: `workload_identity` for `ckp`, or `system_assigned` or `user_assigned` for `aca`.
- **permissions:** Only `User.ReadBasic.All` and `User.Read.All`. `User.ReadBasic.All` covers only `id`, `displayName`, `givenName`, `surname`, `mail`, and `userPrincipalName`. Any other consumed property needs `User.Read.All`. The property-to-permission map lives in `reference/`.

Once this item is decided, the decision agent suggests the new settings as `origin: new` [config items](#config-decisions), one set per repository with an approved lookup: the Graph host, authority, and scope, and the client ID only for `user_assigned`. They come from the target capability's configuration contract, and each has a `reason` naming `directory_lookup`.

### Authorization

`decisions/authorization.json` holds these items:

- **One per resource and action**, id `authorization.<repository>.<resource>.<action>`, with `target_role` or `target_claim`, `apim_policy`, and `reason`. `reason` is required for any action that is not `representable_as_role: true`.
- **`authorization.token_contract`**, TLA-level, with `token_type`, `token_version`, `allowed_callers`, and `required_roles` or `required_scopes`. `target_state` computes the per-environment `issuer`, `audience`, and `tenant`.
- **`authorization.identity_crosswalk`**, TLA-level, mapping the old directory key to `oid` plus `tid`. Required only when a lookup consumes the directory key.
- **`authorization.external_user_identity`**, TLA-level. Required only when some action has `caller_type: external_user`. Its fields are defined in the catalog.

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
