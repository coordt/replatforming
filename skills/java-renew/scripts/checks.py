#!/usr/bin/env python3
"""Preflight an approved build tool, ingest JUnit CI results, and compare runs."""

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from junit_reports import COUNTERS, MAX_REPORT_BYTES, read_test_report
from modernize import digest, inventory, load_json, resolve_policy

MAX_REPORTS = 10000


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def repository_root(project):
    return next(
        (path for path in (project, *project.parents) if (path / ".git").exists()),
        project,
    )


def project_file(root, name):
    relative = Path(name)
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise ValueError(f"expected a project-relative file: {name}")
    path = root / relative
    if any(
        (root / Path(*relative.parts[:i])).is_symlink()
        for i in range(1, len(relative.parts) + 1)
    ):
        raise ValueError(f"symlink in project artifact path: {name}")
    if (
        not path.is_file()
        or not stat.S_ISREG(path.stat().st_mode)
        or path.stat().st_size == 0
    ):
        raise ValueError(f"missing or empty regular project file: {name}")
    return path


def junit_counts(root, directory):
    relative = Path(directory)
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise ValueError(f"expected a project-relative JUnit directory: {directory}")
    folder = root / relative
    if any(
        (root / Path(*relative.parts[:i])).is_symlink()
        for i in range(1, len(relative.parts) + 1)
    ):
        raise ValueError(f"symlink in JUnit directory: {directory}")
    if not folder.is_dir():
        raise ValueError(f"JUnit directory missing: {directory}")
    reports = sorted(folder.rglob("TEST-*.xml"))
    if not reports or len(reports) > MAX_REPORTS:
        raise ValueError(f"expected 1–{MAX_REPORTS} JUnit XML reports in {directory}")
    totals = {key: 0 for key in COUNTERS}
    artifacts = []
    case_outcomes = {}
    for report in reports:
        name = report.relative_to(root).as_posix()
        if report.is_symlink() or not stat.S_ISREG(report.stat().st_mode):
            raise ValueError(f"JUnit report is not a regular file: {name}")
        if any(
            parent.is_symlink()
            for parent in report.parents
            if parent != root and root in parent.parents
        ):
            raise ValueError(f"symlink in JUnit report path: {name}")
        if not 0 < report.stat().st_size <= MAX_REPORT_BYTES:
            raise ValueError(f"JUnit report is empty or oversized: {name}")
        try:
            result, cases = read_test_report(report)
        except (ValueError, UnicodeError, ET.ParseError) as exc:
            raise ValueError(f"invalid JUnit XML {name}: {exc}") from exc
        for key in COUNTERS:
            totals[key] += result[key]
        case_outcomes.update(
            {
                f"{report.relative_to(folder).as_posix()}::{case}": outcome
                for case, outcome in cases.items()
            }
        )
        artifacts.append({"path": name, "sha256": sha256(report)})
    if totals["tests"] <= totals["skipped"]:
        raise ValueError(f"no executed tests in {directory}")
    return {
        "counts": totals,
        "cases": sorted(case_outcomes),
        "case_outcomes": case_outcomes,
        "artifacts": artifacts,
    }


def junit4_discovery_gaps(root, policy, checks):
    observed = set()
    for name in ("unit", "integration"):
        for case in checks[name].get("cases", []):
            report, _, identity = case.partition("::")
            classname = identity.rsplit("#", 1)[0]
            observed.add(classname or Path(report).stem.removeprefix("TEST-"))

    gaps = []
    for item in inventory(root, policy)["files"]:
        path = item["path"]
        if "/src/test/java/" not in "/" + path or not path.endswith(".java"):
            continue
        source = (root / path).read_text(encoding="utf-8")
        if not re.search(
            r"^\s*import\s+org\.junit\.Test\s*;", source, re.MULTILINE
        ) or not re.search(r"^\s*@Test\b", source, re.MULTILINE):
            continue
        classname = ("/" + path).split("/src/test/java/", 1)[1][:-5].replace("/", ".")
        if "import org.junit.jupiter.api.extension.ExtendWith;" in source:
            gaps.append(
                f"mixed JUnit 4 @Test and Jupiter extension in {path}; review test setup"
            )
        if classname not in observed:
            gaps.append(f"JUnit 4 test class absent from supplied JUnit XML: {path}")
    return gaps


