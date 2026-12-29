# ZZT deployment inventory

## Scope and provenance

Observed 2026-12-28 in the working copies under `workspace/`, for the six application repositories
that `data/zzt/tla_info.yaml` lists (lines 19-24).
`apm9999999-zzt-infrastructure` and `apm9999999-zzt-isolation-zone` don't exist yet, so they weren't searched.

This document records what the source declares. It is not evidence of what runs in PCF.
No PCF foundation, deployment log or release record was available.

- No repository has a `vars-file`, and no manifest contains a `((variable))`.
- In a repository's section, evidence paths are relative to that repository. Elsewhere they start with its name.
- Each attribute has one row per source that declares it. `(Gradle)` marks a value from a build file.
  All other values come from a manifest. "Unknowns and conflicts" compares the two.
- An attribute with no row isn't declared. PCF defaults aren't filled in.
- `env` and `services` rows list names only.
- Environment `none named` marks a declaration that no environment selects.
- Gradle memory and disk numbers are copied as written. The source states no unit for them.

## Environments

An environment counts as deployed here when a workflow has a job that pushes to it.
That shows that a deployment path exists, not that it was used.

| Environment | Repository | Workflow that pushes to it | Other evidence |
| --- | --- | --- | --- |
| `system` | `apm9999999-zzt-api` | `apm9999999-zzt-api/.github/workflows/zzt-api.yml:55-65`, to space `zzt-system` | `apm9999999-zzt-api/manifest-system.yml:3` |
| `system` | `apm9999999-zzt-eureka-server` | `apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server-branch-build-plan.yml:9,29`, started by hand | `apm9999999-zzt-eureka-server/gradlebuild/config.groovy:2-11` |
| `system` | `apm9999999-zzt-facade-api` | `apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml:62-70`, from `develop` | `apm9999999-zzt-facade-api/manifest-system.yml:3` |
| `system` | `apm9999999-zzt-restapi-client` | `apm9999999-zzt-restapi-client/.github/workflows/zzt-restapi-client.yml:66-77` | `apm9999999-zzt-restapi-client/gradlebuild/config.groovy:3-7` |
| `system` | `apm9999999-zzt-ui` | `apm9999999-zzt-ui/.github/workflows/zzt-ui.yml:74-83` | `apm9999999-zzt-ui/gradle/deployment.gradle:5` |
| `system` | `apm9999999-zzt-zuul-server` | `apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server-branch-build-plan.yml:11,20`, started by hand | `apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle:24` |
| `uat` | `apm9999999-zzt-api` | none found in source | `apm9999999-zzt-api/manifest-uat.yml:3` |
| `uat` | `apm9999999-zzt-eureka-server` | `apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server-branch-build-plan.yml:9,29`, started by hand | `apm9999999-zzt-eureka-server/gradlebuild/config.groovy:12-21` |
| `uat` | `apm9999999-zzt-facade-api` | `apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml:72-80`, from `release/` branches | `apm9999999-zzt-facade-api/manifest-uat.yml:3` |
| `uat` | `apm9999999-zzt-restapi-client` | `apm9999999-zzt-restapi-client/.github/workflows/zzt-restapi-client.yml:79-90` | `apm9999999-zzt-restapi-client/gradlebuild/config.groovy:8-12` |
| `uat` | `apm9999999-zzt-ui` | `apm9999999-zzt-ui/.github/workflows/zzt-ui.yml:85-94`, started by hand | `apm9999999-zzt-ui/gradle/deployment.gradle:6` |
| `uat` | `apm9999999-zzt-zuul-server` | `apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server-branch-build-plan.yml:11,20`, started by hand | Spring profile file `apm9999999-zzt-zuul-server/src/main/resources/bootstrap-uat.yml:1-26` |
| `prod` | `apm9999999-zzt-api` | none found in source, rollback only: `apm9999999-zzt-api/.github/workflows/zzt-api-prod-rollback.yml:13-20` | `apm9999999-zzt-api/manifest-prod.yml:3` |
| `prod` | `apm9999999-zzt-eureka-server` | `apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server-branch-build-plan.yml:9,29`, started by hand | Rollback: `apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server-prod-rollback.yml:14-15` |
| `prod` | `apm9999999-zzt-facade-api` | `apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml:82-90`, from `main` | `apm9999999-zzt-facade-api/manifest-prod.yml:3` |
| `prod` | `apm9999999-zzt-restapi-client` | none found in source, rollback only: `apm9999999-zzt-restapi-client/.github/workflows/zzt-restapi-client-prod-rollback.yml:14-15` | `apm9999999-zzt-restapi-client/gradlebuild/config.groovy:13-17` |
| `prod` | `apm9999999-zzt-ui` | `apm9999999-zzt-ui/.github/workflows/zzt-ui.yml:96-105`, started by hand | `apm9999999-zzt-ui/gradle/deployment.gradle:7` |
| `prod` | `apm9999999-zzt-zuul-server` | none found in source, rollback only: `apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server-prod-rollback.yml:15-16` | Spring profile file `apm9999999-zzt-zuul-server/src/main/resources/bootstrap-prod.yml:1-26` |

