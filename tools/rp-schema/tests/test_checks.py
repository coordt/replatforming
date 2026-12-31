# ruff: file-ignore[undocumented-public-function]
"""Seam: `run_checks(dtype, items, Inputs)`: every catalog check passes, fails and tolerates malformed input (#261)."""

import pytest
from pytest import param

from rp_schema.checks import CHECKS, Inputs, run_checks
from rp_schema.models import DecisionFile
from rp_schema.planner import check_inputs, decision_status, load_catalogs
from tests.conftest import REFERENCE

from .test_target_state_agent import answered

CATALOG = load_catalogs(REFERENCE)


def platform(name="ckp", envs=("DEV",)):
    item = {"target_platform": name, "environments": list(envs), "environment_mapping": {e: e.lower() for e in envs}}
    return {"target_platform": {"target_platform.TST": item}}


MIGRATES = {"will_migrate": {"will_migrate.r": {"will_migrate": True}}}
NETWORKS = {"ckp_cluster": {"BU": {"DEV": [{"name": "c1"}]}}}
CONFIGURATIONS = {"configurations": {"core": {"requires": []}, "aks": {"requires": ["core"]}}}
CONTRACTS = {"contracts": {"directory_lookup": {"microsoft_graph": [{"setting": "host", "required": True}]}}}
REPLACE = {"disposition": "replace", "mechanism": "microsoft_graph"}


def repos(**fields):
    return {"repositories": {"r": fields}}


def lookup(target):
    return {"ldap_attributes": {"ldap_attributes.r.a": {"disposition": "approved_directory_lookup", "target": target}}}


def sidecar(*types):
    return {"deployment": {"dev": {"r": [{"sidecars": [{"process_types": list(types)}]}]}}}


def role(path, name):
    return {"disposition": "app_role", "oes_path": path, "app_role": name}


def one(iid, **fields):
    return {iid: fields}


def workload(**fields):
    return {"name": "w", "process_type": "web", "ports": [8080]} | fields


def deploy(*workloads):
    return one("deployment.DEV.r", workloads=list(workloads))


def kept(**repo):
    return Inputs(target={"application_repos": {"r": repo}})


def networks(**decided):
    return Inputs(decided=decided, reference={"networks.yaml": NETWORKS})


def configurations(**kw):
    return Inputs(reference={"infrastructure-configurations.yaml": CONFIGURATIONS}, **kw)


NO = one("will_migrate.r", will_migrate=False)
BU = {"business_unit": one("business_unit.TST", business_unit_abbr="BU")}
SECRET = one("config.r.a", destination="key_vault_secret", target_name="n")
CONTRACT = Inputs(
    decided={"capability_disposition": {"capability_disposition.directory_lookup": REPLACE}},
    reference={"capabilities.yaml": CONTRACTS},
)


def with_raised(given, **raised):
    return given._replace(raised=raised)


