# Intake

A migration starts when somebody hands over what is already written down about an application.
The Treasury Pricing Desk, known by its TLA, `ZZT`, runs on PCF today and is moving to CKP.

By the end of the day, two documents have become a set of data files, a first plan and 23 tickets.
Nobody has opened the application's code yet.

| Step | Goes in | Comes out | Who acts |
| --- | --- | --- | --- |
| [1. The documents arrive](#the-documents-arrive) | SDD, CMDB record | `evidence/` | BSC engineer |
| [2. What the documents say](#what-the-documents-say) | `evidence/` | `tla_info.yaml`, `readiness.yaml` | Extraction agent |
| [3. The first plan](#the-first-plan) | `tla_info.yaml`, `readiness.yaml` | `target_state.yaml`, `decisions/`, `plan.yaml` | Target-state agent, planner |
| [4. What is already done?](#what-is-already-done) | The readiness checks | `evidence/readiness/`, updated `readiness.yaml` and `plan.yaml` | BSC engineer, readiness check agent, both agents above |
| [5. The first tickets](#the-first-tickets) | `plan.yaml` | 23 tickets, linked from `plan.yaml` | Ariad |

Every file on this page is in [`zzt/1-intake/`](./zzt/1-intake/), as it stands at the end of the day.
Files that need a date call Day 1 4 January 2027.

## The documents arrive

The application team sends two documents:

- the **Solution Design Document** (SDD), which describes the Azure solution they want;
- the **CMDB record**, which describes the application as the company has it registered.

The BSC engineer copies both, unchanged, into a new folder for the TLA and commits them:

```text
data/zzt/evidence/zzt-sdd.md
data/zzt/evidence/zzt-cmdb.md
```

That commit is the whole intake step.
There is no form to fill in and no project to set up.
Evidence is never edited to tidy it or to settle a contradiction, because every later value has to be traceable to it.

## What the documents say

The commit touches `evidence/`, so the extraction agent runs.
It reads both documents and writes [`tla_info.yaml`](./zzt/1-intake/tla_info.yaml),
the short list of facts about the application that later steps need:

```yaml
tla: ZZT
apm_id: apm9999999
business_unit: Applied Technology
business_unit_abbr: unknown
cost_center: unknown
dr_tier: 4
app_owner: Morgan Chen
app_architect: Alex Morgan
application_repos:
  apm9999999-zzt-api: https://code.example.invalid/example-org/apm9999999-ZZT-api
  apm9999999-zzt-facade-api: https://code.example.invalid/example-org/apm9999999-ZZT-facade-api/
  apm9999999-zzt-ui: https://code.example.invalid/example-org/apm9999999-ZZT-ui
target_regions:
- centralus
on_prem_access_required: true
```

Some of these took more than copying:

- **Two facts are `unknown`.**
  Neither document gives a cost center or a business unit abbreviation.
  The agent says so instead of guessing.
  A person confirms the abbreviation in the `business_unit` Decision.
  The cost center has to arrive as new evidence before the Azure subscriptions are checked,
  because they are tagged with it.
- **The architect comes from the SDD.**
  The CMDB's field is blank, and the SDD names a BU Chief Architect.
- **Repository names are lowercased.**
  A repository's name is its identity in every later file, so it can't depend on how a document writes it.
- **Two repositories don't exist yet.**
  The infrastructure and isolation zone repositories are recorded anyway,
  under the names the naming convention gives them.

### Where the documents disagree

The two documents were written for different purposes and at different times:

| Topic | SDD | CMDB record |
| --- | --- | --- |
| Sign-in | Single sign-on with Azure AD | Ping and Active Directory |
| Hosting | CKP on Azure | On premises, not public cloud |
| Architect | Alex Morgan | Blank |

The first two aren't mistakes.
The SDD describes where the application is going, and the CMDB describes where it is.
The investigations will find out how sign-in works in the code.

### What stays in the evidence

`tla_info.yaml` is deliberately small.
The SDD also says that the application uses the OFSAA database, Control-M and AppMail, that it needs a `/25` network,
and that its Oracle database will be replaced by PostgreSQL.
Those are claims to check, not facts to copy.
They stay in the SDD, where the investigations and the people making decisions can read them.

### Which work hasn't started

In the same run, `rp-schema extract zzt` writes [`readiness.yaml`](./zzt/1-intake/readiness.yaml),
which records what has been done.
It can answer for the investigations by itself: none has left a report in `evidence/`, so all 18 are `not_started`.

## The first plan

The new data files trigger the target-state agent.
With no `current_state.yaml` yet, it treats the application's current state as unknown.

It writes [`target_state.yaml`](./zzt/1-intake/target_state.yaml), which is almost entirely `pending_decision`:

```yaml
on_prem_access_required: true
regions:
- centralus
target_platform: pending_decision
environments: pending_decision
data_storage: pending_decision
capabilities: pending_decision
```

It also creates one file for each of the 17 Decisions.
Three of them already hold questions, because `tla_info.yaml` is enough to ask them:

| Decision | Question | Suggestion |
| --- | --- | --- |
| `will_migrate` | Which of the three repositories are we migrating? | All three, each with a new mirror repository, because the SDD lists them. |
| `target_platform` | Which platform, and which environments? | `ckp`, which the SDD supports. The environments aren't known yet. |
| `business_unit` | What is the business unit's abbreviation? | None, because no document gives it. |

The other 14 are empty.
An empty Decision here means "we can't ask yet", not "there is nothing to decide".

Last, the planner turns all of this into [`plan.yaml`](./zzt/1-intake/plan.yaml), a graph of 40 nodes.
It holds only the work that covers the whole TLA.
Nodes for an environment or a repository can't exist until `target_platform` names the environments
and `will_migrate` says which repositories move.
The plan will grow several times before the migration is over.

## What is already done?

Some work may have been finished before BSC arrived, and the plan shouldn't ask for it again.
`rp-schema readiness zzt` lists the checks nobody has answered.
The engineer looks up the ones only a person can see, and the readiness check agent does the rest.
Each answer is a small file under `evidence/readiness/`:

| Check | Looked up by | Finding |
| --- | --- | --- |
| `tla_access` | Engineer | `not_started`: no BSC account can open the repositories, safes or policies |
| `checkmarx_onboarding` | Engineer | `not_started`: no Checkmarx project exists |
| `infrastructure_repo` | Agent | `not_started`: the repository doesn't exist |
| `infrastructure_scaffolded` | Agent | `not_started`: there is no repository to scaffold |
| `policy_exceptions` | Agent | `not_needed`: the SDD says "No Exceptions" |

A finding says where somebody looked and what they saw, so that anyone can repeat it:

```yaml
status: not_needed
source: evidence/zzt-sdd.md
observed_at: 2027-01-04
basis: The section 'Exception to policies & governance' says 'No Exceptions'.
```

These answers matter as much as the documents do.
Until a check is answered its status is `unknown`,
and the planner won't ask anyone to do work that might already be done.

Committing the findings runs both agents again.
The plan still has 40 nodes, but now it knows where they stand:

| Status | Nodes | Which |
| --- | --- | --- |
| `complete` | 1 | `policy_exceptions`. It never needs a ticket. |
| `planned` | 23 | `tla_access`, `checkmarx_onboarding`, the 18 investigations, and the three Decisions with questions |
| `waiting_on_inputs` | 16 | The 14 empty Decisions, `infrastructure_repo` and `infrastructure_scaffold` |

The infrastructure repository is known to be missing, yet its node still waits.
Its content depends on infrastructure decisions that nobody can make yet.

## The first tickets

Ariad runs `rp-schema tickets zzt` and creates one ticket for each `planned` node:

| Ticket | Responsible |
| --- | --- |
| `tla_access` | Application team |
| `checkmarx_onboarding` | Security team |
| 18 investigations | BSC team, run by agents |
| `will_migrate`, `target_platform`, `business_unit` | BSC team, who get each question answered |

It writes each ticket's link back to `plan.yaml` and copies the plan's edges into the ticketing system.
`planned` means that the work is defined, not that it can start.
Only two tickets have nothing ahead of them:

```mermaid
flowchart LR
    ACCESS["tla_access"] --> CHECK["checkmarx_onboarding"]
    ACCESS --> REPOS["inventory_repositories"]
    REPOS --> INV["inventory_* (the other 6)"]
    REPOS --> CAP["capability_* (11)"]
    REPOS --> MIGRATE["will_migrate"]
    INV -->|"inventory_configuration, for 8 of them"| CAP
    INV -->|"description, configuration and deployment"| PLATFORM["target_platform"]
    BU["business_unit"]
```

`tla_access` is the one that matters.
All 18 investigations need the repositories, so nothing is learned until it is done.
The catalog allows three working days for it, so the investigations are due to start on Day 4.
The first is `inventory_repositories`, which lists the repositories the application really has.
The other 17 wait for it, because they read the code of every repository on that list.

`will_migrate` waits for the same list.
Its three repositories are the ones the SDD names, and a design document isn't proof that there are no others.
If the inventory finds another repository, it adds another question to the same Decision.

## The two threads

At the end of Day 1, the evidence for the two `zzt-api` threads is:

| Thread | What the documents say | Where it stands |
| --- | --- | --- |
| LDAP to Microsoft Graph | The SDD assumes the API "can leverage Graph API" for user search. The CMDB lists Active Directory. Neither mentions LDAP. | `capability_directory_lookup` has a ticket, behind `tla_access` |
| Oracle to PostgreSQL | The SDD plans for PostgreSQL, retires the Oracle database, and says ZZT will need to reach Oracle temporarily. | `capability_data_access` has a ticket, behind `tla_access` |

Both rest on what the documents intend.
Whether the code agrees is the subject of the next page, on discovery.
