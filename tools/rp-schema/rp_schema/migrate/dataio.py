"""
Shared I/O for versioned data files.

Used by the runner and by agents.

- YAML: PyYAML safe_load / safe_dump(sort_keys=False).
- JSON: stdlib, fixed indent.
"""

import json
from pathlib import Path
from typing import Any

import yaml

from rp_schema.migrate.runner import MigrationError

JSON_INDENT = 2


def read(path: Path) -> Any:
    """Read a versioned data file."""
    try:
        text = path.read_text(encoding="utf-8")
        return json.loads(text) if path.suffix == ".json" else yaml.safe_load(text)
    except (OSError, ValueError, yaml.YAMLError) as exc:  # ValueError: bad JSON or UTF-8
        raise MigrationError(f"Failed to read {path}: {exc}") from exc


def write(path: Path, doc: dict) -> None:
    """Write a versioned data file."""
    path = Path(path)
    if path.suffix == ".json":
        text = json.dumps(doc, indent=JSON_INDENT, ensure_ascii=False) + "\n"
    else:
        text = yaml.safe_dump(doc, sort_keys=False, allow_unicode=True)
    path.write_text(text, encoding="utf-8")
