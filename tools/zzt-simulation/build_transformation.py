"""Transformation: carry the tickets out, day by day, until UAT is validated.

Runs build_planning.py first. Argument: output directory for the resulting data/zzt.

Each task ends when schedule.py says it does. At the end of each day the finished tasks get `done` findings and their
values, then the real extract, target-state and planner code runs. Specified but not built, so patched in here:
the values in target_state (#189, `flows`, `audience`, `deployed_endpoint`), the mirror_repo result (#281),
the extraction of a new setting (#214) and the azure network records. rules_patch.py has the planner rules.
"""

import datetime as dt
import ipaddress
import json
import math
import runpy
import shutil
import sys
from collections import Counter
from pathlib import Path

import yaml

HERE = Path(__file__).parent
out = Path(sys.argv[1])
sys.argv = ["build_planning.py", str(out)]
g = runpy.run_path(str(HERE / "build_planning.py"))
run, tla, tmp, LINK, MARKED, cmd = g["run"], g["tla"], g["tmp"], g["LINK"], g["MARKED"], g["cmd"]

from rp_schema import planner as P
from rp_schema import target_state_agent as T
from rp_schema.decision_tool import _fields, _stamp
from rp_schema.models import DecisionFile
from rp_schema.models.decisions import DecisionItem

API, FACADE, UI = (f"apm9999999-zzt-{r}" for r in ("api", "facade-api", "ui"))
ENVS = ["DEV", "UAT", "PROD"]
TODAY = {"DEV": "system", "UAT": "uat", "PROD": "prod"}
SETTING = "acme.management.security.enabled"
ORG = "https://code.example.invalid/example-org"
HOLIDAYS = {dt.date(2027, 1, 18), dt.date(2027, 2, 15)}
STOPPED, ANSWERED, RERUN, ACCEPTED = (
    20,
    21,
    22,
    48,
)  # the stopped run, its answer, its second run, UAT after the defect


def date(day):
    d = dt.date(2027, 1, 4)
    while day > 1:
        d += dt.timedelta(1)
        day -= d.weekday() < 5 and d not in HOLIDAYS
    return d


assert date(18) == dt.date(2027, 1, 28)  # as the planning page has it


def node_key(n):
    return (n["task_id"], n.get("environment"), n.get("repository"))


def load_nodes():
    return yaml.safe_load((tla / "plan.yaml").read_text())["nodes"]


# --- when each task ends -------------------------------------------------------------------------------------------
tasks = yaml.safe_load((tmp / "reference/tasks.yaml").read_text())["tasks"]
checks = yaml.safe_load((tmp / "reference/readiness-checks.yaml").read_text())["checks"]
first = {node_key(n): n for n in load_nodes()}
ends = {("config_management", None, FACADE): RERUN, ("app_verify_ckp", "UAT", API): ACCEPTED}


def end(k):
    if k not in ends:
        n = first[k]
        if n["status"] == "complete":
            ends[k] = 18
        else:
            reads = tasks[k[0]].get("reads", [])
            before = [node_key(e["node"]) for e in n.get("requires", [])]
            if k[0] != "mirror_repo" and "application" in reads:
                before += [b for b in first if b[0] == "mirror_repo" and k[2] in (None, b[2])]
            if "provisioned" in reads:
                before += [(t, k[1], None) for t in ("infrastructure_deployed", "entra_onboarding") if t != k[0]]
            ends[k] = max([18, *map(end, before)]) + tasks[k[0]]["duration_days"]
    return ends[k]


PROD_CUTOVER = {
    "app_deploy_ckp",
    "data_store_move",
    "data_store_connectivity_ckp",
    "app_basic_check_ckp",
    "app_verify_ckp",
}
todo = {
    k: end(k) for k, n in first.items() if n["status"] != "complete" and not (k[1] == "PROD" and k[0] in PROD_CUTOVER)
}

# --- the values tasks produce ---------------------------------------------------------------------------------------
VNET = {"DEV": "10.10.1", "UAT": "10.10.2", "PROD": "10.10.3"}
ONPREM = {"DEV": "192.0.2", "UAT": "198.51.100", "PROD": "203.0.113"}
STORE = {e: f"zzt-oracle-{TODAY[e]}" for e in ENVS}
images, clients, deployed = {}, {}, {}
tickets = {}


def vnet(env):
    return f"zzt-{env.lower()}-vnet"


def task_evidence(tid, env, value):
    p = tla / f"evidence/tasks/{tid}/{env}.yaml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("# Synthetic. Copied from the closed ticket.\n" + yaml.safe_dump(value, sort_keys=False))


