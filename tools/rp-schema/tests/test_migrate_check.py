"""Seams: `rp-schema check` (cli) and the additive-change allowlist (breaking_changes), ADR 0019."""

import json
import subprocess
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

from rp_schema.cli import cli
from rp_schema.migrate.check import base_from_git, breaking_changes, check
from rp_schema.migrate.runner import MigrationError
from rp_schema.models import SCHEMA_VERSION, export_schema

# ruff: file-ignore[start-process-with-partial-path, subprocess-without-shell-equals-true]

REPO = Path(__file__).parent.parent


def obj(props, required=()):
    """A closed object schema with these properties."""
    return {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}


S = {"type": "string"}
BASE = {"$defs": {"A": obj({"x": S}, ["x"])}}


def with_def(**kw):
    """A document whose one `$defs` entry is `obj(**kw)`."""
    return {"$defs": {"A": obj(**kw)}}


# --- allowlist -------------------------------------------------------------


def test_additive_changes_are_not_breaking():
    """Additive changes are not breaking."""
    new_optional = with_def(props={"x": S, "y": S}, required=["x"])
    new_def = {"$defs": BASE["$defs"] | {"B": obj({})}}
    retitled = {"$defs": {"A": BASE["$defs"]["A"] | {"title": "New", "description": "d"}}}
    assert breaking_changes(BASE, new_optional) == []
    assert breaking_changes(BASE, new_def) == []
    assert breaking_changes(BASE, retitled) == []


def test_adding_or_changing_x_origin_and_x_keys_is_not_breaking():
    """Adding or changing x origin and x keys is not breaking."""
    old = with_def(props={"x": S}, required=["x"])
    added = with_def(props={"x": S | {"x-origin": {"direct": "a.b"}}}, required=["x"])
    changed = with_def(props={"x": S | {"x-origin": {"gap": "g"}, "x-keys": [{"gap": "k"}]}}, required=["x"])
    assert breaking_changes(old, added) == []
    assert breaking_changes(added, changed) == []
    assert breaking_changes(changed, old) == []


def test_new_enum_value_and_new_sentinel_member_are_additive():
    """New enum value and new sentinel member are additive."""
    old = {"a": {"enum": ["p"]}, "b": {"anyOf": [S]}}
    new = {"a": {"enum": ["p", "q"]}, "b": {"anyOf": [S, {"$ref": "#/$defs/Unknown"}]}}
    assert breaking_changes(old, new) == []


def test_everything_else_is_breaking():
    """Everything else is breaking."""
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


STRING_MAP = {"type": "object", "additionalProperties": S}


def string_model_doc(model_props, old=STRING_MAP, ref="#/$defs/M"):
    """(old, new) docs where a field of `old` shape becomes a `$ref` to a model with `model_props`."""
    return (
        {"$defs": {"T": obj({"f": old})}},
        {"$defs": {"T": obj({"f": {"$ref": ref}}), "M": obj(model_props, list(model_props))}},
    )


def test_free_form_string_map_becoming_an_all_string_model_is_additive():  # ADR 0019, #54
    """Free form string map becoming an all string model is additive."""
    assert breaking_changes(*string_model_doc({"a": S, "b": S})) == []
    # also as the value of a map, the by_environment shape
    old = {"$defs": {"T": obj({"f": {"type": "object", "additionalProperties": STRING_MAP}})}}
    new = {
        "$defs": {
            "T": obj({"f": {"type": "object", "additionalProperties": {"$ref": "#/$defs/M"}}}),
            "M": obj({"a": S}, ["a"]),
        }
    }
    assert breaking_changes(old, new) == []


def test_string_map_to_model_is_breaking_unless_every_property_is_a_string():
    """String map to model is breaking unless every property is a string."""
    cases = {
        "integer property": string_model_doc({"a": S, "b": {"type": "integer"}}),
        "constrained string": string_model_doc({"a": S | {"minLength": 1}}),
        "old values not strings": string_model_doc(
            {"a": S}, old={"type": "object", "additionalProperties": {"type": "integer"}}
        ),
        "unresolvable ref": string_model_doc({"a": S}, ref="#/$defs/Missing"),
        "non-def ref": string_model_doc({"a": S}, ref="#/properties/x"),
    }
    for name, (old, new) in cases.items():
        assert breaking_changes(old, new), name


