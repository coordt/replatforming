# ZZT dependency inventory

Observed 2026-12-28. No build was run and no transitive tree was resolved.

- Plugins declared by id are recorded under their Gradle marker coordinates (`<id>:<id>.gradle.plugin`),
  or under the module that `settings.gradle` maps the id to.
- Gradle core plugins (`java`, `java-library`, `maven-publish`) have no version of their own and have no row.
- Spring Boot artifacts without a version are recorded at the version of the Boot BOM or plugin that manages them.
- Gradle's `api`, `implementation` and `compile` configurations are recorded as `compile`.

## apm9999999-zzt-api

**Build files:** `build.gradle`, `settings.gradle`, `gradlebuild/dependencies.gradle`, `gradlebuild/deployment.gradle`, `gradlebuild/distribute.gradle`

| Name | Version | Scope | Module | Citation |
| --- | --- | --- | --- | --- |
| `org.springframework.boot:org.springframework.boot.gradle.plugin` | `2.1.8.RELEASE` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/build.gradle\|ref:L3\|observed:2026-12-28]` |
| `org.sonarqube:org.sonarqube.gradle.plugin` | `2.8` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/build.gradle\|ref:L4\|observed:2026-12-28]` |
| `com.github.pivotalservices:ya-cf-app-gradle-plugin` | `2.3.0-rc.2` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/build.gradle\|ref:L5\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-api/settings.gradle\|ref:L10\|observed:2026-12-28]` |
| `io.spring.dependency-management:io.spring.dependency-management.gradle.plugin` | `1.0.8.RELEASE` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/build.gradle\|ref:L6\|observed:2026-12-28]` |
| `org.openapi.generator:org.openapi.generator.gradle.plugin` | `4.3.1` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/build.gradle\|ref:L7\|observed:2026-12-28]` |
| `org.springframework.cloud:spring-cloud-contract-gradle-plugin` | `2.2.5.RELEASE` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/build.gradle\|ref:L8\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-api/settings.gradle\|ref:L13\|observed:2026-12-28]` |
| `com.github.davidmc24.gradle.plugin:gradle-avro-plugin` | `1.0.0` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/build.gradle\|ref:L9\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-api/settings.gradle\|ref:L16\|observed:2026-12-28]` |
| `org.springframework.boot:spring-boot-gradle-plugin` | `2.1.9.RELEASE` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L7\|observed:2026-12-28]` |
| `io.spring.gradle:dependency-management-plugin` | `1.0.2.RELEASE` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L8\|observed:2026-12-28]` |
| `org.cloudfoundry:cf-gradle-plugin` | `1.1.3` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L9\|observed:2026-12-28]` |
| `gradle.plugin.com.github.pivotalservices:ya-cf-app-gradle-plugin` | `2.3.0-rc.6` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L10\|observed:2026-12-28]` |
| `org.springframework.boot:spring-boot-dependencies` | `2.1.9.RELEASE` | bom | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L26\|observed:2026-12-28]` |
| `org.springframework.cloud:spring-cloud-dependencies` | `Greenwich.RELEASE` | bom | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L27\|observed:2026-12-28]` |
| `org.springframework.boot:spring-boot-starter-data-jpa` | `2.1.9.RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L32\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L26\|observed:2026-12-28]` |
| `org.springframework.cloud:spring-cloud-starter-netflix-eureka-client` | `2.1.0.RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L33\|observed:2026-12-28]` |
| `com.oracle.ojdbc:ojdbc8` | `19.3.0.0` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L34\|observed:2026-12-28]` |
| `org.springframework.security.oauth.boot:spring-security-oauth2-autoconfigure` | `2.1.0.RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L35\|observed:2026-12-28]` |
| `com.acme.security.pcf:acme-appsec-pcf` | `6.2.0` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L36\|observed:2026-12-28]` |
| `com.acme.security.spring:acme-appsec-client-oauth2` | `1.0.1.RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L37\|observed:2026-12-28]` |
| `com.acme.platform:acme-management-guard` | `1.0.3-RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L38\|observed:2026-12-28]` |
| `com.acme.crypto:acme-db-util` | `1.0.6` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L39\|observed:2026-12-28]` |
| `org.springframework.cloud:spring-cloud-starter-config` | `unknown` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L40\|observed:2026-12-28]` |
| `org.springframework.boot:spring-boot-starter-web` | `2.1.9.RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L42\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L26\|observed:2026-12-28]` |
| `org.springframework.boot:spring-boot-starter-actuator` | `2.1.9.RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L43\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L26\|observed:2026-12-28]` |
| `org.springframework.boot:spring-boot-starter-mail` | `2.1.9.RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L44\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L26\|observed:2026-12-28]` |
| `org.jasypt:jasypt` | `1.9.3` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L45\|observed:2026-12-28]` |
| `org.apache.poi:poi-ooxml` | `4.1.0` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L46\|observed:2026-12-28]` |
| `org.apache.avro:avro` | `1.9.2` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L47\|observed:2026-12-28]` |
| `io.swagger:swagger-annotations` | `1.5.22` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L48\|observed:2026-12-28]` |
| `org.openapitools:jackson-databind-nullable` | `0.2.1` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L49\|observed:2026-12-28]` |
| `org.springframework.boot:spring-boot-starter-test` | `2.1.9.RELEASE` | test | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L51\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L26\|observed:2026-12-28]` |
| `org.junit.jupiter:junit-jupiter-api` | `5.4.0` | test | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L52\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L20\|observed:2026-12-28]` |
| `org.mockito:mockito-junit-jupiter` | `3.6.0` | test | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L53\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L21\|observed:2026-12-28]` |
| `org.springframework.cloud:spring-cloud-starter-contract-verifier` | `unknown` | test | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L54\|observed:2026-12-28]` |
| `org.junit.jupiter:junit-jupiter-engine` | `5.4.0` | test | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L55\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L20\|observed:2026-12-28]` |
| `com.h2database:h2` | `unknown` | test | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L56\|observed:2026-12-28]` |

