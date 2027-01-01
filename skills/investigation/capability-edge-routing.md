---
name: replatform-capability-edge-routing
description: "Investigate edge routing (Zuul 1 gateways, PCF route services) across a TLA's repositories and write cited capability evidence without choosing the target design."
---

# Edge routing investigation

Produce `data/<tla>/evidence/capability-edge-routing.md`.
This is evidence for discovery, not an approved routing design and not a change to `tla_info.yaml`.
The capability is `edge_routing` in `reference/capabilities.yaml`; its `detects` lists the mechanisms to look for.

Read [capability-rules.md](capability-rules.md) first:
it settles the doubtful cases and the citation format for every capability investigation.

## Inputs and scope

1. Read `data/<tla>/tla_info.yaml` for the application, infrastructure and isolation-zone repositories.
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
- **Services exposed automatically.**
  Zuul adds a route for every registered service unless `ignoredServices` says otherwise.
  Record the setting, and each service that is exposed only this way.
- **Known callers of each route**, with the path they use, from the TLA's repositories and existing evidence.
  Report a caller that no route matches.
  Each inbound route becomes an `integrations` record with `direction: inbound`: its `counterparty` is the caller
  (the repository name when it is one of the TLA's own),
  and its first repository is the target (`../../docs/data-current-state.md#integrations`).
  Say which callers are the TLA's own repositories or users: their records get `own_route: true`,
  and calls from another TLA don't.
- **The gateway's access logs.**
  Request one full month of them from the gateway's owner, and record who was asked.
  Missing logs are recorded as usage "not known".
  They don't block discovery.

Record a dependency declared but never configured or used as `present` and `inactive`.
Keep source defaults separate from effective environment values.

## Write the report

Use these sections: `Scope and provenance`, one `## <repository>` section per listed repository, `Routes and filters`,
`Callers`, `Unknowns and conflicts`.
Use a compact table per repository (`Route or filter`, `Behavior`, `Configuration`, `Evidence`).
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
each from the `detects` of `edge_routing` in `reference/capabilities.yaml`, and at least one consumer `file`.
Any `unknown` fails the discovery phase gate (`docs/data-phase-gate.md`),
so name the missing artifact or owner under `Unknowns and conflicts`.
A mechanism not in `detects` is a catalog change first (`docs/adding-a-capability.md`).

A `present` and `active` entry also lists in `behaviors` each thing the gateway does that its replacements may not,
with a `name` and the `decision` that settles it: `security` for browser and sign-in protections,
`edge_routing` for the rest.

```yaml
capability: edge_routing
repositories:
  repo-a: {applicability: present, activation: active, mechanisms: [zuul], consumers: [{file: src/main/java/example/GatewayApplication.java}], behaviors: [{name: Removes cookies from requests and responses, decision: edge_routing}]}
  repo-b: {applicability: absent}
```
