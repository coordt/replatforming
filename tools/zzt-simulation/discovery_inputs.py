"""Everything discovery starts from: the reports, the answers, tla_info.yaml and current_state.yaml.

A report that the answers didn't change is read from docs/walkthrough/zzt/2-discovery/, where it is committed.
reports-as-found/ holds the others as the investigators left them.
"""

import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml
from rp_schema.models import TlaInfo

HERE = Path(__file__).resolve().parent
WALK = HERE.parents[1] / "docs/walkthrough/zzt"
N = "apm9999999-zzt-"
ANSWERS = f"""# ZZT answers to the discovery questions

**Synthetic.** ZZT is a made-up application, so nobody could be asked.
Every answer here was written for the walkthrough. None was found in a repository or a document.

Asked 2027-01-08, answered 2027-01-11.
Morgan Chen is the application owner.

| # | Question | Answer | Answered by |
| --- | --- | --- | --- |
| 1 | `{N}api` has three LDAP lookups that nothing calls. Are they needed? | Yes. The API uses them to show user profile information: a person's name, email address and department (`cn`, `mail`, `department`). The call is missing from this copy of the code. The other six attributes aren't shown. | Morgan Chen |
| 2 | Does anything read the `ldap.*` settings in `{N}facade-api`? | No. They are left over from the project template. | Morgan Chen |
| 3 | Are the three Kafka Connect files in `{N}api` deployed? | No. They are from a trial that ended before release. No connector is running. | Morgan Chen |
| 4 | Who calls `{N}facade-api`? | Only `{N}api`, which signs in to it. That call is also missing from this copy of the code. The facade is internal. The UI needs two things from it, "Export ledger" and a health check, and both have to go through the API. This copy of the UI links to the facade directly. | Morgan Chen |
| 5 | Do the API and the facade use the same Oracle database? | Yes. Both host names in an environment lead to one Oracle 19c database. "ZZT DB (Temp)" in the SDD is this database, which has to stay reachable from Azure until the data has moved. | Database Services |
| 6 | Does the registry, `{N}eureka-server`, ask its clients to sign in? | No. The sign-in settings in its profiles are left over. It can be reached only from inside PCF. | PCF platform team |
| 7 | Where do the web server logs of `{N}ui` go? | To the console. The static buildpack sends them there. | PCF platform team |
| 8 | Is `{N}zuul-server` in production? | Yes, with the same two instances and 1 GB as the other environments. | PCF platform team |
| 9 | Is `{N}restapi-client` in production? | No. The support team uses it to test in `system` and `uat`. | Morgan Chen |
| 10 | Can we have the gateway's access logs for one full month? | Requested on 2027-01-11. Not received. | PCF platform team |
| 11 | Which size does the API run at in `system`: the manifest's one instance or the build file's two? | One. Deployments use the manifest. | PCF platform team |
"""

ABSENT = "{applicability: absent}"
CHANGES = {  # report: [(repository, new entry, answer number or reason)]
    "directory-lookup": [
        (
            "api",
            "{applicability: present, activation: active, mechanisms: [ldap], consumers: [{file: src/main/java/com/acme/zzt/utils/DirectoryLookup.java}]}",
            "Answer 1: the lookups are in use. The code that calls them is missing from the repository.",
        ),
        ("facade-api", ABSENT, "Answer 2: the settings are left over."),
    ],
    "messaging": [
        (
            "api",
            "{applicability: present, activation: inactive, mechanisms: [kafka]}",
            "Answer 3: no connector is running.",
        )
    ],
    "security": [
        ("eureka-server", "{applicability: present, activation: inactive}", "Answer 6: the settings are left over."),
        (
            "ui",
            ABSENT,
            "The role checks only hide controls. They protect nothing, so they are recorded under `authorization`, not as a capability.",
        ),
        (
            "restapi-client",
            ABSENT,
            "The repository only deploys somebody else's artifact and configures no security itself.",
        ),
    ],
    "application-logging": [
        (
            "ui",
            "{applicability: present, activation: active, mechanisms: [console], consumers: [{file: manifest.yml}]}",
            "Answer 7: the static buildpack logs to the console.",
        ),
        (
            "restapi-client",
            ABSENT,
            "The repository only deploys somebody else's artifact and configures no logging itself.",
        ),
    ],
    "resilience": [
        (
            "restapi-client",
            ABSENT,
            "The repository only deploys somebody else's artifact and configures no circuit breaker itself.",
        )
    ],
}