def test_string_map_to_model_tolerates_malformed_nodes():
    """String map to model tolerates malformed nodes."""
    old, new = string_model_doc({"a": S})
    for bad in (None, "x", [], {"M": None}, {"M": {"properties": "x"}}, {"M": {"properties": {"a": None}}}):
        # must report a change (or none), never raise
        assert isinstance(breaking_changes(old, new | {"$defs": bad}), list)
    for bad_m in (None, {"properties": "x"}, {"properties": {"a": None}}):
        assert breaking_changes(old, {"$defs": {"T": new["$defs"]["T"], "M": bad_m}})


# --- check -----------------------------------------------------------------


def make_root(tmp_path: Path):
    """
    Creates a root directory structure containing a serialized data model schema.

    The generated schema is exported, encoded as JSON, and written to a
    deterministic schema file location within the root directory. The root
    directory is then returned so it can be reused by callers that need a
    prepared schema layout.
    """
    schema_dir = tmp_path / "schemas"
    schema_dir.mkdir()
    schema_path = schema_dir / "data-model.json"
    schema = export_schema()
    schema_path.write_text(json.dumps(schema))

    return tmp_path


def test_clean_root_has_no_problems(tmp_path):
    """Clean root has no problems."""
    assert check(make_root(tmp_path)) == []


def test_drift_is_reported(tmp_path):
    """Drift is reported."""
    root = make_root(tmp_path)
    p = root / "schemas" / "data-model.json"
    schema = json.loads(p.read_text())
    schema["title"] = "edited by hand"
    p.write_text(json.dumps(schema))
    assert any(x.startswith("drift") for x in check(root))


def test_breaking_change_needs_exactly_one_bump(tmp_path, monkeypatch):
    """Breaking change needs exactly one bump."""
    monkeypatch.setattr("rp_schema.migrate.check.RELEASED", True)
    root = make_root(tmp_path)
    base = export_schema()
    base["$defs"]["TlaInfo"]["properties"]["gone"] = S  # base had a property the models dropped
    assert any("breaking change without a bump" in x for x in check(root, base=(base, SCHEMA_VERSION)))
    assert not any("breaking" in x for x in check(root, base=(base, SCHEMA_VERSION - 1)))
    assert any("breaking change without a bump" in x for x in check(root, base=(base, SCHEMA_VERSION - 2)))


def test_unreleased_version_is_redefined_in_place(tmp_path, monkeypatch):
    """Unreleased version is redefined in place."""
    monkeypatch.setattr("rp_schema.migrate.check.RELEASED", False)
    base = export_schema()
    base["$defs"]["TlaInfo"]["properties"]["gone"] = S
    assert check(make_root(tmp_path), base=(base, SCHEMA_VERSION)) == []


def test_additive_change_needs_no_bump(tmp_path, monkeypatch):
    """Additive change needs no bump."""
    monkeypatch.setattr("rp_schema.migrate.check.RELEASED", True)  # unreleased skips the comparison entirely
    base = export_schema()
    del base["$defs"]["TlaInfo"]["properties"]["deployed_networks"]  # models gained an optional property
    assert check(make_root(tmp_path), base=(base, SCHEMA_VERSION)) == []


def test_bump_without_hop_is_reported(tmp_path):
    """Bump without hop is reported."""
    root = make_root(tmp_path)
    (root / "migrations").mkdir()
    (root / "migrations" / "v1_to_v2.py").write_text("def migrate(t, d):\n    return d\n")
    problems = check(root, target=3)
    assert any("v2_to_v3" in x for x in problems) and not any("v1_to_v2" in x for x in problems)


def test_data_must_be_current_and_valid(tmp_path: Path):
    """
    Validate that dataset files are accepted only when current and schema-compliant.

    Creates a temporary repository structure containing a valid decision file,
    verifies that it produces no validation problems, then adds stale or malformed
    decision and YAML metadata files. Confirms that each invalid file is reported
    while the valid decision file remains unreported.
    """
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


# --- malformed input -------------------------------------------------------


@pytest.mark.parametrize(
    "bad",
    [
        {"properties": None},
        {"properties": [1]},
        {"properties": {"x": "str"}},
        {"$defs": 5},
        {"required": None},
        {"required": "x"},
        {"required": 3},
        {"required": [{"a": 1}]},
        {"enum": 5},
        {"anyOf": 5},
        {"anyOf": [1, None]},
    ],
    ids=str,
)
def test_breaking_changes_tolerates_malformed_nodes(bad):
    """A malformed node on either side never raises; replacing a good node with it is breaking."""
    good = obj({"x": S}, ["x"])
    for old, new in ((good, bad), (bad, good), (bad, bad)):
        breaking_changes(old, new)  # must not raise
    assert breaking_changes(good, bad)


