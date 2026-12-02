"""Preflight an approved build tool, ingest JUnit CI results, and compare runs."""

import hashlib
import json
import os
import re
import stat
import subprocess
import xml.etree.ElementTree as ET  # ruff: ignore[suspicious-xml-etree-import] -- only ParseError is used
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .inventory import inventory, load_json
from .junit import COUNTERS, MAX_REPORT_BYTES, read_test_report

MAX_REPORTS = 10000
RUNNER_KEYS = {
    "schema_version",
    "build_tool",
    "java_home",
    "java_major",
    "java_sha256",
    "launcher",
    "launcher_sha256",
    "ci_workflow",
}
SNAPSHOT_KEYS = ("inventory_sha256", "baseline_java", "target_java")
UNCHANGED_SINCE_PREFLIGHT = (
    *SNAPSHOT_KEYS,
    "runner_sha256",
    "launcher_sha256",
    "java_sha256",
    "java_major",
    "ci_workflow",
)


@dataclass(frozen=True)
class RecordArgs:
    """Everything `record` needs besides the project root."""

    preflight: Path
    runner: Path
    baseline_java: int
    target_java: int
    ci_run: str
    build_log: str
    build_exit: int
    unit_log: str
    unit_exit: int
    dependencies_log: str
    dependencies_exit: int
    unit_dir: str | None
    integration_dir: str | None = None
    integration_log: str | None = None
    integration_exit: int | None = None


