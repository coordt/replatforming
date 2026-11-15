# Deferred

These were considered and intentionally left for a later revision:

- `current_state` coverage for batch or scheduled jobs, observability, and CI/CD pipelines.
- Target-state sources for these `current_state` fields. They are evidence-only until a decision and a `target_state` section are defined for them, so nothing derives dependency upgrades or containerization from them yet. `runtime_behavior` is not an Origin of any target-state field, but its probe settings may inform the `deployment` decision's suggestion for probes:
    - `dependency_lifecycles`
    - `runtime_behavior`
    - `data_coupling`
    - `vulnerability_scan`
- Planning and its DAG. Spec out how planning orders transformations and the DAG it must track, built from producer→consumer links, `create` values, and readiness prerequisites. See [Planning](flow-planning.md).
- Drafting `reference/readiness-checks.yaml` with the real `blocks` mapping. The `blocks` values in [Readiness](data-readiness.md) are illustrative until then.
- Completing `identity_crosswalk` and `external_user_identity`. [decisions.yaml](../reference/decisions.yaml) defines only minimal fields (`from` and `method` for the crosswalk, `provider` and `subject_claim` for external identity). Whatever else a human decides for external users is still open.
- Completing `reference/infrastructure-configurations.yaml`. It lists only `key_vault` and `service_bus`. The rest come from the Opinionated Core Infra repository.
