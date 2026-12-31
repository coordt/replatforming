---
name: replatform-capability-service-discovery
description: "Investigate client-side service discovery (Eureka client, Ribbon) across a TLA's repositories and write cited capability evidence without choosing the target design."
---

# Service discovery investigation

Produce `data/<tla>/evidence/capability-service-discovery.md`.
This is evidence for discovery, not an approved design and not a change to `tla_info.yaml`.
The capability is `service_discovery` in `reference/capabilities.yaml`; its `detects` lists the mechanisms to look for.
A Eureka **server** is a repository, covered by `will_migrate`, not this capability.

Read [capability-rules.md](capability-rules.md) first:
it settles the doubtful cases and the citation format for every capability investigation.

## Inputs and scope

1. Read `data/<tla>/tla_info.yaml` for the application, infrastructure and isolation-zone repositories.
   Resolve each to a local checkout and report missing checkouts.
2. Read existing evidence for the TLA, especially `inventory-configuration.md`, and cite it.

`inventory-eol.md` also checks Ribbon and Eureka.
That inventory records their **lifecycle status**;
this capability investigation records them as **mechanisms** that feed the `capability_disposition` item.

## Evidence to collect

For each repository:

- **Eureka client** (`eureka_client`): `spring-cloud-starter-netflix-eureka-client`,
  `@EnableDiscoveryClient` or `@EnableEurekaClient`, `eureka.client.*` and `eureka.instance.*` configuration,
  and `DiscoveryClient` use in code.
- **Ribbon** (`ribbon`): `spring-cloud-starter-netflix-ribbon`, `@LoadBalanced` `RestTemplate` or `WebClient` beans,
  `<service>.ribbon.*` configuration, and Feign clients that resolve service ids through Ribbon.
- Every service id the code calls through discovery, and the file that calls it.
  These become `integrations` in planning.
- **Compare names.**
  List the name each repository registers under, per profile
  (`spring.application.name`, `eureka.instance.*`, the manifest application name),
  beside every service id a caller or gateway looks up.
  Report each lookup that matches no registered name as a conflict.
- Whether discovery is switched off in any profile (`eureka.client.enabled: false`) and which profile is deployed.

Record a dependency declared but never configured or used as `present` and `inactive`.
Keep source defaults separate from effective environment values.

## Write the report

Use these sections: `Scope and provenance`, one `## <repository>` section per listed repository, `Called service ids`,
`Unknowns and conflicts`.
Use a compact table per repository (`Client or bean`, `Service id`, `Configuration`, `Evidence`).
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
each from the `detects` of `service_discovery` in `reference/capabilities.yaml`, and at least one consumer `file`.
Any `unknown` fails the discovery phase gate (`docs/data-phase-gate.md`),
so name the missing artifact or owner under `Unknowns and conflicts`.
A mechanism not in `detects` is a catalog change first (`docs/adding-a-capability.md`).

```yaml
capability: service_discovery
repositories:
  repo-a: {applicability: present, activation: active, mechanisms: [eureka_client, ribbon], consumers: [{file: src/main/java/example/OrdersClient.java}]}
  repo-b: {applicability: absent}
```
