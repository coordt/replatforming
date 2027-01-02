"""The planner (ADR 0023): `plan.yaml` from a TLA's data and the catalogs, merged into the committed plan.

`plan` is pure. `load_catalogs` and `load_tla` do the I/O and turn every missing or malformed input
into a `PlanError`; `load_plan` reads the committed plan, if any. `fingerprint` is shared with the target-state agent.
"""

import fnmatch
import hashlib
import json
import re
from functools import cache
from itertools import combinations, product
from typing import TYPE_CHECKING, Any, NamedTuple, get_args, get_origin

import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from jsonschema.exceptions import ValidationError as SchemaViolation
from pydantic import BaseModel, ValidationError

from .checks import Inputs, run_checks, split_item_id
from .lineage import extra, holder, strip, under, walk
from .lineage_check import when_requires
from .models import SCHEMA_VERSION, DecisionFile, PlanFile, Readiness, TargetState
from .models.catalogs import (
    DEFAULT_RESPONSIBLE,
    PreviousEnvironmentRequire,
    ReadinessCatalog,
    ReadinessCheck,
    TaskCatalog,
    TransformationsRequire,
)
from .models.decisions import replacements
from .models.plan import Node, NodeKey
from .models.readiness import CheckResult
from .models.target_state import keyed_by_environment
from .task_check import validate

if TYPE_CHECKING:
    from collections.abc import Collection
    from pathlib import Path

    from pydantic.fields import FieldInfo

LAYERS = {
    "infrastructure": {
        "infrastructure_repos",
        "isolation_zone_repo",
        "on_prem_access_required",
        "infrastructure",
        "data_storage",
        "networks",
        "workload_identity",
        "key_vault_secrets",
    },
    "application": {
        "application_repos",
        "app_config_keys",
        "retired_config",
        "capabilities",
        "integrations",
        "authorization",
        "runtime_profile",
        "deployment",
    },
    # What can't be known until an environment's infrastructure or app registration exists. `_slice` also puts
    # each token `audience`, each `deployed_endpoint` and each `from_deployment` network here, out of
    # `authorization`, `data_storage` and `networks`.
    "provisioned": {"flows"},
}
COMMON = {"target_platform", "environments", "environment_mapping", "regions"}  # in every slice
FIELDS = COMMON.union(*LAYERS.values())
UNSETTLED = {"", "unknown", "pending_decision", "pending_task_result"}
DONE = {"done", "not_needed"}
FINDINGS = "evidence/readiness/"

Key = tuple[str, str | None, str | None]  # (task id, environment, repository)


def finding_path(check: str, key: Key) -> str:
    """The evidence file for one check at the node's environment and repository."""
    return FINDINGS + "/".join(x for x in (check, *key[1:]) if x) + ".yaml"


class PlanError(Exception):
    """The plan can't be generated. The message names the input, edge or cycle."""


class Catalogs(NamedTuple):
    """What the planner reads from `reference/`."""

    tasks: TaskCatalog
    checks: list[ReadinessCheck]
    decision_types: dict[str, dict]  # raw decisions.yaml entries by decision type id
    capabilities: dict  # raw capabilities.yaml `capabilities`
    # the other reference files the catalog checks read, by file name
    reference: dict[str, dict] = {}  # ruff: ignore[mutable-class-default] - a default that is only read


class TlaData(NamedTuple):
    """What the planner reads from `data/<tla>/`."""

    target: TargetState
    readiness: Readiness
    decisions: dict[str, DecisionFile]  # by decision type id
    current: dict = {}  # ruff: ignore[mutable-class-default] - only read; {} until built


def in_first_of_several(env: str | None, envs: list[str] | None) -> bool:
    """Is `env` the first of several environments, where a check's `first_environment` result applies?"""
    return bool(envs) and len(envs) > 1 and env == envs[0]


def fingerprint(record: dict, exclude_task: str | None = None) -> str:
    """A record's fingerprint: the first 8 hex digits of the SHA-256 of its canonical JSON.

    With `exclude_task`, `record` is a `target_state` slice and the fields whose `x-origin` is
    `{task: <exclude_task>...}` are dropped first, so completing that task doesn't move the hash.
    """
    if exclude_task is not None:
        record = _cut(record, TargetState, "", _Cut(None, frozenset(), exclude_task))
    canonical = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()[:8]


class _Cut(NamedTuple):
    env: str | None  # list records whose `environments` leave it out are dropped
    others: frozenset[str]  # dict keys naming another environment or repository are dropped
    tid: str | None  # fields sourced from this task are dropped


_DROP = object()


def _cut(value: Any, tp: Any, path: str, cut: _Cut) -> Any:
    """`value` limited to the slice `cut`, without the fields sourced from `cut.tid`; `_DROP` when all gone.

    ponytail: a slice is cut by dict keys that name an environment or repository, and by a record's
    `environments` list; records tied to a repository only through `consumers` stay in every slice.
    `_slice` cuts `data_storage` itself.
    """
    if cut.tid is not None and _owned(path, cut.tid):
        return _DROP
    tp, disc = strip(tp)
    if isinstance(value, list):
        item_tp, disc = strip(get_args(tp)[0]) if get_origin(tp) is list else (Any, None)
        items = [
            _cut(x, item_tp, f"{path}[{f'{disc}={x[disc]}' if disc and isinstance(x, dict) else '*'}]", cut)
            for x in value
            if not (
                cut.env is not None
                and isinstance(x, dict)
                and isinstance(x.get("environments"), list)
                and cut.env not in x["environments"]
            )
        ]
        return [x for x in items if x is not _DROP]
    if not isinstance(value, dict):
        return value
    prefix = f"{path}." if path else ""
    if model := _model_for(tp, value):
        fields = {f.alias or n: f for n, f in model.model_fields.items()}
        parts = [
            (k, _pend_missing_env(k, v, f, cut.env), f.annotation if f else None, f"{prefix}{k}")
            for k, v in value.items()
            for f in [fields.get(k)]
        ]
    else:
        val_tp = get_args(tp)[1] if get_origin(tp) is dict else None
        parts = [(k, v, val_tp, f"{prefix}*") for k, v in value.items() if k not in cut.others]
    out = {k: _cut(v, t, p, cut) for k, v, t, p in parts}
    return {k: v for k, v in out.items() if v is not _DROP}


