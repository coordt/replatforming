"""Catalog gate checks (docs/data-phase-gate.md): the code behind each `checks:` entry of `reference/decisions.yaml`.

An entry's stable `id:` names its function in `CHECKS`. `run_checks` runs the ones a decision type has and lists
the ids that have no function yet; `check_bindings` is the `rp-schema check` half that keeps catalog and code in step.
A check returns one problem line per violation. A missing or malformed value it reads is a violation, never a
silent pass. Skipped: a `PENDING` value, an optional field left out, and a comparison with a Decision that has no
decided item yet (that Decision is itself `proposed`).
"""

from collections import Counter
from collections.abc import Callable, Iterable
from typing import Any, NamedTuple, TypeGuard

from .identity import BASIC_PROPERTIES
from .models.decisions import replacements


class Inputs(NamedTuple):
    """What a check reads besides its own decided items. A check fails when an input it needs is absent."""

    # dumped target_state.yaml
    target: dict[str, Any] = {}  # ruff: ignore[mutable-class-default] - a default that is only read
    # current_state.yaml
    current: dict[str, Any] = {}  # ruff: ignore[mutable-class-default] - a default that is only read
    # decision type id -> its decided items by item id
    decided: dict[str, dict] = {}  # ruff: ignore[mutable-class-default] - a default that is only read
    # decision type id -> the ids of its items that aren't obsolete
    raised: dict[str, set[str]] = {}  # ruff: ignore[mutable-class-default] - a default that is only read
    # reference file name -> parsed YAML
    reference: dict[str, dict] = {}  # ruff: ignore[mutable-class-default] - a default that is only read


# (decided items by item id, the other inputs) -> problems
Check = Callable[[dict[str, Any], Inputs], list[str]]
CHECKS: dict[str, Check] = {}
PENDING = ("unknown", "pending_decision", "pending_task_result")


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
    """The items that are mappings under a string id, in item id order."""
    return sorted((i, v) for i, v in _map(items).items() if isinstance(i, str) and isinstance(v, dict))


def _platform(given: Inputs) -> dict:
    """The decided target_platform item, {} when there is none."""
    return next((v for _, v in _items(_get(given.decided, "target_platform"))), {})


def _migrating(given: Inputs) -> tuple[list[tuple[str, dict]], list[str]]:
    """(the current_state record of each repository decided will_migrate true, problems reading them)."""
    names = [
        i.removeprefix("will_migrate.")
        for i, v in _items(_get(given.decided, "will_migrate"))
        if v.get("will_migrate") is True
    ]
    repos = _get(given.current, "repositories")
    found = [(n, r) for n in names if isinstance(r := _get(repos, n), dict)]
    missing = [n for n in names if not isinstance(_get(repos, n), dict)]
    return found, [f"current_state.repositories.{n} is missing or not a mapping" for n in missing]


def split_item_id(rest: str, names: list[str], repos: Iterable[str]) -> list[str]:
    """The values of the placeholders `names` in `rest`, an item ID without its `<decision type>.` prefix.

    Names may hold dots: a leading repository is matched against `repos`, a trailing environment is split off the end.
    shortcut: with repositories `a` and `a.b`, `a.b.c` always reads as `a.b`; give IDs another separator if both occur.
    """
    if not names:
        return []
    if names[0] == "repository" and len(names) > 1:
        repo = max((r for r in repos if rest.startswith(f"{r}.")), key=len, default=None)
        if repo is not None:
            return [repo, *rest.removeprefix(f"{repo}.").split(".", len(names) - 2)]
    if names[-1] == "environment":
        return rest.rsplit(".", len(names) - 1)
    return rest.split(".", len(names) - 1)


def _raised(given: Inputs, did: str) -> set | None:
    """The live item ids of `did`, None when the caller gave none."""
    found = _get(given.raised, did)
    return found if isinstance(found, set) else None


def _no_items(did: str) -> list[str]:
    return [f"the items of the {did} Decision are not listed"]


@check("runtime_profile_autoscaling_order")
def _autoscaling_order(items: dict[str, Any], given: Inputs) -> list[str]:
    out = []
    for iid, item in _items(items):
        if (scaling := item.get("autoscaling")) is None:  # optional
            continue
        lo, hi = _get(scaling, "min"), _get(scaling, "max")
        if not (_int(lo) and _int(hi)):
            out.append(f"{iid}: autoscaling needs an integer min and max")
        elif lo > hi:
            out.append(f"{iid}: autoscaling.min {lo} is greater than max {hi}")
    return out


