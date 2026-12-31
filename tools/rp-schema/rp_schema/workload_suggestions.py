"""The `runtime_profile` and `deployment` suggestions (#222), plugged into `suggestions.HOOKS`.

Both read current_state for the current environment that the decided `environment_mapping` names; an environment
mapped to `new` (or to nothing current_state records) gets no suggestion.
"""

import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .suggestions import Bound, Ctx


def _current(ctx: Ctx, bound: Bound, section: str) -> tuple[Any, Any]:
    """(current environment, the `section` record of the item's repository there); the record is None if absent."""
    env = (ctx.platform.get("environment_mapping") or {}).get(bound["environment"])
    by_env = ctx.current.get(section)
    by_repo = by_env.get(env) if isinstance(by_env, dict) and isinstance(env, str) else None
    return env, by_repo.get(bound["repository"]) if isinstance(by_repo, dict) else None


SIZING = {"instances": "instances", "cpu": "cpu", "memory": "memory", "storage": "disk_quota"}  # target <- current


def runtime_profile(ctx: Ctx, bound: Bound) -> dict:
    """Instances, cpu, memory and disk_quota (as storage) copied from current_state.

    An undeclared cpu or disk takes its reference/default-sizing.yaml default; anything else `unknown` is left out.
    Both are noted in assumptions.
    """
    env, rec = _current(ctx, bound, "runtime_profile")
    if not isinstance(rec, dict):
        return {}
    out = {k: rec[src] for k, src in SIZING.items() if src in rec and rec[src] != "unknown"}
    defaults = _defaults(ctx, bound["repository"])
    used = {k: v for k, v in defaults.items() if k not in out}
    notes = [f"Sized from current_state.runtime_profile {env}.{bound['repository']}."]
    notes += [f"{k} is unknown there." for k, src in SIZING.items() if rec.get(src) == "unknown" and k not in used]
    if isinstance(rec.get("assumptions"), str):
        notes.append(rec["assumptions"])
    if "storage" in used:
        notes.append("storage is Cloud Foundry's default disk quota.")
    if "cpu" in used:
        notes.append("No CPU is declared, so cpu is a default guess to compare with measured use.")
    out |= used
    read = {"raised_by": {"inputs": [f"current_state.runtime_profile.{env}.{bound['repository']}"]}}
    return out | {"assumptions": " ".join(notes)} | read


def _defaults(ctx: Ctx, repo: str) -> dict[str, str]:
    """The reference file's storage and cpu defaults for `repo`; no cpu unless it is a Java service or static site."""
    file = _mapping(ctx.file("default-sizing.yaml"))
    description = _mapping(_mapping(_mapping(ctx.current.get("repositories")).get(repo)).get("description"))
    kind = None
    if re.match(r"java(?!script)", str(description.get("runtime")), re.IGNORECASE):
        kind = "java_service"
    elif description.get("type") == "web_frontend":
        kind = "static_site"
    found = {"storage": file.get("disk"), "cpu": _mapping(file.get("cpu")).get(kind)}
    return {k: v for k, v in found.items() if isinstance(v, str) and v}


PORT = 8080
CHECK = ("http_endpoint", "invocation_timeout", "interval", "timeout")  # the health check settings a process overrides


def deployment(ctx: Ctx, bound: Bound) -> dict:
    """One workload per process of each manifest app, per reference/pcf-to-k8s-mapping.yaml.

    ponytail: the mapping's rules are prose, so they and its pcf_default values are coded here, not read.
    """
    env, apps = _current(ctx, bound, "deployment")
    behavior = _mapping(
        _mapping(_mapping(ctx.current.get("repositories")).get(bound["repository"])).get("runtime_behavior")
    )
    found = {  # probes evident in the code: http on the port and path found
        k.removesuffix("_probe"): {"type": "http", "port": v["port"], "path": v["path"]}
        for k, v in behavior.items()
        if isinstance(v, dict) and isinstance(v.get("port"), int) and isinstance(v.get("path"), str)
    }
    # ponytail: code probes are taken to serve the web process only; a worker runs other code paths
    out = [
        _workload(a, p, found if p["type"] == "web" else {})
        for a in _list(apps)
        if isinstance(a, dict) and isinstance(a.get("app_name"), str)
        for p in _list(a.get("processes") or [{"type": "web"}])
        if isinstance(p, dict) and isinstance(p.get("type"), str)
    ]
    read = [f"current_state.deployment.{env}.{bound['repository']}"]
    read += [f"current_state.repositories.{bound['repository']}.runtime_behavior"] if found else []
    return ({"workloads": out} if out else {}) | {"raised_by": {"inputs": read}}


