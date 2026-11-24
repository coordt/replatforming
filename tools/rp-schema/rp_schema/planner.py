"""The planner's first pass (ADR 0023): a fresh `plan.yaml` from a TLA's data and the catalogs.

`plan` is pure. `load_catalogs` and `load_tla` do the I/O and turn every missing or malformed input
into a `PlanError`. Merging with an existing plan, `withdrawn` nodes and fingerprints are #117.
"""

import fnmatch
import hashlib
import json
import re
from itertools import pairwise, product
from typing import TYPE_CHECKING, Any, NamedTuple, get_args, get_origin

import yaml
from pydantic import BaseModel, ValidationError

from .lineage import extra, holder, strip, under, walk
from .models import SCHEMA_VERSION, DecisionFile, PlanFile, Readiness, TargetState
from .models.catalogs import ReadinessCatalog, ReadinessCheck, TaskCatalog
from .models.plan import NodeKey
from .models.readiness import CheckResult
from .task_check import validate

if TYPE_CHECKING:
    from pathlib import Path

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
        "flows",
        "authorization",
        "runtime_profile",
        "deployment",
    },
}
COMMON = {"target_platform", "environments", "environment_mapping", "regions"}  # in every slice
FIELDS = COMMON | LAYERS["infrastructure"] | LAYERS["application"]
UNSETTLED = {"", "unknown", "pending_decision", "pending_evidence"}
DONE = {"done", "not_needed"}

Key = tuple[str, str | None, str | None]  # (task id, environment, repository)


class PlanError(Exception):
    """The plan can't be generated. The message names the input, edge or cycle."""


class Catalogs(NamedTuple):
    """What the planner reads from `reference/`."""

    tasks: TaskCatalog
    checks: list[ReadinessCheck]
    decision_types: list[dict]  # raw decisions.yaml entries, each a mapping with a string id
    capabilities: dict  # raw capabilities.yaml `capabilities`


class TlaData(NamedTuple):
    """What the planner reads from `data/<tla>/`."""

    target: TargetState
    readiness: Readiness
    decisions: dict[str, DecisionFile]  # by decision type id


def fingerprint(record: dict) -> str:
    """A record's fingerprint: the first 8 hex digits of the SHA-256 of its canonical JSON."""
    canonical = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()[:8]


def decision_status(d: DecisionFile) -> tuple[str, dict[str, dict]]:
    """The Decision's status (`proposed`, `made`, `obsolete`) and its decided items' fields.

    ponytail: `made` here skips the catalog schema and prose `rules` the phase gate also runs.
    """
    statuses, decided = [], {}
    for iid in d.suggestions.keys() | d.decisions.keys():
        sugg, ans = d.suggestions.get(iid), d.decisions.get(iid)
        if ans is None:
            statuses.append("open")
            continue
        if ans.added_by_hand:
            status = "decided"
        elif sugg is None:
            status = "obsolete"
        else:
            fields = sugg.model_dump(mode="json", by_alias=True, exclude_none=True, exclude={"raised_by"})
            status = "decided" if ans.fingerprint == fingerprint(fields) else "stale"
        statuses.append(status)
        if status == "decided":
            decided[iid] = ans.model_dump(mode="json", by_alias=True, exclude_none=True)
    if {"open", "stale"} & set(statuses):
        return "proposed", decided
    return ("obsolete" if statuses and set(statuses) == {"obsolete"} else "made"), decided


def _scope_dims(scope: str) -> tuple[bool, bool]:
    """(has environment, has repository)."""
    return scope in {"environment", "environment_repository"}, scope in {"repository", "environment_repository"}


def _fields(key: Key) -> dict[str, Any]:
    """A node key's fields, leaving out absent dimensions (an `Opt` field rejects an explicit null)."""
    return {k: v for k, v in zip(("task_id", "environment", "repository"), key, strict=True) if v is not None}


