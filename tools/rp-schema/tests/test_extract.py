"""Seam: `rp-schema extract <tla> [FILE...] [--all]` (#182)."""

import hashlib
import shutil
from typing import TYPE_CHECKING

import pytest
import yaml
from click.testing import CliRunner
from pytest import param

from rp_schema.cli import cli
from rp_schema.models import SCHEMA_VERSION, CurrentState
from tests.conftest import REFERENCE

from .test_target_state_agent import CURRENT, TLA_INFO

if TYPE_CHECKING:
    from pathlib import Path

CATALOG = {"capabilities": {"security": {}, "directory_lookup": {}, "resilience": {}}}
REPORT = """# Resilience

Body text.

```yaml
capability: resilience
repositories:
  repo1: {applicability: present, activation: active, mechanisms: [hystrix], consumers: [{file: src/Client.java}]}
  repo2: {applicability: absent}
  repo3: {applicability: present, activation: inactive, mechanisms: [hystrix], consumers: [{file: src/Old.java}]}
```
"""
CAP = "evidence/capability-resilience.md"
DIR_CAP = "evidence/capability-directory-lookup.md"
TASK = "evidence/tasks/entra_onboarding/DEV.yaml"
TASK_ENV = {"client_id": "11111111-2222-3333-4444-555555555555", "ticket": "https://x/issues/1"}


def sha(text: str) -> str:
    """SHA-256 of the text, as the ledger records it."""
    return hashlib.sha256(text.encode()).hexdigest()


def put(root: Path, rel: str, text: str) -> None:
    """Write a file under data/TST."""
    path = root / "data" / "TST" / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def load(root: Path, rel: str) -> dict:
    """Read a YAML file under data/TST."""
    return yaml.safe_load((root / "data" / "TST" / rel).read_text(encoding="utf-8"))


def run(root: Path, *args: str):
    """Invoke `rp-schema extract TST`."""
    return CliRunner().invoke(cli, ["extract", "TST", *args, "--root", str(root)])


