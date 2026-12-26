"""Tests for catalog blocks and task pages in `docs_problems` (docs/specs/reference-docs-spec.md, #140)."""

from typing import TYPE_CHECKING

import pytest
from pytest import param

from rp_schema.docs import docs_problems

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

CHECKS = "checks:\n  - id: alpha\n  - id: beta\n"
CAPS = "capabilities:\n  gamma: {}\n"
TASKS = "tasks:\n  t_human:\n    executor: {human: {role: x}}\n  t_skill:\n    executor: {skill: s.md}\n"


def repo(
    tmp_path: Path,
    *,
    page: str = "",
    checks: str = CHECKS,
    caps: str = CAPS,
    tasks: str = TASKS,
    pages: Sequence[str] = ("t_human",),
) -> list[str]:
    """A repo with one docs page, the catalogs and task pages; returns the problems."""
    (tmp_path / "docs" / "tasks").mkdir(parents=True)
    (tmp_path / "reference").mkdir()
    (tmp_path / "docs" / "a.md").write_text(page, encoding="utf-8")
    for name, body in (("readiness-checks", checks), ("capabilities", caps), ("tasks", tasks)):
        (tmp_path / "reference" / f"{name}.yaml").write_text(body, encoding="utf-8")
    for p in pages:
        (tmp_path / "docs" / "tasks" / f"{p}.md").write_text("x", encoding="utf-8")
    return docs_problems(tmp_path / "docs", [])


def block(name: str, *items: str) -> str:
    """A catalog block listing `items`."""
    return (
        f"<!-- rp-schema:catalog {name} -->\n" + "".join(f"- `{i}`, prose\n" for i in items) + "<!-- /rp-schema -->\n"
    )


FULL = block("readiness-checks", "alpha", "beta") + block("capabilities", "gamma")


MALFORMED_CATALOGS = [
    param(which, bad, id=f"{which}-{i}")
    for which, texts in (
        ("checks", ["", "null\n", "- 1\n", "checks:\n", "checks: 3\n", "checks: [1, {id: 2}, {}]\n", "{{{"]),
        ("caps", ["", "capabilities:\n", "capabilities: [a]\n", "- 1\n"]),
        ("tasks", ["", "tasks:\n", "tasks: [a]\n", "tasks: {a: null, b: 3}\n", "- 1\n"]),
    )
    for i, bad in enumerate(texts)
]


class TestCheckDocsCatalog:
    def test_clean_docs_pass(self, tmp_path: Path):
        """Docs listing every catalog id and a page per human task have no problems."""
        assert repo(tmp_path, page=FULL) == []

    def test_unknown_id_reports_file_and_line(self, tmp_path: Path):
        """A listed id missing from its catalog is reported with file and line."""
        p = FULL + block("readiness-checks", "nope")

        assert "a.md:9: unknown readiness-checks id `nope`" in repo(tmp_path, page=p)

    def test_unmentioned_catalog_id_is_reported(self, tmp_path: Path):
        """A catalog id listed in no block is reported."""
        probs = repo(tmp_path, page=block("readiness-checks", "alpha") + block("capabilities", "gamma"))

        assert any("beta" in x and "no catalog block" in x for x in probs), probs

    def test_unknown_catalog_name_is_reported(self, tmp_path: Path):
        """A block naming a catalog that does not exist is reported."""
        probs = repo(tmp_path, page=FULL + "<!-- rp-schema:catalog tasks -->\n- `x`\n")

        assert any("unknown catalog tasks" in x for x in probs), probs

    def test_unclosed_block_is_reported(self, tmp_path: Path):
        """A block with no closing marker is reported."""
        probs = repo(tmp_path, page=FULL + "<!-- rp-schema:catalog tasks -->\n- `x`\n")

        assert any("unclosed" in x for x in probs), probs

    def test_human_task_without_page_is_reported(self, tmp_path: Path):
        """A human-executor task with no page is reported."""
        probs = repo(tmp_path, page=FULL, pages=())

        assert any("t_human" in x and "no page" in x for x in probs), probs

    def test_skill_task_needs_no_page(self, tmp_path: Path):
        """A skill task is documented by its skill file, so it needs no page."""
        assert not any("t_skill" in x for x in repo(tmp_path, page=FULL))

    def test_page_without_task_is_reported(self, tmp_path: Path):
        """A task page matching no task is reported."""
        probs = repo(tmp_path, page=FULL, pages=("t_human", "stray"))

        assert any("stray.md" in x and "no task" in x for x in probs), probs

    @pytest.mark.parametrize(("which", "bad"), MALFORMED_CATALOGS)
    def test_malformed_catalog_is_reported(self, tmp_path: Path, which: str, bad: str):
        """A catalog file that is empty, null or the wrong shape is a problem, not a crash."""
        assert repo(tmp_path, page=FULL, **{which: bad})
