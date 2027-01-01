"""Seam: `check_tasks(reference)`, the task catalog and readiness catalog rules of `rp-schema check` (ADR 0023)."""

import pytest
import yaml
from pytest import param

from rp_schema.models.catalogs import ReadinessCatalog, TaskCatalog
from rp_schema.task_check import check_tasks
from tests.conftest import REFERENCE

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


def repo_catalog():
    """The real `reference/tasks.yaml`."""
    return yaml.safe_load((REFERENCE / "tasks.yaml").read_text())


def repo_tasks():
    """The raw `tasks` mapping of the real `reference/tasks.yaml`."""
    return repo_catalog()["tasks"]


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


MODERNIZATION = [
    "mirror_repo", "java17_upgrade", "config_management", "secret_management", "authz_replacement",
    "eureka_replacement", "ldap_to_graph", "logging_update", "probes_update", "java21_upgrade",
    "dependency_upgrade", "repository_layout", "helm_values",
]  # fmt: skip


# --- task-id rules ---


BAD_ID = pytest.mark.parametrize(
    ("ref", "text"),
    [
        param("nope", "unknown task id 'nope'", id="unknown"),
        param("dec", "'dec' is a decision type id", id="decision"),
    ],
)


# --- trigger item patterns and item_id prefixes ---


def item_decision(did="dec2", item_id="dec2.{tla}.{name}"):
    """See the name."""
    return {"id": did, "duration_days": 1, "trigger": {"for_each": "tla", "item_id": item_id}}


def trig(item):
    """See the name."""
    return task(trigger={"applies_when": {"item": item}})


# --- unconditional requires: trigger rule ---


def when(**fields):
    """A task with an `applies_when` trigger on the default decision's items."""
    return task(trigger={"applies_when": {"item": "dec.*"}}, **fields)


INVESTIGATION = {"skill": "investigation/inventory-eol.md"}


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


# --- responsible ---

BAD_ROLES = {"null": None, "empty": "", "int": 5, "list": ["app_team"], "mapping": {"role": "app_team"}}


class TestRepoCatalogs:
    # --- models ---

    def test_repo_readiness_catalog_validates(self):
        """The current `reference/readiness-checks.yaml` loads unchanged."""
        ReadinessCatalog.model_validate(yaml.safe_load((REFERENCE / "readiness-checks.yaml").read_text()))

    def test_repo_task_catalog_validates(self):
        """The real `reference/tasks.yaml` loads."""
        TaskCatalog.model_validate(repo_catalog())

    def test_repo_groups_are_contiguous_and_in_groups_order(self):
        """Reading the file top to bottom meets each group once, in the order `groups` lists them.

        Three data store tasks sit where their transformation chain needs them instead.
        """
        placed_by_chain = {"data_store_pipelines", "data_store_schema", "database_engine_change"}

        runs = [t["group"] for tid, t in repo_tasks().items() if tid not in placed_by_chain]

        assert [g for i, g in enumerate(runs) if i == 0 or runs[i - 1] != g] == list(repo_catalog()["groups"])

    def test_repo_investigation_tasks_are_exactly_the_catalog_and_inventories(self):
        """One task per catalog capability and per inventory, and no other investigation task."""
        assert sorted(investigation_tasks()) == sorted(INVESTIGATIONS)

    def test_repo_investigation_task_shape(self):
        """Each investigation task is tla-scoped, always triggered, and run by its existing investigation document."""
        wrong = {}
        for tid, t in investigation_tasks().items():
            kind, _, name = tid.partition("_")
            skill = f"investigation/{kind}-{name.replace('_', '-')}.md"
            got = (t["scope"], t["trigger"], t["executor"]["skill"], (REFERENCE.parent / "skills" / skill).exists())
            if got != ("tla", "always", skill, True):
                wrong[tid] = got

        assert wrong == {}

    def test_repo_investigation_task_requires(self):
        """The repository inventory needs TLA access and every other investigation needs it.

        The ones that read the configuration inventory also need that.
        """
        wrong = {}
        for tid, t in investigation_tasks().items():
            reads_inventory = tid.removeprefix("capability_") in READS_CONFIGURATION_INVENTORY
            first = "tla_access" if tid == "inventory_repositories" else "inventory_repositories"
            expected = [first, "inventory_configuration"] if reads_inventory else [first]
            if t["requires"] != expected:
                wrong[tid] = t["requires"]

        assert wrong == {}

    def test_repo_human_task_instructions_exist(self):
        """Every human task's instructions stub exists."""
        humans = [t["executor"]["human"]["instructions"] for t in repo_tasks().values() if "human" in t["executor"]]

        assert humans and [h for h in humans if not (REFERENCE.parent / h).exists()] == []

    def test_repo_mirror_repo_heads_the_application_chain(self):
        """`mirror_repo` is the first application-changing task in `tasks.yaml`, so it heads all application chains."""
        app = [k for k, t in repo_tasks().items() if t.get("changes_repository") == "application"]

        assert app[0] == "mirror_repo"

    def test_repo_modernization_keeps_its_order(self):
        """The App Repo modernization transformations appear in their chain order."""
        assert [i for i in repo_tasks() if i in MODERNIZATION] == MODERNIZATION

    def test_repo_modernization_changes_the_application_repository(self):
        """Each modernization transformation joins its application repository's chain."""
        tasks = repo_tasks()

        assert [tid for tid in MODERNIZATION if tasks[tid].get("changes_repository") != "application"] == []