def snapshot(root: Path) -> dict[Path, str]:
    """Every file under root, with its text."""
    return {p: p.read_text(encoding="utf-8") for p in sorted(root.rglob("*")) if p.is_file()}


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A repo with a catalog and a TLA holding three repositories."""
    (tmp_path / "reference").mkdir()
    (tmp_path / "reference" / "capabilities.yaml").write_text(
        yaml.safe_dump(CATALOG, sort_keys=False), encoding="utf-8"
    )
    for name in ("readiness-checks.yaml", "tasks.yaml"):
        shutil.copy(REFERENCE / name, tmp_path / "reference")
    state = CURRENT | {"repositories": {f"repo{i}": {"url": f"https://x/repo{i}"} for i in (1, 2, 3)}}
    put(tmp_path, "current_state.yaml", yaml.safe_dump(state, sort_keys=False))
    return tmp_path


class TestCapabilityReports:
    def test_capability_report_copies_only_present_active_entries(self, root: Path):
        """Capability report copies only present active entries."""
        put(root, CAP, REPORT)

        result = run(root, CAP)

        assert result.exit_code == 0, result.output

        repos = load(root, "current_state.yaml")["repositories"]
        assert repos["repo1"]["capabilities"] == [
            {"capability": "resilience", "mechanisms": ["hystrix"], "consumers": [{"file": "src/Client.java"}]}
        ]
        assert "capabilities" not in repos["repo2"]
        assert "capabilities" not in repos["repo3"]

    def test_capability_report_is_recorded_in_sources(self, root: Path):
        """Capability report is recorded in sources."""
        put(root, CAP, REPORT)
        run(root, CAP)

        assert load(root, "current_state.yaml")["meta"]["sources"] == {CAP: sha(REPORT)}

    def test_extracted_current_state_validates(self, root: Path):
        """Extracted current state validates."""
        put(root, CAP, REPORT)
        run(root, CAP)
        CurrentState.model_validate(load(root, "current_state.yaml"))

    def test_capabilities_in_a_repository_follow_catalog_order(self, root: Path):
        """Capabilities in a repository follow catalog order."""
        other = REPORT.replace("resilience", "security").replace("hystrix", "oes")
        put(root, "evidence/capability-security.md", other)
        put(root, CAP, REPORT)
        run(root, CAP)
        run(root, "evidence/capability-security.md")

        caps = load(root, "current_state.yaml")["repositories"]["repo1"]["capabilities"]

        assert [c["capability"] for c in caps] == ["security", "resilience"]

    def test_report_with_only_absent_entries_is_still_recorded(self, root: Path):
        """Report with only absent entries is still recorded."""
        text = "```yaml\ncapability: resilience\nrepositories:\n  repo1: {applicability: absent}\n```\n"
        put(root, CAP, text)
        run(root, CAP)

        state = load(root, "current_state.yaml")

        assert state["meta"]["sources"] == {CAP: sha(text)}
        assert "capabilities" not in state["repositories"]["repo1"]


class TestLedger:
    def test_second_run_writes_nothing(self, root: Path):
        """Second run writes nothing."""
        put(root, CAP, REPORT)
        put(root, TASK, yaml.safe_dump(TASK_ENV))

        assert run(root).exit_code == 0

        before = snapshot(root)
        result = run(root)
        assert result.exit_code == 0, result.output
        assert snapshot(root) == before

    def test_no_argument_run_extracts_a_changed_report(self, root: Path):
        """No argument run extracts a changed report."""
        put(root, CAP, REPORT)
        run(root)
        put(root, CAP, REPORT.replace("src/Client.java", "src/Other.java"))
        run(root)

        caps = load(root, "current_state.yaml")["repositories"]["repo1"]["capabilities"]

        assert caps[0]["consumers"] == [{"file": "src/Other.java"}]

    def test_no_argument_run_removes_the_slices_of_a_deleted_report(self, root: Path):
        """No argument run removes the slices of a deleted report."""
        put(root, CAP, REPORT)
        run(root)
        (root / "data" / "TST" / CAP).unlink()

        assert run(root).exit_code == 0

        state = load(root, "current_state.yaml")
        assert "capabilities" not in state["repositories"]["repo1"]
        assert "sources" not in state["meta"]

    def test_deleted_report_keeps_other_capabilities(self, root: Path):
        """Deleted report keeps other capabilities."""
        put(root, CAP, REPORT)
        put(root, "evidence/capability-security.md", REPORT.replace("resilience", "security"))
        run(root)
        (root / "data" / "TST" / CAP).unlink()
        run(root)

        caps = load(root, "current_state.yaml")["repositories"]["repo1"]["capabilities"]

        assert [c["capability"] for c in caps] == ["security"]

    def test_hash_disagreement_between_outputs_triggers_extraction(self, root: Path):
        """Hash disagreement between outputs triggers extraction."""
        put(root, CAP, REPORT)
        run(root)
        info = TLA_INFO | {"meta": {"schema_version": SCHEMA_VERSION, "sources": {CAP: "0" * 64}}}
        put(root, "tla_info.yaml", yaml.safe_dump(info))
        run(root)

        assert load(root, "tla_info.yaml")["meta"].get("sources") is None
        assert load(root, "current_state.yaml")["meta"]["sources"] == {CAP: sha(REPORT)}

    def test_unrelated_sources_are_left_alone(self, root: Path):
        """Unrelated sources are left alone."""
        put(root, CAP, REPORT)
        info = TLA_INFO | {"meta": {"schema_version": SCHEMA_VERSION, "sources": {"evidence/sdd.md": "abc"}}}
        put(root, "tla_info.yaml", yaml.safe_dump(info))
        run(root)

        assert load(root, "tla_info.yaml") == info

    def test_all_rebuilds_slices_the_ledger_says_are_current(self, root: Path):
        """All rebuilds slices the ledger says are current."""
        put(root, CAP, REPORT)
        run(root)
        state = load(root, "current_state.yaml")
        state["repositories"]["repo1"]["capabilities"][0]["mechanisms"] = ["tampered"]
        put(root, "current_state.yaml", yaml.safe_dump(state, sort_keys=False))
        run(root)

        assert load(root, "current_state.yaml")["repositories"]["repo1"]["capabilities"][0]["mechanisms"] == [
            "tampered"
        ]

        run(root, "--all")
        assert load(root, "current_state.yaml")["repositories"]["repo1"]["capabilities"][0]["mechanisms"] == [
            "hystrix"
        ]


class TestTaskEvidence:
    def test_task_evidence_creates_task_results(self, root: Path):
        """Task evidence creates task results."""
        text = yaml.safe_dump(TASK_ENV)
        put(root, TASK, text)

        result = run(root, TASK)

        assert result.exit_code == 0, result.output
        assert load(root, "task_results/entra_onboarding.yaml") == {
            "meta": {"schema_version": SCHEMA_VERSION, "sources": {TASK: sha(text)}},
            "environments": {"DEV": TASK_ENV},
        }

    def test_mirror_repo_evidence_is_keyed_by_repository(self, root: Path):
        """A repository-scoped task's results are keyed by repository (#281)."""
        value = {"image": "registry.example.com:5000/tst/repo1", "ticket": "https://x/issues/1"}
        rel = "evidence/tasks/mirror_repo/repo1.yaml"
        put(root, rel, yaml.safe_dump(value))

        result = run(root)

        assert result.exit_code == 0, result.output
        results = load(root, "task_results/mirror_repo.yaml")
        assert results["repositories"] == {"repo1": value}
        assert list(results["meta"]["sources"]) == [rel]

    @pytest.mark.parametrize(
        "text",
        [
            param("- a\n", id="not-a-mapping"),
            param("ticket: https://x/1\n", id="no-image"),
            param("{image: null, ticket: https://x/1}\n", id="null-image"),
            param("{image: 'registry/tst/repo1:1.0', ticket: https://x/1}\n", id="tagged"),
            param("{image: 'registry/tst/repo1@sha256:ab', ticket: https://x/1}\n", id="digest"),
            param("{image: repo1, ticket: https://x/1}\n", id="no-registry"),
        ],
    )
    def test_malformed_mirror_repo_evidence_is_reported(self, root: Path, text: str):
        """A malformed result is reported and nothing is written."""
        put(root, "evidence/tasks/mirror_repo/repo1.yaml", text)
        before = snapshot(root)

        result = run(root)

        assert result.exit_code == 1
        assert "not a mirror_repo result" in result.output
        assert snapshot(root) == before

    def test_task_evidence_keeps_other_environments(self, root: Path):
        """Task evidence keeps other environments."""
        put(root, TASK, yaml.safe_dump(TASK_ENV))
        put(root, "evidence/tasks/entra_onboarding/UAT.yaml", yaml.safe_dump(TASK_ENV | {"client_id": "uat"}))
        run(root)
        (root / "data" / "TST" / TASK).unlink()
        run(root)

        results = load(root, "task_results/entra_onboarding.yaml")

        assert list(results["environments"]) == ["UAT"]
        assert list(results["meta"]["sources"]) == ["evidence/tasks/entra_onboarding/UAT.yaml"]

    @pytest.mark.parametrize(
        ("rel", "text", "message"),
        [
            param("evidence/tasks/nope/DEV.yaml", "a: 1\n", "nope", id="unknown-task-id"),
            param(TASK, "client_id: 1\n", "entra_onboarding", id="invalid-task-values"),
            param(TASK, "- a\n", "entra_onboarding", id="task-not-a-mapping"),
            param(TASK, ":\n  - [", "entra_onboarding", id="task-not-yaml"),
            param("evidence/sdd.md", "text", "extraction skill", id="non-deterministic-path"),
            param(CAP, "no block", "YAML block", id="no-yaml-block"),
            param(CAP, "```yaml\n- a\n```\n", "mapping", id="block-not-a-mapping"),
            param(CAP, "```yaml\ncapability: resilience\nrepositories:\n```\n", "repositories", id="repos-null"),
            param(CAP, "```yaml\ncapability: resilience\nrepositories: x\n```\n", "repositories", id="repos-scalar"),
            param(CAP, "```yaml\ncapability: resilience\nrepositories: {repo1: x}\n```\n", "repo1", id="entry-scalar"),
            param(
                CAP,
                "```yaml\ncapability: resilience\nrepositories: {ghost: {applicability: absent}}\n```\n",
                "inventory extraction",
                id="unknown-repository",
            ),
            param(
                CAP,
                "```yaml\ncapability: security\nrepositories: {repo1: {applicability: absent}}\n```\n",
                "capability-security",
                id="capability-id-differs-from-file-name",
            ),
            param(
                "evidence/capability-nope.md",
                "```yaml\ncapability: nope\nrepositories: {}\n```\n",
                "catalog",
                id="capability-not-in-catalog",
            ),
            param(
                CAP,
                "```yaml\ncapability: resilience\nrepositories: {repo1: {applicability: present, activation: active}}\n```",  # ruff: ignore[line-too-long]
                "repo1",
                id="present-without-mechanisms",
            ),
        ],
    )
    def test_bad_evidence_fails_and_writes_nothing(self, root: Path, rel: str, text: str, message: str):
        """Bad evidence fails and writes nothing."""
        put(root, DIR_CAP, REPORT.replace("resilience", "directory_lookup"))  # valid, so a partial write would show
        put(root, rel, text)
        before = snapshot(root)

        result = run(root, DIR_CAP, rel)

        assert result.exit_code == 1
        assert message in result.output
        assert snapshot(root) == before

    def test_no_argument_run_fails_on_bad_evidence_and_writes_nothing(self, root: Path):
        """No argument run fails on bad evidence and writes nothing."""
        put(root, CAP, REPORT)
        put(root, "evidence/tasks/nope/DEV.yaml", "a: 1\n")
        before = snapshot(root)

        assert run(root).exit_code == 1
        assert snapshot(root) == before


