# ZZT directory lookup (LDAP) evidence

## Scope and provenance

- TLA: ZZT. Observed 2027-01-01. Static source reading only; nothing was built, run or connected to.
- The six application repositories were inspected. The infrastructure and isolation-zone repositories don't exist yet.

| Repository | Commit | Role | Checkout | LDAP lookup wiring |
| --- | --- | --- | --- | --- |
| apm9999999-zzt-api | 1c5251d | Backend API | present | found |
| apm9999999-zzt-facade-api | 561616c | Facade API | present | connection settings only, no code |
| apm9999999-zzt-ui | 4609a90 | Web UI | present | none found in source (displays API results) |
| apm9999999-zzt-zuul-server | e3450c5 | Gateway | present | none found in source |
| apm9999999-zzt-eureka-server | ebb8c2e | Service registry | present | none found in source |
| apm9999999-zzt-restapi-client | b9cd4ef | Deploys an external artifact | present | none found in source |

- Sibling `acme-*` library sources were searched for LDAP, JNDI and directory use, to understand dependency behaviour. None was found.
- Source cannot establish effective environment values, directory schema and permissions, server limits, or live behaviour.

## apm9999999-zzt-api

- One hand-written JNDI component, `DirectoryLookup`, runs every search [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryLookup.java|ref:21-91|observed:2027-01-01].
- One lookup is reachable from an endpoint: `GET /api/user-profiles/me` looks up the signed-in caller [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/controller/UserProfileController.java|ref:36-39|observed:2027-01-01].
- Three other lookup paths are wired but nothing calls them: `AccessRoleService.enrich`, through `CustomAccessDecisionManager.enrich` [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/AccessRoleService.java|ref:34-36|observed:2027-01-01]; `ReferenceCodeService.departmentMembers` [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/ReferenceCodeService.java|ref:34-36|observed:2027-01-01]; and `ValidationService.isKnownUser` [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/ValidationService.java|ref:23-25|observed:2027-01-01]. Their activation is unknown; the application team must say whether anything outside this copy uses them.
- The access decision does not read the directory. `decide` builds the user from the principal name and an empty role set. A comment calls `enrich` "Access-control enrichment", but `decide` never calls it [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/config/CustomAccessDecisionManager.java|ref:34-50|observed:2027-01-01].
- Connection settings are `ldap.url`, `ldap.base`, `ldap.username`, `ldap.password` and `ldap.encsalt`, each with a code default. The URL default is plain `ldap://` on port 389 [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryLookup.java|ref:24-37|observed:2027-01-01].
- The `system`, `uat` and `prod` profiles use `ldaps://directory.<env>.acme.example:636`, base `dc=acme,dc=example`, and take the bind identity from `zzt-credential-service` [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-system.yml|ref:21-26|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-uat.yml|ref:21-26|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml|ref:21-26|observed:2027-01-01]. `local` holds a placeholder password [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-local.yml|ref:35-40|observed:2027-01-01].
- The default `manifest.yml` sets no Spring profile, so (inference) a deployment from it would use the code defaults [source:repo-file|path:workspace/apm9999999-zzt-api/manifest.yml|ref:1-12|observed:2027-01-01].
- A password wrapped in `ENC(...)` is Jasypt-decrypted with `ldap.encsalt`; any other value is used as is [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/CredentialDecryptor.java|ref:10-18|observed:2027-01-01].
- Conjur declares `AcmeZztDirectorySecret` for `uat` and `prod`, but no inspected code or configuration reads it [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/conjur/uat/secrets.yml|ref:2|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/conjur/prod/secrets.yml|ref:2|observed:2027-01-01].

## apm9999999-zzt-facade-api

- All four environment profiles set `ldap.url` (`ldaps://ldap-<env>.acme.example:636`) and `ldap.base` [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap-local.yml|ref:37-39|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap-system.yml|ref:34-36|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap-uat.yml|ref:34-36|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml|ref:34-36|observed:2027-01-01].
- No source file reads these settings, no bind identity is configured, and the searched `acme-*` library sources hold no LDAP code. The setting is unwired: `present`, `inactive`.
- The host names differ from the API's (`ldap-prod` against `directory.prod`).

