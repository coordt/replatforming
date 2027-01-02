"""`rp-schema check`: the one required CI step for the schema checks (ADR 0019, 0020). Returns a list of problems."""

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from .. import models
from . import dataio
from .runner import MigrationError, file_version, versioned_files

# ruff: file-ignore[start-process-with-partial-path, subprocess-without-shell-equals-true]

IGNORED = {"title", "description", "x-origin", "x-keys"}  # changes here are additive
# False until the schema is released: breaking edits redefine SCHEMA_VERSION in place, and `check` doesn't demand
# a bump. Released means the first real TLA data is committed under `data/`; set True then.
RELEASED: bool = False


def _is_string_map(node: Any) -> bool:
    """Whether `node` is exactly a free-form map of strings (`dict[str, str]`)."""
    return node == {"type": "object", "additionalProperties": {"type": "string"}}


def _is_string_model(node: Any, defs: Any) -> bool:
    """
    Whether `node` is a `$ref` to a `$defs` object whose every property is a plain string.

    Annotations (title, description, examples, x-origin) on the properties are ignored.
    """
    ref = node.get("$ref") if isinstance(node, dict) else None
    prefix = "#/$defs/"
    model = None
    if isinstance(defs, dict) and isinstance(ref, str) and ref.startswith(prefix):
        model = defs.get(ref[len(prefix) :])
    props = model.get("properties") if isinstance(model, dict) else None
    return isinstance(props, dict) and all(
        isinstance(p, dict)
        and p.get("type") == "string"
        and not p.keys() & {"minLength", "maxLength", "pattern", "format", "enum", "const"}
        for p in props.values()
    )


def _covers(old_members: Any, new_members: Any, defs: Any = None) -> bool:
    """
    Determine whether every member of a collection is covered by at least one member in a new collection.

    A member is considered covered when it can be matched with a new member that does not introduce a
    breaking change relative to it.

    Args:
        old_members: Existing members that must each be matched against the new members.
        new_members: New members used as candidates for compatibility matching.
        defs: The new document's `$defs`, for resolving `$ref`.

    Returns:
        True if every existing member has at least one compatible new member; otherwise, False.
    """
    return all(any(not breaking_changes(o, n, defs=defs) for n in new_members) for o in old_members)


def _compare_named_schemas(old: Any, new: Any, path: str, defs: Any = None) -> list[str]:
    """
    Compares named schema mappings and identifies differences between corresponding entries.

    Non-mapping values are compared directly, while mapping values are
    checked for removed names and delegated comparison of shared names.

    Args:
        old: Previous schema value or mapping to compare.
        new: Current schema value or mapping to compare.
        path: Location label used to qualify reported changes.
        defs: The new document's `$defs`, for resolving `$ref`.

    Returns:
        Descriptions of detected breaking changes.

    Raises:
        Exception: Propagates exceptions raised while comparing shared schema entries.
    """
    if not (isinstance(old, dict) and isinstance(new, dict)):
        return [] if old == new else [f"{path}: changed"]

    changes = []
    for name in old:
        name_path = f"{path}.{name}"
        if name not in new:
            changes.append(f"{name_path}: removed")
        else:
            changes.extend(breaking_changes(old[name], new[name], name_path, defs))
    return changes


def _compare_collection(keyword: str, old: Any, new: Any, path: str, defs: Any = None) -> list[str]:
    """
    Compares old and new collection-related schema keyword values.

    The comparison applies keyword-specific compatibility rules when both values are
    lists. Non-list values are compared directly and reported as changed when they
    differ. Supported list comparisons detect removed enum values, changed union
    members, and changes to required entries. Returned messages include the provided
    path so callers can identify where each difference occurred.

    Args:
        keyword: Schema keyword that determines which comparison rule is applied.
        old: Previous value associated with the keyword.
        new: Current value associated with the keyword.
        path: Location label used as the prefix for reported differences.
        defs: The new document's `$defs`, for resolving `$ref`.

    Returns:
        Human-readable difference messages. An empty list indicates that no relevant
        difference was detected.

    Raises:
        TypeError: If a value cannot be serialized while performing set-based comparisons.
    """
    if not (isinstance(old, list) and isinstance(new, list)):
        return [] if old == new else [f"{path}: changed"]

    if keyword == "enum":
        if not set(map(json.dumps, old)) <= set(map(json.dumps, new)):
            return [f"{path}: enum value removed"]
    elif keyword == "anyOf":
        if not _covers(old, new, defs):
            return [f"{path}: member removed or changed"]
    elif keyword == "required" and sorted(map(json.dumps, old)) != sorted(map(json.dumps, new)):
        return [f"{path}: required set changed"]
    return []


