# ZZT LDAP lookup evidence

## Scope and provenance

First run, observed 2026-12-28.
Scope comes from `tla_info.yaml`: six application repositories, one infrastructure repository
and one isolation-zone repository
[source:tla-artifact|path:workspace/data/zzt/tla_info.yaml|ref:application_repos|observed:2026-12-28].

- All six application repositories are checked out under `workspace/` and were inspected with text search
  (source, tests, configuration, manifests, build files and workflows).
  The checkouts have no Git remote configured, so they can't be matched to the listed URLs.
- `apm9999999-zzt-infrastructure` and `apm9999999-zzt-isolation-zone` don't exist yet and were skipped
  [source:tla-artifact|path:workspace/data/zzt/evidence/inventory-repositories.md|ref:not-in-the-listing|observed:2026-12-28].
- This report rests on source and configuration in the repositories.
  No deployed configuration, directory policy export, runtime log or live directory was available.
- Nothing was built or run. A test named below exists; it was not seen to pass.
- Credential values were not recorded. Only key names, service-binding names and one bind identity name appear.

**Result:** `apm9999999-zzt-api` contains three LDAP lookups, but no controller, job or other entrypoint in its source
reaches them, and nothing in its source reads a returned attribute.
`apm9999999-zzt-facade-api` has LDAP connection settings with no reader in its source.
The other four repositories have none.

## apm9999999-zzt-api

Backend API. Checked out and inspected. LDAP lookup wiring found; use at runtime not established.

| Finding | Evidence |
| --- | --- |
| One Spring component, `DirectoryLookup`, makes every LDAP call, through JNDI. It connects only inside `search`, so creating the component opens no connection. | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryLookup.java\|ref:L21-L79\|observed:2026-12-28] |
| It is injected into `CustomAccessDecisionManager`, `UserProfileService`, `ReferenceCodeService` and `ValidationService`. | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/config/CustomAccessDecisionManager.java\|ref:L29-L32\|observed:2026-12-28] and the service files cited under `Lookup contracts` |
| Five methods wrap it: `UserProfileService.directoryProfile`, `AccessRoleService.enrich`, `CustomAccessDecisionManager.enrich`, `ReferenceCodeService.departmentMembers` and `ValidationService.isKnownUser`. The only call to any of them, in source or tests, is from `AccessRoleService.enrich` to `CustomAccessDecisionManager.enrich`. | Text search of `src`; for example `UserProfileController` calls only `findByStatus` and `create` [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/controller/UserProfileController.java\|ref:L24-L32\|observed:2026-12-28] |
| The access decision itself, `decide`, does not use the directory. | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/config/CustomAccessDecisionManager.java\|ref:L34-L45\|observed:2026-12-28] |

### Connection configuration

| Source | URL | Base DN | Bind identity | Evidence |
| --- | --- | --- | --- | --- |
| Code default | `ldap://directory.acme.example:389` | `dc=acme,dc=example` | placeholder | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryLookup.java\|ref:L24-L37\|observed:2026-12-28] |
| `local` profile | `ldaps://directory.local.acme.example:636` | same | `zzt_ldap_local` | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-local.yml\|ref:L35-L40\|observed:2026-12-28] |
| `system` profile | `ldaps://directory.system.acme.example:636` | same | `ldapUser` in `zzt-credential-service` | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-system.yml\|ref:L21-L26\|observed:2026-12-28] |
| `uat` profile | `ldaps://directory.uat.acme.example:636` | same | `ldapUser` in `zzt-credential-service` | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-uat.yml\|ref:L21-L26\|observed:2026-12-28] |
| `prod` profile | `ldaps://directory.prod.acme.example:636` | same | `ldapUser` in `zzt-credential-service` | [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap-prod.yml\|ref:L21-L26\|observed:2026-12-28] |

- The base `bootstrap.yml` has no `ldap` block.
  Without one of these profiles the code default applies, which is unencrypted LDAP.
- `ldap.password` and `ldap.encsalt` come from the keys `ldapPassword` and `ldapSalt` of the same binding
  in `system`, `uat` and `prod`.
  A password wrapped in `ENC(...)` is decrypted with Jasypt; any other value is used as is
  [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/CredentialDecryptor.java|ref:L10-L18|observed:2026-12-28].
