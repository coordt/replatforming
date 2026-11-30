# Replatforming flow

This document is the entry point to the replatforming flow.
It gives the whole flow in one page.
Each phase has its own document with the details, and those documents link onward to the data specifications.

## What the flow does

The flow moves an application from an on-prem platform to Azure.
Ariad orchestrates the work, and people and agents do it together
(see [Observable communication](flow-communication.md#parties-involved)).
The flow ends when every node in `plan.yaml` is `complete` or `withdrawn`,
which includes verifying that the application's target state was reached,
and every ticket for the effort is closed with its results recorded.
A task is done when its readiness checks pass (a Decision, when it is `made`), never because its ticket closed.

## The three phases

The flow has three phases, and each one produces the input for the next.

1. **Discovery** gathers evidence of the application's current state, then evolves the target state through decisions,
   slice by slice, until it settles.
   Its output is a set of structured data files for the application.
   See [Discovery](flow-discovery.md).
2. **Planning and orchestration** turns everything that needs doing
   (access requests, investigations, decisions, readiness work, transformations, and verification)
   into a DAG of task nodes in `plan.yaml`,
   from which the orchestrator [creates tickets](flow-planning.md#creating-tickets).
   See [Planning and orchestration](flow-planning.md).
3. **Transformation** carries out the tickets and then verifies that the target state was reached.
   See [Transformation](flow-transformation.md).

The phases are not strictly sequential.
A slice of the target state can settle while other Decisions are `proposed`,
and the orchestrator can create a ticket as soon as every slice it reads is settled.
Decision items can also arise during planning and transformation,
in which case they send the affected layer back to discovery.

![Replatforming flow in three phases: Discovery settles the target state slice by slice, and each settled slice's data files go to Planning and orchestration while other slices still have proposed Decisions; Planning builds the task-node DAG in plan.yaml and creates tickets once every slice they read is settled; Transformation carries out the tickets and verifies the target state was reached, ending when every plan.yaml node is complete or withdrawn and every ticket is closed with results; a new decision from Planning, or new evidence or a decision from Transformation, sends the affected layer back to Discovery](images/flow-overview.drawio.svg)

## What holds it together

All three phases work against one Git repository, described in [A shared context](flow-shared-context.md).
The repository stores evidence, extracted data, decisions, reference material, skills, and tools.
Two agents keep the derived data consistent as people commit changes.
The customer's ticketing system and Git webhooks carry work and status between people and agents,
as described in [Observable communication](flow-communication.md).

## Two principles

**Coordinate only through data.**
Transformations never reference or call each other.
They coordinate through four things: `evidence/`, `decisions/`, `target_state.yaml`, and ticket relationships.
Two transformations that depend on each other are linked by a ticket relationship or by a value in `target_state.yaml`,
never by one invoking the other.

**Configuration is separate from the configuration transformation.**
The capability catalog's contracts declare the configuration a capability mechanism needs.
Decisions bind that configuration to concrete names and stores.
Transformations only apply the result.
A transformation that needs a configuration name reads it from the target state and does not choose one.

> **TODO (diagram): worked example of one change, end to end.**
> Trace the LDAP → Microsoft Graph example through every stage as a single left-to-right chain:
> the current-state consumer of a config key in `current_state.yaml`; the capability rule in `../reference`;
> the target capability in `target_state.yaml`; the configuration contract setting it adds;
> the config decision that binds it to a concrete name and store; the ticket planning creates for it;
> and the transformation that reads that name from `target_state.yaml`.
> Label each hop with the file that carries the data, to show that nothing is passed between stages except through data.

## Where to read next

| To understand | Read |
|---|---|
| How the repository and the two shared-context agents work | [A shared context](flow-shared-context.md) |
| How evidence becomes a settled target state | [Discovery](flow-discovery.md) |
| How the work becomes ordered tickets | [Planning and orchestration](flow-planning.md) |
| How tickets are executed and verified | [Transformation](flow-transformation.md) |
| How people and Ariad see and trigger work | [Observable communication](flow-communication.md) |
