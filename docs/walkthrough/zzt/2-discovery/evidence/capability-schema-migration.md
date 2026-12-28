# ZZT schema migration findings

## Scope and provenance

First run, observed 2026-12-28.
Repository scope comes from `tla_info.yaml` [source:tla-artifact|path:data/zzt/tla_info.yaml|ref:application_repos|observed:2026-12-28].
Citation paths are relative to `workspace/`.

- All six application repositories are checked out.
- `apm9999999-zzt-infrastructure` and `apm9999999-zzt-isolation-zone` don't exist yet and were skipped
  [source:tla-artifact|path:data/zzt/evidence/inventory-repositories.md|ref:21|observed:2026-12-28].

**Result:** no repository contains Liquibase or Flyway.
A text and file-name search of every checkout, including build scripts and workflows, found no dependency, plugin,
configuration key, changelog or versioned migration file for either tool.
`capability-data-access.md` reached the same result for the two applications that use a database
[source:tla-artifact|path:data/zzt/evidence/capability-data-access.md|ref:68,272|observed:2026-12-28],
and `inventory-configuration.md` lists no key for either tool
[source:tla-artifact|path:data/zzt/evidence/inventory-configuration.md|ref:whole file|observed:2026-12-28].

This is source evidence only. No build was run, so transitive dependencies weren't resolved,
and no database or running application was inspected.

## apm9999999-zzt-api

None found in source.

The application uses Oracle through JPA, so a schema exists, but nothing found in this repository changes it:

- The declared dependencies include JPA and the Oracle driver, and neither migration tool [source:repo-file|path:apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:31-57|observed:2026-12-28].
- Hibernate schema generation is off: `ddl-auto` is `none` [source:repo-file|path:apm9999999-zzt-api/src/main/resources/bootstrap.yml|ref:15-16|observed:2026-12-28].
- The workflow assembles, tests, publishes and pushes the application, with no database step of its own [source:repo-file|path:apm9999999-zzt-api/.github/workflows/zzt-api.yml|ref:20-63|observed:2026-12-28].

The only DDL is one unversioned script for H2 [source:repo-file|path:apm9999999-zzt-api/src/main/resources/database/h2/schema.sql|ref:1-41|observed:2026-12-28].
It is under `src/main/resources`, but the only reference to it is in a test [source:repo-file|path:apm9999999-zzt-api/src/test/java/com/acme/zzt/ApplicationContextTest.java|ref:19-20|observed:2026-12-28].
It is a test fixture, not a migration, and doesn't count as a mechanism.

## apm9999999-zzt-eureka-server

None found in source. The repository has no database access (`capability-data-access.md`).

## apm9999999-zzt-facade-api

None found in source.

The application uses Oracle through JPA, so a schema exists, but nothing found in this repository changes it:

- The declared dependencies include JPA and the Oracle driver, and neither migration tool [source:repo-file|path:apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:23-50|observed:2026-12-28].
- Hibernate schema generation is off: `ddl-auto` is `none` [source:repo-file|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml|ref:16-17|observed:2026-12-28].
- The workflow builds here and deploys through a shared workflow, with no database step or input visible [source:repo-file|path:apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml|ref:27-90|observed:2026-12-28].

The only DDL is one unversioned script, labeled an H2 test fixture [source:repo-file|path:apm9999999-zzt-facade-api/src/main/resources/database/h2/test-schema.sql|ref:1-93|observed:2026-12-28].
It is under `src/main/resources`, but only the test configuration loads it [source:repo-file|path:apm9999999-zzt-facade-api/src/test/resources/application-test.properties|ref:4-5|observed:2026-12-28].

## apm9999999-zzt-restapi-client

None found in source. The repository only fetches and deploys an external client
[source:repo-file|path:apm9999999-zzt-restapi-client/gradlebuild/dependencies.gradle|ref:1-4|observed:2026-12-28].
That artifact's contents weren't inspected.

## apm9999999-zzt-ui

None found in source. The repository has no database access (`capability-data-access.md`).

## apm9999999-zzt-zuul-server

None found in source. The repository has no database access (`capability-data-access.md`).

## Unknowns and conflicts

No conflicts. None of these unknowns changes an `absent` entry below, which describes the repositories' source.

| Unknown | Why it matters | Missing artifact or owner |
| --- | --- | --- |
| How the production Oracle schema is changed | Two applications depend on schema `ZZTDBO`, and no change process was found in the repositories. | Production DDL and the change process; database administrator, or the application owner to name one |
| Contents of the private libraries, including `acme-db-util`, and of the external REST client | A library could bring in a migration tool transitively. No configuration or migration files here suggest it. | Resolved runtime dependency reports for the API and facade, and the client artifact; application team |
| Steps inside the shared deployment workflows and actions | They are defined outside the six repositories, so a database step inside them wouldn't be visible here. | Source of the `acme-internal` workflows and actions; their owning team |

## Evidence block

```yaml
capability: schema_migration
repositories:
  apm9999999-zzt-api: {applicability: absent}
  apm9999999-zzt-eureka-server: {applicability: absent}
  apm9999999-zzt-facade-api: {applicability: absent}
  apm9999999-zzt-restapi-client: {applicability: absent}
  apm9999999-zzt-ui: {applicability: absent}
  apm9999999-zzt-zuul-server: {applicability: absent}
```
