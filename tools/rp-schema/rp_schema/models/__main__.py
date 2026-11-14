"""
Rewrites schemas/data-model.json.

Call with `uv run --project tools/rp-schema python -m rp_schema.models`
"""

import json
import sys
from pathlib import Path

from . import export_schema


def main(path: Path) -> None:
    """Writes the data model schema to `schemas/data-model.json`."""
    if path.suffix != ".json":
        raise ValueError("Path must be a .json file")

    path.write_text(json.dumps(export_schema(), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    args = sys.argv
    if len(args) > 1:
        main(Path(args[1]))
    else:
        path = Path.cwd() / "schemas" / "data-model.json"
        main(path)