@check("runtime_profile_regions")
def _regions(items: dict[str, Any], given: Inputs) -> list[str]:
    sized = [(iid, item["by_region"]) for iid, item in _items(items) if item.get("by_region") is not None]
    regions = _get(given.target, "regions")
    if not sized or regions in PENDING:
        return []
    if not isinstance(regions, list):
        return ["target_state.regions is missing or not a list"]
    out = [f"{iid}: by_region is not a mapping" for iid, by_region in sized if not isinstance(by_region, dict)]
    return out + [
        f"{iid}: by_region key {k!r} is not in target_state.regions"
        for iid, by_region in sized
        for k in _map(by_region)
        if k not in regions
    ]


@check("will_migrate_false_kept")
def _false_kept(items: dict[str, Any], given: Inputs) -> list[str]:
    repos = _get(given.target, "application_repos")
    out = []
    for iid, item in _items(items):
        if item.get("will_migrate") is True:
            continue
        if item.get("will_migrate") is not False:
            out.append(f"{iid}: will_migrate is not true or false")
            continue
        name = iid.removeprefix("will_migrate.")
        repo = _get(repos, name)
        if not isinstance(repo, dict):
            out.append(f"{iid}: {name} is not in target_state.application_repos")
            continue
        value = repo.get("will_migrate")
        if value is not False and value not in PENDING:  # pending: a target state that hasn't been rebuilt
            out.append(f"{iid}: target_state has will_migrate {value!r}, not false")
        if "mirror_repo_url" in repo:
            out.append(f"{iid}: target_state has a mirror_repo_url")
    return out


@check("target_platform_mapping_keys")
def _mapping_keys(items: dict[str, Any], given: Inputs) -> list[str]:
    out = []
    for iid, item in _items(items):
        envs, mapping = item.get("environments"), item.get("environment_mapping")
        if not isinstance(envs, list) or not isinstance(mapping, dict):
            out.append(f"{iid}: environments must be a list and environment_mapping a mapping")
            continue
        out += [
            f"{iid}: environment_mapping has no key {e!r}" for e in envs if not isinstance(e, str) or e not in mapping
        ]
        out += [f"{iid}: environment_mapping key {k!r} is not in environments" for k in mapping if k not in envs]
    return out


@check("target_platform_mapping_values")
def _mapping_values(items: dict[str, Any], given: Inputs) -> list[str]:
    current = _get(given.current, "environments")
    out = []
    for iid, item in _items(items):
        mapping = item.get("environment_mapping")
        if not isinstance(mapping, dict):
            out.append(f"{iid}: environment_mapping is not a mapping")
            continue
        for v in mapping.values():
            if v == "new":
                continue
            if not isinstance(current, list):
                out.append(f"{iid}: cannot check {v!r}: current_state.environments is missing or not a list")
            elif v not in current:
                out.append(f"{iid}: environment_mapping value {v!r} is not `new` or in current_state.environments")
    return out


@check("target_platform_environments_known")
def _environments_known(items: dict[str, Any], given: Inputs) -> list[str]:
    out = []
    for file, key in (("networks.yaml", "on_prem"), ("entra-tenants.yaml", "tenants")):
        known = _get(given.reference, file, key)
        if not isinstance(known, dict):
            out.append(f"{file}: {key} is missing or not a mapping")
            continue
        for iid, item in _items(items):
            if not isinstance(envs := item.get("environments"), list):
                out.append(f"{iid}: environments is not a list")
                continue
            out += [
                f"{iid}: environment {e!r} is not under {key} in {file}"
                for e in envs
                if not isinstance(e, str) or e not in known
            ]
    return out


@check("business_unit_in_networks")
def _business_unit(items: dict[str, Any], given: Inputs) -> list[str]:
    if _platform(given).get("target_platform") != "ckp":
        return []
    clusters = _get(given.reference, "networks.yaml", "ckp_cluster")
    if not isinstance(clusters, dict):
        return ["networks.yaml: ckp_cluster is missing or not a mapping"]
    return [
        f"{iid}: business_unit_abbr {abbr!r} is not under ckp_cluster in networks.yaml"
        for iid, item in _items(items)
        if not isinstance(abbr := item.get("business_unit_abbr"), str) or abbr not in clusters
    ]