def sha256(path: Path) -> str:
    """Return the SHA-256 hex digest of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def repository_root(project: Path) -> Path:
    """Return the nearest ancestor holding `.git`, else `project`."""
    return next((path for path in (project, *project.parents) if (path / ".git").exists()), project)


def _relative(root: Path, name: str, what: str) -> Path:
    """Return `name` as a project-relative path with no `..` and no symlinked component."""
    relative = Path(name)
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise ValueError(f"expected a project-relative {what}: {name}")
    if any((root / Path(*relative.parts[:i])).is_symlink() for i in range(1, len(relative.parts) + 1)):
        raise ValueError(f"symlink in project artifact path: {name}")
    return relative


def project_file(root: Path, name: str) -> Path:
    """Return a non-empty regular project file, rejecting escapes and symlinks."""
    path = root / _relative(root, name, "file")
    if not path.is_file() or not stat.S_ISREG(path.stat().st_mode) or path.stat().st_size == 0:
        raise ValueError(f"missing or empty regular project file: {name}")
    return path


def _read_report(root: Path, folder: Path, report: Path) -> tuple[dict[str, int], dict[str, str], dict[str, str]]:
    """Validate one report file and return its counters, case outcomes and artifact entry."""
    name = report.relative_to(root).as_posix()
    if report.is_symlink() or not stat.S_ISREG(report.stat().st_mode):
        raise ValueError(f"JUnit report is not a regular file: {name}")
    if any(parent.is_symlink() for parent in report.parents if parent != root and root in parent.parents):
        raise ValueError(f"symlink in JUnit report path: {name}")
    if not 0 < report.stat().st_size <= MAX_REPORT_BYTES:
        raise ValueError(f"JUnit report is empty or oversized: {name}")
    try:
        result, cases = read_test_report(report)
    except (ValueError, UnicodeError, ET.ParseError) as exc:
        raise ValueError(f"invalid JUnit XML {name}: {exc}") from exc
    prefix = report.relative_to(folder).as_posix()
    return (
        result,
        {f"{prefix}::{case}": outcome for case, outcome in cases.items()},
        {"path": name, "sha256": sha256(report)},
    )


def junit_counts(root: Path, directory: str) -> dict[str, Any]:
    """Sum every `TEST-*.xml` under a project-relative directory.

    Args:
        root: The project root.
        directory: A project-relative directory of JUnit reports.

    Returns:
        Counters, case identities and outcomes, and report artifacts.

    Raises:
        ValueError: If the directory or any report is missing, unsafe, malformed or ran no tests.
    """
    folder = root / _relative(root, directory, "JUnit directory")
    if not folder.is_dir():
        raise ValueError(f"JUnit directory missing: {directory}")
    reports = sorted(folder.rglob("TEST-*.xml"))
    if not reports or len(reports) > MAX_REPORTS:
        raise ValueError(f"expected 1-{MAX_REPORTS} JUnit XML reports in {directory}")
    totals = dict.fromkeys(COUNTERS, 0)
    artifacts, case_outcomes = [], {}
    for report in reports:
        result, cases, artifact = _read_report(root, folder, report)
        for key in COUNTERS:
            totals[key] += result[key]
        case_outcomes.update(cases)
        artifacts.append(artifact)
    if totals["tests"] <= totals["skipped"]:
        raise ValueError(f"no executed tests in {directory}")
    return {
        "counts": totals,
        "cases": sorted(case_outcomes),
        "case_outcomes": case_outcomes,
        "artifacts": artifacts,
    }


def _junit4_class(root: Path, path: str) -> tuple[str, str] | None:
    """Return (classname, source) for a JUnit 4 test class file, else None."""
    if "/src/test/java/" not in "/" + path or not path.endswith(".java"):
        return None
    source = (root / path).read_text(encoding="utf-8")
    if not re.search(r"^\s*import\s+org\.junit\.Test\s*;", source, re.MULTILINE):
        return None
    if not re.search(r"^\s*@Test\b", source, re.MULTILINE):
        return None
    return ("/" + path).split("/src/test/java/", 1)[1][:-5].replace("/", "."), source


def junit4_discovery_gaps(root: Path, observed_checks: dict[str, Any]) -> list[str]:
    """List JUnit 4 classes missing from the supplied reports, and ones mixed with Jupiter extensions."""
    observed = set()
    for name in ("unit", "integration"):
        for case in observed_checks[name].get("cases", []):
            report, _, identity = case.partition("::")
            classname = identity.rsplit("#", 1)[0]
            observed.add(classname or Path(report).stem.removeprefix("TEST-"))
    gaps = []
    for item in inventory(root)["files"]:
        found = _junit4_class(root, item["path"])
        if found is None:
            continue
        classname, source = found
        if "import org.junit.jupiter.api.extension.ExtendWith;" in source:
            gaps.append(f"mixed JUnit 4 @Test and Jupiter extension in {item['path']}; review test setup")
        if classname not in observed:
            gaps.append(f"JUnit 4 test class absent from supplied JUnit XML: {item['path']}")
    return gaps


def snapshot(root: Path, baseline_java: int, target_java: int) -> dict[str, Any]:
    """Fingerprint the project and the Java targets."""
    scanned = inventory(root)
    if not scanned["scan_complete"] or not scanned["files"]:
        raise ValueError("project inventory is empty or incomplete")
    return {
        "inventory_sha256": scanned["inventory_sha256"],
        "baseline_java": baseline_java,
        "target_java": target_java,
    }


def _inside(path: Path, checkout: Path) -> bool:
    return path == checkout or checkout in path.parents


def _runner_config(runner: Path) -> dict[str, Any]:
    """Load and shape-check a runner config."""
    config = load_json(runner)
    if not isinstance(config, dict) or set(config) != RUNNER_KEYS or config["schema_version"] != 1:
        raise ValueError(f"runner must contain exactly: {', '.join(sorted(RUNNER_KEYS))}")
    if config["build_tool"] not in ("gradle", "maven"):
        raise ValueError("build_tool must be gradle or maven")
    if not isinstance(config["java_major"], int) or isinstance(config["java_major"], bool):
        raise ValueError("java_major must be an integer")
    for key in ("launcher_sha256", "java_sha256"):
        if not isinstance(config[key], str) or not re.fullmatch(r"[0-9a-f]{64}", config[key]):
            raise ValueError(f"{key} must be a SHA-256 hex digest")
    if not all(isinstance(config[key], str) for key in ("java_home", "launcher", "ci_workflow")):
        raise ValueError("java_home, launcher and ci_workflow must be strings")
    return config


def _approved_java(config: dict[str, Any], checkout: Path) -> int:
    """Verify the approved launcher and JDK are outside the checkout and match their checksums; return the JDK."""
    tool = config["build_tool"]
    home, launcher = Path(config["java_home"]), Path(config["launcher"])
    if (
        not home.is_absolute()
        or not launcher.is_absolute()
        or launcher.name != ("gradle" if tool == "gradle" else "mvn")
    ):
        raise ValueError("use an absolute approved Gradle/Maven launcher, never a project wrapper")
    executable = launcher.resolve(strict=True)
    if _inside(executable, checkout):
        raise ValueError("build launcher must be outside the application checkout")
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise ValueError("approved build launcher is missing or not executable")
    if sha256(executable) != config["launcher_sha256"]:
        raise ValueError("build launcher checksum changed")
    java = (home / "bin/java").resolve(strict=True)
    if not java.is_file() or not os.access(java, os.X_OK) or _inside(java, checkout):
        raise ValueError("approved Java executable missing or inside application checkout")
    if sha256(java) != config["java_sha256"]:
        raise ValueError("Java executable checksum changed")
    # ruff: ignore[subprocess-without-shell-equals-true] -- the pinned, hash-verified JDK
    version = subprocess.run([str(java), "-version"], capture_output=True, text=True, timeout=10, check=False)
    match = re.search(r'\bversion "((?:1\.)?\d+)', version.stderr + version.stdout)
    actual = int(match.group(1).removeprefix("1.")) if match else None
    if version.returncode or actual != config["java_major"]:
        raise ValueError(f"Java runtime mismatch: expected {config['java_major']}, observed {actual}")
    return config["java_major"]


def preflight(root: Path, runner: Path, baseline_java: int, target_java: int) -> dict[str, Any]:
    """Verify the approved launcher, JDK, CI workflow and project, and fingerprint them.

    Args:
        root: The project directory.
        runner: The runner config JSON.
        baseline_java: The Java major the project builds on today.
        target_java: The Java major being migrated to.

    Returns:
        A `ready_for_build` record.

    Raises:
        ValueError: If any approval or fingerprint check fails.
    """
    checkout = repository_root(root)
    config = _runner_config(runner)
    tool = config["build_tool"]
    actual = _approved_java(config, checkout)
    workflow = project_file(checkout, config["ci_workflow"])
    if ("gradle" if tool == "gradle" else "mvn") not in workflow.read_text(encoding="utf-8", errors="replace").lower():
        raise ValueError("selected build tool is not present in the named CI workflow")
    project_file(root, "build.gradle" if tool == "gradle" else "pom.xml")
    state = snapshot(root, baseline_java, target_java)
    if config["java_major"] not in (target_java, baseline_java):
        raise ValueError("runner JDK does not match the baseline or target Java policy")
    other = "pom.xml" if tool == "gradle" else "build.gradle"
    return {
        "schema_version": 1,
        "status": "ready_for_build",
        "repository": checkout.name,
        "runner_sha256": sha256(runner),
        "build_tool": tool,
        "launcher_sha256": config["launcher_sha256"],
        "java_sha256": config["java_sha256"],
        "java_major": actual,
        "secondary_build": "unverified" if (root / other).exists() else "absent",
        "private_dependencies": "unverified_until_resolved",
        "ci_workflow": config["ci_workflow"],
        **state,
    }


def _junit_checks(root: Path, args: RecordArgs, evidence: dict[str, Any], blockers: list[str]) -> None:
    """Add the unit and integration JUnit evidence (or the reason it is missing) to `evidence`."""
    for name, directory in (("unit", args.unit_dir), ("integration", args.integration_dir)):
        if directory is None:
            blockers.append(f"{name} test results not supplied")
            if name == "integration":
                evidence[name] = {"status": "not_run"}
            continue
        try:
            evidence[name] = {**evidence.get(name, {}), **junit_counts(root, directory)}
        except ValueError as exc:
            blockers.append(str(exc))
            evidence.setdefault(name, {})
    if args.integration_dir is None:
        return
    if args.integration_log is None or args.integration_exit is None:
        blockers.append("integration command log and exit code not supplied")
        return
    log = project_file(root, args.integration_log)
    evidence["integration"].update(
        exit_code=args.integration_exit, artifact={"path": args.integration_log, "sha256": sha256(log)}
    )
    if args.integration_exit != 0:
        blockers.append(f"integration tests exited {args.integration_exit}")


def record(root: Path, args: RecordArgs) -> dict[str, Any]:
    """Record build and test evidence from a CI run against a prior preflight.

    Args:
        root: The project directory.
        args: The preflight record, runner, CI run identity, logs, exit codes and JUnit directories.

    Returns:
        A `passed` or `blocked` result record.

    Raises:
        ValueError: If the preflight is missing or stale, or evidence files are unsafe.
    """
    prepared = load_json(args.preflight)
    if not isinstance(prepared, dict) or prepared.get("status") != "ready_for_build":
        raise ValueError("a successful preflight record is required")
    current = preflight(root, args.runner, args.baseline_java, args.target_java)
    if any(prepared.get(key) != current[key] for key in UNCHANGED_SINCE_PREFLIGHT):
        raise ValueError("project, targets, JDK or runner changed since preflight; rerun preflight")
    if prepared.get("repository") != current["repository"] or not args.ci_run.strip():
        raise ValueError("repository and nonempty trusted CI run ID are required")
    blockers: list[str] = []
    evidence: dict[str, Any] = {}
    for name, label, log, code in (
        ("build", "compile/build", args.build_log, args.build_exit),
        ("unit", "unit tests", args.unit_log, args.unit_exit),
        ("dependencies", "dependency resolution", args.dependencies_log, args.dependencies_exit),
    ):
        evidence[name] = {"exit_code": code, "artifact": {"path": log, "sha256": sha256(project_file(root, log))}}
        if code != 0:
            blockers.append(f"{label} exited {code}")
    _junit_checks(root, args, evidence, blockers)
    for name in ("unit", "integration"):
        counts = evidence[name].get("counts", {})
        if counts.get("failures", 0) or counts.get("errors", 0):
            blockers.append(f"{name} test failures/errors reported")
    blockers.extend(junit4_discovery_gaps(root, evidence))
    return {
        "schema_version": 1,
        "status": "blocked" if blockers else "passed",
        "repository": current["repository"],
        "ci_run": args.ci_run,
        "inventory_sha256": current["inventory_sha256"],
        "runner_sha256": prepared["runner_sha256"],
        "java_major": prepared["java_major"],
        "checks": evidence,
        "blockers": blockers,
        "limitation": "CI identity and exit codes are supplied, not cryptographically attested.",
    }


def _evidence_problems(root: Path, result: dict[str, Any]) -> list[str]:
    """List missing or changed retained evidence in one result record."""
    problems = []
    run = result.get("ci_run")
    for name in ("build", "unit", "integration", "dependencies"):
        check = result["checks"].get(name)
        check = check if isinstance(check, dict) else {}
        if check.get("exit_code") != 0:
            problems.append(f"{run}: {name} did not exit successfully")
        if name in ("unit", "integration") and (not check.get("cases") or not check.get("artifacts")):
            problems.append(f"{run}: {name} has no retained JUnit evidence")
        artifacts = ([check["artifact"]] if "artifact" in check else []) + check.get("artifacts", [])
        if not artifacts:
            problems.append(f"{run}: {name} has no retained artifact")
        problems.extend(
            f"CI evidence changed since recording: {artifact['path']}"
            for artifact in artifacts
            if sha256(project_file(root, artifact["path"])) != artifact["sha256"]
        )
    return problems


def _outcome_problems(name: str, before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    """List previously passing tests that vanished or became skipped."""
    problems = []
    missing = set(before.get("cases", [])) - set(after.get("cases", []))
    if missing:
        problems.append(f"{name} baseline test identities disappeared: " + ", ".join(sorted(missing)[:5]))
    old, new = before.get("case_outcomes"), after.get("case_outcomes")
    if (
        not isinstance(old, dict)
        or not isinstance(new, dict)
        or set(old) != set(before.get("cases", []))
        or set(new) != set(after.get("cases", []))
    ):
        return [*problems, f"{name} baseline or target testcase outcomes are missing"]
    skipped = [case for case, outcome in old.items() if outcome == "passed" and new.get(case) == "skipped"]
    if skipped:
        problems.append(f"{name} previously executed tests became skipped: " + ", ".join(sorted(skipped)[:5]))
    return problems


def _comparison_problems(name: str, before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    """List regressions in one JUnit suite (`unit` or `integration`) between two runs."""
    first, second = before.get("counts"), after.get("counts")
    if not first or not second:
        return [f"{name} baseline or target JUnit evidence is missing"]
    problems = []
    old, new = first["tests"] - first["skipped"], second["tests"] - second["skipped"]
    if new < old:
        problems.append(f"{name} executed test count decreased: {old} -> {new}")
    return problems + _outcome_problems(name, before, after)


def _result_record(path: Path) -> dict[str, Any]:
    """Load a result record and reject any that is not a Java Renew result."""
    record = load_json(path)
    if (
        not isinstance(record, dict)
        or record.get("schema_version") != 1
        or record.get("status") not in ("passed", "blocked")
        or not isinstance(record.get("blockers"), list)
        or not isinstance(record.get("checks"), dict)
    ):
        raise ValueError("baseline and target must be Java Renew result records")
    return record


def compare(root: Path, baseline: Path, target: Path) -> dict[str, Any]:
    """Compare a baseline and a target result record for regressions.

    Args:
        root: The project directory holding the retained evidence.
        baseline: The baseline result record.
        target: The target result record.

    Returns:
        A `passed` or `blocked` comparison record.

    Raises:
        ValueError: If either record is not a result record or they name different repositories.
    """
    before, after = _result_record(baseline), _result_record(target)
    if before.get("repository") != after.get("repository") or not before.get("repository"):
        raise ValueError("baseline and target must refer to the same repository")
    problems = [*before["blockers"], *after["blockers"]]
    if before["status"] != "passed" or after["status"] != "passed":
        problems.append("baseline and target must each have passed build and test evidence")
    if not before.get("ci_run") or not after.get("ci_run") or before["ci_run"] == after["ci_run"]:
        problems.append("baseline and target need distinct trusted CI run identities")
    for result in (before, after):
        problems.extend(_evidence_problems(root, result))
    for name in ("unit", "integration"):
        first, second = (r["checks"].get(name) for r in (before, after))
        problems.extend(_comparison_problems(name, *(c if isinstance(c, dict) else {} for c in (first, second))))
    return {
        "schema_version": 1,
        "status": "blocked" if problems else "passed",
        "repository": before["repository"],
        "baseline_ci_run": before.get("ci_run"),
        "target_ci_run": after.get("ci_run"),
        "blockers": problems,
        "limitation": "Counts cannot prove assertion coverage or behavioral equivalence.",
    }


def write_result(path: Path, data: dict[str, Any]) -> None:
    """Write a result record as JSON, refusing symlinked outputs.

    Args:
        path: The output file.
        data: The record.

    Raises:
        ValueError: If the output or its temporary file is a symlink.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError(f"refusing symlink output: {path}")
    temporary = path.with_name(path.name + ".tmp")
    if temporary.is_symlink():
        raise ValueError(f"refusing symlink output: {temporary}")
    try:
        temporary.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
