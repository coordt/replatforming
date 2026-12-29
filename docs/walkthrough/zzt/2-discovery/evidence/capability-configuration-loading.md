# ZZT configuration loading findings

## Scope and provenance

First run, observed 2026-12-28.
Repository scope comes from `tla_info.yaml` [source:tla-artifact|path:data/zzt/tla_info.yaml|ref:18-27|observed:2026-12-28].
Citation paths are relative to `workspace/`.

| Repository | Checkout | Configuration loading |
| --- | --- | --- |
| `apm9999999-zzt-api` | present | `vcap.*` references to bound services; Config Server client declared but inactive |
| `apm9999999-zzt-eureka-server` | present | `vcap.*` references in the `system` and `cloud` profiles |
| `apm9999999-zzt-facade-api` | present | `vcap.*` references to bound services, plus Conjur; Config Server client declared but inactive |
| `apm9999999-zzt-restapi-client` | present, wrapper only | user-provided services, documented in the README |
| `apm9999999-zzt-ui` | present | none found in source |
| `apm9999999-zzt-zuul-server` | present | `vcap.*` references to bound services |
| `apm9999999-zzt-infrastructure` | doesn't exist yet, skipped | not assessed |
| `apm9999999-zzt-isolation-zone` | doesn't exist yet, skipped | not assessed |

The keys are listed in `inventory-configuration.md`, one section per repository, and are not repeated here
[source:tla-artifact|path:data/zzt/evidence/inventory-configuration.md|ref:Keys|observed:2026-12-28].
Which manifest or Gradle file a deployment uses is covered in `inventory-deployment.md`
[source:tla-artifact|path:data/zzt/evidence/inventory-deployment.md|ref:Unknowns and conflicts|observed:2026-12-28].

How to read the findings:

- Everything here is source evidence. No PCF space, bound service or running application was inspected.
  `Profiles` names the file that holds the setting; `base` means the file without a profile suffix.
- No Java source reads `VCAP_SERVICES` or `VCAP_APPLICATION` directly.
  Every use is a `${vcap.services.*}` or `${vcap.application.*}` property reference, which Spring Boot fills from those variables.
- Manifests list bound services by name only, so they can't show whether a service is user-provided or brokered.
  Only the REST client's README says "user-provided". For the `zzt-*` services it is inferred:
  the code reads application-specific credential names from them. See U1.
- No repository declares Spring Cloud Connectors, extends `AbstractCloudConfig` or uses `CloudFactory`.
  No repository has an `@RefreshScope` bean or a `spring.config.import` setting.

## apm9999999-zzt-api

Bound services supply the credentials in every deployed profile. The Config Server client is on the classpath with no server configured.

| Mechanism | How it is wired | Profiles | Evidence |
| --- | --- | --- | --- |
| `vcap_services`, credentials | `vcap.services.zzt-credential-service.credentials.*` supplies the OAuth client, keystore, LDAP, database and scheduler credentials | system, uat, prod | [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap-system.yml\|ref:7-8,17,24-26,31-32,52\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap-uat.yml\|ref:7-8,17,24-26,31-32,51\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml\|ref:7-8,17,24-26,31-32,51\|observed:2026-12-28] |
| `vcap_services`, credentials | The same service supplies the OAuth client, LDAP salt and scheduler token. The OAuth references have no default, so a local run needs them supplied | local | [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap-local.yml\|ref:28-29,40,59\|observed:2026-12-28] |
| `vcap_services`, base settings | Eureka address, OAuth client and user-info address, each with a default | base | [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap.yml\|ref:23,66,68-69\|observed:2026-12-28] |
| `vcap_services`, application metadata | `vcap.application.*` supplies the application name, the Eureka host name and the instance ID | base | [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap.yml\|ref:8,25-26\|observed:2026-12-28] |
| `pcf_user_provided_service` | Binds `zzt-eureka-service`, `zzt-credential-service` and `acme-observability`; the environment manifests add `acme-conjur`. Nothing in source reads the last two | system, uat, prod | [source:repo-file\|path:apm9999999-zzt-api/manifest-system.yml\|ref:12-16\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/manifest-uat.yml\|ref:12-16\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/manifest-prod.yml\|ref:12-16\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/manifest.yml\|ref:9-12\|observed:2026-12-28] |
| `pcf_user_provided_service`, readers | Application code injects the resolved database, LDAP and scheduler properties, not the `vcap` keys | all | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java\|ref:20-23\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryLookup.java\|ref:30-36\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/clients/SchedulerClient.java\|ref:21\|observed:2026-12-28] |
| `config_server_client`, **inactive** | `spring-cloud-starter-config` is a dependency. The address and fail-fast settings are commented out; they pointed at a `zzt-config-service` that no manifest of this repository binds | base | [source:repo-file\|path:apm9999999-zzt-api/gradlebuild/dependencies.gradle\|ref:40\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap.yml\|ref:9-12\|observed:2026-12-28] |
| `config_server_client`, switch | Turned off in `local` and in the context test only. The deployed profiles don't turn it off | local, test | [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap-local.yml\|ref:3-5\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/src/test/java/com/acme/zzt/ApplicationContextTest.java\|ref:18\|observed:2026-12-28] |

