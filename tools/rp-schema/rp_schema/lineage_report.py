"""Lineage map explorer (spec "The human view"): one self-contained HTML file, never committed.

`lineage_report` turns the walker's rows (the same ones the check sees) and the candidate sources into
plain data; `render_html` embeds it in a static page whose script filters, draws and collects picks into
a patch for `rp-schema lineage apply` (issue #61).
"""

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from .lineage import Row, extra, holder, under, walk
from .lineage_check import _rule_values, _tokens, decision_items, entry_shape_problem

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pydantic import BaseModel

# Holders of a Gap no existing source can close: it needs a new model field or Rule, so the explorer
# shows "model finding, no picker". ponytail: hand-kept list, revisit when a finding is fixed.
MODEL_FINDINGS = {
    "HelmValue.item",
    "RetiredConfig.item",
    "KeyVaultSecret.items",
    "AppConfigKey.items",
    "DataStore.item",
    "Integration.item",
    "KeyVaultSecret.consumers",
    "AppConfigKey.consumers",
    "TargetState.capabilities",
    "InfraConfiguration.needed",  # the infrastructure decision schema is a oneOf: no item fields to pick
    "InfraConfiguration.rationale",
    "TargetState.infrastructure_repos",
    "TargetState.isolation_zone_repo",
    "TargetState.on_prem_access_required",
    "EnvironmentToken.issuer",  # no input is named
    "EnvironmentToken.audience",
    "EnvironmentToken.tenant",
}


def _entry(row: Row) -> dict | None:
    """The row's own or inherited `x-origin`, or None when absent or not a single-kind mapping."""
    if (h := holder(row)) is None:
        return None
    e = extra(*h)["x-origin"]
    return e if entry_shape_problem(e) is None else None


def _model_paths(model: type[BaseModel], prefix: str = "", *, ancestors: bool = False) -> dict[str, str]:
    """Row path (and, with `ancestors`, every parent path) of `model` -> its field's description."""
    out: dict[str, str] = {}
    for r in walk(model).rows:
        cuts = [i for i, ch in enumerate(r.path) if ch in ".["] if ancestors else []
        for p in [*(r.path[:i] for i in cuts), r.path]:
            names = [t for t in _tokens(p) or () if t != "*" and not t.startswith("[")]
            cls, name = r.fields[len(names) - 1]
            out.setdefault(prefix + p, cls.model_fields[name].description or "")
    return out


def _decision_sources(reference: Path) -> dict[str, str]:
    """`<decision>.<item field>` -> the field's schema description."""
    out = {}
    for d in decision_items(reference):
        schema = d.get("schema")
        props = schema.get("properties") if isinstance(schema, dict) else None
        for k, v in props.items() if isinstance(props, dict) else ():
            desc = v.get("description") if isinstance(v, dict) else None
            if isinstance(k, str):
                out[f"{d['id']}.{k}"] = desc if isinstance(desc, str) else ""
    return out


def _rule_sources(reference: Path) -> dict[str, str]:
    """Rule address of every node in each `reference/*.yaml` with a top-level `meta.version` -> a value preview."""
    out: dict[str, str] = {}
    for f in sorted(Path(reference).glob("*.yaml")):
        try:
            doc = yaml.safe_load(f.read_text(encoding="utf-8"))
        except OSError, yaml.YAMLError, UnicodeDecodeError:
            continue
        meta = doc.get("meta") if isinstance(doc, dict) else None
        if isinstance(meta, dict) and "version" in meta:
            for path, node in _nodes({k: v for k, v in doc.items() if k != "meta"}, ""):
                addr = f"{f.name}#{path}"
                # keep only what the check accepts: under `[*]`, the rest must resolve in every entry
                if addr not in out and _rule_values(doc, path)[1] is None:
                    out[addr] = json.dumps(node, default=str)[:80]
    return out


def _nodes(node: Any, path: str) -> Iterator[tuple[str, Any]]:
    """(path, value) of every node below `node`: string mapping keys, and `[*]` for list items."""
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(k, str):
                p = f"{path}.{k}" if path else k
                yield p, v
                yield from _nodes(v, p)
    elif isinstance(node, list):
        for v in node:
            yield f"{path}[*]", v
            yield from _nodes(v, f"{path}[*]")


