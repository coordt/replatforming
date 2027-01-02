"""Seam: `rp-schema migrate` via cli (ADR 0020). SCHEMA_VERSION is 1, so fixture hops are v0_to_v1."""

import json

import pytest
import yaml
from click.testing import CliRunner
from pytest import param

from rp_schema.cli import cli
from rp_schema.migrate.runner import MigrationError, file_version, migrate_dataset

TLA = {
    "meta": {"schema_version": 1},
    "tla": "abc",
    "apm_id": "APM1",
    "business_unit": "Bu",
    "business_unit_abbr": "B",
    "cost_center": 1,
    "dr_tier": 1,
    "app_owner": "o",
    "app_architect": "a",
    "health_notifications": [],
    "application_repos": {},
    "infrastructure_repos": ["https://x/apm1-abc-infrastructure"],
    "isolation_zone_repo": "https://x/apm1-abc-isolation-zone",
    "target_regions": "unknown",
    "on_prem_access_required": "unknown",
}
DECISIONS = {"meta": {"schema_version": 1}, "suggestions": {}, "answers": {}}

# Fixture hop: renames business_unit -> bu in the "old" layout.
HOP = """
def migrate(file_type, doc):
    if file_type == "tla_info":
        doc["business_unit"] = doc.pop("bu")
    return doc
"""


def at_v0(doc, **renames):
    """A copy of `doc` stamped at version 0, with each `new=old` field renamed back to `old`."""
    d = json.loads(json.dumps(doc))
    d["meta"]["schema_version"] = 0
    for new, old in renames.items():
        d[old] = d.pop(new)
    return d


def setup(tmp_path, decisions=None, hop=HOP):
    """A dataset at version 0 plus a `v0_to_v1` hop; returns the dataset directory."""
    ds = tmp_path / "data" / "abc"
    (ds / "decisions").mkdir(parents=True)
    (ds / "tla_info.yaml").write_text(yaml.safe_dump(at_v0(TLA, business_unit="bu"), sort_keys=False))
    (ds / "decisions" / "config.json").write_text(json.dumps(decisions or at_v0(DECISIONS)) + "\n")
    (tmp_path / "migrations").mkdir()
    if hop:
        (tmp_path / "migrations" / "v0_to_v1.py").write_text(hop)
    return ds


def run(tmp_path, *extra):
    """Run `rp-schema migrate` on `tmp_path` and return the exit code; an uncaught exception fails the test.

    CliRunner reports a crash as exit 1 too, so a failure must be the command's own clean exit.
    """
    result = CliRunner().invoke(cli, ["migrate", "--root", str(tmp_path), *extra])
    assert result.exception is None or isinstance(result.exception, SystemExit), repr(result.exception)
    return result.exit_code


def snapshot(ds):
    """Every file under `ds` mapped to its text."""
    return {p: p.read_text() for p in ds.rglob("*") if p.is_file()}


def recording_hop(n, log):
    """A `v{n}_to_v{n+1}` hop that appends `v{n}:<file_type>:<starting version>` to `log`."""
    rename = HOP.split("\n", 2)[2] if n == 0 else "    return doc\n"  # v0 keeps the bu rename
    return (
        f"def migrate(file_type, doc):\n"
        f"    with open({str(log)!r}, 'a') as f:\n"
        f'        f.write(f\'v{n}:{{file_type}}:{{doc["meta"]["schema_version"]}}\\n\')\n'
        f"{rename}"
    )


def plan_at_v0(cyclic=False):
    """A two-node plan at version 0; `cyclic` adds the edge back from b to a."""
    b = {"task_id": "b", "status": "complete"}
    if cyclic:
        b["requires"] = [{"node": {"task_id": "a"}, "kind": "requires"}]
    a = {"task_id": "a", "status": "planned", "requires": [{"node": {"task_id": "b"}, "kind": "requires"}]}
    return {"meta": {"schema_version": 0}, "nodes": [a, b]}


