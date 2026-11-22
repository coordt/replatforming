# Existing tools and methods for versioning and migrating JSON/YAML data

Research for issue #2 (parent map #1).
Reports options and trade-offs against the map's constraints.
It does not recommend adoption.

Constraints (from map #1): Python via `uv`; `jsonschema` validates parsed YAML/JSON; forward-only;
per-file version in `meta.schema_version`
(quoted string);
each dataset may be at a different version, so tools step each file forward from its own version;
YAML rewrites keep comments and key order; fixture tests
(old file in, expected file out); one schema version for the whole model.

## Summary table

| Option | Python/uv | Forward-only fit | Per-file version | Comment/order-preserving YAML | Main cost |
|---|---|---|---|---|---|
| Salt & Pepper style migration files | Idea transfers; code is TypeScript | Has `down`; drop it | Version lives in the runner's range args, not the data | Not addressed | Roll your own runner |
| Cambria-style lenses | JS/TS only | Bidirectional by design | Graph of versions, path-finding | Not addressed (JSON Patch based) | Research prototype, wrong language |
| pyrmute (Pydantic) | Yes | Forward chain works | Caller passes from/to version | No (works on models/dicts) | Third-party, young; replaces `jsonschema` role with Pydantic |
| Hand-rolled Pydantic/dataclass versioned models | Yes | Yes | Discriminator on a `Literal` version field | No (models lose comments) | Models duplicate the JSON Schema |
| Alembic / yoyo / dbmate | Alembic, yoyo: Python; dbmate: Go CLI | Yes | Version stored in a DB table | N/A | Assume a database as the state store |
| Plain Python migration functions + ruamel.yaml | Yes | Yes | Read from each file's `meta.schema_version` | Yes, with caveats below | Runner is ours to write and test |
| JSON Schema `$id`/`$schema`/`$ref` versioning | Yes (`jsonschema` + `referencing`) | n/a (validation, not migration) | Schema URI per version | n/a | Spec gives no versioning policy |

## 1. "Keep JSON schemas clean with migrations" (the seed approach)

Source: https://saltandpepper.co/blog/keep-json-schemas-clean-with-migrations/

- TypeScript on Node (`ts-node`, `commander`, `lodash.isEqual`).
- A generator writes `<timestamp>-<name>.ts`; the timestamp is the version.
  Each file exports async `up(data)` and `down(data)`.
- The runner sorts files by name, filters to those inside a `from`..`to` range, and calls each `up`
  (or each `down` in reverse).
  Version is parsed from the filename and compared as strings.
- The version range is an argument to the CLI.
  The post does not store a version in the document, so per-file detection is not part of the design.
- The test is a round trip (up, then down, compare to original).
  It does not check that `up` produces the intended new shape.
- Weaknesses visible in the post's own code: shallow copy labelled deep copy, a reassigned `const`,
  a hard-coded `require` path, string version comparison that only works for equal-length timestamps,
  no partial-failure story.
- The post says it replaced per-change fallback properties, which accumulated redundant fields.

Fit: the shape (ordered files, one function per step, a runner) matches the map.
Gaps against our constraints: no per-document version, `down` and round-trip testing are both ruled out by the map,
no YAML handling.
What transfers is the idea, not the code.

## 2. Document-migration libraries and lenses

### Cambria (Ink & Switch)

Source: https://www.inkandswitch.com/cambria/

- TypeScript/JavaScript library.
  Translations are written as bidirectional lenses in YAML (`rename`, `convert`, `wrap`, `add`, `head`, `hoist`).
  Lenses link versions into a graph and data moves along the shortest path between versions.
  Lenses operate on JSON Patches.
- Authors call it a research prototype and state they do not claim a production-quality solution.
- Documented limits: `convert` is not truly bidirectional, lossy conversions
  (scalar to array)
  have no ideal answer, lenses cannot look up external data, one-way lenses
  (merging first and last names) are not fully supported.

Fit: the per-version graph and "translate from whatever version the data is at" idea matches the per-file requirement.
The bidirectional requirement is the opposite of forward-only, the tool is JS-only,
and a prototype is a risky dependency.
Useful as a conceptual reference only.

### pyrmute (Python, Pydantic-based)

Source: https://pypi.org/project/pyrmute/ and https://pyrmute.readthedocs.io/
(third-party; found via search, search-result summary only, current version, license and maintenance not verified).

- Each version is a decorated Pydantic class
  (`@manager.model("User", "3.0.0")`);
  `manager.migrate(data, "User", "1.0.0", "3.0.0")` chains migrations;
  it can export JSON Schema per version and diff versions.
- Its page warns runtime migration adds latency to hot paths and suggests upfront batch migration.

Fit: Python and chained forward migration match.
It works on model instances, not on comment-bearing ruamel documents,
and it makes Pydantic models the source of truth next to a JSON Schema that the map says `jsonschema` validates.
Needs verification before any serious consideration (maintenance, API stability).

## 3. Pydantic / dataclass-based versioned models

Source: https://pydantic.dev/docs/validation/latest/concepts/unions/

- Pydantic documents discriminated unions keyed on a `Literal` field,
  so a `schema_version` literal can select which model validates a document.
  A `Literal` may list several values.
- The page documents no built-in versioning or migration; older-to-newer conversion would be hand-written.
  Pydantic's own "migration" docs cover the v1 to v2 library upgrade only.

Trade-offs against constraints:

- Gives typed access to each historical shape, which is useful for migration code that wants types.
- Parsing into models discards YAML comments and ordering unless the migration edits the ruamel tree
  and models are used only for validation or reading.
- Duplicates the JSON Schema as a second schema definition
  (or needs a generator), conflicting with `jsonschema` as the validator and the JSON Schema being the contract.
- Plain dataclasses have the same shape of trade-off with less validation.

## 4. SQL-migration runners adapted to documents

### Alembic

Source: https://alembic.sqlalchemy.org/en/latest/tutorial.html

- Each file under `versions/` has a `revision` and a `down_revision`;
  Alembic links them into a chain and `head` is the newest.
  Current position is stored in the `alembic_version` table in the target database;
  `upgrade` reads it and runs each `upgrade()` to the target.
- Uses SQLAlchemy and `env.py` for connection setup; migrations can also emit SQL to files (offline mode).
  The tutorial does not say what works without a DB, so adapting it to files means replacing the state store.

### yoyo-migrations

Source: https://pypi.org/project/yoyo-migrations/
(and older docs, e.g. https://pypi.python.org/pypi/yoyo-migrations/4.2.4); only search-result summaries were read.

- Python package; migrations are SQL files or Python scripts of steps, each with a forward query and optional rollback,
  or a Python callable that receives a DB connection.
  Supports PostgreSQL, MySQL, SQLite (others unsupported).
- Python-callable steps could in principle transform files, but applied state is stored in a database.

### dbmate

Source: https://github.com/amacneil/dbmate

- Standalone Go CLI.
  Files `[version]_[description].sql` with `-- migrate:up` and `-- migrate:down` sections (both required).
  Applied versions are recorded in a `schema_migrations` table.
  Database-only (MySQL, MariaDB, PostgreSQL, SQLite, ClickHouse, BigQuery, Spanner).

Trade-offs against constraints:

- What transfers: ordered, immutable, timestamp or numbered step files; a chain; "apply anything pending."
- What does not: state lives in a DB table keyed per database.
  Our state is per file in `meta.schema_version`,
  so a DB runner would need a bespoke adapter that bypasses its own state tracking, leaving little of the tool in use.
- dbmate needs a `down` section; Alembic and yoyo include rollback concepts that the map has dropped.
- dbmate also notes pending migrations older than applied ones run unless `--strict`;
  this "set difference" model differs from our "linear steps from this file's version" model.

## 5. `ruamel.yaml` round-trip behaviour

Sources: https://pypi.org/project/ruamel.yaml/ ; https://yaml.dev/doc/ruamel.yaml/overview/ ; local experiment below
(ruamel.yaml installed through `uv run --with ruamel.yaml`, so the version is whatever uv resolved on 2026-11-12;
PyPI lists 0.19.1 as latest, released 2026-01-02).

Documented:

- Default `YAML(typ='rt')` preserves comments, block/flow style and mapping key order on load and dump.
- Preservation holds if you do not "severely alter the structure of a component"
  (e.g. deleting a key or removing list entries).
  Reassigning values is fine.
- Indentation of individual lines is not preserved; global indent is configurable.
- Python 3.9+; one maintainer; releases are not published with provenance attestations;
  since 0.19.1 C sources are compiled locally rather than shipped as wheels;
  the author warns future PyPI uploads may be blocked over the package namespace (PEP 625).
- The documentation reviewed does not say whether quote style or blank lines are preserved.

Observed (script run with defaults, `YAML()`; input with a top comment, quoted `schema_version: "1"`,
a single-quoted value, 4-space-indented sequence, inline comment, blank line between list items):

- The top comment and the inline comment survived.
- Key order survived; assigning `meta.schema_version = "2"` kept it a `str`
  (the loaded value type is a plain str), and it was written as `'2'` (single quotes), not the original double quotes.
- Single-quoted `'team-a'` was written without quotes
  (default does not preserve quote style; `preserve_quotes = True` is the documented switch to try).
- Sequence indentation was normalised (4 spaces become 2, dashes un-indented).
- The blank line moved: after adding a key to the first list item,
  the blank line ended up before the new key rather than after the item.
- Deleting a key worked, and the rest of the document stayed intact.

Implication: comment and order preservation is real, but formatting churn
(quotes, indent, blank lines)
will show up in PR diffs unless the YAML instance is configured
(`preserve_quotes`, `indent(...)`) to match the repo's style and the files are normalised once.
The map should treat "byte-identical except the intended change" as not guaranteed.
Quoted version string: the type stays `str`, but the quote character may change.

## 6. JSON Schema's own versioning guidance

Sources: https://json-schema.org/understanding-json-schema/structuring ; spec pages on versioning and `$id` via search
(https://www.mintlify.com/json-schema-org/json-schema-spec/specification/core/versioning is a mirror,
not json-schema.org itself); https://python-jsonschema.readthedocs.io/en/stable/referencing/ ;
https://json-schema.org/blog/posts/the-last-breaking-change

- `$schema` identifies the dialect (draft), not the version of your own schema.
  Implementations that cannot determine a dialect must refuse to process the schema (as paraphrased in the spec mirror).
  Pin it.
- `$id` sets the base URI; absolute URIs are recommended, no fragment.
  The "Structuring a complex schema" page gives no guidance on versioning URIs or schema evolution.
- `$ref` resolves against the base URI;
  identifiers need not be network-addressable
  and implementations generally look them up in an internal store rather than fetching.
- Version-in-`$id` (e.g. `/v1/`, `/v2/`) is community practice, not specified.
  Snowplow's SchemaVer (MODEL-REVISION-ADDITION) is one published scheme
  (page could not be fetched; known only from search summary:
  https://docs.snowplow.io/docs/api-reference/iglu/common-architecture/schemaver).
- Python `jsonschema` takes a `referencing.Registry` of resources;
  you can register one resource per version under distinct URIs
  and the library docs show per-resource dialect selection from `$schema`.
  Remote refs are not fetched automatically.

Implication: nothing in JSON Schema tells you how to migrate; it only gives naming and resolution mechanics.
Keeping every released version of the schema, each with its own `$id`, is feasible with the existing `jsonschema` stack.
That would allow validating a not-yet-migrated file against its own version,
which a "one current schema only" setup cannot do.

## Open questions this leaves for later tickets

- Whether old schema versions are kept in-repo for validating unmigrated datasets, or only fixtures are kept.
- `meta.schema_version` as a plain integer-like string vs a SchemaVer-like string;
  this affects how a runner orders steps (string comparison bit the seed article).
- Whether a runner needs to write files only when the version changed (no-op diffs) given ruamel formatting churn.
- Whether pyrmute (or any Pydantic-based layer) is worth verifying for maintenance and fit;
  not evaluated beyond search summaries.

## Source confidence

Fetched directly: the Salt & Pepper post, Ink & Switch Cambria, Alembic tutorial, dbmate README,
ruamel.yaml PyPI page and docs overview, Pydantic unions page, JSON Schema structuring page,
`jsonschema` referencing docs.
Search summaries only (not read directly): yoyo, pyrmute, JSON Schema spec versioning/`$id` text, SchemaVer.
