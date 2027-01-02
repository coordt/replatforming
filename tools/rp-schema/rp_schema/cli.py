"""The `rp-schema` command line (ADR 0020).

`rp-schema check|migrate|generate|lineage|plan|target-state|readiness|tickets|ticket|tasks|decisions|schedule`.
Run through `uv run --project tools/rp-schema`.
"""

import json
from pathlib import Path

import click
from pydantic import ValidationError

from .decision_tool import make_server
from .docs import docs_problems
from .extract import ExtractError, extract, malformed_evidence
from .gate import cost_center_problems, gate
from .lineage_apply import plan_apply, repo_verify, write_and_verify
from .lineage_report import lineage_report, render_html
from .migrate.check import base_from_git
from .migrate.check import check as run_check
from .migrate.runner import MigrationError, migrate_dataset
from .models import (
    DOC_MODELS,
    SCHEMA_VERSION,
    CurrentState,
    DecisionFile,
    PlanFile,
    TargetState,
    TlaInfo,
    export_schema,
)
from .planner import (
    Catalogs,
    PlanError,
    TlaData,
    dump,
    load_catalogs,
    load_model,
    load_plan,
    load_tla,
    plan,
    tickets,
)
from .readiness import pending
from .refs_check import check_refs
from .schedule import schedule
from .schedule_edit import PLATFORMS
from .schedule_edit import load as load_schedule_catalogs
from .schedule_page import make_server as make_schedule_server
from .suggestions import ROUNDS
from .target_state_agent import outputs
from .task_check import check_reference
from .task_report import render_html as task_render_html
from .task_report import task_report

ROOT = click.Path(exists=True, file_okay=False, path_type=Path)
SCHEMA_FILE = Path("schemas") / "data-model.json"  # under the repo root


def repo_root() -> Path:
    """Return the nearest ancestor of the working directory holding `.git`, else the working directory."""
    here = Path.cwd()
    return next((p for p in (here, *here.parents) if (p / ".git").exists()), here)


def _tlas(data: Path) -> list[str]:
    """Every TLA under `data`, by name."""
    return sorted(p.name for p in data.iterdir() if p.is_dir()) if data.is_dir() else []


def _require_tlas(data: Path, names: tuple[str, ...]) -> None:
    """Fail on a name with no `data/<tla>` directory, so a typo never reports success."""
    for name in names:
        if not (data / name).is_dir():
            raise click.ClickException(f"{name}: no such TLA under {data}")


@click.group()
@click.version_option(package_name="rp_schema")
def cli() -> None:
    """Schema, migration and export tooling for replatforming data."""


@cli.command("migrate")
@click.option("--dataset", multiple=True, help="Dataset (TLA) name; repeatable; default all.")
@click.option("--root", type=ROOT, default=repo_root, help="Repo root holding data/ and migrations/.")
def migrate_cmd(dataset: tuple[str, ...], root: Path) -> None:
    """Migrate datasets to SCHEMA_VERSION."""
    data = root / "data"
    _require_tlas(data, dataset)
    names = list(dataset) or _tlas(data)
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
@click.option("--root", type=ROOT, default=repo_root, help="Repo root.")
def check_cmd(base: str, root: Path) -> None:
    """CI: drift, breaking change without bump, bump without hop, data, evidence, catalogs and cited paths."""
    try:
        problems = run_check(root, base=base_from_git(root, base))
    except MigrationError as e:
        problems = [str(e)]
    problems += check_reference(root / "reference")
    problems += check_refs(root)
    data = root / "data"
    for tla in _tlas(data):
        problems += [f"{tla}: {p}" for p in malformed_evidence(data / tla, root / "reference")]
    for p in problems:
        click.echo(p, err=True)
    if problems:
        raise click.exceptions.Exit(1)


@cli.command("generate")
@click.option("--root", type=ROOT, default=repo_root, help="Repo root.")
@click.option("--output", type=click.Path(path_type=Path), help="Default: <root>/schemas/data-model.json.")
def generate_cmd(root: Path, output: Path | None) -> None:
    """Write the data model JSON schema."""
    output = output or root / SCHEMA_FILE
    if output.suffix != ".json":
        raise click.BadParameter("must be a .json file", param_hint="--output")
    output.write_text(json.dumps(export_schema(), indent=2) + "\n", encoding="utf-8")
    click.echo(f"wrote {output}")