def _name(key: Key) -> str:
    return str(NodeKey.model_validate(_fields(key)))


class _Planner:
    def __init__(self, data: TlaData, catalogs: Catalogs) -> None:
        self.tasks = catalogs.tasks.tasks
        self.dtypes = {d["id"]: d for d in catalogs.decision_types}
        self.capabilities = catalogs.capabilities
        self.target = data.target
        self.dump = data.target.model_dump(mode="json", by_alias=True, exclude_none=True)
        self.readiness = data.readiness.checks
        self.checks: dict[str, list[ReadinessCheck]] = {}
        for c in catalogs.checks:
            self.checks.setdefault(c.task, []).append(c)
        missing = sorted(self.dtypes.keys() - data.decisions.keys())
        if missing:
            raise PlanError(f"no Decision for decision type(s) {', '.join(missing)}")
        self.decisions = {did: decision_status(data.decisions[did]) for did in self.dtypes}
        envs = data.target.environments
        self.envs: list[str] | None = envs if isinstance(envs, list) else None
        repos = data.target.application_repos
        self.repo_names = set(repos)
        self.migrating = [r for r, v in repos.items() if v.will_migrate is True]
        self.repos_pending = any(not isinstance(v.will_migrate, bool) for v in repos.values())
        self.owners = [(r, self._origin_task(r)) for r in walk(TargetState).rows]
        self.feeds = {layer: self._feeding(fields | COMMON) for layer, fields in LAYERS.items()}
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
            outcome = {"retire": cap.get("retire"), "replace": mechs.get(rec.mechanism)}.get(rec.status)
            ts = outcome.get("transformations") if isinstance(outcome, dict) else None
            if isinstance(ts, list) and tid in ts:
                return True
        return False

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

    def requires(self, tid: str) -> list[tuple[str, str | None]]:
        """(required task, edge condition) pairs: declared for a task, derived for a decision task."""
        if tid in self.tasks:
            return [(r, None) if isinstance(r, str) else (r.task, r.when) for r in self.tasks[tid].requires]
        d = self.dtypes[tid]
        when = w if isinstance(trig := d.get("trigger"), dict) and isinstance(w := trig.get("when"), list) else []
        refs = [dec.get("item") for c in when if isinstance(c, dict) and isinstance(dec := c.get("decided"), dict)]
        derived = [r.split(".")[0] for r in refs if isinstance(r, str)]
        reqs = rs if isinstance(rs := d.get("requires"), list) else []
        declared = [r for r in reqs if isinstance(r, str)]
        return [(r, None) for r in dict.fromkeys(derived + declared) if r != tid]

    def connect(self, a: Key, b: str, when: str | None) -> None:
        """Add a's edges to every node of `b` it needs; mark a waiting, or fail, where one is missing."""
        a_env, a_repo = _scope_dims(self.scope(a[0]))
        b_env, b_repo = _scope_dims(self.scope(b))
        envs = [a[1]] if a_env and b_env else (self.envs if b_env else [None])
        repos = [a[2]] if a_repo and b_repo else (self.migrating if b_repo else [None])
        if envs is None or (b_repo and not a_repo and self.repos_pending):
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
                raise PlanError(f"{_name(a)} requires {_name((b, env, repo))}, whose trigger is false")
            else:
                self.nodes[a].add(((b, env, repo), "requires", when))

    def _condition(self, when: str, repo: str | None, env: str | None) -> bool | None:
        """Does `repo` consume a secret (or App Config key) delivered in `env`? None while undecided."""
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
        for chain in chains.values():
            for prev, cur in pairwise(chain):
                self.nodes[cur].add((prev, "same_repository", None))

    # --- status ---

    def status(self, key: Key) -> tuple[str, str | None]:
        """(status, ticket) by the first status rule that matches."""
        if key[0] in self.dtypes:
            if self.decisions[key[0]][0] == "made":
                return "complete", None
            return ("waiting_on_inputs" if key in self.waiting else "planned"), None
        results = [self._result(c, key) for c in self.checks.get(key[0], [])]
        statuses = [r.model_dump(mode="json")["status"] if r else "unknown" for r in results]
        ticket = next((r.ticket for r in results if r and r.ticket and r.status == "requested"), None)
        if all(s in DONE for s in statuses):
            return "complete", ticket
        if key in self.waiting or "unknown" in statuses or not self._settled(key):
            return "waiting_on_inputs", ticket
        return "planned", ticket

    def _result(self, check: ReadinessCheck, key: Key) -> CheckResult | None:
        value: Any = self.readiness.get(check.id)
        for dim in key[1:]:
            if dim is not None:
                value = value.get(dim) if isinstance(value, dict) else None
        return value if isinstance(value, CheckResult) else None

    # --- slices ---

    def _settled(self, key: Key) -> bool:
        """Is every slice the node reads settled for it?"""
        tid, env, repo = key
        for layer in self.tasks[tid].reads:
            app = layer == "application"
            if (env is None and self.envs is None) or (app and repo is None and self.repos_pending):
                return False
            repos = ([repo] if repo else self.migrating) if app else [None]
            for e, r in product([env] if env else self.envs or [], repos):
                if not self._slice_settled(layer, e, r, tid):
                    return False
        return True

    def _slice_settled(self, layer: str, env: str, repo: str | None, tid: str) -> bool:
        if any(self.decisions[d][0] == "proposed" for d in self.feeds[layer]):
            return False
        fields = TargetState.model_fields
        return all(
            self._clean(self.dump[f], fields[f].annotation, f, (env, repo, tid))
            for f in sorted(LAYERS[layer] | COMMON)
            if f in self.dump
        )

    def _clean(self, value: Any, tp: Any, path: str, cut: tuple[str, str | None, str]) -> bool:
        """No unsettled value in `value` for the slice `cut` = (environment, repository, task).

        ponytail: a slice is cut by dict keys that name an environment or repository, and by a record's
        `environments` list; records tied to a repository only through `consumers` stay in every slice.
        """
        env, repo, tid = cut
        if value is None or (isinstance(value, str) and value in UNSETTLED):
            return self._owned(path, tid)
        tp, disc = strip(tp)
        if isinstance(value, list):
            item_tp, disc = strip(get_args(tp)[0]) if get_origin(tp) is list else (Any, None)
            return all(
                self._clean(x, item_tp, f"{path}[{f'{disc}={x[disc]}' if disc and isinstance(x, dict) else '*'}]", cut)
                for x in value
                if not (
                    isinstance(x, dict) and isinstance(x.get("environments"), list) and env not in x["environments"]
                )
            )
        if not isinstance(value, dict):
            return True
        if model := _model_for(tp, value):
            fields = {f.alias or n: f.annotation for n, f in model.model_fields.items()}
            return all(self._clean(v, fields.get(k), f"{path}.{k}", cut) for k, v in value.items())
        val_tp = get_args(tp)[1] if get_origin(tp) is dict else None
        envs, repos = set(self.envs or []), self.repo_names if repo else set()
        return all(
            self._clean(v, val_tp, f"{path}.*", cut)
            for k, v in value.items()
            if not ((k in envs and k != env) or (k in repos and k != repo))
        )

    def _owned(self, path: str, tid: str) -> bool:
        """Is every field at or under `path` sourced from task `tid`?"""
        owners = [t for row, t in self.owners if under(path, row)]
        return bool(owners) and all(t == tid for t in owners)

    @staticmethod
    def _origin_task(row: Any) -> str | None:
        h = holder(row)
        origin = extra(*h)["x-origin"] if h else None
        task = origin.get("task") if isinstance(origin, dict) else None
        return task.split(".")[0] if isinstance(task, str) else None

    def _feeding(self, fields: set[str]) -> list[str]:
        """The decision types whose `sections` name one of `fields`."""
        out = []
        for did, d in self.dtypes.items():
            sections = s if isinstance(s := d.get("sections"), list) else []
            named = {next((w for w in re.findall(r"[a-z_]+", str(s)) if w in FIELDS), None) for s in sections}
            if fields & named:
                out.append(did)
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


