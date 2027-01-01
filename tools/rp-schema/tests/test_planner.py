"""Seams: `plan(TlaData, Catalogs, previous)`, `fingerprint`, `load_tla`, `load_plan`, and `rp-schema plan [--check]`.

ADR 0023, issues #77 and #117.
"""

import json
import re
import shutil
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner
from pytest import param

from rp_schema.cli import cli
from rp_schema.models import DecisionFile, PlanFile, Readiness, TargetState
from rp_schema.models.catalogs import ReadinessCheck, TaskCatalog
from rp_schema.planner import (
    FIELDS,
    Catalogs,
    PlanError,
    TlaData,
    decision_status,
    dump,
    fingerprint,
    item_statuses,
    load_catalogs,
    load_plan,
    load_tla,
    plan,
    slices,
)
from tests.conftest import REFERENCE

META = {"schema_version": 1}
TARGET = {
    "meta": META,
    "infrastructure_repos": [],
    "isolation_zone_repo": "https://example.com/iz",
    "on_prem_access_required": False,
    "networks": {"DEV": [], "UAT": []},
    "application_repos": {
        "repo1": {"will_migrate": True, "mirror_repo_url": "create"},
        "repo2": {"will_migrate": False},
    },
    "target_platform": "ckp",
    "environments": ["DEV", "UAT"],
    "environment_mapping": {"DEV": "DEV", "UAT": "UAT"},
    "regions": [],
    "infrastructure": {"configurations": {}},
    "key_vault_secrets": [],
    "app_config_keys": [],
    "retired_config": [],
    "capabilities": [],
    "data_storage": [],
    "integrations": [],
    "flows": {"DEV": [], "UAT": []},
    "workload_identity": {},
    "authorization": {},
    "runtime_profile": {"DEV": {}, "UAT": {}},
}
EMPTY = {"meta": META, "suggestions": {}, "answers": {}}


def task(**fields):
    """A valid task with fields overridden."""
    return {"scope": "tla", "group": "g", "executor": {"skill": "x.md"}, "trigger": "always"} | fields


def decided(**items):
    """A made Decision whose items were added by hand with these fields."""
    return {"meta": META, "suggestions": {}, "answers": {i: f | {"added_by_hand": True} for i, f in items.items()}}


def proposed(item):
    """A Decision with one open item."""
    return {"meta": META, "suggestions": {item: {}}, "answers": {}}


def run(
    tasks, *, dtypes=(), decisions=None, results=None, caps=None, previous=None, check_fields=None, also=(), **target
):
    """Plan `tasks` (checks `chk_<task>` and `<also>_<task>`) over TARGET with `target` overridden, onto `previous`."""
    checks = [
        ReadinessCheck(
            **{
                "id": f"{cid}_{tid}",
                "question": "?",
                "scope": t["scope"],
                "discovery": {"performer": "agent", "source": "s", "lookup": "l"},
                "task": tid,
            }
            | (check_fields or {})
        )
        for tid, t in tasks.items()
        for cid in ("chk", *also)
    ]
    dicts = [d if isinstance(d, dict) else {"id": d} for d in dtypes]
    dtypes = {d["id"]: {k: v for k, v in d.items() if k != "id"} for d in dicts}
    catalog = TaskCatalog.model_validate({"meta": {"version": "1"}, "groups": {"g": "G"}, "tasks": tasks})
    cats = Catalogs(catalog, checks, dtypes, caps or {})
    decs = dict.fromkeys(dtypes, EMPTY) | (decisions or {})
    data = TlaData(
        TargetState.model_validate(TARGET | target),
        Readiness.model_validate({"meta": META, "checks": results or {}}),
        {k: DecisionFile.model_validate(v) for k, v in decs.items()},
    )
    return plan(data, cats, previous)


def names(p):
    """Every node as `task(env, repo)`."""
    return {str(n) for n in p.nodes}


def node(p, name):
    """The node printed as `name`."""
    return next(n for n in p.nodes if str(n) == name)


def edges(p, name):
    """The node's edges as (required node, kind, when)."""
    return {(str(e.node), e.kind, e.when) for e in node(p, name).requires}


CAPS = {"directory_lookup": {"retire": {"transformations": ["ldap_to_graph"]}, "mechanisms": {}}}


def capability(status, repos):
    """A target_state capabilities record."""
    return {"capability": "directory_lookup", "status": status, "from_mechanisms": ["ldap"], "repositories": repos}


def data_condition(*decisions, did="d"):
    """A decision type whose `when` is one `data:` condition naming `decisions`."""
    return {"id": did, "trigger": {"when": [{"data": "prose", "decisions": list(decisions)}]}}


def open_config_run(*, answered, opened):
    """Plan readers of each layer while `opened` is open on `config` and `answered` (if any) is decided."""
    d = {"id": "config", "trigger": {"item_id": "config.{repository}.{name}"}}
    decision = decided(**({answered: {}} if answered else {}))
    decision["suggestions"] = {opened: {}}
    tasks = {
        "app": task(scope="repository", reads=["application"]),
        "infra": task(reads=["infrastructure"]),
        "both": task(reads=["application"]),
    }
    results = {f"chk_{t}": {"status": "not_started"} for t in ("infra", "both")}
    results["chk_app"] = {r: {"status": "not_started"} for r in TWO_REPOS}
    return run(
        tasks,
        dtypes=[d | {"feeds": ["key_vault_secrets", "app_config_keys"]}],
        decisions={"config": decision},
        results=results,
        application_repos=TWO_REPOS,
    )


def real_decision_plan():
    """A plan over the real catalogs with every Decision still to be made."""
    cats = load_catalogs(REFERENCE)
    data = TlaData(
        TargetState.model_validate(TARGET),
        Readiness.model_validate({"meta": META, "checks": {}}),
        {k: DecisionFile.model_validate(EMPTY) for k in cats.decision_types},
    )
    return plan(data, cats)


def secret(environments, repos):
    """A key_vault_secrets record consumed by `repos`."""
    return {
        "name": "s",
        "delivery": "env_var",
        "items": ["config.repo1.s"],
        "environments": environments,
        "consumers": [{"repository": r} for r in repos],
    }


def moves(stores, **results):
    """`verify` requires `move` where `moves_data_store` holds, over `stores`."""
    tasks = {
        "move": task(scope="environment"),
        "verify": task(scope="environment_repository", requires=[{"task": "move", "when": "moves_data_store"}]),
    }
    return run(tasks, data_storage=stores, results=results)


# --- the application transformations selector ---

APP = {"transformations": "application"}
ACA_ONLY = {"applies_when": {"item": "target_platform.*", "target_platform": "aca"}}
CKP_DECIDED = decided(**{"target_platform.abc": {"target_platform": "ckp"}})


AUTH = {
    "token_contract": {
        "token_type": "access_token",
        "allowed_callers": [],
        "by_environment": {
            "DEV": {"issuer": "i", "audience": "pending_task_result", "tenant": "t"},
            "UAT": {"issuer": "i", "audience": "aud", "tenant": "t"},
        },
    }
}


# --- missing environment keys (#160) ---


def by_env_run(**target):
    """`t(DEV)` and `t(UAT)`, reading every layer, with nothing but the target to hold them back."""
    results = {"chk_t": {"DEV": {"status": "not_started"}, "UAT": {"status": "not_started"}}}
    tasks = {"t": task(scope="environment", reads=["infrastructure", "application", "provisioned"])}
    return run(tasks, results=results, **target)


def integration(destinations):
    """A kept target integration with these destinations."""
    return {"name": "n", "disposition": "keep", "item": "integrations.n", "destinations": destinations}


UAT_ONLY = {
    "environment_mapping": {"environment_mapping": {"UAT": "UAT"}},
    "networks": {"networks": {"UAT": []}},
    "flows": {"flows": {"UAT": []}},
    "workload_identity": {"workload_identity": {"UAT": {"type": "t", "permissions": []}}},
    "runtime_profile": {"runtime_profile": {"UAT": {}}},
    "deployment": {"deployment": {"UAT": {}}},
    "destinations": {"integrations": [integration({"UAT": {"ip": "10.0.0.1", "ports": [22]}})]},
    "empty destinations": {"integrations": [integration({})]},
    "by_environment": {
        "authorization": {
            "token_contract": AUTH["token_contract"]
            | {"by_environment": {"UAT": AUTH["token_contract"]["by_environment"]["UAT"]}}
        }
    },
}


# --- loading ---


def write_tla(root, cats, **files):
    """A TLA dir with valid files, then `files` (name -> text, or None to delete) applied."""
    tla = root / "data" / "tst"
    (tla / "decisions").mkdir(parents=True)
    (tla / "target_state.yaml").write_text(yaml.safe_dump(TARGET))
    (tla / "readiness.yaml").write_text(yaml.safe_dump({"meta": META, "checks": {}}))
    for did in cats.decision_types:
        (tla / "decisions" / f"{did}.json").write_text(json.dumps(EMPTY))
    for name, text in files.items():
        path = tla / name.replace(":", "/")
        path.unlink() if text is None else path.write_text(text)
    return tla


CATS = Catalogs(TaskCatalog.model_validate({"meta": {"version": "1"}, "groups": {}, "tasks": {}}), [], {"d": {}}, {})


# --- CLI ---


def repo(tmp_path):
    """A repo root with the real reference/ and one TLA whose Decisions are all made and empty."""
    shutil.copytree(REFERENCE, tmp_path / "reference")
    write_tla(tmp_path, load_catalogs(tmp_path / "reference"))
    return tmp_path


# --- fingerprints (#117) ---


def auth_slice(dev_audience="pending_task_result", dev_tenant="t"):
    """An application slice holding the token contract, with the DEV audience and tenant set."""
    contract = json.loads(json.dumps(AUTH["token_contract"]))
    contract["by_environment"]["DEV"] |= {"audience": dev_audience, "tenant": dev_tenant}
    return {"authorization": {"token_contract": contract}, "environments": ["DEV", "UAT"]}


# --- merging into the previous plan (#117) ---


def with_ticket(p, name, url):
    """`p` with the node printed as `name` given `ticket` (as Ariad writes it)."""
    return p.model_copy(
        update={"nodes": [n.model_copy(update={"ticket": url}) if str(n) == name else n for n in p.nodes]}
    )


READER = {"t": task(scope="environment", reads=["application"]), "d": task(scope="environment", requires=["t"])}
T_DONE = {"chk_t": {"DEV": {"status": "done"}, "UAT": {"status": "done"}}}


def looked_up(fingerprints, status="done"):
    """T_DONE after t(DEV)'s check was looked up against `fingerprints`."""
    return {"chk_t": {"DEV": {"status": status, "fingerprints": fingerprints}, "UAT": {"status": "done"}}}


# --- decided answers against the catalog schema (#154) ---

SCHEMA = {
    "type": "object",
    "required": ["disposition"],
    "properties": {"disposition": {"enum": ["keep", "replace"]}, "mechanism": {"type": "string"}},
    "additionalProperties": False,  # so an envelope field left in would fail
    "allOf": [{"if": {"properties": {"disposition": {"const": "replace"}}}, "then": {"required": ["mechanism"]}}],
}
SCHEMA_DTYPE = {"id": "d", "schema": SCHEMA}


def plan_d(decision):
    """Plan decision type `d` (with SCHEMA) holding `decision`."""
    return run({}, dtypes=[SCHEMA_DTYPE], decisions={"d": decision})


# --- fields the decision type doesn't list (#166) ---

WORKLOAD = {"name": "web", "process_type": "web", "image": "pending_decision", "ports": [8080]}


def status_of(did, item):
    """The status of the real catalog's decision type `did` holding one hand-added item, its checks aside."""
    doc = DecisionFile.model_validate(decided(**{f"{did}.a": item}))
    return decision_status(did, doc, load_catalogs(REFERENCE).decision_types[did] | {"checks": []})[0]


# --- suggestions (#176) ---


