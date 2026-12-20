"""Catalog gate checks (docs/data-phase-gate.md): the code behind each `checks:` entry of `reference/decisions.yaml`.

An entry's stable `id:` names its function in `CHECKS`. `run_checks` runs the ones a decision type has and lists
the ids that have no function yet; `check_bindings` is the `rp-schema check` half that keeps catalog and code in step.
A check returns one problem line per violation and tolerates any malformed value it reads.
"""

from collections.abc import Callable
from typing import Any, TypeGuard

# (decided items by item id, dumped target state) -> problems. `target` is {} when the caller has none.
Check = Callable[[dict[str, Any], dict[str, Any]], list[str]]
CHECKS: dict[str, Check] = {}


def check(cid: str) -> Callable[[Check], Check]:
    """Register a function as the implementation of catalog check `cid`."""

    def register(fn: Check) -> Check:
        CHECKS[cid] = fn
        return fn

    return register


def _int(value: Any) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


@check("runtime_profile_autoscaling_order")
def _autoscaling_order(items: dict[str, Any], target: dict[str, Any]) -> list[str]:
    out = []
    for iid, item in sorted(items.items()):
        scaling = item.get("autoscaling") if isinstance(item, dict) else None
        lo, hi = (scaling.get("min"), scaling.get("max")) if isinstance(scaling, dict) else (None, None)
        if _int(lo) and _int(hi) and lo > hi:
            out.append(f"{iid}: autoscaling.min {lo} is greater than max {hi}")
    return out


@check("runtime_profile_regions")
def _regions(items: dict[str, Any], target: dict[str, Any]) -> list[str]:
    regions = target.get("regions")
    if not isinstance(regions, list):  # not decided yet: nothing to compare with
        return []
    out = []
    for iid, item in sorted(items.items()):
        by_region = item.get("by_region") if isinstance(item, dict) else None
        if isinstance(by_region, dict):
            out += [
                f"{iid}: by_region key {k!r} is not in target_state.regions" for k in by_region if k not in regions
            ]
    return out


def run_checks(dtype: dict, items: dict[str, Any], target: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(failures, ids with no function) for a decision type's catalog `checks` over its decided `items`.

    A malformed `checks` list or entry is a failure, and so is a check function that raises.
    """
    entries = dtype.get("checks")
    if entries is None:
        return [], []
    if not isinstance(entries, list):
        return ["checks is not a list"], []
    failures, unimplemented = [], []
    for i, entry in enumerate(entries):
        cid = entry.get("id") if isinstance(entry, dict) else None
        if not isinstance(cid, str) or not cid:
            failures.append(f"checks[{i}]: no id")
        elif cid not in CHECKS:
            unimplemented.append(cid)
        else:
            try:
                failures += [f"{cid}: {p}" for p in CHECKS[cid](items, target)]
            except Exception as e:  # ruff: ignore[blind-except]  # a gate check never crashes the gate
                failures.append(f"{cid}: raised {type(e).__name__}")
    return failures, unimplemented


def check_bindings(decisions: dict[str, Any]) -> list[str]:
    """`rp-schema check` problems: a catalog check with no usable or a duplicate `id:`, or a function with no entry.

    A catalog check with no function is not a problem here: the gate reports it as `unimplemented`.
    """
    problems, seen = [], set()
    for did, d in sorted(decisions.items()):
        entries = d.get("checks") if isinstance(d, dict) else None
        for i, entry in enumerate(entries if isinstance(entries, list) else []):
            cid = entry.get("id") if isinstance(entry, dict) else None
            if not isinstance(cid, str) or not cid:
                problems.append(f"decisions.yaml: {did}.checks[{i}]: needs an `id`")
            elif cid in seen:
                problems.append(f"decisions.yaml: {did}.checks[{i}]: duplicate id {cid!r}")
            else:
                seen.add(cid)
    problems += [
        f"rp_schema/checks.py: {cid}: no check with this id in decisions.yaml" for cid in sorted(CHECKS.keys() - seen)
    ]
    return problems
