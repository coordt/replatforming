"""Seams: `migrate check` (cli.main) and the additive-change allowlist (breaking_changes), ADR 0009."""

import json
import shutil
from pathlib import Path

import yaml

from replatforming.migrate.check import breaking_changes, check
from replatforming.migrate.cli import main
from replatforming.models import SCHEMA_VERSION, export_schema

REPO = Path(__file__).parent.parent


def obj(props, required=()):
    return {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}


S = {"type": "string"}
BASE = {"$defs": {"A": obj({"x": S}, ["x"])}}


def with_def(**kw):
    return {"$defs": {"A": obj(**kw)}}


# --- allowlist -------------------------------------------------------------


def test_additive_changes_are_not_breaking():
    new_optional = with_def(props={"x": S, "y": S}, required=["x"])
    new_def = {"$defs": BASE["$defs"] | {"B": obj({})}}
    retitled = {"$defs": {"A": BASE["$defs"]["A"] | {"title": "New", "description": "d"}}}
    assert breaking_changes(BASE, new_optional) == []
    assert breaking_changes(BASE, new_def) == []
    assert breaking_changes(BASE, retitled) == []


def test_new_enum_value_and_new_sentinel_member_are_additive():
    old = {"a": {"enum": ["p"]}, "b": {"anyOf": [S]}}
    new = {"a": {"enum": ["p", "q"]}, "b": {"anyOf": [S, {"$ref": "#/$defs/Unknown"}]}}
    assert breaking_changes(old, new) == []


def test_everything_else_is_breaking():
    cases = {
        "new required property": with_def(props={"x": S, "y": S}, required=["x", "y"]),
        "removed property": with_def(props={}),
        "type change": with_def(props={"x": {"type": "integer"}}, required=["x"]),
        "required relaxed": with_def(props={"x": S}),
        "new constraint": with_def(props={"x": S | {"minLength": 1}}, required=["x"]),
        "removed def": {"$defs": {}},
    }
    for name, new in cases.items():
        assert breaking_changes(BASE, new), name
    assert breaking_changes({"enum": ["p", "q"]}, {"enum": ["p"]})
    assert breaking_changes({"anyOf": [S, {"type": "null"}]}, {"anyOf": [S]})


# --- check -----------------------------------------------------------------


def make_root(tmp_path):
    (tmp_path / "schemas").mkdir()
    shutil.copy(REPO / "schemas" / "data-model.json", tmp_path / "schemas")
    return tmp_path


def test_real_repo_passes():
    assert main(["check", "--root", str(REPO), "--base", "HEAD"]) == 0


def test_clean_root_has_no_problems(tmp_path):
    assert check(make_root(tmp_path)) == []


def test_drift_is_reported(tmp_path):
    root = make_root(tmp_path)
    p = root / "schemas" / "data-model.json"
    schema = json.loads(p.read_text())
    schema["title"] = "edited by hand"
    p.write_text(json.dumps(schema))
    assert any(x.startswith("drift") for x in check(root))


def test_breaking_change_needs_exactly_one_bump(tmp_path):
    root = make_root(tmp_path)
    base = export_schema()
    base["$defs"]["TlaInfo"]["properties"]["gone"] = S  # base had a property the models dropped
    assert any("breaking change without a bump" in x for x in check(root, base=(base, SCHEMA_VERSION)))
    assert not any("breaking" in x for x in check(root, base=(base, SCHEMA_VERSION - 1)))


def test_additive_change_needs_no_bump(tmp_path):
    base = export_schema()
    del base["$defs"]["TlaInfo"]["properties"]["deployed_networks"]  # models gained an optional property
    assert check(make_root(tmp_path), base=(base, SCHEMA_VERSION)) == []


def test_bump_without_hop_is_reported(tmp_path):
    root = make_root(tmp_path)
    (root / "migrations").mkdir()
    (root / "migrations" / "v1_to_v2.py").write_text("def migrate(t, d):\n    return d\n")
    problems = check(root, target=3)
    assert any("v2_to_v3" in x for x in problems) and not any("v1_to_v2" in x for x in problems)


def test_data_must_be_current_and_valid(tmp_path):
    root = make_root(tmp_path)
    ds = root / "data" / "abc"
    (ds / "decisions").mkdir(parents=True)
    ok = {"meta": {"schema_version": SCHEMA_VERSION}, "suggestions": {}, "decisions": {}}
    (ds / "decisions" / "ok.json").write_text(json.dumps(ok))
    assert check(root) == []
    (ds / "decisions" / "old.json").write_text(json.dumps(ok | {"meta": {"schema_version": 0}}))
    (ds / "decisions" / "bad.json").write_text(json.dumps(ok | {"extra": 1}))
    (ds / "readiness.yaml").write_text(yaml.safe_dump({"meta": {"schema_version": "1.0"}}))
    (ds / "tla_info.yaml").write_text("- not a mapping\n")
    problems = check(root)
    for name in ("old.json", "bad.json", "readiness.yaml", "tla_info.yaml"):
        assert any(name in x for x in problems), name
    assert not any("ok.json" in x for x in problems)