Notes:

- **The code decrypts the bound passwords.** The database password goes through `TripleKeyDecoder`,
  and the LDAP password through a Jasypt decryptor that decrypts only values in the `ENC(...)` form
  [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java|ref:28-33|observed:2026-12-28] [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryLookup.java|ref:63|observed:2026-12-28] [source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/CredentialDecryptor.java|ref:10-17|observed:2026-12-28].
  The stored value and the decryption step therefore have to move together.
- **Placeholder defaults hide a missing binding.** The LDAP salt and scheduler token references fall back to a placeholder,
  so a missing credential name doesn't stop startup. The other credential references in the environment profiles have no default.
- **Leftover Config Server address.** `system-zzt-config-uri` has no consumer [source:repo-file|path:apm9999999-zzt-api/src/main/resources/application.properties|ref:1|observed:2026-12-28].
- **Conjur is declared, not used.** Two `secrets.yml` files name three variables that no property refers to
  [source:repo-file|path:apm9999999-zzt-api/src/main/resources/conjur/uat/secrets.yml|ref:1-3|observed:2026-12-28] [source:repo-file|path:apm9999999-zzt-api/src/main/resources/conjur/prod/secrets.yml|ref:1-3|observed:2026-12-28].

## apm9999999-zzt-eureka-server

Only `system` takes credentials from a bound service. `uat` and `prod` hold their settings in the file.

| Mechanism | How it is wired | Profiles | Evidence |
| --- | --- | --- | --- |
| `vcap_services`, credentials | `vcap.services.zzt-credential-service.credentials.*` supplies the OAuth client | system | [source:repo-file\|path:apm9999999-zzt-eureka-server/src/main/resources/bootstrap-system.yml\|ref:6-7\|observed:2026-12-28] |
| `vcap_services`, defined in the file | The same profile file defines those `vcap.services` keys itself, with placeholder content | system | [source:repo-file\|path:apm9999999-zzt-eureka-server/src/main/resources/bootstrap-system.yml\|ref:11-16\|observed:2026-12-28] |
| `vcap_services`, application metadata | `vcap.application.uris[0]` supplies the host name, with a default | cloud | [source:repo-file\|path:apm9999999-zzt-eureka-server/src/main/resources/application.yml\|ref:29-35\|observed:2026-12-28] |
| `pcf_user_provided_service` | Binds `zzt-eureka-service`, `zzt-credential-service` and `acme-observability`. Only `zzt-credential-service` is read, and only in `system` | system, uat, prod | [source:repo-file\|path:apm9999999-zzt-eureka-server/manifest.yml\|ref:9-12\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-eureka-server/gradlebuild/deployment.gradle\|ref:15-20\|observed:2026-12-28] |
| `config_server_client` | Not a declared dependency and not configured. A test turns it off, which suggests that the client was once present or comes in through `acme-registry-bootstrap` | test | [source:repo-file\|path:apm9999999-zzt-eureka-server/src/test/java/com/acme/zzt/RegistryApplicationTests.java\|ref:10\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-eureka-server/gradlebuild/dependencies.gradle\|ref:2\|observed:2026-12-28] |

