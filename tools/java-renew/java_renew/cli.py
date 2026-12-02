"""`uv run --project tools/java-renew java-renew inventory|checks|spring-enterprise-version|osv-scan`."""

import json
import subprocess
import sys
import xml.etree.ElementTree as ET  # ruff: ignore[suspicious-xml-etree-import] -- only ParseError is used
from pathlib import Path
from typing import Any

import click

from . import checks, spring
from .inventory import DEFAULT_EXCLUDE_DIRS, inventory

ROOT = click.Path(exists=True, file_okay=False, path_type=Path)
FILE = click.Path(path_type=Path)
JAVA = {"type": int, "show_default": True}
OSV_SCRIPT = Path(__file__).with_name("docker-osv-scanner.sh")
ERRORS = (OSError, ValueError, KeyError, TypeError, ET.ParseError, subprocess.TimeoutExpired)


@click.group()
def cli() -> None:
    """Offline Java modernization inventory, CI-evidence checks and dependency lookups."""


@cli.command("inventory")
@click.option("--root", type=ROOT, default=".", show_default=True, help="Project root.")
@click.option("--exclude-dir", multiple=True, help="Directory name to skip, added to the defaults.")
def inventory_command(root: Path, exclude_dir: tuple[str, ...]) -> None:
    """Print file fingerprints and lexical hazard findings as JSON; exit 1 if the scan was incomplete."""
    result = inventory(root.resolve(), (*DEFAULT_EXCLUDE_DIRS, *exclude_dir))
    click.echo(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True))
    sys.exit(0 if result["scan_complete"] else 1)


@cli.group("checks")
def checks_group() -> None:
    """Preflight the build tool, record CI evidence and compare runs."""


def finish(result: dict[str, Any], output: Path) -> None:
    """Write and print a result, exiting 0 when it is ready or passed and 1 otherwise."""
    checks.write_result(output, result)
    click.echo(json.dumps(result, indent=2))
    sys.exit(0 if result["status"] in ("ready_for_build", "passed") else 1)


def guarded(action: Any) -> None:
    """Run `action`, turning expected failures into `ERROR: ...` on stderr and exit code 2."""
    try:
        action()
    except ERRORS as exc:
        click.echo(f"ERROR: {exc}", err=True)
        sys.exit(2)


@checks_group.command("preflight")
@click.option("--root", type=ROOT, required=True)
@click.option("--runner", type=FILE, required=True, help="Runner config JSON.")
@click.option("--baseline-java", default=8, show_default=True, type=int)
@click.option("--target-java", default=25, show_default=True, type=int)
@click.option("--output", type=FILE, required=True)
def preflight_command(root: Path, runner: Path, baseline_java: int, target_java: int, output: Path) -> None:
    """Verify the approved launcher, JDK and workflow, and fingerprint the project."""
    guarded(lambda: finish(checks.preflight(root.resolve(), runner, baseline_java, target_java), output))


@checks_group.command("record")
@click.option("--root", type=ROOT, required=True)
@click.option("--preflight", "preflight_file", type=FILE, required=True)
@click.option("--runner", type=FILE, required=True)
@click.option("--baseline-java", default=8, show_default=True, type=int)
@click.option("--target-java", default=25, show_default=True, type=int)
@click.option("--ci-run", required=True)
@click.option("--build-log", required=True)
@click.option("--build-exit", type=int, required=True)
@click.option("--unit-log", required=True)
@click.option("--unit-exit", type=int, required=True)
@click.option("--dependencies-log", required=True)
@click.option("--dependencies-exit", type=int, required=True)
@click.option("--unit-dir", required=True)
@click.option("--integration-dir")
@click.option("--integration-log")
@click.option("--integration-exit", type=int)
@click.option("--output", type=FILE, required=True)
def record_command(root: Path, preflight_file: Path, output: Path, **options: Any) -> None:
    """Record build and JUnit evidence from a CI run."""
    args = checks.RecordArgs(preflight=preflight_file, **options)
    guarded(lambda: finish(checks.record(root.resolve(), args), output))


@checks_group.command("compare")
@click.option("--root", type=ROOT, required=True)
@click.option("--baseline", type=FILE, required=True)
@click.option("--target", type=FILE, required=True)
@click.option("--output", type=FILE, required=True)
def compare_command(root: Path, baseline: Path, target: Path, output: Path) -> None:
    """Compare a baseline and target result record for regressions."""
    guarded(lambda: finish(checks.compare(root.resolve(), baseline, target), output))


@cli.command("spring-enterprise-version")
@click.argument("artifact", required=False)
@click.argument("versions", nargs=-1)
@click.option("-c", "--central", is_flag=True, help="Also check Maven Central and flag enterprise-only versions.")
@click.option("-r", "--repo", default=spring.DEFAULT_REPO, show_default=True, help="Repository to query.")
@click.option("-g", "--gradle", metavar="FILE", help="Report which pinned build.gradle versions can be bumped.")
@click.option("--public", is_flag=True, help="With --gradle, also query Maven Central and the Gradle Plugin Portal.")
@click.option("-p", "--prefix", default="", help="Only list versions starting with PREFIX, e.g. 3.5.")
@click.option("-m", "--major", metavar="N", help="Only list versions in major line N.")
@click.option(
    "-s", "--summary", "summarize", is_flag=True, help="Newest enterprise and public version per minor line."
)
@click.option("-l", "--latest", is_flag=True, help="Only the newest matching version (or line with -s).")
@click.option("-a", "--all", "include_all", is_flag=True, help="Include milestones, release candidates and snapshots.")
def spring_command(
    artifact: str | None,
    versions: tuple[str, ...],
    central: bool,
    repo: str,
    gradle: str | None,
    public: bool,
    include_all: bool,
    **listing: Any,
) -> None:
    """Check whether Spring artifact versions are in the enterprise Nexus proxy.

    ARTIFACT is groupId:artifactId[:version] or an alias: boot, boot-plugin, cloud, framework, security.
    With no version, list the versions the repository has. Exit: 0 found, 1 not found or bumps
    available, 2 usage error, 3 repository error. Credentials are read from ~/.netrc.
    """
    options = spring.Options(repo=repo, central=central, all=include_all, gradle=gradle, public=public)
    sys.exit(spring.run(options, artifact, versions, **listing))


@cli.command("osv-scan")
@click.option("--source", type=ROOT, help="Scan a directory containing a Gradle lockfile or SBOM.")
@click.option("--image", help="Scan an already-built local Docker image.")
@click.option("--update-db", is_flag=True, help="Download the latest Maven advisory database first.")
def osv_scan_command(source: Path | None, image: str | None, update_db: bool) -> None:
    """Run the offline, Dockerized OSV scanner (see java_renew/docker-osv-scanner.sh)."""
    args = [
        *(["--update-db"] if update_db else []),
        *(["--source", str(source)] if source else []),
        *(["--image", image] if image else []),
    ]
    done = subprocess.run(["bash", str(OSV_SCRIPT), *args], capture_output=True, text=True, check=False)  # ruff: ignore[subprocess-without-shell-equals-true, start-process-with-partial-path] -- fixed bash and bundled script
    click.echo(done.stdout, nl=False)
    click.echo(done.stderr, nl=False, err=True)
    sys.exit(done.returncode)
