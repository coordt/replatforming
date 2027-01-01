---
name: replatform-capability-data-access
description: "Investigate data access (database wiring, migration artifacts, dialect-specific SQL) across a TLA's repositories and write cited capability evidence without choosing the target design."
---

# Data access investigation

Produce `data/<tla>/evidence/capability-data-access.md`.
This is evidence for discovery, not an approved design and not a change to `tla_info.yaml`.
The capability is `data_access` in `reference/capabilities.yaml`; its `detects` lists the mechanisms to look for.

Read [capability-rules.md](capability-rules.md) first:
it settles the doubtful cases and the citation format for every capability investigation.

## Inputs and scope

1. Read `data/<tla>/tla_info.yaml` for the application, infrastructure and isolation-zone repositories.
   It is the authoritative repository scope.
   Resolve each to a local checkout under `workspace/` and report missing checkouts.
2. Read existing evidence for the TLA and cite it.

## Evidence to collect

If possible, use the `cgc-cli` skill (`../cgc-cli/SKILL.md` in this repository) for easier discovery.

For each repository:

1. Discover where code accesses a database, include

   - Configurations
   - Repository interfaces (DB entry points)
   - Non-repository DB wiring/use
   - Representative production classes importing repositories
   - Detailed repository analysis
   - Notable observations

2. Check for Flyway/Liquibase migration artifacts

3. Look for dialect-specific constructs.
   Check for hardcoded SQL that is database-specific.
   Include:

   - Files
   - The dialect detected

4. Look for any progress made in converting the database

In the evidence block, the mechanisms are `jpa` (entities and repository interfaces) and `jdbc`
(`JdbcTemplate`, `DataSource` or SQL written in code).

## Write the report

Use these sections: `Scope and provenance`, one `## <repository>` section per listed repository,
`Unknowns and conflicts`.
Cite each finding in the format in [citations.md](citations.md).

On rerun, refresh affected repositories, preserve unrelated findings,
and flag conflicts rather than overwriting either side.

Title the document `<TLA> database findings`

If a repository does not have any database findings, describe it using this template:

```markdown
## <repository name>

### Finding

<summary that nothing was found and how you looked.>

### Checked files

<list of files you checked>

```

For each repository with database findings, describe it using this template:

```markdown
## <repository name>

### Notable observations

<Any observations that would make migrating this easier or more difficult. Include any dialect-specific constructs and Flyway/Liquibase migration artifacts.>

### Summary table

<Provide a summary table of access including entity/table, custom queries, and number of consumers>

### Configuration

<summary of configuration discoveries>

### Repository interfaces (DB entry points)

<list of files>

### Non-repository DB wiring/use

<non-repository db wiring/use findings>

### Representative production classes importing repositories

<list of files>

### Detailed repository analysis

<detailed analysis of findings>

### Method and evidence notes

<Describe the methodology for discovery>

```

## Evidence block

End the report with this fenced YAML block.
It alone governs whether the capability is listed in `current_state` (`../../docs/flow-discovery.md`);
the data coupling records may also read the report body.
List every in-scope repository.
`applicability` is `present`, `absent` or `unknown`.
A `present` entry has `activation`: `active`, `inactive` or `unknown`.
A `present` and `active` entry lists its `mechanisms`,
each from the `detects` of `data_access` in `reference/capabilities.yaml`, and at least one consumer `file`.
Any `unknown` fails the discovery phase gate (`docs/data-phase-gate.md`),
so name the missing artifact or owner under `Unknowns and conflicts`.
A mechanism not in `detects` is a catalog change first (`docs/adding-a-capability.md`).

```yaml
capability: data_access
repositories:
  repo-a: {applicability: present, activation: active, mechanisms: [jpa], consumers: [{file: src/main/java/example/Example.java}]}
  repo-b: {applicability: absent}
```
