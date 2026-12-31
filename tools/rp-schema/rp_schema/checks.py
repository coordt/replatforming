"""Catalog gate checks (docs/data-phase-gate.md): the code behind each `checks:` entry of `reference/decisions.yaml`.

An entry's stable `id:` names its function in `CHECKS`. `run_checks` runs the ones a decision type has and lists
the ids that have no function yet; `check_bindings` is the `rp-schema check` half that keeps catalog and code in step.
A check returns one problem line per violation and tolerates any malformed value it reads.
"""

from collections import Counter
from collections.abc import Callable
from typing import Any, NamedTuple, TypeGuard

from .identity import BASIC_PROPERTIES


class Inputs(NamedTuple):
    """What a check reads besides its own decided items. A check skips a comparison whose input is absent."""

    target: dict[str, Any] = {}  # ruff: ignore[mutable-class-default]  # dumped target_state.yaml
    current: dict[str, Any] = {}  # ruff: ignore[mutable-class-default]  # current_state.yaml
    decided: dict[str, dict] = {}  # ruff: ignore[mutable-class-default]  # decision type id -> its decided items by item id
    raised: dict[str, set[str]] = {}  # ruff: ignore[mutable-class-default]  # decision type id -> the ids of its items that aren't obsolete
    reference: dict[str, dict] = {}  # ruff: ignore[mutable-class-default]  # reference file name -> parsed YAML


# (decided items by item id, the other inputs) -> problems
Check = Callable[[dict[str, Any], Inputs], list[str]]
CHECKS: dict[str, Check] = {}


def check(cid: str) -> Callable[[Check], Check]:
    """Register a function as the implementation of catalog check `cid`."""

    def register(fn: Check) -> Check:
        CHECKS[cid] = fn
        return fn

    return register


def _int(value: Any) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _get(value: Any, *keys: Any) -> Any:
    """The value at `keys` under nested mappings, None when a parent isn't a mapping or a key isn't a string."""
    for key in keys:
        value = value.get(key) if isinstance(value, dict) and isinstance(key, str) else None
    return value


