"""Task catalog check (ADR 0023): `tasks.yaml`, `readiness-checks.yaml` and every task id reference.

`check_tasks` returns `<file>: ...` problem strings and never raises. Without `tasks.yaml` only the
readiness catalog model is checked.
"""

import re
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ValidationError

from .checks import check_bindings
from .lineage_check import (
    check_capabilities,
    check_catalog,
    check_lineage,
    decision_items,
    find_cycles,
    task_id_problem,
    when_requires,
)
from .models import TASK_RESULTS, CurrentState, TargetState, TlaInfo
from .models.catalogs import (
    AppliesWhen,
    CatalogMeta,
    ConditionalRequire,
    PreviousEnvironmentRequire,
    ReadinessCheck,
    Task,
    TransformationsRequire,
)


def _load(path: Path) -> tuple[dict, list[str]]:
    """`path`'s document with its `meta` checked; `{}` when it is unreadable or not a mapping."""
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        return {}, [f"{path.name}: cannot read: {type(e).__name__}"]
    if not isinstance(doc, dict):
        return {}, [f"{path.name}: not a mapping"]
    _, err = validate(CatalogMeta, doc.get("meta"))
    return doc, [f"{path.name}: meta: {err}"] if err else []


def validate[M: BaseModel](model: type[M], value: Any) -> tuple[M | None, str | None]:
    """The validated model, or one problem string joining every validation error."""
    try:
        return model.model_validate(value), None
    except ValidationError as e:
        return None, "; ".join(f"{'.'.join(map(str, x['loc'])) or 'value'}: {x['msg']}" for x in e.errors())


def _duration_problems(file: str, entries: dict) -> list[str]:
    """Every mapping entry's `duration_days` is a positive multiple of 0.5 (absent reads as null)."""
    problems = []
    for key, entry in entries.items():
        if not isinstance(entry, dict):
            continue  # reported by the entry's own check
        v = entry.get("duration_days")
        # `v * 2 % 1` is nan for inf, and does not overflow on a huge int
        if isinstance(v, bool) or not isinstance(v, int | float) or not (v > 0 and v * 2 % 1 == 0):
            problems.append(f"{file}: {key}.duration_days: must be a positive multiple of 0.5, not {v!r}")
    return problems


def _responsible_problems(decisions: dict) -> list[str]:
    """A decision type's optional `responsible` is a non-empty string. The `Task` model checks a task's."""
    return [
        f"decisions.yaml: {did}.responsible: must be a role name, not {d['responsible']!r}"
        for did, d in decisions.items()
        if isinstance(d, dict) and "responsible" in d and not (isinstance(d["responsible"], str) and d["responsible"])
    ]


def _checks(reference: Path) -> tuple[list[ReadinessCheck], list[str]]:
    """The valid readiness checks, and the problems of the rest."""
    path = reference / "readiness-checks.yaml"
    if not path.exists():
        return [], []
    doc, problems = _load(path)
    raw = doc.get("checks")
    if not isinstance(raw, list):
        return [], [*problems, f"{path.name}: checks is absent or not a list"]
    valid = []
    for i, c in enumerate(raw):
        check, err = validate(ReadinessCheck, c)
        if check:
            valid.append(check)
        else:
            cid = c.get("id") if isinstance(c, dict) and isinstance(c.get("id"), str) else f"checks[{i}]"
            problems.append(f"{path.name}: {cid}: {err}")
    return valid, problems


def _tasks(reference: Path) -> tuple[dict[str, Any], dict[str, Task], dict[str, str] | None, list[str]]:
    """The raw `tasks` mapping, its valid tasks, the `groups` map (None when malformed), and the problems."""
    doc, problems = _load(reference / "tasks.yaml")
    groups = doc.get("groups")
    if not (isinstance(groups, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in groups.items())):
        groups = None
        problems.append("tasks.yaml: groups is absent or not a mapping of group id to title")
    raw = doc.get("tasks")
    if not isinstance(raw, dict):
        return {}, {}, groups, [*problems, "tasks.yaml: tasks is absent or not a mapping"]
    valid = {}
    for tid, t in raw.items():
        model, err = validate(Task, t)
        if model:
            valid[str(tid)] = model
        else:
            problems.append(f"tasks.yaml: {tid}: {err}")
    return raw, valid, groups, problems


def _group_problems(raw: dict[str, Any], tasks: dict[str, Task], groups: dict[str, str] | None) -> list[str]:
    """Every task's group is a `groups` id, and every group has a task. Skipped when `groups` is malformed.

    A malformed task still counts as in its group, so one bad entry is reported once.
    """
    if groups is None:
        return []
    used = {t["group"] for t in raw.values() if isinstance(t, dict) and isinstance(t.get("group"), str)}
    return [
        f"tasks.yaml: {tid}.group: unknown group {t.group!r}" for tid, t in tasks.items() if t.group not in groups
    ] + [f"tasks.yaml: groups.{g}: no task is in this group" for g in groups if g not in used]


