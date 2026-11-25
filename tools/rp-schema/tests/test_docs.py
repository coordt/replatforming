"""Seam: `docs_problems(docs, roots, ...)` and `rp-schema docs [--check]` (docs/specs/reference-docs-spec.md)."""

from typing import TYPE_CHECKING, Literal

import pytest
from click.testing import CliRunner
from pydantic import Field

from rp_schema.cli import cli
from rp_schema.docs import SKIP, docs_problems, reachable
from rp_schema.models import FILE_MODELS, Maybe, Opt
from rp_schema.models.base import Model

if TYPE_CHECKING:
    from pathlib import Path

OPEN, CLOSE = "<!-- rp-schema:fields {} -->", "<!-- /rp-schema -->"


class Inner(Model):
    """A nested model."""

    size: int = Field(description="How big.")


class Outer(Model):
    """The page's model."""

    kind: Maybe[Literal["a", "b"]] = Field(description="The kind.")
    note: Opt[str] = Field(default=None, description="A note.")
    inner: Inner = Field(description="The part.")


def page(tmp_path: Path, name: str, *regions: str, extra: str = "") -> Path:
    """A docs page holding an empty region per class name."""
    docs = tmp_path / "docs"
    docs.mkdir(exist_ok=True)
    body = "\n".join(f"{OPEN.format(r)}\n{CLOSE}\n" for r in regions)
    (docs / name).write_text(f"# T\n\nprose\n\n{body}{extra}", encoding="utf-8")
    return docs / name


def run(tmp_path: Path, *, write: bool = False, roots=(Outer,), pending=()) -> list[str]:
    """Problems found (or fixed, with `write`) for the docs under `tmp_path`."""
    return docs_problems(tmp_path / "docs", list(roots), pending=set(pending), write=write)


def test_renders_literal_maybe_opt_and_nested_link(tmp_path):
    """Seam: renders_literal_maybe_opt_and_nested_link."""
    p = page(tmp_path, "a.md", "Outer", "Inner")
    assert run(tmp_path, write=True) == []
    text = p.read_text(encoding="utf-8")
    assert "- **kind:** The kind. One of `a`, `b`. May be `unknown`." in text
    assert "- **note:** A note. Optional." in text
    assert "- **inner:** The part. See [`Inner`](a.md#inner)." in text
    assert "- **size:** How big." in text
    assert text.index("**kind:**") < text.index("**note:**") < text.index("**inner:**")  # declaration order
    assert "prose" in text  # hand-written prose survives


def test_nested_model_without_region_is_plain_name(tmp_path):
    """Seam: nested_model_without_region_is_plain_name."""
    p = page(tmp_path, "a.md", "Outer")
    run(tmp_path, write=True, pending=["Inner"])
    assert "See `Inner`." in p.read_text(encoding="utf-8")


def test_check_detects_stale_region_and_writes_nothing(tmp_path):
    """Seam: check_detects_stale_region_and_writes_nothing."""
    p = page(tmp_path, "a.md", "Outer", "Inner")
    before = p.read_text(encoding="utf-8")
    assert any("out of date" in x for x in run(tmp_path))
    assert p.read_text(encoding="utf-8") == before
    run(tmp_path, write=True)
    assert run(tmp_path) == []


def test_missing_description_is_reported(tmp_path):
    """Seam: missing_description_is_reported."""

    class Bare(Model):
        x: int

    page(tmp_path, "a.md", "Bare")
    assert any("Bare.x" in x and "description" in x for x in run(tmp_path, roots=[Bare]))


def test_coverage_missing_and_duplicate_region(tmp_path):
    """Seam: coverage_missing_and_duplicate_region."""
    page(tmp_path, "a.md", "Outer", "Outer")
    problems = run(tmp_path, write=True)
    assert any("Outer" in x and "2 regions" in x for x in problems)
    assert any("Inner" in x and "no region" in x for x in problems)


def test_pending_classes_are_exempt_from_coverage(tmp_path):
    """Seam: pending_classes_are_exempt_from_coverage."""
    page(tmp_path, "a.md", "Outer")
    assert run(tmp_path, write=True, pending=["Inner"]) == []


@pytest.mark.parametrize(
    ("body", "needle"),
    [
        (f"{OPEN.format('Outer')}\n- x\n", "unclosed"),
        (f"{CLOSE}\n", "without an opening"),
        (f"{OPEN.format('Outer')}\n{OPEN.format('Inner')}\n{CLOSE}\n", "unclosed"),
        (f"{OPEN.format('Nope')}\n{CLOSE}\n", "unknown class"),
        ("<!-- rp-schema:fields -->\n", "malformed"),
    ],
)
def test_malformed_markers_are_problems_not_crashes(tmp_path, body, needle):
    """Seam: malformed_markers_are_problems_not_crashes."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "a.md").write_text(body, encoding="utf-8")
    problems = run(tmp_path, write=True, pending=["Outer", "Inner"])
    assert any(needle in x for x in problems), problems
    assert (tmp_path / "docs" / "a.md").read_text(encoding="utf-8") == body  # untouched on problems


def test_only_top_level_docs_are_scanned(tmp_path):
    """Seam: only_top_level_docs_are_scanned."""
    page(tmp_path, "a.md", "Outer", "Inner")
    sub = tmp_path / "docs" / "tasks"
    sub.mkdir()
    (sub / "t.md").write_text(f"{OPEN.format('Outer')}\n", encoding="utf-8")
    assert run(tmp_path, write=True) == []


def test_model_class_names_are_unique():
    """Seam: regions are keyed by class name, so two reachable classes must not share one."""
    names = [c.__name__ for c in reachable(FILE_MODELS)]
    assert len(names) == len(set(names))


def test_cli_docs_writes_then_checks(tmp_path):
    """Seam: cli_docs_writes_then_checks."""
    (tmp_path / "docs").mkdir()
    names = sorted({c.__name__ for c in reachable(FILE_MODELS)} - SKIP)
    (tmp_path / "docs" / "all.md").write_text("".join(f"{OPEN.format(n)}\n{CLOSE}\n" for n in names), encoding="utf-8")
    r = CliRunner()
    assert r.invoke(cli, ["docs", "--check", "--root", str(tmp_path)]).exit_code == 1
    assert r.invoke(cli, ["docs", "--root", str(tmp_path)]).exit_code == 0
    assert r.invoke(cli, ["docs", "--check", "--root", str(tmp_path)]).exit_code == 0
