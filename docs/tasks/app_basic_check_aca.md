# Check the application works on ACA

Check that the repository's application, deployed to the environment on ACA, does its basic work.

It comes from the `app_basic_check_aca` readiness check.
It starts once the application is deployed, its [data store connectivity](data_store_connectivity_aca.md) is proven and,
where a store migrates in the environment, [`data_store_move`](data_store_move.md) is done.
There is one ticket per environment and repository, in every environment.
It isn't a test of the application: that is the app team's [verification](app_verify_aca.md), which follows.

## Steps

Skip a step for something the repository doesn't have, such as a database, and say so on the ticket.

1. **Starts.**
   Confirm the application is running, its health probes pass and its logs show no errors since the last start.
2. **Sign-in.** Sign in as a test user.
3. **Main pages.**
   Open the main pages and confirm they load.
4. **Graph.**
   Do one action that looks something up in Microsoft Graph, and confirm it returns a result.
5. **Database.**
   Do one action that reads from a database, and confirm it returns a result.

Record each defect separately, linked from this ticket.
The BSC team fixes it, as set out in
[A defect found in validation](../flow-transformation.md#a-defect-found-in-validation).
Check again once it is fixed.

## Done when

- Every step the repository has passes in this environment.
- The ticket records each step's result, who ran it and when.