# check id: (passing items, its inputs), (failing items, its inputs)
CASES = {
    "will_migrate_false_kept": (
        (NO, kept(will_migrate=False)),
        (NO, kept(will_migrate=False, mirror_repo_url="create")),
    ),
    "target_platform_mapping_keys": (
        (one("t", environments=["DEV"], environment_mapping={"DEV": "new"}), Inputs()),
        (one("t", environments=["DEV"], environment_mapping={"UAT": "new"}), Inputs()),
    ),
    "target_platform_mapping_values": (
        (one("t", environment_mapping={"DEV": "new", "UAT": "uat"}), Inputs(current={"environments": ["uat"]})),
        (one("t", environment_mapping={"UAT": "qa"}), Inputs(current={"environments": ["uat"]})),
    ),
    "business_unit_in_networks": (
        (one("b", business_unit_abbr="BU"), networks(**platform())),
        (one("b", business_unit_abbr="NOPE"), networks(**platform())),
    ),
    "ckp_cluster_candidate": (
        (one("ckp_cluster.DEV", ckp_cluster="c1"), networks(**BU)),
        (one("ckp_cluster.DEV", ckp_cluster="c2"), networks(**BU)),
    ),
    "config_target_name_unique": (
        (SECRET | one("config.s.a", destination="key_vault_secret", target_name="n"), Inputs()),
        (SECRET | one("config.r.b", destination="app_config", target_name="n"), Inputs()),
    ),
    "config_remove_has_reason": (
        (
            one("config.r.a", repository="r", name="a", destination="remove"),
            Inputs(current=repos(config_items=[{"name": "a", "consumers": [{"capability": "security"}]}])),
        ),
        (
            one("config.r.a", repository="r", name="a", destination="remove"),
            Inputs(current=repos(config_items=[{"name": "a", "consumers": [{"file": "A.java"}]}])),
        ),
    ),
    "config_capability_settings": (
        ({}, with_raised(CONTRACT, config={"config.r.host"})),
        ({}, with_raised(CONTRACT, config={"config.r.other"})),
    ),
    "config_every_current_record": (
        ({}, Inputs(current=repos(config_items=[{"name": "a"}]), decided=MIGRATES, raised={"config": {"config.r.a"}})),
        ({}, Inputs(current=repos(config_items=[{"name": "a"}]), decided=MIGRATES, raised={"config": set()})),
    ),
    "ldap_attributes_have_items": (
        (
            {},
            Inputs(
                current=repos(ldap_lookups=[{"attributes_consumed": ["a"]}]),
                decided=MIGRATES,
                raised={"ldap_attributes": {"ldap_attributes.r.a"}},
            ),
        ),
        (
            {},
            Inputs(
                current=repos(ldap_lookups=[{"attributes_consumed": ["a"]}]),
                decided=MIGRATES,
                raised={"ldap_attributes": set()},
            ),
        ),
    ),
    "graph_access_identity_type": (
        (one("g", calling_identity={"type": "user_assigned"}), Inputs(decided=platform("aca"))),
        (one("g", calling_identity={"type": "user_assigned"}), Inputs(decided=platform("ckp"))),
    ),
    "graph_access_user_read_all": (
        (one("g", permissions=["User.ReadBasic.All"]), Inputs(decided=lookup("mail"))),
        (one("g", permissions=["User.ReadBasic.All"]), Inputs(decided=lookup("department"))),
    ),
    "app_roles_distinct_oes_paths": (
        ({"a": role("x/a", "X.A"), "b": role("x/b", "X.B")}, Inputs()),
        ({"a": role("x/a", "X.A"), "b": role("x/b", "X.A")}, Inputs()),
    ),
    "app_roles_same_oes_path": (
        ({"a": role("x/a", "X.A"), "b": role("x/a", "X.A")}, Inputs()),
        ({"a": role("x/a", "X.A"), "b": {"disposition": "drop", "oes_path": "x/a"}}, Inputs()),
    ),
    "token_contract_required_roles": (
        (one("t", required_roles=["X.A"]), Inputs(decided={"app_roles": {"a": role("x/a", "X.A")}})),
        (one("t", required_roles=["X.B"]), Inputs(decided={"app_roles": {"a": role("x/a", "X.A")}})),
    ),
    "infrastructure_every_configuration": (
        (
            {},
            configurations(
                raised={
                    "infrastructure_configurations": {
                        "infrastructure_configurations.core",
                        "infrastructure_configurations.aks",
                    }
                }
            ),
        ),
        ({}, configurations(raised={"infrastructure_configurations": {"infrastructure_configurations.core"}})),
    ),
    "infrastructure_requires_closed": (
        (
            {
                "infrastructure_configurations.aks": {"needed": True},
                "infrastructure_configurations.core": {"needed": True},
            },
            configurations(),
        ),
        (
            {
                "infrastructure_configurations.aks": {"needed": True},
                "infrastructure_configurations.core": {"needed": False},
            },
            configurations(),
        ),
    ),
    "infrastructure_platform_cluster": (
        (one("infrastructure_configurations.aks", needed=True), Inputs(decided=platform("ckp"))),
        (one("infrastructure_configurations.aca", needed=True), Inputs(decided=platform("ckp"))),
    ),
    "deployment_ports": (
        (deploy(workload(probes={"liveness": {"port": 8080}}, ingress={"service_port": 8080})), Inputs()),
        (deploy(workload(probes={"liveness": {"port": 9000}})), Inputs()),
    ),
    "deployment_ingress_service_port": (
        (deploy(workload(ingress={"service_port": 8080})), Inputs()),
        (deploy(workload(ingress={"host": "h"})), Inputs()),
    ),
    "deployment_sidecar_process_types": (
        (deploy(workload()), Inputs(current=sidecar("web"), decided=platform())),
        (deploy(workload()), Inputs(current=sidecar("worker"), decided=platform())),
    ),
    "deployment_unique_workload_names": (
        (deploy(workload(), workload(name="x")), Inputs()),
        (deploy(workload(), workload()), Inputs()),
    ),
    "integrations_destination_environments": (
        (one("integrations.a", destinations={"DEV": {}}), Inputs(decided=platform())),
        (one("integrations.a", destinations={"QA": {}}), Inputs(decided=platform())),
    ),
    "runtime_profile_autoscaling_order": (
        (one("r", autoscaling={"min": 1, "max": 2}), Inputs()),
        (one("r", autoscaling={"min": 3, "max": 2}), Inputs()),
    ),
    "runtime_profile_regions": (
        (one("r", by_region={"e": {}}), Inputs(target={"regions": ["e"]})),
        (one("r", by_region={"m": {}}), Inputs(target={"regions": ["e"]})),
    ),
}


