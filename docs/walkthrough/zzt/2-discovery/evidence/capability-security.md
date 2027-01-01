# ZZT identity and authorization investigation

## Scope and provenance

First run, observed 2026-12-28, from static source only. Nothing was built, run or queried.
All six application repositories in `tla_info.yaml` are checked out and were searched.
The infrastructure repository (`apm9999999-zzt-infrastructure`) and the isolation zone repository
(`apm9999999-zzt-isolation-zone`) don't exist yet and were skipped [source:tla-artifact|path:data/zzt/evidence/inventory-repositories.md|ref:ZZT repository inventory|observed:2026-12-28].

Citation paths are relative to `workspace/`.
"Source" means code. "Configured" means a value in a checked-in file, which is not proof of the deployed value.
No policy export, bound-service content, gateway configuration, deployed setting or library source was supplied.
Statements marked *framework inference* rest on standard Spring Security 5.1 or library defaults,
not on a test or a live request.

Updated 2027-01-01 for `apm9999999-zzt-api` 1c5251d, `apm9999999-zzt-facade-api` 561616c and `apm9999999-zzt-ui` 4609a90,
which added the ledger export through the API and the directory profile.
Only the findings those changes touch were refreshed.
Updated 2027-01-01 for `apm9999999-zzt-zuul-server` 9ac229a: the gateway no longer routes to the facade.

**How the legacy libraries were identified.**
The names NTAppSec and OES don't occur in the repositories as library or policy names.
This report treats these as their counterparts, to be confirmed by the library owner (U1):

- NTAppSec: the `acme-appsec-*` artifacts, the `com.acme.security.*` packages and `appsec_framework_config.properties`.
- OES: `AuthorizationClient`, `authorization.url` and `authorizationResourceMap`.
  The map's values have the OES path shape `zzt/services/...`; the property is not named `oesResourceUrlMap`.

`oes.order.default-status` in the facade is an order status default, not policy configuration
[source:repo-file|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/service/OrderService.java|ref:L16-L17|observed:2026-12-28].

## apm9999999-zzt-api

Backend API, checked out. It is configured to validate opaque tokens remotely
and asks the external policy service about four URL prefixes.
Every other route passes the access decision without a check.