def suggested(did, item, **envelope):
    """The status of the real catalog's decision type `did` holding one open suggestion."""
    doc = {"meta": META, "suggestions": {f"{did}.a": item | envelope}, "answers": {}}
    return decision_status(did, DecisionFile.model_validate(doc), load_catalogs(REFERENCE).decision_types[did])[0]


# One suggestion per decision type, as its catalog `suggestion` prose describes. {} is "no suggestion".
SUGGESTIONS = {
    "will_migrate": {"mirror_repo_url": "create"},
    "target_platform": {"target_platform": "ckp", "environments": ["DEV"], "environment_mapping": {"DEV": "DEV"}},
    "business_unit": {"business_unit_abbr": "TEST"},
    "ckp_cluster": {"ckp_cluster": "c"},
    "config": {"is_new": False, "repository": "r", "name": "n", "environments": ["DEV"]},
    "capability_disposition": {"disposition": "retain"},
    "ldap_attributes": {"disposition": "token_claim", "target": "department"},
    "graph_access": {"calling_identity": {"type": "workload_identity"}, "permissions": ["User.Read.All"]},
    "app_roles": {"disposition": "app_role", "app_role": "MMD.Admin"},
    "token_contract": {"token_type": "access_token"},
    "identity_crosswalk": {},
    "external_user_identity": {},
    "infrastructure_configurations": {"needed": True, "rationale": "r"},
    "runtime_profile": {"instances": 1, "cpu": "1 vCPU", "memory": "1 GB", "assumptions": "a"},
    "deployment": {"workloads": [{"name": "web", "image": "pending_decision", "ports": [8080], "ingress": {}}]},
    "data_storage": {"disposition": "migrate"},
    "integrations": {"disposition": "keep", "destinations": {}},
}


# --- deployed endpoints (#235) ---


def store(env, endpoint="pending_task_result", item=None, **fields):
    """A migrating `orders` store for target environment `env`."""
    record = {"name": "orders", "source_environment": env, "disposition": "migrate"}
    record |= {"item": item or f"data_storage.orders.{env}", "deployed_endpoint": endpoint} | fields
    return {k: v for k, v in record.items() if v is not None}


ENDPOINT = {"ip": "10.0.0.1", "ports": [5432]}
PENDING_STORES = [store("DEV"), store("UAT")]


def catalog_plan(status, stores, previous=None, decisions=None, **target):
    """The real catalog over TARGET with `stores` and `target`, every check `status`: (plan, upstream tasks)."""
    cats = load_catalogs(REFERENCE)
    dims = {"tla": [], "environment": [["DEV", "UAT"]], "repository": [["repo1"]]}
    dims["environment_repository"] = dims["environment"] + dims["repository"]
    if stores:  # the Decision the stores come from; an entry with no fields but `disposition` would violate its schema
        moved = {"target_service": "s", "target_engine_version": "1", "migration_approach": "m"}
        answers = {s["item"]: {"disposition": s["disposition"]} | moved for s in stores}
        decisions = {"data_storage": decided(**answers)} | (decisions or {})
    # an item per configuration, or `infrastructure_every_configuration` holds every plan back
    platform = (decisions or {}).get("target_platform")
    needed = {"core", "aks"} if platform else set()
    configurations = cats.reference["infrastructure-configurations.yaml"]["configurations"]
    items = {f"infrastructure_configurations.{c}": {"needed": c in needed, "rationale": "r"} for c in configurations}
    decisions = {"infrastructure_configurations": decided(**items)} | (decisions or {})
    results = {}
    for check in cats.checks:
        investigation = (cats.tasks.tasks[check.task].executor.skill or "").startswith("investigation/")
        value = {"status": "done" if investigation else status}  # empty Decisions wait for investigations
        for keys in reversed(dims[check.scope]):
            value = dict.fromkeys(keys, value)
        results[check.id] = value
    data = TlaData(
        TargetState.model_validate(TARGET | {"data_storage": stores} | target),
        Readiness.model_validate({"meta": META, "checks": results}),
        {d: DecisionFile.model_validate((decisions or {}).get(d, EMPTY)) for d in cats.decision_types},
        # what the catalog checks read: repo1 has no config or lookups
        {"environments": ["DEV", "UAT"], "repositories": {"repo1": {"config_items": [], "ldap_lookups": "none"}}},
    )
    upstream, queue = set(), ["infrastructure_deployed"]
    while queue:
        for r in cats.tasks.tasks[queue.pop()].requires:
            tid = r if isinstance(r, str) else r.task
            if tid not in upstream:
                upstream.add(tid)
                queue.append(tid)
    readers = {t for t in upstream if "infrastructure" in cats.tasks.tasks[t].reads}
    return plan(data, cats, previous), readers


@pytest.mark.parametrize(
    ("image", "later"),
    [("pending_task_result", "waiting_on_inputs"), ("registry/tst/repo1", "planned")],
    ids=["unfilled", "recorded"],
)
def test_only_mirror_repo_can_start_before_the_image_path_is_recorded(image, later):
    """mirror_repo fills `image`, so it doesn't wait for it; the tasks after it do (#281)."""
    workload = {"name": "web", "process_type": "web", "image": image, "ports": [8080]}
    deployment = {e: {"repo1": {"workloads": [workload]}} for e in ("DEV", "UAT")}

    p, _ = catalog_plan("not_started", [], decisions={"target_platform": decided(**CKP)}, deployment=deployment)

    statuses = {str(n): n.status for n in p.nodes}
    assert statuses["mirror_repo(repo1)"] == "planned"
    assert statuses["repository_layout(repo1)"] == later


def stores_by_slice(stores, **target):
    """Each slice's `data_storage`, by slice name."""
    cut = slices(TargetState.model_validate(TARGET | {"data_storage": stores} | target))
    return {name: s.get("data_storage") for name, s in cut.items()}


# --- the provisioned layer (#236) ---


VALUES = [
    param("flows", id="flows"),
    param("audience", id="audience"),
    param("deployed_endpoint", id="deployed-endpoint"),
]
APP_CONFIG = {
    "config": decided(
        **{
            "config.repo1.k": {
                "destination": "app_config",
                "environments": ["UAT"],
                "repository": "repo1",
                "name": "k",
                "target_name": "k",
                "is_new": False,
            }
        }
    )
}


def real_plan(value, status="not_started", recorded=False, previous=None):
    """`catalog_plan` with `value` pending in UAT (or recorded) and `app_config_migration` triggered."""

    def recorded_or_pending(done):
        return done if recorded and value else "pending_task_result"

    by_env = {e: {"issuer": "i", "audience": "aud", "tenant": "t"} for e in ("DEV", "UAT")}
    target = {"flows": {"DEV": [], "UAT": []}}
    stores = []
    if value == "flows":
        target["flows"]["UAT"] = recorded_or_pending([])
    elif value == "audience":
        by_env["UAT"]["audience"] = recorded_or_pending("aud")
    else:
        stores = [store("UAT", recorded_or_pending(ENDPOINT))]
    target["authorization"] = {"token_contract": AUTH["token_contract"] | {"by_environment": by_env}}
    return catalog_plan(status, stores, previous, decisions=APP_CONFIG, **target)[0]


# --- the data store move (#195) ---


CKP = {
    "target_platform.abc": {"target_platform": "ckp"} | {k: TARGET[k] for k in ("environments", "environment_mapping")}
}
SECRET = {
    "config.repo1.s": {
        "destination": "key_vault_secret",
        "environments": ["DEV", "UAT"],
        "repository": "repo1",
        "name": "s",
        "target_name": "s",
        "is_new": False,
        "delivery": "env_var",
    }
}


def move_plan(stores=PENDING_STORES):
    """The real catalog on CKP, with a secret to migrate."""
    decisions = {"target_platform": decided(**CKP), "config": decided(**SECRET)}
    return catalog_plan("not_started", stores, decisions=decisions)[0]


def upstream(p, name):
    """Every node `name` waits on, directly or not."""
    seen, queue = set(), [name]
    while queue:
        for required, _, _ in edges(p, queue.pop()):
            if required not in seen:
                seen.add(required)
                queue.append(required)
    return seen


class TestExpansion:
    # --- existence and expansion ---

    def test_always_expands_by_scope_over_environments_and_migrating_repositories(self):
        """repo2 isn't migrating, so it gets no repository-scoped node."""
        p = run(
            {
                "t": task(),
                "e": task(scope="environment"),
                "r": task(scope="repository"),
                "er": task(scope="environment_repository"),
            }
        )

        assert names(p) == {"t", "e(DEV)", "e(UAT)", "r(repo1)", "er(DEV, repo1)", "er(UAT, repo1)"}

    def test_pending_will_migrate_gets_no_repository_node(self):
        """A repository whose will_migrate isn't decided gets no repository-scoped node."""
        repos = TARGET["application_repos"] | {"repo3": {"will_migrate": "pending_decision"}}

        assert names(run({"r": task(scope="repository")}, application_repos=repos)) == {"r(repo1)"}

    @pytest.mark.parametrize(
        ("applies_when", "dtype", "decision", "exists"),
        [
            param(
                {"item": "graph_access.*"},
                "graph_access",
                decided(**{"graph_access.tla": {}}),
                True,
                id="item-exists",
            ),
            # made, no matching item
            param({"item": "graph_access.*"}, "graph_access", decided(), False, id="no-item"),
            # can't be evaluated yet
            param(
                {"item": "graph_access.*"},
                "graph_access",
                proposed("graph_access.tla"),
                False,
                id="item-only-proposed",
            ),
            param(
                {"item": "target_platform.*", "target_platform": "ckp"},
                "target_platform",
                decided(**{"target_platform.tla": {"target_platform": "ckp"}}),
                True,
                id="matching-platform",
            ),
            param(
                {"item": "target_platform.*", "target_platform": "ckp"},
                "target_platform",
                decided(**{"target_platform.tla": {"target_platform": "aca"}}),
                False,
                id="other-platform",
            ),
        ],
    )
    def test_applies_when(self, applies_when, dtype, decision, exists):
        """An item matching the pattern and every other field makes the node; an unmade Decision makes none yet."""
        p = run({"t": task(trigger={"applies_when": applies_when})}, dtypes=[dtype], decisions={dtype: decision})

        assert ("t" in names(p)) is exists

    def test_stale_item_leaves_the_decision_proposed(self):
        """An answer whose fingerprint doesn't match its suggestion is stale; a matching one is decided."""
        trig = {"applies_when": {"item": "target_platform.*"}}
        answer = {"target_platform": "ckp"}
        match = {"suggestions": {"target_platform.tla": answer}, "meta": META}
        good = match | {"answers": {"target_platform.tla": answer | {"fingerprint": "a926400a"}}}
        stale = match | {"answers": {"target_platform.tla": answer | {"fingerprint": "00000000"}}}

        for decision, exists in [(good, True), (stale, False)]:
            p = run({"t": task(trigger=trig)}, dtypes=["target_platform"], decisions={"target_platform": decision})
            assert ("t" in names(p)) is exists


class TestCapabilityOutcomes:
    @pytest.mark.parametrize(
        ("record", "disposition", "nodes"),
        [
            param(capability("retire", ["repo1"]), decided(), {"ldap_to_graph(repo1)"}, id="retire-used-here"),
            param(capability("retain", ["repo1"]), decided(), set(), id="retain"),
            param(capability("retire", ["repo2"]), decided(), set(), id="used-elsewhere"),
            param(capability("retire", []), decided(), set(), id="only-in-repositories-that-do-not-migrate"),
            param(
                capability("retire", ["repo1"]),
                proposed("capability_disposition.directory_lookup"),
                set(),
                id="disposition-proposed",
            ),
        ],
    )
    def test_capability_outcome(self, record, disposition, nodes):
        """The outcome of the repository's capability names the task, once capability_disposition is made."""
        p = run(
            {"ldap_to_graph": task(scope="repository", trigger="capability_outcome")},
            dtypes=["capability_disposition"],
            decisions={"capability_disposition": disposition},
            caps=CAPS,
            capabilities=[record],
        )

        assert names(p) - {"capability_disposition"} == nodes


