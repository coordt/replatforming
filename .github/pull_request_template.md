## Summary

## Schema bump

Complete only if this PR changes `SCHEMA_VERSION` (see `docs/specs/schema-versioning-spec.md`). CI (`rp-schema check`) covers drift, missing bumps, missing hops and stale data; this checklist covers what CI cannot.

- [ ] Sentinel support: the hop docstring names any sentinel values, and downstream code handles them.
- [ ] Explicit defaults: every default the hop fills in is stated in its docstring, not guessed.
- [ ] Migrated-data diff: I read the dataset diff for guessed or lost values.
- [ ] Tests cover hop branches that no real dataset exercises.
- [ ] Same-shape meaning changes: any field whose meaning changed without its shape changing is called out and migrated.