## apm9999999-zzt-ui

- No LDAP wiring. The home page shows `ProfilePanel`, which requests `/zzt-api/user-profiles/me` and displays `name`, `mail` and `department` [source:repo-file|path:workspace/apm9999999-zzt-ui/src/routes/HomePage.js|ref:4-11|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-ui/src/components/ProfilePanel.js|ref:6-25|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-ui/src/api/apiEndpoints.js|ref:6|observed:2027-01-01].
- The saga is registered in the store [source:repo-file|path:workspace/apm9999999-zzt-ui/src/state/store.js|ref:20-22|observed:2027-01-01].
- On a failed request the reducer stores `error` and leaves `profile` unchanged (null on first load), so the panel renders nothing [source:repo-file|path:workspace/apm9999999-zzt-ui/src/state/reducers/sessionReducer.js|ref:21-22|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-ui/src/components/ProfilePanel.js|ref:12|observed:2027-01-01].

## apm9999999-zzt-zuul-server

- No LDAP wiring in source or configuration, and none in the `acme-edge-starter` source. It routes `/api/**` to `zzt-api` [source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml|ref:29-38|observed:2027-01-01].

## apm9999999-zzt-eureka-server

- No LDAP wiring. `uat` and `prod` set `policy.useDirectoryAuthorization: true` [source:repo-file|path:workspace/apm9999999-zzt-eureka-server/src/main/resources/bootstrap-uat.yml|ref:10-14|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-eureka-server/src/main/resources/bootstrap-prod.yml|ref:10-14|observed:2027-01-01]. No code here or in the searched `acme-*` sources reads it, and it names no directory, filter or attribute. It is classed `absent`; see Unknowns.

## apm9999999-zzt-restapi-client

- The repository only fetches and deploys `com.acme.security:acme-restapi-client` [source:repo-file|path:workspace/apm9999999-zzt-restapi-client/gradlebuild/dependencies.gradle|ref:1-4|observed:2027-01-01]. Its own files configure no directory lookup [source:repo-file|path:workspace/apm9999999-zzt-restapi-client/manifest.yml|ref:1-11|observed:2027-01-01]. The artifact itself was not inspected.

## Cross-repository lookup flows

1. UI home page, `ProfilePanel`, `GET /zzt-api/user-profiles/me`.
2. API `UserProfileController.me` passes `principal.getName()` to `directoryProfile`, which calls `findProfile`.
3. LDAP subtree search by `mailNickname`. The first entry's `cn`, `mail` and `department` return as `name`, `mail` and `department` [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/UserProfileService.java|ref:35-40|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/model/DirectoryProfileDto.java|ref:3-26|observed:2027-01-01].

The path between steps 1 and 2 is not established: the UI calls `/zzt-api/...`, and the gateway routes only `/api/**`, `/facade/**` and `/ui/**` [source:repo-file|path:workspace/apm9999999-zzt-ui/src/api/apiEndpoints.js|ref:1-9|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-zuul-server/src/main/resources/bootstrap.yml|ref:29-38|observed:2027-01-01].

## Lookup contracts

Common to all rows [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryLookup.java|ref:51-90|observed:2027-01-01]:

- Subtree scope from `ldap.base`.
- The same nine requested attributes: `cn`, `sn`, `givenname`, `mail`, `telephoneNumber`, `mobile`, `memberOf`, `mailNickname`, `department` [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryAttributes.java|ref:5-7|observed:2027-01-01].
- Bound as the `ldap.username` service identity, not as the caller.
- `result_limit`: none set in code. `reads_past_first_page`: false (no paged-results control). No ordering.
- No time limit, connect or read timeout, retry or cache. A new context per search.

| ID | Entrypoint and caller | Purpose and key | Filter | Status |
| --- | --- | --- | --- | --- |
| L1 | `GET /api/user-profiles/me`, then `UserProfileService.directoryProfile` | Current user's profile; key is the authenticated principal name | `(&(objectClass=user)(mailNickname=<id>))` [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/LdapFilters.java\|ref:12-14\|observed:2027-01-01] | reachable |
| L2 | `AccessRoleService.enrich`, then `CustomAccessDecisionManager.enrich` | Supplied user ID; comment says caller's department | same as L1 | no caller found; unknown |
| L3 | `ValidationService.isKnownUser` | Supplied name prefix; true if any match | `(&(objectClass=user)(cn=<prefix>*))` [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/LdapFilters.java\|ref:16-18\|observed:2027-01-01] | no caller found; unknown |
| L4 | `ReferenceCodeService.departmentMembers` | Supplied department; all members | `(&(objectClass=user)(department=<value>))` [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/LdapFilters.java\|ref:20-22\|observed:2027-01-01] | no caller found; unknown |

