"""Seams: `rp-schema check` and `rp-schema plan --check` on TLAs still in progress (#259)."""

import json
import shutil
from typing import TYPE_CHECKING

import pytest
import yaml
from click.testing import CliRunner
from pytest import param

from rp_schema.cli import cli
from rp_schema.planner import load_catalogs
from tests.conftest import REFERENCE

from .test_planner import META, write_tla
from .test_target_state_agent import TLA_INFO

if TYPE_CHECKING:
    from pathlib import Path

CAP = "evidence/capability-resilience.md"
TASK = "evidence/tasks/entra_onboarding/DEV.yaml"
FINDING = "evidence/readiness/infrastructure_repo.yaml"


def report(entry: str) -> str:
    """A capability report with one repository entry."""
    return f"# R\n\n```yaml\ncapability: resilience\nrepositories:\n  repo1: {entry}\n```\n"


@pytest.fixture
def root(tmp_path: Path, monkeypatch) -> Path:
    """A repo root with the real catalogs and schema, and no baseline to compare with."""
    shutil.copytree(REFERENCE, tmp_path / "reference")
    shutil.copytree(REFERENCE.parent / "schemas", tmp_path / "schemas")
    monkeypatch.setattr("rp_schema.cli.base_from_git", lambda *_: None)
    monkeypatch.setattr("rp_schema.migrate.check.RELEASED", True)  # these roots hold TLA data
    for other in ("check_reference", "check_refs"):  # they need the repo's docs and skills
        monkeypatch.setattr(f"rp_schema.cli.{other}", lambda _: [])
    return tmp_path


def put(root: Path, rel: str, text: str) -> None:
    """Write a file under data/tst."""
    path = root / "data" / "tst" / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def check(root: Path):
    """Invoke `rp-schema check`."""
    return CliRunner().invoke(cli, ["check", "--root", str(root)])


def write_planned_tla(root: Path, **files: str) -> Path:
    """A TLA with every file, and the plan.yaml the planner writes for it."""
    tla = write_tla(root, load_catalogs(root / "reference"), **files)
    result = CliRunner().invoke(cli, ["plan", "--root", str(root)])
    assert result.exit_code == 0, result.output
    return tla


def plan_check(root: Path):
    """Invoke `rp-schema plan --check`."""
    return CliRunner().invoke(cli, ["plan", "--check", "--root", str(root)])


@pytest.mark.parametrize(
    ("rel", "text"),
    [
        param(CAP, report("{applicability: unknown}"), id="only-evidence"),
        param("tla_info.yaml", yaml.safe_dump(TLA_INFO), id="only-tla-info"),
    ],
)
def test_a_tla_that_has_just_started_passes(root: Path, rel: str, text: str):
    """Neither target_state.yaml nor plan.yaml is needed yet; an `unknown` applicability is not malformed."""
    put(root, rel, text)

    for result in (check(root), plan_check(root)):
        assert result.exit_code == 0, result.output


@pytest.mark.parametrize(
    ("rel", "text"),
    [
        param(CAP, "no block here\n", id="no-block"),
        param(CAP, report("present"), id="entry-not-a-mapping"),
        param(CAP, report("{applicability: present, activation: active, mechanisms: 5}"), id="wrong-type"),
        param(TASK, "client_id: 5\n", id="task-result"),
        param(TASK, ": [\n", id="task-not-yaml"),
        param("evidence/tasks/nope/DEV.yaml", "{}\n", id="unknown-task"),
        param(FINDING, "status: finished\n", id="finding"),
        param("evidence/readiness/nope.yaml", "{}\n", id="unknown-check"),
        param(FINDING, "observed_at: 2026-02-30\n", id="impossible-date"),
        param(TASK, "client_id: !!bool x\n", id="bad-yaml-tag"),
        param(TASK, "client_id: !!int ''\n", id="empty-int"),
        param(TASK, "client_id: !!timestamp x\n", id="bad-timestamp"),
    ],
)
def test_malformed_evidence_fails_check_naming_the_file(root: Path, rel: str, text: str):
    """Evidence that `extract` would reject fails `check`."""
    put(root, rel, text)

    result = check(root)

    assert result.exit_code == 1
    assert f"tst: {rel}: " in result.output


def test_evidence_that_is_not_utf8_fails_check(root: Path):
    """An unreadable file is reported, not a traceback."""
    put(root, CAP, "")
    (root / "data" / "tst" / CAP).write_bytes(b"\xff")

    result = check(root)

    assert f"tst: {CAP}: cannot read" in result.output


def test_undecided_items_with_a_current_plan_pass_and_a_stale_plan_fails(root: Path):
    """The plan is still compared once it exists."""
    answer = {"will_migrate": True, "mirror_repo_url": "create"}
    undecided = json.dumps({"meta": META, "suggestions": {"will_migrate.repo1": answer}, "answers": {}})
    plan = write_planned_tla(root, **{"decisions:will_migrate.json": undecided}) / "plan.yaml"

    for result in (check(root), plan_check(root)):
        assert result.exit_code == 0, result.output

    plan.write_text(plan.read_text(encoding="utf-8") + "# edited\n", encoding="utf-8")

    assert plan_check(root).exit_code == 1


@pytest.mark.parametrize("missing", ["plan.yaml", "target_state.yaml"])
def test_only_one_of_target_state_and_plan_fails_plan_check(root: Path, missing: str):
    """One file without the other is an inconsistency, not unfinished work."""
    (write_planned_tla(root) / missing).unlink()

    assert plan_check(root).exit_code == 1
