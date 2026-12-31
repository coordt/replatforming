---
name: replatform-capability-directory-lookup
description: "Investigate LDAP lookup contracts and consumed attributes across a TLA's application repositories, producing a separate evidence report without approving target behavior."
---

# LDAP lookup investigation

Produce `data/<tla>/evidence/capability-directory-lookup.md`.
This is a required evidence artifact for downstream discovery,
not an approved LDAP replacement design and not a change to `tla_info.yaml`.
This investigation is independent of `capability-security.md` and may run in parallel with it.
It owns detailed LDAP lookup contracts and attribute lineage;
the `security` capability investigation retains only LDAP context needed to understand identity and authorization flows.

Read [capability-rules.md](capability-rules.md) first:
it settles the doubtful cases and the citation format for every capability investigation.

## Inputs and scope

1. Read `data/<tla>/tla_info.yaml` for the TLA, its application repositories,
   and its infrastructure and isolation-zone repositories (`infrastructure_repos`, `isolation_zone_repo`).
   Resolve each to a local checkout and report missing checkouts.
   Do not silently substitute similarly named mirror repositories.
2. Investigate every in-scope application repository for LDAP lookup wiring.
   Inspect infrastructure and isolation-zone repositories for relevant directory setup, connectivity, identity,
   or provisioning evidence, but do not force them into application lookup rows.
3. Use existing configuration findings, identity notes, deployment artifacts, policy exports, tests,
   and owner statements as evidence where available.
   Cite provenance and keep source wiring, configuration defaults, effective environment values, tests,
   deployment/platform evidence, and live behavior distinct.
4. Inspect only non-secret configuration references.
   Never inspect or record credentials, tokens, personal data, or sensitive identifier values.

## Evidence to collect

For each application repository, record its role, checkout status, whether LDAP lookup wiring was found,
and limits on what source can establish.
Use `none found in source` only when the repository was inspected and no lookup was found;
use `unknown` when evidence or checkout is insufficient.
Preserve conflicting evidence and identify the missing artifact or owner needed to resolve it.

Record each distinct lookup contract.
Group lookups only when their evidenced behavior is the same.
For every lookup, capture when established by code, tests, configuration, or deployment evidence:

- Entrypoint, caller, purpose, lookup-key source, and whether the lookup targets the current user or a supplied user.
- Base DN, filter, search scope, requested attributes, bind-identity/configuration reference, result limit
  (`result_limit`), whether the code reads past the first page (`reads_past_first_page`), ordering, and paging behavior.
  Record unavailable properties as unknown rather than inferring them.
- Returned fields and their consumers, including response/UI mapping, business rules, authorization, persistence,
  and downstream callers.
  Distinguish attributes requested from attributes actually consumed.
- Existing behavior for blank input, no match, multiple matches, a truncated result set (`truncated`),
  missing attributes, filtering/exclusions, paging, and lookup failures.
  Cite source and tests; mark behavior not established by code or tests as unknown.
- Input validation or escaping for user-supplied filter values and the exact behavior evidenced by source/tests.
  Do not prescribe replacement behavior.

For each consumed attribute, record the approved plan's source decision only when the plan
or owner decision is available: `token_claim`, `approved_directory_lookup`, `not_needed`, or unresolved.
Unresolved is report wording only: leave the disposition absent,
because the `ldap_attributes` decision has no `tbd` value.
For an approved directory lookup, record the approved mechanism, caller identity, and permissions when evidenced.
Do not treat an investigator suggestion or provisional target mapping as approval.

In the evidence block, the mechanism is `ldap`.

## Write the report

Use these sections: `Scope and provenance`, one `## <repository>` section per listed repository,
`Cross-repository lookup flows`, `Lookup contracts`, `Consumed attribute lineage and source decisions`,
`Target-state comparison`, `Unknowns and conflicts`.

- Use compact tables for lookup contracts and attribute lineage.
  Cite each distinct finding at its first useful mention in the format in [citations.md](citations.md).
- Keep observed behavior separate from provisional target mappings and approved substitutions.
  Use approved discovery/planning inputs for targets;
  investigation records evidence and gaps and does not prescribe new application behavior.
- Do not infer empty-result, missing-attribute, paging, retry, caching,
  or failure semantics where the application does not establish them.
- Track directory setup, service provisioning, caller identity, permissions,
  and test identities as external prerequisites where relevant.
  Report their evidence/status without implying that provisioning is an application-repository change.
- Record tests and missing parity coverage as evidence and risk.
  Keep post-merge/deployment validation separate from the repository transformation contract.

On rerun, refresh affected repository findings and citations, preserve unrelated findings,
and flag unresolved conflicts rather than overwriting either side.
The investigation is complete when every in-scope application repository has findings, `none found in source`,
or a named unknown, and relevant infrastructure evidence and target-state controls are accounted for.
A missing approved target decision remains an explicit open item.

## Evidence block

End the report with this fenced YAML block.
It alone governs whether the capability is listed in `current_state` (`../../docs/flow-discovery.md`);
the LDAP lookup records may also read the report body.
List every in-scope repository.
`applicability` is `present`, `absent` or `unknown`.
A `present` entry has `activation`: `active`, `inactive` or `unknown`.
A `present` and `active` entry lists its `mechanisms`,
each from the `detects` of `directory_lookup` in `reference/capabilities.yaml`, and at least one consumer `file`.
Any `unknown` fails the discovery phase gate (`docs/data-phase-gate.md`),
so name the missing artifact or owner under `Unknowns and conflicts`.
A mechanism not in `detects` is a catalog change first (`docs/adding-a-capability.md`).

```yaml
capability: directory_lookup
repositories:
  repo-a: {applicability: present, activation: active, mechanisms: [ldap], consumers: [{file: src/main/java/example/Example.java}]}
  repo-b: {applicability: absent}
```
