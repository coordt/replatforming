# ZZT repository descriptions

Source: the checkouts under `workspace/`, read by text search. Nothing was built or run.
Paths are relative to each repository's root.
All six repositories in `tla_info.yaml` (`application_repos`) are described.
The infrastructure and isolation zone repositories are not described: they don't exist yet.

These apply to all six repositories:

- None has a Dockerfile, Containerfile, Helm chart or image build step.
  The container images named in some workflows are CI build environments only.
- No source or configuration sets up graceful shutdown (no `@PreDestroy`, shutdown hook, lifecycle bean or `server.shutdown`).
  Spring Boot 2.1 has neither built-in graceful shutdown nor liveness/readiness health groups; both arrived in 2.3.
- Several `com.acme.*` libraries aren't available as source, so behavior they add is unknown.

## apm9999999-zzt-api

**Type:** App service

**Runtime:** Java 8 (`sourceCompatibility = 1.8`; `JBP_CONFIG_OPEN_JDK_JRE` asks for 1.8 in the system, uat and prod manifests). Gradle wrapper 6.3; the README says 6.0.1.

**Framework:** Spring Boot 2.1: plugin 2.1.8.RELEASE, dependency BOM 2.1.9.RELEASE. Spring Cloud Greenwich.RELEASE.

**Is container ready?:** No. There is no Dockerfile. It builds an executable Spring Boot JAR that is pushed with `java_buildpack_offline`.

**Has probes?:** Partly. Actuator exposes only `/actuator/health`, which `ResourceServerConfiguration` permits without authentication. There are no separate liveness and readiness endpoints. The manifests don't set an HTTP health check.

**Summary:** REST API under `/api/**` for widgets, orders, ledgers, workflows, reports, notifications and reference data, backed by Oracle through JPA. It also calls other HTTP services, an LDAP directory and an external job scheduler.

- **PCF dependencies:** `com.acme.security.pcf:acme-appsec-pcf:6.2.0`, `vcap.*` placeholders in the bootstrap files, bound services in the manifests, and the Cloud Foundry Gradle plugin. It registers with Eureka through `spring-cloud-starter-netflix-eureka-client`.
- **Eureka name:** it registers under its PCF application name, such as `apm9999999-zzt-api-prod`. The Zuul server and the facade look for `zzt-api`. No setting that connects the two names was found; the facade has a fallback URL.
- **Logging:** stdout, by Spring Boot's default. `bootstrap.yml` sets a console pattern; there is no log file setting or Logback/Log4j file. The application's own classes don't write any log messages.
- **Shutdown:** no handling is evident.
- **Local filesystem:** `utils/SpreadsheetExporter` writes `.xlsx` files to `java.io.tmpdir` through `TempFileFactory`, whose comment says nothing removes them. Only a test calls the exporter, so no running code path to it was found. `ESAPI.properties` names `/tmp/esapi-upload` and `/tmp` as upload folders; no upload handling was found.
- **In-process state:** none found. `SchedulingConfig` enables scheduling, but there is no `@Scheduled` method.
- **Keystores:** the system, uat and prod profiles enable SSL with `classpath:keystore-<env>.jks`. Those files are not in the repository.
- **Database connections:** `dao/DataSourceConfig` creates an unpooled `DriverManagerDataSource`, although the profiles contain Hikari pool settings.

## apm9999999-zzt-eureka-server

**Type:** App service (service registry)

**Runtime:** Java 8 (`sourceCompatibility = 1.8`). CI also builds it on Java 17. Gradle wrapper 4.6; CI uses 6.9.

**Framework:** Spring Boot 2.1.2.RELEASE, Spring Cloud Greenwich.SR1. The Eureka server appears to come from `com.acme.platform.starter:acme-registry-bootstrap:1.0.6-RELEASE`: the repository declares no Netflix Eureka server dependency and has no `@EnableEurekaServer`.

**Is container ready?:** No. There is no Dockerfile. It builds an executable Spring Boot JAR that is pushed with `java_buildpack`.

