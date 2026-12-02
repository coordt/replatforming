"""Tests for read-only secret scanning and redacted evidence exports."""

import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from scrub_evidence import export, scan, scrub


class ScrubEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / "project"
        self.source = self.project / ".java-modernize"
        self.source.mkdir(parents=True)

    def test_scrubs_common_formats_without_changing_structure(self):
        data = '{"clientSecret": "example private value", "status": "blocked"}'
        redacted, count = scrub(data)
        self.assertEqual(count, 1)
        self.assertEqual(json.loads(redacted)["clientSecret"], "[REDACTED]")
        self.assertEqual(json.loads(redacted)["status"], "blocked")
        nested, count = scrub('{"secret": {"access_token": "example"}}')
        self.assertEqual(count, 1)
        self.assertEqual(json.loads(nested)["secret"]["access_token"], "[REDACTED]")

        xml, count = scrub(
            "<testsuite><system-out>Authorization: Bearer fake-test-token"
            "</system-out></testsuite>"
        )
        self.assertGreaterEqual(count, 1)
        self.assertNotIn("fake-test-token", xml)
        ET.fromstring(xml)

        text, count = scrub(
            "EDM_PWD: 'dummy sample'\n"
            "url=https://sample:dummy@host.invalid/\n"
            "-----BEGIN PRIVATE KEY-----\ndummy\n-----END PRIVATE KEY-----\n"
        )
        self.assertEqual(count, 3)
        for value in ("dummy sample", "sample:dummy@", "BEGIN PRIVATE KEY"):
            self.assertNotIn(value, text)

    def test_scans_without_rewriting_original_or_sharing_matches(self):
        report = self.source / "ci" / "run" / "gradle.log"
        report.parent.mkdir(parents=True)
        report.write_text("api_key=sample-for-test\n", encoding="utf-8")
        project, source, files, hits = scan(self.project)
        self.assertEqual(hits, 1)
        self.assertEqual(report.read_text(), "api_key=sample-for-test\n")
        destination = self.root / "export"
        export(project, source, files, destination)
        self.assertNotIn(
            "sample-for-test", (destination / "ci/run/gradle.log").read_text()
        )
        self.assertEqual(report.read_text(), "api_key=sample-for-test\n")
        self.assertEqual(
            (destination / "ci/run/gradle.log").stat().st_mode & 0o777, 0o600
        )

    def test_rejects_output_in_project_and_existing_destination(self):
        project, source, files, _ = scan(self.project)
        with self.assertRaisesRegex(ValueError, "outside the project"):
            export(project, source, files, self.project / "review")
        another_repo = self.root / "another-repo"
        (another_repo / ".git").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "outside Git checkouts"):
            export(project, source, files, another_repo / "review")
        existing = self.root / "existing"
        existing.mkdir()
        with self.assertRaisesRegex(ValueError, "already exists"):
            export(project, source, files, existing)

    def test_rejects_symlinks_and_binary_evidence(self):
        (self.source / "linked.log").symlink_to(self.root / "elsewhere")
        with self.assertRaisesRegex(ValueError, "symlink"):
            scan(self.project)
        (self.source / "linked.log").unlink()
        (self.source / "binary.log").write_bytes(b"\xff")
        with self.assertRaisesRegex(ValueError, "non-UTF-8"):
            scan(self.project)
        (self.source / "binary.log").write_bytes(b"\x00")
        with self.assertRaisesRegex(ValueError, "binary data"):
            scan(self.project)


if __name__ == "__main__":
    unittest.main()
