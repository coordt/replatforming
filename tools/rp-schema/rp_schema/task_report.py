"""Task catalog explorer: `reference/tasks.yaml` as one HTML page with a Mermaid graph, never committed.

`task_report` turns the catalog into nodes (tasks, distinct triggers, missing ids) and edges in execution
order (prerequisite -> dependent, trigger -> task). `to_mermaid` draws them; `render_html` embeds both.
"""

import json
from pathlib import Path

from .models.catalogs import (
    AppliesWhen,
    ConditionalRequire,
    PreviousEnvironmentRequire,
    Task,
    TransformationsRequire,
)
from .task_check import _tasks

CAPABILITY_OUTCOME = "capability_outcome"
COLUMNS = ["group", "id", "scope", "executor", "requires"]


def _label(tid: str, t: Task) -> str:
    who = t.executor.human.role if t.executor.human else "skill"
    marks: list[str] = ["⇢env"] if t.environments_in_order else []
    if t.changes_repository:
        marks.append({"application": "app", "infrastructure": "infra"}[t.changes_repository])
    return f"{tid}\n{t.scope} · {who}" + (f" · {' '.join(marks)}" if marks else "")


def task_report(reference: Path) -> tuple[dict, list[str]]:
    """(report, problems). Problems are malformed entries; dangling ids become `missing` nodes instead."""
    _, tasks, groups, problems = _tasks(reference)
    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    for tid, t in tasks.items():
        nodes[f"t_{tid}"] = {
            "label": _label(tid, t),
            "kind": "human" if t.executor.human else "skill",
            "group": t.group,
            "detail": {tid: t.model_dump(mode="json", exclude_none=True, exclude_defaults=True)},
        }
    chain_last: dict[str, str] = {}
    trigger_ids: dict[str, str] = {}  # distinct applies_when value -> node id
    for tid, t in tasks.items():
        me = f"t_{tid}"
        if isinstance(t.trigger, AppliesWhen):
            aw = t.trigger.applies_when
            gid = trigger_ids.setdefault(json.dumps(aw, sort_keys=True), f"g_{len(trigger_ids) + 1}")
            extra = " · ".join(f"{k}={v}" for k, v in aw.items() if k != "item")
            nodes.setdefault(
                gid,
                {
                    "label": aw["item"] + (f"\n{extra}" if extra else ""),
                    "kind": "trigger",
                    "detail": {"applies_when": aw},
                },
            )
            edges.append({"from": gid, "to": me, "kind": "trigger"})
        elif t.trigger == CAPABILITY_OUTCOME:
            nodes.setdefault(
                "g_cap", {"label": CAPABILITY_OUTCOME, "kind": "trigger", "detail": {"trigger": CAPABILITY_OUTCOME}}
            )
            edges.append({"from": "g_cap", "to": me, "kind": "trigger"})
        for r in t.requires:
            # one node per selector; drawing its members would repeat the chain, or draw a loop
            if isinstance(r, TransformationsRequire | PreviousEnvironmentRequire):
                sel = f"sel_{r.transformations}" if isinstance(r, TransformationsRequire) else "sel_previous"
                nodes.setdefault(sel, {"label": str(r), "kind": "selector", "detail": {"requires": r.model_dump()}})
                edges.append({"from": sel, "to": me, "kind": "requires"})
                continue
            req, when = (r, None) if isinstance(r, str) else (r.task, r.when)
            if req not in tasks:
                nodes.setdefault(
                    f"t_{req}", {"label": f"{req}\nmissing", "kind": "missing", "detail": {req: "not in tasks.yaml"}}
                )
            edges.append({"from": f"t_{req}", "to": me, "kind": "conditional" if when else "requires", "label": when})
        if t.changes_repository:  # file order is the chain order (tasks.yaml header)
            if prev := chain_last.get(t.changes_repository):
                edges.append({"from": prev, "to": me, "kind": "chain"})
            chain_last[t.changes_repository] = me
    titles = groups or {}
    rows = [
        [
            titles.get(t.group, t.group),
            tid,
            t.scope,
            t.executor.human.role if t.executor.human else "skill",
            "; ".join(
                f"{r.task} (when: {r.when})" if isinstance(r, ConditionalRequire) else str(r) for r in t.requires
            ),
        ]
        for tid, t in tasks.items()
    ]
    return {"groups": titles, "nodes": nodes, "edges": edges, "columns": COLUMNS, "rows": rows}, problems


ARROW = {"requires": "-->", "trigger": "-->", "conditional": "-.->", "chain": "==>"}
EDGE_STYLE = {"trigger": "stroke:#8c959f", "chain": "stroke:#8250df,stroke-width:2.5px"}


def _text(s: str) -> str:
    return s.replace('"', "#quot;").replace("\n", "<br/>")


def to_mermaid(report: dict, *, chain: bool = True, groups: bool = True) -> str:
    """A `flowchart LR` of the report.

    `chain=False` drops the implicit transformation-chain edges; `groups=False` drops the task group boxes.
    """
    lines = ["flowchart LR"]
    nodes = report["nodes"]
    shape = {nid: f'{nid}(["{_text(n["label"])}"])' if n["kind"] == "trigger" else f'{nid}["{_text(n["label"])}"]'
             for nid, n in nodes.items()}  # fmt: skip
    boxed = set()
    for gid, title in report.get("groups", {}).items() if groups else ():
        members = [nid for nid, n in nodes.items() if n.get("group") == gid]
        if members:
            lines += [f'  subgraph grp_{gid}["{_text(title)}"]', *(f"    {shape[m]}" for m in members), "  end"]
            boxed.update(members)
    lines += [f"  {shape[nid]}" for nid in nodes if nid not in boxed]
    lines += [f"  class {nid} {n['kind']}" for nid, n in nodes.items()]
    shown = [e for e in report["edges"] if chain or e["kind"] != "chain"]
    for e in shown:
        label = f"|{e['label']}|" if e.get("label") else ""
        lines.append(f"  {e['from']} {ARROW[e['kind']]}{label} {e['to']}")
    for kind, style in EDGE_STYLE.items():
        if idx := [str(i) for i, e in enumerate(shown) if e["kind"] == kind]:
            lines.append(f"  linkStyle {','.join(idx)} {style}")
    lines += [
        "  classDef skill fill:#ddf4ff,stroke:#0969da,color:#0a3069",
        "  classDef human fill:#fff1e5,stroke:#bc4c00,color:#762c00",
        "  classDef trigger fill:#f6f8fa,stroke:#8c959f,color:#1f2328",
        "  classDef missing fill:#ffebe9,stroke:#cf222e,color:#82071e",
        "  classDef selector fill:#fbefff,stroke:#8250df,color:#3e1f79",
    ]
    return "\n".join(lines)


def render_html(report: dict) -> str:
    """The report as one HTML page (the template sits beside this module; Mermaid loads from jsDelivr)."""
    data = {
        "edges": report["edges"],
        "nodes": report["nodes"],
        "columns": report["columns"],
        "rows": report["rows"],
        # keyed "<chain><groups>" as 0/1, one Mermaid text per toggle combination
        "mermaid": {
            f"{c:d}{g:d}": to_mermaid(report, chain=c, groups=g) for c in (True, False) for g in (True, False)
        },
    }
    page = Path(__file__).with_name("task_explorer.html").read_text(encoding="utf-8")
    return page.replace("__DATA__", json.dumps(data).replace("<", "\\u003c"))  # keeps "</script>" out
