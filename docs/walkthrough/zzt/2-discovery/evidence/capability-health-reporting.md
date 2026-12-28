# ZZT health reporting evidence

## Scope and provenance

First run, observed 2026-12-28.
Scope comes from `tla_info.yaml`: six application repositories, one infrastructure repository
and one isolation-zone repository
[source:tla-artifact|path:workspace/data/zzt/tla_info.yaml|ref:application_repos|observed:2026-12-28].

- All six application repositories are checked out under `workspace/` and were read by text search:
  source, tests, configuration, manifests, build files and workflows.
- `apm9999999-zzt-infrastructure` and `apm9999999-zzt-isolation-zone` don't exist yet and were skipped.
  They have no section below and no entry in the evidence block.
- Nothing was built or run, and no PCF foundation was available.
  Everything below is a source default or a declared value, not an observed deployed state.
- *Framework inference* marks behavior that comes from Spring or PCF defaults rather than from a line in the repositories.
  The Spring inferences were not checked against library source.

These apply to every repository:

- No repository has a `HealthIndicator` bean, a health group or a `management.health.*` setting,
  and no controller or nginx location serves a health path.
- Nothing separates liveness, readiness and startup.
  No manifest declares a `readiness-health-check-*` attribute, so the PCF default readiness type, `process`, applies
  [source:tla-artifact|path:reference/pcf-manifest-reference.md|ref:readiness-health-check-type|observed:2026-12-28].
- An absent `health-check-type` means `port`
  [source:tla-artifact|path:reference/pcf-manifest-reference.md|ref:health-check-type|observed:2026-12-28].
  The declared attributes are in `inventory-deployment.md`
  [source:tla-artifact|path:workspace/data/zzt/evidence/inventory-deployment.md|ref:per-repository tables|observed:2026-12-28].
- No test calls a health endpoint.

| Repository | What PCF checks | Actuator health endpoint |
| --- | --- | --- |
| `apm9999999-zzt-api` | Port | Exposed, open without a token |
| `apm9999999-zzt-eureka-server` | Port | Configured; whether Actuator is present is unknown |
| `apm9999999-zzt-facade-api` | HTTP, `/actuator/health` | Exposed, called by PCF |
| `apm9999999-zzt-restapi-client` | Port | Unknown, external JAR |
| `apm9999999-zzt-ui` | Port | None |
| `apm9999999-zzt-zuul-server` | Port | Exposed; access without a token is unknown |

## apm9999999-zzt-api

PCF checks only the port. Actuator health is exposed as well, but nothing in source shows PCF calling it.

| Probe | Mechanism | Path and port | Checks | Evidence |
| --- | --- | --- | --- | --- |
| PCF health check, system, uat and prod | `pcf_port_check` | App port; `server.port` is 8080 | That the port accepts connections; no dependency | No `health-check-type` in any manifest [source:repo-file\|path:workspace/apm9999999-zzt-api/manifest-prod.yml\|ref:L2-L16\|observed:2026-12-28] [source:repo-file\|path:workspace/apm9999999-zzt-api/manifest-system.yml\|ref:L2-L16\|observed:2026-12-28] [source:repo-file\|path:workspace/apm9999999-zzt-api/manifest-uat.yml\|ref:L2-L16\|observed:2026-12-28], nor in the Gradle block, which sets a timeout of 180 [source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/deployment.gradle\|ref:L2-L14\|observed:2026-12-28] |
| HTTP health, one combined endpoint | `actuator_health` | `/actuator/health` on 8080 | *Framework inference:* the database, disk space, the SMTP server and discovery-client status. Details are never shown. | Dependency [source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L43\|observed:2026-12-28]; port, exposure and details [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap.yml\|ref:L1-L37\|observed:2026-12-28] |

- **Access:** the path is permitted without authentication and excluded from HTTP validation
  [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/ResourceServerConfiguration.java|ref:L20|observed:2026-12-28]
  [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/appsec/appsec_framework_config.properties|ref:L44|observed:2026-12-28].