class TestLoadTaskCatalog:
    def test_task_catalog_loads_every_shape(self):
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


class TestTaskIds:
    def test_repo_reference_passes(self):
        """The real `reference/` has no task problems."""
        assert check_tasks(REFERENCE) == []

    def test_good_catalog_passes(self, tmp_path):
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
            param({"a": task(scope="environment_repository")}, (), id="environment-repository-check-scope"),
            param(
                {"a": task()},
                [
                    {
                        **DECISION,
                        "id": "d2",
                        "trigger": {**DECISION["trigger"], "item_id": "d2.{tla}"},
                        "requires": ["a"],
                    }
                ],
                id="decision-requires-a-task",
            ),
            param({"a": task(reads=["infrastructure", "application"])}, (), id="reads-both-layers"),
        ],
    )
    def test_valid_variant_passes(self, tmp_path, tasks, decisions):
        """Each accepted shape, checked on its own, gives no problems."""
        assert run(tmp_path, tasks, decisions=decisions) == []

    # --- no tasks.yaml ---

    def test_without_tasks_yaml_no_task_id_rules_run(self, tmp_path):
        """Unknown ids everywhere, but no `tasks.yaml`: no problems."""
        caps = {"cap": {"retire": {"transformations": ["nope"]}, "mechanisms": {}}}

        problems = run(
            tmp_path,
            checks=[CHECK | {"task": "nope"}],
            decisions=[
                {
                    **DECISION,
                    "id": "d2",
                    "trigger": {**DECISION["trigger"], "item_id": "d2.{tla}"},
                    "requires": ["nope"],
                }
            ],
            capabilities=caps,
        )

        assert problems == []

    def test_without_tasks_yaml_readiness_model_still_validates(self, tmp_path):
        """A malformed check is reported even without `tasks.yaml`."""
        only(run(tmp_path, checks=[CHECK | {"task": 5}]), "readiness-checks.yaml", "task")

    @BAD_ID
    @pytest.mark.parametrize("conditional", [param(False, id="plain"), param(True, id="conditional")])
    def test_bad_id_in_task_requires(self, tmp_path, ref, text, conditional):
        """A task's `requires`, plain or conditional, names only catalog tasks."""
        entry = {"task": ref, "when": "consumes_secret"} if conditional else ref
        only(run(tmp_path, {"a": task(requires=[entry])}), "tasks.yaml: a.requires", text)

    @BAD_ID
    def test_bad_id_as_check_task(self, tmp_path, ref, text):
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
            param({"retire": {"transformations": ["REF"]}, "mechanisms": {}}, "cap.retire", id="retire"),
            param(
                {"retire": {"transformations": []}, "mechanisms": {"m": {"transformations": ["REF"]}}},
                "cap.mechanisms.m",
                id="mechanism",
            ),
        ],
    )
    def test_bad_id_as_transformation(self, tmp_path, ref, text, cap, path):
        """Capability `retire` and `mechanisms.*` transformations name catalog tasks."""
        cap = yaml.safe_load(yaml.safe_dump(cap).replace("REF", ref))
        only(run(tmp_path, {"a": task()}, capabilities={"cap": cap}), f"capabilities.yaml: {path}", text)

    @pytest.mark.parametrize(
        "caps",
        [
            param(5, id="scalar"),
            param(None, id="null"),
            param(["cap"], id="list"),
            param({"cap": 5}, id="scalar-capability"),
            param({"cap": {"retire": None, "mechanisms": 5}}, id="null-retire"),
            param({"cap": {"mechanisms": {"m": None}}}, id="null-mechanism"),
        ],
    )
    def test_malformed_capabilities_are_skipped_not_raised(self, tmp_path, caps):
        """Malformed capability shapes give no task-id problems; `check_capabilities` reports the shape."""
        assert run(tmp_path, {"a": task()}, capabilities=caps) == []

    def test_unknown_edge_condition(self, tmp_path):
        """`when` is a closed set."""
        only(
            run(tmp_path, {"a": task(), "b": task(requires=[{"task": "a", "when": "sometimes"}])}),
            "tasks.yaml: b",
            "when",
        )

    def test_task_id_that_is_a_decision_type_id(self, tmp_path):
        """A task id may not collide with a decision type id."""
        only(run(tmp_path, {"dec": task()}), "tasks.yaml: dec", "is also a decision type id")

    @pytest.mark.parametrize(
        "scope", [param("tla", id="tla"), param("environment_repository", id="environment-repository")]
    )
    def test_check_scope_differs_from_its_task(self, tmp_path, scope):
        """A check's scope matches its task's."""
        only(run(tmp_path, {"a": task(scope=scope)}, checks=[CHECK | {"task": "a"}]), "chk", "scope")

    def test_task_without_a_naming_check_is_reported(self, tmp_path):
        """A task no check names is reported."""
        only(
            run(tmp_path, {"a": task(), "b": task()}, checks=covering({"a": task()})),
            "tasks.yaml: b",
            "no readiness check",
        )

    def test_task_named_only_by_an_invalid_check_is_reported(self, tmp_path):
        """A malformed check names nothing, so its task is reported alongside the check."""
        problems = run(tmp_path, {"a": task()}, checks=[CHECK | {"task": "a", "scope": "region"}])

        assert len(problems) == 2 and "tasks.yaml: a" in problems[1], problems

    def test_check_without_task_is_rejected(self, tmp_path):
        """A check must name its task."""
        only(run(tmp_path, checks=[CHECK]), "readiness-checks.yaml: chk", "task")

    def test_check_with_applies_when_is_rejected(self, tmp_path):
        """A check's condition is its task's trigger, so `applies_when` on a check is rejected."""
        t = {"a": task(scope="environment")}
        checks = [CHECK | {"task": "a", "applies_when": {"item": "x.*"}}, *covering(t)]
        only(run(tmp_path, t, checks=checks), "readiness-checks.yaml: chk", "applies_when")

    @BAD_ID
    def test_bad_id_in_decision_requires(self, tmp_path, ref, text):
        """A decision type's `requires` names catalog tasks; decision ids are derived from `when` instead."""
        d = {**DECISION, "id": "d2", "trigger": {**DECISION["trigger"], "item_id": "d2.{tla}"}, "requires": [ref]}
        only(run(tmp_path, {"a": task()}, decisions=[d]), "decisions.yaml: d2.requires", text)


