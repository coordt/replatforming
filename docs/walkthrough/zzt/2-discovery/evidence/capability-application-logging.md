# ZZT application logging evidence

## Scope and provenance

First run, observed 2026-12-28.
Scope comes from `tla_info.yaml`: six application repositories, one infrastructure repository
and one isolation-zone repository [source:tla-artifact|path:workspace/data/zzt/tla_info.yaml|ref:application_repos|observed:2026-12-28].

- All six application repositories are checked out under `workspace/` and were inspected with text search
  (source, tests, configuration, manifests, build files and workflows).
- `apm9999999-zzt-infrastructure` and `apm9999999-zzt-isolation-zone` don't exist yet and were skipped
  [source:tla-artifact|path:workspace/data/zzt/evidence/inventory-repositories.md|ref:not-in-the-listing|observed:2026-12-28].
- Nothing was built or run, and no PCF settings, log stream or packaged library was available.
  The tables describe source defaults, not effective environment values.
- "Default" in the Framework column means that Spring Boot logs through Logback to the console unless told otherwise.
  This is framework behavior, inferred from the absence of any other setting.

**Result:** four Spring Boot repositories log to the console, all in plain text.
No repository contains a Logback, Log4j or Log4j 2 configuration file, a `logging.file` or `logging.path` setting,
a file or syslog appender, or a `syslog_drain_url`.
Logging in the packaged REST client and in the UI's web server can't be seen from source.
This agrees with the runtime notes in the description inventory [source:tla-artifact|path:workspace/data/zzt/evidence/inventory-description.md|ref:Logging|observed:2026-12-28].

The solution design says security logs will go to the "GTM log analytics workspace"
and that application logging "will also be done"; it gives no destination or format for the application logs
[source:sdd|path:workspace/data/zzt/evidence/zzt-sdd.md|ref:L220-L224|observed:2026-12-28].

## apm9999999-zzt-api

| Destination | Framework | Configuration | Format | Evidence |
| --- | --- | --- | --- | --- |
| Console, active | Spring Boot 2.1.9 default (Logback) | `bootstrap.yml`: root and `com.acme.zzt` at `INFO`; no profile overrides them | Plain text, custom `logging.pattern.console` | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap.yml\|ref:L39-L44\|observed:2026-12-28] [source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L26\|observed:2026-12-28] |
| ESAPI logger, routed to SLF4J; use not established | ESAPI `Slf4JLogFactory` | `ESAPI.properties`: application name, server IP, user and client information are switched on | Set by the console pattern if used | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/resources/ESAPI.properties\|ref:L5\|observed:2026-12-28] [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/resources/ESAPI.properties\|ref:L54-L60\|observed:2026-12-28] |

- The application's own Java classes contain no logger, `System.out`, `System.err` or `printStackTrace` call.
  Its console output comes from the framework and libraries.
- The HTTP validation library is told to log violations for headers, parameters, cookies, bodies, paths, queries,
  uploads and responses [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/appsec/appsec_framework_config.properties|ref:logViolations|observed:2026-12-28].

## apm9999999-zzt-eureka-server

| Destination | Framework | Configuration | Format | Evidence |
| --- | --- | --- | --- | --- |
| Console, active | Spring Boot 2.1.2 default (Logback); SLF4J in `RegistryApplication` | `application.yml`: root `INFO`, Eureka packages `WARN` | Plain text, framework default pattern | [source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/src/main/resources/application.yml\|ref:L18-L22\|observed:2026-12-28] [source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/src/main/java/com/acme/zzt/RegistryApplication.java\|ref:L13-L22\|observed:2026-12-28] [source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/build.gradle\|ref:L12\|observed:2026-12-28] |
| File `ESAPI_logging_file`, declared; no appender found | ESAPI `Log4JLogFactory` (Log4j 1) | `ESAPI.properties`: file name and maximum size | Not declared | [source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/src/main/resources/ESAPI.properties\|ref:L10\|observed:2026-12-28] [source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/src/main/resources/ESAPI.properties\|ref:L55-L56\|observed:2026-12-28] |

