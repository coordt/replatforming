# Discovery phase

- Actors: the Application Team and automated investigations provide evidence; the extraction agent extracts data from it; the decision agent manages decisions and the target state; BSC engineers run and maintain the investigations.
- Output: structured data files in `data/<tla>/` describing the application, its current state, its readiness, and its target state.

## Process

- Evidence is stored raw in `data/<tla>/evidence`.
- Evidence comes from known external sources and automated investigations.
- The extraction agent extracts data from the evidence into structured data files.

## Current state discovery

- Ingest external evidence, for example
    - Solution Design Document (SDD)
    - ServiceNow CMDB record
    - Permit to Build
    - Configuration keys for App Config
    - Vulnerability Scan
- Trigger repo investigations, for example
    - Description and summary
    - Dependencies
    - Database coupling
    - Configuration keys
    - Runtime behavior
- Repository investigations write their findings into `data/<tla>/evidence`.
- Data is extracted into
    - `data/<tla>/tla_info.yaml`, including the target regions and networks named in the Solution Design Document
    - `data/<tla>/current_state.yaml`, including a trace from each configuration key to its consumers and from each consumer to its capability

## Readiness investigations. What parts have already been done?

- Readiness investigations are skills in `skills/`. They can run at any time; their findings are evidence and may be cited by decision suggestions.
- A post-deployment investigation is a discovery mode. It runs for an environment when the `infrastructure_deployed` check is `done`, and it writes only `evidence/deployed/<environment>.yaml`. See [Deployed evidence](data-target-state.md#deployed-evidence).

## Target state evolution. 

The target state evolves as decisions are made; each decision can alter the target state and open new decisions. See [Decisions](#decisions).

- Each decision agent run:
    - applies the capability rules in `reference/` to the current state and the human decisions to produce [target capabilities](data-target-state.md#target-capabilities) (for example, "directory lookup: LDAP → Microsoft Graph")
    - collects the configuration contracts of the target capabilities: logical settings with purpose, sensitivity hint, and required flag, never values
    - derives [retired configuration](data-target-state.md#retired-configuration): keys with at least one consumer, all of whose capabilities are retired, are suggested for removal
    - rewrites the suggestions in each decision file, using the triggers and suggestion definitions in the decision catalog
    - writes `data/<tla>/target_state.yaml`; values derived from a decision cite its item ID, and the fingerprint of each part and environment section goes in `meta.fingerprints`
    - opens and closes decision tickets
- The config decision binds every current key to a concrete name and store (Helm values, App Config, or Key Vault), and confirms removals. Contract settings join it as new items. `target_state.yaml` is the single source of these names for every transformation.
- A section of the target state is settled when the [phase gate](data-phase-gate.md#phase-gate) reports it settled. Parts of a TLA can move ahead while other decisions are open.

## Readiness assessment. As sections settle, compare readiness evidence against them.

- Data is extracted into `data/<tla>/readiness.yaml`
- A finding that changes a suggestion makes the affected decisions stale and returns discovery to the loop.

## Done when
- all decisions are made, the target state has no unknowns, and every open question is closed. See [Discovery complete](data-phase-gate.md#discovery-complete).

## Decisions

- A decision is a choice a human must make about a discovered current state, for example, which configuration key holds a sensitive value. The decision agent may suggest an answer; the human has the final say.
- Not the same as an open question (`open_questions_url`): open questions are gaps in discovery or investigation; decisions are choices about what was discovered.
- Decisions are predictable and are defined in a catalog in `reference/`. Each catalog entry has a trigger (what indicates the decision is required), a schema, and how to compute the suggestion. Humans may add items by hand.
- One decision, one file, one ticket. The ticket says a decision must be made and points to `data/<tla>/decisions/<decision>.json`, where it is made. A decision may hold many items (for example, one per config key).
- The decision agent owns the `suggestions` in a file; humans and the decision tool own the `decisions`. Status (open, decided, stale, or obsolete) is derived by comparing the two, so a changed decision cascades to downstream suggestions. See [Decisions](data-decisions.md#decisions) for the rules.
- Each decision records who made it in `decided_by`. A BSC team member commits it, and Git records when. The Git commit, not the ticket, is the decision.
- `target_state.yaml` is recomputed from the current `reference/` on every run, so a rule change applies on the next run and may reopen the parts it affects. Completion is tracked per part and environment by the [phase gate](data-phase-gate.md#gate-scope).
- TODO: The capability rules with configuration contracts and the decision catalog in `reference/`, and the tools in `tools/`, still need to be written.
- Decisions can also arise in Planning and Transformation (including from readiness results). They use the same files and mechanism and return discovery to the loop; affected tickets are handled as described in the [Transformation phase](flow-transformation.md#transformation-phase).
