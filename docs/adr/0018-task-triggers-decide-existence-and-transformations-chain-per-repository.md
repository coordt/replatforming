---
status: accepted
---

# Task triggers decide existence, and transformations chain per repository

Amends ADR 0017.

ADR 0017 left five things unclear. A readiness check whose status was `not_started` or `requested` was one of a task's triggers. Every task except a decision task is named by a check, so a task whose check was already `done` had a false trigger and no node, and a task that required it failed the plan, although the same ADR said a `done` check makes the node `complete`. Checks and tasks both carried an `applies_when`. "Code transformations" were chained per repository, but neither term was defined, and the chain could not order tasks that change the infrastructure repository or tasks that change no repository. Edges in `plan.yaml` did not say what produced them. Completing a task could change the fingerprints of the node that did it.

- **A trigger decides whether a node exists; checks decide where it stands.** A task's trigger is `always`, `applies_when`, or `capability_outcome` (the task is named in a capability outcome's `transformations`). A readiness check's status is no longer a trigger. While the trigger holds, the node exists, and its checks make it `planned` (some check `not_started` or `requested`), `complete` (every check `done` or `not_needed`), or `waiting_on_inputs` (some check `unknown`). A task whose work was done elsewhere is a `complete` node with no ticket, so a task that requires it never points at a missing node.
- **The condition lives on the task.** Readiness checks lose `applies_when`. A check applies wherever its task has a node, and its scope is still its task's scope. `rp-schema check` rejects `applies_when` on a check.
- **A Decision gates work through triggers and sections, never through `requires`.** A node whose trigger reads an item of a Decision that is not `made` does not exist yet, and the nodes that require it are `waiting_on_inputs`. A node that reads a section a Decision feeds is `waiting_on_inputs` until the section is settled. Decision type ids are valid in `requires` only on decision types, where they are derived from `when`. An `obsolete` Decision makes its node `withdrawn`.
- **A transformation is an agent-run task that makes a change.** Its executor is a `skill` whose parent is a transformation skill. An investigation is an agent-run task that only reads. Every other task is a human task. "Code transformation" is not a term.
- **A transformation chain runs one repository's transformations one at a time.** A transformation that changes a repository declares `changes_repository: application` (the repository of its node) or `infrastructure` (the TLA's infrastructure repository). The planner generates one transformation chain per repository changed: a total order over the triggered transformations that change it, in `reference/tasks.yaml` order, then `target_state.environments` order for the nodes of one task. Its edges have kind `same_repository`. `mirror_repo` is first in `tasks.yaml`, so it heads its repository's chain. A transformation without `changes_repository` is not chained. A real dependency between two transformations, such as Java 21 on Java 17, is still a `requires`.
- **An edge records what produced it.** An edge is one entry in a node's `requires` in `plan.yaml`: `{node, kind, when?}`, where `node` is the required node's key, `kind` is `requires`, `environments_in_order`, `same_repository`, or `follow_up`, and `when` is the edge condition of a conditional `requires`.
- **A node's own result does not move its fingerprints.** Node fingerprints, like ticket fingerprints, exclude the fields sourced from the node's own task id, so completing `entra_onboarding(UAT)` does not create its own follow-up.

## Considered Options

- **Keep the readiness-status trigger and let a `done` check still create a `complete` node:** rejected. Existence would come from two sources, and the condition would still be stated on both the task and the check.
- **Let any task `require` a decision type:** rejected. Triggers and section settledness already order work after a Decision, and an edge on the whole Decision is coarser than the items and sections a task reads. The cost is that a task's ticket shows no relationship to the decision ticket.
- **A transformation chain as a DAG over one scope:** rejected. Parallel branches on one repository conflict, which is the reason the chain exists.
- **Key the chain on scope:** rejected. An environment × repository transformation changes the same repository as a repository-scoped one, environment-scoped infrastructure transformations all change the one infrastructure repository, and some transformations change no repository.
- **Edges as bare node keys:** rejected. A reader, Ariad, and a plan diff could not tell a declared `requires` from a generated edge.

## Consequences

- The `difference` trigger is renamed `capability_outcome`.
- `reference/readiness-checks.yaml` keeps its `applies_when` entries until the first task catalog moves each one to its task's trigger.
- The task catalog model gains `changes_repository`. The `plan.yaml` model stores edges as `{node, kind, when?}`.
- `docs/flow-planning.md`, `docs/data-readiness.md`, `docs/flow-transformation.md`, and the glossary (Transformation, Transformation chain, Edge) follow this ADR.
