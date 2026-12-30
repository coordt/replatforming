"""Lineage map check (spec "The check", ADR 0021): the `x-origin` problem class of `rp-schema check`.

`check_lineage` returns problems and prints the one-line summary to stderr. `rule_problem` resolves a
Rule address against `reference/`; the catalog check reuses it for `resolves_in`.
"""

import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any, get_args, get_origin

import yaml
from pydantic import BaseModel

from .lineage import Walk, extra, strip, under, walk

if TYPE_CHECKING:
    from collections.abc import Mapping

KINDS = ("direct", "decision", "rule", "derived", "task", "gap")
_TOKEN = re.compile(r"\[[^\]]*\]|\{[^}]*\}|[^.\[\]{}]+")


def _tokens(path: str) -> list[str] | None:
    """Split a path into segments (`name`, `*`, `[*]`, `[kind=x]`, `{name}`); None when malformed."""
    toks, pos = [], 0
    for m in _TOKEN.finditer(path):
        gap = path[pos : m.start()]
        if gap != ("." if toks and not m.group().startswith("[") else ""):
            return None
        toks.append(m.group())
        pos = m.end()
    return toks if toks and pos == len(path) else None


def _model_has_path(model: type[BaseModel], path: str) -> bool:
    """Does `path` (row path syntax) resolve to a field, or anything under one, of `model`?"""
    toks = _tokens(path) if isinstance(path, str) else None
    if not toks:
        return False
    tp: Any = model
    for tok in toks:
        tp = _step(strip(tp)[0], tok)
        if tp is None:
            return False
    return True


def _step(tp: Any, tok: str) -> Any:
    """The type reached from `tp` by one path segment, or None."""
    if tok.startswith("["):
        if get_origin(tp) is not list:
            return None
        item, disc = strip(get_args(tp)[0])
        inner = tok[1:-1]
        if inner == "*":
            return item
        key, _, want = inner.partition("=")
        hits = [m for m in get_args(item) if disc and get_args(m.model_fields[disc].annotation)[0] == want]
        return hits[0] if want and key == disc and hits else None
    if tok == "*":
        return get_args(tp)[1] if get_origin(tp) is dict else None
    if isinstance(tp, type) and issubclass(tp, BaseModel) and tok in tp.model_fields:
        return tp.model_fields[tok].annotation
    return None


def rule_values(root: Any, path: str) -> tuple[list[Any], str | None]:
    """Resolve a Rule path under every `{name}`/`[*]` entry. Returns (values, problem)."""
    toks = _tokens(path)
    if toks is None:
        return [], f"malformed path {path!r}"
    nodes = [root]
    for tok in toks:
        if tok.startswith("[") and tok != "[*]":
            return [], f"{tok} is not allowed in a Rule path"
        out = []
        for n in nodes:
            if tok == "[*]":
                if not isinstance(n, list) or not n:
                    return [], f"{tok}: no entries to resolve under"
                out += n
            elif tok.startswith("{"):
                if not isinstance(n, dict) or not n:
                    return [], f"{tok}: no entries to resolve under"
                out += n.values()
            elif isinstance(n, dict) and tok in n:
                out.append(n[tok])
            else:
                return [], f"{tok} does not resolve"
        nodes = out
    return nodes, None


def load_rule_file(reference: Path, address: Any) -> tuple[Any, str, str | None]:
    """Split a Rule address and load its file. Returns (document, path, problem)."""
    if not isinstance(address, str) or address.count("#") > 1:
        return None, "", f"malformed Rule address {address!r}"
    file, sep, path = address.partition("#")
    if not file:
        return None, "", f"Rule address {address!r} has no file"
    if not sep or not path:
        return None, "", f"Rule address {address!r} has no #path"
    ref = reference.resolve()
    target = (ref / file).resolve()
    if not target.is_relative_to(ref):
        return None, "", f"Rule file {file!r} is outside reference/"
    if target.suffix not in (".yaml", ".yml"):
        return None, "", f"Rule file {file!r} is not YAML"
    if not target.is_file():
        return None, "", f"Rule file {file!r} is missing"
    try:
        return yaml.safe_load(target.read_text(encoding="utf-8")), path, None
    except yaml.YAMLError, UnicodeDecodeError:
        return None, "", f"Rule file {file!r} does not parse"