class TestCycles:
    def test_requires_cycle_names_every_task(self, tmp_path):
        """A cycle across three tasks names all three."""
        tasks = {
            "a": task(requires=["b"]),
            "b": task(requires=[{"task": "c", "when": "consumes_secret"}]),
            "c": task(requires=["a"]),
        }
        only(run(tmp_path, tasks), "requires cycle", "a -> b -> c -> a")

    def test_requires_cycle_through_a_decision_type(self, tmp_path):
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
        [
            param({"decided": {"item": "dec.{tla}", "field": "x"}}, id="decided"),
            param({"data": "prose", "decisions": ["dec"]}, id="decisions"),
        ],
    )
    def test_requires_cycle_through_derived_decision_edges(self, tmp_path, condition):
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
            param(None, id="null"),
            param([], id="non-mapping"),
            param({"transformations": None}, id="null-value"),
            param({"transformations": "infrastructure"}, id="wrong-value"),
            param({"transformations": ["application"]}, id="list-value"),
            param({"transformations": "application", "task": "a"}, id="extra-task"),
            param({"transformations": "application", "when": "consumes_secret"}, id="extra-when"),
        ],
    )
    def test_malformed_transformations_selector(self, tmp_path, entry):
        """The only selector is exactly `{transformations: application}`."""
        only(run(tmp_path, {"a": task(), "b": task(requires=[entry])}), "tasks.yaml: b", "requires")

    def test_selector_skips_the_static_trigger_check(self, tmp_path):
        """A selected task may have any trigger: one that is false is left out of the plan."""
        tasks = {
            "t": task(changes_repository="application", trigger="capability_outcome"),
            "d": task(requires=[{"transformations": "application"}]),
        }

        assert run(tmp_path, tasks) == []

    def test_requires_cycle_through_a_selector(self, tmp_path):
        """A transformation requiring a task that selects it is a cycle."""
        tasks = {
            "t": task(changes_repository="application", requires=["d"]),
            "d": task(requires=[{"transformations": "application"}]),
        }
        only(run(tmp_path, tasks), "requires cycle", "d", "t")


