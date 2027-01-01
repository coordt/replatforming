# Transformation

[Planning](./4-planning.md) ended with an order of work and 86 tickets.
Transformation carries them out: the code changes, the infrastructure, the data, and the first two environments,
`DEV` and `UAT`.

It runs from Day 19 to Day 48, when the application team accepts all of ZZT in UAT.
Two things go wrong on the way: a run stops on Day 20 over a setting nobody knew about,
and a tester finds a defect on Day 43.

| Step | Goes in | Comes out | Who acts |
| --- | --- | --- | --- |
| [1. How a ticket gets carried out](#how-a-ticket-gets-carried-out) | A ticket, `target_state.yaml` | A merged branch, a run summary, a `done` finding | Agent, BSC team, readiness check agent |
| [2. The code changes](#the-code-changes) | The three repositories | Mirrors ready for CKP | Agents, BSC team |
| [3. Infrastructure and access](#infrastructure-and-access) | Infrastructure and access tickets | `task_results/`, the last values in `target_state.yaml` | BSC, Cloud, Platform, Identity, Network and Security teams |
| [4. The data](#the-data) | The Oracle databases | `data-store-assessment.md`, a schema, converted queries | Database Services, agents |
| [5. DEV](#dev) | Mirrors, infrastructure, pipelines | A validated environment | BSC team, Database Services |
| [6. UAT](#uat) | A validated DEV | Written acceptance | Database Services, BSC team, application team |

The files that this stage added or changed are in [`zzt/5-transformation/`](./zzt/5-transformation/).
ZZT is a made-up application, so the runs, test counts, timings and test results on this page are **synthetic**.
The code they describe is in the example repositories.

## How a ticket gets carried out

Ticket 108 is `ldap_to_graph` for `zzt-api`, the first thread's main change.
On Day 27 everything it requires is `complete`, so it can start.

```mermaid
flowchart LR
    START["Everything it requires is complete"] --> RUN["The agent makes the change on a branch"]
    RUN --> REVIEW["The BSC team reviews, pushes and merges"]
    REVIEW --> CHECK["The readiness check is looked up"]
    CHECK --> PLAN["The planner completes the node"]
```

### The run

An agent carries out the ticket, and asks nobody anything while it works.
It compares the ticket's fingerprints with the target state, runs the repository's tests, makes the change, and reports.

| | |
| --- | --- |
| **Goes in** | The three lookups from discovery, the attributes and permission from Decisions, the settings in `target_state.yaml` |
| **Outcome** | `needs_review` |
| **Tests** | 78 before, 90 after, all passing |
| **Comes out** | The branch `appmod/ldap_to_graph` and a [run summary](./zzt/5-transformation/evidence/ldap_to_graph/apm9999999-zzt-api.md) |

Discovery warned that no test runs a search.
So the run starts by adding 12 tests of what the LDAP lookups do today, and only then rewrites them.
The same tests then have to pass against Microsoft Graph.

Two differences can't be settled in code, and the run summary lists them:

- A person's `cn` in LDAP isn't guaranteed to equal their `displayName` in Graph.
- LDAP searched one part of the directory, and Graph searches all of it.

The application team checks both [in UAT](#comparing-ldap-with-graph), against real people.

### From a branch to a complete node

`needs_review` doesn't mean done.
The agent never pushes its branch.
Someone on the BSC team reviews it, pushes it and merges it.

The merge triggers the readiness check agent, which looks up this one node's check: is the change on the default branch,
and is the build green?
It writes a [finding](./zzt/5-transformation/evidence/readiness/ldap_to_graph/apm9999999-zzt-api.yaml),
extraction updates `readiness.yaml`, and the planner marks the node `complete`.
The next ticket in the chain can start.

A ticket that a person carries out ends the same way.
Closing it triggers the check, and if only a person can answer that check, whoever closes the ticket writes the finding.

## The code changes

Each repository's changes run in the order that planning set, one at a time.

| Repository | Tasks | Ready for DEV | What takes the time |
| --- | --- | --- | --- |
| `zzt-ui` | 6 | Day 22 | Its Helm values need the sign-in registration |
| `zzt-facade-api` | 14 | Day 31 | The secrets, which aren't all in Key Vault until Day 25 |
| `zzt-api` | 15 | Day 31 | The same, and one task more: `ldap_to_graph` |

Most of them go like ticket 108, with these results:

| Task | Applies to | Result |
| --- | --- | --- |
| `mirror_repo` | All three | A copy in the new organization that builds green |
| `java17_upgrade`, `java21_upgrade` | API, facade | Java 21, in two steps |
| `config_management` | API, facade | Each setting is read from where `config` put it |
| `secret_management` | API, facade | Secrets come from Key Vault. The code that decrypted them is gone. |
| `authz_replacement` | API, facade | Entra tokens and the three app roles replace NTAppSec and OES |
| `eureka_replacement` | API, facade | Service names in the cluster replace Eureka |
| `ldap_to_graph` | API | Microsoft Graph replaces LDAP |
| `logging_update`, `probes_update` | All three | Logs go to standard output, and there are separate health probes |
| `dependency_upgrade`, `repository_layout` | All three | Supported versions, and the standard layout |
| `data_store_schema`, `database_engine_change` | API, facade | See [the data](#the-data) |
| `helm_values` | All three | One set of values for each environment |

### A run that stops

On Day 20, `config_management` for `zzt-facade-api` reports `needs_decision`.
It found a setting that nobody knew about.

Both Java services use an internal library, `acme-management-guard`, to protect their management endpoints.
The library reads `acme.management.security.enabled`, and treats a missing value as off.
PCF sets it to on, through an environment variable.
Discovery noted the library but didn't look inside it, so the setting never reached `current_state.yaml`.

The agent doesn't choose where the setting should go, even though the answer looks obvious.
It finishes the work the question doesn't affect,
writes the blocker in its [run summary](./zzt/5-transformation/stopped-run/config_management-zzt-facade-api.md),
and stops.

Then the shared context catches up, on Day 21:

1. Extraction adds the setting to [`current_state.yaml`](./zzt/5-transformation/current_state.yaml),
   for both repositories that use the library.
2. The target-state agent raises [two new `config` questions](./zzt/5-transformation/stopped-run/config.json),
   one for each repository.
3. The planner adds a follow-up to `config`, and Ariad opens ticket 120 for it.
4. Morgan Chen answers both the same way: a Helm value, with the same name.

While the questions are open, only work that depends on those two repositories' settings is held back.
That is 32 of the 64 `planned` nodes.
The assessment, the certificates and everything in `zzt-ui` carry on.

### Work that was already finished

The answer changes the inputs of `zzt-api` too, and its `config_management` was already `complete`.
By default, a finished node whose inputs change isn't redone straight away.
The readiness check agent looks up its check again first:

| The check says | What happens |
| --- | --- |
| Still `done` or `not_needed` | The node stays `complete` and records the new fingerprints. |
| Anything else | The node gets a follow-up, with its own ticket. |

`zzt-api` doesn't read the new setting from its Helm values yet, so its check fails.
The planner adds the follow-up `config_management(zzt-api)#1`, and Ariad opens ticket 121.

The facade's node was never `complete`, so it needs no follow-up.
Ariad rewrites ticket 93 with the new inputs, and a second run finishes it.
Its [run summary](./zzt/5-transformation/evidence/config_management/apm9999999-zzt-facade-api.md) replaces the first
one.
Both repositories are up to date by the end of Day 22.

Each new finding copies the fingerprints that `rp-schema readiness` lists,
which is how the planner knows it was made after the change.
The mirrors of `zzt-api` and `zzt-facade-api` get the same lookup, and both still pass.
So do `zzt-ui`'s database connectivity checks, as each environment's client ID arrives: they are still `not_needed`.

## Infrastructure and access

While the code changes, the infrastructure and access tickets are worked through.
Three of those results are values that the target state was missing.
The person closing the ticket records the value on it,
and an agent copies it from the closed ticket into [`evidence/tasks/`](./zzt/5-transformation/evidence/tasks/):

| Task | Value | Fills | DEV | UAT | PROD |
| --- | --- | --- | --- | --- | --- |
| `mirror_repo` | The image path | `deployment` | Day 19 | Day 19 | Day 19 |
| `infrastructure_deployed` | The virtual network, the database address | `networks`, `data_storage`, `flows` | Day 20 | Day 20 | Day 21 |
| `entra_onboarding` | The client ID | The token's `audience` | Day 22 | Day 25 | Day 28 |

Extraction turns them into [`task_results/`](./zzt/5-transformation/task_results/),
and the target-state agent fills in the [target state](./zzt/5-transformation/target_state.yaml).
Its last `pending` marker goes on Day 28.

Each value frees the work that was waiting for it, and Ariad opens the tickets:

| Day | Tickets | What becomes possible |
| --- | --- | --- |
| 19 | 87 to 119 | Most code changes, and the sign-in registrations |
| 21 | 120 and 121 | The question and follow-up [above](#a-run-that-stops) |
| 22 | 122 to 136 | Deploying and validating DEV |
| 25 | 137 to 154 | The same for UAT |
| 28 | 155 to 172 | The same for PROD |

From Day 28 no node is `waiting_on_inputs`.
Every node that isn't finished has a ticket, though most of the PROD ones can't start yet.

The rest of the access work has no value to hand on.
Its longest waits are:

| Request | Team | DEV | UAT | PROD |
| --- | --- | --- | --- | --- |
| Firewall rules, for the flows in the target state | Network | Day 27 | Day 30 | Day 33 |
| Access to Microsoft Graph, with an administrator's consent | Identity | Day 31 | Day 33 | Day 36 |

## The data

### The assessment

Database Services finishes [`data-store-assessment.md`](./zzt/5-transformation/evidence/data-store-assessment.md) on Day
23.
It has a section for each of the three databases, and settles what the schema work and the moves need to know:

| Question | Answer |
| --- | --- |
| Who owns the schema? | `zzt-api` owns 20 tables and 20 sequences. `zzt-facade-api` owns the other 13 tables. |
| Is there code in the database? | No |
| What needs care? | Oracle's `DATE` holds a time. It becomes a timestamp, so that nothing is dropped. |
| How do we know the data arrived? | Six rules, such as row counts and checksums, all needing an exact match |
| Who accepts the result? | Morgan Chen |

It also found something the code doesn't show.
A Kafka Connect sink writes to the widget table from outside the application, so it has to stop during each move too.

The assessment looks at Oracle's habit of storing an empty string as null.
Every empty string is already a null in the database, so the data moves correctly, and it notes nothing more.
[A defect in UAT](#a-defect) traces back to this.

### The schema and the queries

Two tasks follow in each repository, on Days 30 and 31:

| Task | Result | Tests in `zzt-api` | Run summaries |
| --- | --- | --- | --- |
| `data_store_schema` | Liquibase changesets for the tables the repository owns | 94 before, 96 after | [API](./zzt/5-transformation/evidence/data_store_schema/apm9999999-zzt-api.md), [facade](./zzt/5-transformation/evidence/data_store_schema/apm9999999-zzt-facade-api.md) |
| `database_engine_change` | The PostgreSQL driver and settings, and the hand-written queries converted | 96 before, 110 after | [API](./zzt/5-transformation/evidence/database_engine_change/apm9999999-zzt-api.md), [facade](./zzt/5-transformation/evidence/database_engine_change/apm9999999-zzt-facade-api.md) |

There are 18 hand-written queries, 14 in the API and 4 in the facade.
Eleven use something PostgreSQL doesn't have.
No test ran any of them before, so a green build would have proved nothing.
Now each one has a test that runs it on PostgreSQL.

## DEV

DEV proves that the parts work together.

| By the end of | Step | Who |
| --- | --- | --- |
| Day 29 | `zzt-ui` is deployed | BSC team |
| Day 32 | `zzt-facade-api` and `zzt-api` are deployed | BSC team |
| Day 34 | Both services can find, reach and log in to PostgreSQL | BSC team |
| Day 35 | The data is moved and reconciled | Database Services |
| Day 36 | All three pass the basic check | BSC team |

The first data move proves the method.
Database Services loads a sample, reconciles it, then clears the target and loads everything.
The application is stopped while the data loads, and started again once all six rules pass.

The basic check confirms that:

- The application starts, and its probes are healthy.
- People can sign in, and each role sees what it should.
- The main pages load.
- One Graph lookup returns a person, and one page shows data from PostgreSQL.

That shows the connections work.
UAT tests whether the answers are right.

## UAT

All three repositories are validated in DEV on Day 36, so UAT can start.

| By the end of | Step | Who |
| --- | --- | --- |
| Day 37 | All three repositories are deployed | BSC team |
| Day 39 | Both services can use PostgreSQL | BSC team |
| Day 41 | The data move is rehearsed | Database Services |
| Day 42 | All three pass the basic check | BSC team |
| Day 45 | `zzt-facade-api` and `zzt-ui` are accepted | Application team |
| Day 48 | `zzt-api` is accepted | Application team |

### Rehearsing the move

UAT's data is almost as large as production's, so this move is run exactly as production's will be:

1. Freeze writes, including the Kafka Connect sink.
2. Load the data, and reconcile it.
3. Roll back, and confirm that the Oracle database is complete and usable.
4. Do the move again, and keep the result.

Loading and reconciling takes 3 hours and 40 minutes.
ZZT can be down for eight hours, so there is room for a rollback as well.
The timings go on ticket 149, and into the plan for production.

### Full testing

The application team runs its functional, integration and performance tests.
This is the first time that people who know ZZT use the new version.

#### Comparing LDAP with Graph

The old application still runs in UAT, so the team can look up the same people in both.
They compare 40 people and 6 departments:

| Difference | Found | Decision |
| --- | --- | --- |
| The name isn't the same | 2 people | Accepted. Graph has the newer name. |
| Graph returns more people | 1 department | Accepted. They work there, but were in another part of the directory. |

The ticket records counts, never names.

#### A defect

On Day 43, a tester finds notifications that are due but don't appear in the list.

A notification with no status counts as due.
In Oracle that covers an empty status too, because Oracle stores an empty string as null.
PostgreSQL keeps the two apart, and the converted query only looks for null.
So the 1,131 notifications that were moved with no status are all there.
The missing ones were saved with an empty status after the move.
The engine change's rule is that
[converted queries treat an empty string as null](../flow-planning.md#the-data-store-move), and the run didn't apply it
to this query.
The new test covered null, but not an empty status.
The rule asks for a test of both, which would have caught it.

Nothing else earlier could have:

- The assessment looked at the data already stored, not at what the application would write next.
- Reconciliation compares the data as it was on the day of the move.

The code is finished work and every transformation is `complete`, so the plan doesn't change.
Ticket 144 stays open, with the defect recorded separately and linked to it.
The BSC team fixes the [defect](../flow-transformation.md#a-defect-found-in-validation) with an ordinary pull request on
the mirror of `zzt-api`, linked to ticket 144.
It takes the same path as everything else:

| Day | Step | Who |
| --- | --- | --- |
| 43 | The defect is found | Application team |
| 44 | The fix is merged and deployed to DEV. It treats an empty status as null in all three queries with this pattern, and tests it. | BSC team |
| 45 | DEV passes the basic check again | BSC team |
| 46 | The fix is deployed to UAT | BSC team |
| 48 | The retest passes, and Morgan Chen accepts `zzt-api` in writing | Application team |

It costs three days against the plan's Day 45.
PROD's deployment waits for all of UAT's validation, so the defect could not have reached it.

### Where the plan stands

At the end of Day 48, [`plan.yaml`](./zzt/5-transformation/plan.yaml) has 187 nodes, two more than planning ended with.
Those are the follow-ups to `config` and to `config_management` for `zzt-api`.

| Status | Nodes | Which |
| --- | --- | --- |
| `complete` | 175 | Everything up to UAT, and PROD's infrastructure and access |
| `planned` | 12 | PROD's three deployments, data move, two connectivity checks, three basic checks and three verifications |

## The two threads

| Thread | Done | What is left |
| --- | --- | --- |
| LDAP to Microsoft Graph | The lookups are rewritten, and the application team accepted the differences | Switch production over, then retire the LDAP access |
| Oracle to PostgreSQL | The schema and queries are converted, and the move is rehearsed with a rollback | Move production's data in one weekend outage, then retire the Oracle database |

The next page, on cutover, carries out those last 12 nodes and moves ZZT's users to CKP.