The CMDB gives the application's status as "In Production" (`data/zzt/evidence/zzt-cmdb.md:13`).
It doesn't say which repositories that covers.

### Names with no deployment evidence

| Name | Where it appears | Assessment |
| --- | --- | --- |
| `local` | `bootstrap-local.yml` in the API, Eureka, facade and Zuul repositories; `apm9999999-zzt-restapi-client/README.md:28` | Developer profile. `apm9999999-zzt-api/README.md:11` uses it to run locally. |
| `development` | `apm9999999-zzt-ui/.env.development:1` | UI build mode. No workflow deploys it. |
| `test` in the API | `apm9999999-zzt-api/src/main/resources/application-test.properties:1-2` | Test profile that uses an in-memory H2 database. |
| `test` in Zuul | `apm9999999-zzt-zuul-server/src/main/resources/bootstrap-test.yml:11,19` | No workflow deploys it, but the profile names a UI host under `apps.acme.example`. Whether a deployed `test` environment exists or existed is `unknown`. |
| `dev` | `apm9999999-zzt-api/src/main/resources/nform/dev/jdbc-sink.json:2,6,7` | Kafka connector configuration only. No app is pushed to `dev`. |
| `default` | `apm9999999-zzt-facade-api/manifest.yml:12` | Profile in a manifest that no workflow names. |
| `cloud` | `apm9999999-zzt-zuul-server/manifest.yml:14`; `apm9999999-zzt-eureka-server/src/main/resources/application.yml:31` | Platform profile, not an environment. |

### Names that may mean one environment

These are listed side by side and not merged.

| Names | Where |
| --- | --- |
| `system`, `zzt-system` | The API's workflow pushes to space `zzt-system` (`apm9999999-zzt-api/.github/workflows/zzt-api.yml:61`). The other five repositories use space `system`. |
| `system`, `dev` | The Kafka connector folders in `apm9999999-zzt-api/src/main/resources/nform/` are `dev`, `uat` and `prod`, with no `system`. The API's Spring profiles are `system`, `uat` and `prod`, with no `dev`. |
| `prod`, `production` | `production` is the UI build mode in `apm9999999-zzt-ui/.env.production:1`. Its workflow uses `prod` (`apm9999999-zzt-ui/.github/workflows/zzt-ui.yml:101`). |

### PCF targets by repository

| Repository | API endpoint | Organization | Space | Evidence |
| --- | --- | --- | --- | --- |
| `apm9999999-zzt-api` | `api.cloudfoundry.acme.example` (default) | `zzt-org` (default) | `zzt-system` | `apm9999999-zzt-api/gradlebuild/deployment.gradle:3,6,7`; `apm9999999-zzt-api/.github/workflows/zzt-api.yml:61` |
| `apm9999999-zzt-eureka-server` | `https://api.cf-system.acme.example`, `https://api.cf-uat.acme.example`, `https://api.cf-prod.acme.example` | `zzt` | `system`, `uat`, `prod` | `apm9999999-zzt-eureka-server/gradlebuild/config.groovy:4-6,14-16,24-26` |
| `apm9999999-zzt-facade-api`, workflow | `https://api.cf-nonprod.acme.example` for `system` and `uat`, `https://api.cf-prod.acme.example` for `prod` | not declared | `system`, `uat`, `prod` | `apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml:68-69,78-79,88-89` |
| `apm9999999-zzt-facade-api`, Gradle | `api.cf.acme.example` | `zzt` | `system` (default) | `apm9999999-zzt-facade-api/gradlebuild/deployment.gradle:3,6,7` |
| `apm9999999-zzt-restapi-client` | `https://api.cf.acme.example` | `acme-zzt` | `system`, `uat`, `prod` | `apm9999999-zzt-restapi-client/gradlebuild/deployment.gradle:12`; `apm9999999-zzt-restapi-client/gradlebuild/config.groovy:4-5,9-10,14-15` |
| `apm9999999-zzt-ui` | `https://api.pcf-<environment>.acme.example` | `zzt-org` | the environment name | `apm9999999-zzt-ui/gradle/deployment.gradle:11-13` |
| `apm9999999-zzt-zuul-server` | `https://api.pcf.acme.example` | `acme-zzt` | the environment name | `apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle:27-29` |