class TestExtractFailures:
    @pytest.mark.parametrize("version", [param(SCHEMA_VERSION - 1, id="older"), param(SCHEMA_VERSION + 1, id="newer")])
    def test_refuses_a_schema_version_other_than_current(self, root: Path, version: int):
        """Refuses a schema version other than current."""
        state = load(root, "current_state.yaml")
        state["meta"]["schema_version"] = version
        put(root, "current_state.yaml", yaml.safe_dump(state, sort_keys=False))
        put(root, CAP, REPORT)
        before = snapshot(root)

        result = run(root, CAP)

        assert result.exit_code == 1
        assert ("migrate" if version < SCHEMA_VERSION else "newer") in result.output
        assert snapshot(root) == before

    @pytest.mark.parametrize("args", [(), (CAP,)])
    def test_reports_wait_for_current_state_and_still_mark_investigations_done(self, root: Path, args):
        """current_state.yaml is built only once every investigation is done (#260)."""
        tla = root / "data" / "TST"
        state = (tla / "current_state.yaml").read_text()
        (tla / "current_state.yaml").unlink()
        put(root, "tla_info.yaml", yaml.safe_dump(TLA_INFO))
        put(root, CAP, REPORT)

        result = run(root, *args)

        assert result.exit_code == 0, result.output
        assert not (tla / "current_state.yaml").exists()
        checks = load(root, "readiness.yaml")["checks"]
        assert {"status": "done"} in checks.values()

        (tla / "current_state.yaml").write_text(state)
        result = run(root)

        assert result.exit_code == 0, result.output
        repos = load(root, "current_state.yaml")["repositories"]
        assert repos["repo1"]["capabilities"][0]["capability"] == "resilience"

    def test_a_malformed_report_fails_while_current_state_is_missing(self, root: Path):
        (root / "data" / "TST" / "current_state.yaml").unlink()
        put(root, CAP, "no yaml block")

        result = run(root)

        assert result.exit_code == 1
        assert CAP in result.output

    @pytest.mark.parametrize(
        "catalog",
        [
            param("capabilities: abc\n", id="capabilities-scalar"),
            param("capabilities:\n", id="capabilities-null"),
            param("- a\n", id="top-level-list"),
            param(":\n  - [", id="unparsable"),
        ],
    )
    def test_malformed_catalog_fails_and_writes_nothing(self, root: Path, catalog: str):
        """A catalog whose `capabilities` is not a mapping is refused."""
        (root / "reference" / "capabilities.yaml").write_text(catalog, encoding="utf-8")
        put(root, CAP, REPORT)
        before = snapshot(root)

        result = run(root, CAP)

        assert result.exit_code == 1
        assert "catalog" in result.output
        assert snapshot(root) == before

    @pytest.mark.parametrize(
        "sources",
        [
            param("x", id="scalar"),
            param({CAP: ["h"]}, id="list-value"),
            param({CAP: None}, id="null-value"),
            param([CAP], id="top-level-list"),
        ],
    )
    def test_malformed_sources_are_treated_as_unrecorded(self, root: Path, sources: object):
        """A `meta.sources` that is not a map of strings does not crash; the evidence is extracted."""
        state = load(root, "current_state.yaml")
        state["meta"]["sources"] = sources
        put(root, "current_state.yaml", yaml.safe_dump(state, sort_keys=False))
        put(root, CAP, REPORT)

        assert run(root).exit_code == 0
        assert load(root, "current_state.yaml")["meta"]["sources"] == {CAP: sha(REPORT)}

    def test_deleted_task_evidence_without_a_results_file_writes_nothing(self, root: Path):
        """Naming deleted task evidence that was never extracted fails; recorded elsewhere it creates no file."""
        info = TLA_INFO | {"meta": {"schema_version": SCHEMA_VERSION, "sources": {TASK: "0" * 64}}}
        put(root, "tla_info.yaml", yaml.safe_dump(info))

        assert run(root).exit_code == 0
        assert not (root / "data" / "TST" / "task_results").exists()
        assert "sources" not in load(root, "tla_info.yaml")["meta"]

    def test_all_with_files_is_a_usage_error(self, root: Path):
        """All with files is a usage error."""
        assert run(root, "--all", CAP).exit_code == 2

    def test_evidence_that_is_not_utf8_is_reported_and_writes_nothing(self, root: Path):
        """An unreadable report is named, not a traceback."""
        put(root, CAP, "")
        (root / "data" / "TST" / CAP).write_bytes(b"\xff")
        before = (root / "data" / "TST" / "current_state.yaml").read_bytes()

        result = run(root)

        assert result.exit_code == 1
        assert f"{CAP}: cannot read" in result.output
        assert (root / "data" / "TST" / "current_state.yaml").read_bytes() == before

    def test_a_broken_versioned_file_is_reported(self, root: Path):
        """Unparsable YAML is named, not a traceback."""
        put(root, "current_state.yaml", "a: [")

        result = run(root)

        assert result.exit_code == 1
        assert "current_state.yaml: Failed to read" in result.output
