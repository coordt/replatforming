"""Lineage map explorer (spec "The human view"): one self-contained HTML file, never committed.

`lineage_report` turns the walker's rows (the same ones the check sees) into plain data; `render_html`
embeds it in a static page whose script only filters and draws.
"""

import json
from pathlib import Path
from typing import TYPE_CHECKING

import yaml

from .lineage import Row, walk
from .lineage_check import KINDS, _extra, _under

if TYPE_CHECKING:
    from pydantic import BaseModel


def _entry(row: Row) -> dict | None:
    """The row's own or inherited `x-origin`, or None when absent or not a single-kind mapping."""
    for cls, name in reversed(row.fields):
        if "x-origin" in _extra(cls, name):
            e = _extra(cls, name)["x-origin"]
            kinds = [k for k in e if k != "note"] if isinstance(e, dict) else []
            return e if len(kinds) == 1 and kinds[0] in KINDS and isinstance(e[kinds[0]], str) else None
    return None


def _triggers(reference: Path) -> dict[str, str]:
    """Decision id -> its trigger description. Anything malformed yields fewer entries."""
    try:
        doc = yaml.safe_load((Path(reference) / "decisions.yaml").read_text(encoding="utf-8"))
    except OSError, yaml.YAMLError, UnicodeDecodeError:
        return {}
    items = doc.get("decisions") if isinstance(doc, dict) else None
    out = {}
    for d in items if isinstance(items, list) else []:
        if isinstance(d, dict) and isinstance(d.get("id"), str):
            t = d.get("trigger")
            desc = t.get("description") if isinstance(t, dict) else None
            out[d["id"]] = desc if isinstance(desc, str) else ""
    return out


def _keys(row: Row) -> list[str]:
    out = []
    for cls, name in row.fields:
        for k in _extra(cls, name).get("x-keys") or []:
            if isinstance(k, dict):
                out += [f"{kind}: {v}" for kind, v in k.items() if kind != "note"]
    return out


def lineage_report(target: type[BaseModel], reference: Path) -> dict:
    """Rows with Origin, waits-on, feeds, root Gaps with paths back, plus Gaps ranked by fields unblocked."""
    rows = walk(target).rows
    triggers = _triggers(reference)
    entry = {r.path: _entry(r) for r in rows}
    kind = {p: next((k for k in e if k != "note"), None) if e else None for p, e in entry.items()}
    value: dict[str, str] = {p: e[kind[p]] if e else "" for p, e in entry.items()}
    by_path = {r.path: r for r in rows}
    # derived inputs: every row under the derived path
    inputs = {p: [r.path for r in rows if _under(value[p], r)] if kind[p] == "derived" else [] for p in by_path}

    def chains(p: str, stack: tuple[str, ...]) -> list[list[str]]:
        """Paths from p down to each root Gap reachable through derived inputs."""
        out = []
        for i in inputs[p]:
            if i in stack:
                continue
            out += [[i]] if kind[i] == "gap" else [[i, *c] for c in chains(i, (*stack, i))]
        return out

    def decisions(p: str, stack: tuple[str, ...]) -> list[str]:
        own = [value[p].split(".")[0]] if kind[p] == "decision" else []
        for i in inputs[p]:
            if i not in stack:
                own += decisions(i, (*stack, i))
        return list(dict.fromkeys(own))

    chain = {p: chains(p, (p,)) for p in by_path}
    feeds = {p: [q for q in by_path if p in inputs[q]] for p in by_path}
    unblocks = {p: [q for q in by_path if kind[p] == "gap" and any(c[-1] == p for c in chain[q])] for p in by_path}
    out = []
    for p, row in by_path.items():
        e = entry[p] or {}
        roots = {}
        for c in chain[p]:
            roots.setdefault(c[-1], [p, *c])
        out.append(
            {
                "path": p,
                "group": p.split(".")[0].split("[")[0],
                "kind": kind[p],
                "value": value[p],
                "note": e.get("note"),
                "keys": _keys(row),
                "waits": [{"decision": d, "when": triggers.get(d, "")} for d in decisions(p, (p,))],
                "feeds": feeds[p],
                "blocked_by": [
                    {"gap": g, "note": (entry[g] or {}).get("note", ""), "path": path} for g, path in roots.items()
                ],
                "unblocks": unblocks[p],
            }
        )
    gaps = sorted((p for p in by_path if kind[p] == "gap"), key=lambda p: -len(unblocks[p]))  # ties keep row order
    return {
        "rows": out,
        "gaps": [{"path": p, "note": (entry[p] or {}).get("note", ""), "unblocks": len(unblocks[p])} for p in gaps],
    }


def render_html(report: dict) -> str:
    """The report as one self-contained HTML page (the template sits beside this module)."""
    page = Path(__file__).with_name("lineage_explorer.html").read_text(encoding="utf-8")
    return page.replace("__DATA__", json.dumps(report).replace("<", "\\u003c"))  # keeps "</script>" out
