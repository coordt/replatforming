---
name: replatform-capability-security
description: "Investigate identity and authorization across a TLA's application and infrastructure repositories. Use standalone for an identity evidence inventory or as part of discovery; produce cited current behavior, target-state comparison, and explicit unknowns without approving a replacement design."
---

# Identity and authorization investigation

Produce `data/<tla>/evidence/capability-security.md`.
This is evidence for discovery, not an approved security design or a change to `tla_info.yaml`.
Use `../../docs/data-current-state.md` and `docs/data-target-state.md` for the record shapes
and provisional target mappings.

Read [capability-rules.md](capability-rules.md) first:
it settles the doubtful cases and the citation format for every capability investigation.

## Inputs and scope

1. Read `data/<tla>/tla_info.yaml` for the TLA, its application repositories,
   and its infrastructure and isolation-zone repositories (`infrastructure_repos`, `isolation_zone_repo`).
   Resolve each to a local checkout; report missing checkouts.
   In standalone mode, accept an explicitly scoped repository set and label the result partial.
   Do not silently substitute similarly named mirror repositories.
2. Read existing TLA identity notes and any supplied deployment configuration, policy exports, gateway configuration,
   or owner statements.
   Cite their provenance; distinguish source defaults from effective environment values.
3. Use targeted searches across each repository, including ignored workspace checkouts
   (`rg --no-ignore-vcs` where needed),
   to follow dependency declarations into security configuration, filters, routes, callers, directory integrations,
   authorization decisions, tests, and deployment wiring.
   Inspect generated or external libraries only when source is available; otherwise record the unverified contract.
   Run LDAP lookup-contract discovery independently using `capability-directory-lookup.md`;
   this investigation records only LDAP context needed to understand identity/authentication flows
   and cross-references `capability-directory-lookup.md` evidence when available.
   Neither investigation depends on the other's output.

## Evidence to collect

For every listed repo, including infrastructure repos, record its role, checkout status, identity-relevant findings
(or `none found in source`), and what cannot be inferred.
For application flows, identify:

- Entrypoints, caller types (internal user, service, external user), authentication mechanism,
  token issuer/audience/tenant checks, gateway versus API enforcement, and principal identifier.
- Legacy libraries and their actual usages, NTAppSec/OES resources and actions, group/role/scope mapping,
  request- or method-level checks, bypass switches such as `coarseAccessOnly`,
  and profile-specific effective values when evidenced.
- LDAP integration wiring only where it affects identity flows
  (for example bind/config references, principal or calling identity, and service dependencies);
  detailed lookups, requested versus consumed attributes,
  and lookup behavior belong to the independent directory lookup investigation.
- Identity-provider dependencies, HTTP-validation filters and their distinct controls, configuration/secret references
  (never secret values), and service-to-service credentials.
- Tests demonstrating allow/deny and bypass behavior, including missing parity coverage.
  Distinguish an observed test from proof of live policy behavior.

NTAppSec and OES often don't appear under those names.
Search for:

- NTAppSec: artifacts with `appsec` in their name, `com.<organization>.security.*` packages,
  and `appsec_framework_config.properties`.
- OES: `AuthorizationClient` and the classes that implement it, the `authorization.url` setting,
  and the `oesResourceUrlMap` or `authorizationResourceMap` property, whose values are paths like `<tla>/services/...`.

An `oes.` prefix alone isn't evidence: an application may use it for its own settings.

For every documented NTAppSec capability, treat the documentation as an application-specific candidate inventory,
not evidence that the application uses the capability.
Evaluate each applicable repository and flow and record separate states for applicability
(`present`, `absent`, `unknown`),
activation (`active`, `inactive`, `unknown`), and requirement (`required`, `not-required`, `unknown`).
Cite the evidence source for each state.
A documented capability that is not confirmed remains `unknown`, not `absent`; missing effective settings,
policy exports, library contracts, or owner decisions must name the missing artifact or owner.

The candidate inventory must cover:

