# Target-state fields and their Origins: first-pass inventory

Research for issue #31 (parent map #29).
Historical record: R4 and the `capabilities` Gaps were resolved by ADR 0015.
A draft row list: every leaf field path of the Pydantic `TargetState` model,
with the Origin(s) the repo currently gives it.
It is evidence for the other tickets, not the final Lineage map.
Nothing in the repo was changed.

## Summary

| Count | What |
| --- | --- |
| **135** | Leaf paths: 134 model leaves, minus the `flows: pending_evidence` sentinel branch, with `authorization.token_contract.by_environment.*` split into its 3 documented keys. They fill 129 table rows, because the deployment liveness and readiness probes share rows. |
| **11** | Gaps: no defined path (`on_prem_access_required`, 3 `by_environment` keys, 7 `capabilities` fields) |
| **7** | Partial Gaps: a path exists only for some cases |
| **8** | Prose/model (or prose/catalog) disagreements |
| **5** | Dangling references (3 Decision, 1 Rule, 1 catalog `sections` entry) |
| **~60** | Rows that exist only under a condition (see the Cond. column) |

Headline findings:

- **The capability rules do not exist.**
  Docs name "the capability rules in `reference/`" and "the capability catalog in `reference/`"
  as the source of `capabilities`.
  No such file exists ([flow-discovery.md L122](../flow-discovery.md) says they "still need to be written").
  So `capabilities[*].status`, `replaces`, `reason` and all of `contract[*]` except `item` have no defined path.
  `key_vault_secrets`/`app_config_keys` `consumers[*].capability`
  and `retired_config[*].retired_capabilities` depend on them.
- **`on_prem_access_required`** is "derived from the solution design document (SDD) evidence".
  There is no decision, `tla_info` or `current_state` path for it,
  but it controls whether the `on_prem` network record exists, which then feeds `flows`.
- **`authorization.token_contract.by_environment.*` (`issuer`, `audience`, `tenant`)** are "computed per environment".
  No input is named.
- **`flows`** has two holes.
  The destination of a kept (on-prem) data store comes "from a human decision", but no decision has an endpoint field.
  `source_network` was defined as the `ckp_cluster` record, which does not exist for `aca`;
  it is now Derived from the ACA-delegated subnet's VNet.
- **`application_repos`** contradicts itself.
  A decisions.yaml rule says a repository decided `will_migrate: false` does not appear in
  `target_state.application_repos`.
  The doc example and the model both keep it, with `mirror_repo_url` absent.

## Sources and abbreviations

- **TS**: [docs/data-target-state.md](../data-target-state.md).
  **M**: [tools/rp-schema/rp_schema/models/target_state.py](../../tools/rp-schema/rp_schema/models/target_state.py).
  `schemas/data-model.json` is generated from M, so it has the same fields.
- **DY**: [reference/decisions.yaml](../../reference/decisions.yaml).
  **TI**: [docs/data-tla-info.md](../data-tla-info.md).
  **CS**: [docs/data-current-state.md](../data-current-state.md).
- **Origin kinds**: **Direct** `path` (a `current_state` / `tla_info` path), **Decision** `decision.field`
  (catalog decision id and item field), **Rule** `file` (a `reference/` file), **Derived** (other target fields).
  Line numbers (`L`) are at commit `5d9be1e`.
