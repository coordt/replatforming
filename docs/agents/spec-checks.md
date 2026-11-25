# Checking a spec against the data

Before a spec is final, test each claim against the real files.
A spec that says "every X has Y" or "keyed by Z" is a query, so run it:

- "Every task has a page": count `reference/tasks.yaml` tasks against `docs/tasks/*.md`, split by `executor`.
- "Keyed by class name": list `__name__` across `tools/rp-schema/rp_schema/models/` and look for collisions.

Record the result in the spec, including the exceptions the query turns up.