@cli.group("lineage", invoke_without_command=True)
@click.option("--root", type=ROOT, default=repo_root, help="Repo root.")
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


@cli.command("extract")
@click.argument("tla")
@click.argument("files", nargs=-1)
@click.option("--all", "every", is_flag=True, help="Ignore the ledger and rebuild every deterministic slice.")
@click.option("--root", type=ROOT, default=repo_root, help="Repo root holding data/ and reference/.")
def extract_cmd(tla: str, files: tuple[str, ...], every: bool, root: Path) -> None:
    """Extract the deterministic evidence files of data/<tla>; never commits (docs/flow-shared-context.md).

    With FILEs, extract only those. Without, extract the files that are new, changed or deleted.
    """
    if every and files:
        raise click.UsageError("--all and FILE cannot be combined")
    _require_tlas(root / "data", (tla,))
    try:
        written = extract(root / "data" / tla, root / "reference" / "capabilities.yaml", files, everything=every)
    except ExtractError as e:
        for line in e.problems:
            click.echo(f"{tla}: {line}", err=True)
        click.echo("nothing written", err=True)
        raise click.exceptions.Exit(1) from None
    for path in written:
        click.echo(f"wrote {path}")
    if not written:
        click.echo(f"{tla}: nothing to change")


@cli.command("plan")
@click.argument("tla", nargs=-1)
@click.option("--check", is_flag=True, help="Write nothing; fail on a stale or half-present plan.")
@click.option("--root", type=ROOT, default=repo_root, help="Repo root holding data/ and reference/.")
def plan_cmd(tla: tuple[str, ...], check: bool, root: Path) -> None:
    """Generate data/<tla>/plan.yaml for each TLA named, default all (ADR 0023)."""
    data = root / "data"
    names = list(tla) or _tlas(data)
    failed = False
    try:
        catalogs = load_catalogs(root / "reference")
    except PlanError as e:
        raise click.ClickException(str(e)) from None
    for name in names:
        out = data / name / "plan.yaml"
        # A TLA still in discovery has neither file yet: there is nothing to compare (ADR 0023).
        if check and (data / name).is_dir() and not out.exists() and not (data / name / "target_state.yaml").exists():
            continue
        try:
            text = dump(plan(load_tla(data / name, catalogs), catalogs, load_plan(out)))
        except PlanError as e:
            for line in str(e).splitlines():
                click.echo(f"{name}: {line}", err=True)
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


def _answers_moved(path: Path, text: str) -> bool:
    """Whether the decision file's answers on disk are no longer the ones `text` was built from."""
    if not path.exists():
        return False
    try:
        on_disk = load_model(DecisionFile, path, path.name)
    except PlanError:
        return True
    return on_disk.answers != DecisionFile.model_validate_json(text).answers


def _replace(path: Path, text: str) -> None:
    """Write `text` through a temporary file, so a crash never leaves `path` half written."""
    path.parent.mkdir(exist_ok=True)  # a new TLA has no decisions/
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


