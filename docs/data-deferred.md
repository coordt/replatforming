# Deferred

These were considered and intentionally left for a later revision:

- `current_state` coverage for batch or scheduled jobs, observability,
  and CI/CD pipelines ([#193](https://github.com/coordt/replatforming/issues/193)).
- Target-state sources for these `current_state` fields ([#194](https://github.com/coordt/replatforming/issues/194)).
  They are evidence-only until a decision and the `target_state` fields it feeds are defined for them,
  so nothing derives dependency upgrades or containerization from them yet.
  `runtime_behavior` is not an Origin of any target-state field,
  but its probe settings may inform the `deployment` decision's suggestion for probes:
    - `dependency_lifecycles`
    - `runtime_behavior`
    - `data_coupling`
    - `vulnerability_scan`
- Building planning (ADR 0023): Ariad's ticket sync ([#123](https://github.com/coordt/replatforming/issues/123)).
  See [Planning](flow-planning.md#what-is-not-built-yet).
- Database migration tasks ([#195](https://github.com/coordt/replatforming/issues/195)).
  They need `data_access` transformations in `reference/capabilities.yaml`, which has none yet.
- Completing `identity_crosswalk` and `external_user_identity`
  ([#196](https://github.com/coordt/replatforming/issues/196)). [decisions.yaml](../reference/decisions.yaml) defines
  only minimal fields (`from`, `method` and, for `graph_attribute_match`, `graph_property` for the crosswalk;
  `subject_claim` for external identity).
  Whatever else a human decides for external users is still open.
- A parent transformation skill for the [shared steps](flow-transformation.md#the-transformation-contract),
  once a second transformation skill exists ([#197](https://github.com/coordt/replatforming/issues/197)).
- Open question management, which is experimental
  and will be addressed in a separate proposal ([#198](https://github.com/coordt/replatforming/issues/198)).
