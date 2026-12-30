"""Seams: `check_lineage(...)` and `rule_problem(...)`, the Lineage map check (spec: "The check")."""

# ruff: file-ignore[import-private-name]

from typing import Annotated, Literal

import pytest
from pydantic import BaseModel, Field, create_model
from pytest import param

from rp_schema.lineage_check import (
    _tokens,
    catalog_task_ids,
    check_lineage,
    decision_items,
    load_decisions,
    load_rule_file,
    rule_problem,
)

DIRECT = {"direct": "current_state.name"}


class Item(BaseModel):
    """An item in the current-state catalog."""

    id: str


class Cur(BaseModel):
    """Current-state model used to resolve direct lineage addresses."""

    name: str
    items: list[Item]


class Tla(BaseModel):
    """Top-level-application model used to resolve direct addresses."""

    tla: str


class Az(BaseModel):
    """Azure network variant used to validate derived paths."""

    kind: Literal["azure"] = Field(json_schema_extra={"x-origin": DIRECT})
    name: str = Field(json_schema_extra={"x-origin": DIRECT})


class Op(BaseModel):
    """On-premises network variant used to validate derived paths."""

    kind: Literal["on_prem"] = Field(json_schema_extra={"x-origin": DIRECT})
    name: str = Field(json_schema_extra={"x-origin": DIRECT})


Net = Annotated[Az | Op, Field(discriminator="kind")]


class EnvResult(BaseModel):
    """An environment-scoped task's result for one environment."""

    client_id: str


class EnvTask(BaseModel):
    """An environment-scoped task results file."""

    environments: dict[str, EnvResult]


class TlaTask(BaseModel):
    """A TLA-scoped task results file."""

    url: str


class Mirrors(BaseModel):
    """A results model keyed by repository."""

    repositories: dict[str, TlaTask]


TASKS = {"mirror": Mirrors, "onboard": EnvTask, "once": TlaTask}


def target(**fields):
    """Build a target model from field names, types, and schema extras."""
    return create_model("Target", **{k: (t, Field(json_schema_extra=e)) for k, (t, e) in fields.items()})


def run(tmp_path, **fields):
    """Write reference catalogs and check lineage for a generated target model."""
    ref = tmp_path / "reference"
    ref.mkdir(exist_ok=True)
    (ref / "decisions.yaml").write_text(
        "meta: {version: '1.0'}\ndecisions:\n  dec:\n    schema: {properties: {field: {type: string}}}\n"
    )
    (ref / "nets.yaml").write_text(
        "meta: {version: '1.0'}\non_prem:\n  DEV: [{ranges: [a]}]\n  UAT: [{name: x}]\nempty: {}\nflat: {k: 1}\n"
    )
    return check_lineage(target(**fields), Cur, Tla, ref, tasks=TASKS)


def o(**entry):
    """Wrap an origin entry in the `x-origin` schema-extra shape."""
    return {"x-origin": entry}


def only(problems, text):
    """Assert exactly one reported problem contains the expected text."""
    assert len(problems) == 1 and text in problems[0], problems


class Sub(BaseModel):
    """A nested model used to check inherited origin metadata."""

    x: str
    y: str


