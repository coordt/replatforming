"""The frozen files validate against the models, and the page's numbers match them."""

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

import yaml
from rp_schema.models import DecisionFile, PlanFile, Readiness, TargetState, TlaInfo

z = REPO / "docs/walkthrough/zzt/1-intake"
for model, f in ((TlaInfo, "tla_info"), (Readiness, "readiness"), (TargetState, "target_state"), (PlanFile, "plan")):
    model.model_validate(yaml.safe_load((z / f"{f}.yaml").read_text()))
decisions = sorted((z / "decisions").glob("*.json"))
filled = [p.stem for p in decisions if DecisionFile.model_validate_json(p.read_text()).suggestions]
nodes = yaml.safe_load((z / "plan.yaml").read_text())["nodes"]
print("valid;", len(decisions), "decisions, filled:", filled)
print(len(nodes), "nodes", dict(Counter(n["status"] for n in nodes)), "tickets:", sum("ticket" in n for n in nodes))
print("no edges:", [n["task_id"] for n in nodes if n["status"] == "planned" and not n.get("requires")])
inv = [
    n
    for n in nodes
    if n["task_id"].startswith(("inventory_", "capability_")) and n["task_id"] != "capability_disposition"
]
print(
    "investigations:",
    len(inv),
    "behind inventory_configuration:",
    sum(any(e["node"]["task_id"] == "inventory_configuration" for e in n["requires"]) for n in inv),
)
for f in ("tla_info", "readiness"):
    for rel, h in yaml.safe_load((z / f"{f}.yaml").read_text())["meta"]["sources"].items():
        assert hashlib.sha256((z / rel).read_bytes()).hexdigest() == h, rel
print("source hashes match")

page = (REPO / "docs/walkthrough/1-intake.md").read_text()
files = {f: yaml.safe_load((z / f"{f}.yaml").read_text()) for f in ("tla_info", "target_state")}
finding = yaml.safe_load((z / "evidence/readiness/policy_exceptions.yaml").read_text())
for block, src in zip(
    re.findall(r"```yaml\n(.*?)```", page, re.DOTALL), (files["tla_info"], files["target_state"], finding), strict=True
):
    doc = yaml.safe_load(block)
    assert all(src[k] == v for k, v in doc.items()), json.dumps(doc, default=str)
print("page excerpts match the files")
ev = {f: (z / f"evidence/zzt-{f}.md").read_text() for f in ("sdd", "cmdb")}
print(
    {
        f"{f}:{w}": len(re.findall(w, t, re.IGNORECASE))
        for f, t in ev.items()
        for w in ("ldap", "cost ?center", "ofsaa", "appmail", "Temp")
    }
)
