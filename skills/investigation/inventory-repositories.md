# Repository inventory

This inventory investigation writes `data/<tla>/evidence/inventory-repositories.md`.
It records inventory facts only and never chooses a target (ADR 0022).
It runs before every other investigation, which reads the repositories it finds.
Extraction adds them to `application_repos` in `tla_info.yaml`, and nobody has to approve that.

If the document exists, refresh it and add any newly discovered repositories.

Title the document `<TLA> repository inventory`

## What to list

Start from `data/<tla>/tla_info.yaml`.

1. List every repository, archived ones included,
   of each organization that the URLs in `application_repos` and `reference/repository-naming.yaml` `base_url` name
   (`gh repo list <organization> --limit 10000`).
   Check that the list is complete.
2. Keep the names that start with `{apm_id}-{tla}-`, ignoring case.
3. Leave out the infrastructure and isolation zone repositories
   (`infrastructure_repos`, `isolation_zone_repo` and the names in `reference/repository-naming.yaml`).
   They are not application repositories.
4. The naming convention finds only repositories that follow it,
   so ask the application team whether the TLA has any others.
   Record the question, who answered, the date and the answer.

## Layout

Say where the list came from and when.
Then one table of every repository:

| Repository | In the listing | Named in the documents | Archived |
| --- | --- | --- | --- |
| `<name>` | <yes/no> | <the SDD or CMDB record and the section, or `no`> | <yes/no> |

Then one section for each application repository, and no other `##` headings:

```markdown
## <repository name>

URL: <<repository URL>>
```

The repository name is the key `application_repos` already has for it.
For a new one, it is the last part of its URL, lowercased, with the URL kept as written.
A repository in `application_repos` that isn't in the listing still gets a section, and the table says so.

If the listing fails or the account can't see the organization, write no document and report it.

Done when every repository in `application_repos` and every application repository found has one section and one row.