@pytest.mark.parametrize(("old", "new"), [(None, {}), ([], {}), ({}, "x")], ids=["null-old", "list-old", "string-new"])
def test_non_dict_schema_nodes_are_breaking(old, new):
    """A non-dict schema node on either side is breaking."""
    assert breaking_changes(old, new)


@pytest.mark.parametrize("text", ["{not json", "[]", "null", None], ids=["not-json", "list", "null", "missing"])
def test_invalid_committed_schema_is_a_problem_not_a_crash(tmp_path, text):
    """An unparseable, non-object or missing committed schema is a problem, not a crash."""
    p = make_root(tmp_path) / "schemas" / "data-model.json"
    if text is None:
        p.unlink()
    else:
        p.write_text(text)
    assert any("data-model.json" in x for x in check(tmp_path))


INIT = "tools/rp-schema/rp_schema/models/__init__.py"


def git_repo(root: Path, files: dict[str, str]) -> Path:
    """A git repo at `root` with one commit holding `files` (path -> text)."""

    def git(*a):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=root, check=True, capture_output=True
        )

    git("init", "-q")
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    git("add", ".")
    git("commit", "-qm", "x")
    return root


def test_base_from_git_reads_the_schema_and_version_at_the_ref(tmp_path):
    """The committed schema and SCHEMA_VERSION at the ref are the baseline."""
    root = git_repo(tmp_path, {"schemas/data-model.json": '{"a": 1}', INIT: "x = 0\nSCHEMA_VERSION = 7\n"})
    assert base_from_git(root, "HEAD") == ({"a": 1}, 7)


def test_base_from_git_unknown_ref_is_an_error(tmp_path):
    """A ref git cannot resolve is a MigrationError naming it."""
    root = git_repo(tmp_path, {"README": "x"})
    with pytest.raises(MigrationError, match="'nope' not found"):
        base_from_git(root, "nope")


def test_base_from_git_without_the_files_has_no_baseline(tmp_path):
    """A ref that predates the schema or the models has no baseline: nothing to compare."""
    root = git_repo(tmp_path, {"schemas/data-model.json": "{}"})
    assert base_from_git(root, "HEAD") is None


@pytest.mark.parametrize(
    ("schema", "init"), [("[]", "SCHEMA_VERSION = 1\n"), ("{}", "VERSION = 1\n"), ("{}", 'SCHEMA_VERSION = "1"\n')]
)
def test_base_from_git_malformed_baseline_is_an_error(tmp_path, schema, init):
    """A non-object schema or a missing / non-integer SCHEMA_VERSION is a MigrationError."""
    root = git_repo(tmp_path, {"schemas/data-model.json": schema, INIT: init})
    with pytest.raises(MigrationError, match="malformed"):
        base_from_git(root, "HEAD")


def test_base_from_git_invalid_json_is_clean_error(tmp_path: Path):
    """Base from git invalid json is clean error."""
    git_repo(tmp_path, {"schemas/data-model.json": "{broken", INIT: "SCHEMA_VERSION = 1\n"})
    result = CliRunner().invoke(cli, ["check", "--root", str(tmp_path), "--base", "HEAD"])
    assert result.exit_code == 1
    # CliRunner catches a crash too and reports exit 1, so require a clean exit and the reported problem
    assert isinstance(result.exception, SystemExit), result.exception
    assert "schemas/data-model.json is not valid JSON" in result.stderr


def test_malformed_file_meta_is_reported_by_check(tmp_path):
    """`check` reports a malformed meta as a problem (the cases are `test_file_version_rejects_malformed_meta`)."""
    root = make_root(tmp_path)
    ds = root / "data" / "abc"
    ds.mkdir(parents=True)
    (ds / "readiness.yaml").write_text(yaml.safe_dump({"meta": None}))
    assert any("readiness.yaml" in x for x in check(root))


def test_generate_writes_default_and_rejects_non_json(tmp_path: Path):
    """Generate writes default and rejects non json."""
    (tmp_path / "schemas").mkdir()
    assert CliRunner().invoke(cli, ["generate", "--root", str(tmp_path)]).exit_code == 0
    assert json.loads((tmp_path / "schemas" / "data-model.json").read_text()) == export_schema()
    bad = CliRunner().invoke(cli, ["generate", "--root", str(tmp_path), "--output", str(tmp_path / "x.txt")])
    assert bad.exit_code == 2
