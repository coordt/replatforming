"""Cited paths exist: skill executors, backticked files, Rule addresses and ADR numbers in the repo's text."""

import re
import subprocess
from typing import TYPE_CHECKING

import yaml

from .lineage_check import rule_problem

if TYPE_CHECKING:
    from pathlib import Path

# ruff: file-ignore[start-process-with-partial-path]

# Where citations are read from. Research, proposals, test guides, vendored text and the walkthrough's frozen ZZT files
# cite things outside the repo.
SOURCES = ["*.md", "docs/**/*.md", "skills/**/*.md", "reference/**/*.md", "reference/**/*.yaml"]
SKIPPED = (
    "docs/research/",
    "docs/proposals/",
    "docs/agents/",
    "docs/walkthrough/zzt/",
    "reference/ldap-entra-reference.md",
)
# A repo path starts at one of these directories.
ROOTS = ("docs/", "reference/", "skills/", "schemas/", "tools/", ".github/")
NOT_BUILT = "## What is not built yet"

SPAN = re.compile(r"`([^`\s]*)`")
RULE = re.compile(r"[\w-]+\.yaml#(?:\{\w+\}|[\w-]+)(?:\.(?:\{\w+\}|[\w-]+))*")
ADRS = re.compile(r"\bADRs?[ -]\(?(\d{4}(?:(?:, | and |\u2013)\d{4})*)")


def _files(root: Path, patterns: list[str] = SOURCES) -> list[Path]:
    found = {p for pattern in patterns for p in root.glob(pattern)}
    return sorted(p for p in found if not p.relative_to(root).as_posix().startswith(SKIPPED))


def _missing_path(root: Path, token: str, names: set[str], planned: set[str]) -> bool:
    """Is `token` a concrete repo path, or a bare markdown file name, that nothing matches?"""
    if any(c in token for c in "<>{}*…") or token in planned:
        return False
    token = token.split("#", 1)[0]
    if token.startswith(ROOTS):
        # `rp_schema` paths are written relative to the tool directory.
        return not (root / token).exists()
    return "/" not in token and token.endswith(".md") and token not in names


def _skill_problems(root: Path) -> tuple[list[str], set[str]]:
    """Skill executors that neither exist nor are listed as not built, and the listed ones."""
    catalog, planning = root / "reference" / "tasks.yaml", root / "docs" / "flow-planning.md"
    try:
        doc = yaml.safe_load(catalog.read_text(encoding="utf-8")) if catalog.is_file() else None
    except yaml.YAMLError:
        doc = None  # `check_tasks` reports it
    tasks = doc.get("tasks") if isinstance(doc, dict) else None
    skills = set()
    for task in tasks.values() if isinstance(tasks, dict) else ():
        executor = task.get("executor") if isinstance(task, dict) else None
        if isinstance(executor, dict) and isinstance(skill := executor.get("skill"), str):
            skills.add(skill)
    text = planning.read_text(encoding="utf-8") if planning.is_file() else ""
    section = text.partition(NOT_BUILT)[2].split("\n## ")[0]
    planned = {t for t in SPAN.findall(section) if t.startswith("transformations/")}
    problems = [
        f"tasks.yaml: skill {s} does not exist; add it, or list it under '{NOT_BUILT[3:]}' in docs/flow-planning.md"
        for s in sorted(skills - planned)
        if not (root / "skills" / s).is_file()
    ]
    problems += [
        f"docs/flow-planning.md: {s} is listed as not built but exists"
        for s in planned
        if (root / "skills" / s).exists()
    ]
    problems += [
        f"docs/flow-planning.md: {s} is listed as not built but no task names it" for s in sorted(planned - skills)
    ]
    return problems, planned


def check_refs(root: Path) -> list[str]:
    """A problem per cited skill, file, Rule address or ADR number that the repo does not have."""
    problems, planned = _skill_problems(root)
    problems += [
        f"{pattern} matches no files; fix SOURCES in rp_schema/refs_check.py"
        for pattern in SOURCES
        if not _files(root, [pattern])
    ]
    files = _files(root)
    # only tracked files, so the answer is the same in CI
    listed = subprocess.run(
        ["git", "ls-files", "-z", "*.md"], check=False, cwd=root, capture_output=True, encoding="utf-8"
    )
    if listed.returncode:
        return [*problems, f"cannot list the repo's files: {listed.stderr.strip()}"]
    names = {name.rpartition("/")[2] for name in listed.stdout.split("\0")}
    adrs = {p.name[:4] for p in (root / "docs" / "adr").glob("*.md")}
    for path in files:
        where = path.relative_to(root).as_posix()
        for n, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
            at = f"{where}:{n}"
            problems += [
                f"{at}: `{t}` does not exist" for t in SPAN.findall(line) if _missing_path(root, t, names, planned)
            ]
            for address in RULE.findall(line):
                if (root / "reference" / address.split("#", 1)[0]).is_file() and (
                    err := rule_problem(root / "reference", address)
                ):
                    problems.append(f"{at}: {err}")
            # ponytail: a line saying an ADR is gone is the one allowed citation of it.
            if "no longer exist" not in line:
                cited = [num for group in ADRS.findall(line) for num in re.findall(r"\d{4}", group)]
                problems += [f"{at}: ADR {num} does not exist" for num in cited if num not in adrs]
    return problems
