---
name: dependency_upgrade
description: Upgrade one repository's dependencies past the end-of-life versions in the EOL inventory. Use for the dependency_upgrade task.
---

# Dependency upgrade

Follow [contract.md](contract.md) for the inputs check, the baseline, the branch and the report.
This skill is the change in step 3, scoped to the `dependency_upgrade` readiness check:
the dependencies are past the end-of-life versions in the EOL inventory.
Keep the repository's Java release and Spring Boot line as they are.

## Targets

Each item the EOL inventory lists for this repository moves to a supported version on the same Java release.
A framework line change is a blocker unless the plan names it.

## Steps

1. Read `data/<tla>/evidence/inventory-java.md`
   (see [inventory-java](../investigation/inventory-java.md)) and `data/<tla>/evidence/inventory-eol.md`.
   List the EOL items for this repository; none means `not_needed`.
2. Choose a version for each item with [dependencies](java/dependencies.md), owning BOM first,
   and apply [remediation](java/remediation.md).
3. Make the change and compare the resolved dependency graph before and after.
4. Validate with [host validation](java/host-validation.md) and [verification](java/verification.md).

Done when every listed item is upgraded or has a recorded blocker, the build is green,
the discovered test count is not below the baseline, and the evidence summary is written.