- **Flag column**: **GAP** (no defined path), **PARTIAL** (a path for only some cases), **D#**
  (disagreement, see [Disagreements](#disagreements)),
  **R#** (dangling reference, see [Dangling references](#dangling-references)).
- `cs.` = `current_state.`, `ti.` = `tla_info.`.

Repo-scoped decisions (`config`, `ldap_attributes`, `authorization`, `runtime_profile`, `deployment`) are raised only
when `will_migrate.<repo>` is decided `true` (DY L144-145).
That condition applies to every row they feed and is not repeated below.

## Inventory

### Meta

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `meta.schema_version` | Rule: schema tooling (ADR 0009, M `base.Meta`), not a `reference/` file | | D6 | M base.py |
| `meta.fingerprints` | Derived: hash of each section's canonical YAML, for `infrastructure.<env>` and `application.<env>.<repo>` | | | TS L101, L127-131 |

### TLA-level fields

TS says that TLA-level fields "belong to every infrastructure section that reads them" (L129),
but the Parts list (L139-140) does not place them (D8).

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `infrastructure_repos` | Decision `infrastructure.infrastructure_repos` (item `infrastructure.repositories`) | | | TS L102; DY L370-376, L386 |
| `isolation_zone_repo` | Decision `infrastructure.isolation_zone_repo` (item `infrastructure.repositories`) | | | TS L103; DY L376, L386 |
| `on_prem_access_required` | None. "Derived from the SDD evidence". No decision or data path. M types it `Pending[bool]`, but no decision exists to be pending. | | **GAP**, D4 | TS L104; M L592-597 |
| `target_platform` | Decision `target_platform.target_platform` | | | TS L107; DY L69, L83 |
| `environments` | Decision `target_platform.environments` (suggested from Direct `cs.environments`) | | | TS L108; DY L70-81 |
| `environment_mapping` | Decision `target_platform.environment_mapping` (suggested as identity over `cs.environments`) | | | TS L109; DY L76-82 |
| `regions` | Direct `ti.target_regions`. `ti.target_regions` may be `unknown`, and no decision resolves it. | | | TS L110; TI `target_regions` |

### Infrastructure part: `infrastructure`

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `infrastructure.configurations.*.needed` | Decision `infrastructure.needed` (item `infrastructure.{configuration}`). Keys: Rule `reference/infrastructure-configurations.yaml` (marked INCOMPLETE: only `key_vault`, `service_bus`) | | | TS L384-388; DY L377-388 |
| `infrastructure.configurations.*.rationale` | Decision `infrastructure.rationale` | | D7 (catalog requires it, M `Opt`) | TS L389; DY L379-382 |

### Infrastructure part: `networks`

Keys come from Derived `environments`.
The record kind sets the source: `azure` from Direct `ti.deployed_networks.<env>.<vnet>`,
confirmed by `evidence/deployed/<env>.yaml`
(an unmodeled evidence file);
`on_prem` from Rule `reference/networks.yaml` `on_prem.<env>`;
`ckp_cluster` from Rule `reference/networks.yaml` `ckp_cluster.<bu>.<env>`.
The `ckp_cluster` record is selected by Decision `ckp_cluster.ckp_cluster`
and keyed by Decision `business_unit.business_unit_abbr`.
Conditions: `on_prem` only when `on_prem_access_required` is true; `ckp_cluster` only when `target_platform` is `ckp`
(TS L173-179; DY L108-137).

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `networks.*[*].name` | azure: Direct `ti.deployed_networks.*` (the VNet name, the map key); on_prem: Rule `networks.yaml`; ckp_cluster: Rule `networks.yaml`, chosen by Decision `ckp_cluster.ckp_cluster` | per kind | | TS L181 |
| `networks.*[*].kind` | Direct `ti.deployed_networks.*` (azure, always `azure`); Rule `networks.yaml` (on_prem, ckp_cluster) | | | TS L182 |
| `networks.*[*].subscription` | azure: Direct `ti.deployed_networks.*.*.subscription`; ckp_cluster: Rule `networks.yaml` | kind azure or ckp_cluster | | TS L183 |
| `networks.*[*].subnets` | Direct `ti.deployed_networks.*.*.subnets` | kind azure | | TS L187 |
| `networks.*[*].cidr` | Direct `ti.deployed_networks.*.*.cidr` | kind azure | | |
| `networks.*[*].ranges` | Rule `networks.yaml` | kind on_prem | | TS L188 |
| `networks.*[*].namespace` | Decision `ckp_cluster.namespace` | kind ckp_cluster | | TS L185; DY L130 |
| `networks.*[*].hostnames` | Decision `ckp_cluster.hostnames` | kind ckp_cluster | | TS L184; DY L125-129 |
| `networks.*[*].egress_ranges` | Rule `networks.yaml` | kind ckp_cluster | | TS L186 |

### Infrastructure part: `workload_identity`

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `workload_identity.*.type` | Decision `directory_lookup.calling_identity.type`. The item is TLA-level; it is fanned out over Derived `environments` keys. | `directory_lookup` raised (some `ldap_attributes` item decided `approved_directory_lookup`) | D1 | TS L119, L326; DY L223-252 |
| `workload_identity.*.permissions` | Decision `directory_lookup.permissions` (suggested by Rule `reference/ldap-graph.md`) | same | D1 | TS L326; DY L242-248 |

### Infrastructure part: `key_vault_secrets`

While any config item is `open` or `stale`, the whole list is `pending_decision` (TS L214).

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `key_vault_secrets[*].name` | Decision `config.target_name` where `config.destination` = `key_vault_secret`, one record per distinct `target_name` | | | TS L217; DY L164-175 |
| `key_vault_secrets[*].delivery` | Decision `config.delivery`. DY L191 says "delivery may differ per repository", but the record has a single `delivery`. | | | TS L217; DY L169 |
| `key_vault_secrets[*].items` | Derived: the config item ids that share the `target_name` | | | TS L217 |
| `key_vault_secrets[*].environments` | Decision `config.environments`. How differing environments merge across shared items is not stated. | | | TS L214, L217; DY L159-163 |
| `key_vault_secrets[*].consumers[*].repository` | Decision `config.repository` (`= cs.repositories.<repo>`) | | | TS L233 |
| `key_vault_secrets[*].consumers[*].capability` | Direct `cs.repositories.*.config_items[*].consumers[*].capability` "mapped to target capabilities" (the mapping is undefined: it depends on the missing capability rules); for `new` items, Derived `capabilities[*].contract[*].item` | | **PARTIAL**, R4 | TS L233 |

### Infrastructure part: `data_storage`

There is one record per `cs.data_storage` record whose decision is not `retire` (TS L405).

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `data_storage[*].name` | Direct `cs.data_storage[*].name` | | | TS L405; DY L516-522 |
| `data_storage[*].source_environment` | Direct `cs.data_storage[*].hosting.environment`. The example (`PROD`) does not say whether this is the current name or the target name; the item id uses the target name. | | | TS L397 (example only) |
| `data_storage[*].disposition` | Decision `data_storage.disposition` (`migrate` / `keep`) | | | DY L527 |
| `data_storage[*].target_service` | Decision `data_storage.target_service` | disposition `migrate` | | DY L528, L533-534 |
| `data_storage[*].target_engine_version` | Decision `data_storage.target_engine_version` | disposition `migrate` | | DY L529 |
| `data_storage[*].migration_approach` | Decision `data_storage.migration_approach` | disposition `migrate` | | DY L530 |
| `data_storage[*].item` | Decision item id `data_storage.{name}.{environment}` | | | DY L521 |

### Application part: `application_repos`

Keys come from Direct `ti.application_repos` (DY L33).

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `application_repos.*.will_migrate` | Decision `will_migrate.will_migrate` | | D2 | TS L348; DY L30-56 |
| `application_repos.*.mirror_repo_url` | Decision `will_migrate.mirror_repo_url` (suggested `create`) | `will_migrate` true | D2 | TS L349; DY L42-53 |
| `application_repos.*.helm_values[*].key` | Decision `config.target_name` where `config.destination` = `helm_value` | `will_migrate` true | | TS L216 |
| `application_repos.*.helm_values[*].item` | Decision item id `config.{repository}.{name}` | `will_migrate` true | | TS L216 |
| `application_repos.*.helm_values[*].environments` | Decision `config.environments` | `will_migrate` true | | TS L216 |

### Application part: `app_config_keys`

While any config item is `open` or `stale`, the whole list is `pending_decision` (TS L214).

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `app_config_keys[*].key` | Decision `config.target_name` where `config.destination` = `app_config` | | | TS L218 |
| `app_config_keys[*].items` | Derived: the config item ids that share the key | | | TS L218 |
| `app_config_keys[*].environments` | Decision `config.environments` | | | TS L218 |
| `app_config_keys[*].consumers[*].repository` | Decision `config.repository` | | | TS L233 |
| `app_config_keys[*].consumers[*].capability` | Same as the `key_vault_secrets` row: the mapping to target capabilities is undefined | | **PARTIAL**, R4 | TS L233 |

### Application part: `retired_config`

There is one record per config item decided `remove` (TS L246).

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `retired_config[*].item` | Decision item id of a `config` item with `destination: remove` | | | TS L248 |
| `retired_config[*].retired_capabilities` | Derived: `capabilities[*]` with `status: retired` that match the item's consumer capabilities | | | TS L249, L252 |
| `retired_config[*].consumers[*].file` | Direct `cs.repositories.*.config_items[*].consumers[*].file` | | | TS L250 |
| `retired_config[*].consumers[*].capability` | Direct `cs.repositories.*.config_items[*].consumers[*].capability` | | | TS L250 |

### Application part: `capabilities`

TS says these are computed from `cs.repositories.*.capabilities`, "the capability rules in `reference/`",
and the decisions (TS L115, L277).
No capability rule or catalog file exists in `reference/` (R4).

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `capabilities[*].capability` | Direct `cs.repositories.*.capabilities[*].capability` for current capabilities; Rule capability catalog (missing) for `new` | | **PARTIAL**, R4 | TS L279; CS L292 |
| `capabilities[*].status` | Rule capability rules (missing) applied with decisions | | **GAP**, R4 | TS L280 |
| `capabilities[*].replaces` | Rule capability rules (missing) | status `replaced` or `new` | **GAP**, R4 | TS L281 |
| `capabilities[*].repositories` | Direct `cs.repositories.<repo>` keys whose `capabilities` list the id; for `new`, Rule (missing) | | **PARTIAL**, R4 | TS L282 |
| `capabilities[*].decisions` | Derived: ids of the decision items the rule consulted (for example `directory_lookup.TST`) | | | TS L283 |
| `capabilities[*].reason` | Rule capability rules (missing) | status `retired` | **GAP**, R4 | TS L284 |
| `capabilities[*].contract[*].setting` | Rule "the capability rule in `reference/`" (missing) | capability needs settings | **GAP**, R4 | TS L286 |
| `capabilities[*].contract[*].purpose` | Rule (missing) | same | **GAP**, R4 | TS L287 |
| `capabilities[*].contract[*].sensitivity` | Rule (missing). A hint only. | same | **GAP**, R4 | TS L288 |
| `capabilities[*].contract[*].required` | Rule (missing) | same | **GAP**, R4 | TS L289 |
| `capabilities[*].contract[*].item` | Decision item id of a `config` item with `origin: new` (`config.{repository}.{setting}`) | same | | TS L290; DY L150-151, L186-188 |

### Application part: `integrations`

There is one record per `cs.integrations` record whose decision is not `retire` (TS L422).

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `integrations[*].name` | Direct `cs.integrations[*].name` | | | TS L422 |
| `integrations[*].disposition` | Decision `integrations.disposition` (`keep` / `reroute`) | | | DY L552 |
| `integrations[*].destinations.*.ip` | Decision `integrations.destinations.*.ip` (suggested from Direct `cs.integrations[*].destinations` via `environment_mapping`) | | D7 (catalog requires `destinations`, M `Opt`) | TS L422; DY L553-570 |
| `integrations[*].destinations.*.ports` | Decision `integrations.destinations.*.ports` (same suggestion) | | | same |
| `integrations[*].item` | Decision item id `integrations.{name}` | | | DY L546 |

### Application part: `flows`

`flows` is computed.
It is `pending_evidence` until `evidence/deployed/<env>.yaml` exists,
and it has records only where the source and destination networks differ (TS L118, L146, L439-445).

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `flows[*].environment` | Derived `environments` | | | TS L439 |
| `flows[*].kind` | Derived: `integration` or `data_store` by the source record | | | M L302 |
| `flows[*].item` | Derived `integrations[*].item` / `data_storage[*].item` | | | TS L431 |
| `flows[*].source_network` | Derived `networks`: `ckp` the `ckp_cluster` record; `aca` the `azure` record containing the subnet delegated to `Microsoft.App/environments`. | | | TS L441, L177 |
| `flows[*].destination_network` | Derived: the `networks.<env>[*].name` whose `ranges` (`on_prem`) or `cidr` (`azure`) contain `destination.ip` | | | TS L442 |
| `flows[*].destination.ip` | integration: Derived `integrations[*].destinations.<env>.ip`; migrated data store: `evidence/deployed/<env>.yaml` (unmodeled evidence); kept data store: "a human decision" (none exists) | | **PARTIAL**, R1 | TS L443 |
| `flows[*].destination.ports` | Same as `destination.ip` | | **PARTIAL**, R1 | TS L443 |

### Application part: `authorization`

While any item it depends on is `open` or `stale`, a field is `pending_decision` (TS L324).

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `authorization.token_contract.token_type` | Decision `token_contract.token_type` | `token_contract` raised (some `authorization` item exists, or some `current_state.deployment` app declares an http route; see #69) | D3 | TS L327; DY L284-312 |
| `authorization.token_contract.token_version` | Decision `token_contract.token_version` | same | | DY L297 |
| `authorization.token_contract.allowed_callers` | Decision `token_contract.allowed_callers` (no suggestion) | same | | DY L298-302 |
| `authorization.token_contract.required_roles` | Decision `token_contract.required_roles` (suggested as the union of `authorization.app_role`) | same | | DY L303, L308 |
| `authorization.token_contract.required_scopes` | Decision `token_contract.required_scopes` | same | D6 (not in TS prose) | DY L304 |
| `authorization.token_contract.by_environment.*.issuer` | None. "Computed per environment". No input is named. | same | **GAP** | TS L327; DY L291 |
| `authorization.token_contract.by_environment.*.audience` | None (as above) | same | **GAP** | TS L327 |
| `authorization.token_contract.by_environment.*.tenant` | None (as above) | same | **GAP** | TS L327 |
| `authorization.roles` | Decision `authorization.app_role` where `disposition` = `app_role` (suggested by Rule `reference/app-role-naming.md`) | some `authorization` item | | TS L328; DY L254-282 |
| `authorization.claims` | Decision `ldap_attributes.target` where `disposition` = `token_claim` (suggested by Rule `reference/ldap-attribute-map.yaml`) alone (no `oid`/`tid` copy, #52) | | | TS L329; DY L219, L334 |
| `authorization.apim_policies` | Derived `authorization.token_contract` (issuer, audience, tenant, allowed_callers, required_roles) | `token_contract` present | | TS L330; DY L312 |
| `authorization.identity_crosswalk.from` | Decision `identity_crosswalk.from` | a lookup consumes the old directory key | | TS L331; DY L314-335 |
| `authorization.identity_crosswalk.to` | Rule: constant `[oid, tid]` stated in DY ("not an item field") | same | | DY L333 |
| `authorization.identity_crosswalk.method` | Decision `identity_crosswalk.method` | same | D6 (not in TS prose) | DY L328 |
| `authorization.identity_crosswalk.graph_property` | Decision `identity_crosswalk.graph_property` | method `graph_attribute_match` | D6 | DY L329-332 |
| `authorization.external_user_identity.provider` | Decision `external_user_identity.provider` | some action has `caller_type: external_user` | | TS L332; DY L337-354 |
| `authorization.external_user_identity.subject_claim` | Decision `external_user_identity.subject_claim` | same | | DY L351 |

### Application part: `runtime_profile`

Keys are Derived `environments` × migrating repositories (DY L393-398).
Every field is suggested from Direct `cs.runtime_profile.<mapped env>.<repo>`;
an environment mapped to `new` gets no suggestion (DY L420-422).

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `runtime_profile.*.*.instances` | Decision `runtime_profile.instances` | | | DY L403 |
| `runtime_profile.*.*.cpu` | Decision `runtime_profile.cpu` | | | DY L404 |
| `runtime_profile.*.*.memory` | Decision `runtime_profile.memory` | | | DY L405 |
| `runtime_profile.*.*.storage` | Decision `runtime_profile.storage` | | D7 (M requires it, catalog optional) | TS L122; DY L406-408 |
| `runtime_profile.*.*.autoscaling.min` | Decision `runtime_profile.autoscaling.min` | autoscaling set | | TS L123; DY L409-414 |
| `runtime_profile.*.*.autoscaling.max` | Decision `runtime_profile.autoscaling.max` | autoscaling set | | same |
| `runtime_profile.*.*.by_region.*.instances` | Decision `runtime_profile.by_region` (an untyped `object` in the catalog). Keys must be in Derived `regions`. | by_region set | | TS L124; DY L415-417, L426 |
| `runtime_profile.*.*.by_region.*.autoscaling.min` | Decision `runtime_profile.by_region` (untyped) | same | | same |
| `runtime_profile.*.*.by_region.*.autoscaling.max` | Decision `runtime_profile.by_region` (untyped) | same | | same |
| `runtime_profile.*.*.assumptions` | Decision `runtime_profile.assumptions` | | | TS L121; DY L418 |
| `runtime_profile.*.*.notes` | Decision `runtime_profile.notes` | | | TS L121; DY L419 |

### Application part: `deployment`

The whole map exists only when `target_platform` is `ckp` (TS L125; DY L434).
Keys are `environments` × migrating repositories.
Every field is Decision `deployment.workloads[*].<same path>` (DY L439-500).
The suggestion applies Rule `reference/pcf-to-k8s-mapping.yaml` to Direct `cs.deployment.<mapped env>.<repo>[*]`
(DY L501-508).
The Origin column names the mapping row and the Direct source behind each suggestion.

| Path | Origin(s) | Cond. | Flag | Source |
| --- | --- | --- | --- | --- |
| `deployment.*.*.workloads[*].name` | Decision; suggested from Direct `cs.deployment.*.*[*].app_name` + `processes[*].type` (mapping `name`, `processes`) | ckp | | TS L359 |
| `deployment.*.*.workloads[*].process_type` | Decision; suggested from Direct `cs.deployment.*.*[*].processes[*].type` (or `web` when there are no processes) | ckp | | TS L360 |
| `deployment.*.*.workloads[*].image` | Decision; suggested `pending_decision` "until the mirror repository's pipeline produces it" | ckp | R3 | TS L361; DY L450-453, L504 |
| `deployment.*.*.workloads[*].command` | Decision; suggested from Direct `cs.deployment.*.*[*].command` / `processes[*].command` (mapping `command`) | ckp, command not null | | TS L362 |
| `deployment.*.*.workloads[*].args` | Decision; same as `command` | ckp, command not null | | TS L362 |
| `deployment.*.*.workloads[*].ports` | Decision; suggested as the constant `[8080]` | ckp | D7 (catalog requires it, M `Opt`) | TS L363; DY L504 |
| `deployment.*.*.workloads[*].probes.{liveness,readiness}.type` | Decision; suggested from Direct `cs.deployment.*.*[*].health_check.type` / `readiness_health_check.type` (mapping `health-check-type`), replaced by Direct `cs.repositories.*.runtime_behavior.{liveness,readiness}_probe` | ckp, health check not `process` | D5 | TS L364; DY L504-506 |
| `deployment.*.*.workloads[*].probes.{liveness,readiness}.port` | Decision; the container port (Derived `ports`) or `runtime_behavior` probe port | same | D5 | mapping L121-131 |
| `deployment.*.*.workloads[*].probes.{liveness,readiness}.path` | Decision; Direct `health_check.http_endpoint` / `readiness_health_check.http_endpoint` | same, type `http` | D5, D7 | mapping L133-173 |
| `deployment.*.*.workloads[*].probes.{liveness,readiness}.period_seconds` | Decision; Direct `health_check.interval` / `readiness_health_check.interval` | same | | mapping L146-185 |
| `deployment.*.*.workloads[*].probes.{liveness,readiness}.timeout_seconds` | Decision; Direct `health_check.invocation_timeout` / `readiness_health_check.invocation_timeout` | same | | mapping L140-179 |
| `deployment.*.*.workloads[*].probes.{liveness,readiness}.failure_threshold` | Decision only; no mapping row | same | | TS L364 |
| `deployment.*.*.workloads[*].probes.startup.type` | Decision; Rule: same as the liveness type (mapping `timeout`) | ckp | | mapping L152-160 |
| `deployment.*.*.workloads[*].probes.startup.port` | Decision; Derived from the liveness probe | ckp | | same |
| `deployment.*.*.workloads[*].probes.startup.path` | Decision; Derived from the liveness probe | ckp, type `http` | | same |
| `deployment.*.*.workloads[*].probes.startup.period_seconds` | Decision; Rule constant `10` | ckp | | same |
| `deployment.*.*.workloads[*].probes.startup.timeout_seconds` | Decision only; no mapping row | ckp | | |
| `deployment.*.*.workloads[*].probes.startup.failure_threshold` | Decision; Rule `ceil(timeout / 10)` from Direct `processes[*].timeout` | ckp | | same |
| `deployment.*.*.workloads[*].containers[*].name` | Decision only. Direct `cs.deployment.*.*[*].sidecars[*].name` is `needs_decision`, so there is no suggestion. | ckp, human keeps a sidecar | | TS L365; mapping L197-202 |
| `deployment.*.*.workloads[*].containers[*].image` | Decision only | same | | same |
| `deployment.*.*.workloads[*].containers[*].command` | Decision only (Direct `sidecars[*].command` as context) | same | | same |
| `deployment.*.*.workloads[*].containers[*].memory` | Decision only (Direct `sidecars[*].memory` as context) | same | | same |
| `deployment.*.*.workloads[*].ingress.host` | Decision; suggested from Direct `cs.deployment.*.*[*].routes[*].route` (mapping `routes`) | ckp, http route | | TS L366; mapping L204-213 |
| `deployment.*.*.workloads[*].ingress.path` | Decision; Direct `routes[*].route` path | same | | same |
| `deployment.*.*.workloads[*].ingress.service_port` | Decision; Derived container port (`ports`) | same | | same |
| `deployment.*.*.workloads[*].ingress.annotations` | Decision; Rule (`http2` gives an annotation); `routes.options` is `needs_decision` | same | | mapping L211-220 |
| `deployment.*.*.workloads[*].termination_grace_seconds` | Decision only; no mapping row | ckp | | TS L367 |
| `deployment.*.*.workloads[*].labels` | Decision; Direct `cs.deployment.*.*[*].metadata.labels` (mapping `metadata`) | ckp | | TS L368; mapping L251-256 |
| `deployment.*.*.workloads[*].annotations` | Decision; Direct `cs.deployment.*.*[*].metadata.annotations`, plus invalid label values | ckp | | same |

The probe rows collapse `liveness` and `readiness` with `{...}` (12 model leaves in 6 rows).
The 135-row count is of model leaves.

## Disagreements

1. **D1 `workload_identity` absence.**
   TS L326 and the M field description say it is "Absent when no attribute is an `approved_directory_lookup`",
   but M L641 types it `Pending[dict[...]]` with no default, so it is required.
2. **D2 non-migrating repositories.**
   DY L56 has the rule "A repository decided will_migrate false does not appear in target_state.application_repos."
   TS L27-28 (example `reponame2: will_migrate: false`), TS L349 and M L235-241
   ("Absent when `will_migrate` is false") all keep the repository.
3. **D3 `authorization` source.**
   TS L120 and the M `Authorization` docstring say "from `decisions/authorization.json`".
   Per data-decisions.md, each decision has its own file.
   `token_contract`, `identity_crosswalk` and `external_user_identity` are separate decisions
   (DY L284-354), and the `authorization` decision only feeds `authorization.roles` (DY L279).
4. **D4 "every field comes from a decision or `tla_info`".**
   The TS intro (L3) and the M `TargetState` docstring say every field comes from a decision, `tla_info`, or
   (for `capabilities`) the rules.
   That is contradicted by `on_prem_access_required` (SDD evidence), `networks`
   (`reference/networks.yaml`, deployed evidence), `flows` (deployed evidence) and `meta`.
5. **D5 probes from `runtime_behavior`.** docs/data-deferred.md L6-8 says `runtime_behavior` is evidence-only
   and "nothing derives ... probes ... from them yet".
   DY L504-506 and the mapping (L129) say a `runtime_behavior` probe replaces the manifest-derived one.
6. **D6 fields in M but not in TS prose.**
   `authorization.token_contract.required_scopes`, `authorization.identity_crosswalk.method` / `graph_property`
   (TS defers to the catalog), and `meta.schema_version`, which is not in the TS Fields list.
   No TS field is missing from M.
7. **D7 M vs catalog strictness (the Decision-to-target boundary).**
   M requires `runtime_profile.*.*.storage`, but the catalog makes it optional.
   The catalog requires `infrastructure.rationale`, workload `ports`, the http probe `path`,
   and integration `destinations` (non-retire), but M makes them all `Opt`.
8. **D8 Parts list incomplete.**
   TS L139-140 does not place `on_prem_access_required`, `target_platform`, `environments`, `environment_mapping`,
   `regions` or `meta` in either part.
   L129 says TLA-level fields belong to every infrastructure section "that reads them".

## Dangling references

1. **R1 (Decision).**
   "For a data store that stays on-prem, the endpoint from a human decision" (TS L443, M `Flow.destination`).
   The `data_storage` decision (DY L524-536) has no endpoint, `ip` or `ports` field, and no other decision does.
2. **R2 (Decision).**
   `decisions/authorization.json` is named as the source of `token_contract`,
   `identity_crosswalk` and `external_user_identity` (TS L120).
   The `authorization` decision's item fields are `oes_path`, `disposition`, `app_role`, `reason` (DY L264-270).
   See D3.
3. **R3 (Decision).**
   Workload `image` is `pending_decision` "until the mirror repository's pipeline produces it" (TS L361, DY L451).
   No decision field or data path records the pipeline's output.
   A human must type it into `deployment.workloads[*].image`.
4. **R4 (Rule).
   Resolved by ADR 0015:** `reference/capabilities.yaml` is the capability catalog
   and the `capability` decision sets each status; target `consumers[*].capability` was removed.
   Kept below as the historical record.
   "The capability rules in `reference/`" and "the capability catalog in `reference/`" (TS L115, L277-286; CS L292).
   No such file exists, so every `capabilities` field, and the consumer-to-target-capability mapping,
   has no rule source.
5. **R5 (catalog `sections`).**
   `ckp_cluster.sections` is `[infrastructure.<environment>, field networks]` (DY L134), which is not a section name.
   `business_unit.sections` names `infrastructure.<environment>`
   (DY L103),
   but no target field holds `business_unit_abbr`: it is only the key into `reference/networks.yaml`,
   and the "tagging" use it cites has no target field.

## Other observations

- **Cross-part dependency.**
  `key_vault_secrets` is in the infrastructure part
  (TS L139), but `consumers[*].capability` depends on `capabilities`, which is in the application part.
- **Unresolvable `unknown`.**
  `regions` copies `ti.target_regions`, which may be `unknown`.
  No decision resolves it, so the gate can only pass by editing `tla_info`.
- **Untyped trigger.
  Resolved by #69:** the trigger now reads `current_state.deployment` http routes.
  Kept as the historical record.
  The `token_contract` trigger "the target platform exposes an API"
  (DY L289) has no data path, so `authorization.token_contract` is conditional on something nothing records.
- **Unconstrained schema.**
  `authorization.token_contract.by_environment` is typed `dict[str, dict[str, str]]` in M.
  The keys `issuer`, `audience` and `tenant` are documented but not enforced.