class TestDecisionNodes:
    # --- decision tasks ---

    @pytest.mark.parametrize(
        ("decision", "status"),
        [
            param(proposed("d.tla"), "planned", id="proposed"),
            param(decided(**{"d.tla": {}}), "complete", id="decided"),
        ],
    )
    def test_decision_task_node(self, decision, status):
        """A decision task has one TLA-scoped node: planned while proposed, complete once made."""
        assert node(run({}, dtypes=["d"], decisions={"d": decision}), "d").status == status

    def test_obsolete_decision_has_no_node(self):
        """Every item obsolete: no node in a fresh plan (a previous plan's node is withdrawn)."""
        obsolete = {"meta": META, "suggestions": {}, "answers": {"d.tla": {}}}

        assert names(run({}, dtypes=["d"], decisions={"d": obsolete})) == set()

    def test_decision_task_requires_are_derived_from_when_and_declared(self):
        """`when` names will_migrate; `requires` names a task."""
        d = {
            "id": "d",
            "requires": ["t"],
            "trigger": {"when": [{"decided": {"item": "will_migrate.{r}", "field": "x"}}]},
        }

        p = run({"t": task()}, dtypes=["will_migrate", d])

        assert edges(p, "d") == {("will_migrate", "requires", None), ("t", "requires", None)}

    @pytest.mark.parametrize(
        "other", [param(proposed("e.tla"), id="proposed"), param(decided(**{"e.tla": {}}), id="made")]
    )
    def test_decision_task_requires_the_decisions_of_a_data_condition(self, other):
        """A `data:` condition's `decisions:` are requires edges while the target Decision isn't obsolete."""
        p = run({}, dtypes=["e", data_condition("e")], decisions={"e": other})

        assert edges(p, "d") == {("e", "requires", None)}

    def test_data_condition_edge_to_an_obsolete_decision_is_skipped(self):
        """A `data:` condition can be an "or", so an obsolete target is left out instead of failing."""
        obsolete = {"meta": META, "suggestions": {}, "answers": {"e.tla": {}}}

        p = run({}, dtypes=["e", data_condition("e")], decisions={"e": obsolete})

        assert edges(p, "d") == set()

    def test_decided_condition_stays_strict_when_data_names_the_same_decision(self):
        """An id from both sources keeps the `decided:` behavior: an obsolete target fails the plan."""
        obsolete = {"meta": META, "suggestions": {}, "answers": {"e.tla": {}}}
        d = data_condition("e")
        d["trigger"]["when"].append({"decided": {"item": "e.tla", "field": "x"}})

        with pytest.raises(PlanError, match="d requires e, whose trigger is false"):
            run({}, dtypes=["e", d], decisions={"e": obsolete})

    def test_data_condition_naming_itself_adds_no_edge(self):
        """A decision task never requires itself."""
        assert edges(run({}, dtypes=[data_condition("d")]), "d") == set()

    @pytest.mark.parametrize(
        "bad",
        [
            param(None, id="null"),
            param("e", id="scalar"),
            param({"e": 1}, id="mapping"),
            param([1, None, ["e"]], id="items"),
        ],
    )
    def test_malformed_data_condition_decisions_add_no_edges(self, bad):
        """`rp-schema check` reports a malformed `decisions:`; the planner ignores it."""
        d = {"id": "d", "trigger": {"when": [{"data": "prose", "decisions": bad}]}}

        assert edges(run({}, dtypes=["e", d]), "d") == set()

    @pytest.mark.parametrize(
        ("source", "target"),
        [
            param("graph_access", "ldap_attributes", id="graph-access-on-ldap-attributes"),
            param("token_contract", "app_roles", id="token-contract-on-app-roles"),
        ],
    )
    def test_repo_catalog_derives_data_condition_edges(self, source, target):
        """The real catalog's `data:` conditions order their decision tasks."""
        assert (target, "requires", None) in edges(real_decision_plan(), source)

    @pytest.mark.parametrize(
        ("decision", "investigation"),
        [
            param("target_platform", "inventory_configuration", id="target-platform"),
            param("data_storage", "capability_data_access", id="data-storage"),
            param("token_contract", "capability_security", id="token-contract"),
            param("external_user_identity", "capability_security", id="external-user-identity"),
        ],
    )
    def test_repo_catalog_decision_waits_on_its_investigation(self, decision, investigation):
        """A real decision node has a `requires` edge to the investigation that finds its data."""
        assert (investigation, "requires", None) in edges(real_decision_plan(), decision)

    @pytest.mark.parametrize(
        "decision", [param("capability_disposition", id="capability-disposition"), param("config", id="config")]
    )
    def test_repo_catalog_capability_decisions_wait_on_every_capability_investigation(self, decision):
        """Both read which capabilities the code has, so a new capability investigation must be added to both."""
        investigations = {
            Path(c["investigation"]).stem.replace("-", "_") for c in load_catalogs(REFERENCE).capabilities.values()
        }

        required = {task for task, _, _ in edges(real_decision_plan(), decision)}

        assert investigations <= required


class TestRequiresEdges:
    # --- requires edges ---

    @pytest.mark.parametrize(
        ("a_scope", "b_scope", "a", "expected"),
        [
            param(
                "environment", "environment", "a(UAT)", {"b(UAT)"}, id="same-environment"
            ),  # shared dimension matches
            param(
                "environment_repository", "environment", "a(DEV, repo1)", {"b(DEV)"}, id="repository-on-environment"
            ),  # only A has repository
            param(
                "tla", "environment_repository", "a", {"b(DEV, repo1)", "b(UAT, repo1)"}, id="tla-on-all-repositories"
            ),  # only B's expand
            param("repository", "tla", "a(repo1)", {"b"}, id="repository-on-tla"),
        ],
    )
    def test_requires_across_scopes(self, a_scope, b_scope, a, expected):
        """Shared dimensions match, B-only dimensions expand, A-only dimensions add no constraint."""
        p = run({"b": task(scope=b_scope), "a": task(scope=a_scope, requires=["b"])})

        assert edges(p, a) == {(e, "requires", None) for e in expected}

    def test_conditional_requires_is_dropped_where_false(self):
        """repo1 consumes a secret delivered in DEV only, so only its DEV deployment waits for migration."""
        p = run(
            {
                "migrate_secrets": task(scope="environment"),
                "app_deploy": task(
                    scope="environment_repository", requires=[{"task": "migrate_secrets", "when": "consumes_secret"}]
                ),
            },
            key_vault_secrets=[secret(["DEV"], ["repo1"])],
        )

        assert edges(p, "app_deploy(DEV, repo1)") == {("migrate_secrets(DEV)", "requires", "consumes_secret")}
        assert edges(p, "app_deploy(UAT, repo1)") == set()

    def test_conditional_requires_waits_while_the_links_are_pending(self):
        """Producer-consumer links that are pending_decision can't decide the condition yet."""
        p = run(
            {
                "b": task(scope="environment"),
                "a": task(scope="repository", requires=[{"task": "b", "when": "consumes_app_config_key"}]),
            },
            results={"chk_a": {"repo1": {"status": "not_started"}}},
            app_config_keys="pending_decision",
        )

        assert node(p, "a(repo1)").status == "waiting_on_inputs"

    def test_moves_data_store_holds_only_where_a_store_migrates(self):
        """DEV's store moves and UAT's is kept, so only DEV's verification waits for the move."""
        kept = store("UAT", None, disposition="keep", destination=ENDPOINT)

        p = moves([store("DEV"), kept])

        assert edges(p, "verify(DEV, repo1)") == {("move(DEV)", "requires", "moves_data_store")}
        assert edges(p, "verify(UAT, repo1)") == set()

    def test_moves_data_store_counts_a_store_of_no_target_environment_everywhere(self):
        """As in the slices, such a store is never silently dropped."""
        p = moves([store("PROD")])

        assert edges(p, "verify(DEV, repo1)") == {("move(DEV)", "requires", "moves_data_store")}
        assert edges(p, "verify(UAT, repo1)") == {("move(UAT)", "requires", "moves_data_store")}

    @pytest.mark.parametrize(
        "stores",
        [
            param("pending_decision", id="field-pending"),
            param([{"disposition": "pending_decision"}], id="record-pending"),
        ],
    )
    def test_moves_data_store_waits_while_undecided(self, stores):
        """Neither an undecided list nor an undecided store in the environment settles the condition."""
        if isinstance(stores, list):
            stores = [store("DEV", None, **stores[0])]

        p = moves(stores, chk_verify={"DEV": {"repo1": {"status": "not_started"}}})

        assert node(p, "verify(DEV, repo1)").status == "waiting_on_inputs"


class TestTransformationSelectors:
    def test_selector_requires_every_application_transformation_for_its_repository_and_environment(self):
        """Every selected node gets a direct edge; infrastructure transformations aren't selected."""
        p = run(
            {
                "infra": task(changes_repository="infrastructure"),
                "first": task(scope="repository", changes_repository="application"),
                "values": task(scope="environment_repository", changes_repository="application"),
                "deploy": task(scope="environment_repository", requires=[APP]),
            },
            application_repos={"repo1": {"will_migrate": True}, "repo2": {"will_migrate": True}},
        )

        assert edges(p, "deploy(DEV, repo1)") == {
            ("first(repo1)", "requires", None),
            ("values(DEV, repo1)", "requires", None),
        }

    def test_selector_leaves_out_an_untriggered_transformation(self):
        """A selected task whose trigger is false has no node and raises no missing-node error."""
        p = run(
            {
                "t": task(scope="repository", changes_repository="application", trigger=ACA_ONLY),
                "deploy": task(scope="repository", requires=[APP]),
            },
            dtypes=["target_platform"],
            decisions={"target_platform": CKP_DECIDED},
        )

        assert edges(p, "deploy(repo1)") == set()

    def test_selector_waits_while_a_transformation_trigger_cannot_be_evaluated(self):
        """An undecided trigger makes the requiring node wait on inputs."""
        p = run(
            {
                "t": task(scope="repository", changes_repository="application", trigger=ACA_ONLY),
                "deploy": task(scope="repository", requires=[APP]),
            },
            dtypes=["target_platform"],
            decisions={"target_platform": proposed("target_platform.abc")},
            results={"chk_deploy": {"repo1": {"status": "not_started"}}},
        )

        assert node(p, "deploy(repo1)").status == "waiting_on_inputs"

    @pytest.mark.parametrize(("platform", "other"), [param("ckp", "aca", id="ckp"), param("aca", "ckp", id="aca")])
    def test_repo_catalog_plans_only_the_target_platform_deployment(self, platform, other):
        """The real catalog plans one platform's deploy and verify nodes, with no missing-node error."""
        cats = load_catalogs(REFERENCE)
        decs = dict.fromkeys(cats.decision_types, EMPTY) | {
            "target_platform": decided(
                **{
                    "target_platform.abc": {"target_platform": platform}
                    | {
                        k: TARGET[k] for k in ("environments", "environment_mapping")
                    }  # the catalog schema requires them
                }
            )
        }
        data = TlaData(
            TargetState.model_validate(TARGET | {"target_platform": platform}),
            Readiness.model_validate({"meta": META, "checks": {}}),
            {k: DecisionFile.model_validate(v) for k, v in decs.items()},
            {"environments": ["DEV", "UAT"]},  # what environment_mapping is checked against
        )
        p = plan(data, cats)
        ids = {n.task_id for n in p.nodes}

        assert {f"app_deploy_{platform}", f"app_verify_{platform}"} <= ids
        assert not {f"app_deploy_{other}", f"app_verify_{other}"} & ids

        required = {str(e.node) for e in node(p, f"app_deploy_{platform}(DEV, repo1)").requires}
        assert {"mirror_repo(repo1)", "java21_upgrade(repo1)"} <= required
        assert ("argocd_onboarding(DEV)" in required) == (platform == "ckp")
        assert ("helm_values(DEV, repo1)" in required) == (platform == "ckp")
        assert "helm_values(UAT, repo1)" not in required


