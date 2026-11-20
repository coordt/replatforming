---
status: accepted
---

Amended by ADR 0016: values a migration task produces are a `task` Origin, not Direct through `current_state`.

# `x-origin` is one entry per field, and Gaps are declared

ADR 0012 put each field's Origin in `x-origin` and left its shape open. Each `TargetState` field has exactly one `x-origin` entry, its own or one inherited from an ancestor field. The entry is a single-key mapping whose key is the Origin kind: `{direct: <current-state or TLA info path>}`, `{decision: <decision>.<item_field>}`, `{rule: <file>#<path>}`, `{derived: <target path>}`, or `{gap: "<what is missing>"}`, with an optional `note`. One entry per field keeps the Lineage map one Origin per row and makes "this field needs two Origins" visible as a model problem instead of something the shape absorbs.

- **Dict keys.** A dict field whose keys come from somewhere records that in `x-keys`, a list of entries in the same syntax (for example environments × migrating repositories).
- **No conditions.** `x-origin` never says when a field exists. A condition on a decision being asked lives in `decisions.yaml` (`trigger`), and a condition on another target field makes that field a Derived input.
- **Suggestions are not Origins.** A field set by a decision has only that decision as its Origin. Whatever pre-fills the suggestion stays in `decisions.yaml`.
- **Declared Gaps.** A known Gap is written as `{gap: ...}`, naming what is missing. A field with an Origin for only some cases is a whole-field Gap, and its note names the missing case. A field absent because its condition isn't met is never a Gap.
- **Rule citations.** A `rule` entry points into a YAML file in `reference/`, never into prose. `<file>` is relative to `reference/`, and `<path>` points at the value the field takes, using `.` for keys, `[*]` for list items and `{name}` for a key the field's row supplies. `{name}` is a wildcard whose name is documentation only. A bare file with no `#path` is malformed. A Rule is nameable exactly when a path resolves to it, and the only structure a Rule file must have is a top-level `meta.version`.

## Considered Options

- **A list of Origins per field, each with an optional condition:** rejected. Every field that seemed to need one turned out to be a model problem (two inputs copied into one field, a value that belongs on a decision), and a value only a migration task produces is a `task` Origin (ADR 0016).
- **Leaving Gaps implicit (any field without `x-origin`):** rejected because a new field would then look exactly like a known Gap. Declaring Gaps lets `rp-schema check` fail on a missing `x-origin` while only counting declared Gaps.
- **Markdown headings as Rule targets:** rejected because nothing can resolve them to a value. A Rule written only in prose moves into YAML before anything cites it.

## Consequences

- `rp-schema check` fails on a missing or malformed `x-origin` or `x-keys`, and on a `rule` path that doesn't resolve under every `{name}` and `[*]` entry. Declared Gaps are counted, not failed.
- A field Derived from a Gap, directly or through other Derived fields, is a Blocked field. It has an Origin, so it is not a Gap.