@check("ckp_cluster_candidate")
def _cluster_candidate(items: dict[str, Any], given: Inputs) -> list[str]:
    units = _items(_get(given.decided, "business_unit"))
    if not _items(items) or not units:
        return []
    clusters = _get(given.reference, "networks.yaml", "ckp_cluster")
    abbr = units[0][1].get("business_unit_abbr")
    if not isinstance(clusters, dict):
        return ["networks.yaml: ckp_cluster is missing or not a mapping"]
    if not isinstance(abbr, str):
        return ["business_unit_abbr is not a string, so there are no candidates"]
    out = []
    for iid, item in _items(items):
        env, chosen = iid.removeprefix("ckp_cluster."), item.get("ckp_cluster")
        names = [c.get("name") for c in _list(_get(clusters, abbr, env)) if isinstance(c, dict)]
        if not isinstance(chosen, str) or chosen not in names:
            out.append(f"{iid}: ckp_cluster {chosen!r} is not a candidate for {abbr} {env} in networks.yaml")
    return out


@check("config_target_name_unique")
def _target_name_unique(items: dict[str, Any], given: Inputs) -> list[str]:
    out = []
    stores: dict[str, set[str]] = {}
    for iid, item in _items(items):
        name, store = item.get("target_name"), item.get("destination")
        if not isinstance(store, str):
            out.append(f"{iid}: destination is missing or not a string")
        elif store in ("key_vault_secret", "app_config"):
            if isinstance(name, str):
                stores.setdefault(name, set()).add(store)
            else:
                out.append(f"{iid}: target_name is missing or not a string")
    return out + [
        f"target_name {n!r} is under both key_vault_secret and app_config" for n, s in stores.items() if len(s) > 1
    ]


@check("config_remove_has_reason")
def _remove_has_reason(items: dict[str, Any], given: Inputs) -> list[str]:
    out = []
    for iid, item in _items(items):
        if item.get("destination") != "remove" or item.get("is_new") is True:
            continue
        if isinstance(reason := item.get("reason"), str) and reason:
            continue
        records = _list(_get(given.current, "repositories", item.get("repository"), "config_items"))
        record = next((r for r in records if isinstance(r, dict) and r.get("name") == item.get("name")), {})
        consumers = _list(record.get("consumers"))
        if not consumers or not all(isinstance(c, dict) and c.get("capability") for c in consumers):
            out.append(f"{iid}: remove needs a reason: not every consumer is known to have a capability")
    return out


def _unbound_settings(cap: str, entry: Any, mech: Any, bound: set[str]) -> list[str]:
    """Problems with the required settings of `mech` in `cap`'s contract `entry` that `bound` lacks."""
    if not isinstance(mech, str):
        return [f"{cap}: replace has no mechanism"]
    settings = entry.get(mech, []) if isinstance(entry, dict) else None  # a mechanism with no contract needs none
    if not isinstance(settings, list):
        return [f"capabilities.yaml: contracts.{cap}.{mech} is malformed"]
    out = []
    for s in settings:
        name, required = _get(s, "setting"), _get(s, "required")
        if not isinstance(name, str) or not isinstance(required, bool):
            out.append(f"capabilities.yaml: contracts.{cap}.{mech} has a malformed setting")
        elif required and name not in bound:
            out.append(f"{cap}: no config item for the required setting {name!r} of {mech}")
    return out


def _has_capability(records: list, cap: str) -> bool:
    """Whether any of these current_state repository records lists capability `cap`."""
    return any(
        _get(c, "capability") == cap for r in records if isinstance(cs := _get(r, "capabilities"), list) for c in cs
    )


