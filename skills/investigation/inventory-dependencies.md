# Dependency inventory

This inventory investigation writes `data/<tla>/evidence/inventory-dependencies.md`.
It records inventory facts only and never chooses a target (ADR 0022).
Extraction builds each repository's `dependencies` and the TLA's `dependency_lifecycles` from it.

If the document exists, update existing repository entries as needed
(refresh versions and lifecycle sources)
and add any newly discovered repositories; avoid duplicating unchanged sections.

Title the document `<TLA> dependency inventory`

If possible, use the `cgc-cli` skill (`../cgc-cli/SKILL.md` in this repository) for easier discovery.

Its purpose is to list every dependency each repository declares, with its version,
and to record the lifecycle state of each unique dependency name and version across the TLA.
The EOL inventory (`inventory-eol.md`) records only end-of-life runtimes, frameworks and platform items;
this inventory covers every declared dependency, whatever its lifecycle.

## Scope

`data/<tla>/tla_info.yaml` is the authoritative repository scope.
Search each repository it lists, checked out under `workspace/`.
Exclude `.git`, build output, `node_modules`, Python virtual environments and caches, and nested Git repositories.

Record the dependencies the build files declare directly, in every scope
(compile, runtime, test, provided, dev, optional),
plus the parent POM or BOMs a repository imports and the build plugins it declares.
Do not resolve the transitive tree and do not run a build.

Read these build files:

- Maven: `pom.xml` (including module POMs), `<parent>`, `<dependencyManagement>` imports, `<build><plugins>`
- Gradle: `build.gradle`, `build.gradle.kts`, `settings.gradle*`, `gradle/libs.versions.toml`,
  `buildscript` and `plugins` blocks
- npm: `package.json` (`dependencies`, `devDependencies`, `peerDependencies`, `optionalDependencies`)
- Python: `pyproject.toml`, `requirements*.txt`, `setup.py`, `setup.cfg`, `Pipfile`

A lock file may confirm a declared version but never adds dependencies to the list.

## Recording rules

1. **Name:** use `groupId:artifactId` for Maven and Gradle dependencies, plugins and BOMs (`org.projectlombok:lombok`),
   and the package name for npm and PyPI (`@scope/name`, `requests`).
2. **Version:** record the version the build file declares.
   Resolve `${property}` placeholders,
   Gradle version-catalog references and BOM-managed versions when the repository's own files show the value,
   and cite where the value comes from.
   Record a range or constraint (`^1.2.0`, `>=2,<3`, `[1.0,2.0)`) as declared.
   A BOM or parent outside the repository gives its own version only to artifacts released under the same number,
   such as `org.springframework.boot:*` under the Spring Boot BOM or plugin.
   Every other version it sets is `unknown`.
   When no version is visible (a BOM or parent outside the repository, an undefined property),
   record `unknown` and list the dependency under `Unknowns` with the artifact needed to resolve it.
3. **One row per name:** if a repository declares the same name with different versions in different modules,
   record one row per version and name each module.
   The repository's `dependencies` map keeps the highest declared version;
   every version still gets its own row under `Dependency lifecycles`.
4. **Citations:** every row cites the declaring file and line, and the file and line that supply a resolved version.
5. **BOM owner:** for a BOM-managed version, such as the Spring Boot pin, name the file and line of the BOM, platform,
   parent or plugin that owns it, and say where an override would go.
   Use `unknown` when the owner is outside the repository.

## Lifecycle research

After every repository is listed, build one TLA-wide table with a row for each unique name and version.
Rows with version `unknown` or an unresolved range get lifecycle `unknown` without research.
For each other row:

1. Search for an authoritative vendor or project source for that version's lifecycle
   (the project's support policy, release notes, or endoflife.date for runtimes and frameworks).
2. Set `Lifecycle` to one of:
   - `end_of_life`: the source says the version is end of life or retired.
   - `end_of_support`: the source says the version no longer gets vendor support or security fixes.
   - `outdated`: the source shows a newer supported release, and this version is still supported or has no stated end.
   - `current`: the version is the latest release, or the latest in a line the source says is supported.
   - `unknown`: no trustworthy source confirms the lifecycle.
     Do not claim `end_of_life` or `end_of_support` without a cited source.
3. Set `Target version` to the latest supported version from an official source, or `unknown` if none is confirmed.
   Never choose a replacement library; that is for decisions.
4. Cite the lifecycle and target-version sources.

## Templates

For each repository:

```markdown
## <repository name>

**Build files:** <repository-relative paths read>

| Name | Version | Scope | Module | Citation |
| --- | --- | --- | --- | --- |
| `<group:artifact or package>` | `<version, range, or unknown>` | <compile/runtime/test/provided/dev/optional/plugin/bom/parent> | <module path, or `.`> | `[source:repo-file\|path:workspace/<repository>/<file>\|ref:L<line>\|observed:<YYYY-MM-DD>]` |

- Unknowns: <dependencies with version `unknown` and the artifact or owner needed, unreadable build files, or `None`>

```

If a repository has no build files, replace the table with a single line:

```markdown
- No dependency build files found.
```

End the document with:

```markdown
## Dependency lifecycles

| Name | Version | Repositories affected | Lifecycle | Target version | Lifecycle source | Target-version source |
| --- | --- | --- | --- | --- | --- | --- |
| `<name>` | `<version>` | <repository names> | `<end_of_life/end_of_support/outdated/current/unknown>` | `<version or unknown>` | <official source citation or Unknown> | <official source citation or Unknown> |

```

Completion check:

1. Every repository listed in `tla_info.yaml` has one section, with a dependency table or the no-build-files line.
2. Every row has a name, version (or `unknown`), scope and citation; every `unknown` version appears under `Unknowns`.
3. Every unique name and version from the repository tables has exactly one row under `Dependency lifecycles`,
   and every lifecycle other than `unknown` cites a source.

Cite findings in the format in [citations.md](citations.md).