- The code sets no authentication type, referral handling, or connect or read timeout.
- The Spring Cloud Config client is a dependency and its settings are commented out in `bootstrap.yml`,
  so effective deployed values remain unverified
  [source:repo-file|path:workspace/apm9999999-zzt-api/src/main/resources/bootstrap.yml|ref:L9-L12|observed:2026-12-28].

## apm9999999-zzt-eureka-server

Service registry. Checked out and inspected. LDAP lookup: none found in source.
Its platform libraries are available only as binary coordinates, so their internals were not inspected.

## apm9999999-zzt-facade-api

Facade API. Checked out and inspected. No lookup code was found, but use by a library is unknown.

- All four profiles set `ldap.url` (`ldaps://ldap-<profile>.acme.example:636`) and `ldap.base` (`dc=acme,dc=example`),
  with no bind identity or password
  [source:repo-file|path:workspace/apm9999999-zzt-facade-api/src/main/resources/bootstrap-prod.yml|ref:L34-L36|observed:2026-12-28].
- No Java file in the repository refers to `ldap.*`, JNDI or a directory type.
- The repository depends on `acme-appsec-pcf` 6.2.0 and `acme-appsec-client-oauth2` 1.0.1.RELEASE
  [source:repo-file|path:workspace/apm9999999-zzt-facade-api/gradlebuild/dependencies.gradle|ref:dependencies|observed:2026-12-28].
  Their source isn't available, so whether either reads `ldap.*` is unknown.
  The settings may equally be unused leftovers.

## apm9999999-zzt-restapi-client

Deployment wrapper for the external `com.acme.security:acme-restapi-client` artifact, with no application source.
Checked out and inspected. LDAP lookup: none found in source.
Its documented configuration keys include no LDAP setting
[source:repo-file|path:workspace/apm9999999-zzt-restapi-client/README.md|ref:external-client-configuration|observed:2026-12-28].
The artifact itself was not inspected.

## apm9999999-zzt-ui

Browser UI. Checked out and inspected. LDAP lookup: none found in source.
It calls widget, order, ledger, session and logout paths and has no user-search or profile call
[source:repo-file|path:workspace/apm9999999-zzt-ui/src/api/apiEndpoints.js|ref:API|observed:2026-12-28].

## apm9999999-zzt-zuul-server

Edge gateway. Checked out and inspected. LDAP lookup: none found in source.
Its platform libraries were not inspected.

## Cross-repository lookup flows

None found in source.
No repository calls an endpoint that performs a lookup, and `apm9999999-zzt-api` exposes no such endpoint.
The API and the facade name different directory hosts (`directory.<profile>` and `ldap-<profile>`)
with the same base DN. Whether these are the same directory is unknown.

## Lookup contracts

All three contracts are in `apm9999999-zzt-api`.
Filters are built in `LdapFilters`
[source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/LdapFilters.java|ref:L8-L22|observed:2026-12-28].

| Contract | Entrypoint and wrapper | Purpose | Key and subject | Filter |
| --- | --- | --- | --- | --- |
| `find-profile` | `DirectoryLookup.findProfile`, from `UserProfileService.directoryProfile` [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/UserProfileService.java\|ref:L34-L36\|observed:2026-12-28] and from `AccessRoleService.enrich` through `CustomAccessDecisionManager.enrich` [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/AccessRoleService.java\|ref:L34-L36\|observed:2026-12-28] | Directory profile. A comment on `CustomAccessDecisionManager.enrich` says "department of the caller" | Supplied `userId`, matched to `mailNickname`. The comment implies the current user, but the method takes any id and no caller shows which | `(&(objectClass=user)(mailNickname={userId}))` |
| `find-by-name-prefix` | `DirectoryLookup.findByNamePrefix`, from `ValidationService.isKnownUser` [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/ValidationService.java\|ref:L23-L25\|observed:2026-12-28] | Whether any user matches | Supplied prefix, matched to `cn` | `(&(objectClass=user)(cn={prefix}*))` |
| `find-by-department` | `DirectoryLookup.findByDepartment`, from `ReferenceCodeService.departmentMembers` [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/service/ReferenceCodeService.java\|ref:L34-L36\|observed:2026-12-28] | Members of a department | Supplied department, matched to `department` | `(&(objectClass=user)(department={department}))` |