Notes:

- `uat` and `prod` have no client secret setting, and their keystore password is written in the file, not referenced
  [source:repo-file|path:apm9999999-zzt-eureka-server/src/main/resources/bootstrap-uat.yml|ref:5-8,21|observed:2026-12-28] [source:repo-file|path:apm9999999-zzt-eureka-server/src/main/resources/bootstrap-prod.yml|ref:5-8,21|observed:2026-12-28].
- The Gradle deployment sets only the environment name as the active profile, so nothing in the repository turns on `cloud`
  [source:repo-file|path:apm9999999-zzt-eureka-server/gradlebuild/deployment.gradle|ref:20|observed:2026-12-28]. See U5.

## apm9999999-zzt-facade-api

Bound services supply most credentials; Conjur supplies the database password. Every environment profile turns the Config Server client off.

| Mechanism | How it is wired | Profiles | Evidence |
| --- | --- | --- | --- |
| `vcap_services`, credentials | `vcap.services.zzt-credentials.credentials.*` supplies the database user, OAuth client, scheduler login and keystore password, with no defaults | system, uat, prod | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-system.yml\|ref:10,26-27,41-42,55\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-uat.yml\|ref:10,26-27,41-42,55\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml\|ref:10,26-27,41-42,55\|observed:2026-12-28] |
| `vcap_services`, base settings | Eureka address from `zzt-registry` and the OAuth client from `zzt-credentials`, each with a default | base | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml\|ref:41,56-57\|observed:2026-12-28] |
| `pcf_user_provided_service` | Binds `zzt-registry`, `zzt-credentials` and `acme-observability`; the environment manifests add `acme-secrets`. Nothing in source reads the last two | system, uat, prod | [source:repo-file\|path:apm9999999-zzt-facade-api/manifest-system.yml\|ref:14-18\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/manifest-uat.yml\|ref:14-18\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/manifest-prod.yml\|ref:14-18\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/manifest.yml\|ref:13-16\|observed:2026-12-28] |
| `pcf_user_provided_service`, readers | Application code injects the resolved database and scheduler properties | all | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java\|ref:17-23\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/clients/SchedulerClient.java\|ref:15-21\|observed:2026-12-28] |
| Conjur, **not in `detects`** | The database password refers to a Conjur variable. The variables are named in `conjur/<env>/secrets.yml`, and the manifests set `SECRETS_FILE` to such a path | system, uat, prod | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-system.yml\|ref:11\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-uat.yml\|ref:11\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml\|ref:11\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/conjur/uat/secrets.yml\|ref:1-2\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/conjur/prod/secrets.yml\|ref:1\|observed:2026-12-28] |
| `config_server_client`, **inactive** | `spring-cloud-starter-config` is a dependency. The address is commented out and fail-fast is off | base | [source:repo-file\|path:apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:28\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml\|ref:9-12\|observed:2026-12-28] |
| `config_server_client`, switch | `spring.cloud.config.enabled` is false | local, system, uat, prod, test | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-local.yml\|ref:3-5\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-system.yml\|ref:3-5\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-uat.yml\|ref:3-5\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml\|ref:3-5\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/test/resources/application-test.properties\|ref:8\|observed:2026-12-28] |

Notes:

- The `system` manifest names the `uat` Conjur file; there is no `conjur/system` folder [source:repo-file|path:apm9999999-zzt-facade-api/manifest-system.yml|ref:13|observed:2026-12-28].
- The database password is decrypted with `TripleKeyDecoder` after it is resolved
  [source:repo-file|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/dao/DataSourceConfig.java|ref:30-40|observed:2026-12-28].
