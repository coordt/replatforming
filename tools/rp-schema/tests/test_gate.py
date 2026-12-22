# ruff: file-ignore[undocumented-public-function]
"""Seams: `rp-schema gate`, `run_checks`/`check_bindings`, `decision_status` with catalog checks.

Issue #184, docs/data-phase-gate.md. Every check and parser has a malformed-input case.
"""

from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

from rp_schema import checks as checks_module
from rp_schema import gate as gate_module
from rp_schema.checks import CHECKS, check_bindings, run_checks
from rp_schema.cli import cli
from rp_schema.gate import detail_problem, evidence_problems, readiness_problems, unsettled_paths
from rp_schema.gate import gate as gate_report
from rp_schema.models import DecisionFile
from rp_schema.models.catalogs import ReadinessCheck
from rp_schema.models.readiness import CheckResult
from rp_schema.planner import decision_status, load_catalogs

from .test_target_state_agent import PLATFORM, answered, tla_repo

REFERENCE = Path(__file__).parents[3] / "reference"
CATALOG = load_catalogs(REFERENCE)
PROFILE = {"instances": 1, "cpu": "1", "memory": "1Gi"}
MALFORMED = [None, 5, "x", [1], {"autoscaling": 5}, {"autoscaling": {"min": "a", "max": None}}, {"by_region": [1]}]


# --- catalog checks ---


def test_every_catalog_check_has_an_id():
    """Each of the catalog's checks has a unique id, and every function has a catalog entry."""
    assert check_bindings(CATALOG.decision_types) == []


def test_bindings_report_a_missing_duplicate_and_orphan_id():
    catalog = {
        "a": {"checks": [{"id": "x", "check": "p"}, {"id": "x", "check": "p"}, {"check": "p"}, "prose", 5]},
        "b": {"checks": 5},
        "c": 5,
    }
    problems = check_bindings(catalog)
    assert "a.checks[1]: duplicate id 'x'" in problems[0]
    assert [p for p in problems if "needs an `id`" in p] == [
        "decisions.yaml: a.checks[2]: needs an `id`",
        "decisions.yaml: a.checks[3]: needs an `id`",
        "decisions.yaml: a.checks[4]: needs an `id`",
    ]
    assert any("runtime_profile_regions: no check with this id" in p for p in problems)


def test_a_catalog_check_with_no_function_is_unimplemented_not_failed():
    failures, unimplemented = run_checks({"checks": [{"id": "nope", "check": "p"}]}, {}, {})
    assert (failures, unimplemented) == ([], ["nope"])


@pytest.mark.parametrize(
    ("dtype", "failure"),
    [
        ({"checks": "prose"}, "checks is not a list"),
        ({"checks": ["prose"]}, "checks[0]: no id"),
        ({"checks": [{"check": "p"}]}, "checks[0]: no id"),
        ({"checks": [{"id": 5}]}, "checks[0]: no id"),
    ],
)
def test_malformed_checks_entry_is_a_failure(dtype, failure):
    assert run_checks(dtype, {}, {})[0] == [failure]


def test_a_check_that_raises_is_a_failure(monkeypatch):
    monkeypatch.setitem(CHECKS, "boom", lambda items, target: 1 / 0)
    assert run_checks({"checks": [{"id": "boom"}]}, {}, {}) == (["boom: raised ZeroDivisionError"], [])


@pytest.mark.parametrize("malformed", MALFORMED)
@pytest.mark.parametrize("target", [{}, {"regions": None}, {"regions": "eastus"}, {"regions": ["eastus"]}])
def test_runtime_profile_checks_tolerate_malformed_items(malformed, target):
    dtype = CATALOG.decision_types["runtime_profile"]
    assert run_checks(dtype, {"runtime_profile.DEV.r": malformed}, target)[0] == []


def test_runtime_profile_checks_find_violations():
    dtype = CATALOG.decision_types["runtime_profile"]
    items = {
        "runtime_profile.DEV.r": {"autoscaling": {"min": 3, "max": 2}, "by_region": {"eastus": {}, "mars": {}}},
        "runtime_profile.UAT.r": {"autoscaling": {"min": 2, "max": 2}},
    }
    failures, _ = run_checks(dtype, items, {"regions": ["eastus"]})
    assert failures == [
        "runtime_profile_autoscaling_order: runtime_profile.DEV.r: autoscaling.min 3 is greater than max 2",
        "runtime_profile_regions: runtime_profile.DEV.r: by_region key 'mars' is not in target_state.regions",
    ]


