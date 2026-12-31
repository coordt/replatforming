"""Seams: `rp-schema extract` writing readiness.yaml, and `rp-schema readiness <tla> [--all]` (#186)."""

import json
from typing import TYPE_CHECKING

import pytest
import yaml
from click.testing import CliRunner
from pytest import param

from rp_schema.cli import cli
from rp_schema.models import SCHEMA_VERSION, Readiness
from tests.conftest import REFERENCE

from .test_extract import CAP, REPORT, TASK, TASK_ENV, load, put, run, sha, snapshot
from .test_planner import META, TARGET
from .test_target_state_agent import CURRENT, TLA_INFO
from .test_tickets import write_reference

if TYPE_CHECKING:
    from pathlib import Path

FINDING = {"status": "done", "source": "GitHub", "observed_at": "2026-12-21", "basis": "The repository exists."}
REPOS = {"repo1": "https://x/repo1", "repo2": "https://x/repo2", "repo3": "https://x/repo3"}
EOL = "evidence/inventory-eol.md"


def finding(**fields: object) -> str:
    """A finding file's text."""
    return yaml.safe_dump(FINDING | fields)


def target(root: Path, **fields: object) -> None:
    """Write the parts of target_state.yaml that key readiness results."""
    doc = {
        "meta": {"schema_version": SCHEMA_VERSION},
        "environments": ["DEV", "UAT"],
        "application_repos": {"repo1": {"will_migrate": True}, "repo2": {"will_migrate": False}},
    }
    put(root, "target_state.yaml", yaml.safe_dump(doc | fields))


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A repo with the real catalogs and a TLA with two environments and three repositories, one migrating."""
    (tmp_path / "reference").symlink_to(REFERENCE)
    state = CURRENT | {"repositories": {name: {"url": url} for name, url in REPOS.items()}}
    put(tmp_path, "current_state.yaml", yaml.safe_dump(state))
    put(tmp_path, "tla_info.yaml", yaml.safe_dump(TLA_INFO | {"application_repos": REPOS}))
    target(tmp_path)
    return tmp_path


def checks(root: Path) -> dict:
    """The extracted results, after checking the file against its model."""
    doc = load(root, "readiness.yaml")
    Readiness.model_validate(doc)
    return doc["checks"]


# --- derived checks ---


def headings(*repos: str) -> str:
    """An inventory report with a section per repository."""
    return "# TST\n\n" + "".join(f"## {r}\n\nText.\n\n" for r in repos)


# --- marked checks ---


MARKED_BY_REPO = [
    "data_store_connectivity_ckp",
    "data_store_connectivity_aca",
    "app_basic_check_ckp",
    "app_basic_check_aca",
    "app_verified_ckp",
    "app_verified_aca",
]
VERIFICATION = ("app_verified_ckp", "app_verified_aca")


# --- pending checks ---


SKILL = {"skill": "transformations/x.md"}


@pytest.fixture
def planned(tmp_path: Path) -> Path:
    """A repo whose three tasks have a node per environment, per repository and per TLA."""
    tasks = {
        "env_task": {"scope": "environment", "executor": SKILL},
        "repo_task": {"scope": "repository", "executor": SKILL},
        "tla_task": {"scope": "tla", "executor": SKILL},
        "off_task": {"scope": "tla", "executor": SKILL, "trigger": "capability_outcome"},
    }
    write_reference(tmp_path, tasks)
    results = {"chk_env_task": {"DEV": {"status": "done"}, "UAT": {"status": "requested"}}}
    put(tmp_path, "target_state.yaml", yaml.safe_dump(TARGET | {"environments": ["DEV", "UAT"], "capabilities": []}))
    put(tmp_path, "readiness.yaml", yaml.safe_dump({"meta": META, "checks": results}))
    return tmp_path


def readiness(root: Path, *args: str):
    """Invoke `rp-schema readiness TST`."""
    return CliRunner().invoke(cli, ["readiness", "TST", *args, "--root", str(root)])


def pending(root: Path, *args: str) -> dict[str, str]:
    """Each listed finding path under evidence/readiness/, with the check's current status."""
    result = readiness(root, *args)
    assert result.exit_code == 0, result.output
    return {c["finding"].removeprefix("evidence/readiness/"): c["status"] for c in json.loads(result.stdout)}


