"""`uv run --project tools/rp-schema rp-schema check|migrate|generate` (ADR 0010)."""

import json
from pathlib import Path

import click

from .lineage_check import check_catalog, check_lineage
from .lineage_report import lineage_report, render_html
from .migrate.check import base_from_git
from .migrate.check import check as run_check
from .migrate.runner import MigrationError, migrate_dataset
from .models import SCHEMA_VERSION, CurrentState, TargetState, TlaInfo, export_schema

ROOT = click.Path(exists=True, file_okay=False, path_type=Path)


@click.group()
@click.version_option(package_name="rp_schema")
def cli() -> None:
    """Schema, migration and export tooling for replatforming data."""


@cli.command("migrate")
@click.option("--dataset", multiple=True, help="Dataset (TLA) name; repeatable; default all.")
@click.option("--root", type=ROOT, default=Path(), help="Repo root holding data/ and migrations/.")
def migrate_cmd(dataset: tuple[str, ...], root: Path) -> None:
    """Migrate datasets to SCHEMA_VERSION."""
    data = root / "data"
    names = list(dataset) or (sorted(p.name for p in data.iterdir() if p.is_dir()) if data.is_dir() else [])
    failed = False
    for name in names:
        try:
            written = migrate_dataset(data / name, root / "migrations", SCHEMA_VERSION)
            click.echo(f"{name}: {len(written)} file(s) migrated")
        except MigrationError as e:
            click.echo(f"{name}: FAILED, left unchanged: {e}", err=True)
            failed = True
    if failed:
        raise click.exceptions.Exit(1)


@cli.command("check")
@click.option("--base", default="origin/main", help="Git ref whose export is the baseline.")
@click.option("--root", type=ROOT, default=Path(), help="Repo root.")
def check_cmd(base: str, root: Path) -> None:
    """CI: drift, breaking change without bump, bump without hop, data."""
    try:
        problems = run_check(root, base=base_from_git(root, base))
    except MigrationError as e:
        problems = [str(e)]
    if (root / "reference" / "decisions.yaml").exists():
        problems += check_catalog(CurrentState, TlaInfo, root / "reference")
    problems += check_lineage(TargetState, CurrentState, TlaInfo, root / "reference")
    for p in problems:
        click.echo(p, err=True)
    if problems:
        raise click.exceptions.Exit(1)


@cli.command("generate")
@click.option("--root", type=ROOT, default=Path(), help="Repo root.")
@click.option("--output", type=click.Path(path_type=Path), help="Default: <root>/schemas/data-model.json.")
def generate_cmd(root: Path, output: Path | None) -> None:
    """Write the data model JSON schema."""
    output = output or root / "schemas" / "data-model.json"
    if output.suffix != ".json":
        raise click.BadParameter("must be a .json file", param_hint="--output")
    output.write_text(json.dumps(export_schema(), indent=2) + "\n", encoding="utf-8")
    click.echo(f"wrote {output}")


@cli.command("lineage")
@click.option("--root", type=ROOT, default=Path(), help="Repo root.")
@click.option("--output", type=click.Path(path_type=Path), help="Default: <root>/build/lineage.html.")
def lineage_cmd(root: Path, output: Path | None) -> None:
    """Write the Lineage map explorer, one self-contained HTML file."""
    output = output or root / "build" / "lineage.html"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_html(lineage_report(TargetState, root / "reference")), encoding="utf-8")
    click.echo(f"wrote {output}")
