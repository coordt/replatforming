# ZZT edge routing evidence

## Scope and provenance

First run, observed 2026-12-28.
Updated 2027-01-01 for `apm9999999-zzt-api` 1c5251d, `apm9999999-zzt-facade-api` 561616c and `apm9999999-zzt-ui` 4609a90:
who calls whom changed, and the gateway didn't.
Scope comes from `tla_info.yaml`: six application repositories, one infrastructure repository
and one isolation-zone repository [source:tla-artifact|path:data/zzt/tla_info.yaml|ref:application_repos|observed:2026-12-28].

- All six application repositories are checked out and were searched as text: source, tests, configuration,
  manifests, build files and workflows. Nothing was built or run.
- `apm9999999-zzt-infrastructure` and `apm9999999-zzt-isolation-zone` don't exist yet and were skipped.
- No deployed configuration, PCF route listing, router log or source of the internal `com.acme` libraries was available.
- Existing evidence used: `inventory-configuration.md`, `inventory-deployment.md`, `inventory-description.md`
  and `capability-security.md`.
- Statements marked *framework inference* describe the default behavior of Spring Cloud Netflix Zuul
  in the Greenwich release train. They come from general knowledge, weren't checked against the resolved library,
  and `acme-edge-starter` could change them.

**Result:** `apm9999999-zzt-zuul-server` is an active Zuul 1 gateway with three configured routes
and no custom filter in source.
Its configuration doesn't line up with its neighbors: the UI calls other paths, the API registers under another name,
and the API's own paths don't survive the default prefix removal.
Source therefore doesn't show whether any live traffic uses it.
No PCF route service was found in any repository.

## apm9999999-zzt-api

Zuul and PCF route services: none found in source.
It is the intended target of the `/api/**` route; see `Routes and filters`.
It calls the facade's ledger export and health check directly, at `https://zzt-facade-api.apps.acme.example` with its own token, not through the gateway [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/clients/FacadeClient.java|ref:L16-L33|observed:2027-01-01].

## apm9999999-zzt-eureka-server

Zuul and PCF route services: none found in source.
It is a Eureka registry; the gateway needs one to resolve its two service routes.

## apm9999999-zzt-facade-api

Zuul and PCF route services: none found in source.
It is the intended target of the `/facade/**` route.
Its own calls to the API use the registry or a fallback URL, not the gateway
[source:repo-file|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/clients/PeerApiClient.java|ref:L23-L33|observed:2026-12-28].

## apm9999999-zzt-restapi-client

Zuul and PCF route services: none found in source.
The repository only wraps an external artifact, so which hosts that client calls can't be read here
[source:repo-file|path:apm9999999-zzt-restapi-client/README.md|ref:L3-L6|observed:2026-12-28].

## apm9999999-zzt-ui

Zuul and PCF route services: none found in source. The UI depends on a gateway that it doesn't contain.

| Route or filter | Behavior | Configuration | Evidence |
| --- | --- | --- | --- |
| Calls to `/zzt-api/**` and `/zzt-gateway/**` | Sent to the UI's own origin; a comment says the gateway routes each prefix. The UI no longer calls the facade: the ledger export and the facade's health check are API paths | Fixed in source | [source:repo-file\|path:workspace/apm9999999-zzt-ui/src/api/apiEndpoints.js\|ref:L2-L15\|observed:2027-01-01] [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/controller/FacadeController.java\|ref:L12-L30\|observed:2027-01-01] |
| nginx include | Serves static files and falls back to `index.html`; it has no proxy rule | `ngnix.conf` | [source:repo-file\|path:apm9999999-zzt-ui/nginx/conf/includes/ngnix.conf\|ref:L1-L11\|observed:2026-12-28] |

## apm9999999-zzt-zuul-server

Zuul 1 gateway, active in source. PCF route services: none found in source.

