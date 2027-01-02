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
   The target-state agent applies the capability catalog, the other Rules and the human answers to the current state,
   and produces the target state and the items that remain open.
4. **Assess readiness.**
   As target-state slices settle, readiness evidence is compared against them.
   A finding that changes a suggestion makes the affected items stale and returns discovery to stage 3.

Discovery is done when all Decisions are made and neither the target state nor capability evidence has unknowns.
See [Discovery complete](data-phase-gate.md#discovery-complete).

![Discovery loop in four stages: evidence is extracted into the current state, the target-state agent evolves the target state and decisions until the phase gate settles a slice, and readiness findings that change a suggestion send decisions back to the agent](images/discovery-loop.drawio.svg)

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

[Inventory investigations](adr/0022-capabilities.md), `skills/investigation`,
are triggered to produce inventory facts the external sources do not contain.
Each writes `data/<tla>/evidence/inventory-<id>.md`.
Examples:

- a description and summary of the application
- its dependencies and their lifecycles
- configuration keys
- runtime behavior

The first investigation is the [repository inventory](../skills/investigation/inventory-repositories.md),
because the documents may not name every repository the TLA has.
It lists the organization's repositories whose name starts with `{apm_id}-{tla}-`,
and asks the application team about any that don't follow the naming convention.
The extraction agent adds every one it finds to `application_repos` in `tla_info.yaml`, without anybody's approval.
Every other investigation reads those repositories, so it waits for this one.
So does the `will_migrate` decision, which suggests `true` for a repository the SDD or CMDB record names,
and `false` for one only the listing found.

Inventory investigations write their findings into `data/<tla>/evidence`, like any other evidence.
Each finding records the observed behavior with its citation, where it applies, the evidence gaps, and its limits.
An investigation records what it observed and never chooses a replacement policy; that is for decisions.

### Capability evidence

Each capability in [`reference/capabilities.yaml`](../reference/capabilities.yaml) has one capability investigation,
`skills/investigation`, which writes `data/<tla>/evidence/capability-<id-with-dashes>.md` (ADR 0022).
The report ends with a fixed YAML block,
which alone governs what the extraction agent lists in `current_state` capabilities.
The LDAP lookup, authorization and data coupling records may also read the report body.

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

Every capability investigation settles doubtful cases by the same
[shared rules](../skills/investigation/capability-rules.md).

### Settling unknowns

An `unknown` entry or an open question is answered by a person, and the answer reaches the reports like this:

1. The BSC engineer collects the `unknown` entries and open questions into one list and sends it to whoever can answer.
   The answers go in `data/<tla>/evidence/discovery-answers.md`, with who answered and when.
2. The engineer adds a `Settled after the first run` section to each affected report and updates its evidence block.
   The original findings stay.

### Extracted data

The extraction agent writes two files at this stage:

- `data/<tla>/tla_info.yaml` records information about the application,
  including the target regions and networks named in the Solution Design Document.
- `data/<tla>/current_state.yaml` records the current state,
  including a trace from each configuration key to its consumers and from each consumer to its capability.

The key-to-consumer-to-capability trace is what later allows the flow to tell which configuration is still needed and
which can be retired.

## Readiness checks

[Readiness checks](data-readiness.md#readiness-check-catalog) answer the question "what has already been done?"
They can be investigated at any time,
by following [the readiness checks skill](../skills/discovery/readiness-checks.md).
[How readiness is populated](data-readiness.md#how-readiness-is-populated) shows the steps.
Their [findings](data-readiness.md#readiness-findings) are evidence, and decision suggestions may cite them.

## Deployed values

`infrastructure_deployed` is a human BSC team task.
Its ticket is closed with the deployed values,
which the agent watching it copies to `evidence/tasks/infrastructure_deployed/<environment>.yaml`.
Extraction writes the [`infrastructure_deployed` task result](data-task-results.md#infrastructure_deployed) from it.
See [Deployed evidence](data-target-state.md#deployed-evidence).

## Target state evolution

The target state changes as items are answered.
Each answer can alter the target state and open new items.
See [Decisions](#decisions) below.

### What a target-state agent run does

Each run of the target-state agent:

1. Applies each `capability_disposition` item
   (retain, replace with a mechanism, or retire)
   and the catalog `reference/capabilities.yaml` to the current capabilities,
   to produce [target capabilities](data-target-state.md#target-capabilities).
   An example is "directory lookup: LDAP → Microsoft Graph".
2. Collects the configuration contracts of the target mechanisms from `capabilities.yaml#contracts`.
   A contract lists logical settings, each with a purpose, a sensitivity hint, and a required flag.
   A contract never contains values.
3. Derives [retired configuration](data-target-state.md#retired-configuration).
   A key is suggested for removal only when it has at least one consumer and every consumer has a capability
   that is retiring.
   A consumer with no capability blocks the suggestion.
4. Rewrites the suggestions in each Decision,
   using the decision triggers and suggestion definitions in the decision catalog.
   The [target-state judgment skill](../skills/discovery/target-state.md) runs first
   and overrides the suggestions whose catalog clause needs judgment over evidence.
5. Writes `data/<tla>/target_state.yaml`.
   A value derived from an answer cites its item ID, and the fingerprint of each slice goes in `meta.fingerprints`.
   If a decision file changed during the run, it writes nothing and asks to be run again.

### Configuration

The config decision binds every current key to a concrete name and store: Helm values, App Config, or Key Vault.
It also confirms removals.
Contract settings join it as new items.
`target_state.yaml` is the single source of these names for every transformation.

### When a slice is settled

A slice of the target state is settled when the [phase gate](data-phase-gate.md#phase-gate) reports it settled.
Layers of a TLA can move ahead while other Decisions are `proposed`.

## Readiness assessment

As slices settle, the readiness evidence is compared against them.
The result is extracted into `data/<tla>/readiness.yaml`.
A finding that changes a suggestion makes the affected items stale and returns discovery to the target-state loop.
Planning later uses `readiness.yaml` to decide whether each task's work is needed and done.

## Decisions

A decision item is a choice a human must make about the discovered current state,
and a Decision holds the items of one decision type.
The target-state agent may suggest an answer, but the human has the final say.
A missing fact is different: it is recorded as an `unknown` value, not a decision item,
and the phase gate fails until evidence fills it.

- Decision types are defined in the catalog, [reference/decisions.yaml](../reference/decisions.yaml).
  The files, statuses, fingerprints, and cascade cap are in [Decisions](data-decisions.md).
- One Decision has one file and at most one ticket.
  The Git commit, not the ticket, records an answer.
- `target_state.yaml` is recomputed from the current `../reference` on every run.
  A rule change therefore applies on the next run and may reopen the layers it affects.
  The [phase gate](data-phase-gate.md#gate-scope) tracks completion per layer and environment.
- Decision items can also arise in planning and transformation, including from readiness results.
  They use the same files and mechanism and return discovery to the loop.
  Affected tickets are handled as described in the
  [transformation document](flow-transformation.md#when-the-target-state-changes).