- Unknowns: `org.springframework.cloud:spring-cloud-starter-config` and `org.springframework.cloud:spring-cloud-starter-contract-verifier` need the published POM of `org.springframework.cloud:spring-cloud-dependencies:Greenwich.RELEASE`. `com.h2database:h2` needs the published POM of `org.springframework.boot:spring-boot-dependencies:2.1.9.RELEASE`.
- BOM owners: `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L26\|observed:2026-12-28]` owns the Spring Boot starters and `h2`; `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L27\|observed:2026-12-28]` owns `spring-cloud-starter-config` and `spring-cloud-starter-contract-verifier`. `ext` properties at `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L20\|observed:2026-12-28]` and `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L21\|observed:2026-12-28]` set the JUnit Jupiter and Mockito versions. An override goes in the same `ext[...]` block, or as an explicit version on the dependency.
- The Boot plugin is 2.1.8 in the `plugins` block, but the imported BOM is 2.1.9: `[source:repo-file\|path:workspace/apm9999999-zzt-api/build.gradle\|ref:L3\|observed:2026-12-28]`, `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L26\|observed:2026-12-28]`.
- `ext['byte-buddy.version']` sets the version of a transitive dependency, so it has no row: `[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:L22\|observed:2026-12-28]`.

## apm9999999-zzt-eureka-server

**Build files:** `build.gradle`, `settings.gradle`, `gradle.properties`, `gradlebuild/dependencies.gradle`, `gradlebuild/deployment.gradle`, `gradlebuild/distribute.gradle`