def _transformations(reference: Path) -> list[tuple[str, Any]]:
    """(where, entry) for every capability transformation; malformed shapes are skipped."""
    try:
        doc = yaml.safe_load((reference / "capabilities.yaml").read_text(encoding="utf-8"))
    except OSError, yaml.YAMLError, UnicodeDecodeError:
        return []
    caps = doc.get("capabilities") if isinstance(doc, dict) else None
    out = []
    for cid, c in caps.items() if isinstance(caps, dict) else ():
        if not isinstance(c, dict):
            continue
        mechs = c.get("mechanisms")
        nodes = {"retire": c.get("retire")} | (
            {f"mechanisms.{m}": n for m, n in mechs.items()} if isinstance(mechs, dict) else {}
        )
        for where, node in nodes.items():
            ts = node.get("transformations") if isinstance(node, dict) else None
            out += [(f"{cid}.{where}", t) for t in ts] if isinstance(ts, list) else []
    return out


def _item_templates(decisions: dict[str, dict]) -> tuple[list[str], list[str]]:
    """Each `item_id` template with `{name}` as `*`, and wrong-prefix problems; malformed entries are skipped."""
    templates, problems = [], []
    for did, d in decisions.items():
        trigger = d.get("trigger")
        item_id = trigger.get("item_id") if isinstance(trigger, dict) else None
        if not isinstance(item_id, str):
            continue  # reported by the lineage check
        if not item_id.startswith(f"{did}."):
            problems.append(f"decisions.yaml: {did}.item_id: {item_id!r} must start with {did + '.'!r}")
        templates.append(re.sub(r"\{[^}]*\}", "*", item_id))
    return templates, problems


def _trigger_problems(tasks: dict[str, Task], templates: list[str]) -> list[str]:
    """A trigger's `applies_when.item` pattern matches some `item_id` template (a `*` on either side is a wildcard)."""
    problems = []
    for tid, t in tasks.items():
        if isinstance(t.trigger, AppliesWhen):
            pat = t.trigger.applies_when["item"]
            if not any(fnmatchcase(tpl, pat) or fnmatchcase(pat, tpl) for tpl in templates):
                problems.append(f"tasks.yaml: {tid}.trigger: item pattern {pat!r} matches no decision item_id")
    return problems


def _requires_trigger_problems(tasks: dict[str, Task], transformations: list[tuple[str, Any]]) -> list[str]:
    """An unconditional `requires` needs the target's trigger to be `always` or the same as the requiring task's.

    Two `capability_outcome` triggers are the same when the same capability outcomes name both tasks;
    without any capability transformations to compare, that edge is skipped. Plan time is the complete check.
    """
    named: dict[str, set[str]] = {}
    for where, t in transformations:
        if isinstance(t, str):
            named.setdefault(t, set()).add(where)
    problems = []
    for tid, t in tasks.items():
        for r in t.requires:
            if not isinstance(r, str) or r not in tasks or (b := tasks[r].trigger) == "always":
                continue
            if t.trigger == b and (b != "capability_outcome" or not named or named.get(tid) == named.get(r)):
                continue
            problems.append(f"tasks.yaml: {tid}.requires: {r}: trigger differs from {tid}'s; add a `when` condition")
    return problems


def _previous_environment_problems(tid: str, tasks: dict[str, Task], ids: set[str], decisions: dict) -> list[str]:
    """A `previous_environment` entry names tasks, and it and they have an environment scope.

    Its edges go one environment back, so they are left out of the cycle check, which ignores environments.
    """
    problems = []
    for r in tasks[tid].requires:
        if not isinstance(r, PreviousEnvironmentRequire):
            continue
        for required in r.previous_environment:
            if err := task_id_problem(required, ids, decisions):
                problems.append(f"tasks.yaml: {tid}.requires: {err}")
                continue
            problems.extend(
                f"tasks.yaml: {tid}.requires: previous_environment: {end} has no environment"
                for end in (tid, required)
                if end in decisions or (end in tasks and tasks[end].scope not in _ENVIRONMENT_SCOPES)
            )
    return problems


def check_reference(reference: Path) -> list[str]:
    """Every `rp-schema check` rule that reads the catalogs under `reference/`."""
    reference = Path(reference)
    decisions = (reference / "decisions.yaml").exists()
    problems = check_catalog(CurrentState, TlaInfo, TargetState, reference) if decisions else []
    if (reference / "capabilities.yaml").exists():
        problems += check_capabilities(reference)
    problems += check_tasks(reference)
    if decisions:
        problems += check_bindings(decision_items(reference))
    return problems + check_lineage(TargetState, CurrentState, TlaInfo, reference, TASK_RESULTS)


