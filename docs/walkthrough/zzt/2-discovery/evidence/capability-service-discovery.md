# ZZT service discovery findings

## Scope and provenance

First run, observed 2026-12-28, from static source only. Nothing was built or run, and no registry was queried.
Updated 2027-01-01 for `apm9999999-zzt-api` 1c5251d and `apm9999999-zzt-ui` 4609a90, which now call the facade differently.
Repository scope comes from `tla_info.yaml` [source:tla-artifact|path:data/zzt/tla_info.yaml|ref:application_repos|observed:2026-12-28].
Citation paths are relative to `workspace/`.

- All six application repositories are checked out and were searched, including build files, manifests and workflows.
- `apm9999999-zzt-infrastructure` and `apm9999999-zzt-isolation-zone` don't exist yet and were skipped
  [source:tla-artifact|path:data/zzt/evidence/inventory-repositories.md|ref:21|observed:2026-12-28].
- Values in checked-in files are source defaults. The effective environment values are unknown.
- Statements marked *framework inference* rest on the default behavior of Spring Cloud Netflix 2.1.
  They weren't tested or checked against the library source.

**Result:** the API, the facade and the Zuul gateway are active Eureka clients.
Only the gateway and the facade look up other services, and both use Ribbon to do it.
Both look for `zzt-api`, but the API registers under a different name in every checked-in configuration.

## apm9999999-zzt-api

A Eureka client that registers itself. Nothing in its source looks up another service.

| Client or bean | Service id | Configuration | Evidence |
| --- | --- | --- | --- |
| Eureka client, `@EnableDiscoveryClient` | None called | Starter 2.1.0.RELEASE | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/ZztApiApplication.java\|ref:12\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:33\|observed:2026-12-28] |
| Registration and registry fetch | Registers as `spring.application.name`, which is the PCF application name, or `apm9999999-zzt-api` outside PCF | Both on in the base file. The registry address comes from the `zzt-eureka-service` binding, with a fixed URL as fallback. The instance host is the first PCF route. | [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap.yml\|ref:8,18-28\|observed:2026-12-28] |
| Ribbon | None | No `@LoadBalanced`, `LoadBalancerClient`, `DiscoveryClient`, Feign or `ribbon.*` setting | none found in source |

- The nine other HTTP clients that take an `OAuth2RestTemplate` and a `zzt.api.endpoint.*` setting use full URLs with DNS host names,
  not service ids; for example [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/clients/LedgerClient.java|ref:13-21|observed:2026-12-28].
  The scheduler client also uses a URL [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/clients/SchedulerClient.java|ref:18|observed:2026-12-28].
- The facade client calls the facade by URL, `https://zzt-facade-api.apps.acme.example`, not by service id
  [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/clients/FacadeClient.java|ref:L16-L33|observed:2027-01-01].
- **Profiles:** `local` turns registration and fetching off, but not the client itself
  [source:repo-file|path:apm9999999-zzt-api/src/main/resources/bootstrap-local.yml|ref:41-48|observed:2026-12-28].
  The context test does the same [source:repo-file|path:apm9999999-zzt-api/src/test/java/com/acme/zzt/ApplicationContextTest.java|ref:14-17|observed:2026-12-28].
  `system`, `uat` and `prod` don't override the base file, so discovery stays on.
  Their manifests select the matching profile and bind `zzt-eureka-service`;
  for example [source:repo-file|path:apm9999999-zzt-api/manifest-prod.yml|ref:9-13|observed:2026-12-28].
  Whether the `system` push uses its manifest is unknown (`inventory-deployment.md`, `Conflicts`),
  but the base file has discovery on without any profile.

## apm9999999-zzt-eureka-server

No service discovery client use. This repository is the registry itself, so `will_migrate` covers it, not this capability.

| Client or bean | Service id | Configuration | Evidence |
| --- | --- | --- | --- |
| Client side of the server | None called | Registration and fetching are both off, in the base and `cloud` documents | [source:repo-file\|path:apm9999999-zzt-eureka-server/src/main/resources/application.yml\|ref:8-16,33-41\|observed:2026-12-28] |

`inventory-description.md` notes that uat and prod ask for 2 and 3 instances with no visible replication between them,
so instances may hold different registrations
[source:tla-artifact|path:data/zzt/evidence/inventory-description.md|ref:apm9999999-zzt-eureka-server|observed:2026-12-28].

## apm9999999-zzt-facade-api

A Eureka client that registers itself and has one lookup, of `zzt-api`. No production entry point reaches that lookup.