| Behaviour | Evidence |
| --- | --- |
| Blank input | No check in the lookup or filter code. L1 takes the principal name. For L3, an empty prefix gives `(cn=*)`, which matches any user entry with a `cn`. A blank L4 value has no established behaviour. A null value would throw in `escape` (inference). |
| No match | L1: `ResourceNotFoundException`, HTTP 404, body `No directory entry for <id>` [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/UserProfileService.java\|ref:39\|observed:2027-01-01] [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/exception/ApiExceptionHandler.java\|ref:11-15\|observed:2027-01-01]. L2, L4: empty list. L3: false. |
| Multiple matches | L1: first entry returned by the server, no ordering or uniqueness check [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/UserProfileService.java\|ref:36-38\|observed:2027-01-01]. L2, L4: all entries read. L3: true. |
| Truncated (`truncated`) | No size limit or paging set. A server size limit would (inference, JNDI behaviour) raise a `NamingException` during enumeration, so the whole search fails and partial entries are lost [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryLookup.java\|ref:68-78\|observed:2027-01-01]. |
| Missing attributes | Left out of the map, so the getter returns null [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryLookup.java\|ref:83-88\|observed:2027-01-01] [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryUser.java\|ref:13-15\|observed:2027-01-01]. |
| Multi-valued attributes | Only the first value is kept (`attribute.get()`) [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryLookup.java\|ref:86\|observed:2027-01-01]. |
| Filtering or exclusions | `objectClass=user` only; nothing excludes disabled accounts. |
| Failure | `NamingException` becomes `DirectoryLookupException` [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryLookup.java\|ref:76-77\|observed:2027-01-01]. No handler maps it, so HTTP 500 is expected (inference, Spring default). Decryption runs before the `try`, so its errors are not wrapped [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryLookup.java\|ref:63-64\|observed:2027-01-01]. |
| Escaping | Replaces `\`, `*`, `(` and `)` in all three filters; NUL is not escaped [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/LdapFilters.java\|ref:8-10\|observed:2027-01-01]. No other validation of the lookup key in the lookup path. |

Authorization on L1: any authenticated caller. The path matches no entry in `authorizationResourceMap`, so `decide` returns without a policy call [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/application.properties|ref:6|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/config/CustomAccessDecisionManager.java|ref:36-39|observed:2027-01-01] [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/ResourceServerConfiguration.java|ref:19-22|observed:2027-01-01].

### Tests and missing parity coverage

| Covered | Evidence |
| --- | --- |
| Subtree scope and a count of nine attributes (names not asserted) | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/test/java/com/acme/zzt/utils/DirectoryLookupTest.java\|ref:9-15\|observed:2027-01-01] |
| Escaping of `*` only | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/test/java/com/acme/zzt/utils/LdapFiltersTest.java\|ref:8-11\|observed:2027-01-01] |
| Mapping of `cn`, `mail`, `department`, with the lookup mocked | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/test/java/com/acme/zzt/service/UserProfileServiceTest.java\|ref:28-43\|observed:2027-01-01] |
| Controller passes the principal name, with the service mocked | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/test/java/com/acme/zzt/controller/UserProfileControllerTest.java\|ref:22-29\|observed:2027-01-01] |
| UI fetch, reducer and panel with fixtures | [source:repo-file\|path:workspace/apm9999999-zzt-ui/__test__/utils/profile.test.js\|ref:9-21\|observed:2027-01-01] [source:repo-file\|path:workspace/apm9999999-zzt-ui/__test__/ui/ProfilePanel.test.js\|ref:4-9\|observed:2027-01-01] |

Not covered: filter strings, bind, no match, multiple matches, missing or multi-valued attributes, truncation, failures, other escape characters, L2 to L4.

## Consumed attribute lineage and source decisions

No approved plan or owner decision was available, so every disposition is absent (unresolved).

| Attribute | Use | Consumers | Disposition |
| --- | --- | --- | --- |
| `cn` | Consumed (L1); also the L3 filter | API `name`, then UI "Name" [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/UserProfileService.java\|ref:38\|observed:2027-01-01] | unresolved |
| `mail` | Consumed (L1) | API `mail`, then UI "Email" [source:repo-file\|path:workspace/apm9999999-zzt-ui/src/components/ProfilePanel.js\|ref:19-20\|observed:2027-01-01] | unresolved |
| `department` | Consumed (L1); also the L4 filter | API `department`, then UI "Department" [source:repo-file\|path:workspace/apm9999999-zzt-ui/src/components/ProfilePanel.js\|ref:21-22\|observed:2027-01-01] | unresolved |
| `mailNickname` | L1 and L2 filter key; requested, returned value not read | search key only | unresolved |
| `sn`, `givenname`, `telephoneNumber`, `mobile`, `memberOf` | Requested, no consumer found | none (L2 and L4 return the whole object, but nothing in this copy calls them) | unresolved |

`memberOf` drives no authorization decision in the inspected source. L1 does not persist the consumed values.

## Target-state comparison

The catalog suggests `replace` with `microsoft_graph` (transformation `ldap_to_graph`) [source:repo-file|path:reference/capabilities.yaml|ref:directory_lookup|observed:2027-01-01]. This is a suggestion, not an approval. An approved design has these gaps to settle:

- The lookup key is `mailNickname` matched to the principal name. The target lookup key is not decided.
- Today a service identity binds; the catalog mechanism calls Graph on behalf of the signed-in user. There is no evidence of delegated permissions or consent.
- The response shape `name`/`mail`/`department`, the 404 on no match, and null for a missing attribute are current behaviour that the API and UI expose.
- L2 to L4 need a keep or drop answer. L3 and L4 look up other users, which may need different permissions from L1.

External prerequisites with no evidence found: the directory service account and its read permission, network reachability on 636, trust of the directory certificate, and test identities.

## Unknowns and conflicts

| Item | Needed from |
| --- | --- |
| Does anything outside this copy use `enrich`, `departmentMembers` or `isKnownUser`? | Application team |
| What does the principal name hold, and does it equal `mailNickname`? It comes from `user-info-uri`; with Spring's default extraction it is a claim such as `user` or `username` (inference). | Identity owner |
| Is the facade's `ldap.*` block dead configuration? | Application team |
| What reads `policy.useDirectoryAuthorization` in the registry, and does it mean an LDAP directory? If it does, that repository's entry changes. | Application team |
| The directory password has two declared sources: `zzt-credential-service` (used) and Conjur `AcmeZztDirectorySecret` (unread). | Application team, platform owner |
| Which directory host is right: `directory.<env>` (API) or `ldap-<env>` (facade)? | Directory owner |
| How does `/zzt-api/user-profiles/me` reach the API? No gateway route matches, and the gateway `serviceId` `zzt-api` differs from the API's registered name [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap.yml\|ref:8\|observed:2027-01-01]. | Platform owner |
| Server size limit, referral behaviour for a search from the domain root, effective credentials and live behaviour | Directory owner, deployment evidence |

## Settled after the first run

Updated 2027-01-11 from `discovery-answers.md`.
The sections above are unchanged and show what the source alone said.

| Repository | Why the evidence block changed |
| --- | --- |
| `apm9999999-zzt-facade-api` | Answer 1: the settings are left over. |

## Evidence block

```yaml
capability: directory_lookup
repositories:
  apm9999999-zzt-api: {applicability: present, activation: active, mechanisms: [ldap], consumers: [{file: src/main/java/com/acme/zzt/service/UserProfileService.java}]}
  apm9999999-zzt-facade-api: {applicability: absent}
  apm9999999-zzt-ui: {applicability: absent}
  apm9999999-zzt-zuul-server: {applicability: absent}
  apm9999999-zzt-eureka-server: {applicability: absent}
  apm9999999-zzt-restapi-client: {applicability: absent}
```
