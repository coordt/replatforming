"""Catalog-listing and task-page lints for `rp-schema docs --check` (docs/specs/reference-docs-spec.md, #140)."""

import re
from typing import TYPE_CHECKING

import yaml

if TYPE_CHECKING:
    from pathlib import Path

OPEN_RE = re.compile(r"^\s*<!--\s*rp-schema:catalog\s+([\w-]+)\s*-->\s*$")
CLOSE_RE = re.compile(r"^\s*<!--\s*/rp-schema\s*-->\s*$")
ITEM_RE = re.compile(r"^\s*[-*]\s+`([^`]+)`")

# Catalog name -> the top-level key holding its entries.
CATALOGS = {"readiness-checks": "checks", "capabilities": "capabilities"}


def hide_catalog_markers(text: str) -> str:
    """`text` with catalog markers blanked (line numbers kept), so the fields parser ignores their closing marker."""
    lines = text.split("\n")
    opened = False
    for i, line in enumerate(lines):
        if OPEN_RE.match(line):
            opened, lines[i] = True, ""
        elif opened and CLOSE_RE.match(line):
            opened, lines[i] = False, ""
    return "\n".join(lines)


def _load(path: Path, key: str) -> tuple[dict | list | None, list[str]]:
    """The collection under `key` in a catalog file, or the reason it can't be used."""
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        return None, [f"{path.name}: unreadable: {type(e).__name__}"]
    value = doc.get(key) if isinstance(doc, dict) else None
    if not isinstance(value, dict | list) or not value:
        return None, [f"{path.name}: `{key}` is missing, null, empty or not a collection"]
    return value, []


def _ids(path: Path, key: str) -> tuple[set[str], list[str]]:
    """Ids of a catalog: mapping keys, or the `id` of each list entry."""
    value, problems = _load(path, key)
    if value is None:
        return set(), problems
    if isinstance(value, dict):
        return {str(k) for k in value}, []
    ids = set()
    for i, entry in enumerate(value, 1):
        if isinstance(entry, dict) and isinstance(entry.get("id"), str):
            ids.add(entry["id"])
        else:
            problems.append(f"{path.name}: `{key}` entry {i} has no string `id`")
    return ids, problems


def _blocks(docs: Path) -> tuple[list[tuple[str, str, int, str]], list[str]]:
    """(catalog, file, line, id) per listed item, and the marker problems."""
    items: list[tuple[str, str, int, str]] = []
    problems: list[str] = []
    for path in sorted(docs.glob("*.md")):
        opened: tuple[int, str] | None = None
        for i, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
            if "rp-schema:catalog" in line and not OPEN_RE.match(line):
                problems.append(f"{path.name}:{i}: malformed rp-schema:catalog marker")
            elif m := OPEN_RE.match(line):
                if opened:
                    problems.append(f"{path.name}:{opened[0]}: unclosed catalog block {opened[1]}")
                opened = (i, m[1])
                if m[1] not in CATALOGS:
                    problems.append(f"{path.name}:{i}: unknown catalog {m[1]}")
            elif opened and CLOSE_RE.match(line):
                opened = None
            elif opened and (m := ITEM_RE.match(line)):
                items.append((opened[1], path.name, i, m[1]))
        if opened:
            problems.append(f"{path.name}:{opened[0]}: unclosed catalog block {opened[1]}")
    return items, problems


def catalog_problems(docs: Path, reference: Path) -> list[str]:
    """Drift between catalog listings in `docs/*.md` and `reference/*.yaml`, and `tasks.yaml` and `docs/tasks/`."""
    items, problems = _blocks(docs)
    for name, key in CATALOGS.items():
        path = reference / f"{name}.yaml"
        if not path.is_file():
            continue
        ids, errs = _ids(path, key)
        problems += errs
        if errs:
            continue
        listed = set()
        for cat, file, line, i in items:
            if cat == name:
                listed.add(i)
                if i not in ids:
                    problems.append(f"{file}:{line}: unknown {name} id `{i}`")
        problems += [
            f"{name}: `{i}` is in no catalog block; list it under `<!-- rp-schema:catalog {name} -->` in docs/"
            for i in sorted(ids - listed)
        ]
    return problems + _task_pages(docs, reference / "tasks.yaml")


def _task_pages(docs: Path, path: Path) -> list[str]:
    """A page `docs/tasks/<id>.md` per human-executor task, and no page without a task."""
    if not path.is_file():
        return []
    tasks, problems = _load(path, "tasks")
    if not isinstance(tasks, dict):
        return problems or [f"{path.name}: `tasks` is not a mapping"]
    pages = {p.stem for p in (docs / "tasks").glob("*.md")}
    # ponytail: only human-executor tasks need a page; skill tasks are documented by their skill file.
    for tid, task in tasks.items():
        if not isinstance(task, dict):
            problems.append(f"{path.name}: task {tid} is not a mapping")
            continue
        executor = task.get("executor")
        if isinstance(executor, dict) and "human" in executor and str(tid) not in pages:
            problems.append(f"{path.name}: task {tid} has no page docs/tasks/{tid}.md")
    problems += [f"docs/tasks/{p}.md: no task {p} in {path.name}" for p in sorted(pages - {str(t) for t in tasks})]
    return problems