class TestCheckOrigins:
    def test_valid_fixture_has_no_problems_and_prints_summary(self, tmp_path, capsys):
        """Valid direct and decision origins pass and contribute to the summary."""
        assert run(tmp_path, a=(str, o(direct="current_state.name")), b=(str, o(decision="dec.field"))) == []
        assert "lineage: 2 fields, 0 gaps, 0 blocked by gap" in capsys.readouterr().err

    def test_missing_x_origin(self, tmp_path):
        """A target field without `x-origin` is reported."""
        only(run(tmp_path, a=(str, None)), "a: no x-origin")

    @pytest.mark.parametrize(
        "field",
        [
            param((Sub, o(direct="current_state.name")), id="inherited-from-ancestor"),
            param((str, o(direct="current_state.name", note="hi")), id="with-note"),
        ],
    )
    def test_valid_origin_variant_passes(self, tmp_path, field):
        """A model's origin applies to its nested fields, and an optional note may accompany an origin."""
        assert run(tmp_path, a=field) == []

    def test_inherited_bad_origin_is_reported_once(self, tmp_path):
        """A bad entry inherited by several rows is one problem, at the first row, not one per row."""

        class Sub(BaseModel):
            """A nested model whose rows share their parent's origin."""

            x: str
            y: str

        only(run(tmp_path, a=(Sub, o(direct="current_state.nope"))), "a.x: dangling direct")

    @pytest.mark.parametrize(
        "bad",
        [
            param(None, id="null"),
            param("direct", id="scalar"),
            param(5, id="int"),
            param(["direct"], id="list"),
            param({}, id="empty"),
            param({"direct": "current_state.name", "decision": "dec.field"}, id="two-keys"),
            param({"bogus": "x"}, id="unknown-kind"),
            param({"note": "only a note"}, id="missing-keys"),
            param({"direct": None}, id="null-value"),
            param({"direct": 5}, id="int-value"),
            param({"direct": ""}, id="empty-value"),
            param({"task": None}, id="task-null-value"),
            param({"task": 5}, id="task-scalar-value"),
            param("task", id="task-scalar"),
            param(["task"], id="task-non-mapping"),
        ],
    )
    def test_malformed_x_origin_is_reported_not_raised(self, tmp_path, bad):
        """Malformed origin values, task entries included, are reported rather than raising exceptions."""
        only(run(tmp_path, a=(str, {"x-origin": bad})), "a: malformed x-origin")

    def test_non_dict_json_schema_extra_is_treated_as_missing(self, tmp_path):
        """A non-mapping schema extra is treated as a missing origin."""
        only(run(tmp_path, a=(str, lambda s: None)), "a: no x-origin")

    def test_dangling_direct(self, tmp_path):
        """Direct origins must resolve, including through list items and TLA fields."""
        only(run(tmp_path, a=(str, o(direct="current_state.nope"))), "dangling direct")
        only(run(tmp_path, a=(str, o(direct="elsewhere.name"))), "dangling direct")

        ok = run(tmp_path, a=(str, o(direct="current_state.items[*].id")), b=(str, o(direct="tla_info.tla")))

        assert ok == []

    def test_dangling_decision(self, tmp_path):
        """Decision origins require an existing decision and field."""
        only(run(tmp_path, a=(str, o(decision="nope.field"))), "dangling decision")
        only(run(tmp_path, a=(str, o(decision="dec.nope"))), "dangling decision")
        only(run(tmp_path, a=(str, o(decision="dec"))), "dangling decision")

    def test_malformed_decision_catalog_is_a_problem(self, tmp_path):
        """An invalid decisions catalog leaves the referenced decision dangling."""
        (tmp_path / "reference").mkdir()
        (tmp_path / "reference" / "decisions.yaml").write_text("- 1\n- 2\n")
        problems = check_lineage(target(a=(str, o(decision="dec.field"))), Cur, Tla, tmp_path / "reference")
        only(problems, "dangling decision")

    def test_derived(self, tmp_path):
        """Derived paths resolve through discriminated unions and reject unknown paths."""
        n = (list[Net], None)

        assert run(tmp_path, n=n, m=(str, o(derived="n[kind=azure].name"))) == []

        only(run(tmp_path, a=(str, o(derived="zzz"))), "dangling derived")
        only(run(tmp_path, n=n, m=(str, o(derived="n[kind=nope].name"))), "dangling derived")


