# Decisions

The full entries (trigger, schema, suggestion, sections, rules) are in [decisions.yaml](decisions.yaml), starting with `business_unit` and `ckp_cluster`.

One decision per file in `decisions/`, and one ticket per decision.

- `will_migrate`: Which existing app repos are we migrating?
- `target_platform`: To which Azure platform (`aca` or `ckp`) are we migrating, and with which environments?
- `business_unit`: Which business unit abbreviation do we use for tagging and CKP cluster assignment?
- `ckp_cluster`: Which cluster, hostnames, and namespace does the application use in each environment? Raised only for `ckp`.
- `config`
    - Which ones are secret?
    - Which ones should be migrated?
    - Where are the migrated items being migrated to?
- `ldap_attributes`: LDAP to MS Graph attribute assignment
- `directory_lookup`: How do we call Microsoft Graph, and with which permissions?
- `authorization`: OES resource URL to App Role assignment
- `infrastructure`: Which repositories and infrastructure configurations do we need?
- `runtime_profile`: How do we size each repository in each environment?
- `data_storage`: Where does each data store go, and how does its data move?
- `integrations`: Which integrations do we keep, reroute, or retire?