def _pend_missing_env(name: str, value: Any, field: "FieldInfo | None", env: str | None) -> Any:
    """An environment-keyed map with no `env` entry gets a pending one, so the slice for `env` is unsettled.

    An empty `workload_identity` is settled: no attribute needs an identity.
    """
    if env is None or field is None or not isinstance(value, dict) or not keyed_by_environment(field):
        return value
    if env in value or (name == "workload_identity" and not value):
        return value
    return value | {env: "pending_task_result"}


def _unsettled(value: Any) -> bool:
    if isinstance(value, dict):
        return any(_unsettled(v) for v in value.values())
    if isinstance(value, list):
        return any(_unsettled(v) for v in value)
    return value is None or (isinstance(value, str) and value in UNSETTLED)


@cache
def _owners() -> tuple[list[tuple[Any, str | None]], set[str | None]]:
    """Every `TargetState` row with the task its `x-origin` names, and the set of those tasks."""
    rows = [(r, _origin_task(r)) for r in walk(TargetState).rows]
    return rows, {t for _, t in rows}


def _origin_task(row: Any) -> str | None:
    h = holder(row)
    origin = extra(*h)["x-origin"] if h else None
    task = origin.get("task") if isinstance(origin, dict) else None
    return task.split(".")[0] if isinstance(task, str) else None


def _owned(path: str, tid: str) -> bool:
    """Is every field at or under `path` sourced from task `tid`?"""
    rows, tasks = _owners()
    if not path or tid not in tasks:
        return False
    owners = [t for row, t in rows if under(path, row)]
    return bool(owners) and all(t == tid for t in owners)


ENVELOPE = {"raised_by", "decided_by", "fingerprint", "added_by_hand"}  # DecisionItem's envelope block; keep in step
# The catalog clauses that need judgment over evidence (#220), keyed by item ID, else by decision type id, to the
# fields the judgment skill may override. On these suggestions only, `reason` is envelope (#219).
JUDGMENT = {
    "target_platform": {"target_platform"},
    "business_unit": {"business_unit_abbr"},
    "infrastructure_configurations.storage": {"needed", "rationale"},
    "infrastructure_configurations.apim": {"needed", "rationale"},
}


def judgment_fields(iid: str) -> set[str]:
    """The fields of item `iid` the judgment skill may override, empty for every other item."""
    return JUDGMENT.get(iid) or JUDGMENT.get(iid.partition(".")[0]) or set()


def suggestion_envelope(iid: str) -> set[str]:
    """A suggestion's envelope fields: `raised_by`, plus `reason` on a judgment item."""
    return {"raised_by", "reason"} if judgment_fields(iid) else {"raised_by"}


def check_inputs(
    decisions: dict[str, DecisionFile], catalogs: Catalogs, target: dict | None = None, current: dict | None = None
) -> Inputs:
    """What the catalog checks read besides their own Decision's items."""
    decided, raised = {}, {}
    for did, d in decisions.items():
        statuses = item_statuses(d)
        decided[did] = _decided(d, statuses)
        raised[did] = {i for i, s in statuses.items() if s != "obsolete"}
    return Inputs(target or {}, current or {}, decided, raised, catalogs.reference)


def _decided(d: DecisionFile, statuses: dict[str, str]) -> dict[str, dict]:
    return {
        i: d.answers[i].model_dump(mode="json", by_alias=True, exclude_none=True)
        for i, s in statuses.items()
        if s == "decided"
    }


def decision_status(
    did: str, d: DecisionFile, dtype: dict, given: Inputs | None = None, waits: list[str] | None = None
) -> tuple[str, dict[str, dict]]:
    """The Decision's status (`proposed`, `made`, `obsolete`) and its decided items' fields.

    This is the one definition of "passes" the phase gate uses. Raises PlanError, one line per failure,
    when a suggestion or a decided answer violates its decision type's catalog `schema` (JSON Schema 2020-12).
    A suggestion may leave fields absent. A failing catalog check (`checks.py`) makes the Decision `proposed`;
    `given` is what those checks read (`check_inputs`). `waits` is what an empty Decision still waits on
    (`unfilled`): while it has any, it is `proposed`.

    ponytail: a catalog check with no function yet does not block `made`; the gate reports it as `unimplemented`.
    """
    items = item_statuses(d)
    suggested = {i: s.model_dump(mode="json", by_alias=True, exclude_none=True) for i, s in d.suggestions.items()}
    decided = _decided(d, items)
    _validate_items(did, suggested, decided, dtype.get("schema"))
    statuses = set(items.values())
    if waits or {"open", "stale"} & statuses or run_checks(dtype, decided, given)[0]:
        return "proposed", decided
    return ("obsolete" if statuses == {"obsolete"} else "made"), decided


def placeholders(dtype: Any) -> list[str]:
    """The item ID template's placeholders other than `{tla}`, in order."""
    trigger = dtype.get("trigger") if isinstance(dtype, dict) else None
    template = trigger.get("item_id") if isinstance(trigger, dict) else None
    return [p for p in re.findall(r"\{([^}]*)\}", template) if p != "tla"] if isinstance(template, str) else []


def open_repositories(did: str, d: DecisionFile, dtype: dict, repos: set[str]) -> set[str]:
    """The repositories that are all an open or stale item of `did` holds back, empty when it holds back everything.

    Non-empty only when the Decision has answers and every open or stale item names one of `repos`.
    PlanError names each open or stale item ID that doesn't fit a template with a `{repository}`.
    """
    names = placeholders(dtype)
    if "repository" not in names:
        return set()
    named, problems = set(), []
    for iid, status in sorted(item_statuses(d).items()):
        if status not in ("open", "stale"):
            continue
        keys = split_item_id(iid.removeprefix(f"{did}."), names, repos)
        if not iid.startswith(f"{did}.") or len(keys) != len(names) or not all(keys):
            template = dtype["trigger"]["item_id"]
            problems.append(f"decisions/{did}.json: {iid}: item ID doesn't match {template}")
            continue
        named.add(keys[names.index("repository")])
    if problems:
        raise PlanError("\n".join(problems))
    return named if d.answers and named <= repos else set()


def _decision_requires(dtype: dict) -> tuple[list[str], list[str]]:
    """(required ids, ids only `data:` conditions name) of a decision type."""
    decided, listed = when_requires(dtype)
    reqs = rs if isinstance(rs := dtype.get("requires"), list) else []
    strict = list(dict.fromkeys(decided + [r for r in reqs if isinstance(r, str)]))
    return strict, [r for r in dict.fromkeys(listed) if r not in strict]


