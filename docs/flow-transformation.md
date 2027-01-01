# Transformation phase

Transformation carries out the tickets that planning created and then verifies that the target state was reached.
An agent or workflow orchestrates each transformation, and individual steps are completed by humans and agents.
The output is updated tickets with results, and new evidence or data written to `data/<tla>/`.

## The big picture

A transformation is a series of steps that completes a specific outcome, using the data in `data/<tla>/` as inputs.
Each transformation is the skill its task names in `reference/tasks.yaml`.
A ticket is available for work when its node in `plan.yaml` is `planned` and every node it requires is `complete`.
The transformations that change one repository run one at a time,
in their [transformation chain](flow-planning.md#transformation-chains), and different repositories run in parallel.
See [Ordering the work](flow-planning.md#ordering-the-work).
Orchestration then starts the transformation: Ariad, or a person telling the transformer to do that ticket.
When it finishes, it updates the triggering ticket with the results and writes any new evidence
or data to `data/<tla>/`.

A transformation always leaves its target repository stable.
It is done only when the repository builds and the transformation's validation passes.
Otherwise it merges nothing, records a blocker on its ticket, and writes any new need to `data/<tla>/evidence/`.
Results, such as the build and test outcome and any external gates still pending, go on the ticket.

Transformation is done when every transformation, deployment,
and verification node in `plan.yaml` is `complete` or `withdrawn`,
and every one of their tickets is closed with its results recorded.
Only a node's readiness checks make it `complete`; closing its ticket completes nothing.

## The transformation contract

Every transformation follows the same steps,
which the parent skill [`contract.md`](../skills/transformations/contract.md) carries out.
The transformation skill defines its own change and validation.
The ticket names the inputs and may add checks specific to its scope.

1. **Check the inputs.**
   Read the ticket and `target_state.yaml`.
   If the fingerprints recorded on the ticket no longer match the current slices,
   stop and note on the ticket that its inputs changed; Ariad rewrites the ticket from the plan.
   This also covers a transformation that a person started directly.
2. **Check the baseline.**
   Make sure the target repository is up to date and all of its tests pass.
   If it is not, record a blocker on the ticket and do not try to fix it.
3. **Make the change.**
   Then run the skill's validation and any checks the ticket adds.
4. **Report.**
   Compare the fingerprints once more.
   Then update the ticket with the [run outcome](#run-outcomes) and the results,
   and write any blockers to `data/<tla>/evidence/`.

A run that stops at any step still reports, and it never waits for an answer.

A transformation that is interrupted and restarted inspects the actual repository and ticket state to see what remains.
It keeps no log of attempts.

### Run outcomes

Every run ends with exactly one run outcome, on the first line of its report.
It says who acts next:

| Run outcome | Meaning | Who acts next |
| --- | --- | --- |
| `inputs_changed` | The ticket's fingerprints don't match the current slices. | Ariad rewrites the ticket, then starts a new run. |
| `baseline_failed` | The repository wasn't usable or its tests failed before the change. | The responsible role gets the repository fixed. |
| `needs_review` | The skill's "Done when" holds. | The responsible role reviews, pushes and merges. |
| `needs_decision` | A choice nobody made, or a need the target state doesn't cover, stopped the work. | The responsible role gets it decided. |
| `failed` | Anything else, such as missing tooling or a build that stays red. | The responsible role reads the blocker. |

There is no `done`: only readiness checks complete a node.
The planner never reads a run outcome.

### Who reviews and merges

The agent commits on its own branch and never pushes.
The ticket's [responsible role](flow-planning.md#the-task-catalog) reviews that branch, pushes it and merges it.
Until it merges, the node's readiness checks can't pass, so the node isn't complete.

## Reading configuration

Transformations read concrete configuration names and stores from `target_state.yaml` and never invent them.
Capability transformations (for example LDAP to Microsoft Graph) and configuration
or secret transformations read the same entries.
Because every transformation draws names from one source,
two transformations that touch the same setting cannot disagree about what it is called.

## Transformations never extend the target state

A transformation does not add to the target state.
When it finds a need that the target state does not cover, for example a consumer that discovery missed,
it writes that need to `data/<tla>/evidence/` and returns it as a blocker.
The shared context agents then handle it through decisions, as described in [Discovery](flow-discovery.md#decisions).

## When the target state changes

Each node in `plan.yaml`, and its ticket,
records the [slices](data-target-state.md#slices-and-fingerprints) of the target state that it reads.
When those slices change, the planner handles the node by its status
(see [The plan never forgets](flow-planning.md#the-plan-never-forgets)):

- A node that is not complete takes the new fingerprints, and Ariad rewrites its ticket.
  A run already under way stops at its next input check.
- A `complete` node stays `complete` and has its checks looked up again.
  The readiness check agent looks up its own, and a person does the `performer: human` ones.
  Still `done` or `not_needed`, the node takes the new fingerprints.
  Anything else, it gets a follow-up node, and the follow-up gets its own ticket.
  A complete node whose check regresses gets one too.
- A node whose transformation is no longer required becomes `withdrawn`.

![Node statuses: waiting_on_inputs to planned to complete, any status to withdrawn, and complete to a follow-up node](images/node-status.drawio.svg)

## Hand-offs between agents and humans

Tickets are how work passes between an agent and a human.

1. A step a human must complete is a human task in the task catalog, so it has its own node and ticket
   (see [Creating tickets](flow-planning.md#creating-tickets)).
2. The human completes the ticket and adds any required information to it.
3. The nodes that require it can start once its node is `complete`.

An agent that finds a need no node covers records a blocker on its own ticket.

External controls, such as gateway, identity-provider, certificate, and downstream contracts,
are always human-targeted tickets with a named owner.
A successful repository build never proves that they work.

## Verification

The last step confirms that the target state in `target_state.yaml` was reached.
Each repository has a basic check after its deployment in every environment, run by BSC,
and then the app team's verification, except in the first of several environments.
Both require only that repository's own work there, and follow the same task in the previous environment.
An environment's deployments and data move start only when every repository has passed both, where they apply,
in the previous environment, as set out in [Planning and orchestration](flow-planning.md#ordering-the-work).

### A defect found in validation

The basic check or the app team's verification can fail after every transformation is `complete`,
so no node in the plan covers the fix.
The BSC team fixes the defect through a normal pull request on the mirror repository, linked to the validation ticket.

The fix takes the same path as everything else.
For a defect found in UAT:

1. Merge the fix.
2. Deploy it to DEV, and repeat the basic check there.
3. Deploy it to UAT, where the app team retests.

The plan doesn't change.
The finished DEV tasks stay `complete`, the open validation node holds the next environment back,
and the steps are recorded on its ticket.

A defect that shows the target state is wrong isn't fixed this way.
It goes back through [evidence and decisions](#transformations-never-extend-the-target-state), as a blocker does.
