"""Annotate (#45): the TLA-level fields and the infrastructure part have no Lineage map problems."""

from pathlib import Path

from rp_schema.lineage_check import check_lineage
from rp_schema.models import CurrentState, TargetState, TlaInfo

REFERENCE = Path(__file__).parents[3] / "reference"
GROUP = {
    "infrastructure_repos",
    "isolation_zone_repo",
    "on_prem_access_required",
    "target_platform",
    "environments",
    "environment_mapping",
    "regions",
    "infrastructure",
    "networks",
    "workload_identity",
    "key_vault_secrets",
    "data_storage",
    "application_repos",
    "app_config_keys",
    "retired_config",
    "capabilities",
    "integrations",
    "flows",
    "authorization",
    "runtime_profile",
    "deployment",
}


def test_identity_crosswalk_to_is_a_resolving_rule():
    """#55: `identity_crosswalk.to` is stated in `ldap-attribute-map.yaml`."""
    from rp_schema.lineage_check import rule_problem

    origin = TargetState.model_json_schema()["$defs"]["IdentityCrosswalk"]["properties"]["to"]["x-origin"]
    assert origin == {"rule": "ldap-attribute-map.yaml#identity_crosswalk.to"}
    assert rule_problem(REFERENCE, origin["rule"]) is None


def test_group_has_no_lineage_problems():
    """Gaps are counted, not failed."""
    problems = check_lineage(TargetState, CurrentState, TlaInfo, REFERENCE)
    mine = [p for p in problems if p.replace("[", ".").split(".")[0] in GROUP]
    assert mine == []
