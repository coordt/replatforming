"""The phase gate (docs/data-phase-gate.md): `gate` evaluates a TLA and returns each section's failures.

Nothing is persisted: a layer's result is recomputed on every run, so it reopens when `reference/` or the data change.
`gate` never raises for bad TLA input; a missing or malformed file is a failure.
"""

from typing import TYPE_CHECKING, Any

import yaml

from .checks import run_checks
from .extract import YAML_BLOCK, ExtractError, _capability_report
from .planner import LAYERS, Catalogs, PlanError, TlaData, _Planner, item_statuses, load_tla, slices
from .target_state_agent import outputs

if TYPE_CHECKING:
    from pathlib import Path

Report = list[tuple[str, list[str]]]  # (section, failures); a section with none passes
OPEN_VALUES = {"", "unknown", "pending_decision"}  # pending_task_result only exists after migration work


def unsettled_paths(value: Any, path: str = "") -> list[str]:
    """Paths under `value` holding an empty, null, `unknown` or `pending_decision` value."""
    if isinstance(value, dict):
        return [p for k, v in value.items() for p in unsettled_paths(v, f"{path}.{k}" if path else str(k))]
    if isinstance(value, list):
        return [p for i, v in enumerate(value) for p in unsettled_paths(v, f"{path}[{i}]")]
    return [path or "$"] if value is None or (isinstance(value, str) and value in OPEN_VALUES) else []


def detail_problem(rule: Any, value: Any) -> bool:
    """Whether `value` breaks the catalog's allowed-values `rule`: a type word, a list of values, or `list of [..]`."""
    if isinstance(rule, list):
        return value not in rule
    if rule == "string":
        return not isinstance(value, str)
    if rule == "list of strings":
        return not (isinstance(value, list) and all(isinstance(v, str) for v in value))
    if isinstance(rule, str) and rule.startswith("list of [") and rule.endswith("]"):
        allowed = {s.strip() for s in rule[9:-1].split(",")}
        return not (isinstance(value, list) and all(v in allowed for v in value))
    return False  # an unrecognised rule restricts nothing


def readiness_problems(check: Any, result: Any, where: str) -> list[str]:
    """Why a check's result fails the Readiness stage: missing or malformed, `unknown`, or a disallowed `detail`."""
    if result is None:
        return [f"{check.id}{where}: no result, or one that is not a mapping"]
    out = []
    dumped = result.model_dump(mode="json", exclude_none=True)
    if dumped["status"] == "unknown":
        out.append(f"{check.id}{where}: status is unknown")
    spec, detail = check.detail or {}, dumped.get("detail", {})
    # ponytail: detail keys the catalog names are optional; an unnamed key or a disallowed value fails.
    out += [f"{check.id}{where}: detail.{k} is not allowed" for k in detail if k not in spec]
    out += [
        f"{check.id}{where}: detail.{k} breaks {spec[k]!r}"
        for k in detail
        if k in spec and detail_problem(spec[k], detail[k])
    ]
    return out


def evidence_problems(tla: Path, capabilities: list[str]) -> list[str]:
    """Problems with every `evidence/capability-*.md`: a missing or malformed block, or an `unknown` value."""
    out = []
    for path in sorted((tla / "evidence").glob("capability-*.md")):
        rel = f"evidence/{path.name}"
        try:
            text = path.read_text(encoding="utf-8")
            _capability_report(rel, text, capabilities)
            repos = yaml.safe_load(YAML_BLOCK.findall(text)[-1])["repositories"]
        except ExtractError as e:
            out += e.problems
            continue
        except OSError, UnicodeDecodeError:
            out.append(f"{rel}: cannot read")
            continue
        for name, entry in repos.items():
            out += [
                f"{rel}: {name}.{k} is unknown" for k in ("applicability", "activation") if entry.get(k) == "unknown"
            ]
    return out


def cost_center_problems(tla: Path) -> list[str]:
    """An `unknown` `tla_info.cost_center`, which no Decision or readiness check reports.

    A missing or malformed `tla_info.yaml` gives nothing here; loading it reports that.
    """
    try:
        info = yaml.safe_load((tla / "tla_info.yaml").read_text(encoding="utf-8"))
    except OSError, UnicodeDecodeError, yaml.YAMLError:
        return []
    if isinstance(info, dict) and info.get("cost_center") == "unknown":
        return ["tla_info.cost_center is unknown; add evidence that contains it and run extraction again"]
    return []


