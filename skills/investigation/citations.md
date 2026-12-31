# Citations

Every investigation cites a finding with this token:

`[source:<type>|path:<path>|ref:<line-or-anchor>|observed:<YYYY-MM-DD>]`

- `type` is one of `repo-file`, `tla-artifact`, `sdd`, `cmdb`, `user-statement`, `owner-decision`.
- `path` starts at the root of this repository.
  A file in a checkout is `workspace/<repository>/<file>`, and a TLA file is `data/<tla>/<file>`.

Inside a Markdown table cell, escape each pipe as `\|`, so the row keeps its columns.