def _all_done(result: Any) -> bool:
    """Is this check result, or every one in this map by environment or repository, done?"""
    if isinstance(result, dict):
        return bool(result) and all(map(_all_done, result.values()))
    return isinstance(result, CheckResult) and result.status in DONE


def _investigations(catalog: TaskCatalog) -> list[str]:
    """The task ids of the investigations: agent tasks that only read (ADR 0023)."""
    return [tid for tid, t in catalog.tasks.items() if (t.executor.skill or "").startswith("investigation/")]


def unfilled(
    decisions: dict[str, DecisionFile], readiness: Readiness, catalogs: Catalogs, given: Inputs | None = None
) -> dict[str, list[str]]:
    """Each Decision with no items that isn't `made` yet, with the incomplete task and Decision ids it waits on.

    It is `made` only once every investigation and everything it requires is complete (ADR 0023).
    ponytail: a required task with an environment or repository scope is judged on its recorded results only;
    no decision type requires one.
    """

    def done(tid: str) -> bool:
        return all(_all_done(readiness.checks.get(c.id)) for c in catalogs.checks if c.task == tid)

    investigations = [t for t in _investigations(catalogs.tasks) if not done(t)]
    out: dict[str, list[str]] = {}
    seen: set[str] = set()

    def blocks(r: str) -> bool:
        """Is required id `r` incomplete? An obsolete Decision has no node, so it isn't."""
        if r not in catalogs.decision_types or r not in decisions:
            return r in catalogs.tasks.tasks and not done(r)
        visit(r)
        return decision_status(r, decisions[r], catalogs.decision_types[r], given, out.get(r))[0] == "proposed"

    def visit(did: str) -> None:
        d = decisions.get(did)
        if did in seen or d is None or d.suggestions or d.answers:
            return
        seen.add(did)
        strict, listed = _decision_requires(catalogs.decision_types[did])
        if waits := dict.fromkeys(investigations + [r for r in strict + listed if r != did and blocks(r)]):
            out[did] = list(waits)

    for did in catalogs.decision_types:
        visit(did)
    return out


def item_statuses(d: DecisionFile) -> dict[str, str]:
    """Each item's status: `open` (no answer), `decided`, `stale` (its suggestion moved) or `obsolete` (none left)."""
    out = {}
    for iid in d.suggestions.keys() | d.answers.keys():
        sugg, ans = d.suggestions.get(iid), d.answers.get(iid)
        if ans is None:
            out[iid] = "open"
        elif ans.added_by_hand:
            out[iid] = "decided"
        elif sugg is None:
            out[iid] = "obsolete"
        else:
            fields = sugg.model_dump(mode="json", by_alias=True, exclude_none=True, exclude=suggestion_envelope(iid))
            out[iid] = "decided" if ans.fingerprint == fingerprint(fields) else "stale"
    return out


def _only_missing(e: SchemaViolation) -> bool:
    """Whether adding fields alone could clear `e`: a `required`, or an `anyOf`/`oneOf` with such a branch."""
    if e.validator == "required":
        return True
    branches: dict[Any, list[SchemaViolation]] = {}
    for sub in e.context or ():
        branches.setdefault(sub.relative_schema_path[0], []).append(sub)
    return any(all(map(_only_missing, errors)) for errors in branches.values())


def validate_answers(did: str, answers: dict[str, dict], schema: Any) -> None:
    """Raise PlanError listing every answer field that violates the decision type's catalog `schema`."""
    _validate_items(did, {}, answers, schema)


def _foreign_fields(did: str, iid: str, item: dict) -> list[str]:
    """`capability_disposition` fields of another capability: the schema cannot see the item id, which names it."""
    if did != "capability_disposition":
        return []
    other = ("mechanism",) if iid == f"{did}.edge_routing" else ("routes", "not_covered")
    return [f"{field}: not a field of this capability" for field in other if field in item]


def _hand_fields(did: str, answer: dict) -> list[str]:
    """Only an integration added by hand says what it is, and it must give its `name` (#277)."""
    if did != "integrations":
        return []
    if answer.get("added_by_hand"):
        return [] if "name" in answer else ["name: required on an integration added by hand"]
    described = ("name", "direction", "counterparty", "protocol")
    return [f"{field}: only for an integration added by hand" for field in described if field in answer]


def _validate_items(did: str, suggested: dict[str, dict], decided: dict[str, dict], schema: Any) -> None:
    """Raise PlanError listing every item field that violates `schema`; a non-mapping schema checks nothing.

    Missing fields are violations in `decided` answers only.
    """
    if not isinstance(schema, dict):
        return
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as e:
        raise PlanError(f"decisions.yaml: {did}: schema: {e.message}") from None
    validator = Draft202012Validator(schema)  # format stays an annotation, as 2020-12 defaults
    lines = []
    items = [("suggestions: ", iid, suggested[iid]) for iid in sorted(suggested)]
    items += [("", iid, decided[iid]) for iid in sorted(decided)]
    for source, iid, fields in items:
        item = {
            k: v for k, v in fields.items() if k not in (ENVELOPE | suggestion_envelope(iid) if source else ENVELOPE)
        }
        lines += [f"decisions/{did}.json: {source}{iid}: {p}" for p in _foreign_fields(did, iid, item)]
        if not source:  # `fields`, not `item`: the check needs `added_by_hand`
            lines += [f"decisions/{did}.json: {iid}: {p}" for p in _hand_fields(did, fields)]
        for e in sorted(validator.iter_errors(item), key=lambda e: [str(p) for p in e.absolute_path]):
            if source and _only_missing(e):
                continue
            path = [str(p) for p in e.absolute_path]
            # ponytail: jsonschema yields one `required` error per missing field but only names it in the
            # message, so match on its repr; pinned by the exact-message tests if jsonschema rewords it.
            if e.validator == "required":  # name the missing field, not the object holding it
                path += [p for p in e.validator_value if p not in e.instance and e.message.startswith(repr(p))]
            lines.append(f"decisions/{did}.json: {source}{iid}: {'.'.join(path) or '$'}: {e.message}")
    if lines:
        raise PlanError("\n".join(lines))


def _scope_dims(scope: str) -> tuple[bool, bool]:
    """(has environment, has repository)."""
    return scope in {"environment", "environment_repository"}, scope in {"repository", "environment_repository"}