def profile_decision(**fields):
    return DecisionFile.model_validate(answered(**{"runtime_profile.DEV.r": PROFILE | fields}))


def test_a_failing_catalog_check_makes_the_decision_proposed():
    """The planner and the gate share `decision_status`, so a failing check holds back `made` in both."""
    dtype = CATALOG.decision_types["runtime_profile"]
    bad = profile_decision(autoscaling={"min": 3, "max": 2})
    good = profile_decision(autoscaling={"min": 1, "max": 2})
    assert decision_status("runtime_profile", bad, dtype)[0] == "proposed"
    assert decision_status("runtime_profile", good, dtype)[0] == "made"


# --- stages ---


@pytest.mark.parametrize(
    ("rule", "value", "bad"),
    [
        ("string", "x", False),
        ("string", 5, True),
        ("list of strings", ["a"], False),
        ("list of strings", "a", True),
        ("list of strings", [1], True),
        (["ckp", "aca"], "ckp", False),
        (["ckp", "aca"], "gke", True),
        ("list of [a, b]", ["a"], False),
        ("list of [a, b]", ["c"], True),
        ("list of [a, b]", None, True),
        ("something else", object(), False),
        (None, 5, False),
    ],
)
def test_detail_values_follow_the_catalog(rule, value, bad):
    assert detail_problem(rule, value) is bad


def readiness_check(**detail):
    return ReadinessCheck(
        id="c",
        question="?",
        scope="tla",
        task="t",
        discovery={"performer": "agent", "source": "s", "lookup": "l"},
        detail=detail or None,
    )


def test_readiness_problems():
    check = readiness_check(strategy=["greenfield", "brownfield"])
    ok = CheckResult.model_validate({"status": "done", "detail": {"strategy": "brownfield"}})
    assert readiness_problems(check, ok, "") == []
    assert readiness_problems(check, None, " [DEV]") == ["c [DEV]: no result, or one that is not a mapping"]
    unknown = CheckResult.model_validate({"status": "unknown"})
    assert readiness_problems(check, unknown, "") == ["c: status is unknown"]
    wrong = CheckResult.model_validate({"status": "done", "detail": {"strategy": "x", "other": 1}})
    assert readiness_problems(check, wrong, "") == [
        "c: detail.other is not allowed",
        "c: detail.strategy breaks ['greenfield', 'brownfield']",
    ]
    requested = CheckResult.model_validate({"status": "requested"})
    assert readiness_problems(check, requested, "") == []  # `requested` passes


@pytest.mark.parametrize(
    ("value", "paths"),
    [
        (
            {"a": ["", {"b": "unknown"}], "c": "pending_decision", "d": "pending_task_result", "e": "ok"},
            ["a[0]", "a[1].b", "c"],
        ),
        (None, ["$"]),
        ([], []),
        (5, []),
    ],
)
def test_unsettled_paths(value, paths):
    """`pending_task_result` is allowed in a layer and in Discovery complete."""
    assert unsettled_paths(value) == paths


CAPS = ["resilience"]


def evidence(tmp_path, text):
    (tmp_path / "evidence").mkdir(exist_ok=True)
    (tmp_path / "evidence" / "capability-resilience.md").write_text(text)
    return evidence_problems(tmp_path, CAPS)


def block(body):
    return f"report\n\n```yaml\n{body}\n```\n"


def test_capability_evidence_passes_when_known(tmp_path):
    present = "applicability: present, activation: active, mechanisms: [hystrix], consumers: [{file: A.java}]"
    ok = f"capability: resilience\nrepositories:\n  a: {{{present}}}\n  b: {{applicability: absent}}"
    assert evidence(tmp_path, block(ok)) == []


@pytest.mark.parametrize("key", ["applicability", "activation"])
def test_capability_evidence_with_an_unknown_value_fails(tmp_path, key):
    entry = {"applicability": "present", "activation": "active", key: "unknown"}
    text = block(yaml.safe_dump({"capability": "resilience", "repositories": {"a": entry}}))
    assert evidence(tmp_path, text) == [f"evidence/capability-resilience.md: a.{key} is unknown"]