| Flow / caller | Observed behavior | Configuration or environment | Evidence | Tests / gaps |
| --- | --- | --- | --- | --- |
| Token authentication, caller of any route | OAuth2 resource server. The configured mechanism is a user-info call, so tokens are treated as opaque. No issuer, audience or tenant check in source. | `security.oauth2.resource.user-info-uri` per profile, on `auth.<env>.acme.example` | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/ZztApiApplication.java\|ref:L11-L14\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml\|ref:L2-L10\|observed:2026-12-28] | No token test. The principal is whatever name the user-info response yields; response sample missing. |
| Mapped URL, internal user | `decide()` finds the first map entry whose key is contained in the request URL, then asks the policy service for that resource with the single action `access`. It sends only the principal name and an empty attribute set. A refusal throws `AccessDeniedException`. | `authorizationResourceMap`; `authorization.url` and `authorization.applicationId` per profile | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/config/CustomAccessDecisionManager.java\|ref:L34-L60\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/application.properties\|ref:L6\|observed:2026-12-28] | Only the URL-to-resource lookup is tested, not allow or deny [source:repo-file\|path:apm9999999-zzt-api/src/test/java/com/acme/zzt/config/CustomAccessDecisionManagerTest.java\|ref:L12-L18\|observed:2026-12-28] |
| **Unmapped URL, any caller** | `decide()` returns, which grants access. It never reads the configured `authenticated()` rule or the authentication object. *Framework inference:* a request with no token arrives as an anonymous principal and is granted; an invalid token is still rejected earlier. | An empty map (the code default) would leave every route in this state | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/config/CustomAccessDecisionManager.java\|ref:L36-L39\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/ResourceServerConfiguration.java\|ref:L18-L23\|observed:2026-12-28] | No test. Confirm with a non-production request (U2). |
| Scope settings | Three `zzt.security.*Scope` values repeat the policy paths. No code calls their getters, so they enforce nothing. | Defaults and `bootstrap*.yml` | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/config/SecuritySettings.java\|ref:L9-L28\|observed:2026-12-28] | None |
| Outbound calls as the user | Nine clients use `acmePropagationOAuthRestTemplate`. By its name it forwards the caller's token; the bean comes from a library. | `security.oauth2.client.*` | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/clients/ProfileClient.java\|ref:L16-L22\|observed:2026-12-28] | Tests mock the template, not propagation |
| Outbound calls as the service | `FacadeClient` calls the facade's ledger export and health with `acmeOAuthRestTemplate`, as the API and not as the user. `AuthorizationServiceClient` uses the same template to read a user's resources; nothing in main code calls it. | Client ID and secret from `zzt-credential-service`; `zzt.api.endpoint.facade` | [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/clients/FacadeClient.java|ref:L10-L33|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/controller/FacadeController.java|ref:L21-L35|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/clients/AuthorizationServiceClient.java|ref:L16-L22|observed:2027-01-01] | Client tests mock the template; no test of the token sent |
| Own profile, any caller | `GET /api/user-profiles/me` passes the principal name to the directory lookup as `mailNickname` and returns `cn`, `mail` and `department`. The route is unmapped. | `ldap.*` | [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/controller/UserProfileController.java|ref:L36-L39|observed:2027-01-01] | No test shows which claim the principal name comes from |
| Scheduler | `SchedulerClient` adds an API key header to the propagated-token call. `JobControlService` is its only user and no controller calls that. | `scheduler.api.token` reference | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/clients/SchedulerClient.java\|ref:L54-L75\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/service/JobControlService.java\|ref:L16-L21\|observed:2026-12-28] | The test covers the job list, not the credential |
| LDAP in the access path | `CustomAccessDecisionManager.enrich()` looks up a user's profile, but `decide()` doesn't use it. No controller reaches `enrich()`. The lookup binds as a service account. | `ldap.*`; the password may be Jasypt-encrypted with a salt from the bound service | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/config/CustomAccessDecisionManager.java\|ref:L47-L50\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryLookup.java\|ref:L58-L68\|observed:2026-12-28] | See `capability-directory-lookup.md` |
| HTTP validation | `HttpValidationFilter` is registered on `/*`. Configured to enforce and reject with 400 on headers, parameters, cookies, body, path, query, upload and response, each limited to 4096 and printable characters. `/actuator/health` is excluded. | `appsec_framework_config.properties` | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/ZztApiApplication.java\|ref:L20-L25\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/appsec/appsec_framework_config.properties\|ref:L2-L45\|observed:2026-12-28] | No test. Units and exact semantics belong to the library. |
| TLS key material | Keystore alias, file and password reference are configured for system, uat and prod. No truststore and no consumer in source; the keystore files aren't in the repository. Client-certificate use is unknown. | `acme.security.ssl.*` | [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml\|ref:L11-L17\|observed:2026-12-28] | None |
| CORS | `/api/**` is registered with no origin restriction. *Framework inference:* the MVC default allows any origin. | None | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/config/WebConfig.java\|ref:L18-L21\|observed:2026-12-28] | None |
| Role records | `/api/access-roles` reads and writes role names in the application's own database. No access decision reads that table. | None | [source:repo-file\|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/service/AccessRoleService.java\|ref:L23-L36\|observed:2026-12-28] | List test only |

### Routes and policy resources

There are no method-level checks. A mapped rule covers GET and POST alike.

| Route | Policy resource | Action | Caller type | Rule today |
| --- | --- | --- | --- | --- |
| `/api/access-roles` (GET, POST) | `zzt/services/admin/update` | `access` | `internal_user` | Policy service decides |
| `/api/export-jobs` (GET, POST) | `zzt/services/view/export` | `access` | `internal_user` | Policy service decides |
| `/api/ledgers/export` (GET) | `zzt/services/view/export` | `access` | `internal_user` | Policy service decides |
| `/api/home` | `zzt/services/home` | `access` | `internal_user` | Mapped, but no controller serves it |
| `/api/audit-events`, `/api/departments`, `/api/ledgers`, `/api/notifications`, `/api/orders`, `/api/reference-codes`, `/api/reports`, `/api/scheduled-tasks`, `/api/user-profiles`, `/api/workflows`, `/api/workflow-runs` (GET, POST), `/api/widgets` and `/api/facade/health` (GET) | none | none | `unknown` | No check |