def _fields(key: tuple) -> dict[str, Any]:
    """A node key's fields, leaving out absent dimensions (an `Opt` field rejects an explicit null)."""
    return {k: v for k, v in zip(("task_id", "environment", "repository", "n"), key, strict=False) if v is not None}


def _name(key: tuple) -> str:
    return str(NodeKey.model_validate(_fields(key)))


class _Planner:
    def __init__(self, data: TlaData, catalogs: Catalogs) -> None:
        self.tasks = catalogs.tasks.tasks
        self.dtypes = catalogs.decision_types
        self.capabilities = catalogs.capabilities
        self.target = data.target
        self.dump = data.target.model_dump(mode="json", by_alias=True, exclude_none=True)
        self._slices: dict[tuple, dict] = {}  # `_slice` results for `self.dump`; read them, never change them
        self.readiness = data.readiness.checks
        self.sources = data.readiness.meta.sources or {}
        self.checks: dict[str, list[ReadinessCheck]] = {}
        for c in catalogs.checks:
            self.checks.setdefault(c.task, []).append(c)
        missing = sorted(self.dtypes.keys() - data.decisions.keys())
        if missing:
            raise PlanError(f"no Decision for decision type(s) {', '.join(missing)}")
        self.inputs = check_inputs(data.decisions, catalogs, self.dump, data.current)
        self.unfilled = unfilled(data.decisions, data.readiness, catalogs, self.inputs)
        self.decisions = {
            did: decision_status(did, data.decisions[did], dt, self.inputs, self.unfilled.get(did))
            for did, dt in self.dtypes.items()
        }
        envs = data.target.environments
        self.envs: list[str] | None = envs if isinstance(envs, list) else None
        repos = data.target.application_repos
        self.repo_names = set(repos)
        self.migrating = [r for r, v in repos.items() if v.will_migrate is True]
        self.repos_pending = any(not isinstance(v.will_migrate, bool) for v in repos.values())
        self.feeds = {layer: self._feeding(fields | COMMON) for layer, fields in LAYERS.items()}
        # Decision -> the repositories whose application slices are all it leaves unsettled. A failing catalog
        # check isn't any one repository's, so it holds back everything.
        self.only = {
            did: named
            for did, (status, items) in self.decisions.items()
            if status == "proposed"
            and (named := open_repositories(did, data.decisions[did], self.dtypes[did], self.repo_names))
            and not run_checks(self.dtypes[did], items, self.inputs)[0]
        }
        self.nodes: dict[Key, set[tuple[Key, str, str | None]]] = {}
        self.waiting: set[Key] = set()

    # --- existence ---

    def scope(self, tid: str) -> str:
        if tid in self.tasks:
            return self.tasks[tid].scope
        if tid in self.dtypes:
            return "tla"
        raise PlanError(f"unknown task id {tid!r}")

    def trigger(self, tid: str, repo: str | None) -> bool | None:
        """Does the task have a node (for `repo`)? None when its trigger can't be evaluated yet."""
        if tid in self.dtypes:
            return self.decisions[tid][0] != "obsolete"
        trig = self.tasks[tid].trigger
        if trig == "always":
            return True
        if trig == "capability_outcome":
            return self._outcome(tid, repo)
        return self._applies(trig.applies_when)

    def _applies(self, cond: dict[str, Any]) -> bool | None:
        did = cond["item"].split(".")[0]
        if did not in self.decisions:
            raise PlanError(f"applies_when names unknown decision type {did!r}")
        status, items = self.decisions[did]
        if status == "proposed":
            return None
        fields = {k: v for k, v in cond.items() if k != "item"}
        return any(
            fnmatch.fnmatchcase(iid, cond["item"]) and all(item.get(k) == v for k, v in fields.items())
            for iid, item in items.items()
        )

    def _outcome(self, tid: str, repo: str | None) -> bool | None:
        if self.decisions.get("capability_disposition", ("made",))[0] == "proposed":
            return None
        records = self.target.capabilities
        if not isinstance(records, list):
            return None
        for rec in records:
            if repo is not None and repo not in rec.repositories:
                continue
            cap = self.capabilities.get(rec.capability)
            cap = cap if isinstance(cap, dict) else {}
            mechs = m if isinstance(m := cap.get("mechanisms"), dict) else {}
            chosen = replacements(rec.capability, rec.mechanism, rec.routes)
            outcomes = {"retire": [cap.get("retire")], "replace": [mechs.get(m) for m in chosen]}.get(rec.status, [])
            for outcome in outcomes:
                ts = outcome.get("transformations") if isinstance(outcome, dict) else None
                if isinstance(ts, list) and tid in ts:
                    return True
        return False

    def absent(self, key: Key) -> str:
        """Status of a previous plan's node that the data no longer makes.

        `waiting_on_inputs` while its trigger can't be evaluated, else `withdrawn`
        (its trigger is false, its Decision obsolete, or its task gone).
        """
        tid, env, repo = key
        if tid not in self.tasks:
            return "withdrawn"
        if env is not None and self.envs is None:
            return "waiting_on_inputs"
        rec = self.target.application_repos.get(repo) if repo is not None else None
        if repo is not None and rec is not None and not isinstance(rec.will_migrate, bool):
            return "waiting_on_inputs"
        if (env is not None and env not in (self.envs or [])) or (repo is not None and repo not in self.migrating):
            return "withdrawn"
        return "waiting_on_inputs" if self.trigger(tid, repo) is None else "withdrawn"

    def expand(self) -> None:
        """Every node whose trigger holds, in catalog order, then environment and repository order."""
        for tid, t in self.tasks.items():
            has_env, has_repo = _scope_dims(t.scope)
            envs = self.envs if has_env else [None]
            if envs is None:
                continue
            for env, repo in product(envs, self.migrating if has_repo else [None]):
                if self.trigger(tid, repo) is True:
                    self.nodes[tid, env, repo] = set()
        for did, (status, _) in self.decisions.items():
            if status != "obsolete":
                self.nodes[did, None, None] = set()

    # --- edges ---

    def requires(self, tid: str) -> list[tuple[str, str | None, bool, bool]]:
        """(required task, edge condition, selected, previous): declared for a task, derived for a decision task.

        `selected` marks a task that may have no node, which gets no edge: one a selector stands for,
        or a decision type only `data:` conditions name.
        `previous` marks one whose nodes are required in the previous environment, for every repository.
        """
        if tid in self.tasks:
            out = []
            for r in self.tasks[tid].requires:
                if isinstance(r, TransformationsRequire):
                    out += [(s, None, True, False) for s in r.select(self.tasks)]
                elif isinstance(r, PreviousEnvironmentRequire):
                    out += [(s, None, True, True) for s in r.previous_environment]
                else:
                    out.append((r, None, False, False) if isinstance(r, str) else (r.task, r.when, False, False))
            return out
        strict, listed = _decision_requires(self.dtypes[tid])
        return [(r, None, r in listed, False) for r in strict + listed if r != tid]

    def _previous_environment(self, a: Key, b: str) -> list[str]:
        """The environment before a's node, as a list that is empty for the first one."""
        env, envs = a[1], self.envs
        if env is None or envs is None or not _scope_dims(self.scope(b))[0]:
            raise PlanError(f"{a[0]}: previous_environment needs an environment scope on it and on {b}")
        i = envs.index(env)
        return envs[i - 1 : i] if i else []

    def connect(self, a: Key, b: str, when: str | None, selected: bool, previous: bool = False) -> None:
        """Add a's edges to every node of `b` it needs; mark a waiting, or fail, where one is missing.

        A `selected` task whose trigger is false is left out instead of failing.
        With `previous`, the nodes are those of the environment before a's, for every migrating repository.
        """
        a_env, a_repo = _scope_dims(self.scope(a[0]))
        b_env, b_repo = _scope_dims(self.scope(b))
        envs = [a[1]] if a_env and b_env else (self.envs if b_env else [None])
        if previous:
            envs = self._previous_environment(a, b)
            a_repo = False  # the whole TLA's validation, not only this repository's
        repos = [a[2]] if a_repo and b_repo else (self.migrating if b_repo else [None])
        if envs is None or (envs and b_repo and not a_repo and self.repos_pending):
            self.waiting.add(a)
            return
        for env, repo in product(envs, repos):
            if when is not None:
                holds = self._condition(when, a[2], env)
                if holds is None:
                    self.waiting.add(a)
                if not holds:
                    continue
            trig = self.trigger(b, repo)
            if trig is None:
                self.waiting.add(a)
            elif not trig:
                if selected:
                    continue
                raise PlanError(f"{_name(a)} requires {_name((b, env, repo))}, whose trigger is false")
            else:
                self.nodes[a].add(((b, env, repo), "requires", when))

    def _condition(self, when: str, repo: str | None, env: str | None) -> bool | None:
        """Does the edge condition hold for `repo` in `env`? None while undecided.

        `consumes_*`: the repository consumes a secret (or App Config key) delivered there.
        `moves_data_store`: a data store migrates there, whichever repository uses it.
        """
        if when == "moves_data_store":
            return self._moves_data_store(env)
        records = {
            "consumes_secret": self.target.key_vault_secrets,
            "consumes_app_config_key": self.target.app_config_keys,
        }[when]
        if not isinstance(records, list):
            return None
        return any(
            (env is None or env in r.environments)
            and (repo is None or any(c.repository == repo for c in r.consumers or ()))
            for r in records
        )

    def _moves_data_store(self, env: str | None) -> bool | None:
        stores = self.target.data_storage
        if not isinstance(stores, list):
            return None
        found = {s.disposition for s in stores if env is None or _store_in(s.item, env, self.envs or [])}
        if "migrate" in found:
            return True
        return None if found - {"keep"} else False

    def _link_pending(self, tid: str, chain: str) -> bool:
        """Is it still open whether `tid` has a link in `chain` (a repository, or `infrastructure`)?"""
        has_env, has_repo = _scope_dims(self.tasks[tid].scope)
        if chain != "infrastructure":
            repos = [chain]
        elif has_repo and self.repos_pending:
            return True
        else:
            repos = self.migrating if has_repo else [None]
        triggers = [self.trigger(tid, repo) for repo in repos]
        if has_env and self.envs is None:  # no node yet, whatever a true trigger says
            return any(t is not False for t in triggers)
        return None in triggers

    def _wait_behind_pending_links(self, chain: str, keys: list[Key]) -> None:
        """Mark the links of `chain` that follow, in catalog order, a task that may still join it."""
        changes = "infrastructure" if chain == "infrastructure" else "application"
        pending = False
        for tid, t in self.tasks.items():
            if t.changes_repository != changes:
                continue
            if pending:
                self.waiting.update(k for k in keys if k[0] == tid)
            pending = pending or self._link_pending(tid, chain)

    def generated_edges(self) -> None:
        """`environments_in_order` and `same_repository` (transformation chain) edges."""
        envs = self.envs or []
        chains: dict[str, list[Key]] = {}
        for key in list(self.nodes):  # catalog order, then environment order
            t = self.tasks.get(key[0])
            if t is None:
                continue
            if t.environments_in_order and key[1] in envs and (i := envs.index(key[1])):
                prev = (key[0], envs[i - 1], key[2])
                if prev in self.nodes:
                    self.nodes[key].add((prev, "environments_in_order", None))
            if t.changes_repository:
                chain = "infrastructure" if t.changes_repository == "infrastructure" else key[2]
                if chain is None:
                    raise PlanError(f"{key[0]}: changes_repository application needs a repository scope")
                chains.setdefault(chain, []).append(key)
        for name, chain in chains.items():
            self._wait_behind_pending_links(name, chain)
            for prev, cur in combinations(chain, 2):  # every earlier link: a complete one satisfies only itself
                self.nodes[cur].add((prev, "same_repository", None))

    # --- status ---

    def status(self, key: Key, outdated: Collection[str] = ()) -> tuple[str, str | None]:
        """(status, ticket) by the first status rule that matches. A `done` of a check in `outdated` doesn't count."""
        if key[0] in self.dtypes:
            if self.decisions[key[0]][0] == "made":
                return "complete", None
            waiting = key in self.waiting or key[0] in self.unfilled
            return ("waiting_on_inputs" if waiting else "planned"), None
        results = [self._result(c, key) for c in self.checks.get(key[0], [])]
        statuses = [r.model_dump(mode="json")["status"] if r else "unknown" for r in results]
        statuses = [
            "unknown" if s in DONE and c.id in outdated else s
            for c, s in zip(self.checks.get(key[0], []), statuses, strict=True)
        ]
        ticket = next((r.ticket for r in results if r and r.ticket and r.status == "requested"), None)
        if all(s in DONE for s in statuses):
            return "complete", ticket
        if key in self.waiting or "unknown" in statuses or not self._settled(key):
            return "waiting_on_inputs", ticket
        return "planned", ticket

    def status_after(self, key: Key, chain: list[Node], prints: dict[str, str]) -> tuple[str, str | None]:
        """`status`, given the node's `chain` in the previous plan.

        For a follow-up, new or not yet complete, a `done` from before the inputs changed doesn't count.
        """
        status, ticket = self.status(key)
        base = None  # the complete node the follow-up redoes
        if chain and chain[-1].n and chain[-1].status != "complete":
            base = chain[-2]
        elif chain and chain[-1].status == "complete" and status != "complete":
            base = chain[-1]
        if base:
            return self.status(key, {c.id for c in self.outdated(key, prints, base)})
        return status, ticket

    def _result(self, check: ReadinessCheck, key: Key) -> CheckResult | None:
        value: Any = self.readiness.get(check.id)
        for dim in key[1:]:
            if dim is not None:
                value = value.get(dim) if isinstance(value, dict) else None
        return value if isinstance(value, CheckResult) else None

    def stale_checks(self, key: Key, prints: dict[str, str]) -> list[ReadinessCheck]:
        """The node's checks to look up again: those whose finding wasn't made against `prints`.

        A result the tool works out itself has no finding and is always current.
        """
        out = []
        for c in self.checks.get(key[0], []):
            derived = c.discovery.performer == "extraction" or bool(
                c.first_environment
                and in_first_of_several(key[1], self.envs)
                and finding_path(c.id, key) not in self.sources
            )
            result = self._result(c, key)
            if not derived and (result is None or (result.fingerprints or {}) != prints):
                out.append(c)
        return out

    def outdated(self, key: Key, prints: dict[str, str], base: Node | None) -> list[ReadinessCheck]:
        """`stale_checks`, if the inputs changed since `base`, the node's last complete one, took its fingerprints."""
        return self.stale_checks(key, prints) if base and base.fingerprints != prints else []

    # --- slices ---

    def slices(self, key: Key) -> dict[str, dict] | None:
        """The slices the node reads, by slice name, without its own task's fields. None while unknown."""
        tid, env, repo = key
        out = {}
        owner = tid if tid in _owners()[1] else None  # any other task drops no field, so they share a slice
        for layer in self.tasks[tid].reads if tid in self.tasks else []:
            app = layer == "application"
            if (env is None and self.envs is None) or (app and repo is None and self.repos_pending):
                return None
            repos = ([repo] if repo else self.migrating) if app else [None]
            for e, r in product([env] if env else self.envs or [], repos):
                if (cut := (layer, e, r, owner)) not in self._slices:
                    self._slices[cut] = _slice(self.dump, layer, e, r, tid)
                out[".".join(x for x in (layer, e, r) if x)] = self._slices[cut]
        return out

    def fingerprints(self, key: Key, recorded: dict[str, str]) -> dict[str, str]:
        """The node's current fingerprints; `recorded` while its slices can't be listed, so nothing mismatches."""
        slices = self.slices(key)
        return recorded if slices is None else {name: fingerprint(s) for name, s in sorted(slices.items())}

    def _settled(self, key: Key) -> bool:
        """Is every slice the node reads settled for it?"""
        slices = self.slices(key)
        if slices is None:
            return False
        for name, s in slices.items():
            layer, *cut = name.split(".")
            repo = cut[1] if len(cut) > 1 else None
            if _unsettled(s) or any(
                self.decisions[d][0] == "proposed" and (d not in self.only or repo in self.only[d])
                for d in self.feeds[layer]
            ):
                return False
        return True

    def _feeding(self, fields: set[str]) -> list[str]:
        """The decision types whose `feeds` name one of `fields`."""
        out = []
        for did, d in self.dtypes.items():
            feeds = f if isinstance(f := d.get("feeds"), list) else []
            named = {next((w for w in re.findall(r"[a-z_]+", str(s)) if w in FIELDS), None) for s in feeds}
            if fields & named:
                out.append(did)
        return out


