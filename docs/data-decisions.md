# Decisions

## Why decisions exist

Some aspects of the current state need a human choice before the target state can be specified, for example,
which configuration keys hold sensitive values.
The target-state agent may suggest an answer, but only a human answers.
Decisions are recorded in `decisions/` so they can be tracked, reviewed,
and used as inputs to the target state and to transformations.

A decision is a choice about something discovered.
A missing fact found in discovery or investigation is recorded as an `unknown` value, not a decision.

The terms:

- A **decision type** is an entry in the [decision catalog](#decision-catalog), the same for every TLA.
- A **Decision** is one decision type applied to one TLA: one file,
  one node of its [decision task](flow-planning.md#decision-tasks), and at most one ticket.
- A **decision item** (item) is one question inside a Decision, with a stable id.
  An item is never called "a decision".
- An **item field** is one field of an item's schema.
  A **suggestion** is the target-state agent's proposed values for one item,
  and an **answer** is a human's recorded entry for one item.

## Decision files

`data/<tla>/decisions/<decision type id>.json`.
There is one Decision per file and at most one ticket per Decision:
the ticket says the Decision must be made and points to the file where it is made.
A Decision may hold many items, such as one item per config key.
JSON lets the browser-based decision tool read the files natively.
Each decision type's item fields are defined by the [catalog](#decision-catalog) in `reference/`.

Each file has the standard `meta` section and two maps keyed by item ID.
The ID is stable, and `target_state` records cite it.

```json
{
  "meta": { "schema_version": 1 },
  "suggestions": {
    "ldap_attributes.reponame1.department": {
      "disposition": "approved_directory_lookup",
      "target": "department",
      "raised_by": {
        "inputs": [
          "current_state.repositories.reponame1.ldap_lookups.find-user-by-sam",
          "evidence/capability-directory-lookup.md"
        ]
      }
    }
  },
  "answers": {
    "ldap_attributes.reponame1.department": {
      "disposition": "approved_directory_lookup",
      "target": "department",
      "decided_by": "Alice Smith",
      "fingerprint": "9f2c41d7"
    }
  }
}
```

<!-- rp-schema:fields DecisionFile -->
<!-- rumdl-disable MD013 -->
<a id="decisionfile"></a>

- **meta:** Standard metadata section carrying the schema version. See `Meta`.
- **suggestions:** Owned by the target-state agent, which rewrites this map on every run and never writes to `answers`. Keyed by stable item ID. A suggestion may leave item fields absent when there is no recommendation. See [`DecisionItem`](data-decisions.md#decisionitem).
- **answers:** Owned by humans and the decision tool. Keyed by the same item ID as `suggestions`. Accepting a suggestion means copying its fields here. Consumers read only this map. See [`DecisionItem`](data-decisions.md#decisionitem).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

A suggestion has the item's fields plus `raised_by`,
and may leave the item's fields absent when there is no recommendation.
An answer has the item's fields plus `decided_by` and `fingerprint`, or `added_by_hand`.
The model carries the union of every catalog item property, all optional.
The catalog schemas, which the phase gate runs, enforce which are required for which decision type,
and reject fields the decision type doesn't list.
Suggestions are validated against the same schema, except that any field may be absent.

<!-- rp-schema:fields DecisionItem -->
<!-- rumdl-disable MD013 -->
<a id="decisionitem"></a>

- **raised_by:** Suggestions only: the inputs behind it. Its decision type implies which decision trigger fired. Optional. See [`RaisedBy`](data-decisions.md#raisedby).
- **decided_by:** Answers only: the person who answered the item. A BSC team member records it by committing, so the commit author may be someone else. When it was answered comes from Git history. Optional.
- **fingerprint:** Fingerprint of the suggestion that was answered. Absent when `added_by_hand` is true. Optional.
- **added_by_hand:** `true` for an item a human added, which has no suggestion and no `fingerprint`. Optional.
- **reason:** Why the choice was made, for example a human `remove`. Optional.
- **will_migrate:** Whether the repository will be migrated. Optional.
- **mirror_repo_url:** The URL of the mirrored repository, or the literal `create`. Checked by the catalog. Optional.
- **target_platform:** The target platform. One of `aca`, `ckp`. Optional.
- **environments:** Environment names the item applies to. Optional.
- **environment_mapping:** Map of each target environment name to the current environment it replaces, or `new`. Optional.
- **business_unit_abbr:** Confirmed business unit abbreviation. Optional.
- **ckp_cluster:** The CKP cluster chosen from the candidates. Optional.
- **hostnames:** Hostnames the application is reached at, which are the certificate subjects. Optional.
- **namespace:** The cluster namespace. Optional.
- **is_new:** True when the config item is new, false when it was discovered in the current state. Optional.
- **repository:** Repository name the item belongs to. Optional.
- **name:** Name of the item. Optional.
- **destination:** For `config`: where the item goes in the target state, or `remove`. For `data_storage`: the endpoint of a kept store. One of `helm_value`, `app_config`, `key_vault_secret`, `remove`. Optional. See [`Destination`](data-decisions.md#destination).
- **target_name:** The item's name in the target store. Optional.
- **delivery:** How a Key Vault secret is delivered to the application. One of `env_var`, `mounted_file`, `app_reads_vault`. Optional.
- **disposition:** What happens to the item. Allowed values depend on the decision type. One of `token_claim`, `approved_directory_lookup`, `not_needed`, `app_role`, `drop`, `migrate`, `keep`, `retire`, `reroute`, `retain`, `replace`. Optional.
- **mechanism:** The mechanism that replaces the capability's current one. Optional.
- **routes:** For `capability_disposition.edge_routing`, instead of `mechanism`: map of each inbound route to the mechanism that replaces the gateway for it. Optional.
- **not_covered:** For `capability_disposition.edge_routing`: what the old edge does that no route covers. Optional. See [`NotCovered`](data-decisions.md#notcovered).
- **needed:** Whether the infrastructure configuration is needed. Optional.
- **rationale:** Why the configuration is or isn't needed. Optional.
- **target:** The target the disposition points at. Optional.
- **calling_identity:** The identity the API uses as its credential to call the directory and other Azure services. Optional. See [`CallingIdentity`](data-decisions.md#callingidentity).
- **permissions:** Delegated Graph permissions the API's app registration needs, with admin consent. One of `User.ReadBasic.All`, `User.Read.All`. Optional.
- **oes_path:** The OES authorization path. Optional.
- **app_role:** App Role name, from App Role naming or a human override. Optional.
- **token_type:** Type of token. One of `access_token`, `id_token`. Optional.
- **allowed_callers:** Callers allowed to use the token contract. Optional.
- **required_roles:** Roles the token must carry. Optional.
- **required_scopes:** Scopes the token must carry. Optional.
- **from:** The old directory key the crosswalk maps from. Optional.
- **method:** How the crosswalk is performed. One of `graph_attribute_match`, `mapping_table`. Optional.
- **graph_property:** The Graph property matched against. Optional.
- **subject_claim:** Claim that carries the external user's subject. Optional.
- **instances:** Number of running instances. Optional.
- **cpu:** CPU allocation. Optional.
- **memory:** Memory allocation. Optional.
- **storage:** Disk or persistent storage required. Optional.
- **autoscaling:** Instance-count bounds. If absent, instances are fixed. Optional. See [`Autoscaling`](data-decisions.md#autoscaling).
- **by_region:** Map of region name to per-region sizing. Validated by the catalog. Optional.
- **assumptions:** Assumptions made when sizing. Optional.
- **notes:** Anything else notable. Optional.
- **workloads:** Kubernetes workload records for the deployment. Validated by the catalog. Optional.
- **target_service:** Target service for a data store. Optional.
- **target_engine_version:** Target engine version. Optional.
- **migration_approach:** How the data moves. Optional.
- **direction:** Direction of an integration added by hand. One of `inbound`, `outbound`. Optional.
- **counterparty:** The other side of an integration added by hand. Optional.
- **protocol:** Protocol of an integration added by hand. Optional.
- **destinations:** Map of environment name to the endpoint `ip` and `ports`. Optional. See [`Destination`](data-decisions.md#destination).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields RaisedBy -->
<!-- rumdl-disable MD013 -->
<a id="raisedby"></a>

- **inputs:** Inputs behind the suggestion: other item IDs, current-state fields, or evidence files.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Destination -->
<!-- rumdl-disable MD013 -->
<a id="destination"></a>

- **ip:** Endpoint IP address. `unknown` when only the host name is known. May be `unknown`.
- **host:** Host name, as repositories give it. Required when `ip` is `unknown`. Optional.
- **ports:** Ports used at the endpoint.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields Autoscaling -->
<!-- rumdl-disable MD013 -->
<a id="autoscaling"></a>

- **min:** Minimum instance count.
- **max:** Maximum instance count.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields CallingIdentity -->
<!-- rumdl-disable MD013 -->
<a id="callingidentity"></a>

- **type:** Kind of Azure identity the caller uses. One of `workload_identity`, `user_assigned`.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields NotCovered -->
<!-- rumdl-disable MD013 -->
<a id="notcovered"></a>

- **name:** What the old edge does.
- **decision:** `security` for browser and sign-in protections, `edge_routing` for the rest. One of `edge_routing`, `security`.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

Accepting a suggestion means copying its fields into `answers` as the answer.
Consumers read only the answers.

## Item status

Status is derived by comparing the two maps.
It is never stored.

| Status | Condition |
| --- | --- |
| `open` | A suggestion with no answer. |
| `decided` | An answer whose `fingerprint` matches its suggestion, or one with `added_by_hand: true`. |
| `stale` | An answer whose `fingerprint` does not match its suggestion. A human clears it by confirming or changing the answer, which records the current fingerprint. |
| `obsolete` | An answer with no suggestion and no `added_by_hand`: the decision trigger no longer fires, for example because the attribute is no longer consumed or the repository is no longer migrating. It stays as a record, is not required, and consumers ignore it. |

If a decision trigger fires again, the suggestion returns and the same comparison applies.
A changed answer changes the inputs of downstream suggestions, so revisions cascade the same way.
A run applies cascades for at most 3 rounds.
If the cap is reached, it stops, leaves the fields still changing as `pending_decision`,
and exits non-zero naming the items that keep changing.

An item with `added_by_hand: true` has no suggestion,
so it is exempt from the rule that every current-state item needs a suggestion and from the `obsolete` check.
It still follows its catalog entry's `checks`.

A **fingerprint** is a hash of a record's canonical JSON.
A suggestion's fingerprint covers every field except `raised_by`,
and except `reason` on the four [judgment items](../skills/discovery/target-state.md#the-judgment-fields),
so only a change in what is suggested can make an item stale.
On those four items `reason` is envelope and is not validated against the catalog schema;
everywhere else it is item content.
The same mechanism fingerprints `target_state` slices for tickets.
See [Slices and fingerprints](data-target-state.md#slices-and-fingerprints).

## Decision status

A Decision's status is also derived, never stored:

| Status | Condition |
| --- | --- |
| `proposed` | Some item is `open` or `stale`, or it has no items and isn't `made` yet. |
| `made` | It passes the [phase gate](data-phase-gate.md#decisions-stage): the file validates, no item is `open` or `stale`, and its catalog `checks` pass. |
| `obsolete` | Every item is `obsolete`. |

A Decision with no items is `made` only when every investigation (ADR 0023) and every node it requires is `complete`.
Until then there is nothing to answer: its node is `waiting_on_inputs`, so it gets no ticket,
and each `target_state` list it feeds
(and `workload_identity`) is `pending_decision`, even when another Decision that feeds it has answers.

The Decision's node is in the plan while it is `proposed` and `complete` when it is `made`.
Ariad opens and closes its ticket (see [Creating tickets](flow-planning.md#creating-tickets)).
The Git commit, not the ticket, records the answers.

Decisions may also be raised during planning and transformation, for example from readiness results.
They use the same files, hold back work until `made` through task triggers and slices,
never through a task's `requires`, and re-open the gate only for the dependent slices.

## Decision catalog

Every decision type is defined in [reference/decisions.yaml](../reference/decisions.yaml),
so the target-state rules can name the decision types they depend on.
A new decision type needs no code change only when it reuses existing item fields, disposition values,
and target fields.
Each entry has:

- **trigger:** `for_each` (a data path, or `tla`), `when` (conditions over data and decided values), `item_id`
  (the ID template, which starts with the decision type id and a `.`), and a prose `description`.
  There is no `depends_on`: a decision type that needs another's result has that decision type's item
  as a `when` condition, so its items are raised when the data changes.
  A result only the suggestion reads needs no such condition:
  `config` depends on `capability_disposition` through its suggestion alone, so no config item waits for it.
  When `when` stops holding, its items become `obsolete`.
  Repository-scoped decision types require `will_migrate.<repository>` to be decided `true`,
  so their items for a repository that is not migrating are never raised.
  `capability_disposition` is TLA-scoped and has no such condition: it covers every investigated repository,
  so a capability that only non-migrating repositories have still gets an item and reaches the target state,
  with no transformation work (see [Target Capabilities](data-target-state.md#target-capabilities)).
- **responsible:** Optional.
  The role answerable for getting the decision made, `bsc_team` when absent.
  It need not be who answers.
- **requires:** Optional.
  Task ids the [decision task](flow-planning.md#decision-tasks) needs complete first,
  for prerequisites `when` cannot express.
  The decision type ids the `decided:` conditions in `when` reference are derived and not repeated here.
- **schema:** The item fields of each item, as JSON Schema (2020-12) written in YAML,
  with `if`/`then` for conditional requirements.
- **suggestion:** How the target-state agent computes the suggestion.
- **feeds:** The `target_state` field paths the decision type feeds, with `*` for any map key.
  `rp-schema check` fails when the list is missing or empty, or a path does not resolve.
- **checks:** The decision type's gate checks:
  cross-item and cross-file checks the [phase gate](data-phase-gate.md#phase-gate) runs for each Decision of this type,
  as prose `check:` lines.

Item environment names are target names.
The suggestion translates current names through `environment_mapping`,
gives no value for an environment mapped to `new`,
and raises no item for a current environment no target environment replaces.

The crosswalk and external user identity items feed `authorization.identity_crosswalk`
and `authorization.external_user_identity` in `target_state`.
See [Target identity and authorization](data-target-state.md#target-identity-and-authorization).

The decision tool is a basic HTML page that `rp-schema decisions [--port N]` serves on `127.0.0.1`.
The user picks a decision file, enters their name once, and reviews the items.
The page shows each item's [status](#item-status) and the catalog `question`.
It builds its inputs from the catalog `schema`, and the server writes the file in place.
Adding an item whose ID is already in the file is refused.
`rp-schema target-state` writes nothing if a decision file changed on disk while it ran.
For a `capability_disposition` item it lists the repositories that have the capability, and whether each is migrating
(yes, no or not decided).
For the `security` capability it also lists what the old edge does that this item settles,
from the `edge_routing` suggestion's `not_covered`.
The user can accept a suggestion, change an answer's fields, confirm a `stale` answer,
answer an `open` item that has no recommended values, and add an item by hand.
An `obsolete` answer stays as a record and cannot be changed or deleted.
The server records `decided_by` from the name entered and `fingerprint` from the planner's `fingerprint`,
checks the answer against the catalog `schema`, and refuses to write an invalid one.
It changes only `answers` and refuses to write if the file changed on disk after the page loaded it.
It accepts only requests from its own page, and only files under `data/<tla>/decisions/`.
If the target-state agent ran in the meantime, its next run rewrites `suggestions` and status is derived again,
so nothing is lost.
An answer counts only once the file is committed,
and a Decision is `made` only once it passes the [phase gate](data-phase-gate.md#phase-gate).