def record_values(key):
    tid, env, repo = key
    if tid == "mirror_repo":
        images[repo] = {
            "image": f"registry.example.invalid/zzt/{repo.removeprefix('apm9999999-')}",
            "ticket": tickets[key],
        }
    elif tid == "entra_onboarding":
        n = ENVS.index(env) + 1
        clients[env] = f"{str(n) * 8}-{str(n) * 4}-{str(n) * 4}-{str(n) * 4}-{str(n) * 12}"
        task_evidence(tid, env, {"client_id": clients[env], "ticket": tickets[key]})
    elif tid == "infrastructure_deployed":
        net = VNET[env]
        deployed[env] = {"ip": f"{net}.36", "ports": [5432]}
        task_evidence(
            tid,
            env,
            {
                "networks": {
                    vnet(env): {
                        "subscription": f"zzt-{env.lower()}-sub",
                        "cidr": f"{net}.0/25",
                        "subnets": {
                            "private-endpoints": {"cidr": f"{net}.32/27", "description": "PostgreSQL and Key Vault"},
                            "migration": {
                                "cidr": f"{net}.64/28",
                                "description": "The migration VM. Removed after the cutover.",
                            },
                        },
                    }
                },
                "data_stores": {STORE[env]: deployed[env]},
                "ticket": tickets[key],
            },
        )


def flows(target, env):
    nets = {n["kind"]: n["name"] for n in target["networks"][env]}
    onprem = next(n for n in target["networks"][env] if n["kind"] == "on_prem")["ranges"]
    found = []
    for i in target["integrations"]:
        if i.get("status", i.get("disposition")) == "retire":
            continue
        d = i["destinations"][env]
        assert any(ipaddress.ip_address(d["ip"]) in ipaddress.ip_network(r) for r in onprem), i["name"]
        found.append(
            {
                "kind": "integration",
                "item": i["item"],
                "source_network": nets["ckp_cluster"],
                "destination_network": nets["on_prem"],
                "destination": d,
            }
        )
    item = f"data_storage.{STORE[env]}.{env}"
    # the application to its new store, then the migration VM to the old one
    found.append(
        {
            "kind": "data_store",
            "item": item,
            "source_network": nets["ckp_cluster"],
            "destination_network": vnet(env),
            "destination": deployed[env],
        }
    )
    found.append(
        {
            "kind": "data_store",
            "item": item,
            "source_network": vnet(env),
            "destination_network": nets["on_prem"],
            "destination": {"ip": f"{ONPREM[env]}.60", "ports": [1521]},
        }
    )
    return found


target_path = tla / "target_state.yaml"
routes = json.loads((tla / "decisions/capability_disposition.json").read_text())["answers"][
    "capability_disposition.edge_routing"
]["routes"]


def azure_network(env):
    nets = yaml.safe_load((tla / f"evidence/tasks/infrastructure_deployed/{env}.yaml").read_text())["networks"]
    return {"name": vnet(env), "kind": "azure", **nets[vnet(env)]}


def fill_target():
    t = yaml.safe_load(target_path.read_text())
    for c in t["capabilities"]:
        if c["capability"] == "edge_routing":  # #269, as build_planning.py stands it in
            c.pop("routes", None)
            c.pop("contract", None)
            c["mechanism"] = "central_apim"
    for env in t["environments"]:
        for repo, i in images.items():
            for w in t["deployment"][env][repo]["workloads"]:
                w["image"] = i["image"]
        if env in clients:
            t["authorization"]["token_contract"]["by_environment"][env]["audience"] = clients[env]
        if env in deployed:
            t["flows"][env] = flows(t, env)
            t["networks"][env] = [n for n in t["networks"][env] if n["kind"] != "azure"] + [azure_network(env)]
        for s in t["data_storage"]:
            if s["item"].endswith("." + env) and env in deployed:
                s["deployed_endpoint"] = deployed[env]
    model = P.TargetState.model_validate(t)
    t["meta"]["fingerprints"] = {k: P.fingerprint(v) for k, v in sorted(P.slices(model).items())}
    target_path.write_text(yaml.safe_dump(json.loads(json.dumps(t)), sort_keys=False, allow_unicode=True, width=1000))


