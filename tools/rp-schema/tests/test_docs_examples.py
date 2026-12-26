"""Tests for the example key-path check inside `docs_problems` (docs/specs/reference-docs-spec.md)."""

from typing import TYPE_CHECKING

from pydantic import Field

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

    def test_unknown_top_level_key_reports_file_line(self, tmp_path: Path):
        """An unknown top-level key is reported with its file and line."""
        assert check(tmp_path, "part:\n  label: x\nbogus: 1\n") == ["data-thing.md:6: unknown key `bogus` (in Thing)"]

    def test_renamed_nested_key(self, tmp_path: Path):
        """An unknown key inside a nested model is reported with its path."""
        assert check(tmp_path, "part:\n  title: x\n") == ["data-thing.md:5: unknown key `part.title` (in Thing)"]

    def test_renamed_key_in_list_item(self, tmp_path: Path):
        """An unknown key inside a list item is reported with a `[]` path."""
        assert check(tmp_path, "items:\n  - name: x\n") == ["data-thing.md:5: unknown key `items[].name` (in Thing)"]

    def test_dict_keyed_level_continues_into_value_model(self, tmp_path: Path):
        """A map level accepts any key and checks the keys under it against the value model."""
        assert check(tmp_path, "leaves:\n  k1:\n    width: 1\n") == [
            "data-thing.md:6: unknown key `leaves.k1.width` (in Thing)"
        ]

    def test_invalid_yaml_is_reported(self, tmp_path: Path):
        """Unparsable YAML is a problem, not a crash."""
        assert "not valid YAML" in check(tmp_path, "a: [unclosed\n")[0]

    def test_non_mapping_block_is_reported(self, tmp_path: Path):
        """A block that is a sequence is reported."""
        assert check(tmp_path, "- a\n- b\n") == ["data-thing.md:3: example is not a mapping"]

    def test_empty_block_is_ignored(self, tmp_path: Path):
        """An empty block has no keys to check."""
        assert check(tmp_path, "") == []

    def test_marker_selects_model(self, tmp_path: Path):
        """An example marker above the fence picks the model to check against."""
        assert check(tmp_path, "other: 1\n", "data-x.md", "<!-- rp-schema:example Other -->\n") == []

    def test_block_without_model_is_reported(self, tmp_path: Path):
        """A block with no marker and no matching page model is reported."""
        assert "no model" in check(tmp_path, "other: 1\n", "data-x.md")[0]
