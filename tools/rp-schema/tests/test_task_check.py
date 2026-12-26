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
    base = {"scope": "tla", "group": "g", "executor": SKILL, "trigger": "always", "duration_days": 1}
    return base | fields


def groups_of(tasks):
    """A `groups` map holding exactly the string groups that `tasks` use, so none is empty or unknown."""
    return {
        t["group"]: t["group"].title()
        for t in (tasks or {}).values()
        if isinstance(t, dict) and isinstance(t.get("group"), str) and t["group"]
    }


CHECK = {
    "id": "chk",
    "question": "Done?",
    "scope": "environment",
    "discovery": {"performer": "agent", "source": "x", "lookup": "y"},
}
DECISION = {"id": "dec", "duration_days": 1, "trigger": {"for_each": "tla", "item_id": "dec.{tla}"}}


def covering(tasks):
    """One check per task given as a mapping with a string scope, so no task is reported as unchecked."""
    return [
        CHECK | {"id": f"chk_{tid}", "task": tid, "scope": t["scope"]}
        for tid, t in (tasks or {}).items()
        if isinstance(t, dict) and isinstance(t.get("scope"), str)
    ]


def run(tmp_path, tasks=None, checks=None, decisions=(), capabilities=None, raw_tasks=None, groups=None):
    """Write a reference dir and check it. `tasks=None` and no `raw_tasks` writes no `tasks.yaml`.

    `checks=None` covers every task with one check of its scope; `groups=None` writes `groups_of(tasks)`.
    """
    groups = groups_of(tasks) if groups is None else groups
    checks = covering(tasks) if checks is None else checks
    ref = tmp_path / "reference"
    ref.mkdir(exist_ok=True)
    keyed = {}  # a malformed entry goes under a made-up key
    for i, d in enumerate([DECISION, *decisions]):
        ok = isinstance(d, dict) and isinstance(d.get("id"), str)
        keyed[d["id"] if ok else f"bad{i}"] = {k: v for k, v in d.items() if k != "id"} if ok else d
    (ref / "decisions.yaml").write_text(yaml.safe_dump({"decisions": keyed}))
    (ref / "readiness-checks.yaml").write_text(yaml.safe_dump({"meta": {"version": "1.0"}, "checks": list(checks)}))
    if capabilities is not None:
        (ref / "capabilities.yaml").write_text(yaml.safe_dump({"capabilities": capabilities}))
    if raw_tasks is not None:
        (ref / "tasks.yaml").write_text(raw_tasks)
    elif tasks is not None:
        doc = {"meta": {"version": "1.0"}, "groups": groups, "tasks": tasks}
        (ref / "tasks.yaml").write_text(yaml.safe_dump(doc, sort_keys=False))
    return check_tasks(ref)


def only(problems, *texts):
    """Exactly one problem, containing each text."""
    assert len(problems) == 1 and all(t in problems[0] for t in texts), problems


# --- models ---


def test_repo_readiness_catalog_validates():
    """The current `reference/readiness-checks.yaml` loads unchanged."""
    ReadinessCatalog.model_validate(yaml.safe_load((REFERENCE / "readiness-checks.yaml").read_text()))


def repo_catalog():
    """The real `reference/tasks.yaml`."""
    return yaml.safe_load((REFERENCE / "tasks.yaml").read_text())


def repo_tasks():
    """The raw `tasks` mapping of the real `reference/tasks.yaml`."""
    return repo_catalog()["tasks"]


def test_repo_task_catalog_validates():
    """The real `reference/tasks.yaml` loads."""
    TaskCatalog.model_validate(repo_catalog())


def test_repo_groups_are_contiguous_and_in_groups_order():
    """Reading the file top to bottom meets each group once, in the order `groups` lists them.

    Two data store tasks sit where their transformation chain needs them instead.
    """
    placed_by_chain = {"data_store_pipelines", "data_store_schema"}
    runs = [t["group"] for tid, t in repo_tasks().items() if tid not in placed_by_chain]
    assert [g for i, g in enumerate(runs) if i == 0 or runs[i - 1] != g] == list(repo_catalog()["groups"])


