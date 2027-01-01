# database_engine_change: apm9999999-zzt-api

outcome: needs_review

**Synthetic.** Nothing was run.
The queries are real, from
[`capability-data-access.md`](../../../2-discovery/evidence/capability-data-access.md).

Ticket 49. Branch `appmod/database_engine_change`, last commit `c48a71d`.

## Build and tests

| | Tests | Command | JDK |
| --- | --- | --- | --- |
| Baseline | 96 passed | `./gradlew clean build` | 21 |
| With the change | 110 passed | `./gradlew clean build` | 21 |

Each of the 14 new tests runs one native query on PostgreSQL 17, in a container.
Before this, no test ran any of them.

## Result

The driver, the dialect and the connection settings are for PostgreSQL.
The database connection now comes from the pool the settings always described.

| Oracle | PostgreSQL | Queries |
| --- | --- | --- |
| `NVL` | `COALESCE` | `findActive`, `findDue`, `findTopPending` |
| `SYSDATE`, `TRUNC` on dates | `LOCALTIMESTAMP`, `date_trunc` | `findCreatedToday`, `findDue`, `findExpired`, `findRecentQuarter`, `findOlderThanMonths` |
| `ADD_MONTHS`, `LAST_DAY`, `MONTHS_BETWEEN` | Interval arithmetic and `age` | `findExpired`, `findMonthEnd`, `findRecentQuarter`, `findOlderThanMonths` |
| `SEQ.NEXTVAL` from `DUAL` | `nextval` | `nextBatchId` |
| Nothing to convert | | `findForDay`, `findReportMonths`, `findSince`, `findLatest`, `findStalled` |

The tests for the three `NVL` queries cover a status with a value and a status that is null.

## Versions

| Dependency | Version | Source | Accessed |
| --- | --- | --- | --- |
| `org.postgresql:postgresql` | 42.7.7 | <https://central.sonatype.com/artifact/org.postgresql/postgresql> | 2027-02-17 |

## Compatibility flags

None.

## Blockers

None.