@check("config_capability_settings")
def _capability_settings(items: dict[str, Any], given: Inputs) -> list[str]:
    replaced = [
        (cap, mech)
        for iid, item in _items(_get(given.decided, "capability_disposition"))
        if item.get("disposition") == "replace"
        for cap in [iid.removeprefix("capability_disposition.")]
        for mech in replacements(cap, item.get("mechanism"), item.get("routes"))
    ]
    if not replaced:
        return []
    raised = _raised(given, "config")
    if raised is None:
        return _no_items("config")
    contracts = _get(given.reference, "capabilities.yaml", "contracts")
    if not isinstance(contracts, dict):
        return ["capabilities.yaml: contracts is missing or not a mapping"]
    # config.{repository}.{setting}: any repository's item binds the setting
    repositories = _map(_get(given.current, "repositories"))
    names = ["repository", "setting"]
    bound = {split_item_id(i.removeprefix("config."), names, repositories)[-1] for i in raised if isinstance(i, str)}
    found, out = _migrating(given)
    migrating = [r for _, r in found]
    repos = list(repositories.values())
    for cap, mech in replaced:
        # no config item is raised for a capability that no repository decided to migrate has: the repositories
        # that have it don't migrate, or their will_migrate is undecided
        if _has_capability(repos, cap) and not _has_capability(migrating, cap):
            continue
        if cap in contracts:  # a capability with no contract needs no settings
            out += _unbound_settings(cap, contracts[cap], mech, bound)
    return out


@check("config_every_current_record")
def _every_record(items: dict[str, Any], given: Inputs) -> list[str]:
    raised = _raised(given, "config")
    if raised is None:
        return _no_items("config")
    migrating, out = _migrating(given)
    for repo, r in migrating:
        records = r.get("config_items")
        if not isinstance(records, list):
            out.append(f"current_state.repositories.{repo}.config_items is missing or not a list")
            continue
        for record in records:
            if not isinstance(name := _get(record, "name"), str):
                out.append(f"current_state.repositories.{repo}.config_items has a record with no name")
            elif f"config.{repo}.{name}" not in raised:
                out.append(f"config.{repo}.{name}: current_state config record has no item")
    return out


@check("ldap_attributes_have_items")
def _attributes_have_items(items: dict[str, Any], given: Inputs) -> list[str]:
    raised = _raised(given, "ldap_attributes")
    if raised is None:
        return _no_items("ldap_attributes")
    migrating, out = _migrating(given)
    wanted = set()
    for repo, r in migrating:
        lookups = r.get("ldap_lookups")
        if lookups in ("none", "unknown"):
            continue
        if not isinstance(lookups, list):
            out.append(f"current_state.repositories.{repo}.ldap_lookups is missing or malformed")
            continue
        for lookup in lookups:
            consumed = _get(lookup, "attributes_consumed")
            if consumed == "unknown":
                continue
            if not isinstance(consumed, list) or not all(isinstance(a, str) for a in consumed):
                out.append(
                    f"current_state.repositories.{repo}: a lookup's attributes_consumed is missing or malformed"
                )
                continue
            wanted |= {f"ldap_attributes.{repo}.{a}" for a in consumed}
    return out + [f"{iid}: consumed attribute has no item" for iid in sorted(wanted - raised)]


@check("graph_access_identity_type")
def _identity_type(items: dict[str, Any], given: Inputs) -> list[str]:
    if not _items(items) or not _platform(given):
        return []
    platform = _platform(given).get("target_platform")
    allowed = {"ckp": ("workload_identity",), "aca": ("user_assigned",)}
    if platform not in ("ckp", "aca"):
        return [f"target_platform {platform!r} is not ckp or aca"]
    return [
        f"{iid}: calling_identity.type {kind!r} is not allowed on {platform}"
        for iid, item in _items(items)
        if (kind := _get(item, "calling_identity", "type")) not in allowed[platform]
    ]


@check("graph_access_user_read_all")
def _user_read_all(items: dict[str, Any], given: Inputs) -> list[str]:
    if not _items(items):
        return []
    out, wider = [], set()
    for iid, a in _items(_get(given.decided, "ldap_attributes")):
        if a.get("disposition") != "approved_directory_lookup":
            continue
        if not isinstance(target := a.get("target"), str):
            out.append(f"{iid}: target is missing or not a string")
        elif target not in BASIC_PROPERTIES:
            wider.add(target)
    for iid, item in _items(items):
        if not isinstance(permissions := item.get("permissions"), list):
            out.append(f"{iid}: permissions is missing or not a list")
        elif wider and "User.Read.All" not in permissions:
            out.append(f"{iid}: consumed {', '.join(sorted(wider))} needs User.Read.All in permissions")
    return out


