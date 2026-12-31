# ruff: file-ignore[undocumented-public-function]
"""Seams: `rp-schema gate`, `run_checks`/`check_bindings`, `decision_status` with catalog checks.

Issue #184, docs/data-phase-gate.md. Every check and parser has a malformed-input case.
"""

import pytest
import yaml
from click.testing import CliRunner
from pytest import param

from rp_schema import checks as checks_module
from rp_schema import gate as gate_module
from rp_schema.checks import CHECKS, Inputs, check_bindings, run_checks
from rp_schema.cli import cli
from rp_schema.gate import (
    cost_center_problems,
    detail_problem,
    evidence_problems,
    readiness_problems,
    unsettled_paths,
)
from rp_schema.gate import gate as gate_report
from rp_schema.models import DecisionFile
from rp_schema.models.catalogs import ReadinessCheck
from rp_schema.models.readiness import CheckResult
from rp_schema.planner import decision_status, load_catalogs
from tests.conftest import REFERENCE

from .test_target_state_agent import PLATFORM, answered, tla_repo

CATALOG = load_catalogs(REFERENCE)
PROFILE = {"instances": 1, "cpu": "1", "memory": "1Gi"}
MALFORMED = [
    param(None, id="null"),
    param(5, id="number"),
    param("x", id="string"),
    param([1], id="list"),
    param({"autoscaling": 5}, id="autoscaling-scalar"),
    param({"autoscaling": {"min": "a", "max": None}}, id="autoscaling-wrong-types"),
    param({"by_region": [1]}, id="by-region-list"),
]


def profile_decision(**fields):
    return DecisionFile.model_validate(answered(**{"runtime_profile.DEV.r": PROFILE | fields}))


def readiness_check(**detail):
    return ReadinessCheck(
        id="c",
        question="?",
        scope="tla",
        task="t",
        discovery={"performer": "agent", "source": "s", "lookup": "l"},
        detail=detail or None,
    )


CAPS = ["resilience"]


def evidence(tmp_path, text):
    (tmp_path / "evidence").mkdir(exist_ok=True)
    (tmp_path / "evidence" / "capability-resilience.md").write_text(text)
    return evidence_problems(tmp_path, CAPS)


def block(body):
    return f"report\n\n```yaml\n{body}\n```\n"


# --- the command ---


def gate(root, *args):
    return CliRunner().invoke(cli, ["gate", *args, "--root", str(root)])


def fresh_tla(tmp_path):
    """A TLA with an empty Decision per type and the target state the agent writes for them."""
    root = tla_repo(tmp_path)
    for did in CATALOG.decision_types:
        (root / "data" / "tst" / "decisions" / f"{did}.json").write_text(
            '{"meta": {"schema_version": 1}, "suggestions": {}, "answers": {}}'
        )
    assert CliRunner().invoke(cli, ["target-state", "tst", "--root", str(root)]).exit_code == 0
    return root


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
    # catalog checks have their own tests (test_checks.py); these fixtures decide only what a layer reads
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


class TestCheckBindings:
    # --- catalog checks ---

    def test_every_catalog_check_has_an_id(self):
        """Each of the catalog's checks has a unique id, and every function has a catalog entry."""
        assert check_bindings(CATALOG.decision_types) == []

    def test_bindings_report_a_missing_duplicate_and_orphan_id(self):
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

    def test_a_catalog_check_with_no_function_is_unimplemented_not_failed(self):
        failures, unimplemented = run_checks({"checks": [{"id": "nope", "check": "p"}]}, {})

        assert (failures, unimplemented) == ([], ["nope"])

    @pytest.mark.parametrize(
        ("dtype", "failure"),
        [
            param({"checks": "prose"}, "checks is not a list", id="checks-not-a-list"),
            param({"checks": ["prose"]}, "checks[0]: no id", id="check-not-a-mapping"),
            param({"checks": [{"check": "p"}]}, "checks[0]: no id", id="check-without-id"),
            param({"checks": [{"id": 5}]}, "checks[0]: no id", id="numeric-id"),
        ],
    )
    def test_malformed_checks_entry_is_a_failure(self, dtype, failure):
        assert run_checks(dtype, {})[0] == [failure]


