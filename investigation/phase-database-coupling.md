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

### Downstream field resolution checklist

| Field | Suggested value | Evidence summary | Primary source | Next step if unresolved |
| --- | --- | --- | --- | --- |
| `scope.foundation.data_platform.in_place` | `<yes/no/not-sure>` | <short evidence summary> | <repo file/path> | <artifact or owner if still `not-sure`> |
| `dbs_in_scope[].status` | `<in-azure/partial/on-prem-pcf/planned/shared/na>` | <short evidence summary> | <repo file/path> | <artifact or owner if still unresolved> |
| `non_lift_shift.data_migration.applies` | `<yes/no/not-sure>` | <short evidence summary> | <repo file/path> | <artifact or owner if still `not-sure`> |
| `container_readiness.checklist.stateless` | `<yes/no/not-sure>` | <short evidence summary> | <repo file/path> | <artifact or owner if still `not-sure`> |

```