@cli.command("target-state")
@click.argument("tla")
@click.option("--check", is_flag=True, help="Write nothing; fail when the run would change any file.")
@click.option("--root", type=ROOT, default=repo_root, help="Repo root holding data/ and reference/.")
def target_state_cmd(tla: str, check: bool, root: Path) -> None:
    """Write data/<tla>/target_state.yaml and its decision files, then run the planner (docs/flow-discovery.md)."""
    try:
        catalogs = load_catalogs(root / "reference")
        files, oscillating = outputs(root / "reference", root / "data" / tla, catalogs)
    except PlanError as e:
        for line in str(e).splitlines():
            click.echo(f"{tla}: {line}", err=True)
        raise click.exceptions.Exit(1) from None
    changed = [p for p, text in files.items() if not p.is_file() or p.read_text(encoding="utf-8") != text]
    # shortcut: a save between this check and the replace is still lost; lock across processes if that happens.
    moved = [p for p in changed if not check and p.suffix == ".json" and _answers_moved(p, files[p])]
    if moved:
        for path in moved:
            click.echo(f"{tla}: {path.relative_to(root / 'data' / tla)}: answers changed on disk; run again", err=True)
        click.echo("nothing written", err=True)
        raise click.exceptions.Exit(1)
    for path in changed:
        name = path.relative_to(root / "data" / tla)
        if check:
            click.echo(f"{tla}: {name} is stale; run `rp-schema target-state {tla}`", err=True)
        else:
            _replace(path, files[path])
            click.echo(f"wrote {path}")
    if oscillating:
        click.echo(
            f"{tla}: suggestions still changing after {ROUNDS} rounds, "
            f"left pending_decision: {', '.join(oscillating)}",
            err=True,
        )
    if (check and changed) or oscillating:
        raise click.exceptions.Exit(1)


