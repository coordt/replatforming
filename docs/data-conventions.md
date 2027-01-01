# Conventions

## Unknown values

`unknown` (lowercase) is a valid value for a `current_state` field only where the data docs say so,
such as "May be `unknown`" in a field list.
The evidence files say where the value was looked for.
Enumerated values are lowercase snake_case.

`pending_decision` (lowercase) is a valid value for a `target_state` field that depends on a decision item
that is `open` or `stale`.
It is not unknown: the fact is known, and a human choice is outstanding.
See [Decisions](data-decisions.md#decisions).

`create` (lowercase) is a valid value only for a `target_state` `mirror_repo_url`,
when the decision is that the repository doesn't exist and must be created.
The matching readiness check is `not_started`, so planning plans the check's task,
and the tasks that use the repository require it.

A `target_state` field is never empty.
It holds a value of `pending_decision` while waiting on a human, `unknown` while waiting on evidence,
or `pending_task_result` while waiting on a task result.
`mirror_repo_url` may also hold `create`.
A field is absent only when it is optional and doesn't apply, such as `autoscaling`.

The one exception to "never empty": a capability's `repositories` and `from_mechanisms` are `[]` when only repositories
that don't migrate have it.
See [`capabilities`](data-target-state.md).

## Repository identity

A repository's *name* is its identity.
`tla_info.application_repos` seeds the list of repositories from static sources.
`current_state.repositories` and `target_state.application_repos` are keyed by the same repository name.
Other groups refer to repositories by that name and do not repeat repository details.
The exception is `current_state.repositories.<name>.url`, kept so nobody has to work out how to reach the repository.

## Value-free data

`current_state`, `decisions/`, and `readiness.yaml` never contain configuration or secret values.
They record names, locations (a file path, environment variable name, or vault path), and metadata only.
A vault path such as `kv/tst/prod/db-password` is fine; the password is not.
The one exception is [`oes_resource_url_map`](data-current-state.md#currentauthorization),
which copies URL and OES authorization paths from a configuration property
because the `app_roles` decision type needs them.
The Helm values files, App Config stores, and Key Vaults are the source of truth for values.

## Environments and profiles

A **current environment** is a deployed place named in `current_state.environments`, such as `DEV`, `UAT`, or `PROD`.
A **profile** is an application-level selector the code uses to choose a set of configuration, such as a Spring profile.
A profile may be used in several environments, and an environment may use several profiles.
Config records hold both as lists: the environment says where the config record is used,
and the profile says which configuration set the application loads it from.

## Evidence

Data files hold normalized values only.
They exist for reporting and to supply the values transformations need.
The support for a value lives in the files under `evidence/`, not beside the value.
When findings conflict, the evidence keeps both and flags the conflict rather than overwriting either side.

## Metadata

Every file has a `meta` section with a **schema_version** field:
the integer version of the schema used to generate the file, such as `1`.
It is a bare integer, not a string, in YAML and JSON.
Git records when a file changed.

The files the extraction agent writes
(`tla_info`, `current_state`, `readiness` and `task_results/*`)
may also have `meta.sources`: a map of evidence path, relative to `data/<tla>/`,
to the sha256 of the content the extraction used.
`rp-schema extract` reads it as a ledger to find evidence that is new, changed or deleted.
Hashes are of content, not timestamps, because git does not keep modification times.
Each source is recorded in the one file that owns its slice.
