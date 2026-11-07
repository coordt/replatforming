# Target-side existing footprint

The result of this phase is a Markdown file called `target-infra-findings.md` that is stored in `discovery-data/<tla>/`.

If the document exists, only describe repositories that are not already in the document.

Title the document `<TLA> target infrastructure findings`

Completion check:

1. Infrastructure repos include deployment target, workflow automation, and region-specific infra hints.
2. Findings call out evidence for subscriptions, networking, resource sizing, probe/security context settings when present, and backup/DR posture.
3. Remaining gaps say what artifact or owner is needed to resolve downstream `not-sure` fields.
4. Each repo section ends with a `Downstream field resolution checklist` table for foundation, sizing, and DR-related fields.
5. Shared or target-side rows may cite aggregate TLA-level evidence such as `sdd.md`, `cmdb.md`, or existing `discovery.yaml` notes when the field is not naturally owned by one repository.

For all repositories that are focused on infrastructure, including those with Helm charts or Terraform code, do the following:

- What is the deployment target. For example, Azure Container Apps (ACA) or Azure Kubernetes Service (AKS)
- What automated workflows exist. For example, GitHub workflows or Azure Pipelines
- What infrastructure is defined, for each region
  - subscription IDs
  - VNet/subnet references
  - workload profile (ACA: E4 / E8 / D-family) or node-pool SKU (AKS)
  - existing app names
- Capture any direct evidence for downstream discovery fields that often remain `not-sure`, especially `scope.foundation.*`, `container_readiness.checklist.resources_sized`, `container_readiness.checklist.probes_defined`, `container_readiness.checklist.non_root_readonly`, `scope.shared_services.backup`, and `non_lift_shift.resiliency_dr`.
- For fields like subscriptions, VNets/subnets, backup, DR, or shared platform onboarding, prefer aggregate TLA-level evidence when that is the authoritative source over forcing a repo-local citation.

For each repository, write your findings using the following template:

```markdown
## <repository name>

### Deployment target

<deployment target findings>

### Automated workflows

<list of automated workflows and what they do>

### Defined infrastructure

<defined infrastructure findings, including evidence for subscriptions, networking, sizing, probes/security contexts, backup/DR posture, and what is still missing>

### Downstream field resolution checklist

| Field | Suggested value | Evidence summary | Primary source | Next step if unresolved |
| --- | --- | --- | --- | --- |
| `scope.foundation.subscriptions.in_place` | `<yes/no/not-sure>` | <short evidence summary> | <repo file/path> | <artifact or owner if still `not-sure`> |
| `scope.foundation.vnet_subnets.in_place` | `<yes/no/not-sure>` | <short evidence summary> | <repo file/path> | <artifact or owner if still `not-sure`> |
| `scope.foundation.connectivity.in_place` | `<yes/no/not-sure>` | <short evidence summary> | <repo file/path> | <artifact or owner if still `not-sure`> |
| `scope.foundation.compute_env.in_place` | `<yes/no/not-sure>` | <short evidence summary> | <repo file/path> | <artifact or owner if still `not-sure`> |
| `scope.foundation.cicd.in_place` | `<yes/no/not-sure>` | <short evidence summary> | <repo file/path> | <artifact or owner if still `not-sure`> |
| `container_readiness.checklist.resources_sized` | `<yes/no/not-sure>` | <short evidence summary; use `no` when no container/image build path exists yet> | <repo file/path or tla-level artifact> | <artifact or owner if still `not-sure`> |
| `container_readiness.checklist.non_root_readonly` | `<yes/no/not-sure>` | <short evidence summary; use `no` when no container/image build path exists yet> | <repo file/path or tla-level artifact> | <artifact or owner if still `not-sure`> |
| `non_lift_shift.resiliency_dr.applies` | `<yes/no/not-sure>` | <short evidence summary> | <repo file/path> | <artifact or owner if still `not-sure`> |
| `scope.shared_services.backup` | `<yes/no/not-sure>` | <short evidence summary> | <repo file/path> | <artifact or owner if still `not-sure`> |
```