def _store_in(item: str, env: str, envs: list[str]) -> bool:
    """Is a store in the target environment that ends its item ID? One that ends in none is in every environment."""
    suffix = item.rsplit(".", 1)[-1]
    return suffix == env or suffix not in envs


def _slice(dump: dict, layer: str, env: str, repo: str | None, tid: str | None) -> dict:
    """`layer` of a dumped target state, cut to `env` (and `repo`), without the fields sourced from `tid`."""
    envs = e if isinstance(e := dump.get("environments"), list) else []
    repos = set(dump.get("application_repos") or {})
    others = frozenset((set(envs) - {env}) | (repos - {repo} if repo else set()))
    fields = {f: dump[f] for f in sorted(LAYERS[layer] | COMMON) if f in dump}
    stores = dump.get("data_storage")
    if isinstance(stores, list):
        stores = [s for s in stores if _store_in(s["item"], env, envs)]
    if layer != "application" and stores is not None:
        fields["data_storage"] = stores
    if layer == "provisioned" and "authorization" in dump:
        fields["authorization"] = dump["authorization"]
    networks = dump.get("networks")
    if layer != "application" and isinstance(networks, dict) and isinstance(records := networks.get(env), list):
        from_result = layer == "provisioned"
        # The marker only picks the layer, so it is no part of either slice.
        cut = [
            {k: v for k, v in n.items() if k != "from_deployment"}
            for n in records
            if ("from_deployment" in n) is from_result
        ]
        if cut or not from_result:  # no `networks` at all, so a documented one leaves this slice as it was
            fields["networks"] = {env: cut}
    out = _cut(fields, TargetState, "", _Cut(env, others, tid))
    if layer == "provisioned":
        _keep_provisioned(out)
    else:
        _drop_provisioned(out, layer)
    return out


