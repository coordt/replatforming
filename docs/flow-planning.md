# Planning & orchestration phase

- Actors: Ariad (an agent or workflow) plans; tickets are the hand-off to humans and agents.
- Output: tickets for the transformations, each with a human or agent target and its relationships to other tickets.
- A ticket can be created once every target-state section it reads is settled.
- Map the difference between current and target capabilities to transformations.
- Use `readiness.yaml` to decide what each prerequisite needs. See [Relationship to planning](data-readiness.md#relationship-to-planning).
- Determine the order of operations. Dependencies come from four sources. Code transformations otherwise run in parallel, and a final verification ticket depends on all of them.
    - The [parts](data-target-state.md#parts) and the environment order: the application part for an environment waits for its infrastructure part to be deployed, and an environment waits for the previous one.
    - The runtime [producer→consumer links](data-target-state.md#producer-consumer-links) recorded in `target_state.yaml` (for example, a Key Vault secret must exist before deployment verification of its consumer).
    - `create` values in `target_state.yaml`: whatever is to be created comes before the tickets that use it (for example, `isolation_zone_repo: create` and `mirror_repo_url: create`, and the infrastructure before the app deploys that need it).
    - Readiness prerequisites: a check that has not passed blocks the transformations named in its catalog `blocks` field. See [Readiness check catalog](data-readiness.md#readiness-check-catalog).
    - The full planning method and the DAG it tracks are [deferred](data-deferred.md).
- Create tickets for the transformations that include human or agent targets and the ticket relationships. Each ticket records the `target_state.yaml` [sections](data-target-state.md#sections-and-fingerprints) it reads, which are per part and environment, and their fingerprints.
- Done when: every required transformation has a ticket, and the order is recorded as ticket relationships.