@cli.command("decisions")
@click.option("--port", type=int, default=8765, show_default=True, help="Local port; 0 picks a free one.")
@click.option("--root", type=ROOT, default=repo_root, help="Repo root holding data/ and reference/.")
def decisions_cmd(port: int, root: Path) -> None:
    """Serve the decision tool on 127.0.0.1: review items and write `answers` into data/<tla>/decisions/."""
    httpd = make_server(root, port)
    click.echo(f"Decision tool at http://127.0.0.1:{httpd.server_address[1]}/ (Ctrl-C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


@cli.command("schedule")
@click.option("--port", type=int, default=8766, show_default=True, help="Local port; 0 picks a free one.")
@click.option("--root", type=ROOT, default=repo_root, help="Repo root holding reference/.")
def schedule_cmd(port: int, root: Path) -> None:
    """Serve the catalogs as an editable Gantt chart on 127.0.0.1 (docs/flow-planning.md)."""
    try:
        catalogs = load_schedule_catalogs(root)
        for platform in PLATFORMS:
            schedule(catalogs, platform)
    except PlanError as e:
        raise click.ClickException(str(e)) from None
    httpd = make_schedule_server(root, port)
    click.echo(f"Schedule chart at http://127.0.0.1:{httpd.server_address[1]}/ (Ctrl-C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


@cli.command("gate")
@click.argument("tla", nargs=-1)
@click.option("--root", type=ROOT, default=repo_root, help="Repo root holding data/ and reference/.")
def gate_cmd(tla: tuple[str, ...], root: Path) -> None:
    """Report the phase gate (docs/data-phase-gate.md) for each TLA named, default all; exit 1 if any section fails."""
    data = root / "data"
    names = list(tla) or _tlas(data)
    try:
        catalogs = load_catalogs(root / "reference")
    except PlanError as e:
        raise click.ClickException(str(e)) from None
    failed = False
    for name in names:
        for section, lines in gate(root, name, catalogs):
            click.echo(f"{name}: {section}: {'FAIL' if lines else 'pass'}")
            for line in lines:
                click.echo(f"    {line}", err=True)
            failed |= bool(lines)
    if failed:
        raise click.exceptions.Exit(1)


@cli.command("readiness")
@click.argument("tla")
@click.option("--all", "every", is_flag=True, help="Also list checks that are already done or not needed.")
@click.option("--root", type=ROOT, default=repo_root, help="Repo root holding data/ and reference/.")
def readiness_cmd(tla: str, every: bool, root: Path) -> None:
    """Print the readiness checks of data/<tla> still to look up as JSON; write nothing (docs/data-readiness.md)."""
    try:
        catalogs = load_catalogs(root / "reference")
        tla_dir = root / "data" / tla
        committed = load_plan(tla_dir / "plan.yaml")
        entries, notes = pending(load_tla(tla_dir, catalogs), catalogs, committed, every=every)
    except PlanError as e:
        raise click.ClickException(f"{tla}: {e}") from None
    for note in notes + cost_center_problems(tla_dir):
        click.echo(f"{tla}: {note}", err=True)
    click.echo(json.dumps(entries, indent=2, ensure_ascii=False))


def _fresh_plan(root: Path, name: str) -> tuple[TlaData, Catalogs, PlanFile]:
    """The TLA's inputs and committed plan, failing as `plan --check` would when the plan is missing or stale."""
    out = root / "data" / name / "plan.yaml"
    try:
        catalogs = load_catalogs(root / "reference")
        data = load_tla(root / "data" / name, catalogs)
        committed = load_plan(out)
        fresh = committed is not None and out.read_text(encoding="utf-8") == dump(plan(data, catalogs, committed))
    except PlanError as e:
        raise click.ClickException(f"{name}: {e}") from None
    if not fresh:
        raise click.ClickException(f"{name}: plan.yaml is missing or stale; run `rp-schema plan {name}`")
    return data, catalogs, committed


@cli.command("tickets")
@click.argument("tla")
@click.option("--all", "every", is_flag=True, help="Every node, not only planned nodes with no ticket.")
@click.option("--root", type=ROOT, default=repo_root, help="Repo root holding data/ and reference/.")
def tickets_cmd(tla: str, every: bool, root: Path) -> None:
    """Print data/<tla>/plan.yaml's ticket specs as JSON; write nothing (ADR 0023)."""
    data, catalogs, committed = _fresh_plan(root, tla)
    click.echo(json.dumps(tickets(data, catalogs, committed, every=every), indent=2, ensure_ascii=False))


@cli.group("ticket")
def ticket_cmd() -> None:
    """Record ticket URLs in plan.yaml."""


@ticket_cmd.command("set")
@click.argument("tla")
@click.argument("node")
@click.argument("url")
@click.option("--root", type=ROOT, default=repo_root, help="Repo root holding data/.")
def ticket_set_cmd(tla: str, node: str, url: str, root: Path) -> None:
    """Set NODE's ticket (as `rp-schema tickets` names it) in data/<tla>/plan.yaml; never overwrite one."""
    if not url:  # the planner drops an empty ticket, which would leave plan.yaml stale
        raise click.ClickException(f"{tla}: {node}: the ticket URL is empty")
    out = root / "data" / tla / "plan.yaml"
    try:
        committed = load_plan(out)
    except PlanError as e:
        raise click.ClickException(f"{tla}: {e}") from None
    if committed is None:
        raise click.ClickException(f"{tla}: plan.yaml: missing")
    text = out.read_text(encoding="utf-8")
    if dump(committed) != text:  # re-dumping would change more than the ticket
        raise click.ClickException(f"{tla}: plan.yaml is not as the planner wrote it; run `rp-schema plan {tla}`")
    target = next((n for n in committed.nodes if str(n) == node), None)
    if target is None:
        raise click.ClickException(f"{tla}: no node {node}")
    if target.ticket == url:
        return
    if target.ticket:
        raise click.ClickException(f"{tla}: {node} already has ticket {target.ticket}")
    doc = committed.model_dump(mode="json", exclude_defaults=True)
    doc["nodes"][committed.nodes.index(target)]["ticket"] = url
    try:
        updated = PlanFile.model_validate(doc)
    except ValidationError as e:
        raise click.ClickException(f"{tla}: {node}: ticket: {e.errors()[0]['msg']}") from None
    out.write_text(dump(updated), encoding="utf-8")
    click.echo(f"{tla}: {node} ticket {url}")


@cli.command("docs")
@click.option("--check", is_flag=True, help="Write nothing; fail when a region is stale or the docs break a rule.")
@click.option("--root", type=ROOT, default=repo_root, help="Repo root holding docs/.")
def docs_cmd(check: bool, root: Path) -> None:
    """Rewrite the generated field regions in docs/*.md from the models (docs/specs/reference-docs-spec.md)."""
    problems = docs_problems(root / "docs", DOC_MODELS, write=not check)
    for p in problems:
        click.echo(p, err=True)
    if problems:
        raise click.exceptions.Exit(1)
    if not check:
        click.echo("docs are current")


@cli.command("tasks")
@click.option("--root", type=ROOT, default=repo_root, help="Repo root.")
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
    root = root or (ctx.parent.params["root"] if ctx.parent else repo_root())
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
