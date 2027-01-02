"""Editing `duration_days` and plain `requires` entries in `tasks.yaml` and `decisions.yaml` from the schedule page.

The catalogs are edited as text, at the positions PyYAML's events report, so everything but the edited values
stays byte for byte. Each result is parsed again and compared with the intended document before anything is written.
"""

import copy
import hashlib
import shutil
import tempfile
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple

import yaml

from .decision_tool import _WRITE, NAME, ToolError
from .models.catalogs import ConditionalRequire, TransformationsRequire
from .planner import Catalogs, PlanError, load_catalogs
from .schedule import schedule
from .schedule_dates import load_holidays, with_dates
from .task_check import _duration_problems, check_reference, check_tasks

if TYPE_CHECKING:
    from collections.abc import Generator

FILES = {"tasks": "tasks.yaml", "decisions": "decisions.yaml"}  # top-level key -> file
PLATFORMS = ("ckp", "aca")


def load(root: Path) -> Catalogs:
    """The catalogs under `root`, held to `rp-schema check`'s task rules; PlanError listing every problem.

    A malformed `holidays.yaml` is a PlanError here too, so the command, the page and a save all refuse it.
    """
    catalogs = load_catalogs(root / "reference")  # first: a file of the wrong shape is one clear error
    if problems := check_tasks(root / "reference"):
        raise PlanError("\n".join(problems))
    load_holidays(root / "reference")
    return catalogs


def _dated(root: Path, catalogs: Catalogs, platform: str) -> dict:
    """The platform's schedule on the calendar, from the first working day after today."""
    return with_dates(schedule(catalogs, platform), load_holidays(root / "reference"), date.today())


# --- YAML positions ---


class _Node(NamedTuple):
    """One YAML node and where it sits in the source; `start` includes its anchor."""

    kind: str  # scalar, alias, seq or map
    start: int
    end: int  # of its last token, so without trailing comments or blank lines
    anchor: str | None = None
    value: Any = None  # a scalar's string, a seq's nodes, or a map's {key: (key node, value node)}
    flow: bool = False


def _tree(text: str) -> _Node:
    """The document's root node, with aliases kept as aliases."""
    events = yaml.parse(text, Loader=yaml.SafeLoader)

    def build(e: Any) -> _Node:
        start, end = e.start_mark.index, e.end_mark.index
        if isinstance(e, yaml.AliasEvent):
            return _Node("alias", start, end, e.anchor)
        if isinstance(e, yaml.ScalarEvent):
            return _Node("scalar", start, len(text[:end].rstrip()), e.anchor, e.value)
        children = []
        while not isinstance(child := next(events), yaml.CollectionEndEvent):
            children.append(build(child))
        if child.end_mark:
            closing = child.end_mark.index if e.flow_style or not children else children[-1].end
        else:
            closing = children[-1].end
        if isinstance(e, yaml.SequenceStartEvent):
            return _Node("seq", start, closing, e.anchor, children, bool(e.flow_style))
        pairs = {k.value: (k, v) for k, v in zip(children[::2], children[1::2], strict=True)}
        return _Node("map", start, closing, e.anchor, pairs, bool(e.flow_style))

    return build(next(e for e in events if isinstance(e, yaml.NodeEvent)))


def _line(text: str, start: int, end: int) -> tuple[int, int]:
    """The whole lines that `start` to `end` touches, newline included."""
    last = text.find("\n", end)
    return text.rfind("\n", 0, start) + 1, len(text) if last < 0 else last + 1


def _requires(entry: _Node) -> _Node | None:
    return entry.value["requires"][1] if "requires" in entry.value else None


# --- one file's edit ---


def _plain(requires: list) -> list[str]:
    return [r for r in requires if isinstance(r, str)]


def _merged(old: list, want: list[str]) -> list:
    """`old` without the plain entries `want` drops, then the ones it adds. Other entries stay."""
    return [r for r in old if not isinstance(r, str) or r in want] + [w for w in want if w not in old]


def _list_splices(text: str, entry: _Node, v: _Node, want: list[str], *, moved: bool) -> list:
    """The splices that turn the list `v` (not an alias) into `want`; `moved`: its anchor now lives elsewhere."""
    key = entry.value["requires"][0]
    kept = [i for i in v.value if i.kind != "scalar" or i.value in want]
    added = [w for w in want if w not in [i.value for i in v.value if i.kind == "scalar"]]
    empty = not kept and not added
    out = []
    if v.flow:
        if empty:
            return [(*_line(text, key.start, v.end), "")]
        opening = text.index("[", v.start)
        if "#" in text[opening : v.end]:
            raise ToolError(422, "a requires list with a comment inside its brackets must be edited by hand")
        out.append((opening, v.end, f"[{', '.join([text[i.start : i.end] for i in kept] + added)}]"))
    else:
        out = [(*_line(text, i.start, i.end), "") for i in v.value if i not in kept]
        if empty:
            return [(*_line(text, key.start, key.end), ""), *out]
        first = v.value[0]
        prefix = text[_line(text, first.start, first.start)[0] : first.start]  # the indentation and "- "
        after = _line(text, v.value[-1].start, v.value[-1].end)[1]
        out.append((after, after, "".join(f"{prefix}{w}\n" for w in added)))
    if moved:
        out.append((v.start - 1, v.start + len(f"&{v.anchor}"), ""))  # the space before `&name` too
    return out


