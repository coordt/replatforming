# Discovery

[Intake](./1-intake.md) ended with 23 tickets and nobody having opened the application's code.
Discovery opens it.
Agents read every repository, people answer what the code can't,
and the result is one file that describes the application as it is today.

By the end of Day 6, ZZT has six repositories instead of three, a `current_state.yaml`,
and 17 questions for people to decide.
Nothing has been decided yet.

| Step | Goes in | Comes out | Who acts |
| --- | --- | --- | --- |
| [1. The repositories open](#the-repositories-open) | `tla_access` ticket, the organization's repository list | `inventory-repositories.md`, updated `tla_info.yaml` | BSC team, investigation agent, extraction agent |
| [2. The investigations](#the-investigations) | Six repositories, the SDD, the CMDB record | 17 reports in `evidence/` | Investigation agents, run by BSC |
| [3. What the code can't say](#what-the-code-cant-say) | The reports' unknowns | `discovery-answers.md`, updated reports | BSC engineer, application team, platform teams |
| [4. The current state](#the-current-state) | All the evidence | `current_state.yaml`, `readiness.yaml` | Extraction agent |
| [5. New questions](#new-questions) | `current_state.yaml` | `decisions/`, `target_state.yaml`, `plan.yaml`, one ticket | Target-state agent, planner, Ariad |

The files that discovery added or changed are in [`zzt/2-discovery/`](./zzt/2-discovery/).
The reports carry 28 December 2026, the date the investigations really ran.

## The repositories open

On Day 4 the BSC team closes the `tla_access` ticket.
The BSC engineer checks that the repositories, safes and policies open,
and records it in [`evidence/readiness/tla_access.yaml`](./zzt/2-discovery/evidence/readiness/tla_access.yaml).

`inventory_repositories` runs first, to find out whether the SDD's three repositories are all there are.
It lists every repository in the organization whose name starts with `apm9999999-zzt-`, ignoring case,
and asks the application team about any that don't follow the naming convention.

There are [six](./zzt/2-discovery/evidence/inventory-repositories.md):

| Repository | In the SDD | What it is |
| --- | --- | --- |
| `zzt-api` | Yes | The main REST API: Spring Boot 2.1 on Java 8, with Oracle |
| `zzt-facade-api` | Yes | A smaller REST API: Spring Boot 2.1 on Java 8, with Oracle |
| `zzt-ui` | Yes | The browser client: React 17, served as static files |
| `zzt-eureka-server` | **No** | The service registry: Netflix Eureka |
| `zzt-zuul-server` | **No** | The gateway: Netflix Zuul 1 |
| `zzt-restapi-client` | **No** | A script that deploys a REST testing tool. It has no source code. |

This page leaves the `apm9999999-` prefix off repository names.

The commit triggers the extraction agent,
which adds the three new repositories to [`tla_info.yaml`](./zzt/2-discovery/tla_info.yaml).
The listing is the evidence, so nobody has to approve that.
Whether the three should migrate becomes three more questions in `will_migrate`.

## The investigations

The other 17 investigations now know which repositories to read.
Each is a skill in `skills/investigation/`, run by an agent that starts with a clean context.
It writes one report, and every finding in it names a file and a line.

- **Six inventories** collect facts: description, configuration, dependencies, end-of-life status,
  Java usage and deployment.
- **Eleven capability investigations** each look for one thing the code does, such as directory lookup or messaging.
  Eight of them wait for the configuration inventory.

The inventories run on Day 4 and the capability investigations on Day 5.
An investigation says what it saw.
It never recommends a replacement, because that is a Decision.

### What each repository does

Each capability report ends with a small YAML block that gives every repository's status:

| Capability | `api` | `facade-api` | `ui` | `eureka-server` | `zuul-server` | `restapi-client` |
| --- | --- | --- | --- | --- | --- | --- |
| `security` | Active | Active | – | **Unknown** | Active | – |
| `directory_lookup` | **Unknown** | **Unknown** | – | – | – | – |
| `data_access` | Active | Active | – | – | – | – |
| `edge_routing` | – | – | – | – | Active | – |
| `service_discovery` | Active | Active | – | – | Active | – |
| `configuration_loading` | Active | Active | – | Active | Active | Active |
| `resilience` | – | – | – | – | Active | – |
| `application_logging` | Active | Active | **Unknown** | Active | Active | – |
| `health_reporting` | Active | Active | Active | Active | Active | Active |
| `messaging` | **Unknown** | – | – | – | – | – |
| `schema_migration` | – | – | – | – | – | – |

A dash means that the agent looked and found nothing.
"Unknown" means that the source doesn't settle it.
Discovery can't finish while one is left.

The agents settle doubtful cases by the same [rules](../../skills/investigation/capability-rules.md),
so two that look like unknowns aren't:

- **A repository that only deploys someone else's artifact** has a capability only if its own files configure it.
  So `zzt-restapi-client` has no `security`, `resilience` or `application_logging` of its own.
- **A role check that only hides a button** isn't `security`.
  The UI's checks are recorded as authorization rules instead, because the API may need the same rules later.

### What stands out

ZZT runs in three environments: `system`, `uat` and `prod`.

- **Everything on the server side is out of support.**
  All four Spring services use Spring Boot 2.1, and Zuul 1 and Hystrix are retired.
  Of 84 dependency versions, 23 are at end of life and 6 at end of support.
  Another 38 have no known status, mostly internal libraries and the UI's unpinned packages.
- **Nothing is ready for a container.** No repository has a Dockerfile.
  The four Spring services do log to the console already, and none keeps files that have to survive a restart.
- **The API checks permission on three URL prefixes only.**
  They are `/api/access-roles`, `/api/export-jobs` and `/api/home`.
  Reading the code suggests that every other route accepts a request with no token at all.
  Nobody ran the application to confirm it, so the report asks for a test.
- **The UI's roles protect nothing.**
  Its five roles hide buttons in the browser, and the API never checks them.
- **Manifests and build files disagree.**
  The API's manifest asks for one instance in `system`, and its build file asks for two.

### Who calls what

The gateway is the hardest part to read from source, because its routes don't match its callers:

| The UI calls | The gateway routes | What the source shows |
| --- | --- | --- |
| `/zzt-api/...` | `/api/...` | No configured route matches. Zuul may add one by itself for each registered service. |
| `/zzt-facade-api/...` | `/facade/...` | The same. One of the UI's two links goes to a page the facade doesn't have. |
| `/zzt-gateway/...` | None | No repository serves it, and the UI gets its session from it. |

The gateway also looks for a service called `zzt-api`, and the API registers under another name.
So the source can't say whether the gateway carries any traffic.
The report asks the platform team for its access logs, which would settle it.

### Where the code and the documents disagree

| Topic | The documents say | The code says |
| --- | --- | --- |
| Repositories | Three | Six |
| LDAP | Nothing | The API has three directory lookups |
| Database | One Oracle database, and a "ZZT DB (Temp)" | Two Oracle addresses in each environment, and nothing called "Temp" |
| OFSAA database | The API needs to reach it | No repository mentions it |
| Sign-in today | Ping and Active Directory | OAuth tokens checked by a remote service. Nothing names Ping. |
| Messaging | Nothing | Three Kafka Connect files that nothing deploys |

## What the code can't say

An agent that isn't sure writes `unknown` and names who could answer.
Five capability entries are `unknown`, and several other findings raise questions too.
On Day 5 the BSC engineer collects those and the other questions into one list and sends it out.
The answers arrive on Day 6, the following Monday,
and go into [`discovery-answers.md`](./zzt/2-discovery/evidence/discovery-answers.md):

| Question | Answer | What changes |
| --- | --- | --- |
| Are the API's LDAP lookups used? | Yes, to show user profile information: name, email address and department | `directory_lookup` is active |
| Does the facade use LDAP? | No, the settings are left over | Absent |
| Are the Kafka files deployed? | No, they are from a trial | `messaging` is inactive |
| Who calls the facade? | Only the API. The UI's two calls to it have to go through the API. | The facade is recorded as internal |
| One Oracle database or two? | One, Oracle 19c, with two addresses. "Temp" is the same database during the move. | One data store per environment |
| Does the registry ask for a sign-in? | No, the settings are left over | `security` is inactive there |
| Where do the UI's server logs go? | To the console | `application_logging` is active |
| Is the gateway in production? And the REST client? | The gateway is. The REST client is only in `system` and `uat`. | Both are recorded that way |
| Can we have the gateway's access logs? | Requested, not received | Usage stays not known, which doesn't hold discovery up. |

ZZT is a made-up application, so these answers are too, and the file says so at the top.

The engineer updates the four reports that change.
Each gets a "Settled after the first run" section, and the original findings stay as they were.
No `unknown` status is left.

## The current state

The new evidence triggers the extraction agent.
It turns 19 files into one: [`current_state.yaml`](./zzt/2-discovery/current_state.yaml).
Each part has a source:

| Part | Comes from | For ZZT |
| --- | --- | --- |
| `repositories` | Most of the reports | Six, with their capabilities, configuration, lookups and permission rules |
| `dependency_lifecycles` | `inventory-dependencies.md` | 84 dependency versions |
| `data_storage` | `capability-data-access.md`, the answers | One Oracle database in each environment |
| `integrations` | Several capability reports, the answers | 3 inbound and 15 outbound connections, each with its host names |
| `environments`, `deployment`, `runtime_profile` | `inventory-deployment.md`, the answers | Three environments, with the REST client missing from `prod` |

A capability is copied only if its report says `present` and `active`.
That leaves nine for ZZT, because nothing uses `messaging` or `schema_migration`.

For configuration, the file records where each value comes from and which code reads it.
It never records the value.
The API has 69 configuration records, and 23 of them are treated as secrets.

Some values are still `unknown`, and that is allowed.
Nobody has measured CPU use or peak load, and the repositories give host names but not IP addresses.
The Decisions that need those values will ask for them.

## New questions

`current_state.yaml` now exists, so the target-state agent can ask much more than it could on Day 1.
Four Decisions hold 17 questions:

| Decision | Questions | Suggestions |
| --- | --- | --- |
| `will_migrate` | 6 | Yes for the three repositories in the SDD. No for the three that only the listing found. |
| `capability_disposition` | 9 | One for each capability, below |
| `target_platform` | 1 | `ckp`, now with `DEV`, `UAT` and `PROD`, mapped from `system`, `uat` and `prod` |
| `business_unit` | 1 | Still none |

`capability_disposition` asks what happens to each thing the application does.
It covers all six repositories, not only the ones that will migrate: if the gateway is retired,
somebody still has to decide what does its work.

| Capability | Today | Suggestion |
| --- | --- | --- |
| `security` | NTAppSec, OES, OAuth tokens | Replace with Entra ID |
| `directory_lookup` | LDAP | Replace with Microsoft Graph |
| `data_access` | JPA | Keep |
| `edge_routing` | Zuul | Replace, one route at a time |
| `service_discovery` | Eureka, Ribbon | Replace with Kubernetes DNS |
| `configuration_loading` | PCF bound services | Replace with the platform's configuration |
| `resilience` | Hystrix | Replace with Resilience4j |
| `application_logging` | Console | Replace with console logging, which it already does |
| `health_reporting` | Actuator, PCF port check | Replace with probe endpoints |

These are only the catalog's usual answers, and a person can choose differently.
`resilience` is a likely case.
Only the gateway uses Hystrix, so if the gateway goes, there may be nothing left to replace.

### One gateway, three replacements

No single product replaces Zuul here, so `edge_routing` gets a suggestion for each route.
The rule looks at who calls what:

| Route | Caller | Suggestion |
| --- | --- | --- |
| Browser to `zzt-ui` | People | `kubernetes_ingress` |
| `zzt-ui` to `zzt-api` | A user interface | `central_apim` |
| `zzt-api` to `zzt-facade-api` | Another service of the same TLA | `cluster_internal`, with no way in from outside |

Only an API that a user interface or another TLA calls goes through Central API Management.
The facade stays internal, so the UI's two direct links to it have to become calls to `zzt-api`.

Zuul also does things that none of the three will do.
The suggestion lists them, so that nobody drops one by accident:

| What Zuul does | Settled in |
| --- | --- |
| Removes cookies from requests and responses | `edge_routing` |
| Times out after 5 seconds to connect or 30 seconds to read | `edge_routing` |
| Times out a whole request after 40 seconds | `edge_routing` |
| Issues a CSRF token | `security` |
| Sets the content security policy | `security` |
| Validates HTTP methods and headers | `security` |

### The plan

The planner updates [`plan.yaml`](./zzt/2-discovery/plan.yaml).
It still has 40 nodes, because no one has said which environments and repositories to plan for:

| Status | Nodes | Which |
| --- | --- | --- |
| `complete` | 22 | `tla_access`, the 18 investigations, `policy_exceptions`, and two Decisions |
| `planned` | 5 | `capability_disposition`, `will_migrate`, `target_platform`, `business_unit`, `checkmarx_onboarding` |
| `waiting_on_inputs` | 13 | The other 11 Decisions, `infrastructure_repo` and `infrastructure_scaffold` |

The two complete Decisions had nothing to ask.
ZZT has no external users, so `external_user_identity` is done.
No lookup uses the old directory key, so `identity_crosswalk` is too.

Ariad creates one new ticket, number 24, for `capability_disposition`.
The other four planned nodes have had theirs since Day 1.

## The two threads

| Thread | What the code says | Where it stands |
| --- | --- | --- |
| LDAP to Microsoft Graph | Three lookups in one class, `DirectoryLookup` | `directory_lookup` waits for a decision. Microsoft Graph is suggested. |
| Oracle to PostgreSQL | 20 entities and 14 Oracle queries | `data_storage` can't be asked until `target_platform` is answered |

### LDAP to Microsoft Graph

Intake knew only that the SDD wanted Microsoft Graph for user search.
Now `current_state.yaml` has the exact behavior to replace:

```yaml
name: find-profile
entrypoint: DirectoryLookup.findProfile
caller: UserProfileService.directoryProfile
purpose: Show a person's profile information.
search_key: mailNickname
filter: (&(objectClass=user)(mailNickname={userId}))
attributes_consumed:
- cn
- mail
- department
```

The other two lookups search by the start of a name and by department.
All three ask the directory for nine attributes, and the application shows three.
Only those three will need an equal in Microsoft Graph.

Methods such as `directoryProfile` wrap the lookups, but nothing in the repository puts those methods to use.
Going by the code alone, the lookups would have been retired and the profile page would have lost its data.
That is why the report said `unknown` and a person was asked.

Two details would be easy to lose in the move:

- A failed search throws away the entries already read, and nothing retries it.
- No test runs a search, so the current behavior has to be captured before it changes.

### Oracle to PostgreSQL

The API has 20 entities and 19 repositories on the Oracle schema `ZZTDBO`.
The facade has its own tables in the same schema.

Four findings will shape the move:

- **The API's 14 hand-written queries aren't called or tested.**
  They name the Oracle schema directly, and most use Oracle functions.
  Someone should ask whether they are needed before converting them.
- **Every key comes from an Oracle sequence.**
  The sequences have to move with the data.
- **No migration scripts exist.**
  The only table definitions are for a test database, so the real ones have to come from Database Services.
- **The API opens a new database connection each time it needs one.**
  A connection pool is configured, but the code doesn't use it.

The next page, on decisions, starts with 17 questions and the people who answer them.
