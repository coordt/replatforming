# Component remediation

Use this guidance during dependency selection and validation.
Replace EOL components and fix components that are incompatible with the target Java and Spring Boot.
Vulnerability and CVE remediation is out of scope; leave it to `dependency_upgrade`.
Scope is the readiness check of the transformation skill: fix what blocks its target,
and leave the rest to `dependency_upgrade`.

## Select and implement fixes

1. Inventory the effective runtime and test graphs, build launchers and plugins with their transitives,
   annotation processors, embedded/shaded code, agents, the selected JDK, and project-owned deployment/container inputs.
   Follow the file scope into resolved artifacts.
   Record absent component categories explicitly.
2. Establish lifecycle status from the exact vendor/project release line.
   Maintenance-only does not automatically mean EOL.
   Record support dates and applicable distributions; commercial backports need verified entitlement evidence.
   Unknown support stays incomplete, never assumed supported.
3. Find components that do not support the target Java or Spring Boot.
   Prefer the least disruptive compatible combination, starting with compatible patches.
   Fix the owning BOM/platform/plugin/distribution before forcing a transitive version;
   inspect shaded/embedded copies and actual execution classpaths.
4. Necessary major upgrades and the API,
   test and packaging changes they bring are in scope when they stay inside the task's targets.
   Never switch the Java target, delete test assertions or change production data to get a pass.
   When a pin, the target or a repository constraint prevents remediation, write a blocker with the affected version,
   owning component, attempted route and concrete alternatives.
5. After each coherent change, run focused checks.
   Validate the final clean build, the original tests, API contracts and affected packaging/startup.
   Resolve graphs again; a build pass or version edit alone does not close a finding.
   Keep failed attempts.
6. Stop when every applicable finding is fixed or has a concrete blocker
   (no supported fix, incompatible pin/major, unavailable evidence or environment).
   Do not repeat unchanged checks or speculative upgrades.

## Evidence

Each finding records its id, kind (`eol` or `incompatible`), component, affected version, status
(`open`, `fixed`, `not_affected`) and the replacement version or removal.
The evidence summary lists these; full tool output stays outside the repository.

- A `fixed` finding needs post-change resolved-version and test evidence.
- `not_affected` needs vendor or compatibility evidence.
- Unknown or stale support is a blocker.
- Keep unresolved findings in the summary; never delete them to look clean.