**Has probes?:** Uncertain. `bootstrap.yml` enables the health endpoint, but Actuator isn't a declared dependency, so it would have to come from a library. `WebSecurityConfig` doesn't exempt `/actuator/health`, so it probably needs authentication. There are no separate liveness and readiness endpoints, and the manifest sets no HTTP health check.

**Summary:** Netflix Eureka registry for the ZZT services, on port 8761. The repository holds two small classes and configuration.

- **PCF dependencies:** `acme-appsec-pcf:6.2.0`, `vcap.*` placeholders, bound services, and the Cloud Foundry Gradle plugin.
- **Logging:** stdout, by Spring Boot's default. No log file setting or logging configuration file was found.
- **Shutdown:** no handling is evident.
- **Local filesystem:** no file access in source. `ESAPI.properties` names `/tmp/upload` and `/tmp/upload-temp`.
- **In-process state:** a Eureka server keeps its registry in memory. Registration with and fetching from other Eureka servers are both off, while `gradlebuild/config.groovy` asks for 2 instances in uat and 3 in prod. No peer replication setup is visible, so instances may hold different registrations.
- **Keystores:** the uat and prod profiles name `classpath:keystore/zzt-<env>.jks`. Those files are not in the repository.
- **Developer tooling:** `spring-boot-devtools` is a regular `compile` dependency.

## apm9999999-zzt-facade-api

**Type:** App service

**Runtime:** Java 8 (`sourceCompatibility = 1.8`). Gradle wrapper 4.8.1; CI uses 6.9.

**Framework:** Spring Boot 2.1.2.RELEASE libraries, held there by a resolution rule; the build plugin is 2.1.8.RELEASE. Spring Cloud Greenwich.RELEASE.

**Is container ready?:** No. There is no Dockerfile. It builds an executable Spring Boot JAR (`zzt-facade-api.jar`) that is pushed with `java_buildpack_offline`.

**Has probes?:** Partly. All manifests use `/actuator/health` as the PCF HTTP health check. `ResourceServerConfiguration` requires authentication for every request and doesn't exempt that path; whether a library such as `acme-management-guard` does is unknown. There are no separate liveness and readiness endpoints.

**Summary:** REST facade for widgets, orders, ledgers and jobs. It has its own Oracle access through JPA, calls `zzt-api` for widget data, and starts jobs in an external scheduler.

- **PCF dependencies:** `acme-appsec-pcf:6.2.0`, `vcap.*` placeholders, bound services, and the Cloud Foundry Gradle plugin. It is a Eureka client.
- **Logging:** stdout, by Spring Boot's default. No log file setting or logging configuration file was found. The application's own classes don't write any log messages.
- **Shutdown:** no handling is evident.
- **Local filesystem:** no file access found in the main source.
- **In-process state:** none found. It logs in to the scheduler again for each job.
- **Actuator exposure:** every web endpoint is exposed (`include: "*"`) and health details are always shown.
- **Keystores:** SSL is enabled in the system, uat and prod profiles with a placeholder keystore name, `REPLACE_ME.jks`. No keystore is in the repository.
- **Database connections:** `dao/DataSourceConfig` creates an unpooled `DriverManagerDataSource`, although the profiles contain Hikari pool settings.

## apm9999999-zzt-restapi-client

**Type:** Deployment wrapper (no application source)

**Runtime:** Java. The repository sets no target version; CI builds in a Java 8 image. Gradle wrapper 3.5.

**Framework:** Unknown. The deployed artifact, `com.acme.security:acme-restapi-client:3.0.5`, isn't in the repository. The README starts it with `--spring.profiles.active`, which suggests Spring Boot.

**Is container ready?:** No. There is no Dockerfile. The build fetches a prebuilt JAR and pushes it to Cloud Foundry.

**Has probes?:** Unknown. They would be in the external JAR. The manifest sets no HTTP health check.

**Summary:** Downloads, packages and deploys an external REST API testing client. Whether anyone still uses it can't be seen in source.