class TestFindings:
    # --- findings ---

    @pytest.mark.parametrize(
        ("rel", "check", "expected"),
        [
            param("policy_exceptions.yaml", "policy_exceptions", {"status": "done"}, id="tla-scope"),
            param(
                "argocd_onboarding/DEV.yaml", "argocd_onboarding", {"DEV": {"status": "done"}}, id="environment-scope"
            ),
            param("mirror_repo/repo1.yaml", "mirror_repo", {"repo1": {"status": "done"}}, id="repository-scope"),
            param(
                "app_deployed_ckp/UAT/repo1.yaml",
                "app_deployed_ckp",
                {"UAT": {"repo1": {"status": "done"}}},
                id="environment-repository-scope",
            ),
        ],
    )
    def test_a_finding_becomes_the_result_at_its_scope(self, root: Path, rel: str, check: str, expected: dict):
        """The path under evidence/readiness/ keys the result; provenance stays in the evidence."""
        put(root, f"evidence/readiness/{rel}", finding())

        result = run(root)

        assert result.exit_code == 0, result.output
        assert checks(root)[check] == expected
        assert load(root, "readiness.yaml")["meta"]["sources"] == {f"evidence/readiness/{rel}": sha(finding())}

    def test_a_finding_keeps_its_detail_and_ticket(self, root: Path):
        """`detail` and `ticket` are copied."""
        fields = {"status": "requested", "detail": {"strategy": "brownfield"}, "ticket": "https://x/issues/9"}
        put(root, "evidence/readiness/infrastructure_repo.yaml", finding(**fields))
        run(root)

        assert checks(root)["infrastructure_repo"] == fields

    def test_a_finding_keeps_its_fingerprints(self, root: Path):
        """The planner compares them, so they reach readiness.yaml."""
        fields = {"status": "done", "fingerprints": {"infrastructure.DEV": "3112313f"}}
        put(root, "evidence/readiness/infrastructure_repo.yaml", finding(**fields))
        run(root)

        assert checks(root)["infrastructure_repo"] == fields

    def test_a_changed_or_deleted_finding_updates_the_result(self, root: Path):
        """readiness.yaml follows the findings on disk."""
        rel = "evidence/readiness/policy_exceptions.yaml"
        put(root, rel, finding())
        run(root)
        put(root, rel, finding(status="not_started"))
        run(root, rel)

        assert checks(root)["policy_exceptions"] == {"status": "not_started"}

        (root / "data" / "TST" / rel).unlink()
        assert run(root, rel).exit_code == 0
        assert "policy_exceptions" not in checks(root)
        assert "sources" not in load(root, "readiness.yaml")["meta"]

    def test_results_follow_the_target_environments_and_migrating_repositories(self, root: Path):
        """A finding outside the target state has no result until the target state names it."""
        put(root, "evidence/readiness/argocd_onboarding/PROD.yaml", finding())
        put(root, "evidence/readiness/mirror_repo/repo2.yaml", finding())
        run(root)

        assert not {"argocd_onboarding", "mirror_repo"} & checks(root).keys()

        target(root, environments=["PROD"], application_repos={"repo2": {"will_migrate": True}})
        run(root)
        assert checks(root)["argocd_onboarding"] == {"PROD": {"status": "done"}}
        assert checks(root)["mirror_repo"] == {"repo2": {"status": "done"}}

    @pytest.mark.parametrize(
        "environments",
        [param("pending_decision", id="pending-decision"), param(None, id="null"), param(5, id="number")],
    )
    def test_undecided_environments_have_no_environment_results(self, root: Path, environments: object):
        """Environment results wait for the environments; a malformed target state doesn't crash the run."""
        target(root, environments=environments, application_repos=None)
        put(root, "evidence/readiness/argocd_onboarding/DEV.yaml", finding())

        assert run(root).exit_code == 0
        assert not {"argocd_onboarding", "app_registration"} & checks(root).keys()

    @pytest.mark.parametrize(
        "text", [param("a: [", id="unparsable"), param("- a", id="list"), param("", id="empty-file")]
    )
    def test_an_unreadable_target_state_fails_and_writes_nothing(self, root: Path, text: str):
        """Losing the environments must not silently drop every environment result."""
        put(root, "target_state.yaml", text)
        before = snapshot(root / "data")

        result = run(root)

        assert result.exit_code == 1
        assert "target_state.yaml" in result.output
        assert snapshot(root / "data") == before

    def test_a_second_run_writes_nothing(self, root: Path):
        """An unchanged tree stays clean."""
        put(root, "evidence/readiness/policy_exceptions.yaml", finding())
        run(root)
        before = snapshot(root / "data")

        assert "nothing to change" in run(root).output
        assert snapshot(root / "data") == before

    @pytest.mark.parametrize(
        ("rel", "text", "message"),
        [
            param("policy_exceptions.yaml", "a: [", "not valid YAML", id="unparsable"),
            param("policy_exceptions.yaml", "", "not a readiness finding", id="empty-file"),
            param("policy_exceptions.yaml", "- done", "not a readiness finding", id="list"),
            param(
                "policy_exceptions.yaml", finding(status="finished"), "not a readiness finding", id="unknown-status"
            ),
            param("policy_exceptions.yaml", finding(status=None), "not a readiness finding", id="null-status"),
            param("policy_exceptions.yaml", "status: done\n", "not a readiness finding", id="no-basis"),
            param("policy_exceptions.yaml", finding(basis=""), "not a readiness finding", id="empty-basis"),
            param("policy_exceptions.yaml", finding(fingerprints="3112313f"), "fingerprints", id="scalar-prints"),
            param("policy_exceptions.yaml", finding(fingerprints=["a"]), "fingerprints", id="list-prints"),
            param("policy_exceptions.yaml", finding(fingerprints=None), "fingerprints", id="null-prints"),
            param("policy_exceptions.yaml", finding(fingerprints={"a": 5}), "fingerprints", id="number-print"),
            param("nope.yaml", finding(), "no readiness check 'nope'", id="unknown-check"),
            param("policy_exceptions/DEV.yaml", finding(), "scope tla", id="too-deep-for-scope"),
            param("argocd_onboarding.yaml", finding(), "scope environment", id="too-shallow-for-scope"),
            param("policy_exceptions.yml", finding(), "must end in .yaml", id="wrong-extension"),
            param("inventory_eol.yaml", finding(), "can't be `done`", id="done-not-allowed"),
        ],
    )
    def test_a_bad_finding_fails_and_writes_nothing(self, root: Path, rel: str, text: str, message: str):
        """Every malformed finding is named, and no output changes."""
        put(root, f"evidence/readiness/{rel}", text)
        before = snapshot(root / "data")

        result = run(root)

        assert result.exit_code == 1
        assert f"evidence/readiness/{rel}: " in result.output
        assert message in result.output
        assert snapshot(root / "data") == before

    def test_naming_a_finding_that_does_not_exist_fails(self, root: Path):
        """A mistyped path is not a silent no-op."""
        result = run(root, "evidence/readiness/policy_exceptions.yaml")

        assert result.exit_code == 1
        assert "not found" in result.output