def breaking_changes(old: Any, new: Any, path: str = "$", defs: Any = None) -> list[str]:
    """Report compatibility-impacting differences between schema nodes.

    The comparison recursively evaluates dictionary nodes while ignoring configured keys.
    It treats removals as breaking changes, records additions at schema-node level, compares
    selected collection-based keywords with specialized compatibility rules, and reports
    direct value changes for all other comparable entries.

    Allowed: new optional property, new enum value, new anyOf member (a sentinel),
    new $defs entry, title/description edits, a free-form string map replaced by a `$ref` to
    a model whose properties are all plain strings (ADR 0019, #54). Everything else,
    including anything not recognized, is breaking.

    Args:
        old: Previous schema-like value to compare.
        new: Current schema-like value to compare.
        path: Location label used to identify where each detected difference occurs.
        defs: The new document's `$defs`, passed down so a `$ref` can be resolved; derived from `new` when omitted.

    Returns:
        Descriptions of detected breaking changes.

    Raises:
        NameError: If required module-level dependencies are unavailable.
        TypeError: If compared values cannot be serialized or compared as required.
    """
    if not (isinstance(old, dict) and isinstance(new, dict)):
        return [] if old == new else [f"{path}: changed"]

    defs = defs or new.get("$defs")  # the new document's $defs, for resolving $ref
    if _is_string_map(old) and _is_string_model(new, defs):
        return []

    changes = []
    for keyword in sorted((old.keys() | new.keys()) - IGNORED):
        keyword_path = f"{path}.{keyword}"
        if keyword not in new:
            changes.append(f"{keyword_path}: removed")
            continue
        if keyword not in old:
            changes.append(f"{keyword_path}: added")
            continue
        old_value, new_value = old[keyword], new[keyword]
        if keyword in ("properties", "$defs"):
            changes.extend(_compare_named_schemas(old_value, new_value, keyword_path, defs))
        elif keyword in ("enum", "anyOf", "required"):
            changes.extend(_compare_collection(keyword, old_value, new_value, keyword_path, defs))
        elif isinstance(old_value, dict):
            changes.extend(breaking_changes(old_value, new_value, keyword_path, defs))
        elif old_value != new_value:
            changes.append(f"{keyword_path}: changed")
    return changes


def base_from_git(root: Path, ref: str) -> tuple[dict[str, Any], int] | None:
    """
    Loads baseline schema metadata from a Git reference for migration comparison.

    The function reads the required baseline files from the specified revision,
    validates that the revision can be resolved, parses the schema content, extracts
    the schema version declaration, and reports when either required file is not
    present at that revision.

    Args:
        root: Repository working tree where Git commands are executed.
        ref: Git revision containing the baseline files to inspect.

    Returns:
        The parsed baseline schema content paired with its schema version when both
        required files exist at the revision, or None when either required file is
        absent.

    Raises:
        MigrationError: The revision cannot be resolved, the schema file cannot be
            parsed as JSON, or the schema content or schema version declaration is
            malformed.
    """

    def show(p: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", "show", f"{ref}:{p}"], check=False, cwd=root, capture_output=True, text=True)

    if subprocess.run(["git", "rev-parse", "--verify", ref], check=False, cwd=root, capture_output=True).returncode:
        raise MigrationError(f"base ref {ref!r} not found (fetch it?)")

    schema, init = show("schemas/data-model.json"), show("tools/rp-schema/rp_schema/models/__init__.py")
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


def _release_problems(root: Path) -> list[str]:
    """Committed data means the schema is released; a problem while `RELEASED` still says it isn't."""
    if RELEASED:
        return []
    r = subprocess.run(["git", "ls-files", "--", "data"], check=False, cwd=root, capture_output=True)
    if r.returncode or not r.stdout:  # no repository, or nothing tracked
        return []
    return ["data/ is committed, so the schema is released: set RELEASED = True in migrate/check.py"]


def check(root: Path, base: tuple[dict, int] | None = None, target: int = models.SCHEMA_VERSION) -> list[str]:
    """
    Checks schema drift, migration coverage, and versioned data file validity.

    Verifies that the committed data model schema exists, is valid JSON, is a JSON object,
    and matches the schema exported by the current models. When a baseline schema is
    provided, detects breaking changes and reports missing schema version bumps. The check
    also confirms that each required migration file exists and validates discovered
    versioned data files against the expected schema version and associated model.

    Args:
        root: Project root containing schema, migration, and data directories.
        base: Baseline schema and version used to detect breaking changes that require a
            schema version bump.
        target: Expected schema version for migration coverage and versioned data files.

    Returns:
        Human-readable validation problem messages. An empty list indicates that no
        problems were detected.

    Raises:
        RuntimeError: If an underlying schema export, migration inspection, file discovery,
            or model validation dependency raises an uncaught runtime error.
    """
    root = Path(root)
    problems = []
    try:
        committed = json.loads((root / "schemas" / "data-model.json").read_text())
    except (OSError, ValueError) as e:
        return [f"schemas/data-model.json is missing or not valid JSON: {e}"]
    if not isinstance(committed, dict):
        return ["schemas/data-model.json is not a JSON object"]
    current: dict = models.export_schema()

    if committed != current:
        problems.append("drift: schemas/data-model.json differs from the models' export")

    problems += _release_problems(root)

    if base and RELEASED:  # an unreleased version is redefined in place
        base_schema, base_version = base
        diffs = breaking_changes(base_schema, committed)
        if diffs and target != base_version + 1:
            problems.append(
                f"breaking change without a bump (SCHEMA_VERSION must be {base_version + 1}): " + "; ".join(diffs)
            )

    problems.extend(
        f"bump without a migration: migrations/v{n}_to_v{n + 1}.py is missing"
        for n in range(1, target)
        if not (root / "migrations" / f"v{n}_to_v{n + 1}.py").is_file()
    )

    data = root / "data"
    for dataset in sorted(data.iterdir()) if data.is_dir() else []:
        for path, _, model in versioned_files(dataset):
            try:  # ruff: ignore[too-many-statements-in-try-clause]
                doc = dataio.read(path)
                v = file_version(doc)
                if v != target:
                    problems.append(f"data: {path} is at version {v}, expected {target}")
                else:
                    model.model_validate(doc)
            except Exception as e:  # ruff: ignore[blind-except] - malformed files are reported, never crash the check
                problems.append(f"data: {path}: {e}")
    return problems
