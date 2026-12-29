# ZZT resilience investigation

## Scope and provenance

First run, observed 2026-12-28, from static source only. Nothing was built, run or queried.
All six application repositories in `tla_info.yaml` are checked out and were searched.
The infrastructure repository (`apm9999999-zzt-infrastructure`) and the isolation zone repository
(`apm9999999-zzt-isolation-zone`) don't exist yet and were skipped.

Citation paths are relative to `workspace/`.
Values below are checked-in values, not proof of the deployed ones.
Statements marked *framework inference* rest on known defaults of Spring Cloud Netflix 2.1 and Hystrix 1.5,
not on a file in the repositories, a test or a resolved dependency graph. Confirm them before relying on them (U2).

**Process note.** During this run, four files of the public Spring Cloud Netflix 2.1.1 source on GitHub were fetched,
although the run's rules allow only web pages that the skill names, and it names none.
They showed the same semaphore default, timeout calculation and Zuul-to-Hystrix dependency that are marked below.
They are not cited as evidence, so those statements stay inferences until confirmed under U2.

The search covered Hystrix dependencies, annotations, command subclasses, Feign clients, `hystrix.*` keys,
Hystrix dashboard, Turbine and `hystrix.stream`, plus Resilience4j, Spring Retry, Sentinel and Failsafe.
The only match for any of these is the `hystrix` block in the Zuul server.
Timeouts and fallbacks that don't use Hystrix are recorded as context. They don't make the capability `present`,
because `detects` lists only `hystrix`.

Related evidence: the Hystrix lifecycle status
[source:tla-artifact|path:data/zzt/evidence/inventory-eol.md|ref:apm9999999-zzt-zuul-server, Hystrix|observed:2026-12-28]
and the `hystrix.*` and `ribbon.*` key summary
[source:tla-artifact|path:data/zzt/evidence/inventory-configuration.md|ref:apm9999999-zzt-zuul-server, Framework namespace summary|observed:2026-12-28].

## apm9999999-zzt-api

Hystrix: none found in source.

| Protected call | Dependency | Timeout and thresholds | Fallback | Evidence |
| --- | --- | --- | --- | --- |
| None | None | None | None | None |

Unprotected calls, for context:

- Ten HTTP clients (audit, authorization, document, ledger, notification, profile, reference, report, scheduler, workflow)
  call their dependency through an injected `OAuth2RestTemplate`, with no timeout, retry, `catch` or fallback in the client.
  Examples: [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/clients/LedgerClient.java|ref:L16-L22|observed:2026-12-28]
  and [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/clients/SchedulerClient.java|ref:L54-L75|observed:2026-12-28].
  No bean definition for either template name is in source, so any timeout set on them is unknown (U3).
- The directory search sets no timeout either
  [source:tla-artifact|path:data/zzt/evidence/capability-directory-lookup.md|ref:L52|observed:2026-12-28].
- `workflowRetry` is the name of a scheduler job, not a retry mechanism
  [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/clients/SchedulerClient.java|ref:L48-L49|observed:2026-12-28].

## apm9999999-zzt-eureka-server

Hystrix: none found in source. The repository has no outbound client code.

| Protected call | Dependency | Timeout and thresholds | Fallback | Evidence |
| --- | --- | --- | --- | --- |
| None | None | None | None | None |

The registry server arrives through an internal library whose source wasn't supplied
[source:repo-file|path:apm9999999-zzt-eureka-server/gradlebuild/dependencies.gradle|ref:L2|observed:2026-12-28].
`absent` covers the repository's own code and configuration.

## apm9999999-zzt-facade-api

Hystrix: none found in source.

| Protected call | Dependency | Timeout and thresholds | Fallback | Evidence |
| --- | --- | --- | --- | --- |
| None | None | None | None | None |

Behavior without Hystrix, for context:

