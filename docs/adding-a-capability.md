# Adding a capability

A capability is what code does, never the mechanism that does it (ADR 0022).
Adding one, or a mechanism to one, is a change to the catalog `reference/capabilities.yaml`
and its capability investigation.

1. **Add the `capabilities.yaml` entry** under `capabilities:`, with a mechanism-free id: `description`, `investigation`
   (the capability investigation path),
   `detects` (the current mechanisms), `suggestion`
   (`{disposition: retain}`, `{disposition: replace, mechanism: <m>}` or `{disposition: retire, reason: ...}`),
   `retire: {transformations: []}`, and `mechanisms`
   (each valid target mechanism with `transformations: []`; `{}` when none is defined yet).
   A new current mechanism for an existing capability only extends `detects`.
2. **Add its `contracts` entry, if any.**
   Under `contracts.<capability>.<mechanism>`, list the logical settings the target mechanism needs,
   each with `setting`, `purpose`, `sensitivity` (`secret`, `not_secret` or `unknown`) and `required`.
   Never a value.
   A mechanism that needs no settings gets no entry.
3. **Write or extend the capability investigation** `skills/investigation`.
   It follows `skills/investigation/capability-rules.md`,
   writes `data/<tla>/evidence/capability-<id-with-dashes>.md` and ends with the evidence block
   (see any existing capability investigation):
   per repository, `applicability`, `activation`, `mechanisms` from `detects`, and consumer files.
4. **Add the investigation's task and readiness check.**
   In `reference/tasks.yaml`, add the `capability_<id>` task beside the other capability tasks: `scope: tla`,
   `group: discovery`, `executor: {skill: <the investigation path>}`, `trigger: always`,
   `reads: []` and `requires: [inventory_repositories]`, plus `inventory_configuration` when the investigation cites it.
   In `reference/readiness-checks.yaml`, add a `capability_<id>` check with a `question`, `scope: tla`,
   that `task` and `discovery: *investigation_discovery`.
   In `reference/decisions.yaml`, add the task to the `capability_investigations` list,
   which is the `requires` of the `config` and `capability_disposition` decision types.
5. **Name its transformations.**
   List the smallest validatable transformations for each outcome: every target mechanism and `retire`.
   Each list is a set of task ids, ordered by `reference/tasks.yaml` (ADR 0022).
   Each named transformation needs a task there with `trigger: capability_outcome`,
   and a readiness check that names the task and has its scope (ADR 0023).
   A transformation skill that doesn't exist
   yet is also listed under [What is not built yet](flow-planning.md#what-is-not-built-yet).
6. **Run `rp-schema check`:** `uv run --project tools/rp-schema rp-schema check`.
   It fails on a malformed entry, a suggestion mechanism that is not in `mechanisms`,
   or a `contracts` key that names an unknown capability or mechanism.

## Adding an inventory investigation

An inventory investigation `inventory-<name>.md` touches four files.
`tools/rp-schema/tests/test_task_check.py` needs no edit: it derives its list of inventories from the skills.

1. **Write the skill** `skills/investigation/inventory-<name>.md`.
2. **Add its task** to `reference/tasks.yaml`: copy an existing `inventory_*` task,
   place it after the other inventory tasks,
   and change its id to `inventory_<name>` and its executor skill to the new file.
3. **Add its readiness check** to `reference/readiness-checks.yaml`: copy an existing `inventory_*` check,
   and change its `id` and `task` to `inventory_<name>` and its `question` to name the new inventory.
4. **List the check** in `docs/data-readiness.md` after the other inventory checks.
5. **Run the checks:** `uv run --project tools/rp-schema pytest` and `uv run --project tools/rp-schema rp-schema check`.