class TestDerivedChecks:
    @pytest.mark.parametrize(
        ("text", "status"),
        [
            param(headings("repo1", "repo2", "repo3"), "done", id="all-repositories"),
            param(headings("`repo1`", "repo2", "repo3"), "done", id="backticked-heading"),
            param(headings("repo1", "repo2"), "not_started", id="one-missing"),
            param("repo1 repo2 repo3", "not_started", id="no-headings"),
            param(None, "not_started", id="no-file"),
        ],
    )
    def test_an_inventory_is_done_when_every_repository_has_a_section(self, root: Path, text: str | None, status: str):
        """tla_info.yaml's repositories are the scope, not only the migrating ones."""
        if text is not None:
            put(root, EOL, text)
        run(root)

        assert checks(root)["inventory_eol"] == {"status": status}

    def test_a_capability_investigation_is_done_when_its_yaml_block_covers_every_repository(self, root: Path):
        """The block is what extraction reads, so a prose section alone doesn't count."""
        put(root, CAP, REPORT)
        run(root)

        assert checks(root)["capability_resilience"] == {"status": "done"}

        put(root, CAP, headings("repo2") + REPORT.replace("  repo2: {applicability: absent}\n", ""))
        run(root)
        assert checks(root)["capability_resilience"] == {"status": "not_started"}

    def test_task_results_complete_their_checks_per_environment(self, root: Path):
        """app_registration passes where its task result exists, in the run that extracts it."""
        put(root, TASK, yaml.safe_dump(TASK_ENV))
        run(root, TASK)

        assert checks(root)["app_registration"] == {"DEV": {"status": "done"}, "UAT": {"status": "not_started"}}

    def test_a_finding_answers_a_derived_check_only_while_it_is_not_done(self, root: Path):
        """An outstanding request shows until the task result lands."""
        ticket = {"status": "requested", "ticket": "https://x/issues/9"}
        for env in ("DEV", "UAT"):
            put(root, f"evidence/readiness/app_registration/{env}.yaml", finding(**ticket))
        put(root, TASK, yaml.safe_dump(TASK_ENV))
        run(root)

        assert checks(root)["app_registration"] == {"DEV": {"status": "done"}, "UAT": ticket}

    @pytest.mark.parametrize(
        "repos", [param(None, id="null"), param(["repo1"], id="list"), param("repo1", id="string")]
    )
    def test_investigations_have_no_result_without_a_repository_scope(self, root: Path, repos: object):
        """Nothing says what a complete investigation covers."""
        put(root, "tla_info.yaml", yaml.safe_dump(TLA_INFO | {"application_repos": repos}))
        put(root, EOL, headings("repo1"))

        assert run(root).exit_code == 0
        assert "inventory_eol" not in checks(root)


