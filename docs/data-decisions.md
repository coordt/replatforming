# Decisions

## Why decisions exist

Some aspects of the current state need a human choice before the target state can be specified, for example, which configuration keys hold sensitive values. The decision agent may suggest an answer, but the human has the final say. Decisions are recorded in `decisions/` so they can be tracked, reviewed, and used as inputs to the target state and to transformations.

A decision is a choice about something discovered. A gap in discovery or investigation is an open question (`open_questions_url`), not a decision.

## Decision files

`data/<tla>/decisions/<decision>.json`. There is one decision per file and one ticket per decision: the ticket says a decision must be made and points to the file where it is made. A decision may hold many items, such as one item per config key. JSON lets a browser-based decision tool read and write the files natively. Each decision's item fields are defined by the [catalog](#decision-catalog) in `reference/`.

Each file has the standard `meta` section and two maps keyed by item ID. The ID is stable, and `target_state` records cite it.

```json
{
  "meta": { "schema_version": 1 },
  "suggestions": {
    "ldap.reponame1.department": {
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
| `obsolete` | A decision with no suggestion and no `added_by_hand`: the trigger no longer fires, for example because the attribute is no longer consumed or the repository is no longer migrating. It stays as a record, is not required, and consumers ignore it. |

If a trigger fires again, the suggestion returns and the same comparison applies. A changed decision changes the inputs of downstream suggestions, so revisions cascade the same way. A run applies cascades for at most 3 rounds. If the cap is reached, it stops and opens a question for a human.

An item with `added_by_hand: true` has no suggestion, so it is exempt from the rule that every current-state item needs a suggestion and from the `obsolete` check. It still follows its catalog entry's `rules`.

A **fingerprint** is a hash of a record's canonical JSON. A suggestion's fingerprint covers every field except `raised_by`, so only a change in what is suggested can make an item stale. The same mechanism fingerprints `target_state` sections for tickets. See [Sections and fingerprints](data-target-state.md#sections-and-fingerprints).

A decision is made when every item that is not `obsolete` is `decided`. One ticket is opened per decision with `open` or `stale` items. It closes when none remain, or as "no longer required" when every item is `obsolete`. The Git commit, not the ticket, is the decision.

Decisions may also be raised during planning and transformation, for example from readiness results. They use the same files, block the dependent tickets until decided, and re-open the gate only for the dependent sections.

## Decision catalog

Every decision is defined in [reference/decisions.yaml](../reference/decisions.yaml), so the target-state rules can name the decisions they depend on. A new decision needs no code change. Each entry has:

- **trigger:** `for_each` (a data path, or `tla`), `when` (conditions over data and decided values), `item_id` (the ID template), and a prose `description`. There is no `depends_on`: a decision that needs another's result has that decision as a `when` condition, so it opens when the data changes. When `when` stops holding, its items become `obsolete`. Repository-scoped decisions require `will_migrate.<repository>` to be decided `true`, so items for a repository that is not migrating are never raised and nothing from it reaches the target sections.
- **schema:** The fields of each item, as JSON Schema (2020-12) written in YAML, with `if`/`then` for conditional requirements.
- **suggestion:** How the decision agent computes the suggestion.
- **sections:** The `target_state` sections the decision feeds.
- **rules:** Cross-item and cross-file checks the [phase gate](data-phase-gate.md#phase-gate) runs for this decision, as prose `check:` lines.

Item environment names are target names. The suggestion translates current names through `environment_mapping`, gives no value for an environment mapped to `new`, and raises no item for a current environment no target environment replaces.

The crosswalk and external user identity items feed `authorization.identity_crosswalk` and `authorization.external_user_identity` in `target_state`. See [Target identity and authorization](data-target-state.md#target-identity-and-authorization).

The decision tool is a basic HTML page. The user opens a decision file, reviews the items, and downloads an updated file to replace it. The page needs no server and changes only `decisions`. If the decision agent ran in the meantime, its next run rewrites `suggestions` and status is derived again, so nothing is lost. A decision counts only once the file is committed and passes the [phase gate](data-phase-gate.md#phase-gate).