CAPABILITIES = ["security", "directory_lookup", "data_access", "edge_routing", "service_discovery"]
CAPABILITIES += ["configuration_loading", "resilience", "application_logging", "health_reporting", "messaging"]
CAPABILITIES += ["schema_migration"]
# Each `skills/investigation/inventory-<name>.md` must have an `inventory_<name>` task.
INVENTORIES = [p.stem.replace("-", "_") for p in (REFERENCE.parent / "skills/investigation").glob("inventory-*.md")]
INVESTIGATIONS = [f"capability_{c}" for c in CAPABILITIES] + INVENTORIES
READS_CONFIGURATION_INVENTORY = [c for c in CAPABILITIES if c not in ["security", "directory_lookup", "data_access"]]


def investigation_tasks():
    """The real tasks whose skill is an investigation document."""
    return {k: v for k, v in repo_tasks().items() if v["executor"].get("skill", "").startswith("investigation/")}


def test_repo_investigation_tasks_are_exactly_the_catalog_and_inventories():
    """One task per catalog capability and per inventory, and no other investigation task."""
    assert sorted(investigation_tasks()) == sorted(INVESTIGATIONS)


def test_repo_investigation_task_shape():
    """Each investigation task is tla-scoped, always triggered, and run by its existing investigation document."""
    wrong = {}
    for tid, t in investigation_tasks().items():
        kind, _, name = tid.partition("_")
        skill = f"investigation/{kind}-{name.replace('_', '-')}.md"
        got = (t["scope"], t["trigger"], t["executor"]["skill"], (REFERENCE.parent / "skills" / skill).exists())
        if got != ("tla", "always", skill, True):
            wrong[tid] = got
    assert wrong == {}


def test_repo_investigation_task_requires():
    """Every investigation needs TLA access; the ones that read the configuration inventory also need it."""
    wrong = {}
    for tid, t in investigation_tasks().items():
        reads_inventory = tid.removeprefix("capability_") in READS_CONFIGURATION_INVENTORY
        expected = ["tla_access", "inventory_configuration"] if reads_inventory else ["tla_access"]
        if t["requires"] != expected:
            wrong[tid] = t["requires"]
    assert wrong == {}


def test_repo_human_task_instructions_exist():
    """Every human task's instructions stub exists."""
    humans = [t["executor"]["human"]["instructions"] for t in repo_tasks().values() if "human" in t["executor"]]
    assert humans and [h for h in humans if not (REFERENCE.parent / h).exists()] == []


MODERNIZATION = [
    "mirror_repo", "java17_upgrade", "config_management", "secret_management", "authz_replacement",
    "eureka_replacement", "ldap_to_graph", "logging_update", "probes_update", "java21_upgrade",
    "dependency_upgrade", "repository_layout", "helm_values",
]  # fmt: skip


def test_repo_mirror_repo_heads_the_application_chain():
    """`mirror_repo` is the first application-changing task in `tasks.yaml`, so it heads every application chain."""
    app = [k for k, t in repo_tasks().items() if t.get("changes_repository") == "application"]
    assert app[0] == "mirror_repo"


def test_repo_modernization_keeps_its_order():
    """The App Repo modernization transformations appear in their chain order."""
    assert [i for i in repo_tasks() if i in MODERNIZATION] == MODERNIZATION


def test_repo_modernization_changes_the_application_repository():
    """Each modernization transformation joins its application repository's chain."""
    tasks = repo_tasks()
    assert [tid for tid in MODERNIZATION if tasks[tid].get("changes_repository") != "application"] == []


