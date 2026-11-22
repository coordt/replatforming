"""Seam: `check_capabilities(...)`, the shape check of `reference/capabilities.yaml` (ADR 0022)."""

from pathlib import Path

import pytest
import yaml

from rp_schema.lineage_check import check_capabilities

REFERENCE = Path(__file__).parents[3] / "reference"
GOOD = {
    "description": "Looks up users.",
    "investigation": "investigation/capability-directory-lookup.md",
    "detects": ["ldap"],
    "suggestion": {"disposition": "replace", "mechanism": "microsoft_graph"},
    "retire": {"transformations": []},
    "mechanisms": {"microsoft_graph": {"transformations": []}},
}


def run(tmp_path, raw):
    """Write `raw` (text or a document) as `capabilities.yaml` and check it."""
    (tmp_path / "capabilities.yaml").write_text(raw if isinstance(raw, str) else yaml.safe_dump(raw))
    return check_capabilities(tmp_path)


def test_repo_catalog_passes():
    """The real catalog in `reference/` has no problems."""
    assert check_capabilities(REFERENCE) == []


def test_good_entry_passes(tmp_path):
    """A well-formed entry has no problems."""
    assert run(tmp_path, {"capabilities": {"directory_lookup": GOOD}}) == []


def test_malformed_catalog_is_reported(tmp_path):
    """No `mechanisms`, a contract for an unknown mechanism, and a null `detects`."""
    doc = {
        "capabilities": {
            "directory_lookup": {k: v for k, v in GOOD.items() if k != "mechanisms"} | {"detects": None},
        },
        "contracts": {"directory_lookup": {"ghost": [{"setting": "x"}]}},
    }
    problems = run(tmp_path, doc)
    assert any("detects" in p for p in problems), problems
    assert any("mechanisms needs a mapping" in p for p in problems), problems
    assert any("contracts.directory_lookup.ghost" in p for p in problems), problems
    assert any("suggestion mechanism" in p for p in problems), problems


@pytest.mark.parametrize(
    "raw", ["", "[1]", "capabilities: x", "capabilities: {a: null}", "capabilities: {a: {}}\ncontracts: [1]", ": :"]
)
def test_malformed_never_raises(tmp_path, raw):
    """Malformed input is reported as problems, never raised."""
    assert run(tmp_path, raw)


def test_missing_file_is_reported(tmp_path):
    """A missing catalog is one problem."""
    assert check_capabilities(tmp_path) == ["capabilities.yaml: cannot read: FileNotFoundError"]