class TestAddresses:
    def test_rule_address(self, tmp_path):
        """Rule addresses validate paths, files, YAML content, and malformed inputs."""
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
            # reason text, not just the address the message echoes
            ("nets.yaml#on_prem.PROD", "PROD does not resolve"),
            ("nets.yaml#on_prem.DEV[kind=x]", "is not allowed in a Rule path"),
            ("nets.yaml#on_prem.DEV.x", "x does not resolve"),
            ("nets.yaml#on_prem..x", "malformed"),
            ("../x.yaml#a", "outside"),
        ]:
            msg = rule_problem(ref, bad)
            assert msg and text in msg, (bad, msg)
        for bad in (None, 5, ["x"], {}):
            assert rule_problem(ref, bad)  # never raises

    @pytest.mark.parametrize(
        ("rule", "problem"),
        [
            # UAT's entry lacks `ranges`
            param("nets.yaml#on_prem.{environment}[*].ranges", "ranges", id="path-must-resolve-under-every-entry"),
            param("nets.yaml#empty.{x}", "no entries", id="wildcard-needs-at-least-one-entry"),
        ],
    )
    def test_unresolved_rule_wildcard(self, tmp_path, rule, problem):
        """A wildcard rule path must match at least one entry and resolve for every one."""
        only(run(tmp_path, a=(str, o(rule=rule))), problem)

    def test_dict_field_needs_x_keys_of_right_length(self, tmp_path):
        """Dictionary fields require one valid `x-keys` entry per key type."""
        base = o(direct="current_state.name")
        only(run(tmp_path, d=(dict[str, str], base)), "d: dict field needs 1 x-keys")
        only(run(tmp_path, d=(dict[str, str], {**base, "x-keys": [DIRECT, DIRECT]})), "d: dict field needs 1 x-keys")
        only(
            run(tmp_path, d=(dict[str, dict[str, str]], {**base, "x-keys": [DIRECT]})), "d: dict field needs 2 x-keys"
        )

        assert run(tmp_path, d=(dict[str, str], {**base, "x-keys": [DIRECT]})) == []

    @pytest.mark.parametrize(
        "bad",
        [
            param(None, id="null"),
            param("x", id="string"),
            param({"direct": "current_state.name"}, id="mapping"),
            param([None], id="list-of-null"),
            param([{"bogus": 1}], id="unknown-kind"),
            param([{"direct": "no"}], id="unresolved-path"),
        ],
    )
    def test_malformed_x_keys_is_reported_not_raised(self, tmp_path, bad):
        """Malformed dictionary key metadata is reported, not raised."""
        problems = run(tmp_path, d=(dict[str, str], {**o(direct="current_state.name"), "x-keys": bad}))

        assert problems and all("d:" in p for p in problems)

    def test_x_keys_rule_must_resolve_to_mapping(self, tmp_path):
        """An `x-keys` rule must point to a mapping in the rule catalog."""
        ok = {**o(direct="current_state.name"), "x-keys": [{"rule": "nets.yaml#on_prem"}]}

        assert run(tmp_path, d=(dict[str, str], ok)) == []

        bad = {**o(direct="current_state.name"), "x-keys": [{"rule": "nets.yaml#flat.k"}]}
        only(run(tmp_path, d=(dict[str, str], bad)), "mapping")


class TestDerivedAndBlocked:
    def test_derived_cycle(self, tmp_path):
        """Circular derived origins are reported as a cycle."""
        only(run(tmp_path, a=(str, o(derived="b")), b=(str, o(derived="a"))), "derived cycle")

    def test_gap_and_field_derived_from_it_are_counted_not_failed(self, tmp_path, capsys):
        """A gap and its derived field are counted in the summary, not reported as errors."""
        problems = run(tmp_path, g=(str, o(gap="missing rules")), d=(str, o(derived="g")), ok=(str, o(**DIRECT)))

        assert problems == []
        assert "lineage: 3 fields, 1 gaps, 1 blocked by gap" in capsys.readouterr().err

    def test_blocked_through_a_chain(self, tmp_path, capsys):
        """The summary counts each derived field blocked by a gap in its chain."""
        run(tmp_path, g=(str, o(gap="x")), d=(str, o(derived="g")), e=(str, o(derived="d")))

        assert "3 fields, 1 gaps, 2 blocked by gap" in capsys.readouterr().err


