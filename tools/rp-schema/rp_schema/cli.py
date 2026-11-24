"""`uv run --project tools/rp-schema rp-schema check|migrate|generate|lineage [apply]|tasks` (ADR 0020)."""

import json
from pathlib import Path

import click

from .lineage_apply import plan_apply, repo_verify, write_and_verify
from .lineage_check import check_capabilities, check_catalog, check_lineage
from .lineage_report import lineage_report, render_html
from .migrate.check import base_from_git
from .migrate.check import check as run_check
from .migrate.runner import MigrationError, migrate_dataset
from .models import SCHEMA_VERSION, TASK_RESULTS, CurrentState, TargetState, TlaInfo, export_schema
from .planner import PlanError, dump, load_catalogs, load_plan, load_tla, plan
from .task_check import check_tasks
from .task_report import render_html as task_render_html
from .task_report import task_report

ROOT = click.Path(exists=True, file_okay=False, path_type=Path)
SCHEMA_FILE = Path("schemas") / "data-model.json"  # under the repo root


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
    if (root / "reference" / "capabilities.yaml").exists():
        problems += check_capabilities(root / "reference")
    problems += check_tasks(root / "reference")
    problems += check_lineage(TargetState, CurrentState, TlaInfo, root / "reference", TASK_RESULTS)
    for p in problems:
        click.echo(p, err=True)
    if problems:
        raise click.exceptions.Exit(1)


@cli.command("generate")
@click.option("--root", type=ROOT, default=Path(), help="Repo root.")
@click.option("--output", type=click.Path(path_type=Path), help="Default: <root>/schemas/data-model.json.")
def generate_cmd(root: Path, output: Path | None) -> None:
    """Write the data model JSON schema."""
    output = output or root / SCHEMA_FILE
    if output.suffix != ".json":
        raise click.BadParameter("must be a .json file", param_hint="--output")
    output.write_text(json.dumps(export_schema(), indent=2) + "\n", encoding="utf-8")
    click.echo(f"wrote {output}")


@cli.group("lineage", invoke_without_command=True)
@click.option("--root", type=ROOT, default=Path(), help="Repo root.")
@click.option("--output", type=click.Path(path_type=Path), help="Default: <root>/build/lineage.html.")
@click.pass_context
def lineage_cmd(ctx: click.Context, root: Path, output: Path | None) -> None:
    """Write the Lineage map explorer, one self-contained HTML file."""
    if ctx.invoked_subcommand:
        return
    output = output or root / "build" / "lineage.html"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        render_html(lineage_report(TargetState, CurrentState, TlaInfo, root / "reference")), encoding="utf-8"
    )
    click.echo(f"wrote {output}")


@cli.command("plan")
@click.argument("tla", nargs=-1)
@click.option("--check", is_flag=True, help="Write nothing; fail when a committed plan.yaml is out of date.")
@click.option("--root", type=ROOT, default=Path(), help="Repo root holding data/ and reference/.")
def plan_cmd(tla: tuple[str, ...], check: bool, root: Path) -> None:
    """Generate data/<tla>/plan.yaml for each TLA named, default all (ADR 0023)."""
    data = root / "data"
    names = list(tla) or (sorted(p.name for p in data.iterdir() if p.is_dir()) if data.is_dir() else [])
    failed = False
    try:
        catalogs = load_catalogs(root / "reference")
    except PlanError as e:
        raise click.ClickException(str(e)) from None
    for name in names:
        out = data / name / "plan.yaml"
        try:
            text = dump(plan(load_tla(data / name, catalogs), catalogs, load_plan(out)))
        except PlanError as e:
            click.echo(f"{name}: {e}", err=True)
            failed = True
            continue
        if not check:
            out.write_text(text, encoding="utf-8")
            click.echo(f"wrote {out}")
        elif not out.is_file() or out.read_text(encoding="utf-8") != text:
            click.echo(f"{name}: plan.yaml is stale; run `rp-schema plan {name}`", err=True)
            failed = True
    if failed:
        raise click.exceptions.Exit(1)


@cli.command("tasks")
@click.option("--root", type=ROOT, default=Path(), help="Repo root.")
@click.option("--output", type=click.Path(path_type=Path), help="Default: <root>/build/tasks.html.")
def tasks_cmd(root: Path, output: Path | None) -> None:
    """Write the task catalog explorer: tasks, triggers and requires as one HTML graph."""
    report, problems = task_report(root / "reference")
    for p in problems:
        click.echo(p, err=True)
    if problems:
        click.echo("nothing written", err=True)
        raise click.exceptions.Exit(1)
    output = output or root / "build" / "tasks.html"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(task_render_html(report), encoding="utf-8")
    click.echo(f"wrote {output}")


@lineage_cmd.command("apply")
@click.argument("patch", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--root", type=ROOT, help="Repo root. Default: the `lineage --root`, else the current directory.")
@click.pass_context
def apply_cmd(ctx: click.Context, patch: Path, root: Path | None) -> None:
    """Apply Origin choices from a patch file to the TargetState model source, all or nothing."""
    root = root or (ctx.parent.params["root"] if ctx.parent else Path())
    try:
        data = json.loads(patch.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise click.BadParameter(f"not JSON: {e}", param_hint="PATCH") from e
    plan = plan_apply(data, TargetState)
    problems = plan.problems or write_and_verify(plan.edits, [root / SCHEMA_FILE], repo_verify(root))
    for p in problems:
        click.echo(p, err=True)
    if problems:
        click.echo("nothing written", err=True)
        raise click.exceptions.Exit(1)
    for o in plan.orphans:
        click.echo(o)
    click.echo(f"applied {patch.name} to {len(plan.edits)} file(s)")