# --- findings -------------------------------------------------------------------------------------------------------
DONE = {
    "subscription": "The subscription exists.",
    "isolation_zone": "The isolation zone repository and its Azure resources exist.",
    "infrastructure_repo": "The repository exists.",
    "infrastructure_scaffolded": "The repository has the configurations the target state needs, and its pipeline is green.",
    "mirror_repo": "The mirror exists and its first build is green.",
    "platform_onboarding": "The namespace zzt exists.",
    "workload_identity": "The identity exists and is federated to the workload.",
    "graph_permission_grant": "User.Read.All is granted as a delegated permission, with admin consent.",
    "role_assignments": "The three app roles exist and have their groups.",
    "entra_sync_scope": "The looked-up users and attributes are synchronized.",
    "identity_egress": "The workload can reach Microsoft Graph and the sign-in service.",
    "certificates": "The certificate matches the host name.",
    "firewall_requests": "Every flow in the target state is approved and in place.",
    "directory_test_identities": "Each role has a test identity.",
    "checkmarx_onboarding": "The project exists and has scanned the mirrors.",
    "key_vault_secrets": "Every secret in the target state has a value.",
    "infrastructure_deployed": "The pipeline applied the infrastructure without errors.",
    "data_store_assessment": "The assessment has a finished section for each of the three stores.",
    "data_store_schema": "The Liquibase changesets are on the default branch and CI is green.",
    "data_store_pipelines": "The repository has the pipelines, and its pipeline is green.",
    "data_store_move": "The ticket records a passed reconciliation.",
    "ckp_intake": "The request is accepted.",
    "idm_groups": "The groups exist.",
    "argocd_onboarding": "The applications exist.",
    "tufin_request": "The request is approved.",
    "dynatrace_onboarding": "Dynatrace monitors the namespace.",
    "apim_onboarding": "The API is published.",
    "app_deployed_ckp": "The workload is synchronized and its probes are healthy.",
    "data_store_connectivity_ckp": "The application resolves, reaches and logs in to its stores.",
    "app_basic_check_ckp": "The ticket records a passed basic check.",
    "app_verified_ckp": "The ticket records the application team's written acceptance.",
}
MERGED = "The change is on the mirror's default branch and CI is green."


def finding(check, key, day, status="done", basis=None):
    path = tla / "evidence/readiness" / "/".join([check["id"], *filter(None, key[1:])])
    path = path.with_name(path.name + ".yaml")
    path.parent.mkdir(parents=True, exist_ok=True)
    text = basis or DONE.get(check["id"]) or MERGED
    source = " ".join(check["discovery"]["source"].replace("<tla>", "zzt").split())
    body = yaml.safe_dump(
        {"status": status, "source": source, "observed_at": "DATE", "basis": "Synthetic. " + text},
        sort_keys=False,
        width=1000,
    )
    path.write_text(body.replace("DATE", str(date(day))))


BASIS = {
    ("app_verify_ckp", "UAT", API): "The ticket records one defect, fixed and retested, "
    "and the application team's written acceptance.",
}


def complete(key, day):
    for c in checks:
        if c["task"] == key[0] and c["discovery"]["performer"] != "extraction":
            finding(c, key, day, basis=BASIS.get(key))
    record_values(key)


def readiness():
    run("extract", "zzt")
    p = tla / "readiness.yaml"
    r = yaml.safe_load(p.read_text())
    for c in checks:  # #280
        if c["id"] in MARKED:
            for k in (k for k in first if k[0] == c["task"]):
                node = r["checks"].setdefault(c["id"], {})
                for dim in filter(None, k[1:]):
                    node = node.setdefault(dim, {})
                node.setdefault("status", "not_started")
    p.write_text(yaml.safe_dump(r, sort_keys=False, width=1000))


number = max(int(n["ticket"].rsplit("/", 1)[1]) for n in load_nodes() if n.get("ticket", "").startswith(LINK)) + 1
opened = {}


def plan(day, note=""):
    global number
    cmd("plan", "zzt")
    new = []
    needs = any(n["status"] == "planned" and "ticket" not in n for n in load_nodes())
    for s in json.loads(cmd("tickets", "zzt")) if needs else []:
        cmd("ticket", "set", "zzt", s["node"], f"{LINK}{number}")
        new.append((number, s["node"]))
        number += 1
    nodes = load_nodes()
    tickets.update({node_key(n): n["ticket"] for n in nodes if "ticket" in n})
    opened.setdefault(day, []).extend(new)
    print(
        f"DAY {day} {note}",
        dict(Counter(n["status"] for n in nodes)),
        "new tickets",
        f"{new[0][0]}-{new[-1][0]}" if new else "none",
        dict(Counter(n.split("(")[0] for _, n in new)),
    )
    return nodes


# --- the setting discovery missed -----------------------------------------------------------------------------------
T.plan = lambda _data, _catalogs, previous: previous  # the planner runs in plan(), once the values are in the file


