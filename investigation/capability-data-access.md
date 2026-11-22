# Data access

The result of this capability investigation is a Markdown file called `capability-data-access.md`
that is stored in `data/<tla>/evidence/`.
The capability is `data_access` in `reference/capabilities.yaml`.

If the document exists, only describe repositories that are not already in the document.

For each repository in the workspace you will:

If possible, use the `cgc-cli` skill for easier discovery.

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

When writing out your findings:

Title the document `<TLA> database findings`

If a repository does not have any database findings, describe it using this template:

```markdown
## <repository name>

### Finding

<summary that nothing was found and how you looked.>

### Checked files

<list of files you checked>

```

For each repository in the workspace, describe it using this template:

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

End the report with this fenced YAML block; discovery reads only this block (`docs/flow-discovery.md`).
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
