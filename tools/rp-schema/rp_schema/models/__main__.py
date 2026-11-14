"""
Rewrites schemas/data-model.json.

Call with `uv run python -m rp_schema.models`
"""

import json
from pathlib import Path

from . import export_schema


def main() -> None:
    """Writes the data model schema to `schemas/data-model.json`."""
    out = Path(__file__).parents[3] / "schemas" / "data-model.json"
    out.write_text(json.dumps(export_schema(), indent=2) + "\n")


if __name__ == "__main__":
    main()