| Route or filter | Behavior | Configuration | Evidence |
| --- | --- | --- | --- |
| Gateway | `@EnableZuulProxy` on the application class, with the Zuul starter | Spring Cloud Greenwich.SR1 | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/java/com/acme/zzt/Application.java\|ref:L7-L8\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle\|ref:L2\|observed:2026-12-28] |
| `/api/**` | To service `zzt-api`, found through Eureka | Base file; `test` repeats it; `local` uses port 8081 on localhost | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L29-L38\|observed:2026-12-28] |
| `/facade/**` | To service `zzt-facade-api`, found through Eureka | Base file; `test` repeats it; `local` uses port 8082 on localhost | Same lines |
| `/ui/**` | To a fixed URL, `https://zzt-ui.apps.acme.example` | Base file; `test` uses `zzt-ui-test.apps.acme.example`; `local` uses port 3000 on localhost | Same lines, [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap-test.yml\|ref:L1-L11\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap-local.yml\|ref:L1-L11\|observed:2026-12-28] |
| Custom `ZuulFilter` classes | None found in source. `acme-edge-starter` 1.0.7 may add some | None | [source:repo-file\|path:apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle\|ref:L3\|observed:2026-12-28] |
| Exposure | The Gradle deployment gives it the host `zzt-zuul-server-<env>.apps.acme.example` and two instances | The workflow offers `system` and `uat`; for `prod` only a rollback exists | [source:repo-file\|path:apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle\|ref:L24-L38\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server-branch-build-plan.yml\|ref:L4-L21\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server-prod-rollback.yml\|ref:L10-L18\|observed:2026-12-28] |

These are source values. The `system`, `uat`, `prod` and `cloud` files set no route,
so by source each of those environments gets the base routes, including the one UI host.

## Routes and filters

### Behavior a target must keep, if the gateway is in use

| Behavior | Source value | File and evidence |
| --- | --- | --- |
| Path rewrite | No route sets `stripPrefix`. *Framework inference:* Zuul removes `/api`, `/facade` or `/ui` before it forwards | `bootstrap.yml`, cited above |
| Request and response headers | `sensitiveHeaders` is `Cookie,Set-Cookie`, so cookies are dropped in both directions and `Authorization` is passed on. `ignoreSecurityHeaders` is `false`. *Framework inference:* security headers from the backends pass through, and Zuul adds `X-Forwarded-*` headers | `bootstrap.yml` [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L27-L28\|observed:2026-12-28] |
| Authentication at the edge | Every profile but `local` is an OAuth2 resource server: `/actuator/info` is configured as open and the rest needs a token. The decision is made by a library class whose source is missing | `WebSecurityConfig.java` [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/java/com/acme/zzt/config/WebSecurityConfig.java\|ref:L14-L43\|observed:2026-12-28] |
| Browser protection | CSRF token in a script-readable cookie; content security policy, by default `default-src 'self'` | `WebSecurityConfig.java` [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/java/com/acme/zzt/config/WebSecurityConfig.java\|ref:L21-L48\|observed:2026-12-28] |
| HTTP validation | Methods limited to GET, POST, PUT, DELETE and OPTIONS, and rules for names, values and URIs. No filter is registered in source, so activation is unknown | `security_framework_config.properties` [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/security/security_framework_config.properties\|ref:L1-L5\|observed:2026-12-28] |
| Timeouts | Ribbon: connect 5 s, read 30 s. Hystrix: 40 s. *Framework inference:* the Ribbon values cover the two service routes, not the fixed-URL `/ui/**` route, which uses Zuul's own defaults | `bootstrap.yml` [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L40-L52\|observed:2026-12-28] |
| Concurrency limit | Hystrix thread pool of 20 with a queue of 100. *Framework inference:* Zuul isolates with semaphores by default, and no setting changes that, so the pool may have no effect | `bootstrap.yml` [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L53-L56\|observed:2026-12-28] |
| Retries | None configured in source | `bootstrap.yml` |
| Rate limits | None found in source | Text search |

Identity details are in `capability-security.md`.

### Route by route

| Caller path | What source says happens | Evidence |
| --- | --- | --- |
| `/api/orders` | Forwarded as `/orders` (*framework inference*), but the API serves `/api/orders`. The working path would be `/api/api/orders` | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/controller/OrderController.java\|ref:L15\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap.yml\|ref:L1-L4\|observed:2026-12-28] |
| `/facade/orders` | Forwarded as `/orders` (*framework inference*), which the facade serves | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/controller/OrderController.java\|ref:L12\|observed:2026-12-28] |
| `/zzt-api/**` (from the UI) | No configured route. *Framework inference:* `@EnableZuulProxy` also creates a `/<service name>/**` route for each registered service, and `ignoredServices` isn't set, so this prefix could resolve if the API registers under that name. Every other registered service would be exposed the same way | [source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L24-L38\|observed:2027-01-01] |
| `/zzt-gateway/session`, `/zzt-gateway/logout`, `/zzt-gateway/integration/health` (from the UI) | No route, controller or service with this name in any repository | [source:repo-file\|path:workspace/apm9999999-zzt-ui/src/api/apiEndpoints.js\|ref:L2-L15\|observed:2027-01-01] |

