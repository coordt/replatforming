"""Preflight checks for the offline OSV scanner wrapper."""

import pytest
from click.testing import CliRunner

from java_renew.cli import cli


@pytest.fixture
def fake_docker(tmp_path, monkeypatch):
    """Put a failing fake `docker` first on PATH, an offline database in place, and return the docker log."""
    database = tmp_path / "db" / "osv-scalibr" / "Maven" / "all.zip"
    database.parent.mkdir(parents=True)
    database.write_bytes(b"PK")
    docker = tmp_path / "bin" / "docker"
    docker.parent.mkdir()
    docker.write_text('#!/bin/sh\nprintf \'%s\\n\' "$*" >> "$FAKE_DOCKER_LOG"\nexit 1\n', encoding="utf-8")
    docker.chmod(0o755)
    log = tmp_path / "docker.log"
    monkeypatch.setenv("OSV_SCANNER_LOCAL_DB_CACHE_DIRECTORY", str(tmp_path / "db"))
    monkeypatch.setenv("FAKE_DOCKER_LOG", str(log))
    monkeypatch.setenv("PATH", f"{docker.parent}:/usr/bin:/bin")
    return log


def test_source_scan_accepts_sbom_in_generated_build_directory(tmp_path, fake_docker):
    """An SBOM under `build/` is found whether the source is the project or `build` itself."""
    sbom = tmp_path / "project" / "build" / "reports" / "bom.json"
    sbom.parent.mkdir(parents=True)
    sbom.write_text('{"bomFormat":"CycloneDX"}', encoding="utf-8")

    for source in (tmp_path / "project", tmp_path / "project" / "build"):
        result = CliRunner().invoke(cli, ["osv-scan", "--source", str(source)])

        assert result.exit_code == 2
        assert "pull the scanner image first" in result.output
        assert "image inspect ghcr.io/google/osv-scanner:v2.7.1" in fake_docker.read_text()


def test_source_without_lockfile_or_sbom_is_rejected(tmp_path, fake_docker):
    """A directory with nothing scannable fails before Docker is used."""
    (tmp_path / "project").mkdir()

    result = CliRunner().invoke(cli, ["osv-scan", "--source", str(tmp_path / "project")])

    assert result.exit_code == 2
    assert "no supported Java lockfile or SBOM" in result.output
    assert not fake_docker.exists()


def test_a_target_is_required():
    """With neither --source, --image nor --update-db the command is a usage error."""
    result = CliRunner().invoke(cli, ["osv-scan"])

    assert result.exit_code == 2