class TestMissingFindings:
    def test_a_marked_check_with_no_finding_is_not_started(self, root: Path):
        """The catalog's marked checks, at every scope the target has; an unmarked one has no result."""
        result = run(root)

        assert result.exit_code == 0, result.output
        got = checks(root)
        assert got["data_store_move"] == {e: {"status": "not_started"} for e in ("DEV", "UAT")}
        for check in MARKED_BY_REPO:
            dev = "not_needed" if check in VERIFICATION else "not_started"
            assert got[check] == {"DEV": {"repo1": {"status": dev}}, "UAT": {"repo1": {"status": "not_started"}}}, (
                check
            )
        assert "argocd_onboarding" not in got

    @pytest.mark.parametrize("status", ["done", "not_needed", "unknown"])
    def test_a_finding_overrides_the_mark(self, root: Path, status: str):
        """Only the scope with no finding gets the default."""
        put(root, "evidence/readiness/data_store_move/DEV.yaml", finding(status=status))

        run(root)

        assert checks(root)["data_store_move"] == {"DEV": {"status": status}, "UAT": {"status": "not_started"}}

    def test_the_only_environment_is_still_verified(self, root: Path):
        """With one environment nothing else verifies the application."""
        put(root, "target_state.yaml", yaml.safe_dump(TARGET | {"environments": ["PROD"]}))

        run(root)

        for check in VERIFICATION:
            assert checks(root)[check] == {"PROD": {"repo1": {"status": "not_started"}}}, check

    def test_a_finding_overrides_the_first_environments_default(self, root: Path):
        """A finding written by hand always wins."""
        put(root, "evidence/readiness/app_verified_ckp/DEV/repo1.yaml", finding(status="requested"))

        run(root)

        assert checks(root)["app_verified_ckp"]["DEV"] == {"repo1": {"status": "requested"}}