def _drop_provisioned(out: dict, layer: str) -> None:
    """Take `deployed_endpoint` out of the infrastructure layer, and `audience` out of the application one."""
    if layer == "application":
        for token in _tokens(out).values():
            if isinstance(token, dict):
                token.pop("audience", None)
    elif isinstance(stores := out.get("data_storage"), list):
        out["data_storage"] = [{k: v for k, v in s.items() if k != "deployed_endpoint"} for s in stores]


def _keep_provisioned(out: dict) -> None:
    """Narrow `data_storage` and `authorization` to the provisioned values, dropping each when it has none.

    A level still pending as a whole (`pending_decision`, say) is kept as it is, so the slice stays unsettled.
    """
    if (auth := _audiences(out.pop("authorization", None))) is not None:
        out["authorization"] = auth
    stores = out.pop("data_storage", None)
    if isinstance(stores, list):
        keys = ("name", "item", "deployed_endpoint")
        stores = [{k: s[k] for k in keys} for s in stores if "deployed_endpoint" in s] or None
    if stores is not None:
        out["data_storage"] = stores


def _audiences(auth: Any) -> Any:
    """`authorization` narrowed to each environment's token `audience`; None when there is none to have."""
    if not isinstance(auth, dict):
        return auth
    contract = auth.get("token_contract")
    if not isinstance(contract, dict):
        return None if contract is None else {"token_contract": contract}
    envs = {
        e: {"audience": t["audience"]} if isinstance(t, dict) else t
        for e, t in _tokens({"authorization": auth}).items()
        if not isinstance(t, dict) or "audience" in t
    }
    return {"token_contract": {"by_environment": envs}} if envs else None