def test_task_catalog_loads_every_shape():
    """All three trigger kinds, both executors, both requires forms and `changes_repository`."""
    cat = TaskCatalog.model_validate(
        {
            "meta": {"version": "1.0"},
            "groups": {"g": "G"},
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
        checks=[CHECK | {"task": "a"}, *covering(tasks)],
        decisions=[
            {**DECISION, "id": "d2", "trigger": {**DECISION["trigger"], "item_id": "d2.{tla}"}, "requires": ["a"]}
        ],
        capabilities=caps,
    )
    assert problems == []


@pytest.mark.parametrize(
    ("tasks", "decisions"),
    [
        ({"a": task(scope="environment_repository")}, ()),
        (
            {"a": task()},
            [{**DECISION, "id": "d2", "trigger": {**DECISION["trigger"], "item_id": "d2.{tla}"}, "requires": ["a"]}],
        ),
        ({"a": task(reads=["infrastructure", "application"])}, ()),
    ],
    ids=["environment-repository-check-scope", "decision-requires-a-task", "reads-both-layers"],
)
def test_valid_variant_passes(tmp_path, tasks, decisions):
    """Each accepted shape, checked on its own, gives no problems."""
    assert run(tmp_path, tasks, decisions=decisions) == []


# --- no tasks.yaml ---


def test_without_tasks_yaml_no_task_id_rules_run(tmp_path):
    """Unknown ids everywhere, but no `tasks.yaml`: no problems."""
    caps = {"cap": {"retire": {"transformations": ["nope"]}, "mechanisms": {}}}
    problems = run(
        tmp_path,
        checks=[CHECK | {"task": "nope"}],
        decisions=[
            {**DECISION, "id": "d2", "trigger": {**DECISION["trigger"], "item_id": "d2.{tla}"}, "requires": ["nope"]}
        ],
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
    only(
        run(tmp_path, {"a": task()}, checks=[CHECK | {"task": ref}, *covering({"a": task()})]),
        "readiness-checks.yaml: chk.task",
        text,
    )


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
    """A check's scope matches its task's."""
    only(run(tmp_path, {"a": task(scope=scope)}, checks=[CHECK | {"task": "a"}]), "chk", "scope")


def test_task_without_a_naming_check_is_reported(tmp_path):
    """A task no check names is reported."""
    only(
        run(tmp_path, {"a": task(), "b": task()}, checks=covering({"a": task()})),
        "tasks.yaml: b",
        "no readiness check",
    )


def test_task_named_only_by_an_invalid_check_is_reported(tmp_path):
    """A malformed check names nothing, so its task is reported alongside the check."""
    problems = run(tmp_path, {"a": task()}, checks=[CHECK | {"task": "a", "scope": "region"}])
    assert len(problems) == 2 and "tasks.yaml: a" in problems[1], problems


def test_check_without_task_is_rejected(tmp_path):
    """A check must name its task."""
    only(run(tmp_path, checks=[CHECK]), "readiness-checks.yaml: chk", "task")


def test_check_with_applies_when_is_rejected(tmp_path):
    """A check's condition is its task's trigger, so `applies_when` on a check is rejected."""
    t = {"a": task(scope="environment")}
    checks = [CHECK | {"task": "a", "applies_when": {"item": "x.*"}}, *covering(t)]
    only(run(tmp_path, t, checks=checks), "readiness-checks.yaml: chk", "applies_when")


@BAD_ID
def test_bad_id_in_decision_requires(tmp_path, ref, text):
    """A decision type's `requires` names catalog tasks; decision ids are derived from `when` instead."""
    d = {**DECISION, "id": "d2", "trigger": {**DECISION["trigger"], "item_id": "d2.{tla}"}, "requires": [ref]}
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
    problems = run(
        tmp_path,
        {"a": task(requires=["d2"])},
        decisions=[
            {**DECISION, "id": "d2", "trigger": {**DECISION["trigger"], "item_id": "d2.{tla}"}, "requires": ["a"]}
        ],
    )
    assert len(problems) == 2, problems
    assert "'d2' is a decision type id" in problems[0]
    assert "requires cycle: a -> d2 -> a" in problems[1]


@pytest.mark.parametrize(
    "condition",
    [{"decided": {"item": "dec.{tla}", "field": "x"}}, {"data": "prose", "decisions": ["dec"]}],
    ids=["decided", "decisions"],
)
def test_requires_cycle_through_derived_decision_edges(tmp_path, condition):
    """`dec` and `d2` require each other only through `when`."""
    first = {**DECISION, "trigger": {**DECISION["trigger"], "when": [{"data": "prose", "decisions": ["d2"]}]}}
    second = {
        "id": "d2",
        "duration_days": 1,
        "trigger": {"for_each": "tla", "item_id": "d2.{tla}", "when": [condition]},
    }
    only(run(tmp_path, {"a": task()}, decisions=[first, second]), "requires cycle", "d2 -> dec -> d2")


@pytest.mark.parametrize(
    "entry",
    [
        None,
        [],
        {"transformations": None},
        {"transformations": "infrastructure"},
        {"transformations": ["application"]},
        {"transformations": "application", "task": "a"},
        {"transformations": "application", "when": "consumes_secret"},
    ],
    ids=["null", "non-mapping", "null-value", "wrong-value", "list-value", "extra-task", "extra-when"],
)
def test_malformed_transformations_selector(tmp_path, entry):
    """The only selector is exactly `{transformations: application}`."""
    only(run(tmp_path, {"a": task(), "b": task(requires=[entry])}), "tasks.yaml: b", "requires")


def test_selector_skips_the_static_trigger_check(tmp_path):
    """A selected task may have any trigger: one that is false is left out of the plan."""
    tasks = {
        "t": task(changes_repository="application", trigger="capability_outcome"),
        "d": task(requires=[{"transformations": "application"}]),
    }
    assert run(tmp_path, tasks) == []


def test_requires_cycle_through_a_selector(tmp_path):
    """A transformation requiring a task that selects it is a cycle."""
    tasks = {
        "t": task(changes_repository="application", requires=["d"]),
        "d": task(requires=[{"transformations": "application"}]),
    }
    only(run(tmp_path, tasks), "requires cycle", "d", "t")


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


def test_unknown_group(tmp_path):
    """A task's `group` must be a `groups` id."""
    only(run(tmp_path, {"a": task(), "b": task(group="nope")}, groups={"g": "G"}), "tasks.yaml: b.group", "nope")


def test_empty_group(tmp_path):
    """A group no task is in is reported."""
    only(run(tmp_path, {"a": task()}, groups={"g": "G", "spare": "Spare"}), "tasks.yaml: groups.spare")


@pytest.mark.parametrize("group", [None, 5, "", ["g"]], ids=["null", "int", "empty", "list"])
def test_malformed_group(tmp_path, group):
    """A task's `group` is a non-empty string."""
    only(run(tmp_path, {"a": task(), "b": task(group=group)}), "tasks.yaml: b")


@pytest.mark.parametrize(
    "groups", [5, "g", ["g"], {"g": 5}, {"g": None}], ids=["int", "string", "list", "int-title", "null-title"]
)
def test_malformed_groups(tmp_path, groups):
    """`groups` is a mapping of id to title string; when it isn't, no task is reported as in an unknown group."""
    only(run(tmp_path, {"a": task()}, groups=groups), "tasks.yaml: groups is absent")


def test_absent_groups(tmp_path):
    """A `tasks.yaml` without `groups` is a problem."""
    raw = yaml.safe_dump({"meta": {"version": "1.0"}, "tasks": {"a": task()}})
    only(run(tmp_path, raw_tasks=raw, checks=covering({"a": task()})), "tasks.yaml: groups is absent")


def test_malformed_changes_repository(tmp_path):
    """`changes_repository` is `application` or `infrastructure`."""
    only(run(tmp_path, {"a": task(changes_repository="mirror")}), "tasks.yaml: a")


@pytest.mark.parametrize("bad", [None, 5, ["a"], {"task": "a"}], ids=["null", "int", "list", "mapping"])
def test_check_with_non_string_task(tmp_path, bad):
    """A check's `task` is a string."""
    only(
        run(tmp_path, {"a": task()}, checks=[CHECK | {"task": bad}, *covering({"a": task()})]),
        "readiness-checks.yaml",
        "task",
    )


@pytest.mark.parametrize(
    "bad", ["a", None, [5], [None], {"a": 1}], ids=["scalar", "null", "int-entry", "null-entry", "mapping"]
)
@pytest.mark.parametrize("tasks", [{"a": task()}, None], ids=["with-tasks-yaml", "without-tasks-yaml"])
def test_malformed_decision_requires(tmp_path, bad, tasks):
    """A decision type's `requires` is a list of strings, checked with or without `tasks.yaml`."""
    d = {**DECISION, "id": "d2", "trigger": {**DECISION["trigger"], "item_id": "d2.{tla}"}, "requires": bad}
    only(run(tmp_path, tasks, decisions=[d]), "decisions.yaml: d2.requires")


def test_malformed_readiness_file_is_a_problem(tmp_path):
    """A `checks` that isn't a list is reported, never raised."""
    ref = tmp_path / "reference"
    run(tmp_path)
    (ref / "readiness-checks.yaml").write_text("checks: 5\n")
    problems = check_tasks(ref)
    assert problems and all(p.startswith("readiness-checks.yaml") for p in problems)


# --- reads ---


@pytest.mark.parametrize("reads", [["infrastructure", "infrastructure"], ["platform"], "application", None, {}])
def test_malformed_reads(tmp_path, reads):
    """Duplicates, an unknown layer, a scalar, null or a mapping are each one problem naming `reads`."""
    only(run(tmp_path, {"t": task(reads=reads)}), "tasks.yaml: t:", "reads")


def test_repo_every_task_states_reads():
    """Every real task states `reads`, so none reads no slices by omission."""
    assert [tid for tid, t in repo_tasks().items() if "reads" not in t] == []


# --- trigger item patterns and item_id prefixes ---


def item_decision(did="dec2", item_id="dec2.{tla}.{name}"):
    """See the name."""
    return {"id": did, "duration_days": 1, "trigger": {"for_each": "tla", "item_id": item_id}}


def trig(item):
    """See the name."""
    return task(trigger={"applies_when": {"item": item}})


@pytest.mark.parametrize("pattern", ["dec2.*", "dec2.x.*", "dec2.x.y"])
def test_trigger_item_matching_a_template_passes(tmp_path, pattern):
    """See the name."""
    assert run(tmp_path, {"a": trig(pattern)}, decisions=[item_decision()]) == []


def test_dangling_trigger_item_is_reported(tmp_path):
    """See the name."""
    only(run(tmp_path, {"a": trig("nope.*")}, decisions=[item_decision()]), "tasks.yaml: a.trigger", "nope.*")


def test_wrong_item_id_prefix_is_reported(tmp_path):
    """See the name."""
    only(run(tmp_path, decisions=[item_decision(item_id="other.{tla}")]), "decisions.yaml: dec2.item_id", "dec2.")


@pytest.mark.parametrize("trigger", [None, "x", 3, [], {}, {"applies_when": None}, {"applies_when": "x"}])
def test_malformed_trigger_does_not_crash(tmp_path, trigger):
    """See the name."""
    assert isinstance(run(tmp_path, {"a": task(trigger=trigger)}), list)


@pytest.mark.parametrize("bad", ["x", 3, None, [], {"id": 3}, {"id": "d"}, {"id": "d", "trigger": "x"}])
def test_malformed_decision_entries_do_not_crash(tmp_path, bad):
    """See the name."""
    assert isinstance(run(tmp_path, {"a": trig("dec.*")}, decisions=[bad]), list)


# --- unconditional requires: trigger rule ---


def when(**fields):
    """A task with an `applies_when` trigger on the default decision's items."""
    return task(trigger={"applies_when": {"item": "dec.*"}}, **fields)


def test_unconditional_requires_of_a_conditional_target_is_rejected(tmp_path):
    """A (always) requires B (applies_when) with no edge condition: B may have no node."""
    only(run(tmp_path, {"a": task(requires=["b"]), "b": when()}), "tasks.yaml: a.requires: b", "trigger")


def test_equal_applies_when_triggers_pass_and_unequal_ones_are_rejected(tmp_path):
    """Structural equality: key order is irrelevant, any other difference needs a `when`."""
    a = task(trigger={"applies_when": {"item": "dec.*", "x": 1, "y": 2}}, requires=["b"])
    same = task(trigger={"applies_when": {"y": 2, "x": 1, "item": "dec.*"}})
    assert run(tmp_path, {"a": a, "b": same}) == []
    other = task(trigger={"applies_when": {"item": "dec.*", "x": 1}})
    only(run(tmp_path, {"a": a, "b": other}), "a.requires: b")


def test_always_requiring_nothing_conditional_and_conditional_requiring_always_pass(tmp_path):
    """B `always` has a node whenever A does."""
    assert run(tmp_path, {"a": when(requires=["b"]), "b": task()}) == []


def test_different_trigger_kinds_are_rejected(tmp_path):
    """A `capability_outcome` target is not an `applies_when` one."""
    caps = {"cap": {"retire": {"transformations": ["a", "b"]}}}
    only(
        run(tmp_path, {"a": when(requires=["b"]), "b": task(trigger="capability_outcome")}, capabilities=caps),
        "a.requires: b",
    )


def test_capability_outcome_triggers_are_the_same_only_when_named_by_the_same_outcomes(tmp_path):
    """Both tasks listed by exactly the same capability outcomes."""
    tasks = {"a": task(trigger="capability_outcome", requires=["b"]), "b": task(trigger="capability_outcome")}
    both = {"cap": {"retire": {"transformations": ["a", "b"]}, "mechanisms": {"m": {"transformations": ["a", "b"]}}}}
    assert run(tmp_path, tasks, capabilities=both) == []
    split = {"cap": {"retire": {"transformations": ["a", "b"]}, "mechanisms": {"m": {"transformations": ["b"]}}}}
    only(run(tmp_path, tasks, capabilities=split), "a.requires: b")


def test_capability_outcome_edge_is_skipped_without_capability_transformations(tmp_path):
    """Nothing to compare, so no claim; the missing file is another rule's concern."""
    tasks = {"a": task(trigger="capability_outcome", requires=["b"]), "b": task(trigger="capability_outcome")}
    assert run(tmp_path, tasks) == []


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "x",
        3,
        [],
        {"a": 1},
        {"cap": None},
        {"cap": {"retire": "x"}},
        {"cap": {"retire": {}}},
        {"cap": {"retire": {"transformations": None}}},
        {"cap": {"retire": {"transformations": "a"}}},
        {"cap": {"retire": {"transformations": 3}}},
        {"cap": {"retire": {"transformations": [None, 3, ["a"]]}}},
    ],
)
def test_malformed_capabilities_do_not_crash_or_misreport_the_trigger_rule(tmp_path, bad):
    """Nothing comparable is left, so the edge is skipped and no trigger problem appears."""
    tasks = {"a": task(trigger="capability_outcome", requires=["b"]), "b": task(trigger="capability_outcome")}
    assert all("trigger differs" not in p for p in run(tmp_path, tasks, capabilities=bad))