@pytest.mark.parametrize(
    "text",
    [
        "no block at all",
        block("5"),
        block("capability: resilience\nrepositories: 5"),
        block("capability: resilience\nrepositories:\n  a: 5"),
        block("capability: other\nrepositories: {}"),
        block("{"),
        "",
    ],
)
def test_malformed_capability_evidence_is_a_failure(tmp_path, text):
    assert len(evidence(tmp_path, text)) == 1


def test_unreadable_capability_evidence_is_a_failure(tmp_path):
    (tmp_path / "evidence").mkdir()
    (tmp_path / "evidence" / "capability-resilience.md").write_bytes(b"\xff\xfe")
    assert evidence_problems(tmp_path, CAPS) == ["evidence/capability-resilience.md: cannot read"]


def test_no_evidence_directory_passes(tmp_path):
    assert evidence_problems(tmp_path, CAPS) == []


# --- the command ---


def gate(root, *args):
    return CliRunner().invoke(cli, ["gate", *args, "--root", str(root)])


def test_no_data_passes(tmp_path):
    (tmp_path / "reference").mkdir()
    for f in ("tasks.yaml", "readiness-checks.yaml", "decisions.yaml"):
        (tmp_path / "reference" / f).write_text((REFERENCE / f).read_text())
    assert gate(tmp_path).exit_code == 0


def fresh_tla(tmp_path):
    """A TLA with an empty Decision per type and the target state the agent writes for them."""
    root = tla_repo(tmp_path)
    for did in CATALOG.decision_types:
        (root / "data" / "tst" / "decisions" / f"{did}.json").write_text(
            '{"meta": {"schema_version": 1}, "suggestions": {}, "answers": {}}'
        )
    assert CliRunner().invoke(cli, ["target-state", "tst", "--root", str(root)]).exit_code == 0
    return root


@pytest.mark.parametrize("name", ["target_state.yaml", "readiness.yaml", "decisions/will_migrate.json"])
@pytest.mark.parametrize("text", [None, "null", "5", "[1]", "{"])
def test_malformed_input_is_a_gate_failure(tmp_path, name, text):
    root = fresh_tla(tmp_path)
    path = root / "data" / "tst" / name
    path.unlink(missing_ok=True) if text is None else path.write_text(text)
    result = gate(root, "tst")
    assert result.exit_code == 1
    assert "tst: input: FAIL" in result.output
    assert name in result.output
    assert "Traceback" not in result.output


def test_a_fresh_tla_fails_every_stage_without_crashing(tmp_path):
    """Nothing decided: the target state is pending, decisions are open, and unbound checks show as unimplemented."""
    root = fresh_tla(tmp_path)
    result = gate(root, "tst")
    assert result.exit_code == 1, result.output
    assert "tst: decisions: FAIL" in result.output
    assert "will_migrate: item will_migrate.repo1 is open" in result.output
    assert "tst: layers: FAIL" in result.output  # environments are still pending
    assert "tst: discovery complete: FAIL" in result.output
    assert "check runtime_profile_regions" not in result.output  # implemented
    assert "check deployment_ports is unimplemented" in result.output


def test_gate_names_each_tla_and_exits_non_zero_when_one_fails(tmp_path):
    root = tla_repo(tmp_path)
    (root / "data" / "tst" / "readiness.yaml").write_text("null")
    result = gate(root, "tst", "missing")
    assert result.exit_code == 1
    assert "tst: input: FAIL" in result.output
    assert "missing: input: FAIL" in result.output


def test_each_layer_is_reported_per_environment(tmp_path):
    """With environments decided, the gate reports a section per layer and environment, each held by will_migrate."""
    root = tla_repo(tmp_path, target_platform=answered(**{"target_platform.TST": PLATFORM}))
    assert CliRunner().invoke(cli, ["target-state", "tst", "--root", str(root)]).exit_code == 0
    result = gate(root, "tst")
    for layer, env in [
        ("infrastructure", "DEV"),
        ("application", "DEV"),
        ("provisioned", "DEV"),
        ("provisioned", "PROD"),
    ]:
        assert f"tst: {layer} {env}: FAIL" in result.output
    assert "will_migrate is proposed" in result.output


