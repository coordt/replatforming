# Check data store connectivity on CKP

Prove that the application deployed to CKP can find, reach and log in to its data stores.

It comes from the `data_store_connectivity_ckp` readiness check.
There is one ticket per environment and repository.
It covers every store the repository uses there, whether the store moved or was kept.
A repository with no database is `not_needed`.

The stores don't need their data yet: an empty target passes.
If the schema changesets create the application's login,
the login check can't pass until [the move](data_store_move.md) has run them, so leave this ticket open until then.
Checking the application's behavior is a [later task](app_basic_check_ckp.md).

## Before you start

You need:

- the repository's application deployed to the environment and running;
- the list of stores the repository uses: the `data_storage` records in `current_state.yaml` whose `access` names it;
- each store's address: `deployed_endpoint` in the ticket's `provisioned` slice for a store that moved,
  or `destination` in its `infrastructure` slice for a kept one;
- permission to run a command in, or attach a debug container to, a pod in the application's namespace.

## Steps

Run each check from the application's own pod, not from your machine or a jump host.
A check from anywhere else takes a different network path and proves nothing.
If the image has no shell or client tools, attach a debug container to the pod with `kubectl debug`,
which shares the pod's network.
It doesn't get the application container's environment variables or mounted secrets,
so use it for the resolve and reach checks, and prove the login from the application container or its logs.

For each store:

1. **Resolve.**
   Look up the host name in the application's configuration.
   Confirm it returns the expected address, which is a private one for a store in Azure.
2. **Reach.**
   Open a TCP connection to each of the store's ports.
3. **Log in.**
   Connect with the application's own identity or credentials, taken from where the application reads them.
   Run a query that reads no data, such as `SELECT 1`, or `SELECT 1 FROM DUAL` on Oracle.
   Confirm that the connection is encrypted.
4. **Confirm the application agrees.**
   Read the pod's logs from its last start.
   Look for a connection pool that started and no connection or login errors.

Don't write to a store, and don't put a password on the ticket or in a command that is logged.

## If a check fails

| Fails at | Look at |
| --- | --- |
| Resolve | The private DNS zone and its link to the network, and the host name in the configuration |
| Reach | The environment's `firewall_requests` and `tufin_request`, network security groups and the private endpoint |
| Log in | The secret in Key Vault and how it is delivered, the login's grants, and the store's TLS settings |

Fix the cause where it is defined, such as the infrastructure repository, then run all the checks again.

## Done when

- Every store the repository uses passes all four checks in this environment.
- The ticket lists each store with its address, the time of the check and its result.