class TestOrdering:
    # --- generated edges ---

    def test_environments_in_order(self):
        """Each environment's node requires the previous environment's."""
        p = run({"t": task(scope="environment_repository", environments_in_order=True)})

        assert edges(p, "t(UAT, repo1)") == {("t(DEV, repo1)", "environments_in_order", None)}
        assert edges(p, "t(DEV, repo1)") == set()

    def test_application_transformation_chain(self):
        """One chain per repository, in catalog order then environment order; untriggered tasks are skipped."""
        app = {"changes_repository": "application"}

        p = run(
            {
                "mirror": task(scope="repository", **app),
                "skipped": task(scope="repository", trigger="capability_outcome", **app),
                "helm": task(scope="environment_repository", **app),
                "upgrade": task(scope="repository", **app),
            }
        )

        assert edges(p, "helm(DEV, repo1)") == {("mirror(repo1)", "same_repository", None)}
        assert edges(p, "helm(UAT, repo1)") == {
            ("mirror(repo1)", "same_repository", None),
            ("helm(DEV, repo1)", "same_repository", None),
        }
        assert edges(p, "upgrade(repo1)") == {
            (name, "same_repository", None) for name in ("mirror(repo1)", "helm(DEV, repo1)", "helm(UAT, repo1)")
        }

    def test_complete_link_does_not_release_the_links_after_it(self):
        """A task waits for every earlier link, so a complete one in between hides none of them."""
        app = {"scope": "repository", "changes_repository": "application"}

        p = run(
            {"mirror": task(**app), "java": task(**app), "deps": task(**app)},
            results={
                "chk_mirror": {"repo1": {"status": "not_started"}},
                "chk_java": {"repo1": {"status": "not_needed"}},
                "chk_deps": {"repo1": {"status": "not_started"}},
            },
        )

        assert node(p, "java(repo1)").status == "complete"
        assert edges(p, "deps(repo1)") == {
            ("mirror(repo1)", "same_repository", None),
            ("java(repo1)", "same_repository", None),
        }

    @pytest.mark.parametrize("changes", ["application", "infrastructure"])
    def test_undecided_link_holds_back_only_the_links_after_it(self, changes):
        """A task that may yet join the chain keeps the later links waiting, not the earlier ones."""
        link = {"scope": "repository", "changes_repository": changes}

        p = run(
            {
                "first": task(**link),
                "ldap_to_graph": task(**link, trigger="capability_outcome"),
                "last": task(**link),
            },
            dtypes=["capability_disposition"],
            decisions={"capability_disposition": proposed("directory_lookup")},
            caps=CAPS,
            results={f"chk_{t}": {"repo1": {"status": "not_started"}} for t in ("first", "last")},
        )

        assert node(p, "first(repo1)").status == "planned"
        assert node(p, "last(repo1)").status == "waiting_on_inputs"

    @pytest.mark.parametrize(
        ("scope", "target"),
        [
            param("environment", {"environments": "unknown"}, id="environments"),
            param(
                "repository",
                {"application_repos": {"repo1": {"will_migrate": "pending_decision"}}},
                id="repositories",
            ),
        ],
    )
    def test_link_with_nothing_to_expand_over_holds_back_later_links(self, scope, target):
        """A task whose environments or repositories are undecided may still join the chain."""
        infra = {"changes_repository": "infrastructure"}

        p = run({"first": task(scope=scope, **infra), "last": task(**infra)}, **target)

        assert node(p, "last").status == "waiting_on_inputs"

    def test_infrastructure_transformation_chain(self):
        """Transformations of any scope that change the infrastructure repository share one chain."""
        infra = {"changes_repository": "infrastructure"}

        p = run({"scaffold": task(**infra), "secrets": task(scope="environment", **infra)})

        assert edges(p, "secrets(DEV)") == {("scaffold", "same_repository", None)}
        assert edges(p, "secrets(UAT)") == {
            ("scaffold", "same_repository", None),
            ("secrets(DEV)", "same_repository", None),
        }

    def test_chain_against_requires_is_a_cycle(self):
        """A transformation that requires a later one on the same repository is a catalog cycle."""
        app = {"scope": "repository", "changes_repository": "application"}

        with pytest.raises(PlanError, match=r"cycle: .*first\(repo1\).*later\(repo1\)"):
            run({"first": task(requires=["later"], **app), "later": task(**app)})


class TestWaiting:
    # --- readiness and status ---

    def test_done_check_is_complete_without_a_ticket_and_still_required(self):
        """Work done elsewhere is a complete node with no ticket, and its requirer points at it."""
        p = run(
            {"b": task(), "a": task(requires=["b"])},
            results={"chk_b": {"status": "done"}, "chk_a": {"status": "not_started"}},
        )

        assert node(p, "b").status == "complete" and node(p, "b").ticket is None
        assert edges(p, "a") == {("b", "requires", None)}
        assert node(p, "a").status == "planned"

    def test_requested_check_copies_its_ticket(self):
        """A requested check makes the node planned and adopts the request as its ticket."""
        url = "https://example.com/issues/41"

        p = run({"t": task(scope="environment")}, results={"chk_t": {"DEV": {"status": "requested", "ticket": url}}})

        assert (node(p, "t(DEV)").status, node(p, "t(DEV)").ticket) == ("planned", url)
        assert node(p, "t(UAT)").status == "waiting_on_inputs"  # no result is unknown

    def test_missing_required_node_fails_naming_the_edge(self):
        """A requires a task whose trigger is false: the catalog is wrong."""
        tasks = {"b": task(trigger={"applies_when": {"item": "graph_access.*"}}), "a": task(requires=["b"])}

        with pytest.raises(PlanError, match=r"^a requires b, whose trigger is false$"):
            run(tasks, dtypes=["graph_access"])

    def test_required_node_not_yet_evaluable_makes_the_requirer_wait(self):
        """B's trigger reads a proposed Decision: A waits, and nothing fails."""
        tasks = {"b": task(trigger={"applies_when": {"item": "graph_access.*"}}), "a": task(requires=["b"])}

        p = run(
            tasks,
            dtypes=["graph_access"],
            decisions={"graph_access": proposed("graph_access.tla")},
            results={"chk_a": {"status": "not_started"}},
        )

        assert names(p) == {"a", "graph_access"} and node(p, "a").status == "waiting_on_inputs"

    def test_pending_will_migrate_makes_a_requirer_over_repositories_wait(self):
        """B expands over repositories and repo3's will_migrate is pending: A waits without failing."""
        repos = TARGET["application_repos"] | {"repo3": {"will_migrate": "pending_decision"}}

        p = run(
            {"b": task(scope="repository"), "a": task(requires=["b"])},
            results={"chk_a": {"status": "not_started"}},
            application_repos=repos,
        )

        assert node(p, "a").status == "waiting_on_inputs"

    def test_unsettled_slice_holds_back_a_node_that_reads_it(self):
        """With capabilities pending_decision, a node reading the application layer waits; one reading none doesn't."""
        p = run(
            {"reader": task(reads=["application"]), "other": task(reads=["infrastructure"])},
            results={"chk_reader": {"status": "not_started"}, "chk_other": {"status": "not_started"}},
            capabilities="pending_decision",
        )

        assert node(p, "reader").status == "waiting_on_inputs"
        assert node(p, "other").status == "planned"

    def test_proposed_feeding_decision_holds_back_a_reader(self):
        """A Decision that feeds the layer and isn't made leaves its slices unsettled."""
        d = {"id": "app_roles", "feeds": ["authorization.roles"]}

        p = run(
            {"t": task(reads=["application"])},
            dtypes=[d],
            decisions={"app_roles": proposed("app_roles.repo1.x")},
            results={"chk_t": {"status": "not_started"}},
        )

        assert node(p, "t").status == "waiting_on_inputs"

    # --- an open item that names a repository (#290) ---

    def test_an_open_item_holds_back_only_its_repositorys_readers(self):
        """repo1's config item is open: its readers wait; repo2's and infrastructure readers don't."""
        p = open_config_run(answered="config.repo2.a", opened="config.repo1.b")

        assert node(p, "app(repo1)").status == "waiting_on_inputs"
        assert node(p, "app(repo2)").status == "planned"
        assert node(p, "infra").status == "planned"
        assert node(p, "both").status == "waiting_on_inputs"  # it reads every repository

    def test_an_open_item_of_a_decision_without_answers_holds_back_every_reader(self):
        p = open_config_run(answered=None, opened="config.repo1.b")

        assert [node(p, n).status for n in ("app(repo1)", "app(repo2)", "infra")] == ["waiting_on_inputs"] * 3

    def test_an_open_item_that_names_no_repository_of_the_tla_holds_back_every_reader(self):
        p = open_config_run(answered="config.repo2.a", opened="config.elsewhere.b")

        assert [node(p, n).status for n in ("app(repo2)", "infra")] == ["waiting_on_inputs"] * 2

    def test_an_item_id_without_a_repository_placeholder_holds_back_every_reader(self):
        """`data_storage` items name a store, even one called like a repository."""
        d = {"id": "data_storage", "trigger": {"item_id": "data_storage.{name}.{environment}"}}
        decision = decided(**{"data_storage.repo2.DEV": {}})
        decision["suggestions"] = {"data_storage.repo1.DEV": {}}

        p = run(
            {"t": task(reads=["infrastructure"])},
            dtypes=[d | {"feeds": ["data_storage"]}],
            decisions={"data_storage": decision},
            results={"chk_t": {"status": "not_started"}},
        )

        assert node(p, "t").status == "waiting_on_inputs"

    def test_the_repository_is_read_from_its_place_in_the_item_id(self):
        """`runtime_profile.{environment}.{repository}` names it last."""
        template = "runtime_profile.{environment}.{repository}"
        d = {"id": "runtime_profile", "trigger": {"item_id": template}, "feeds": ["runtime_profile"]}
        decision = decided(**{"runtime_profile.DEV.repo2": {}})
        decision["suggestions"] = {"runtime_profile.DEV.repo1": {}}

        p = run(
            {"app": task(scope="repository", reads=["application"])},
            dtypes=[d],
            decisions={"runtime_profile": decision},
            results={"chk_app": {r: {"status": "not_started"} for r in TWO_REPOS}},
            application_repos=TWO_REPOS,
        )

        assert node(p, "app(repo1)").status == "waiting_on_inputs"
        assert node(p, "app(repo2)").status == "planned"

    @pytest.mark.parametrize(
        "item",
        [
            param("config.repo1", id="too-few-parts"),
            param("repo1.b", id="wrong-prefix"),
            param("config..b", id="empty-part"),
        ],
    )
    def test_a_malformed_open_item_id_is_reported(self, item):
        message = rf"^decisions/config\.json: {re.escape(item)}: item ID doesn't match config"

        with pytest.raises(PlanError, match=message):
            open_config_run(answered="config.repo2.a", opened=item)

    def test_own_task_field_doesnt_hold_back_its_node(self):
        """entra_onboarding(DEV) sources the DEV audience, so it ignores it; other readers of DEV wait."""
        tasks = {
            "entra_onboarding": task(scope="environment", reads=["application", "provisioned"]),
            "other": task(scope="environment", reads=["application", "provisioned"]),
        }
        results = {
            c: {"DEV": {"status": "not_started"}, "UAT": {"status": "not_started"}}
            for c in ("chk_entra_onboarding", "chk_other")
        }

        p = run(tasks, results=results, authorization=AUTH)

        assert node(p, "entra_onboarding(DEV)").status == "planned"
        assert node(p, "other(DEV)").status == "waiting_on_inputs"
        assert node(p, "other(UAT)").status == "planned"  # the slice is cut by environment

    def test_pending_flows_hold_back_only_their_own_environment(self):
        """DEV flows waiting on a task result don't hold UAT back."""
        results = {"chk_t": {"DEV": {"status": "not_started"}, "UAT": {"status": "not_started"}}}
        flows = {"DEV": "pending_task_result", "UAT": []}

        p = run({"t": task(scope="environment", reads=["provisioned"])}, results=results, flows=flows)

        assert node(p, "t(DEV)").status == "waiting_on_inputs"
        assert node(p, "t(UAT)").status == "planned"

    @pytest.mark.parametrize("name", [param(n, id=n) for n in UAT_ONLY])
    def test_missing_environment_key_holds_back_only_that_environment(self, name):
        """A map with no DEV entry is unsettled for DEV, not settled on an empty slice."""
        p = by_env_run(**UAT_ONLY[name])

        assert node(p, "t(DEV)").status == "waiting_on_inputs"
        assert node(p, "t(UAT)").status == ("waiting_on_inputs" if name == "empty destinations" else "planned")

    def test_missing_environment_key_is_the_same_as_a_pending_one(self):
        """Status and fingerprints match a map that says the environment is pending."""
        missing = by_env_run(flows={"UAT": []})
        pending = by_env_run(flows={"DEV": "pending_task_result", "UAT": []})

        assert dump(missing) == dump(pending)

    def test_empty_workload_identity_is_settled_for_every_environment(self):
        """No attribute needs an identity, so `{}` is a complete answer."""
        p = by_env_run(workload_identity={})

        assert {node(p, n).status for n in ("t(DEV)", "t(UAT)")} == {"planned"}

    def test_absent_optional_maps_hold_nothing_back(self):
        """No `deployment` off `ckp`, and an integration with no `destinations`."""
        bare = {k: v for k, v in integration({}).items() if k != "destinations"}

        p = by_env_run(target_platform="aca", integrations=[bare])

        assert {node(p, n).status for n in ("t(DEV)", "t(UAT)")} == {"planned"}