@pytest.fixture
def looked_up(tmp_path: Path) -> Path:
    """A repo whose committed plan has `t` complete, looked up before `regions` changed."""
    write_reference(tmp_path, {"t": {"scope": "tla", "executor": SKILL, "reads": ["infrastructure"]}})
    put(tmp_path, "target_state.yaml", yaml.safe_dump(TARGET))
    record(tmp_path, {"status": "done"})
    record(tmp_path, {"status": "done", "fingerprints": listed(tmp_path, "--all")["fingerprints"]})
    assert CliRunner().invoke(cli, ["plan", "TST", "--root", str(tmp_path)]).exit_code == 0
    put(tmp_path, "target_state.yaml", yaml.safe_dump(TARGET | {"regions": ["eastus"]}))
    return tmp_path


def record(root: Path, result: dict) -> None:
    """readiness.yaml with `result` for chk_t."""
    put(root, "readiness.yaml", yaml.safe_dump({"meta": META, "checks": {"chk_t": result}}))


def listed(root: Path, *args: str) -> dict | None:
    """The entry for chk_t, when it is listed."""
    result = readiness(root, *args)
    assert result.exit_code == 0, result.output
    return next(iter(json.loads(result.stdout)), None)


def regenerate(root: Path) -> dict:
    """plan.yaml after `rp-schema plan TST`."""
    assert CliRunner().invoke(cli, ["plan", "TST", "--root", str(root)]).exit_code == 0
    return load(root, "plan.yaml")


class TestNewLookups:
    @pytest.mark.parametrize("regenerated", [False, True])
    def test_a_done_check_whose_inputs_changed_is_listed_until_looked_up_again(self, looked_up: Path, regenerated):
        """The entry's fingerprints are the ones to copy: with them the plan takes them and adds no node."""
        was = load(looked_up, "plan.yaml")["nodes"][0]["fingerprints"]
        if regenerated:
            regenerate(looked_up)

        entry = listed(looked_up)

        assert (entry["status"], entry["inputs_changed"]) == ("done", True)
        assert entry["fingerprints"] != was

        record(looked_up, {"status": "done", "fingerprints": entry["fingerprints"]})
        assert listed(looked_up) is None
        nodes = regenerate(looked_up)["nodes"]
        assert [(n["status"], n["fingerprints"]) for n in nodes] == [("complete", entry["fingerprints"])]
        assert listed(looked_up) is None

    def test_a_follow_up_lists_the_done_checks_made_before_the_change(self, looked_up: Path):
        """chk_t fails after the change; b_t's old done is listed too, on every run."""
        catalog = load(looked_up, "../../reference/readiness-checks.yaml")
        catalog["checks"].append(catalog["checks"][0] | {"id": "b_t"})
        (looked_up / "reference" / "readiness-checks.yaml").write_text(yaml.safe_dump(catalog))
        current = listed(looked_up, "--all")["fingerprints"]
        checks = {"chk_t": {"status": "not_started", "fingerprints": current}, "b_t": {"status": "done"}}
        put(looked_up, "readiness.yaml", yaml.safe_dump({"meta": META, "checks": checks}))
        assert [n["status"] for n in regenerate(looked_up)["nodes"]] == ["complete", "waiting_on_inputs"]

        entries = {e["check"]: e for e in json.loads(readiness(looked_up).stdout)}

        assert (entries["b_t"]["status"], entries["b_t"]["inputs_changed"]) == ("done", True)

    def test_a_finding_with_no_fingerprints_is_reported(self, looked_up: Path):
        """It can't be told from one made before the change."""
        record(looked_up, {"status": "done"})

        result = readiness(looked_up)

        assert result.exit_code == 0, result.output
        assert "evidence/readiness/chk_t.yaml: has no fingerprints" in result.stderr

    def test_no_new_lookup_means_no_report(self, looked_up: Path):
        """Unchanged inputs ask nothing of a finding, with fingerprints or without."""
        put(looked_up, "target_state.yaml", yaml.safe_dump(TARGET))
        record(looked_up, {"status": "done"})

        result = readiness(looked_up)

        assert (json.loads(result.stdout), result.stderr) == ([], "")

    @pytest.mark.parametrize("text", ["a: [", "5", "meta: {schema_version: 1}\nnodes: 5"])
    def test_a_malformed_plan_is_a_clear_error(self, looked_up: Path, text: str):
        """plan.yaml says which nodes are complete."""
        put(looked_up, "plan.yaml", text)

        result = readiness(looked_up)

        assert result.exit_code == 1
        assert "plan.yaml" in result.output


