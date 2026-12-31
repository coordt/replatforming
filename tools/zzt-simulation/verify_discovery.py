"""docs/walkthrough/2-discovery.md matches the frozen files: excerpt, capability table, suggestions and numbers."""

import json
import re
from collections import Counter
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
z = REPO / "docs/walkthrough/zzt/2-discovery"
page = (REPO / "docs/walkthrough/2-discovery.md").read_text()
flat = " ".join(page.split())
cs = yaml.safe_load((z / "current_state.yaml").read_text())
repos = {k.removeprefix("apm9999999-zzt-"): v for k, v in cs["repositories"].items()}


def block(path):
    return yaml.safe_load(re.findall(r"```yaml\n(capability:.*?)```", path.read_text(), re.DOTALL)[-1])


def table(first):
    lines = page[page.index(f"| {first} |") :].split("\n\n", 1)[0].splitlines()
    return [
        [c.strip().replace("`", "").replace("*", "") for c in ln.strip("|").split("|")]
        for ln in lines
        if not set(ln) <= set("|- ")
    ]


def as_found(name):
    """A report as the investigators left it: the committed one, unless the answers changed it."""
    found = Path(__file__).parent / "reports-as-found" / name
    return found if found.exists() else z / "evidence" / name


# the capability table shows the reports as the investigators left them
head, *body = table("Capability | `api`")
unknown = 0
for cap, *cells in body:
    b = block(as_found(f"capability-{cap.replace('_', '-')}.md"))["repositories"]
    for repo, cell in zip(head[1:], cells, strict=True):
        e = b[f"apm9999999-zzt-{repo}"]
        want = (
            "–"
            if e["applicability"] == "absent"
            else "Unknown"
            if "unknown" in (e["applicability"], e.get("activation"))
            else e["activation"].capitalize()
        )
        assert cell == want, (cap, repo, cell, want)
        unknown += want == "Unknown"
    assert "unknown" not in json.dumps(
        [
            {k: v.get(k) for k in ("applicability", "activation")}
            for v in block(z / f"evidence/capability-{cap.replace('_', '-')}.md")["repositories"].values()
        ]
    ), cap
assert len(body) == 11 and unknown == 5, unknown

look = yaml.safe_load(re.search(r"```yaml\n(.*?)```", page, re.DOTALL)[1])
real = repos["api"]["ldap_lookups"][0]
assert all(real[k] == v for k, v in look.items())
assert len(real["attributes_requested"]) == 9

sug = {
    k.split(".")[1]: v
    for k, v in json.loads((z / "decisions/capability_disposition.json").read_text())["suggestions"].items()
}
rows = table("Capability | Today")[1:]
assert {r[0] for r in rows} == set(sug), set(sug)
for cap, _t, text in rows:
    assert text.startswith("Keep" if sug[cap]["disposition"] == "retain" else "Replace"), cap
assert sorted(sug["edge_routing"]["routes"].values()) == sorted(
    re.findall(r"\| `(kubernetes_ingress|central_apim|cluster_internal)`", page)
)
listed = table("What Zuul does")[1:]
assert [r[1] for r in listed] == [b["decision"] for b in sug["edge_routing"]["not_covered"]]

nodes = Counter(n["status"] for n in yaml.safe_load((z / "plan.yaml").read_text())["nodes"])
for s, n, _w in table("Status | Nodes")[1:]:
    assert nodes[s] == int(n), (s, n)
life = Counter(d["lifecycle"] for d in cs["dependency_lifecycles"])
inbound = sum(i["direction"] == "inbound" for i in cs["integrations"])
api = repos["api"]["config_items"]
migrate = json.loads((z / "decisions/will_migrate.json").read_text())["suggestions"]
for text in (
    f"Of {len(cs['dependency_lifecycles'])} dependency versions, {life['end_of_life']} are at end of life and {life['end_of_support']} at end of support. Another {life['unknown']}",
    f"{inbound} inbound and {len(cs['integrations']) - inbound} outbound",
    f"The API has {len(api)} configuration records, and {sum(i['is_secret'] is True for i in api)} of them",
    f"turns {len(cs['meta']['sources'])} files into one",
    f"It still has {sum(nodes.values())} nodes",
    f"hold {len(sug) + len(migrate) + 2} questions",
):
    assert text in flat, text
for link in re.findall(r"\]\(\./([^)#]+)", page):
    assert (REPO / "docs/walkthrough" / link).exists(), link
# no local path, and no bound value that looks like a secret
SECRET = re.compile(
    r"(?:password|secret|token)[\"']?\s*[:=]\s*[\"']?(?!unknown|REPLACE|\$|`|\|)[A-Za-z0-9+/_-]{8,}", re.IGNORECASE
)
for p in sorted(z.rglob("*")):
    if p.is_file():
        text = p.read_text()
        for bad in ("/Users/", "coordt", "scratchpad", "Q12", "answer key", "build report", "clean room"):
            if bad in text:
                raise SystemExit(f"LEAK {p.relative_to(z)}: {bad}")
        for m in SECRET.finditer(text):
            raise SystemExit(f"SECRET? {p.relative_to(z)}: {m[0][:12]}...")
print("page matches the files")