| Name | Version | Scope | Module | Citation |
| --- | --- | --- | --- | --- |
| `org.cloudfoundry:cf-gradle-plugin` | `1.1.3` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/build.gradle\|ref:L6\|observed:2026-12-28]` |
| `org.springframework.boot:org.springframework.boot.gradle.plugin` | `2.1.2.RELEASE` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/build.gradle\|ref:L12\|observed:2026-12-28]` |
| `io.spring.dependency-management:io.spring.dependency-management.gradle.plugin` | `1.0.2.RELEASE` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/build.gradle\|ref:L13\|observed:2026-12-28]` |
| `org.sonarqube:org.sonarqube.gradle.plugin` | `2.8` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/build.gradle\|ref:L14\|observed:2026-12-28]` |
| `org.springframework.cloud:spring-cloud-dependencies` | `Greenwich.SR1` | bom | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/build.gradle\|ref:L35\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/build.gradle\|ref:L25\|observed:2026-12-28]` |
| `com.acme.platform.starter:acme-registry-bootstrap` | `1.0.6-RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/gradlebuild/dependencies.gradle\|ref:L2\|observed:2026-12-28]` |
| `com.acme.security.pcf:acme-appsec-pcf` | `6.2.0` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/gradlebuild/dependencies.gradle\|ref:L3\|observed:2026-12-28]` |
| `org.springframework.boot:spring-boot-devtools` | `2.1.2.RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/gradlebuild/dependencies.gradle\|ref:L4\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/build.gradle\|ref:L12\|observed:2026-12-28]` |
| `org.springframework.boot:spring-boot-starter-test` | `2.1.2.RELEASE` | test | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/gradlebuild/dependencies.gradle\|ref:L6\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/build.gradle\|ref:L12\|observed:2026-12-28]` |

- Unknowns: None
- BOM owners: the Boot plugin at `[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/build.gradle\|ref:L12\|observed:2026-12-28]` owns `spring-boot-devtools` and `spring-boot-starter-test`, because the repository imports no Boot BOM itself. An override goes in that plugin version, in the `ext` block of `build.gradle`, or as an explicit version on the dependency.

## apm9999999-zzt-facade-api

**Build files:** `build.gradle`, `settings.gradle`, `gradle.properties`, `gradlebuild/dependencies.gradle`, `gradlebuild/deployment.gradle`, `gradlebuild/distribute.gradle`

| Name | Version | Scope | Module | Citation |
| --- | --- | --- | --- | --- |
| `org.springframework.boot:spring-boot-gradle-plugin` | `2.1.2.RELEASE` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L6\|observed:2026-12-28]` |
| `io.spring.gradle:dependency-management-plugin` | `1.0.2.RELEASE` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L7\|observed:2026-12-28]` |
| `org.cloudfoundry:cf-gradle-plugin` | `1.1.3` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L8\|observed:2026-12-28]` |
| `gradle.plugin.com.github.pivotalservices:ya-cf-app-gradle-plugin` | `2.3.0-rc.6` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L9\|observed:2026-12-28]` |
| `org.springframework.boot:org.springframework.boot.gradle.plugin` | `2.1.8.RELEASE` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L14\|observed:2026-12-28]` |
| `io.spring.dependency-management:io.spring.dependency-management.gradle.plugin` | `1.0.8.RELEASE` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L15\|observed:2026-12-28]` |
| `org.sonarqube:org.sonarqube.gradle.plugin` | `2.8` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L16\|observed:2026-12-28]` |
| `io.freefair.lombok:io.freefair.lombok.gradle.plugin` | `5.3.0` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L19\|observed:2026-12-28]` |
| `gradle.plugin.com.github.pivotalservices:ya-cf-app-gradle-plugin` | `2.3.0-rc.2` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L20\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/settings.gradle\|ref:L6\|observed:2026-12-28]` |
| `org.openapitools:openapi-generator-cli` | `4.3.1` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L45\|observed:2026-12-28]` |
| `org.springframework.boot:spring-boot-dependencies` | `2.1.2.RELEASE` | bom | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L5\|observed:2026-12-28]` |
| `org.springframework.cloud:spring-cloud-dependencies` | `Greenwich.RELEASE` | bom | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L6\|observed:2026-12-28]` |
| `org.springframework.security.oauth.boot:spring-security-oauth2-autoconfigure` | `2.1.2.RELEASE` | bom | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L10\|observed:2026-12-28]` |
| `org.springframework.boot:spring-boot-starter-data-jpa` | `2.1.2.RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L24\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L5\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L18\|observed:2026-12-28]` |
| `org.springframework.boot:spring-boot-starter-web` | `2.1.2.RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L25\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L5\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L18\|observed:2026-12-28]` |
| `org.springframework.boot:spring-boot-starter-actuator` | `2.1.2.RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L26\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L5\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L18\|observed:2026-12-28]` |
| `org.springframework.cloud:spring-cloud-starter-netflix-eureka-client` | `2.1.0.RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L27\|observed:2026-12-28]` |
| `org.springframework.cloud:spring-cloud-starter-config` | `unknown` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L28\|observed:2026-12-28]` |
| `org.springframework.cloud:spring-cloud-starter-oauth2` | `unknown` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L29\|observed:2026-12-28]` |
| `com.acme.platform:acme-management-guard` | `1.0.3-RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L30\|observed:2026-12-28]` |
| `com.acme.security.pcf:acme-appsec-pcf` | `6.2.0` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L31\|observed:2026-12-28]` |
| `com.acme.security.spring:acme-appsec-client-oauth2` | `1.0.1.RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L32\|observed:2026-12-28]` |
| `com.acme.platform:acme-admin-observer` | `1.1.1-RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L33\|observed:2026-12-28]` |
| `com.oracle.ojdbc:ojdbc8` | `19.3.0.0` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L35\|observed:2026-12-28]` |
| `io.swagger:swagger-annotations` | `1.5.22` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L36\|observed:2026-12-28]` |
| `org.openapitools:jackson-databind-nullable` | `0.2.1` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L37\|observed:2026-12-28]` |
| `com.acme.crypto:acme-db-util` | `1.0.6` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L39\|observed:2026-12-28]` |
| `org.projectlombok:lombok` | `unknown` | provided | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L41\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L42\|observed:2026-12-28]` |
| `org.springframework.boot:spring-boot-starter-test` | `2.1.2.RELEASE` | test | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L44\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L5\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L18\|observed:2026-12-28]` |
| `org.springframework.cloud:spring-cloud-starter-contract-verifier` | `2.2.5.RELEASE` | test | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L45\|observed:2026-12-28]` |
| `org.junit.jupiter:junit-jupiter-api` | `5.4.0` | test | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L46\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L1\|observed:2026-12-28]` |
| `org.mockito:mockito-junit-jupiter` | `unknown` | test | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L47\|observed:2026-12-28]` |
| `org.junit.jupiter:junit-jupiter-engine` | `5.4.0` | test | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L48\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L1\|observed:2026-12-28]` |
| `com.h2database:h2` | `unknown` | test | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L49\|observed:2026-12-28]` |

- Unknowns: `org.springframework.cloud:spring-cloud-starter-config` and `org.springframework.cloud:spring-cloud-starter-oauth2` need the published POM of `org.springframework.cloud:spring-cloud-dependencies:Greenwich.RELEASE`. `org.projectlombok:lombok`, `org.mockito:mockito-junit-jupiter` and `com.h2database:h2` need the published POM of `org.springframework.boot:spring-boot-dependencies:2.1.2.RELEASE`.
- BOM owners: `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L5\|observed:2026-12-28]` owns the Spring Boot starters, `lombok`, `mockito-junit-jupiter` and `h2`; `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L6\|observed:2026-12-28]` owns `spring-cloud-starter-config` and `spring-cloud-starter-oauth2`. The `ext` property at `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L1\|observed:2026-12-28]` sets the JUnit Jupiter version. An override goes beside that property, or as an explicit version on the dependency. The Boot starters are the exception: the resolution rule at `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L18\|observed:2026-12-28]` forces them to 2.1.2, so an override has to change that line too.
- `org.springframework.security.oauth.boot:spring-security-oauth2-autoconfigure` is a version pin in `dependencyManagement`, not a declared dependency. The template has no scope for a pin, so it is recorded as `bom`.
- The Boot, dependency-management and `cf-app` plugins are each declared twice with different versions, on the buildscript classpath and in the `plugins` block: `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L6\|observed:2026-12-28]`, `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L7\|observed:2026-12-28]`, `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L9\|observed:2026-12-28]`, `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L14\|observed:2026-12-28]`, `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L15\|observed:2026-12-28]`, `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L20\|observed:2026-12-28]`.
- `openapi-generator-cli` is a build tool in its own configuration, recorded as `plugin`.

## apm9999999-zzt-restapi-client