class TestMigrate:
    def test_hops_stamps_and_writes_every_file(self, tmp_path):
        """Hops stamps and writes every file."""
        ds = setup(tmp_path)

        assert run(tmp_path) == 0

        tla = yaml.safe_load((ds / "tla_info.yaml").read_text())
        assert tla["business_unit"] == "Bu" and "bu" not in tla
        assert tla["meta"]["schema_version"] == 1
        assert json.loads((ds / "decisions" / "config.json").read_text())["meta"]["schema_version"] == 1

    def test_idempotent_second_run_changes_nothing(self, tmp_path):
        """Idempotent second run changes nothing."""
        ds = setup(tmp_path)
        run(tmp_path)
        before = snapshot(ds)

        assert run(tmp_path) == 0
        assert snapshot(ds) == before

    def test_dataset_untouched_when_any_file_fails_validation(self, tmp_path):
        """Dataset untouched when any file fails validation."""
        ds = setup(tmp_path, decisions=at_v0(DECISIONS) | {"surprise": 1})
        before = snapshot(ds)

        assert run(tmp_path) == 1
        assert snapshot(ds) == before

    def test_newer_version_is_an_error(self, tmp_path):
        """Newer version is an error."""
        ds = setup(tmp_path, decisions={"meta": {"schema_version": 2}, "suggestions": {}, "answers": {}})
        before = snapshot(ds)

        assert run(tmp_path) == 1
        assert snapshot(ds) == before

    def test_missing_hop_is_an_error_and_writes_nothing(self, tmp_path):
        """Missing hop is an error and writes nothing."""
        ds = setup(tmp_path, hop=None)
        before = snapshot(ds)

        assert run(tmp_path) == 1
        assert snapshot(ds) == before

    def test_unloadable_hop_is_a_migration_error(self, tmp_path, monkeypatch):
        """Unloadable hop is a migration error."""
        setup(tmp_path)
        monkeypatch.setattr("importlib.util.spec_from_file_location", lambda *a, **k: None)

        assert run(tmp_path) == 1

    def test_non_integer_version_is_an_error(self, tmp_path):
        """Non integer version is an error."""
        setup(tmp_path, decisions={"meta": {"schema_version": "1.0"}, "suggestions": {}, "answers": {}})

        assert run(tmp_path) == 1

    def test_dataset_flag_limits_scope(self, tmp_path):
        """Dataset flag limits scope."""
        ds = setup(tmp_path)
        other = tmp_path / "data" / "other"
        other.mkdir()
        (other / "tla_info.yaml").write_text(yaml.safe_dump(at_v0(TLA, business_unit="bu"), sort_keys=False))
        before = snapshot(other)

        assert run(tmp_path, "--dataset", "abc") == 0
        assert snapshot(other) == before
        assert yaml.safe_load((ds / "tla_info.yaml").read_text())["meta"]["schema_version"] == 1

    def test_multi_hop_chain_runs_each_file_from_its_own_version(self, tmp_path):
        """Multi hop chain runs each file from its own version."""
        ds = setup(tmp_path)  # tla at v0, decisions/config.json at v0
        cur = json.loads((ds / "decisions" / "config.json").read_text()) | {"meta": {"schema_version": 1}}
        (ds / "decisions" / "later.json").write_text(json.dumps(cur))  # already at v1
        log = tmp_path / "hops.log"
        for n in (0, 1):
            (tmp_path / "migrations" / f"v{n}_to_v{n + 1}.py").write_text(recording_hop(n, log))

        written = migrate_dataset(ds, tmp_path / "migrations", 2)

        assert log.read_text().splitlines() == [
            "v0:tla_info:0",
            "v1:tla_info:0",
            "v0:decisions:0",
            "v1:decisions:0",
            "v1:decisions:1",  # later.json skips v0_to_v1
        ]
        assert len(written) == 3
        assert yaml.safe_load((ds / "tla_info.yaml").read_text())["meta"]["schema_version"] == 2

    def test_target_state_and_evidence_are_untouched(self, tmp_path):
        """Target state and evidence are untouched."""
        ds = setup(tmp_path)
        (ds / "target_state.yaml").write_text("meta: {schema_version: 0}\n")
        (ds / "evidence").mkdir()
        (ds / "evidence" / "n.yaml").write_text("meta: {schema_version: 0}\n")

        assert run(tmp_path) == 0
        assert (ds / "target_state.yaml").read_text() == "meta: {schema_version: 0}\n"
        assert (ds / "evidence" / "n.yaml").read_text() == "meta: {schema_version: 0}\n"

    def test_task_results_files_are_migrated_and_validated(self, tmp_path):
        """A task results file is a versioned file: hopped, stamped and validated with the rest."""
        ds = setup(tmp_path)
        (ds / "task_results").mkdir()
        entra = {"meta": {"schema_version": 0}, "environments": {"DEV": {"client_id": "c", "ticket": "https://t/1"}}}
        (ds / "task_results" / "entra_onboarding.yaml").write_text(yaml.safe_dump(entra))

        assert run(tmp_path) == 0
        assert (
            yaml.safe_load((ds / "task_results" / "entra_onboarding.yaml").read_text())["meta"]["schema_version"] == 1
        )

        entra["environments"]["DEV"]["surprise"] = 1
        (ds / "task_results" / "entra_onboarding.yaml").write_text(yaml.safe_dump(entra))
        assert run(tmp_path) == 1

    def test_plan_file_is_migrated_and_stamped(self, tmp_path):
        """plan.yaml is a versioned file: hopped and stamped with the rest."""
        ds = setup(tmp_path)
        (ds / "plan.yaml").write_text(yaml.safe_dump(plan_at_v0()))

        assert run(tmp_path) == 0

        assert yaml.safe_load((ds / "plan.yaml").read_text())["meta"]["schema_version"] == 1

    def test_invalid_plan_file_fails_the_migration_and_writes_nothing(self, tmp_path):
        """plan.yaml is validated after hopping: a cyclic plan fails the whole dataset."""
        ds = setup(tmp_path)
        (ds / "plan.yaml").write_text(yaml.safe_dump(plan_at_v0(cyclic=True)))
        before = snapshot(ds)

        assert run(tmp_path) == 1

        assert snapshot(ds) == before


