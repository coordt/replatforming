# Verify the application on ACA

Verify the repository's deployed application in the environment on ACA.

It comes from ADR 0023 verification.
It starts once the application is deployed, its [data store connectivity](data_store_connectivity_aca.md) is proven and,
where a store migrates in the environment, the [data store move](data_store_move.md) is done.
There is one ticket per environment and repository.

## Test

1. Run the functional and integration test suites against the deployed application.
   Include its integrations and its data stores, with the moved data where a store moved.
2. Run the performance, concurrency and volume tests.
   Compare the results with the workload and performance baseline in the TLA's evidence.
   If there is no baseline, agree the targets with the application's owner before you test.
3. Tune the application's and database's configuration until the targets are met.
   Make each change in the repository that owns the setting, deploy it, and run the affected tests again.
4. In production, run only tests that are safe there: smoke tests and monitoring checks.
   Rely on the previous environment for load tests.
   While writes to the old store are frozen, don't leave test data in the new one.

Record a defect as its own follow-up issue, linked from this ticket.
Test again once it is fixed.
This ticket stays open until every defect that blocks acceptance is closed.

## Accept

1. Give the results and the open defects to the application's business owner.
2. Get their acceptance in writing.
   In production, this is the formal go-live acceptance.
   It doesn't switch users to the new application ([#232](https://github.com/coordt/replatforming/issues/232)).

## Done when

- The tests pass, or the business owner accepted each exception.
- The ticket records the test results, the accepted exceptions, and who accepted the application and when.