class TestFingerprints:
    # --- output ---

    def test_same_inputs_give_identical_bytes(self):
        """Two runs dump to the same text, with nodes sorted."""
        tasks = {"z": task(scope="environment"), "a": task(requires=["z"], scope="environment_repository")}

        first, second = dump(run(tasks)), dump(run(tasks))

        assert first == second
        assert [n["task_id"] for n in yaml.safe_load(first)["nodes"]] == ["a", "a", "z", "z"]

    def test_fingerprint_is_stable_under_key_reordering(self):
        """Canonical JSON: the same slice in another key order has the same 8-hex fingerprint."""
        s = auth_slice()

        assert fingerprint(s) == fingerprint(dict(reversed(s.items())))
        assert re.fullmatch(r"[0-9a-f]{8}", fingerprint(s))

    def test_fingerprint_excludes_the_fields_sourced_from_a_task(self):
        """Excluding entra_onboarding ignores the audience it writes; anything else still counts."""
        before, after = auth_slice(), auth_slice(dev_audience="client-id")

        assert fingerprint(before) != fingerprint(after)
        assert fingerprint(before, "entra_onboarding") == fingerprint(after, "entra_onboarding")
        assert fingerprint(before, "other") != fingerprint(after, "other")

        moved = auth_slice(dev_audience="client-id", dev_tenant="t2")
        assert fingerprint(after, "entra_onboarding") != fingerprint(moved, "entra_onboarding")


class TestMalformedInput:
    @pytest.mark.parametrize(
        "name",
        [
            param("target_state.yaml", id="target-state"),
            param("readiness.yaml", id="readiness"),
            param("decisions:d.json", id="decision-file"),
        ],
    )
    @pytest.mark.parametrize(
        "text",
        [
            param(None, id="missing"),
            param("null", id="null"),
            param("5", id="scalar"),
            param("[1, 2]", id="list"),
            param("{", id="unparsable"),
        ],
    )
    def test_malformed_input_is_a_clear_error(self, tmp_path, name, text):
        """A missing, null, scalar, non-mapping or unparsable file names itself in a PlanError."""
        if text is None and name == "readiness.yaml":
            pytest.skip("a missing readiness.yaml has no results (#260)")
        tla = write_tla(tmp_path, CATS, **{name: text})

        with pytest.raises(PlanError, match=name.replace(":", "/")):
            load_tla(tla, CATS)

    def test_invalid_file_names_the_field(self, tmp_path):
        """A mapping that fails its model reports the file and field."""
        tla = write_tla(tmp_path, CATS, **{"readiness.yaml": yaml.safe_dump({"meta": META})})

        with pytest.raises(PlanError, match=r"readiness\.yaml: checks"):
            load_tla(tla, CATS)

    @pytest.mark.parametrize(
        ("name", "text"),
        [
            param("tasks.yaml", None, id="tasks-missing"),
            param("tasks.yaml", "5", id="tasks-scalar"),
            param("readiness-checks.yaml", "null", id="readiness-checks-null"),
            param("decisions.yaml", "[1]", id="decisions-list"),
            param("decisions.yaml", "decisions: 5", id="decisions-scalar"),
            param("decisions.yaml", "decisions: [{id: d}]", id="decisions-entry-list"),
            param("decisions.yaml", "decisions: {d: 5}", id="decision-scalar"),
            param("capabilities.yaml", "[1]", id="capabilities-list"),
        ],
    )
    def test_malformed_catalog_is_a_clear_error(self, tmp_path, name, text):
        """A missing, scalar, null or non-mapping catalog, or decisions not a mapping of mappings, names it."""
        ref = shutil.copytree(REFERENCE, tmp_path / "reference")
        (ref / name).unlink() if text is None else (ref / name).write_text(text)

        with pytest.raises(PlanError, match=re.escape(name) + (".*mapping" if name == "decisions.yaml" else "")):
            load_catalogs(ref)

    @pytest.mark.parametrize(
        "dtype",
        [
            param({"id": "d", "trigger": 5, "requires": "t", "feeds": None}, id="wrong-typed-keys"),
            param(
                {"id": "d", "trigger": {"when": {"decided": 1}}, "requires": [1, None], "feeds": "authorization"},
                id="wrong-typed-nested",
            ),
            param(
                {"id": "d", "trigger": {"when": [5, {"decided": "x"}, {"decided": {"item": 3}}]}},
                id="malformed-conditions",
            ),
        ],
    )
    def test_odd_decision_type_keys_are_ignored(self, dtype):
        """Absent, null, scalar or non-mapping `trigger.when`, `requires` and `feeds` derive nothing."""
        p = run({"t": task()}, dtypes=[dtype], decisions={"d": proposed("d.tla")})

        assert edges(p, "d") == set()

    def test_layers_cover_every_target_state_field(self):
        """A new TargetState field must be placed in a layer (or COMMON), or settledness would miss it."""
        assert set(TargetState.model_fields) - {"meta"} == FIELDS

    def test_every_real_decision_type_feeds_a_known_field(self):
        """Each `feeds` entry in decisions.yaml resolves to a field, so no feeding Decision is missed."""
        for did, d in load_catalogs(REFERENCE).decision_types.items():
            for s in d.get("feeds", []):
                assert any(w in FIELDS for w in re.findall(r"[a-z_]+", s)), (did, s)


class TestPlanCli:
    def test_cli_writes_then_check_passes_and_catches_a_stale_plan(self, tmp_path):
        """`plan` writes plan.yaml for the real catalog; `--check` passes until the file changes."""
        root = repo(tmp_path)

        runner = CliRunner()

        assert runner.invoke(cli, ["plan", "--root", str(root)]).exit_code == 0

        out = root / "data" / "tst" / "plan.yaml"
        assert "tla_access" in out.read_text()
        assert runner.invoke(cli, ["plan", "tst", "--check", "--root", str(root)]).exit_code == 0

        out.write_text(out.read_text() + "# edited\n")
        result = runner.invoke(cli, ["plan", "--check", "--root", str(root)])
        assert result.exit_code == 1 and "tst: plan.yaml is stale" in result.output

    @pytest.mark.parametrize(
        "name", [param("readiness.yaml", id="planner-input"), param("plan.yaml", id="committed-plan")]
    )
    def test_cli_reports_a_malformed_file(self, tmp_path, name):
        """A malformed input or committed plan fails its TLA with a message and exit 1, not a traceback."""
        root = repo(tmp_path)
        (root / "data" / "tst" / name).write_text("5")

        result = CliRunner().invoke(cli, ["plan", "--root", str(root)])

        assert result.exit_code == 1 and f"tst: {name}: not a mapping" in result.output

    def test_cli_merges_into_the_committed_plan(self, tmp_path):
        """A ticket Ariad wrote to plan.yaml survives `plan`, and `--check` accepts the result."""
        root = repo(tmp_path)
        runner = CliRunner()
        runner.invoke(cli, ["plan", "--root", str(root)])
        out = root / "data" / "tst" / "plan.yaml"
        doc = yaml.safe_load(out.read_text())
        doc["nodes"][0]["ticket"] = "https://example.com/ariad/1"
        out.write_text(dump(PlanFile.model_validate(doc)))

        assert runner.invoke(cli, ["plan", "--check", "--root", str(root)]).exit_code == 0
        assert runner.invoke(cli, ["plan", "--root", str(root)]).exit_code == 0
        assert "https://example.com/ariad/1" in out.read_text()


