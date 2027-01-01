---
name: replatform-capability-health-reporting
description: "Investigate health reporting (Actuator, custom health endpoints, PCF port checks) across a TLA's repositories and write cited capability evidence without choosing the target design."
---

# Health reporting investigation

Produce `data/<tla>/evidence/capability-health-reporting.md`.
This is evidence for discovery, not an approved design and not a change to `tla_info.yaml`.
The capability is `health_reporting` in `reference/capabilities.yaml`; its `detects` lists the mechanisms to look for.

Read [capability-rules.md](capability-rules.md) first:
it settles the doubtful cases and the citation format for every capability investigation.

## Inputs and scope

1. Read `data/<tla>/tla_info.yaml` for the application, infrastructure and isolation-zone repositories.
   Resolve each to a local checkout and report missing checkouts.
2. Read existing evidence for the TLA, especially `inventory-configuration.md`, and cite it.

`runtime_behavior.{liveness,readiness,startup}_probe` and the `deployment` health checks record the same facts
as inventory fields.
This investigation records them as **mechanisms** that feed the `capability_disposition` item;
it does not change those fields.

## Evidence to collect

For each repository:

- **Actuator health** (`actuator_health`): `spring-boot-starter-actuator`, `management.endpoint.health.*`,
  `management.endpoints.web.exposure.include`, health groups
  (`liveness`, `readiness`), and custom `HealthIndicator` beans.
- **Custom health endpoint** (`custom_health_endpoint`): a hand-written route such as `/health`, `/healthz` or `/ping`,
  its handler, and what it checks.
- **PCF port check** (`pcf_port_check`): there is **no endpoint in code**.
  Take the evidence from the manifest and deployment health check, not from source files: `health-check-type: port`,
  or an absent `health-check-type` (the PCF default is `port`), in the application manifest
  (see `reference/pcf-manifest-reference.md`),
  and the `deployment.*.*[].health_check` and `readiness_health_check` values in existing deployment evidence.
  Cite the manifest or deployment evidence file as the consumer.
- **PCF HTTP check** (`pcf_http_check`): `health-check-type: http` in a manifest,
  with no Actuator or hand-written route in the repository that serves its path
  (`health-check-http-endpoint`, `/` by default), such as a static site or a library that serves the path.
  When Actuator or a hand-written route serves the path, record that mechanism instead,
  and cite the manifest as a consumer.
- For each mechanism: the path and port, whether it separates liveness, readiness and startup,
  and the dependencies it checks (database, broker, downstream services).
- Tests that exercise the health endpoints.

Record a mechanism declared but never exposed as `present` and `inactive`.
Keep source defaults separate from effective environment values.

## Write the report

Use these sections: `Scope and provenance`, one `## <repository>` section per listed repository,
`Unknowns and conflicts`.
Use a compact table per repository (`Probe`, `Mechanism`, `Path and port`, `Checks`, `Evidence`).
Say `none found in source` for a repository with nothing.
Cite each finding once in the format in [citations.md](citations.md).

On rerun, refresh affected repositories, preserve unrelated findings,
and flag conflicts rather than overwriting either side.

## Evidence block

End the report with this fenced YAML block.
It alone governs whether the capability is listed in `current_state` (`../../docs/flow-discovery.md`).
List every in-scope repository.
`applicability` is `present`, `absent` or `unknown`.
A `present` entry has `activation`: `active`, `inactive` or `unknown`.
A `present` and `active` entry lists its `mechanisms`,
each from the `detects` of `health_reporting` in `reference/capabilities.yaml`, and at least one consumer `file`.
Any `unknown` fails the discovery phase gate (`docs/data-phase-gate.md`),
so name the missing artifact or owner under `Unknowns and conflicts`.
A mechanism not in `detects` is a catalog change first (`docs/adding-a-capability.md`).

```yaml
capability: health_reporting
repositories:
  repo-a: {applicability: present, activation: active, mechanisms: [actuator_health], consumers: [{file: src/main/resources/application.yml}]}
  repo-b: {applicability: present, activation: active, mechanisms: [pcf_port_check], consumers: [{file: manifest.yml}]}
  repo-c: {applicability: absent}
```
