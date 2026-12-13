---
name: replatform-target-state
description: "Override the target-state agent's default suggestions for the four judgment fields where a TLA's evidence calls for it, then run rp-schema target-state."
---

# Target-state judgment

A target-state agent run executes this skill once, then `rp-schema target-state <tla>`.
The command writes every suggestion from the decision catalog (`reference/decisions.yaml`) deterministically,
runs the cascade and calls the planner
([What a target-state agent run does](../../docs/flow-discovery.md#what-a-target-state-agent-run-does)).
This skill covers only the catalog clauses that need judgment over evidence:
it reads `data/<tla>/evidence/` and overrides the default suggestion where the evidence calls for it.

## The judgment fields

Each lives in `data/<tla>/decisions/<decision type id>.json` under `suggestions`, keyed by item ID.

| Item ID | Field(s) | Code default | Override when |
| --- | --- | --- | --- |
| `target_platform.<tla>` | `target_platform` | `ckp` | the evidence rules ckp out; the value becomes `aca` |
| `business_unit.<tla>` | `business_unit_abbr` | `tla_info.business_unit_abbr`, none when that is `unknown` | the evidence files hold a better-supported abbreviation |
| `infrastructure_configurations.storage` | `needed`, `rationale` | `needed: false`, unless another needed configuration requires it | the evidence shows blob or file storage |
| `infrastructure_configurations.apim` | `needed`, `rationale` | `needed: false` | the evidence calls for a dedicated APIM, separate from Central APIM onboarding |

`rationale` is item content: write it as the answer a human would accept.

## Steps

1. Read `data/<tla>/tla_info.yaml`, `data/<tla>/current_state.yaml` and every file in `data/<tla>/evidence/`.
2. For each judgment field, decide from the evidence whether to override, keep an earlier override,
   or fall back to the default.
   An item that is not yet in `suggestions` has no override this run: the command raises it once its trigger fires
   (the `infrastructure_configurations` items wait for a decided `target_platform`),
   and drops any item it does not raise.
3. **Override**: on that suggestion, set the field's value, set `reason` to one or two sentences naming the evidence,
   and add each evidence file (for example `evidence/capability-data-access.md`) to `raised_by.inputs`.
4. **Fall back**: delete the suggestion's `reason`; the command rewrites the default.
   Evidence that supports the default may still be listed: add its files to `raised_by.inputs` without a `reason`.
5. Run `uv run --project tools/rp-schema rp-schema target-state <tla>`.

Done when every judgment field present in `suggestions` has been weighed against the evidence and the command exits 0.

## What the command does with an override

A suggestion with `reason` keeps its judgment fields and `reason`;
the command recomputes every other field of that item.
A suggestion without `reason` is rewritten to the default.
The command writes `raised_by.inputs` on every suggestion: the item IDs and current_state fields it read, plus,
on these four, every `evidence/` file the suggestion already lists, with or without a `reason`.
A kept `storage` with `needed: true` also makes everything in its `requires` (`core`, `backup_vault`) needed.
A configuration that another needed configuration requires is needed regardless of a `needed: false` override:
`mssql` requires `storage`, so with an `mssql` migration the command writes `storage` as needed and drops the override.

An override changes the suggestion's fingerprint, so an answered item turns `stale` until a human confirms it
([Item status](../../docs/data-decisions.md#item-status)).
On these four suggestions `reason` is envelope: the fingerprint and the catalog schema both ignore it.

## Scope

The skill writes only the judgment fields, `reason` and `raised_by.inputs` of these four suggestions.
`answers` belong to humans, and every other field and item belongs to the command.
