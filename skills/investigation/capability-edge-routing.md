---
name: replatform-capability-edge-routing
description: "Investigate edge routing (Zuul 1 gateways, PCF route services) across a TLA's repositories and write cited capability evidence without choosing the target design."
---

# Edge routing investigation

Produce `data/<tla>/evidence/capability-edge-routing.md`.
This is evidence for discovery, not an approved routing design and not a change to `tla_info.yaml`.
The capability is `edge_routing` in `reference/capabilities.yaml`; its `detects` lists the mechanisms to look for.

## Inputs and scope

1. Read `data/<tla>/tla_info.yaml` for the application, infrastructure and isolation-zone repositories.
   Skip a repository that doesn't exist yet.
   Resolve each to a local checkout and report missing checkouts.
2. Read existing evidence for the TLA, especially `inventory-configuration.md` and the PCF manifests, and cite it.

## Evidence to collect

For each repository:

- **Zuul 1** (`zuul`): `spring-cloud-starter-netflix-zuul` or `@EnableZuulProxy`, `zuul.routes.*` configuration,
  custom `ZuulFilter` classes and their filter types, and the downstream services each route reaches.
- **PCF route services** (`pcf_route_service`): route-service bindings in manifests or `cf bind-route-service` scripts,
  and code that reads the `X-CF-Forwarded-Url`, `X-CF-Proxy-Signature` or `X-CF-Proxy-Metadata` headers.
- Behavior that a target must keep: path rewrites, header changes, authentication done at the edge, rate limits,
  timeouts and retries.
  Name the file for each.
- Tests that exercise the routes or filters.

Record a dependency declared but never configured or used as `present` and `inactive`.
Keep source defaults separate from effective environment values.

## Write the report

Use these sections: `Scope and provenance`, one `## <repository>` section per listed repository, `Routes and filters`,
`Unknowns and conflicts`.
Use a compact table per repository (`Route or filter`, `Behavior`, `Configuration`, `Evidence`).
Say `none found in source` for a repository with nothing.
Cite each finding once with the normalized citation format in [capability-security.md](capability-security.md).

On rerun, refresh affected repositories, preserve unrelated findings,
and flag conflicts rather than overwriting either side.

## Evidence block

End the report with this fenced YAML block.
It alone governs whether the capability is listed in `current_state` (`../../docs/flow-discovery.md`).
List every in-scope repository.
`applicability` is `present`, `absent` or `unknown`.
A `present` entry has `activation`: `active`, `inactive` or `unknown`.
A `present` and `active` entry lists its `mechanisms`,
each from the `detects` of `edge_routing` in `reference/capabilities.yaml`, and at least one consumer `file`.
Any `unknown` fails the discovery phase gate (`docs/data-phase-gate.md`),
so name the missing artifact or owner under `Unknowns and conflicts`.
A mechanism not in `detects` is a catalog change first (`docs/adding-a-capability.md`).

```yaml
capability: edge_routing
repositories:
  repo-a: {applicability: present, activation: active, mechanisms: [zuul], consumers: [{file: src/main/java/example/GatewayApplication.java}]}
  repo-b: {applicability: absent}
```
