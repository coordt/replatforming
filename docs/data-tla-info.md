# TLA Info

Example:
```yaml
meta:
  schema_version: 1
tla: TST
apm_id: apm0000001
business_unit: Testing
business_unit_abbr: TEST
cost_center: 1234
dr_tier: 4
app_owner: Alice Smith
app_architect: Bob Chambers
open_questions_url: https://github.com/example/replatforming/issues/30
health_notifications:
  - name: Alice Smith
    email: alicesmith@example.com
application_repos:
  reponame1: https://github.com/example/reponame1
  reponame2: https://github.com/example/reponame2
infrastructure_repos:
  - https://github.com/example/apm0000001-tst-infrastructure
isolation_zone_repo: https://github.com/example/apm0000001-tst-isolation-zone
target_regions:
  - centralus
  - eastus2
on_prem_access_required: true
deployed_networks: ...
```

This data comes from static documents and describes the TLA and the work scope.

- **tla:** Three-letter acronym for the application portfolio.
- **apm_id:** Application portfolio identifier.
- **business_unit:** Owning business unit.
- **business_unit_abbr:** Business unit abbreviation, used in tagging and CKP cluster assignment.
  The sources disagree, so a human always confirms it in the [business unit decision](../reference/decisions.yaml),
  and consumers read the decision, not this field.
- **cost_center:** Cost center code.
- **dr_tier:** Disaster recovery tier from 0 to 4.
- **app_owner:** Application owner.
- **app_architect:** Application architect.
- **open_questions_url:** Questions that require resolution before the target state can be fully populated
  and work can continue.
  The questions are tickets linked to the ticket at this URL.
  The [phase gate](data-phase-gate.md#phase-gate) checks that they are closed.
  Open question management is still experimental and will be addressed in a separate proposal.
- **health_notifications:** Name and email records for recipients of health notifications.
- **application_repos:** A mapping of repository name to URL.
  The repository name is used in other sections.
- **infrastructure_repos:** A list of infrastructure repository URLs.
  It always includes the repository named by the enforced convention in
  [`repository-naming.yaml`](../reference/repository-naming.yaml), `{apm_id}-{tla}-infrastructure`, whether or not the
  documents list it, plus any other infrastructure repositories the documents name.
- **isolation_zone_repo:** The isolation zone repository URL,
  always named by the convention in [`repository-naming.yaml`](../reference/repository-naming.yaml),
  `{apm_id}-{tla}-isolation-zone`.

  In both conventions `{apm_id}` is written as is and `{tla}` is lowercased,
  so `apm0000001` and `TST` give `apm0000001-tst-infrastructure`.
  A repository that doesn't exist yet is still recorded by its URL.
  The [readiness checks](data-readiness.md) record whether it exists.
- **target_regions:** A list of target regions, or `unknown`.
  For example, `centralus`, `eastus2`.
  Copied to `target_state.regions`.
- **on_prem_access_required:** `true`, `false` or `unknown`.
  It is `true` when the solution design document shows the application needs access to the on-prem network.
  Copied to `target_state.on_prem_access_required`.
- **deployed_networks:** A map of environment name to a map of VNet name to the `azure`
  [VNet](data-target-state.md#network-and-naming) the application is deployed into, known from the documents.
  A VNet has `subscription`, `cidr` and `subnets`, a map of subnet name to `cidr`,
  optional `delegation` and optional `description`.
  The subnet delegated to `Microsoft.App/environments` is where `aca` runs.
  It seeds the `azure` records of `target_state.networks`,
  and the [`infrastructure_deployed` task result](data-task-results.md#infrastructure_deployed) confirms it.
  It holds no `on_prem` or `ckp_cluster` records.
  Those come from `reference/networks.yaml`,
  see `on_prem_access_required` and the [ckp_cluster decision](../reference/decisions.yaml).

Typical sources of evidence for this section are:

- A Solution Design Document
- A ServiceNow CMDB entry
- A summary of a meeting
