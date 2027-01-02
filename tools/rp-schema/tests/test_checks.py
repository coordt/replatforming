# ruff: file-ignore[undocumented-public-function]
"""Seam: `run_checks(dtype, items, Inputs)`: every catalog check passes, fails and tolerates malformed input (#261)."""

import pytest
from pytest import param

from rp_schema.checks import CHECKS, Inputs, run_checks, split_item_id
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


def known(*envs):
    """Reference files with records for `envs`."""
    records = {e: {} for e in envs}
    return Inputs(reference={"networks.yaml": {"on_prem": records}, "entra-tenants.yaml": {"tenants": records}})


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
    "target_platform_environments_known": (
        (one("t", environments=["DEV"]), known("DEV")),
        (one("t", environments=["DEV", "system"]), known("DEV")),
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
        ["networks.yaml", "entra-tenants.yaml", "infrastructure-configurations.yaml", "capabilities.yaml"],
    )])]  # fmt: skip
    for items in [{"i": bad}, *nested]:
        for g in inputs:
            assert not any("raised" in f for f in failures(cid, items, g))


def without(source):
    """`platform()` on ckp and a migrating repo `r`, with `source` as the Inputs under test."""
    return source._replace(decided=platform() | MIGRATES | BU | source.decided)


CKP = Inputs(decided=platform())
RECORD = one("config.r.a", repository="r", name="a", destination="remove", reason=5)
PROBE = deploy(workload(probes={"liveness": {"type": "http"}}))
AKS = one("infrastructure_configurations.aks", needed=True)
ONE_ENV = one("t", environment_mapping={"DEV": "dev"})
BY_REGION = one("r", by_region={"e": {}})