def _sources(target: type[BaseModel], current: type[BaseModel], tla: type[BaseModel], reference: Path) -> dict:
    """Candidate sources per Origin kind, as `[{value, description}]`."""
    kinds = {
        "direct": {**_model_paths(current, "current_state."), **_model_paths(tla, "tla_info.")},
        "decision": _decision_sources(reference),
        "rule": _rule_sources(reference),
        "derived": _model_paths(target, ancestors=True),
    }
    return {k: [{"value": v, "description": d} for v, d in c.items()] for k, c in kinds.items()}


def _triggers(reference: Path) -> dict[str, str]:
    """Decision id -> its trigger description. Anything malformed yields fewer entries."""
    out = {}
    for d in decision_items(reference):
        t = d.get("trigger")
        desc = t.get("description") if isinstance(t, dict) else None
        out[d["id"]] = desc if isinstance(desc, str) else ""
    return out


def _keys(row: Row) -> list[str]:
    out = []
    for cls, name in row.fields:
        for k in extra(cls, name).get("x-keys") or []:
            if isinstance(k, dict):
                out += [f"{kind}: {v}" for kind, v in k.items() if kind != "note"]
    return out


def _excluded(
    covers: list[str], inputs: dict[str, list[str]], by_path: dict[str, Row], derived: list[str]
) -> list[str]:
    """Derived candidates the entry covering `covers` can't take: a covered row is under it, or reachable from it."""
    reach = set(covers)  # rows whose derived inputs lead back to a covered row
    changed = True
    while changed:
        new = {q for q, ins in inputs.items() if q not in reach and any(i in reach for i in ins)}
        reach |= new
        changed = bool(new)
    return [p for p in derived if any(under(p, by_path[r]) for r in reach)]


def _picker(row: Row, h: tuple[type[BaseModel], str] | None, covers: dict, excluded: dict) -> dict:
    """The row's picker data: the holder the pick writes to, its `entry` (the patch's `old`), Derived exclusions."""
    if h is None:
        return {"holder": None, "inherited": False, "finding": False, "exclude": []}
    cls, name = h
    entry = extra(cls, name)["x-origin"]
    return {
        "holder": {
            "class": cls.__name__,
            "field": name,
            "entry": entry,
            "rows": len(covers[h]),
        },
        "inherited": h != row.fields[-1],
        "finding": isinstance(entry, dict) and "gap" in entry and f"{cls.__name__}.{name}" in MODEL_FINDINGS,
        "exclude": excluded[h],
    }


def lineage_report(target: type[BaseModel], current: type[BaseModel], tla: type[BaseModel], reference: Path) -> dict:
    """Rows with Origin, holder, waits-on, feeds, root Gaps with paths back, Gaps ranked, and candidate sources."""
    rows = walk(target).rows
    sources = _sources(target, current, tla, reference)
    derived = [s["value"] for s in sources["derived"]]
    src = {r.path: holder(r) for r in rows}
    covers: dict[
        tuple[type[BaseModel], str] | None, list[str]
    ] = {}  # holder -> the rows it covers (None: rows with no x-origin)
    for p, h in src.items():
        covers.setdefault(h, []).append(p)
    triggers = _triggers(reference)
    entry = {r.path: _entry(r) for r in rows}
    kind = {p: next((k for k in e if k != "note"), None) if e else None for p, e in entry.items()}
    value: dict[str, str] = {p: e[kind[p]] if e else "" for p, e in entry.items()}
    by_path = {r.path: r for r in rows}
    # derived inputs: every row under the derived path
    inputs = {p: [r.path for r in rows if under(value[p], r)] if kind[p] == "derived" else [] for p in by_path}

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
    excluded = {h: _excluded(c, inputs, by_path, derived) for h, c in covers.items()}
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
                **_picker(row, src[p], covers, excluded),
            }
        )
    gaps = sorted((p for p in by_path if kind[p] == "gap"), key=lambda p: -len(unblocks[p]))  # ties keep row order
    return {
        "sources": sources,
        "rows": out,
        "gaps": [{"path": p, "note": (entry[p] or {}).get("note", ""), "unblocks": len(unblocks[p])} for p in gaps],
    }


def render_html(report: dict) -> str:
    """The report as one self-contained HTML page (the template sits beside this module)."""
    page = Path(__file__).with_name("lineage_explorer.html").read_text(encoding="utf-8")
    return page.replace("__DATA__", json.dumps(report).replace("<", "\\u003c"))  # keeps "</script>" out