**Build files:** `build.gradle`, `settings.gradle`, `gradlebuild/dependencies.gradle`, `gradlebuild/deployment.gradle`, `gradlebuild/distribute.gradle`

| Name | Version | Scope | Module | Citation |
| --- | --- | --- | --- | --- |
| `org.cloudfoundry:cf-gradle-plugin` | `1.1.3` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-restapi-client/build.gradle\|ref:L6\|observed:2026-12-28]` |
| `com.acme.security:acme-restapi-client` | `3.0.5` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-restapi-client/gradlebuild/dependencies.gradle\|ref:L3\|observed:2026-12-28]` |

- Unknowns: None

## apm9999999-zzt-ui

**Build files:** `package.json`, `build.gradle`, `gradle/test.gradle`, `gradle/distribute.gradle`, `gradle/deployment.gradle`

| Name | Version | Scope | Module | Citation |
| --- | --- | --- | --- | --- |
| `org.cloudfoundry:cf-gradle-plugin` | `1.1.3` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/build.gradle\|ref:L6\|observed:2026-12-28]` |
| `org.sonarqube:org.sonarqube.gradle.plugin` | `2.6.2` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/build.gradle\|ref:L11\|observed:2026-12-28]` |
| `@acme/zzt-redux-sagas-app` | `^3.0.1` | runtime | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L17\|observed:2026-12-28]` |
| `acme-zzt-react` | `^1.17.0` | runtime | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L18\|observed:2026-12-28]` |
| `acme-zzt-react-security` | `^0.10.0` | runtime | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L19\|observed:2026-12-28]` |
| `acme-zzt-style` | `^1.14.0` | runtime | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L20\|observed:2026-12-28]` |
| `axios` | `^0.21.1` | runtime | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L21\|observed:2026-12-28]` |
| `connected-react-router` | `6.6.1` | runtime | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L22\|observed:2026-12-28]` |
| `history` | `^4.10.1` | runtime | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L23\|observed:2026-12-28]` |
| `marked` | `^4.0.15` | runtime | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L24\|observed:2026-12-28]` |
| `react` | `^17.0.1` | runtime | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L25\|observed:2026-12-28]` |
| `react-dom` | `^17.0.1` | runtime | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L26\|observed:2026-12-28]` |
| `react-redux` | `^8.0.2` | runtime | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L27\|observed:2026-12-28]` |
| `react-router` | `^5.2.0` | runtime | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L28\|observed:2026-12-28]` |
| `react-router-dom` | `^5.2.0` | runtime | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L29\|observed:2026-12-28]` |
| `redux` | `^4.1.0` | runtime | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L30\|observed:2026-12-28]` |
| `redux-saga` | `^1.1.3` | runtime | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L31\|observed:2026-12-28]` |
| `@acme/eslint-config-zzt-base` | `*` | dev | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L34\|observed:2026-12-28]` |
| `@acme/zzt-dev-utils` | `^1.6.2` | dev | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L35\|observed:2026-12-28]` |
| `eslint` | `^7.32.0` | dev | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/package.json\|ref:L36\|observed:2026-12-28]` |

- Unknowns: No version is `unknown`. There is no lock file, so the installed version behind each `^` range and the `*` isn't visible. A `yarn.lock` from the team, or the output of a released build, would show it.

## apm9999999-zzt-zuul-server

**Build files:** `build.gradle`, `gradlebuild/dependencies.gradle`, `gradlebuild/deployment.gradle`, `gradlebuild/distribute.gradle`

| Name | Version | Scope | Module | Citation |
| --- | --- | --- | --- | --- |
| `org.springframework.boot:org.springframework.boot.gradle.plugin` | `2.1.4.RELEASE` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/build.gradle\|ref:L3\|observed:2026-12-28]` |
| `io.spring.dependency-management:io.spring.dependency-management.gradle.plugin` | `1.0.2.RELEASE` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/build.gradle\|ref:L4\|observed:2026-12-28]` |
| `org.sonarqube:org.sonarqube.gradle.plugin` | `2.7` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/build.gradle\|ref:L5\|observed:2026-12-28]` |
| `org.sonarsource.scanner.gradle:sonarqube-gradle-plugin` | `2.8` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/distribute.gradle\|ref:L7\|observed:2026-12-28]` |
| `org.cloudfoundry:cf-gradle-plugin` | `2.3.0-rc.6` | plugin | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle\|ref:L8\|observed:2026-12-28]` |
| `org.springframework.cloud:spring-cloud-dependencies` | `Greenwich.SR1` | bom | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/build.gradle\|ref:L26\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/build.gradle\|ref:L14\|observed:2026-12-28]` |
| `org.springframework.cloud:spring-cloud-starter-netflix-zuul` | `unknown` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle\|ref:L2\|observed:2026-12-28]` |
| `com.acme.platform.starter:acme-edge-starter` | `1.0.7-RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle\|ref:L3\|observed:2026-12-28]` `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/build.gradle\|ref:L15\|observed:2026-12-28]` |
| `com.acme.platform:acme-management-guard` | `1.0.3-RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle\|ref:L4\|observed:2026-12-28]` |
| `org.springframework.cloud:spring-cloud-starter-netflix-eureka-client` | `unknown` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle\|ref:L5\|observed:2026-12-28]` |
| `org.springframework.security.oauth.boot:spring-security-oauth2-autoconfigure` | `2.1.4.RELEASE` | compile | `.` | `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle\|ref:L7\|observed:2026-12-28]` |