Source: the map above and the controllers' `@RequestMapping` values, for example
[source:repo-file|path:apm9999999-zzt-api/src/main/java/com/acme/zzt/controller/LedgerController.java|ref:L14-L32|observed:2026-12-28].
`internal_user` rests on the CMDB, which says the application isn't client facing [source:cmdb|path:data/zzt/evidence/zzt-cmdb.md|ref:Risk & Regulatory|observed:2026-12-28].
Matching is on the whole URL, query string included, and the first entry wins.
So a query string that contains `/api/access-roles` makes an export request be judged against the admin resource.

## apm9999999-zzt-facade-api

Facade API, checked out. It is configured to validate opaque tokens by introspection
and then applies one rule, "is authenticated", to every route.
It makes no policy decision.

| Flow / caller | Observed behavior | Configuration or environment | Evidence | Tests / gaps |
| --- | --- | --- | --- | --- |
| Token authentication | OAuth2 resource server with resource ID `zzt-facade-api` and a token-check endpoint. *Framework inference:* the resource ID is compared only when the token-check response carries an audience. No issuer or tenant check. | `security.oauth2.resource.token-info-uri` per profile, on `auth-<env>.acme.example` | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/ResourceServerConfiguration.java\|ref:L16-L33\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml\|ref:L21-L28\|observed:2026-12-28] | No token or audience test |
| **Every route** (`GET /orders`, `GET /ledgers`, `GET /ledgers/export`, `GET /widgets/{id}`, `GET /audit/events`, `GET /audit/database-time`, `POST /jobs`), any caller | `decide()` refuses only a null or unauthenticated authentication object. *Framework inference:* Spring's anonymous principal reports itself as authenticated, so a request with no token passes. The PCF health check, which sends no token to a route with no exemption, is consistent with that. | None | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/CustomAccessDecisionManager.java\|ref:L13-L18\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/manifest-prod.yml\|ref:L9-L10\|observed:2026-12-28] | Null authentication is tested; anonymous is not [source:repo-file\|path:apm9999999-zzt-facade-api/src/test/java/com/acme/zzt/CustomAccessDecisionManagerTest.java\|ref:L10-L14\|observed:2026-12-28] (U2) |
| Policy service | An `AuthorizationClient` bean and its URL are configured, but nothing calls the client. The resource map is commented out. | `authorization.url`, `authorization.applicationId` | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/AuthorizationConfiguration.java\|ref:L8-L15\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/application.properties\|ref:L4\|observed:2026-12-28] | Whether the check was dropped on purpose: Morgan Chen |
| `POST /jobs` | Starts a scheduler job when enabled, under a service username and password exchanged for a session token. The caller's identity isn't passed on. | `scheduler.zzt.job.enabled` is true for system, uat and prod | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/controller/JobController.java\|ref:L19-L22\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/clients/SchedulerClient.java\|ref:L34-L47\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml\|ref:L38-L47\|observed:2026-12-28] | The login exchange is tested; who may start the job is not |
| Actuator | All endpoints are exposed and health details always shown, under the same access rule. `acme-management-guard` may restrict them. | `management.*` | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap.yml\|ref:L24-L31\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle\|ref:L30-L33\|observed:2026-12-28] | The guard's behavior is unknown |
| Call to the API | `PeerApiClient` uses the propagation template to call `/widgets/{id}`. No controller reaches it. | `backendEndpoint.fallbackUrl` | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/clients/PeerApiClient.java\|ref:L26-L35\|observed:2026-12-28] | Service test only |
| HTTP validation | The same filter on `/*`, with a much smaller rule set: maximum parameter length, four allowed methods and a header pattern. | `appsec_framework_config.properties` | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/HttpValidationFilterConfiguration.java\|ref:L12-L17\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/appsec/appsec_framework_config.properties\|ref:L1-L4\|observed:2026-12-28] | The URL pattern is tested, not rejection |
| Secrets and TLS | Credentials come from the bound service and Conjur. A keystore is configured for deployed profiles with a placeholder file name. Key-like values are committed in `ESAPI.properties` and the local profile; this report doesn't reproduce them or judge whether they are real. | `acme.security.ssl.*`, Conjur variables | [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml\|ref:L49-L55\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/ESAPI.properties\|ref:L11-L12\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-local.yml\|ref:L11\|observed:2026-12-28] | Morgan Chen to confirm the committed values are dummies |

LDAP settings exist in every environment profile, but no source reads them
[source:repo-file|path:apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml|ref:L34-L36|observed:2026-12-28].

## apm9999999-zzt-eureka-server

Service registry, checked out. It holds no business routes.
The security that actually runs can't be established without the two libraries it is built on.