def passing_tla(tmp_path):
    """No store or integration to decide, every check done, and `flows` and `audience` still pending."""
    contract = {"token_type": "access_token", "allowed_callers": ["caller"], "required_roles": ["read"]}
    root = tla_repo(
        tmp_path,
        token_contract=answered(**{"token_contract.TST": contract}),
        target_platform=answered(**{"target_platform.TST": PLATFORM}),
        will_migrate=answered(
            **{
                "will_migrate.repo1": {"will_migrate": True, "mirror_repo_url": "create"},
                "will_migrate.repo2": {"will_migrate": False, "reason": "retired"},
            }
        ),
    )
    # unbound catalog checks would fail a layer whatever its values are
    catalog = root / "reference" / "decisions.yaml"
    doc = yaml.safe_load(catalog.read_text())
    for dtype in doc["decisions"].values():
        dtype.pop("checks", None)
    catalog.write_text(yaml.safe_dump(doc, sort_keys=False))
    tla = root / "data" / "tst"
    for did in CATALOG.decision_types:
        path = tla / "decisions" / f"{did}.json"
        if not path.exists():
            path.write_text('{"meta": {"schema_version": 1}, "suggestions": {}, "answers": {}}')
    current = yaml.safe_load((tla / "current_state.yaml").read_text())
    current |= {"data_storage": [], "integrations": []}
    (tla / "current_state.yaml").write_text(yaml.safe_dump(current))
    dims = {"tla": [], "environment": [["DEV", "PROD"]], "repository": [["repo1"]]}
    dims["environment_repository"] = dims["environment"] + dims["repository"]
    checks = {}
    for check in CATALOG.checks:
        value = {"status": "done"}
        for keys in reversed(dims[check.scope]):
            value = dict.fromkeys(keys, value)
        checks[check.id] = value
    (tla / "readiness.yaml").write_text(yaml.safe_dump({"meta": {"schema_version": 1}, "checks": checks}))
    run = CliRunner().invoke(cli, ["target-state", "tst", "--root", str(root)])
    assert run.exit_code == 0, run.output
    return root


def sections(root):
    """The gate's report for `tst`: failure lines by section."""
    return dict(gate_report(root, "tst", load_catalogs(root / "reference")))


def test_the_provisioned_layer_passes_with_only_task_results_pending(tmp_path):
    root = passing_tla(tmp_path)
    assert "audience: pending_task_result" in (root / "data" / "tst" / "target_state.yaml").read_text()
    result = gate(root, "tst")
    for env in ("DEV", "PROD"):
        assert f"tst: provisioned {env}: pass" in result.output, result.output


def test_a_failing_readiness_check_fails_the_layers_its_task_reads_in_its_environment(tmp_path):
    root = passing_tla(tmp_path)
    check = next(c.id for c in CATALOG.checks if c.task == "firewall_requests")
    path = root / "data" / "tst" / "readiness.yaml"
    doc = yaml.safe_load(path.read_text())
    doc["checks"][check] = {"DEV": {"status": "unknown"}, "PROD": {"status": "done"}}
    path.write_text(yaml.safe_dump(doc))
    run = CliRunner().invoke(cli, ["target-state", "tst", "--root", str(root)])
    assert run.exit_code == 0, run.output

    report = sections(root)

    assert report["provisioned DEV"] == [f"{check} [DEV]: status is unknown"]
    assert report["provisioned PROD"] == []


def test_an_unsettled_field_fails_only_its_layer_and_environment(tmp_path, monkeypatch):
    root = passing_tla(tmp_path)
    monkeypatch.setattr(gate_module, "slices", lambda _target: {"provisioned.DEV": {"thing": "unknown"}})

    report = sections(root)

    assert report["provisioned DEV"] == ["provisioned.DEV: thing is unsettled"]
    assert report["provisioned PROD"] == []


def test_a_stale_generated_file_fails_every_layer(tmp_path):
    root = passing_tla(tmp_path)
    path = root / "data" / "tst" / "target_state.yaml"
    path.write_text(path.read_text() + "# edited by hand\n")

    report = sections(root)

    for env in ("DEV", "PROD"):
        assert report[f"provisioned {env}"] == ["target_state.yaml would change; run `rp-schema target-state tst`"]


def test_checks_module_registry_is_the_catalog():
    assert set(CHECKS) <= {e["id"] for d in CATALOG.decision_types.values() for e in d.get("checks", [])}
    assert checks_module.CHECKS is CHECKS
