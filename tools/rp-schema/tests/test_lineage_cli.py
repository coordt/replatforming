"""Seam: `rp-schema check` (cli) runs the Lineage check against the real TargetState (spec: "The check")."""

from pathlib import Path

import pytest
from click.testing import CliRunner
from pytest import param

from rp_schema.cli import cli
from rp_schema.lineage import walk
from rp_schema.models import TargetState

REPO = Path(__file__).parent.parent.parent.parent
ROWS = walk(TargetState).rows


def run_check():
    """Run `rp-schema check` against the repo."""
    return CliRunner().invoke(cli, ["check", "--root", str(REPO), "--base", "HEAD"])


# ponytail: every-row coverage of the rule is `test_missing_x_origin` in test_lineage_check; here only the CLI wiring.
EXIT_ROWS = ["target_platform", "application_repos.*.mirror_repo_url", "networks.*[kind=azure].subnets.*"]


class TestCheck:
    def test_check_passes_and_prints_summary_on_the_real_target_state(self):
        """Check passes and prints summary on the real target state."""
        result = run_check()

        assert result.exit_code == 0, result.stderr
        assert f"lineage: {len(ROWS)} fields," in result.stderr

    @pytest.mark.parametrize("row", [param(r, id=r.path) for r in ROWS if r.path in EXIT_ROWS])
    def test_removing_an_x_origin_fails_check(self, row, monkeypatch):
        """Removing an x-origin fails `rp-schema check`, for a top-level, a dict-nested and a discriminated field."""
        cls, name = next(
            (c, n) for c, n in reversed(row.fields) if "x-origin" in (c.model_fields[n].json_schema_extra or {})
        )
        extra = dict(cls.model_fields[name].json_schema_extra)
        del extra["x-origin"]
        monkeypatch.setattr(cls.model_fields[name], "json_schema_extra", extra)

        result = run_check()

        assert result.exit_code == 1
        assert "x-origin" in result.stderr


class TestLineageApply:
    @pytest.mark.parametrize(
        ("text", "message"),
        [param("{not json", "not JSON", id="not JSON"), param('{"path": "x"}', "patch: not a list", id="not a list")],
    )
    def test_lineage_apply_refuses_a_malformed_patch_file(self, tmp_path, text, message):
        """Lineage apply refuses a malformed patch file."""
        patch = tmp_path / "patch.json"
        patch.write_text(text, encoding="utf-8")

        result = CliRunner().invoke(cli, ["lineage", "apply", str(patch), "--root", str(REPO)])

        assert result.exit_code != 0
        assert message in result.output + result.stderr

    def test_lineage_apply_writes_against_the_root_and_reports_orphans(self, tmp_path, monkeypatch):
        """A clean plan is written with the root's schema kept, then orphans and a count are printed.

        `plan_apply` and `write_and_verify` are replaced so the real model source is never edited; the
        CLI's own job here is the root it resolves, the keep list it passes, and what it prints.
        """
        from rp_schema import cli as cli_mod
        from rp_schema.lineage_apply import Plan

        calls = []
        monkeypatch.setattr(
            cli_mod, "plan_apply", lambda data, target: Plan(edits={tmp_path / "m.py": ""}, orphans=["o1"])
        )
        monkeypatch.setattr(cli_mod, "repo_verify", lambda root: root)
        monkeypatch.setattr(
            cli_mod, "write_and_verify", lambda edits, keep, verify: calls.append((keep, verify)) or []
        )
        patch = tmp_path / "patch.json"
        patch.write_text("[]", encoding="utf-8")

        result = CliRunner().invoke(cli, ["lineage", "--root", str(tmp_path), "apply", str(patch)])

        assert result.exit_code == 0, result.output
        assert calls == [([tmp_path / "schemas" / "data-model.json"], tmp_path)]  # root from `lineage --root`
        assert result.output.splitlines() == ["o1", "applied patch.json to 1 file(s)"]
