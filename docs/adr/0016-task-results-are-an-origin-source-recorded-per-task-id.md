---
status: accepted
---

# Task results are an Origin source, recorded per task id

Amends ADR 0013.

Some target values exist only after a person or an agent completes work during the migration. Examples are the client ID Entra generates when an application is onboarded, and the endpoints of deployed infrastructure. ADR 0013 and the Lineage map spec said such evidence "is recorded in `current_state` and so becomes Direct". But `current_state` describes the legacy system. A value the migration produces is not a fact about the legacy system, and it is keyed by target environments, not current ones. So those fields stayed declared Gaps, for example `authorization.token_contract.by_environment.*`.

- **Task id and ticket.** A **task id** is a stable name for a unit of work, for example `entra_onboarding`. A **ticket** is one instance of it, with one ticket per environment when the task is environment-scoped. A ticket may be done by a human or an agent.
- **Decide before observe.** A value comes from a task result only when it cannot be known before the task runs, such as a generated ID or a deployed endpoint. A value that can be chosen in advance is a Decision or a Rule, and the task implements it and verifies it.
- **Only results that are Origins are recorded.** Most tasks finish with validation information showing they were done, and that stays on the ticket. A task id has a results file only when a target field takes its Origin from it.
- **One file per task id.** Results live in `task_results/<task_id>.yaml`, a versioned file type like `decisions/<id>.json`, keyed by environment when the task is environment-scoped. Each entry records the URL of the ticket that produced it. Each task id's result shape is a Pydantic model in `rp-schema` (ADR 0001).
- **Evidence first.** The ticket is closed with the required values. The agent watching it copies them, with the ticket link, to `evidence/tasks/<task_id>/<environment>.yaml`, and extraction writes the `task_results/` file, the same way `readiness.yaml` is generated from evidence.
- **The Origin kind is `task`.** It is written `{task: <task_id>.{environment}.<field>}`, or `{task: <task_id>.<field>}` for a TLA-scoped task. It joins the kinds in ADR 0013, and it replaces "evidence becomes Direct through `current_state`".
- **Not done yet is `pending_evidence`.** Until a task's result exists for an environment, the fields it sources are `pending_evidence` in that environment, the sentinel that already marks `flows` waiting for deployed evidence. Environments keep their keys, so a TLA onboarded in dev only reads as dev done and the rest pending, not as fields that don't apply.
- **A ticket does not go stale on its own results.** The fingerprints a ticket records exclude the fields sourced from its own task id. Otherwise completing the task would change a section the ticket read, and the done ticket would get a follow-up ticket each time.
- **Readiness stays the gate.** A readiness check whose work is a task passes when that task's result exists for the environment, as `infrastructure_endpoints` already passes when the deployed evidence exists. The check keeps `blocks` (superseded by ADR 0017: a check names its task and orders nothing).

## Applied to `authorization.token_contract.by_environment`

The token version is always 2.0, so `token_version` is removed from the `token_contract` decision and from the models. In a v2.0 access token `aud` is the API's client ID, and the App ID URI is left at its default.

- `tenant` is an organization constant per environment: `{rule: entra-tenants.yaml#{environment}.tenant}`.
- `audience` is the client ID of the app registration: `{task: entra_onboarding.{environment}.client_id}`.
- `issuer` is Derived from `tenant` as `https://login.microsoftonline.com/{tenant}/v2.0`.

## Considered Options

- **Record task results in `current_state` (ADR 0013 as written):** rejected. `current_state` would mix the legacy system with migration output, keyed by two sets of environment names.
- **A typed `detail` on the readiness check:** rejected. Readiness is a generic map of check id to status, so it would need one model per check, and deployed evidence would bloat a file whose job is status.
- **Model the raw `evidence/` files directly:** rejected. Evidence is raw and untouched by migrations (ADR 0010).
- **Key results by ticket:** rejected. Ticket numbers are per instance, and an Origin needs a stable address.
- **One `task_results.yaml` file:** rejected in favor of a directory. One file per task id gives one migration hop per file and a clean per-ticket diff, and parallel tasks do not write to the same file.
- **Avoid the fingerprint loop by forbidding a ticket from reading a section its results feed, or by making the follow-up ticket a no-op:** rejected. The first forces artificial ticket splits, and the second creates tickets that do nothing.

## Consequences

- `rp-schema check` accepts the `task` Origin kind and resolves it against the `task_results` models.
- ADR 0013 and `docs/specs/lineage-map-spec.md` stop saying that evidence becomes Direct through `current_state`. `current_state` describes only the legacy system.
- Deployed evidence moves onto this mechanism as `task_results/infrastructure_deployed.yaml`, in separate work.
- Removing `token_version` is a breaking change (ADR 0009) with a migration hop for the decision files.
