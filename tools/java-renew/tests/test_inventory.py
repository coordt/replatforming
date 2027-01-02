"""Tests for the file inventory and lexical hazard rules."""

import hashlib

import pytest

from java_renew.inventory import inventory

POM = """<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modules><module>core</module></modules>
  <properties><java.version>8</java.version><other>x</other></properties>
  <dependencies><dependency><groupId>g</groupId><artifactId>a</artifactId><version>1</version></dependency></dependencies>
</project>
"""


def test_files_are_fingerprinted_and_classified(tmp_path):
    """Files get a SHA-256, a kind, and POM metadata."""
    (tmp_path / "pom.xml").write_text(POM, encoding="utf-8")
    (tmp_path / "App.java").write_text("class App {}\n", encoding="utf-8")

    result = inventory(tmp_path)

    by_path = {item["path"]: item for item in result["files"]}
    assert by_path["App.java"]["sha256"] == hashlib.sha256(b"class App {}\n").hexdigest()
    assert by_path["App.java"]["kind"] == "source"
    assert by_path["pom.xml"]["kind"] == "maven"
    assert by_path["pom.xml"]["modules"] == ["core"]
    assert by_path["pom.xml"]["java_properties"] == {"java.version": "8"}
    assert by_path["pom.xml"]["declared_coordinates"][0]["artifactId"] == "a"
    assert result["scan_complete"] is True
    assert len(result["inventory_sha256"]) == 64


@pytest.mark.parametrize(
    ("source", "rule", "line"),
    [
        ("import sun.misc.Unsafe;", "internal-api", 1),
        ("\n\nm.setAccessible(true);", "deep-reflection", 3),
        ("import javax.xml.bind.JAXB;", "removed-javaee", 1),
        ("System.setSecurityManager(null);", "security-manager", 1),
    ],
)
def test_hazard_rule_reports_rule_and_line(tmp_path, source, rule, line):
    """Each hazard rule reports its name and 1-based line."""
    (tmp_path / "App.java").write_text(source, encoding="utf-8")

    findings = inventory(tmp_path)["findings"]

    assert [(f["rule"], f["line"]) for f in findings if f["rule"] == rule] == [(rule, line)]


def test_hard_excluded_and_extra_excluded_dirs_are_skipped(tmp_path):
    """VCS dirs and caller-named dirs are not walked."""
    for name in (".git", "generated", "src"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "A.java").write_text("class A {}", encoding="utf-8")

    result = inventory(tmp_path, exclude_dirs=("generated",))

    assert [item["path"] for item in result["files"]] == ["src/A.java"]


def test_malformed_pom_is_a_warning_not_a_crash(tmp_path):
    """An unparseable POM warns but is still fingerprinted."""
    (tmp_path / "pom.xml").write_text("<project><dependencies>", encoding="utf-8")
    (tmp_path / "App.java").write_text("class App {}", encoding="utf-8")

    result = inventory(tmp_path)

    assert result["scan_complete"] is False
    assert [w["path"] for w in result["warnings"]] == ["pom.xml"]
    assert "pom.xml" in [item["path"] for item in result["files"]]
    assert "App.java" in [item["path"] for item in result["files"]]


@pytest.mark.parametrize("pom", ["", "<!DOCTYPE p [<!ENTITY a 'b'>]><project/>", "<project><properties/></project>"])
def test_odd_pom_content_never_raises(tmp_path, pom):
    """Empty, DTD-bearing and sparse POMs never raise."""
    (tmp_path / "pom.xml").write_text(pom, encoding="utf-8")

    result = inventory(tmp_path)

    assert result["scan_complete"] is (pom.startswith("<project>"))


def test_binary_text_candidate_is_a_warning(tmp_path):
    """Undecodable text candidates warn."""
    (tmp_path / "App.java").write_bytes(b"\xff\xfe\x00")

    assert inventory(tmp_path)["warnings"][0]["path"] == "App.java"


def test_a_large_file_that_is_not_scanned_is_fingerprinted(tmp_path):
    """The size limit is for scanned text; a big image does not make the scan incomplete."""
    data = bytes(2 * 1024 * 1024)
    (tmp_path / "logo.png").write_bytes(data)

    result = inventory(tmp_path)

    assert result["scan_complete"] is True
    assert result["files"][0]["sha256"] == hashlib.sha256(data).hexdigest()
    assert result["files"][0]["bytes"] == len(data)


def test_a_latin_1_properties_file_is_scanned(tmp_path):
    """`.properties` files may be ISO-8859-1; they are read and checked for hazards."""
    (tmp_path / "messages.properties").write_bytes(b"greeting=Gr\xfc\xdf\nflags=--illegal-access\n")

    result = inventory(tmp_path)

    assert result["scan_complete"] is True
    assert [(f["rule"], f["line"]) for f in result["findings"]] == [("deep-reflection", 2)]