class TestLoadDecisions:
    @pytest.mark.parametrize(
        ("text", "loads", "kept"),
        [
            param("- 1\n- 2\n", False, [], id="top-level-list"),
            param("decisions: 3\n", False, [], id="decisions-scalar"),
            param("decisions:\n", False, [], id="decisions-null"),
            param("decisions: [{id: ok}]\n", False, [], id="decisions-list"),
            param("decisions: {1: {}, b: 2, ok: {}}\n", True, ["ok"], id="non-string-keys"),
            param("{: bad", False, [], id="unparsable"),
            param("", False, [], id="empty-file"),
        ],
    )
    def test_load_decisions_keeps_only_mapping_entries_under_string_keys(self, tmp_path, text, loads, kept):
        """Decision loading is resilient and retains only mapping entries under string keys."""
        (tmp_path / "decisions.yaml").write_text(text)

        assert (load_decisions(tmp_path)[1] is None) == loads
        assert list(decision_items(tmp_path)) == kept

    def test_load_decisions_missing_file(self, tmp_path):
        """A missing decisions file returns a read problem and no decision items."""
        assert load_decisions(tmp_path)[1] == "decisions.yaml: cannot read: FileNotFoundError"
        assert decision_items(tmp_path) == {}


class TestTokens:
    @pytest.mark.parametrize(
        "path",
        [
            param("", id="empty"),
            param("a..b", id="double-dot"),
            param(".a", id="leading-dot"),
            param("a.", id="trailing-dot"),
            param("a[", id="unclosed-bracket"),
            param("a]b", id="stray-bracket"),
            param("a{b", id="unclosed-brace"),
            param("a[*]b", id="wildcard-not-segment"),
        ],
    )
    def test_tokens_rejects_malformed_paths(self, path):
        """Malformed lineage paths do not produce token sequences."""
        assert _tokens(path) is None

    def test_tokens_splits_valid_paths(self):
        """Valid lineage paths are split into field, selector, and placeholder tokens."""
        assert _tokens("a.b[*].c[kind=x].{n}") == ["a", "b", "[*]", "c", "[kind=x]", "{n}"]


class TestLoadRuleFile:
    @pytest.mark.parametrize(
        ("address", "setup", "text"),
        [
            param(None, None, "malformed", id="null"),
            param("a#b#c", None, "malformed", id="two-hashes"),
            param("#p", None, "no file", id="no-file"),
            param("f.yaml", None, "no #path", id="no-hash-path"),
            param("f.yaml#", None, "no #path", id="empty-path"),
            param("../x.yaml#p", None, "outside", id="outside-root"),
            param("f.txt#p", "x: 1", "not YAML", id="not-yaml"),
            param("nope.yaml#p", None, "missing", id="missing-file"),
            param("f.yaml#p", "{: bad", "does not parse", id="unparsable-file"),
        ],
    )
    def test_load_rule_file_problems(self, tmp_path, address, setup, text):
        """Invalid rule addresses, files, and YAML documents return descriptive problems."""
        ref = tmp_path / "reference"
        ref.mkdir()
        (tmp_path / "x.yaml").write_text("p: 1")
        if setup is not None:
            (ref / address.partition("#")[0]).write_text(setup)

        doc, path, problem = load_rule_file(ref, address)

        assert doc is None
        assert not path
        assert problem and text in problem

    def test_load_rule_file_non_utf8(self, tmp_path):
        """A non-UTF-8 rule file is reported as a parse problem."""
        (tmp_path / "f.yaml").write_bytes(b"\xff\xfe\x00bad")

        assert "does not parse" in load_rule_file(tmp_path, "f.yaml#p")[2]