| Flow / caller | Observed behavior | Configuration or environment | Evidence | Tests / gaps |
| --- | --- | --- | --- | --- |
| Registry clients and browsers | The dashboard root, static files and `/eureka/apps/delta` bypass security. *Framework inference:* everything else falls to Spring's default login, for which the registry clients have no configured credentials. A library may override this. | Clients' `defaultZone` values carry no credentials in source | [source:repo-file\|path:apm9999999-zzt-eureka-server/src/main/java/com/acme/zzt/WebSecurityConfig.java\|ref:L8-L21\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap.yml\|ref:L18-L23\|observed:2026-12-28] | Context test only |
| NTAppSec counterpart | The library is a dependency, and its `SecurityBeanRegistration` is excluded from startup. The configuration has validation enabled but `failOnViolation=false`. No source registers the filter. | `appsec_framework_config.properties` | [source:repo-file\|path:apm9999999-zzt-eureka-server/src/main/java/com/acme/zzt/RegistryApplication.java\|ref:L10-L11\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-eureka-server/src/main/resources/appsec/appsec_framework_config.properties\|ref:L1-L6\|observed:2026-12-28] | What the exclusion switches off: library source |
| Token and policy settings | User-info, client and policy URLs are configured with no consumer in source. `policy.useDirectoryAuthorization` is true for uat and prod and not set for system. Uat and prod have no client secret entry. | `bootstrap-<env>.yml` | [source:repo-file\|path:apm9999999-zzt-eureka-server/src/main/resources/bootstrap-prod.yml\|ref:L1-L21\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-eureka-server/src/main/resources/bootstrap-system.yml\|ref:L1-L16\|observed:2026-12-28] | Meaning of the flag: library source |

## apm9999999-zzt-restapi-client

Deployment wrapper for the external artifact `acme-restapi-client` 3.0.5, checked out. No application source.
Its README describes a client ID, client secret and keystore supplied through `acme-client-service`,
which the build binds in system, uat and prod
[source:repo-file|path:apm9999999-zzt-restapi-client/README.md|ref:External client configuration|observed:2026-12-28] [source:repo-file|path:apm9999999-zzt-restapi-client/gradlebuild/config.groovy|ref:L2-L18|observed:2026-12-28].
The artifact wasn't inspected, so how it authenticates its users and calls, and which APIs it can reach, can't be inferred.
The repository configures no security itself, so the capability is `absent`.
The manifest asks for a random route, so the application gets an HTTP address [source:repo-file|path:apm9999999-zzt-restapi-client/manifest.yml|ref:L8|observed:2026-12-28].

## apm9999999-zzt-ui

Browser client, checked out. It handles no token and depends on a session endpoint that no repository provides in source.
Its role checks only hide controls, so they aren't `security`:
they are authorization rules with `check_level: user_interface`.

| Flow / caller | Observed behavior | Configuration or environment | Evidence | Tests / gaps |
| --- | --- | --- | --- | --- |
| Session, internal user | Sends same-origin requests with cookies. Reads the user and roles from `/zzt-gateway/session`; signs out at `/zzt-gateway/logout`. A 401 is not handled. | None | [source:repo-file\|path:apm9999999-zzt-ui/src/api/httpClient.js\|ref:L4-L18\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-ui/src/api/apiEndpoints.js\|ref:L2-L8\|observed:2026-12-28] | The session response's contract is missing |
| Role gates | Five role names. The gates cover `createOrder`, `exportLedger` and `administer`; `approveOrder` and `viewWidgets` are defined but gate nothing. The code says "Client-side gating only". | Hard-coded | [source:repo-file\|path:apm9999999-zzt-ui/src/utils/roles.js\|ref:L1-L7\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-ui/src/utils/permissions.js\|ref:L3-L12\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-ui/src/routes/OrdersPage.js\|ref:L18-L20\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-ui/src/routes/AdminPage.js\|ref:L10-L15\|observed:2026-12-28] | Allow and deny are tested for `exportLedger`, only deny for `administer`, neither for `createOrder` |
| Session timeout | `acme-zzt-react-security` calls sign-out on timeout. The duration isn't in source. | Library default | [source:repo-file\|path:apm9999999-zzt-ui/src/containers/SessionTimeoutContainer/index.js\|ref:L4-L6\|observed:2026-12-28] | Mount test only |
| XSRF | No explicit handling. *Framework inference:* axios defaults use the cookie and header names that Zuul's cookie repository expects. | None | [source:repo-file\|path:apm9999999-zzt-ui/src/api/httpClient.js\|ref:L4-L7\|observed:2026-12-28] | None |
| Security headers, output encoding | The nginx fragment sets no headers. The one raw-HTML insertion renders a constant. | nginx include | [source:repo-file\|path:apm9999999-zzt-ui/nginx/conf/includes/ngnix.conf\|ref:L1-L11\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-ui/src/components/HelpPanel.js\|ref:L3-L8\|observed:2026-12-28] | Buildpack defaults unknown |

