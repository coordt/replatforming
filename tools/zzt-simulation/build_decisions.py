"""Decisions: answer in waves, as the story's people would, rerunning the real tools between waves.

Runs build_discovery.py first (same catalog patches). Argument: output directory for the resulting data/zzt.
"""

import json
import re
import runpy
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).parent
out = Path(sys.argv[1])
sys.argv = ["build_discovery.py", str(out)]
g = runpy.run_path(str(HERE / "build_discovery.py"))
run, tla, tmp = g["run"], g["tla"], g["tmp"]

import yaml
from click.testing import CliRunner
from rp_schema import suggestions as S
from rp_schema import target_state_agent as T
from rp_schema.cli import cli
from rp_schema.decision_tool import _fields, _stamp
from rp_schema.models import DecisionFile
from rp_schema.models.decisions import DecisionItem

from planning_patch import patch_planning

patch_planning(tmp / "reference")
import rules_patch  # noqa: F401 - imported for its patches: #289, #290, #291

WHO = "Morgan Chen"
LINK = "https://code.example.invalid/example-org/replatforming/issues/"
MIGRATES = {"api", "ui", "facade-api"}
ENVELOPE = {"raised_by", "decided_by", "fingerprint", "added_by_hand"}
INTERNAL = {"Browser to UI", "Browser to API, through the gateway", "API to facade"}
REPLACED = {
    "token-service": "Entra ID issues the tokens.",
    "single-sign-on": "Entra ID signs people in.",
    "authorization-service": "Entra app roles replace it.",
    "authorization-policy-service": "Entra app roles replace it.",
    "directory": "Microsoft Graph replaces the LDAP lookups.",
}
# Synthetic addresses, inside each current environment's documentation range.
NET = {"system": "192.0.2", "uat": "198.51.100", "prod": "203.0.113"}
TARGET_ENV = g["TARGET_ENV"]

# Discovery couldn't find the addresses. The Network team gives them, and extraction puts them in current_state.
state = yaml.safe_load((tla / "current_state.yaml").read_text())
kept = [
    i
    for i in state["integrations"]
    if i["name"] not in INTERNAL and i["name"].lower().replace(" ", "-") not in REPLACED
]
for host, i in enumerate(kept, 10):
    for env, d in i["destinations"].items():
        d["ip"] = f"{NET[env]}.{host}"
(tla / "current_state.yaml").write_text(yaml.safe_dump(state, sort_keys=False, allow_unicode=True))

# #276: a TLA's own routes are not integrations
S.HOOKS["integrations"] = S.Hook(S._integrations, when=lambda _c, b: b["name"] not in INTERNAL)
# #278: a default CPU request where the current platform declares none
sizing = S.HOOKS["runtime_profile"].suggest


def with_cpu(ctx, bound):
    found = sizing(ctx, bound)
    if found:
        found["assumptions"] = re.sub(
            r"Sized from (\S+ \S+)\. cpu is unknown there\. Declared sizes\.",
            r"Sized from the sizes declared in \1.",
            found["assumptions"],
        )
    if found and found.get("storage") in (None, "unknown"):  # #278: Cloud Foundry's default disk
        found["storage"] = "1024M"
        found["assumptions"] += " storage is Cloud Foundry's default disk quota."
    if found and "cpu" not in found:
        found["cpu"] = "250m" if bound["repository"].endswith("-ui") else "500m"
        found["assumptions"] += " No CPU is declared, so cpu is a default guess to compare with measured use."
    return found


S.HOOKS["runtime_profile"] = S.Hook(with_cpu)

# #269: a `replace` may carry `routes` instead of `mechanism`. The agent still reads `mechanism`, so stand one in and
# swap it for the routes in the written file.
EDGE = "capability_disposition.edge_routing"
capabilities = T._Builder.capabilities


def with_routes(self, catalog):
    answer = self.answers.get("capability_disposition", {}).get(EDGE)
    if answer and "routes" in answer:
        answer["mechanism"] = "central_apim"
    capabilities(self, catalog)
    if answer and "routes" in answer:
        del answer["mechanism"]


T._Builder.capabilities = with_routes

# #277: a hand-added integration has a name
OFSAA = "integrations.ofsaa-database"
record = T._Builder._record


def with_name(self, did, iid, *args):
    return record(self, did, iid, *args) | ({"name": "OFSAA database"} if iid == OFSAA else {})


T._Builder._record = with_name


def capability(iid, s):
    if iid.endswith(".resilience"):
        return {"disposition": "retire", "reason": "Only the gateway uses Hystrix, and it does not migrate."}
    return s


def integration(iid, s):
    name = iid.split(".", 1)[1]
    return {"disposition": "retire", "reason": REPLACED[name]} if name in REPLACED else s


