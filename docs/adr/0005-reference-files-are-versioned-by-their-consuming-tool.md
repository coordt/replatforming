---
status: accepted
---

# Reference files are versioned by their consuming tool, not by the data-model schema version

Files under `reference/` are outside the data-model schema version. They are either unstructured guidance that is edited to make future runs better, or structured data whose structure is read by one specific tool or skill and changed together with it. That coupling replaces formal versioning.

A reference file may carry an optional `meta.version` (a quoted string). Its meaning belongs to the tool or skill that reads the file, which uses it only if it needs to. `meta.schema_version` is reserved for the data model. The migration runner, `rp-schema check`, the frozen schemas and the shared compatibility check (ADR 0004) ignore `reference/`. There is no compatibility policy between a reference file and its consumer: the PR that changes a file's structure also changes its tool or skill.

## Reference changes are not schema changes

No change to a reference file bumps the schema version or needs a migration. That includes a new decision, a changed rule or suggestion, and a changed per-entry item `schema:` in the decision catalog. Datasets pick up the effect through existing mechanisms:

- Suggestion fingerprints reopen affected decision items as `stale` or `open`.
- `target_state.yaml` is rewritten from the current `reference/` on every run.
- A decision item that no longer validates against its changed catalog entry fails the gate until a human re-confirms or changes it. No tool rewrites decision items (ADR 0004).

Because the catalog entry's `schema:` defines a decision item's fields, the models for `decisions/*.json` describe items as a mapping and leave the item fields to the catalog.

## Considered Options

- **Catalog structure under the single schema version, with frozen schemas and migrations:** consistent with the data files. Rejected because a small edit to a reference document would then bump the version for the whole repo, and each reference file is already coupled to one tool.

## Consequences

- A reference file's structure can change without a bump, so a tool that cares must check `meta.version` itself.
- Existing reference files that carry `meta.schema_version` need renaming to `meta.version`, and `docs/data-readiness.md` no longer says the readiness catalog is "versioned with the schema".