- **PCF dependencies:** the Cloud Foundry Gradle plugin, a random route, and two user-provided services, `acme-client-service` and `acme-observability`. The README documents the client's settings as `vcap.services.*` keys, including a keystore.
- **Logging, shutdown and local filesystem:** unknown, because the code is in the external JAR.

## apm9999999-zzt-ui

**Type:** Web frontend (static single-page application)

**Runtime:** JavaScript, built into static files. The nginx include suggests nginx serves them. `package.json` asks for Node 8 or later and npm 6 or later for the build, which runs `yarn`. Gradle wraps the build; CI uses Gradle 6.9 and there is no wrapper.

**Framework:** React ^17.0.1 with Redux, Redux-Saga and React Router 5. The build tool is the internal `acme-ui-build`, which `package.json` doesn't declare directly.

**Is container ready?:** No. There is no Dockerfile. The build makes a zip with `public/` and `nginx/` folders, pushed with `java_static_app_buildpack`. The repository has only an nginx include file (`nginx/conf/includes/ngnix.conf`, spelled that way), not a complete server configuration: the port and main settings come from elsewhere, presumably the buildpack.

**Has probes?:** No. There is no health location in the nginx file. Unknown paths outside `/static/` return `index.html`, so a request to a made-up health path would succeed without checking anything.

**Summary:** Browser client for the ZZT workflow application, with pages for widgets, orders and administration.

- **PCF dependencies:** the static buildpack and the Cloud Foundry Gradle plugin.
- **Logging:** the application logs to the browser console. The nginx include sets no access or error log, so where the server logs go isn't visible.
- **Shutdown:** no handling is evident; it would depend on the nginx setup.
- **Local filesystem:** no server-side writes are visible. User preferences are kept in the browser's `localStorage`.
- **Environment set at build time:** `ACME_APP_MODE` is set when the UI is built and defaults to `production`. The CI build doesn't set another value, whichever environment it deploys to.
- **Backend paths:** the UI calls `/zzt-api/...`, `/zzt-facade-api/...` and `/zzt-gateway/...` on its own origin and expects a gateway to route them. The nginx file has no proxy rules, and the routes in `apm9999999-zzt-zuul-server` are `/api/**`, `/facade/**` and `/ui/**`. What routes the UI's paths today is unknown.
- **Unpinned dependencies:** no lock file is in the repository.

## apm9999999-zzt-zuul-server

**Type:** App service (API gateway)

**Runtime:** Java 8 (`sourceCompatibility = '1.8'`). Gradle wrapper 5.0; CI uses 6.9.

**Framework:** Spring Boot 2.1.4.RELEASE, Spring Cloud Greenwich.SR1, Netflix Zuul (`@EnableZuulProxy`) with the internal `acme-edge-starter:1.0.7-RELEASE`.

**Is container ready?:** No. There is no Dockerfile. It builds an executable Spring Boot JAR that is pushed with `java_buildpack_offline`.

**Has probes?:** Partly. Actuator's `health` and `info` endpoints are exposed. By default `WebSecurityConfig` permits only `/actuator/info` without authentication; how the library's access decision manager treats `/actuator/health` is unknown. There are no separate liveness and readiness endpoints, and the manifest sets no HTTP health check.

**Summary:** Gateway that routes `/api/**` to `zzt-api` and `/facade/**` to `zzt-facade-api` through Eureka, and `/ui/**` to the UI's URL. It also applies OAuth2 resource-server security, CSRF cookies and a content security policy. The repository holds three classes and configuration; it has no custom Zuul filters, but `acme-edge-starter` may add some.

- **PCF dependencies:** `vcap.*` placeholders, bound services, and a Cloud Foundry Gradle plugin that is applied only with `-PcfDeploy`. It depends on Eureka to find the two APIs.
- **Logging:** stdout, by Spring Boot's default. `bootstrap-cloud.yml` sets a console pattern. No log file setting or logging configuration file was found.
- **Shutdown:** no handling is evident.
- **Local filesystem:** no file access found.
- **In-process state:** none found in source. The CSRF token is kept in a cookie.
- **Keystores:** the uat and prod profiles name key and trust stores under `classpath:keystore/`. Those files are not in the repository.
