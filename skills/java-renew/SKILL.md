---
name: java-renew
description: Assess, plan, and implement Java and Spring Boot upgrades for one TLA repository at a time, with configurable Java, Spring Boot, and Gradle targets. Use for Java upgrades, failed migrations, or TLA Java renewals; standalone library migrations remain supported.
license: Apache-2.0
metadata:
  version: "1.2.0"
  runtime: "Optional helpers: Python 3.10+. Migration: project-appropriate JDKs and build tools."
---

# Java Renew

For a TLA request, read the [single-repository TLA workflow](references/tla-workflow-prefix.md) first.
It owns checkout preparation, configurable targets, the one post-assessment decision stage, prefix-based artifacts,
execution, and independent validation.
When delegated by `replatform-implementation`, use the ready domain plan, explicit implementation request,
and repository-state prerequisites provided by the parent.
Do not add a row-level authorization, hash-binding, or build execution approval stage.
Return Java validation evidence to the parent; keep Java branches and artifacts prefix-based, not run-ID based.
The standalone workflow below remains available for projects outside a TLA.

Deliver a working, reviewable migration with evidence of what ran and what remains unverified.
For standalone projects, the default destination is Java 25 with supported components
and remediation of known vulnerabilities at every severity, including unrated advisories.
Replace EOL components; upgrade compatible patches first and supported majors when needed.
Modern syntax and architecture changes are separate choices.
An assessment or plan request authorizes those deliverables, not implementation.

Use the host's skill discovery and permission controls.
Resolve `<skill>` in commands to this installed skill directory and `<project>` to the target project.
Client invocation syntax varies; a plain request to use the `java-renew` skill works
as a continuation instruction without assuming a particular client's UI.

## Establish the contract

Choose the requested stage: **assess → plan → execute → validate → summary**.
For standalone projects, read [phases and Markdown handoffs](references/phases.md) for stage inputs
and `.java-modernize/` outputs.
TLA stage inputs and paths are defined by the [single-repository TLA workflow](references/tla-workflow-prefix.md).
A whole migration request runs all five stages.
Each stage records blockers and a concrete next step.
An explicit assessment/plan request ends after that deliverable.
`summary` can be used at any time; report partial/blocked work honestly.
Execution completion is distinct from validation; report only what the evidence establishes.

1. Read repository instructions and build/deployment conventions.
   Identify the requested scope and preserve existing work.
   Work in an isolated checkout when useful; do not reset, stash, commit, publish, or deploy unrelated work.
2. Resolve defaults → project `.java-modernize.json` → explicit `--override` files in order → the user's explicit
   instructions for this use.
   Materialize user overrides in a temporary JSON layer so tooling and reports agree.
   Read [configuration](references/configuration.md) for precedence, pinning, and waivers.
   Never silently relax a failing gate.
   Existing authorization is sufficient for ordinary implementation; a plan is not an additional approval ceremony.
   Keep application version targets in `<project>/.java-modernize.json`: Java target/release,
   `dependency_pins` for BOMs/artifacts, and extensible `resource_targets` for tools, JDK roles, plugins and images.
   Start from [the project policy template](assets/project-policy.example.json).
3. Distinguish **build launcher JDK**, **compiler JDK**, **source/API/bytecode release**, **test JVM**,
   and **deployment JVM**, per module.
   Defaults need not match library consumer constraints.
   Record vendor, patch, OS, architecture, application server, licensing/support requirements, and deployment model.

## Discover before selecting versions

For standalone projects, run the bundled read-only helpers using their actual installed path.
TLA work uses the artifact paths and policy layer in the TLA workflow instead:

```bash
uv run --no-project --python 3.12 python <skill>/scripts/modernize.py config --root <project>
uv run --no-project --python 3.12 python <skill>/scripts/modernize.py inventory --root <project>
```

Inventory fingerprints all scoped files and applies bounded lexical triage to recognized text: comments can match;
no matches is not a clean bill of health.
Read its warnings.
It does not execute builds, resolve dependency graphs, evaluate Gradle, or inspect binary/shaded artifacts.
Follow imports, parents, modules, included builds, profiles, catalogs, lockfiles, generated code, CI jobs,
startup scripts, images, agents, and vendor deployment configuration.
Inspect relevant excluded/generated trees separately when they affect the artifact.

Capture a baseline on the existing JDK: actual test counts, startup and critical workflows,
resolved runtime dependencies, serialized/API/database contracts, resource limits, and performance.
Preserve existing failures with logs.
If a JDK, private dependency, database, or environment is unavailable, state the blocker and continue independent work;
do not manufacture a successful baseline.
For an approved host-native build path and comparable machine-readable CI results,
follow [host validation evidence](references/host-validation.md),
including its test-discovery repair when source tests are absent from JUnit XML or mix JUnit engines,
and its publication-path check when CI packages or publishes the application.
Preflight establishes the toolchain, then actual CI build/test/dependency runs supply retained reports;
missing or zero-test results block the comparison.

## Choose and implement a compatible route

