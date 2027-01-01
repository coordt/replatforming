# database_engine_change: apm9999999-zzt-facade-api

outcome: needs_review

**Synthetic.** Nothing was run.
The queries are real, from
[`capability-data-access.md`](../../../2-discovery/evidence/capability-data-access.md).

Ticket 50. Branch `appmod/database_engine_change`, last commit `2d95be8`.

## Build and tests

| | Tests | Command | JDK |
| --- | --- | --- | --- |
| Baseline | 27 passed | `./gradlew clean build` | 21 |
| With the change | 31 passed | `./gradlew clean build` | 21 |

Each of the four new tests runs one native query on PostgreSQL 17, in a container.
Before this, no test ran any of them.

## Result

The driver, the dialect and the connection settings are for PostgreSQL.
The database connection now comes from the pool the settings always described.

| Oracle | PostgreSQL | Queries |
| --- | --- | --- |
| `DECODE` | `CASE` | `findOrderStatusLabel` |
| `SYSDATE` from `DUAL` | `LOCALTIMESTAMP` | `findDatabaseTime` |
| Nothing to convert | | `findWidgetCreatedDate`, `findRecentEvents` |

## Versions

| Dependency | Version | Source | Accessed |
| --- | --- | --- | --- |
| `org.postgresql:postgresql` | 42.7.7 | <https://central.sonatype.com/artifact/org.postgresql/postgresql> | 2027-02-16 |

## Compatibility flags

None.

## Blockers

None.
