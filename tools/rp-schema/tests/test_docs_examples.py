"""Seam: example key-path check inside `docs_problems` (docs/specs/reference-docs-spec.md)."""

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
    """Seam: example key paths."""
    docs = tmp_path / "docs"
    docs.mkdir(exist_ok=True)
    (docs / name).write_text(f"# T\n\n{above}```yaml\n{yaml_text}```\n", encoding="utf-8")
    return docs_problems(
        docs, [Thing, Other], pending={"Thing", "Other", "Part", "Leaf"}, skip={"Thing", "Other", "Part", "Leaf"}
    )


def test_valid_example_with_placeholder_map_and_omissions(tmp_path):
    """Seam: example key paths."""
    ok = "part:\n  label: x\n  ...: ...\nleaves:\n  anything:\n    size: ...\nitems:\n  - label: y\n"
    assert check(tmp_path, ok) == []


def test_unknown_top_level_key_reports_file_line(tmp_path):
    """Seam: example key paths."""
    assert check(tmp_path, "part:\n  label: x\nbogus: 1\n") == ["data-thing.md:6: unknown key `bogus` (in Thing)"]


def test_renamed_nested_key(tmp_path):
    """Seam: example key paths."""
    assert check(tmp_path, "part:\n  title: x\n") == ["data-thing.md:5: unknown key `part.title` (in Thing)"]
    assert check(tmp_path, "items:\n  - name: x\n") == ["data-thing.md:5: unknown key `items[].name` (in Thing)"]


def test_dict_keyed_level_continues_into_value_model(tmp_path):
    """Seam: example key paths."""
    assert check(tmp_path, "leaves:\n  k1:\n    width: 1\n") == [
        "data-thing.md:6: unknown key `leaves.k1.width` (in Thing)"
    ]


def test_malformed_and_non_mapping_blocks_are_reported(tmp_path):
    """Seam: example key paths."""
    assert "not valid YAML" in check(tmp_path, "a: [unclosed\n")[0]
    assert check(tmp_path, "- a\n- b\n") == ["data-thing.md:3: example is not a mapping"]
    assert check(tmp_path, "") == []


def test_marker_selects_model_and_missing_model_is_reported(tmp_path):
    """Seam: example key paths."""
    assert check(tmp_path, "other: 1\n", "data-x.md", "<!-- rp-schema:example Other -->\n") == []
    assert "no model" in check(tmp_path, "other: 1\n", "data-x.md")[0]