class TestCatalogChecks:
    def test_a_check_that_raises_is_a_failure(self, monkeypatch):
        monkeypatch.setitem(CHECKS, "boom", lambda items, given: 1 / 0)

        assert run_checks({"checks": [{"id": "boom"}]}, {}) == (["boom: raised ZeroDivisionError"], [])

    @pytest.mark.parametrize("malformed", MALFORMED)
    @pytest.mark.parametrize(
        "target",
        [
            param({}, id="empty-target"),
            param({"regions": None}, id="regions-null"),
            param({"regions": "eastus"}, id="regions-string"),
            param({"regions": ["eastus"]}, id="regions-list"),
        ],
    )
    def test_runtime_profile_checks_fail_malformed_items(self, malformed, target):
        dtype = CATALOG.decision_types["runtime_profile"]

        failures = run_checks(dtype, {"runtime_profile.DEV.r": malformed}, Inputs(target))[0]

        assert failures
        assert not any("raised" in f for f in failures)

    def test_runtime_profile_checks_find_violations(self):
        dtype = CATALOG.decision_types["runtime_profile"]
        items = {
            "runtime_profile.DEV.r": {"autoscaling": {"min": 3, "max": 2}, "by_region": {"eastus": {}, "mars": {}}},
            "runtime_profile.UAT.r": {"autoscaling": {"min": 2, "max": 2}},
        }

        failures, _ = run_checks(dtype, items, Inputs({"regions": ["eastus"]}))

        assert failures == [
            "runtime_profile_autoscaling_order: runtime_profile.DEV.r: autoscaling.min 3 is greater than max 2",
            "runtime_profile_regions: runtime_profile.DEV.r: by_region key 'mars' is not in target_state.regions",
        ]

    def test_a_failing_catalog_check_makes_the_decision_proposed(self):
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
            param("string", "x", False, id="string"),
            param("string", 5, True, id="number-for-string"),
            param("list of strings", ["a"], False, id="list-of-strings"),
            param("list of strings", "a", True, id="string-for-list"),
            param("list of strings", [1], True, id="numbers-in-list"),
            param(["ckp", "aca"], "ckp", False, id="allowed-choice"),
            param(["ckp", "aca"], "gke", True, id="unknown-choice"),
            param("list of [a, b]", ["a"], False, id="listed-member"),
            param("list of [a, b]", ["c"], True, id="unlisted-member"),
            param("list of [a, b]", None, True, id="null-for-list"),
            param("something else", object(), False, id="unknown-rule"),
            param(None, 5, False, id="no-rule"),
        ],
    )
    def test_detail_values_follow_the_catalog(self, rule, value, bad):
        assert detail_problem(rule, value) is bad


class TestReadinessProblems:
    def test_readiness_problems(self):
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
            param(
                {"a": ["", {"b": "unknown"}], "c": "pending_decision", "d": "pending_task_result", "e": "ok"},
                ["a[0]", "a[1].b", "c"],
                id="nested-unsettled",
            ),
            param(None, ["$"], id="top-level-null"),
            param([], [], id="empty-list"),
            param(5, [], id="number"),
        ],
    )
    def test_unsettled_paths(self, value, paths):
        """`pending_task_result` is allowed in a layer and in Discovery complete."""
        assert unsettled_paths(value) == paths


class TestCapabilityEvidence:
    def test_capability_evidence_passes_when_known(self, tmp_path):
        present = "applicability: present, activation: active, mechanisms: [hystrix], consumers: [{file: A.java}]"
        ok = f"capability: resilience\nrepositories:\n  a: {{{present}}}\n  b: {{applicability: absent}}"

        assert evidence(tmp_path, block(ok)) == []

    @pytest.mark.parametrize("key", [param("applicability", id="applicability"), param("activation", id="activation")])
    def test_capability_evidence_with_an_unknown_value_fails(self, tmp_path, key):
        entry = {"applicability": "present", "activation": "active", key: "unknown"}

        text = block(yaml.safe_dump({"capability": "resilience", "repositories": {"a": entry}}))

        assert evidence(tmp_path, text) == [f"evidence/capability-resilience.md: a.{key} is unknown"]

    @pytest.mark.parametrize(
        "text",
        [
            param("no block at all", id="no-yaml-block"),
            param(block("5"), id="block-scalar"),
            param(block("capability: resilience\nrepositories: 5"), id="repositories-scalar"),
            param(block("capability: resilience\nrepositories:\n  a: 5"), id="repository-scalar"),
            param(block("capability: other\nrepositories: {}"), id="other-capability"),
            param(block("{"), id="unparsable"),
            param("", id="empty-file"),
        ],
    )
    def test_malformed_capability_evidence_is_a_failure(self, tmp_path, text):
        assert len(evidence(tmp_path, text)) == 1

    def test_unreadable_capability_evidence_is_a_failure(self, tmp_path):
        (tmp_path / "evidence").mkdir()
        (tmp_path / "evidence" / "capability-resilience.md").write_bytes(b"\xff\xfe")

        assert evidence_problems(tmp_path, CAPS) == ["evidence/capability-resilience.md: cannot read"]

    def test_no_evidence_directory_passes(self, tmp_path):
        assert evidence_problems(tmp_path, CAPS) == []