## apm9999999-zzt-api

| Environment | App | Attribute | Declared value | Evidence |
| --- | --- | --- | --- | --- |
| `system` | `apm9999999-zzt-api-system` | memory | `1536M` | `manifest-system.yml:4` |
| `system` | `apm9999999-zzt-api-system` | instances | `1` | `manifest-system.yml:5` |
| `system` | `apm9999999-zzt-api-system` | path | `build/libs/apm9999999-zzt-api-1.0.0-SNAPSHOT.jar` | `manifest-system.yml:6` |
| `system` | `apm9999999-zzt-api-system` | buildpacks | `java_buildpack_offline` | `manifest-system.yml:7-8` |
| `system` | `apm9999999-zzt-api-system` | env names | `SPRING_PROFILES_ACTIVE`, `JBP_CONFIG_OPEN_JDK_JRE` | `manifest-system.yml:9-11` |
| `system` | `apm9999999-zzt-api-system` | services | `zzt-eureka-service`, `zzt-credential-service`, `acme-observability`, `acme-conjur` | `manifest-system.yml:12-16` |
| `system` | `apm9999999-zzt-api` | file path (Gradle) | `$buildDir/libs/apm9999999-zzt-api-${project.version}.jar` | `gradlebuild/deployment.gradle:9` |
| `system` | `apm9999999-zzt-api` | buildpack (Gradle) | `java_buildpack_offline` | `gradlebuild/deployment.gradle:10` |
| `system` | `apm9999999-zzt-api` | memory (Gradle) | `1536` | `gradlebuild/deployment.gradle:11` |
| `system` | `apm9999999-zzt-api` | instances (Gradle) | `2` | `gradlebuild/deployment.gradle:12` |
| `system` | `apm9999999-zzt-api` | timeout (Gradle) | `180` | `gradlebuild/deployment.gradle:13` |
| `uat` | `apm9999999-zzt-api-uat` | memory | `1536M` | `manifest-uat.yml:4` |
| `uat` | `apm9999999-zzt-api-uat` | instances | `1` | `manifest-uat.yml:5` |
| `uat` | `apm9999999-zzt-api-uat` | path | `build/libs/apm9999999-zzt-api-1.0.0-SNAPSHOT.jar` | `manifest-uat.yml:6` |
| `uat` | `apm9999999-zzt-api-uat` | buildpacks | `java_buildpack_offline` | `manifest-uat.yml:7-8` |
| `uat` | `apm9999999-zzt-api-uat` | env names | `SPRING_PROFILES_ACTIVE`, `JBP_CONFIG_OPEN_JDK_JRE` | `manifest-uat.yml:9-11` |
| `uat` | `apm9999999-zzt-api-uat` | services | `zzt-eureka-service`, `zzt-credential-service`, `acme-observability`, `acme-conjur` | `manifest-uat.yml:12-16` |
| `prod` | `apm9999999-zzt-api-prod` | memory | `2G` | `manifest-prod.yml:4` |
| `prod` | `apm9999999-zzt-api-prod` | instances | `3` | `manifest-prod.yml:5` |
| `prod` | `apm9999999-zzt-api-prod` | path | `build/libs/apm9999999-zzt-api-1.0.0-SNAPSHOT.jar` | `manifest-prod.yml:6` |
| `prod` | `apm9999999-zzt-api-prod` | buildpacks | `java_buildpack_offline` | `manifest-prod.yml:7-8` |
| `prod` | `apm9999999-zzt-api-prod` | env names | `SPRING_PROFILES_ACTIVE`, `JBP_CONFIG_OPEN_JDK_JRE` | `manifest-prod.yml:9-11` |
| `prod` | `apm9999999-zzt-api-prod` | services | `zzt-eureka-service`, `zzt-credential-service`, `acme-observability`, `acme-conjur` | `manifest-prod.yml:12-16` |
| none named | `apm9999999-zzt-api` | memory | `1536M` | `manifest.yml:4` |
| none named | `apm9999999-zzt-api` | instances | `1` | `manifest.yml:5` |
| none named | `apm9999999-zzt-api` | path | `build/libs/apm9999999-zzt-api-1.0.0-SNAPSHOT.jar` | `manifest.yml:6` |
| none named | `apm9999999-zzt-api` | buildpacks | `java_buildpack_offline` | `manifest.yml:7-8` |
| none named | `apm9999999-zzt-api` | services | `zzt-eureka-service`, `zzt-credential-service`, `acme-observability` | `manifest.yml:9-12` |

