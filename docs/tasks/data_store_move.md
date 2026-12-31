# Move the data stores

Create the target schema in one environment, load its data and prove that it all arrived.

It comes from the `data_store_move` readiness check.
There is one ticket per environment, and it covers every store that migrates there.
An environment where none does is `not_needed`.
Environments go in order, so each one repeats a method the previous one proved.

## Before you start

You need:

- after the first environment, the previous environment validated, as the plan orders it;
- the assessment, `data/<tla>/evidence/data-store-assessment.md`, for the type mapping,
  exceptions and reconciliation rules;
- the schema changesets from each repository that owns a schema, and the pipelines in the infrastructure repository;
- each target store's endpoint, `deployed_endpoint` in the ticket's `provisioned` slice;
- a source login that can read everything being moved, and a target login that can create and load it.
  Keep credentials in Key Vault, never on the ticket.

Each environment moves its own store.
Never load one environment's data into another.
Non-production stores are already masked, so there is no masking step.

The application may already be deployed, because deployment doesn't wait for the data.
Before you load, confirm the target tables are empty and that nothing is writing to them.
If the application is running, stop it before the load and start it again once reconciliation passes.

## Which steps each environment runs

| Part | First environment, usually DEV | Rehearsal, usually UAT | Production |
| --- | --- | --- | --- |
| [Prepare the target](#prepare-the-target) | Yes | Yes | Yes |
| [Prove the method](#prove-the-method) | Yes | No | No |
| [Rehearse](#rehearse) | No | Yes | No |
| [Move production](#move-production) | No | No | Yes |
| [Reconcile](#reconcile) | Yes | Yes | Yes |

A TLA decides its own environments, so assign the parts by their purpose, not by name:

- **Two environments:** the first proves the method and then rehearses.
- **Production only:** prove the method and rehearse against a temporary target that nothing uses,
  then delete it and move production.
- **More than three:** each environment between the first and the last rehearses.

Never skip proving the method or rehearsing.

## Prepare the target

1. Deploy the pipelines to the environment, if `migration_approach` uses them.
2. Test every connection the pipelines use, end to end, from source to target.
   Rotate one credential and test again, so that a rotation can't break the load.
3. Create the target schema by running the repository's Liquibase changesets, or its Flyway migrations.
   Never create or alter an object by hand.
4. Compare the target's structure with the assessment's object inventory.
   Fix a difference in the changesets and deploy again, not in the database.
   Continue only when every remaining difference is a listed exception.

## Prove the method

1. Load from a source that isn't changing: a snapshot, a restored backup, or the store with its writes frozen.
   Otherwise the counts and checksums can't match.
2. Load a representative sample, including the assessment's exceptions and the largest objects.
3. Smoke test the target: connect, create, read, update and delete a row, run the key queries,
   and confirm that constraints reject bad data.
   Remove the test rows.
4. [Reconcile](#reconcile) the sample against the same rows in the source,
   and fix the pipelines or the mapping until it passes.
5. Clear the target and load the full volume.
   Record how long each stage takes.
6. Tune parallelism, batch size, index creation and network throughput.
   If triggers and foreign keys are disabled for the load, enable them again afterwards and validate the loaded rows.
   Repeat the full load until it fits the tolerated downtime, and record the final settings in the pipelines' code.

## Rehearse

1. Run the production steps in order, with the people who will run them, and record the timings.
2. Roll back, using the same steps production would.
   Confirm the source is usable and complete afterwards.
3. Run the move again from the start, and leave this result in place.
4. Update the plan for production from what happened: the steps and their timings, open issues, go/no-go criteria,
   the last point at which rolling back is possible, who decides, and who is told what and when.
   This plan covers the data move only, not the switch of users to the new application.

## Move production

1. Hold the go/no-go against the rehearsal's criteria.
   Record the decision and who made it on the ticket.
2. Freeze writes to the source: the application, scheduled jobs, and any other system that writes to it.
   Confirm that nothing is writing.
3. Take the final backup of the source and confirm it can be restored.
4. Load the data with the settings the rehearsal used.
5. [Reconcile](#reconcile).
   If it fails and can't be fixed in the time agreed, roll back: discard the target's data, then lift the freeze.
6. Smoke test the target: connect with the application's login, run the key read queries,
   and test a write in a transaction that you roll back.
7. Check the target's monitoring, alerts and backups.

> **Keep the freeze until production switches to the new application.**
> A write to the old store after the load is lost.
> Closing this ticket doesn't lift the freeze, so record who holds it on the ticket.

The switch itself isn't part of this task ([#232](https://github.com/coordt/replatforming/issues/232)).
If the freeze has to be lifted before the switch, the target is out of date:
set the environment's `data_store_move` check back to `not_started`,
so the planner adds a node to load and reconcile again.

## Reconcile

Run every rule in the assessment.
Compare the full source and target, except when you are proving a sample:

1. Compare the structure and the object counts.
2. Compare row counts, aggregates and checksums for each table.
3. Check referential integrity and the business rules.
4. Confirm that sequences and identity columns continue after the highest loaded value,
   and that every trigger and constraint is enabled and valid.

Record each rule's result and threshold on the ticket.
A result outside its threshold fails; don't change the threshold to make it pass.

## Done when

- Every store that migrates in the environment passes reconciliation, and the person the assessment names accepted it.
- The ticket records the results, the timings and any accepted exceptions.
- For a rehearsal: the rollback worked, and the production plan is updated.
- For production: the freeze is in place, and the ticket names who holds it.