def _sort_key(key: Key) -> tuple[str, str, str]:
    return key[0], key[1] or "", key[2] or ""


def plan(data: TlaData, catalogs: Catalogs) -> PlanFile:
    """Generate the plan from scratch. Raises PlanError naming a false-trigger edge or a cycle."""
    p = _Planner(data, catalogs)
    p.expand()
    for key in list(p.nodes):
        for b, when in p.requires(key[0]):
            p.connect(key, b, when)
    p.generated_edges()
    nodes = []
    for key in sorted(p.nodes, key=_sort_key):
        status, ticket = p.status(key)
        edges = sorted(p.nodes[key], key=lambda e: (e[1], *_sort_key(e[0]), e[2] or ""))
        requires = [{"node": _fields(b), "kind": kind} | ({"when": w} if w else {}) for b, kind, w in edges]
        nodes.append(_fields(key) | {"status": status, "requires": requires} | ({"ticket": ticket} if ticket else {}))
    try:
        return PlanFile.model_validate({"meta": {"schema_version": SCHEMA_VERSION}, "nodes": nodes})
    except ValidationError as e:
        raise PlanError("; ".join(str(x["msg"]).removeprefix("Value error, ") for x in e.errors())) from None


def dump(p: PlanFile) -> str:
    """Canonical YAML: model field order, defaults left out, so the same plan is the same bytes."""
    doc = p.model_dump(mode="json", exclude_defaults=True)
    return yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=1000)