def _tokens(sliced: dict) -> dict:
    """A slice's `authorization.token_contract.by_environment`, empty while any level of it is absent or pending."""
    value: Any = sliced
    for key in ("authorization", "token_contract", "by_environment"):
        value = value.get(key) if isinstance(value, dict) else None
    return value if isinstance(value, dict) else {}


def slices(target: TargetState) -> dict[str, dict]:
    """Every slice of `target` by name, for `meta.fingerprints`: `<layer>.<env>`, and `application.<env>.<repo>`.

    The application layer has a slice per repository decided `will_migrate` true. None while `environments` is pending.
    """
    if not isinstance(target.environments, list):
        return {}
    dump = target.model_dump(mode="json", by_alias=True, exclude_none=True)
    migrating = [r for r, v in target.application_repos.items() if v.will_migrate is True]
    out = {
        f"{layer}.{e}": _slice(dump, layer, e, None, None)
        for layer in ("infrastructure", "provisioned")
        for e in target.environments
    }
    for e, r in product(target.environments, migrating):
        out[f"application.{e}.{r}"] = _slice(dump, "application", e, r, None)
    return out


def _model_for(tp: Any, value: dict) -> type[BaseModel] | None:
    """The model `value` is an instance of: `tp` itself, or the union member whose fields hold every key."""
    if isinstance(tp, type) and issubclass(tp, BaseModel):
        return tp
    for m in get_args(tp):
        if isinstance(m, type) and issubclass(m, BaseModel):
            names = {f.alias or n for n, f in m.model_fields.items()}
            if value.keys() <= names:
                return m
    return None


def _sort_key(key: tuple) -> tuple:
    return key[0], key[1] or "", key[2] or "", *key[3:]


# A node being merged: status, ticket, fingerprints, and edges as (base key, n, kind, when),
# where n is None for "the latest follow-up of that base that isn't withdrawn".
Draft = dict[str, Any]


def _kept(old: Node, status: str, *, follow: bool = False) -> Draft:
    """An old node as it was, with `status`. Its edges stay pinned unless `follow`."""
    return {
        "status": status,
        "ticket": old.ticket,
        "fingerprints": old.fingerprints,
        "edges": [
            (e.node.key[:3], None if follow and e.kind != "follow_up" else e.node.n, e.kind, e.when)
            for e in old.requires
        ],
    }


def plan(data: TlaData, catalogs: Catalogs, previous: PlanFile | None = None) -> PlanFile:
    """Generate the plan and merge it into `previous` by node key, never deleting a node.

    Raises PlanError naming a false-trigger edge, a live node requiring a withdrawn one, or a cycle.
    """
    p = _Planner(data, catalogs)
    p.expand()
    for key in list(p.nodes):
        for b, when, selected, earlier in p.requires(key[0]):
            p.connect(key, b, when, selected, earlier)
    p.generated_edges()
    chains: dict[Key, list[Node]] = {}
    for old in sorted(previous.nodes if previous else [], key=lambda n: n.n):
        chains.setdefault((old.task_id, old.environment, old.repository), []).append(old)
    drafts: dict[tuple, Draft] = {}
    for key in p.nodes.keys() | chains.keys():
        chain = chains.get(key, [])
        last = chain[-1] if chain else None
        gone = None if key in p.nodes else p.absent(key)
        for old in chain[:-1]:  # predecessors stay frozen
            drafts[*key, old.n] = _kept(old, "withdrawn" if gone == "withdrawn" else "complete")
        if gone and last:  # not in p.nodes, so it came from `chains`
            drafts[*key, last.n] = _kept(last, gone, follow=gone != "withdrawn")
            continue
        prints = p.fingerprints(key, last.fingerprints if last else {})
        status, ticket = p.status_after(key, chain, prints)
        edges = [(b, None, kind, when) for b, kind, when in p.nodes[key]]
        fresh = {"status": status, "ticket": ticket, "fingerprints": prints, "edges": edges}
        if last is None:
            drafts[*key, 0] = fresh
            continue
        follow = [(key, last.n - 1, "follow_up", None)] if last.n else []
        if last.status != "complete":
            drafts[*key, last.n] = fresh | {"ticket": last.ticket or ticket, "edges": edges + follow}
        elif status == "complete":  # changed inputs are taken only once every check has been looked up for them
            taken = last.fingerprints if p.stale_checks(key, prints) else prints
            drafts[*key, last.n] = _kept(last, "complete") | {"edges": edges + follow, "fingerprints": taken}
        else:  # a check no longer passes
            drafts[*key, last.n] = _kept(last, "complete")
            drafts[*key, last.n + 1] = fresh | {
                "ticket": None if ticket == last.ticket else ticket,  # a follow-up gets its own ticket
                "edges": [*edges, (key, last.n, "follow_up", None)],
            }
    return _resolve(drafts)


