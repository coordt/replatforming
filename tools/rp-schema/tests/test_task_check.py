"""Seam: `check_tasks(reference)`, the task catalog and readiness catalog rules of `rp-schema check` (ADR 0023)."""

from pathlib import Path

import pytest
import yaml

from rp_schema.models.catalogs import ReadinessCatalog, TaskCatalog
from rp_schema.task_check import check_tasks

REFERENCE = Path(__file__).parents[3] / "reference"
SKILL = {"skill": "transformation/x.md"}
HUMAN = {"human": {"role": "platform", "instructions": "docs/how.md"}}


def task(**fields):
    """A valid task with fields overridden."""
    return {"scope": "tla", "executor": SKILL, "trigger": "always"} | fields


CHECK = {
    "id": "chk",
    "question": "Done?",
    "scope": "environment",
    "discovery": {"performer": "agent", "source": "x", "lookup": "y"},
}
DECISION = {"id": "dec", "trigger": {"for_each": "tla", "item_id": "dec.{tla}"}}


def run(tmp_path, tasks=None, checks=(), decisions=(), capabilities=None, raw_tasks=None):
    """Write a reference dir and check it. `tasks=None` and no `raw_tasks` writes no `tasks.yaml`."""
    ref = tmp_path / "reference"
    ref.mkdir(exist_ok=True)
    (ref / "decisions.yaml").write_text(yaml.safe_dump({"decisions": [DECISION, *decisions]}))
    (ref / "readiness-checks.yaml").write_text(yaml.safe_dump({"meta": {"version": "1.0"}, "checks": list(checks)}))
    if capabilities is not None:
        (ref / "capabilities.yaml").write_text(yaml.safe_dump({"capabilities": capabilities}))
    if raw_tasks is not None:
        (ref / "tasks.yaml").write_text(raw_tasks)
    elif tasks is not None:
        (ref / "tasks.yaml").write_text(yaml.safe_dump({"meta": {"version": "1.0"}, "tasks": tasks}))
    return check_tasks(ref)


def only(problems, *texts):
    """Exactly one problem, containing each text."""
    assert len(problems) == 1 and all(t in problems[0] for t in texts), problems


# --- models ---


def test_repo_readiness_catalog_validates():
    """The current `reference/readiness-checks.yaml` loads unchanged."""
    ReadinessCatalog.model_validate(yaml.safe_load((REFERENCE / "readiness-checks.yaml").read_text()))


def test_task_catalog_loads_every_shape():
    """All three trigger kinds, both executors, both requires forms and `changes_repository`."""
    cat = TaskCatalog.model_validate(
        {
            "meta": {"version": "1.0"},
            "tasks": {
                "a": task(),
                "b": task(executor=HUMAN, trigger="capability_outcome", changes_repository="application"),
                "c": task(
                    scope="environment_repository",
                    trigger={"applies_when": {"item": "config.*", "destination": "app_config"}},
                    requires=["a", {"task": "b", "when": "consumes_secret"}],
                    environments_in_order=True,
                ),
            },
        }
    )
    assert cat.tasks["a"].requires == [] and cat.tasks["a"].environments_in_order is False
    assert cat.tasks["c"].requires[1].when == "consumes_secret"


def test_repo_reference_passes():
    """The real `reference/` has no task problems."""
    assert check_tasks(REFERENCE) == []


def test_good_catalog_passes(tmp_path):
    """Known ids everywhere, a conditional require, a matching check scope, a decision requiring a task."""
    tasks = {
        "a": task(scope="environment"),
        "b": task(requires=["a", {"task": "a", "when": "consumes_app_config_key"}]),
        "t": task(),
    }
    caps = {"cap": {"retire": {"transformations": ["t"]}, "mechanisms": {"m": {"transformations": ["t"]}}}}
    problems = run(
        tmp_path,
        tasks,
        checks=[CHECK | {"task": "a"}],
        decisions=[{**DECISION, "id": "d2", "requires": ["a"]}],
        capabilities=caps,
    )
    assert problems == []


# --- no tasks.yaml ---


def test_without_tasks_yaml_no_task_id_rules_run(tmp_path):
    """Unknown ids everywhere, but no `tasks.yaml`: no problems."""
    caps = {"cap": {"retire": {"transformations": ["nope"]}, "mechanisms": {}}}
    problems = run(
        tmp_path,
        checks=[CHECK | {"task": "nope"}],
        decisions=[{**DECISION, "id": "d2", "requires": ["nope"]}],
        capabilities=caps,
    )
    assert problems == []