## apm9999999-zzt-zuul-server

Edge gateway, checked out. It is a token resource server whose access rule sits in a library decision manager.
It adds CSRF and CSP protection and forwards the `Authorization` header.

| Flow / caller | Observed behavior | Configuration or environment | Evidence | Tests / gaps |
| --- | --- | --- | --- | --- |
| Token authentication, every profile but `local` | OAuth2 resource server configured for user-info validation. | `userInfoUri` on `sso-<env>.acme.example`, a different host from the APIs' `auth` hosts | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/java/com/acme/zzt/config/WebSecurityConfig.java\|ref:L14-L42\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap-prod.yml\|ref:L9-L22\|observed:2026-12-28] | The repository has no tests |
| Browser sign-in, `local` profile only | OAuth2 single sign-on. No other profile enables a sign-in flow in source. | `userAuthorizationUri` is configured in every environment profile | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/java/com/acme/zzt/config/WebSecurityConfigLocal.java\|ref:L12-L31\|observed:2026-12-28] | How a deployed browser session becomes a bearer token is unknown (U5) |
| Authorization | Uses the platform library's own `CustomAccessDecisionManager`. The application's rules (`publicPath` open, the rest authenticated) hold only if that class honors them. | `acme.authorization.url`, `application-id` | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/java/com/acme/zzt/config/WebSecurityConfig.java\|ref:L3\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/java/com/acme/zzt/config/WebSecurityConfig.java\|ref:L36-L40\|observed:2026-12-28] | Library source missing |
| Browser protection | CSRF token in a script-readable cookie; CSP `default-src 'self'` unless overridden. No profile overrides it. | `acme.authorization.content-security-policy` | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/java/com/acme/zzt/config/WebSecurityConfig.java\|ref:L21-L22\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/java/com/acme/zzt/config/WebSecurityConfig.java\|ref:L33-L48\|observed:2026-12-28] | None |
| Header propagation | `sensitiveHeaders` lists only the cookie headers, so `Authorization` is forwarded and cookies are not. | `zuul.sensitiveHeaders` | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml\|ref:L24-L38\|observed:2026-12-28] | None |
| HTTP validation | Configured to fail on error, with `/actuator/**` excluded. No source registers a filter; the edge starter may. | `security_framework_config.properties` | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/security/security_framework_config.properties\|ref:L1-L6\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-zuul-server/gradlebuild/dependencies.gradle\|ref:L3\|observed:2026-12-28] | Activation unknown |
| Mutual TLS candidate | Uat and prod configure a keystore and a truststore; system doesn't. No consumer in source. | `acmeSecurity.ssl.*` | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap-prod.yml\|ref:L1-L7\|observed:2026-12-28] | Activation unknown |
| Suspected Ping | `pingServerCSRF` and `startSLOUrl` exist for system only, with no consumer in source. | `bootstrap-system.yml` | [source:repo-file\|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap-system.yml\|ref:L16-L17\|observed:2026-12-28] | See U3 |

The active profile is in conflict: the manifest sets `cloud`, the Gradle deployment `cloud,<env>`.
With `cloud` alone, the files in source set no token-validation or policy URL
[source:repo-file|path:apm9999999-zzt-zuul-server/manifest.yml|ref:L13-L14|observed:2026-12-28] [source:repo-file|path:apm9999999-zzt-zuul-server/gradlebuild/deployment.gradle|ref:L37|observed:2026-12-28] [source:repo-file|path:apm9999999-zzt-zuul-server/src/main/resources/bootstrap-cloud.yml|ref:L1-L4|observed:2026-12-28].

## Cross-repository flows and dependencies