# --- loading ---


def _read(path: Path, name: str) -> dict:
    """A YAML or JSON mapping; PlanError when it is missing, unreadable, or not a mapping."""
    if not path.is_file():
        raise PlanError(f"{name}: missing")
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError, UnicodeDecodeError) as e:
        raise PlanError(f"{name}: cannot read: {type(e).__name__}") from None
    if not isinstance(doc, dict):
        raise PlanError(f"{name}: not a mapping")
    return doc


def _load[M: BaseModel](model: type[M], path: Path, name: str) -> M:
    value, err = validate(model, _read(path, name))
    if value is None:
        raise PlanError(f"{name}: {err}")
    return value


def load_catalogs(reference: Path) -> Catalogs:
    """The task, readiness, decision and capability catalogs. capabilities.yaml is optional."""
    tasks = _load(TaskCatalog, reference / "tasks.yaml", "tasks.yaml")
    checks = _load(ReadinessCatalog, reference / "readiness-checks.yaml", "readiness-checks.yaml").checks
    entries = _read(reference / "decisions.yaml", "decisions.yaml").get("decisions")
    if not isinstance(entries, list) or not all(isinstance(d, dict) and isinstance(d.get("id"), str) for d in entries):
        raise PlanError("decisions.yaml: decisions is not a list of mappings with a string id")
    caps_path = reference / "capabilities.yaml"
    caps = _read(caps_path, "capabilities.yaml").get("capabilities") if caps_path.exists() else {}
    return Catalogs(tasks, checks, entries, caps if isinstance(caps, dict) else {})


def load_tla(tla: Path, catalogs: Catalogs) -> TlaData:
    """`target_state.yaml`, `readiness.yaml` and one decision file per decision type."""
    return TlaData(
        _load(TargetState, tla / "target_state.yaml", "target_state.yaml"),
        _load(Readiness, tla / "readiness.yaml", "readiness.yaml"),
        {
            d["id"]: _load(DecisionFile, tla / "decisions" / f"{d['id']}.json", f"decisions/{d['id']}.json")
            for d in catalogs.decision_types
        },
    )
