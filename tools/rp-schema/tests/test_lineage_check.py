"""Seams: `check_lineage(...)` and `rule_problem(...)`, the Lineage map check (spec: "The check")."""

from typing import Annotated, Literal

import pytest
from pydantic import BaseModel, Field, create_model

from rp_schema.lineage_check import check_lineage, rule_problem

DIRECT = {"direct": "current_state.name"}


class Item(BaseModel):
    id: str


class Cur(BaseModel):
    name: str
    items: list[Item]


class Tla(BaseModel):
    tla: str


class Az(BaseModel):
    kind: Literal["azure"] = Field(json_schema_extra={"x-origin": DIRECT})
    name: str = Field(json_schema_extra={"x-origin": DIRECT})


class Op(BaseModel):
    kind: Literal["on_prem"] = Field(json_schema_extra={"x-origin": DIRECT})
    name: str = Field(json_schema_extra={"x-origin": DIRECT})


Net = Annotated[Az | Op, Field(discriminator="kind")]


def target(**fields):
    """name -> (type, extra dict or None)"""
    return create_model("Target", **{k: (t, Field(json_schema_extra=e)) for k, (t, e) in fields.items()})


def run(tmp_path, **fields):
    ref = tmp_path / "reference"
    ref.mkdir(exist_ok=True)
    (ref / "decisions.yaml").write_text(
        "meta: {version: '1.0'}\ndecisions:\n  - id: dec\n    schema: {properties: {field: {type: string}}}\n"
    )
    (ref / "nets.yaml").write_text(
        "meta: {version: '1.0'}\non_prem:\n  DEV: [{ranges: [a]}]\n  UAT: [{name: x}]\nempty: {}\nflat: {k: 1}\n"
    )
    return check_lineage(target(**fields), Cur, Tla, ref)


def o(**entry):
    return {"x-origin": entry}


def only(problems, text):
    assert len(problems) == 1 and text in problems[0], problems


def test_valid_fixture_has_no_problems_and_prints_summary(tmp_path, capsys):
    assert run(tmp_path, a=(str, o(direct="current_state.name")), b=(str, o(decision="dec.field"))) == []
    assert "lineage: 2 fields, 0 gaps, 0 blocked by gap" in capsys.readouterr().err


def test_missing_x_origin(tmp_path):
    only(run(tmp_path, a=(str, None)), "a: no x-origin")


def test_origin_inherited_from_ancestor(tmp_path):
    class Sub(BaseModel):
        x: str
        y: str

    assert run(tmp_path, a=(Sub, o(direct="current_state.name"))) == []


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "direct",
        5,
        ["direct"],
        {},
        {"direct": "current_state.name", "decision": "dec.field"},
        {"bogus": "x"},
        {"note": "only a note"},
        {"direct": None},
        {"direct": 5},
        {"direct": ""},
    ],
    ids=[
        "null",
        "scalar",
        "int",
        "list",
        "empty",
        "two-keys",
        "unknown-kind",
        "missing-keys",
        "null-value",
        "int-value",
        "empty-value",
    ],
)
def test_malformed_x_origin_is_reported_not_raised(tmp_path, bad):
    only(run(tmp_path, a=(str, {"x-origin": bad})), "a: malformed x-origin")


def test_note_is_allowed(tmp_path):
    assert run(tmp_path, a=(str, o(direct="current_state.name", note="hi"))) == []


def test_non_dict_json_schema_extra_is_treated_as_missing(tmp_path):
    only(run(tmp_path, a=(str, lambda s: None)), "a: no x-origin")


def test_dangling_direct(tmp_path):
    only(run(tmp_path, a=(str, o(direct="current_state.nope"))), "dangling direct")
    only(run(tmp_path, a=(str, o(direct="elsewhere.name"))), "dangling direct")
    ok = run(tmp_path, a=(str, o(direct="current_state.items[*].id")), b=(str, o(direct="tla_info.tla")))
    assert ok == []


def test_dangling_decision(tmp_path):
    only(run(tmp_path, a=(str, o(decision="nope.field"))), "dangling decision")
    only(run(tmp_path, a=(str, o(decision="dec.nope"))), "dangling decision")
    only(run(tmp_path, a=(str, o(decision="dec"))), "dangling decision")


def test_malformed_decision_catalog_is_a_problem(tmp_path):
    (tmp_path / "reference").mkdir()
    (tmp_path / "reference" / "decisions.yaml").write_text("- 1\n- 2\n")
    problems = check_lineage(target(a=(str, o(decision="dec.field"))), Cur, Tla, tmp_path / "reference")
    only(problems, "dangling decision")