def snapshot(root, overrides):
    policy = resolve_policy(root, overrides)
    scanned = inventory(root, policy)
    if not scanned["scan_complete"] or not scanned["files"]:
        raise ValueError("project inventory is empty or incomplete")
    return {
        "inventory_sha256": scanned["inventory_sha256"],
        "policy_sha256": digest(policy),
        "policy_target_java": policy["target_java"],
    }


def preflight(root, runner, overrides):
    checkout = repository_root(root)
    config = load_json(runner)
    required = {
        "schema_version",
        "build_tool",
        "java_home",
        "java_major",
        "java_sha256",
        "launcher",
        "launcher_sha256",
        "ci_workflow",
    }
    if (
        not isinstance(config, dict)
        or set(config) != required
        or config["schema_version"] != 1
    ):
        raise ValueError(f"runner must contain exactly: {', '.join(sorted(required))}")
    tool = config["build_tool"]
    if tool not in ("gradle", "maven"):
        raise ValueError("build_tool must be gradle or maven")
    if not isinstance(config["java_major"], int) or isinstance(
        config["java_major"], bool
    ):
        raise ValueError("java_major must be an integer")
    for key in ("launcher_sha256", "java_sha256"):
        if not isinstance(config[key], str) or not re.fullmatch(
            r"[0-9a-f]{64}", config[key]
        ):
            raise ValueError(f"{key} must be a SHA-256 hex digest")
    if not isinstance(config["java_home"], str) or not isinstance(
        config["launcher"], str
    ):
        raise ValueError("java_home and launcher must be absolute paths")
    home, launcher = Path(config["java_home"]), Path(config["launcher"])
    if (
        not home.is_absolute()
        or not launcher.is_absolute()
        or launcher.name != ("gradle" if tool == "gradle" else "mvn")
    ):
        raise ValueError(
            "use an absolute approved Gradle/Maven launcher, never a project wrapper"
        )
    executable = launcher.resolve(strict=True)
    if executable == checkout or checkout in executable.parents:
        raise ValueError("build launcher must be outside the application checkout")
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise ValueError("approved build launcher is missing or not executable")
    if sha256(executable) != config["launcher_sha256"]:
        raise ValueError("build launcher checksum changed")
    java = (home / "bin/java").resolve(strict=True)
    if (
        not java.is_file()
        or not os.access(java, os.X_OK)
        or java == checkout
        or checkout in java.parents
    ):
        raise ValueError(
            "approved Java executable missing or inside application checkout"
        )
    if sha256(java) != config["java_sha256"]:
        raise ValueError("Java executable checksum changed")
    version = subprocess.run(
        [str(java), "-version"], capture_output=True, text=True, timeout=10, check=False
    )
    match = re.search(r'\bversion "((?:1\.)?\d+)', version.stderr + version.stdout)
    actual = int(match.group(1).removeprefix("1.")) if match else None
    if version.returncode or actual != config["java_major"]:
        raise ValueError(
            f"Java runtime mismatch: expected {config['java_major']}, observed {actual}"
        )
    if not isinstance(config["ci_workflow"], str):
        raise ValueError("ci_workflow must name the repository workflow")
    workflow = project_file(checkout, config["ci_workflow"])
    if ("gradle" if tool == "gradle" else "mvn") not in workflow.read_text(
        encoding="utf-8", errors="replace"
    ).lower():
        raise ValueError("selected build tool is not present in the named CI workflow")
    descriptor = "build.gradle" if tool == "gradle" else "pom.xml"
    project_file(root, descriptor)
    state = snapshot(root, overrides)
    if config["java_major"] not in (
        state["policy_target_java"],
        resolve_policy(root, overrides)["baseline_java"],
    ):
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