- Unknowns: `org.springframework.cloud:spring-cloud-starter-netflix-zuul` and `org.springframework.cloud:spring-cloud-starter-netflix-eureka-client` need the published POM of `org.springframework.cloud:spring-cloud-dependencies:Greenwich.SR1`.
- BOM owners: the property at `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/build.gradle\|ref:L14\|observed:2026-12-28]` sets the Spring Cloud BOM version, which owns both Netflix starters. An override goes there, or as an explicit version on the dependency.
- The SonarQube plugin is declared twice with different versions, 2.7 in the `plugins` block and 2.8 on the buildscript classpath: `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/build.gradle\|ref:L5\|observed:2026-12-28]`, `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/distribute.gradle\|ref:L7\|observed:2026-12-28]`.
- `cf-gradle-plugin` is on the classpath only when the build runs with `-PcfDeploy`: `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle\|ref:L7\|observed:2026-12-28]`. The public repositories have no 2.3.0-rc.6 release; their newest is 1.1.3: <https://repo1.maven.org/maven2/org/cloudfoundry/cf-gradle-plugin/maven-metadata.xml> (observed 2026-12-28), <https://plugins.gradle.org/m2/org/cloudfoundry/cf-gradle-plugin/maven-metadata.xml> (observed 2026-12-28). Whether the internal repository has it is `unknown`.

## Dependency lifecycles