# what the gateway does that Central APIM will not do, and the Decision that settles each (#269)
BEHAVIORS = (
    "[{name: Removes cookies from requests and responses, decision: edge_routing}, "
    "{name: Times out after 5 s to connect or 30 s to read, decision: edge_routing}, "
    "{name: Times out a whole request after 40 s, decision: edge_routing}, "
    "{name: Issues a CSRF token, decision: security}, "
    "{name: Sets the content security policy, decision: security}, "
    "{name: Validates HTTP methods and headers, decision: security}]"
)


def add_repositories(tla):
    """Extraction adds the repositories the inventory found to tla_info.yaml (#214)."""
    rel = "evidence/inventory-repositories.md"
    report = (tla / rel).read_text()
    info = yaml.safe_load((tla / "tla_info.yaml").read_text())
    found = dict(re.findall(r"^## (\S+)\n\nURL: <(.+)>$", report, re.MULTILINE))
    assert info["application_repos"].items() <= found.items()
    info["application_repos"] = found
    info["meta"]["sources"][rel] = hashlib.sha256(report.encode()).hexdigest()
    TlaInfo.model_validate(info)
    (tla / "tla_info.yaml").write_text(yaml.safe_dump(info, sort_keys=False, width=1000))


def apply_answers(evidence):
    """The synthetic answers settle every `unknown` in the capability evidence blocks."""
    (evidence / "discovery-answers.md").write_text(ANSWERS)
    for cap, changes in CHANGES.items():
        p = evidence / f"capability-{cap}.md"
        text = p.read_text()
        note = (
            "## Settled after the first run\n\nUpdated 2027-01-11 from `discovery-answers.md`.\n"
            "The sections above are unchanged and show what the source alone said.\n\n"
            "| Repository | Why the evidence block changed |\n| --- | --- |\n"
        )
        for repo, entry, why in changes:
            text, n = re.subn(
                rf"^  {N}{repo}: \{{.*\}}$", lambda _m, r=repo, e=entry: f"  {N}{r}: {e}", text, flags=re.MULTILINE
            )
            assert n == 1, (cap, repo, n)
            note += f"| `{N}{repo}` | {why} |\n"
        text = text.replace("## Evidence block\n\n", "")
        assert text.count("```yaml\ncapability:") == 1, cap
        p.write_text(text.replace("```yaml\ncapability:", note + "\n## Evidence block\n\n```yaml\ncapability:"))
    p = evidence / "capability-edge-routing.md"
    text = p.read_text()
    text, n = re.subn(
        rf"^(  {N}zuul-server: \{{.*)\}}$",
        lambda m: m[1] + ", behaviors: " + BEHAVIORS + "}",
        text,
        flags=re.MULTILINE,
    )
    assert n == 1, n
    p.write_text(text)


def committed_state(tla):
    """The committed current_state.yaml without what `rp-schema extract` adds, so that the build still tests it."""
    state = yaml.safe_load((WALK / "2-discovery/current_state.yaml").read_text())
    for repo in state["repositories"].values():
        repo.pop("capabilities", None)
    sources = state["meta"]["sources"]
    state["meta"]["sources"] = {k: v for k, v in sources.items() if not k.startswith("evidence/capability-")}
    (tla / "current_state.yaml").write_text(yaml.safe_dump(state, sort_keys=False, width=1000, allow_unicode=True))


def prepare(tla):
    """Write discovery's starting files to `tla`. ZZT_REPOS, set by simulate.py --repos, rebuilds current_state.yaml."""
    shutil.copytree(WALK / "1-intake", tla)
    for folder in (WALK / "2-discovery/evidence", HERE / "reports-as-found"):
        for f in folder.glob("*.md"):
            shutil.copyfile(f, tla / "evidence" / f.name)
    add_repositories(tla)
    apply_answers(tla / "evidence")
    if repos := os.environ.get("ZZT_REPOS"):
        subprocess.run([sys.executable, HERE / "build_current_state.py", tla, repos], check=True)
    else:
        committed_state(tla)