class TestMalformedCatalogs:
    # --- malformed input ---

    @pytest.mark.parametrize(
        "raw",
        [
            param("", id="empty"),
            param("tasks: 5\n", id="scalar-tasks"),
            param("tasks: [a]\n", id="list-tasks"),
            param("{meta: {version: '1.0'}}\n", id="missing-tasks"),
            param(": : :\n", id="unparseable"),
        ],
    )
    def test_malformed_tasks_file(self, tmp_path, raw):
        """A missing, scalar or non-mapping `tasks`, or a file that won't parse, is a problem."""
        problems = run(tmp_path, raw_tasks=raw)

        assert problems and all(p.startswith("tasks.yaml") for p in problems), problems

    @pytest.mark.parametrize(
        "bad", [param(None, id="null"), param(5, id="int"), param("x", id="string"), param(["scope"], id="list")]
    )
    def test_malformed_task(self, tmp_path, bad):
        """A null, scalar or non-mapping task is a problem, not an error."""
        only(run(tmp_path, {"a": bad}), "tasks.yaml: a")

    @pytest.mark.parametrize(
        "requires",
        [
            param("a", id="string"),
            param(5, id="int"),
            param([5], id="int-entry"),
            param([["a"]], id="list-entry"),
            param([{"task": "a"}], id="no-when"),
            param([{"when": "consumes_secret"}], id="no-task"),
        ],
    )
    def test_malformed_requires(self, tmp_path, requires):
        """`requires` is a list of task ids or `{task, when}` mappings."""
        only(run(tmp_path, {"a": task(), "b": task(requires=requires)}), "tasks.yaml: b")

    @pytest.mark.parametrize(
        "executor",
        [
            param(SKILL | HUMAN, id="both"),
            param({}, id="neither"),
            param(None, id="null"),
            param({"human": {"role": "x", "instructions": ""}}, id="empty-instructions"),
        ],
    )
    def test_malformed_executor(self, tmp_path, executor):
        """Exactly one of `skill` and `human`; `instructions` non-empty."""
        only(run(tmp_path, {"a": task(executor=executor)}), "tasks.yaml: a")

    @pytest.mark.parametrize(
        "trigger",
        [
            param("difference", id="old-name"),
            param(5, id="int"),
            param(None, id="null"),
            param(["always"], id="list"),
            param({"applies_when": "x"}, id="scalar-applies-when"),
            param({"applies_when": {}}, id="no-item"),
            param({"other": {}}, id="wrong-key"),
        ],
    )
    def test_malformed_trigger(self, tmp_path, trigger):
        """`always`, `capability_outcome` or an `applies_when` mapping with an item; nothing else."""
        only(run(tmp_path, {"a": task(trigger=trigger)}), "tasks.yaml: a")

    def test_unknown_group(self, tmp_path):
        """A task's `group` must be a `groups` id."""
        only(run(tmp_path, {"a": task(), "b": task(group="nope")}, groups={"g": "G"}), "tasks.yaml: b.group", "nope")

    def test_empty_group(self, tmp_path):
        """A group no task is in is reported."""
        only(run(tmp_path, {"a": task()}, groups={"g": "G", "spare": "Spare"}), "tasks.yaml: groups.spare")

    @pytest.mark.parametrize(
        "group", [param(None, id="null"), param(5, id="int"), param("", id="empty"), param(["g"], id="list")]
    )
    def test_malformed_group(self, tmp_path, group):
        """A task's `group` is a non-empty string."""
        only(run(tmp_path, {"a": task(), "b": task(group=group)}), "tasks.yaml: b")

    @pytest.mark.parametrize(
        "groups",
        [
            param(5, id="int"),
            param("g", id="string"),
            param(["g"], id="list"),
            param({"g": 5}, id="int-title"),
            param({"g": None}, id="null-title"),
        ],
    )
    def test_malformed_groups(self, tmp_path, groups):
        """`groups` is a mapping of id to title string; when it isn't, no task is reported as in an unknown group."""
        only(run(tmp_path, {"a": task()}, groups=groups), "tasks.yaml: groups is absent")

    def test_absent_groups(self, tmp_path):
        """A `tasks.yaml` without `groups` is a problem."""
        raw = yaml.safe_dump({"meta": {"version": "1.0"}, "tasks": {"a": task()}})
        only(run(tmp_path, raw_tasks=raw, checks=covering({"a": task()})), "tasks.yaml: groups is absent")

    def test_malformed_changes_repository(self, tmp_path):
        """`changes_repository` is `application` or `infrastructure`."""
        only(run(tmp_path, {"a": task(changes_repository="mirror")}), "tasks.yaml: a")

    @pytest.mark.parametrize(
        "bad",
        [param(None, id="null"), param(5, id="int"), param(["a"], id="list"), param({"task": "a"}, id="mapping")],
    )
    def test_check_with_non_string_task(self, tmp_path, bad):
        """A check's `task` is a string."""
        only(
            run(tmp_path, {"a": task()}, checks=[CHECK | {"task": bad}, *covering({"a": task()})]),
            "readiness-checks.yaml",
            "task",
        )

    @pytest.mark.parametrize(
        "bad",
        [
            param("a", id="scalar"),
            param(None, id="null"),
            param([5], id="int-entry"),
            param([None], id="null-entry"),
            param({"a": 1}, id="mapping"),
        ],
    )
    @pytest.mark.parametrize(
        "tasks", [param({"a": task()}, id="with-tasks-yaml"), param(None, id="without-tasks-yaml")]
    )
    def test_malformed_decision_requires(self, tmp_path, bad, tasks):
        """A decision type's `requires` is a list of strings, checked with or without `tasks.yaml`."""
        d = {**DECISION, "id": "d2", "trigger": {**DECISION["trigger"], "item_id": "d2.{tla}"}, "requires": bad}
        only(run(tmp_path, tasks, decisions=[d]), "decisions.yaml: d2.requires")

    @pytest.mark.parametrize("bad", ["done", "", True, 1, ["not_started"], {"status": "not_started"}])
    def test_malformed_missing_finding_is_a_problem(self, tmp_path, bad):
        """The mark's only value is `not_started`; anything else is reported, never raised."""
        only(run(tmp_path, checks=[CHECK | {"missing_finding": bad}]), "readiness-checks.yaml", "missing_finding")

    @pytest.mark.parametrize("bad", ["done", "", True, 1, ["not_needed"], {"status": "not_needed"}])
    def test_malformed_first_environment_is_a_problem(self, tmp_path, bad):
        """Its only value is `not_needed`; anything else is reported, never raised."""
        only(run(tmp_path, checks=[CHECK | {"first_environment": bad}]), "readiness-checks.yaml", "first_environment")

    def test_first_environment_needs_an_environment_scope(self, tmp_path):
        """A check without environments has no first one."""
        check = CHECK | {"scope": "tla", "first_environment": "not_needed", "task": "a"}

        only(run(tmp_path, {"a": task()}, checks=[check]), "chk", "first_environment", "scope")

    @pytest.mark.parametrize(
        "entry",
        [
            param({"previous_environment": "b"}, id="not-a-list"),
            param({"previous_environment": []}, id="empty"),
            param({"previous_environment": [5]}, id="not-strings"),
            param({"previous_environment": None}, id="null"),
            param({"previous_environment": ["b"], "when": "x"}, id="extra-key"),
        ],
    )
    def test_malformed_previous_environment_is_a_problem(self, tmp_path, entry):
        """Reported, never raised."""
        tasks = {"a": task(scope="environment", requires=[entry]), "b": task(scope="environment")}

        assert any("requires" in p for p in run(tmp_path, tasks))

    @pytest.mark.parametrize(
        ("scope", "required", "text"),
        [
            param("environment", "ghost", "unknown task id 'ghost'", id="unknown-id"),
            param("environment", "c", "c has no environment", id="required-without-environment"),
            param("tla", "b", "a has no environment", id="requiring-without-environment"),
        ],
    )
    def test_previous_environment_names_tasks_with_environments(self, tmp_path, scope, required, text):
        """Both ends need environments."""
        tasks = {
            "a": task(scope=scope, requires=[{"previous_environment": [required]}]),
            "b": task(scope="environment"),
            "c": task(),
        }

        only(run(tmp_path, tasks), "tasks.yaml: a.requires", text)

    def test_previous_environment_is_no_requires_cycle(self, tmp_path):
        """The validation requires the deployment, one environment earlier than the deployment requires it."""
        tasks = {
            "a": task(scope="environment", requires=[{"previous_environment": ["b"]}]),
            "b": task(scope="environment", requires=["a"]),
        }

        assert run(tmp_path, tasks) == []

    def test_malformed_readiness_file_is_a_problem(self, tmp_path):
        """A `checks` that isn't a list is reported, never raised."""
        ref = tmp_path / "reference"
        run(tmp_path)
        (ref / "readiness-checks.yaml").write_text("checks: 5\n")

        problems = check_tasks(ref)

        assert problems and all(p.startswith("readiness-checks.yaml") for p in problems)