@pytest.mark.parametrize("requires", [None, "b", 3, {"task": "b"}, [None], [3], [{"task": 3}], [{}], ["nope"]])
def test_malformed_requires_does_not_crash_the_trigger_rule(tmp_path, requires):
    """See the name."""
    assert isinstance(run(tmp_path, {"a": task(requires=requires), "b": when()}), list)


@pytest.mark.parametrize("trigger", [None, "x", 3, [], {}, {"applies_when": None}, {"applies_when": {"item": 3}}])
def test_malformed_trigger_does_not_crash_the_trigger_rule(tmp_path, trigger):
    """A malformed task is skipped here; its own rule reports it."""
    problems = run(tmp_path, {"a": task(requires=["b"]), "b": task(trigger=trigger)})
    assert all("requires: b: trigger differs" not in p for p in problems)


def test_the_same_edge_with_a_when_condition_passes(tmp_path):
    """See the name."""
    tasks = {"a": task(requires=[{"task": "b", "when": "consumes_secret"}]), "b": when()}
    assert run(tmp_path, tasks) == []


INVESTIGATION = {"skill": "investigation/inventory-eol.md"}


@pytest.mark.parametrize(
    ("tid", "fields", "ok"),
    [
        ("inv", {"executor": INVESTIGATION}, True),
        ("inv", {"executor": INVESTIGATION, "scope": "environment"}, False),
        ("entra_onboarding", {"executor": HUMAN, "scope": "environment"}, True),
        ("entra_onboarding", {"executor": HUMAN}, False),
        ("other", {}, False),
        ("other", {"executor": HUMAN}, False),
    ],
)
def test_extraction_performs_only_the_checks_it_can_derive(tmp_path, tid, fields, ok):
    """An investigation's evidence file or a task result answers the check; nothing else is derivable."""
    tasks = {tid: task(**fields)}
    discovery = {"performer": "extraction", "source": "x", "lookup": "y"}
    checks = [c | {"discovery": discovery} for c in covering(tasks)]
    problems = run(tmp_path, tasks, checks)
    if ok:
        assert problems == []
    else:
        only(problems, f"chk_{tid}", "extraction can't derive")