# A missing or malformed source, or value a check reads: (check id, items, inputs).
UNREADABLE = [
    param("runtime_profile_autoscaling_order", one("r", autoscaling=5), Inputs(), id="autoscaling-scalar"),
    param("runtime_profile_autoscaling_order", one("r", autoscaling={"min": 1}), Inputs(), id="autoscaling-no-max"),
    param("runtime_profile_regions", BY_REGION, Inputs(), id="regions-absent"),
    param("runtime_profile_regions", BY_REGION, Inputs(target={"regions": "e"}), id="regions-string"),
    param("runtime_profile_regions", one("r", by_region=[1]), Inputs(target={"regions": ["e"]}), id="by-region-list"),
    param("will_migrate_false_kept", NO, Inputs(), id="no-target"),
    param("will_migrate_false_kept", NO, kept(), id="target-will-migrate-missing"),
    param("will_migrate_false_kept", NO, kept(will_migrate="junk"), id="target-will-migrate-junk"),
    param("will_migrate_false_kept", NO, kept(will_migrate=None), id="target-will-migrate-null"),
    param("will_migrate_false_kept", one("will_migrate.r"), kept(will_migrate=False), id="item-will-migrate-missing"),
    param("target_platform_mapping_keys", one("t", environments=["DEV"]), Inputs(), id="no-mapping"),
    param("target_platform_mapping_values", ONE_ENV, Inputs(), id="no-current-environments"),
    param("target_platform_environments_known", one("t", environments=["DEV"]), Inputs(), id="no-reference"),
    param("target_platform_environments_known", one("t"), known("DEV"), id="no-environments"),
    param("target_platform_environments_known", one("t", environments=[{}]), known("DEV"), id="environment-mapping"),
    param(
        "target_platform_environments_known",
        one("t", environments=["DEV"]),
        Inputs(reference={"networks.yaml": {"on_prem": {"DEV": []}}, "entra-tenants.yaml": {"tenants": 5}}),
        id="tenants-scalar",
    ),
    param("business_unit_in_networks", one("b", business_unit_abbr="BU"), CKP, id="no-networks"),
    param("business_unit_in_networks", one("b"), networks(**platform()), id="no-abbr"),
    param("ckp_cluster_candidate", one("ckp_cluster.DEV", ckp_cluster="c1"), Inputs(decided=BU), id="no-clusters"),
    param(
        "ckp_cluster_candidate",
        one("ckp_cluster.DEV", ckp_cluster="c1"),
        networks(business_unit=one("business_unit.TST")),
        id="business-unit-no-abbr",
    ),
    param("ckp_cluster_candidate", one("ckp_cluster.DEV"), networks(**BU), id="no-cluster"),
    param("config_target_name_unique", one("config.r.a", destination="app_config"), Inputs(), id="no-target-name"),
    param("config_remove_has_reason", RECORD, Inputs(), id="reason-scalar"),
    param("config_capability_settings", {}, CONTRACT, id="config-items-unlisted"),
    param(
        "config_capability_settings", {}, CONTRACT._replace(reference={}, raised={"config": set()}), id="no-contracts"
    ),
    param(
        "config_capability_settings",
        {},
        CONTRACT._replace(
            current={"repositories": {"other": {"capabilities": [{"capability": "directory_lookup"}]}}},
            decided={**CONTRACT.decided, **MIGRATES},
            raised={"config": set()},
        ),
        id="migrating-repository-record-missing",
    ),
    param("config_every_current_record", {}, Inputs(decided=MIGRATES, raised={"config": set()}), id="no-current"),
    param(
        "config_every_current_record",
        {},
        Inputs(current=repos(), decided=MIGRATES, raised={"config": set()}),
        id="no-config-items",
    ),
    param(
        "ldap_attributes_have_items", {}, Inputs(decided=MIGRATES, raised={"ldap_attributes": set()}), id="no-repos"
    ),
    *[
        param(
            "ldap_attributes_have_items",
            {},
            Inputs(current=repos(**fields), decided=MIGRATES, raised={"ldap_attributes": set()}),
            id=name,
        )
        for name, fields in [
            ("no-lookups", {}),
            ("attributes-absent", {"ldap_lookups": [{}]}),
            ("attributes-null", {"ldap_lookups": [{"attributes_consumed": None}]}),
            ("attributes-scalar", {"ldap_lookups": [{"attributes_consumed": 5}]}),
            ("attributes-mapping", {"ldap_lookups": [{"attributes_consumed": {"a": 1}}]}),
        ]
    ],
    param("graph_access_identity_type", one("g"), CKP, id="no-identity"),
    param(
        "graph_access_identity_type",
        one("g", calling_identity={"type": "system_assigned"}),
        Inputs(decided=platform("aca")),
        id="system-assigned-on-aca",
    ),
    param(
        "graph_access_identity_type",
        one("g", calling_identity={"type": "x"}),
        Inputs(decided=platform("junk")),
        id="platform-junk",
    ),
    param("graph_access_user_read_all", one("g"), Inputs(), id="no-permissions"),
    param("app_roles_distinct_oes_paths", one("a", disposition="app_role"), Inputs(), id="no-role"),
    param("token_contract_required_roles", one("t", required_roles="X.A"), Inputs(), id="roles-scalar"),
    param("token_contract_required_roles", one("t", required_roles=["X.A"]), Inputs(), id="no-app-roles"),
    param("infrastructure_every_configuration", {}, configurations(), id="configuration-items-unlisted"),
    param(
        "infrastructure_every_configuration",
        {},
        Inputs(raised={"infrastructure_configurations": set()}),
        id="no-catalog",
    ),
    param("infrastructure_requires_closed", AKS, Inputs(), id="no-requires"),
    param("infrastructure_platform_cluster", AKS, Inputs(decided=platform("junk")), id="cluster-platform-junk"),
    param("deployment_ports", one("deployment.DEV.r"), Inputs(), id="no-workloads"),
    param("deployment_ports", PROBE, Inputs(), id="probe-no-port"),
    param("deployment_ingress_service_port", deploy(workload(ingress=5)), Inputs(), id="ingress-scalar"),
    param("deployment_sidecar_process_types", deploy(workload()), CKP, id="no-deployment"),
    param(
        "deployment_sidecar_process_types",
        deploy(workload()),
        Inputs(current={"deployment": {"dev": {"r": [{"sidecars": 5}]}}}, decided=platform()),
        id="sidecars-scalar",
    ),
    param("deployment_unique_workload_names", one("deployment.DEV.r", workloads=5), Inputs(), id="workloads-scalar"),
    param(
        "integrations_destination_environments",
        one("i", destinations={"DEV": {}}),
        Inputs(decided={"target_platform": one("target_platform.TST", target_platform="aca")}),
        id="no-environments",
    ),
    param("integrations_destination_environments", one("i", destinations=5), CKP, id="destinations-scalar"),
]