class TestReads:
    # --- reads ---

    @pytest.mark.parametrize(
        "reads",
        [
            param(["infrastructure", "infrastructure"], id="duplicate"),
            param(["platform"], id="unknown-layer"),
            param("application", id="string"),
            param(None, id="null"),
            param({}, id="mapping"),
        ],
    )
    def test_malformed_reads(self, tmp_path, reads):
        """Duplicates, an unknown layer, a scalar, null or a mapping are each one problem naming `reads`."""
        only(run(tmp_path, {"t": task(reads=reads)}), "tasks.yaml: t:", "reads")

    def test_repo_every_task_states_reads(self):
        """Every real task states `reads`, so none reads no slices by omission."""
        assert [tid for tid, t in repo_tasks().items() if "reads" not in t] == []


class TestDecisionTriggers:
    @pytest.mark.parametrize(
        "pattern",
        [param("dec2.*", id="type-wildcard"), param("dec2.x.*", id="nested-wildcard"), param("dec2.x.y", id="exact")],
    )
    def test_trigger_item_matching_a_template_passes(self, tmp_path, pattern):
        """See the name."""
        assert run(tmp_path, {"a": trig(pattern)}, decisions=[item_decision()]) == []

    def test_dangling_trigger_item_is_reported(self, tmp_path):
        """See the name."""
        only(run(tmp_path, {"a": trig("nope.*")}, decisions=[item_decision()]), "tasks.yaml: a.trigger", "nope.*")

    def test_wrong_item_id_prefix_is_reported(self, tmp_path):
        """See the name."""
        only(run(tmp_path, decisions=[item_decision(item_id="other.{tla}")]), "decisions.yaml: dec2.item_id", "dec2.")

    @pytest.mark.parametrize(
        "trigger",
        [
            param(None, id="null"),
            param("x", id="string"),
            param(3, id="number"),
            param([], id="list"),
            param({}, id="empty-mapping"),
            param({"applies_when": None}, id="applies-when-null"),
            param({"applies_when": "x"}, id="applies-when-string"),
        ],
    )
    def test_malformed_trigger_does_not_crash(self, tmp_path, trigger):
        """See the name."""
        assert isinstance(run(tmp_path, {"a": task(trigger=trigger)}), list)

    @pytest.mark.parametrize(
        "bad",
        [
            param("x", id="string"),
            param(3, id="number"),
            param(None, id="null"),
            param([], id="list"),
            param({"id": 3}, id="numeric-id"),
            param({"id": "d"}, id="id-only"),
            param({"id": "d", "trigger": "x"}, id="trigger-string"),
        ],
    )
    def test_malformed_decision_entries_do_not_crash(self, tmp_path, bad):
        """See the name."""
        assert isinstance(run(tmp_path, {"a": trig("dec.*")}, decisions=[bad]), list)