@check("app_roles_distinct_oes_paths")
def _distinct_paths(items: dict[str, Any], given: Inputs) -> list[str]:
    out = []
    paths: dict[str, set[str]] = {}
    for iid, item in _items(items):
        if item.get("disposition") != "app_role":
            continue
        if isinstance(role := item.get("app_role"), str) and isinstance(path := item.get("oes_path"), str):
            paths.setdefault(role, set()).add(path)
        else:
            out.append(f"{iid}: app_role and oes_path must be strings")
    return out + [f"app_role {r!r} names {', '.join(sorted(p))}" for r, p in sorted(paths.items()) if len(p) > 1]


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
    # required_roles is optional (required_scopes alone will do)
    named = [(iid, item["required_roles"]) for iid, item in _items(items) if item.get("required_roles") is not None]
    out = [f"{iid}: required_roles is not a list" for iid, roles in named if not isinstance(roles, list)]
    wanted = [(iid, r) for iid, roles in named for r in _list(roles)]
    decided = _get(given.decided, "app_roles")
    if wanted and not isinstance(decided, dict):
        return out + _no_items("app_roles")
    known = [a.get("app_role") for _, a in _items(decided) if a.get("disposition") == "app_role"]
    return out + [
        f"{iid}: required_roles value {r!r} is not an app_role of an app_roles item"
        for iid, r in wanted
        if r not in known
    ]


@check("infrastructure_every_configuration")
def _every_configuration(items: dict[str, Any], given: Inputs) -> list[str]:
    raised = _raised(given, "infrastructure_configurations")
    if raised is None:
        return _no_items("infrastructure_configurations")
    configs = _get(given.reference, "infrastructure-configurations.yaml", "configurations")
    if not isinstance(configs, dict):
        return ["infrastructure-configurations.yaml: configurations is missing or not a mapping"]
    return [
        f"infrastructure_configurations.{name}: configuration has no item"
        for name in configs
        if f"infrastructure_configurations.{name}" not in raised
    ]


def _not_boolean(items: dict[str, Any]) -> list[str]:
    return [
        f"{iid}: needed is missing or not a boolean"
        for iid, item in _items(items)
        if not isinstance(item.get("needed"), bool)
    ]


@check("infrastructure_requires_closed")
def _requires_closed(items: dict[str, Any], given: Inputs) -> list[str]:
    configs = _get(given.reference, "infrastructure-configurations.yaml", "configurations")
    out = _not_boolean(items)
    for iid, item in _items(items):
        if item.get("needed") is not True:
            continue
        name = iid.removeprefix("infrastructure_configurations.")
        requires = _get(configs, name, "requires")
        if not isinstance(requires, list):
            out.append(f"infrastructure-configurations.yaml: configurations.{name}.requires is missing or not a list")
            continue
        out += [
            f"{iid}: requires {r}, which is not needed true"
            for r in requires
            if _get(items, f"infrastructure_configurations.{r}", "needed") is not True
        ]
    return out


@check("infrastructure_platform_cluster")
def _platform_cluster(items: dict[str, Any], given: Inputs) -> list[str]:
    if not _items(items) or not _platform(given):
        return []
    platform = _platform(given).get("target_platform")
    if platform not in ("ckp", "aca"):
        return [f"target_platform {platform!r} is not ckp or aca"]
    out = _not_boolean(items)
    for name, wanted in (("aks", platform == "ckp"), ("aca", platform == "aca")):
        iid = f"infrastructure_configurations.{name}"
        needed = _get(items, iid, "needed")
        if isinstance(needed, bool) and needed is not wanted:
            out.append(f"{iid}: needed must be {str(wanted).lower()} when target_platform is {platform}")
    return out


def _workloads(items: dict[str, Any]) -> tuple[list[tuple[str, dict]], list[str]]:
    """((item id, workload) for every workload that is a mapping, problems for what isn't)."""
    found, problems = [], []
    for iid, item in _items(items):
        workloads = item.get("workloads")
        if not isinstance(workloads, list) or not all(isinstance(w, dict) for w in workloads):
            problems.append(f"{iid}: workloads is missing or not a list of mappings")
        found += [(iid, w) for w in _list(workloads) if isinstance(w, dict)]
    return found, problems


@check("deployment_ports")
def _ports(items: dict[str, Any], given: Inputs) -> list[str]:
    workloads, out = _workloads(items)
    for iid, w in workloads:
        where = f"{iid}: {w.get('name')}"
        if not isinstance(ports := w.get("ports"), list):
            out.append(f"{where}: ports is missing or not a list")
            continue
        out += [f"{where}: {k} is not a mapping" for k in ("probes", "ingress") if not isinstance(w.get(k, {}), dict)]
        used = [(f"{kind} probe", _get(p, "port")) for kind, p in _map(w.get("probes")).items()]
        if isinstance(ingress := w.get("ingress"), dict):
            used.append(("ingress service_port", ingress.get("service_port")))
        for what, port in used:
            if not _int(port):
                out.append(f"{where}: {what} has no integer port")
            elif port not in ports:
                out.append(f"{where}: {what} {port} is not in ports")
    return out