- Token authentication and caller identity, including opaque/reference and JWT flows.
- Transport security and client certificates, including mutual TLS where evidenced.
- Service-to-service authentication, batch clients, and user/security-context propagation.
- Principal attributes, user context, and emulation behavior.
- OES/NES URL/resource checks, method resource/action checks, calling-service access, user-level or GUI checks,
  exclusions, bypasses, and profile-specific behavior.
  A client-side role check isn't `security`: see [rule 4](capability-rules.md#doubtful-cases).
- Policy caching and fallback behavior, including Redis or resilience integrations.
- Browser/session protections: CSRF, Origin/Referer checks, SPA XSRF cookies and headers, CSP,
  and security response headers.
- HTTP request/response validation, including input fields, cookies, redirects, and response behavior.
- Application-level input/output protections described alongside NTAppSec, including JSON/XML validation,
  XXE prevention, and output encoding.

Keep authentication and identity propagation distinct from authorization policy and from separate HTTP
or application-data controls.
Preserve OES transformation ownership;
record dependencies and prerequisites across transformations instead of merging ownership.
Ping and OES are legacy mechanisms to detect, never targets:
the migration replaces Ping with Entra ID and OES with App Roles.
Record each rule's `caller_type` (`internal_user`, `service`, or `external_user`); it says who calls,
not how they will authenticate.
Ping usage shows up as:

- PingFederate or PingAccess libraries and their configuration.
- Issuer, token, or introspection URLs on Ping hosts.
- Ping client IDs or client secrets in application properties or environment configuration.

Record any other suspected Ping usage as `unknown` and name the missing artifact.
Track certificate issuance, directory setup, Redis/service provisioning,
and test identities as external prerequisites where relevant.
Evidence of a prerequisite is not evidence that this application repository provisions it.

Group endpoints only if they share the same evidenced rule.
Keep source, configuration, and live behavior separate.
For every unknown or conflict, name the specific missing artifact or owner;
conflicting evidence remains visible on rerun.

In the evidence block, the mechanisms are `ntappsec`, `oes`, `ping`, `token_auth`
(callers prove who they are with a token) and `mtls` (client certificates).

## Write the report

Use the following sections in the TLA report: `Scope and provenance`, one `## <repository>` section per listed repo,
`Cross-repository flows and dependencies`, `Target-state comparison`, `Unknowns and conflicts`.

### Keep findings concise

- Start each repository section with a one- or two-sentence summary of its role, checkout status,
  and identity/authentication result.
  Say `none found in source` when appropriate; do not expand that into a speculative inventory.
- Use a compact table for material findings, with only the columns needed to understand the behavior and evidence.
  A useful default is `Flow / caller`, `Observed behavior`, `Configuration or environment`, `Evidence`,
  and `Tests / gaps`.
- Include only findings that affect identity, authorization, secrets, or the target-state comparison.
  Group routes or endpoints only when the same evidenced rule applies.
  List resource/action mappings when they are present and material; do not reproduce every route or configuration value.
- Summarize repeated patterns once and point to the owning repository or artifact.
  Keep source defaults, effective deployed configuration, and live behavior distinct; never infer one from another.
- Prefer short factual statements and a brief result note over narrated search steps, long file-by-file descriptions,
  or repeated explanations.
  Expand only to explain an exception, conflict, security-relevant nuance, or decision that would otherwise be unclear.
- Cite each distinct finding at its first useful mention.
  Reuse a short section/table reference elsewhere instead of restating the same evidence and citation.
  Keep citations specific enough to verify the finding.
- Preserve meaningful negative findings and unknowns, but state them once in the most relevant section.
  Name the missing artifact or responsible owner;
  avoid repeating the same open question under multiple repositories and again in the summary.

