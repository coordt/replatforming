---
status: superseded by ADR 0009
---

# Pydantic models are the schema source of truth; exported JSON Schemas are frozen per version

The data model's schema is defined by Pydantic models. JSON Schema is exported from them and committed, one file per versioned file type, with the version in the file name. Models are easier for humans to read and change, and carry field descriptions, but only describe the current version. Each released version's exported schema is frozen: CI fails if regenerating the current version produces a diff, or if any older version's file changes.

## Considered Options

- **Hand-written JSON Schema:** one definition, no export step. Rejected because the schema is harder for humans to read and edit than typed models.

## Consequences

- Migration steps work on parsed dicts and never import the models, because the models cannot describe old versions. They validate input and output against the frozen schemas.
- `docs/data-*.md` stays hand-written prose for meaning; the schema defines structure and wins on disagreement.
