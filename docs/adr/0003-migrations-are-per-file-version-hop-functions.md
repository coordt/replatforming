---
status: superseded by ADR 0010
---

# Migrations are per-file version-hop functions run by a runner that owns I/O

One migration module per schema version hop (`v1_0_to_v1_1.py`), in a `migrations/` package. The chain of hops is the order; there are no timestamps. A migration is a function `migrate(file_type, doc) -> doc` over one parsed file; it may skip file types it doesn't change. A minor bump gets a stamp-only hop.

The runner owns everything else. It loads YAML with `ruamel.yaml` round-trip mode (JSON with stdlib `json`) and dumps with one shared configuration, so comments, key order and quoting survive and migrations mutate the `CommentedMap` in place. It reads each file's `meta.schema_version`, chains hops to the target (default: latest), and stamps the version itself. An unknown version or a gap in the chain is an error. Files already at the target are skipped, so runs are idempotent and keep no state.

## Validation and failure

- Each file is validated once on entry against its own frozen schema, then after every hop against that hop's target schema.
- A dataset migrates all-or-nothing: everything is migrated and validated in memory, and files are written only if every file passes. Datasets are independent; any failure exits non-zero.

## CLI

`uv run --project tools/rp-schema rp-schema` with `migrate [--dataset ...] [--to ...] [--dry-run]`, `check [--strict]`, and a planned, not yet built, hop-scaffolding subcommand with `--minor|--major` (writes the next hop and an empty fixtures directory; unrelated to `rp-schema generate`, which exports the data-model schema). `check` (read-only; fails on invalid, other-major or unknown-version files, warns on same-major lag, `--strict` fails on any lag). `migrate` and `check` never bump `SCHEMA_VERSION` or export schemas; a human does that (with `rp-schema generate`) in the bump PR (ADR 0002).

## Considered Options

- **Timestamped migration files with an applied-migrations record:** fits unordered, parallel migrations. Rejected because versions are one linear sequence and each file already carries its version, so a history table would only duplicate it.
- **Dataset-level migrations:** rejected as the base unit because per-file hops compose with datasets at different versions. Cross-file changes are handled by declared field moves and an optional dataset hook (ADR 0007).

## Consequences

- Every bump needs exactly one hop module, even when it only stamps.
- Migrations never do I/O or import the Pydantic models (ADR 0001).
