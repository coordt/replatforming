"""Seams: `lineage_report(...)` (explorer data) and `rp-schema lineage` (spec: "The human view")."""

from click.testing import CliRunner
from pydantic import Field, create_model

from rp_schema.cli import cli
from rp_schema.lineage_report import lineage_report


def target():
    """Fixture."""

    def f(origin):
        return (str, Field(json_schema_extra={"x-origin": origin}))

    return create_model(
        "T",
        gapf=f({"gap": "x", "note": "no input named"}),
        gap2=f({"gap": "x", "note": "other"}),
        dec=f({"decision": "dec.field"}),
        mid=f({"derived": "gapf"}),
        top=f({"derived": "mid"}),
        top2=f({"derived": "gap2"}),
        top3=f({"derived": "mid"}),
        plain=(str, Field()),
    )


def reference(tmp_path):
    """Fixture."""
    (tmp_path / "decisions.yaml").write_text(
        "decisions:\n  - id: dec\n    trigger: {description: Once per TLA}\n    schema: {properties: {field: {}}}\n"
    )
    return tmp_path


def test_rows_blocked_chains_and_gap_ranking(tmp_path):
    """Explorer behavior."""
    rep = lineage_report(target(), reference(tmp_path))
    rows = {r["path"]: r for r in rep["rows"]}
    assert rows["dec"]["kind"] == "decision"
    assert rows["dec"]["waits"] == [{"decision": "dec", "when": "Once per TLA"}]
    assert rows["plain"]["kind"] is None
    assert rows["top"]["blocked_by"] == [{"gap": "gapf", "note": "no input named", "path": ["top", "mid", "gapf"]}]
    assert rows["gapf"]["unblocks"] == ["mid", "top", "top3"]
    assert rows["mid"]["feeds"] == ["top", "top3"]
    assert [g["path"] for g in rep["gaps"]] == ["gapf", "gap2"]  # ranked: 3 unblocked, then 1


def test_malformed_origin_and_decisions_file_do_not_crash(tmp_path):
    """Explorer behavior."""
    (tmp_path / "decisions.yaml").write_text("- not a mapping\n")
    t = create_model(
        "T", a=(str, Field(json_schema_extra={"x-origin": "oops"})), b=(str, Field(json_schema_extra=[1]))
    )
    rep = lineage_report(t, tmp_path)
    assert [r["kind"] for r in rep["rows"]] == [None, None]


def test_cli_writes_default_report_under_build(tmp_path):
    """Explorer behavior."""
    (tmp_path / "reference").mkdir()
    (tmp_path / "reference" / "decisions.yaml").write_text("decisions: []\n")
    r = CliRunner().invoke(cli, ["lineage", "--root", str(tmp_path)])
    out = tmp_path / "build" / "lineage.html"
    assert r.exit_code == 0, r.output
    text = out.read_text()
    assert "<html" in text and "capabilities[*]" in text  # real models are unannotated: every row is "no origin"
