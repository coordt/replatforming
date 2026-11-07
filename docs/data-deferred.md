# Deferred

These were considered and intentionally left for a later revision:

- `current_state` coverage for batch or scheduled jobs, observability, and CI/CD pipelines.
- Target-state sources for these `current_state` fields. They are evidence-only until a decision and a `target_state` section are defined for them, so nothing derives dependency upgrades, probes, or containerization from them yet:
    - `dependency_lifecycles`
    - `runtime_behavior`
    - `data_coupling`
    - `vulnerability_scan`
- Planning and its DAG. Spec out how planning orders transformations and the DAG it must track, built from producer→consumer links, `create` values, and readiness prerequisites. See [Planning](flow-planning.md).
- Drafting `reference/readiness-checks.yaml` with the real `blocks` mapping. The `blocks` values in [Readiness](data-readiness.md) are illustrative until then.
- The decision-catalog fields for `identity_crosswalk` and `external_user_identity`. The example values in [Target State](data-target-state.md#target-identity-and-authorization) are placeholders until then.