def record(root, args):
    prepared = load_json(args.preflight)
    if not isinstance(prepared, dict) or prepared.get("status") != "ready_for_build":
        raise ValueError("a successful preflight record is required")
    current = preflight(root, args.runner, args.override)
    if any(
        prepared.get(key) != current[key]
        for key in (
            "inventory_sha256",
            "policy_sha256",
            "runner_sha256",
            "launcher_sha256",
            "java_sha256",
            "java_major",
            "ci_workflow",
        )
    ):
        raise ValueError(
            "project, policy, JDK or runner changed since preflight; rerun preflight"
        )
    if prepared.get("repository") != current["repository"] or not args.ci_run.strip():
        raise ValueError("repository and nonempty trusted CI run ID are required")
    build = project_file(root, args.build_log)
    unit_log = project_file(root, args.unit_log)
    dependencies_log = project_file(root, args.dependencies_log)
    blockers = []
    if args.build_exit != 0:
        blockers.append(f"compile/build exited {args.build_exit}")
    if args.unit_exit != 0:
        blockers.append(f"unit tests exited {args.unit_exit}")
    if args.dependencies_exit != 0:
        blockers.append(f"dependency resolution exited {args.dependencies_exit}")
    checks = {
        "build": {
            "exit_code": args.build_exit,
            "artifact": {"path": args.build_log, "sha256": sha256(build)},
        },
        "unit": {
            "exit_code": args.unit_exit,
            "artifact": {"path": args.unit_log, "sha256": sha256(unit_log)},
        },
        "dependencies": {
            "exit_code": args.dependencies_exit,
            "artifact": {
                "path": args.dependencies_log,
                "sha256": sha256(dependencies_log),
            },
        },
    }
    for name, directory in (
        ("unit", args.unit_dir),
        ("integration", args.integration_dir),
    ):
        if directory is None:
            blockers.append(f"{name} test results not supplied")
            checks[name] = (
                {"status": "not_run"} if name == "integration" else checks[name]
            )
            continue
        checks.setdefault(name, {})
        try:
            checks[name] = {**checks.get(name, {}), **junit_counts(root, directory)}
        except ValueError as exc:
            blockers.append(str(exc))
        if name == "integration":
            if args.integration_log is None or args.integration_exit is None:
                blockers.append("integration command log and exit code not supplied")
            else:
                log = project_file(root, args.integration_log)
                checks[name].update(
                    exit_code=args.integration_exit,
                    artifact={"path": args.integration_log, "sha256": sha256(log)},
                )
                if args.integration_exit != 0:
                    blockers.append(f"integration tests exited {args.integration_exit}")
    for name in ("unit", "integration"):
        counts = checks[name].get("counts", {})
        if counts.get("failures", 0) or counts.get("errors", 0):
            blockers.append(f"{name} test failures/errors reported")
    blockers.extend(
        junit4_discovery_gaps(root, resolve_policy(root, args.override), checks)
    )
    return {
        "schema_version": 1,
        "status": "blocked" if blockers else "passed",
        "repository": current["repository"],
        "ci_run": args.ci_run,
        "inventory_sha256": current["inventory_sha256"],
        "policy_sha256": current["policy_sha256"],
        "runner_sha256": prepared["runner_sha256"],
        "java_major": prepared["java_major"],
        "checks": checks,
        "blockers": blockers,
        "limitation": "CI identity and exit codes are supplied, not cryptographically attested.",
    }