The Gradle rows are under `system` because the only push in a workflow is `cf-push` to `zzt-system`
(`.github/workflows/zzt-api.yml:61`).
That job depends on `publish`, which runs only for `main` (`.github/workflows/zzt-api.yml:48,56`).

## apm9999999-zzt-eureka-server

| Environment | App | Attribute | Declared value | Evidence |
| --- | --- | --- | --- | --- |
| `system` | `zzt-eureka-server-system` | uri (Gradle) | `zzt-eureka-server-system.apps.acme.example` | `gradlebuild/config.groovy:8` |
| `system` | `zzt-eureka-server-system` | instances (Gradle) | `1` | `gradlebuild/config.groovy:9` |
| `uat` | `zzt-eureka-server-uat` | uri (Gradle) | `zzt-eureka-server-uat.apps.acme.example` | `gradlebuild/config.groovy:18` |
| `uat` | `zzt-eureka-server-uat` | instances (Gradle) | `2` | `gradlebuild/config.groovy:19` |
| `prod` | `zzt-eureka-server-prod` | uri (Gradle) | `zzt-eureka-server-prod.apps.acme.example` | `gradlebuild/config.groovy:28` |
| `prod` | `zzt-eureka-server-prod` | instances (Gradle) | `3` | `gradlebuild/config.groovy:29` |
| `system`, `uat`, `prod` | `zzt-eureka-server-<environment>` | memory (Gradle) | `1024` | `gradlebuild/deployment.gradle:13` |
| `system`, `uat`, `prod` | `zzt-eureka-server-<environment>` | file (Gradle) | `bootJar.archivePath` | `gradlebuild/deployment.gradle:14` |
| `system`, `uat`, `prod` | `zzt-eureka-server-<environment>` | services (Gradle) | `zzt-eureka-service`, `zzt-credential-service`, `acme-observability` | `gradlebuild/deployment.gradle:15-19` |
| `system`, `uat`, `prod` | `zzt-eureka-server-<environment>` | env names (Gradle) | `SPRING_PROFILES_ACTIVE` | `gradlebuild/deployment.gradle:20` |
| none named | `zzt-eureka-server` | memory | `1G` | `manifest.yml:4` |
| none named | `zzt-eureka-server` | instances | `1` | `manifest.yml:5` |
| none named | `zzt-eureka-server` | path | `build/libs/zzt-eureka-server-1.0.0-SNAPSHOT.jar` | `manifest.yml:6` |
| none named | `zzt-eureka-server` | buildpacks | `java_buildpack` | `manifest.yml:7-8` |
| none named | `zzt-eureka-server` | services | `zzt-eureka-service`, `zzt-credential-service`, `acme-observability` | `manifest.yml:9-12` |

The app names come from `gradlebuild/config.groovy:7,17,27`.
The workflow passes the environment as `deployEnv`
(`.github/workflows/zzt-eureka-server-branch-build-plan.yml:29`), which selects the block in `config.groovy`
(`gradlebuild/deployment.gradle:1-2`).

## apm9999999-zzt-facade-api

