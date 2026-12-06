## Agent skills

### Issue tracker

Issues live in GitHub Issues (coordt/replatforming) via the `gh` CLI.
See `docs/agents/issue-tracker.md`.

### Triage labels

Default vocabulary: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`.
See `docs/agents/triage-labels.md`.

### Schema tooling

Models, the Lineage map check and the `rp-schema` CLI live in `tools/rp-schema`.
Run everything through `uv run --project tools/rp-schema`
(`pytest`, `rp-schema check`, `rp-schema generate`, `ruff format`).
The specs are `docs/specs/lineage-map-spec.md`,
`docs/specs/reference-docs-spec.md` and `docs/specs/schema-versioning-spec.md`;
the ADRs in `docs/adr/` win on disagreement.

### Java tooling

The `java-renew` CLI in `tools/java-renew` backs the Java inventory investigation and the Java transformations.
Run everything through `uv run --project tools/java-renew`
(`pytest`, `java-renew <cmd>`; `java-renew --help` lists the commands).
How to use it lives in `skills/investigation/inventory-java.md` and `skills/transformations/`.

### Spec checks

Before finalizing a spec, run its "every X" and "keyed by" claims against the real data.
See `docs/agents/spec-checks.md`.

### Domain docs

Single-context: one `GLOSSARY.md` + `docs/adr/` at the repo root.
See `docs/agents/domain.md`.
ADRs 0001–0018 no longer exist; find each one's replacement in the `consolidates:` frontmatter of `docs/adr/`.