| Name | Version | Repositories affected | Lifecycle | Target version | Lifecycle source | Target-version source |
| --- | --- | --- | --- | --- | --- | --- |
| `@acme/eslint-config-zzt-base` | `*` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `@acme/zzt-dev-utils` | `^1.6.2` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `@acme/zzt-redux-sagas-app` | `^3.0.1` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `acme-zzt-react` | `^1.17.0` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `acme-zzt-react-security` | `^0.10.0` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `acme-zzt-style` | `^1.14.0` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `axios` | `^0.21.1` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `com.acme.crypto:acme-db-util` | `1.0.6` | apm9999999-zzt-api, apm9999999-zzt-facade-api | `unknown` | `unknown` | Unknown | Unknown |
| `com.acme.platform.starter:acme-edge-starter` | `1.0.7-RELEASE` | apm9999999-zzt-zuul-server | `unknown` | `unknown` | Unknown | Unknown |
| `com.acme.platform.starter:acme-registry-bootstrap` | `1.0.6-RELEASE` | apm9999999-zzt-eureka-server | `unknown` | `unknown` | Unknown | Unknown |
| `com.acme.platform:acme-admin-observer` | `1.1.1-RELEASE` | apm9999999-zzt-facade-api | `unknown` | `unknown` | Unknown | Unknown |
| `com.acme.platform:acme-management-guard` | `1.0.3-RELEASE` | apm9999999-zzt-api, apm9999999-zzt-facade-api, apm9999999-zzt-zuul-server | `unknown` | `unknown` | Unknown | Unknown |
| `com.acme.security.pcf:acme-appsec-pcf` | `6.2.0` | apm9999999-zzt-api, apm9999999-zzt-eureka-server, apm9999999-zzt-facade-api | `unknown` | `unknown` | Unknown | Unknown |
| `com.acme.security.spring:acme-appsec-client-oauth2` | `1.0.1.RELEASE` | apm9999999-zzt-api, apm9999999-zzt-facade-api | `unknown` | `unknown` | Unknown | Unknown |
| `com.acme.security:acme-restapi-client` | `3.0.5` | apm9999999-zzt-restapi-client | `unknown` | `unknown` | Unknown | Unknown |
| `com.github.davidmc24.gradle.plugin:gradle-avro-plugin` | `1.0.0` | apm9999999-zzt-api | `end_of_life` | `unknown` | <https://github.com/davidmc24/gradle-avro-plugin> (observed 2026-12-28) | Unknown |
| `com.github.pivotalservices:ya-cf-app-gradle-plugin` | `2.3.0-rc.2` | apm9999999-zzt-api | `unknown` | `unknown` | Unknown | Unknown |
| `com.h2database:h2` | `unknown` | apm9999999-zzt-api, apm9999999-zzt-facade-api | `unknown` | `unknown` | Unknown | Unknown |
| `com.oracle.ojdbc:ojdbc8` | `19.3.0.0` | apm9999999-zzt-api, apm9999999-zzt-facade-api | `outdated` | `unknown` | <https://endoflife.date/api/oracle-database.json> (observed 2026-12-28); <https://repo1.maven.org/maven2/com/oracle/database/jdbc/ojdbc8/maven-metadata.xml> (observed 2026-12-28) | Unknown |
| `connected-react-router` | `6.6.1` | apm9999999-zzt-ui | `outdated` | `6.9.3` | <https://api.github.com/repos/supasate/connected-react-router/releases/latest> (observed 2026-12-28) | <https://api.github.com/repos/supasate/connected-react-router/releases/latest> (observed 2026-12-28) |
| `eslint` | `^7.32.0` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `gradle.plugin.com.github.pivotalservices:ya-cf-app-gradle-plugin` | `2.3.0-rc.2` | apm9999999-zzt-facade-api | `unknown` | `unknown` | Unknown | Unknown |
| `gradle.plugin.com.github.pivotalservices:ya-cf-app-gradle-plugin` | `2.3.0-rc.6` | apm9999999-zzt-api, apm9999999-zzt-facade-api | `unknown` | `unknown` | Unknown | Unknown |
| `history` | `^4.10.1` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `io.freefair.lombok:io.freefair.lombok.gradle.plugin` | `5.3.0` | apm9999999-zzt-facade-api | `outdated` | `9.8.3` | <https://plugins.gradle.org/m2/io/freefair/lombok/io.freefair.lombok.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) | <https://plugins.gradle.org/m2/io/freefair/lombok/io.freefair.lombok.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) |
| `io.spring.dependency-management:io.spring.dependency-management.gradle.plugin` | `1.0.2.RELEASE` | apm9999999-zzt-eureka-server, apm9999999-zzt-zuul-server | `outdated` | `1.1.7` | <https://plugins.gradle.org/m2/io/spring/dependency-management/io.spring.dependency-management.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) | <https://plugins.gradle.org/m2/io/spring/dependency-management/io.spring.dependency-management.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) |
| `io.spring.dependency-management:io.spring.dependency-management.gradle.plugin` | `1.0.8.RELEASE` | apm9999999-zzt-api, apm9999999-zzt-facade-api | `outdated` | `1.1.7` | <https://plugins.gradle.org/m2/io/spring/dependency-management/io.spring.dependency-management.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) | <https://plugins.gradle.org/m2/io/spring/dependency-management/io.spring.dependency-management.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) |
| `io.spring.gradle:dependency-management-plugin` | `1.0.2.RELEASE` | apm9999999-zzt-api, apm9999999-zzt-facade-api | `outdated` | `1.1.7` | <https://repo1.maven.org/maven2/io/spring/gradle/dependency-management-plugin/maven-metadata.xml> (observed 2026-12-28) | <https://repo1.maven.org/maven2/io/spring/gradle/dependency-management-plugin/maven-metadata.xml> (observed 2026-12-28) |
| `io.swagger:swagger-annotations` | `1.5.22` | apm9999999-zzt-api, apm9999999-zzt-facade-api | `outdated` | `1.6.17` | <https://github.com/swagger-api/swagger-core/blob/1.5/README.md> (observed 2026-12-28) | <https://api.github.com/repos/swagger-api/swagger-core/releases/latest> (observed 2026-12-28) |
| `marked` | `^4.0.15` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `org.apache.avro:avro` | `1.9.2` | apm9999999-zzt-api | `outdated` | `1.12.2` | <https://avro.apache.org/project/download/> (observed 2026-12-28) | <https://avro.apache.org/project/download/> (observed 2026-12-28) |
| `org.apache.poi:poi-ooxml` | `4.1.0` | apm9999999-zzt-api | `outdated` | `6.0.1` | <https://poi.apache.org/download.html> (observed 2026-12-28) | <https://poi.apache.org/download.html> (observed 2026-12-28) |
| `org.cloudfoundry:cf-gradle-plugin` | `1.1.3` | apm9999999-zzt-api, apm9999999-zzt-eureka-server, apm9999999-zzt-facade-api, apm9999999-zzt-restapi-client, apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `org.cloudfoundry:cf-gradle-plugin` | `2.3.0-rc.6` | apm9999999-zzt-zuul-server | `unknown` | `unknown` | Unknown | Unknown |
| `org.jasypt:jasypt` | `1.9.3` | apm9999999-zzt-api | `end_of_support` | `unknown` | <https://github.com/jasypt/jasypt> (observed 2026-12-28) | Unknown |
| `org.junit.jupiter:junit-jupiter-api` | `5.4.0` | apm9999999-zzt-api, apm9999999-zzt-facade-api | `end_of_support` | `6.1.3` | <https://github.com/junit-team/junit-framework/blob/main/SECURITY.md> (observed 2026-12-28) | <https://api.github.com/repos/junit-team/junit-framework/releases/latest> (observed 2026-12-28) |
| `org.junit.jupiter:junit-jupiter-engine` | `5.4.0` | apm9999999-zzt-api, apm9999999-zzt-facade-api | `end_of_support` | `6.1.3` | <https://github.com/junit-team/junit-framework/blob/main/SECURITY.md> (observed 2026-12-28) | <https://api.github.com/repos/junit-team/junit-framework/releases/latest> (observed 2026-12-28) |
| `org.mockito:mockito-junit-jupiter` | `3.6.0` | apm9999999-zzt-api | `outdated` | `5.25.0` | <https://api.github.com/repos/mockito/mockito/releases/latest> (observed 2026-12-28) | <https://api.github.com/repos/mockito/mockito/releases/latest> (observed 2026-12-28) |
| `org.mockito:mockito-junit-jupiter` | `unknown` | apm9999999-zzt-facade-api | `unknown` | `unknown` | Unknown | Unknown |
| `org.openapi.generator:org.openapi.generator.gradle.plugin` | `4.3.1` | apm9999999-zzt-api | `outdated` | `7.28.0` | <https://plugins.gradle.org/m2/org/openapi/generator/org.openapi.generator.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) | <https://plugins.gradle.org/m2/org/openapi/generator/org.openapi.generator.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) |
| `org.openapitools:jackson-databind-nullable` | `0.2.1` | apm9999999-zzt-api, apm9999999-zzt-facade-api | `outdated` | `0.2.13` | <https://api.github.com/repos/OpenAPITools/jackson-databind-nullable/releases/latest> (observed 2026-12-28) | <https://api.github.com/repos/OpenAPITools/jackson-databind-nullable/releases/latest> (observed 2026-12-28) |
| `org.openapitools:openapi-generator-cli` | `4.3.1` | apm9999999-zzt-facade-api | `outdated` | `7.29.0` | <https://api.github.com/repos/OpenAPITools/openapi-generator/releases/latest> (observed 2026-12-28) | <https://api.github.com/repos/OpenAPITools/openapi-generator/releases/latest> (observed 2026-12-28) |
| `org.projectlombok:lombok` | `unknown` | apm9999999-zzt-facade-api | `unknown` | `unknown` | Unknown | Unknown |
| `org.sonarqube:org.sonarqube.gradle.plugin` | `2.6.2` | apm9999999-zzt-ui | `outdated` | `7.6.0.18749` | <https://plugins.gradle.org/m2/org/sonarqube/org.sonarqube.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) | <https://plugins.gradle.org/m2/org/sonarqube/org.sonarqube.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) |
| `org.sonarqube:org.sonarqube.gradle.plugin` | `2.7` | apm9999999-zzt-zuul-server | `outdated` | `7.6.0.18749` | <https://plugins.gradle.org/m2/org/sonarqube/org.sonarqube.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) | <https://plugins.gradle.org/m2/org/sonarqube/org.sonarqube.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) |
| `org.sonarqube:org.sonarqube.gradle.plugin` | `2.8` | apm9999999-zzt-api, apm9999999-zzt-eureka-server, apm9999999-zzt-facade-api | `outdated` | `7.6.0.18749` | <https://plugins.gradle.org/m2/org/sonarqube/org.sonarqube.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) | <https://plugins.gradle.org/m2/org/sonarqube/org.sonarqube.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) |
| `org.sonarsource.scanner.gradle:sonarqube-gradle-plugin` | `2.8` | apm9999999-zzt-zuul-server | `outdated` | `7.6.0.18749` | <https://plugins.gradle.org/m2/org/sonarsource/scanner/gradle/sonarqube-gradle-plugin/maven-metadata.xml> (observed 2026-12-28) | <https://plugins.gradle.org/m2/org/sonarsource/scanner/gradle/sonarqube-gradle-plugin/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:org.springframework.boot.gradle.plugin` | `2.1.2.RELEASE` | apm9999999-zzt-eureka-server | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://plugins.gradle.org/m2/org/springframework/boot/org.springframework.boot.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:org.springframework.boot.gradle.plugin` | `2.1.4.RELEASE` | apm9999999-zzt-zuul-server | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://plugins.gradle.org/m2/org/springframework/boot/org.springframework.boot.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:org.springframework.boot.gradle.plugin` | `2.1.8.RELEASE` | apm9999999-zzt-api, apm9999999-zzt-facade-api | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://plugins.gradle.org/m2/org/springframework/boot/org.springframework.boot.gradle.plugin/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:spring-boot-dependencies` | `2.1.2.RELEASE` | apm9999999-zzt-facade-api | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-dependencies/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:spring-boot-dependencies` | `2.1.9.RELEASE` | apm9999999-zzt-api | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-dependencies/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:spring-boot-devtools` | `2.1.2.RELEASE` | apm9999999-zzt-eureka-server | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-devtools/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:spring-boot-gradle-plugin` | `2.1.2.RELEASE` | apm9999999-zzt-facade-api | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-gradle-plugin/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:spring-boot-gradle-plugin` | `2.1.9.RELEASE` | apm9999999-zzt-api | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-gradle-plugin/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:spring-boot-starter-actuator` | `2.1.2.RELEASE` | apm9999999-zzt-facade-api | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-starter-actuator/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:spring-boot-starter-actuator` | `2.1.9.RELEASE` | apm9999999-zzt-api | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-starter-actuator/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:spring-boot-starter-data-jpa` | `2.1.2.RELEASE` | apm9999999-zzt-facade-api | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-starter-data-jpa/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:spring-boot-starter-data-jpa` | `2.1.9.RELEASE` | apm9999999-zzt-api | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-starter-data-jpa/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:spring-boot-starter-mail` | `2.1.9.RELEASE` | apm9999999-zzt-api | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-starter-mail/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:spring-boot-starter-test` | `2.1.2.RELEASE` | apm9999999-zzt-eureka-server, apm9999999-zzt-facade-api | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-starter-test/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:spring-boot-starter-test` | `2.1.9.RELEASE` | apm9999999-zzt-api | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-starter-test/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:spring-boot-starter-web` | `2.1.2.RELEASE` | apm9999999-zzt-facade-api | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-starter-web/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.boot:spring-boot-starter-web` | `2.1.9.RELEASE` | apm9999999-zzt-api | `end_of_life` | `4.2.1` | <https://endoflife.date/api/spring-boot.json> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-starter-web/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.cloud:spring-cloud-contract-gradle-plugin` | `2.2.5.RELEASE` | apm9999999-zzt-api | `end_of_life` | `5.0.3` | <https://github.com/spring-cloud/spring-cloud-release/wiki/Historical-Versions> (observed 2026-12-28); the Hoxton.SR9 BOM lists it: <https://repo1.maven.org/maven2/org/springframework/cloud/spring-cloud-dependencies/Hoxton.SR9/spring-cloud-dependencies-Hoxton.SR9.pom> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/cloud/spring-cloud-contract-gradle-plugin/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.cloud:spring-cloud-dependencies` | `Greenwich.RELEASE` | apm9999999-zzt-api, apm9999999-zzt-facade-api | `end_of_life` | `2026.0.1` | <https://github.com/spring-cloud/spring-cloud-release/wiki/Historical-Versions> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/cloud/spring-cloud-dependencies/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.cloud:spring-cloud-dependencies` | `Greenwich.SR1` | apm9999999-zzt-eureka-server, apm9999999-zzt-zuul-server | `end_of_life` | `2026.0.1` | <https://github.com/spring-cloud/spring-cloud-release/wiki/Historical-Versions> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/cloud/spring-cloud-dependencies/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.cloud:spring-cloud-starter-config` | `unknown` | apm9999999-zzt-api, apm9999999-zzt-facade-api | `unknown` | `unknown` | Unknown | Unknown |
| `org.springframework.cloud:spring-cloud-starter-contract-verifier` | `2.2.5.RELEASE` | apm9999999-zzt-facade-api | `end_of_life` | `5.0.3` | <https://github.com/spring-cloud/spring-cloud-release/wiki/Historical-Versions> (observed 2026-12-28); the Hoxton.SR9 BOM lists it: <https://repo1.maven.org/maven2/org/springframework/cloud/spring-cloud-dependencies/Hoxton.SR9/spring-cloud-dependencies-Hoxton.SR9.pom> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/cloud/spring-cloud-starter-contract-verifier/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.cloud:spring-cloud-starter-contract-verifier` | `unknown` | apm9999999-zzt-api | `unknown` | `unknown` | Unknown | Unknown |
| `org.springframework.cloud:spring-cloud-starter-netflix-eureka-client` | `2.1.0.RELEASE` | apm9999999-zzt-api, apm9999999-zzt-facade-api | `end_of_life` | `5.1.1` | <https://github.com/spring-cloud/spring-cloud-release/wiki/Historical-Versions> (observed 2026-12-28); the Greenwich.RELEASE BOM lists it: <https://repo1.maven.org/maven2/org/springframework/cloud/spring-cloud-dependencies/Greenwich.RELEASE/spring-cloud-dependencies-Greenwich.RELEASE.pom> (observed 2026-12-28) | <https://repo1.maven.org/maven2/org/springframework/cloud/spring-cloud-starter-netflix-eureka-client/maven-metadata.xml> (observed 2026-12-28) |
| `org.springframework.cloud:spring-cloud-starter-netflix-eureka-client` | `unknown` | apm9999999-zzt-zuul-server | `unknown` | `unknown` | Unknown | Unknown |
| `org.springframework.cloud:spring-cloud-starter-netflix-zuul` | `unknown` | apm9999999-zzt-zuul-server | `unknown` | `unknown` | Unknown | Unknown |
| `org.springframework.cloud:spring-cloud-starter-oauth2` | `unknown` | apm9999999-zzt-facade-api | `unknown` | `unknown` | Unknown | Unknown |
| `org.springframework.security.oauth.boot:spring-security-oauth2-autoconfigure` | `2.1.0.RELEASE` | apm9999999-zzt-api | `end_of_support` | `unknown` | <https://github.com/spring-attic/spring-security-oauth2-boot> (observed 2026-12-28) | Unknown |
| `org.springframework.security.oauth.boot:spring-security-oauth2-autoconfigure` | `2.1.2.RELEASE` | apm9999999-zzt-facade-api | `end_of_support` | `unknown` | <https://github.com/spring-attic/spring-security-oauth2-boot> (observed 2026-12-28) | Unknown |
| `org.springframework.security.oauth.boot:spring-security-oauth2-autoconfigure` | `2.1.4.RELEASE` | apm9999999-zzt-zuul-server | `end_of_support` | `unknown` | <https://github.com/spring-attic/spring-security-oauth2-boot> (observed 2026-12-28) | Unknown |
| `react` | `^17.0.1` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `react-dom` | `^17.0.1` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `react-redux` | `^8.0.2` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `react-router` | `^5.2.0` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `react-router-dom` | `^5.2.0` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `redux` | `^4.1.0` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |
| `redux-saga` | `^1.1.3` | apm9999999-zzt-ui | `unknown` | `unknown` | Unknown | Unknown |

