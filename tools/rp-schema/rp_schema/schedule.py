"""`rp-schema schedule`: the task and decision catalogs as a Gantt chart of one representative application.

`schedule` is pure and works on in-memory `Catalogs`. The planner's own expansion and edge rules run over an
application with one repository, DEV, UAT and PROD, and every task the platform allows. On top of them come
waits the chart needs and `plan.yaml` never holds (docs/flow-planning.md#the-schedule-chart).
"""

from fnmatch import fnmatchcase
from typing import TYPE_CHECKING

from .lineage_check import find_cycles
from .models.catalogs import AppliesWhen
from .planner import COMMON, LAYERS, Catalogs, PlanError, _name, _Planner
from .task_check import _duration_problems

if TYPE_CHECKING:
    from collections.abc import Callable

ENVIRONMENTS = ["DEV", "UAT", "PROD"]
REPOSITORY = "repo"
DEPLOYS_VALUES = ("infrastructure_deployed", "entra_onboarding")  # what puts `provisioned` values in place


def _other_platform(dtype: dict, platform: str) -> bool:
    """Is a decision type raised only for the other target platform?"""
    trigger = dtype.get("trigger")
    when = trigger.get("when") if isinstance(trigger, dict) else None
    decided = [c.get("decided") for c in when if isinstance(c, dict)] if isinstance(when, list) else []
    return any(
        isinstance(d, dict)
        and d.get("field") == "target_platform"
        and isinstance(equals := d.get("equals"), str)
        and equals != platform
        for d in decided
    )


class _Representative(_Planner):
    """The planner over the representative application instead of a TLA's data."""

    def __init__(self, catalogs: Catalogs, platform: str) -> None:  # no TLA data, so not super().__init__
        self.tasks = catalogs.tasks.tasks
        self.dtypes = catalogs.decision_types
        self.envs = ENVIRONMENTS
        self.migrating = [REPOSITORY]
        self.repos_pending = False
        self.nodes = {}
        self.waiting = set()
        self.decisions = {d: ("made", {}) for d, t in self.dtypes.items() if not _other_platform(t, platform)}
        self.included = set(self.decisions)
        for tid, t in self.tasks.items():
            cond = t.trigger.applies_when if isinstance(t.trigger, AppliesWhen) else {}
            other = cond.get("target_platform", platform) != platform
            if not (other and fnmatchcase(cond["item"], "target_platform.*")):
                self.included.add(tid)

    def trigger(self, tid: str, repo: str | None) -> bool:
        return tid in self.included

    def _condition(self, when: str, repo: str | None, env: str | None) -> bool:
        return True  # the chart shows every conditional edge as holding

    def edges_to(
        self, key: tuple, task: str, when: str | None = None, *, selected: bool = False, previous: bool = False
    ) -> list:
        """The node keys of `task` that `key` waits for, by the planner's expansion rule."""
        kept, self.nodes[key] = self.nodes[key], set()
        self.connect(key, task, when, selected, previous)
        found, self.nodes[key] = self.nodes[key], kept
        return sorted((b for b, _, _ in found), key=lambda b: ENVIRONMENTS.index(b[1]) if b[1] else 0)

    def waits(self) -> dict[tuple, dict[tuple, list[str]]]:
        """Every node's prerequisites, each with the reasons for the wait."""
        self.expand()
        out: dict[tuple, dict[tuple, list[str]]] = {key: {} for key in self.nodes}

        def wait(a: tuple, b: tuple, reason: str) -> None:
            reasons = out[a].setdefault(b, [])
            if reason not in reasons:
                reasons.append(reason)

        for key in self.nodes:
            self._catalog_waits(key, wait)
        self.generated_edges()
        generated = {
            "environments_in_order": "the previous environment goes first",
            "same_repository": "transformation chain: one change to a repository at a time",
        }
        for key, edges in self.nodes.items():
            for b, kind, _ in sorted(edges, key=str):
                if kind in generated:
                    wait(key, b, generated[kind])
        for key in self.nodes:
            if key[0] in self.tasks:
                self._decision_waits(key, wait)
                self._deployed_value_waits(key, wait)
        return out

    def _catalog_waits(self, key: tuple, wait: "Callable[[tuple, tuple, str], None]") -> None:
        """The waits `requires` declares or derives, also kept as the node's edges."""
        tid = key[0]
        for b, when, selected, previous in self.requires(tid):
            reason = f"requires (when {when})" if when else "requires"
            if tid in self.dtypes:
                reason = "the decision requires it"
            elif previous:
                reason = "the previous environment is validated first"
            elif selected:
                reason = "requires every application transformation"
            for node in self.edges_to(key, b, when, selected=selected, previous=previous):
                wait(key, node, reason)
                self.nodes[key].add((node, "requires", when))

    def _decision_waits(self, key: tuple, wait: "Callable[[tuple, tuple, str], None]") -> None:
        """Chart only: a task waits for the decisions that feed what it reads, and for the one that triggers it."""
        task = self.tasks[key[0]]
        for layer in task.reads:
            for did in self._feeding(LAYERS[layer] | COMMON):
                if did in self.decisions:
                    wait(key, (did, None, None), f"reads {layer}, which this decision feeds")
        named = None
        if isinstance(task.trigger, AppliesWhen):
            named = task.trigger.applies_when["item"].split(".")[0]
        elif task.trigger == "capability_outcome":
            named = "capability_disposition"
        if named is not None:
            if named not in self.dtypes:
                raise PlanError(f"tasks.yaml: {key[0]}.trigger: unknown decision type {named!r}")
            if named in self.decisions:
                wait(key, (named, None, None), "this decision says whether the task is needed")

    def _deployed_value_waits(self, key: tuple, wait: "Callable[[tuple, tuple, str], None]") -> None:
        """Chart only: a task that reads `provisioned` waits for what deploys those values, in its environment."""
        if "provisioned" in self.tasks[key[0]].reads:
            for b in DEPLOYS_VALUES:
                if b in self.tasks and b != key[0]:
                    for node in self.edges_to(key, b, selected=True):
                        wait(key, node, "reads a deployed value")