For every listed repository, including infrastructure and isolation-zone repositories, account for its role,
checkout status, identity-relevant findings (or `none found in source`), and limits on what source can establish.
Cover applicable caller/flow, authentication and enforcement points, resources/actions,
identity-related configuration/secret references, and tests or parity gaps.
Do not force non-applicable fields into a row.
Include detailed route-to-entitlement mappings only where evidenced and useful;
detailed LDAP lookup contracts and attribute lineage belong in `capability-directory-lookup.md` evidence.

In `Cross-repository flows and dependencies`,
summarize only the connections that change the understanding of an identity flow
(for example UI to gateway to API, service-token propagation, shared directory use, or external-library boundaries).
Do not repeat repository findings already stated.

In `Target-state comparison`, use a compact table or grouped bullets to cover:

- Entra JWT issuer and environment audience in the API; tenant, calling-app, and audience checks at APIM.
- `roles` to `ROLE_`, delegated scopes, and stable object ID mapping.
- OES resource/action and bypass parity; HTTP-validation controls; relevant test gaps;
  and LDAP identity dependencies that affect this investigation's flows.
  Refer to `capability-directory-lookup.md` evidence for detailed LDAP attribute needs.
- For each applicable behavior, the behavior to preserve, provisional target replacement, and specific missing evidence.
  Mark target mappings as provisional, not approved design.

Summarize each control once.
Combine controls where the same evidence and gap apply; retain separate rows when enforcement or ownership differs.
For each active capability, identify the approved replacement owner, required behavior,
and prerequisite when approved planning evidence provides them;
otherwise record the specific gap without choosing a target.
Do not produce an implementation backlog or modify the canonical model.

- List the inventory existing resources, actions, and effective configuration.
  Include information such as `Flow / caller`, `Legacy enforcement`, `resource/action`, `Configuration / environment`,
  `Evidence`, `Tests and gaps`, and `Notes` as necessary.
- Detailed mapping of routes to OES entitlements
- LDAP lookups or other information that would be required to be on the JWT
  or require additional calls to gather user information.

In the target-state comparison, account for:

- Entra JWT issuer and environment audience in the API
- tenant, calling-app and audience checks at APIM
- `roles` to `ROLE_`, delegated scopes and stable object ID
- OES policy and bypass parity
- LDAP attribute needs
- HTTP-validation controls
- test gaps

For each applicable legacy behavior provide the:

- behavior to preserve
- a provisional target replacement
- missing evidence that would assist in the migration

Do not produce an implementation backlog or modify the canonical model.

Cite findings in the format in [citations.md](citations.md).
Cite non-secret references to sensitive configuration without quoting credential values, tokens, or personal data.
Mark proposed schema fields in narrative only until approved.

Do not remove or recommend removing NTAppSec dependencies or configuration based on unknown behavior.
Record missing non-production allow/deny or control-parity tests as a risk;
do not propose running both authorization systems in production.
Keep post-merge/deployment validation separate from repository evidence and transformation acceptance.

On rerun, refresh affected repo findings and citations, preserve unrelated findings,
and flag unresolved conflicts rather than overwriting either side.
The investigation is complete when every in-scope repo and target-state control is accounted for,
even when effective policies remain unknown.

## Evidence block

End the report with this fenced YAML block.
It alone governs whether the capability is listed in `current_state` (`../../docs/flow-discovery.md`);
the authorization records may also read the report body.
List every in-scope repository.
`applicability` is `present`, `absent` or `unknown`.
A `present` entry has `activation`: `active`, `inactive` or `unknown`.
A `present` and `active` entry lists its `mechanisms`,
each from the `detects` of `security` in `reference/capabilities.yaml`, and at least one consumer `file`.
Any `unknown` fails the discovery phase gate (`docs/data-phase-gate.md`),
so name the missing artifact or owner under `Unknowns and conflicts`.
A mechanism not in `detects` is a catalog change first (`docs/adding-a-capability.md`).

```yaml
capability: security
repositories:
  repo-a: {applicability: present, activation: active, mechanisms: [ntappsec], consumers: [{file: src/main/java/example/Example.java}]}
  repo-b: {applicability: absent}
```
