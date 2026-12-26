"""Tests for the example key-path check inside `docs_problems` (docs/specs/reference-docs-spec.md)."""

from typing import TYPE_CHECKING

import pytest
from pydantic import Field
from pytest import param

from rp_schema.docs import docs_problems
from rp_schema.models.base import Model

if TYPE_CHECKING:
    from pathlib import Path


class Leaf(Model):
    """A map value."""

    size: int = Field(description="How big.")


class Part(Model):
    """A nested model."""

    label: str = Field(description="Name.")


class Thing(Model):
    """The page's model."""

    part: Part = Field(description="The part.")
    leaves: dict[str, Leaf] = Field(description="Leaves by name.")
    items: list[Part] = Field(description="Parts.")


class Other(Model):
    """Marker-selected model."""

    other: str = Field(description="Other.")


def check(tmp_path: Path, yaml_text: str, name: str = "data-thing.md", above: str = "") -> list[str]:
    """Problems for a docs page holding one `yaml` block, optionally preceded by `above`."""
    docs = tmp_path / "docs"
    docs.mkdir(exist_ok=True)
    (docs / name).write_text(f"# T\n\n{above}```yaml\n{yaml_text}```\n", encoding="utf-8")
    return docs_problems(docs, [Thing, Other], skip={"Thing", "Other", "Part", "Leaf"})


class TestCheckExamples:
    def test_valid_example_with_placeholder_map_and_omissions(self, tmp_path: Path):
        """Placeholders, map keys and omitted fields are accepted."""
        ok = "part:\n  label: x\n  ...: ...\nleaves:\n  anything:\n    size: ...\nitems:\n  - label: y\n"

        assert check(tmp_path, ok) == []

    @pytest.mark.parametrize(
        ("yaml_text", "problem"),
        [
            param("part:\n  label: x\nbogus: 1\n", "6: unknown key `bogus` (in Thing)", id="unknown-top-level-key"),
            param("part:\n  title: x\n", "5: unknown key `part.title` (in Thing)", id="renamed-nested-key"),
            param("items:\n  - name: x\n", "5: unknown key `items[].name` (in Thing)", id="renamed-key-in-list-item"),
            param(
                "leaves:\n  k1:\n    width: 1\n",
                "6: unknown key `leaves.k1.width` (in Thing)",
                id="dict-keyed-level-continues-into-value-model",
            ),
            param("- a\n- b\n", "3: example is not a mapping", id="non-mapping-block"),
        ],
    )
    def test_a_bad_block_is_reported_with_file_and_line(self, tmp_path: Path, yaml_text: str, problem: str):
        """A key is reported with its path, `[]` for list items; a map level accepts any key and checks under it."""
        assert check(tmp_path, yaml_text) == [f"data-thing.md:{problem}"]

    @pytest.mark.parametrize(
        ("yaml_text", "name", "problem"),
        [
            param("a: [unclosed\n", "data-thing.md", "not valid YAML", id="invalid-yaml"),
            param("other: 1\n", "data-x.md", "no model", id="block-without-model"),
        ],
    )
    def test_an_uncheckable_block_is_reported(self, tmp_path: Path, yaml_text: str, name: str, problem: str):
        """Unparsable YAML, or a block with no marker and no matching page model, is a problem, not a crash."""
        assert problem in check(tmp_path, yaml_text, name)[0]

    def test_empty_block_is_ignored(self, tmp_path: Path):
        """An empty block has no keys to check."""
        assert check(tmp_path, "") == []

    def test_marker_selects_model(self, tmp_path: Path):
        """An example marker above the fence picks the model to check against."""
        assert check(tmp_path, "other: 1\n", "data-x.md", "<!-- rp-schema:example Other -->\n") == []