class TestRegeneration:
    def test_regenerating_keeps_every_node_and_its_ticket(self):
        """A ticket survives regeneration, and a requested check's URL doesn't replace it."""
        tasks = {"t": task(), "gone": task()}
        prev = with_ticket(run(tasks), "t", "https://example.com/ariad/1")
        results = {"chk_t": {"status": "requested", "ticket": "https://example.com/request/2"}}

        p = run({"t": task()}, results=results, previous=prev)

        assert node(p, "t").ticket == "https://example.com/ariad/1"
        assert node(p, "gone").status == "withdrawn"  # its task left the catalog; the node stays

    def test_requested_check_fills_an_empty_ticket(self):
        """With no ticket yet, the requested check's URL is adopted."""
        url = "https://example.com/request/2"

        p = run({"t": task()}, results={"chk_t": {"status": "requested", "ticket": url}}, previous=run({"t": task()}))

        assert node(p, "t").ticket == url

    def test_trigger_going_false_withdraws_the_node(self):
        """directory_lookup moving from replace to retire withdraws the replace transformation and adds retire's."""
        caps = {
            "directory_lookup": {
                "retire": {"transformations": ["ldap_to_graph"]},
                "mechanisms": {"graph": {"transformations": ["ldap_to_msgraph_sdk"]}},
            }
        }
        tasks = {
            t: task(scope="repository", trigger="capability_outcome") for t in ("ldap_to_graph", "ldap_to_msgraph_sdk")
        }
        kw = {"dtypes": ["capability_disposition"], "decisions": {"capability_disposition": decided()}, "caps": caps}
        before = run(tasks, capabilities=[capability("replace", ["repo1"]) | {"mechanism": "graph"}], **kw)

        after = run(tasks, capabilities=[capability("retire", ["repo1"])], previous=before, **kw)

        assert node(after, "ldap_to_msgraph_sdk(repo1)").status == "withdrawn"
        assert node(after, "ldap_to_graph(repo1)").status == "waiting_on_inputs"  # no check result yet

    def test_obsolete_decision_withdraws_its_node(self):
        """A decision task whose Decision becomes obsolete is kept as withdrawn."""
        before = run({}, dtypes=["d"], decisions={"d": proposed("d.tla")})
        obsolete = {"meta": META, "suggestions": {}, "answers": {"d.tla": {}}}

        assert node(run({}, dtypes=["d"], decisions={"d": obsolete}, previous=before), "d").status == "withdrawn"

    def test_live_node_requiring_a_withdrawn_node_fails_naming_the_edge(self):
        """Node a can't evaluate its trigger now, so it keeps its edge to b, whose trigger went false."""
        tasks = {
            "b": task(trigger={"applies_when": {"item": "y.*"}}),
            "a": task(trigger={"applies_when": {"item": "x.*"}}, requires=["b"]),
        }

        before = run(
            tasks, dtypes=["x", "y"], decisions={"x": decided(**{"x.tla": {}}), "y": decided(**{"y.tla": {}})}
        )

        assert edges(before, "a") == {("b", "requires", None)}
        with pytest.raises(PlanError, match=r"^a requires b, which is withdrawn$"):
            run(tasks, dtypes=["x", "y"], decisions={"x": proposed("x.tla"), "y": decided()}, previous=before)

    @pytest.mark.parametrize("status", ["done", "not_needed"])
    def test_a_new_lookup_that_still_passes_moves_the_fingerprints(self, status):
        """A finding with the current fingerprints keeps t(DEV) complete, with them and no follow-up."""
        before = run(READER, results=T_DONE)
        current = node(run(READER, results=T_DONE, regions=["eastus"]), "t(DEV)").fingerprints

        after = run(READER, results=looked_up(current, status), regions=["eastus"], previous=before)

        assert set(current) == {"application.DEV.repo1"}
        assert node(after, "t(DEV)").fingerprints == current
        assert names(after) == names(before)

    @pytest.mark.parametrize("old", [param(True, id="old-fingerprints"), param(False, id="none")])
    def test_a_finding_made_before_the_change_is_no_new_lookup(self, old):
        """t(DEV) stays complete and keeps the fingerprints it was looked up for, so it stays listed."""
        was = node(run(READER, results=T_DONE), "t(DEV)").fingerprints
        results = looked_up(was) if old else T_DONE
        before = run(READER, results=results)

        after = run(READER, results=results, regions=["eastus"], previous=before)

        assert node(after, "t(DEV)").status == "complete"
        assert node(after, "t(DEV)").fingerprints == was
        assert names(after) == names(before)

    def test_a_new_lookup_that_fails_creates_a_follow_up(self):
        """A check that no longer passes adds t(DEV)#1, which has no ticket yet, and d(DEV) moves to it."""
        before = with_ticket(run(READER, results=T_DONE), "t(DEV)", "https://example.com/1")
        current = node(run(READER, results=T_DONE, regions=["eastus"]), "t(DEV)").fingerprints
        results = looked_up(current, "not_started")

        after = run(READER, results=results, regions=["eastus"], previous=before)

        assert edges(after, "t(DEV)#1") == {("t(DEV)", "follow_up", None)}
        assert edges(after, "d(DEV)") == {("t(DEV)#1", "requires", None)}
        assert (node(after, "t(DEV)#1").status, node(after, "t(DEV)#1").ticket) == ("planned", None)
        assert node(after, "t(DEV)").fingerprints == node(before, "t(DEV)").fingerprints  # frozen
        assert node(after, "t(DEV)#1").fingerprints == current
        assert dump(run(READER, results=results, regions=["eastus"], previous=after)) == dump(after)

    def test_a_done_made_before_the_change_doesnt_count_for_the_follow_up(self):
        """Chk fails after the change, then passes; t(DEV)#1 still waits for b's new lookup."""
        done = {"status": "done"}
        was = node(run(READER, results=T_DONE), "t(DEV)").fingerprints
        current = node(run(READER, results=T_DONE, regions=["eastus"]), "t(DEV)").fingerprints
        old, new = done | {"fingerprints": was}, done | {"fingerprints": current}

        def regenerate(chk, b, previous):
            results = {"chk_t": {"DEV": chk, "UAT": done}, "b_t": {"DEV": b, "UAT": done}}
            return run(READER, results=results, also=["b"], regions=["eastus"], previous=previous)

        before = run(
            READER, results={"chk_t": {"DEV": old, "UAT": done}, "b_t": {"DEV": old, "UAT": done}}, also=["b"]
        )
        failed = regenerate(new | {"status": "not_started"}, old, before)
        passed = regenerate(new, old, failed)

        assert node(failed, "t(DEV)#1").status == "waiting_on_inputs"
        assert node(passed, "t(DEV)#1").status == "waiting_on_inputs"
        assert node(regenerate(new, new, passed), "t(DEV)#1").status == "complete"

    @pytest.mark.parametrize(
        "fields",
        [
            param({"discovery": {"performer": "extraction", "source": "s", "lookup": "l"}}, id="extraction"),
            param({"first_environment": "not_needed"}, id="first-environment"),
        ],
    )
    def test_a_result_the_tool_works_out_is_always_current(self, fields):
        """There is no finding to carry fingerprints."""
        tasks = {"t": task(scope="environment", reads=["infrastructure"])}
        status = fields.get("first_environment", "done")
        results = {"chk_t": {"DEV": {"status": status}, "UAT": {"status": "done"}}}
        before = run(tasks, results=results, check_fields=fields)

        after = run(tasks, results=results, check_fields=fields, regions=["eastus"], previous=before)

        assert node(after, "t(DEV)").fingerprints != node(before, "t(DEV)").fingerprints
        assert names(after) == names(before)

    def test_slices_that_cant_be_listed_yet_create_no_follow_up(self):
        """repo1's will_migrate going back to pending hides t's slices: no mismatch, so no follow-up, then or after."""
        before = run(READER, results=T_DONE)
        pending = TARGET["application_repos"] | {"repo1": {"will_migrate": "pending_decision"}}
        during = run(READER, results=T_DONE, application_repos=pending, previous=before)

        after = run(READER, results=T_DONE, previous=during)

        assert names(during) == names(after) == names(before)
        assert node(during, "t(DEV)").fingerprints == node(before, "t(DEV)").fingerprints

    def test_check_regression_on_a_complete_node_creates_a_follow_up(self):
        """t(DEV)'s check goes back to not_started: the original stays complete, the follow-up is planned."""
        before = run(READER, results=T_DONE)
        regressed = {"chk_t": {"DEV": {"status": "not_started"}, "UAT": {"status": "done"}}}

        after = run(READER, results=regressed, previous=before)

        assert (node(after, "t(DEV)").status, node(after, "t(DEV)#1").status) == ("complete", "planned")
        assert "t(UAT)#1" not in names(after)

    def test_completing_a_task_that_writes_its_own_field_creates_no_follow_up(self):
        """entra_onboarding(DEV) writes the DEV audience; its own fingerprints exclude it."""
        tasks = {"entra_onboarding": task(scope="environment", reads=["application"])}
        planned = {"chk_entra_onboarding": {"DEV": {"status": "not_started"}, "UAT": {"status": "not_started"}}}
        done = {"chk_entra_onboarding": {"DEV": {"status": "done"}, "UAT": {"status": "not_started"}}}
        onboarded = json.loads(json.dumps(AUTH))
        onboarded["token_contract"]["by_environment"]["DEV"]["audience"] = "client-id"
        before = run(tasks, results=planned, authorization=AUTH)
        completed = run(tasks, results=done, authorization=onboarded, previous=before)

        again = run(tasks, results=done, authorization=onboarded, previous=completed)

        assert node(completed, "entra_onboarding(DEV)").status == "complete"
        assert names(again) == {"entra_onboarding(DEV)", "entra_onboarding(UAT)"}
        assert (
            node(completed, "entra_onboarding(DEV)").fingerprints == node(before, "entra_onboarding(DEV)").fingerprints
        )

    def test_planned_node_fingerprints_track_the_current_values(self):
        """Until it is complete, a node's fingerprints follow its slices."""
        tasks = {"t": task(reads=["infrastructure"])}
        before = run(tasks, results={"chk_t": {"status": "not_started"}})

        after = run(tasks, results={"chk_t": {"status": "not_started"}}, regions=["eastus"], previous=before)

        assert set(node(after, "t").fingerprints) == {"infrastructure.DEV", "infrastructure.UAT"}
        assert node(after, "t").fingerprints != node(before, "t").fingerprints
        assert names(after) == {"t"}

    @pytest.mark.parametrize(
        "text",
        [
            param("null", id="null"),
            param("5", id="scalar"),
            param("[1, 2]", id="list"),
            param("{", id="unparsable"),
            param("meta: {schema_version: 1}\nnodes: 5", id="nodes-scalar"),
        ],
    )
    def test_malformed_previous_plan_is_a_clear_error(self, tmp_path, text):
        """A null, scalar, non-mapping, unparsable or invalid plan.yaml names itself in a PlanError."""
        (tmp_path / "plan.yaml").write_text(text)

        with pytest.raises(PlanError, match=r"^plan\.yaml: "):
            load_plan(tmp_path / "plan.yaml")

    def test_missing_previous_plan_is_none(self, tmp_path):
        """No committed plan yet: the planner starts fresh."""
        assert load_plan(tmp_path / "plan.yaml") is None


class TestAnswerValidation:
    def test_decided_answer_violating_the_schema_fails_naming_file_item_and_field(self):
        """A required field missing under an if/then: the error names the file, item id, field and message."""
        with pytest.raises(PlanError) as e:
            plan_d(decided(**{"d.a": {"disposition": "replace"}}))
        assert str(e.value) == "decisions/d.json: d.a: mechanism: 'mechanism' is a required property"

    def test_every_invalid_item_is_reported(self):
        """Two invalid items in one Decision: one line each, in item id order."""
        with pytest.raises(PlanError) as e:
            plan_d(decided(**{"d.b": {"mechanism": "m"}, "d.a": {"disposition": "replace"}}))
        assert str(e.value).splitlines() == [
            "decisions/d.json: d.a: mechanism: 'mechanism' is a required property",
            "decisions/d.json: d.b: disposition: 'disposition' is a required property",
        ]

    def test_envelope_fields_are_not_validated(self):
        """`fingerprint`, `decided_by` and `added_by_hand` aren't item fields, `additionalProperties` ignores them."""
        sugg = {"disposition": "replace", "mechanism": "m"}
        answer = sugg | {"fingerprint": fingerprint(sugg), "decided_by": "Alice Smith"}
        accepted = {"meta": META, "suggestions": {"d.a": sugg}, "answers": {"d.a": answer}}

        by_hand = decided(**{"d.a": sugg | {"decided_by": "Alice Smith"}})

        assert node(plan_d(accepted), "d").status == "complete"
        assert node(plan_d(by_hand), "d").status == "complete"

    def test_accepted_suggestion_is_validated(self):
        """An answer copied from its suggestion is checked like one added by hand."""
        bad = {"disposition": "replace"}
        bad_doc = {
            "meta": META,
            "suggestions": {"d.a": bad},
            "answers": {"d.a": bad | {"fingerprint": fingerprint(bad)}},
        }

        with pytest.raises(PlanError, match=r"d\.a: mechanism"):
            plan_d(bad_doc)

    def test_undecided_answers_are_not_validated(self):
        """Open, stale and obsolete answers never fail the schema."""
        invalid = {"disposition": "replace"}
        decision = {
            "meta": META,
            "suggestions": {"d.open": invalid, "d.stale": invalid},
            "answers": {"d.stale": invalid | {"fingerprint": "00000000"}, "d.obsolete": invalid},
        }

        assert node(plan_d(decision), "d").status == "planned"

    @pytest.mark.parametrize(
        "dtype",
        [
            param({"id": "d"}, id="absent"),
            param({"id": "d", "schema": 5}, id="scalar"),
            param({"id": "d", "schema": None}, id="null"),
        ],
    )
    def test_decision_type_without_a_usable_schema_is_not_validated(self, dtype):
        """No `schema`, or a null or non-mapping one, checks nothing."""
        p = run({}, dtypes=[dtype], decisions={"d": decided(**{"d.a": {"disposition": "replace"}})})

        assert node(p, "d").status == "complete"

    def test_invalid_catalog_schema_is_a_clear_error(self):
        """A schema that isn't valid JSON Schema names the decision type, not a traceback."""
        with pytest.raises(PlanError, match=r"^decisions\.yaml: d: schema: "):
            run({}, dtypes=[{"id": "d", "schema": {"type": 5}}], decisions={"d": decided(**{"d.a": {}})})

    @pytest.mark.parametrize("args", [param(["plan", "--check"], id="check"), param(["plan"], id="write")])
    def test_cli_fails_a_tla_with_an_invalid_answer_and_writes_nothing(self, tmp_path, args):
        """`plan --check` and `plan` exit 1 with one line per failure; no plan.yaml is written for the TLA."""
        root = repo(tmp_path)
        answer = {"will_migrate": True, "added_by_hand": True}
        doc = {
            "meta": META,
            "suggestions": {},
            "answers": {"will_migrate.repo1": answer, "will_migrate.repo2": answer},
        }
        (root / "data" / "tst" / "decisions" / "will_migrate.json").write_text(json.dumps(doc))

        result = CliRunner().invoke(cli, [*args, "--root", str(root)])

        assert result.exit_code == 1
        assert [line for line in result.output.splitlines() if "will_migrate.json" in line] == [
            f"tst: decisions/will_migrate.json: will_migrate.{r}: mirror_repo_url: "
            "'mirror_repo_url' is a required property"
            for r in ("repo1", "repo2")
        ]
        assert not (root / "data" / "tst" / "plan.yaml").exists()

    def test_a_field_from_another_decision_type_fails_with_jsonschema_message(self):
        """`mechanism` belongs to `capability_disposition`, so `will_migrate` rejects it."""
        with pytest.raises(PlanError) as e:
            status_of("will_migrate", {"will_migrate": True, "mirror_repo_url": "create", "mechanism": "m"})
        assert str(e.value) == (
            "decisions/will_migrate.json: will_migrate.a: $: "
            "Additional properties are not allowed ('mechanism' was unexpected)"
        )

    def test_reason_is_accepted_where_the_type_lists_it(self):
        """`will_migrate` lists `reason`."""
        assert status_of("will_migrate", {"will_migrate": False, "reason": "r"}) == "made"

    def test_reason_is_rejected_where_the_type_does_not_list_it(self):
        """`reason` isn't an envelope field: `target_platform` rejects it."""
        item = {
            "target_platform": "ckp",
            "environments": ["DEV"],
            "environment_mapping": {"DEV": "DEV"},
            "reason": "r",
        }

        with pytest.raises(PlanError, match=r"\$: Additional properties are not allowed \('reason'"):
            status_of("target_platform", item)

    def test_unknown_workload_key_fails(self):
        """A workload is a fixed-shape object."""
        with pytest.raises(PlanError, match=r"workloads\.0: Additional properties are not allowed \('replicas'"):
            status_of("deployment", {"workloads": [WORKLOAD | {"replicas": 2}]})

    def test_workload_labels_and_annotations_stay_free_form(self):
        """Maps without `properties` accept any key."""
        ingress = {"host": "h", "service_port": 8080, "annotations": {"any": "v"}}
        maps = {"labels": {"team": "a"}, "annotations": {"x/y": "z"}, "ingress": ingress}

        assert status_of("deployment", {"workloads": [WORKLOAD | maps]}) == "made"

    def test_envelope_fields_pass_the_strict_catalog_schema(self):
        """`decided_by`, `fingerprint` and `added_by_hand` are stripped before validation."""
        item = {"will_migrate": False, "reason": "r", "decided_by": "Alice Smith", "fingerprint": "00000000"}

        assert status_of("will_migrate", item) == "made"


