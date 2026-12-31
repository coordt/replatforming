---
name: replatform-capability-configuration-loading
description: "Investigate how a TLA's code loads configuration (Config Server client, VCAP_SERVICES, PCF user-provided services, Spring Cloud Connectors) and write cited capability evidence without choosing the target design."
---

# Configuration loading investigation

Produce `data/<tla>/evidence/capability-configuration-loading.md`.
This is evidence for discovery, not an approved design and not a change to `tla_info.yaml`.
The capability is `configuration_loading` in `reference/capabilities.yaml`;
its `detects` lists the mechanisms to look for.

This capability investigation records **how** code loads configuration.
The keys themselves are inventoried by `inventory-configuration.md` into
`data/<tla>/evidence/inventory-configuration.md`; read it and cite it rather than listing keys again.

Read [capability-rules.md](capability-rules.md) first:
it settles the doubtful cases and the citation format for every capability investigation.

## Inputs and scope

1. Read `data/<tla>/tla_info.yaml` for the application, infrastructure and isolation-zone repositories.
   Resolve each to a local checkout and report missing checkouts.
2. Read `data/<tla>/evidence/inventory-configuration.md` and the PCF manifests, and cite them.

## Evidence to collect

For each repository:

- **Config Server client** (`config_server_client`): `spring-cloud-starter-config` or `spring-cloud-config-client`,
  `spring.cloud.config.*` or `spring.config.import: configserver:` settings, bootstrap files, and `@RefreshScope` beans.
- **VCAP_SERVICES** (`vcap_services`): code or configuration that reads `VCAP_SERVICES` or `VCAP_APPLICATION`,
  including `vcap.services.*` property references.
- **PCF user-provided services** (`pcf_user_provided_service`):
  UPS bindings in manifests or scripts and the code that reads their credentials.
- **Spring Cloud Connectors** (`spring_cloud_connectors`):
  `spring-cloud-connectors` or `spring-cloud-cloudfoundry-connector` dependencies, `AbstractCloudConfig` subclasses,
  and `CloudFactory` use.
- **Conjur** (`conjur`): `secrets.yml` variable lists, a `SECRETS_FILE` setting, Conjur service bindings or SDK,
  and the properties that refer to a variable.
  Variables that no property or code refers to aren't wired up.
- The file that consumes each mechanism, and the profile it applies in.
  Never record a value.

Record a dependency declared but never configured or used as `present` and `inactive`.
Keep source defaults separate from effective environment values.

## Write the report

Use these sections: `Scope and provenance`, one `## <repository>` section per listed repository,
`Unknowns and conflicts`.
Use a compact table per repository (`Mechanism`, `How it is wired`, `Profiles`, `Evidence`).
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
each from the `detects` of `configuration_loading` in `reference/capabilities.yaml`, and at least one consumer `file`.
Any `unknown` fails the discovery phase gate (`docs/data-phase-gate.md`),
so name the missing artifact or owner under `Unknowns and conflicts`.
A mechanism not in `detects` is a catalog change first (`docs/adding-a-capability.md`).

```yaml
capability: configuration_loading
repositories:
  repo-a: {applicability: present, activation: active, mechanisms: [config_server_client, vcap_services], consumers: [{file: src/main/resources/bootstrap.yml}]}
  repo-b: {applicability: absent}
```