- **SMTP:** the mail starter is a dependency, and system, uat and prod each set a mail host
  [source:repo-file|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:L44|observed:2026-12-28]
  [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml|ref:L42-L44|observed:2026-12-28].
  *Framework inference:* that turns on Spring Boot's mail check, so an SMTP outage alone would report the API as down.
  PCF wouldn't react today, because it checks the port.
- **Database:** the data source isn't pooled
  [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java|ref:dataSource|observed:2026-12-28],
  so each health request opens a new Oracle connection (*framework inference*).
- **Not checked:** no health check for the downstream HTTP services, LDAP or the scheduler is in source.
- **Callers in source:** the UI links to it, and `healthCheckUrlPath` advertises it to Eureka
  [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap.yml|ref:L28|observed:2026-12-28].
  *Framework inference:* Eureka publishes that URL and relies on heartbeats; it doesn't call it.

## apm9999999-zzt-eureka-server

PCF checks only the port. Health settings exist, but whether the endpoint does is unknown (U2).

| Probe | Mechanism | Path and port | Checks | Evidence |
| --- | --- | --- | --- | --- |
| PCF health check, system, uat and prod | `pcf_port_check` | App port; `server.port` is 8761 | That the port accepts connections | No `health-check-type` in the manifest [source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/manifest.yml\|ref:L2-L12\|observed:2026-12-28] or the Gradle block that the workflow uses [source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/gradlebuild/deployment.gradle\|ref:L4-L21\|observed:2026-12-28]; port [source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/src/main/resources/application.yml\|ref:L1-L2\|observed:2026-12-28] |
| HTTP health | `actuator_health`, activation unknown, not in the evidence block | `/actuator/health` by default | Unknown | `management.endpoint.health.enabled` is true, with no exposure list [source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/src/main/resources/bootstrap.yml\|ref:L1-L4\|observed:2026-12-28]. Actuator isn't a declared dependency [source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/gradlebuild/dependencies.gradle\|ref:L1-L7\|observed:2026-12-28]. |

The security configuration's bypass list doesn't include the health path
[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/src/main/java/com/acme/zzt/WebSecurityConfig.java|ref:L12-L21|observed:2026-12-28],
so if the endpoint exists it probably needs a login.

## apm9999999-zzt-facade-api

The only repository whose manifests tell PCF to call an HTTP health endpoint.

| Probe | Mechanism | Path and port | Checks | Evidence |
| --- | --- | --- | --- | --- |
| PCF health check, system, uat and prod | `actuator_health` | `/actuator/health`; `server.port` is 8080 | *Framework inference:* the database, disk space and discovery-client status. Details are always shown. | [source:repo-file\|path:workspace/apm9999999-zzt-facade-api/manifest-system.yml\|ref:L9-L10\|observed:2026-12-28] [source:repo-file\|path:workspace/apm9999999-zzt-facade-api/manifest-uat.yml\|ref:L9-L10\|observed:2026-12-28] [source:repo-file\|path:workspace/apm9999999-zzt-facade-api/manifest-prod.yml\|ref:L9-L10\|observed:2026-12-28]; dependency [source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L26\|observed:2026-12-28]; port, exposure and details [source:repo-file\|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml\|ref:L1-L31\|observed:2026-12-28] |

- **Database outage:** *framework inference:* if Oracle is unreachable the endpoint reports down,
  and PCF then treats the instance as unhealthy and replaces it, although a restart can't fix the database.
  The data source isn't pooled, so each check opens a new connection
  [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java|ref:dataSource|observed:2026-12-28].
- **Access:** no rule exempts the health path from security
  [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/ResourceServerConfiguration.java|ref:L29-L33|observed:2026-12-28],
  and the HTTP validation filter covers `/*`
  [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/HttpValidationFilterConfiguration.java|ref:L12-L17|observed:2026-12-28]
  with no excluded path
  [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/appsec/appsec_framework_config.properties|ref:L1-L4|observed:2026-12-28].
  PCF sends no token. See U1.