def rule_problem(reference: Path, address: Any, *, mapping: bool = False) -> str | None:
    """Why a Rule address (`<file>#<path>`, relative to `reference`) is bad, or None if it resolves.

    A literal key must exist. At `{name}` and `[*]` there must be at least one entry and the rest of the
    path must resolve under every entry. With `mapping`, every resolved value must be a mapping.
    """
    doc, path, problem = load_rule_file(Path(reference), address)
    if problem:
        return problem
    values, problem = rule_values(doc, path)
    if problem:
        return f"Rule {address!r}: {problem}"
    if mapping and not all(isinstance(v, dict) for v in values):
        return f"Rule {address!r} must resolve to a mapping"
    return None


def load_decisions(reference: Path) -> tuple[dict[Any, Any], str | None]:
    """Raw `decisions` mapping (type id -> record) of `decisions.yaml`. Returns (entries, problem); never raises."""
    try:
        doc = yaml.safe_load((Path(reference) / "decisions.yaml").read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        return {}, f"decisions.yaml: cannot read: {type(e).__name__}"
    entries = doc.get("decisions") if isinstance(doc, dict) else None
    if not isinstance(entries, dict):
        return {}, "decisions.yaml: decisions is absent or not a mapping"
    return entries, None


def decision_items(reference: Path) -> dict[str, dict]:
    """Decision type id -> record, for the `decisions.yaml` entries with a string key and a mapping value."""
    return {k: v for k, v in load_decisions(reference)[0].items() if isinstance(k, str) and isinstance(v, dict)}


def catalog_task_ids(reference: Path) -> set[str] | None:
    """The task ids (keys) of `tasks.yaml`, or None when the file is absent. Never raises."""
    path = Path(reference) / "tasks.yaml"
    if not path.exists():
        return None
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError, yaml.YAMLError, UnicodeDecodeError:
        return set()
    tasks = doc.get("tasks") if isinstance(doc, dict) else None
    return {k for k in tasks if isinstance(k, str)} if isinstance(tasks, dict) else set()


def task_id_problem(tid: Any, task_ids: set[str], decision_ids: Mapping[str, Any] | set[str]) -> str | None:
    """Why `tid` is not a catalog task id, or None. A decision type id is never one (ADR 0023)."""
    if not isinstance(tid, str):
        return f"task id {tid!r} is not a string"
    if tid in task_ids:
        return None
    if tid in decision_ids:
        return f"{tid!r} is a decision type id, not a task id"
    return f"unknown task id {tid!r}"


def _decision_fields(reference: Path) -> dict[str, set[str]]:
    """Decision id -> its item fields, from `decisions.yaml`."""
    out: dict[str, set[str]] = {}
    for did, d in decision_items(reference).items():
        schema = d.get("schema")
        props = schema.get("properties") if isinstance(schema, dict) else None
        out[did] = {k for k in props if isinstance(k, str)} if isinstance(props, dict) else set()
    return out


def entry_shape_problem(entry: Any) -> str | None:
    """Check 2 for one `x-origin` / `x-keys` entry: a mapping with one known kind and a non-empty string."""
    if not isinstance(entry, dict):
        return "malformed x-origin: not a mapping"
    kinds = [k for k in entry if k != "note"]
    if len(kinds) != 1:
        return f"malformed x-origin: needs exactly one kind of {', '.join(KINDS)}, got {kinds}"
    if kinds[0] not in KINDS:
        return f"malformed x-origin: unknown kind {kinds[0]!r}"
    if not isinstance(entry[kinds[0]], str) or not entry[kinds[0]]:
        return f"malformed x-origin: {kinds[0]} needs a non-empty string"
    return None


def _entry_problem(entry: Any, ctx: dict, *, mapping: bool = False) -> str | None:
    """Checks 2-6 for one `x-origin` / `x-keys` entry. Returns the problem or None."""
    if problem := entry_shape_problem(entry):
        return problem
    kind = next(k for k in entry if k != "note")
    value = entry[kind]
    if kind == "rule":
        return rule_problem(ctx["reference"], value, mapping=mapping)
    if kind == "task" and ctx["task_ids"] is not None:
        err = task_id_problem(value.partition(".")[0], ctx["task_ids"], ctx["decisions"])
        if err:
            return f"task {value!r}: {err}"
    return None if kind == "gap" or _resolves(kind, value, ctx) else f"dangling {kind} {value!r}"


def _resolves(kind: str, value: str, ctx: dict) -> bool:
    """Does a `direct`, `decision`, `task` or `derived` value point at something that exists?"""
    head, _, rest = value.partition(".")
    if kind == "task":  # `{environment}` and `{repository}` read the task model's map of that name
        model = ctx["tasks"].get(head)
        path = re.sub(r"^\{environment\}", "environments.*", rest)
        path = re.sub(r"^\{repository\}", "repositories.*", path)
        return bool(model and rest and _model_has_path(model, path))
    if kind == "direct":
        model = {"current_state": ctx["current"], "tla_info": ctx["tla"]}.get(head)
        return bool(model and rest and _model_has_path(model, rest))
    if kind == "decision":
        return rest in ctx["decisions"].get(head, ())
    return _model_has_path(ctx["target"], value)


def check_lineage(
    target: type[BaseModel],
    current: type[BaseModel],
    tla: type[BaseModel],
    reference: Path,
    tasks: Mapping[str, type[BaseModel]] | None = None,
) -> list[str]:
    """Check every row's `x-origin` and every dict field's `x-keys`. Prints the summary line to stderr.

    `tasks` maps a task id to its `task_results/<task_id>.yaml` model; a `task` Origin resolves against it.
    """
    w = walk(target)
    ctx = {
        "target": target,
        "current": current,
        "tla": tla,
        "reference": reference,
        "decisions": _decision_fields(reference),
        "tasks": tasks or {},
        "task_ids": catalog_task_ids(reference),
    }
    problems, origin = _origin_problems(w, ctx)
    problems += _key_problems(w, ctx)
    # derived edges: row -> every row under the target path
    edges = {p: [r.path for r in w.rows if under(e["derived"], r)] for p, e in origin.items() if "derived" in e}
    gaps = {p for p, e in origin.items() if "gap" in e}
    blocked: set[str] = set()
    changed = True
    while changed:
        changed = False
        for p, outs in edges.items():
            if p not in blocked and any(o in gaps or o in blocked for o in outs):
                blocked.add(p)
                changed = True
    problems += [f"derived cycle: {c}" for c in find_cycles(edges)]
    print(f"lineage: {len(w.rows)} fields, {len(gaps)} gaps, {len(blocked)} blocked by gap", file=sys.stderr)
    return problems


def _origin_problems(w: Walk, ctx: dict) -> tuple[list[str], dict[str, dict]]:
    """Checks 1-6 for every row. Returns (problems, row path -> its valid entry)."""
    problems: list[str] = []
    seen: set[tuple[type, str]] = set()  # an inherited entry is checked once, where it is written
    origin: dict[str, dict] = {}
    for row in w.rows:
        src = next(((c, n) for c, n in reversed(row.fields) if "x-origin" in extra(c, n)), None)
        if src is None:
            problems.append(f"{row.path}: no x-origin")
            continue
        entry = extra(*src)["x-origin"]
        err = _entry_problem(entry, ctx)
        if err is None:
            origin[row.path] = entry
        elif src not in seen:
            problems.append(f"{row.path}: {err}")
        seen.add(src)
    return problems, origin


def _key_problems(w: Walk, ctx: dict) -> list[str]:
    """Check 7: every dict field has one valid `x-keys` entry per dict level."""
    problems: list[str] = []
    for path, levels in w.dict_levels.items():
        row = next((r for r in w.rows if under(path, r)), None)
        names = [t for t in _tokens(path) or () if t != "*" and not t.startswith("[")]
        keys = extra(*row.fields[len(names) - 1]).get("x-keys") if row and names else None
        if not isinstance(keys, list) or len(keys) != levels:
            problems.append(f"{path}: dict field needs {levels} x-keys entries")
            continue
        errs = [_entry_problem(k, ctx, mapping=True) for k in keys]
        problems += [f"{path}: x-keys {e}" for e in errs if e]
    return problems


def find_cycles(edges: dict[str, list[str]]) -> list[str]:
    """Check 8: each cycle found by DFS over the derived edges, as `a -> b -> a`."""
    state: dict[str, int] = {}  # 1 = on the DFS stack, 2 = done
    found: list[str] = []

    def dfs(p: str, stack: list[str]) -> None:
        state[p] = 1
        for o in edges.get(p, ()):
            if state.get(o) == 1:
                found.append(" -> ".join([*stack[stack.index(o) :], o]))
            elif o not in state:
                dfs(o, [*stack, o])
        state[p] = 2

    for p in edges:
        if p not in state:
            dfs(p, [p])
    return found


def when_requires(dtype: dict) -> tuple[list[str], list[str]]:
    """The decision type ids a trigger's `when` names, in `decided:` items and in `data:` conditions' `decisions:`.

    A malformed shape names nothing; `_when_problems` reports it.
    """
    when = w if isinstance(trig := dtype.get("trigger"), dict) and isinstance(w := trig.get("when"), list) else []
    conds = [c for c in when if isinstance(c, dict)]
    items = [d.get("item") for c in conds if isinstance(d := c.get("decided"), dict)]
    listed = [i for c in conds if "data" in c and isinstance(ids := c.get("decisions"), list) for i in ids]
    return [i.split(".")[0] for i in items if isinstance(i, str)], [i for i in listed if isinstance(i, str)]


def _models(tp: Any) -> list[type[BaseModel]]:
    """Every model reachable from a field type through Opt, unions, list and dict values."""
    tp, _ = strip(tp)
    if isinstance(tp, type) and issubclass(tp, BaseModel):
        return [tp]
    return [m for a in get_args(tp) for m in _models(a)]


def _field_path_ok(model: type[BaseModel], names: list[str]) -> bool:
    """Do the literal field names resolve in turn from `model`, looking through lists, dicts and unions?"""
    cands = [model]
    for i, name in enumerate(names):
        hits = [m.model_fields[name].annotation for m in cands if name in m.model_fields]
        if not hits:
            return False
        cands = [m for h in hits for m in _models(h)]
        if not cands and i < len(names) - 1:
            return False
    return True


def _factor_problem(factor: str, ctx: dict) -> str | None:
    """Does one `for_each` factor (`tla`, a `current_state`/`tla_info` path, or `<decision>.<field>`) resolve?"""
    if factor == "tla":
        return None
    if "#" in factor:  # a Rule address
        return rule_problem(ctx["reference"], factor)
    head, _, rest = factor.partition(".")
    if head in ctx["decisions"]:
        return None if rest.split(".")[0] in ctx["decisions"][head] else f"{factor!r} is not a field of {head}"
    model = {"current_state": ctx["current"], "tla_info": ctx["tla"]}.get(head)
    names = [t for t in rest.split(".") if t and t != "*" and not t.startswith("{")]
    return None if model and names and _field_path_ok(model, names) else f"{factor!r} does not resolve"


def _trigger_problems(trigger: Any, ctx: dict) -> list[str]:
    """Problems in one decision's `trigger`; every malformed shape is a problem, never an error."""
    if not isinstance(trigger, dict):
        return ["trigger is absent or not a mapping"]
    problems = []
    for_each, item_id = trigger.get("for_each"), trigger.get("item_id")
    bound = {"tla"}
    if not isinstance(for_each, str):
        problems.append("trigger.for_each is missing or not a string")
    else:
        bound |= {n for m in re.findall(r"\{(\w+)\}|\bas (\w+)", for_each) for n in m if n}
        for part in for_each.split(" x "):
            err = _factor_problem(re.sub(r"\s+as \w+$", "", part.strip()), ctx)
            problems += [f"trigger.for_each: {err}"] if err else []
    if not isinstance(item_id, str):
        problems.append("trigger.item_id is missing or not a string")
    else:
        unbound = [n for n in re.findall(r"\{(\w+)\}", item_id) if n not in bound]
        problems += [f"trigger.item_id: {{{n}}} is not bound by for_each" for n in unbound]
    return problems + _when_problems(trigger.get("when", []), ctx)


def _data_problems(c: dict, ctx: dict) -> list[str]:
    """Problems in a `data:` condition: its `decisions:` lists known ids, including every one its prose names."""
    ids = c.get("decisions", [])
    if not (isinstance(ids, list) and all(isinstance(i, str) for i in ids)):
        return [f"trigger.when: decisions must be a list of decision type ids, got {ids!r}"]
    problems = [f"trigger.when: decisions names unknown decision type {i!r}" for i in ids if i not in ctx["decisions"]]
    if ctx["id"] in ids:
        problems.append(f"trigger.when: decisions names its own decision type {ctx['id']!r}")
    prose = str(c["data"])
    problems += [
        f"trigger.when: data names {i!r}, which is missing from decisions"
        for i in ctx["decisions"]
        # a segment of a data or file path (`current_state.deployment`) is not a reference
        if i != ctx["id"] and i not in ids and re.search(rf"(?<![\w./]){re.escape(i)}(?!\w)", prose)
    ]
    return problems


def _when_problems(when: Any, ctx: dict) -> list[str]:
    """Problems in a trigger's `when` list: `decided:` conditions, and `decisions:`, valid only on `data:` ones."""
    if not isinstance(when, list):
        return ["trigger.when is not a list"]
    problems = []
    for c in when:
        if isinstance(c, dict) and "data" in c:  # the prose itself is never evaluated
            problems += _data_problems(c, ctx)
            continue
        if isinstance(c, dict) and "decisions" in c and len(c) > 1:  # alone, it is reported as malformed below
            problems.append("trigger.when: decisions is only read on a data: condition")
        d = c.get("decided") if isinstance(c, dict) else None
        item, field = (d.get("item"), d.get("field")) if isinstance(d, dict) else (None, None)
        dec = item.partition(".")[0] if isinstance(item, str) else None
        if not (dec and isinstance(field, str)):
            problems.append(f"trigger.when: malformed condition {c!r}")
        elif dec not in ctx["decisions"]:
            problems.append(f"trigger.when: decided names unknown decision {item!r}")
        elif field not in ctx["decisions"][dec]:
            problems.append(f"trigger.when: decided field {field!r} is not a field of {dec}")
    return problems


def _transformations_problem(where: str, node: Any) -> list[str]:
    ok = isinstance(node, dict) and isinstance(node.get("transformations"), list)
    return [] if ok else [f"{where}: needs a transformations list"]


def _capability_problems(cid: str, c: Any) -> list[str]:
    """Problems in one `capabilities.yaml` entry (ADR 0022)."""
    if not isinstance(c, dict):
        return [f"{cid}: not a mapping"]
    problems = []
    detects, mechs, sugg = c.get("detects"), c.get("mechanisms"), c.get("suggestion")
    if not (isinstance(detects, list) and detects and all(isinstance(d, str) and d for d in detects)):
        problems.append(f"{cid}: detects needs a non-empty list of mechanism names")
    if not isinstance(c.get("investigation"), str):
        problems.append(f"{cid}: investigation needs a subskill path")
    problems += _transformations_problem(f"{cid}.retire", c.get("retire"))
    if not isinstance(mechs, dict):
        problems.append(f"{cid}: mechanisms needs a mapping, empty when no replacement is defined")
        mechs = {}
    for m, node in mechs.items():
        problems += _transformations_problem(f"{cid}.mechanisms.{m}", node)
    disp = sugg.get("disposition") if isinstance(sugg, dict) else None
    if disp not in ("retain", "replace", "retire"):
        problems.append(f"{cid}: suggestion needs a disposition of retain, replace or retire")
    elif disp == "replace" and sugg.get("mechanism") not in mechs:
        problems.append(f"{cid}: suggestion mechanism {sugg.get('mechanism')!r} is not in mechanisms")
    return problems


def check_capabilities(reference: Path) -> list[str]:
    """Check the shape of `capabilities.yaml` and that every `contracts` key names a known mechanism."""
    try:
        doc = yaml.safe_load((Path(reference) / "capabilities.yaml").read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        return [f"capabilities.yaml: cannot read: {type(e).__name__}"]
    caps = doc.get("capabilities") if isinstance(doc, dict) else None
    if not isinstance(caps, dict) or not caps:
        return ["capabilities.yaml: capabilities is absent or not a non-empty mapping"]
    problems = [f"capabilities.yaml: {p}" for cid, c in caps.items() for p in _capability_problems(str(cid), c)]
    contracts = doc.get("contracts", {})
    if not isinstance(contracts, dict):
        return [*problems, "capabilities.yaml: contracts is not a mapping"]
    for cid, by_mech in contracts.items():
        if not isinstance(by_mech, dict):
            problems.append(f"capabilities.yaml: contracts.{cid}: not a mapping")
            continue
        mechs = caps[cid].get("mechanisms") if isinstance(caps.get(cid), dict) else None
        for m, settings in by_mech.items():
            if not isinstance(mechs, dict) or m not in mechs:
                problems.append(f"capabilities.yaml: contracts.{cid}.{m}: no such capability mechanism")
            elif not isinstance(settings, list) or not settings:
                problems.append(f"capabilities.yaml: contracts.{cid}.{m}: needs a non-empty list of settings")
    return problems


def _feeds_problems(feeds: Any, target: type[BaseModel]) -> list[str]:
    if not isinstance(feeds, list) or not feeds:
        return ["feeds: must be a non-empty list of target-state paths"]
    return [f"feeds: {f!r} is not a target-state path" for f in feeds if not _model_has_path(target, f)]


def check_catalog(
    current: type[BaseModel], tla: type[BaseModel], target: type[BaseModel], reference: Path
) -> list[str]:
    """Check every `decisions.yaml` entry: `trigger`, `feeds`, `schema`, `resolves_in`, no retired `sections` key."""
    entries, problem = load_decisions(reference)
    if problem:
        return [problem]
    ctx = {"current": current, "tla": tla, "reference": reference, "decisions": _decision_fields(reference)}
    problems = []
    for did, d in entries.items():
        if not isinstance(did, str) or not isinstance(d, dict):
            problems.append(f"decisions.{did}: not a mapping under a string decision type id")
            continue
        if "sections" in d:
            problems.append(f"{did}: sections: renamed to feeds")
        problems += [f"{did}: {p}" for p in _trigger_problems(d.get("trigger"), ctx | {"id": did})]
        problems += [f"{did}: {p}" for p in _feeds_problems(d.get("feeds"), target)]
        if not isinstance(d.get("schema"), dict):
            problems.append(f"{did}: schema: missing or not a mapping")
        if "resolves_in" in d and (err := rule_problem(reference, d["resolves_in"])):
            problems.append(f"{did}: resolves_in: {err}")
    return problems