class TestFileVersion:
    @pytest.mark.parametrize(
        "meta",
        [
            param(None, id="null"),
            param("1", id="string"),
            param([1], id="list"),
            param(True, id="true"),
            param(1.0, id="float"),
            param({}, id="empty-mapping"),
            param({"schema_version": True}, id="version-true"),
            param({"schema_version": None}, id="version-null"),
        ],
    )
    def test_file_version_rejects_malformed_meta(self, meta):
        """`file_version`, shared by `migrate` and `check`, rejects any meta without an unquoted integer version."""
        with pytest.raises(MigrationError, match="not an integer"):
            file_version({"meta": meta})

    def test_malformed_file_meta_is_an_error_not_a_crash(self, tmp_path):
        """`migrate` turns a malformed meta into a clean exit and writes nothing."""
        ds = setup(tmp_path)
        (ds / "decisions" / "config.json").write_text(json.dumps({"meta": None, "suggestions": {}, "answers": {}}))
        before = snapshot(ds)

        assert run(tmp_path) == 1
        assert snapshot(ds) == before

    @pytest.mark.parametrize(
        "raw",
        [
            param(b"a: [", id="unparsable"),
            param(b"\xff", id="not-utf8"),
            param(b"!!int ''", id="scalar-not-fitting-its-tag"),
            param(b"", id="empty"),
        ],
    )
    def test_a_broken_file_fails_its_dataset_and_the_next_still_migrates(self, tmp_path, raw):
        """One bad file is reported, not a traceback that ends the run."""
        good = setup(tmp_path)
        bad = tmp_path / "data" / "aaa"  # migrated first
        bad.mkdir()
        (bad / "tla_info.yaml").write_bytes(raw)

        result = CliRunner().invoke(cli, ["migrate", "--root", str(tmp_path)])

        assert result.exit_code == 1
        assert "aaa: FAILED" in result.output
        assert yaml.safe_load((good / "tla_info.yaml").read_text())["meta"]["schema_version"] == 1

    def test_an_unknown_dataset_is_an_error(self, tmp_path):
        """A mistyped name must not read as nothing to migrate."""
        setup(tmp_path)

        assert run(tmp_path, "--dataset", "abcc") == 1


@pytest.mark.parametrize("args", [["migrate", "--dataset", "typo"], ["extract", "typo"]], ids=["migrate", "extract"])
def test_a_tla_that_does_not_exist_is_an_error(tmp_path, args):
    """A mistyped TLA name must not report success."""
    result = CliRunner().invoke(cli, [*args, "--root", str(tmp_path)])

    assert result.exit_code == 1
    assert "typo: no such TLA" in result.output
