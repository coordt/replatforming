# Transformation phase

- Actors: an agent or workflow orchestrates each transformation; individual steps are completed by humans and agents.
- Output: updated tickets with results, and new evidence or data written to `data/<tla>/`.
- A transformation is a series of steps to complete a specific outcome using the data in the `data/<tla>/` directory as inputs. Transformations are skills in `skills/`.
- A transformation is triggered when a ticket is available for work (all blockers are done).
- Transformations read concrete configuration names and stores from `target_state.yaml` and never invent them. Capability transformations (for example, LDAP → Microsoft Graph) and configuration or secret transformations read the same entries.
- A transformation never extends the target state. A newly discovered need (for example, a missed consumer discovery) is written to `data/<tla>/evidence/` and returned as a blocker; the agents handle it through decisions.
- When the target-state sections a ticket reads change (the per part and environment [sections](data-target-state.md#sections-and-fingerprints)), using the same fingerprint mechanism as decisions:
    - an open ticket is marked stale and blocked
    - a done ticket gets a follow-up ticket
    - a ticket whose transformation is no longer required is marked obsolete
- Tickets are used to hand off between an agent and a human.
    - When an agent requires a human to complete a step, it creates a ticket.
    - The human completes the ticket and adds any required information to the ticket if necessary.
    - The agent monitors the ticket and continues when the ticket is closed.
- At completion, the triggering ticket is updated with the results, and any new evidence or data is written to `data/<tla>/`.
- Verification: confirm the target state in `target_state.yaml` was reached.
- Done when: all transformation tickets are closed, and the target state is verified.
