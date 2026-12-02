"""Preflight checks for the offline scanner wrapper."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("docker-osv-scanner.sh")


class ScannerPreflightTests(unittest.TestCase):
    def test_source_scan_accepts_sbom_in_generated_build_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sbom = root / "project" / "build" / "reports" / "bom.json"
            sbom.parent.mkdir(parents=True)
            sbom.write_text('{"bomFormat":"CycloneDX"}', encoding="utf-8")
            database = root / "db" / "osv-scalibr" / "Maven" / "all.zip"
            database.parent.mkdir(parents=True)
            database.write_bytes(b"PK")
            docker = root / "bin" / "docker"
            docker.parent.mkdir()
            docker.write_text(
                '#!/bin/sh\nprintf \'%s\\n\' "$*" >> "$FAKE_DOCKER_LOG"\nexit 1\n',
                encoding="utf-8",
            )
            docker.chmod(0o755)
            log = root / "docker.log"
            env = dict(
                os.environ,
                OSV_SCANNER_LOCAL_DB_CACHE_DIRECTORY=str(root / "db"),
                FAKE_DOCKER_LOG=str(log),
                PATH=str(docker.parent) + ":" + os.environ["PATH"],
            )

            for source in (root / "project", root / "project" / "build"):
                with self.subTest(source=source):
                    result = subprocess.run(
                        ["bash", str(SCRIPT), "--source", str(source)],
                        env=env,
                        text=True,
                        capture_output=True,
                        check=False,
                    )
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("pull the scanner image first", result.stderr)
                    self.assertIn(
                        "image inspect ghcr.io/google/osv-scanner:v2.7.1",
                        log.read_text(),
                    )


if __name__ == "__main__":
    unittest.main()
