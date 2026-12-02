---
name: replatform-capability-resilience
description: "Investigate call resilience (Hystrix circuit breakers, timeouts and fallbacks) across a TLA's repositories and write cited capability evidence without choosing the target design."
---

# Resilience investigation

Produce `data/<tla>/evidence/capability-resilience.md`.
This is evidence for discovery, not an approved design and not a change to `tla_info.yaml`.
The capability is `resilience` in `reference/capabilities.yaml`; its `detects` lists the mechanisms to look for.

## Inputs and scope

1. Read `data/<tla>/tla_info.yaml` for the application, infrastructure and isolation-zone repositories.
   Skip a repository that doesn't exist yet.
   Resolve each to a local checkout and report missing checkouts.
2. Read existing evidence for the TLA, especially `inventory-configuration.md`, and cite it.

`inventory-eol.md` also checks Hystrix.
That inventory records its **lifecycle status**;
this capability investigation records it as a **mechanism** that feeds the `capability_disposition` item.

## Evidence to collect

For each repository:

- **Hystrix** (`hystrix`): `spring-cloud-starter-netflix-hystrix` or `hystrix-core`,
  `@EnableCircuitBreaker` or `@EnableHystrix`, `@HystrixCommand` methods and their `fallbackMethod`,
  `HystrixCommand` subclasses, Feign clients with `feign.hystrix.enabled`,
  and `hystrix.command.*` and `hystrix.threadpool.*` configuration.
- For each protected call: the dependency it calls, its timeout, circuit-breaker thresholds,
  thread-pool or semaphore isolation, and what the fallback returns.
  A target mechanism must keep this behavior.
- Hystrix dashboard or Turbine dependencies and the `hystrix.stream` actuator endpoint.
- Tests that exercise fallbacks or open circuits.

Record a dependency declared but never configured or used as `present` and `inactive`.
Keep source defaults separate from effective environment values.

## Write the report

Use these sections: `Scope and provenance`, one `## <repository>` section per listed repository,
`Unknowns and conflicts`.
Use a compact table per repository (`Protected call`, `Dependency`, `Timeout and thresholds`, `Fallback`, `Evidence`).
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
each from the `detects` of `resilience` in `reference/capabilities.yaml`, and at least one consumer `file`.
Any `unknown` fails the discovery phase gate (`docs/data-phase-gate.md`),
so name the missing artifact or owner under `Unknowns and conflicts`.
A mechanism not in `detects` is a catalog change first (`docs/adding-a-capability.md`).

```yaml
capability: resilience
repositories:
  repo-a: {applicability: present, activation: active, mechanisms: [hystrix], consumers: [{file: src/main/java/example/OrdersClient.java}]}
  repo-b: {applicability: absent}
```
