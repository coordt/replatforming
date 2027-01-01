# Decisions

[Discovery](./2-discovery.md) ended with a description of the application and 17 questions.
This page is where people answer them.
Each answer unlocks more questions, until `target_state.yaml` says what ZZT will look like on CKP.

By the end of Day 17, ZZT has answered every question.
Anything still empty in the target state gets filled in by later tasks.

| Step | Goes in | Comes out | Who acts |
| --- | --- | --- | --- |
| [1. How a question is answered](#how-a-question-is-answered) | A ticket with suggestions | Answers in `decisions/` | BSC engineer, application owner |
| [2. The first questions](#the-first-questions) | `current_state.yaml` | What migrates, where to, and what happens to each capability | Application owner |
| [3. When discovery can't find a fact](#when-discovery-cant-find-a-fact) | `unknown` addresses | `network-addresses.md`, updated `current_state.yaml` | BSC engineer, Network team, extraction agent |
| [4. The questions that follow](#the-questions-that-follow) | The first answers | Identity, configuration, sizing and infrastructure | Application owner |
| [5. The data](#the-data) | A profile of the data stores | `data_storage` answers | Database Services, application owner |
| [6. The target state](#the-target-state) | All the answers | `target_state.yaml`, `plan.yaml` | Target-state agent, planner, Ariad |

The files that this stage added or changed are in [`zzt/3-decisions/`](./zzt/3-decisions/).

## How a question is answered

Every Decision has a file in [`decisions/`](./zzt/3-decisions/decisions/) with two parts.
The target-state agent writes `suggestions`, and only a person writes `answers`.
An answer records who gave it.

A suggestion is the usual answer, worked out from the evidence.
The person accepts it or changes it, and accepting is a choice too: nothing counts until it is in `answers`.
If the facts behind a suggestion change later, the answer goes stale and has to be confirmed again.

The BSC engineer goes through each ticket with Morgan Chen, the application owner.
ZZT is a made-up application, so the answers are too.

## The first questions

On Day 7 they answer the 17 questions.

### What migrates, and where

| Question | Suggestion | Answer |
| --- | --- | --- |
| Which repositories migrate? | The three in the SDD | Accepted: `zzt-api`, `zzt-facade-api` and `zzt-ui`, each with a new mirror repository |
| Which platform and environments? | `ckp`, with `DEV`, `UAT` and `PROD` | Accepted |
| Which business unit? | None | `PLACEHOLDER-BU`, the only one the network reference knows |

The target environments are not the current names.
ZZT calls them `system`, `uat` and `prod`, and `environment_mapping` records that `DEV` replaces `system`.
The organization's network and sign-in references use `DEV`, `UAT` and `PROD`, so everything from here on does too.

### What happens to each capability

Eight of the nine suggestions are accepted.
The ninth is `resilience`, where the suggestion is Resilience4j.
Only the gateway uses Hystrix, and the gateway isn't migrating, so the answer is `retire`:

```json
"capability_disposition.resilience": {
  "disposition": "retire",
  "reason": "Only the gateway uses Hystrix, and it does not migrate."
}
```

The gateway's time limits are still listed under `edge_routing`.

## When discovery can't find a fact

Some things aren't in any repository or document.
Discovery doesn't guess them.
It writes `unknown`, and [`current_state.yaml`](./zzt/2-discovery/current_state.yaml) still has many of those at the end
of Day 6.

What happens next depends on what needs the fact:

| The fact | For ZZT | What happens |
| --- | --- | --- |
| Settles whether the application does something | Are the Kafka files deployed? | Discovery can't finish until somebody answers. It was settled on Day 6. |
| Is needed by the target state | The IP address of every system ZZT calls | Discovery finishes. The work that needs the address waits for it. |
| Would be useful, but nobody has it | The gateway's access logs | It stays not known, and nothing waits for it. |
| Was never recorded anywhere | The CPU each service needs | There is nothing to find. See [sizing](#sizing-and-infrastructure). |

The addresses are the second kind.
The repositories give host names, and a firewall rule needs an address and a port.
So the `integrations` suggestion copies `unknown`, with the host name beside it,
and accepting it would leave the target state without the address that the firewall request needs.

The BSC engineer doesn't type an address into the answer.
A fact about today belongs in the current state, with its evidence:

1. The engineer asks the team that knows, here the Network team.
2. The reply goes into [`evidence/network-addresses.md`](./zzt/3-decisions/evidence/network-addresses.md).
3. The commit triggers the extraction agent,
   which replaces `unknown` in [`current_state.yaml`](./zzt/3-decisions/current_state.yaml).
4. The target-state agent updates the suggestion.
5. A person accepts it.

The engineer asks on Day 7 and has the reply on Day 9.
Nothing else waits for it.

A requirement can be missing altogether, as well as a value.
The SDD says the API needs the OFSAA database, and no repository mentions it, so discovery found nothing to record.
Morgan Chen confirms that it is still needed, and adds it to `integrations` by hand with the name `OFSAA database`.
The [notes behind the answers](./zzt/3-decisions/evidence/decision-answers.md) say who confirmed it.

## The questions that follow

The first answers tell the target-state agent what else to ask.
Ariad opens ten tickets, numbers 25 to 34, and an eleventh, number 35, a day later.

### Identity: from LDAP and OES to Entra

| Decision | Answer |
| --- | --- |
| `ldap_attributes` | `cn`, `mail` and `department` come from a directory lookup, as Graph's `displayName`, `mail` and `department` |
| `graph_access` | A workload identity, with the `User.Read.All` permission |
| `app_roles` | `ZZT.AdminUpdate`, `ZZT.ViewExport` and `ZZT.Home`, one for each OES path |
| `token_contract` | Version 2.0 access tokens with those roles, from `zzt-ui` and `zzt-api` |

The signed-in user's token already carries a name and an email address.
It can't be used here, because the lookups search for other people.

The organization allows only delegated access to Microsoft Graph.
The API's app registration therefore exchanges the user's token for a Graph token,
with workload identity as its credential, and the API calls Graph as that user.
`department` is outside the basic profile, so the permission is `User.Read.All`,
and an administrator has to consent to it.

### Configuration

`config` has one question for each setting in the three repositories, 129 in all.
Each suggestion says where the setting goes, and never shows its value.

| Destination | Settings | For example |
| --- | --- | --- |
| Helm value | 81 | `authorization.url` |
| Key Vault secret | 37 | `Encryptor.MasterKey` |
| Removed | 11 | The LDAP and Eureka settings, which nothing will read |

Three of the Helm values are new.
Once the lookups are answered, the agent adds `graph_host`, `authority` and `scope`, which the Graph call needs.

A setting keeps its name.
A Key Vault secret name allows only letters, digits and hyphens, so `Encryptor.MasterKey` becomes `Encryptor-MasterKey`.
Secrets reach the application as environment variables.

### Connections

Fifteen questions cover what ZZT calls, and Morgan Chen adds a sixteenth for OFSAA.

- **Retired:** the token service, single sign-on, the authorization service,
  the authorization policy service and the LDAP directory.
  Entra ID and Microsoft Graph replace them.
- **Kept:** the ten other systems, including the job scheduler and the mail relay, and OFSAA.

The routes inside ZZT, such as the browser to the UI, aren't asked here.
`edge_routing` has already settled them.

### Sizing and infrastructure

`runtime_profile` sizes each repository in each environment, from what PCF declares today:

| Repository in `PROD` | Instances | Memory | CPU request |
| --- | --- | --- | --- |
| `zzt-api` | 3 | 2 GB | `500m` |
| `zzt-facade-api` | 2 | 1 GB | `500m` |
| `zzt-ui` | 2 | 256 MB | `250m` |

PCF never declared a CPU figure, so the suggestion uses a default and says so in `assumptions`.
It is a request with no limit, so a low guess doesn't cap the application.
It should be compared with measured use once ZZT runs on CKP.

The two Java services declare no disk either, so they get Cloud Foundry's default, `1024M`.

`deployment` accepts the suggested port, 8080, and health probes.
`ckp_cluster` names a cluster for each environment, the namespace `zzt` and a host name.

`infrastructure_configurations` says which Terraform configurations to build: `core`, `aks`, `postgres`, `backup_vault`,
and for moving the data, `data_factory`, `windows_vm` and `recovery_vault`.
It is answered twice.
The database configurations aren't needed until `data_storage` says where the data goes,
so those answers go stale and are confirmed again.

## The data

`data_storage` is the only slow question: the catalog allows ten working days.
Besides the choice, each store needs evidence of how critical it is, how long it can be down,
how much it holds and how sensitive it is.

Discovery found none of that, so it is gathered the same way as the addresses,
in [`evidence/data-storage-profile.md`](./zzt/3-decisions/evidence/data-storage-profile.md).
One fact was already known.
ZZT is in DR tier 4, which the organization's [tier reference](../../reference/disaster-recovery-tiers.yaml) gives
as recovery within 72 hours, losing at most 12 hours of data.

The answer arrives on Day 17, and is the same for all three environments:

| Field | Answer |
| --- | --- |
| Disposition | `migrate` |
| Target | Azure Database for PostgreSQL flexible server, version 17 |
| Approach | Ora2Pg for the schema, then an offline copy with Azure Data Factory in a planned outage |

The outage ZZT can take, eight hours on a weekend, is what allows an offline copy.
This covers ZZT's own database.
OFSAA stays where it is.

## The target state

The agent builds [`target_state.yaml`](./zzt/3-decisions/target_state.yaml) from the answers.
What it can't fill yet is marked as waiting for a task's result:

| Still open | Marker | Filled by |
| --- | --- | --- |
| Container image paths | `pending_task_result` | `mirror_repo` |
| Token audiences | `pending_task_result` | Entra onboarding |
| Firewall flows | `pending_task_result` | Infrastructure work |

None of these is `unknown`.

The planner updates [`plan.yaml`](./zzt/3-decisions/plan.yaml).
It grows from 40 nodes to 185, because it now knows which repositories and environments to plan for:

| Status | Nodes | Which |
| --- | --- | --- |
| `complete` | 37 | `tla_access`, the 18 investigations, `policy_exceptions` and every Decision |
| `planned` | 3 | `infrastructure_repo`, `infrastructure_scaffold` and `checkmarx_onboarding` |
| `waiting_on_inputs` | 145 | Everything that depends on those |

Ariad opens tickets 36 and 37 for the two infrastructure tasks.

## The two threads

| Thread | Decided | What is left |
| --- | --- | --- |
| LDAP to Microsoft Graph | Replace. Three attributes, delegated access, `User.Read.All` | Capture how the lookups behave today, then rewrite them |
| Oracle to PostgreSQL | Migrate to PostgreSQL 17 with an offline copy | Get the real table definitions, convert the queries and move the data |

The next page, on planning, turns those 185 nodes into an order of work.
