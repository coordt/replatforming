"""uv run python -m replatforming.models  # rewrites schemas/data-model.json"""

import json
from pathlib import Path

from . import export_schema

OUT = Path(__file__).parents[3] / "schemas" / "data-model.json"
OUT.write_text(json.dumps(export_schema(), indent=2) + "\n")
