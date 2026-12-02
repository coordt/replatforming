"""Tests for JUnit XML reading."""

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from java_renew.junit import read_test_report

FIXTURES = Path(__file__).parent / "fixtures"


def test_namespaced_report_is_counted():
    """Namespaced JUnit XML is counted per case."""
    result, cases = read_test_report(FIXTURES / "TEST-namespaced.xml")

    assert result == {"tests": 2, "failures": 0, "errors": 0, "skipped": 1}
    assert cases == {"Fixture#passes": "passed", "Fixture#skipped": "skipped"}


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ('<testsuite tests="10"><testcase name="a"/></testsuite>', "contradicts"),
        ('<!DOCTYPE x [<!ENTITY a "hello">]><testsuite/>', "DTD/entity"),
        ("<project/>", "Expected a JUnit"),
        ('<testsuite tests="x"/>', "Invalid JUnit tests counter"),
        ("<testsuite><testcase/></testsuite>", "no name"),
        ('<testsuite><testcase name="a"><failure/><error/></testcase></testsuite>', "conflicting"),
        ('<testsuite><testsuite/><testcase name="a"/></testsuite>', "Ambiguous"),
    ],
)
def test_malformed_report_raises_value_error(tmp_path, content, message):
    """Inconsistent or unsupported reports raise ValueError."""
    report = tmp_path / "TEST-x.xml"
    report.write_text(content, encoding="utf-8")

    with pytest.raises(ValueError, match=message):
        read_test_report(report)


@pytest.mark.parametrize("content", ["<testsuite><testcase", ""])
def test_unparseable_report_raises_parse_error(tmp_path, content):
    """Truncated or empty XML raises ParseError."""
    report = tmp_path / "TEST-x.xml"
    report.write_text(content, encoding="utf-8")

    with pytest.raises(ET.ParseError):
        read_test_report(report)


def test_non_utf8_report_raises_unicode_error(tmp_path):
    """A non-UTF-8 report raises UnicodeError."""
    report = tmp_path / "TEST-x.xml"
    report.write_bytes(b"\xff\xfe\x00bad")

    with pytest.raises(UnicodeError):
        read_test_report(report)