@pytest.mark.parametrize(("cid", "items", "given"), UNREADABLE)
def test_a_missing_or_malformed_source_fails(cid, items, given):
    found = failures(cid, items, given)

    assert found
    assert all(f.startswith(f"{cid}: ") and "raised" not in f for f in found)


@pytest.mark.parametrize(
    ("cid", "items", "given"),
    [
        param("runtime_profile_regions", BY_REGION, Inputs(target={"regions": "unknown"}), id="regions-unknown"),
        param("runtime_profile_regions", one("r"), Inputs(), id="no-by-region"),
        param(
            "config_capability_settings",
            {},
            CONTRACT._replace(
                current=repos(capabilities=[{"capability": "directory_lookup"}]), raised={"config": set()}
            ),
            id="capability-only-in-repositories-that-do-not-migrate",
        ),
        param("will_migrate_false_kept", NO, kept(will_migrate="pending_decision"), id="target-pending"),
        param("target_platform_mapping_values", one("t", environment_mapping={"DEV": "new"}), Inputs(), id="all-new"),
        param("business_unit_in_networks", one("b", business_unit_abbr="X"), Inputs(), id="platform-undecided"),
        param("infrastructure_platform_cluster", AKS, Inputs(), id="cluster-platform-undecided"),
        param("ckp_cluster_candidate", one("ckp_cluster.DEV", ckp_cluster="c1"), networks(), id="unit-undecided"),
        param(
            "ldap_attributes_have_items",
            {},
            Inputs(current=repos(ldap_lookups="unknown"), decided=MIGRATES, raised={"ldap_attributes": set()}),
            id="lookups-unknown",
        ),
        param(
            "ldap_attributes_have_items",
            {},
            Inputs(current=repos(ldap_lookups="none"), decided=MIGRATES, raised={"ldap_attributes": set()}),
            id="lookups-none",
        ),
    ],
)
def test_an_undecided_value_is_skipped(cid, items, given):
    assert failures(cid, items, given) == []


@pytest.mark.parametrize("key", [1, None])
def test_non_string_keys_in_current_state_are_skipped(key):
    current = {"repositories": {"r": {"config_items": [], "ldap_lookups": "none"}, key: {}}}
    given = Inputs(
        current=current,
        decided=without(Inputs()).decided | {"will_migrate": MIGRATES["will_migrate"] | {key: {}}},
        raised={"config": set(), "ldap_attributes": set()},
    )

    assert failures("config_every_current_record", {}, given) == []
    assert failures("ldap_attributes_have_items", {key: {}}, given) == []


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


@pytest.mark.parametrize(
    ("rest", "names", "keys"),
    [
        param("orders.api.flag", ["repository", "name"], ["orders.api", "flag"], id="dotted-repository"),
        param("orders.api.a.b", ["repository", "name"], ["orders.api", "a.b"], id="dotted-repository-and-name"),
        param("orders.a.b", ["repository", "name"], ["orders", "a.b"], id="dotted-name"),
        param("gone.a.b", ["repository", "name"], ["gone", "a.b"], id="unknown-repository"),
        param("orders.db.DEV", ["name", "environment"], ["orders.db", "DEV"], id="environment-last"),
        param("DEV.orders.api", ["environment", "repository"], ["DEV", "orders.api"], id="environment-first"),
        param("orders.api", ["repository"], ["orders.api"], id="one-name"),
        param("TST", [], [], id="no-names"),
        param("orders", ["repository", "name"], ["orders"], id="too-few-parts"),
    ],
)
def test_an_item_id_is_split_around_dots_inside_its_names(rest, names, keys):
    """A repository is one of the known ones, longest first; a trailing environment holds no dot."""
    assert split_item_id(rest, names, ["orders", "orders.api"]) == keys


def test_a_contract_setting_bound_for_a_dotted_repository_counts_as_bound():
    """`config.orders.api.host` binds `host`, not `api.host`."""
    given = Inputs(
        current={"repositories": {"orders.api": {"capabilities": [{"capability": "directory_lookup"}]}}},
        decided={
            "will_migrate": {"will_migrate.orders.api": {"will_migrate": True}},
            "capability_disposition": {"capability_disposition.directory_lookup": REPLACE},
        },
        reference={"capabilities.yaml": CONTRACTS},
        raised={"config": {"config.orders.api.host"}},
    )

    assert CHECKS["config_capability_settings"]({}, given) == []
