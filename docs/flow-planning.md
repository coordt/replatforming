# Planning and orchestration phase

Planning turns the difference between the current state and the target state into tickets. Ariad (an agent or workflow) does the planning, and tickets are the hand-off to the humans and agents who carry out the work. The output is a set of tickets for the transformations, each with a human or agent target and its relationships to other tickets.

## The big picture

Planning does four things:

1. Map the difference between current and target capabilities to transformations.
2. Decide what each prerequisite needs.
3. Determine the order of operations.
4. Create the tickets, with their relationships.

Planning does not wait for discovery to finish. A ticket can be created once every target-state section it reads is settled.

Planning is done when every required transformation has a ticket and the order is recorded as ticket relationships.

## Mapping differences to transformations

The target capabilities in `target_state.yaml` are compared with the capabilities in `current_state.yaml`. Each difference, such as a directory lookup moving from LDAP to Microsoft Graph, corresponds to a transformation that carries it out.

`readiness.yaml` records what has already been done. Planning uses it to decide what each prerequisite needs. See [Relationship to planning](data-readiness.md#relationship-to-planning).

## Ordering the work

Dependencies between tickets come from four sources. Code transformations otherwise run in parallel, and a final verification ticket depends on all of them.

1. **Parts and environment order.** The application part for an environment waits for its infrastructure part to be deployed, and an environment waits for the previous one. See [Parts](data-target-state.md#parts).
2. **Producer-consumer links.** `target_state.yaml` records the runtime [producer-consumer links](data-target-state.md#producer-consumer-links). For example, a Key Vault secret must exist before the deployment verification of its consumer.
3. **Values marked `create`.** Whatever is to be created comes before the tickets that use it. Examples are `mirror_repo_url: create`, a repository whose readiness check is `not_started`, and the infrastructure that must exist before the application deploys that need it.
4. **Readiness prerequisites.** A check that has not passed blocks the transformations named in its catalog `blocks` field. See the [readiness check catalog](data-readiness.md#readiness-check-catalog).

> **TODO (diagram): sample ticket dependency graph.** Draw a small DAG for one application with two environments (for example dev then the next). Include: infrastructure ticket before application ticket within an environment; the second environment waiting on the first; a Key Vault secret ticket that produces for its consumer's deployment verification; a `create` value (such as `mirror_repo_url: create`) ahead of the tickets that use it; a failed readiness check blocking a named transformation; parallel code transformations; and a final verification ticket depending on all of them. Label or colour each edge by which of the four dependency sources produced it.

## Creating tickets

Ariad creates tickets for the transformations, including those whose target is a human or an agent, and records the relationships between them. Each ticket also records the sections of `target_state.yaml` that it reads, which are per part and environment, together with their fingerprints. The fingerprints let the flow detect later that a ticket's inputs have changed. A ticket's fingerprints exclude the fields sourced from its own task id, so completing the task does not make the ticket stale (see [Task Results](data-task-results.md)). See [Sections and fingerprints](data-target-state.md#sections-and-fingerprints) and [When the target state changes](flow-transformation.md#when-the-target-state-changes).

A ticket's scope is its target repository and the sections it reads. It does not list files or exclusions, because the transformation skill defines what it changes. Validation criteria also live in the skill. See [The transformation contract](flow-transformation.md#the-transformation-contract).

## What is not built yet

The full planning method and the dependency graph (DAG) it tracks are deferred. See [Deferred items](data-deferred.md).
