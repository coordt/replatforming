# Verify the application on ACA

Verify the repository's deployed application in the environment on ACA.

It comes from ADR 0023 verification.
It starts once the [basic check](app_basic_check_aca.md) passes.
There is one ticket per environment and repository, except in the first environment of a TLA that has more than one.
There only the basic check applies, and Ariad marks the verification `not_needed` with no finding.
A TLA with one environment verifies in it.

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

Record each defect separately, linked from this ticket.
The BSC team fixes it, as set out in
[A defect found in validation](../flow-transformation.md#a-defect-found-in-validation).
Test again once it is fixed.
This ticket stays open until every defect that blocks acceptance is closed.

## Compare LDAP with Graph

Do this when the repository's LDAP lookups were replaced with Microsoft Graph (`directory_lookup`).
The run summary, `data/<tla>/evidence/ldap_to_graph/<repo>.md`, lists the known differences.

1. Look up the same people with the old application (LDAP) and the new one (Graph).
   Include the cases behind each known difference.
2. Accept each difference you find, or record it as a defect.

Compare in UAT, and don't repeat the comparison on the production ticket.
A TLA with only one environment compares in it, even when it is production.
On the ticket and in evidence, record counts and kinds of difference, never names, emails or other personal data.

## Accept

1. Give the results and the open defects to the application's business owner.
2. Get their acceptance in writing.
   In production, this is the formal go-live acceptance.
   It doesn't switch users to the new application ([#232](https://github.com/coordt/replatforming/issues/232)).

## Done when

- The tests pass, or the business owner accepted each exception.
- Where LDAP was replaced and this ticket compared it, each difference found is accepted or recorded as a defect.
- The ticket records the test results, the accepted exceptions, and who accepted the application and when.
