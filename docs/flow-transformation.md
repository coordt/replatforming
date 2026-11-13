# Transformation phase

Transformation carries out the tickets that planning created and then verifies that the target state was reached. An agent or workflow orchestrates each transformation, and individual steps are completed by humans and agents. The output is updated tickets with results, and new evidence or data written to `data/<tla>/`.

## The big picture

A transformation is a series of steps that completes a specific outcome, using the data in `data/<tla>/` as inputs. Transformations are skills in `skills/`. A transformation is triggered when its ticket is available for work, which means all of the ticket's blockers are done. When it finishes, it updates the triggering ticket with the results and writes any new evidence or data to `data/<tla>/`.

Transformation is done when all transformation tickets are closed and the target state is verified.

## Reading configuration

Transformations read concrete configuration names and stores from `target_state.yaml` and never invent them. Capability transformations (for example LDAP to Microsoft Graph) and configuration or secret transformations read the same entries. Because every transformation draws names from one source, two transformations that touch the same setting cannot disagree about what it is called.

## Transformations never extend the target state

A transformation does not add to the target state. When it finds a need that the target state does not cover, for example a consumer that discovery missed, it writes that need to `data/<tla>/evidence/` and returns it as a blocker. The shared context agents then handle it through decisions, as described in [Discovery](flow-discovery.md#decisions).

## When the target state changes

Each ticket records the per part and environment [sections](data-target-state.md#sections-and-fingerprints) of the target state that it reads. When those sections change, the flow uses the same fingerprint mechanism as decisions and handles the ticket by its state:

- An open ticket is marked stale and blocked.
- A done ticket gets a follow-up ticket.
- A ticket whose transformation is no longer required is marked obsolete.

> **TODO (diagram): ticket state changes.** A small state diagram. States: open, stale/blocked, done, follow-up created, obsolete. Transitions are triggered by a change to the fingerprint of a target-state section the ticket reads: open → stale and blocked; done → a follow-up ticket is created; transformation no longer required → obsolete. Also show the normal path (blockers done → available for work → done).

## Hand-offs between agents and humans

Tickets are how work passes between an agent and a human.

1. When an agent needs a human to complete a step, it creates a ticket.
2. The human completes the ticket and adds any required information to it.
3. The agent monitors the ticket and continues when the ticket is closed.

## Verification

The last step confirms that the target state in `target_state.yaml` was reached. The verification ticket depends on all the other transformation tickets, as set out in [Planning and orchestration](flow-planning.md#ordering-the-work).
