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
`application_repos` is the exception: it holds the repositories the documents name,
and then every other one that the [repository inventory](../skills/investigation/inventory-repositories.md) finds
(`evidence/inventory-repositories.md`, listed in `meta.sources`).
The infrastructure and isolation zone repositories are not application repositories.

Both repository conventions write `{apm_id}` as is and `{tla}` lowercased,
so `apm0000001` and `TST` give `apm0000001-tst-infrastructure` and `apm0000001-tst-isolation-zone`.
A repository that doesn't exist yet is still recorded by its URL.
The [readiness checks](data-readiness.md) record whether it exists.
Both follow the [naming convention](../reference/repository-naming.yaml).
A human confirms `business_unit_abbr` in the [business unit decision](../reference/decisions.yaml).

A fact that no document gives is recorded as `unknown`, where the field list below allows it.
It is filled by adding evidence that contains it and running extraction again, not by editing `tla_info.yaml`.
No Decision or readiness check asks for `cost_center`,
so while it is `unknown` `rp-schema readiness` prints it as a note
and [discovery is not complete](data-phase-gate.md#discovery-complete).

<!-- rp-schema:fields TlaInfo -->
<!-- rumdl-disable MD013 -->
<a id="tlainfo"></a>

- **meta:** Standard metadata section: the schema version and the evidence used. See `ExtractedMeta`.
- **tla:** Three-letter acronym for the application portfolio.
- **apm_id:** Application portfolio identifier.
- **business_unit:** Owning business unit.
- **business_unit_abbr:** Business unit abbreviation, used in tagging and CKP cluster assignment. The sources disagree, so a human always confirms it in the business unit decision; consumers read the decision, not this field. May be `unknown`.
- **cost_center:** Cost center code. May be `unknown`.
- **dr_tier:** Disaster recovery tier, from 0 to 4. One of `0`, `1`, `2`, `3`, `4`.
- **app_owner:** Application owner.
- **app_architect:** Application architect. May be `unknown`.
- **health_notifications:** Name and email records for recipients of health notifications. See [`HealthNotification`](data-tla-info.md#healthnotification).
- **application_repos:** Map of repository name to URL. The repository name is used in other sections.
- **infrastructure_repos:** Infrastructure repository URLs. Always includes the repository named by `reference/repository-naming.yaml`, plus any others the documents name.
- **isolation_zone_repo:** The isolation zone repository URL, named by `reference/repository-naming.yaml`.
- **target_regions:** List of target regions. Copied to `target_state.regions`. May be `unknown`.
- **on_prem_access_required:** `true` when the solution design document (SDD) shows the application needs access to the on-prem network. Copied to `target_state.on_prem_access_required`. May be `unknown`.
- **deployed_networks:** Map of environment name to a map of VNet name to the `azure` virtual network the application is deployed into, known from the documents. Holds no `on_prem` or `ckp_cluster` records. Optional. See [`DeployedNetwork`](data-tla-info.md#deployednetwork).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

## Health notification

<!-- rp-schema:fields HealthNotification -->
<!-- rumdl-disable MD013 -->
<a id="healthnotification"></a>

- **name:** Recipient name.
- **email:** Recipient email address.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

## Deployed networks

`deployed_networks` sources the `azure` records of `target_state.networks`.
An environment without an entry takes them from the
[`infrastructure_deployed` task result](data-task-results.md#infrastructure_deployed).
The `on_prem` and `ckp_cluster` records come from `reference/networks.yaml`,
see `on_prem_access_required` and the [ckp_cluster decision](../reference/decisions.yaml).
The VNets are the `azure` [VNets](data-target-state.md#network-and-naming) described there.

<!-- rp-schema:fields DeployedNetwork -->
<!-- rumdl-disable MD013 -->
<a id="deployednetwork"></a>

- **subscription:** The Azure subscription. May be `unknown`. Optional.
- **cidr:** Address range of the VNet. May be `unknown`. Optional.
- **subnets:** Map of subnet name to subnet. Optional. See [`DeployedSubnet`](data-tla-info.md#deployedsubnet).
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

<!-- rp-schema:fields DeployedSubnet -->
<!-- rumdl-disable MD013 -->
<a id="deployedsubnet"></a>

- **cidr:** Address range of the subnet. May be `unknown`. Optional.
- **delegation:** The Azure service the subnet is delegated to. A free string; the subnet delegated to `Microsoft.App/environments` is where `aca` runs. Optional.
- **description:** What the subnet is for. Optional.
<!-- rumdl-enable MD013 -->
<!-- /rp-schema -->

Typical sources of evidence for this section are:

- A Solution Design Document
- A ServiceNow CMDB entry
- A summary of a meeting
