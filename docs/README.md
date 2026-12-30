# Replatforming docs

Process documentation (Flow) and the data model (Data) for replatforming on-prem applications to Azure.
The [Flow documents](flow-overview.md) own the process.
The [Data documents](data-overview.md) own the schemas and the rules for data, decisions, and gates.

## Flow

- [Overview](flow-overview.md): purpose and end state
- [Shared context](flow-shared-context.md): the Git repository layout and the shared context agents
- [Observable communication](flow-communication.md): parties, requirements, and tickets
- [Discovery](flow-discovery.md): discovery phase and decisions
- [Planning & orchestration](flow-planning.md)
- [Transformation](flow-transformation.md)

## Walkthrough

One synthetic application, `ZZT`, followed from PCF to CKP.

- [Intake](walkthrough/1-intake.md): the first documents, the first plan and the first tickets
- [Discovery](walkthrough/2-discovery.md): what the repositories say, and the first questions
- [Decisions](walkthrough/3-decisions.md): the answers, and the target state they add up to
- [Planning](walkthrough/4-planning.md): the readiness checks, the order of work and its tickets
- [Transformation](walkthrough/5-transformation.md): the work itself, from the first code change to acceptance in UAT

## Data

- [Overview](data-overview.md): evidence-first architecture and the data files
- [Conventions](data-conventions.md)
- [TLA Info](data-tla-info.md)
- [Current State](data-current-state.md)
- [Target State](data-target-state.md)
- [Decisions](data-decisions.md)
- [Readiness](data-readiness.md)
- [Task results](data-task-results.md)
- [Plan](data-plan.md)
- [Phase gate](data-phase-gate.md)
- [Deferred](data-deferred.md)
