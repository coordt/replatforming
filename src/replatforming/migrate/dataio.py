"""Shared I/O for versioned data files (ADR 0010). Used by the runner and by agents.

YAML: PyYAML safe_load / safe_dump(sort_keys=False). JSON: stdlib, fixed indent.
"""

import json
from pathlib import Path

import yaml

JSON_INDENT = 2


def read(path: Path):
    text = Path(path).read_text(encoding="utf-8")
    return json.loads(text) if Path(path).suffix == ".json" else yaml.safe_load(text)


def write(path: Path, doc) -> None:
    path = Path(path)
    if path.suffix == ".json":
        text = json.dumps(doc, indent=JSON_INDENT, ensure_ascii=False) + "\n"
    else:
        text = yaml.safe_dump(doc, sort_keys=False, allow_unicode=True)
    path.write_text(text, encoding="utf-8")