- **Browser to API.** The UI calls `/zzt-api` and `/zzt-gateway`.
  Zuul in source routes `/api` and `/ui`, and no repository serves `/zzt-gateway`.
  Either another gateway sits in front or the paths are rewritten, so the real enforcement point isn't established
  [source:repo-file|path:apm9999999-zzt-ui/src/api/apiEndpoints.js|ref:L1-L14|observed:2026-12-28] [source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml|ref:L29-L36|observed:2027-01-01].
- **UI roles have no server-side counterpart in source.** The `zzt-*-role` names occur only in the UI.
  The server knows three policy paths. Order creation, limited to two roles in the UI, has no check in the API.
  Ledger data is checked only on the API's export route.
- **The UI reaches the facade through the API.** It links to `/zzt-api/ledgers/export` and `/zzt-api/facade/health`
  [source:repo-file|path:workspace/apm9999999-zzt-ui/src/api/apiEndpoints.js|ref:L11-L15|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-ui/src/routes/AdminPage.js|ref:L11|observed:2027-01-01].
- **API and facade.** The API calls the facade with its own token, so the facade doesn't see the user,
  and the export entitlement is enforced only in the API
  [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/clients/FacadeClient.java|ref:L10-L25|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/java/com/acme/zzt/controller/LedgerController.java|ref:L20-L23|observed:2027-01-01].
  The gateway has no route to the facade and generates none, so source gives no way to the export through it
  [source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml|ref:L29-L36|observed:2027-01-01].
  The facade itself checks no entitlement. *Framework inference:* any authenticated request to its own URL gets the export.
  The facade's call to the API is unreachable from its routes.
- **Token validators differ.** Zuul and the API use user-info on different hosts; the facade uses introspection.
  The principal name may therefore differ for the same user.
- **External boundaries.** Token propagation, the policy client, HTTP validation, TLS and the gateway's decision manager
  all live in `com.acme` libraries whose source isn't available.
- **Test execution.** The build workflows of the API, facade, registry and gateway skip or disable tests,
  and the UI's build says tests are unavailable, so no security test shown here gates a build
  [source:repo-file|path:apm9999999-zzt-api/.github/workflows/zzt-api.yml|ref:L9-L26|observed:2026-12-28] [source:repo-file|path:apm9999999-zzt-facade-api/.github/workflows/zzt-facade-api.yml|ref:L31-L34|observed:2026-12-28]
  [source:repo-file|path:apm9999999-zzt-eureka-server/.github/workflows/zzt-eureka-server.yml|ref:L23-L24|observed:2026-12-28] [source:repo-file|path:apm9999999-zzt-zuul-server/.github/workflows/zzt-zuul-server.yml|ref:L20|observed:2026-12-28]
  [source:repo-file|path:apm9999999-zzt-ui/.github/workflows/zzt-ui.yml|ref:L31-L36|observed:2026-12-28].

### Candidate NTAppSec inventory

Each cell gives applicability / activation: `P` present, `N` absent, `A` active, `I` inactive, `?` unknown.
An absent capability has no activation.
The requirement state is `unknown` in every row and repository:
no decision by the application owner (Morgan Chen) or security champion (Taylor Reed) was supplied.
Evidence for each cell is the matching row of the repository tables above, or the note.
`restapi-client` has no column: it configures no security, and artifact `acme-restapi-client` 3.0.5 wasn't inspected.
`ui` has no column either: it configures no security, and its role gates only hide controls,
so they aren't `security`.
A `?` elsewhere means the missing artifact is the library source or policy export named in U1, U4, U5 or U6.

| Capability | api | facade | eureka | zuul | Evidence note |
| --- | --- | --- | --- | --- | --- |
| Token authentication | P / A | P / A | P / ? | P / A | Opaque-token configuration; no JWT validation in source |
| Transport security, client certificates | P / ? | P / ? | P / ? | P / ? | Key material configured, consumer in a library |
| Service-to-service authentication, propagation | P / A | P / I | ? / ? | P / A | Facade: its token propagation is unreachable |
| Batch clients | P / I | P / A | N | N | Scheduler jobs. The API's path is unreachable |
| Principal attributes, user context | P / I | ? / ? | ? / ? | ? / ? | The API sends an empty attribute set |
| Emulation | ? / ? | ? / ? | ? / ? | ? / ? | No reference in source; library contract missing |
| URL/resource checks | P / A | P / I | ? / ? | P / ? | The facade's map is commented out |
| Method and calling-service checks | ? / ? | ? / ? | ? / ? | ? / ? | None in source; the policy service may apply some |
| User-level or GUI checks | N | N | N | N | The UI's role gates aren't `security` |
| Exclusions and bypasses | P / A | P / ? | P / ? | P / ? | API: unmapped URLs. No `coarseAccessOnly` in source |
| Policy caching, fallback, Redis | ? / ? | ? / ? | ? / ? | ? / ? | No reference in source; library contract missing |
| CSRF, CSP, response headers | ? / ? | ? / ? | ? / ? | P / A | Set by the application only in Zuul. No Origin or Referer check in source |
| HTTP request/response validation | P / A | P / A | P / ? | P / ? | Filter registered in the API and facade |
| JSON/XML validation, XXE, output encoding | ? / ? | ? / ? | ? / ? | ? / ? | `ESAPI.properties` present in the Java services, no ESAPI call in source |

