# data_store_schema: apm9999999-zzt-facade-api

outcome: needs_review

**Synthetic.** Nothing was run.

Ticket 48. Branch `appmod/data_store_schema`, last commit `91f6e0c`.

## Build and tests

| | Tests | Command | JDK |
| --- | --- | --- | --- |
| Baseline | 25 passed | `./gradlew clean build` | 21 |
| With the change | 27 passed | `./gradlew clean build` | 21 |

The two new tests create the schema in an empty PostgreSQL 17 container, and compare it with the assessment's counts.

## Result

Liquibase changesets for the 13 tables this repository owns, with their primary keys and indexes.
It has no sequences.
Types follow the assessment: `bigint`, `varchar(n)`, and `timestamp(0)` for every `CREATED_ON`.

The other 20 tables belong to `apm9999999-zzt-api`, on ticket 47.

## Versions

| Dependency | Version | Source | Accessed |
| --- | --- | --- | --- |
| `org.liquibase:liquibase-core` | 4.29.2 | <https://central.sonatype.com/artifact/org.liquibase/liquibase-core> | 2027-02-16 |
| `org.testcontainers:postgresql` | 1.20.4 | <https://central.sonatype.com/artifact/org.testcontainers/postgresql> | 2027-02-16 |

## Compatibility flags

None.

## Blockers

None.