- **Exposure:** every Actuator web endpoint is exposed, not only health.
- **Intent:** a comment says the platform and the registry use the endpoint
  [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml|ref:L23|observed:2026-12-28].
  The only registry use in source is the advertised `healthCheckUrlPath` (L43), as in the API.
- **Timing:** no `timeout`, interval or invocation timeout is declared, so PCF defaults apply.

## apm9999999-zzt-restapi-client

No application source. The repository deploys an external JAR.

| Probe | Mechanism | Path and port | Checks | Evidence |
| --- | --- | --- | --- | --- |
| PCF health check, system and uat; prod has only a rollback workflow | `pcf_port_check` | App port, not declared | That the port accepts connections | No `health-check-type` in the manifest, which sets a 180-second start timeout [source:repo-file\|path:workspace/apm9999999-zzt-restapi-client/manifest.yml\|ref:L2-L11\|observed:2026-12-28], or in the Gradle block [source:repo-file\|path:workspace/apm9999999-zzt-restapi-client/gradlebuild/deployment.gradle\|ref:L11-L28\|observed:2026-12-28] |

Any health endpoint inside `acme-restapi-client` 3.0.5 can't be seen (U3).

## apm9999999-zzt-ui

Static site. PCF checks only the port. The UI also shows links to other services' health endpoints.

| Probe | Mechanism | Path and port | Checks | Evidence |
| --- | --- | --- | --- | --- |
| PCF health check, system, uat and prod | `pcf_port_check` | App port, set outside the repository | That the web server accepts connections | No `health-check-type`; 120-second start timeout [source:repo-file\|path:workspace/apm9999999-zzt-ui/manifest.yml\|ref:L2-L11\|observed:2026-12-28] |

- **No health path of its own:** the nginx include has no health location, and unknown paths return `index.html`
  [source:repo-file|path:workspace/apm9999999-zzt-ui/nginx/conf/includes/ngnix.conf|ref:L2-L6|observed:2026-12-28].
  An HTTP check on an invented path would therefore pass without proving anything.
- **Links for people:** `HEALTH_LINKS` lists `/zzt-api/actuator/health`, `/zzt-facade-api/actuator/health`
  and `/zzt-gateway/integration/health`
  [source:repo-file|path:workspace/apm9999999-zzt-ui/src/api/apiEndpoints.js|ref:L10-L14|observed:2026-12-28].
  They appear in the footer
  [source:repo-file|path:workspace/apm9999999-zzt-ui/src/components/Footer.js|ref:L3-L8|observed:2026-12-28]
  and on the administration page
  [source:repo-file|path:workspace/apm9999999-zzt-ui/src/routes/AdminPage.js|ref:L13-L15|observed:2026-12-28].
  The UI opens them in a new tab and doesn't read the response. See U4.
- **Tests:** snapshot tests fix the three link addresses, not the endpoints' behavior
  [source:repo-file|path:workspace/apm9999999-zzt-ui/__test__/utils/apiEndpoints.test.js|ref:L3-L5|observed:2026-12-28].

## apm9999999-zzt-zuul-server

PCF checks only the port. Actuator health is exposed as well.

| Probe | Mechanism | Path and port | Checks | Evidence |
| --- | --- | --- | --- | --- |
| PCF health check, system and uat; prod has only a rollback workflow | `pcf_port_check` | App port; `server.port` is 8080 | That the port accepts connections | No `health-check-type` in the manifest [source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/manifest.yml\|ref:L2-L14\|observed:2026-12-28] or the Gradle block that the workflow uses [source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle\|ref:L26-L38\|observed:2026-12-28] |
| HTTP health, one combined endpoint | `actuator_health` | `/actuator/health` on 8080 | *Framework inference:* disk space, discovery-client and Hystrix status. No data source is configured. | `health` and `info` are exposed [source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L58-L62\|observed:2026-12-28]. Actuator isn't declared directly; *framework inference:* the Zuul starter brings it in [source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle\|ref:L2\|observed:2026-12-28]. |

- **Access:** only the public path, `/actuator/info` by default, is permitted without authentication
  [source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/java/com/acme/zzt/config/WebSecurityConfig.java|ref:L24-L39|observed:2026-12-28].
  The decision is made by a library class, so what an unauthenticated health request gets is unknown (U5).