## Target-state comparison

Every target below is provisional and not an approved design.
No replacement owner is approved for any row: the token contract, App Role and capability disposition decisions
have no answers [source:tla-artifact|path:data/zzt/decisions/token_contract.json|ref:answers|observed:2026-12-28] [source:tla-artifact|path:data/zzt/decisions/app_roles.json|ref:answers|observed:2026-12-28]
[source:tla-artifact|path:data/zzt/decisions/capability_disposition.json|ref:answers|observed:2026-12-28].
The SDD plans Azure AD single sign-on, APIs reached through Central APIM and an app registration with a certificate
[source:sdd|path:data/zzt/evidence/zzt-sdd.md|ref:Access & Authentication|observed:2026-12-28] [source:sdd|path:data/zzt/evidence/zzt-sdd.md|ref:Technical Success Criteria|observed:2026-12-28] [source:sdd|path:data/zzt/evidence/zzt-sdd.md|ref:AZURE SOLUTION ARCHITECTURE|observed:2026-12-28].

| Legacy behavior | Behavior to preserve | Provisional target | Missing evidence |
| --- | --- | --- | --- |
| Opaque tokens checked remotely by the API and facade | Reject invalid and expired tokens | Entra JWT; the API checks issuer and the environment's audience | Current token sample and lifetime; Entra audience per environment |
| Gateway accepts tokens with no evidenced caller check | Only intended callers reach the APIs | Tenant, calling-app and audience checks at APIM | List of calling applications; who can reach the facade's own URL, which accepts any authenticated request |
| Three policy paths, one action | Allow and deny per path, as the policy service answers today | `roles` claim mapped to `ROLE_`: `ZZT.AdminUpdate`, `ZZT.ViewExport`, `ZZT.Home` by the naming rule in `reference/app-role-naming.md` | OES policy export with grantees, conditions and denies; whether `ZZT.Home` is needed with no route |
| Five UI roles | The same controls hidden or shown | The same App Roles, or additional ones | Session response contract; the IDM group behind each role; its relation to the three paths |
| Bypass: unmapped API routes and all facade routes have no policy check | An owner decision, not parity by default: keep open, require authentication, or require a role | `authenticated()`, with roles where decided | Anonymous request in non-production; Morgan Chen's intent |
| Outbound calls with the user's token; configured scopes `openid`, `profile` and one policy path | The downstream service still sees the user where it needs to | Delegated scopes with an on-behalf-of flow | Which downstream services accept Entra tokens and what they read; library propagation contract |
| Principal name | The policy decision, and any lookup, identifies the same person | Object ID with tenant ID | Name format from each validator; crosswalk key |
| Directory enrichment | None in today's decisions, because the result is unused | No extra claim from this flow | Attribute needs: `capability-directory-lookup.md`; Morgan Chen's confirmation that enrichment is dormant |
| Scheduler credentials | The service, not the user, orders jobs | Service credential in a managed secret store | The scheduler's supported authentication from Azure; who may call `POST /jobs` |
| HTTP validation | Rejection by field, length, pattern and method, which differs per repository | Framework, gateway and application controls, each mapped separately | Library semantics; violation logs that show which rules reject real traffic |
| CSRF, CSP and session timeout | The same protection for any cookie session; the same timeout | Depends on the UI's sign-in design | Deployed sign-in flow, response headers and timeout value |
| Keystores and truststores | Any client-certificate relationship that is real | Certificate from a managed store, if needed | Proof of mutual TLS on each hop. Certificate issuance is an external prerequisite |

**Route to entitlement.** See "Routes and policy resources" above; it is the only mapping in source.