| Environment | App | Attribute | Declared value | Evidence |
| --- | --- | --- | --- | --- |
| `system` | `zzt-facade-api-system` | path | `build/libs/zzt-facade-api.jar` | `manifest-system.yml:4` |
| `system` | `zzt-facade-api-system` | memory | `1G` | `manifest-system.yml:5` |
| `system` | `zzt-facade-api-system` | instances | `1` | `manifest-system.yml:6` |
| `system` | `zzt-facade-api-system` | buildpacks | `java_buildpack_offline` | `manifest-system.yml:7-8` |
| `system` | `zzt-facade-api-system` | health-check-type | `http` | `manifest-system.yml:9` |
| `system` | `zzt-facade-api-system` | health-check-http-endpoint | `/actuator/health` | `manifest-system.yml:10` |
| `system` | `zzt-facade-api-system` | env names | `SPRING_PROFILES_ACTIVE`, `SECRETS_FILE` | `manifest-system.yml:11-13` |
| `system` | `zzt-facade-api-system` | services | `zzt-registry`, `zzt-credentials`, `acme-observability`, `acme-secrets` | `manifest-system.yml:14-18` |
| `uat` | `zzt-facade-api-uat` | path | `build/libs/zzt-facade-api.jar` | `manifest-uat.yml:4` |
| `uat` | `zzt-facade-api-uat` | memory | `1G` | `manifest-uat.yml:5` |
| `uat` | `zzt-facade-api-uat` | instances | `1` | `manifest-uat.yml:6` |
| `uat` | `zzt-facade-api-uat` | buildpacks | `java_buildpack_offline` | `manifest-uat.yml:7-8` |
| `uat` | `zzt-facade-api-uat` | health-check-type | `http` | `manifest-uat.yml:9` |
| `uat` | `zzt-facade-api-uat` | health-check-http-endpoint | `/actuator/health` | `manifest-uat.yml:10` |
| `uat` | `zzt-facade-api-uat` | env names | `SPRING_PROFILES_ACTIVE`, `SECRETS_FILE` | `manifest-uat.yml:11-13` |
| `uat` | `zzt-facade-api-uat` | services | `zzt-registry`, `zzt-credentials`, `acme-observability`, `acme-secrets` | `manifest-uat.yml:14-18` |
| `prod` | `zzt-facade-api-prod` | path | `build/libs/zzt-facade-api.jar` | `manifest-prod.yml:4` |
| `prod` | `zzt-facade-api-prod` | memory | `1G` | `manifest-prod.yml:5` |
| `prod` | `zzt-facade-api-prod` | instances | `2` | `manifest-prod.yml:6` |
| `prod` | `zzt-facade-api-prod` | buildpacks | `java_buildpack_offline` | `manifest-prod.yml:7-8` |
| `prod` | `zzt-facade-api-prod` | health-check-type | `http` | `manifest-prod.yml:9` |
| `prod` | `zzt-facade-api-prod` | health-check-http-endpoint | `/actuator/health` | `manifest-prod.yml:10` |
| `prod` | `zzt-facade-api-prod` | env names | `SPRING_PROFILES_ACTIVE`, `SECRETS_FILE` | `manifest-prod.yml:11-13` |
| `prod` | `zzt-facade-api-prod` | services | `zzt-registry`, `zzt-credentials`, `acme-observability`, `acme-secrets` | `manifest-prod.yml:14-18` |
| none named | `zzt-facade-api` | path | `build/libs/zzt-facade-api.jar` | `manifest.yml:4` |
| none named | `zzt-facade-api` | memory | `1G` | `manifest.yml:5` |
| none named | `zzt-facade-api` | instances | `1` | `manifest.yml:6` |
| none named | `zzt-facade-api` | buildpacks | `java_buildpack_offline` | `manifest.yml:7-8` |
| none named | `zzt-facade-api` | health-check-type | `http` | `manifest.yml:9` |
| none named | `zzt-facade-api` | health-check-http-endpoint | `/actuator/health` | `manifest.yml:10` |
| none named | `zzt-facade-api` | env names | `SPRING_PROFILES_ACTIVE` | `manifest.yml:11-12` |
| none named | `zzt-facade-api` | services | `zzt-registry`, `zzt-credentials`, `acme-observability` | `manifest.yml:13-16` |
| none named | `zzt-facade-api` | file path (Gradle) | `$buildDir/libs/zzt-facade-api.jar` | `gradlebuild/deployment.gradle:9` |

The workflow names the manifest for each environment (`.github/workflows/zzt-facade-api.yml:67,77,87`).
The Gradle block declares no sizing (`gradlebuild/deployment.gradle:2-10`).

## apm9999999-zzt-restapi-client

The repository holds no application source. It downloads a published artifact and pushes it (`README.md:3-6`).