# --- duration_days ---

BAD_DURATIONS = {"absent": ..., "null": None, "string": "2", "list": [1], "true": True, "false": False}
BAD_DURATIONS |= {"zero": 0, "negative": -1, "quarter": 0.25, "uneven": 1.2, "nan": float("nan"), "inf": float("inf")}


def with_duration(entry, value):
    """`entry` with `duration_days` set to `value`, or removed for `...`."""
    rest = {k: v for k, v in entry.items() if k != "duration_days"}
    return rest if value is ... else rest | {"duration_days": value}


def other_decision(value):
    """A second decision type with `duration_days` of `value`."""
    trigger = {"for_each": "tla", "item_id": "other.{tla}"}
    return with_duration({"id": "other", "trigger": trigger}, value)


@pytest.mark.parametrize("value", BAD_DURATIONS.values(), ids=BAD_DURATIONS)
def test_bad_task_duration_is_reported(tmp_path, value):
    """A task needs a positive multiple of 0.5."""
    only(run(tmp_path, {"a": with_duration(task(), value)}), "tasks.yaml: a.duration_days")


@pytest.mark.parametrize("value", BAD_DURATIONS.values(), ids=BAD_DURATIONS)
def test_bad_decision_duration_is_reported(tmp_path, value):
    """A decision type needs one too, with or without a `tasks.yaml`."""
    only(run(tmp_path, decisions=[other_decision(value)]), "decisions.yaml: other.duration_days")