def _durations(catalogs: Catalogs) -> dict[str, float]:
    """Each task's and decision type's `duration_days`; PlanError naming every bad one."""
    tasks = {tid: {"duration_days": t.duration_days} for tid, t in catalogs.tasks.tasks.items()}
    problems = _duration_problems("tasks.yaml", tasks) + _duration_problems("decisions.yaml", catalogs.decision_types)
    if problems:
        raise PlanError("\n".join(problems))
    return {k: v["duration_days"] for k, v in (tasks | catalogs.decision_types).items()}


def schedule(catalogs: Catalogs, platform: str) -> dict:
    """Start and end working days of every node, what each waits for and why, and the critical path.

    Raises PlanError on a catalog it can't schedule: a bad duration, an unknown id or group, or a cycle.
    """
    days = _durations(catalogs)
    groups = catalogs.tasks.groups
    unknown = [
        f"tasks.yaml: {tid}.group: unknown group {t.group!r}"
        for tid, t in catalogs.tasks.tasks.items()
        if t.group not in groups
    ]
    if unknown:
        raise PlanError("\n".join(unknown))
    waits = _Representative(catalogs, platform).waits()
    if cycles := find_cycles({_name(k): [_name(b) for b in v] for k, v in waits.items()}):
        raise PlanError("\n".join(f"wait cycle: {c}" for c in cycles))

    end: dict[tuple, float] = {}

    def finish(key: tuple) -> float:
        if key not in end:
            end[key] = max((finish(b) for b in waits[key]), default=0) + days[key[0]]
        return end[key]

    total = max(map(finish, waits), default=0)
    latest = dict.fromkeys(waits, total)  # the latest each node can end without moving the total
    for key in sorted(waits, key=end.__getitem__, reverse=True):  # every dependent before its prerequisites
        for b in waits[key]:
            latest[b] = min(latest[b], latest[key] - days[key[0]])

    bars = []
    for key, needs in waits.items():
        tid, env, repo = key
        task = catalogs.tasks.tasks.get(tid)
        who = "decision" if task is None else task.executor.human.role if task.executor.human else "agent skill"
        bars.append(
            {
                "id": _name(key),
                "task": tid,
                "environment": env,
                "repository": repo,
                "group": task.group if task else "decisions",
                "who": who,
                "duration": days[tid],
                "start": end[key] - days[tid],
                "end": end[key],
                "critical": end[key] == latest[key],
                "waits": [{"id": _name(b), "reasons": r} for b, r in needs.items()],
            }
        )
    bars.sort(key=lambda b: b["start"])  # stable: ties keep catalog, then environment order
    return {"platform": platform, "total": total, "groups": groups | {"decisions": "Decisions"}, "bars": bars}