| Environment | App | Attribute | Declared value | Evidence |
| --- | --- | --- | --- | --- |
| `system`, `uat`, `prod` | `zzt-restapi-client` | file (Gradle) | `$buildDir/deploy/restapi-client.jar` | `gradlebuild/deployment.gradle:18` |
| `system`, `uat`, `prod` | `zzt-restapi-client` | memory (Gradle) | `1024` | `gradlebuild/deployment.gradle:19` |
| `system`, `uat`, `prod` | `zzt-restapi-client` | instances (Gradle) | `1` | `gradlebuild/deployment.gradle:20` |
| `system` | `zzt-restapi-client` | services (Gradle) | `acme-client-service`, `acme-observability` | `gradlebuild/config.groovy:6` |
| `uat` | `zzt-restapi-client` | services (Gradle) | `acme-client-service`, `acme-observability` | `gradlebuild/config.groovy:11` |
| `prod` | `zzt-restapi-client` | services (Gradle) | `acme-client-service`, `acme-observability` | `gradlebuild/config.groovy:16` |
| none named | `zzt-restapi-client` | memory | `1G` | `manifest.yml:4` |
| none named | `zzt-restapi-client` | disk_quota | `1G` | `manifest.yml:5` |
| none named | `zzt-restapi-client` | instances | `1` | `manifest.yml:6` |
| none named | `zzt-restapi-client` | timeout | `180` | `manifest.yml:7` |
| none named | `zzt-restapi-client` | random-route | `true` | `manifest.yml:8` |
| none named | `zzt-restapi-client` | services | `acme-client-service`, `acme-observability` | `manifest.yml:9-11` |

The app name is the same in every environment (`gradlebuild/deployment.gradle:17`).
The workflow deploys `system`, then `uat`, on every push or manual run
(`.github/workflows/zzt-restapi-client.yml:3-6,55,67,80`).

## apm9999999-zzt-ui

| Environment | App | Attribute | Declared value | Evidence |
| --- | --- | --- | --- | --- |
| `system`, `uat`, `prod` | `zzt-ui` | buildpack | `java_static_app_buildpack` | `manifest.yml:4` |
| `system`, `uat`, `prod` | `zzt-ui` | path | `buildgradle/distributions` | `manifest.yml:5` |
| `system`, `uat`, `prod` | `zzt-ui` | memory | `256M` | `manifest.yml:6` |
| `system`, `uat`, `prod` | `zzt-ui` | disk_quota | `1024M` | `manifest.yml:7` |
| `system`, `uat`, `prod` | `zzt-ui` | instances | `2` | `manifest.yml:8` |
| `system`, `uat`, `prod` | `zzt-ui` | timeout | `120` | `manifest.yml:9` |
| `system`, `uat`, `prod` | `zzt-ui` | random-route | `false` | `manifest.yml:10` |
| `system`, `uat`, `prod` | `zzt-ui` | services | `[]` | `manifest.yml:11` |
| `system`, `uat`, `prod` | `zzt-ui` | file (Gradle) | `$buildDir/distributions/zzt-ui-${version}.zip` | `gradle/deployment.gradle:17` |
| `system`, `uat`, `prod` | `zzt-ui` | memory (Gradle) | `256` | `gradle/deployment.gradle:18` |
| `system`, `uat`, `prod` | `zzt-ui` | diskQuota (Gradle) | `512` | `gradle/deployment.gradle:19` |
| `system`, `uat`, `prod` | `zzt-ui` | instances (Gradle) | `1` | `gradle/deployment.gradle:20` |

The app name is the same in every environment (`manifest.yml:3`, `gradle/deployment.gradle:16`).
All three deployment jobs name `manifest.yml` (`.github/workflows/zzt-ui.yml:80,91,102`).

## apm9999999-zzt-zuul-server

| Environment | App | Attribute | Declared value | Evidence |
| --- | --- | --- | --- | --- |
| `system`, `uat` | not declared | file (Gradle) | `${buildDir}/libs/${project.name}-${project.version}.jar` | `gradlebuild/deployment.gradle:32` |
| `system`, `uat` | not declared | uri (Gradle) | `zzt-zuul-server-${cfEnv}.apps.acme.example` | `gradlebuild/deployment.gradle:33` |
| `system`, `uat` | not declared | memory (Gradle) | `1024` | `gradlebuild/deployment.gradle:34` |
| `system`, `uat` | not declared | instances (Gradle) | `2` | `gradlebuild/deployment.gradle:35` |
| `system`, `uat` | not declared | services (Gradle) | `zzt-eureka-service`, `zzt-credential-service`, `zzt-config-service`, `acme-observability` | `gradlebuild/deployment.gradle:13-18,36` |
| `system`, `uat` | not declared | env names (Gradle) | `SPRING_PROFILES_ACTIVE` | `gradlebuild/deployment.gradle:37` |
| none named | `zzt-zuul-server` | memory | `1G` | `manifest.yml:4` |
| none named | `zzt-zuul-server` | instances | `2` | `manifest.yml:5` |
| none named | `zzt-zuul-server` | path | `build/libs/apm9999999-zzt-zuul-server-1.0.0-SNAPSHOT.jar` | `manifest.yml:6` |
| none named | `zzt-zuul-server` | buildpacks | `java_buildpack_offline` | `manifest.yml:7-8` |
| none named | `zzt-zuul-server` | services | `zzt-eureka-service`, `zzt-credential-service`, `acme-observability` | `manifest.yml:9-12` |
| none named | `zzt-zuul-server` | env names | `SPRING_PROFILES_ACTIVE` | `manifest.yml:13-14` |