| Call | Timeout | On failure | Evidence |
| --- | --- | --- | --- |
| `SchedulerClient.orderJob`, two calls: log in, then order the job | Source defaults: connect 5,000 ms, read 30,000 ms, for each call. No checked-in file defines either key. | No `catch`, retry or fallback. If the login returns no body, the order is still sent, with a null token. | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/RestClientConfiguration.java\|ref:L13-L23\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/clients/SchedulerClient.java\|ref:L41-L47\|observed:2026-12-28] |
| `PeerApiClient.fetchWidget`, to `zzt-api` | None in source; the template comes from outside the repository (U3) | **Address fallback only:** when discovery returns no instance, it calls a fixed URL instead. A failed or slow HTTP call has no fallback. | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/clients/PeerApiClient.java\|ref:L23-L35\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/utils/UriUtil.java\|ref:L17-L20\|observed:2026-12-28] |

- The checked-in fallback address is one fixed host in `bootstrap.yml`
  [source:repo-file|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml|ref:backendEndpoint.fallbackUrl|observed:2026-12-28].
- `UriUtilTest` covers the address fallback
  [source:repo-file|path:apm9999999-zzt-facade-api/src/test/java/com/acme/zzt/utils/UriUtilTest.java|ref:L12-L20|observed:2026-12-28].
  The scheduler client test covers success only
  [source:repo-file|path:apm9999999-zzt-facade-api/src/test/java/com/acme/zzt/clients/SchedulerClientTest.java|ref:L14-L27|observed:2026-12-28].
- All actuator endpoints are exposed
  [source:repo-file|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml|ref:L24-L28|observed:2026-12-28].
  A `hystrix.stream` endpoint would be among them only if a transitive dependency supplies one (U2).

## apm9999999-zzt-restapi-client

Hystrix: none found in source. The repository only fetches and deploys an external client,
`acme-restapi-client` 3.0.5, whose source wasn't supplied, so applicability is `unknown` (U4)
[source:repo-file|path:apm9999999-zzt-restapi-client/gradlebuild/dependencies.gradle|ref:L1-L4|observed:2026-12-28].

| Protected call | Dependency | Timeout and thresholds | Fallback | Evidence |
| --- | --- | --- | --- | --- |
| Unknown | Unknown | Unknown | Unknown | None |

## apm9999999-zzt-ui

Hystrix: none found in source.

| Protected call | Dependency | Timeout and thresholds | Fallback | Evidence |
| --- | --- | --- | --- | --- |
| None | None | None | None | None |

For context, the shared `axios` client sets no timeout or retry, and its error handler passes every error on
[source:repo-file|path:apm9999999-zzt-ui/src/api/httpClient.js|ref:L4-L16|observed:2026-12-28].
The `fallback` properties in the UI are role-gate content, not call resilience.

## apm9999999-zzt-zuul-server

Hystrix is `present` and `active` in source: the application enables the Zuul proxy
[source:repo-file|path:apm9999999-zzt-zuul-server/src/main/java/com/acme/zzt/Application.java|ref:L7-L8|observed:2026-12-28],
configures Hystrix, and routes two paths by service ID.
There is no direct Hystrix dependency; it arrives through the Zuul starter (*framework inference*)
[source:repo-file|path:apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle|ref:L2|observed:2026-12-28].
Zuul wraps each service-ID route in a Hystrix command and sends a fixed-URL route without one (*framework inference*).
"Active" describes the source, not observed traffic (U1).

| Protected call | Dependency | Timeout and thresholds | Fallback | Evidence |
| --- | --- | --- | --- | --- |
| Route `/api/**` | `zzt-api`, through Eureka and Ribbon | Shared settings below | None in source | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L30-L32\|observed:2026-12-28] |
| Route `/facade/**` | `zzt-facade-api`, through Eureka and Ribbon | Shared settings below | None in source | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L33-L35\|observed:2026-12-28] |
| **Not protected:** route `/ui/**` | Fixed UI URL | The Hystrix and Ribbon settings don't apply (*framework inference*). No `zuul.host.*` timeout is set. | None in source | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L36-L38\|observed:2026-12-28] |

Shared settings for the two protected routes:

| Setting | Checked-in value | Effect | Evidence |
| --- | --- | --- | --- |
| Hystrix command timeout | 40,000 ms | Default for every command; no per-route value | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L46-L52\|observed:2026-12-28] |
| Ribbon timeouts | Connect 5,000 ms, read 30,000 ms | One attempt can take 35,000 ms, inside the Hystrix limit. Zuul's calculation also counts Ribbon's default of one retry on another server, which gives 70,000 ms, above the limit, and Zuul logs a warning (*framework inference*). No retry key is set. | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L40-L44\|observed:2026-12-28] |
| Hystrix thread pool | Core size 20, queue 100 | **Probably unused.** Zuul isolates routes with a semaphore unless `zuul.ribbonIsolationStrategy` is `THREAD`, and that key isn't set. The working limit is then the default of 100 concurrent requests per route (*framework inference*). | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L53-L56\|observed:2026-12-28] |
| Circuit-breaker thresholds | Not set | Hystrix defaults: opens at 50% errors over at least 20 requests in 10 seconds, tries again after 5 seconds (*framework inference*) | No `circuitBreaker` key in the `hystrix` block cited above |

- **Fallback:** the repository has no `FallbackProvider`, so a timeout or open circuit reaches the caller as a gateway error
  (*framework inference*). `acme-edge-starter` could supply one (U5).
- **Profiles:** no profile file overrides a `hystrix` or `ribbon` key. The `local` profile replaces all routes with fixed URLs,
  so it probably doesn't exercise Hystrix
  [source:repo-file|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap-local.yml|ref:L1-L11|observed:2026-12-28].
- **Monitoring:** no dashboard or Turbine dependency. Only `health` and `info` are exposed over HTTP, so `hystrix.stream` isn't
  [source:repo-file|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml|ref:L58-L62|observed:2026-12-28].
- **Tests:** the repository has no tests, so nothing exercises a timeout, fallback or open circuit.

## Unknowns and conflicts

| ID | Unknown or conflict | Missing artifact or owner |
| --- | --- | --- |
| U1 | Whether deployed traffic uses these routes. The UI calls path prefixes that differ from Zuul's routes, and nothing in source connects the service IDs with the names the APIs register under [source:tla-artifact\|path:data/zzt/evidence/inventory-description.md\|ref:Backend paths; Eureka name\|observed:2026-12-28]. | Zuul access logs or metrics per route, and the Eureka registry content, per environment; application team |
| U2 | The framework inferences above: isolation strategy, thresholds, retries, and which Hystrix modules each Java service resolves | Resolved dependency graph for each Java repository, and Hystrix metrics from a non-production Zuul |
| U3 | Timeouts and retries on `acmeOAuthRestTemplate` and `acmePropagationOAuthRestTemplate`, used by the API and the facade | Source of the library that defines them, probably `acme-appsec-client-oauth2` 1.0.1; library owner |
| U4 | Whether the REST client uses Hystrix (`unknown` in the evidence block) | `acme-restapi-client` 3.0.5 source or dependency list; library owner |
| U5 | Whether an internal library adds a fallback or changes Hystrix settings in Zuul | Source of `acme-edge-starter` 1.0.7; library owner |
| U6 | Effective values. The Gradle deployment binds `zzt-config-service`, but the Config settings are commented out [source:repo-file\|path:apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle\|ref:L13-L18\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L7-L11\|observed:2026-12-28]. | Setting names and non-secret values per environment from PCF; application team |
| C1 | Conflict: the thread pool is configured, but probably has no effect. The limit the team intended may not be the one in force. | Application team for the intent; U2 for the behavior |

## Settled after the first run

Updated 2027-01-11 from `discovery-answers.md`.
The sections above are unchanged and show what the source alone said.

| Repository | Why the evidence block changed |
| --- | --- |
| `apm9999999-zzt-restapi-client` | The repository only deploys somebody else's artifact and configures no circuit breaker itself. |

## Evidence block

```yaml
capability: resilience
repositories:
  apm9999999-zzt-api: {applicability: absent}
  apm9999999-zzt-eureka-server: {applicability: absent}
  apm9999999-zzt-facade-api: {applicability: absent}
  apm9999999-zzt-restapi-client: {applicability: absent}
  apm9999999-zzt-ui: {applicability: absent}
  apm9999999-zzt-zuul-server: {applicability: present, activation: active, mechanisms: [hystrix], consumers: [{file: src/main/java/com/acme/zzt/Application.java}, {file: src/main/resources/bootstrap.yml}]}
```