The caller above each wrapper is unknown for all three: none exists in source.

### Behavior shared by the three contracts

Unless cited otherwise, the evidence is
[source:repo-file|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryLookup.java|ref:L51-L90|observed:2026-12-28].

| Property | Observed behavior | Test |
| --- | --- | --- |
| Base DN and scope | `ldap.base`, whole subtree | Scope only [source:repo-file\|path:workspace/apm9999999-zzt-api/src/test/java/com/acme/zzt/utils/DirectoryLookupTest.java\|ref:L9-L15\|observed:2026-12-28] |
| Attributes requested | `cn`, `sn`, `givenname`, `mail`, `telephoneNumber`, `mobile`, `memberOf`, `mailNickname`, `department` [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryAttributes.java\|ref:L5-L7\|observed:2026-12-28] | Count of nine only (same test) |
| Result limit, ordering, paging | The code sets none and sends no paging control. Any server-side limit is unknown | None |
| Authorization check | None in the lookup or its wrappers | None |
| Input handling | Escapes `\`, `*`, `(` and `)`. NUL is not escaped. No blank, length or format check | `*` only [source:repo-file\|path:workspace/apm9999999-zzt-api/src/test/java/com/acme/zzt/utils/LdapFiltersTest.java\|ref:L8-L11\|observed:2026-12-28] |
| Null input | `escape` calls a method on the value, so a null throws `NullPointerException` | None |
| Blank input | The search is still sent. An empty prefix gives `cn=*`, which matches any user that has a `cn`. The directory's answer to an empty `mailNickname` or `department` is unknown | None |
| Match | Returns a list of `DirectoryUser`, one per entry | None |
| No match | Returns an empty list; `isKnownUser` returns `false` | None |
| Multiple matches | Returns all of them, in the order received; `isKnownUser` returns `true` | None |
| Missing attribute | The key is left out, so `DirectoryUser.get` returns null [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/utils/DirectoryUser.java\|ref:L13-L15\|observed:2026-12-28] | None |
| Multi-valued attribute | Only one value is kept, from `attribute.get()`. This would affect `memberOf` | None |
| Failure | Any `NamingException`, including one raised part-way through the results, becomes `DirectoryLookupException`, and entries already read are discarded. No retry, cache or fallback | None |
| HTTP result of a failure | Unknown. `ApiExceptionHandler` doesn't handle this exception and no endpoint reaches it [source:repo-file\|path:workspace/apm9999999-zzt-api/src/main/java/com/acme/zzt/exception/ApiExceptionHandler.java\|ref:L11-L21\|observed:2026-12-28] | None |

**Parity risk:** no test runs a search or calls a wrapper method.
Service tests pass a mocked `DirectoryLookup` and exercise other methods.
Filters, result mapping, empty results and failures have no coverage.

## Consumed attribute lineage and source decisions

No returned attribute is consumed in source: `DirectoryUser.get` has no caller.
No returned value reaches a response, a UI, an authorization decision, persistence or a downstream call.
`isKnownUser` uses only whether the list is empty.

| Attribute | Requested | Used in a filter | Consumed after return | Source decision |
| --- | --- | --- | --- | --- |
| `cn` | yes | `find-by-name-prefix` | none found in source | unresolved |
| `mailNickname` | yes | `find-profile` | none found in source | unresolved |
| `department` | yes | `find-by-department` | none found in source; a comment on `enrich` states an intent to use it | unresolved |
| `sn`, `givenname`, `mail`, `telephoneNumber`, `mobile`, `memberOf` | yes | no | none found in source | unresolved |

`decisions/ldap_attributes.json` and `decisions/graph_access.json` have no answers or suggestions
[source:tla-artifact|path:workspace/data/zzt/decisions/ldap_attributes.json|ref:answers|observed:2026-12-28].
No mechanism, caller identity or permission is approved.

## Target-state comparison

No target is approved: capabilities, claims, identity crosswalk and workload identity are all `pending_decision`
[source:tla-artifact|path:workspace/data/zzt/target_state.yaml|ref:capabilities|observed:2026-12-28].
The SDD lists as an assumption, not a decision, that the
"App API can leverage Graph API for User search feature in application"
[source:sdd|path:workspace/data/zzt/evidence/zzt-sdd.md|ref:L125|observed:2026-12-28].

The mappings below are provisional. They come from the general reference `reference/ldap-graph.md`,
not from a ZZT decision.

| Observed behavior | Provisional counterpart | Gap |
| --- | --- | --- |
| Key `mailNickname` | Graph `mailNickname` | Whether Entra values match the directory's is unknown |
| Prefix search on `cn` | Graph `displayName` | Not guaranteed equal to `cn` |
| `department` filter | Graph `department` | Data parity unknown |
| `telephoneNumber` | Graph `businessPhones` | Single value becomes a collection |
| `memberOf` | `groups` claim or app roles; a Graph lookup is unsupported | No consumer found |
| Base DN limits the search | None; Graph searches the tenant | Whether the base DN excludes anyone is unknown |
| Bind account | Workload or managed identity | No identity or permission decided |

External prerequisites, none evidenced as provisioned: the calling identity and its Graph permission,
directory synchronization of the attributes above, and non-production test identities.
Connectivity to the current directory from Azure is also not evidenced.
`on_prem_access_required` is `true` in `tla_info.yaml`, without naming the directory as a reason.

## Unknowns and conflicts

1. **Are the API's lookups used?** (Blocks the discovery phase gate.)
   Source shows no entrypoint, which points to unused code.
   The SDD assumes a user search feature, and neither the UI nor the API's controllers contain one.
   `CustomAccessDecisionManager` also extends the binary-only class `AccessDecisionManagerBase`,
   so a call to `enrich` from the library can't be excluded from source, though `enrich` has no `@Override`.
   Needed: an answer from the application owner, Morgan Chen, or architect, Alex Morgan,
   and the source or documentation of the library that supplies `AccessDecisionManagerBase`.
   Bind activity for the ZZT account in the directory's logs would also help.
   If the answer is "unused", activation becomes `inactive` and the capability stays out of `current_state`.
2. **Does a library read the facade's `ldap.*` settings?** (Blocks the discovery phase gate.)
   Needed: source or documentation for `acme-appsec-pcf` 6.2.0 and `acme-appsec-client-oauth2` 1.0.1.RELEASE,
   from their owning team, or confirmation from the application owner that the settings are leftovers.
3. **Which attributes are needed?** None is consumed in source, so source raises no attribute decision.
   If the user search feature is real, the application owner must name its fields.
4. **Whose profile does `find-profile` read?** The comment says the caller's; the signature accepts any id.
   Needed: the application owner.
5. **Effective configuration.** The deployed `ldap.*` values and the bind account name in `system`, `uat` and `prod`
   are unknown. Needed: the non-secret values from the application team.
6. **Directory behavior.** Server size limit, referrals at the base DN and the bind account's read permissions
   are unknown. Needed: the directory service owner, who isn't named in the evidence.
7. **Same directory?** The API and facade host names differ. Needed: the directory service owner.

## Settled after the first run

Updated 2027-01-11 from `discovery-answers.md`.
The sections above are unchanged and show what the source alone said.

| Repository | Why the evidence block changed |
| --- | --- |
| `apm9999999-zzt-api` | Answer 1: the lookups are in use. The code that calls them is missing from the repository. |
| `apm9999999-zzt-facade-api` | Answer 2: the settings are left over. |

## Evidence block

```yaml
capability: directory_lookup
repositories:
  apm9999999-zzt-api: {applicability: present, activation: active, mechanisms: [ldap], consumers: [{file: src/main/java/com/acme/zzt/utils/DirectoryLookup.java}]}
  apm9999999-zzt-eureka-server: {applicability: absent}
  apm9999999-zzt-facade-api: {applicability: absent}
  apm9999999-zzt-restapi-client: {applicability: absent}
  apm9999999-zzt-ui: {applicability: absent}
  apm9999999-zzt-zuul-server: {applicability: absent}
```