class TestGate:
    def test_no_data_passes(self, tmp_path):
        (tmp_path / "reference").mkdir()
        for f in ("tasks.yaml", "readiness-checks.yaml", "decisions.yaml"):
            (tmp_path / "reference" / f).write_text((REFERENCE / f).read_text())

        assert gate(tmp_path).exit_code == 0

    @pytest.mark.parametrize(
        "name",
        [
            param("target_state.yaml", id="target-state"),
            param("readiness.yaml", id="readiness"),
            param("decisions/will_migrate.json", id="decision-file"),
        ],
    )
    @pytest.mark.parametrize(
        "text",
        [
            param(None, id="missing"),
            param("null", id="null"),
            param("5", id="scalar"),
            param("[1]", id="list"),
            param("{", id="unparsable"),
        ],
    )
    def test_malformed_input_is_a_gate_failure(self, tmp_path, name, text):
        if text is None and name == "readiness.yaml":
            pytest.skip("a missing readiness.yaml has no results (#260)")
        root = fresh_tla(tmp_path)
        path = root / "data" / "tst" / name
        path.unlink(missing_ok=True) if text is None else path.write_text(text)

        result = gate(root, "tst")

        assert result.exit_code == 1
        assert "tst: input: FAIL" in result.output
        assert name in result.output
        assert "Traceback" not in result.output

    def test_a_fresh_tla_fails_every_stage_without_crashing(self, tmp_path):
        """Nothing decided: the target state is pending, decisions are open, no check is unimplemented."""
        root = fresh_tla(tmp_path)

        result = gate(root, "tst")

        assert result.exit_code == 1, result.output
        assert "tst: decisions: FAIL" in result.output
        assert "will_migrate: item will_migrate.repo1 is open" in result.output
        assert "tst: layers: FAIL" in result.output  # environments are still pending
        assert "tst: discovery complete: FAIL" in result.output
        assert "check runtime_profile_regions" not in result.output  # implemented
        assert "unimplemented" not in result.output

    def test_gate_names_each_tla_and_exits_non_zero_when_one_fails(self, tmp_path):
        root = tla_repo(tmp_path)
        (root / "data" / "tst" / "readiness.yaml").write_text("null")

        result = gate(root, "tst", "missing")

        assert result.exit_code == 1
        assert "tst: input: FAIL" in result.output
        assert "missing: input: FAIL" in result.output


class TestCostCenter:
    """No Decision or readiness check reports a missing cost center, so discovery does (#263)."""

    LINE = "tla_info.cost_center is unknown; add evidence that contains it and run extraction again"

    @pytest.fixture
    def root(self, tmp_path):
        root = passing_tla(tmp_path)
        info = root / "data" / "tst" / "tla_info.yaml"
        info.write_text(yaml.safe_dump(yaml.safe_load(info.read_text()) | {"cost_center": "unknown"}))
        return root

    def test_discovery_fails_on_an_unknown_cost_center(self, root):
        assert self.LINE in sections(root)["discovery complete"]

    def test_readiness_notes_an_unknown_cost_center(self, root):
        result = CliRunner().invoke(cli, ["readiness", "tst", "--root", str(root)])

        assert f"tst: {self.LINE}" in result.stderr

    @pytest.mark.parametrize(
        "text", ["", "null", "5", "x", "- a", "cost_center: {a: 1}", "a: [", "a: 2026-02-30", None]
    )
    def test_a_malformed_tla_info_is_not_an_unknown_cost_center(self, tmp_path, text):
        if text is not None:
            (tmp_path / "tla_info.yaml").write_text(text)

        assert cost_center_problems(tmp_path) == []


class TestLayers:
    def test_each_layer_is_reported_per_environment(self, tmp_path):
        """With environments decided, the gate reports a section per layer and environment, held by will_migrate."""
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

    def test_the_provisioned_layer_passes_with_only_task_results_pending(self, tmp_path):
        root = passing_tla(tmp_path)

        assert "audience: pending_task_result" in (root / "data" / "tst" / "target_state.yaml").read_text()

        result = gate(root, "tst")
        for env in ("DEV", "PROD"):
            assert f"tst: provisioned {env}: pass" in result.output, result.output

    def test_a_failing_readiness_check_fails_the_layers_its_task_reads_in_its_environment(self, tmp_path):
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

    def test_an_unsettled_field_fails_only_its_layer_and_environment(self, tmp_path, monkeypatch):
        root = passing_tla(tmp_path)
        monkeypatch.setattr(gate_module, "slices", lambda _target: {"provisioned.DEV": {"thing": "unknown"}})

        report = sections(root)

        assert report["provisioned DEV"] == ["provisioned.DEV: thing is unsettled"]
        assert report["provisioned PROD"] == []

    def test_a_stale_generated_file_fails_every_layer(self, tmp_path):
        root = passing_tla(tmp_path)
        path = root / "data" / "tst" / "target_state.yaml"
        path.write_text(path.read_text() + "# edited by hand\n")

        report = sections(root)

        for env in ("DEV", "PROD"):
            assert report[f"provisioned {env}"] == ["target_state.yaml would change; run `rp-schema target-state tst`"]


class TestCheckRegistry:
    def test_checks_module_registry_is_the_catalog(self):
        assert set(CHECKS) <= {e["id"] for d in CATALOG.decision_types.values() for e in d.get("checks", [])}
        assert checks_module.CHECKS is CHECKS
