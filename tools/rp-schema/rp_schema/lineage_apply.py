"""`rp-schema lineage apply`: write Origin choices from a patch into the model source (issue #60).

`plan_apply` checks a patch against the models and returns the new source text; it never writes.
`write_and_verify` writes the edits and restores every file if the verify step fails.
"""

import ast
import inspect
import io
import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .lineage import Row, extra, walk
from .lineage_check import entry_shape_problem

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import BaseModel

PATCH_KEYS = ("path", "class", "field", "old", "new")


@dataclass
class Plan:
    """The new source text per file, the constants the edit leaves unreferenced, and why it can't apply."""

    edits: dict[Path, str] = field(default_factory=dict)
    orphans: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def plan_apply(patch: Any, target: type[BaseModel]) -> Plan:
    """Check every patch entry against `target` and splice its `new` into the holder's source."""
    plan = Plan(problems=_patch_problems(patch))
    if plan.problems:
        return plan
    rows = {r.path: r for r in walk(target).rows}
    holders: dict[tuple[type, str], Any] = {}  # holder -> new; inherited rows can share one
    for e in patch:
        src = _holder(e, rows)
        if isinstance(src, str):
            plan.problems.append(f"{e['path']}: {src}")
        elif holders.setdefault(src, e["new"]) != e["new"]:
            plan.problems.append(f"{e['path']}: {e['class']}.{e['field']} has conflicting entries in the patch")
    by_file: dict[Path, list[tuple[str, str, Any]]] = {}
    for (cls, name), new in holders.items():
        if file := inspect.getsourcefile(cls):
            by_file.setdefault(Path(file), []).append((cls.__name__, name, new))
        else:
            plan.problems.append(f"{cls.__name__}.{name}: no source file")
    for path, fields in by_file.items():
        text, orphans, problems = _edit_file(path, fields)
        plan.edits[path] = text
        plan.orphans += orphans
        plan.problems += problems
    if plan.problems:
        return Plan(problems=plan.problems)
    return plan


def _edit_file(path: Path, fields: list[tuple[str, str, Any]]) -> tuple[str, list[str], list[str]]:
    """Splice each (class, field, new) into one source file. Returns (new text, orphans, problems)."""
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text)
    located = [(_locate(tree, path, c, n), new) for c, n, new in fields]
    problems = [node for node, _ in located if isinstance(node, str)]
    if problems:
        return text, [], problems
    new_text = _splice(text, [(n, v) for n, v in located if isinstance(n, ast.expr)])
    return new_text, [f"{path}: {n} is no longer referenced" for n in _orphans(tree, ast.parse(new_text))], []


_CHECK = """
import sys
from pathlib import Path
from rp_schema.lineage_check import check_lineage
from rp_schema.models import TASK_RESULTS, CurrentState, TargetState, TlaInfo
problems = check_lineage(TargetState, CurrentState, TlaInfo, Path(sys.argv[1]), TASK_RESULTS)
print(*problems, sep="\\n")
sys.exit(1 if problems else 0)
"""


def repo_verify(root: Path) -> Callable[[list[Path]], list[str]]:
    """`ruff format` the edited files, then the lineage check and `generate`, each in a fresh interpreter.

    A fresh interpreter imports the edited source; this process still holds the old models.
    """

    def verify(files: list[Path]) -> list[str]:
        steps = {
            "ruff format": ["-m", "ruff", "format", *map(str, files)],
            "lineage check": ["-c", _CHECK, str(root / "reference")],
            "generate": ["-c", "from rp_schema.cli import cli; cli()", "generate", "--root", str(root)],
        }
        for name, args in steps.items():
            r = subprocess.run([sys.executable, *args], capture_output=True, text=True, check=False)  # ruff: ignore[subprocess-without-shell-equals-true]
            if r.returncode:
                return [f"{name} failed:", *(r.stdout + r.stderr).splitlines()]
        return []

    return verify


def write_and_verify(edits: dict[Path, str], keep: list[Path], verify: Callable[[list[Path]], list[str]]) -> list[str]:
    """Write `edits` and run `verify` on them. On problems or an error, restore the edited and `keep` files."""
    originals = {p: p.read_bytes() if p.exists() else None for p in [*edits, *keep]}
    ok = False
    try:
        for path, text in edits.items():
            path.write_text(text, encoding="utf-8")
        problems = verify(list(edits))
        ok = not problems
        return problems
    finally:
        if not ok:
            for path, data in originals.items():
                if data is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(data)


