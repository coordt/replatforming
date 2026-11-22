# Decisions

## Why decisions exist

Some aspects of the current state need a human choice before the target state can be specified, for example,
which configuration keys hold sensitive values.
The target-state agent may suggest an answer, but only a human answers.
Decisions are recorded in `decisions/` so they can be tracked, reviewed,
and used as inputs to the target state and to transformations.

A decision is a choice about something discovered.
A gap in discovery or investigation is an open question (`open_questions_url`), not a decision.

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
JSON lets a browser-based decision tool read and write the files natively.
Each decision type's item fields are defined by the [catalog](#decision-catalog) in `reference/`.

Each file has the standard `meta` section and two maps keyed by item ID.
The ID is stable, and `target_state` records cite it.

```json
{
  "meta": { "schema_version": 1 },
  "suggestions": {
    "ldap_attributes.reponame1.department": {
      "disposition": "token_claim",
      "target": "department",
      "raised_by": {
        "trigger": "attribute_consumed",
        "inputs": [
          "current_state.repositories.reponame1.ldap_lookups.find-user-by-sam",
          "evidence/capability-directory-lookup.md"
        ]
      }
    }
  },
  "decisions": {
    "ldap_attributes.reponame1.department": {
      "disposition": "approved_directory_lookup",
      "target": "department",
      "decided_by": "Alice Smith",
      "fingerprint": "9f2c41d7"
    }
  }
}
```

- **suggestions:** Owned by the target-state agent,
  which rewrites this map on every run and never writes to `decisions`.
  A suggestion has the item's fields plus `raised_by`: the catalog trigger that fired and the inputs behind it
  (other item IDs, current-state fields, evidence files).
  A suggestion may leave the item's fields absent when there is no recommendation.
- **decisions:** The answers.
  Owned by humans and the decision tool.
  An answer has the item's fields plus:
  - **decided_by:** The person who answered.
    A BSC team member records it by committing, so the commit author may be someone else.
    When it was answered comes from Git history.
  - **fingerprint:** The fingerprint of the suggestion it answers.
  - **added_by_hand:** `true` for an item a human added, which has no suggestion and no `fingerprint`.

Accepting a suggestion means copying its fields into `decisions` as the answer.
Consumers read only the answers.

## Item status

Status is derived by comparing the two maps.
It is never stored.

| Status | Condition |
| --- | --- |
| `open` | A suggestion with no answer. |
| `decided` | An answer whose `fingerprint` matches its suggestion, or one with `added_by_hand: true`. |
| `stale` | An answer whose `fingerprint` does not match its suggestion. A human clears it by confirming or changing the answer, which records the current fingerprint. |
| `obsolete` | An answer with no suggestion and no `added_by_hand`: the trigger no longer fires, for example because the attribute is no longer consumed or the repository is no longer migrating. It stays as a record, is not required, and consumers ignore it. |

If a trigger fires again, the suggestion returns and the same comparison applies.
A changed answer changes the inputs of downstream suggestions, so revisions cascade the same way.
A run applies cascades for at most 3 rounds.
If the cap is reached, it stops and opens a question for a human.

An item with `added_by_hand: true` has no suggestion,
so it is exempt from the rule that every current-state item needs a suggestion and from the `obsolete` check.
It still follows its catalog entry's `rules`.

A **fingerprint** is a hash of a record's canonical JSON.
A suggestion's fingerprint covers every field except `raised_by`,
so only a change in what is suggested can make an item stale.
The same mechanism fingerprints `target_state` sections for tickets.
See [Sections and fingerprints](data-target-state.md#sections-and-fingerprints).

## Decision status

A Decision's status is also derived, never stored:

| Status | Condition |
| --- | --- |
| `proposed` | Some item is `open` or `stale`. |
| `made` | It passes the [phase gate](data-phase-gate.md#decisions-stage): the file validates, no item is `open` or `stale`, and its catalog `rules` pass. |
| `obsolete` | Every item is `obsolete`. |

The Decision's node is in the plan while it is `proposed` and `complete` when it is `made`.
Ariad opens its ticket and closes it when the node is complete or `withdrawn`.
The Git commit, not the ticket, records the answers.

Decisions may also be raised during planning and transformation, for example from readiness results.
They use the same files, hold back the nodes that require them until `made`,
and re-open the gate only for the dependent sections.

## Decision catalog

Every decision type is defined in [reference/decisions.yaml](../reference/decisions.yaml),
so the target-state rules can name the decision types they depend on.
A new decision type needs no code change.
Each entry has:

- **trigger:** `for_each` (a data path, or `tla`), `when` (conditions over data and decided values), `item_id`
  (the ID template, which starts with the decision type id and a `.`), and a prose `description`.
  There is no `depends_on`: a decision type that needs another's result has that decision type's item
  as a `when` condition, so its items are raised when the data changes.
  When `when` stops holding, its items become `obsolete`.
  Repository-scoped decision types require `will_migrate.<repository>` to be decided `true`,
  so items for a repository that is not migrating are never raised and nothing from it reaches the target sections.
- **requires:** Optional.
  Task ids the [decision task](flow-planning.md#decision-tasks) needs complete first,
  for prerequisites `when` cannot express.
  The decision type ids `when` references are derived and not repeated here.
- **schema:** The item fields of each item, as JSON Schema (2020-12) written in YAML,
  with `if`/`then` for conditional requirements.
- **suggestion:** How the target-state agent computes the suggestion.
- **sections:** The `target_state` sections the decision type feeds.
- **rules:** Cross-item and cross-file checks the [phase gate](data-phase-gate.md#phase-gate) runs
  for each Decision of this type, as prose `check:` lines.

Item environment names are target names.
The suggestion translates current names through `environment_mapping`,
gives no value for an environment mapped to `new`,
and raises no item for a current environment no target environment replaces.

The crosswalk and external user identity items feed `authorization.identity_crosswalk`
and `authorization.external_user_identity` in `target_state`.
See [Target identity and authorization](data-target-state.md#target-identity-and-authorization).

The decision tool is a basic HTML page.
The user opens a decision file, reviews the items, and downloads an updated file to replace it.
The page needs no server and changes only `decisions`.
If the target-state agent ran in the meantime, its next run rewrites `suggestions` and status is derived again,
so nothing is lost.
An answer counts only once the file is committed,
and a Decision is `made` only once it passes the [phase gate](data-phase-gate.md#phase-gate).
