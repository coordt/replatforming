"""Task catalog explorer: `reference/tasks.yaml` as one HTML page with a Mermaid graph, never committed.

`task_report` turns the catalog into nodes (tasks, distinct triggers, missing ids) and edges in execution
order (prerequisite -> dependent, trigger -> task). `to_mermaid` draws them; `render_html` embeds both.
"""

import json
from pathlib import Path

from .models.catalogs import AppliesWhen, Task
from .task_check import _tasks

CAPABILITY_OUTCOME = "capability_outcome"


def _label(tid: str, t: Task) -> str:
    who = t.executor.human.role if t.executor.human else "skill"
    marks: list[str] = ["⇢env"] if t.environments_in_order else []
    if t.changes_repository:
        marks.append({"application": "app", "infrastructure": "infra"}[t.changes_repository])
    return f"{tid}\n{t.scope} · {who}" + (f" · {' '.join(marks)}" if marks else "")


def task_report(reference: Path) -> tuple[dict, list[str]]:
    """(report, problems). Problems are malformed entries; dangling ids become `missing` nodes instead."""
    _, tasks, problems = _tasks(reference)
    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    for tid, t in tasks.items():
        nodes[f"t_{tid}"] = {
            "label": _label(tid, t),
            "kind": "human" if t.executor.human else "skill",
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
    return {"nodes": nodes, "edges": edges}, problems


ARROW = {"requires": "-->", "trigger": "-->", "conditional": "-.->", "chain": "==>"}
EDGE_STYLE = {"trigger": "stroke:#8c959f", "chain": "stroke:#8250df,stroke-width:2.5px"}


def to_mermaid(report: dict, *, chain: bool = True) -> str:
    """A `flowchart LR` of the report; `chain=False` drops the implicit transformation-chain edges."""
    lines = ["flowchart LR"]
    for nid, n in report["nodes"].items():
        text = n["label"].replace('"', "#quot;").replace("\n", "<br/>")
        lines.append(f'  {nid}(["{text}"])' if n["kind"] == "trigger" else f'  {nid}["{text}"]')
        lines.append(f"  class {nid} {n['kind']}")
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
    ]
    return "\n".join(lines)


def render_html(report: dict) -> str:
    """The report as one HTML page (the template sits beside this module; Mermaid loads from jsDelivr)."""
    data = {
        "edges": report["edges"],
        "nodes": report["nodes"],
        "chain": to_mermaid(report),
        "plain": to_mermaid(report, chain=False),
    }
    page = Path(__file__).with_name("task_explorer.html").read_text(encoding="utf-8")
    return page.replace("__DATA__", json.dumps(data).replace("<", "\\u003c"))  # keeps "</script>" out