def _patch_problems(patch: Any) -> list[str]:
    """Why the patch is malformed: not a list of `{path, class, field, old, new}` with a valid `new`."""
    if not isinstance(patch, list):
        return ["patch: not a list"]
    problems = []
    for i, e in enumerate(patch):
        if not isinstance(e, dict):
            problems.append(f"patch[{i}]: not a mapping")
        elif missing := [k for k in PATCH_KEYS if k not in e]:
            problems.append(f"patch[{i}]: missing {', '.join(missing)}")
        elif not all(isinstance(e[k], str) for k in ("path", "class", "field")):
            problems.append(f"patch[{i}]: path, class and field must be strings")
        elif err := entry_shape_problem(e["new"]):
            problems.append(f"patch[{i}] {e['path']}: new: {err}")
    return problems


def _holder(e: dict, rows: dict[str, Row]) -> tuple[type[BaseModel], str] | str:
    """The (class, field) holding the entry's row's `x-origin`, or why the entry is stale."""
    row = rows.get(e["path"])
    src = next(((c, n) for c, n in reversed(row.fields) if "x-origin" in extra(c, n)), None) if row else None
    if src is None:
        return "stale patch: no such row"
    cls, name = src
    if (cls.__name__, name) != (e["class"], e["field"]):
        return f"stale patch: the entry is held by {cls.__name__}.{name}, not {e['class']}.{e['field']}"
    if (current := extra(cls, name)["x-origin"]) != e["old"]:
        return f"stale patch: {cls.__name__}.{name} holds {current!r}, not old"
    return src


def _locate(tree: ast.Module, path: Path, cls_name: str, name: str) -> ast.expr | str:
    """The `"x-origin"` value node of `cls_name.name = Field(json_schema_extra={...})`, or why there is none."""
    node = next((n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls_name), None)
    ann = next(
        (
            s
            for s in getattr(node, "body", ())
            if isinstance(s, ast.AnnAssign) and getattr(s.target, "id", None) == name
        ),
        None,
    )
    if ann is None:
        return f"{path} {cls_name}.{name}: field not found in the source"
    where = f"{path}:{ann.lineno} {cls_name}.{name}"
    call = ann.value
    func = getattr(call, "func", None)
    if not isinstance(call, ast.Call) or getattr(func, "id", getattr(func, "attr", None)) != "Field":
        return f"{where}: no Field(...) call"
    kw = next((k.value for k in call.keywords if k.arg == "json_schema_extra"), None)
    if not isinstance(kw, ast.Dict):
        return f"{where}: json_schema_extra is not a literal dict"
    value = next(
        (v for k, v in zip(kw.keys, kw.values, strict=True) if isinstance(k, ast.Constant) and k.value == "x-origin"),
        None,
    )
    return value or f'{where}: no "x-origin" key in json_schema_extra'


def _splice(text: str, items: list[tuple[ast.expr, Any]]) -> str:
    """Replace each node's source span with its new value as a literal, last span first."""
    lines = io.StringIO(text, newline="").readlines()  # split where ast counts lines

    def offset(lineno: int | None, col: int | None) -> int:  # ast columns are UTF-8 byte offsets
        assert lineno is not None and col is not None  # always set on parsed nodes
        return sum(map(len, lines[: lineno - 1])) + len(lines[lineno - 1].encode()[:col].decode())

    spans = [(offset(n.lineno, n.col_offset), offset(n.end_lineno, n.end_col_offset), v) for n, v in items]
    for start, end, value in sorted(spans, key=lambda s: s[0], reverse=True):
        text = text[:start] + json.dumps(value, ensure_ascii=False) + text[end:]
    return text


def _orphans(before: ast.Module, after: ast.Module) -> list[str]:
    """Module-level names referenced before the edit and not after it."""

    def used(tree: ast.Module) -> set[str]:
        return {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}

    names = [t.id for s in before.body if isinstance(s, ast.Assign | ast.AnnAssign) for t in _targets(s)]
    return [n for n in names if n in used(before) and n not in used(after)]


def _targets(stmt: ast.Assign | ast.AnnAssign) -> list[ast.Name]:
    """The plain names a module-level assignment binds."""
    targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
    return [t for t in targets if isinstance(t, ast.Name)]
