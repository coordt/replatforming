"""Seam: `task_report(reference)` / `to_mermaid` and the `rp-schema tasks` command."""

import pytest
import yaml
from click.testing import CliRunner

from rp_schema.cli import cli
from rp_schema.task_report import task_report, to_mermaid

SKILL = {"skill": "x.md"}
HUMAN = {"human": {"role": "app_team", "instructions": "docs/how.md"}}
GRAPH = {"applies_when": {"item": "graph_access.*"}}

TASKS = {
    "access": {"scope": "tla", "executor": HUMAN, "trigger": "always"},
    "grant_a": {"scope": "tla", "executor": SKILL, "trigger": GRAPH, "requires": ["access"]},
    "grant_b": {"scope": "tla", "executor": SKILL, "trigger": GRAPH, "requires": ["ghost"]},
    "secrets": {"scope": "environment", "executor": SKILL, "trigger": "capability_outcome"},
    "mirror": {"scope": "repository", "executor": SKILL, "trigger": "always", "changes_repository": "application"},
    "modernize": {
        "scope": "repository",
        "executor": SKILL,
        "trigger": "always",
        "requires": [{"task": "secrets", "when": "consumes_secret"}],
        "changes_repository": "application",
    },
}


def write(tmp_path, tasks):
    """A reference dir holding a tasks.yaml with `tasks`."""
    ref = tmp_path / "reference"
    ref.mkdir()
    (ref / "tasks.yaml").write_text(yaml.safe_dump({"meta": {"version": "1.0"}, "tasks": tasks}))
    return ref


def test_graph_has_shared_triggers_missing_ids_conditional_and_chain_edges(tmp_path):
    """Identical triggers share a node, `always` has none, dangling ids are missing nodes."""
    report, problems = task_report(write(tmp_path, TASKS))
    assert problems == []
    kinds = {k: n["kind"] for k, n in report["nodes"].items()}
    assert kinds["t_access"] == "human"
    assert kinds["t_mirror"] == "skill"
    assert kinds["t_ghost"] == "missing"
    assert [k for k, v in kinds.items() if v == "trigger"] == ["g_1", "g_cap"]  # graph_access.* shared, no `always`
    text = to_mermaid(report)
    assert "g_1 --> t_grant_a" in text
    assert "g_1 --> t_grant_b" in text
    assert "g_cap --> t_secrets" in text
    assert "t_access --> t_grant_a" in text
    assert "t_ghost --> t_grant_b" in text
    assert "t_secrets -.->|consumes_secret| t_modernize" in text
    assert "t_mirror ==> t_modernize" in text
    assert "==>" not in to_mermaid(report, chain=False)


@pytest.mark.parametrize(
    "tasks",
    [
        {"bad": {"scope": "tla", "executor": SKILL, "trigger": 5}},
        {"bad": {"scope": "tla", "executor": SKILL, "trigger": "always", "requires": None}},
        {"bad": "not a mapping"},
        None,
    ],
)
def test_malformed_catalog_is_a_clean_cli_error(tmp_path, tasks):
    """Malformed entries are listed on stderr, exit 1, nothing written."""
    write(tmp_path, tasks)
    result = CliRunner().invoke(cli, ["tasks", "--root", str(tmp_path)])
    assert result.exit_code == 1
    assert result.exception is None or isinstance(result.exception, SystemExit)
    assert "tasks.yaml" in result.stderr
    assert not (tmp_path / "build").exists()


def test_cli_writes_the_page(tmp_path):
    """The page embeds the data in place of the placeholder."""
    write(tmp_path, TASKS)
    result = CliRunner().invoke(cli, ["tasks", "--root", str(tmp_path)])
    assert result.exit_code == 0, result.stderr
    page = (tmp_path / "build" / "tasks.html").read_text()
    assert "t_ghost" in page
    assert "__DATA__" not in page
