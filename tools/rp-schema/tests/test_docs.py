"""Tests for generated field regions and `rp-schema docs [--check]` (docs/specs/reference-docs-spec.md)."""

from typing import TYPE_CHECKING, Literal

import pytest
from click.testing import CliRunner
from pydantic import Field
from pytest import param

from rp_schema.cli import cli, repo_root
from rp_schema.docs import SKIP, docs_problems, reachable
from rp_schema.models import DOC_MODELS, Maybe, Opt
from rp_schema.models.base import Model

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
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


def run(
    tmp_path: Path,
    *,
    write: bool = False,
    roots: Sequence[type[Model]] = (Outer,),
    skip: Iterable[str] = SKIP,
) -> list[str]:
    """Problems found (or fixed, with `write`) for the docs under `tmp_path`."""
    return docs_problems(tmp_path / "docs", list(roots), skip=skip, write=write)


@pytest.fixture
def rendered(tmp_path: Path) -> str:
    """The text of a page after `Outer` and `Inner` regions were generated."""
    p = page(tmp_path, "a.md", "Outer", "Inner")
    assert run(tmp_path, write=True) == []
    return p.read_text(encoding="utf-8")


MALFORMED = [
    param(f"{OPEN.format('Outer')}\n- x\n", "unclosed", id="unclosed-open"),
    param(f"{CLOSE}\n", "without an opening", id="close-without-open"),
    param(f"{OPEN.format('Outer')}\n{OPEN.format('Inner')}\n{CLOSE}\n", "unclosed", id="nested-open"),
    param(f"{OPEN.format('Nope')}\n{CLOSE}\n", "unknown class", id="unknown-class"),
    param("<!-- rp-schema:fields -->\n", "malformed", id="malformed-marker"),
]


class TestRenderRegions:
    def test_literal_values_and_maybe_are_rendered(self, rendered: str):
        """A `Literal` lists its values and a `Maybe` field says it may be `unknown`."""
        assert "- **kind:** The kind. One of `a`, `b`. May be `unknown`." in rendered

    def test_opt_field_is_rendered_optional(self, rendered: str):
        """An `Opt` field is marked optional."""
        assert "- **note:** A note. Optional." in rendered

    def test_nested_model_links_to_its_region(self, rendered: str):
        """A nested model links to the page holding its region."""
        assert "- **inner:** The part. See [`Inner`](a.md#inner)." in rendered

    def test_nested_model_fields_get_their_own_region(self, rendered: str):
        """Each class's region lists its own fields."""
        assert "- **size:** How big." in rendered

    def test_fields_keep_declaration_order(self, rendered: str):
        """Fields render in model declaration order."""
        assert rendered.index("**kind:**") < rendered.index("**note:**") < rendered.index("**inner:**")

    def test_hand_written_prose_survives_a_write(self, rendered: str):
        """Writing regions leaves the surrounding prose alone."""
        assert "prose" in rendered

    def test_nested_model_without_region_is_plain_name(self, tmp_path: Path):
        """A nested model with no region is named without a link."""
        p = page(tmp_path, "a.md", "Outer")
        run(tmp_path, write=True, skip=["Inner"])

        assert "See `Inner`." in p.read_text(encoding="utf-8")


class TestCheckDocs:
    def test_check_reports_stale_region(self, tmp_path: Path):
        """`--check` mode reports a stale region as out of date."""
        page(tmp_path, "a.md", "Outer", "Inner")

        assert any("out of date" in x for x in run(tmp_path))

    def test_check_writes_nothing(self, tmp_path: Path):
        """`--check` mode leaves the page untouched."""
        p = page(tmp_path, "a.md", "Outer", "Inner")
        before = p.read_text(encoding="utf-8")
        run(tmp_path)

        assert p.read_text(encoding="utf-8") == before

    def test_write_makes_check_pass(self, tmp_path: Path):
        """After a write, a check finds nothing."""
        page(tmp_path, "a.md", "Outer", "Inner")
        run(tmp_path, write=True)

        assert run(tmp_path) == []

    def test_missing_description_is_reported(self, tmp_path: Path):
        """A field with no description is a problem."""

        class Bare(Model):
            x: int

        page(tmp_path, "a.md", "Bare")

        assert any("Bare.x" in x and "description" in x for x in run(tmp_path, roots=[Bare]))

    def test_duplicate_region_is_reported(self, tmp_path: Path):
        """Two regions for one class are a problem."""
        page(tmp_path, "a.md", "Outer", "Outer")

        assert any("Outer" in x and "2 regions" in x for x in run(tmp_path, write=True))

    def test_missing_region_is_reported(self, tmp_path: Path):
        """A reachable class with no region is a problem."""
        page(tmp_path, "a.md", "Outer", "Outer")

        assert any("Inner" in x and "no region" in x for x in run(tmp_path, write=True))

    def test_skipped_classes_are_exempt_from_coverage(self, tmp_path: Path):
        """A class named in `skip` needs no region."""
        page(tmp_path, "a.md", "Outer")

        assert run(tmp_path, write=True, skip=["Inner"]) == []


