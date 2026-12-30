# ZZT data store assessment

**Synthetic.** ZZT is a made-up application, so nobody could read its databases.
The table names, keys and native queries are real, from
[`capability-data-access.md`](../../2-discovery/evidence/capability-data-access.md).
The counts, sizes and findings about the data are made up.

Done by Database Services between 2027-01-29 and 2027-02-04, for ticket 45.
Production was read from its standby copy.

The three stores have the same schema, so `zzt-oracle-prod` is described in full
and the other two only where they differ.

## zzt-oracle-prod

### Schema owner

Two repositories in this TLA own the schema `ZZTDBO`:

| Repository | Owns |
| --- | --- |
| `apm9999999-zzt-api` | The 20 tables named `ZZT_*` and their 20 sequences |
| `apm9999999-zzt-facade-api` | The other 13 tables. It has no sequences, because its entities are given their IDs. |

Neither Liquibase nor Flyway manages the schema today.
The table definitions in the repositories are for a test database and don't match production.

### Objects

Source: `ALL_OBJECTS`, `ALL_CONSTRAINTS` and `ALL_INDEXES`, filtered to `ZZTDBO`.

| Object | Count |
| --- | --- |
| Tables | 33 |
| Primary keys, each with its index | 33 |
| Other indexes | 9 |
| Sequences | 20 |
| Foreign keys, views, synonyms, triggers, partitions, materialized views, database links | 0 |

The application logs in as one user, which can read and write every table.

### Dependencies

No object depends on another, except each index on its table.
Create the tables first, then load them, then create the nine other indexes and set the sequences.

One writer is outside the application: a Kafka Connect sink writes to `ZZT_WIDGET`.
It has to stop whenever writes are frozen.

### Code in the database

None.
`ALL_SOURCE` and `ALL_SCHEDULER_JOBS` have no rows for the schema.

### What PostgreSQL does differently

| Construct | Where | Treatment |
| --- | --- | --- |
| `NVL`, `DECODE`, `SYSDATE`, `ADD_MONTHS`, `LAST_DAY`, `MONTHS_BETWEEN`, `TRUNC` on dates | The repositories' native queries | Converted by `database_engine_change` |
| `DUAL` and `SEQ.NEXTVAL` | `nextBatchId`, `findDatabaseTime` | Converted by `database_engine_change` |
| `ROWNUM` | One query that is commented out | None needed |
| `DATE` holds a time | `CREATED_ON` in every table | Becomes `timestamp(0)`. See [Exceptions](#exceptions). |
| The empty string is null | `NAME` and `STATUS` in every table | Oracle has already stored every empty string as null. They load as null. |
| PL/SQL packages, `CONNECT BY`, database links, materialized views | Not used | None needed |

### The data

Source: a profiling query per column, run on 2027-02-02.

| Column | Finding |
| --- | --- |
| `ID` | No nulls. The highest value is 48,211,907, in `ZZT_AUDIT_EVENT`. |
| `NAME` | Longest value 187 characters. All valid in UTF-8. |
| `STATUS` | Null in 1,204 rows of `ZZT_NOTIFICATION`, and in no other table. |
| `CREATED_ON` | From 2014-03-03. Midnight in every table except `ZZT_WIDGET`. |

The store is 50 GB, and `ZZT_AUDIT_EVENT` is 38 GB of it.
There are no large objects.

### Data types

| Oracle | PostgreSQL | Conversion |
| --- | --- | --- |
| `NUMBER(19)` | `bigint` | None |
| `VARCHAR2(n)` | `varchar(n)` | None |
| `DATE` | `timestamp(0)` | None. The time is kept. |

### Exceptions

| Columns | Why | Treatment |
| --- | --- | --- |
| `ZZT_WIDGET.CREATED_ON` | The Kafka Connect sink writes a time of day. PostgreSQL's `date` would drop it. | `timestamp(0)` for `CREATED_ON` in every table. Agreed with Morgan Chen, 2027-02-04. |

### Reconciliation rules

Every threshold is an exact match.
Writes are frozen while the data is copied, so nothing can explain a difference.

| Rule | Check | Threshold |
| --- | --- | --- |
| R1 | Number of tables, indexes, primary keys and sequences | Exact match |
| R2 | Row count of each table | Exact match |
| R3 | Lowest and highest `ID` and `CREATED_ON` of each table | Exact match |
| R4 | A checksum of each table, over its rows in `ID` order | Exact match |
| R5 | Rows for each `STATUS` in each table, with null counted separately | Exact match |
| R6 | The next value of each sequence is above the highest `ID` in its table | Every sequence |

There are no foreign keys, so there is no referential integrity to check.

**Accepted by:** Morgan Chen, in every environment.

### Is conversion required?

Yes.
The engine changes from Oracle to PostgreSQL, so both repositories need `data_store_schema`.

## zzt-oracle-uat

The same objects, owners, types, exceptions, reconciliation rules and accepter as `zzt-oracle-prod`.
Conversion is required, for the same reason.

- The data is a masked copy of production from 2026-11, at 46 GB.
- `STATUS` is null in 1,131 rows of `ZZT_NOTIFICATION`.

## zzt-oracle-system

The same objects, owners, types, exceptions, reconciliation rules and accepter as `zzt-oracle-prod`.
Conversion is required, for the same reason.

- The data is a masked sample, at 2 GB.
- `STATUS` is null in 58 rows of `ZZT_NOTIFICATION`.
- Nothing writes to `ZZT_WIDGET` from outside the application.
