"""Build ZZT's intake files. Argument: output directory for the finished stage folder.

The real extract/target-state/planner code runs with only #260's rules patched in: a missing
current_state/readiness is an empty one, and a Decision with no items is not `made`.
"""

import hashlib
import json
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "docs/walkthrough/zzt/1-intake/evidence"

import yaml
from click.testing import CliRunner
from rp_schema import planner as P
from rp_schema import target_state_agent as T
from rp_schema.cli import cli
from rp_schema.models import CurrentState

from catalog_patch import patch_reference, patch_suggestions

out = Path(sys.argv[1])
tmp = Path(tempfile.mkdtemp())
shutil.copytree(REPO / "reference", tmp / "reference")
patch_reference(tmp / "reference")
tla = tmp / "data/zzt"
(tla / "evidence").mkdir(parents=True)
for f in ("zzt-sdd.md", "zzt-cmdb.md"):
    shutil.copyfile(SRC / f, tla / "evidence" / f)
sha = {
    f"evidence/{f}": hashlib.sha256((tla / "evidence" / f).read_bytes()).hexdigest()
    for f in ("zzt-cmdb.md", "zzt-sdd.md")
}

patch_suggestions(tla)
org = "https://code.example.invalid/example-org"
info = {
    "meta": {"schema_version": 1, "sources": sha},
    "tla": "ZZT",
    "apm_id": "apm9999999",
    "business_unit": "Applied Technology",
    "business_unit_abbr": "unknown",
    "cost_center": "unknown",
    "dr_tier": 4,
    "app_owner": "Morgan Chen",
    "app_architect": "Alex Morgan",
    "health_notifications": [{"name": "ZZT-Support", "email": "ZZT-Support@example.invalid"}],
    "application_repos": {
        "apm9999999-zzt-api": f"{org}/apm9999999-ZZT-api",
        "apm9999999-zzt-facade-api": f"{org}/apm9999999-ZZT-facade-api/",
        "apm9999999-zzt-ui": f"{org}/apm9999999-ZZT-ui",
    },
    "infrastructure_repos": [f"{org}/apm9999999-zzt-infrastructure"],
    "isolation_zone_repo": f"{org}/apm9999999-zzt-isolation-zone",
    "target_regions": ["centralus"],
    "on_prem_access_required": True,
}
(tla / "tla_info.yaml").write_text(yaml.safe_dump(info, sort_keys=False, width=1000))


def run(*args):
    r = CliRunner().invoke(cli, [*args, "--root", str(tmp)])
    print(f"$ rp-schema {' '.join(args)}  -> exit {r.exit_code}")
    for line in r.output.strip().replace(str(tmp) + "/", "").splitlines()[:6]:
        print("   ", line)
    if r.exception and not isinstance(r.exception, SystemExit):
        raise r.exception
    return r


run("extract", "zzt")
(tla / "decisions").mkdir()
# --- #260's rules, until it is built ---
EMPTY = {
    "meta": {"schema_version": 1},
    "repositories": {},
    "dependency_lifecycles": [],
    "data_storage": [],
    "integrations": [],
    "environments": [],
    "runtime_profile": {},
    "deployment": {},
}
real_status, real_load, real_init, real_node = P.decision_status, T.load_model, P._Planner.__init__, P._Planner.status


def status(did, d, dtype, target=None):
    s, items = real_status(did, d, dtype, target)
    return ("proposed" if not (d.suggestions or d.answers) else s), items


def load(model, path, name):
    if model is CurrentState and not path.exists():
        return CurrentState.model_validate(EMPTY)
    return real_load(model, path, name)


def init(self, data, catalogs):
    real_init(self, data, catalogs)
    self.empty = {k for k, d in data.decisions.items() if not (d.suggestions or d.answers)}


P.decision_status = T.decision_status = status
T.load_model = load
P._Planner.__init__ = init
real_fill = T._fill_gaps