def test_without_tasks_yaml_readiness_model_still_validates(tmp_path):
    """A malformed check is reported even without `tasks.yaml`."""
    only(run(tmp_path, checks=[CHECK | {"task": 5}]), "readiness-checks.yaml", "task")


# --- task-id rules ---


BAD_ID = pytest.mark.parametrize(
    ("ref", "text"),
    [("nope", "unknown task id 'nope'"), ("dec", "'dec' is a decision type id")],
    ids=["unknown", "decision"],
)


@BAD_ID
@pytest.mark.parametrize("conditional", [False, True], ids=["plain", "conditional"])
def test_bad_id_in_task_requires(tmp_path, ref, text, conditional):
    """A task's `requires`, plain or conditional, names only catalog tasks."""
    entry = {"task": ref, "when": "consumes_secret"} if conditional else ref
    only(run(tmp_path, {"a": task(requires=[entry])}), "tasks.yaml: a.requires", text)


@BAD_ID
def test_bad_id_as_check_task(tmp_path, ref, text):
    """A readiness check's `task` names a catalog task."""
    only(run(tmp_path, {"a": task()}, checks=[CHECK | {"task": ref}]), "readiness-checks.yaml: chk.task", text)


@BAD_ID
@pytest.mark.parametrize(
    ("cap", "path"),
    [
        ({"retire": {"transformations": ["REF"]}, "mechanisms": {}}, "cap.retire"),
        ({"retire": {"transformations": []}, "mechanisms": {"m": {"transformations": ["REF"]}}}, "cap.mechanisms.m"),
    ],
    ids=["retire", "mechanism"],
)
def test_bad_id_as_transformation(tmp_path, ref, text, cap, path):
    """Capability `retire` and `mechanisms.*` transformations name catalog tasks."""
    cap = yaml.safe_load(yaml.safe_dump(cap).replace("REF", ref))
    only(run(tmp_path, {"a": task()}, capabilities={"cap": cap}), f"capabilities.yaml: {path}", text)


@pytest.mark.parametrize(
    "caps",
    [5, None, ["cap"], {"cap": 5}, {"cap": {"retire": None, "mechanisms": 5}}, {"cap": {"mechanisms": {"m": None}}}],
    ids=["scalar", "null", "list", "scalar-capability", "null-retire", "null-mechanism"],
)
def test_malformed_capabilities_are_skipped_not_raised(tmp_path, caps):
    """Malformed capability shapes give no task-id problems; `check_capabilities` reports the shape."""
    assert run(tmp_path, {"a": task()}, capabilities=caps) == []


def test_unknown_edge_condition(tmp_path):
    """`when` is a closed set."""
    only(
        run(tmp_path, {"a": task(), "b": task(requires=[{"task": "a", "when": "sometimes"}])}), "tasks.yaml: b", "when"
    )


def test_task_id_that_is_a_decision_type_id(tmp_path):
    """A task id may not collide with a decision type id."""
    only(run(tmp_path, {"dec": task()}), "tasks.yaml: dec", "is also a decision type id")


@pytest.mark.parametrize("scope", ["tla", "environment_repository"])
def test_check_scope_differs_from_its_task(tmp_path, scope):
    """A check's scope matches its task's; no check scope matches `environment_repository`."""
    only(run(tmp_path, {"a": task(scope=scope)}, checks=[CHECK | {"task": "a"}]), "chk", "scope")


@BAD_ID
def test_bad_id_in_decision_requires(tmp_path, ref, text):
    """A decision type's `requires` names catalog tasks; decision ids are derived from `when` instead."""
    d = {**DECISION, "id": "d2", "requires": [ref]}
    only(run(tmp_path, {"a": task()}, decisions=[d]), "decisions.yaml: d2.requires", text)


def test_requires_cycle_names_every_task(tmp_path):
    """A cycle across three tasks names all three."""
    tasks = {
        "a": task(requires=["b"]),
        "b": task(requires=[{"task": "c", "when": "consumes_secret"}]),
        "c": task(requires=["a"]),
    }
    only(run(tmp_path, tasks), "requires cycle", "a -> b -> c -> a")


