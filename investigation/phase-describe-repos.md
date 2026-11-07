# Describe the repositories

The result of this phase is a Markdown file called `repository-description.md` that is stored in `discovery-data/<tla>/`.

If the document exists, only describe repositories that are not already in the document.

If possible, use the `cgc-cli` skill for easier discovery.

Title the document `<TLA> repository descriptions`

Completion check:

1. Every in-scope repo has one section with type, runtime, framework, container readiness, probes, and summary.
2. Each section includes enough evidence to help downstream discovery resolve container-readiness unknowns such as stdout logging, graceful shutdown behavior, and obvious stateful filesystem use when those signals are visible in source. Configuration sourcing is covered by `phase-configuration-inventory.md`.
3. Each repo section ends with a `Downstream field resolution checklist` table for the repository-backed readiness fields.

For each repository in the workspace, describe it using this template

```markdown
## <repository name>

**Type:** <A classification of this repository, such as "App service", "Infrastructure", "Library", "Configuration". If uncertain, use "Unknown">

**Runtime:** <Java/Typescript/Python/etc. and the targeted version, if applicable>

**Framework:** <Spring Boot/Django/React/etc. and the targeted version, if applicable>

**Is container ready?:** <Is there a Dockerfile, if applicable?>

**Has probes?:** <Does the repo have liveness and readiness probe endpoints, if applicable?>

**Summary:** <A short description of the repositories use. Highlight anything that could impact deploying in the cloud, including libraries dedicated to running in PCF. Call out whether logs appear to go to stdout or files, whether shutdown/probe behavior is evident, and whether the app appears to rely on local filesystem state when any of those are visible in source.>

### Downstream field resolution checklist

| Field | Suggested value | Evidence summary | Primary source | Next step if unresolved |
| --- | --- | --- | --- | --- |
| `container_readiness.services[].dockerfile` | `<yes/no/not-sure>` | <short evidence summary> | <repo file/path> | <artifact or owner if still `not-sure`> |
| `container_readiness.checklist.stateless` | `<yes/no/not-sure>` | <short evidence summary> | <repo file/path> | <artifact or owner if still `not-sure`> |
| `container_readiness.checklist.stdout_logging` | `<yes/no/not-sure>` | <short evidence summary> | <repo file/path> | <artifact or owner if still `not-sure`> |
| `container_readiness.checklist.graceful_sigterm` | `<yes/no/not-sure>` | <short evidence summary> | <repo file/path> | <artifact or owner if still `not-sure`> |
| `container_readiness.checklist.probes_defined` | `<yes/no/not-sure>` | <short evidence summary> | <repo file/path> | <artifact or owner if still `not-sure`> |

```