The Gradle block doesn't set an app name (`gradlebuild/deployment.gradle:26-38`).
It accepts any `cfEnv`, but the workflow offers only `system` and `uat`
(`.github/workflows/zzt-zuul-server-branch-build-plan.yml:11,20`).

## Unknowns and conflicts

### Conflicts

"Appears used" is the side that the workflow's push step names. It isn't confirmed against PCF.

| Repository | Subject | One side | Other side | Appears used |
| --- | --- | --- | --- | --- |
| `apm9999999-zzt-api` | App name in `system` | `apm9999999-zzt-api` (`apm9999999-zzt-api/gradlebuild/deployment.gradle:8`) | `apm9999999-zzt-api-system` (`apm9999999-zzt-api/manifest-system.yml:3`, and the wait step at `apm9999999-zzt-api/.github/workflows/zzt-api.yml:65`) | `unknown`. The push step runs `cf-push` and names no manifest (`apm9999999-zzt-api/.github/workflows/zzt-api.yml:61`). |
| `apm9999999-zzt-api` | Instances in `system` | `2` (`apm9999999-zzt-api/gradlebuild/deployment.gradle:12`) | `1` (`apm9999999-zzt-api/manifest-system.yml:5`) | `unknown`, for the same reason |
| `apm9999999-zzt-api` | Services and `env` in `system` | none in the Gradle block (`apm9999999-zzt-api/gradlebuild/deployment.gradle:2-14`) | four services and two `env` names (`apm9999999-zzt-api/manifest-system.yml:9-16`) | `unknown`, for the same reason |
| `apm9999999-zzt-eureka-server` | App name | `zzt-eureka-server-<environment>` (`apm9999999-zzt-eureka-server/gradlebuild/config.groovy:7,17,27`) | `zzt-eureka-server` (`apm9999999-zzt-eureka-server/manifest.yml:3`) | Gradle. The workflow runs `cfPush` with `deployEnv` (`apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server-branch-build-plan.yml:29`), and the rollback names `zzt-eureka-server-prod`. |
| `apm9999999-zzt-eureka-server` | Instances | `1`, `2`, `3` for `system`, `uat`, `prod` (`apm9999999-zzt-eureka-server/gradlebuild/config.groovy:9,19,29`) | `1` (`apm9999999-zzt-eureka-server/manifest.yml:5`) | Gradle, for the same reason |
| `apm9999999-zzt-eureka-server` | Buildpack | not declared (`apm9999999-zzt-eureka-server/gradlebuild/deployment.gradle:4-21`) | `java_buildpack` (`apm9999999-zzt-eureka-server/manifest.yml:8`) | `unknown` |
| `apm9999999-zzt-facade-api` | API endpoint | `api.cf.acme.example` (`apm9999999-zzt-facade-api/gradlebuild/deployment.gradle:3`) | `cf-nonprod` and `cf-prod` hosts (`apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml:69,79,89`) | Workflow |
| `apm9999999-zzt-facade-api` | App name | `zzt-facade-api` (`apm9999999-zzt-facade-api/gradlebuild/deployment.gradle:8`) | `zzt-facade-api-<environment>` (line 3 of each environment manifest) | Manifests. The workflow names them (`apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml:67,77,87`). |
| `apm9999999-zzt-restapi-client` | Disk quota, timeout and random route | not declared (`apm9999999-zzt-restapi-client/gradlebuild/deployment.gradle:11-28`) | declared (`apm9999999-zzt-restapi-client/manifest.yml:5,7,8`) | `unknown`. The workflow runs `cfPush` and names no manifest (`apm9999999-zzt-restapi-client/.github/workflows/zzt-restapi-client.yml:74,87`). |
| `apm9999999-zzt-ui` | Instances | `1` (`apm9999999-zzt-ui/gradle/deployment.gradle:20`) | `2` (`apm9999999-zzt-ui/manifest.yml:8`) | Manifest. The workflow names it (`apm9999999-zzt-ui/.github/workflows/zzt-ui.yml:80,91,102`). |
| `apm9999999-zzt-ui` | Disk quota | `512` (`apm9999999-zzt-ui/gradle/deployment.gradle:19`) | `1024M` (`apm9999999-zzt-ui/manifest.yml:7`) | Manifest, for the same reason |
| `apm9999999-zzt-ui` | Archive location | `build/distributions/*.zip` (`apm9999999-zzt-ui/.github/workflows/zzt-ui.yml:81,92,103`) | `buildgradle/distributions` (`apm9999999-zzt-ui/build.gradle:22`, `apm9999999-zzt-ui/manifest.yml:5`) | `unknown` |
| `apm9999999-zzt-ui` | Release coordinator path in `prod` | `/api/v2/deployments` (`apm9999999-zzt-ui/gradle/deployment.gradle:7`) | `/api/deployments` (`apm9999999-zzt-ui/.github/workflows/zzt-ui.yml:104`) | Workflow. The Gradle file says to confirm its endpoints before use (`apm9999999-zzt-ui/gradle/deployment.gradle:3`). |
| `apm9999999-zzt-zuul-server` | App name | not declared (`apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle:26-38`) | `zzt-zuul-server` (`apm9999999-zzt-zuul-server/manifest.yml:3`, and the rollback at `apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server-prod-rollback.yml:15`) | `unknown` |
| `apm9999999-zzt-zuul-server` | Services | four, with `zzt-config-service` (`apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle:13-18`) | three, without it (`apm9999999-zzt-zuul-server/manifest.yml:9-12`) | Gradle. The workflow runs `cf-push` with `cfDeploy` and `cfEnv` (`apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server-branch-build-plan.yml:20`). |
| `apm9999999-zzt-zuul-server` | `SPRING_PROFILES_ACTIVE` | set from the environment (`apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle:37`) | a fixed value (`apm9999999-zzt-zuul-server/manifest.yml:14`) | Gradle, for the same reason |