| Client or bean | Service id | Configuration | Evidence |
| --- | --- | --- | --- |
| Eureka client, `@EnableDiscoveryClient` | Registers as `zzt-facade-api` | Starter 2.1.0.RELEASE. Registration and fetching aren't set, so both are on (*framework inference*). The registry address comes from the `zzt-registry` binding, with a fixed URL as fallback. | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/ZztFacadeApplication.java\|ref:9\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:27\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml\|ref:8,38-43\|observed:2026-12-28] |
| `UriUtil`, through `LoadBalancerClient.choose` (Ribbon) | The id its caller passes | If no instance is found, it returns the fallback URL it was given. Ribbon isn't declared; it arrives with the Eureka starter (*framework inference*). | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/utils/UriUtil.java\|ref:11-20\|observed:2026-12-28] |
| `PeerApiClient`, the only user of `UriUtil` | `zzt-api` | `zzt.api.endpoint.peer.service-id`, and `backendEndpoint.fallbackUrl` set to `https://zzt-api.apps.acme.example` | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/clients/PeerApiClient.java\|ref:17-34\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml\|ref:73-81\|observed:2026-12-28] |

- **The lookup has no entry point.** Only `PeerService` calls `PeerApiClient`
  [source:repo-file|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/service/PeerService.java|ref:7-18|observed:2026-12-28],
  and only a test calls `PeerService`. No controller uses it.
  The beans are still created at startup, and `UriUtil` needs a `LoadBalancerClient` bean,
  so removing the library without changing this code would stop the application from starting.
  Ribbon is listed in the evidence block for that reason.
- The scheduler client uses a configured URL, not a service id
  [source:repo-file|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/clients/SchedulerClient.java|ref:15-16|observed:2026-12-28].
- **Profiles:** `eureka.client.enabled` is `false` in `local`
  [source:repo-file|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-local.yml|ref:52-56|observed:2026-12-28]
  and in the test configuration
  [source:repo-file|path:apm9999999-zzt-facade-api/src/test/resources/application-test.properties|ref:9|observed:2026-12-28].
  `system`, `uat` and `prod` don't override the base file, so discovery stays on.
  The workflow pushes the three manifests that select those profiles
  [source:repo-file|path:apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml|ref:67,77,87|observed:2026-12-28].
- **Tests:** one test covers the fallback, with a mocked `LoadBalancerClient`
  [source:repo-file|path:apm9999999-zzt-facade-api/src/test/java/com/acme/zzt/utils/UriUtilTest.java|ref:12-20|observed:2026-12-28].
  None covers a successful lookup.

## apm9999999-zzt-restapi-client

None found in source.

The repository only deploys an external JAR, whose content wasn't available.
Neither its deployment configuration nor its README names a registry: every profile binds only
`acme-client-service` and `acme-observability`
[source:repo-file|path:apm9999999-zzt-restapi-client/gradlebuild/config.groovy|ref:2-18|observed:2026-12-28].

## apm9999999-zzt-ui

None found in source.

The browser calls paths on its own origin
[source:repo-file|path:workspace/apm9999999-zzt-ui/src/api/apiEndpoints.js|ref:1-15|observed:2027-01-01].
It uses no registry, but its path prefixes may depend on discovery inside the gateway; see `Called service ids`.

## apm9999999-zzt-zuul-server

A Eureka client that registers itself and resolves two routes through Ribbon.

| Client or bean | Service id | Configuration | Evidence |
| --- | --- | --- | --- |
| Eureka client | Registers as `zzt-zuul-server` | Starter with no version of its own. There is no `@EnableDiscoveryClient`; the starter is enough (*framework inference*). Registration and fetching are on. The registry address comes from the `zzt-eureka-service` binding, with a localhost fallback. | [source:repo-file\|path:apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle\|ref:5\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:6,13-22\|observed:2026-12-28] |
| Zuul route `api`, through Ribbon | `zzt-api` | `/api/**` | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:30-32\|observed:2026-12-28] |
| Zuul route `facade`, through Ribbon | `zzt-facade-api` | `/facade/**` | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:33-35\|observed:2026-12-28] |
| Ribbon settings, all clients | All | Connect timeout 5000 ms, read timeout 30000 ms, eager loading on. No client is named for eager loading, so that flag probably has no effect (*framework inference*). | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:40-44\|observed:2026-12-28] |

- The `ui` route uses a fixed URL, not discovery
  [source:repo-file|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml|ref:36-38|observed:2026-12-28].
- `@EnableZuulProxy` turns on the proxy that resolves the routes' service ids
  [source:repo-file|path:apm9999999-zzt-zuul-server/src/main/java/com/acme/zzt/Application.java|ref:8|observed:2026-12-28].
- **Profiles:** `local` replaces both service ids with localhost URLs and turns registration and fetching off
  [source:repo-file|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap-local.yml|ref:1-11,28-30|observed:2026-12-28].
  `test` repeats the two service ids
  [source:repo-file|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap-test.yml|ref:1-8|observed:2026-12-28].
  `cloud`, `system`, `uat` and `prod` don't change discovery, so it stays on.
  The Gradle deployment sets `cloud,<environment>` and the manifest sets `cloud`; both leave discovery on
  [source:repo-file|path:apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle|ref:37|observed:2026-12-28]
  [source:repo-file|path:apm9999999-zzt-zuul-server/manifest.yml|ref:14|observed:2026-12-28].
- The repository has no tests.

## Called service ids

