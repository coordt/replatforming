"""Seam: `check_capabilities(...)`, the shape check of `reference/capabilities.yaml` (ADR 0022)."""

import pytest
import yaml
from pytest import param

from rp_schema.lineage_check import check_capabilities
from tests.conftest import REFERENCE

GOOD = {
    "description": "Looks up users.",
    "investigation": "investigation/capability-directory-lookup.md",
    "detects": ["ldap"],
    "suggestion": {"disposition": "replace", "mechanism": "microsoft_graph"},
    "retire": {"transformations": []},
    "mechanisms": {"microsoft_graph": {"transformations": []}},
}


def run(tmp_path, raw):
    """Write `raw` (text or a document) as `capabilities.yaml` and check it."""
    (tmp_path / "capabilities.yaml").write_text(raw if isinstance(raw, str) else yaml.safe_dump(raw))
    return check_capabilities(tmp_path)


class TestCheck:
    def test_repo_catalog_passes(self):
        """The real catalog in `reference/` has no problems."""
        assert check_capabilities(REFERENCE) == []

    def test_repo_catalog_names_each_capability_outcome_task(self):
        """The mechanisms with a task list it; `retire` and the other mechanisms stay empty (#187, #294)."""
        catalog = yaml.safe_load((REFERENCE / "capabilities.yaml").read_text())["capabilities"]

        filled = {
            f"{name}/{outcome}": entry["transformations"]
            for name, capability in catalog.items()
            for outcome, entry in [("retire", capability["retire"]), *capability["mechanisms"].items()]
            if entry["transformations"]
        }

        assert filled == {
            "security/entra_id": ["authz_replacement"],
            "directory_lookup/microsoft_graph": ["ldap_to_graph"],
            "service_discovery/kubernetes_dns": ["eureka_replacement"],
            "configuration_loading/platform_config": ["config_management", "secret_management"],
            "application_logging/console": ["logging_update"],
            "health_reporting/probe_endpoints": ["probes_update"],
        }

    def test_good_entry_passes(self, tmp_path):
        """A well-formed entry has no problems."""
        assert run(tmp_path, {"capabilities": {"directory_lookup": GOOD}}) == []

    def test_malformed_catalog_is_reported(self, tmp_path):
        """No `mechanisms`, a contract for an unknown mechanism, and a null `detects`."""
        doc = {
            "capabilities": {
                "directory_lookup": {k: v for k, v in GOOD.items() if k != "mechanisms"} | {"detects": None},
            },
            "contracts": {"directory_lookup": {"ghost": [{"setting": "x"}]}},
        }

        problems = run(tmp_path, doc)

        assert any("detects" in p for p in problems), problems
        assert any("mechanisms needs a mapping" in p for p in problems), problems
        assert any("contracts.directory_lookup.ghost" in p for p in problems), problems
        assert any("suggestion mechanism" in p for p in problems), problems

    @pytest.mark.parametrize(
        "raw",
        [
            param("", id="empty-file"),
            param("[1]", id="top-level-list"),
            param("capabilities: x", id="capabilities-scalar"),
            param("capabilities: {a: null}", id="capability-null"),
            param("capabilities: {a: {}}\ncontracts: [1]", id="contracts-list"),
            param(": :", id="unparsable"),
        ],
    )
    def test_malformed_never_raises(self, tmp_path, raw):
        """Malformed input is reported as problems, never raised."""
        assert run(tmp_path, raw)

    def test_missing_file_is_reported(self, tmp_path):
        """A missing catalog is one problem."""
        assert check_capabilities(tmp_path) == ["capabilities.yaml: cannot read: FileNotFoundError"]


def test_every_capability_investigation_points_to_the_shared_rules():
    """Each skill follows the same rules for doubtful cases, and looks for every mechanism in `detects` (#270)."""
    catalog = yaml.safe_load((REFERENCE / "capabilities.yaml").read_text())["capabilities"]

    for name, capability in catalog.items():
        skill = (REFERENCE.parent / "skills" / capability["investigation"]).read_text()
        assert "](capability-rules.md)" in skill, name
        assert [m for m in capability["detects"] if f"`{m}`" not in skill] == [], name
