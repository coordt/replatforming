"""Milestones and longest path of a plan.yaml, from the catalog durations. Argument: the built data/zzt folder.

Work starts the day after the readiness lookups (Day 18). Besides the plan's edges, a node that reads `provisioned`
waits for its environment's infrastructure_deployed and entra_onboarding, as `rp-schema schedule` draws it.
"""

import sys
from pathlib import Path

import yaml

from planning_patch import patch_planning

REPO = Path(__file__).resolve().parents[2]
import shutil
import tempfile

ref = Path(tempfile.mkdtemp()) / "reference"
shutil.copytree(REPO / "reference", ref)
from catalog_patch import patch_reference

patch_reference(ref)
patch_planning(ref)
tasks = yaml.safe_load((ref / "tasks.yaml").read_text())["tasks"]
nodes = yaml.safe_load((Path(sys.argv[1]) / "plan.yaml").read_text())["nodes"]


def key(n):
    return (n["task_id"], n.get("environment"), n.get("repository"), n.get("n", 0))


by_key = {key(n): n for n in nodes}
memo = {}


def end(k):
    if k not in memo:
        n = by_key[k]
        if n["status"] == "complete":
            memo[k] = (18, None)
        else:
            before = [key(e["node"]) for e in n.get("requires", [])]
            if k[0] != "mirror_repo" and "application" in tasks[k[0]].get("reads", []):  # the image path
                before += [b for b in by_key if b[0] == "mirror_repo" and (k[2] is None or b[2] == k[2])]
            if "provisioned" in tasks[k[0]].get("reads", []):
                envs = [k[1]] if k[1] else ["DEV", "UAT", "PROD"]
                before += [
                    (t, e, None, 0) for t in ("infrastructure_deployed", "entra_onboarding") for e in envs if t != k[0]
                ]
            start, previous = max([(end(b)[0], b) for b in before] + [(18, None)], key=lambda x: x[0])
            memo[k] = (start + tasks[k[0]]["duration_days"], previous)
    return memo[k]


# PROD is dated on the cutover page (#232), so the path ends at UAT
last = max((k for k in by_key if k[1] != "PROD"), key=lambda k: end(k)[0])
print("longest path:")
k = last
while k and by_key[k]["status"] != "complete":
    print(f"  ends day {end(k)[0]:5}  {k[0]} {k[1] or ''} {k[2] or ''}")
    k = end(k)[1]
for env in ("DEV", "UAT", "PROD"):
    for t in (
        "infrastructure_deployed",
        "entra_onboarding",
        "firewall_requests",
        "app_deploy_ckp",
        "data_store_move",
        "app_basic_check_ckp",
        "app_verify_ckp",
    ):
        print(env, t, max(end(k)[0] for k in by_key if k[0] == t and k[1] == env))
for k in sorted(by_key, key=str):
    if k[0] in ("mirror_repo", "ldap_to_graph", "database_engine_change", "dependency_upgrade", "helm_values") and (
        k[2] or ""
    ).endswith("zzt-api"):
        print("api", k[0], k[1], end(k)[0])
