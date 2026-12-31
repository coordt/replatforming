"""`rp-schema readiness`: the readiness checks still to look up (docs/data-readiness.md, "Readiness findings").

The readiness check agent works through the `performer: agent` entries; a person answers the `human` ones.
"""

from typing import TYPE_CHECKING, Any

from .planner import DONE, FINDINGS, Catalogs, TlaData, _Planner, finding_path

if TYPE_CHECKING:
    from .models import PlanFile
    from .models.catalogs import ReadinessCheck
    from .models.plan import Node
    from .planner import Key


def _entry(
    planner: _Planner, check: ReadinessCheck, key: Key, prints: dict[str, str], stale: set[str]
) -> dict[str, Any]:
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
        "inputs_changed": True if check.id in stale else None,
        "fingerprints": prints or None,
        "finding": finding_path(check.id, key),
    }
    return {k: v for k, v in entry.items() if v is not None}


def pending(
    data: TlaData, catalogs: Catalogs, committed: PlanFile | None = None, *, every: bool = False
) -> tuple[list[dict[str, Any]], list[str]]:
    """The checks to look up, in catalog order, for the tasks that have a node.

    Those that aren't complete, and those made before the inputs changed of a node `committed` has complete,
    or has as a follow-up not yet complete (`every`: all of them). Also returns notes: what is left out because it is
    still undecided, findings that answer no live check, and findings that can't count as a new lookup for lack of
    fingerprints.
    """
    planner = _Planner(data, catalogs)
    planner.expand()
    chains: dict[Key, list[Node]] = {}
    for n in sorted(committed.nodes if committed else [], key=lambda n: n.n):
        chains.setdefault(n.key[:3], []).append(n)
    entries, notes = [], []
    for key in planner.nodes:
        chain = chains.get(key, [])
        node = chain[-1] if chain else None
        prints = planner.fingerprints(key, node.fingerprints if node else {})
        stale = set()
        if node:  # a follow-up not yet complete goes by its predecessor's inputs
            base = node if node.status == "complete" else chain[-2] if len(chain) > 1 else None
            for check in planner.outdated(key, prints, base):
                stale.add(check.id)
                if (result := planner._result(check, key)) and result.fingerprints is None:
                    notes.append(f"{finding_path(check.id, key)}: has no fingerprints, so it isn't a new lookup")
        entries += [_entry(planner, c, key, prints, stale) for c in planner.checks.get(key[0], [])]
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
    return [e for e in entries if every or e["status"] not in DONE or "inputs_changed" in e], notes