def _new_line(text: str, entry: _Node, requires: list[str]) -> tuple[int, int, str]:
    """A `requires` line for an entry without one, after `reads` in a task and `trigger` in a decision."""
    before = next(k for k in ("reads", "trigger", "duration_days") if k in entry.value)
    key, value = entry.value[before]
    at = _line(text, key.start, value.end)[1]
    indent = " " * (key.start - _line(text, key.start, key.start)[0])
    return at, at, f"{indent}requires: [{', '.join(requires)}]\n"


def _alias_splice(text: str, entry: _Node, source: _Node, requires: list) -> tuple[int, int, str]:
    """An entry that aliased `source` gets a list of its own; an empty one drops the key."""
    key, v = entry.value["requires"]
    if not requires:
        return *_line(text, key.start, v.end), ""
    others = iter(text[i.start : i.end] for i in source.value if i.kind != "scalar")
    return v.start, v.end, f"[{', '.join(r if isinstance(r, str) else next(others) for r in requires)}]"


def _number(days: float) -> str:
    return str(int(days) if days == int(days) else days)


def _anchored(entries: dict[str, _Node]) -> dict[str, tuple[str, _Node]]:
    """Each anchored `requires` list and the entry that holds it, by anchor name."""
    anchored = {}
    for eid, e in entries.items():
        if (v := _requires(e)) and v.kind == "seq" and v.anchor:
            anchored[v.anchor] = (eid, v)
    return anchored


def _takeovers(text: str, entries: dict[str, _Node], rewritten: set[str]) -> dict[str, tuple[int, int, str]]:
    """A rewritten anchored list, by anchor: the first entry that keeps aliasing it takes over list and anchor."""
    lists, out = _anchored(entries), {}
    for eid, entry in entries.items():
        v = _requires(entry)
        if v and v.kind == "alias" and eid not in rewritten and v.anchor not in out:
            owner, source = lists.get(v.anchor, (None, None))
            if source and owner in rewritten:
                out[v.anchor] = (v.start, v.end, text[source.start : source.end])
    return out


def _requires_splices(text: str, entries: dict[str, _Node], eid: str, change: tuple[list, list], moved: set) -> list:
    """The splices that take entry `eid`'s `requires` to `change`: (the plain ids wanted, the whole new list)."""
    want, new_list = change
    entry = entries[eid]
    v = _requires(entry)
    if v is None:
        return [_new_line(text, entry, new_list)]
    if v.kind == "alias":
        return [_alias_splice(text, entry, _anchored(entries)[str(v.anchor)][1], new_list)]
    return _list_splices(text, entry, v, want, moved=v.anchor in moved)


def _edit(text: str, section: str, edits: dict[str, dict]) -> str:
    """`text` with each entry of `section` given its new `duration_days` and plain `requires`."""
    entries = {k: v for k, (_, v) in _tree(text).value[section][1].value.items()}
    expected = copy.deepcopy(yaml.safe_load(text))
    takeovers = _takeovers(text, entries, {e for e, change in edits.items() if "requires" in change})
    splices = list(takeovers.values())

    for eid, change in edits.items():
        if entries[eid].flow:
            raise ToolError(422, f"{eid}: a {{...}} entry must be edited by hand")
        if "duration_days" in change:
            old = entries[eid].value["duration_days"][1]
            splices.append((old.start, old.end, _number(change["duration_days"])))
            expected[section][eid]["duration_days"] = change["duration_days"]
        old_list = expected[section][eid].get("requires") or []
        new_list = _merged(old_list, change.get("requires", _plain(old_list)))
        if new_list == old_list:
            continue
        if new_list:
            expected[section][eid]["requires"] = new_list
        else:
            del expected[section][eid]["requires"]
        splices += _requires_splices(text, entries, eid, (change["requires"], new_list), set(takeovers))

    for start, end, new in sorted(splices, reverse=True):
        text = text[:start] + new + text[end:]
    try:
        safe = yaml.safe_load(text) == expected
    except yaml.YAMLError:
        safe = False
    if not safe:
        raise ToolError(422, f"{FILES[section]}: cannot make this edit safely; edit the file by hand")
    return text


# --- the page's requests ---


def _read(root: Path) -> tuple[dict[str, bytes], str]:
    """Both editable catalogs' bytes by section, and the version that names them."""
    try:
        raw = {s: (root / "reference" / name).read_bytes() for s, name in FILES.items()}
    except OSError as e:
        raise PlanError(f"{Path(e.filename).name}: cannot read") from None
    return raw, hashlib.sha256(b"\0".join(raw.values())).hexdigest()