**Information needed on the token or through another call.**
Source needs a stable user identifier and the user's roles.
The UI also expects a user object from the session endpoint. No access decision in source uses an LDAP attribute.

**Test gaps and risk.**
There is no test, in any repository, of a policy allow, a policy deny, an anonymous request, a wrong audience,
an HTTP-validation rejection, CSRF or token propagation.
Parity can't be shown until non-production allow and deny cases exist for the three policy paths and the validation rules.
Checks after deployment are separate from this repository evidence.

## Unknowns and conflicts

| ID | Unknown or conflict | Missing artifact or owner |
| --- | --- | --- |
| U1 | Whether `acme-appsec` is NTAppSec and `AuthorizationClient` calls OES | Library owner; sources of `acme-appsec-pcf` 6.2.0 and `acme-appsec-client-oauth2` 1.0.1 |
| U2 | Whether requests with no token reach the unmapped API routes and the facade routes | Non-production request with and without a token; Morgan Chen for the intent |
| U3 | Ping. The CMDB lists "Ping / Ping Fed" and internal Ping SSO, with Active Directory [source:cmdb\|path:data/zzt/evidence/zzt-cmdb.md\|ref:Access Control\|observed:2026-12-28]. Source has only two suggestive settings in Zuul and no Ping library or recognizable Ping host. | Identity team: whether the `auth*` and `sso*` hosts are PingFederate, and the client registrations |
| U4 | Policy content: grantees, conditions, denies, caching and behavior when the policy service fails | OES policy export for application ID `apm9999999`; policy service owner |
| U5 | How a deployed browser signs in and gets a bearer token; what serves `/zzt-gateway`; which gateway enforces what | Gateway and route configuration per environment; source of `acme-edge-starter` 1.0.7 |
| U6 | The registry's effective security (`unknown` in the evidence block) | Sources of `acme-registry-bootstrap` 1.0.6 and `acme-appsec-pcf` 6.2.0; unauthenticated request to the non-production registry |
| U7 | The REST client's security, inside the artifact | `acme-restapi-client` 3.0.5 source or documentation; ZZT-Support for who uses it |
| U8 | The UI's session. Its role gates are client-side, so they aren't `security`, but the session that feeds them isn't in source. | `/zzt-gateway/session` contract; source of `acme-zzt-react-security` 0.10 |
| U9 | Zuul's active profile, and effective values everywhere | Active profiles and setting names per environment from PCF, without secret values |
| U10 | Mutual TLS on any hop | Library sources; platform or certificate owner |
| U11 | Secret source conflict in the API: Conjur variables are declared, but the profiles read the database and directory passwords from the bound service, and nothing references the variables [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/conjur/prod/secrets.yml\|ref:L1-L3\|observed:2026-12-28] [source:repo-file\|path:apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml\|ref:L22-L32\|observed:2026-12-28] | Morgan Chen; key names in the bound service |

## Settled after the first run

Updated 2027-01-11 from `discovery-answers.md`.
The sections above are unchanged and show what the source alone said.

| Repository | Why the evidence block changed |
| --- | --- |
| `apm9999999-zzt-eureka-server` | Answer 4: the settings are left over. |

## Evidence block

```yaml
capability: security
repositories:
  apm9999999-zzt-api: {applicability: present, activation: active, mechanisms: [ntappsec, oes, token_auth], consumers: [{file: src/main/java/com/acme/zzt/ZztApiApplication.java}, {file: src/main/java/com/acme/zzt/ResourceServerConfiguration.java}, {file: src/main/java/com/acme/zzt/config/AuthorizationConfig.java}, {file: src/main/java/com/acme/zzt/config/CustomAccessDecisionManager.java}]}
  apm9999999-zzt-eureka-server: {applicability: present, activation: inactive}
  apm9999999-zzt-facade-api: {applicability: present, activation: active, mechanisms: [ntappsec, token_auth], consumers: [{file: src/main/java/com/acme/zzt/ResourceServerConfiguration.java}, {file: src/main/java/com/acme/zzt/CustomAccessDecisionManager.java}, {file: src/main/java/com/acme/zzt/HttpValidationFilterConfiguration.java}]}
  apm9999999-zzt-restapi-client: {applicability: absent}
  apm9999999-zzt-ui: {applicability: absent}
  apm9999999-zzt-zuul-server: {applicability: present, activation: active, mechanisms: [token_auth], consumers: [{file: src/main/java/com/acme/zzt/config/WebSecurityConfig.java}]}
```