@check("deployment_ingress_service_port")
def _service_port(items: dict[str, Any], given: Inputs) -> list[str]:
    workloads, out = _workloads(items)
    return out + [
        f"{iid}: {w.get('name')}: ingress has no service_port"
        for iid, w in workloads
        if w.get("ingress") is not None and not _int(_get(w, "ingress", "service_port"))
    ]


def _sidecar_process_types(given: Inputs, env: str, repo: str) -> set[str] | str:
    """The sidecar process types of `repo` in the current environment `env` replaces, or why they can't be read."""
    current = _get(_platform(given), "environment_mapping", env)
    if not _platform(given):
        return set()
    if current == "new":  # nothing runs there today
        return set()
    if not isinstance(current, str):
        return f"target_platform has no environment_mapping for {env}"
    apps = _get(given.current, "deployment", current, repo)
    if not isinstance(apps, list) or not all(isinstance(a, dict) for a in apps):
        return f"current_state.deployment.{current}.{repo} is missing or malformed"
    wanted: set[str] = set()
    # sidecars is optional; anything else that is not a list reads as one malformed sidecar
    declared = [a["sidecars"] for a in apps if a.get("sidecars") is not None]
    for sidecar in [s for d in declared for s in (d if isinstance(d, list) else [None])]:
        types = _get(sidecar, "process_types")
        if not isinstance(types, list) or not all(isinstance(t, str) for t in types):
            return f"current_state.deployment.{current}.{repo} has a malformed sidecar"
        wanted.update(types)
    return wanted


@check("deployment_sidecar_process_types")
def _sidecar_types(items: dict[str, Any], given: Inputs) -> list[str]:
    workloads, out = _workloads(items)
    for iid, _ in _items(items):
        env, _, repo = iid.removeprefix("deployment.").partition(".")
        wanted = _sidecar_process_types(given, env, repo)
        if isinstance(wanted, str):
            out.append(f"{iid}: {wanted}")
            continue
        types = [w.get("process_type") for i, w in workloads if i == iid]
        out += [f"{iid}: sidecar process type {t!r} names no workload" for t in sorted(wanted) if t not in types]
    return out


@check("deployment_unique_workload_names")
def _unique_names(items: dict[str, Any], given: Inputs) -> list[str]:
    workloads, out = _workloads(items)
    out += [f"{iid}: a workload has no name" for iid, w in workloads if not isinstance(w.get("name"), str)]
    names = Counter((iid, w["name"]) for iid, w in workloads if isinstance(w.get("name"), str))
    return out + [f"{iid}: {n} workloads are named {name!r}" for (iid, name), n in sorted(names.items()) if n > 1]


@check("integrations_destination_environments")
def _destination_environments(items: dict[str, Any], given: Inputs) -> list[str]:
    # destinations is optional: a retired integration has none
    sent = [(iid, item["destinations"]) for iid, item in _items(items) if item.get("destinations") is not None]
    if not sent or not _platform(given):
        return []
    envs = _platform(given).get("environments")
    if not isinstance(envs, list):
        return ["target_platform.environments is missing or not a list"]
    out = [f"{iid}: destinations is not a mapping" for iid, d in sent if not isinstance(d, dict)]
    return out + [
        f"{iid}: destinations key {k!r} is not a target environment"
        for iid, d in sent
        for k in _map(d)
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
    failures = [f"item {i} is not a mapping" for i, v in items.items() if not isinstance(v, dict)]
    unimplemented = []
    for i, entry in enumerate(entries):
        cid = entry.get("id") if isinstance(entry, dict) else None
        if not isinstance(cid, str) or not cid:
            failures.append(f"checks[{i}]: no id")
        elif cid not in CHECKS:
            unimplemented.append(cid)
        else:
            try:
                failures += [f"{cid}: {p}" for p in CHECKS[cid](items, given or Inputs())]
            except Exception as e:  # ruff: ignore[blind-except] - a gate check never crashes the gate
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
