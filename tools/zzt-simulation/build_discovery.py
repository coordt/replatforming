"""Discovery: run the real extract, target-state and planner code over the evidence discovery_inputs.py prepares.

Works in a temporary root with the catalog changes the page specifies (catalog_patch.py) and #260's rules, which are
the same patches build_intake.py makes. Argument: output directory for the resulting data/zzt.
"""

import json
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

import yaml

yaml.SafeLoader = yaml.CSafeLoader  # same result, much faster
from click.testing import CliRunner
from rp_schema import planner as P
from rp_schema import suggestions as S
from rp_schema import target_state_agent as T
from rp_schema.cli import cli

from catalog_patch import patch_reference, patch_suggestions
from discovery_inputs import prepare

out = Path(sys.argv[1])
tmp = Path(tempfile.mkdtemp())
shutil.copytree(REPO / "reference", tmp / "reference")
patch_reference(tmp / "reference")
tla = tmp / "data/zzt"
prepare(tla)
patch_suggestions(tla)

TARGET_ENV = {"system": "DEV", "uat": "UAT", "prod": "PROD"}
# #274: suggest the environment names the reference files know
S.HOOKS["target_platform"] = S.Hook(
    lambda c, _b: (
        {"target_platform": "ckp"}
        | S.inputs("current_state.environments")
        | {
            "environments": [TARGET_ENV[e] for e in c.current["environments"]],
            "environment_mapping": {TARGET_ENV[e]: e for e in c.current["environments"]},
        }
    )
)

real_status, real_init, real_node, real_fill = P.decision_status, P._Planner.__init__, P._Planner.status, T._fill_gaps


# #260, rule 3: a Decision with no items is `made` once everything it requires is complete. The assert below checks it.
NOTHING_TO_DECIDE = {"external_user_identity", "identity_crosswalk"}


def status(did, d, dtype, target=None):
    s, items = real_status(did, d, dtype, target)
    return ("proposed" if not (d.suggestions or d.answers) and did not in NOTHING_TO_DECIDE else s), items


def init(self, data, catalogs):
    real_init(self, data, catalogs)
    self.empty = {
        k for k, d in data.decisions.items() if not (d.suggestions or d.answers) and k not in NOTHING_TO_DECIDE
    }


def fill(doc, rows, waits, proposed, catalogs, info):
    for name in [k for k, v in doc.items() if v == []]:
        if any(name in T._feeds(catalogs.decision_types[d]) for d in proposed):
            del doc[name]
    real_fill(doc, rows, waits, proposed, catalogs, info)


P.decision_status = T.decision_status = status
P._Planner.__init__ = init
T._fill_gaps = fill
P._Planner.status = lambda self, key: ("waiting_on_inputs", None) if key[0] in self.empty else real_node(self, key)


def run(*args):
    r = CliRunner().invoke(cli, [*args, "--root", str(tmp)])
    print(f"$ rp-schema {' '.join(args)}  -> exit {r.exit_code}")
    for line in r.output.strip().replace(str(tmp) + "/", "").splitlines()[:12]:
        print("   ", line[:240])
    if r.exception and not isinstance(r.exception, SystemExit):
        raise r.exception
    return r


(tla / "evidence/readiness/tla_access.yaml").write_text(
    "status: done\nsource: GitHub, CyberArk EPV and Venafi\nobserved_at: 2027-01-07\n"
    "basis: The BSC team can open the six ZZT repositories, the safes and the policies.\n"
)

run("extract", "zzt")
run("target-state", "zzt")
run("plan", "zzt")
run("target-state", "zzt", "--check")
run("plan", "zzt", "--check")
state = yaml.safe_load((tla / "current_state.yaml").read_text())
for name, repo in state["repositories"].items():
    print(f"  {name:32}", [c["capability"] for c in repo.get("capabilities", [])])
nodes = yaml.safe_load((tla / "plan.yaml").read_text())["nodes"]
state_of = {n["task_id"]: n["status"] for n in nodes}
ready = {
    n["task_id"]
    for n in nodes
    if (p := tla / f"decisions/{n['task_id']}.json").exists()
    and not json.loads(p.read_text())["suggestions"]
    and all(state_of[e["node"]["task_id"]] == "complete" for e in n.get("requires", []))
}
assert ready == NOTHING_TO_DECIDE, ready
print("nodes:", len(nodes), dict(Counter(n["status"] for n in nodes)), "tickets:", sum("ticket" in n for n in nodes))
for n in nodes:
    if n["status"] != "complete":
        print(f"  {n['status']:18}{n['task_id']}{' (ticket)' if 'ticket' in n else ''}")
for p in sorted((tla / "decisions").glob("*.json")):
    sug = json.loads(p.read_text())["suggestions"]
    print(f"== {p.stem}: {len(sug)}")
    for k, v in list(sug.items())[:12]:
        print("    ", k, json.dumps({a: b for a, b in v.items() if a != "raised_by"})[:260])
print("new tickets:", [(s["node"], s["responsible"]) for s in json.loads(run("tickets", "zzt").stdout)])
r = CliRunner().invoke(
    cli,
    [
        "ticket",
        "set",
        "zzt",
        "capability_disposition",
        "https://code.example.invalid/example-org/replatforming/issues/24",
        "--root",
        str(tmp),
    ],
)
assert r.exit_code == 0, r.output
run("plan", "zzt", "--check")
from jsonschema import Draft202012Validator

catalog = yaml.safe_load((tmp / "reference/decisions.yaml").read_text())["decisions"]
for did in ("will_migrate", "capability_disposition", "target_platform"):
    for k, v in json.loads((tla / f"decisions/{did}.json").read_text())["suggestions"].items():
        errors = list(
            Draft202012Validator(catalog[did]["schema"]).iter_errors({a: b for a, b in v.items() if a != "raised_by"})
        )
        assert not errors, (k, errors[0].message)
if out.exists():
    shutil.rmtree(out)
shutil.copytree(tla, out)