def _resolve(drafts: dict[tuple, Draft]) -> PlanFile:
    """Point floating edges at the latest follow-up that isn't withdrawn, check them, and validate."""
    best: dict[Key, tuple[bool, int]] = {}
    top: dict[Key, int] = {}
    for k, d in drafts.items():
        rank = (d["status"] != "withdrawn", k[3])
        best[k[:3]] = max(best.get(k[:3], rank), rank)
        top[k[:3]] = max(top.get(k[:3], k[3]), k[3])
    nodes = []
    for k in sorted(drafts, key=_sort_key):
        d = drafts[k]
        targets = [((*b, best[b][1] if n is None else n), kind, w) for b, n, kind, w in d["edges"]]
        current = k[3] == top[k[:3]]  # predecessors' edges are history, never checked
        for target, _, _ in targets:
            if current and d["status"] != "withdrawn" and drafts[target]["status"] == "withdrawn":
                raise PlanError(f"{_name(k)} requires {_name(target)}, which is withdrawn")
        targets.sort(key=lambda e: (e[1], *_sort_key(e[0]), e[2] or ""))
        requires = [{"node": _fields(t), "kind": kind} | ({"when": w} if w else {}) for t, kind, w in targets]
        extra_fields = {"ticket": d["ticket"], "fingerprints": d["fingerprints"]}
        nodes.append(
            _fields(k) | {"status": d["status"], "requires": requires} | {f: v for f, v in extra_fields.items() if v}
        )
    try:
        return PlanFile.model_validate({"meta": {"schema_version": SCHEMA_VERSION}, "nodes": nodes})
    except ValidationError as e:
        raise PlanError("; ".join(str(x["msg"]).removeprefix("Value error, ") for x in e.errors())) from None


def tickets(data: TlaData, catalogs: Catalogs, p: PlanFile, *, every: bool = False) -> list[dict]:
    """A ticket spec per node, in plan order: by default only `planned` nodes with no `ticket`.

    `p` must be the fresh plan for `data`, so a spec's slice fingerprints equal its node's `fingerprints`
    (a `complete` node's are frozen, so under `every` they can differ from its current slices).
    """
    planner = _Planner(data, catalogs)
    urls = {n.key: n.ticket for n in p.nodes}
    out = []
    for n in p.nodes:
        if not every and (n.status != "planned" or n.ticket):
            continue
        slices = planner.slices(n.key[:3])
        task = catalogs.tasks.tasks.get(n.task_id)
        dtype = catalogs.decision_types.get(n.task_id)
        out.append(
            {"node": str(n)}
            | n.model_dump(mode="json", include={"task_id", "environment", "repository", "n"}, exclude_defaults=True)
            | {
                "status": n.status,
                "ticket": n.ticket,
                "requires": [
                    {"node": str(e.node), "kind": e.kind}
                    | ({"when": e.when} if e.when else {})
                    | {"ticket": urls[e.node.key]}
                    for e in n.requires
                ],
                "slices": None
                if slices is None
                else [{"name": k, "contents": s, "fingerprint": fingerprint(s)} for k, s in sorted(slices.items())],
                "executor": task.executor.model_dump(mode="json", exclude_none=True) if task else None,
                "responsible": task.responsible_role
                if task
                else dtype.get("responsible", DEFAULT_RESPONSIBLE)
                if dtype is not None
                else None,
            }
        )
    return out


def dump(p: BaseModel) -> str:
    """Canonical YAML for `plan.yaml` and `target_state.yaml`: model field order, defaults left out, same bytes."""
    doc = p.model_dump(mode="json", by_alias=True, exclude_defaults=True)
    return yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=1000)


def dump_json(d: DecisionFile) -> str:
    """Canonical JSON for a decision file: model field order, absent fields left out, 2-space indent."""
    doc = d.model_dump(mode="json", by_alias=True, exclude_none=True)
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


# --- loading ---


def read_yaml(path: Path, name: str) -> dict:
    """A YAML or JSON mapping; PlanError when it is missing, unreadable, or not a mapping."""
    if not path.is_file():
        raise PlanError(f"{name}: missing")
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError, ValueError) as e:  # ValueError: bad UTF-8, or a date like 2026-02-30
        raise PlanError(f"{name}: cannot read: {type(e).__name__}") from None
    if not isinstance(doc, dict):
        raise PlanError(f"{name}: not a mapping")
    return doc


def load_model[M: BaseModel](model: type[M], path: Path, name: str) -> M:
    """`path` read and validated as `model`; PlanError naming `name` when missing, unreadable or invalid."""
    value, err = validate(model, read_yaml(path, name))
    if value is None:
        raise PlanError(f"{name}: {err}")
    return value


def load_readiness(tla: Path) -> Readiness:
    """`readiness.yaml`, or one with no results when there is none yet."""
    path = tla / "readiness.yaml"
    if not path.exists():
        return Readiness(meta={"schema_version": SCHEMA_VERSION}, checks={})
    return load_model(Readiness, path, "readiness.yaml")


def load_plan(path: Path) -> PlanFile | None:
    """The committed plan to merge into, or None when there is none yet."""
    return load_model(PlanFile, path, "plan.yaml") if path.exists() else None


def load_catalogs(reference: Path) -> Catalogs:
    """The task, readiness, decision and capability catalogs. capabilities.yaml is optional."""
    tasks = load_model(TaskCatalog, reference / "tasks.yaml", "tasks.yaml")
    checks = load_model(ReadinessCatalog, reference / "readiness-checks.yaml", "readiness-checks.yaml").checks
    entries = read_yaml(reference / "decisions.yaml", "decisions.yaml").get("decisions")
    if not isinstance(entries, dict) or not all(
        isinstance(k, str) and isinstance(d, dict) for k, d in entries.items()
    ):
        raise PlanError("decisions.yaml: decisions is not a mapping from decision type id to a mapping")
    files = ("capabilities.yaml", "entra-tenants.yaml", "infrastructure-configurations.yaml", "networks.yaml")
    docs = {f: read_yaml(reference / f, f) for f in files if (reference / f).exists()}
    caps = docs.get("capabilities.yaml", {}).get("capabilities")
    return Catalogs(tasks, checks, entries, caps if isinstance(caps, dict) else {}, docs)


def load_tla(tla: Path, catalogs: Catalogs) -> TlaData:
    """`target_state.yaml`, `readiness.yaml`, one decision file per decision type and `current_state.yaml`, if any."""
    current = tla / "current_state.yaml"
    return TlaData(
        load_model(TargetState, tla / "target_state.yaml", "target_state.yaml"),
        load_readiness(tla),
        {
            did: load_model(DecisionFile, tla / "decisions" / f"{did}.json", f"decisions/{did}.json")
            for did in catalogs.decision_types
        },
        read_yaml(current, "current_state.yaml") if current.exists() else {},
    )
