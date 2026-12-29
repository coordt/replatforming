# ZZT Java inventory

Observed 2026-12-28. Scope: the six repositories in `tla_info.yaml`; each is a single module.
Java, Spring Boot and Gradle versions and their lifecycle belong to `inventory-eol.md`; dependencies and BOM owners belong to `inventory-dependencies.md`.

How to read the hazard tables:

- The scanner reports only the first match of each rule in a file, so later matches in the same file aren't listed.
- Every `tests-disabled` finding here is a Checkmarx folder exclusion in `cx.config`, not a skipped test. The real test skips are in the workflows, which the rule doesn't match; see `Test entrypoints`.
- Every `gradlew` line 59 finding is a comment in the wrapper script.
- `legacy-java-config` doesn't match Gradle's `sourceCompatibility = 1.8`, so its absence doesn't mean that a repository has no Java 8 setting; see `JDK roles`.

## apm9999999-zzt-api

**Lexical hazards:** scan complete

| Rule | Severity | File | Line | Message |
| --- | --- | --- | --- | --- |
| `tests-disabled` | high | `cx.config` | 6 | Review skipped tests and discovery; a successful build can execute zero tests. |
| `bytecode-tooling` | medium | `gradlebuild/dependencies.gradle` | 22 | Verify compiler/runtime support, including classfile major 69 for Java 25. |
| `dependency-platform` | medium | `gradlebuild/dependencies.gradle` | 7 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `bytecode-tooling` | medium | `gradlew` | 59 | Verify compiler/runtime support, including classfile major 69 for Java 25. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/AccessRoleEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/AuditEventEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/DepartmentEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/ExportJobEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/LedgerEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/LedgerEntryEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/NotificationEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/NotificationTemplateEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/OrderEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/OrderLineEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/ReferenceCategoryEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/ReferenceCodeEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/ReportEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/ReportRequestEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/ScheduledTaskEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/UserProfileEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/WidgetEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/WorkflowEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/WorkflowRunEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/WorkflowStepEntity.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `dependency-platform` | medium | `src/main/resources/ESAPI.properties` | 5 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `dependency-platform` | medium | `src/main/resources/application-test.properties` | 5 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `dependency-platform` | medium | `src/main/resources/application.properties` | 2 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `dependency-platform` | medium | `src/main/resources/bootstrap-local.yml` | 17 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `dependency-platform` | medium | `src/main/resources/bootstrap-prod.yml` | 39 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `dependency-platform` | medium | `src/main/resources/bootstrap-system.yml` | 39 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `dependency-platform` | medium | `src/main/resources/bootstrap-uat.yml` | 39 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `dependency-platform` | medium | `src/main/resources/bootstrap.yml` | 15 | Resolve the platform BOM and supported dependency combination before choosing versions. |

**JDK roles**

| Module | Launcher | Compiler | Release | Test JVM | Deploy JVM | Citation |
| --- | --- | --- | --- | --- | --- | --- |
| `.` | CI build job: 8, from the container image tag `java8-node18`; vendor and patch not stated. Branch build, publish and deploy jobs: Unknown (no container or Java setup) | Unknown (no toolchain declared) | 8 through `sourceCompatibility` and `targetCompatibility` 1.8; no `options.release` | Unknown (no `javaLauncher`; the CI test step is off) | 1.8.+ JRE in the system, UAT and prod manifests, vendor not stated; Unknown for `manifest.yml` and for the `cf-push` configuration, which set no JRE version | `[source:repo-file\|path:workspace/apm9999999-zzt-api/.github/workflows/zzt-api.yml\|ref:L16\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-api/.github/workflows/branch-build-plan.yml\|ref:L10-L15\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-api/.github/workflows/zzt-api.yml\|ref:L47-L61\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-api/build.gradle\|ref:L16-L17\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-api/build.gradle\|ref:L53-L55\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-api/manifest-system.yml\|ref:L11\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-api/manifest-uat.yml\|ref:L11\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-api/manifest-prod.yml\|ref:L11\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-api/manifest.yml\|ref:L7-L8\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-api/gradlebuild/deployment.gradle\|ref:L2-L14\|observed:2026-12-28]` |