- Levels by profile: `local`, `system` and `uat` set root `INFO` and `com.acme.zzt` `DEBUG`
  [source:repo-file|path:workspace/apm9999999-zzt-eureka-server/src/main/resources/application-uat.yml|ref:L6-L9|observed:2026-12-28];
  `prod` sets root `WARN` and `com.acme.zzt` `INFO`
  [source:repo-file|path:workspace/apm9999999-zzt-eureka-server/src/main/resources/application-prod.yml|ref:L6-L9|observed:2026-12-28].
- The only log statement in the application's own code is one startup message.
- The log file setting is the only sign of file logging in the TLA.
  The repository declares no ESAPI or Log4j dependency and has no Log4j configuration; see U2.
- The HTTP validation library is told to log violations
  [source:repo-file|path:workspace/apm9999999-zzt-eureka-server/src/main/resources/appsec/appsec_framework_config.properties|ref:L3|observed:2026-12-28].

## apm9999999-zzt-facade-api

| Destination | Framework | Configuration | Format | Evidence |
| --- | --- | --- | --- | --- |
| Console, active | Spring Boot 2.1.2 default (Logback) | `bootstrap.yml`: root and `com.acme.zzt` at `INFO`; no profile overrides them | Plain text, framework default pattern | [source:repo-file\|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml\|ref:L45-L48\|observed:2026-12-28] [source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L5\|observed:2026-12-28] |
| ESAPI logger, routed to `java.util.logging`; use not established | ESAPI `JavaLogFactory` | `ESAPI.properties`: application name; no file name or `java.util.logging` configuration | Not declared | [source:repo-file\|path:workspace/apm9999999-zzt-facade-api/src/main/resources/ESAPI.properties\|ref:L4\|observed:2026-12-28] [source:repo-file\|path:workspace/apm9999999-zzt-facade-api/src/main/resources/ESAPI.properties\|ref:L19-L20\|observed:2026-12-28] |

- The application's own Java classes contain no log statement.

## apm9999999-zzt-restapi-client

Logging: none found in source.
The repository has no application source. It deploys the external artifact `com.acme.security:acme-restapi-client:3.0.5`
[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/gradlebuild/dependencies.gradle|ref:L3|observed:2026-12-28], which was not available; see U1.

## apm9999999-zzt-ui

| Destination | Framework | Configuration | Format | Evidence |
| --- | --- | --- | --- | --- |
| Browser console, active; this is not server stdout | `console.info` and `console.error` | `src/utils/logger.js`; no level setting | Plain text with a `[zzt-ui]` prefix | [source:repo-file\|path:workspace/apm9999999-zzt-ui/src/utils/logger.js\|ref:L2-L3\|observed:2026-12-28] |
| Web server (nginx) access and error logs: unknown | nginx, assumed to come from `java_static_app_buildpack` | The nginx include has no `access_log` or `error_log` | Unknown | [source:repo-file\|path:workspace/apm9999999-zzt-ui/nginx/conf/includes/ngnix.conf\|ref:L1-L11\|observed:2026-12-28] [source:repo-file\|path:workspace/apm9999999-zzt-ui/manifest.yml\|ref:L4\|observed:2026-12-28] |

- The browser gets one startup message [source:repo-file|path:workspace/apm9999999-zzt-ui/src/index.js|ref:L19|observed:2026-12-28] and the message of any uncaught saga error
  [source:repo-file|path:workspace/apm9999999-zzt-ui/src/state/store.js|ref:L15|observed:2026-12-28].
  No code in the repository sends these to a server, so operators can't read them there.

## apm9999999-zzt-zuul-server

| Destination | Framework | Configuration | Format | Evidence |
| --- | --- | --- | --- | --- |
| Console, active | Spring Boot 2.1.4 default (Logback) | `bootstrap.yml`: root `INFO`, `com.netflix.zuul` `WARN` | Plain text; custom `logging.pattern.console` in the `cloud` profile only | [source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L64-L67\|observed:2026-12-28] [source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap-cloud.yml\|ref:L1-L4\|observed:2026-12-28] [source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/build.gradle\|ref:L3\|observed:2026-12-28] |
| ESAPI logger, routed to SLF4J; use not established | ESAPI `Slf4JLogFactory` | `ESAPI.properties`: application name | Set by the console pattern if used | [source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/ESAPI.properties\|ref:L5\|observed:2026-12-28] [source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/ESAPI.properties\|ref:L26-L27\|observed:2026-12-28] |