class TestSuggestionValidation:
    def test_a_suggestion_with_a_foreign_field_fails_naming_the_suggestion(self):
        """The error points at the suggestion, not at an answer copied from it."""
        with pytest.raises(PlanError) as e:
            suggested("will_migrate", {"mechanism": "m"})
        assert str(e.value) == (
            "decisions/will_migrate.json: suggestions: will_migrate.a: $: "
            "Additional properties are not allowed ('mechanism' was unexpected)"
        )

    @pytest.mark.parametrize(
        ("did", "item", "path"),
        [
            param("will_migrate", {"mirror_repo_url": "nope"}, "mirror_repo_url", id="value"),
            param("token_contract", {"allowed_callers": []}, "allowed_callers", id="min-items"),
            param("deployment", {"workloads": [{"replicas": 2}]}, "workloads.0", id="nested-foreign"),
            param(
                "deployment",
                {"workloads": [{"probes": {"liveness": {"type": "exec"}}}]},
                "workloads.0.probes.liveness.type",
                id="nested-value",
            ),
        ],
    )
    def test_a_wrong_suggestion_fails(self, did, item, path):
        """Only missing fields are forgiven, at any depth."""
        with pytest.raises(PlanError, match=rf"suggestions: {did}\.a: {re.escape(path)}: "):
            suggested(did, item)

    @pytest.mark.parametrize("did", [param(d, id=d) for d in sorted(load_catalogs(REFERENCE).decision_types)])
    def test_a_partial_suggestion_passes(self, did):
        """Absent fields are fine, including `raised_by` alongside and `token_contract`'s either-of pair."""
        assert suggested(did, SUGGESTIONS[did], raised_by={"inputs": ["x"]}) == "proposed"

    def test_every_catalog_capability_suggestion_passes(self):
        """The literal suggestions in capabilities.yaml pass their decision type's schema."""
        catalog = yaml.safe_load((REFERENCE / "capabilities.yaml").read_text())["capabilities"]

        for capability in catalog.values():
            assert suggested("capability_disposition", capability["suggestion"]) == "proposed"

    def test_suggestion_and_answer_violations_are_reported_together(self):
        """One PlanError, one line per violation."""
        decision = decided(**{"d.b": {"disposition": "replace"}}) | {"suggestions": {"d.a": {"disposition": "drop"}}}

        with pytest.raises(PlanError) as e:
            plan_d(decision)
        assert str(e.value).splitlines() == [
            "decisions/d.json: suggestions: d.a: disposition: 'drop' is not one of ['keep', 'replace']",
            "decisions/d.json: d.b: mechanism: 'mechanism' is a required property",
        ]

    def test_reason_on_a_suggestion_is_envelope(self):
        """A judgment suggestion's `reason` passes a schema that does not list it, and doesn't move its fingerprint."""
        assert (
            suggested("target_platform", SUGGESTIONS["target_platform"], reason="evidence rules ckp out") == "proposed"
        )

        fields = SUGGESTIONS["business_unit"]
        answer = fields | {"fingerprint": fingerprint(fields), "decided_by": "A"}
        doc = {
            "meta": META,
            "suggestions": {"business_unit.a": fields | {"reason": "r"}},
            "answers": {"business_unit.a": answer},
        }
        assert item_statuses(DecisionFile.model_validate(doc)) == {"business_unit.a": "decided"}

    @pytest.mark.parametrize("schema", [param(None, id="null"), param(5, id="scalar"), param([], id="list")])
    def test_suggestions_are_not_validated_without_a_usable_schema(self, schema):
        """A null or non-mapping `schema` checks nothing."""
        doc = {"meta": META, "suggestions": {"d.a": {"disposition": "drop"}}, "answers": {}}

        p = run({}, dtypes=[{"id": "d", "schema": schema}], decisions={"d": doc})

        assert node(p, "d").status == "planned"