def _decisions(planner: _Planner, data: TlaData) -> dict[str, list[str]]:
    """Decisions stage: each non-obsolete Decision's failures by decision type id."""
    out: dict[str, list[str]] = {}
    for did, (status, items) in planner.decisions.items():
        if status == "obsolete":
            continue
        failures, unimplemented = run_checks(planner.dtypes[did], items, planner.dump)
        lines = [
            f"item {i} is {s}" for i, s in sorted(item_statuses(data.decisions[did]).items()) if s in {"open", "stale"}
        ]
        out[did] = [f"{did}: {line}" for line in lines + failures] + [
            f"{did}: check {c} is unimplemented" for c in unimplemented
        ]
        if waits := planner.unfilled.get(did):
            out[did].append(f"{did}: no items yet; waiting on {', '.join(waits)}")
        if status != "made" and not out[did]:
            out[did] = [f"{did}: {status}"]
    return out


def _readiness(planner: _Planner) -> list[tuple[str | None, str, str]]:
    """Readiness stage: (environment, layers the task reads, problem) for every check that applies."""
    out = []
    if planner.envs is None:
        out.append((None, "", "environments are not decided yet, so environment checks can't be listed"))
    for tid, env, repo in planner.nodes:
        task = planner.tasks.get(tid)
        where = "".join(f" [{x}]" for x in (env, repo) if x)
        for c in planner.checks.get(tid, []):
            result = planner._result(c, (tid, env, repo))
            out += [(env, ",".join(task.reads if task else []), p) for p in readiness_problems(c, result, where)]
    return out


def _stale(root: Path, name: str, catalogs: Catalogs) -> list[str]:
    """What `rp-schema target-state <tla> --check` reports: files a rerun would change, or fields still oscillating.

    ponytail: TLA-wide, so one stale file reopens every layer; per-slice attribution if that proves too coarse.
    """
    try:
        files, oscillating = outputs(root / "reference", root / "data" / name, catalogs)
    except PlanError as e:
        return [f"target-state: {line}" for line in str(e).splitlines()]
    out = [
        f"{p.name} would change; run `rp-schema target-state {name}`"
        for p, t in files.items()
        if not p.is_file() or p.read_text(encoding="utf-8") != t
    ]
    return out + ([f"still changing after the cascade cap: {', '.join(oscillating)}"] if oscillating else [])


def gate(root: Path, name: str, catalogs: Catalogs) -> Report:
    """Every gate section for TLA `name` under `root`: decisions, readiness, each layer per environment, discovery."""
    tla = root / "data" / name
    try:
        planner = _Planner(data := load_tla(tla, catalogs), catalogs)
    except PlanError as e:
        return [("input", str(e).splitlines())]
    planner.expand()
    dump = planner.dump
    decisions = _decisions(planner, data)
    proposed = "will_migrate" in decisions and planner.decisions["will_migrate"][0] != "made"
    ready = _readiness(planner)
    stale = _stale(root, name, catalogs)

    by_slice = {n: unsettled_paths(s) for n, s in (slices(data.target) or {}).items()}
    report: Report = [
        ("decisions", [line for lines in decisions.values() for line in lines]),
        ("readiness", [p for _, _, p in ready]),
    ]
    for env in planner.envs or []:
        for layer in LAYERS:
            lines = [line for did in planner.feeds[layer] for line in decisions.get(did, [])]
            lines += [p for e, layers, p in ready if e in (env, None) and layer in layers.split(",")]
            lines += [
                f"{n}: {p} is unsettled" for n, ps in by_slice.items() if n.split(".")[:2] == [layer, env] for p in ps
            ]
            lines += stale + (["will_migrate is proposed"] if proposed else [])
            report.append((f"{layer} {env}", lines))
    if planner.envs is None:
        report.append(("layers", ["environments are not decided yet"]))
    discovery = [f"decision {did} is not made" for did, lines in decisions.items() if lines]
    discovery += [f"target_state.{p} is unsettled" for p in unsettled_paths(dump)]
    discovery += [f"{s}: failing" for s, lines in report[2:] if lines]
    discovery += evidence_problems(tla, list(catalogs.capabilities))
    discovery += cost_center_problems(tla)
    return [*report, ("discovery complete", discovery)]
