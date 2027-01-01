# ldap_to_graph: apm9999999-zzt-api

outcome: needs_review

**Synthetic.** Nothing was run.
The behavior of the lookups is real, from
[`capability-directory-lookup.md`](../../../2-discovery/evidence/capability-directory-lookup.md).

Ticket 108. Branch `appmod/ldap_to_graph`, last commit `5e1c9a4`.

## Build and tests

| | Tests | Command | JDK |
| --- | --- | --- | --- |
| Baseline | 78 passed | `./gradlew clean build` | 17 |
| With the change | 90 passed | `./gradlew clean build` | 17 |

The 12 new tests were added first and passed against the LDAP code.
The same cases pass against the Microsoft Graph code.

## What the new tests record

| Behavior today | Tests |
| --- | --- |
| The filter each of the three lookups sends | 3 |
| Escaping of `\`, `*`, `(` and `)` | 1 |
| No match returns an empty list | 1 |
| Several matches are all returned | 1 |
| A missing attribute is null | 1 |
| Only one value of an attribute with several is kept | 1 |
| A failed search raises an error, also when it fails part-way | 2 |
| A blank search value is still sent | 1 |
| A null search value raises an error | 1 |

## Result

| Lookup | Searches by | Returns |
| --- | --- | --- |
| `find-profile` | `mailNickname` | `displayName`, `mail`, `department` |
| `find-by-name-prefix` | The start of `displayName` | Whether anyone matches |
| `find-by-department` | `department` | `displayName`, `mail`, `department` |

The API exchanges the signed-in user's token for a Graph token, using its workload identity.
The settings `graph_host`, `authority` and `scope` come from `target_state.yaml`.
The LDAP code and its five settings are gone.

## Known differences

| Difference | Who checks it |
| --- | --- |
| `cn` and `displayName` aren't guaranteed to be equal, so a name or a match by name can differ. | Application team, in UAT |
| LDAP searched below one base DN. Graph searches the whole tenant, so it can return more people. | Application team, in UAT |
| Graph returns results in pages. The code follows every page, as LDAP returned every entry. | Covered by the tests |
| The six attributes nobody uses are no longer requested. | None needed |

## Versions

| Dependency | Version | Source | Accessed |
| --- | --- | --- | --- |
| `com.azure:azure-identity` | 1.15.0 | <https://central.sonatype.com/artifact/com.azure/azure-identity> | 2027-02-10 |

## Compatibility flags

None.

## Blockers

None.

## Pending outside the repository

- Administrator consent for `User.Read.All`: tickets 57, 58 and 59.
- Network access to Microsoft Graph: tickets 60, 61 and 62.