- `com.acme.zzt` is `DEBUG` in `uat` [source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap-uat.yml|ref:L24-L26|observed:2026-12-28]
  and `WARN` in `prod` [source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap-prod.yml|ref:L24-L26|observed:2026-12-28].
  The application's own Java classes contain no log statement.
- The Gradle deployment activates `cloud` and the environment's profile
  [source:repo-file|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle|ref:L37|observed:2026-12-28].
  `manifest.yml` activates only `cloud`, so a push with it would skip both levels
  [source:repo-file|path:workspace/apm9999999-zzt-zuul-server/manifest.yml|ref:L14|observed:2026-12-28].
- The HTTP validation library is told to log violations
  [source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/security/security_framework_config.properties|ref:L3|observed:2026-12-28].

## Unknowns and conflicts

U1 and U3 leave a repository `unknown` in the evidence block, so each fails the discovery phase gate until answered.

| ID | Unknown | Repositories | Needed |
| --- | --- | --- | --- |
| U1 | Whether and where the packaged REST client logs | `apm9999999-zzt-restapi-client` | The `acme-restapi-client` 3.0.5 JAR or its documentation, or `cf logs` output; owner of that artifact |
| U2 | Whether ESAPI writes `ESAPI_logging_file`. The file name is set, but nothing found in source attaches it, and the ESAPI version isn't visible. If it is written, `file_appender` must be added to the evidence block. | `apm9999999-zzt-eureka-server` | Resolved dependency list and the `acme-appsec-pcf` 6.2.0 source, or a file listing from a running container |
| U3 | Where the web server's access and error logs go | `apm9999999-zzt-ui` | The nginx configuration in `java_static_app_buildpack`, or `cf logs` output; buildpack owner |
| U4 | Whether a syslog drain is bound in PCF. Every repository except the UI declares a binding to `acme-observability`. The one documented creation command gives that service `endpoint` and `token` credentials and no drain URL [source:repo-file\|path:workspace/apm9999999-zzt-restapi-client/README.md\|ref:L41-L51\|observed:2026-12-28], but the service that exists in PCF may differ, or another drain may be bound. | All | `cf services` and the definition of `acme-observability` in each space, without credential values; platform team |
| U5 | Whether a library or an environment setting changes the console default, for example a Logback file inside an `acme-*` JAR, a `LOGGING_*` variable, or a Config Server | The four Spring Boot repositories | Library contents and the environment variable names of the running apps; Morgan Chen |
| U6 | Which HTTP validation and ESAPI messages count as the security logs that the solution design sends to a separate workspace, and whether they contain user or client data | The four Spring Boot repositories | Sample violation log lines with personal data removed; security owner |

No conflict was found between this report and the existing evidence.

`active` for the four Spring Boot repositories rests on source defaults, subject to U2, U4 and U5.

## Settled after the first run

Updated 2027-01-11 from `discovery-answers.md`.
The sections above are unchanged and show what the source alone said.

| Repository | Why the evidence block changed |
| --- | --- |
| `apm9999999-zzt-ui` | Answer 7: the static buildpack logs to the console. |
| `apm9999999-zzt-restapi-client` | The repository only deploys somebody else's artifact and configures no logging itself. |

## Evidence block

```yaml
capability: application_logging
repositories:
  apm9999999-zzt-api: {applicability: present, activation: active, mechanisms: [console], consumers: [{file: src/main/resources/bootstrap.yml}]}
  apm9999999-zzt-eureka-server: {applicability: present, activation: active, mechanisms: [console], consumers: [{file: src/main/resources/application.yml}, {file: src/main/java/com/acme/zzt/RegistryApplication.java}]}
  apm9999999-zzt-facade-api: {applicability: present, activation: active, mechanisms: [console], consumers: [{file: src/main/resources/bootstrap.yml}]}
  apm9999999-zzt-restapi-client: {applicability: absent}
  apm9999999-zzt-ui: {applicability: present, activation: active, mechanisms: [console], consumers: [{file: manifest.yml}]}
  apm9999999-zzt-zuul-server: {applicability: present, activation: active, mechanisms: [console], consumers: [{file: src/main/resources/bootstrap.yml}, {file: src/main/resources/bootstrap-cloud.yml}]}
```
