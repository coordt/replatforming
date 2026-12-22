# Assess the data stores that move

Record what the schema, pipeline and move work needs to know about every data store that moves.
This task only reads the data stores; it changes nothing in them.

It comes from the `data_store_assessment` readiness check.
There is one assessment per TLA, and it covers every store in `target_state.data_storage` with `disposition: migrate`,
in every environment.
Kept stores are not assessed.

## Before you start

You need:

- read access to each store's catalog or system views, and to its data for profiling;
- the ticket's `infrastructure` slices, which give each store's `target_service`,
  `target_engine_version` and `migration_approach`;
- the TLA's `current_state.yaml`, whose `data_storage` records give the current engine, hosting,
  schema migration tool and the repositories that use each store;
- the investigations already in `data/<tla>/evidence/`, especially the data access and schema migration ones.

Profile a copy or a read replica where there is one.
If you must profile a production store, agree the time with its owner first.

## Where to record it

Write `data/<tla>/evidence/data-store-assessment.md`, with one section per store, named as in `data_storage`.
Within a section, say what differs between environments.
Cite the query or script behind each finding, so someone else can repeat it.
Record counts, ranges and patterns, never sample rows, credentials or personal data.

## Steps

For each store:

1. **Name the schema's owner.**
   Say which repository owns the schema, and whether Liquibase or Flyway already manages it there.
   If another team or a repository outside this TLA owns it, name that owner.
   `data_store_schema` does no work in a repository that owns no moving store's schema.
2. **Inventory the objects.**
   Extract the DDL and metadata: tables, views, indexes, constraints, partitions, sequences, synonyms, triggers, grants,
   users and roles.
   Record the count of each object type per schema.
   The move compares the target against these counts.
3. **Map the dependencies.**
   List which objects depend on which, including links to other databases, and the order to create them in.
4. **Find the code in the database.**
   List stored procedures, functions, packages, dynamic SQL and scheduler jobs.
   For each, say whether it is still used and whether it is converted, replaced or dropped.
5. **Find what the target doesn't support.**
   List every engine-specific construct the target service and version lacks, or treats differently.
   For Oracle, check at least PL/SQL packages, `ROWNUM` and `CONNECT BY`, `DUAL`, database links, materialized views,
   `DATE` holding a time, and the empty string being null.
   If the engine doesn't change, check the version differences and say so.
6. **Profile the data.**
   For each column that is converted or constrained, record nulls, distinct values, ranges, precision and scale,
   invalid values and character set problems.
   Record the number and largest size of large objects.
7. **Map the data types.**
   Give the source type, target type and conversion for every type in use.
   List each exception with the columns it affects and what happens to their values.
8. **Set the reconciliation rules.**
   Name the checks that prove the data arrived: object counts, row counts, aggregates, checksums,
   referential integrity and business rules.
   Give each an acceptance threshold, and name the person who accepts the result.
   A threshold other than an exact match needs a reason.
9. **Say whether conversion is required.**
   State it plainly, with the reason: `data_store_schema` depends on it.

Don't change a decision here.
If a finding contradicts `target_service`, `target_engine_version` or `migration_approach`,
raise it on the ticket so the `data_storage` decision is corrected first.

## Done when

- The file has a completed section for every store with `disposition: migrate`.
- Each section names the schema's owner and says whether conversion is required.
- Every exception has an agreed treatment, and every reconciliation rule has a threshold and an accepter.
- The file is committed and linked from the ticket.