def _workload(app: dict, process: dict, found: dict) -> dict:
    kind = process["type"]
    name = slug(f"{app['app_name']} {kind}" if kind != "web" else app["app_name"])
    w: dict[str, Any] = {"name": name, "process_type": kind, "image": "pending_decision"}
    command = process.get("command", app.get("command"))
    if isinstance(command, str):
        w |= {"command": ["/bin/sh", "-c"], "args": [command]}
    check = _mapping(app.get("health_check")) | {k: process[k] for k in CHECK if k in process}
    if "health_check_type" in process:
        check["type"] = process["health_check_type"]
    probes = _probes(check, _mapping(app.get("readiness_health_check"))) | found
    w["ports"] = sorted({PORT} | {p["port"] for p in probes.values()})
    if probes:
        w["probes"] = probes
    if kind == "web" and app.get("no_route") is not True and (ingress := _ingress(app.get("routes"))):
        w["ingress"] = ingress
    meta = _mapping(app.get("metadata"))
    labels, annotations = _mapping(meta.get("labels")), _mapping(meta.get("annotations"))
    good = {k: v for k, v in labels.items() if isinstance(v, str) and LABEL.fullmatch(v)}
    annotations = annotations | {k: v for k, v in labels.items() if k not in good}
    return w | ({"labels": good} if good else {}) | ({"annotations": annotations} if annotations else {})


LABEL = re.compile(r"(?=.{0,63}$)([A-Za-z0-9]([-A-Za-z0-9_.]*[A-Za-z0-9])?)?")  # a Kubernetes label value


def _ingress(routes: Any) -> dict:
    """The first http route as host, path and the container port; tcp routes are needs_decision.

    ponytail: one ingress per workload (the catalog's shape), so later routes and the http2 annotation, whose key
    depends on the ingress controller, are left to the human.
    """
    for r in routes if isinstance(routes, list) else []:
        if isinstance(r, dict) and isinstance(r.get("route"), str) and r.get("protocol") != "tcp":
            host, slash, path = r["route"].partition("/")
            return {"host": host, "service_port": PORT} | ({"path": slash + path} if slash else {})
    return {}


def _probes(check: dict, readiness: dict) -> dict:
    """Liveness from the health check, readiness from it with the readiness overrides, startup from `timeout`."""
    kind = check.get("type", "port")
    out = {}
    if live := _probe(kind, check):
        out["liveness"] = live
        timeout = check.get("timeout", 60)
        startup = {k: v for k, v in live.items() if k in ("type", "port", "path")}
        out["startup"] = startup | {"period_seconds": 10, "failure_threshold": -(-timeout // 10)}
    ready_kind = readiness.get("type") if readiness.get("type") in ("http", "port") else kind
    if ready := _probe(ready_kind, {"http_endpoint": check.get("http_endpoint")} | readiness):
        out["readiness"] = ready
    return out


def _probe(kind: Any, settings: dict) -> dict | None:
    """An http or tcp probe on the container port; None for `process` (needs_decision) or an unknown type."""
    if kind == "http":
        path = settings.get("http_endpoint")
        out = {"type": "http", "port": PORT, "path": path if isinstance(path, str) else "/"}
    elif kind == "port":
        out = {"type": "tcp", "port": PORT}
    else:
        return None
    for field, key in (("timeout_seconds", "invocation_timeout"), ("period_seconds", "interval")):
        if isinstance(settings.get(key), int) and settings[key] >= 1:
            out[field] = settings[key]
    return out


def _mapping(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _list(value: Any) -> list:
    return value if isinstance(value, list) else []


def slug(name: str) -> str:
    """`name` in lowercase kebab case: the item ID and workload name form."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
