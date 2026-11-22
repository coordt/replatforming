# Deferred

These were considered and intentionally left for a later revision:

- `current_state` coverage for batch or scheduled jobs, observability, and CI/CD pipelines.
- Target-state sources for these `current_state` fields.
  They are evidence-only until a decision and a `target_state` section are defined for them,
  so nothing derives dependency upgrades or containerization from them yet.
  `runtime_behavior` is not an Origin of any target-state field,
  but its probe settings may inform the `deployment` decision's suggestion for probes:
    - `dependency_lifecycles`
    - `runtime_behavior`
    - `data_coupling`
    - `vulnerability_scan`
- Building planning (ADR 0023): the `reference/tasks.yaml` model and its `rp-schema check` rules,
  a first task catalog drafted from the migration checklist, the `task` value of each readiness check
  (required on every check),
  readiness checks for transformations and verification, the decision catalog's `requires` field and its checks,
  the `plan.yaml` model, the planner, and Ariad's ticket sync.
  See [Planning](flow-planning.md).
- Mapping the checklist's discovery questions
  (logging, probes, graceful shutdown, Eureka, Kafka, Solace, Hystrix, Ribbon, gateway use, and others)
  onto capability investigations, so each becomes an investigation task.
- Database migration tasks.
  They need `data_access` transformations in `reference/capabilities.yaml`, which has none yet.
- Completing `identity_crosswalk` and `external_user_identity`. [decisions.yaml](../reference/decisions.yaml) defines
  only minimal fields (`from` and `method` for the crosswalk, `provider` and `subject_claim` for external identity).
  Whatever else a human decides for external users is still open.
- Completing `reference/infrastructure-configurations.yaml`.
  It lists only `key_vault` and `service_bus`.
  The rest come from the Opinionated Core Infra repository.
