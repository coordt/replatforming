# Description inventory

This inventory investigation writes `data/<tla>/evidence/inventory-description.md`.
It records inventory facts only and never chooses a target (ADR 0022).

If the document exists, only describe repositories that are not already in the document.

If possible, use the `cgc-cli` skill (`../cgc-cli/SKILL.md` in this repository) for easier discovery.

Title the document `<TLA> repository descriptions`

Cite findings in the format in [citations.md](citations.md).

Completion check:

1. Every in-scope repo has one section with type, runtime, framework, container readiness, probes, and summary.
2. Each section includes enough evidence to help downstream discovery resolve container-readiness unknowns such
   as stdout logging, graceful shutdown behavior,
   and obvious stateful filesystem use when those signals are visible in source.
   Configuration sourcing is covered by `inventory-configuration.md`.

`data/<tla>/tla_info.yaml` is the authoritative repository scope.
For each repository it lists, checked out under `workspace/`, describe it using this template

```markdown
## <repository name>

**Type:** <A classification of this repository, such as "App service", "Infrastructure", "Library", "Configuration". If uncertain, use "Unknown">

**Runtime:** <Java/Typescript/Python/etc. and the targeted version, if applicable>

**Framework:** <Spring Boot/Django/React/etc. and the targeted version, if applicable>

**Is container ready?:** <Is there a Dockerfile, if applicable?>

**Has probes?:** <Does the repo have liveness and readiness probe endpoints, if applicable?>

**Summary:** <A short description of the repositories use. Highlight anything that could impact deploying in the cloud, including libraries dedicated to running in PCF. Call out whether logs appear to go to stdout or files, whether shutdown/probe behavior is evident, and whether the app appears to rely on local filesystem state when any of those are visible in source.>

```