def config(iid, s):
    name = iid.split(".", 2)[2]
    if "eureka" in name or name.startswith("ldap."):
        return {**s, "destination": "remove", "reason": "Kubernetes DNS and Microsoft Graph replace the service."}
    if s.get("destination") == "key_vault_secret":
        # Key Vault secret names allow only letters, digits and hyphens
        return {**s, "target_name": re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-"), "delivery": "env_var"}
    # everything else, the new Graph settings included, is a Helm value
    return {**s, "destination": s.get("destination", "helm_value"), "target_name": name}


def as_suggested(_iid, s):
    return s


ANSWERS = {
    "will_migrate": lambda i, s: (
        {"will_migrate": True, "mirror_repo_url": "create"}
        if i.split("-zzt-")[1] in MIGRATES
        else {"will_migrate": False, "reason": "Not in the SDD."}
    ),
    "target_platform": as_suggested,
    "business_unit": lambda i, s: {"business_unit_abbr": "PLACEHOLDER-BU"},
    "capability_disposition": capability,
    "data_storage": lambda i, s: {
        "disposition": "migrate",
        "target_service": "Azure Database for PostgreSQL flexible server",
        "target_engine_version": "17",
        "migration_approach": "Ora2Pg for the schema, then an offline copy with Azure Data Factory in a planned outage",
    },
    "app_roles": as_suggested,
    "ldap_attributes": lambda i, s: {
        "disposition": "approved_directory_lookup",
        "target": {"cn": "displayName"}.get(i.rsplit(".", 1)[1], i.rsplit(".", 1)[1]),
    },
    "token_contract": lambda i, s: {
        "token_type": "access_token",
        "allowed_callers": ["apm9999999-zzt-ui", "apm9999999-zzt-api"],
        "required_roles": s["required_roles"],
    },
    "graph_access": lambda i, s: {"calling_identity": {"type": "workload_identity"}, "permissions": ["User.Read.All"]},
    "integrations": integration,
    "config": config,
    "ckp_cluster": lambda i, s: {
        "ckp_cluster": f"PLACEHOLDER-ckp-{i.split('.')[1].lower()}-cluster",
        "hostnames": [f"zzt.{i.split('.')[1].lower()}.example.invalid"],
        "namespace": "zzt",
    },
    "runtime_profile": as_suggested,
    "deployment": as_suggested,
    "infrastructure_configurations": as_suggested,
}
hand = {
    "hand": True,
    "disposition": "keep",
    "destinations": {TARGET_ENV[e]: {"ip": f"{n}.50", "ports": [1521]} for e, n in NET.items()},
}

number = 25  # discovery ended with ticket 24


def tickets(wave):
    global number
    run("plan", "zzt")
    r = CliRunner().invoke(cli, ["tickets", "zzt", "--root", str(tmp)])
    new = [s["node"] for s in json.loads(r.stdout)]
    for node in new:
        node_id = (
            node
            if isinstance(node, str)
            else "/".join(filter(None, (node["task_id"], node.get("repository"), node.get("environment"))))
        )
        r = CliRunner().invoke(cli, ["ticket", "set", "zzt", node_id, f"{LINK}{number}", "--root", str(tmp)])
        assert r.exit_code == 0, r.output
        print(f"  wave {wave} ticket {number}: {node_id}")
        number += 1


run("target-state", "zzt")
for wave in range(1, 7):
    tickets(wave)
    wrote = {}
    for did, answer in ANSWERS.items():
        p = tla / f"decisions/{did}.json"
        if not p.exists():
            continue
        doc = json.loads(p.read_text())
        d = DecisionFile.model_validate(doc)
        todo = {iid: answer(iid, _fields(s, ENVELOPE)) for iid, s in d.suggestions.items()}
        if did == "integrations" and todo:
            todo[OFSAA] = hand
        for iid, fields in todo.items():
            new = _stamp(d, iid, fields, WHO)
            if doc["answers"].get(iid) != new:
                doc["answers"][iid] = _fields(DecisionItem.model_validate(new), set())
                wrote[did] = wrote.get(did, 0) + 1
        p.write_text(json.dumps(doc, indent=2) + "\n")
    print("wave", wave, "answered", wrote)
    if not wrote:
        break
    assert run("target-state", "zzt").exit_code == 0
tickets("last")
assert run("target-state", "zzt", "--check").exit_code == 0

target = yaml.safe_load((tla / "target_state.yaml").read_text())
routes = json.loads((tla / "decisions/capability_disposition.json").read_text())["answers"][EDGE]["routes"]
for c in target["capabilities"]:
    if c["capability"] == "edge_routing":
        c.pop("mechanism", None)
        c.pop("contract", None)
        c["routes"] = routes
(tla / "target_state.yaml").write_text(yaml.safe_dump(target, sort_keys=False, allow_unicode=True, width=1000))

for p in sorted((tla / "decisions").glob("*.json")):
    doc = json.loads(p.read_text())
    print(f"== {p.stem}: {len(doc['suggestions'])} suggested, {len(doc['answers'])} answered")
nodes = yaml.safe_load((tla / "plan.yaml").read_text())["nodes"]
from collections import Counter

print("plan", len(nodes), Counter(n["status"] for n in nodes), "tickets", sum("ticket" in n for n in nodes))
print("planned", [n["task_id"] for n in nodes if n["status"] == "planned"])
print(
    "flows",
    len(target.get("flows") or []),
    "kv",
    len(target.get("key_vault_secrets") or []),
    "retired_config",
    len(target.get("retired_config") or []),
)
shutil.rmtree(out)
shutil.copytree(tla, out)