def failures(cid, items, given):
    did = next(d for d, t in CATALOG.decision_types.items() if any(c["id"] == cid for c in t.get("checks") or []))
    entry = next(c for c in CATALOG.decision_types[did]["checks"] if c["id"] == cid)
    return run_checks({"checks": [entry]}, items, given)[0]


def test_every_catalog_check_has_a_function_and_a_case():
    ids = {c["id"] for t in CATALOG.decision_types.values() for c in t.get("checks") or []}

    assert ids == set(CHECKS) == set(CASES)


@pytest.mark.parametrize("cid", CASES)
def test_passing_case(cid):
    assert failures(cid, *CASES[cid][0]) == []


@pytest.mark.parametrize("cid", CASES)
def test_failing_case(cid):
    found = failures(cid, *CASES[cid][1])

    assert found
    assert all(f.startswith(f"{cid}: ") and "raised" not in f for f in found)


BAD = [
    param(None, id="null"),
    param(5, id="scalar"),
    param("x", id="string"),
    param([[1]], id="list"),
    param({"a": [1]}, id="wrong-mapping"),
]
FIELDS = [
    "autoscaling",
    "by_region",
    "environments",
    "environment_mapping",
    "business_unit_abbr",
    "ckp_cluster",
    "destination",
    "target_name",
    "repository",
    "name",
    "calling_identity",
    "permissions",
    "disposition",
    "app_role",
    "oes_path",
    "required_roles",
    "needed",
    "workloads",
    "destinations",
]


def nest(bad):
    """`bad` at every level of the shapes the checks read."""
    entry = {
        "name": bad,
        "type": bad,
        "requires": bad,
        "attributes_consumed": bad,
        "sidecars": [bad, {"process_types": bad}],
        "consumers": bad,
    }
    workloads = [bad, {"name": bad, "process_type": bad, "ports": bad, "probes": {"liveness": bad}, "ingress": bad}]
    items = [bad, dict.fromkeys(FIELDS, bad), {"workloads": workloads}, {"environment_mapping": {"DEV": bad}}]
    repo = {"config_items": [bad, entry], "ldap_lookups": [bad, entry], "will_migrate": bad, "mirror_repo_url": bad}
    current = {"repositories": {"r": repo}, "environments": bad, "deployment": {"dev": {"r": [bad, entry]}}}
    reference = {
        "networks.yaml": {"ckp_cluster": {"BU": {"DEV": [bad, entry]}}},
        "infrastructure-configurations.yaml": {"configurations": {"core": entry, "aks": bad}},
        "capabilities.yaml": {"contracts": {"directory_lookup": {"microsoft_graph": [bad, {"setting": bad}]}}},
    }
    ids = ["deployment.DEV.r", "ckp_cluster.DEV", "infrastructure_configurations.core", "will_migrate.r"]
    return [{i: item} for item in items for i in ids], Inputs(
        target={"application_repos": {"r": repo}, "regions": bad},
        current=current,
        decided=platform()
        | MIGRATES
        | BU
        | CONTRACT.decided
        | {"ldap_attributes": {"a": bad}, "app_roles": {"a": bad}},
        raised={d: set() for d in CATALOG.decision_types},
        reference=reference,
    )


@pytest.mark.parametrize("bad", BAD)
@pytest.mark.parametrize("cid", CASES)
def test_malformed_input_never_raises(cid, bad):
    nested, given = nest(bad)
    inputs = [given, Inputs(bad, bad, bad, bad, bad), Inputs(*[dict.fromkeys(f, bad) for f in (
        ["application_repos", "regions"],
        ["repositories", "environments", "deployment"],
        list(CATALOG.decision_types),
        list(CATALOG.decision_types),
        ["networks.yaml", "infrastructure-configurations.yaml", "capabilities.yaml"],
    )])]  # fmt: skip
    for items in [{"i": bad}, *nested]:
        for g in inputs:
            assert not any("raised" in f for f in failures(cid, items, g))


def test_a_decision_that_breaks_a_check_on_another_input_is_proposed():
    d = DecisionFile.model_validate(
        answered(
            **{
                "token_contract.TST": {
                    "token_type": "access_token",
                    "allowed_callers": ["c"],
                    "required_roles": ["X.B"],
                }
            }
        )
    )
    roles = DecisionFile.model_validate(answered(**{"app_roles.r.x-a": role("x/a", "X.A")}))
    given = check_inputs({"app_roles": roles, "token_contract": d}, CATALOG)

    assert decision_status("token_contract", d, CATALOG.decision_types["token_contract"], given)[0] == "proposed"
