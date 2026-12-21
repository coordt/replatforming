"""`rp-schema readiness`: the readiness checks still to look up (docs/data-readiness.md, "Readiness findings").

The readiness check agent works through the `performer: agent` entries; a person answers the `human` ones.
"""

from typing import TYPE_CHECKING, Any

from .extract import FINDINGS
from .planner import DONE, Catalogs, TlaData, _Planner

if TYPE_CHECKING:
    from .models.catalogs import ReadinessCheck
    from .planner import Key


def _entry(planner: _Planner, check: ReadinessCheck, key: Key) -> dict[str, Any]:
    """One check at one scope: who looks where, its current status, and the finding file to write."""
    _, env, repo = key
    result = planner._result(check, key)
    entry = {
        "check": check.id,
        "environment": env,
        "repository": repo,
        "performer": check.discovery.performer,
        "question": check.question,
        "source": check.discovery.source,
        "lookup": check.discovery.lookup,
        "detail": check.detail,
        "status": result.model_dump(mode="json")["status"] if result else "unknown",
        "finding": FINDINGS + "/".join(x for x in (check.id, env, repo) if x) + ".yaml",
    }
    return {k: v for k, v in entry.items() if v is not None}


def pending(data: TlaData, catalogs: Catalogs, *, every: bool = False) -> tuple[list[dict[str, Any]], list[str]]:
    """The checks whose task has a node and that aren't complete (`every`: complete ones too), in catalog order.

    Also returns notes: what is left out because it is still undecided, and findings that answer no live check.
    """
    planner = _Planner(data, catalogs)
    planner.expand()
    entries = [_entry(planner, c, key) for key in planner.nodes for c in planner.checks.get(key[0], [])]
    notes = []
    if planner.envs is None:
        notes.append("environments are not decided yet, so environment checks can't be listed")
    if planner.repos_pending:
        notes.append("will_migrate is not decided for every repository, so their checks can't be listed")
    if undecided := [t for t in planner.tasks if planner.trigger(t, None) is None]:
        notes.append(f"decisions are still open, so these tasks' checks can't be listed: {', '.join(undecided)}")
    live = {e["finding"] for e in entries}
    notes += [
        f"{rel}: answers no check that has a node; check its environment and repository names"
        for rel in data.readiness.meta.sources or {}
        if rel.startswith(FINDINGS) and rel not in live
    ]
    return [e for e in entries if every or e["status"] not in DONE], notes
