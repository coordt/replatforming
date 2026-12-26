"""Seams: `lineage_report(...)` (explorer data) and `rp-schema lineage` (spec: "The human view")."""

import json
from pathlib import Path

from click.testing import CliRunner
from pydantic import Field, create_model

from rp_schema import lineage_report as lineage_report_mod
from rp_schema.cli import cli
from rp_schema.lineage_report import lineage_report, render_html

EMPTY = create_model("Empty")


def target():
    """Fixture."""

    def f(origin):
        return (str, Field(json_schema_extra={"x-origin": origin}))

    return create_model(
        "T",
        gap2=f({"gap": "x", "note": "other"}),  # first, so the ranking must reorder the gaps
        gapf=f({"gap": "x", "note": "no input named"}),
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
        "decisions:\n  dec:\n    trigger: {description: Once per TLA}\n    schema: {properties: {field: {}}}\n"
    )
    return tmp_path


def sources_fixture(tmp_path):
    """Target with an inherited entry and a derived chain, current/tla models, and a reference dir."""

    def f(origin, desc=None):
        return (str, Field(description=desc, json_schema_extra={"x-origin": origin}))

    child = create_model("Child", a=(str, Field(description="A leaf.")), b=(str, Field()))
    target = create_model(
        "T",
        kid=(child, Field(description="The kid.", json_schema_extra={"x-origin": {"gap": "inherited"}})),
        x=f({"derived": "y"}, "X."),
        y=f({"derived": "z"}),
        z=f({"gap": "loose"}),
        items=f({"gap": "an item id"}),
        plain=(str, Field()),
    )
    current = create_model("C", host=(str, Field(description="Host name.")))
    tla = create_model("L", owner=(str, Field()))
    (tmp_path / "decisions.yaml").write_text(
        "meta: {version: '1'}\ndecisions:\n  dec:\n    schema: {properties: {field: {description: Picked.}}}\n"
    )
    (tmp_path / "nets.yaml").write_text(
        "meta: {version: '1'}\nzone:\n  DEV:\n    - {name: n1}\n    - {name: n2, only: here}\n"
    )  # `only` is not under every list entry, so it is no candidate
    (tmp_path / "nometa.yaml").write_text("zone: {a: 1}\n")
    (tmp_path / "badmeta.yaml").write_text("meta: [1]\nzone: {a: 1}\n")
    (tmp_path / "noversion.yaml").write_text("meta: {}\nzone: {a: 1}\n")
    (tmp_path / "broken.yaml").write_text("meta: {version: 1\n")
    (tmp_path / "scalar.yaml").write_text("just text\n")
    return target, current, tla, tmp_path