Memory agrees wherever a manifest and a build file both declare it, if the Gradle numbers are megabytes.

Repositories also disagree with each other:

- Three organization names are declared: `zzt-org`, `zzt` and `acme-zzt` (see "PCF targets by repository").
- `apm9999999-zzt-facade-api` binds `zzt-registry`, `zzt-credentials` and `acme-secrets`
  (`apm9999999-zzt-facade-api/manifest-prod.yml:15-18`).
  `apm9999999-zzt-api` binds `zzt-eureka-service`, `zzt-credential-service` and `acme-conjur`
  (`apm9999999-zzt-api/manifest-prod.yml:13-16`).
  Whether these are the same services is `unknown`.
- Four UI hosts appear, and the UI's own manifest declares no route:
  `zzt-ui.system.acme.example` (`apm9999999-zzt-ui/.github/workflows/zzt-ui.yml:61`),
  `zzt-ui.uat.acme.example` (`apm9999999-zzt-api/src/main/resources/bootstrap-uat.yml:47`),
  `zzt-ui.prod.acme.example` (`apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml:47`) and
  `zzt-ui.apps.acme.example` (`apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml:38`).

The `system` and `uat` manifests of `apm9999999-zzt-facade-api` set `SECRETS_FILE` to the same value
(`apm9999999-zzt-facade-api/manifest-system.yml:13`, `apm9999999-zzt-facade-api/manifest-uat.yml:13`; value omitted).

### Unknowns

- **Actual utilization and peak load:** `unknown` for every app and environment. No source gives a measurement.
- **CPU:** not declared in any repository.
- **Disk quota:** declared only for `apm9999999-zzt-restapi-client` and `apm9999999-zzt-ui`.
- **Running state:** which apps run now, in which foundations, organizations and spaces, and at what scale, is `unknown`.
- **`apm9999999-zzt-api` in `uat` and `prod`:** the manifests exist, but no workflow in the repository pushes them.
  How they are deployed is `unknown`.
- **`apm9999999-zzt-restapi-client` and `apm9999999-zzt-zuul-server` in `prod`:** only a rollback workflow exists.
  Whether either was ever deployed there is `unknown`.
- **Plugin behavior:** whether the Gradle push tasks also read `manifest.yml`, and which side wins, is `unknown`.
  The answer settles the API, Eureka, Zuul and REST client conflicts above.
- **Shared workflows and actions:** the push and rollback steps under `acme-internal/` aren't in the listed repositories,
  so any override they apply is `unknown`.
- **Routes:** no manifest declares `routes`. Only the Eureka and Zuul build files declare a `uri`.
