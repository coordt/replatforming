# Java inventory

This inventory investigation writes `data/<tla>/evidence/inventory-java.md`.
It records inventory facts only and never chooses a target (ADR 0022).
The facts come from the assess stage of the `java-renew` skill
(`../java-renew/SKILL.md` in this repository); later Java transformations read them instead of re-assessing.

If the document exists, update existing repository entries as needed
(rerun the tool, refresh findings and roles)
and add any newly discovered repositories; avoid duplicating unchanged sections.

Title the document `<TLA> Java inventory`

If possible, use the `cgc-cli` skill (`../cgc-cli/SKILL.md` in this repository) for easier discovery.

`data/<tla>/tla_info.yaml` is the authoritative repository scope.
Search each repository it lists, checked out under `workspace/`.
A repository with no Java sources or build files gets a section that says so.

## Scope

Record only what the other inventories do not own:

- Java, Spring Boot and Gradle versions and their lifecycle belong to `inventory-eol.md`.
- Declared and resolved dependencies and the BOM or parent that owns a version belong to `inventory-dependencies.md`.

Write the finding, role, entrypoint or owner here, and cite those documents instead of repeating their facts.

## Lexical hazards

For each repository, run the tool read-only against its checkout and keep the JSON out of the document body:

```sh
uv run --project tools/java-renew java-renew inventory --root workspace/<repository> > <scratch>/<repository>.json
```

Each finding has `rule`, `severity`, `path`, `line` and `message`.
Copy every finding to the repository's table with its file and line.
The scan is lexical and comments can match, so a finding is a place to look, not proof of use.
No findings is not a clean bill of health.
The exit status is 1 and `scan_complete` is false when files could not be read;
list each entry of `warnings` under `Unknowns` and do not report the scan as complete.

## JDK roles

Per module (`.` for a single-module repository), record the JDK that fills each role, with a citation:

| Role | Where to look |
| --- | --- |
| Launcher | The JDK that runs the build: wrapper and CI setup, `JAVA_HOME`, `.sdkmanrc`, `.tool-versions`, `.java-version` |
| Compiler | Maven toolchains and compiler plugin, Gradle `java.toolchain`, `sourceCompatibility` and `targetCompatibility` |
| Release | `maven.compiler.release`, `<release>`, `options.release`, `-source`/`-target` |
| Test JVM | Surefire/Failsafe `jvm` and `argLine`, Gradle `test` `javaLauncher`, CI test jobs |
| Deploy JVM | Dockerfile base image, startup scripts, service units, buildpack or manifest settings, application-server configuration |

Record `Unknown` for a role with no evidence; never assume the roles match.
Record the vendor and patch where a file states them.

## Build and test entrypoints

Record the command that builds and the command that tests, with the file that defines or invokes it
(CI workflow, `Makefile`, wrapper script, README).
Name each module that has no tests and each test source tree not wired into the build.
Do not run a build or tests.

## Generated-code owners

List each generated source tree or generated file set and the build step that owns it
(annotation processors, `openapi-generator`, `jaxb`/`xjc`, `protoc`, `build/generated`, `target/generated-sources`),
the module it lands in, and whether it is checked in.
Generated code under an excluded directory still counts when it ships in the artifact.

## Template

For each repository:

```markdown
## <repository name>

**Lexical hazards:** <scan complete / scan incomplete>

| Rule | Severity | File | Line | Message |
| --- | --- | --- | --- | --- |
| `<rule>` | <severity> | `<repository-relative path>` | <line> | <message> |

**JDK roles**

| Module | Launcher | Compiler | Release | Test JVM | Deploy JVM | Citation |
| --- | --- | --- | --- | --- | --- | --- |
| `<module path, or .>` | <JDK or Unknown> | <JDK or Unknown> | <release or Unknown> | <JDK or Unknown> | <JDK or Unknown> | `[source:repo-file\|path:<workspace-relative-path>\|ref:L<line>\|observed:<YYYY-MM-DD>]` |

- Build entrypoints: <command and citation, or Unknown>
- Test entrypoints: <command and citation, or Unknown>
- Generated-code owners:
  - <generated tree>: <owning build step>, module `<module>`, <checked in / generated at build>
    - Evidence: <file path and line>
- Unknowns: <scan warnings, roles with no evidence, or `None`>

```

If no findings were reported, replace the hazards table with `- No lexical hazard findings.`
If a repository has no Java, replace its section body with `- No Java sources or build files found.`

Completion check:

1. Every repository listed in `tla_info.yaml` has one section.
2. Every finding from `java-renew inventory` appears with its file and line, or the section states there were none.
3. Every module has all five JDK roles, each with evidence or `Unknown`.
4. Each repository states its build and test entrypoints and its generated-code owners, or `Unknown` or `None`.
5. No version, lifecycle, dependency or BOM-owner fact is repeated from the other inventories.

Use normalized citations in findings:

`[source:<type>|path:<workspace-relative-path>|ref:<line-or-anchor>|observed:<YYYY-MM-DD>]`

Allowed `type` values:

- `repo-file`
- `tla-artifact`
- `sdd`
- `cmdb`
- `user-statement`
- `owner-decision`
