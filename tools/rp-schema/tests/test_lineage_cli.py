"""Seam: `rp-schema check` (cli) runs the Lineage check against the real TargetState (spec: "The check")."""

from pathlib import Path

import pytest
from click.testing import CliRunner

from rp_schema.cli import cli
from rp_schema.lineage import walk
from rp_schema.models import TargetState

REPO = Path(__file__).parent.parent.parent.parent
ROWS = walk(TargetState).rows


def run_check():
    """Run `rp-schema check` against the repo."""
    return CliRunner().invoke(cli, ["check", "--root", str(REPO), "--base", "HEAD"])


def test_check_passes_and_prints_summary_on_the_real_target_state():
    """Check passes and prints summary on the real target state."""
    result = run_check()
    assert result.exit_code == 0, result.stderr
    assert f"lineage: {len(ROWS)} fields," in result.stderr


@pytest.mark.parametrize(
    ("text", "message"),
    [("{not json", "not JSON"), ('{"path": "x"}', "patch: not a list")],
    ids=["not JSON", "not a list"],
)
def test_lineage_apply_refuses_a_malformed_patch_file(tmp_path, text, message):
    """Lineage apply refuses a malformed patch file."""
    patch = tmp_path / "patch.json"
    patch.write_text(text, encoding="utf-8")
    result = CliRunner().invoke(cli, ["lineage", "apply", str(patch), "--root", str(REPO)])
    assert result.exit_code != 0
    assert message in result.output + result.stderr


@pytest.mark.parametrize("row", ROWS, ids=lambda r: r.path)
def test_removing_an_x_origin_fails_check(row, monkeypatch):
    """Removing an x-origin fails the check."""
    cls, name = next(
        (c, n) for c, n in reversed(row.fields) if "x-origin" in (c.model_fields[n].json_schema_extra or {})
    )
    extra = dict(cls.model_fields[name].json_schema_extra)
    del extra["x-origin"]
    monkeypatch.setattr(cls.model_fields[name], "json_schema_extra", extra)
    result = run_check()
    assert result.exit_code == 1
    assert "x-origin" in result.stderr
