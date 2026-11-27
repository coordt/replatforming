---
name: cgc-cli
description: "Use CodeGraphContext (cgc) CLI from terminal to index repositories, search symbols, trace dependencies/call graphs, and troubleshoot codegraph workflows. USE FOR: 'use cgc', 'find where code is used', 'map dependencies with cgc', 'index this repo with cgc', 'run codegraph analysis'."
argument-hint: "What do you want to do with cgc? (index, find, analyze, report, troubleshoot)"
---
 
# CGC CLI Cookbook
 
Use this skill to run practical `cgc` command recipes from terminal,
from first index through dependency and call-graph analysis.
 
## Outcomes
 
1. Confirm `cgc` is healthy and pointed at the expected context.
2. Index or refresh a repository.
3. Answer code questions with `find` and `analyze` subcommands.
4. Produce an auditable output (`stats`, `report`, or query result) with clear limits.
 
## When to use
 
1. You need fast structural code search across a repo.
2. You need call graph or module dependency insights.
3. You need to map data-access coupling patterns (for example repository imports and callers).
4. You need a consistent command sequence that can be reused in discovery work.
 
## Required inputs
 
1. Repository path to analyze.
2. The analysis intent: `index`, `find`, `analyze`, `report`, `watch`, or `troubleshoot`.
3. Optional symbol/module names for targeted analysis.
 
## Quick start workflow
 
### 1. Preflight and context check
 
1. Confirm binary and version:
   - `command -v cgc`
   - `cgc --version`
2. Set and confirm context mode:
   - `cgc context mode per-repo`
   - `cgc context list`
 
Completion check:

1. `cgc` is executable and no blocking diagnostics remain.
 
### 2. Index or refresh
 
1. Change to repo root:
   - `cd /path/to/repo`
2. Index repository (incremental):
   - `cgc index`
3. Force rebuild only when index is stale/corrupt:
   - `cgc index --force`
4. Validate ingest:
   - `cgc stats`
 
Completion check:

1. `cgc stats` shows non-zero files/nodes for the target repo.
 
### 3. Search symbols and code
 
1. Exact symbol lookup:
   - `cgc find name <symbol>`
2. Broad source match:
   - `cgc find content <text>`
3. Node inventory by type:
   - `cgc find type <Function|Class|Interface|Module>`
4. Pattern/regex search:
   - `cgc find pattern <regex>`
5. Functions with a given decorator search:
   - `cgc find decorator <name>`
6. Functions declaring a parameter with the given name or type search:
   - `cgc find argument <name-or-type>`
7. Variable search:
   - `cgc find variable <name>`
 
Decision point:

1. If exact search is empty, switch to `find content` or `find pattern`.
 
Completion check:

1. Search output includes candidate symbols/files that can be fed into `analyze`.
 
### 4. Analyze relationships
 
1. Callers of function:
   - `cgc analyze callers <function>`
2. Callees from function:
   - `cgc analyze calls <function>`
3. Call chain between functions:
   - `cgc analyze chain <source_fn> <target_fn>`
4. Module/repository dependency mapping:
   - `cgc analyze deps <module_or_fqn>`
5. Inheritance and overrides:
   - `cgc analyze tree <class>`
   - `cgc analyze overrides <method>`
6. Variable lineage and modification:
   - `cgc analyze variable <name>`
 
Decision point:

1. If interface caller results are weak, prefer dependency mapping via `analyze deps` on fully qualified module names.
 
Completion check:

1. At least one relationship result traces from target symbol to concrete usage/import locations.
 
### 5. Report and optional visualization
 
1. Generate report:
   - `cgc report`
2. Launch visual UI for exploration:
   - `cgc visualize`
3. Run custom Cypher when predefined commands are not enough:
   - `cgc query "MATCH (f:Function) RETURN f.name LIMIT 10"`
 
Completion check:

1. Output is saved or captured in the session (report/query results).
 
## Troubleshooting playbook
 
1. Missing results after code changes:
   - Run `cgc update` or `cgc index`.
2. Suspected stale graph:
   - Run `cgc index --force` and re-check with `cgc stats`.
3. Context confusion across repos:
   - Check `cgc list` and `cgc context` commands, then re-run from intended repo root.
4. Destructive cleanup commands blocked:
   - `clean`/`delete` may require explicit destructive-operation configuration.
 
## Task cookbook
 
1. Ensure you are in per-repo context mode:
   - `cgc context mode per-repo`
2. Index current repo quickly:
   - `cgc index && cgc stats`
3. Find a symbol by exact name:
   - `cgc find name FinancingHeaderRepository`
4. Search source text broadly:
   - `cgc find content flyway`
5. Trace who calls a function:
   - `cgc analyze callers handle_request`
6. Trace what a function calls:
   - `cgc analyze calls handle_request`
7. Find call path between two functions:
   - `cgc analyze chain main save_record`
8. Map module dependency imports:
   - `cgc analyze deps com.ntrs.mmd.dao.repository.FinancingHeaderRepository`
9. Find complex functions:
   - `cgc analyze complexity someFunction`
10. Generate a report artifact:
   - `cgc report`
 
## Repository-specific tips
 
1. For database access mapping, use fully qualified module names with `cgc analyze deps <module>`.
2. For JPA repository enumeration, combine:
   - `cgc find type Interface`
   - local text filtering for `repository` naming.
3. Table output can truncate cells, so confirm exact file paths with direct workspace text search.
 
## References
 
Live command tree: `cgc --help`
