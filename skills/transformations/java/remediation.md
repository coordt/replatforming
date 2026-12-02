# EOL and vulnerability remediation

Use this policy during dependency selection and validation.
Replace EOL components and fix known vulnerabilities at every severity, including missing or conflicting ratings.
Advisory identifiers include CVE, GHSA and ecosystem-specific IDs;
deduplicate aliases without dropping any affected component/version occurrence.
Scope is the readiness check of the transformation skill: fix what blocks its target,
and leave the rest to `dependency_upgrade`.

## Select and implement fixes

1. Inventory the effective runtime and test graphs, build launchers and plugins with their transitives,
   annotation processors, embedded/shaded code, agents, the selected JDK, and project-owned deployment/container inputs.
   Follow the file scope into resolved artifacts; a lexical exclusion is not a security exemption.
   Record absent component categories explicitly.
2. Establish lifecycle status from the exact vendor/project release line.
   Maintenance-only does not automatically mean EOL.
   Record support dates and applicable distributions;
   commercial backports need verified entitlement and advisory evidence.
   Unknown support stays incomplete, never assumed supported.
3. Compare resolved versions against current advisory data.
   Prefer the least disruptive supported secure combination, starting with compatible patches.
   Fix the owning BOM/platform/plugin/distribution before forcing a transitive version;
   inspect shaded/embedded copies and actual execution classpaths.
4. Necessary major upgrades and the API,
   test and packaging changes they bring are in scope when they stay inside the task's targets.
   Never switch the Java target, weaken security, delete test assertions or change production data to get a pass.
   When a pin, the target or a repository constraint prevents remediation, write a blocker with the affected version,
   owning component, attempted route and concrete alternatives.
5. After each coherent change, run focused checks.
   Validate the final clean build, the original tests, API contracts and affected packaging/startup.
   Resolve graphs and rescan final artifacts; a build pass or version edit alone does not close a finding.
   Keep pre-change scan results and failed attempts.
6. Stop when every applicable finding is fixed or has a concrete blocker
   (no supported fix, incompatible pin/major, unavailable evidence or environment).
   Do not repeat unchanged scans or speculative upgrades.

## Evidence

Each finding records its id, kind (`eol` or `vulnerability`), component, affected version, status
(`open`, `fixed`, `not_affected`) and the replacement version or removal.
The evidence summary lists these; full scanner output stays outside the repository.

- A `fixed` finding needs post-change resolved-version, test and rescan evidence.
- `not_affected` needs vendor or advisory applicability evidence.
  Test scope, an unexecuted plugin, a low score or a speculative reachability claim does not dismiss an advisory.
- Advisory coverage is complete only when it names the date checked, the source, and which of runtime, test, build,
  processors, agents and containers it covered.
  Unknown or stale support, or incomplete coverage, is a blocker.
- Keep unresolved findings in the summary; never delete them to look clean.