class TestMalformedMarkers:
    @pytest.mark.parametrize(("body", "needle"), MALFORMED)
    def test_malformed_markers_are_problems_not_crashes(self, tmp_path: Path, body: str, needle: str):
        """A malformed marker is reported as a problem."""
        (tmp_path / "docs").mkdir()
        (tmp_path / "docs" / "a.md").write_text(body, encoding="utf-8")

        problems = run(tmp_path, write=True, skip=["Outer", "Inner"])

        assert any(needle in x for x in problems), problems

    @pytest.mark.parametrize(("body", "needle"), MALFORMED)
    def test_page_with_malformed_markers_is_not_rewritten(self, tmp_path: Path, body: str, needle: str):
        """A page with a marker problem is left untouched by a write."""
        (tmp_path / "docs").mkdir()
        (tmp_path / "docs" / "a.md").write_text(body, encoding="utf-8")
        run(tmp_path, write=True, skip=["Outer", "Inner"])

        assert (tmp_path / "docs" / "a.md").read_text(encoding="utf-8") == body


class TestScanDocs:
    def test_aliased_field_is_listed_under_its_alias(self, tmp_path: Path):
        """The list names the key as data files spell it, such as `from`, not the Python field name."""

        class Aliased(Model):
            """A model with an aliased field."""

            from_: str = Field(alias="from", description="The old key.")

        p = page(tmp_path, "a.md", "Aliased")

        assert run(tmp_path, write=True, roots=(Aliased,)) == []
        assert "- **from:** The old key." in p.read_text(encoding="utf-8")

    def test_only_top_level_docs_are_scanned(self, tmp_path: Path):
        """Pages in subfolders of `docs/` are ignored."""
        page(tmp_path, "a.md", "Outer", "Inner")
        sub = tmp_path / "docs" / "tasks"
        sub.mkdir()
        (sub / "t.md").write_text(f"{OPEN.format('Outer')}\n", encoding="utf-8")

        assert run(tmp_path, write=True) == []

    def test_model_class_names_are_unique(self):
        """Regions are keyed by class name, so no two reachable classes may share one."""
        names = [c.__name__ for c in reachable(DOC_MODELS)]

        assert len(names) == len(set(names))


class TestDocsCli:
    def test_cli_docs_check_fails_on_stale_pages(self, tmp_path: Path):
        """`rp-schema docs --check` exits 1 when regions are stale."""
        (tmp_path / "docs").mkdir()
        names = sorted({c.__name__ for c in reachable(DOC_MODELS)} - SKIP)
        (tmp_path / "docs" / "all.md").write_text(
            "".join(f"{OPEN.format(n)}\n{CLOSE}\n" for n in names), encoding="utf-8"
        )

        assert CliRunner().invoke(cli, ["docs", "--check", "--root", str(tmp_path)]).exit_code == 1

    def test_cli_docs_write_then_check_passes(self, tmp_path: Path):
        """`rp-schema docs` writes the regions so `--check` then exits 0."""
        (tmp_path / "docs").mkdir()
        names = sorted({c.__name__ for c in reachable(DOC_MODELS)} - SKIP)
        (tmp_path / "docs" / "all.md").write_text(
            "".join(f"{OPEN.format(n)}\n{CLOSE}\n" for n in names), encoding="utf-8"
        )

        r = CliRunner()

        assert r.invoke(cli, ["docs", "--root", str(tmp_path)]).exit_code == 0
        assert r.invoke(cli, ["docs", "--check", "--root", str(tmp_path)]).exit_code == 0


class TestRepoRoot:
    def test_repo_root_found_from_subdirectory(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """The default root is the nearest ancestor holding `.git`, not the working directory."""
        (tmp_path / ".git").mkdir()
        sub = tmp_path / "tools" / "x"
        sub.mkdir(parents=True)
        monkeypatch.chdir(sub)

        assert repo_root() == tmp_path
