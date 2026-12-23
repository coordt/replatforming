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


def test_a_target_is_required(fake_docker):
    """With neither --source, --image nor --update-db the command is a usage error."""
    result = CliRunner().invoke(cli, ["osv-scan"])

    assert result.exit_code == 2
    assert "Usage: java-renew osv-scan" in result.output
    assert not fake_docker.exists()


@pytest.mark.parametrize("mode", ["source", "image"])
def test_the_scan_container_is_sandboxed_and_offline(tmp_path, fake_docker, mode):
    """`docker run` gets no network, a read-only root, no capabilities, and a read-only target."""
    (tmp_path / "bin" / "docker").write_text(
        '#!/bin/sh\nprintf \'%s\\n\' "$*" >> "$FAKE_DOCKER_LOG"\n', encoding="utf-8"
    )
    project = tmp_path / "project"
    project.mkdir()
    (project / "gradle.lockfile").write_text("empty=\n", encoding="utf-8")
    target, mounted, command = {
        "source": (str(project), f"-v {project.resolve()}:/src:ro ", "scan source --offline --recursive /src"),
        "image": ("app:1", ":/image.tar:ro ", "scan image --offline --archive /image.tar"),
    }[mode]

    result = CliRunner().invoke(cli, ["osv-scan", f"--{mode}", target])

    assert result.exit_code == 0, result.output
    (run,) = (line for line in fake_docker.read_text().splitlines() if line.startswith("run "))
    for flag in ("--network none", "--read-only", "--cap-drop ALL", "--security-opt no-new-privileges"):
        assert f" {flag} " in run
    assert mounted in run
    assert run.endswith(command)
    assert "docker.sock" not in run


def test_a_missing_database_stops_before_docker(tmp_path, fake_docker):
    """Scanning offline with no advisory database is an error, not an empty result."""
    (tmp_path / "db" / "osv-scalibr" / "Maven" / "all.zip").unlink()

    result = CliRunner().invoke(cli, ["osv-scan", "--source", str(tmp_path)])

    assert result.exit_code == 2
    assert "offline Maven database missing" in result.output
    assert not fake_docker.exists()


def test_a_download_that_is_not_a_zip_keeps_the_old_database(tmp_path, fake_docker):
    """An error page served with status 200 does not replace the database."""
    curl = tmp_path / "bin" / "curl"
    curl.write_text('#!/bin/sh\nwhile [ "$1" != -o ]; do shift; done\necho "<html>" > "$2"\n', encoding="utf-8")
    curl.chmod(0o755)
    database = tmp_path / "db" / "osv-scalibr" / "Maven"

    result = CliRunner().invoke(cli, ["osv-scan", "--update-db"])

    assert result.exit_code == 2
    assert "advisory database download failed" in result.output
    assert [(f.name, f.read_bytes()) for f in database.iterdir()] == [("all.zip", b"PK")]
