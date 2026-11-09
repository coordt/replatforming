# Database coupling

The result of this phase is a Markdown file called `database-findings.md` that is stored in `discovery-data/<tla>/`.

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

3. Look for dialect-specific constructs. Check for hardcoded SQL that is database-specific. Include:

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
