"""Seam: `docs_problems(docs, ...)` catalog blocks and task pages (docs/specs/reference-docs-spec.md, #140)."""

from typing import TYPE_CHECKING

import pytest

from rp_schema.docs import docs_problems

if TYPE_CHECKING:
    from pathlib import Path

CHECKS = "checks:\n  - id: alpha\n  - id: beta\n"
CAPS = "capabilities:\n  gamma: {}\n"
TASKS = "tasks:\n  t_human:\n    executor: {human: {role: x}}\n  t_skill:\n    executor: {skill: s.md}\n"


def repo(
    tmp_path: Path, *, page: str = "", checks: str = CHECKS, caps: str = CAPS, tasks: str = TASKS, pages=("t_human",)
) -> list[str]:
    """A repo with one docs page, the catalogs and task pages; returns the problems."""
    (tmp_path / "docs" / "tasks").mkdir(parents=True)
    (tmp_path / "reference").mkdir()
    (tmp_path / "docs" / "a.md").write_text(page, encoding="utf-8")
    for name, body in (("readiness-checks", checks), ("capabilities", caps), ("tasks", tasks)):
        (tmp_path / "reference" / f"{name}.yaml").write_text(body, encoding="utf-8")
    for p in pages:
        (tmp_path / "docs" / "tasks" / f"{p}.md").write_text("x", encoding="utf-8")
    return docs_problems(tmp_path / "docs", [], pending=set())


def block(name: str, *items: str) -> str:
    """A catalog block listing `items`."""
    return (
        f"<!-- rp-schema:catalog {name} -->\n" + "".join(f"- `{i}`, prose\n" for i in items) + "<!-- /rp-schema -->\n"
    )


FULL = block("readiness-checks", "alpha", "beta") + block("capabilities", "gamma")


def test_clean_docs_pass(tmp_path):
    """Seam: clean_docs_pass."""
    assert repo(tmp_path, page=FULL) == []


def test_unknown_id_reports_file_and_line(tmp_path):
    """Seam: unknown_id_reports_file_and_line."""
    p = FULL + block("readiness-checks", "nope")
    assert "a.md:9: unknown readiness-checks id `nope`" in repo(tmp_path, page=p)


def test_unmentioned_catalog_id_is_reported(tmp_path):
    """Seam: unmentioned_catalog_id_is_reported."""
    probs = repo(tmp_path, page=block("readiness-checks", "alpha") + block("capabilities", "gamma"))
    assert any("beta" in x and "no catalog block" in x for x in probs), probs


def test_unknown_catalog_name_and_unclosed_block(tmp_path):
    """Seam: unknown_catalog_name_and_unclosed_block."""
    probs = repo(tmp_path, page=FULL + "<!-- rp-schema:catalog tasks -->\n- `x`\n")
    assert any("unknown catalog tasks" in x for x in probs), probs
    assert any("unclosed" in x for x in probs), probs


def test_task_pages_missing_and_orphaned(tmp_path):
    """Seam: task_pages_missing_and_orphaned."""
    probs = repo(tmp_path, page=FULL, pages=("stray",))
    assert any("t_human" in x and "no page" in x for x in probs), probs
    assert any("stray.md" in x and "no task" in x for x in probs), probs
    assert not any("t_skill" in x for x in probs)  # skill tasks have no human how-to


@pytest.mark.parametrize(
    "bad", ["", "null\n", "- 1\n", "checks:\n", "checks: 3\n", "checks: [1, {id: 2}, {}]\n", "{{{"]
)
def test_malformed_readiness_catalog_is_reported(tmp_path, bad):
    """Seam: malformed_readiness_catalog_is_reported."""
    assert repo(tmp_path, page=FULL, checks=bad)


@pytest.mark.parametrize("bad", ["", "capabilities:\n", "capabilities: [a]\n", "- 1\n"])
def test_malformed_capabilities_catalog_is_reported(tmp_path, bad):
    """Seam: malformed_capabilities_catalog_is_reported."""
    assert repo(tmp_path, page=FULL, caps=bad)


@pytest.mark.parametrize("bad", ["", "tasks:\n", "tasks: [a]\n", "tasks: {a: null, b: 3}\n", "- 1\n"])
def test_malformed_tasks_catalog_is_reported(tmp_path, bad):
    """Seam: malformed_tasks_catalog_is_reported."""
    assert repo(tmp_path, page=FULL, tasks=bad, pages=())
