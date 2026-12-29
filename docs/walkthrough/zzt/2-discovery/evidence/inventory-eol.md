# ZZT EOL and end-of-support items

Observed 2026-12-28, from the checkouts under `workspace/` and the vendor pages cited with each item.
Nothing was built, so versions are the declared ones.
`cgc` isn't installed; the repositories were searched as text.

## Summary

The five repositories other than `apm9999999-zzt-restapi-client` contain confirmed end-of-life application or front-end dependencies.
`apm9999999-zzt-restapi-client` holds only a build wrapper, and the artifact it deploys can't be inspected from here.

Two results differ from what the item names suggest:

- **Java 8 isn't end of life.** Temurin 8 gets updates until at least December 2032.
  It is still below the Java 17 and Java 21 baseline.
- **Eureka isn't retired.** Only the 2.1.x version in use is out of support.
  Zuul 1, Hystrix and Ribbon are the retired Netflix components.

**The upgrade baseline has its own lifecycle problem.**
`reference/readiness-checks.yaml` expects Spring Boot 2.7 and then 3.5.
Open source support ended on 2023-06-30 for 2.7 and on 2026-06-30 for 3.5.
Commercial support runs to 2029-06-30 and 2032-06-30.
Source: [Spring support generations, spring-boot](https://api.spring.io/projects/spring-boot/generations), observed 2026-12-28.

### Version upgrades

| Item | Repositories | Lifecycle status |
| --- | --- | --- |
| Java 8 | all six (build only in `ui`; CI container only in `restapi-client`) | Supported, below the baseline |
| Spring Boot 2.1.x | `api`, `eureka-server`, `facade-api`, `zuul-server` | Confirmed end of support |
| Spring Cloud Greenwich | `api`, `eureka-server`, `facade-api`, `zuul-server` | Confirmed end of support |
| Gradle 3.5 to 6.9 | all six | Confirmed EOL |
| GitHub Actions on Node.js 12 or 16 | all six | Confirmed end of support |
| ESLint 7, React Router 5 | `ui` | Confirmed EOL, confirmed end of support |
| Gradle Avro plugin | `api` | Confirmed EOL |

### Architectural replacements

| Item | Repositories | Lifecycle status |
| --- | --- | --- |
| Zuul 1, Hystrix, Ribbon | `zuul-server` | Confirmed EOL in Spring Cloud |
| Spring Security OAuth | `api`, `facade-api`, `zuul-server` | Confirmed EOL |
| Jasypt | `api` | Confirmed EOL |
| Eureka registry and its clients | server in `eureka-server`; clients in `api`, `facade-api`, `zuul-server` | 2.1.x is out of support; the product is supported |
| PCF bindings, buildpacks and deployment plugins | all six | Unknown |

### Checked and not found

No repository declares Spring Cloud Connectors.
No use of route services, `cf ssh` or buildpack-injected certificates was found.
The buildpack may still add libraries at staging, which the repositories can't show.

## apm9999999-zzt-api

- EOL items found:
  - Java: 8 (source, target, CI image and deployed JRE)
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/build.gradle|ref:L16-L17|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/manifest-prod.yml|ref:L11|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/.github/workflows/zzt-api.yml|ref:L16|observed:2026-12-28]`
    - Lifecycle status: Supported, depending on the vendor. Eclipse Temurin 8 gets updates until at least December 2032; Oracle Premier Support for Java 8 ended in March 2022 and Extended Support ends in December 2030
    - Lifecycle evidence source: [Adoptium support roadmap](https://adoptium.net/support/); [Oracle Java SE support roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html), observed 2026-12-28
    - Migration impact: Java 8 is below the Azure baseline in `reference/readiness-checks.yaml` (Java 17, then Java 21). The gap is the baseline, not an expired runtime.
    - Latest version or target: Java 25 is the newest LTS. Java 21 is supported by Temurin until at least September 2031
    - Latest-version source: [Adoptium support roadmap](https://adoptium.net/support/), observed 2026-12-28
  - Spring Boot: 2.1.8 plugin with a 2.1.9 BOM and build classpath
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/build.gradle|ref:L3|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:L7|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:L26|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support (open source 2019-10-31, commercial 2021-01-31)
    - Lifecycle evidence source: [Spring support generations, spring-boot](https://api.spring.io/projects/spring-boot/generations), observed 2026-12-28
    - Migration impact: No security fixes from any Spring channel. Boot 2.1 is documented as compatible only up to Java 12, so it must move with the Java version. Spring Framework 5.1 and Spring Security 5.1 come with it and are also out of support.
    - Latest version or target: 4.2.1 is the latest release. 3.5.x, the baseline in `reference/readiness-checks.yaml`, left open source support on 2026-06-30 and has commercial support until 2032-06-30
    - Latest-version source: [Spring Boot releases](https://github.com/spring-projects/spring-boot/releases); [Spring support generations, spring-boot](https://api.spring.io/projects/spring-boot/generations); [Spring Boot 2.1.9 system requirements](https://docs.spring.io/spring-boot/docs/2.1.9.RELEASE/reference/html/getting-started-system-requirements.html), observed 2026-12-28
  - Spring Cloud: Greenwich.RELEASE
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:L27|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support (open source 2019-10-31, commercial 2021-01-31)
    - Lifecycle evidence source: [Spring support generations, spring-cloud](https://api.spring.io/projects/spring-cloud/generations), observed 2026-12-28
    - Migration impact: The release train is tied to the Boot version, so both move together. Later trains drop the Zuul, Hystrix and Ribbon modules.
    - Latest version or target: 2026.0.x is the newest generation, with open source support until 2027-12-31
    - Latest-version source: [Spring support generations, spring-cloud](https://api.spring.io/projects/spring-cloud/generations), observed 2026-12-28
  - Spring Cloud Contract Gradle plugin: 2.2.5
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/build.gradle|ref:L8|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support (its Hoxton release train: open source 2021-05-31, commercial 2022-08-31). That 2.2.x belongs to Hoxton is taken from the matching Spring Cloud Netflix 2.2.x dates
    - Lifecycle evidence source: [Spring support generations, spring-cloud](https://api.spring.io/projects/spring-cloud/generations), observed 2026-12-28
    - Migration impact: Test-only, but it belongs to a newer release train than the Greenwich BOM beside it, and it has to follow the Spring Cloud upgrade.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
  - Spring Security OAuth and its Boot auto-configuration: 2.1.0; `@EnableResourceServer`, and `OAuth2RestTemplate` in ten client classes
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:L35|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/ZztApiApplication.java|ref:L13|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/ResourceServerConfiguration.java|ref:L6|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/clients/AuditClient.java|ref:L5|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL (May 2022). The announcement gives the Spring Boot 2 auto-configuration project the same end date
    - Lifecycle evidence source: [End-of-Life for Spring Security OAuth](https://spring.io/blog/2020/05/07/end-of-life-for-spring-security-oauth); [spring-security-oauth README](https://github.com/spring-attic/spring-security-oauth), observed 2026-12-28
    - Migration impact: The token validation and outbound token code is written against this library, so it is rewritten, not version-bumped.
    - Latest version or target: Replaced by the OAuth2 client and resource server support in Spring Security
    - Latest-version source: [spring-security-oauth README](https://github.com/spring-attic/spring-security-oauth), observed 2026-12-28
  - Eureka client: 2.1.0
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:L33|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/ZztApiApplication.java|ref:L12|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap.yml|ref:L18-L26|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support for the 2.1.x client line (open source 2019-10-31, commercial 2021-01-31). Eureka itself is Supported: current Spring Cloud Netflix lines still ship it, and it was excluded from the 2018 maintenance-mode list
    - Lifecycle evidence source: [Spring support generations, spring-cloud-netflix](https://api.spring.io/projects/spring-cloud-netflix/generations); [Spring Cloud Greenwich.RC1 announcement](https://spring.io/blog/2018/12/12/spring-cloud-greenwich-rc1-available-now), observed 2026-12-28
    - Migration impact: Only the version is expired. The dependency on a running registry is an architectural coupling that the version upgrade doesn't remove.
    - Latest version or target: Spring Cloud Netflix 5.1.x is the newest generation
    - Latest-version source: [Spring support generations, spring-cloud-netflix](https://api.spring.io/projects/spring-cloud-netflix/generations), observed 2026-12-28
  - Spring Cloud Config client: starter from Greenwich; its settings are commented out in `bootstrap.yml` and it is disabled in the local profile
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:L40|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap.yml|ref:L9-L12|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-local.yml|ref:L3-L5|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support for the 2.1.x client line (open source 2019-10-31, commercial 2021-01-31). Spring Cloud Config itself is Supported
    - Lifecycle evidence source: [Spring support generations, spring-cloud-config](https://api.spring.io/projects/spring-cloud-config/generations); [Spring support generations, spring-cloud](https://api.spring.io/projects/spring-cloud/generations), observed 2026-12-28
    - Migration impact: The dependency is present but its use looks inactive. Confirm that before treating a Config Server as a runtime dependency.
    - Latest version or target: Spring Cloud Config 5.1.x is the newest generation
    - Latest-version source: [Spring support generations, spring-cloud-config](https://api.spring.io/projects/spring-cloud-config/generations), observed 2026-12-28
  - Gradle wrapper: 6.3 (the README says 6.0.1)
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/gradle/wrapper/gradle-wrapper.properties|ref:L3|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/README.md|ref:L7|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL (older than the previous major version, 8)
    - Lifecycle evidence source: [Gradle release end-of-life policy](https://docs.gradle.org/current/userguide/feature_lifecycle.html), observed 2026-12-28
    - Migration impact: Gradle needs 7.3 or later to run on Java 17 and 8.5 or later to run on Java 21, so this version can't launch on either. CI builds with this wrapper.
    - Latest version or target: 9.9.4 is current; 8.14.x is the last line of the previous major and gets critical fixes only
    - Latest-version source: [Gradle current version service](https://services.gradle.org/versions/current); [Gradle compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html); [Gradle release end-of-life policy](https://docs.gradle.org/current/userguide/feature_lifecycle.html), observed 2026-12-28
  - Gradle Avro plugin: `com.github.davidmc24.gradle.plugin` 1.0.0
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/build.gradle|ref:L9-L12|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/settings.gradle|ref:L15-L17|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL: the README is headed "End of life" and the repository is archived
    - Lifecycle evidence source: [gradle-avro-plugin repository](https://github.com/davidmc24/gradle-avro-plugin), observed 2026-12-28
    - Migration impact: The Avro sources are generated by this plugin, so it can block the Gradle upgrade.
    - Latest version or target: The code was donated to Apache Avro, which handles later releases
    - Latest-version source: [gradle-avro-plugin repository](https://github.com/davidmc24/gradle-avro-plugin), observed 2026-12-28
  - Jasypt: 1.9.3, used in `CredentialDecryptor`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:L45|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/CredentialDecryptor.java|ref:L3|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL: the README says the library is no longer maintained and the repository is archived
    - Lifecycle evidence source: [Jasypt repository](https://github.com/jasypt/jasypt), observed 2026-12-28
    - Migration impact: It decrypts credentials, so an unmaintained library sits on a security path.
    - Latest version or target: No newer release than 1.9.3; the project names no replacement
    - Latest-version source: [Jasypt repository](https://github.com/jasypt/jasypt), observed 2026-12-28
  - Node.js 18 in the CI image: read from the image name `java8-node18`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/.github/workflows/zzt-api.yml|ref:L16|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL (Node.js 18 ended on 2025-04-30)
    - Lifecycle evidence source: [Node.js release schedule](https://github.com/nodejs/Release/blob/main/schedule.json), observed 2026-12-28
    - Migration impact: It affects only the build image.
    - Latest version or target: Node.js 24 is in maintenance until 2028-04-30 and 26 is active LTS until 2029-04-30
    - Latest-version source: [Node.js release schedule](https://github.com/nodejs/Release/blob/main/schedule.json), observed 2026-12-28
  - Swagger annotations: 1.5.22
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:L48|observed:2026-12-28]`
    - Lifecycle status: Supported: the project's version table marks 1.5.22 as supported
    - Lifecycle evidence source: [Swagger Core 1.5 README](https://github.com/swagger-api/swagger-core/tree/1.5), observed 2026-12-28
    - Migration impact: It is the OpenAPI 2.0 generation of the annotations, on the `javax` side of the Jakarta change in Boot 3.
    - Latest version or target: 1.6.16 in this line; 2.2.56 in the OpenAPI 3 line
    - Latest-version source: [Swagger Core README](https://github.com/swagger-api/swagger-core), observed 2026-12-28
  - Oracle JDBC driver: `ojdbc8` 19.3.0.0
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:L34|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml|ref:L40|observed:2026-12-28]`
    - Lifecycle status: Supported: Oracle Database 19c, the driver's release family, has Premier Support to December 2029 and Extended Support to December 2032. The status of this early 19.3 patch is Unknown
    - Lifecycle evidence source: [Oracle JDBC FAQ](https://www.oracle.com/database/technologies/faq-jdbc.html), observed 2026-12-28
    - Migration impact: The SDD names PostgreSQL as the target database, so the driver and the `Oracle12cDialect` setting are database-migration items rather than lifecycle items.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
  - GitHub Actions: `actions/checkout@v2`, and the deprecated `::set-output` command
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/.github/workflows/zzt-api.yml|ref:L20-L22|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/.github/workflows/branch-build-plan.yml|ref:L12-L14|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support for the Node.js 12 runtime they use (April 2022). GitHub deprecated `set-output` in October 2022 and postponed its removal
    - Lifecycle evidence source: [GitHub notice on Node 12](https://github.blog/changelog/2023-06-13-github-actions-all-actions-will-run-on-node16-instead-of-node12-by-default/); [GitHub notice on set-output](https://github.blog/changelog/2022-10-11-github-actions-deprecating-save-state-and-set-output-commands/), observed 2026-12-28
    - Migration impact: The build pipeline depends on them. Whether they still run depends on the self-hosted runner version, which the repository doesn't state.
    - Latest version or target: `actions/checkout` v7.0.1; `actions/setup-java` v6.3.0; `actions/upload-artifact` v7.0.2
    - Latest-version source: [actions/checkout releases](https://github.com/actions/checkout/releases); [actions/setup-java releases](https://github.com/actions/setup-java/releases); [actions/upload-artifact releases](https://github.com/actions/upload-artifact/releases), observed 2026-12-28
  - Build plugins: Dependency Management 1.0.8 and 1.0.2; SonarQube 2.8
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/build.gradle|ref:L4|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/build.gradle|ref:L6|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:L8|observed:2026-12-28]`
    - Lifecycle status: Unknown for the versions used
    - Lifecycle evidence source: Unknown
    - Migration impact: Old build plugins can block the Gradle upgrade.
    - Latest version or target: Dependency Management plugin 1.1.7; SonarQube plugin 7.6.0.18749
    - Latest-version source: [Dependency Management plugin](https://plugins.gradle.org/plugin/io.spring.dependency-management); [SonarQube plugin](https://plugins.gradle.org/plugin/org.sonarqube), observed 2026-12-28
  - Cloud Foundry Gradle plugins: `cf-app` 2.3.0-rc.2, `cf-gradle-plugin` 1.1.3 and `ya-cf-app-gradle-plugin` 2.3.0-rc.6
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/build.gradle|ref:L5|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle|ref:L9-L10|observed:2026-12-28]`
    - Lifecycle status: Unknown. The last `cf-gradle-plugin` on Maven Central is 1.1.3, from June 2015, but no source states its status
    - Lifecycle evidence source: Unknown
    - Migration impact: It exists only to push to Cloud Foundry and has no role on a Kubernetes target.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
  - PCF-only dependencies: `vcap.*` lookups, bound services and the `java_buildpack_offline` buildpack
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap.yml|ref:L23-L26|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml|ref:L7|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-api/manifest-prod.yml|ref:L7-L16|observed:2026-12-28]`
    - Lifecycle status: Unknown: the repositories don't state the foundation or buildpack versions
    - Lifecycle evidence source: Unknown
    - Migration impact: These are architectural couplings to Cloud Foundry. Credentials, registry addresses and instance identity that arrive through them need another source on Azure.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
- Unknowns: resolved dependency versions, because nothing was built and the 2.1.8 plugin and 2.1.9 BOM disagree; lifecycle of Apache POI 4.1.0, Apache Avro 1.9.2, OpenAPI Generator 4.3.1 and the test libraries (no project end-of-support statement found); JRE vendor and patch behind `1.8.+`; which ESAPI version, if any, `ESAPI.properties` configures; lifecycle of the internal `com.acme` libraries.

## apm9999999-zzt-eureka-server

- EOL items found:
  - Java: 8 for source and target; CI also builds on 17
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/build.gradle|ref:L21-L22|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server.yml|ref:L13|observed:2026-12-28]`
    - Lifecycle status: Supported, depending on the vendor. Eclipse Temurin 8 gets updates until at least December 2032; Oracle Premier Support for Java 8 ended in March 2022 and Extended Support ends in December 2030
    - Lifecycle evidence source: [Adoptium support roadmap](https://adoptium.net/support/); [Oracle Java SE support roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html), observed 2026-12-28
    - Migration impact: Java 8 is below the Azure baseline in `reference/readiness-checks.yaml` (Java 17, then Java 21). The gap is the baseline, not an expired runtime.
    - Latest version or target: Java 25 is the newest LTS. Java 21 is supported by Temurin until at least September 2031
    - Latest-version source: [Adoptium support roadmap](https://adoptium.net/support/), observed 2026-12-28
  - Spring Boot: 2.1.2
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/build.gradle|ref:L12|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support (open source 2019-10-31, commercial 2021-01-31)
    - Lifecycle evidence source: [Spring support generations, spring-boot](https://api.spring.io/projects/spring-boot/generations), observed 2026-12-28
    - Migration impact: No security fixes from any Spring channel. Boot 2.1 is documented as compatible only up to Java 12, so it must move with the Java version. Spring Framework 5.1 and Spring Security 5.1 come with it and are also out of support.
    - Latest version or target: 4.2.1 is the latest release. 3.5.x, the baseline in `reference/readiness-checks.yaml`, left open source support on 2026-06-30 and has commercial support until 2032-06-30
    - Latest-version source: [Spring Boot releases](https://github.com/spring-projects/spring-boot/releases); [Spring support generations, spring-boot](https://api.spring.io/projects/spring-boot/generations); [Spring Boot 2.1.9 system requirements](https://docs.spring.io/spring-boot/docs/2.1.9.RELEASE/reference/html/getting-started-system-requirements.html), observed 2026-12-28
  - Spring Cloud: Greenwich.SR1
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/build.gradle|ref:L25|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/build.gradle|ref:L35|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support (open source 2019-10-31, commercial 2021-01-31)
    - Lifecycle evidence source: [Spring support generations, spring-cloud](https://api.spring.io/projects/spring-cloud/generations), observed 2026-12-28
    - Migration impact: The release train is tied to the Boot version, so both move together. Later trains drop the Zuul, Hystrix and Ribbon modules.
    - Latest version or target: 2026.0.x is the newest generation, with open source support until 2027-12-31
    - Latest-version source: [Spring support generations, spring-cloud](https://api.spring.io/projects/spring-cloud/generations), observed 2026-12-28
  - Eureka Server: version unresolved. No `@EnableEurekaServer` or Eureka dependency is declared here, so it probably comes from the internal `acme-registry-bootstrap` 1.0.6
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/gradlebuild/dependencies.gradle|ref:L2|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/src/main/resources/application.yml|ref:L33-L41|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support for the 2.1.x server line implied by the Greenwich BOM (open source 2019-10-31, commercial 2021-01-31). Eureka Server as a product is Supported, not retired
    - Lifecycle evidence source: [Spring support generations, spring-cloud-netflix](https://api.spring.io/projects/spring-cloud-netflix/generations); [Spring Cloud Greenwich.RC1 announcement](https://spring.io/blog/2018/12/12/spring-cloud-greenwich-rc1-available-now); [Spring Cloud Netflix reference](https://docs.spring.io/spring-cloud-netflix/reference/spring-cloud-netflix.html), observed 2026-12-28
    - Migration impact: Every ZZT Java service registers here, so its future is an architectural question. End of life alone doesn't force a replacement.
    - Latest version or target: Spring Cloud Netflix 5.1.x is the newest generation
    - Latest-version source: [Spring support generations, spring-cloud-netflix](https://api.spring.io/projects/spring-cloud-netflix/generations), observed 2026-12-28
  - Gradle wrapper: 4.6
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/gradle/wrapper/gradle-wrapper.properties|ref:L3|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server.yml|ref:L22|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL (older than the previous major version, 8)
    - Lifecycle evidence source: [Gradle release end-of-life policy](https://docs.gradle.org/current/userguide/feature_lifecycle.html), observed 2026-12-28
    - Migration impact: Gradle needs 7.3 or later to run on Java 17 and 8.5 or later to run on Java 21, so this version can't launch on either. CI runs Gradle 6.9 instead, which is also past end of life. The CI matrix pairs Gradle 6.9 with Java 17, a combination the Gradle matrix doesn't support.
    - Latest version or target: 9.9.4 is current; 8.14.x is the last line of the previous major and gets critical fixes only
    - Latest-version source: [Gradle current version service](https://services.gradle.org/versions/current); [Gradle compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html); [Gradle release end-of-life policy](https://docs.gradle.org/current/userguide/feature_lifecycle.html), observed 2026-12-28
  - Log4j 1 logger in the ESAPI configuration: `org.owasp.esapi.reference.Log4JLogFactory`; no Log4j or ESAPI dependency is declared, so its presence at run time is unconfirmed
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/src/main/resources/ESAPI.properties|ref:L10|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL (Log4j 1.x, 2015-08-05)
    - Lifecycle evidence source: [Apache Log4j 1.x](https://logging.apache.org/log4j/1.x/), observed 2026-12-28
    - Migration impact: The setting names a Log4j 1 logger that ESAPI removed in 2.5.0.0. After an ESAPI upgrade it would fail with a class-loading error.
    - Latest version or target: Apache Log4j 2 replaces Log4j 1; ESAPI 2.7.0.0 is the latest ESAPI release
    - Latest-version source: [Apache Log4j 1.x](https://logging.apache.org/log4j/1.x/); [ESAPI releases](https://github.com/ESAPI/esapi-java-legacy/releases); [ESAPI 2.5.0.0 release notes](https://github.com/ESAPI/esapi-java-legacy/blob/develop/documentation/esapi4java-core-2.5.0.0-release-notes.txt), observed 2026-12-28
  - JUnit 4: version managed by Boot; one test class
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/src/test/java/com/acme/zzt/RegistryApplicationTests.java|ref:L3-L4|observed:2026-12-28]`
    - Lifecycle status: Supported in maintenance mode: critical bugs and security issues only
    - Lifecycle evidence source: [JUnit 4 README](https://github.com/junit-team/junit4), observed 2026-12-28
    - Migration impact: Boot upgrades favor JUnit 5, so the one test class needs porting.
    - Latest version or target: JUnit 5 or later, developed in `junit-framework`
    - Latest-version source: [JUnit 4 README](https://github.com/junit-team/junit4), observed 2026-12-28
  - GitHub Actions: `actions/checkout@v3`, `actions/setup-java@v3` and `gradle/gradle-build-action@v2`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server.yml|ref:L15-L20|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support for the Node.js 16 runtime of the first two (its schedule ended in September 2023). `gradle/gradle-build-action` is archived and superseded by `gradle/actions/setup-gradle`
    - Lifecycle evidence source: [Node.js release schedule](https://github.com/nodejs/Release/blob/main/schedule.json); [gradle-build-action README](https://github.com/gradle/gradle-build-action), observed 2026-12-28
    - Migration impact: The build pipeline depends on them. Whether they still run depends on the self-hosted runner version, which the repository doesn't state.
    - Latest version or target: `actions/checkout` v7.0.1; `actions/setup-java` v6.3.0; `actions/upload-artifact` v7.0.2
    - Latest-version source: [actions/checkout releases](https://github.com/actions/checkout/releases); [actions/setup-java releases](https://github.com/actions/setup-java/releases); [actions/upload-artifact releases](https://github.com/actions/upload-artifact/releases), observed 2026-12-28
  - Build plugins: Dependency Management 1.0.2; SonarQube 2.8
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/build.gradle|ref:L13-L14|observed:2026-12-28]`
    - Lifecycle status: Unknown for the versions used
    - Lifecycle evidence source: Unknown
    - Migration impact: Old build plugins can block the Gradle upgrade.
    - Latest version or target: Dependency Management plugin 1.1.7; SonarQube plugin 7.6.0.18749
    - Latest-version source: [Dependency Management plugin](https://plugins.gradle.org/plugin/io.spring.dependency-management); [SonarQube plugin](https://plugins.gradle.org/plugin/org.sonarqube), observed 2026-12-28
  - Cloud Foundry Gradle plugin: `cf-gradle-plugin` 1.1.3
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/build.gradle|ref:L6|observed:2026-12-28]`
    - Lifecycle status: Unknown. The last `cf-gradle-plugin` on Maven Central is 1.1.3, from June 2015, but no source states its status
    - Lifecycle evidence source: Unknown
    - Migration impact: It exists only to push to Cloud Foundry and has no role on a Kubernetes target.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
  - PCF-only dependencies: `vcap.*` lookups, bound services and the `java_buildpack` buildpack
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/src/main/resources/application.yml|ref:L35|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/src/main/resources/bootstrap-system.yml|ref:L6|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/manifest.yml|ref:L7-L12|observed:2026-12-28]`
    - Lifecycle status: Unknown: the repositories don't state the foundation or buildpack versions
    - Lifecycle evidence source: Unknown
    - Migration impact: These are architectural couplings to Cloud Foundry. Credentials, registry addresses and instance identity that arrive through them need another source on Azure.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
- Unknowns: contents of `acme-registry-bootstrap` and `acme-appsec-pcf`, and so the resolved Eureka, ESAPI and Log4j versions; the deployed JRE version, vendor and patch, which the manifest doesn't set.

## apm9999999-zzt-facade-api

- EOL items found:
  - Java: 8
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/build.gradle|ref:L27-L28|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml|ref:L21|observed:2026-12-28]`
    - Lifecycle status: Supported, depending on the vendor. Eclipse Temurin 8 gets updates until at least December 2032; Oracle Premier Support for Java 8 ended in March 2022 and Extended Support ends in December 2030
    - Lifecycle evidence source: [Adoptium support roadmap](https://adoptium.net/support/); [Oracle Java SE support roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html), observed 2026-12-28
    - Migration impact: Java 8 is below the Azure baseline in `reference/readiness-checks.yaml` (Java 17, then Java 21). The gap is the baseline, not an expired runtime.
    - Latest version or target: Java 25 is the newest LTS. Java 21 is supported by Temurin until at least September 2031
    - Latest-version source: [Adoptium support roadmap](https://adoptium.net/support/), observed 2026-12-28
  - Spring Boot: 2.1.2 libraries, forced by a resolution rule, with the 2.1.8 plugin
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/build.gradle|ref:L14|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:L5|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:L15-L21|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support (open source 2019-10-31, commercial 2021-01-31)
    - Lifecycle evidence source: [Spring support generations, spring-boot](https://api.spring.io/projects/spring-boot/generations), observed 2026-12-28
    - Migration impact: No security fixes from any Spring channel. Boot 2.1 is documented as compatible only up to Java 12, so it must move with the Java version. Spring Framework 5.1 and Spring Security 5.1 come with it and are also out of support.
    - Latest version or target: 4.2.1 is the latest release. 3.5.x, the baseline in `reference/readiness-checks.yaml`, left open source support on 2026-06-30 and has commercial support until 2032-06-30
    - Latest-version source: [Spring Boot releases](https://github.com/spring-projects/spring-boot/releases); [Spring support generations, spring-boot](https://api.spring.io/projects/spring-boot/generations); [Spring Boot 2.1.9 system requirements](https://docs.spring.io/spring-boot/docs/2.1.9.RELEASE/reference/html/getting-started-system-requirements.html), observed 2026-12-28
  - Spring Cloud: Greenwich.RELEASE
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:L6|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support (open source 2019-10-31, commercial 2021-01-31)
    - Lifecycle evidence source: [Spring support generations, spring-cloud](https://api.spring.io/projects/spring-cloud/generations), observed 2026-12-28
    - Migration impact: The release train is tied to the Boot version, so both move together. Later trains drop the Zuul, Hystrix and Ribbon modules.
    - Latest version or target: 2026.0.x is the newest generation, with open source support until 2027-12-31
    - Latest-version source: [Spring support generations, spring-cloud](https://api.spring.io/projects/spring-cloud/generations), observed 2026-12-28
  - Spring Cloud Contract verifier: 2.2.5
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:L45|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support (its Hoxton release train: open source 2021-05-31, commercial 2022-08-31). That 2.2.x belongs to Hoxton is taken from the matching Spring Cloud Netflix 2.2.x dates
    - Lifecycle evidence source: [Spring support generations, spring-cloud](https://api.spring.io/projects/spring-cloud/generations), observed 2026-12-28
    - Migration impact: Test-only, but it belongs to a newer release train than the Greenwich BOM beside it, and it has to follow the Spring Cloud upgrade.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
  - Spring Security OAuth and its Boot auto-configuration: 2.1.2, plus `spring-cloud-starter-oauth2`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:L10|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:L29|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/ResourceServerConfiguration.java|ref:L6-L11|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/clients/PeerApiClient.java|ref:L8|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL (May 2022). The announcement gives the Spring Boot 2 auto-configuration project the same end date
    - Lifecycle evidence source: [End-of-Life for Spring Security OAuth](https://spring.io/blog/2020/05/07/end-of-life-for-spring-security-oauth); [spring-security-oauth README](https://github.com/spring-attic/spring-security-oauth), observed 2026-12-28
    - Migration impact: The token validation and outbound token code is written against this library, so it is rewritten, not version-bumped.
    - Latest version or target: Replaced by the OAuth2 client and resource server support in Spring Security
    - Latest-version source: [spring-security-oauth README](https://github.com/spring-attic/spring-security-oauth), observed 2026-12-28
  - Eureka client: 2.1.0
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:L27|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/ZztFacadeApplication.java|ref:L9|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml|ref:L38-L41|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support for the 2.1.x client line (open source 2019-10-31, commercial 2021-01-31). Eureka itself is Supported: current Spring Cloud Netflix lines still ship it, and it was excluded from the 2018 maintenance-mode list
    - Lifecycle evidence source: [Spring support generations, spring-cloud-netflix](https://api.spring.io/projects/spring-cloud-netflix/generations); [Spring Cloud Greenwich.RC1 announcement](https://spring.io/blog/2018/12/12/spring-cloud-greenwich-rc1-available-now), observed 2026-12-28
    - Migration impact: Only the version is expired. The dependency on a running registry is an architectural coupling that the version upgrade doesn't remove.
    - Latest version or target: Spring Cloud Netflix 5.1.x is the newest generation
    - Latest-version source: [Spring support generations, spring-cloud-netflix](https://api.spring.io/projects/spring-cloud-netflix/generations), observed 2026-12-28
  - Spring Cloud Config client: starter from Greenwich; no server address is set and the prod profile disables it
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:L28|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml|ref:L9-L12|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml|ref:L3-L5|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support for the 2.1.x client line (open source 2019-10-31, commercial 2021-01-31). Spring Cloud Config itself is Supported
    - Lifecycle evidence source: [Spring support generations, spring-cloud-config](https://api.spring.io/projects/spring-cloud-config/generations); [Spring support generations, spring-cloud](https://api.spring.io/projects/spring-cloud/generations), observed 2026-12-28
    - Migration impact: The dependency is present but its use looks inactive. Confirm that before treating a Config Server as a runtime dependency.
    - Latest version or target: Spring Cloud Config 5.1.x is the newest generation
    - Latest-version source: [Spring support generations, spring-cloud-config](https://api.spring.io/projects/spring-cloud-config/generations), observed 2026-12-28
  - Gradle wrapper: 4.8.1
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/gradle/wrapper/gradle-wrapper.properties|ref:L3|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml|ref:L20|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml|ref:L34|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL (older than the previous major version, 8)
    - Lifecycle evidence source: [Gradle release end-of-life policy](https://docs.gradle.org/current/userguide/feature_lifecycle.html), observed 2026-12-28
    - Migration impact: Gradle needs 7.3 or later to run on Java 17 and 8.5 or later to run on Java 21, so this version can't launch on either. CI runs Gradle 6.9 instead, which is also past end of life.
    - Latest version or target: 9.9.4 is current; 8.14.x is the last line of the previous major and gets critical fixes only
    - Latest-version source: [Gradle current version service](https://services.gradle.org/versions/current); [Gradle compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html); [Gradle release end-of-life policy](https://docs.gradle.org/current/userguide/feature_lifecycle.html), observed 2026-12-28
  - Swagger annotations: 1.5.22
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:L36|observed:2026-12-28]`
    - Lifecycle status: Supported: the project's version table marks 1.5.22 as supported
    - Lifecycle evidence source: [Swagger Core 1.5 README](https://github.com/swagger-api/swagger-core/tree/1.5), observed 2026-12-28
    - Migration impact: It is the OpenAPI 2.0 generation of the annotations, on the `javax` side of the Jakarta change in Boot 3.
    - Latest version or target: 1.6.16 in this line; 2.2.56 in the OpenAPI 3 line
    - Latest-version source: [Swagger Core README](https://github.com/swagger-api/swagger-core), observed 2026-12-28
  - Oracle JDBC driver: `ojdbc8` 19.3.0.0
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:L35|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml|ref:L14|observed:2026-12-28]`
    - Lifecycle status: Supported: Oracle Database 19c, the driver's release family, has Premier Support to December 2029 and Extended Support to December 2032. The status of this early 19.3 patch is Unknown
    - Lifecycle evidence source: [Oracle JDBC FAQ](https://www.oracle.com/database/technologies/faq-jdbc.html), observed 2026-12-28
    - Migration impact: The SDD names PostgreSQL as the target database, so the driver and the `Oracle12cDialect` setting are database-migration items rather than lifecycle items.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
  - GitHub Actions: `actions/checkout@v2` and `actions/setup-java@v1`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml|ref:L27-L28|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support for the Node.js 12 runtime they use (April 2022)
    - Lifecycle evidence source: [GitHub notice on Node 12](https://github.blog/changelog/2023-06-13-github-actions-all-actions-will-run-on-node16-instead-of-node12-by-default/), observed 2026-12-28
    - Migration impact: The build pipeline depends on them. Whether they still run depends on the self-hosted runner version, which the repository doesn't state.
    - Latest version or target: `actions/checkout` v7.0.1; `actions/setup-java` v6.3.0; `actions/upload-artifact` v7.0.2
    - Latest-version source: [actions/checkout releases](https://github.com/actions/checkout/releases); [actions/setup-java releases](https://github.com/actions/setup-java/releases); [actions/upload-artifact releases](https://github.com/actions/upload-artifact/releases), observed 2026-12-28
  - Build plugins: Dependency Management 1.0.8 and 1.0.2; SonarQube 2.8
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/build.gradle|ref:L7|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/build.gradle|ref:L15-L16|observed:2026-12-28]`
    - Lifecycle status: Unknown for the versions used
    - Lifecycle evidence source: Unknown
    - Migration impact: Old build plugins can block the Gradle upgrade.
    - Latest version or target: Dependency Management plugin 1.1.7; SonarQube plugin 7.6.0.18749
    - Latest-version source: [Dependency Management plugin](https://plugins.gradle.org/plugin/io.spring.dependency-management); [SonarQube plugin](https://plugins.gradle.org/plugin/org.sonarqube), observed 2026-12-28
  - Cloud Foundry Gradle plugins: `cf-app` 2.3.0-rc.2, `cf-gradle-plugin` 1.1.3 and `ya-cf-app-gradle-plugin` 2.3.0-rc.6
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/build.gradle|ref:L8-L9|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/build.gradle|ref:L20|observed:2026-12-28]`
    - Lifecycle status: Unknown. The last `cf-gradle-plugin` on Maven Central is 1.1.3, from June 2015, but no source states its status
    - Lifecycle evidence source: Unknown
    - Migration impact: It exists only to push to Cloud Foundry and has no role on a Kubernetes target.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
  - PCF-only dependencies: `vcap.*` lookups, bound services and the `java_buildpack_offline` buildpack
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml|ref:L41|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml|ref:L10|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/manifest-prod.yml|ref:L7-L18|observed:2026-12-28]`
    - Lifecycle status: Unknown: the repositories don't state the foundation or buildpack versions
    - Lifecycle evidence source: Unknown
    - Migration impact: These are architectural couplings to Cloud Foundry. Credentials, registry addresses and instance identity that arrive through them need another source on Azure.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
- Unknowns: resolved dependency versions, including whether Ribbon arrives with the Eureka client (`UriUtil.java` uses `LoadBalancerClient`); lifecycle of OpenAPI Generator 4.3.1 and the Lombok plugin 5.3.0, which is declared but not applied; the deployed JRE version, vendor and patch; lifecycle of the internal `com.acme` libraries.

## apm9999999-zzt-restapi-client

- EOL items found:
  - Java: 8, from the CI container `ci/java:8`. The build sets no source or target version and there is no Java source
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/.github/workflows/zzt-restapi-client.yml|ref:L25|observed:2026-12-28]`
    - Lifecycle status: Supported, depending on the vendor. Eclipse Temurin 8 gets updates until at least December 2032; Oracle Premier Support for Java 8 ended in March 2022 and Extended Support ends in December 2030
    - Lifecycle evidence source: [Adoptium support roadmap](https://adoptium.net/support/); [Oracle Java SE support roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html), observed 2026-12-28
    - Migration impact: Java 8 is below the Azure baseline in `reference/readiness-checks.yaml` (Java 17, then Java 21). The gap is the baseline, not an expired runtime.
    - Latest version or target: Java 25 is the newest LTS. Java 21 is supported by Temurin until at least September 2031
    - Latest-version source: [Adoptium support roadmap](https://adoptium.net/support/), observed 2026-12-28
  - Gradle wrapper: 3.5
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/gradle/wrapper/gradle-wrapper.properties|ref:L3|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/.github/workflows/zzt-restapi-client.yml|ref:L29|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL (older than the previous major version, 8)
    - Lifecycle evidence source: [Gradle release end-of-life policy](https://docs.gradle.org/current/userguide/feature_lifecycle.html), observed 2026-12-28
    - Migration impact: Gradle needs 7.3 or later to run on Java 17 and 8.5 or later to run on Java 21, so this version can't launch on either. CI builds with this wrapper.
    - Latest version or target: 9.9.4 is current; 8.14.x is the last line of the previous major and gets critical fixes only
    - Latest-version source: [Gradle current version service](https://services.gradle.org/versions/current); [Gradle compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html); [Gradle release end-of-life policy](https://docs.gradle.org/current/userguide/feature_lifecycle.html), observed 2026-12-28
  - GitHub Actions: `actions/checkout@v2` and `actions/upload-artifact@v2`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/.github/workflows/zzt-restapi-client.yml|ref:L27-L30|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support for `upload-artifact@v2` (deprecated on 2024-06-30; workflows that use it fail on GitHub.com, while existing GitHub Enterprise Server versions are exempt). Also confirmed end of support for the Node.js 12 runtime they use (April 2022)
    - Lifecycle evidence source: [GitHub notice on artifact actions](https://github.blog/changelog/2024-02-13-deprecation-notice-v1-and-v2-of-the-artifact-actions/); [GitHub notice on Node 12](https://github.blog/changelog/2023-06-13-github-actions-all-actions-will-run-on-node16-instead-of-node12-by-default/), observed 2026-12-28
    - Migration impact: The build job may already fail, depending on where the workflows run.
    - Latest version or target: `actions/checkout` v7.0.1; `actions/upload-artifact` v7.0.2
    - Latest-version source: [actions/checkout releases](https://github.com/actions/checkout/releases); [actions/upload-artifact releases](https://github.com/actions/upload-artifact/releases), observed 2026-12-28
  - Cloud Foundry Gradle plugin: `cf-gradle-plugin` 1.1.3
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/build.gradle|ref:L6|observed:2026-12-28]`
    - Lifecycle status: Unknown. The last `cf-gradle-plugin` on Maven Central is 1.1.3, from June 2015, but no source states its status
    - Lifecycle evidence source: Unknown
    - Migration impact: It exists only to push to Cloud Foundry and has no role on a Kubernetes target.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
  - PCF-only dependencies: `vcap.services` keys and two user-provided services
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/README.md|ref:L35|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/manifest.yml|ref:L9-L11|observed:2026-12-28]`
    - Lifecycle status: Unknown: the repositories don't state the foundation or buildpack versions
    - Lifecycle evidence source: Unknown
    - Migration impact: These are architectural couplings to Cloud Foundry. Credentials, registry addresses and instance identity that arrive through them need another source on Azure.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
- Unknowns: everything inside the deployed artifact `com.acme.security:acme-restapi-client` 3.0.5, including its Java and Spring versions, because only the binary is referenced; the buildpack and JRE, which the manifest doesn't set.

## apm9999999-zzt-ui

- EOL items found:
  - Node.js: `>=8.0.0`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-ui/package.json|ref:L8|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL (Node.js 8 ended on 2019-12-31). The range also accepts every later version
    - Lifecycle evidence source: [Node.js release schedule](https://github.com/nodejs/Release/blob/main/schedule.json), observed 2026-12-28
    - Migration impact: The range allows an expired runtime and doesn't say which version really builds the UI.
    - Latest version or target: Node.js 24 is in maintenance until 2028-04-30 and 26 is active LTS until 2029-04-30
    - Latest-version source: [Node.js release schedule](https://github.com/nodejs/Release/blob/main/schedule.json), observed 2026-12-28
  - ESLint: `^7.32.0`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-ui/package.json|ref:L36|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL (v7 on 2022-04-09)
    - Lifecycle evidence source: [ESLint version support](https://eslint.org/version-support/), observed 2026-12-28
    - Migration impact: Development-only; it doesn't ship to users.
    - Latest version or target: v10 is the only current major
    - Latest-version source: [ESLint version support](https://eslint.org/version-support/), observed 2026-12-28
  - React Router: `^5.2.0`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-ui/package.json|ref:L28-L29|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support: the security policy covers 7.x and 8.x, not 6.x and below
    - Lifecycle evidence source: [React Router security policy](https://github.com/remix-run/react-router/blob/main/SECURITY.md), observed 2026-12-28
    - Migration impact: Routing ships to the browser without security fixes. `connected-react-router` ties the UI to React Router 4 or 5, so the two have to change together.
    - Latest version or target: 8.x and 7.x are supported
    - Latest-version source: [React Router security policy](https://github.com/remix-run/react-router/blob/main/SECURITY.md), observed 2026-12-28
  - connected-react-router: 6.6.1
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-ui/package.json|ref:L22|observed:2026-12-28]`
    - Lifecycle status: Unknown. The last release is 6.9.3, from July 2022, and it supports only React Router 4 and 5
    - Lifecycle evidence source: [connected-react-router README](https://github.com/supasate/connected-react-router); [npm registry](https://registry.npmjs.org/connected-react-router), observed 2026-12-28
    - Migration impact: It blocks a React Router upgrade.
    - Latest version or target: 6.9.3
    - Latest-version source: [npm registry](https://registry.npmjs.org/connected-react-router), observed 2026-12-28
  - React: `^17.0.1`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-ui/package.json|ref:L25-L26|observed:2026-12-28]`
    - Lifecycle status: Unknown: the versions page gives no support dates
    - Lifecycle evidence source: [React versions](https://react.dev/versions), observed 2026-12-28
    - Migration impact: Two major versions behind. The internal `acme-zzt-react` packages may limit which React version works.
    - Latest version or target: 19.3
    - Latest-version source: [React versions](https://react.dev/versions), observed 2026-12-28
  - axios: `^0.21.1`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-ui/package.json|ref:L21|observed:2026-12-28]`
    - Lifecycle status: Supported as the 0.x line, but this range can't move past 0.21.x to its later releases
    - Lifecycle evidence source: [axios security policy](https://github.com/axios/axios/blob/v1.x/SECURITY.md), observed 2026-12-28
    - Migration impact: Security fixes in later 0.x releases don't reach this range.
    - Latest version or target: 1.23.0
    - Latest-version source: [axios releases](https://github.com/axios/axios/releases), observed 2026-12-28
  - Java for the Gradle build: 8, from the CI container `ci/openjdk:8`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-ui/.github/workflows/zzt-ui.yml|ref:L24|observed:2026-12-28]`
    - Lifecycle status: Supported, depending on the vendor. Eclipse Temurin 8 gets updates until at least December 2032; Oracle Premier Support for Java 8 ended in March 2022 and Extended Support ends in December 2030
    - Lifecycle evidence source: [Adoptium support roadmap](https://adoptium.net/support/); [Oracle Java SE support roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html), observed 2026-12-28
    - Migration impact: Java 8 is below the Azure baseline in `reference/readiness-checks.yaml` (Java 17, then Java 21). The gap is the baseline, not an expired runtime.
    - Latest version or target: Java 25 is the newest LTS. Java 21 is supported by Temurin until at least September 2031
    - Latest-version source: [Adoptium support roadmap](https://adoptium.net/support/), observed 2026-12-28
  - Gradle: 6.9 in CI; the repository has no wrapper
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-ui/.github/workflows/zzt-ui.yml|ref:L34|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL (older than the previous major version, 8)
    - Lifecycle evidence source: [Gradle release end-of-life policy](https://docs.gradle.org/current/userguide/feature_lifecycle.html), observed 2026-12-28
    - Migration impact: Gradle needs 7.3 or later to run on Java 17 and 8.5 or later to run on Java 21, so this version can't launch on either. Gradle only wraps the yarn build here.
    - Latest version or target: 9.9.4 is current; 8.14.x is the last line of the previous major and gets critical fixes only
    - Latest-version source: [Gradle current version service](https://services.gradle.org/versions/current); [Gradle compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html); [Gradle release end-of-life policy](https://docs.gradle.org/current/userguide/feature_lifecycle.html), observed 2026-12-28
  - GitHub Actions: `actions/checkout@v2`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-ui/.github/workflows/zzt-ui.yml|ref:L30|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support for the Node.js 12 runtime they use (April 2022)
    - Lifecycle evidence source: [GitHub notice on Node 12](https://github.blog/changelog/2023-06-13-github-actions-all-actions-will-run-on-node16-instead-of-node12-by-default/), observed 2026-12-28
    - Migration impact: The build pipeline depends on them. Whether they still run depends on the self-hosted runner version, which the repository doesn't state.
    - Latest version or target: `actions/checkout` v7.0.1; `actions/setup-java` v6.3.0; `actions/upload-artifact` v7.0.2
    - Latest-version source: [actions/checkout releases](https://github.com/actions/checkout/releases); [actions/setup-java releases](https://github.com/actions/setup-java/releases); [actions/upload-artifact releases](https://github.com/actions/upload-artifact/releases), observed 2026-12-28
  - SonarQube Gradle plugin: 2.6.2
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-ui/build.gradle|ref:L11|observed:2026-12-28]`
    - Lifecycle status: Unknown for the versions used
    - Lifecycle evidence source: Unknown
    - Migration impact: Old build plugins can block the Gradle upgrade.
    - Latest version or target: Dependency Management plugin 1.1.7; SonarQube plugin 7.6.0.18749
    - Latest-version source: [Dependency Management plugin](https://plugins.gradle.org/plugin/io.spring.dependency-management); [SonarQube plugin](https://plugins.gradle.org/plugin/org.sonarqube), observed 2026-12-28
  - Cloud Foundry Gradle plugin: `cf-gradle-plugin` 1.1.3
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-ui/build.gradle|ref:L6|observed:2026-12-28]`
    - Lifecycle status: Unknown. The last `cf-gradle-plugin` on Maven Central is 1.1.3, from June 2015, but no source states its status
    - Lifecycle evidence source: Unknown
    - Migration impact: It exists only to push to Cloud Foundry and has no role on a Kubernetes target.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
  - PCF-only dependencies: the `java_static_app_buildpack` buildpack and Cloud Foundry deployment
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-ui/manifest.yml|ref:L4|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-ui/gradle/deployment.gradle|ref:L10-L21|observed:2026-12-28]`
    - Lifecycle status: Unknown: the repositories don't state the foundation or buildpack versions
    - Lifecycle evidence source: Unknown
    - Migration impact: These are architectural couplings to Cloud Foundry. Credentials, registry addresses and instance identity that arrive through them need another source on Azure.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
- Unknowns: installed npm versions, because there is no lockfile; the Node.js version really used, which neither the workflow nor the image name states; the web server version inside `java_static_app_buildpack`; lifecycle of `marked` 4, `history` 4 and the internal `acme` packages.

## apm9999999-zzt-zuul-server

- EOL items found:
  - Java: 8; one CI job uses 17
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/build.gradle|ref:L10-L11|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server.yml|ref:L16|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server.yml|ref:L30|observed:2026-12-28]`
    - Lifecycle status: Supported, depending on the vendor. Eclipse Temurin 8 gets updates until at least December 2032; Oracle Premier Support for Java 8 ended in March 2022 and Extended Support ends in December 2030
    - Lifecycle evidence source: [Adoptium support roadmap](https://adoptium.net/support/); [Oracle Java SE support roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html), observed 2026-12-28
    - Migration impact: Java 8 is below the Azure baseline in `reference/readiness-checks.yaml` (Java 17, then Java 21). The gap is the baseline, not an expired runtime.
    - Latest version or target: Java 25 is the newest LTS. Java 21 is supported by Temurin until at least September 2031
    - Latest-version source: [Adoptium support roadmap](https://adoptium.net/support/), observed 2026-12-28
  - Spring Boot: 2.1.4
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/build.gradle|ref:L3|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support (open source 2019-10-31, commercial 2021-01-31)
    - Lifecycle evidence source: [Spring support generations, spring-boot](https://api.spring.io/projects/spring-boot/generations), observed 2026-12-28
    - Migration impact: No security fixes from any Spring channel. Boot 2.1 is documented as compatible only up to Java 12, so it must move with the Java version. Spring Framework 5.1 and Spring Security 5.1 come with it and are also out of support.
    - Latest version or target: 4.2.1 is the latest release. 3.5.x, the baseline in `reference/readiness-checks.yaml`, left open source support on 2026-06-30 and has commercial support until 2032-06-30
    - Latest-version source: [Spring Boot releases](https://github.com/spring-projects/spring-boot/releases); [Spring support generations, spring-boot](https://api.spring.io/projects/spring-boot/generations); [Spring Boot 2.1.9 system requirements](https://docs.spring.io/spring-boot/docs/2.1.9.RELEASE/reference/html/getting-started-system-requirements.html), observed 2026-12-28
  - Spring Cloud: Greenwich.SR1
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/build.gradle|ref:L14|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/build.gradle|ref:L26|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support (open source 2019-10-31, commercial 2021-01-31)
    - Lifecycle evidence source: [Spring support generations, spring-cloud](https://api.spring.io/projects/spring-cloud/generations), observed 2026-12-28
    - Migration impact: The release train is tied to the Boot version, so both move together. Later trains drop the Zuul, Hystrix and Ribbon modules.
    - Latest version or target: 2026.0.x is the newest generation, with open source support until 2027-12-31
    - Latest-version source: [Spring support generations, spring-cloud](https://api.spring.io/projects/spring-cloud/generations), observed 2026-12-28
  - Zuul 1: Spring Cloud starter from Greenwich.SR1, with `@EnableZuulProxy`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle|ref:L2|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/java/com/acme/zzt/Application.java|ref:L8|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml|ref:L24-L38|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL in Spring Cloud: maintenance mode since Greenwich, removed in Spring Cloud 2020.0. The Netflix Zuul project is still active, but not through this starter
    - Lifecycle evidence source: [Spring Cloud Greenwich.RC1 announcement](https://spring.io/blog/2018/12/12/spring-cloud-greenwich-rc1-available-now); [Spring Cloud 2020.0 release notes](https://github.com/spring-cloud/spring-cloud-release/wiki/Spring-Cloud-2020.0-Release-Notes); [Netflix Zuul repository](https://github.com/Netflix/zuul), observed 2026-12-28
    - Migration impact: No supported Spring Cloud version contains `@EnableZuulProxy`, so the gateway can't be upgraded in place. Its three routes, header rules and token handling need a new home or a retirement decision.
    - Latest version or target: Spring Cloud Gateway is the replacement Spring names
    - Latest-version source: [Spring Cloud Greenwich.RC1 announcement](https://spring.io/blog/2018/12/12/spring-cloud-greenwich-rc1-available-now), observed 2026-12-28
  - Hystrix: configured with a 40-second timeout and a thread pool; no direct dependency, so it comes through the Zuul starter
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml|ref:L46-L56|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle|ref:L2|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL: Netflix makes no further releases (1.5.18, November 2018, is final), and Spring Cloud 2020.0 removed it
    - Lifecycle evidence source: [Hystrix README](https://github.com/Netflix/Hystrix); [Spring Cloud 2020.0 release notes](https://github.com/spring-cloud/spring-cloud-release/wiki/Spring-Cloud-2020.0-Release-Notes), observed 2026-12-28
    - Migration impact: The timeout and thread-pool limits configured here are lost with the Spring Cloud upgrade unless another mechanism takes them over.
    - Latest version or target: Resilience4j is the replacement Spring names
    - Latest-version source: [Spring Cloud Greenwich.RC1 announcement](https://spring.io/blog/2018/12/12/spring-cloud-greenwich-rc1-available-now), observed 2026-12-28
  - Ribbon: configured timeouts and eager loading; no direct dependency, so it comes through the Zuul or Eureka starter
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml|ref:L40-L44|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle|ref:L2|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle|ref:L5|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL in Spring Cloud: maintenance mode since Greenwich, removed in Spring Cloud 2020.0. Netflix also lists Ribbon as in maintenance
    - Lifecycle evidence source: [Spring Cloud Greenwich.RC1 announcement](https://spring.io/blog/2018/12/12/spring-cloud-greenwich-rc1-available-now); [Spring Cloud 2020.0 release notes](https://github.com/spring-cloud/spring-cloud-release/wiki/Spring-Cloud-2020.0-Release-Notes); [Ribbon README](https://github.com/Netflix/ribbon), observed 2026-12-28
    - Migration impact: It disappears with the Spring Cloud upgrade, so client-side load balancing and its timeouts need another owner.
    - Latest version or target: Spring Cloud LoadBalancer is the replacement Spring names
    - Latest-version source: [Spring Cloud Greenwich.RC1 announcement](https://spring.io/blog/2018/12/12/spring-cloud-greenwich-rc1-available-now), observed 2026-12-28
  - Eureka client: version from Greenwich.SR1
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle|ref:L5|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml|ref:L13-L21|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support for the 2.1.x client line (open source 2019-10-31, commercial 2021-01-31). Eureka itself is Supported: current Spring Cloud Netflix lines still ship it, and it was excluded from the 2018 maintenance-mode list
    - Lifecycle evidence source: [Spring support generations, spring-cloud-netflix](https://api.spring.io/projects/spring-cloud-netflix/generations); [Spring Cloud Greenwich.RC1 announcement](https://spring.io/blog/2018/12/12/spring-cloud-greenwich-rc1-available-now), observed 2026-12-28
    - Migration impact: Only the version is expired. The dependency on a running registry is an architectural coupling that the version upgrade doesn't remove.
    - Latest version or target: Spring Cloud Netflix 5.1.x is the newest generation
    - Latest-version source: [Spring support generations, spring-cloud-netflix](https://api.spring.io/projects/spring-cloud-netflix/generations), observed 2026-12-28
  - Spring Security OAuth and its Boot auto-configuration: 2.1.4; `@EnableResourceServer` and `@EnableOAuth2Sso`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle|ref:L7|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/java/com/acme/zzt/config/WebSecurityConfig.java|ref:L15|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/java/com/acme/zzt/config/WebSecurityConfigLocal.java|ref:L13|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL (May 2022). The announcement gives the Spring Boot 2 auto-configuration project the same end date
    - Lifecycle evidence source: [End-of-Life for Spring Security OAuth](https://spring.io/blog/2020/05/07/end-of-life-for-spring-security-oauth); [spring-security-oauth README](https://github.com/spring-attic/spring-security-oauth), observed 2026-12-28
    - Migration impact: The token validation and outbound token code is written against this library, so it is rewritten, not version-bumped.
    - Latest version or target: Replaced by the OAuth2 client and resource server support in Spring Security
    - Latest-version source: [spring-security-oauth README](https://github.com/spring-attic/spring-security-oauth), observed 2026-12-28
  - Gradle wrapper: 5.0
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/gradle/wrapper/gradle-wrapper.properties|ref:L3|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server.yml|ref:L19|observed:2026-12-28]`
    - Lifecycle status: Confirmed EOL (older than the previous major version, 8)
    - Lifecycle evidence source: [Gradle release end-of-life policy](https://docs.gradle.org/current/userguide/feature_lifecycle.html), observed 2026-12-28
    - Migration impact: Gradle needs 7.3 or later to run on Java 17 and 8.5 or later to run on Java 21, so this version can't launch on either. CI runs Gradle 6.9 instead, which is also past end of life. One job pairs Gradle 6.9 with Java 17, a combination the Gradle matrix doesn't support.
    - Latest version or target: 9.9.4 is current; 8.14.x is the last line of the previous major and gets critical fixes only
    - Latest-version source: [Gradle current version service](https://services.gradle.org/versions/current); [Gradle compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html); [Gradle release end-of-life policy](https://docs.gradle.org/current/userguide/feature_lifecycle.html), observed 2026-12-28
  - GitHub Actions: `actions/checkout@v2`, `actions/setup-java@v2` and `gradle/gradle-build-action@v2`
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server.yml|ref:L12-L17|observed:2026-12-28]`
    - Lifecycle status: Confirmed end of support for the Node.js 12 runtime they use (April 2022) in the first two. `gradle/gradle-build-action` is archived and superseded by `gradle/actions/setup-gradle`
    - Lifecycle evidence source: [GitHub notice on Node 12](https://github.blog/changelog/2023-06-13-github-actions-all-actions-will-run-on-node16-instead-of-node12-by-default/); [gradle-build-action README](https://github.com/gradle/gradle-build-action), observed 2026-12-28
    - Migration impact: The build pipeline depends on them. Whether they still run depends on the self-hosted runner version, which the repository doesn't state.
    - Latest version or target: `actions/checkout` v7.0.1; `actions/setup-java` v6.3.0; `actions/upload-artifact` v7.0.2
    - Latest-version source: [actions/checkout releases](https://github.com/actions/checkout/releases); [actions/setup-java releases](https://github.com/actions/setup-java/releases); [actions/upload-artifact releases](https://github.com/actions/upload-artifact/releases), observed 2026-12-28
  - Build plugins: Dependency Management 1.0.2; SonarQube 2.7 and 2.8
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/build.gradle|ref:L4-L5|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/distribute.gradle|ref:L7|observed:2026-12-28]`
    - Lifecycle status: Unknown for the versions used
    - Lifecycle evidence source: Unknown
    - Migration impact: Old build plugins can block the Gradle upgrade.
    - Latest version or target: Dependency Management plugin 1.1.7; SonarQube plugin 7.6.0.18749
    - Latest-version source: [Dependency Management plugin](https://plugins.gradle.org/plugin/io.spring.dependency-management); [SonarQube plugin](https://plugins.gradle.org/plugin/org.sonarqube), observed 2026-12-28
  - Cloud Foundry Gradle plugin: `cf-gradle-plugin` 2.3.0-rc.6, a version Maven Central doesn't list
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle|ref:L8|observed:2026-12-28]`
    - Lifecycle status: Unknown. The last `cf-gradle-plugin` on Maven Central is 1.1.3, from June 2015, but no source states its status
    - Lifecycle evidence source: Unknown
    - Migration impact: It exists only to push to Cloud Foundry and has no role on a Kubernetes target.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
  - PCF-only dependencies: `vcap.*` lookups, bound services and the `java_buildpack_offline` buildpack
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml|ref:L18-L21|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap-prod.yml|ref:L5|observed:2026-12-28]`, `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/manifest.yml|ref:L7-L12|observed:2026-12-28]`
    - Lifecycle status: Unknown: the repositories don't state the foundation or buildpack versions
    - Lifecycle evidence source: Unknown
    - Migration impact: These are architectural couplings to Cloud Foundry. Credentials, registry addresses and instance identity that arrive through them need another source on Azure.
    - Latest version or target: Unknown
    - Latest-version source: Unknown
- Unknowns: resolved Zuul, Hystrix and Ribbon versions; contents of `acme-edge-starter` 1.0.7; whether a Config client is present, because `bootstrap.yml` has only commented-out settings and no starter is declared; the deployed JRE version, vendor and patch.
