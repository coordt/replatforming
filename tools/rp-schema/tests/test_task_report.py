"""Seam: `task_report(reference)` / `to_mermaid` and the `rp-schema tasks` command."""

import pytest
import yaml
from click.testing import CliRunner
from pytest import param

from rp_schema.cli import cli
from rp_schema.task_report import task_report, to_mermaid
from tests.conftest import HUMAN

SKILL = {"skill": "x.md"}
GRAPH = {"applies_when": {"item": "graph_access.*"}}

TASKS = {
    "access": {"scope": "tla", "group": "front", "executor": HUMAN, "trigger": "always"},
    "grant_a": {"scope": "tla", "group": "front", "executor": SKILL, "trigger": GRAPH, "requires": ["access"]},
    "grant_b": {"scope": "tla", "group": "front", "executor": SKILL, "trigger": GRAPH, "requires": ["ghost"]},
    "secrets": {"scope": "environment", "group": "back", "executor": SKILL, "trigger": "capability_outcome"},
    "mirror": {
        "scope": "repository",
        "group": "back",
        "executor": SKILL,
        "trigger": "always",
        "changes_repository": "application",
    },
    "modernize": {
        "scope": "repository",
        "group": "back",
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
    groups = {"front": "Front door", "back": "Back office"}
    doc = {"meta": {"version": "1.0"}, "groups": groups, "tasks": tasks}
    (ref / "tasks.yaml").write_text(yaml.safe_dump(doc, sort_keys=False))
    return ref


class TestReport:
    def test_graph_has_shared_triggers_missing_ids_conditional_and_chain_edges(self, tmp_path):
        """Identical triggers share a node, `always` has none, dangling ids are missing nodes."""
        report, problems = task_report(write(tmp_path, TASKS))

        assert problems == []

        kinds = {k: n["kind"] for k, n in report["nodes"].items()}
        assert kinds["t_access"] == "human"
        assert kinds["t_mirror"] == "skill"
        assert kinds["t_ghost"] == "missing"
        assert [k for k, v in kinds.items() if v == "trigger"] == [
            "g_1",
            "g_cap",
        ]  # graph_access.* shared, no `always`

        text = to_mermaid(report)
        assert "g_1 --> t_grant_a" in text
        assert "g_1 --> t_grant_b" in text
        assert "g_cap --> t_secrets" in text
        assert "t_access --> t_grant_a" in text
        assert "t_ghost --> t_grant_b" in text
        assert "t_secrets -.->|consumes_secret| t_modernize" in text
        assert "t_mirror ==> t_modernize" in text
        assert "==>" not in to_mermaid(report, chain=False)

    def test_groups_box_their_tasks_and_leave_triggers_and_missing_ids_outside(self, tmp_path):
        """Each group is a titled subgraph of its tasks, in `groups` order; `groups=False` draws no boxes."""
        report, _ = task_report(write(tmp_path, TASKS))
        lines = to_mermaid(report).splitlines()
        front = lines.index('  subgraph grp_front["Front door"]')

        back = lines.index('  subgraph grp_back["Back office"]')

        assert front < back
        assert [ln.split("[")[0].strip() for ln in lines[front + 1 : lines.index("  end", front)]] == [
            "t_access", "t_grant_a", "t_grant_b",
        ]  # fmt: skip

        outside = lines[lines.index("  end", back) + 1 :]
        assert any(ln.startswith("  t_ghost[") for ln in outside)
        assert any(ln.startswith("  g_1(") for ln in outside)
        assert "subgraph" not in to_mermaid(report, groups=False)

    def test_rows_one_per_task_in_file_order_with_formatted_cells(self, tmp_path):
        """Group title, skill-or-role executor, `; `-joined requires with `(when: …)`; triggers/missing ids omitted."""
        report, _ = task_report(write(tmp_path, TASKS))

        assert report["columns"] == ["group", "id", "scope", "executor", "requires"]
        assert report["rows"] == [
            ["Front door", "access", "tla", "app_team", ""],
            ["Front door", "grant_a", "tla", "skill", "access"],
            ["Front door", "grant_b", "tla", "skill", "ghost"],
            ["Back office", "secrets", "environment", "skill", ""],
            ["Back office", "mirror", "repository", "skill", ""],
            ["Back office", "modernize", "repository", "skill", "secrets (when: consumes_secret)"],
        ]

    def test_multiple_requires_are_joined(self, tmp_path):
        """Plain and conditional requires mix in one cell."""
        tasks = {
            **TASKS,
            "grant_a": {**TASKS["grant_a"], "requires": ["access", {"task": "secrets", "when": "consumes_secret"}]},
        }

        report, _ = task_report(write(tmp_path, tasks))

        assert {r[1]: r[4] for r in report["rows"]}["grant_a"] == "access; secrets (when: consumes_secret)"

    @pytest.mark.parametrize(
        "tasks",
        [
            param({"bad": {"scope": "tla", "executor": SKILL, "trigger": 5}}, id="numeric-trigger"),
            param(
                {"bad": {"scope": "tla", "executor": SKILL, "trigger": "always", "requires": None}}, id="requires-null"
            ),
            param({"bad": "not a mapping"}, id="entry-not-a-mapping"),
            param(None, id="tasks-null"),
        ],
    )
    def test_malformed_catalog_is_a_clean_cli_error(self, tmp_path, tasks):
        """Malformed entries are listed on stderr, exit 1, nothing written."""
        write(tmp_path, tasks)

        result = CliRunner().invoke(cli, ["tasks", "--root", str(tmp_path)])

        assert result.exit_code == 1
        assert result.exception is None or isinstance(result.exception, SystemExit)
        assert "tasks.yaml" in result.stderr
        assert not (tmp_path / "build").exists()

    def test_page_embeds_the_table(self, tmp_path):
        """The page carries the rows and columns for display and export."""
        write(tmp_path, TASKS)
        CliRunner().invoke(cli, ["tasks", "--root", str(tmp_path)])

        page = (tmp_path / "build" / "tasks.html").read_text()

        assert '"columns": ["group", "id", "scope", "executor", "requires"]' in page
        assert "secrets (when: consumes_secret)" in page

    def test_cli_writes_the_page(self, tmp_path):
        """The page embeds the data in place of the placeholder."""
        write(tmp_path, TASKS)

        result = CliRunner().invoke(cli, ["tasks", "--root", str(tmp_path)])

        assert result.exit_code == 0, result.stderr

        page = (tmp_path / "build" / "tasks.html").read_text()
        assert "t_ghost" in page
        assert "__DATA__" not in page

    def test_selector_is_one_node_with_an_edge_to_each_task_that_uses_it(self, tmp_path):
        """The `transformations: application` entry is drawn once, not expanded, and named in the table."""
        selector = {"transformations": "application"}
        base = {"scope": "tla", "group": "back", "executor": SKILL, "trigger": "always"}
        tasks = {"t": base, "d1": base | {"requires": [selector]}, "d2": base | {"requires": ["t", selector]}}

        report, problems = task_report(write(tmp_path, tasks))

        assert problems == []
        assert report["nodes"]["sel_application"]["kind"] == "selector"

        text = to_mermaid(report)
        assert "sel_application --> t_d1" in text
        assert "sel_application --> t_d2" in text
        assert "classDef selector" in text
        assert [r[-1] for r in report["rows"]] == [
            "",
            "transformations: application",
            "t; transformations: application",
        ]
