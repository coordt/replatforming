"""Planning: look up every pending readiness check, plan, and open the tickets.

Runs build_decisions.py first. Argument: output directory for the resulting data/zzt.
"""

import json
import runpy
import sys
from collections import Counter
from pathlib import Path

import yaml

HERE = Path(__file__).parent
out = Path(sys.argv[1])
sys.argv = ["build_decisions.py", str(out)]
g = runpy.run_path(str(HERE / "build_decisions.py"))
run, tla, tmp, cli, LINK = g["run"], g["tla"], g["tmp"], g["cli"], g["LINK"]

from click.testing import CliRunner
from rp_schema import planner as P

from basis import MISSING

# #281: mirror_repo records the image path, so it doesn't wait for it
owned = P._owned
P._owned = lambda path, tid: (tid == "mirror_repo" and path.endswith(".image")) or owned(path, tid)

# #269's routes aren't in the target-state model yet: take them out while the planner runs
target_path = tla / "target_state.yaml"
with_routes = target_path.read_text()
target = yaml.safe_load(with_routes)
for c in target["capabilities"]:
    if c["capability"] == "edge_routing":
        c.pop("routes")
        c["mechanism"] = "central_apim"
target_path.write_text(yaml.safe_dump(target, sort_keys=False, allow_unicode=True, width=1000))

UI = "apm9999999-zzt-ui"
PLATFORM_TICKET = "https://code.example.invalid/example-org/platform-requests/issues/7"
UI_NOT_NEEDED = {
    "java17_upgrade": "The repository has no Java.",
    "java21_upgrade": "The repository has no Java.",
    "data_store_schema": "The repository has no database, so it owns no schema.",
    "database_engine_change": "The repository has no database.",
    "data_store_connectivity_ckp": "The repository has no database.",
}
# #280: the only source is the node's own ticket, so no finding means not_started
MARKED = ("data_store_move", "data_store_connectivity_ckp", "app_basic_check_ckp", "app_verified_ckp")


def cmd(*args):
    r = CliRunner().invoke(cli, [*args, "--root", str(tmp)])
    assert r.exit_code == 0, (args, r.output, r.exception)
    return r.stdout


run("extract", "zzt")
pending = json.loads(cmd("readiness", "zzt"))
written, skipped = Counter(), Counter()
for p in pending:
    check = p["check"]
    performer = p.get("performer") or p["discovery"]["performer"]
    finding = p["finding"]
    path = tmp / finding if finding.startswith("data/") else tla / finding
    repo, env = p.get("repository"), p.get("environment")
    status, basis, extra = "not_started", MISSING.get(check), {}
    if repo == UI and check in UI_NOT_NEEDED:
        status, basis = "not_needed", UI_NOT_NEEDED[check]
    elif check == "app_verified_ckp" and env == "DEV":  # #285
        status, basis = "not_needed", "DEV is the first environment, so only the basic check applies there."
    elif check == "permit_to_build":
        status, basis = "done", "The records show ZZT's permit to build."
    elif check == "platform_onboarding" and env == "DEV":
        status, basis = "requested", "The DEV namespace does not exist. An open request asks for it."
        extra = {"ticket": PLATFORM_TICKET}
    if performer == "extraction" or (check in MARKED and status == "not_started"):
        skipped[performer] += 1
        continue
    if path.exists():  # an earlier stage answered it
        skipped["already found"] += 1
        continue
    assert basis, check
    path.parent.mkdir(parents=True, exist_ok=True)
    source = " ".join((p.get("source") or p["discovery"]["source"]).replace("<tla>", "zzt").split())
    path.write_text(
        yaml.safe_dump(
            {"status": status, **extra, "source": source, "observed_at": "2027-01-28", "basis": "Synthetic. " + basis},
            sort_keys=False,
            width=1000,
        ).replace("'2027-01-28'", "2027-01-28")
    )
    written[(performer, status)] += 1
print("pending", len(pending), "written", dict(written), "skipped", dict(skipped))

run("extract", "zzt")
readiness_path = tla / "readiness.yaml"
readiness = yaml.safe_load(readiness_path.read_text())
for p in pending:
    if p["check"] in MARKED:
        node = readiness["checks"].setdefault(p["check"], {})
        node = node.setdefault(p["environment"], {})
        if p.get("repository"):
            node = node.setdefault(p["repository"], {})
        node.setdefault("status", "not_started")
readiness_path.write_text(yaml.safe_dump(readiness, sort_keys=False, width=1000))

cmd("plan", "zzt")
specs = json.loads(cmd("tickets", "zzt"))
number = 38  # the decisions ended with ticket 37
print("new tickets", len(specs), dict(Counter(s["responsible"] for s in specs)))
api = next(s for s in specs if s["task_id"] == "mirror_repo" and s["repository"].endswith("zzt-api"))
for s in specs:
    node = (
        s["node"]
        if isinstance(s["node"], str)
        else "/".join(filter(None, (s["task_id"], s.get("repository"), s.get("environment"))))
    )
    cmd("ticket", "set", "zzt", node, f"{LINK}{number}")
    if s is api:
        print("zzt-api mirror_repo is ticket", number)
    number += 1
(tla / "tickets").mkdir(exist_ok=True)
(tla / "tickets/mirror_repo-zzt-api.json").write_text(json.dumps(api, indent=2) + "\n")
cmd("plan", "zzt")
assert json.loads(cmd("tickets", "zzt")) == []

nodes = yaml.safe_load((tla / "plan.yaml").read_text())["nodes"]
print("plan", len(nodes), dict(Counter(n["status"] for n in nodes)), "tickets", sum("ticket" in n for n in nodes))
print("waiting", dict(Counter(n["task_id"] for n in nodes if n["status"] == "waiting_on_inputs")))
print(
    "complete, not decision/investigation",
    [
        n["task_id"]
        for n in nodes
        if n["status"] == "complete" and not n["task_id"].startswith(("capability_", "inventory_"))
    ],
)
target_path.write_text(with_routes)
import shutil

shutil.rmtree(out)
shutil.copytree(tla, out)
