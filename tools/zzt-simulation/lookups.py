"""The fingerprints in readiness findings (#289), as whoever does a lookup copies them from `rp-schema readiness`."""

import json
from pathlib import Path

import yaml
from click.testing import CliRunner
from rp_schema.cli import cli


def _listed(root: Path, *args: str) -> list[dict]:
    r = CliRunner().invoke(cli, ["readiness", "zzt", *args, "--root", str(root)])
    assert r.exit_code == 0, (r.output, r.exception)
    return json.loads(r.stdout)


def _save(path: Path, finding: dict) -> None:
    path.write_text(yaml.safe_dump(finding, sort_keys=False, allow_unicode=True, width=1000))


def stamp(root: Path, paths: list[Path]) -> None:
    """Add to each new finding in `paths` the fingerprints listed for it now."""
    tla = root / "data/zzt"
    listed = {tla / e["finding"]: e.get("fingerprints") for e in _listed(root, "--all")}
    for path in paths:
        if prints := listed.get(path):
            _save(path, yaml.safe_load(path.read_text()) | {"fingerprints": prints})


def look_up_again(root: Path, observed_at: object) -> int:
    """Look up every finished check whose inputs changed. Each still passes. Returns how many there were."""
    again = [e for e in _listed(root) if e.get("inputs_changed") and e["status"] in ("done", "not_needed")]
    for e in again:
        path = root / "data/zzt" / e["finding"]
        finding = yaml.safe_load(path.read_text())
        _save(path, finding | {"observed_at": observed_at, "fingerprints": e["fingerprints"]})
    return len(again)
