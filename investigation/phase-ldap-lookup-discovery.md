---
name: replatform-ldap-lookup-investigation
description: "Investigate LDAP lookup contracts and consumed attributes across a TLA's application repositories, producing a separate evidence report without approving target behavior."
---

# LDAP lookup investigation

Produce `data/<tla>/evidence/ldap-lookup-findings.md`. This is a required evidence artifact for downstream discovery, not an approved LDAP replacement design and not a change to `tla_info.yaml`. This phase is independent of `phase-identity-auth-discovery.md` and may run in parallel with it. It owns detailed LDAP lookup contracts and attribute lineage; Phase 5 retains only LDAP context needed to understand identity and authorization flows.

## Inputs and scope

1. Read `data/<tla>/tla_info.yaml` for the TLA and its application repositories, and the `infrastructure.repositories` item in `data/<tla>/decisions/infrastructure.json` for the infrastructure and isolation-zone repositories. Skip a `create` value, which has no repository yet. Resolve each to a local checkout and report missing checkouts. Do not silently substitute similarly named mirror repositories.
2. Investigate every in-scope application repository for LDAP lookup wiring. Inspect infrastructure and isolation-zone repositories for relevant directory setup, connectivity, identity, or provisioning evidence, but do not force them into application lookup rows.
3. Use existing configuration findings, identity notes, deployment artifacts, policy exports, tests, and owner statements as evidence where available. Cite provenance and keep source wiring, configuration defaults, effective environment values, tests, deployment/platform evidence, and live behavior distinct.
4. Inspect only non-secret configuration references. Never inspect or record credentials, tokens, personal data, or sensitive identifier values.

## Evidence to collect

For each application repository, record its role, checkout status, whether LDAP lookup wiring was found, and limits on what source can establish. Use `none found in source` only when the repository was inspected and no lookup was found; use `unknown` when evidence or checkout is insufficient. Preserve conflicting evidence and identify the missing artifact or owner needed to resolve it.

Record each distinct lookup contract. Group lookups only when their evidenced behavior is the same. For every lookup, capture when established by code, tests, configuration, or deployment evidence:

- Entrypoint, caller, purpose, lookup-key source, and whether the lookup targets the current user or a supplied user.
- Base DN, filter, search scope, requested attributes, bind-identity/configuration reference, result limit, ordering, and paging behavior. Record unavailable properties as unknown rather than inferring them.
- Returned fields and their consumers, including response/UI mapping, business rules, authorization, persistence, and downstream callers. Distinguish attributes requested from attributes actually consumed.
- Existing behavior for blank input, no match, multiple matches, missing attributes, filtering/exclusions, paging, and lookup failures. Cite source and tests; mark behavior not established by code or tests as unknown.
- Input validation or escaping for user-supplied filter values and the exact behavior evidenced by source/tests. Do not prescribe replacement behavior.

For each consumed attribute, record the approved plan's source decision only when the plan or owner decision is available: `token-claim`, `approved-directory-lookup`, `not-needed`, or unresolved. If unresolved is represented in canonical discovery data, retain the schema value `tbd`; “unresolved” is report wording, not a new enum. For an approved directory lookup, record the approved mechanism, caller identity, and permissions when evidenced. Do not treat an investigator suggestion or provisional target mapping as approval.

## Write the report

Use these sections: `Scope and provenance`, one `## <repository>` section per listed repository, `Cross-repository lookup flows`, `Lookup contracts`, `Consumed attribute lineage and source decisions`, `Target-state comparison`, `Unknowns and conflicts`, and `Downstream field resolution checklist`.

- Use compact tables for lookup contracts and attribute lineage. Cite each distinct finding at its first useful mention using the normalized citation format in the investigation skill. Escape citation pipe characters as `\|` inside table cells.
- Keep observed behavior separate from provisional target mappings and approved substitutions. Use approved discovery/planning inputs for targets; investigation records evidence and gaps and does not prescribe new application behavior.
- Do not infer empty-result, missing-attribute, paging, retry, caching, or failure semantics where the application does not establish them.
- Track directory setup, service provisioning, caller identity, permissions, and test identities as external prerequisites where relevant. Report their evidence/status without implying that provisioning is an application-repository change.
- Record tests and missing parity coverage as evidence and risk. Keep post-merge/deployment validation separate from the repository transformation contract.
- Include checklist rows for the currently mapped LDAP evidence fields when applicable: `identity_authorization.user_identity.lookups[].operation`, `identity_authorization.user_identity.lookups[].input_handling`, and `identity_authorization.user_identity.attribute_sources[].used_for_authorization`. Do not create a new discovery field or treat target `attribute_sources[].target_source` as source-derived evidence. If no LDAP lookup fields apply, state that explicitly rather than forcing a controlled value.
- Always include the checklist section as a Markdown table with the shared investigation columns: `Field`, `Suggested value`, `Evidence summary`, `Primary source`, and `Next step if unresolved`. Include rows only for applicable mapped fields; when none apply, state that explicitly and leave the table without field rows.

On rerun, refresh affected repository findings and citations, preserve unrelated findings, and flag unresolved conflicts rather than overwriting either side. The phase is complete when every in-scope application repository has findings, `none found in source`, or a named unknown, and relevant infrastructure evidence and target-state controls are accounted for. A missing approved target decision remains an explicit open item.