class TestConditionalRequires:
    def test_unconditional_requires_of_a_conditional_target_is_rejected(self, tmp_path):
        """A (always) requires B (applies_when) with no edge condition: B may have no node."""
        only(run(tmp_path, {"a": task(requires=["b"]), "b": when()}), "tasks.yaml: a.requires: b", "trigger")

    def test_equal_applies_when_triggers_pass_and_unequal_ones_are_rejected(self, tmp_path):
        """Structural equality: key order is irrelevant, any other difference needs a `when`."""
        a = task(trigger={"applies_when": {"item": "dec.*", "x": 1, "y": 2}}, requires=["b"])
        same = task(trigger={"applies_when": {"y": 2, "x": 1, "item": "dec.*"}})

        assert run(tmp_path, {"a": a, "b": same}) == []

        other = task(trigger={"applies_when": {"item": "dec.*", "x": 1}})
        only(run(tmp_path, {"a": a, "b": other}), "a.requires: b")

    def test_always_requiring_nothing_conditional_and_conditional_requiring_always_pass(self, tmp_path):
        """B `always` has a node whenever A does."""
        assert run(tmp_path, {"a": when(requires=["b"]), "b": task()}) == []

    def test_different_trigger_kinds_are_rejected(self, tmp_path):
        """A `capability_outcome` target is not an `applies_when` one."""
        caps = {"cap": {"retire": {"transformations": ["a", "b"]}}}
        only(
            run(tmp_path, {"a": when(requires=["b"]), "b": task(trigger="capability_outcome")}, capabilities=caps),
            "a.requires: b",
        )

    def test_capability_outcome_triggers_are_the_same_only_when_named_by_the_same_outcomes(self, tmp_path):
        """Both tasks listed by exactly the same capability outcomes."""
        tasks = {"a": task(trigger="capability_outcome", requires=["b"]), "b": task(trigger="capability_outcome")}
        both = {
            "cap": {"retire": {"transformations": ["a", "b"]}, "mechanisms": {"m": {"transformations": ["a", "b"]}}}
        }

        assert run(tmp_path, tasks, capabilities=both) == []

        split = {"cap": {"retire": {"transformations": ["a", "b"]}, "mechanisms": {"m": {"transformations": ["b"]}}}}
        only(run(tmp_path, tasks, capabilities=split), "a.requires: b")

    def test_capability_outcome_edge_is_skipped_without_capability_transformations(self, tmp_path):
        """Nothing to compare, so no claim; the missing file is another rule's concern."""
        tasks = {"a": task(trigger="capability_outcome", requires=["b"]), "b": task(trigger="capability_outcome")}

        assert run(tmp_path, tasks) == []

    @pytest.mark.parametrize(
        "bad",
        [
            param(None, id="null"),
            param("x", id="string"),
            param(3, id="number"),
            param([], id="list"),
            param({"a": 1}, id="unknown-keys"),
            param({"cap": None}, id="capability-null"),
            param({"cap": {"retire": "x"}}, id="retire-string"),
            param({"cap": {"retire": {}}}, id="retire-empty"),
            param({"cap": {"retire": {"transformations": None}}}, id="transformations-null"),
            param({"cap": {"retire": {"transformations": "a"}}}, id="transformations-string"),
            param({"cap": {"retire": {"transformations": 3}}}, id="transformations-number"),
            param({"cap": {"retire": {"transformations": [None, 3, ["a"]]}}}, id="transformations-mixed"),
        ],
    )
    def test_malformed_capabilities_do_not_crash_or_misreport_the_trigger_rule(self, tmp_path, bad):
        """Nothing comparable is left, so the edge is skipped and no trigger problem appears."""
        tasks = {"a": task(trigger="capability_outcome", requires=["b"]), "b": task(trigger="capability_outcome")}

        assert all("trigger differs" not in p for p in run(tmp_path, tasks, capabilities=bad))

    @pytest.mark.parametrize(
        "requires",
        [
            param(None, id="null"),
            param("b", id="string"),
            param(3, id="number"),
            param({"task": "b"}, id="mapping"),
            param([None], id="list-of-null"),
            param([3], id="list-of-number"),
            param([{"task": 3}], id="numeric-task"),
            param([{}], id="empty-entry"),
            param(["nope"], id="unknown-task"),
        ],
    )
    def test_malformed_requires_does_not_crash_the_trigger_rule(self, tmp_path, requires):
        """See the name."""
        assert isinstance(run(tmp_path, {"a": task(requires=requires), "b": when()}), list)

    @pytest.mark.parametrize(
        "trigger",
        [
            param(None, id="null"),
            param("x", id="string"),
            param(3, id="number"),
            param([], id="list"),
            param({}, id="empty-mapping"),
            param({"applies_when": None}, id="applies-when-null"),
            param({"applies_when": {"item": 3}}, id="numeric-item"),
        ],
    )
    def test_malformed_trigger_does_not_crash_the_trigger_rule(self, tmp_path, trigger):
        """A malformed task is skipped here; its own rule reports it."""
        problems = run(tmp_path, {"a": task(requires=["b"]), "b": task(trigger=trigger)})

        assert all("requires: b: trigger differs" not in p for p in problems)

    def test_the_same_edge_with_a_when_condition_passes(self, tmp_path):
        """See the name."""
        tasks = {"a": task(requires=[{"task": "b", "when": "consumes_secret"}]), "b": when()}

        assert run(tmp_path, tasks) == []


