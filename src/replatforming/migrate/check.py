"""`migrate check`: the one required CI step (ADR 0009, 0010). Returns a list of problems."""

import json
import re
import subprocess
from pathlib import Path

from .. import models
from . import dataio
from .runner import MigrationError, file_version, versioned_files

IGNORED = {"title", "description"}  # changes here are additive


def _covers(old_members, new_members) -> bool:
    return all(any(not breaking_changes(o, n) for n in new_members) for o in old_members)


def breaking_changes(old, new, path="$") -> list[str]:
    """Differences that are not on the additive allowlist (ADR 0009).

    Allowed: new optional property, new enum value, new anyOf member (a sentinel),
    new $defs entry, title/description edits. Everything else, including anything not
    recognised, is breaking.
    """
    if not (isinstance(old, dict) and isinstance(new, dict)):
        return [] if old == new else [f"{path}: changed"]
    out = []
    for k in sorted((old.keys() | new.keys()) - IGNORED):
        here = f"{path}.{k}"
        if k not in new:
            out.append(f"{here}: removed")
        elif k not in old:
            out.append(f"{here}: added")  # new properties/$defs are not keys of a schema node
        elif k in ("properties", "$defs"):
            if not (isinstance(old[k], dict) and isinstance(new[k], dict)):
                if old[k] != new[k]:
                    out.append(f"{here}: changed")
                continue
            for name in old[k]:
                if name not in new[k]:
                    out.append(f"{here}.{name}: removed")
                else:
                    out += breaking_changes(old[k][name], new[k][name], f"{here}.{name}")
        elif k in ("enum", "anyOf", "required") and not (isinstance(old[k], list) and isinstance(new[k], list)):
            if old[k] != new[k]:
                out.append(f"{here}: changed")
        elif k == "enum":
            if not set(map(json.dumps, old[k])) <= set(map(json.dumps, new[k])):
                out.append(f"{here}: enum value removed")
        elif k == "anyOf":
            if not _covers(old[k], new[k]):
                out.append(f"{here}: member removed or changed")
        elif k == "required":
            if sorted(map(json.dumps, old[k])) != sorted(map(json.dumps, new[k])):
                out.append(f"{here}: required set changed")
        elif isinstance(old[k], dict):
            out += breaking_changes(old[k], new[k], here)
        elif old[k] != new[k]:
            out.append(f"{here}: changed")
    return out


def base_from_git(root: Path, ref: str):
    """(schema, SCHEMA_VERSION) at `ref`, or None if the export isn't there yet."""

    def show(p):
        return subprocess.run(["git", "show", f"{ref}:{p}"], check=False, cwd=root, capture_output=True, text=True)

    if subprocess.run(["git", "rev-parse", "--verify", ref], check=False, cwd=root, capture_output=True).returncode:
        raise MigrationError(f"base ref {ref!r} not found (fetch it?)")
    schema, init = show("schemas/data-model.json"), show("src/replatforming/models/__init__.py")
    if schema.returncode or init.returncode:
        return None
    m = re.search(r"^SCHEMA_VERSION\s*=\s*(\d+)", init.stdout, re.MULTILINE)
    try:
        parsed = json.loads(schema.stdout)
    except ValueError as e:
        raise MigrationError(f"base ref {ref!r}: schemas/data-model.json is not valid JSON: {e}") from e
    if not isinstance(parsed, dict) or not m:
        raise MigrationError(f"base ref {ref!r}: schemas/data-model.json or SCHEMA_VERSION is malformed")
    return parsed, int(m.group(1))


def check(root: Path, base=None, target: int = models.SCHEMA_VERSION) -> list[str]:
    root = Path(root)
    problems = []
    try:
        committed = json.loads((root / "schemas" / "data-model.json").read_text())
    except (OSError, ValueError) as e:
        return [f"schemas/data-model.json is missing or not valid JSON: {e}"]
    if not isinstance(committed, dict):
        return ["schemas/data-model.json is not a JSON object"]
    current = models.export_schema()

    if committed != current:
        problems.append("drift: schemas/data-model.json differs from the models' export")

    if base:
        base_schema, base_version = base
        diffs = breaking_changes(base_schema, committed)
        if diffs and target != base_version + 1:
            problems.append(
                f"breaking change without a bump (SCHEMA_VERSION must be {base_version + 1}): " + "; ".join(diffs)
            )

    for n in range(1, target):
        if not (root / "migrations" / f"v{n}_to_v{n + 1}.py").is_file():
            problems.append(f"bump without a migration: migrations/v{n}_to_v{n + 1}.py is missing")

    data = root / "data"
    for dataset in sorted(data.iterdir()) if data.is_dir() else []:
        for path, _, model in versioned_files(dataset):
            try:
                doc = dataio.read(path)
                v = file_version(doc)
                if v != target:
                    problems.append(f"data: {path} is at version {v}, expected {target}")
                else:
                    model.model_validate(doc)
            except Exception as e:  # noqa: BLE001 - malformed files are reported, never crash the check
                problems.append(f"data: {path}: {e}")
    return problems
