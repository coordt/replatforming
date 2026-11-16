"""Seams: `plan_apply(patch, target)` and `write_and_verify(edits, keep, verify)` (issue #60)."""

import importlib.util
import sys
import textwrap

import pytest

from rp_schema.lineage_apply import plan_apply, write_and_verify

FIXTURE = textwrap.dedent("""
    from typing import Annotated

    from pydantic import BaseModel, Field

    _OLD_GAP = "Nothing points here yet."
    _EXTRA = {"x-origin": {"gap": "shared"}}


    class Child(BaseModel):
        a: str


    class Target(BaseModel):
        name: str = Field(
            description="The name.",
            json_schema_extra={"x-origin": {"gap": _OLD_GAP}, "x-keys": []},
        )
        child: Child = Field(json_schema_extra={"x-origin": {"gap": "inherited"}})
        shared: str = Field(json_schema_extra=_EXTRA)
        annotated: Annotated[str, Field(json_schema_extra={"x-origin": {"gap": "annotated"}})]
        spread: str = Field(json_schema_extra={**_EXTRA})
""")


@pytest.fixture
def target(tmp_path):
    """The fixture `Target` model, imported from a file in a temp directory."""
    path = tmp_path / "fixture_models.py"
    path.write_text(FIXTURE, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("fixture_models", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["fixture_models"] = module
    spec.loader.exec_module(module)
    yield module.Target
    del sys.modules["fixture_models"]


def entry(path, cls, field, old, new):
    """A patch entry."""
    return {"path": path, "class": cls, "field": field, "old": old, "new": new}


def test_apply_replaces_only_the_x_origin_value_and_reports_the_orphaned_constant(target):
    """Apply replaces only the x origin value and reports the orphaned constant."""
    plan = plan_apply(
        [entry("name", "Target", "name", {"gap": "Nothing points here yet."}, {"direct": "current_state.name"})],
        target,
    )
    assert plan.problems == []
    [(path, text)] = plan.edits.items()
    assert path.name == "fixture_models.py"
    assert text == FIXTURE.replace(
        '{"x-origin": {"gap": _OLD_GAP}, "x-keys": []}',
        '{"x-origin": {"direct": "current_state.name"}, "x-keys": []}',
    )
    assert plan.orphans == [f"{path}: _OLD_GAP is no longer referenced"]


VALID = entry("name", "Target", "name", {"gap": "Nothing points here yet."}, {"gap": "new"})


@pytest.mark.parametrize(
    ("bad", "message"),
    [
        (
            entry("child.a", "Child", "a", {"gap": "inherited"}, {"gap": "x"}),
            "child.a: stale patch: the entry is held by Target.child, not Child.a",
        ),
        (
            entry("name", "Target", "name", {"gap": "something else"}, {"gap": "x"}),
            "name: stale patch: Target.name holds {'gap': 'Nothing points here yet.'}, not old",
        ),
        (
            entry("shared", "Target", "shared", {"gap": "shared"}, {"gap": "x"}),
            "fixture_models.py:20 Target.shared: json_schema_extra is not a literal dict",
        ),
        (
            entry("annotated", "Target", "annotated", {"gap": "annotated"}, {"gap": "x"}),
            "fixture_models.py:21 Target.annotated: no Field(...) call",
        ),
        (
            entry("spread", "Target", "spread", {"gap": "shared"}, {"gap": "x"}),
            'fixture_models.py:22 Target.spread: no "x-origin" key in json_schema_extra',
        ),
        (
            entry("nowhere", "Target", "nowhere", {"gap": "x"}, {"gap": "x"}),
            "nowhere: stale patch: no such row",
        ),
    ],
    ids=["stale holder", "stale old", "non-literal extra", "no Field call", "no x-origin key", "no row"],
)
def test_a_refused_entry_refuses_the_whole_patch(target, bad, message):
    """A refused entry refuses the whole patch."""
    plan = plan_apply([VALID, bad], target)
    assert plan.edits == {}
    assert len(plan.problems) == 1
    assert plan.problems[0].endswith(message), plan.problems[0]


@pytest.mark.parametrize(
    ("patch", "message"),
    [
        ({"path": "name"}, "patch: not a list"),
        (None, "patch: not a list"),
        (["name"], "patch[0]: not a mapping"),
        ([{"path": "name", "class": "Target"}], "patch[0]: missing field, old, new"),
        ([{**VALID, "class": None}], "patch[0]: path, class and field must be strings"),
        ([{**VALID, "new": None}], "patch[0] name: new: malformed x-origin: not a mapping"),
        ([{**VALID, "new": "gap"}], "patch[0] name: new: malformed x-origin: not a mapping"),
        (
            [{**VALID, "new": {"gap": "a", "rule": "b"}}],
            "patch[0] name: new: malformed x-origin: needs exactly one kind",
        ),
        ([{**VALID, "new": {"guess": "a"}}], "patch[0] name: new: malformed x-origin: unknown kind 'guess'"),
        ([VALID, {**VALID, "new": {"gap": "other"}}], "name: Target.name has conflicting entries in the patch"),
    ],
    ids=[
        "mapping",
        "null",
        "entry not a mapping",
        "missing keys",
        "non-string class",
        "new null",
        "new scalar",
        "new two kinds",
        "new unknown kind",
        "conflicting holder",
    ],
)
def test_a_malformed_patch_is_refused(target, patch, message):
    """A malformed patch is refused."""
    plan = plan_apply(patch, target)
    assert plan.edits == {}
    assert len(plan.problems) == 1
    assert plan.problems[0].startswith(message), plan.problems[0]


def test_entries_sharing_a_holder_with_the_same_new_apply_once(target):
    """Entries sharing a holder with the same new apply once."""
    plan = plan_apply([VALID, VALID], target)
    assert plan.problems == []
    [text] = plan.edits.values()
    assert '{"x-origin": {"gap": "new"}, "x-keys": []}' in text


@pytest.fixture
def files(tmp_path):
    """A source file and a schema file in a temp directory."""
    src, schema = tmp_path / "models.py", tmp_path / "data-model.json"
    src.write_text("old source\n", encoding="utf-8")
    schema.write_text("{}\n", encoding="utf-8")
    return src, schema


def test_a_failing_verify_restores_the_source_and_the_schema(files):
    """A failing verify restores the source and the schema."""
    src, schema = files
    seen = []

    def verify(written):
        seen.append(src.read_text(encoding="utf-8"))
        schema.write_text('{"half": "generated"}\n', encoding="utf-8")
        return ["lineage: name: dangling direct 'x'"]

    problems = write_and_verify({src: "new source\n"}, [schema], verify)
    assert problems == ["lineage: name: dangling direct 'x'"]
    assert seen == ["new source\n"]
    assert src.read_text(encoding="utf-8") == "old source\n"
    assert schema.read_text(encoding="utf-8") == "{}\n"


def test_a_failing_verify_removes_a_schema_it_created(files):
    """A failing verify removes a schema it created."""
    src, schema = files
    schema.unlink()

    def verify(written):
        schema.write_text("{}\n", encoding="utf-8")
        return ["generate failed:"]

    assert write_and_verify({src: "new source\n"}, [schema], verify) == ["generate failed:"]
    assert not schema.exists()


def test_a_raising_verify_restores_and_reraises(files):
    """A raising verify restores and reraises."""
    src, schema = files

    def verify(written):
        raise OSError("disk full")

    with pytest.raises(OSError, match="disk full"):
        write_and_verify({src: "new source\n"}, [schema], verify)
    assert src.read_text(encoding="utf-8") == "old source\n"


def test_a_passing_verify_keeps_the_edits(files):
    """A passing verify keeps the edits."""
    src, schema = files
    assert write_and_verify({src: "new source\n"}, [schema], lambda written: []) == []
    assert src.read_text(encoding="utf-8") == "new source\n"
