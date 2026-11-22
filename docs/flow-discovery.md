# Discovery phase

Discovery turns raw evidence about an application into a settled target state.
It produces structured data files in `data/<tla>/` that describe the application, its current state, its readiness,
and its target state.

## The big picture

Discovery is a loop with four stages:

1. **Collect evidence.**
   People and automated investigations put raw material into `data/<tla>/evidence/`.
2. **Extract the current state.**
   The extraction agent turns the evidence into structured data.
3. **Evolve the target state.**
   The target-state agent applies the capability catalog, the other Rules and the human decisions to the current state,
   and produces the target state and the decisions that remain open.
4. **Assess readiness.**
   As target-state sections settle, readiness evidence is compared against them.
   A finding that changes a suggestion makes the affected decisions stale and returns discovery to stage 3.

Discovery is done when all decisions are made, the target state has no unknowns, and every open question is closed.
See [Discovery complete](data-phase-gate.md#discovery-complete).

```mermaid
flowchart TD
    SRC["External sources and repo investigations"] --> EV["evidence/"]
    EV -->|"extraction agent"| CS["tla_info.yaml and current_state.yaml"]
    CS --> DA["Target-state agent"]
    REF["reference/: capability catalog and decision catalog"] --> DA
    DA --> TS["target_state.yaml"]
    DA --> DEC["decisions/ with suggestions"]
    DEC -->|"human decides, Git commit"| DA
    TS --> GATE{"Phase gate: section settled?"}
    GATE -->|"no"| DA
    GATE -->|"yes"| NEXT["Section available to planning"]
    NEXT --> RA["Readiness assessment"]
    EV -->|"extraction agent"| RD["readiness.yaml"]
    RD --> RA
    RA -.->|"finding changes a suggestion: decisions go stale"| DA
```

### Who does what

- The Application Team and automated investigations provide evidence.
- The extraction agent extracts data from evidence.
- The target-state agent suggests answers for decision items and computes the target state.
- BSC engineers run and maintain the investigations.

The sections below explain each stage in more detail.

## Process

Evidence is stored raw in `data/<tla>/evidence`.
It comes from known external sources and from automated investigations.
The extraction agent extracts data from it into structured data files.

## Current state discovery

### Evidence sources

External evidence is ingested as supplied.
Examples:

- the Solution Design Document (SDD)
- the ServiceNow CMDB record
- the Permit to Build
- configuration keys for App Config
- a vulnerability scan

[Inventory investigations](adr/0022-capabilities.md), `investigation/inventory-<id>.md`,
are triggered to produce inventory facts the external sources do not contain.
Each writes `data/<tla>/evidence/inventory-<id>.md`.
Examples:

- a description and summary of the application
- its dependencies
- configuration keys
- runtime behavior

Inventory investigations write their findings into `data/<tla>/evidence`, like any other evidence.
Each finding records the observed behavior with its citation, where it applies, the evidence gaps, and its limits.
An investigation records what it observed and never chooses a replacement policy; that is for decisions.

### Capability evidence

Each capability in [`reference/capabilities.yaml`](../reference/capabilities.yaml) has one capability investigation,
`investigation/capability-<id>.md`, which writes `data/<tla>/evidence/capability-<id>.md` (ADR 0022).
The report ends with a fixed YAML block, and the extraction agent reads only that block:

```yaml
capability: resilience
repositories:
  repo-a: {applicability: present, activation: active, mechanisms: [hystrix], consumers: [{file: src/main/java/example/Client.java}]}
  repo-b: {applicability: absent}
```

- Only `present` and `active` entries are copied into
  [`current_state` capabilities](data-current-state.md#repository-capabilities), with their `mechanisms` and consumer
  files.
  `absent` and `inactive` entries are not copied.
- Any `unknown` applicability or activation fails the discovery phase gate
  (see [Discovery complete](data-phase-gate.md#discovery-complete)), so the report names the missing artifact or owner.
- Each copied capability raises one `capability_disposition` item in the TLA's `capability_disposition` Decision.
  See [adding a capability](adding-a-capability.md) to extend the catalog.

### Extracted data

The extraction agent writes two files at this stage:

- `data/<tla>/tla_info.yaml` records information about the application,
  including the target regions and networks named in the Solution Design Document.
- `data/<tla>/current_state.yaml` records the current state,
  including a trace from each configuration key to its consumers and from each consumer to its capability.

The key-to-consumer-to-capability trace is what later allows the flow to tell which configuration is still needed and
which can be retired.

## Readiness investigations

Readiness investigations answer the question "what has already been done?"
They are skills in `skills/` and can run at any time.
Their findings are evidence, and decision suggestions may cite them.

A post-deployment investigation is a discovery mode.
It runs for an environment when that environment's `infrastructure_deployed` check is `done`,
and it writes only `evidence/tasks/infrastructure_deployed/<environment>.yaml`.
Extraction writes the [`infrastructure_deployed` task result](data-task-results.md#infrastructure_deployed) from it.
See [Deployed evidence](data-target-state.md#deployed-evidence).

## Target state evolution

The target state changes as decisions are made.
Each decision can alter the target state and open new decisions.
See [Decisions](#decisions) below.

### What a target-state agent run does

Each run of the target-state agent:

1. Applies each `capability_disposition` item
   (retain, replace with a mechanism, or retire)
   and the catalog `../reference/capabilities.yaml` to the current capabilities,
   to produce [target capabilities](../data-target-state.md#target-capabilities).
   An example is "directory lookup: LDAP → Microsoft Graph".
2. Collects the configuration contracts of the target mechanisms from `capabilities.yaml#contracts`.
   A contract lists logical settings, each with a purpose, a sensitivity hint, and a required flag.
   A contract never contains values.
3. Derives [retired configuration](data-target-state.md#retired-configuration).
   A key that has at least one consumer, where every one of its capabilities is decided `retire`,
   is suggested for removal.
4. Rewrites the suggestions in each Decision, using the triggers and suggestion definitions in the decision catalog.
5. Writes `data/<tla>/target_state.yaml`.
   A value derived from a decision cites that decision's item ID,
   and the fingerprint of each part and environment section goes in `meta.fingerprints`.
6. Opens and closes decision tickets.

### Configuration

The config decision binds every current key to a concrete name and store: Helm values, App Config, or Key Vault.
It also confirms removals.
Contract settings join it as new items.
`target_state.yaml` is the single source of these names for every transformation.

### When a section is settled

A section of the target state is settled when the [phase gate](data-phase-gate.md#phase-gate) reports it settled.
Parts of a TLA can move ahead while other decisions remain open.

## Readiness assessment

As sections settle, the readiness evidence is compared against them.
The result is extracted into `data/<tla>/readiness.yaml`.
A finding that changes a suggestion makes the affected decisions stale and returns discovery to the target-state loop.
Planning later uses `readiness.yaml` to decide what each prerequisite needs.

## Decisions

A decision is a choice a human must make about a discovered current state.
The target-state agent may suggest an answer, but the human has the final say.
Open questions (`open_questions_url`) are different: they are gaps in discovery, not decisions.

- Decisions are defined in the catalog, [reference/decisions.yaml](../reference/decisions.yaml).
  The files, statuses, fingerprints, and cascade cap are in [Decisions](data-decisions.md).
- One decision has one file and one ticket.
  The Git commit, not the ticket, is the decision.
- `target_state.yaml` is recomputed from the current `../reference` on every run.
  A rule change therefore applies on the next run and may reopen the parts it affects.
  The [phase gate](../data-phase-gate.md#gate-scope) tracks completion per part and environment.
- Decisions can also arise in planning and transformation, including from readiness results.
  They use the same files and mechanism and return discovery to the loop.
  Affected tickets are handled as described in the
  [transformation document](flow-transformation.md#when-the-target-state-changes).

## What is not built yet

The tools in `tools/`, and the transformation lists in `../reference/capabilities.yaml`, still need to be written.