- Build entrypoints:
  - CI: `./gradlew clean assemble`. `[source:repo-file|path:workspace/apm9999999-zzt-api/.github/workflows/zzt-api.yml|ref:L23|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-api/.github/workflows/branch-build-plan.yml|ref:L15|observed:2026-12-28]`
  - README: `./gradlew clean build`. `[source:repo-file|path:workspace/apm9999999-zzt-api/README.md|ref:L9|observed:2026-12-28]`
- Test entrypoints:
  - `./gradlew test`, on the JUnit Platform. `[source:repo-file|path:workspace/apm9999999-zzt-api/.github/workflows/zzt-api.yml|ref:L24-L26|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-api/build.gradle|ref:L53-L55|observed:2026-12-28]`
  - CI never runs it: `unit_tests_available` is `"false"`, commented "no unit tests available for this service", and `assemble` doesn't run tests. `[source:repo-file|path:workspace/apm9999999-zzt-api/.github/workflows/zzt-api.yml|ref:L9-L10|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-api/.github/workflows/zzt-api.yml|ref:L23|observed:2026-12-28]`
  - The comment doesn't match the checkout: `src/test/java` has 54 files with `@Test` methods, plus a contract base class and one contract. The tree is wired into the Gradle build but not into CI.
- Generated-code owners:
  - OpenAPI interfaces and models, `build/generated/openapi/src/main/java`: `openApiGenerate`, which `compileJava` depends on, module `.`, generated at build
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/build.gradle|ref:L23-L45|observed:2026-12-28]`
    - The input is `src/main/resources/zzt-api.yaml`. `WidgetController` imports the generated types: `[source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/controller/WidgetController.java|ref:L3-L4|observed:2026-12-28]`
  - Avro classes from `src/main/avro/WidgetBatch.avdl`, namespace `com.acme.zzt.avro`; output path not declared: the Avro Gradle plugin, applied by class name, module `.`, generated at build
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/build.gradle|ref:L9-L12|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-api/src/main/avro/WidgetBatch.avdl|ref:L1-L8|observed:2026-12-28]`
    - No Java source in the repository refers to these classes.
  - Contract tests from `src/test/resources/contracts/`; output path not declared: the Spring Cloud Contract Gradle plugin, with base class `com.acme.zzt.ContractBase`, module `.`, generated at build
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-api/build.gradle|ref:L8|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-api/build.gradle|ref:L48-L51|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-api/src/test/resources/contracts/shouldListWidgets.groovy|ref:L3-L20|observed:2026-12-28]`
    - This is test code, not part of the application JAR.
- Unknowns:
  - Launcher JDK of the branch build, publish and deploy jobs.
  - Compiler JDK and test JVM.
  - Whether the JRE pin in the manifests reaches the deployed app. The workflow deploys with `./gradlew cf-push`, whose configuration names no manifest and no JRE version. `[source:repo-file|path:workspace/apm9999999-zzt-api/.github/workflows/zzt-api.yml|ref:L60-L61|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-api/gradlebuild/deployment.gradle|ref:L2-L14|observed:2026-12-28]`

## apm9999999-zzt-eureka-server

**Lexical hazards:** scan complete

| Rule | Severity | File | Line | Message |
| --- | --- | --- | --- | --- |
| `legacy-java-config` | medium | `.github/workflows/zzt-eureka-server-branch-build-plan.yml` | 20 | Reconcile build launcher, compiler release, test launcher, CI, and runtime Java versions. |
| `tests-disabled` | high | `cx.config` | 6 | Review skipped tests and discovery; a successful build can execute zero tests. |
| `dependency-platform` | medium | `gradlebuild/dependencies.gradle` | 4 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `bytecode-tooling` | medium | `gradlebuild/deployment.gradle` | 2 | Verify compiler/runtime support, including classfile major 69 for Java 25. |
| `bytecode-tooling` | medium | `gradlew` | 59 | Verify compiler/runtime support, including classfile major 69 for Java 25. |
| `dependency-platform` | medium | `src/main/java/com/acme/zzt/RegistryApplication.java` | 5 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `removed-javaee` | high | `src/main/java/com/acme/zzt/RegistryApplication.java` | 4 | Review modules removed from the JDK; select API and implementation matching the framework namespace. |
| `dependency-platform` | medium | `src/main/resources/ESAPI.properties` | 10 | Resolve the platform BOM and supported dependency combination before choosing versions. |

**JDK roles**

| Module | Launcher | Compiler | Release | Test JVM | Deploy JVM | Citation |
| --- | --- | --- | --- | --- | --- | --- |
| `.` | Temurin 8 and 17 (CI build matrix); Temurin 8 (branch build and deploy); 17, vendor not stated (Sonar job); patch not stated | Unknown (no toolchain declared) | 8 through `sourceCompatibility` and `targetCompatibility` 1.8; no `options.release` | Unknown (no `javaLauncher`; CI skips tests) | Unknown (`java_buildpack`, no JRE version) | `[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server.yml\|ref:L11-L19\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server-branch-build-plan.yml\|ref:L17-L20\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server.yml\|ref:L32-L37\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/build.gradle\|ref:L21-L22\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server.yml\|ref:L23-L24\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/manifest.yml\|ref:L7-L8\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-eureka-server/gradlebuild/deployment.gradle\|ref:L4-L21\|observed:2026-12-28]` |

- Build entrypoints:
  - `gradle clean build -x test`, with a Gradle that the workflow installs, not the checked-in wrapper. `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server.yml|ref:L20-L24|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server-branch-build-plan.yml|ref:L21-L25|observed:2026-12-28]`
- Test entrypoints:
  - Unknown: no file invokes the tests. Both build workflows pass `-x test`, one with the comment "Tests unavailable on shared runners". `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server.yml|ref:L23-L24|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server-branch-build-plan.yml|ref:L25-L27|observed:2026-12-28]`
  - One JUnit 4 test class exists, in the default Gradle test source set. CI doesn't run it. `[source:repo-file|path:workspace/apm9999999-zzt-eureka-server/src/test/java/com/acme/zzt/RegistryApplicationTests.java|ref:L3-L18|observed:2026-12-28]`
- Generated-code owners: None
- Unknowns:
  - Compiler JDK, test JVM and deploy JVM.
  - Which matrix JDK, if either, produces a released artifact. The branch workflow deploys its own JDK 8 build, and no workflow has a publish step.

## apm9999999-zzt-facade-api

**Lexical hazards:** scan complete

| Rule | Severity | File | Line | Message |
| --- | --- | --- | --- | --- |
| `annotation-processing` | medium | `build.gradle` | 18 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `dependency-platform` | medium | `build.gradle` | 6 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `tests-disabled` | high | `cx.config` | 6 | Review skipped tests and discovery; a successful build can execute zero tests. |
| `annotation-processing` | medium | `gradlebuild/dependencies.gradle` | 41 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `dependency-platform` | medium | `gradlebuild/dependencies.gradle` | 5 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `bytecode-tooling` | medium | `gradlew` | 59 | Verify compiler/runtime support, including classfile major 69 for Java 25. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/HttpValidationFilterConfiguration.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/clients/SchedulerJobRequest.java` | 3 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/clients/SchedulerJobResponse.java` | 3 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/clients/SchedulerSession.java` | 3 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dao/entity/AuditEvent.java` | 8 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/AuditEvent.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dao/entity/Customer.java` | 8 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/Customer.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dao/entity/JobRun.java` | 8 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/JobRun.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dao/entity/JobSchedule.java` | 8 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/JobSchedule.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dao/entity/Ledger.java` | 8 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/Ledger.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dao/entity/LedgerEntry.java` | 8 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/LedgerEntry.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dao/entity/OrderLine.java` | 8 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/OrderLine.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dao/entity/StockLevel.java` | 8 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/StockLevel.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dao/entity/Supplier.java` | 8 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/Supplier.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dao/entity/Warehouse.java` | 8 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/Warehouse.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dao/entity/Widget.java` | 8 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/Widget.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dao/entity/WidgetOrder.java` | 8 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/WidgetOrder.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dao/entity/WidgetType.java` | 8 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/dao/entity/WidgetType.java` | 4 | Align framework, application server, API, provider, and generated code namespaces. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dto/AuditDto.java` | 3 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dto/ErrorDto.java` | 3 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dto/JobDto.java` | 3 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dto/LedgerDto.java` | 3 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dto/OrderDto.java` | 3 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `annotation-processing` | medium | `src/main/java/com/acme/zzt/dto/WidgetDto.java` | 3 | Declare processors explicitly; Java 23+ no longer implicitly discovers them as before. |
| `dependency-platform` | medium | `src/main/resources/application.properties` | 2 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `dependency-platform` | medium | `src/main/resources/bootstrap-local.yml` | 19 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `dependency-platform` | medium | `src/main/resources/bootstrap-prod.yml` | 16 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `dependency-platform` | medium | `src/main/resources/bootstrap-system.yml` | 16 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `dependency-platform` | medium | `src/main/resources/bootstrap-uat.yml` | 16 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `dependency-platform` | medium | `src/main/resources/bootstrap.yml` | 14 | Resolve the platform BOM and supported dependency combination before choosing versions. |
| `bytecode-tooling` | medium | `src/test/java/com/acme/zzt/contract/WidgetContractTest.java` | 23 | Verify compiler/runtime support, including classfile major 69 for Java 25. |
| `dependency-platform` | medium | `src/test/resources/application-test.properties` | 6 | Resolve the platform BOM and supported dependency combination before choosing versions. |

**JDK roles**

| Module | Launcher | Compiler | Release | Test JVM | Deploy JVM | Citation |
| --- | --- | --- | --- | --- | --- | --- |
| `.` | 8 (`actions/setup-java@v1`); vendor and patch not stated | Unknown (no toolchain declared) | 8 through `sourceCompatibility` and `targetCompatibility` 1.8; no `options.release` | Unknown (no `javaLauncher`; CI skips tests) | Unknown (`java_buildpack_offline`, no JRE version) | `[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml\|ref:L19-L30\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L27-L28\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/build.gradle\|ref:L75-L77\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml\|ref:L31-L34\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/manifest-system.yml\|ref:L7-L13\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/manifest-uat.yml\|ref:L7-L13\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/manifest-prod.yml\|ref:L7-L13\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-facade-api/manifest.yml\|ref:L7-L12\|observed:2026-12-28]` |

- Build entrypoints:
  - `gradle-${GRADLE_VERSION}/bin/gradle clean build -x test`, not the checked-in wrapper. `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml|ref:L33-L34|observed:2026-12-28]`
- Test entrypoints:
  - Unknown: no file invokes the tests. The CI "Unit tests" step only prints "Unit tests unavailable; skipping test execution". `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml|ref:L31-L34|observed:2026-12-28]`
  - `src/test/java` has 17 files with `@Test` methods. The Gradle `test` task is set up for the JUnit Platform, but CI doesn't run it. `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/build.gradle|ref:L74-L77|observed:2026-12-28]`
- Generated-code owners:
  - OpenAPI interfaces and models, `build/generated/openapi/src/main/java`: `openApiGenerate`, a `JavaExec` task that runs the generator CLI and that `compileJava` depends on, module `.`, generated at build
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/build.gradle|ref:L39-L72|observed:2026-12-28]`
    - The input is `src/main/resources/zzt-openapi.yml`. `WidgetController` imports the generated types: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/controller/WidgetController.java|ref:L4-L5|observed:2026-12-28]`
  - Lombok members, added to the compiled classes with no source tree: the Lombok annotation processor, declared on `annotationProcessor`, module `.`, generated at build
    - Evidence: `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:L41-L42|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/build.gradle|ref:L17-L19|observed:2026-12-28]`
    - 22 source files import Lombok. The Lombok Gradle plugin is declared with `apply false`, so it owns nothing.
  - The contract file generates no tests: the Spring Cloud Contract Gradle plugin isn't applied, and `WidgetContractTest` reads the contract at run time. `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/build.gradle|ref:L13-L23|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/test/java/com/acme/zzt/contract/WidgetContractTest.java|ref:L23|observed:2026-12-28]`
- Unknowns:
  - Compiler JDK, test JVM and deploy JVM.
  - Where the CI Gradle comes from: no workflow step creates the `gradle-<version>/` folder, and it isn't in the checkout.

## apm9999999-zzt-restapi-client

This repository has no Java sources. Its Gradle build applies the `java` plugin, fetches a published client JAR and deploys it. `[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/README.md|ref:L3-L6|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/build.gradle|ref:L10|observed:2026-12-28]`

**Lexical hazards:** scan complete

| Rule | Severity | File | Line | Message |
| --- | --- | --- | --- | --- |
| `bytecode-tooling` | medium | `gradlebuild/deployment.gradle` | 3 | Verify compiler/runtime support, including classfile major 69 for Java 25. |
| `bytecode-tooling` | medium | `gradlew` | 59 | Verify compiler/runtime support, including classfile major 69 for Java 25. |

**JDK roles**

| Module | Launcher | Compiler | Release | Test JVM | Deploy JVM | Citation |
| --- | --- | --- | --- | --- | --- | --- |
| `.` | 8 (container image tag `java:8`); vendor and patch not stated | Unknown (nothing to compile; no toolchain) | Unknown (no release, source or target level) | Unknown (no tests) | Unknown (no buildpack or JRE version) | `[source:repo-file\|path:workspace/apm9999999-zzt-restapi-client/.github/workflows/zzt-restapi-client.yml\|ref:L25\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-restapi-client/.github/workflows/zzt-restapi-client.yml\|ref:L57\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-restapi-client/.github/workflows/zzt-restapi-client.yml\|ref:L69\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-restapi-client/.github/workflows/zzt-restapi-client.yml\|ref:L82\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-restapi-client/build.gradle\|ref:L10-L28\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-restapi-client/manifest.yml\|ref:L1-L11\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-restapi-client/gradlebuild/deployment.gradle\|ref:L11-L28\|observed:2026-12-28]` |

- Build entrypoints:
  - `./gradlew clean build -x test -x check`, which packages the fetched JAR and `manifest.yml` in a zip. `[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/.github/workflows/zzt-restapi-client.yml|ref:L29|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/README.md|ref:L12|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/gradlebuild/distribute.gradle|ref:L1-L7|observed:2026-12-28]`
- Test entrypoints:
  - None. The module has no test sources, and CI passes `-x test -x check`. `[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/.github/workflows/zzt-restapi-client.yml|ref:L12|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/.github/workflows/zzt-restapi-client.yml|ref:L29|observed:2026-12-28]`
- Generated-code owners: None
- Unknowns:
  - Compiler JDK, release, test JVM and deploy JVM.
  - The Java level of the fetched client JAR, which this repository doesn't state.

## apm9999999-zzt-ui

This repository has no Java sources. It has a Gradle build that applies the `java` plugin and wraps the Yarn build. `[source:repo-file|path:workspace/apm9999999-zzt-ui/build.gradle|ref:L10-L16|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-ui/gradle/distribute.gradle|ref:L1-L18|observed:2026-12-28]`

**Lexical hazards:** scan complete

| Rule | Severity | File | Line | Message |
| --- | --- | --- | --- | --- |
| `tests-disabled` | high | `cx.config` | 5 | Review skipped tests and discovery; a successful build can execute zero tests. |

**JDK roles**

| Module | Launcher | Compiler | Release | Test JVM | Deploy JVM | Citation |
| --- | --- | --- | --- | --- | --- | --- |
| `.` | 8 (container image tag `openjdk:8`); patch not stated | Unknown (nothing to compile; no toolchain) | Unknown (no release, source or target level) | Unknown (no Java tests) | Unknown (static-app buildpack; no JVM setting) | `[source:repo-file\|path:workspace/apm9999999-zzt-ui/.github/workflows/zzt-ui.yml\|ref:L23-L24\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-ui/build.gradle\|ref:L10-L30\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-ui/gradle/test.gradle\|ref:L1-L11\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-ui/manifest.yml\|ref:L4\|observed:2026-12-28]` |

- Build entrypoints:
  - `clean build publish -Punit_tests_available=false`, passed to the shared action `acme-internal/actions/gradle-build@v1`. The repository has no Gradle wrapper. `[source:repo-file|path:workspace/apm9999999-zzt-ui/.github/workflows/zzt-ui.yml|ref:L31-L39|observed:2026-12-28]`
  - Gradle runs `yarn install` and `yarn build`. `[source:repo-file|path:workspace/apm9999999-zzt-ui/gradle/test.gradle|ref:L1-L3|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-ui/gradle/distribute.gradle|ref:L1-L4|observed:2026-12-28]`
- Test entrypoints:
  - `yarn test`, through the Gradle task `uiTest`, which `test` depends on. It runs only with `-Punit_tests_available=true`. `[source:repo-file|path:workspace/apm9999999-zzt-ui/gradle/test.gradle|ref:L5-L11|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-ui/package.json|ref:L13|observed:2026-12-28]`
  - CI passes `false`, so the 36 JavaScript test files in `__test__/` don't run there. `[source:repo-file|path:workspace/apm9999999-zzt-ui/.github/workflows/zzt-ui.yml|ref:L35-L36|observed:2026-12-28]`
  - The module has no Java tests.
- Generated-code owners: None
- Unknowns:
  - Compiler JDK, release, test JVM and deploy JVM.
  - What the shared build action does beyond its arguments; its source isn't in this repository.

## apm9999999-zzt-zuul-server

**Lexical hazards:** scan complete

| Rule | Severity | File | Line | Message |
| --- | --- | --- | --- | --- |
| `legacy-java-config` | medium | `.github/workflows/zzt-zuul-server-branch-build-plan.yml` | 18 | Reconcile build launcher, compiler release, test launcher, CI, and runtime Java versions. |
| `legacy-java-config` | medium | `.github/workflows/zzt-zuul-server.yml` | 16 | Reconcile build launcher, compiler release, test launcher, CI, and runtime Java versions. |
| `bytecode-tooling` | medium | `gradlew` | 59 | Verify compiler/runtime support, including classfile major 69 for Java 25. |
| `jakarta-boundary` | medium | `src/main/java/com/acme/zzt/config/WebSecurityConfig.java` | 5 | Align framework, application server, API, provider, and generated code namespaces. |
| `dependency-platform` | medium | `src/main/resources/ESAPI.properties` | 5 | Resolve the platform BOM and supported dependency combination before choosing versions. |

**JDK roles**

| Module | Launcher | Compiler | Release | Test JVM | Deploy JVM | Citation |
| --- | --- | --- | --- | --- | --- | --- |
| `.` | Temurin 8 (CI build job); 8, vendor not stated (branch build and deploy); Temurin 17 (Sonar job); patch not stated | Unknown (no toolchain declared) | 8 through `sourceCompatibility` and `targetCompatibility` 1.8; no `options.release` | Unknown (no tests) | Unknown (`java_buildpack_offline`, no JRE version) | `[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server.yml\|ref:L13-L16\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server-branch-build-plan.yml\|ref:L18\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server.yml\|ref:L27-L30\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/build.gradle\|ref:L10-L11\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/manifest.yml\|ref:L7-L14\|observed:2026-12-28]`<br>`[source:repo-file\|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle\|ref:L26-L38\|observed:2026-12-28]` |

- Build entrypoints:
  - CI: `clean build -x test`. Branch build: `clean build cf-push -PcfDeploy -PcfEnv=<environment>`. Both workflows name a Gradle version instead of using the checked-in wrapper. `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server.yml|ref:L17-L20|observed:2026-12-28]` `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server-branch-build-plan.yml|ref:L15-L20|observed:2026-12-28]`
- Test entrypoints:
  - None. The module has no `src/test` tree and declares no test dependencies. `[source:repo-file|path:workspace/apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle|ref:L1-L8|observed:2026-12-28]`
- Generated-code owners: None
- Unknowns:
  - Compiler JDK, test JVM and deploy JVM.