class TestReport:
    def test_rows_blocked_chains_and_gap_ranking(self, tmp_path):
        """Explorer behavior."""
        rep = lineage_report(target(), EMPTY, EMPTY, reference(tmp_path))
        rows = {r["path"]: r for r in rep["rows"]}

        assert rows["dec"]["kind"] == "decision"
        assert rows["dec"]["waits"] == [{"decision": "dec", "when": "Once per TLA"}]
        assert rows["plain"]["kind"] is None
        assert rows["top"]["blocked_by"] == [{"gap": "gapf", "note": "no input named", "path": ["top", "mid", "gapf"]}]
        assert rows["gapf"]["unblocks"] == ["mid", "top", "top3"]
        assert rows["mid"]["feeds"] == ["top", "top3"]
        assert [g["path"] for g in rep["gaps"]] == ["gapf", "gap2"]  # ranked: 3 unblocked, then 1

    def test_malformed_origin_and_decisions_file_do_not_crash(self, tmp_path):
        """Explorer behavior."""
        (tmp_path / "decisions.yaml").write_text("- not a mapping\n")
        t = create_model(
            "T", a=(str, Field(json_schema_extra={"x-origin": "oops"})), b=(str, Field(json_schema_extra=[1]))
        )

        rep = lineage_report(t, EMPTY, EMPTY, tmp_path)

        assert [r["kind"] for r in rep["rows"]] == [None, None]

    def test_cli_writes_default_report_under_build(self, tmp_path):
        """Explorer behavior."""
        (tmp_path / "reference").mkdir()
        (tmp_path / "reference" / "decisions.yaml").write_text("decisions: []\n")
        r = CliRunner().invoke(cli, ["lineage", "--root", str(tmp_path)])
        out = tmp_path / "build" / "lineage.html"

        assert r.exit_code == 0, r.output

        text = out.read_text()
        assert "<html" in text and "capabilities[*]" in text  # the real TargetState rows are embedded

    def test_render_html_keeps_data_from_closing_the_script(self):
        """Report text containing `</script>` cannot end the page's script; the data still decodes."""
        template = (Path(lineage_report_mod.__file__).with_name("lineage_explorer.html")).read_text(encoding="utf-8")
        report = {"rows": [{"path": "a", "note": "</script><img src=x onerror=alert(1)>"}]}

        page = render_html(report)

        assert page.count("</script>") == template.count("</script>")

        data = page.split("const D=", 1)[1].split(", R=D.rows", 1)[0]
        assert json.loads(data) == report

    def test_report_embeds_candidate_sources(self, tmp_path):
        """Direct, Decision, Rule and Derived candidates with descriptions; malformed reference files are skipped."""
        rep = lineage_report(*sources_fixture(tmp_path))

        src = {k: {s["value"]: s["description"] for s in v} for k, v in rep["sources"].items()}

        assert src["direct"] == {"current_state.host": "Host name.", "tla_info.owner": ""}
        assert src["decision"] == {"dec.field": "Picked."}
        assert set(src["rule"]) == {
            "decisions.yaml#decisions",
            "decisions.yaml#decisions.dec",
            "decisions.yaml#decisions.dec.schema",
            "decisions.yaml#decisions.dec.schema.properties",
            "decisions.yaml#decisions.dec.schema.properties.field",
            "decisions.yaml#decisions.dec.schema.properties.field.description",
            "nets.yaml#zone",
            "nets.yaml#zone.DEV",
            "nets.yaml#zone.DEV[*]",
            "nets.yaml#zone.DEV[*].name",
        }
        assert src["rule"]["nets.yaml#zone.DEV[*].name"] == '"n1"'
        assert src["derived"] == {
            "kid": "The kid.",
            "kid.a": "A leaf.",
            "kid.b": "",
            "x": "X.",
            "y": "",
            "z": "",
            "items": "",
            "plain": "",
        }

    def test_rows_carry_holder_and_derived_exclusions(self, tmp_path):
        """Holder class/field/entry, inherited row counts, and Derived candidates that would self-reference/cycle."""
        rows = {r["path"]: r for r in lineage_report(*sources_fixture(tmp_path))["rows"]}

        assert rows["kid.a"]["holder"] == {"class": "T", "field": "kid", "entry": {"gap": "inherited"}, "rows": 2}
        assert rows["kid.a"]["inherited"] is True
        assert rows["z"]["holder"] == {"class": "T", "field": "z", "entry": {"gap": "loose"}, "rows": 1}
        assert rows["z"]["inherited"] is False
        assert rows["plain"]["holder"] is None
        assert rows["z"]["exclude"] == ["x", "y", "z"]  # x -> y -> z: deriving z from x or y is a cycle
        assert rows["kid.a"]["exclude"] == ["kid", "kid.a", "kid.b"]  # the entry covers both kid rows
        assert rows["plain"]["exclude"] == []

    def test_model_finding_holders_are_flagged(self, tmp_path, monkeypatch):
        """A Gap held by a listed model-finding field is flagged; others are not."""
        monkeypatch.setattr(lineage_report_mod, "MODEL_FINDINGS", {"T.items", "T.x"})

        rows = {r["path"]: r for r in lineage_report(*sources_fixture(tmp_path))["rows"]}

        assert rows["items"]["finding"] is True
        assert rows["z"]["finding"] is False
        assert rows["x"]["finding"] is False  # listed, but no longer a Gap: the picker shows

    def test_malformed_decision_schemas_yield_fewer_candidates(self, tmp_path):
        """Non-mapping schema/properties/property values and non-string descriptions never crash."""
        (tmp_path / "decisions.yaml").write_text(
            "decisions:\n  a: {schema: [1]}\n  b: {schema: {properties: [1]}}\n"
            "  c: {schema: {properties: {f: 3, g: {description: [x]}, 7: {}}}}\n  5: {}\n  d: just text\n"
        )

        rep = lineage_report(EMPTY, EMPTY, EMPTY, tmp_path)

        assert rep["sources"]["decision"] == [{"value": "c.f", "description": ""}, {"value": "c.g", "description": ""}]