def _map(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _list(value: Any) -> list:
    return value if isinstance(value, list) else []


def _items(items: Any) -> list[tuple[str, dict]]:
    """The items that are mappings, in item id order."""
    return sorted((i, v) for i, v in _map(items).items() if isinstance(v, dict))


def _platform(given: Inputs) -> dict:
    """The decided target_platform item, {} when there is none."""
    return next((v for _, v in _items(_get(given.decided, "target_platform"))), {})


def _migrating(given: Inputs) -> list[tuple[str, dict]]:
    """The current_state repositories decided will_migrate true."""
    return [
        (name, repo)
        for name, repo in _items(_get(given.current, "repositories"))
        if _get(given.decided, "will_migrate", f"will_migrate.{name}", "will_migrate") is True
    ]


def _raised(given: Inputs, did: str) -> set | None:
    """The live item ids of `did`, None when the caller gave none."""
    found = _get(given.raised, did)
    return found if isinstance(found, set) else None


@check("runtime_profile_autoscaling_order")
def _autoscaling_order(items: dict[str, Any], given: Inputs) -> list[str]:
    out = []
    for iid, item in sorted(items.items()):
        scaling = item.get("autoscaling") if isinstance(item, dict) else None
        lo, hi = (scaling.get("min"), scaling.get("max")) if isinstance(scaling, dict) else (None, None)
        if _int(lo) and _int(hi) and lo > hi:
            out.append(f"{iid}: autoscaling.min {lo} is greater than max {hi}")
    return out


@check("runtime_profile_regions")
def _regions(items: dict[str, Any], given: Inputs) -> list[str]:
    regions = _get(given.target, "regions")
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


@check("will_migrate_false_kept")
def _false_kept(items: dict[str, Any], given: Inputs) -> list[str]:
    repos = _get(given.target, "application_repos")
    if not isinstance(repos, dict):  # not built yet
        return []
    out = []
    for iid, item in _items(items):
        if item.get("will_migrate") is not False:
            continue
        name = iid.removeprefix("will_migrate.")
        repo = repos.get(name)
        if not isinstance(repo, dict):
            out.append(f"{iid}: {name} is not in target_state.application_repos")
            continue
        if repo.get("will_migrate") is True:  # a pending value is a target state that hasn't been rebuilt
            out.append(f"{iid}: target_state has will_migrate true")
        if "mirror_repo_url" in repo:
            out.append(f"{iid}: target_state has a mirror_repo_url")
    return out


@check("target_platform_mapping_keys")
def _mapping_keys(items: dict[str, Any], given: Inputs) -> list[str]:
    out = []
    for iid, item in _items(items):
        envs, mapping = item.get("environments"), item.get("environment_mapping")
        if not isinstance(envs, list) or not isinstance(mapping, dict):
            continue
        out += [
            f"{iid}: environment_mapping has no key {e!r}" for e in envs if isinstance(e, str) and e not in mapping
        ]
        out += [f"{iid}: environment_mapping key {k!r} is not in environments" for k in mapping if k not in envs]
    return out


@check("target_platform_mapping_values")
def _mapping_values(items: dict[str, Any], given: Inputs) -> list[str]:
    current = _get(given.current, "environments")
    if not isinstance(current, list):
        return []
    return [
        f"{iid}: environment_mapping value {v!r} is not `new` or in current_state.environments"
        for iid, item in _items(items)
        for v in _map(item.get("environment_mapping")).values()
        if v != "new" and v not in current
    ]


@check("business_unit_in_networks")
def _business_unit(items: dict[str, Any], given: Inputs) -> list[str]:
    clusters = _get(given.reference, "networks.yaml", "ckp_cluster")
    if _platform(given).get("target_platform") != "ckp" or not isinstance(clusters, dict):
        return []
    return [
        f"{iid}: business_unit_abbr {abbr!r} is not under ckp_cluster in networks.yaml"
        for iid, item in _items(items)
        if isinstance(abbr := item.get("business_unit_abbr"), str) and abbr not in clusters
    ]


@check("ckp_cluster_candidate")
def _cluster_candidate(items: dict[str, Any], given: Inputs) -> list[str]:
    clusters = _get(given.reference, "networks.yaml", "ckp_cluster")
    units = _items(_get(given.decided, "business_unit"))
    abbr = units[0][1].get("business_unit_abbr") if units else None
    if not isinstance(clusters, dict) or not isinstance(abbr, str):
        return []
    out = []
    for iid, item in _items(items):
        env, chosen = iid.removeprefix("ckp_cluster."), item.get("ckp_cluster")
        names = [c.get("name") for c in _list(_get(clusters, abbr, env)) if isinstance(c, dict)]
        if chosen is not None and chosen not in names:
            out.append(f"{iid}: ckp_cluster {chosen!r} is not a candidate for {abbr} {env} in networks.yaml")
    return out


@check("config_target_name_unique")
def _target_name_unique(items: dict[str, Any], given: Inputs) -> list[str]:
    stores: dict[str, set[str]] = {}
    for _, item in _items(items):
        name, store = item.get("target_name"), item.get("destination")
        if isinstance(name, str) and store in ("key_vault_secret", "app_config"):
            stores.setdefault(name, set()).add(store)
    return [
        f"target_name {n!r} is under both key_vault_secret and app_config" for n, s in stores.items() if len(s) > 1
    ]


@check("config_remove_has_reason")
def _remove_has_reason(items: dict[str, Any], given: Inputs) -> list[str]:
    out = []
    for iid, item in _items(items):
        if item.get("destination") != "remove" or item.get("is_new") is True or item.get("reason"):
            continue
        records = _list(_get(given.current, "repositories", item.get("repository"), "config_items"))
        record = next((r for r in records if isinstance(r, dict) and r.get("name") == item.get("name")), {})
        consumers = _list(record.get("consumers"))
        if not consumers or not all(isinstance(c, dict) and c.get("capability") for c in consumers):
            out.append(f"{iid}: remove needs a reason: not every consumer is known to have a capability")
    return out


@check("config_capability_settings")
def _capability_settings(items: dict[str, Any], given: Inputs) -> list[str]:
    raised = _raised(given, "config")
    if raised is None:
        return []
    # config.{repository}.{setting}: any repository's item binds the setting
    bound = {i.split(".", 2)[-1] for i in raised if isinstance(i, str)}
    out = []
    for iid, item in _items(_get(given.decided, "capability_disposition")):
        cap, mech = iid.removeprefix("capability_disposition."), item.get("mechanism")
        if item.get("disposition") != "replace":
            continue
        for s in _list(_get(given.reference, "capabilities.yaml", "contracts", cap, mech)):
            name = _get(s, "setting")
            if isinstance(name, str) and s.get("required") is True and name not in bound:
                out.append(f"{cap}: no config item for the required setting {name!r} of {mech}")
    return out


@check("config_every_current_record")
def _every_record(items: dict[str, Any], given: Inputs) -> list[str]:
    raised = _raised(given, "config")
    if raised is None:
        return []
    return [
        f"config.{repo}.{name}: current_state config record has no item"
        for repo, r in _migrating(given)
        for record in _list(r.get("config_items"))
        if isinstance(name := _get(record, "name"), str) and f"config.{repo}.{name}" not in raised
    ]


@check("ldap_attributes_have_items")
def _attributes_have_items(items: dict[str, Any], given: Inputs) -> list[str]:
    raised = _raised(given, "ldap_attributes")
    if raised is None:
        return []
    wanted = {
        f"ldap_attributes.{repo}.{attribute}"
        for repo, r in _migrating(given)
        for lookup in _list(r.get("ldap_lookups"))
        for attribute in _list(_get(lookup, "attributes_consumed"))
        if isinstance(attribute, str)
    }
    return [f"{iid}: consumed attribute has no item" for iid in sorted(wanted - raised)]


@check("graph_access_identity_type")
def _identity_type(items: dict[str, Any], given: Inputs) -> list[str]:
    platform = _platform(given).get("target_platform")
    allowed = {"ckp": ("workload_identity",), "aca": ("system_assigned", "user_assigned")}
    if platform not in ("ckp", "aca"):
        return []
    return [
        f"{iid}: calling_identity.type {kind!r} is not allowed on {platform}"
        for iid, item in _items(items)
        if (kind := _get(item, "calling_identity", "type")) is not None and kind not in allowed[platform]
    ]


@check("graph_access_user_read_all")
def _user_read_all(items: dict[str, Any], given: Inputs) -> list[str]:
    wider = sorted(
        {
            target
            for _, a in _items(_get(given.decided, "ldap_attributes"))
            if a.get("disposition") == "approved_directory_lookup"
            and isinstance(target := a.get("target"), str)
            and target not in BASIC_PROPERTIES
        }
    )
    return [
        f"{iid}: consumed {', '.join(wider)} needs User.Read.All in permissions"
        for iid, item in _items(items)
        if wider and "User.Read.All" not in _list(item.get("permissions"))
    ]


@check("app_roles_distinct_oes_paths")
def _distinct_paths(items: dict[str, Any], given: Inputs) -> list[str]:
    paths: dict[str, set[str]] = {}
    for _, item in _items(items):
        role, path = item.get("app_role"), item.get("oes_path")
        if item.get("disposition") == "app_role" and isinstance(role, str) and isinstance(path, str):
            paths.setdefault(role, set()).add(path)
    return [f"app_role {r!r} names {', '.join(sorted(p))}" for r, p in sorted(paths.items()) if len(p) > 1]


@check("app_roles_same_oes_path")
def _same_path(items: dict[str, Any], given: Inputs) -> list[str]:
    roles: dict[str, set[str]] = {}
    for _, item in _items(items):
        if isinstance(path := item.get("oes_path"), str):
            role = item.get("app_role") if item.get("disposition") == "app_role" else "(dropped)"
            roles.setdefault(path, set()).add(str(role))
    return [f"oes_path {p!r} has {', '.join(sorted(r))}" for p, r in sorted(roles.items()) if len(r) > 1]


@check("token_contract_required_roles")
def _required_roles(items: dict[str, Any], given: Inputs) -> list[str]:
    decided = _get(given.decided, "app_roles")
    if not isinstance(decided, dict):
        return []
    roles = [a.get("app_role") for _, a in _items(decided) if a.get("disposition") == "app_role"]
    return [
        f"{iid}: required_roles value {r!r} is not an app_role of an app_roles item"
        for iid, item in _items(items)
        for r in _list(item.get("required_roles"))
        if r not in roles
    ]


@check("infrastructure_every_configuration")
def _every_configuration(items: dict[str, Any], given: Inputs) -> list[str]:
    raised = _raised(given, "infrastructure_configurations")
    configs = _get(given.reference, "infrastructure-configurations.yaml", "configurations")
    if raised is None:
        return []
    return [
        f"infrastructure_configurations.{name}: configuration has no item"
        for name in _map(configs)
        if f"infrastructure_configurations.{name}" not in raised
    ]


@check("infrastructure_requires_closed")
def _requires_closed(items: dict[str, Any], given: Inputs) -> list[str]:
    configs = _get(given.reference, "infrastructure-configurations.yaml", "configurations")
    out = []
    for iid, item in _items(items):
        if item.get("needed") is not True:
            continue
        out += [
            f"{iid}: requires {r}, which is not needed true"
            for r in _list(_get(configs, iid.removeprefix("infrastructure_configurations."), "requires"))
            if _get(items, f"infrastructure_configurations.{r}", "needed") is not True
        ]
    return out


@check("infrastructure_platform_cluster")
def _platform_cluster(items: dict[str, Any], given: Inputs) -> list[str]:
    platform = _platform(given).get("target_platform")
    if platform not in ("ckp", "aca"):
        return []
    out = []
    for name, wanted in (("aks", platform == "ckp"), ("aca", platform == "aca")):
        iid = f"infrastructure_configurations.{name}"
        needed = _get(items, iid, "needed")
        if isinstance(needed, bool) and needed is not wanted:
            out.append(f"{iid}: needed must be {str(wanted).lower()} when target_platform is {platform}")
    return out


def _workloads(items: dict[str, Any]) -> list[tuple[str, dict]]:
    """(item id, workload) for every workload that is a mapping."""
    return [(iid, w) for iid, item in _items(items) for w in _list(item.get("workloads")) if isinstance(w, dict)]


@check("deployment_ports")
def _ports(items: dict[str, Any], given: Inputs) -> list[str]:
    out = []
    for iid, w in _workloads(items):
        used = [(f"{kind} probe", _get(p, "port")) for kind, p in _map(w.get("probes")).items()]
        used.append(("ingress service_port", _get(w, "ingress", "service_port")))
        out += [
            f"{iid}: {w.get('name')}: {what} {port} is not in ports"
            for what, port in used
            if _int(port) and port not in _list(w.get("ports"))
        ]
    return out


@check("deployment_ingress_service_port")
def _service_port(items: dict[str, Any], given: Inputs) -> list[str]:
    return [
        f"{iid}: {w.get('name')}: ingress has no service_port"
        for iid, w in _workloads(items)
        if isinstance(w.get("ingress"), dict) and not _int(w["ingress"].get("service_port"))
    ]


@check("deployment_sidecar_process_types")
def _sidecar_types(items: dict[str, Any], given: Inputs) -> list[str]:
    mapping = _platform(given).get("environment_mapping")
    out = []
    for iid, item in _items(items):
        env, _, repo = iid.removeprefix("deployment.").partition(".")
        apps = _list(_get(given.current, "deployment", _get(mapping, env), repo))
        types = [w.get("process_type") for w in _list(item.get("workloads")) if isinstance(w, dict)]
        wanted = {
            t
            for app in apps
            for sidecar in _list(_get(app, "sidecars"))
            for t in _list(_get(sidecar, "process_types"))
            if isinstance(t, str)
        }
        out += [f"{iid}: sidecar process type {t!r} names no workload" for t in sorted(wanted) if t not in types]
    return out


@check("deployment_unique_workload_names")
def _unique_names(items: dict[str, Any], given: Inputs) -> list[str]:
    names = Counter((iid, w["name"]) for iid, w in _workloads(items) if isinstance(w.get("name"), str))
    return [f"{iid}: {n} workloads are named {name!r}" for (iid, name), n in sorted(names.items()) if n > 1]


@check("integrations_destination_environments")
def _destination_environments(items: dict[str, Any], given: Inputs) -> list[str]:
    envs = _platform(given).get("environments")
    if not isinstance(envs, list):
        return []
    return [
        f"{iid}: destinations key {k!r} is not a target environment"
        for iid, item in _items(items)
        for k in _map(item.get("destinations"))
        if k not in envs
    ]


def run_checks(dtype: dict, items: dict[str, Any], given: Inputs | None = None) -> tuple[list[str], list[str]]:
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
                failures += [f"{cid}: {p}" for p in CHECKS[cid](items, given or Inputs())]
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