def test_derived(tmp_path):
    n = (list[Net], None)
    assert run(tmp_path, n=n, m=(str, o(derived="n[kind=azure].name"))) == []
    only(run(tmp_path, a=(str, o(derived="zzz"))), "dangling derived")
    only(run(tmp_path, n=n, m=(str, o(derived="n[kind=nope].name"))), "dangling derived")


def test_rule_address(tmp_path):
    ref = tmp_path
    (ref / "nets.yaml").write_text(
        "meta: {version: '1.0'}\non_prem:\n  DEV: [{ranges: [a]}]\n  UAT: [{ranges: [b]}]\n"
    )
    (ref / "bad.yaml").write_text("a: [")
    (ref / "notes.md").write_text("# x")
    assert rule_problem(ref, "nets.yaml#on_prem.{environment}[*].ranges") is None
    assert rule_problem(ref, "nets.yaml#on_prem.DEV[*].ranges") is None
    for bad, text in [
        ("nets.yaml", "#path"),
        ("nets.yaml#", "#path"),
        ("#a", "file"),
        ("a#b#c", "malformed"),
        ("missing.yaml#a", "missing"),
        ("notes.md#a", "YAML"),
        ("bad.yaml#a", "parse"),
        ("nets.yaml#on_prem.PROD", "PROD"),
        ("nets.yaml#on_prem.DEV[kind=x]", "kind"),
        ("nets.yaml#on_prem.DEV.x", "x"),
        ("nets.yaml#on_prem..x", "malformed"),
        ("../x.yaml#a", "outside"),
    ]:
        msg = rule_problem(ref, bad)
        assert msg and text in msg, (bad, msg)
    for bad in (None, 5, ["x"], {}):
        assert rule_problem(ref, bad)  # never raises


def test_rule_path_must_resolve_under_every_entry(tmp_path):
    # UAT's entry lacks `ranges`
    only(run(tmp_path, a=(str, o(rule="nets.yaml#on_prem.{environment}[*].ranges"))), "ranges")


def test_rule_wildcard_needs_at_least_one_entry(tmp_path):
    only(run(tmp_path, a=(str, o(rule="nets.yaml#empty.{x}"))), "no entries")


def test_dict_field_needs_x_keys_of_right_length(tmp_path):
    base = o(direct="current_state.name")
    only(run(tmp_path, d=(dict[str, str], base)), "d: dict field needs 1 x-keys")
    only(run(tmp_path, d=(dict[str, str], {**base, "x-keys": [DIRECT, DIRECT]})), "d: dict field needs 1 x-keys")
    only(run(tmp_path, d=(dict[str, dict[str, str]], {**base, "x-keys": [DIRECT]})), "d: dict field needs 2 x-keys")
    assert run(tmp_path, d=(dict[str, str], {**base, "x-keys": [DIRECT]})) == []


@pytest.mark.parametrize(
    "bad", [None, "x", {"direct": "current_state.name"}, [None], [{"bogus": 1}], [{"direct": "no"}]]
)
def test_malformed_x_keys_is_reported_not_raised(tmp_path, bad):
    problems = run(tmp_path, d=(dict[str, str], {**o(direct="current_state.name"), "x-keys": bad}))
    assert problems and all("d:" in p for p in problems)


def test_x_keys_rule_must_resolve_to_mapping(tmp_path):
    ok = {**o(direct="current_state.name"), "x-keys": [{"rule": "nets.yaml#on_prem"}]}
    assert run(tmp_path, d=(dict[str, str], ok)) == []
    bad = {**o(direct="current_state.name"), "x-keys": [{"rule": "nets.yaml#flat.k"}]}
    only(run(tmp_path, d=(dict[str, str], bad)), "mapping")


def test_derived_cycle(tmp_path):
    only(run(tmp_path, a=(str, o(derived="b")), b=(str, o(derived="a"))), "derived cycle")


def test_gap_and_field_derived_from_it_are_counted_not_failed(tmp_path, capsys):
    problems = run(tmp_path, g=(str, o(gap="missing rules")), d=(str, o(derived="g")), ok=(str, o(**DIRECT)))
    assert problems == []
    assert "lineage: 3 fields, 1 gaps, 1 blocked by gap" in capsys.readouterr().err


def test_blocked_through_a_chain(tmp_path, capsys):
    run(tmp_path, g=(str, o(gap="x")), d=(str, o(derived="g")), e=(str, o(derived="d")))
    assert "3 fields, 1 gaps, 2 blocked by gap" in capsys.readouterr().err
