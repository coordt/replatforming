"""Check the planning stage's frozen files against the models and the numbers on the page."""

from collections import Counter
from pathlib import Path

import yaml
from rp_schema.models import PlanFile, Readiness, ReadinessFinding

stage = Path(__file__).resolve().parents[2] / "docs/walkthrough/zzt/4-planning"
plan = yaml.safe_load((stage / "plan.yaml").read_text())
PlanFile.model_validate(plan)
Readiness.model_validate(yaml.safe_load((stage / "readiness.yaml").read_text()))
findings = list((stage / "evidence/readiness").rglob("*.yaml"))
for f in findings:
    ReadinessFinding.model_validate(yaml.safe_load(f.read_text()))

nodes = plan["nodes"]
assert len(nodes) == 185
assert not [n for n in nodes if n.get("n")]
assert Counter(n["status"] for n in nodes) == {"complete": 48, "planned": 53, "waiting_on_inputs": 84}
tickets = sorted(int(n["ticket"].rsplit("/", 1)[1]) for n in nodes if "ticket" in n)
assert [t for t in tickets if t >= 38] == list(range(38, 87)), tickets
by = {(n["task_id"], n.get("environment"), n.get("repository")): n for n in nodes}
REPOS = {"apm9999999-zzt-api", "apm9999999-zzt-facade-api", "apm9999999-zzt-ui"}
for (task, env, _), n in by.items():  # #284: a deployment or data move waits for every repository's validation
    if task in ("app_deploy_ckp", "data_store_move"):
        got = {
            (e["node"]["task_id"], e["node"]["environment"], e["node"]["repository"])
            for e in n["requires"]
            if e["node"]["task_id"] in ("app_basic_check_ckp", "app_verify_ckp")
        }
        before = {"DEV": None, "UAT": "DEV", "PROD": "UAT"}[env]
        assert got == (
            {(t, before, r) for t in ("app_basic_check_ckp", "app_verify_ckp") for r in REPOS} if before else set()
        )
print("ok:", len(findings), "findings")
