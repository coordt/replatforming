"""Read bounded JUnit XML without trusting contradictory aggregate counters."""

import re
import xml.etree.ElementTree as ET  # ruff: ignore[suspicious-xml-etree-import] -- inputs with a DTD are rejected before parsing
from pathlib import Path

COUNTERS = ("tests", "failures", "errors", "skipped")
MAX_REPORT_BYTES = 16 * 1024 * 1024
SUITES = {"testsuite", "testsuites"}
OUTCOME_TAGS = (("failures", "failure"), ("errors", "error"), ("skipped", "skipped"))


def _case_outcome(case: ET.Element) -> str:
    """Return `passed` or the single counter a testcase reports under."""
    statuses = [key for key, tag in OUTCOME_TAGS if case.find(tag) is not None]
    if len(statuses) > 1:
        raise ValueError("JUnit testcase has conflicting outcomes")
    return statuses[0] if statuses else "passed"


def _count(node: ET.Element, outcomes: dict[str, str]) -> dict[str, int]:
    """Count a suite, check its declared counters against its contents, and record case outcomes."""
    if node.tag not in SUITES:
        raise ValueError("Expected a JUnit testsuite or testsuites root")
    suites = [child for child in node if child.tag in SUITES]
    cases = node.findall("testcase")
    if suites and cases:
        raise ValueError("Ambiguous JUnit suite mixes nested suites and testcases")
    actual = dict.fromkeys(COUNTERS, 0)
    for suite in suites:
        for key, value in _count(suite, outcomes).items():
            actual[key] += value
    actual["tests"] += len(cases)
    for case in cases:
        if not case.get("name"):
            raise ValueError("JUnit testcase has no name")
        identity = f"{case.get('classname', '')}#{case.get('name')}"
        outcome = _case_outcome(case)
        if outcomes.setdefault(identity, outcome) != outcome:
            raise ValueError(f"JUnit testcase has inconsistent outcomes: {identity}")
        if outcome != "passed":
            actual[outcome] += 1
    return _declared(node, actual)


def _declared(node: ET.Element, actual: dict[str, int]) -> dict[str, int]:
    """Return the suite's declared counters (or `actual` where undeclared), rejecting any that disagree."""
    result = {}
    for key in COUNTERS:
        value = node.get(key)
        if value is not None and not re.fullmatch(r"[0-9]+", value):
            raise ValueError(f"Invalid JUnit {key} counter")
        result[key] = int(value) if value is not None else actual[key]
        if result[key] != actual[key]:
            raise ValueError(f"JUnit {key} counter contradicts contained results")
    if sum(result[key] for key in COUNTERS[1:]) > result["tests"]:
        raise ValueError("JUnit outcome counters exceed test count")
    return result


def read_test_report(path: Path) -> tuple[dict[str, int], dict[str, str]]:
    """Read one JUnit XML report.

    Args:
        path: The report file.

    Returns:
        The summed counters and a mapping of `classname#name` to outcome.

    Raises:
        ValueError: If the report is oversized, has a DTD or is internally inconsistent.
    """
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_REPORT_BYTES + 1)
    if len(data) > MAX_REPORT_BYTES:
        raise ValueError("JUnit report exceeds 16 MiB limit")
    content = data.decode("utf-8-sig")
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", content, re.IGNORECASE):
        raise ValueError("JUnit DTD/entity declarations are unsupported")
    root = ET.fromstring(content)  # ruff: ignore[suspicious-xml-element-tree-usage] -- DTD and entity declarations are rejected above
    for element in root.iter():
        element.tag = element.tag.rsplit("}", 1)[-1]
    outcomes: dict[str, str] = {}
    return _count(root, outcomes), outcomes