def view(root: Path, platform: str) -> dict:
    """The platform's schedule, what each entry's editable and fixed values are, and the version on disk."""
    _, version = _read(root)  # before loading: a change in between then reads as stale, never as current
    catalogs = load(root)
    entries = {}
    for tid, task in catalogs.tasks.tasks.items():
        fixed = [
            f"requires {requirement.task} when {requirement.when}"
            if isinstance(requirement, ConditionalRequire)
            else f"requires every {requirement.transformations} transformation"
            if isinstance(requirement, TransformationsRequire)
            else f"the previous environment's {', '.join(requirement.previous_environment)}"
            for requirement in task.requires
            if not isinstance(requirement, str)
        ]
        if task.environments_in_order:
            fixed.append("environments_in_order: each environment waits for the previous one")
        if task.changes_repository:
            fixed.append("transformation chain: its place follows the catalog's order")
        entries[tid] = {"duration_days": task.duration_days, "requires": _plain(task.requires), "fixed": fixed}
    for did, d in catalogs.decision_types.items():
        entries[did] = {"duration_days": d.get("duration_days"), "requires": d.get("requires") or [], "fixed": []}
    return _dated(root, catalogs, platform) | {
        "version": version,
        "entries": entries,
        "choices": list(catalogs.tasks.tasks),  # task ids only: nothing requires a decision type (ADR 0023)
    }


def _changes(body: Any) -> dict[str, dict]:
    """The request's edits by entry id, every value of a safe type and shape."""
    edits = body.get("edits") if isinstance(body, dict) else None
    if not isinstance(edits, dict) or not all(isinstance(c, dict) for c in edits.values()):
        raise ToolError(400, "body must be {version, edits: {id: {duration_days?, requires?}}}")
    for eid, change in edits.items():
        if change.keys() - {"duration_days", "requires"}:
            raise ToolError(400, f"{eid}: only duration_days and requires can be edited")
        if "duration_days" in change and (problems := _duration_problems("edit", {eid: change})):
            raise ToolError(400, "\n".join(problems))
        reqs = change.get("requires", [])
        if not isinstance(reqs, list) or not all(isinstance(r, str) and NAME.fullmatch(r) for r in reqs):
            raise ToolError(400, f"{eid}: requires must be a list of task ids")
        if len(set(reqs)) != len(reqs):
            raise ToolError(400, f"{eid}: requires has a duplicate")
    return edits


def _by_section(raw: dict[str, bytes], edits: dict[str, dict]) -> dict[str, bytes]:
    docs = {s: yaml.safe_load(data)[s] for s, data in raw.items()}
    if unknown := [e for e in edits if not any(e in d for d in docs.values())]:
        raise ToolError(400, f"not a task or decision type: {', '.join(unknown)}")
    new = {}
    for section, data in raw.items():
        if mine := {e: c for e, c in edits.items() if e in docs[section]}:
            new[section] = _edit(data.decode(), section, mine).encode()
    return new


def _edited_files(raw: dict[str, bytes], edits: dict[str, dict]) -> dict[str, bytes]:
    """The new bytes of each catalog the edits change, by section."""
    try:
        new = _by_section(raw, edits)
    except (KeyError, TypeError, yaml.YAMLError, UnicodeDecodeError) as e:
        raise ToolError(422, f"the catalogs cannot be edited: {type(e).__name__}") from None
    return {s: data for s, data in new.items() if data != raw[s]}


def _same_version(body: dict, version: str) -> None:
    if body.get("version") != version:
        raise ToolError(409, "a catalog changed on disk since the page loaded it; discard your changes to reload")


@contextmanager
def _edited(root: Path, body: Any) -> Generator[tuple[Path, dict[str, bytes]]]:
    """A scratch copy of `reference/` with the edits, checked as `rp-schema check` would, and the changed files."""
    edits = _changes(body)
    raw, version = _read(root)
    _same_version(body, version)
    new = _edited_files(raw, edits)
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        shutil.copytree(root / "reference", scratch / "reference")
        for section, data in new.items():
            (scratch / "reference" / FILES[section]).write_bytes(data)
        try:
            catalogs = load(scratch)
            for platform in PLATFORMS:
                _dated(scratch, catalogs, platform)
        except PlanError as e:
            raise ToolError(422, str(e)) from None
        yield scratch, new


def preview(root: Path, platform: str, body: Any) -> dict:
    """The schedule with the unsaved edits, and the total without them. Writes nothing under `root`."""
    with _edited(root, body) as (scratch, _):
        return view(scratch, platform) | {"before": schedule(load(root), platform)["total"]}


def save(root: Path, platform: str, body: Any) -> dict:
    """Write the edits to the catalogs, or nothing when `rp-schema check` would reject the result."""
    with _WRITE, _edited(root, body) as (scratch, new):
        # the rest of what `rp-schema check` reads; too slow to run on every preview
        if problems := check_reference(scratch / "reference"):
            raise ToolError(422, "\n".join(problems))
        # again, because the checks above are slow
        # shortcut: an edit between here and the replace is still lost; lock the files if that ever happens
        _same_version(body, _read(root)[1])
        temps = {}
        for section, data in new.items():  # both written before either is replaced
            path = root / "reference" / FILES[section]
            temps[path] = path.with_name(path.name + ".tmp")
            temps[path].write_bytes(data)
        for path, tmp in temps.items():
            tmp.replace(path)
    return view(root, platform)