class TestExtraction:
    @pytest.mark.parametrize(
        ("tid", "fields", "ok"),
        [
            param("inv", {"executor": INVESTIGATION}, True, id="investigation"),
            param("inv", {"executor": INVESTIGATION, "scope": "environment"}, False, id="investigation-wrong-scope"),
            param("entra_onboarding", {"executor": HUMAN, "scope": "environment"}, True, id="human-evidence-task"),
            param("entra_onboarding", {"executor": HUMAN}, False, id="human-wrong-scope"),
            param("other", {}, False, id="other-default"),
            param("other", {"executor": HUMAN}, False, id="other-human"),
        ],
    )
    def test_extraction_performs_only_the_checks_it_can_derive(self, tmp_path, tid, fields, ok):
        """An investigation's evidence file or a task result answers the check; nothing else is derivable."""
        tasks = {tid: task(**fields)}
        discovery = {"performer": "extraction", "source": "x", "lookup": "y"}
        checks = [c | {"discovery": discovery} for c in covering(tasks)]
        problems = run(tmp_path, tasks, checks)
        if ok:
            assert problems == []
        else:
            only(problems, f"chk_{tid}", "extraction can't derive")


class TestDurations:
    @pytest.mark.parametrize("value", [param(v, id=k) for k, v in BAD_DURATIONS.items()])
    def test_bad_task_duration_is_reported(self, tmp_path, value):
        """A task needs a positive multiple of 0.5."""
        only(run(tmp_path, {"a": with_duration(task(), value)}), "tasks.yaml: a.duration_days")

    @pytest.mark.parametrize("value", [param(v, id=k) for k, v in BAD_DURATIONS.items()])
    def test_bad_decision_duration_is_reported(self, tmp_path, value):
        """A decision type needs one too, with or without a `tasks.yaml`."""
        only(run(tmp_path, decisions=[other_decision(value)]), "decisions.yaml: other.duration_days")

    @pytest.mark.parametrize(
        "value",
        [
            param(0.5, id="half-day"),
            param(1, id="one-day"),
            param(1.5, id="day-and-a-half"),
            param(20, id="twenty-days"),
        ],
    )
    def test_good_duration_passes(self, tmp_path, value):
        """Whole and half days pass, in both catalogs."""
        assert run(tmp_path, {"a": task(duration_days=value)}, decisions=[other_decision(value)]) == []

    def test_repo_catalogs_estimate_every_entry(self):
        """Every real task and decision type has a `duration_days` that the check accepts."""
        assert [p for p in check_tasks(REFERENCE) if "duration_days" in p] == []


class TestResponsible:
    def test_good_responsible_passes(self, tmp_path):
        """A skill task and a decision type may name one."""
        dec = other_decision(1) | {"responsible": "app_team"}

        assert run(tmp_path, {"a": task(responsible="app_team")}, decisions=[dec]) == []

    @pytest.mark.parametrize("value", [param(v, id=k) for k, v in BAD_ROLES.items()])
    def test_malformed_task_responsible_is_reported(self, tmp_path, value):
        """A task's is a non-empty string."""
        only(run(tmp_path, {"a": task(responsible=value)}), "tasks.yaml: a: responsible")

    @pytest.mark.parametrize("value", [param(v, id=k) for k, v in BAD_ROLES.items()])
    def test_malformed_decision_responsible_is_reported(self, tmp_path, value):
        """A decision type's is one too, with or without a `tasks.yaml`."""
        only(
            run(tmp_path, decisions=[other_decision(1) | {"responsible": value}]), "decisions.yaml: other.responsible"
        )

    def test_responsible_on_a_human_task_is_reported(self, tmp_path):
        """A human task's role is already responsible."""
        only(
            run(tmp_path, {"a": task(executor=HUMAN, responsible="app_team")}),
            "tasks.yaml: a",
            "only for a skill task",
        )
