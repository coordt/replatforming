# End-of-life and end-of-support items

This inventory investigation writes `data/<tla>/evidence/inventory-eol.md`.
It records inventory facts only and never chooses a target (ADR 0022).

If the document exists, update existing repository entries as needed
(refresh versions/lifecycle sources) and add any newly discovered repositories; avoid duplicating unchanged sections.

Title the document `<TLA> EOL and end-of-support items`

If possible, use the `cgc-cli` skill (`../cgc-cli/SKILL.md` in this repository) for easier discovery.

Its purpose is to inventory specific runtime, framework, and platform items that are end of life, out of vendor support,
or retired enough that they should be upgraded or replaced during Azure migration.

Some components here, such as Hystrix, Ribbon and Eureka,
also appear in the resilience and service-discovery capability investigations.
This inventory records a component's **lifecycle status**;
a capability investigation records it as a **mechanism** that feeds a `capability_disposition` item.

`data/<tla>/tla_info.yaml` is the authoritative repository scope.
Search each repository it lists, checked out under `workspace/`.
Prefer build files, manifests, dependency catalogs, Java annotations, application config, Dockerfiles,
and CI/workflow files.

At minimum, check for these categories:

- Java runtime versions that are below the Azure target baseline
- Spring Boot versions that are out of support or materially behind the target baseline
- Build tool versions, such as the Gradle wrapper, Maven version and the compiler and test plugins,
  and the JDK vendor and patch where a file states them
- Spring Cloud Config Server or Config Client usage
- Netflix OSS retired components such as Zuul 1, Hystrix, Ribbon, and Eureka Server
- Spring Cloud Connectors / PCF-specific auto-wiring libraries
- PCF-only operational dependencies such as `VCAP_SERVICES`, user-provided services, route-services,
  buildpack cert injection, or `cf ssh`
- Any other dependency or runtime that the repo clearly pins to an end-of-life or unsupported major version

For each item that is found:

1. Name the item and the repository.
2. Quote the local evidence with a file path and line number.
3. Determine the current version or current usage from source.
4. After identifying the current version or usage,
   search for an authoritative vendor or project source and confirm whether the item is end of life, out of support,
   retired, or still supported.
5. Record the lifecycle-status source as evidence.
   If lifecycle status cannot be confirmed from a trustworthy source,
   write `Lifecycle status: Unknown` and do not claim the item is EOL.
6. State why the confirmed or suspected lifecycle posture matters for Azure migration.
7. If possible, note the current/latest supported replacement or target version from an official vendor source.
8. If no authoritative latest version can be confirmed, write `Latest version or target: Unknown` rather than guessing.

Document each repository using the following template:

```markdown
## <repository name>

- EOL items found:
  - <item>: <current version or usage>
    - Evidence: <file path and line>
    - Lifecycle status: <Confirmed EOL / Confirmed end of support / Supported / Unknown>
    - Lifecycle evidence source: <official source citation or Unknown>
    - Migration impact: <why the lifecycle posture or coupling matters>
    - Latest version or target: <latest supported version, replacement, or Unknown>
    - Latest-version source: <official source citation or Unknown>
- Unknowns: <missing files, unresolved versions, or `None`>

```

If no EOL or end-of-support items are found for a repository, replace the `EOL items found` block with a single line:

```markdown
- No EOL/end-of-support items found.
```

Cross-repo summary expectations:

- Call out repeated estate-wide items, such as Java 8 or Spring Boot 2.x, in a short summary section at the top.
- Separate version upgrades from architectural replacements.
  Example: Java 8 -> Java 21 is a version upgrade;
  replacing Hystrix with another resilience mechanism is an architectural change.
- If a repo already has an Azure variant, still document lingering EOL items if they remain in that Azure repo.
- Do not label an item as EOL or end-of-support unless that status is confirmed by a cited lifecycle source.
  If the repo evidence is clear but the lifecycle reference is missing,
  keep the item in the findings and mark lifecycle status as unknown.

Completion check:

1. Each in-scope repo has either EOL findings or an explicit no-findings statement.
2. Every finding includes lifecycle evidence or marks lifecycle status as unknown.
3. Version upgrades and architectural replacements are separated in the summary.

Use normalized citations in findings:

`[source:<type>|path:<workspace-relative-path>|ref:<line-or-anchor>|observed:<YYYY-MM-DD>]`

Allowed `type` values:

- `repo-file`
- `tla-artifact`
- `sdd`
- `cmdb`
- `user-statement`
- `owner-decision`