class TestPending:
    def test_pending_lists_live_checks_that_are_not_complete(self, planned: Path):
        """`requested` and missing results are pending; `done` isn't, and a task without a node has no check."""
        listed = pending(planned)

        assert listed.pop("chk_env_task/UAT.yaml") == "requested"
        assert listed.pop("chk_tla_task.yaml") == "unknown"
        assert listed == {"chk_repo_task/repo1.yaml": "unknown"}  # repo2 does not migrate

    def test_all_also_lists_completed_checks(self, planned: Path):
        """A completed check can be looked up again, which is how a regression is found."""
        assert pending(planned, "--all").items() - pending(planned).items() == {("chk_env_task/DEV.yaml", "done")}

    def test_a_pending_check_says_who_looks_where(self, planned: Path):
        """An entry is enough to do the lookup without opening the catalog."""
        entry = next(c for c in json.loads(readiness(planned).stdout) if c["check"] == "chk_env_task")

        assert entry == {
            "check": "chk_env_task",
            "environment": "UAT",
            "performer": "agent",
            "question": "?",
            "source": "s",
            "lookup": "l",
            "status": "requested",
            "finding": "evidence/readiness/chk_env_task/UAT.yaml",
        }

    def test_undecided_scopes_are_reported(self, planned: Path):
        """The list says when it is incomplete, on stderr so stdout stays JSON."""
        repos = {"repo1": TARGET["application_repos"]["repo1"] | {"will_migrate": "pending_decision"}}
        doc = TARGET | {"environments": "pending_decision", "application_repos": repos, "capabilities": []}
        put(planned, "target_state.yaml", yaml.safe_dump(doc))

        result = readiness(planned)

        assert [c["check"] for c in json.loads(result.stdout)] == ["chk_tla_task"]
        assert "environments are not decided" in result.stderr
        assert "will_migrate is not decided" in result.stderr

    def test_tasks_whose_trigger_is_undecided_are_reported(self, planned: Path):
        """A task that may still get a node is named, not silently left out."""
        put(planned, "target_state.yaml", yaml.safe_dump(TARGET | {"capabilities": "pending_decision"}))

        assert "off_task" in readiness(planned).stderr

    def test_a_finding_that_answers_no_live_check_is_reported(self, planned: Path):
        """A mistyped environment gives no result, so the list says so."""
        doc = load(planned, "readiness.yaml")
        good, typo = (f"evidence/readiness/chk_env_task/{env}.yaml" for env in ("DEV", "Dev"))
        doc["meta"] = META | {"sources": {good: "0" * 64, typo: "0" * 64}}
        put(planned, "readiness.yaml", yaml.safe_dump(doc))

        stderr = readiness(planned).stderr

        assert typo in stderr
        assert good not in stderr

    def test_without_readiness_yaml_every_check_is_unknown(self, planned: Path):
        """No findings have been recorded yet."""
        (planned / "data" / "TST" / "readiness.yaml").unlink()

        assert set(pending(planned).values()) == {"unknown"}