def check_tasks(reference: Path) -> list[str]:
    """Check the task and readiness catalogs, and every task id that `reference/` names."""
    reference = Path(reference)
    checks, problems = _checks(reference)
    decisions = decision_items(reference)
    decision_requires, more = _decision_requires(decisions)
    problems += more + _duration_problems("decisions.yaml", decisions) + _responsible_problems(decisions)
    templates, more = _item_templates(decisions)
    problems += more
    if not (reference / "tasks.yaml").exists():
        return problems
    raw, tasks, groups, more = _tasks(reference)
    problems += more + _group_problems(raw, tasks, groups) + _trigger_problems(tasks, templates)
    problems += _duration_problems("tasks.yaml", raw)
    ids = {k for k in raw if isinstance(k, str)}
    edges: dict[str, list[str]] = {}

    problems += [f"tasks.yaml: {t}: is also a decision type id" for t in sorted(ids & decisions.keys())]
    for tid, t in tasks.items():
        refs = [r if isinstance(r, str) else r.task for r in t.requires if isinstance(r, str | ConditionalRequire)]
        problems += _previous_environment_problems(tid, tasks, ids, decisions)
        selected = [s for r in t.requires if isinstance(r, TransformationsRequire) for s in r.select(tasks)]
        edges[tid] = refs + selected
        problems += [f"tasks.yaml: {tid}.requires: {e}" for r in refs if (e := task_id_problem(r, ids, decisions))]
    transformations = _transformations(reference)
    problems += _requires_trigger_problems(tasks, transformations)
    problems += _check_task_problems(checks, tasks, ids, decisions)
    named = {c.task for c in checks}
    problems += [
        f"tasks.yaml: {t}: no readiness check names this task" for t in sorted(tasks.keys() - named - decisions.keys())
    ]
    for where, t in transformations:
        if err := task_id_problem(t, ids, decisions):
            problems.append(f"capabilities.yaml: {where}.transformations: {err}")
    problems += [
        f"decisions.yaml: {did}.requires: {e}"
        for did, reqs in decision_requires.items()
        for r in reqs
        if (e := task_id_problem(r, ids, decisions))
    ]
    # a decision type has a node whatever a TLA's data says, so what it requires must too
    problems += [
        f"decisions.yaml: {did}.requires: {r}: not every TLA has this task; its trigger must be `always`"
        for did, reqs in decision_requires.items()
        for r in reqs
        if r in tasks and tasks[r].trigger != "always"
    ]
    for did, d in decisions.items():  # a colliding task id keeps its own edges; the collision is reported
        decided, listed = when_requires(d)
        derived = [r for r in decided + listed if r != did]  # a self-reference is not an edge
        edges.setdefault(did, list(dict.fromkeys(derived + decision_requires.get(did, []))))
    return problems + [f"tasks.yaml: requires cycle: {c}" for c in find_cycles(edges)]


_ENVIRONMENT_SCOPES = {"environment", "environment_repository"}


def _derivable(tid: str, task: Task) -> bool:
    """Whether `rp-schema extract` can derive the result of the task's `performer: extraction` checks."""
    if tid in TASK_RESULTS:
        return task.scope == "environment"
    return task.scope == "tla" and (task.executor.skill or "").startswith("investigation/")


def _check_task_problems(
    checks: list[ReadinessCheck], tasks: dict[str, Task], ids: set[str], decisions: dict
) -> list[str]:
    """A check's `task` is a catalog task id with the check's scope, and `extraction` can derive its result."""
    problems = []
    for c in checks:
        if err := task_id_problem(c.task, ids, decisions):
            problems.append(f"readiness-checks.yaml: {c.id}.task: {err}")
        elif c.task in tasks and tasks[c.task].scope != c.scope:
            problems.append(
                f"readiness-checks.yaml: {c.id}: scope {c.scope!r} differs from task {c.task!r} "
                f"scope {tasks[c.task].scope!r}"
            )
        if c.first_environment and c.scope not in _ENVIRONMENT_SCOPES:
            problems.append(f"readiness-checks.yaml: {c.id}: first_environment needs a scope with an environment")
        if c.discovery.performer == "extraction" and c.task in tasks and not _derivable(c.task, tasks[c.task]):
            problems.append(
                f"readiness-checks.yaml: {c.id}: extraction can't derive the result of task {c.task!r}; "
                "it needs an environment-scoped task result or a tla-scoped investigation skill"
            )
    return problems


def _decision_requires(decisions: dict[str, dict]) -> tuple[dict[str, list[str]], list[str]]:
    """Each decision type's optional `requires`, when it is a list of strings, and the problems of the rest."""
    valid, problems = {}, []
    for did, d in decisions.items():
        if "requires" not in d:
            continue
        reqs = d["requires"]
        if isinstance(reqs, list) and all(isinstance(r, str) for r in reqs):
            valid[did] = reqs
        else:
            problems.append(f"decisions.yaml: {did}.requires: must be a list of task id strings")
    return valid, problems