- The `default` profile in `manifest.yml` doesn't turn the Config Server client off [source:repo-file|path:apm9999999-zzt-facade-api/manifest.yml|ref:12|observed:2026-12-28].
  No workflow names that manifest.

## apm9999999-zzt-restapi-client

The repository has no application source. It fetches `acme-restapi-client` and pushes it to PCF [source:repo-file|path:apm9999999-zzt-restapi-client/gradlebuild/dependencies.gradle|ref:1-4|observed:2026-12-28].

| Mechanism | How it is wired | Profiles | Evidence |
| --- | --- | --- | --- |
| `pcf_user_provided_service` | The Gradle deployment binds `acme-client-service` and `acme-observability`. The README says that both must exist as user-provided services and gives the `cf cups` commands | system, uat, prod | [source:repo-file\|path:apm9999999-zzt-restapi-client/gradlebuild/deployment.gradle\|ref:21-27\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-restapi-client/gradlebuild/config.groovy\|ref:3-17\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-restapi-client/manifest.yml\|ref:9-11\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-restapi-client/README.md\|ref:41-51\|observed:2026-12-28] |
| `vcap_services` | The README lists the client's settings as `vcap.services.acme-client-service.credentials.*` keys | not stated | [source:repo-file\|path:apm9999999-zzt-restapi-client/README.md\|ref:30-39\|observed:2026-12-28] |

The reading code is in the external artifact, so the evidence block names the file that binds the services as the consumer. See U4.

## apm9999999-zzt-ui

None found in source.
The manifest binds no services [source:repo-file|path:apm9999999-zzt-ui/manifest.yml|ref:11|observed:2026-12-28].
The only application-specific setting is the build-time variable `ACME_APP_MODE` [source:repo-file|path:apm9999999-zzt-ui/src/config/appMode.js|ref:1|observed:2026-12-28].

## apm9999999-zzt-zuul-server

Bound services supply the Eureka address and the credentials. A Config Server service is bound, but nothing in source uses it.

| Mechanism | How it is wired | Profiles | Evidence |
| --- | --- | --- | --- |
| `vcap_services`, credentials | `vcap.services.zzt-credential-service.credentials.*` supplies the OAuth client in all three profiles, and the keystore and truststore passwords in `uat` and `prod`. All have placeholder defaults | system, uat, prod | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap-system.yml\|ref:4-5\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap-uat.yml\|ref:5,7,12-13\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap-prod.yml\|ref:5,7,12-13\|observed:2026-12-28] |
| `vcap_services`, base settings | Eureka address from `zzt-eureka-service`, with a default | base | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:18\|observed:2026-12-28] |
| `vcap_services`, application metadata | `vcap.application.*` supplies the Eureka host name and the instance ID, with defaults | base | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:20-21\|observed:2026-12-28] |
| `pcf_user_provided_service` | Gradle binds `zzt-eureka-service`, `zzt-credential-service`, `zzt-config-service` and `acme-observability`. The manifest leaves out `zzt-config-service`. Nothing in source reads the last two | cloud, plus the environment name when Gradle deploys | [source:repo-file\|path:apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle\|ref:13-18,36-37\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/manifest.yml\|ref:9-14\|observed:2026-12-28] |
| `config_server_client`, **inactive** | The settings are commented out and the client is not a declared dependency | base | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:7-11\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle\|ref:1-8\|observed:2026-12-28] |

Every credential reference has a default, so a missing binding doesn't fail when the properties are resolved.

## Unknowns and conflicts

No repository-level state is `unknown`. The questions below affect detail, not whether the capability is present.

