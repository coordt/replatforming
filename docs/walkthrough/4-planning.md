# Planning

[Decisions](./3-decisions.md) ended with a target state and a plan of 185 nodes, only three of them `planned`.
The other work is defined, but nobody has checked whether it is already done.
This page is where that happens, and where the plan turns into an order of work with tickets.

On Day 18 the plan goes from 3 `planned` nodes to 53, and Ariad opens 49 tickets.

| Step | Goes in | Comes out | Who acts |
| --- | --- | --- | --- |
| [1. What is already done?](#what-is-already-done) | The pending readiness checks | `evidence/readiness/`, `readiness.yaml` | Readiness check agent, BSC engineer |
| [2. The plan](#the-plan) | `readiness.yaml`, `target_state.yaml` | `plan.yaml` | Planner |
| [3. The tickets](#the-tickets) | `plan.yaml` | 49 tickets | Ariad |
| [4. The order of work](#the-order-of-work) | `plan.yaml` | What runs side by side and what waits | Nobody: the order is in the plan |
| [5. How long it takes](#how-long-it-takes) | `plan.yaml`, the task catalog's durations | Milestones and the longest path | BSC delivery owner |

The files that this stage added or changed are in [`zzt/4-planning/`](./zzt/4-planning/).

## What is already done?

`rp-schema readiness zzt` lists every check that applies and isn't complete,
and every finished one whose inputs have changed since it was looked up.
ZZT has 149, counting each environment and repository separately.

| Checks | Count | Who answers |
| --- | --- | --- |
| Looked up in GitHub, Azure, Entra ID, the cluster and so on | 80 | Readiness check agent |
| Looked up by hand | 35 | BSC engineer |
| Derived from files already in the repository | 6 | Extraction, nobody looks |
| Answered at intake and unchanged | 3 | Nobody |
| Answered at intake, with inputs that have changed since | 1 | Readiness check agent |
| Only the task's own ticket can answer | 24 | Nobody yet |

The one with changed inputs is [`policy_exceptions`](./zzt/4-planning/evidence/readiness/policy_exceptions.yaml).
At intake the environments weren't decided, and it reads the infrastructure decided for each.
It is still `not_needed`.

Each new finding copies the `fingerprints` that `rp-schema readiness` lists for it.
They say which inputs the lookup was made against.

The last row is the data moves, database connectivity, basic checks and verification.
Before their tickets exist there is nothing to look up, so a missing finding counts as `not_started`.

Most answers are `not_started`, because ZZT is new to Azure.
The others are:

| Check | Result | Effect |
| --- | --- | --- |
| [`permit_to_build`](./zzt/4-planning/evidence/readiness/permit_to_build.yaml) | `done` | The node is complete and never gets a ticket. |
| [`platform_onboarding` in DEV](./zzt/4-planning/evidence/readiness/platform_onboarding/DEV.yaml) | `requested` | The plan takes over the open request. Ariad doesn't open a second one. |
| Java 17 and Java 21 for `zzt-ui` | `not_needed` | It has no Java. |
| Schema, engine change and connectivity for `zzt-ui` | `not_needed` | It has no database. |
| Application team verification in DEV | `not_needed` | DEV gets only the [basic check](#environments-in-order). Ariad works this out, so there is no finding. |

The findings are in [`evidence/readiness/`](./zzt/4-planning/evidence/readiness/),
and extraction turns them into [`readiness.yaml`](./zzt/4-planning/readiness.yaml).

## The plan

The planner reads the new results and updates [`plan.yaml`](./zzt/4-planning/plan.yaml).

| Status | Nodes | Which |
| --- | --- | --- |
| `complete` | 48 | The 37 from before, `permit_to_build`, the 7 that `zzt-ui` doesn't need and the 3 DEV verifications |
| `planned` | 53 | Work that is defined, with everything it reads known |
| `waiting_on_inputs` | 84 | Work that reads a value nobody has yet |

The 84 are waiting for one of three kinds of value:

| Value | Recorded by | Holds back, for example |
| --- | --- | --- |
| Each repository's container image path | `mirror_repo` | Most code changes, `entra_onboarding` |
| Token audiences | `entra_onboarding` | Deployment, verification, data moves |
| Firewall flows | Infrastructure work | Firewall requests, deployment |

None of these is a question for a person.
Each arrives when an earlier task records its result, and the planner then moves the waiting nodes on by itself.

## The tickets

Ariad runs `rp-schema tickets zzt` and opens one ticket for each `planned` node that has none, numbers 38 to 86.
Of the 53 `planned` nodes, three have had tickets since earlier stages and one is the open DEV platform request.

| Responsible | New tickets |
| --- | --- |
| BSC team, mostly run by agents | 25 |
| Platform team | 8 |
| Cloud team | 6 |
| Identity team | 3 |
| Network team | 3 |
| Security team | 3 |
| Database team | 1 |

A ticket holds what its task needs, so whoever picks it up doesn't have to search the repository.
This is the start of [ticket 79](./zzt/4-planning/tickets/mirror_repo-zzt-api.json), `zzt-api`'s first code change:

```json
{
  "node": "mirror_repo(apm9999999-zzt-api)",
  "status": "planned",
  "requires": [{"node": "tla_access", "kind": "requires"}],
  "executor": {"skill": "transformations/mirror_repo.md"},
  "responsible": "bsc_team",
  "slices": [{"name": "application.DEV.apm9999999-zzt-api", "fingerprint": "3112313f"}]
}
```

The full ticket also has the other two environments and the contents of each slice.
The fingerprint is how a run finds out that the target state changed after the ticket was written.

## The order of work

A ticket existing doesn't mean the work can start.
The plan's edges say what waits for what, and Ariad copies them into the ticketing system.

On Day 18, sixteen tasks have nothing ahead of them:

- **Code:** `mirror_repo` for each of the three repositories.
- **Data:** `data_store_assessment`.
- **Cloud and platform:** `azure_subscription` and `platform_onboarding` in each environment, and `infrastructure_repo`.
- **Security and registration:** `certificates` in each environment, `checkmarx_onboarding` and `ckp_intake`.

### One repository at a time

The changes to one repository run one after another, so that two never edit the same code at once.
Different repositories run side by side.
Each change waits for every change before it, so one that's already complete doesn't let later ones start early.
This is the chain for `zzt-api`, with the two threads in bold boxes:

```mermaid
flowchart TB
    MIRROR["mirror_repo"] --> J17["java17_upgrade"] --> CFG["config_management"] --> SEC["secret_management"]
    SEC --> AUTHZ["authz_replacement"] --> EUREKA["eureka_replacement"] --> LDAP["ldap_to_graph"]
    LDAP --> LOG["logging_update"] --> PROBES["probes_update"] --> J21["java21_upgrade"]
    J21 --> DEP["dependency_upgrade"] --> LAYOUT["repository_layout"] --> SCHEMA["data_store_schema"]
    SCHEMA --> ENGINE["database_engine_change"] --> HELM["helm_values: DEV, UAT, PROD"]
    MIGRATE["migrate_secrets"] --> SEC
    ASSESS["data_store_assessment"] --> SCHEMA
    classDef thread stroke-width:3px
    class LDAP,SCHEMA,ENGINE thread
```

### Environments in order

Everything is deployed to DEV and validated, then to UAT and validated, then to PROD.
Validation differs by environment:

| Environment | Validation | Who |
| --- | --- | --- |
| DEV | A basic check: the application starts, people can sign in, and its main pages and connections work | BSC team |
| UAT | The basic check, then functional, integration and performance tests, and written acceptance | BSC team, then the application team |

PROD is the only environment where downtime matters, so its validation is part of the cutover.

An environment's deployment and data move wait until all three repositories are validated in the one before.
`zzt-api` doesn't go to UAT while `zzt-ui` is still failing in DEV.

Work that doesn't touch the running application starts earlier.
App registrations and infrastructure go through the environments in order, without waiting for validation.
Most other requests, such as certificates and firewall rules, run for all three at once.

## How long it takes

Every task in the catalog has a duration in working days, which includes waiting on other teams.
If each task starts as soon as it can and takes exactly that long, ZZT reaches these points:

| By the end of | Milestone |
| --- | --- |
| Day 19 | The three mirror repositories exist |
| Day 21 | The infrastructure is deployed in all three environments |
| Day 23 | The data stores are assessed |
| Day 27 | `zzt-api` calls Microsoft Graph instead of LDAP |
| Day 31 | `zzt-api` works with PostgreSQL |
| Day 32 | DEV is deployed |
| Day 36 | DEV passes the basic check, with its data |
| Day 37 | UAT is deployed |
| Day 45 | The application team accepts UAT |

PROD has no date yet.
Its data move freezes writes, and ZZT can be down for only eight hours on a weekend,
so the cutover page plans PROD around that outage.

The longest path to the end of UAT is:

1. `data_store_assessment`, 5 days.
2. `data_store_pipelines`, then `migrate_secrets` in each environment.
3. The rest of `zzt-api`'s chain, from `secret_management` to `data_store_schema`.
4. The DEV data move, 5 days, and the basic check, 1 day.
5. The UAT data move, 5 days, the basic check, 1 day, and the application team's verification, 3 days.

So the delivery owner watches the database team first:
a day lost on the assessment or a data move is a day lost at the end.

`rp-schema schedule` charts the catalog for a sample application with one repository.
These dates come from ZZT's own plan instead.

## The two threads

| Thread | In the plan | First thing that happens |
| --- | --- | --- |
| LDAP to Microsoft Graph | `ldap_to_graph`, seventh in `zzt-api`'s chain, and the Graph permission and network requests | The Identity team takes the permission request |
| Oracle to PostgreSQL | Assessment, schema, engine change, pipelines and three data moves | The Database team takes the assessment |

The next page, on transformation, carries these tickets out as far as UAT.