| Service id | Called by | File | Used today |
| --- | --- | --- | --- |
| `zzt-api` | Gateway, route `/api/**` | `apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml` | Unknown; see U1 and U4 |
| `zzt-api` | Facade, widget lookup | `apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/clients/PeerApiClient.java` | No production caller found in source |
| `zzt-facade-api` | Gateway, route `/facade/**` | `apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml` | Unknown; see U3 and U4 |

Both ids name ZZT's own services. No other service id is configured or passed to a lookup in source.
The API calls the facade by URL, so it needs no lookup.

**Possible implicit routes.** *Framework inference:* a Zuul proxy also adds a route `/<service id>/**` for every service
in the registry, unless `zuul.ignored-services` excludes it. That setting isn't in this repository.
The UI calls `/zzt-api/...`, which matches no declared route.
If the UI's requests reach this gateway unchanged, that prefix could work only through an implicit route,
and only if something registers as `zzt-api`.
Nothing in source shows that the UI's requests reach this gateway.

## Unknowns and conflicts

### Conflict: the API's registered name

The gateway and the facade look for `zzt-api`.
The API registers under its PCF application name, and the declared names are `apm9999999-zzt-api`
and `apm9999999-zzt-api-<environment>`
[source:repo-file|path:apm9999999-zzt-api/gradlebuild/deployment.gradle|ref:8|observed:2026-12-28]
[source:repo-file|path:apm9999999-zzt-api/manifest-prod.yml|ref:3|observed:2026-12-28].
No checked-in setting makes them match.
`inventory-description.md` reports the same mismatch.

*Framework inference,* if no external setting changes the name:

- The gateway's `/api/**` route finds no instance and fails.
- The facade's lookup would always use the fallback URL.

### Conflict: the registry binding

The API and the gateway bind `zzt-eureka-service`; the facade binds `zzt-registry`.
`inventory-deployment.md` records the same difference
[source:tla-artifact|path:data/zzt/evidence/inventory-deployment.md|ref:Unknowns and conflicts|observed:2026-12-28].
The three fallback addresses also differ, and none is a host name that the registry's own deployment declares
[source:repo-file|path:apm9999999-zzt-eureka-server/gradlebuild/config.groovy|ref:8,18,28|observed:2026-12-28].
If these are two separate registries, the gateway can't find the facade.

### Unknowns

None of these changes an entry in the evidence block, which describes what source and the profiles named for deployment enable.

| ID | Unknown | Missing artifact or owner |
| --- | --- | --- |
| U1 | Which names and addresses are registered in each environment, and whether `zzt-api` is one of them | The registry's application list per environment; application team |
| U2 | Whether `zzt-eureka-service` and `zzt-registry` point to the same registry | The `uri` host in both bound services, per PCF space, without credentials; application team |
| U3 | Whether registered addresses are reachable. The API and the gateway register a PCF route host, probably with port 8080. The facade sets no host, so it probably registers its container's own (*framework inference*). | The same application list, with host and port; PCF platform team |
| U4 | Whether the gateway carries traffic, on declared or implicit routes, and what routes the UI's paths | Gateway access logs and the PCF route list; application team |
| U5 | Whether internal libraries add discovery behavior, such as a load-balanced `acmePropagationOAuthRestTemplate` or an instance name override | Source of `acme-appsec-client-oauth2` 1.0.1, `acme-appsec-pcf` 6.2.0 and `acme-edge-starter` 1.0.7; library owner |
| U6 | Whether the gateway's `zzt-config-service` binding supplies settings that replace these | Config Server repository, if one is in use; application team |
| U7 | Whether the external REST client uses discovery. No configuration here suggests it. | `acme-restapi-client` 3.0.5 documentation; ZZT-Support |
| U8 | Whether the facade's widget lookup is still needed | Application owner, Morgan Chen |
| U9 | Whether anything outside ZZT uses this registry | The same application list, and the registry's client addresses; application team |

## Evidence block

```yaml
capability: service_discovery
repositories:
  apm9999999-zzt-api: {applicability: present, activation: active, mechanisms: [eureka_client], consumers: [{file: src/main/java/com/acme/zzt/ZztApiApplication.java}]}
  apm9999999-zzt-eureka-server: {applicability: absent}
  apm9999999-zzt-facade-api: {applicability: present, activation: active, mechanisms: [eureka_client, ribbon], consumers: [{file: src/main/java/com/acme/zzt/ZztFacadeApplication.java}, {file: src/main/java/com/acme/zzt/utils/UriUtil.java}, {file: src/main/java/com/acme/zzt/clients/PeerApiClient.java}]}
  apm9999999-zzt-restapi-client: {applicability: absent}
  apm9999999-zzt-ui: {applicability: absent}
  apm9999999-zzt-zuul-server: {applicability: present, activation: active, mechanisms: [eureka_client, ribbon], consumers: [{file: src/main/java/com/acme/zzt/Application.java}, {file: src/main/resources/bootstrap.yml}]}
```