@pytest.mark.parametrize("value", [0.5, 1, 1.5, 20])
def test_good_duration_passes(tmp_path, value):
    """Whole and half days pass, in both catalogs."""
    assert run(tmp_path, {"a": task(duration_days=value)}, decisions=[other_decision(value)]) == []


def test_repo_catalogs_estimate_every_entry():
    """Every real task and decision type has a `duration_days` that the check accepts."""
    assert [p for p in check_tasks(REFERENCE) if "duration_days" in p] == []


# --- responsible ---

BAD_ROLES = {"null": None, "empty": "", "int": 5, "list": ["app_team"], "mapping": {"role": "app_team"}}


def test_good_responsible_passes(tmp_path):
    """A skill task and a decision type may name one."""
    dec = other_decision(1) | {"responsible": "app_team"}
    assert run(tmp_path, {"a": task(responsible="app_team")}, decisions=[dec]) == []


@pytest.mark.parametrize("value", BAD_ROLES.values(), ids=BAD_ROLES)
def test_malformed_task_responsible_is_reported(tmp_path, value):
    """A task's is a non-empty string."""
    only(run(tmp_path, {"a": task(responsible=value)}), "tasks.yaml: a: responsible")


@pytest.mark.parametrize("value", BAD_ROLES.values(), ids=BAD_ROLES)
def test_malformed_decision_responsible_is_reported(tmp_path, value):
    """A decision type's is one too, with or without a `tasks.yaml`."""
    only(run(tmp_path, decisions=[other_decision(1) | {"responsible": value}]), "decisions.yaml: other.responsible")


def test_responsible_on_a_human_task_is_reported(tmp_path):
    """A human task's role is already responsible."""
    only(run(tmp_path, {"a": task(executor=HUMAN, responsible="app_team")}), "tasks.yaml: a", "only for a skill task")