- Read [JDK migration](references/jdk-migration.md) for version boundaries and runtime hazards.
  Choose direct migration if supported;
  use 11/17/21 checkpoints where they isolate a failure or enable a tool/framework bridge.
  Intermediate releases are checkpoints, not automatically approved production destinations.
- Read [dependency decisions](references/dependencies.md) for the detected stack.
  Verify exact versions against current **versioned primary documentation**
  and the organization's support/security policy.
  Record source URLs, access date, resolved coordinates, BOM owner, Java range, and rationale.
  A version being downloadable or compiling is insufficient evidence of vendor support.
- NT has Spring Enterprise support for eligible Spring projects, including Spring Boot
  ([Spring Boot Enterprise releases](https://enterprise.spring.io/projects/spring-boot)).
  Nexus contains versions that our enterprise contract covers and versions it does not.
  Finding a version in Nexus only means we can download it.
  Before relying on enterprise support, check that our contract covers the product and version.
  If public support has ended, also check the enterprise support end date and whether patches are available.
- For Spring Enterprise availability or pinned Gradle versions,
  use `<skill>/scripts/check-spring-enterprise-version.py --help`.
  Its `-g` mode queries the private Spring Enterprise repository by default;
  `--public` sends pinned coordinates to public repositories and requires authorization.
  Treat missing metadata as a blocker, not proof that a dependency is current.
- Apply [remediation policy](references/remediation.md) across direct/transitive runtime/test dependencies,
  build tooling, processors, agents and project-owned deployment images.
  Assess/plan record findings and proposed fixes; execute implements them by default,
  including necessary major/API changes.
  Honor pins, preservation/scope overrides and target Java; conflicting,
  unavailable or unverified fixes remain blockers.
  Do not stop at reporting a fixable in-scope finding.
  Validate fixes with clean tests and a rescan of final resolved inputs.
- Read [builds and recipes](references/build-and-recipes.md) for toolchain setup and transformations.
  Upgrade the wrapper/plugins on a JVM they can run on;
  separate launcher and compiler JDKs where the compatibility intersection requires it.
  Prefer the existing BOM/platform over individual version overrides.
- Apply small coherent changes: build/toolchain → compatible dependencies → source/API fixes → packaging/CI/runtime.
  Regenerate owned generated sources.
  Inspect semantic diffs after each recipe batch.
  Use AST/type-aware changes for API migrations; do not globally substitute `javax` or dependency versions.
- Check recipe licenses and inspect the **pinned release's expanded recipe list**.
  A composite can change security checks, language level, frameworks, and Kotlin.
  Select compatible subrecipes or direct edits when its behavior or license does not fit this use.
  No external recipe service or paid product is required.
- Keep compatibility flags specific and temporary with owner, reason, ticket, expiry, and removal test.
  Do not solve migration failures by weakening TLS, deleting sandbox checks, disabling tests,
  or hiding compiler/test failures.

## Validate the result

Read [verification and rollout](references/verification-and-rollout.md).
For offline dependency scans of a resolved lockfile/SBOM or prebuilt image,
see `<skill>/scripts/docker-osv-scanner.sh --help` and its package-coverage limits in
[the OSV check](references/verification-and-rollout.md#optional-osv-dependency-check).
Build and test with the actual target runtime, final packaging, and production-relevant agents.
Verify test discovery, behavioral contracts, security, and performance;
include all affected modules and supported profiles.
When a JDK changes or internal/for-removal API usage is suspected,
run the target JDK's `jdeps --jdk-internals` and `jdeprscan`
as described in [JDK migration](references/jdk-migration.md); retain findings and tool limits.
Do not require Java 25 bytecode from a library that explicitly retains an older consumer baseline.

For standalone projects, store local reports under the project's `.java-modernize/` directory.
TLA reports and logs belong under `discovery-data/<tla>/repositories/<repository>/`.
Never commit secrets.
Before sharing evidence, use the read-only scan
or a separate redacted review export in
[host validation evidence](references/host-validation.md#private-evidence-review); retain approval-bound originals and
review the export for missed secrets.
For TLA projects, follow validation in
[the prefix workflow](references/tla-workflow-prefix.md#plan-execute-validate-summarize).
For standalone projects, after the final source/config changes, generate an evidence manifest:

```bash
uv run --no-project --python 3.12 python <skill>/scripts/modernize.py evidence-template --root <project>
uv run --no-project --python 3.12 python <skill>/scripts/modernize.py gate --root <project> --evidence <manifest.json>
```

Fill it from real commands and artifact hashes; include the same overrides on all commands.
The gate checks required statuses, policy/project fingerprints, JDK claims, artifact integrity, and expiring waivers.
It does **not** execute tests, parse their truth, or certify production readiness.
Review the underlying reports; use trusted CI and organization approvals for release decisions.
Revalidate after changes; do not simply replace fingerprints to make stale evidence pass.

Conclude with changed behavior and files, selected JDK/dependency versions and sources,
baseline versus target test counts, actual command outcomes, unresolved risks, scoped exceptions,
and rollout/rollback steps.
Distinguish **assessed**, **planned**, **implemented but blocked**, **verified**, and **verified with waivers**.
Missing production checks remain explicit; compilation alone never means the migration is complete.
Publish/deploy only within the user's scope.