| ID | Unknown or conflict | Missing artifact or owner |
| --- | --- | --- |
| U1 | Whether the `zzt-*` and `acme-*` services are user-provided or brokered, and which credential names each holds | Service list and credential names, without values, for each space; application team |
| U2 | **Conjur has no value in `detects`.** The facade's database password depends on it, but the evidence block can't record it. It needs a catalog change (`docs/adding-a-capability.md`) before discovery can carry it forward | Owner of `reference/capabilities.yaml` |
| U3 | How Conjur variables become Spring properties: no code or declared dependency in the repositories visibly reads `SECRETS_FILE`. In the API, `acme-conjur` is bound but `SECRETS_FILE` isn't set and no property uses the variables | Documentation of the `acme-secrets` and `acme-conjur` services, platform team; application team for whether the API uses Conjur |
| U4 | What the REST client really reads. The README is the only evidence | `acme-restapi-client` 3.0.5 source or documentation |
| U5 | Whether the platform adds the `cloud` profile or changes configuration at startup. The Java buildpack may do so for Spring applications; this report didn't check it, and no source here confirms it | Buildpack version and staging log, PCF platform team; active profiles for each application |
| U6 | Config Server use through settings outside source. The API's deployed profiles leave the client enabled with no address, and a PCF environment variable could supply one. This report treats it as inactive because no source configures it; `inventory-configuration.md` records Config Server as `unknown` for the API, the facade and Zuul | Environment variable names for each space, without values; a startup log |
| U7 | Conflict: Zuul's Gradle deployment binds `zzt-config-service` and its manifest doesn't. The API's commented-out settings name the same service | Application team: whether the service exists and has any reader |
| U8 | Conflict: credential names in `zzt-credential-service` are camel case in the API and kebab case in Eureka and Zuul [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml\|ref:7-8\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap-prod.yml\|ref:12-13\|observed:2026-12-28]. The service may differ by space, or hold both forms | Credential names for each space |
| U9 | Conflict: Eureka's `system` profile refers to a bound credential and also defines it in the file. Which one wins at run time was not tested | Application team |
| U10 | Whether the `com.acme` libraries read `VCAP_SERVICES` or bring in a Config Server client themselves | Sources or POMs of `acme-appsec-pcf` 6.2.0, `acme-registry-bootstrap` 1.0.6 and `acme-edge-starter` 1.0.7 |

## Evidence block

```yaml
capability: configuration_loading
repositories:
  apm9999999-zzt-api:
    applicability: present
    activation: active
    mechanisms: [vcap_services, pcf_user_provided_service]
    consumers:
      - {file: src/main/resources/bootstrap.yml}
      - {file: src/main/resources/bootstrap-local.yml}
      - {file: src/main/resources/bootstrap-system.yml}
      - {file: src/main/resources/bootstrap-uat.yml}
      - {file: src/main/resources/bootstrap-prod.yml}
  apm9999999-zzt-eureka-server:
    applicability: present
    activation: active
    mechanisms: [vcap_services, pcf_user_provided_service]
    consumers:
      - {file: src/main/resources/bootstrap-system.yml}
      - {file: src/main/resources/application.yml}
  apm9999999-zzt-facade-api:
    applicability: present
    activation: active
    mechanisms: [vcap_services, pcf_user_provided_service]
    consumers:
      - {file: src/main/resources/bootstrap.yml}
      - {file: src/main/resources/bootstrap-system.yml}
      - {file: src/main/resources/bootstrap-uat.yml}
      - {file: src/main/resources/bootstrap-prod.yml}
  apm9999999-zzt-restapi-client:
    applicability: present
    activation: active
    mechanisms: [vcap_services, pcf_user_provided_service]
    consumers:
      - {file: gradlebuild/deployment.gradle}
  apm9999999-zzt-ui: {applicability: absent}
  apm9999999-zzt-zuul-server:
    applicability: present
    activation: active
    mechanisms: [vcap_services, pcf_user_provided_service]
    consumers:
      - {file: src/main/resources/bootstrap.yml}
      - {file: src/main/resources/bootstrap-system.yml}
      - {file: src/main/resources/bootstrap-uat.yml}
      - {file: src/main/resources/bootstrap-prod.yml}
```
