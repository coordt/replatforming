# App Role naming

The target-state agent suggests each `app_roles` item's `app_role` from the OES path.
The function is deterministic, so the same `oes_path` gives the same `app_role` in every repository.
The human may override the suggestion.

1. Split the OES path on `/`.
2. The first segment is the prefix.
   Write it in uppercase.
3. Drop every segment equal to `services`.
4. PascalCase each remaining segment, treating `-` and `_` as word breaks, and concatenate them.
5. Join the prefix and the name with `.`.

| OES path | App Role |
| --- | --- |
| `mmd/services/admin` | `MMD.Admin` |
| `mmd/services/view/export` | `MMD.ViewExport` |
| `mmd/admin` | `MMD.Admin` |
| `mmd/services/bulk-load` | `MMD.BulkLoad` |
| `mmd/jobs/run` | `MMD.JobsRun` |

Two OES paths with different values that end with the same `app_role` fail the gate.
The human resolves it by overriding `app_role` on one of them.