No caller in the TLA's repositories uses the gateway's `/facade/**` route.

### Tests

The gateway repository has no tests, and its main build skips tests
[source:repo-file|path:apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server.yml|ref:L20|observed:2026-12-28].
In the UI, tests pin the health links and check the path prefixes, but don't exercise a route
[source:repo-file|path:workspace/apm9999999-zzt-ui/__test__/utils/facadeRoutes.test.js|ref:L3-L8|observed:2027-01-01]
[source:repo-file|path:apm9999999-zzt-ui/__test__/utils/apiEndpoints.test.js|ref:L1-L5|observed:2026-12-28].

## Unknowns and conflicts

| Id | Unknown or conflict | Missing artifact or owner |
| --- | --- | --- |
| E1 | Whether the gateway carries live traffic, from whom and on which paths. Source shows the wiring only; no other repository names the gateway's host. | Platform team: PCF router access logs for the gateway's hosts over a full business cycle, and `cf routes` and `cf apps` for each space. The gateway exposes only `health` and `info`, so its route list can't be read from an endpoint [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L58-L62\|observed:2026-12-28] |
| E2 | The UI's paths match no configured route, and nothing in source serves `/zzt-gateway`. Another gateway, or path-based PCF routes, may sit in front. | Application team and platform team: what answers on the UI's host for each prefix |
| E3 | The gateway looks for `zzt-api`, but the API registers under its PCF application name, such as `apm9999999-zzt-api-prod` [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap.yml\|ref:L7-L8\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/manifest-prod.yml\|ref:L3\|observed:2026-12-28]. By source, the `/api/**` route finds no instance. | Registry content per environment; application team |
| E4 | The gateway and the API bind `zzt-eureka-service`; the facade binds `zzt-registry` [source:repo-file\|path:apm9999999-zzt-zuul-server/manifest.yml\|ref:L9-L12\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/manifest-prod.yml\|ref:L14-L18\|observed:2026-12-28]. If these are different registries, the `/facade/**` route finds no instance. | Platform team: the URL behind each service |
| E5 | The `/api/**` route and the API's `/api` prefix conflict, as shown under `Route by route`. | A captured request, or router logs with paths |
| E6 | The gateway sends `/ui/**` to `zzt-ui.apps.acme.example` in `system`, `uat` and `prod`, but the API's production settings name `zzt-ui.prod.acme.example` [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml\|ref:L47\|observed:2026-12-28]. | Application team: the UI hosts in use |
| E7 | Filters, routes or defaults added by `acme-edge-starter` 1.0.7. | Library source; owner of the `com.acme.platform` libraries |
| E8 | Effective settings. The manifest sets profile `cloud` and Gradle sets `cloud,<env>`; Gradle also binds `zzt-config-service`, which could supply routes [source:repo-file\|path:apm9999999-zzt-zuul-server/manifest.yml\|ref:L13-L14\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle\|ref:L13-L18\|observed:2026-12-28]. | Platform team: environment setting names, bound services and Config Server content, without secret values |
| E9 | Route services bound outside the repositories. The manifests and scripts here have none, but the shared deployment workflows aren't checked out. | Platform team: `cf routes` output, which lists bound route services; the `acme-internal/release-coordinator` repository |

None of these changes the applicability below, which records what the repositories contain.

## Evidence block

```yaml
capability: edge_routing
repositories:
  apm9999999-zzt-api: {applicability: absent}
  apm9999999-zzt-eureka-server: {applicability: absent}
  apm9999999-zzt-facade-api: {applicability: absent}
  apm9999999-zzt-restapi-client: {applicability: absent}
  apm9999999-zzt-ui: {applicability: absent}
  apm9999999-zzt-zuul-server: {applicability: present, activation: active, mechanisms: [zuul], consumers: [{file: src/main/java/com/acme/zzt/Application.java}], behaviors: [{name: Removes cookies from requests and responses, decision: edge_routing}, {name: Times out after 5 s to connect or 30 s to read, decision: edge_routing}, {name: Times out a whole request after 40 s, decision: edge_routing}, {name: Issues a CSRF token, decision: security}, {name: Sets the content security policy, decision: security}, {name: Validates HTTP methods and headers, decision: security}]}
```
