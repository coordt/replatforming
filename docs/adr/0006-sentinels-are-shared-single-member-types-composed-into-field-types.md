---
status: accepted (classification amended by ADR 0009)
---

# Sentinels are shared single-member types composed into field types

The sentinels `unknown`, `pending_decision` and `create` are each defined once in the Pydantic models as a single-member string `Enum`. Fields compose them through generic aliases such as `Maybe[T] = T | Unknown` (`current_state`, `readiness`) and `Pending[T] = T | Unknown | PendingDecision` (`target_state`). Because each sentinel is an `Enum`, the exported JSON Schema defines it once under `$defs` with a description, and fields reference it with `anyOf` and `$ref`. There is no custom schema generator or post-processing.

## Which fields accept which sentinel

- A field accepts `unknown` exactly where the data docs say so; it is not added to every field, so lists and records keep their structural validation.
- `unknown` is always the shared sentinel, never a member of a field's own enum, including readiness `status`. `none`, `absent`, `not_needed` and `other` are ordinary members, because they are findings.
- `pending_decision` appears only in `target_state`. `create` appears only on `infrastructure_repos`, `isolation_zone_repo` and `mirror_repo_url`.
- `decisions/*.json` has no value-level sentinel; the `open` sentinel of ADR 0004 is the existing item `status` value.
- A field introduced as required must carry its sentinel (ADR 0004); bump PR review checks it.

## Classification (extends ADR 0002)

- **Minor:** adding a sentinel to an existing field (loosened constraint).
- **Major:** removing a sentinel from a field, or swapping one for another (tightened constraint). The migration needs a human-chosen value under ADR 0004's explicit-default rule.
- A sentinel introduced with a new field is part of that field's classification.

## Considered Options

- **Per-field `Literal["unknown"]` unions:** no shared definition, repeated inline in the schema, and the spelling of a sentinel is not greppable.
- **`unknown` as a member of each enum:** gives one sentinel several spellings, so migrations, the extraction agent and the gate cannot find every sentinel from one definition.
- **`unknown` on every field:** weakens structural validation, since a list or record could be `unknown`.

## Consequences

- The data docs and the models must agree on where `unknown` is allowed; the schema wins on disagreement (ADR 0001).
- Moving an existing `unknown` enum member to the shared sentinel needs no bump when the accepted JSON values do not change.