Notes:

- npm ranges are `unknown` because no lock file resolves them, and they were not researched. `unknown` doesn't mean supported.
- The `com.acme` dependencies, `@acme` packages and `acme-zzt-*` packages come from internal repositories. Their owners have to supply the lifecycle.
- `cf-gradle-plugin` 1.1.3 is the newest public release, dated June 2015: <https://repo1.maven.org/maven2/org/cloudfoundry/cf-gradle-plugin/maven-metadata.xml> (observed 2026-12-28). No support statement was found.
- `ya-cf-app-gradle-plugin` has a newer release candidate, 2.3.0-rc.8 from December 2018: <https://plugins.gradle.org/m2/gradle/plugin/com/github/pivotalservices/ya-cf-app-gradle-plugin/maven-metadata.xml> (observed 2026-12-28). Its GitHub repository returns 404, so no support statement was found.
- `com.oracle.ojdbc:ojdbc8` has no release after 19.3.0.0. Oracle's later drivers are published as `com.oracle.database.jdbc:ojdbc8`, up to 19.33.0.0 in the 19c line and 23.26.4.0.0 overall, so no target version exists under the declared name.
- `spring-security-oauth2-autoconfigure`, `jasypt` and `gradle-avro-plugin` are archived projects with no supported version to name.
- Spring Cloud Contract 5.0.3 is the newest release, but the 2026.0.1 Spring Cloud BOM doesn't list the project: <https://repo1.maven.org/maven2/org/springframework/cloud/spring-cloud-dependencies/2026.0.1/spring-cloud-dependencies-2026.0.1.pom> (observed 2026-12-28).