class TestSlices:
    def test_pending_endpoints_dont_hold_back_the_tasks_that_deploy_them(self):
        """infrastructure_deployed records the endpoint, so nothing it requires waits for it."""
        p, upstream = catalog_plan("not_started", PENDING_STORES)

        statuses = {str(n): n.status for n in p.nodes if n.task_id in upstream}

        assert {"infrastructure_scaffold", "isolation_zone(DEV)", "policy_exceptions"} <= statuses.keys()
        assert set(statuses.values()) == {"planned"}, statuses

    def test_recording_an_endpoint_changes_nothing_upstream_tasks_read(self):
        """The endpoint is a result of the infrastructure, so recording it changes nothing those tasks read."""
        complete, upstream = catalog_plan("done", PENDING_STORES)

        was = {n.key: n.fingerprints for n in complete.nodes if n.task_id in upstream}
        fresh, _ = catalog_plan("done", [store("DEV", ENDPOINT), store("UAT", ENDPOINT)])
        assert {n.key: n.fingerprints for n in fresh.nodes if n.task_id in upstream} == was

    def test_pending_endpoint_holds_back_provisioned_readers_of_its_environment_only(self):
        """DEV's pending endpoint says nothing about UAT, and nothing to a reader of another layer."""
        results = {c: {e: {"status": "not_started"} for e in ("DEV", "UAT")} for c in ("chk_app", "chk_infra")}
        tasks = {
            "app": task(scope="environment", reads=["provisioned"]),
            "infra": task(scope="environment", reads=["infrastructure"]),
        }

        p = run(tasks, results=results, data_storage=[store("DEV"), store("UAT", ENDPOINT)])

        assert node(p, "app(DEV)").status == "waiting_on_inputs"
        assert node(p, "app(UAT)").status == "planned"
        assert node(p, "infra(DEV)").status == "planned"

    def test_a_proposed_data_storage_decision_holds_back_infrastructure_and_provisioned_only(self):
        """A Decision feeding data_storage and flows holds back infrastructure and provisioned readers only."""
        d = {"id": "data_storage", "feeds": ["data_storage.disposition", "flows"]}

        p = run(
            {
                "app": task(reads=["application"]),
                "infra": task(reads=["infrastructure"]),
                "prov": task(reads=["provisioned"]),
            },
            dtypes=[d],
            decisions={"data_storage": proposed("data_storage.orders.DEV")},
            results={c: {"status": "not_started"} for c in ("chk_app", "chk_infra", "chk_prov")},
        )

        assert node(p, "app").status == "planned"
        assert node(p, "infra").status == "waiting_on_inputs"
        assert node(p, "prov").status == "waiting_on_inputs"

    def test_slices_split_a_store_between_the_layers(self):
        """Decided fields go to infrastructure; the endpoint and what identifies the store to provisioned."""
        kept = store("UAT", None, disposition="keep", destination=ENDPOINT, name="logs", item="data_storage.logs.UAT")

        s = stores_by_slice([store("DEV", ENDPOINT, target_service="PostgreSQL"), kept])

        assert s["infrastructure.DEV"] == [
            {
                "name": "orders",
                "source_environment": "DEV",
                "disposition": "migrate",
                "target_service": "PostgreSQL",
                "item": "data_storage.orders.DEV",
            }
        ]
        assert s["application.DEV.repo1"] is None
        assert s["provisioned.DEV"] == [
            {"name": "orders", "item": "data_storage.orders.DEV", "deployed_endpoint": ENDPOINT}
        ]
        assert [r["name"] for r in s["infrastructure.UAT"]] == ["logs"]
        assert s["provisioned.UAT"] is None  # no endpoint, so no data_storage at all

    def test_a_network_from_the_deployment_is_in_the_provisioned_layer_only(self):
        """A network the documents name stays in the infrastructure layer; a deployed one changes nothing there."""
        on_prem = {"name": "dc", "kind": "on_prem", "ranges": ["192.0.2.0/24"]}
        documented = {"name": "doc-vnet", "kind": "azure", "cidr": "10.1.0.0/25"}
        deployed = {"name": "new-vnet", "kind": "azure", "cidr": "10.2.0.0/25", "from_deployment": True}

        def cut(dev):
            networks = {"DEV": dev, "UAT": [documented]}
            return slices(TargetState.model_validate(TARGET | {"networks": networks}))

        before, after = cut([on_prem]), cut([on_prem, deployed])

        assert after["infrastructure.DEV"] == before["infrastructure.DEV"]
        assert [n["name"] for n in after["provisioned.DEV"]["networks"]["DEV"]] == ["new-vnet"]
        assert [n["name"] for n in after["infrastructure.UAT"]["networks"]["UAT"]] == ["doc-vnet"]
        assert "networks" not in after["provisioned.UAT"]

    def test_a_stores_decided_fields_change_only_its_environments_fingerprint(self):
        """DEV's store is not in UAT's slices."""

        def prints(service):
            target = TARGET | {"data_storage": [store("DEV", target_service=service), store("UAT")]}
            return {n: fingerprint(s) for n, s in slices(TargetState.model_validate(target)).items()}

        before, after = prints("PostgreSQL"), prints("SQL Server")

        assert {n for n in before if before[n] != after[n]} == {"infrastructure.DEV"}

    def test_stores_are_cut_by_target_environment_not_current(self):
        """Two target environments replace the same current one."""
        stores = [store("DEV", ENDPOINT), store("QA", ENDPOINT, source_environment="DEV")]
        empty = {"DEV": [], "QA": []}
        mapping = {"DEV": "DEV", "QA": "DEV"}

        s = stores_by_slice(
            stores,
            environments=["DEV", "QA"],
            environment_mapping=mapping,
            networks=empty,
            flows=empty,
            runtime_profile={"DEV": {}, "QA": {}},
        )

        for name, records in s.items():
            layer, env = name.split(".")[:2]
            expected = None if layer == "application" else [f"data_storage.orders.{env}"]
            assert (records and [r["item"] for r in records]) == expected, name

    def test_a_store_of_no_target_environment_is_in_every_slice(self):
        """Never silently dropped."""
        s = stores_by_slice([store("PROD", ENDPOINT)])

        assert {n for n, records in s.items() if records} == {n for n in s if not n.startswith("application.")}
        assert len(s) == 6

    @pytest.mark.parametrize("value", VALUES)
    @pytest.mark.parametrize(
        "statuses",
        [
            # nor the App Config migration that `config_management` requires
            param(
                {"mirror_repo(repo1)": "planned", "app_config_migration(UAT)": "planned"},
                id="repository-work-not-held-back",
            ),
            # `firewall_requests` needs all three
            param(
                {"firewall_requests(UAT)": "waiting_on_inputs", "firewall_requests(DEV)": "planned"},
                id="readers-held-back-in-their-environment-only",
            ),
        ],
    )
    def test_a_pending_provisioned_value_holds_back_only_its_readers(self, value, statuses):
        """Repository work and other environments stay planned."""
        p = real_plan(value)

        assert {name: node(p, name).status for name in statuses} == statuses

    @pytest.mark.parametrize("value", VALUES)
    def test_recording_a_provisioned_value_sends_only_its_readers_to_look_up_again(self, value):
        """Completed work that doesn't use the value is left alone."""
        complete = real_plan(value, "done")
        recorded = real_plan(value, "done", recorded=True, previous=complete)
        tasks = load_catalogs(REFERENCE).tasks.tasks
        current = {n.key: n.fingerprints for n in real_plan(value, "done", recorded=True).nodes}
        stale = {n.task_id for n in recorded.nodes if n.fingerprints != current[n.key]}

        assert stale
        assert all("provisioned" in tasks[t].reads for t in stale), stale

    def test_no_repository_task_reads_the_provisioned_layer(self):
        """It would then wait for every environment."""
        tasks = load_catalogs(REFERENCE).tasks.tasks

        assert [t for t, v in tasks.items() if v.scope == "repository" and "provisioned" in v.reads] == []

    def test_slices_put_flows_audience_and_endpoints_in_provisioned_only(self):
        """`issuer` and `tenant` stay in the application layer."""
        target = TargetState.model_validate(TARGET | {"authorization": AUTH, "data_storage": [store("UAT", ENDPOINT)]})
        s = slices(target)
        app = s["application.UAT.repo1"]

        assert app["authorization"]["token_contract"]["by_environment"] == {"UAT": {"issuer": "i", "tenant": "t"}}
        assert not {"flows", "data_storage"} & app.keys()

        prov = s["provisioned.UAT"]
        assert prov["authorization"] == {"token_contract": {"by_environment": {"UAT": {"audience": "aud"}}}}
        assert prov["flows"] == {"UAT": []}
        assert prov["data_storage"] == [
            {"name": "orders", "item": "data_storage.orders.UAT", "deployed_endpoint": ENDPOINT}
        ]
        assert prov["environments"] == ["DEV", "UAT"]
        assert "application_repos" not in prov
        assert "flows" not in s["infrastructure.UAT"]

    @pytest.mark.parametrize(
        ("target", "waiting", "planned"),
        [
            param({"flows": {"UAT": []}}, "prov", "app", id="flows-missing-uat"),
            param({"runtime_profile": {"UAT": {}}}, "app", "prov", id="runtime-profile-missing-uat"),
        ],
    )
    def test_a_missing_environment_key_holds_back_the_layer_that_holds_the_map(self, target, waiting, planned):
        """`flows` is provisioned; `runtime_profile` is application."""
        results = {c: {e: {"status": "not_started"} for e in ("DEV", "UAT")} for c in ("chk_app", "chk_prov")}
        tasks = {
            "app": task(scope="environment", reads=["application"]),
            "prov": task(scope="environment", reads=["provisioned"]),
        }

        p = run(tasks, results=results, **target)

        assert node(p, f"{waiting}(DEV)").status == "waiting_on_inputs"
        assert node(p, f"{planned}(DEV)").status == "planned"

    @pytest.mark.parametrize(
        "target",
        [
            param({"authorization": "pending_decision"}, id="authorization-pending"),
            param({"authorization": {"token_contract": "pending_decision"}}, id="token-contract-pending"),
            param({"data_storage": "pending_decision"}, id="data-storage-pending"),
        ],
    )
    def test_an_undecided_source_of_a_provisioned_value_leaves_the_slice_unsettled(self, target):
        """The value isn't waiting on a task result, so the gate must not pass the layer."""
        s = slices(TargetState.model_validate(TARGET | target))

        assert "pending_decision" in json.dumps(s["provisioned.DEV"])


TWO_REPOS = {r: {"will_migrate": True, "mirror_repo_url": "create"} for r in ("repo1", "repo2")}
GATE = {"previous_environment": ["check", "off"]}
GATED = {
    "deploy": task(scope="environment_repository", requires=[GATE]),
    "move": task(scope="environment", requires=[GATE]),
    "check": task(scope="environment_repository"),
    "off": task(scope="environment_repository", trigger=ACA_ONLY),
}


class TestPreviousEnvironment:
    def plan(self, envs=("DEV", "UAT"), results=None, **target):
        target |= {
            "environments": list(envs),
            "environment_mapping": {e: e for e in envs},
            "networks": {e: [] for e in envs},
            "flows": {e: [] for e in envs},
            "runtime_profile": {e: {} for e in envs},
        }
        return run(
            GATED,
            results=results,
            dtypes=("target_platform",),
            decisions={"target_platform": CKP_DECIDED},
            **{"application_repos": TWO_REPOS} | target,
        )

    @pytest.mark.parametrize("name", ["deploy(UAT, repo1)", "move(UAT)"])
    def test_a_node_waits_for_every_repository_in_the_previous_environment(self, name):
        """A selected task whose trigger is false is left out."""
        assert edges(self.plan(), name) == {
            ("check(DEV, repo1)", "requires", None),
            ("check(DEV, repo2)", "requires", None),
        }

    def test_only_the_one_before_counts(self):
        """Earlier environments are reached through the chain."""
        p = self.plan(envs=("DEV", "UAT", "PROD"))

        assert {n for n, _, _ in edges(p, "deploy(PROD, repo1)")} == {"check(UAT, repo1)", "check(UAT, repo2)"}

    def test_the_first_environment_waits_for_nothing(self):
        """There is no previous one, which a TLA with one environment also plans with."""
        assert edges(self.plan(), "deploy(DEV, repo1)") == set()
        assert edges(self.plan(envs=("DEV",)), "move(DEV)") == set()

    def test_an_undecided_repository_holds_the_later_environment(self):
        """It may have validation to wait for."""
        repos = TWO_REPOS | {"repo2": {"will_migrate": "pending_decision", "mirror_repo_url": "create"}}
        todo = {e: {"repo1": {"status": "not_started"}} for e in ("DEV", "UAT")}
        p = self.plan(application_repos=repos, results={"chk_deploy": todo})

        assert node(p, "deploy(UAT, repo1)").status == "waiting_on_inputs"
        assert node(p, "deploy(DEV, repo1)").status != "waiting_on_inputs"


class TestVerificationOrder:
    @pytest.mark.parametrize(
        "name",
        [
            param("data_store_move(DEV)", id="data-store-move"),
            param("app_deploy_ckp(DEV, repo1)", id="app-deploy"),
            param("app_verify_ckp(DEV, repo1)", id="app-verify"),
        ],
    )
    def test_no_dev_work_waits_for_a_later_environment(self, name):
        """The chains pass through every environment's secrets and Helm values, so the data store tasks come first."""
        before = upstream(move_plan(), name)

        assert {"data_store_assessment", "data_store_schema(repo1)"} <= before
        assert not [n for n in before if "UAT" in n]

    def test_verification_waits_for_connectivity_and_the_move_but_deployment_doesnt(self):
        """An application may be deployed before its data arrives."""
        p = move_plan()

        assert {
            ("app_deploy_ckp(DEV, repo1)", "requires", None),
            ("data_store_connectivity_ckp(DEV, repo1)", "requires", None),
            ("data_store_move(DEV)", "requires", "moves_data_store"),
        } <= edges(p, "app_basic_check_ckp(DEV, repo1)")
        assert edges(p, "app_verify_ckp(DEV, repo1)") == {("app_basic_check_ckp(DEV, repo1)", "requires", None)}
        assert "data_store_move(DEV)" not in upstream(p, "app_deploy_ckp(DEV, repo1)")

    def test_the_aca_verification_follows_the_aca_basic_check(self):
        """Both platforms have the pair."""
        p = catalog_plan(
            "not_started",
            [],
            decisions={"target_platform": decided(**{k: v | {"target_platform": "aca"} for k, v in CKP.items()})},
            target_platform="aca",
        )[0]

        assert ("app_basic_check_aca(DEV, repo1)", "requires", None) in edges(p, "app_verify_aca(DEV, repo1)")
        assert ("app_deploy_aca(DEV, repo1)", "requires", None) in edges(p, "app_basic_check_aca(DEV, repo1)")

    @pytest.mark.parametrize(
        "name",
        [param("app_deploy_ckp(UAT, repo1)", id="app-deploy"), param("data_store_move(UAT)", id="data-store-move")],
    )
    def test_a_later_environment_waits_for_the_previous_ones_validation(self, name):
        """Deployment and data move alike."""
        assert {
            ("app_basic_check_ckp(DEV, repo1)", "requires", None),
            ("app_verify_ckp(DEV, repo1)", "requires", None),
        } <= edges(move_plan(), name)

    def test_the_aca_deployment_waits_for_the_aca_validation(self):
        """The rule covers both platforms."""
        aca = {k: v | {"target_platform": "aca"} for k, v in CKP.items()}
        p = catalog_plan("not_started", [], decisions={"target_platform": decided(**aca)}, target_platform="aca")[0]

        assert {
            ("app_basic_check_aca(DEV, repo1)", "requires", None),
            ("app_verify_aca(DEV, repo1)", "requires", None),
        } <= edges(p, "app_deploy_aca(UAT, repo1)")

    def test_data_store_work_before_deployment_doesnt_wait_for_endpoints(self):
        """Only the move needs its environment's endpoint."""
        p = move_plan()

        for name in ("data_store_assessment", "data_store_schema(repo1)", "data_store_pipelines"):
            assert node(p, name).status == "planned", name
        assert node(p, "data_store_move(DEV)").status == "waiting_on_inputs"

    def test_the_code_moves_to_the_new_engine_after_the_schema_and_before_deployment(self):
        """The application may need a new driver and dialect to run on the target store."""
        p = move_plan()

        assert ("data_store_schema(repo1)", "requires", None) in edges(p, "database_engine_change(repo1)")
        assert "database_engine_change(repo1)" in upstream(p, "app_deploy_ckp(DEV, repo1)")

    def test_a_tla_that_moves_no_store_still_checks_connectivity(self):
        """Kept stores need it too; a repository with no database is `not_needed`."""
        p = move_plan(stores=[])

        assert "data_store_connectivity_ckp(DEV, repo1)" in names(p)
        assert not [n for n in names(p) if n.startswith("data_store_") and "connectivity" not in n]