def fill(doc, rows, waits, proposed, catalogs, info):
    """A list no made Decision has filled is pending, not empty."""
    for name in [k for k, v in doc.items() if v == []]:
        if any(name in T._feeds(catalogs.decision_types[d]) for d in proposed):
            del doc[name]
    real_fill(doc, rows, waits, proposed, catalogs, info)


T._fill_gaps = fill
P._Planner.status = lambda self, key: ("waiting_on_inputs", None) if key[0] in self.empty else real_node(self, key)


def summary():
    nodes = yaml.safe_load((tla / "plan.yaml").read_text())["nodes"]
    print("nodes:", len(nodes), dict(Counter(n["status"] for n in nodes)))
    done = {n["task_id"] for n in nodes if n["status"] == "complete"}
    for s in ("planned", "complete", "waiting_on_inputs"):
        for n in (n for n in nodes if n["status"] == s):
            waits = [e["node"]["task_id"] for e in n.get("requires", []) if e["node"]["task_id"] not in done]
            print(f"  {s:18}{n['task_id']:35}after {waits}")


run("target-state", "zzt")
summary()
tp = tla / "decisions/target_platform.json"
doc = json.loads(tp.read_text())
doc["suggestions"]["target_platform.ZZT"]["raised_by"]["inputs"].append("evidence/zzt-sdd.md")
tp.write_text(json.dumps(doc, indent=2) + "\n")
r = run("readiness", "zzt")
print([(e["check"], e["performer"], e["status"]) for e in json.loads(r.stdout) if e["status"] == "unknown"])
print(r.stderr)

DAY1 = "2027-01-04"
findings = {
    "tla_access": (
        "not_started",
        "GitHub, CyberArk EPV and Venafi",
        "No BSC account can open the ZZT repositories, safes or policies.",
    ),
    "checkmarx_onboarding": (
        "not_started",
        "Checkmarx",
        "No Checkmarx project is registered for the ZZT mirror repositories.",
    ),
    "policy_exceptions": (
        "not_needed",
        "evidence/zzt-sdd.md",
        "The section 'Exception to policies & governance' says 'No Exceptions'.",
    ),
    "infrastructure_repo": ("not_started", "GitHub", "apm9999999-zzt-infrastructure does not exist."),
    "infrastructure_scaffolded": (
        "not_started",
        "GitHub",
        "The infrastructure repository does not exist, so nothing is scaffolded.",
    ),
}
(tla / "evidence/readiness").mkdir()
for cid, (s, src, basis) in findings.items():
    (tla / f"evidence/readiness/{cid}.yaml").write_text(
        yaml.safe_dump(
            {"status": s, "source": src, "observed_at": DAY1, "basis": basis}, sort_keys=False, width=1000
        ).replace(f"'{DAY1}'", DAY1)
    )
print("\n##### after the four findings")
run("extract", "zzt")
run("target-state", "zzt")
summary()
run("target-state", "zzt", "--check")
run("plan", "zzt", "--check")
r = run("tickets", "zzt")
specs = json.loads(r.stdout)
print("tickets:", [(s["node"], s["responsible"]) for s in specs])
for i, spec in enumerate(specs, 1):
    r = CliRunner().invoke(
        cli, ["ticket", "set", "zzt", spec["node"], f"{org}/replatforming/issues/{i}", "--root", str(tmp)]
    )
    assert r.exit_code == 0, r.output
run("plan", "zzt", "--check")
run("target-state", "zzt", "--check")
print("left to ticket:", len(json.loads(run("tickets", "zzt").stdout)))
print(json.dumps(next(x for x in specs if x["node"] == "tla_access"), indent=2))
print(json.dumps(next(x for x in specs if x["node"] == "inventory_configuration"), indent=2))
print(
    "non-empty decisions:",
    {
        p.stem: list(json.loads(p.read_text())["suggestions"])
        for p in (tla / "decisions").glob("*.json")
        if json.loads(p.read_text())["suggestions"]
    },
)
if out.exists():
    shutil.rmtree(out)
shutil.copytree(tla, out)
print("files:", len([p for p in out.rglob("*") if p.is_file()]))