class TestDictFields:
    def test_dict_field_row_is_not_matched_by_sibling_prefix(self, tmp_path):
        """A dictionary field does not match a sibling with a shared name prefix."""
        keyed = {**o(direct="current_state.name"), "x-keys": [DIRECT]}

        assert run(tmp_path, deployment=(str, o(**DIRECT)), deploy=(dict[str, str], keyed)) == []

    def test_dict_field_with_no_rows_is_a_problem_not_an_error(self, tmp_path):
        """A dictionary with no model rows reports missing key metadata cleanly."""

        class Empty(BaseModel):
            """An empty model used as a dictionary value type."""

            pass

        only(run(tmp_path, d=(dict[str, Empty], o(**DIRECT))), "d: dict field needs 1 x-keys")


class TestTaskOrigin:
    def test_task_origin_resolves_against_task_results_models(self, tmp_path):
        """Both address forms resolve: `<id>.{environment}.<field>` and `<id>.<field>`."""
        assert run(tmp_path, a=(str, o(task="onboard.{environment}.client_id")), b=(str, o(task="once.url"))) == []

    @pytest.mark.parametrize(
        "value",
        [
            param("nope.{environment}.client_id", id="unknown-task-id"),
            param("onboard.{environment}.nope", id="unknown-field"),
            param("onboard.client_id", id="env-scoped-without-env"),
            param("once.{environment}.url", id="tla-scoped-with-env"),
            param("onboard", id="no-field"),
            param("onboard.{tla}.client_id", id="other-placeholder"),
        ],
    )
    def test_dangling_task(self, tmp_path, value):
        """An unknown task id or field, or the wrong scope form, is dangling."""
        only(run(tmp_path, a=(str, o(task=value))), "dangling task")

    def test_repository_form_resolves_against_a_repository_keyed_model(self, tmp_path):
        """`<id>.{repository}.<field>` reads the `repositories` map (#281)."""
        assert run(tmp_path, a=(str, o(task="mirror.{repository}.url"))) == []

    @pytest.mark.parametrize("value", ["mirror.{environment}.url", "onboard.{repository}.client_id"])
    def test_the_wrong_key_form_is_dangling(self, tmp_path, value):
        """A model is keyed by environment or by repository, not both."""
        only(run(tmp_path, a=(str, o(task=value))), "dangling task")

    def test_task_origin_is_dangling_when_no_task_models_are_given(self, tmp_path):
        """Without task models every task Origin is dangling."""
        (tmp_path / "decisions.yaml").write_text("decisions: []\n")
        only(check_lineage(target(a=(str, o(task="once.url"))), Cur, Tla, tmp_path), "dangling task")

    def test_task_origin_naming_a_catalog_task_resolves(self, tmp_path):
        """With a `tasks.yaml`, a task Origin naming a catalog task and a results field resolves."""
        (tmp_path / "reference").mkdir()
        (tmp_path / "reference" / "tasks.yaml").write_text("tasks: {onboard: {}}\n")

        assert run(tmp_path, a=(str, o(task="onboard.{environment}.client_id"))) == []

    @pytest.mark.parametrize(
        ("task", "problem"),
        [
            param("once.url", "unknown task id 'once'", id="results-model-without-catalog-task"),
            param("dec.field", "'dec' is a decision type id", id="decision-type-id"),
        ],
    )
    def test_task_origin_must_name_a_catalog_task_id(self, tmp_path, task, problem):
        """With a `tasks.yaml`, a task Origin naming anything but a catalog task is rejected."""
        (tmp_path / "reference").mkdir()
        (tmp_path / "reference" / "tasks.yaml").write_text("tasks: {onboard: {}}\n")
        only(run(tmp_path, a=(str, o(task=task))), problem)

    @pytest.mark.parametrize(
        "text",
        [
            param("", id="empty"),
            param("tasks: 5\n", id="scalar-tasks"),
            param("tasks: [onboard]\n", id="list-tasks"),
            param("- onboard\n", id="list-doc"),
            param(": : :\n", id="unparseable"),
        ],
    )
    def test_malformed_tasks_yaml_has_no_task_ids(self, tmp_path, text):
        """A malformed `tasks.yaml` is reported by `check_tasks`; here it just names no task ids."""
        (tmp_path / "tasks.yaml").write_text(text)

        assert catalog_task_ids(tmp_path) == set()
