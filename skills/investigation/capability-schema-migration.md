---
name: replatform-capability-schema-migration
description: "Investigate database schema migration tooling (Liquibase, Flyway) across a TLA's repositories and write cited capability evidence without choosing the target design."
---

# Schema migration investigation

Produce `data/<tla>/evidence/capability-schema-migration.md`.
This is evidence for discovery, not an approved design and not a change to `tla_info.yaml`.
The capability is `schema_migration` in `reference/capabilities.yaml`; its `detects` lists the mechanisms to look for.

Read [capability-rules.md](capability-rules.md) first:
it settles the doubtful cases and the citation format for every capability investigation.

## Inputs and scope

1. Read `data/<tla>/tla_info.yaml` for the application, infrastructure and isolation-zone repositories.
   Resolve each to a local checkout and report missing checkouts.
2. Read existing evidence for the TLA, especially `inventory-configuration.md`, and cite it.

`data_storage[].schema_migration` records the same fact as an inventory field.
This investigation records it as a **mechanism** that feeds the `capability_disposition` item;
it does not change that field.
Changing the schema tooling belongs to the `data_store_schema` task (`../../docs/flow-planning.md`).

Migrations run outside the repository
(DBA scripts, another team's tooling) are an external evidence source not a finding of this capability.
Do not record them here; name them under `Unknowns and conflicts` if they affect a conclusion.

## Evidence to collect

For each repository:

- **Liquibase** (`liquibase`): `liquibase-core`, `liquibase-maven-plugin` or the Gradle plugin,
  `spring.liquibase.*` configuration, and changelog files (`db/changelog/**`).
- **Flyway** (`flyway`): `flyway-core`, `flyway-maven-plugin` or the Gradle plugin, `spring.flyway.*` configuration,
  and migration files (`db/migration/V*__*.sql`).
- **Per repository, record the tool and who runs it:** the application at startup
  (the dependency is on the runtime classpath and auto-run is not disabled),
  or a build step in the repository (a Maven or Gradle plugin goal, a pipeline script).
- The database each migration targets and the migration count.
- Auto-run disabled (`spring.liquibase.enabled=false`, `spring.flyway.enabled=false`) with no other runner:
  `present` and `inactive`.

Keep source defaults separate from effective environment values.

## Write the report

Use these sections: `Scope and provenance`, one `## <repository>` section per listed repository,
`Unknowns and conflicts`.
Use a compact table per repository (`Tool`, `Run by`, `Database`, `Migrations`, `Evidence`).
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
each from the `detects` of `schema_migration` in `reference/capabilities.yaml`, and at least one consumer `file`.
Any `unknown` fails the discovery phase gate (`docs/data-phase-gate.md`),
so name the missing artifact or owner under `Unknowns and conflicts`.
A mechanism not in `detects` is a catalog change first (`docs/adding-a-capability.md`).

```yaml
capability: schema_migration
repositories:
  repo-a: {applicability: present, activation: active, mechanisms: [flyway], consumers: [{file: src/main/resources/db/migration/V1__init.sql}]}
  repo-b: {applicability: absent}
```