def raise_setting():
    p = tla / "current_state.yaml"
    state = yaml.safe_load(p.read_text())
    for repo in (API, FACADE):
        state["repositories"][repo]["config_items"].append(
            {
                "name": SETTING,
                "kind": "env_var",
                "location": "ACME_MANAGEMENT_SECURITY_ENABLED",
                "access": "env_var",
                "is_secret": False,
                "environments": list(TODAY.values()),
                "profiles": list(TODAY.values()),
            }
        )
    p.write_text(yaml.safe_dump(state, sort_keys=False, allow_unicode=True))
    assert run("target-state", "zzt").exit_code == 0
    fill_target()


def answer_setting():
    p = tla / "decisions/config.json"
    doc = json.loads(p.read_text())
    d = DecisionFile.model_validate(doc)
    todo_items = [i for i in d.suggestions if i not in doc["answers"]]
    print("open config items", todo_items)
    assert todo_items == [f"config.{r}.{SETTING}" for r in (API, FACADE)]
    for iid in todo_items:
        fields = {
            **_fields(d.suggestions[iid], {"raised_by", "decided_by", "fingerprint", "added_by_hand"}),
            "destination": "helm_value",
            "target_name": SETTING,
        }
        doc["answers"][iid] = _fields(DecisionItem.model_validate(_stamp(d, iid, fields, "Morgan Chen")), set())
    p.write_text(json.dumps(doc, indent=2) + "\n")
    assert run("target-state", "zzt").exit_code == 0
    fill_target()


# --- the days -------------------------------------------------------------------------------------------------------
fill_target()
base = Counter(n["status"] for n in plan(18, "start"))
assert base == {"complete": 48, "planned": 53, "waiting_on_inputs": 84}, base
done = set()
for time in (half / 2 for half in range(37, 2 * ACCEPTED + 1)):  # a task may end at midday
    day = math.ceil(time)
    finished = sorted((k for k, e in todo.items() if e == time), key=str)
    if time not in (ANSWERED, RERUN) and not finished:
        continue
    for k in finished:
        assert k in tickets, (day, k)
        complete(k, day)
        done.add(k)
    if time == RERUN:  # the API's own node, done before the setting was known, is looked up again and has to change
        finding(next(c for c in checks if c["id"] == "config_management"), ("config_management", None, API), RERUN)
    readiness()
    fill_target()
    nodes = plan(day, str(time))
    if time == ANSWERED:
        raise_setting()
        before = {node_key(n): n["status"] for n in nodes}
        held = plan(day, "setting raised")
        print(
            "  held back:",
            dict(
                Counter(
                    n["task_id"]
                    for n in held
                    if n["status"] == "waiting_on_inputs" and before[node_key(n)] == "planned"
                )
            ),
        )
        stopped = out.parent / "stopped-run"
        shutil.rmtree(stopped, ignore_errors=True)
        stopped.mkdir(parents=True)
        shutil.copyfile(tla / "decisions/config.json", stopped / "config.json")
        answer_setting()
        finding(
            next(c for c in checks if c["id"] == "config_management"),
            ("config_management", None, API),
            day,
            "not_started",
            f"The mirror doesn't read {SETTING}, which the target state now has.",
        )
        readiness()
        nodes = plan(day, "setting answered")
        print(
            "  follow-ups:",
            [
                (n["task_id"], n.get("environment"), n.get("repository"), n["status"], n.get("ticket"))
                for n in nodes
                if n.get("n")
            ],
        )

cmd("plan", "zzt", "--check")
nodes = load_nodes()
print(
    "follow-ups at the end:",
    [(n["task_id"], n.get("environment"), n.get("repository"), n["n"], n["status"]) for n in nodes if n.get("n")],
)
print("not complete:", [(node_key(n), n["status"]) for n in nodes if n["status"] != "complete"])
print("total", len(nodes), "last ticket", number - 1)
print("ends", {k: v for k, v in sorted(todo.items(), key=lambda x: x[1]) if k[2] in (None, API)})

t = yaml.safe_load(target_path.read_text())
for c in t["capabilities"]:
    if c["capability"] == "edge_routing":
        c.pop("mechanism")
        c["routes"] = routes
target_path.write_text(yaml.safe_dump(json.loads(json.dumps(t)), sort_keys=False, allow_unicode=True, width=1000))
# #281: the result extraction can't write yet
for repo, value in images.items():
    task_evidence("mirror_repo", repo, value)
(tla / "task_results/mirror_repo.yaml").write_text(
    yaml.safe_dump({"meta": {"schema_version": 1}, "repositories": images}, sort_keys=False)
)
shutil.rmtree(out)
shutil.copytree(tla, out)
(out.parent / "opened.json").write_text(json.dumps(opened, indent=1))