def compare(root, baseline, target):
    before, after = load_json(baseline), load_json(target)
    for record in (before, after):
        if (
            not isinstance(record, dict)
            or record.get("schema_version") != 1
            or record.get("status") not in ("passed", "blocked")
            or not isinstance(record.get("blockers"), list)
            or not isinstance(record.get("checks"), dict)
        ):
            raise ValueError("baseline and target must be Java Renew result records")
    if before.get("repository") != after.get("repository") or not before.get(
        "repository"
    ):
        raise ValueError("baseline and target must refer to the same repository")
    problems = list(before.get("blockers", [])) + list(after.get("blockers", []))
    if before.get("status") != "passed" or after.get("status") != "passed":
        problems.append(
            "baseline and target must each have passed build and test evidence"
        )
    if (
        not before.get("ci_run")
        or not after.get("ci_run")
        or before["ci_run"] == after["ci_run"]
    ):
        problems.append("baseline and target need distinct trusted CI run identities")
    for record in (before, after):
        for name in ("build", "unit", "integration", "dependencies"):
            check = record["checks"].get(name, {})
            if check.get("exit_code") != 0:
                problems.append(
                    f"{record.get('ci_run')}: {name} did not exit successfully"
                )
            if name in ("unit", "integration") and (
                not check.get("cases") or not check.get("artifacts")
            ):
                problems.append(
                    f"{record.get('ci_run')}: {name} has no retained JUnit evidence"
                )
            artifacts = (
                [check["artifact"]] if "artifact" in check else []
            ) + check.get("artifacts", [])
            if not artifacts:
                problems.append(
                    f"{record.get('ci_run')}: {name} has no retained artifact"
                )
            for artifact in artifacts:
                path = project_file(root, artifact["path"])
                if sha256(path) != artifact["sha256"]:
                    problems.append(
                        f"CI evidence changed since recording: {artifact['path']}"
                    )
    for name in ("unit", "integration"):
        first = before.get("checks", {}).get(name, {}).get("counts")
        second = after.get("checks", {}).get(name, {}).get("counts")
        if not first or not second:
            problems.append(f"{name} baseline or target JUnit evidence is missing")
            continue
        if second["tests"] - second["skipped"] < first["tests"] - first["skipped"]:
            problems.append(
                f"{name} executed test count decreased: "
                f"{first['tests'] - first['skipped']} -> {second['tests'] - second['skipped']}"
            )
        missing = set(before["checks"][name].get("cases", [])) - set(
            after["checks"][name].get("cases", [])
        )
        if missing:
            problems.append(
                f"{name} baseline test identities disappeared: "
                + ", ".join(sorted(missing)[:5])
            )
        baseline_outcomes = before["checks"][name].get("case_outcomes")
        target_outcomes = after["checks"][name].get("case_outcomes")
        if (
            not isinstance(baseline_outcomes, dict)
            or not isinstance(target_outcomes, dict)
            or set(baseline_outcomes) != set(before["checks"][name].get("cases", []))
            or set(target_outcomes) != set(after["checks"][name].get("cases", []))
        ):
            problems.append(f"{name} baseline or target testcase outcomes are missing")
        else:
            skipped = [
                case
                for case, outcome in baseline_outcomes.items()
                if outcome == "passed" and target_outcomes.get(case) == "skipped"
            ]
            if skipped:
                problems.append(
                    f"{name} previously executed tests became skipped: "
                    + ", ".join(sorted(skipped)[:5])
                )
    return {
        "schema_version": 1,
        "status": "blocked" if problems else "passed",
        "repository": before["repository"],
        "baseline_ci_run": before.get("ci_run"),
        "target_ci_run": after.get("ci_run"),
        "blockers": problems,
        "limitation": "Counts cannot prove assertion coverage or behavioral equivalence.",
    }


def write_result(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError(f"refusing symlink output: {path}")
    temporary = path.with_name(path.name + ".tmp")
    if temporary.is_symlink():
        raise ValueError(f"refusing symlink output: {temporary}")
    try:
        temporary.write_text(
            json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    pre = actions.add_parser("preflight")
    pre.add_argument("--root", type=Path, required=True)
    pre.add_argument("--runner", type=Path, required=True)
    pre.add_argument("--override", action="append", default=[])
    pre.add_argument("--output", type=Path, required=True)
    rec = actions.add_parser("record")
    rec.add_argument("--root", type=Path, required=True)
    rec.add_argument("--preflight", type=Path, required=True)
    rec.add_argument("--runner", type=Path, required=True)
    rec.add_argument("--override", action="append", default=[])
    rec.add_argument("--ci-run", required=True)
    for key in ("build", "unit", "dependencies"):
        rec.add_argument(f"--{key}-log", required=True)
        rec.add_argument(f"--{key}-exit", type=int, required=True)
    rec.add_argument("--unit-dir", required=True)
    rec.add_argument("--integration-dir")
    rec.add_argument("--integration-log")
    rec.add_argument("--integration-exit", type=int)
    rec.add_argument("--output", type=Path, required=True)
    comp = actions.add_parser("compare")
    comp.add_argument("--root", type=Path, required=True)
    comp.add_argument("--baseline", type=Path, required=True)
    comp.add_argument("--target", type=Path, required=True)
    comp.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "compare":
            result = compare(args.root.resolve(strict=True), args.baseline, args.target)
        else:
            root = args.root.resolve(strict=True)
            if not root.is_dir():
                raise ValueError("root must be a directory")
            result = (
                preflight(root, args.runner, args.override)
                if args.action == "preflight"
                else record(root, args)
            )
        write_result(args.output, result)
        print(json.dumps(result, indent=2))
        return 0 if result["status"] in ("ready_for_build", "passed") else 1
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        ET.ParseError,
        subprocess.TimeoutExpired,
    ) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
