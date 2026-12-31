"""Check the transformation stage's frozen files against the models, the numbers on the page and its links."""

import json
import re
from collections import Counter
from pathlib import Path

import yaml
from rp_schema.models import CurrentState, DecisionFile, PlanFile, Readiness, ReadinessFinding, TargetState
from rp_schema.models import task_results as R

L = yaml.CSafeLoader
walk = Path(__file__).resolve().parents[2] / "docs/walkthrough"
stage = walk / "zzt/5-transformation"
page = (walk / "5-transformation.md").read_text()


def load(rel, root=stage):
    return yaml.load((root / rel).read_text(), L)


plan, target = load("plan.yaml"), load("target_state.yaml")
PlanFile.model_validate(plan)
Readiness.model_validate(load("readiness.yaml"))
CurrentState.model_validate(load("current_state.yaml"))
for f in ("decisions/config.json", "stopped-run/config.json"):
    DecisionFile.model_validate(json.loads((stage / f).read_text()))
R.InfrastructureDeployed.model_validate(load("task_results/infrastructure_deployed.yaml"))
R.EntraOnboarding.model_validate(load("task_results/entra_onboarding.yaml"))
findings = list((stage / "evidence/readiness").rglob("*.yaml"))
for f in findings:
    ReadinessFinding.model_validate(yaml.load(f.read_text(), L))
for c in target["capabilities"]:  # #269: routes aren't in the model yet
    if c.pop("routes", None):
        c["mechanism"] = "central_apim"
TargetState.model_validate(target)
assert not re.search(r"pending_|unknown", (stage / "target_state.yaml").read_text().split("integrations:")[0])
assert "pending_" not in (stage / "target_state.yaml").read_text()
for env, flows in target["flows"].items():  # every flow names a network the target state has
    names = {n["name"] for n in target["networks"][env]}
    assert all({f["source_network"], f["destination_network"]} <= names for f in flows), env

nodes = plan["nodes"]
by = {(n["task_id"], n.get("environment"), n.get("repository", "")[15:], n.get("n", 0)): n for n in nodes}
assert len(nodes) == 187 and Counter(n["status"] for n in nodes) == {"complete": 175, "planned": 12}
assert {k for k in by if k[3]} == {("config", None, "", 1), ("config_management", None, "api", 1)}
assert Counter(k[0] for k, n in by.items() if n["status"] == "planned") == {
    "app_deploy_ckp": 3,
    "data_store_move": 1,
    "data_store_connectivity_ckp": 2,
    "app_basic_check_ckp": 3,
    "app_verify_ckp": 3,
}
assert all(k[1] == "PROD" for k, n in by.items() if n["status"] == "planned")
number = {k: int(n["ticket"].rsplit("/", 1)[1]) for k, n in by.items() if "ticket" in n}
assert max(number.values()) == 172
for k, t in {
    ("ldap_to_graph", None, "api", 0): 108,
    ("config_management", None, "facade-api", 0): 93,
    ("config", None, "", 1): 120,
    ("config_management", None, "api", 1): 121,
    ("data_store_move", "UAT", "", 0): 149,
    ("app_verify_ckp", "UAT", "api", 0): 144,
    ("data_store_assessment", None, "", 0): 45,
    ("data_store_schema", None, "api", 0): 47,
    ("data_store_schema", None, "facade-api", 0): 48,
    ("database_engine_change", None, "api", 0): 49,
    ("database_engine_change", None, "facade-api", 0): 50,
}.items():
    assert number[k] == t, k

CODE = {
    "mirror_repo",
    "java17_upgrade",
    "java21_upgrade",
    "config_management",
    "secret_management",
    "authz_replacement",
    "eureka_replacement",
    "ldap_to_graph",
    "logging_update",
    "probes_update",
    "dependency_upgrade",
    "repository_layout",
    "data_store_schema",
    "database_engine_change",
    "helm_values",
}
tasks = Counter(r for t, r in {(k[0], k[2]) for k in number if k[0] in CODE})
assert tasks == {"ui": 6, "facade-api": 14, "api": 15}, tasks

# the open questions of the stopped run
doc = json.loads((stage / "stopped-run/config.json").read_text())
assert len(set(doc["suggestions"]) - set(doc["answers"])) == 2

# the days, from each finding's date
import datetime as dt

HOLIDAYS = {dt.date(2027, 1, 18), dt.date(2027, 2, 15)}


def day(d):
    return sum(
        (dt.date(2027, 1, 4) + dt.timedelta(i)).weekday() < 5 and dt.date(2027, 1, 4) + dt.timedelta(i) not in HOLIDAYS
        for i in range((d - dt.date(2027, 1, 4)).days + 1)
    )


def done(check, *dims):
    f = load("/".join(["evidence/readiness", check, *dims]) + ".yaml")
    assert f["status"] == "done", (check, dims)
    return day(f["observed_at"])


A, F, U = (f"apm9999999-zzt-{r}" for r in ("api", "facade-api", "ui"))
for want, *check in [
    (27, "ldap_to_graph", A),
    (22, "config_management", A),
    (22, "config_management", F),
    (23, "data_store_assessment"),
    (22, "helm_values", "DEV", U),
    (31, "helm_values", "DEV", F),
    (31, "helm_values", "DEV", A),
    (25, "key_vault_secrets", "PROD"),
    (21, "mirror_repo", A),  # looked up again when the config answer changed its inputs (#289)
    (20, "infrastructure_deployed", "DEV"),
    (20, "infrastructure_deployed", "UAT"),
    (21, "infrastructure_deployed", "PROD"),
    (27, "firewall_requests", "DEV"),
    (30, "firewall_requests", "UAT"),
    (33, "firewall_requests", "PROD"),
    (31, "graph_permission_grant", "DEV"),
    (33, "graph_permission_grant", "UAT"),
    (36, "graph_permission_grant", "PROD"),
    (30, "data_store_schema", A),
    (30, "data_store_schema", F),
    (31, "database_engine_change", A),
    (30, "database_engine_change", F),
    (29, "app_deployed_ckp", "DEV", U),
    (32, "app_deployed_ckp", "DEV", F),
    (32, "app_deployed_ckp", "DEV", A),
    (34, "data_store_connectivity_ckp", "DEV", A),
    (34, "data_store_connectivity_ckp", "DEV", F),
    (35, "data_store_move", "DEV"),
    (36, "app_basic_check_ckp", "DEV", A),
    (37, "app_deployed_ckp", "UAT", A),
    (39, "data_store_connectivity_ckp", "UAT", A),
    (41, "data_store_move", "UAT"),
    (42, "app_basic_check_ckp", "UAT", A),
    (45, "app_verified_ckp", "UAT", F),
    (45, "app_verified_ckp", "UAT", U),
    (48, "app_verified_ckp", "UAT", A),
]:
    assert done(*check) == want, (check, done(*check), want)

for md in [walk / "5-transformation.md", *stage.rglob("*.md")]:
    text = md.read_text()
    slugs = {
        re.sub(r"[^\w\- ]", "", h).strip().lower().replace(" ", "-")
        for h in re.findall(r"^#+ (.+)$", text, re.MULTILINE)
    }
    for link in re.findall(r"\]\(([^)<]+)\)", text):
        path, _, anchor = link.partition("#")
        assert path.startswith("http") or not path or (md.parent / path).exists(), (md, link)
        assert path or anchor in slugs, (md, link)
print("ok:", len(findings), "findings")