def test_requires_cycle_through_a_decision_type(tmp_path):
    """A cycle through a decision type's `requires` is named, beside the decision id rejection."""
    problems = run(tmp_path, {"a": task(requires=["d2"])}, decisions=[{**DECISION, "id": "d2", "requires": ["a"]}])
    assert len(problems) == 2, problems
    assert "'d2' is a decision type id" in problems[0]
    assert "requires cycle: a -> d2 -> a" in problems[1]


# --- malformed input ---


@pytest.mark.parametrize(
    "raw",
    ["", "tasks: 5\n", "tasks: [a]\n", "{meta: {version: '1.0'}}\n", ": : :\n"],
    ids=["empty", "scalar-tasks", "list-tasks", "missing-tasks", "unparseable"],
)
def test_malformed_tasks_file(tmp_path, raw):
    """A missing, scalar or non-mapping `tasks`, or a file that won't parse, is a problem."""
    problems = run(tmp_path, raw_tasks=raw)
    assert problems and all(p.startswith("tasks.yaml") for p in problems), problems


@pytest.mark.parametrize("bad", [None, 5, "x", ["scope"]], ids=["null", "int", "string", "list"])
def test_malformed_task(tmp_path, bad):
    """A null, scalar or non-mapping task is a problem, not an error."""
    only(run(tmp_path, {"a": bad}), "tasks.yaml: a")


@pytest.mark.parametrize(
    "requires",
    ["a", 5, [5], [["a"]], [{"task": "a"}], [{"when": "consumes_secret"}]],
    ids=["string", "int", "int-entry", "list-entry", "no-when", "no-task"],
)
def test_malformed_requires(tmp_path, requires):
    """`requires` is a list of task ids or `{task, when}` mappings."""
    only(run(tmp_path, {"a": task(), "b": task(requires=requires)}), "tasks.yaml: b")


@pytest.mark.parametrize(
    "executor",
    [SKILL | HUMAN, {}, None, {"human": {"role": "x", "instructions": ""}}],
    ids=["both", "neither", "null", "empty-instructions"],
)
def test_malformed_executor(tmp_path, executor):
    """Exactly one of `skill` and `human`; `instructions` non-empty."""
    only(run(tmp_path, {"a": task(executor=executor)}), "tasks.yaml: a")


@pytest.mark.parametrize(
    "trigger",
    ["difference", 5, None, ["always"], {"applies_when": "x"}, {"applies_when": {}}, {"other": {}}],
    ids=["old-name", "int", "null", "list", "scalar-applies-when", "no-item", "wrong-key"],
)
def test_malformed_trigger(tmp_path, trigger):
    """`always`, `capability_outcome` or an `applies_when` mapping with an item; nothing else."""
    only(run(tmp_path, {"a": task(trigger=trigger)}), "tasks.yaml: a")


def test_malformed_changes_repository(tmp_path):
    """`changes_repository` is `application` or `infrastructure`."""
    only(run(tmp_path, {"a": task(changes_repository="mirror")}), "tasks.yaml: a")


@pytest.mark.parametrize("bad", [5, ["a"], {"task": "a"}], ids=["int", "list", "mapping"])
def test_check_with_non_string_task(tmp_path, bad):
    """A check's `task` is a string."""
    only(run(tmp_path, {"a": task()}, checks=[CHECK | {"task": bad}]), "readiness-checks.yaml", "task")


@pytest.mark.parametrize(
    "bad", ["a", None, [5], [None], {"a": 1}], ids=["scalar", "null", "int-entry", "null-entry", "mapping"]
)
@pytest.mark.parametrize("tasks", [{"a": task()}, None], ids=["with-tasks-yaml", "without-tasks-yaml"])
def test_malformed_decision_requires(tmp_path, bad, tasks):
    """A decision type's `requires` is a list of strings, checked with or without `tasks.yaml`."""
    d = {**DECISION, "id": "d2", "requires": bad}
    only(run(tmp_path, tasks, decisions=[d]), "decisions.yaml: d2.requires")


def test_known_task_id_in_decision_requires_is_accepted(tmp_path):
    """A decision type may require a catalog task."""
    assert run(tmp_path, {"a": task()}, decisions=[{**DECISION, "id": "d2", "requires": ["a"]}]) == []


def test_malformed_readiness_file_is_a_problem(tmp_path):
    """A `checks` that isn't a list is reported, never raised."""
    ref = tmp_path / "reference"
    run(tmp_path)
    (ref / "readiness-checks.yaml").write_text("checks: 5\n")
    problems = check_tasks(ref)
    assert problems and all(p.startswith("readiness-checks.yaml") for p in problems)
