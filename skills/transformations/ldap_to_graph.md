---
name: ldap_to_graph
description: Replace one repository's LDAP lookups with delegated Microsoft Graph calls and token claims. Use for the ldap_to_graph task.
---

# LDAP to Microsoft Graph

Follow [contract.md](contract.md) for the inputs check, the baseline, the branch and the report.
This skill is the change in step 3, scoped to the `ldap_to_graph` readiness check:
the LDAP lookups are replaced with Microsoft Graph API calls in the mirror.
Change nothing else.

[ldap-graph.md](../../reference/ldap-graph.md) has the property mapping, query rules, credentials,
snippets and security rules. [ldap-entra-reference.md](../../reference/ldap-entra-reference.md) says
when a value comes from a token claim and when from a directory lookup.

## Delegated access only

Graph is called on behalf of the signed-in user, with the on-behalf-of flow.
The permissions are delegated: ask for no application permission and no app-only token.
A lookup with no signed-in user, such as in a batch job or at startup, is a conflict and a blocker.

## Targets

| What | Comes from |
| --- | --- |
| The lookups, their filters, consumers and failure behavior | `data/<tla>/evidence/capability-directory-lookup.md` and the code |
| Each consumed attribute's disposition and target | `answers` in `data/<tla>/decisions/ldap_attributes.json` |
| Setting names | The `contract` of `directory_lookup` in `target_state.yaml` |
| Calling identity and delegated permissions | `workload_identity` in `target_state.yaml` |

The values of an attribute's `disposition` mean:

- `approved_directory_lookup`: select the `target` property from Graph.
- `token_claim`: read the `target` claim from the validated access token.
  A token describes only the signed-in user, so a lookup for another user that needs it is a blocker.
- `not_needed`: stop requesting and mapping it.
  Code that still consumes it is a blocker.
- No answer: a blocker.

## Conflicts

A conflict is current behavior that Graph does not reproduce by itself.
List each one in the evidence summary under `Known differences`, with who checks it.
Where "What to do" below says "blocker", it also stops that lookup, as the contract's `needs_decision` describes.

The list holds every known difference, including those the decisions already accept:

- every difference the "Parity caution" column of [ldap-graph.md](../../reference/ldap-graph.md#property-mapping) names
  for an attribute or scope rule that a lookup uses (a caution the code settles, such as `$select`, is not one)
- every recorded case that no longer gives the same result, or that no test could record

Write no names, emails or other personal data to the summary or the ticket.
Test data is made up.

## Property mapping

The rules apply to every use of an attribute: returned value, search key, filter, ordering and exclusion.

| LDAP | Graph v1.0 | What to do |
| --- | --- | --- |
| `sAMAccountName` | `onPremisesSamAccountName` | Never substitute `userPrincipalName` or `mailNickname`. `eq` and `startswith` need an advanced query. Conflict: null for cloud-only users. |
| `cn` | `displayName` | Conflict when exact `cn` values or `cn` searches are consumed. With `displayName` as the decided target, carry on and leave the comparison to the application team. |
| `givenName`, `sn`, `mail` | `givenName`, `surname`, `mail` | Keep the existing default for each missing value. |
| `telephoneNumber` | `businessPhones` (collection) | Conflict. Keep the consumed outcome, for example the first entry where only one value was read. Blocker when it cannot be reproduced. |
| `mobile` | `mobilePhone` | Map it, with the existing default for a missing value. |
| `mailNickname`, `department` | same names | `$select` them: they are not returned by default. |
| Entry DN | `onPremisesDistinguishedName` | Conflict when an exclusion or scope rule depends on it: it is null for cloud-only users. Blocker for that rule. |
| Base DN / search scope | none (tenant-wide) | Conflict when the base DN restricts results: Graph can return more people. Blocker when access or authorization depends on the restriction. |
| `memberOf` | none (unsupported) | Make no Graph lookup. Use the `groups` claim or app roles, as the decision says. Blocker for a lookup of another user's groups. |

Read returned keys with the exact Graph names: existing mappers may depend on how LDAP spelled them.

## Steps

1. Read the evidence and the decisions, and find every LDAP lookup in the repository.
   No lookup means `not_needed`.
   A lookup in the code that the evidence does not describe is still replaced, and listed in the summary.
2. Before you rewrite anything, add tests of what the lookups do today, worked out from the code: filters, escaping,
   missing attributes, no match, several matches and errors.
   Run them against a test double or an in-memory directory, never a live one, and see them pass on the LDAP code.
   A seam added for the tests changes no behavior.
3. Classify each lookup and attribute with the tables above.
   Advanced-query results lag directory updates: list that as a known difference where one is used.
4. Add the on-behalf-of credential of [Credentials](../../reference/ldap-graph.md#credentials).
   The API's app registration makes the exchange, and the workload identity is its credential.
   No client secret or certificate.
   A system-assigned identity cannot be that credential: blocker.
   Choose the `azure-identity` version with [dependencies](java/dependencies.md).
5. Replace the lookups, following the [query rules](../../reference/ldap-graph.md#query-rules)
   and [security rules](../../reference/ldap-graph.md#security-rules).
   Keep what callers see: fields, defaults, no match, several matches, result limit, paging and errors.
6. Remove the LDAP code, dependencies and settings that nothing else uses.
7. Run the cases of step 2 against the Graph code, with a stubbed Graph and without real tokens.
   Keep each case's input and expected outcome; only the stub and the expected request change.
   Then run [verification](java/verification.md).
   Consent, network access and comparison with real directory data are external gates: list them on the ticket.

Done when every lookup is replaced or has a recorded blocker, the current-behavior tests passed on the LDAP code,
the same cases pass after the rewrite or the summary lists the difference,
no application permission or app-only token is asked for, every known difference is listed, the build is green,
the discovered test count is not below the baseline, and the evidence summary is written.