- **Callers in source:** only the `healthCheckUrlPath` advertised to Eureka
  [source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml|ref:L22|observed:2026-12-28].
- The repository has no tests.

## Unknowns and conflicts

The evidence block has no `unknown`, because each repository has at least one active mechanism.
U2 and U3 are about a possible second mechanism, so the phase gate doesn't see them.

| ID | Unknown or conflict | Missing artifact or owner |
| --- | --- | --- |
| U1 | **Conflict: does the facade's PCF health check get through security?** `inventory-description.md` says every request needs authentication and the path isn't exempt. `capability-security.md` infers that Spring's anonymous user passes the custom check, so the call succeeds. `acme-management-guard` and the validation filter could each change the result. | An unauthenticated request to the non-production facade; source of `acme-management-guard` 1.0.3 and `acme-appsec-pcf` 6.2.0 |
| U2 | Whether the Eureka server has Actuator, exposes health and requires a login for it | Source or dependency list of `acme-registry-bootstrap` 1.0.6; a request to the non-production registry |
| U3 | Whether the REST client has a health endpoint, and its port | `acme-restapi-client` 3.0.5 source or documentation |
| U4 | What serves the UI's three health links. Zuul's routes in source are `/api/**`, `/facade/**` and `/ui/**`, which match none of them [source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L29-L38\|observed:2026-12-28]. No repository has a handler for `/integration/health`. | Gateway and route configuration per environment; source of `acme-edge-starter` 1.0.7; Morgan Chen for who uses the links |
| U5 | Whether Zuul's health endpoint answers without a token | Source of `acme-edge-starter` 1.0.7 and `acme-management-guard` 1.0.3 |
| U6 | The health check that is effective in PCF. `cf set-health-check`, a Gradle push plugin or a shared workflow could override the declared or default type. | `cf get-health-check` output for each app and environment; PCF platform team |
| U7 | Whether anything outside the repositories, such as monitoring behind the `acme-observability` binding, calls a health endpoint | Monitoring configuration; ZZT-Support |
| U8 | Which checks the health endpoints really run. The lists above are framework inferences, and `com.acme.*` libraries may add more. | Non-production `/actuator/health` response with details. The facade is configured to show them; the API isn't. |
| U9 | Whether `acme.security.ssl.enabled`, true for the API and facade in system, uat and prod, turns on TLS on the application port. That would affect an HTTP check. No consumer is in source [source:repo-file\|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml\|ref:L49-L55\|observed:2026-12-28]. | Library source; Morgan Chen |

## Evidence block

```yaml
capability: health_reporting
repositories:
  apm9999999-zzt-api: {applicability: present, activation: active, mechanisms: [actuator_health, pcf_port_check], consumers: [{file: src/main/resources/bootstrap.yml}, {file: src/main/java/com/acme/zzt/ResourceServerConfiguration.java}, {file: manifest-system.yml}, {file: manifest-uat.yml}, {file: manifest-prod.yml}]}
  apm9999999-zzt-eureka-server: {applicability: present, activation: active, mechanisms: [pcf_port_check], consumers: [{file: manifest.yml}]}
  apm9999999-zzt-facade-api: {applicability: present, activation: active, mechanisms: [actuator_health], consumers: [{file: src/main/resources/bootstrap.yml}, {file: manifest-system.yml}, {file: manifest-uat.yml}, {file: manifest-prod.yml}]}
  apm9999999-zzt-restapi-client: {applicability: present, activation: active, mechanisms: [pcf_port_check], consumers: [{file: manifest.yml}]}
  apm9999999-zzt-ui: {applicability: present, activation: active, mechanisms: [pcf_port_check], consumers: [{file: manifest.yml}]}
  apm9999999-zzt-zuul-server: {applicability: present, activation: active, mechanisms: [actuator_health, pcf_port_check], consumers: [{file: src/main/resources/bootstrap.yml}, {file: manifest.yml}]}
```
