"""Step 4 of a target-state agent run (docs/flow-discovery.md): rewrite each Decision's `suggestions`.

`suggest` expands each decision type's catalog `trigger` (`for_each`, `when`, `item_id`) into items and asks the
type's `Hook` for each item's fields; `apply` writes them into the Decisions and `changed` says what moved.
`target_state_agent` loops suggestions -> target state -> suggestions for at most `ROUNDS` rounds.
The run never writes `answers`.

Adding a decision type (#222 `runtime_profile`/`deployment`, #223 the identity group) is one `HOOKS` entry:
`Hook(suggest=...)`, plus `when=...` for its prose `when: data:` conditions. A type with no hook keeps the
suggestions its file already has.
"""

import re
from typing import TYPE_CHECKING, Any, NamedTuple

import yaml
from pydantic import ValidationError

from . import identity
from .extract import ExtractError, behaviors
from .models.current_state import ROUTE_PROTOCOLS
from .models.decisions import DecisionFile, DecisionItem, replacements
from .planner import PlanError, item_statuses, judgment_fields
from .workload_suggestions import deployment, runtime_profile, slug

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from .models import CurrentState, TargetState, TlaInfo

ROUNDS = 3


class Ctx:
    """What a suggestion reads.

    The TLA's inputs, the reference files, each Decision as it stands, and the target state built from them.
    """

    def __init__(
        self,
        info: TlaInfo,
        current: CurrentState,
        decisions: dict[str, DecisionFile],
        dtypes: dict[str, dict],
        reference: Path,
        target: TargetState,
        tla_dir: Path,
    ) -> None:
        self.tla_dir = tla_dir
        self.tla = info.tla
        self.info = info.model_dump(mode="json", by_alias=True, exclude_none=True)
        self.current = current.model_dump(mode="json", by_alias=True, exclude_none=True)
        self.target = target.model_dump(mode="json", by_alias=True, exclude_none=True)
        self.dtypes = dtypes
        self.reference = reference
        self.existing = {did: _dump(d.suggestions) for did, d in decisions.items()}
        self.by_hand = {i for d in decisions.values() for i, a in d.answers.items() if a.added_by_hand}
        self.answers: dict[str, dict] = {}  # decided items only, by item ID
        for d in decisions.values():
            done = {i for i, s in item_statuses(d).items() if s == "decided"}
            self.answers |= {i: a for i, a in _dump(d.answers).items() if i in done}
        self._files: dict[str, Any] = {}

    def decided(self, iid: str) -> dict:
        """The decided answer of item `iid`, `{}` when it is not decided."""
        return self.answers.get(iid, {})

    def of_type(self, did: str) -> dict[str, dict]:
        """The decided answers of decision type `did`, by item ID."""
        return {i: a for i, a in sorted(self.answers.items()) if i.startswith(f"{did}.")}

    def capabilities(self, disposition: str) -> dict[str, dict]:
        """The capabilities decided `disposition`, by capability id, with their answers."""
        prefix = "capability_disposition."
        decided = self.of_type("capability_disposition")
        return {i.removeprefix(prefix): a for i, a in decided.items() if a.get("disposition") == disposition}

    @property
    def platform(self) -> dict:
        """The target state's target_platform, environments and environment_mapping, each left out while pending."""
        fields = ("target_platform", "environments", "environment_mapping")
        return {k: self.target[k] for k in fields if self.target.get(k) not in (None, "pending_decision", "unknown")}

    def translate(self, current_envs: Any) -> list[str]:
        """The target environments that replace any of `current_envs`, in rollout order; `new` ones get none."""
        mapping = self.platform.get("environment_mapping") or {}
        envs = current_envs if isinstance(current_envs, list) else []
        return [t for t in self.platform.get("environments") or [] if mapping.get(t) in envs]

    def migrating(self, repo: str) -> bool:
        """Is `repo` decided will_migrate true?"""
        return self.decided(f"will_migrate.{repo}").get("will_migrate") is True

    def repos(self) -> dict[str, dict]:
        """current_state repositories that migrate."""
        repos = self.current.get("repositories") or {}
        return {r: v for r, v in repos.items() if self.migrating(r) and isinstance(v, dict)}

    def evidence(self, rel: str) -> str | None:
        """An evidence file's text by its path in the TLA's directory.

        None when missing, unreadable, not a regular file or outside the directory.
        """
        try:
            path = (self.tla_dir / rel).resolve()
            if not path.is_relative_to(self.tla_dir.resolve()) or not path.is_file():
                return None
            return path.read_text(encoding="utf-8")
        except OSError, ValueError:  # ValueError: bad UTF-8, or a NUL byte in the path
            return None

    def file(self, name: str) -> Any:
        """A reference file as parsed YAML, `{}` when missing or unreadable."""
        if name not in self._files:
            try:
                self._files[name] = yaml.safe_load((self.reference / name).read_text(encoding="utf-8")) or {}
            except OSError, yaml.YAMLError, UnicodeDecodeError:
                self._files[name] = {}
        return self._files[name]


Bound = dict[str, str]  # placeholder -> value, from for_each


class Hook(NamedTuple):
    """How one decision type's items get their fields.

    `suggest` gives one item's fields from its bindings (`{}` is "no suggestion"). `when` holds the type's prose
    conditions (`when: data:`, or a restriction its trigger description states). `more` adds items no `for_each`
    reaches, by item ID. Fields may carry `raised_by` (see `inputs`) for what the hook read beyond the trigger.
    """

    suggest: Callable[[Ctx, Bound], dict]
    when: Callable[[Ctx, Bound], bool] = lambda _c, _b: True
    more: Callable[[Ctx], dict[str, dict]] = lambda _c: {}


def suggest(ctx: Ctx) -> dict[str, dict[str, dict]]:
    """Every Decision's suggestions for these inputs, by decision type id then item ID."""
    out = {}
    for did, dtype in ctx.dtypes.items():
        hook = HOOKS.get(did)
        if hook is None:  # a decision type with no hook yet: its suggestions are left as written
            out[did] = ctx.existing.get(did, {})
            continue
        raised = expand(dtype, ctx, hook)
        items = {i: hook.suggest(ctx, bound) for i, (bound, _) in raised.items()}
        items |= {i: f for i, f in hook.more(ctx).items() if i not in items}
        out[did] = {
            i: _raised_by(ctx, did, i, _keep(ctx, did, i, f), raised[i][1] if i in raised else set())
            for i, f in sorted(items.items())
            if i not in ctx.by_hand
        }
    return out


def inputs(*names: str) -> dict:
    """A hook's `raised_by` for the item IDs and current_state or tla_info fields it read beyond the trigger."""
    return {"raised_by": {"inputs": list(names)}}


def _raised_by(ctx: Ctx, did: str, iid: str, fields: dict, trigger: set[str]) -> dict:
    """`fields` with `raised_by.inputs`: what the trigger and the hook read.

    A judgment item also keeps the evidence files its existing suggestion lists: the judgment skill may list
    evidence without overriding.
    """
    hook = fields.pop("raised_by", {}).get("inputs", [])
    listed = dig(ctx.existing, [did, iid, "raised_by", "inputs"]) if judgment_fields(iid) else None
    evidence = (
        [i for i in listed if isinstance(i, str) and i.startswith("evidence/")] if isinstance(listed, list) else []
    )
    return fields | {"raised_by": {"inputs": sorted({*trigger, *hook, *evidence})}}


def apply(decisions: dict[str, DecisionFile], new: dict[str, dict[str, dict]]) -> None:
    """Replace each Decision's `suggestions` with `new`'s; PlanError names a field no item has."""
    for did, items in new.items():
        decisions[did] = decisions[did].model_copy(
            update={"suggestions": {i: _item(did, i, f) for i, f in items.items()}}
        )


def _item(did: str, iid: str, fields: dict) -> DecisionItem:
    """A computed suggestion as a model; PlanError when a catalog value gives it a field no item has."""
    try:
        return DecisionItem.model_validate(fields)
    except ValidationError as e:
        lines = [f"decisions/{did}.json: suggestions: {iid}: {loc(x['loc'])}: {x['msg']}" for x in e.errors()]
        raise PlanError("\n".join(lines)) from None


def loc(loc: tuple) -> str:
    """A pydantic error location as a dotted path."""
    return ".".join(map(str, loc))


def changed(decisions: dict[str, DecisionFile], new: dict[str, dict[str, dict]]) -> list[str]:
    """The item IDs whose suggestion `new` adds, drops or changes."""
    out = set()
    for did, items in new.items():
        old = _dump(decisions[did].suggestions)
        out |= {i for i in old.keys() | items.keys() if old.get(i) != items.get(i)}
    return sorted(out)


def _keep(ctx: Ctx, did: str, iid: str, fields: dict) -> dict:
    """The override rule: a judgment field keeps its existing value when that suggestion has a `reason`.

    Not when another needed configuration requires this one: then it is needed, and the override is dropped.
    """
    keep = judgment_fields(iid)
    old = ctx.existing.get(did, {}).get(iid, {})
    if not keep or "reason" not in old or str(fields.get("rationale", "")).startswith(REQUIRED):
        return fields
    return fields | {k: old[k] for k in (*keep, "reason") if k in old}


def _dump(items: dict[str, DecisionItem]) -> dict[str, dict]:
    return {i: x.model_dump(mode="json", by_alias=True, exclude_none=True) for i, x in items.items()}


# --- trigger expander ---


def expand(dtype: Any, ctx: Ctx, hook: Hook) -> dict[str, tuple[Bound, set[str]]]:
    """Item ID -> (bindings, inputs) for every item the type's `trigger` raises. A malformed trigger raises none.

    The inputs are the current_state and tla_info members and the decided item IDs the trigger read, over every
    binding that raises the item (one capability in two repositories is one item).
    """
    trigger = dtype.get("trigger") if isinstance(dtype, dict) else None
    if not isinstance(trigger, dict) or not isinstance(trigger.get("for_each"), str):
        return {}
    when = trigger.get("when") or []
    sources = [s.strip() for s in trigger["for_each"].split(" x ")]
    combos: list[Bound] = [{}]
    for source in sources:
        combos = [c | bound for c in combos for bound in _source(source, ctx)]
    out: dict[str, tuple[Bound, set[str]]] = {}
    for bound in combos:
        iid = _format(trigger.get("item_id"), bound | {"tla": ctx.tla})
        if (
            iid
            and isinstance(when, list)
            and all(_holds(w, bound, ctx) for w in when)
            and (iid in out or hook.when(ctx, bound))
        ):
            seen = {i for s in sources for i in _source_inputs(s, bound, ctx)}
            seen |= {i for w in when if (i := _waits_on(w, bound, ctx))}
            out.setdefault(iid, (bound, set()))[1].update(seen)
    return out


def _source_inputs(source: str, bound: Bound, ctx: Ctx) -> list[str]:
    """What one `for_each` source read for `bound`.

    Its current_state or tla_info member, or the decided item IDs
    of a decision type source. Reference files are not inputs.
    """
    path, _, name = source.partition(" as ")
    head = path.split(".")[0]
    if head in ("current_state", "tla_info"):
        return [f"{_format(path, bound)}.{bound[name]}"]
    return [] if source == "tla" or "#" in path else list(ctx.of_type(head))


def _waits_on(cond: Any, bound: Bound, ctx: Ctx) -> str | None:
    """The item ID a `decided:` condition reads, None for a `data:` one."""
    d = cond.get("decided") if isinstance(cond, dict) else None
    return _format(d.get("item"), bound | {"tla": ctx.tla}) if isinstance(d, dict) else None


def _source(source: str, ctx: Ctx) -> list[Bound]:
    """The bindings one `for_each` source gives: `tla`, `<path> as <name>`, `<file>#<path> as <name>`."""
    if source == "tla":
        return [{}]
    path, _, name = source.partition(" as ")
    if "#" in path:
        file, _, inner = path.partition("#")
        root, tokens = ctx.file(file), inner.split(".")
    else:
        head, *tokens = path.split(".")
        root = {"tla_info": ctx.info, "current_state": ctx.current}.get(head, list(ctx.of_type(head).values()))
    out = []
    for value, bound in _walk(root, tokens, {}):
        if isinstance(value, dict):
            members = list(value)
        elif isinstance(value, list):
            members = [m.get(name) if isinstance(m, dict) else m for m in value]
        else:
            members = [value]
        out += [bound | {name: m} for m in members if isinstance(m, str)]
    return out


def _walk(value: Any, tokens: list[str], bound: Bound) -> Iterator[tuple[Any, Bound]]:
    """The values at `tokens` under `value`, with their bindings.

    `{x}` binds each map key to x, `*` takes every member, and a field name on a list of records reads it from
    each record.
    """
    if not tokens:
        yield value, bound
        return
    t, rest = tokens[0], tokens[1:]
    if t == "*":
        for v in value.values() if isinstance(value, dict) else value if isinstance(value, list) else []:
            yield from _walk(v, rest, bound)
    elif isinstance(value, list):
        for v in value:
            yield from _walk(v, tokens, bound)
    elif isinstance(value, dict) and t.startswith("{"):
        for k, v in value.items():
            yield from _walk(v, rest, bound | {t[1:-1]: k})
    elif isinstance(value, dict) and t in value:
        yield from _walk(value[t], rest, bound)


def _format(template: Any, bound: Bound) -> str | None:
    """Fill an item ID template; None when a placeholder has no value."""
    if not isinstance(template, str):
        return None

    def fill(m: re.Match) -> str:
        name = m[1]
        slugged = re.fullmatch(r"slug\((\w+)\)", name)
        value = bound.get(slugged[1] if slugged else name)
        if value is None:
            raise KeyError(name)
        return slug(value) if slugged else value

    try:
        return re.sub(r"\{([^}]*)\}", fill, template)
    except KeyError:
        return None


def _holds(cond: Any, bound: Bound, ctx: Ctx) -> bool:
    """One `when` condition: `decided:` reads the answers; `data:` is prose, held by the type's `Hook.when`."""
    if not isinstance(cond, dict):
        return False
    if "data" in cond:
        return True
    d = cond.get("decided")
    if not isinstance(d, dict):
        return False
    answer = ctx.decided(_format(d.get("item"), bound | {"tla": ctx.tla}) or "")
    field = d.get("field")
    return field in answer and ("equals" not in d or answer[field] == d["equals"])


# --- the decision types ---


def _target_platform(ctx: Ctx, _b: Bound) -> dict:
    envs = [e for e in ctx.current.get("environments") or [] if isinstance(e, str)]
    out: dict[str, Any] = {"target_platform": "ckp"} | inputs("current_state.environments")
    aliases = dig(ctx.file("environment-aliases.yaml"), ["aliases"])
    aliases = aliases if isinstance(aliases, dict) else {}
    mapping = {t: e for e in envs if isinstance(t := aliases.get(e), str)}
    # an unlisted name, or two names for one target, would drop an environment: a person answers
    return out | (
        {"environments": list(mapping), "environment_mapping": mapping} if len(mapping) == len(envs) > 0 else {}
    )


def _business_unit(ctx: Ctx, _b: Bound) -> dict:
    abbr = ctx.info.get("business_unit_abbr")
    found = {"business_unit_abbr": abbr} if isinstance(abbr, str) and abbr != "unknown" else {}
    return found | inputs("tla_info.business_unit_abbr")


def _ckp_cluster(ctx: Ctx, bound: Bound) -> dict:
    """The candidate cluster when there is exactly one."""
    bu = ctx.decided(f"business_unit.{ctx.tla}").get("business_unit_abbr")
    candidates = dig(ctx.file("networks.yaml"), ["ckp_cluster", bu, bound["environment"]])
    names = [c.get("name") for c in candidates if isinstance(c, dict)] if isinstance(candidates, list) else []
    return {"ckp_cluster": names[0]} if len(names) == 1 and isinstance(names[0], str) else {}


def _config(ctx: Ctx, bound: Bound) -> dict:
    """A discovered config key: its destination by secrecy and kind, or `remove` when every consumer retires."""
    repo, name = bound["repository"], bound["name"]
    items = dig(ctx.current, ["repositories", repo, "config_items"])
    rec = (
        next((i for i in items if isinstance(i, dict) and i.get("name") == name), {})
        if isinstance(items, list)
        else {}
    )
    out: dict[str, Any] = {"is_new": False, "repository": repo, "name": name}
    if envs := ctx.translate(rec.get("environments")):
        out["environments"] = envs
    if config_removable(rec.get("consumers"), set(ctx.capabilities("retire"))):
        out |= {"destination": "remove"} | inputs(
            *(f"capability_disposition.{c['capability']}" for c in rec["consumers"])
        )
    elif rec.get("is_secret") is True:
        out["destination"] = "key_vault_secret"
    elif rec.get("is_secret") is False:
        out["destination"] = "app_config" if rec.get("kind") == "config_server" else "helm_value"
    return out


def _contract_settings(ctx: Ctx) -> dict[str, dict]:
    """New config items for the required settings of each decided `replace` mechanism's contract.

    One per migrating repository that has the capability. The catalog's config suggestion narrows directory_lookup
    to repositories with a decided approved lookup, and adds client_id for a user_assigned calling identity.
    """
    envs = ctx.platform.get("environments")
    if not envs:
        return {}
    out = {}
    replaced = [
        (cap, mech)
        for cap, answer in ctx.capabilities("replace").items()
        for mech in replacements(cap, answer.get("mechanism"), answer.get("routes"))
    ]
    for cap, mech in replaced:
        settings = dig(ctx.file("capabilities.yaml"), ["contracts", cap, mech])
        extra = {"client_id"} if cap == "directory_lookup" and identity.user_assigned(ctx) else set()
        names = [
            s["setting"]
            for s in (settings if isinstance(settings, list) else [])
            if isinstance(s, dict)
            and isinstance(s.get("setting"), str)
            and (s.get("required") is True or s["setting"] in extra)
        ]
        for repo, r in ctx.repos().items():
            caps = r.get("capabilities")
            caps = caps if isinstance(caps, list) else []
            if not any(isinstance(c, dict) and c.get("capability") == cap for c in caps):
                continue
            lookups = identity.lookups(ctx, repo) if cap == "directory_lookup" else []
            if cap == "directory_lookup" and not lookups:
                continue
            read = [f"capability_disposition.{cap}", f"current_state.repositories.{repo}.capabilities", *lookups]
            read += [f"target_platform.{ctx.tla}"] + ([f"graph_access.{ctx.tla}"] if extra else [])
            for name in names:
                out[f"config.{repo}.{name}"] = {
                    "is_new": True,
                    "repository": repo,
                    "name": name,
                    "environments": envs,
                    "reason": f"required by the {mech} contract of the {cap} capability",
                } | inputs(*read)
    return out


def _capability_disposition(ctx: Ctx, bound: Bound) -> dict:
    s = dig(ctx.file("capabilities.yaml"), ["capabilities", bound["capability"], "suggestion"])
    s = dict(s) if isinstance(s, dict) else {}
    if bound["capability"] == "edge_routing" and s.get("disposition") == "replace":
        return _edge_routes(ctx, s)
    return s


EDGE_REPORT = "evidence/capability-edge-routing.md"


def _edge_routes(ctx: Ctx, catalog: dict) -> dict:
    """One mechanism per inbound route, and what the old edge does that no route's mechanism does (#269).

    A route is an inbound HTTP integration, or one whose protocol is `unknown`.
    Its target is the integration's first repository and its caller the `counterparty`.
    With no route there is no mechanism to suggest.
    """
    repos = ctx.current.get("repositories") or {}
    web = {r for r, v in repos.items() if dig(v, ["description", "type"]) == "web_frontend"}
    inbound = [
        i
        for i in ctx.current.get("integrations") or []
        if i["direction"] == "inbound" and i["protocol"].lower() in ROUTE_PROTOCOLS
    ]
    for i in inbound:
        if not i["repositories_affected"]:
            raise PlanError(f"current_state.integrations: {i['name']!r} has no repositories_affected to route to")
    # an API with any caller that is a user interface or isn't this TLA's is reached through APIM
    shared = {
        i["repositories_affected"][0] for i in inbound if i["counterparty"] in web or i["counterparty"] not in repos
    }
    routes: dict[str, str] = {}
    first: dict[str, tuple[str, str]] = {}  # route -> (name, target) of the record that made it
    for i in inbound:
        key, target = slug(i["name"]), i["repositories_affected"][0]
        mech = "kubernetes_ingress" if target in web else "central_apim" if target in shared else "cluster_internal"
        name, other = first.setdefault(key, (i["name"], target))
        if other != target:  # one target has one mechanism, so equal targets lose nothing
            raise PlanError(
                f"current_state.integrations: {name!r} and {i['name']!r} are both route {key!r}; rename one"
            )
        routes[key] = mech
    out: dict[str, Any] = {k: v for k, v in catalog.items() if k != "mechanism"}  # one per route, never one for all
    if routes:
        out["routes"] = routes
    read = [f"current_state.integrations.{i['name']}" for i in inbound]
    if report := ctx.evidence(EDGE_REPORT):
        try:
            left = behaviors(EDGE_REPORT, report)
        except ExtractError as e:
            raise PlanError("\n".join(e.problems)) from None
        if left:
            out["not_covered"] = left
            read.append(EDGE_REPORT)
    return out | inputs(*read)


def _directory_key_lookups(ctx: Ctx) -> list[str]:
    """identity_crosswalk's `data:`, as the migrating repositories' lookups that consume the old directory key.

    ponytail: the old directory key is objectGUID (reference/ldap-entra-reference.md).
    """
    out = []
    for repo, r in ctx.repos().items():
        lookups = r.get("ldap_lookups")
        for lookup in lookups if isinstance(lookups, list) else []:
            consumed = lookup.get("attributes_consumed") if isinstance(lookup, dict) else None
            if isinstance(consumed, list) and "objectGUID" in consumed:
                out.append(f"current_state.repositories.{repo}.ldap_lookups.{lookup.get('name')}")
    return out


def _external_user_resources(ctx: Ctx) -> list[str]:
    """external_user_identity's `data:`, as the migrating authorization resources with caller_type external_user."""
    out = []
    for repo, r in ctx.repos().items():
        resources = dig(r, ["authorization", "resources"])
        for res in resources if isinstance(resources, list) else []:
            actions = res.get("actions") if isinstance(res, dict) else None
            if any(isinstance(a, dict) and a.get("caller_type") == "external_user" for a in actions or []):
                out.append(f"current_state.repositories.{repo}.authorization.resources.{res.get('resource')}")
    return out


def _migrations(ctx: Ctx) -> list[str]:
    """The target_service of every data_storage item decided `migrate`, lowercased."""
    decided = ctx.of_type("data_storage").values()
    return [str(a.get("target_service", "")).lower() for a in decided if a.get("disposition") == "migrate"]


def _migrates_to(ctx: Ctx, *names: str) -> bool:
    """Is some data_storage item decided `migrate` with a target_service naming one of `names`?"""
    return any(n in service for service in _migrations(ctx) for n in names)


MIGRATION_ONLY = "migration only: the migration method for data stores decided migrate"
# The mechanical `suggested_needed_when` clauses in reference/infrastructure-configurations.yaml, with the rationale
# when the clause holds and when it does not. A configuration with no clause (judgment, or "only through requires")
# is needed only through another's `requires`, or a kept judgment.
NEEDED_WHEN: dict[str, tuple[Callable[[Ctx], bool], str, str]] = {
    "core": (lambda _c: True, "always needed: holds the Key Vault for key_vault_secrets", ""),
    "aks": (
        lambda c: c.platform.get("target_platform") == "ckp",
        "target_platform is ckp",
        "target_platform is not ckp",
    ),
    "aca": (
        lambda c: c.platform.get("target_platform") == "aca",
        "target_platform is aca",
        "target_platform is not aca",
    ),
    "postgres": (
        lambda c: _migrates_to(c, "postgres"),
        "a data_storage item migrates to PostgreSQL",
        "no data_storage item migrates to PostgreSQL",
    ),
    "mssql": (
        lambda c: _migrates_to(c, "sql server", "mssql", "azure sql"),
        "a data_storage item migrates to SQL Server",
        "no data_storage item migrates to SQL Server",
    ),
    "windows_vm": (lambda c: bool(_migrations(c)), MIGRATION_ONLY, "no data_storage item is decided migrate"),
    "data_factory": (lambda c: bool(_migrations(c)), MIGRATION_ONLY, "no data_storage item is decided migrate"),
}
NOT_NEEDED = {  # the default rationale of the configurations with no mechanical clause
    "storage": "no evidence of blob or file storage",
    "apim": "no evidence calls for a dedicated APIM",
}
REQUIRED = "required by "


def _infrastructure(ctx: Ctx, bound: Bound) -> dict:
    """`needed` from the configuration's own clause or a kept judgment, then everything in a needed one's requires.

    A configuration another needed one requires is needed even over a kept judgment of `needed: false`.
    """
    configs = dig(ctx.file("infrastructure-configurations.yaml"), ["configurations"])
    configs = configs if isinstance(configs, dict) else {}
    needed_here = set()
    for name in configs:
        old = dig(ctx.existing, ["infrastructure_configurations", f"infrastructure_configurations.{name}"]) or {}
        if judgment_fields(f"infrastructure_configurations.{name}") and "reason" in old:
            needed = old.get("needed") is True
        else:
            needed = name in NEEDED_WHEN and NEEDED_WHEN[name][0](ctx)
        if needed:
            needed_here.add(name)
    required_by: dict[str, set[str]] = {}
    todo = list(needed_here)
    while todo:
        name = todo.pop()
        requires = dig(configs, [name, "requires"])
        for r in requires if isinstance(requires, list) else []:
            if isinstance(r, str):
                if r not in needed_here and r not in required_by:
                    todo.append(r)
                required_by.setdefault(r, set()).add(name)
    name = bound["configuration"]
    read = inputs(*ctx.of_type("data_storage"))
    _, why, why_not = NEEDED_WHEN.get(name, (None, "needed", NOT_NEEDED.get(name, "")))
    if name in needed_here:
        return {"needed": True, "rationale": why} | read
    if name in required_by:
        return {"needed": True, "rationale": REQUIRED + ", ".join(sorted(required_by[name]))} | read
    return {"needed": False, "rationale": f"not needed: {why_not or 'no needed configuration requires it'}"} | read


def _data_store_here(ctx: Ctx, bound: Bound) -> bool:
    """data_storage's description: an item only where the target environment replaces the store's environment."""
    current = (ctx.platform.get("environment_mapping") or {}).get(bound["environment"])
    stores = ctx.current.get("data_storage") or []
    return any(
        isinstance(s, dict) and s.get("name") == bound["name"] and dig(s, ["hosting", "environment"]) == current
        for s in stores
    )


def _integration(ctx: Ctx, bound: Bound) -> dict:
    """The current_state integration record `bound` names, `{}` when there is none."""
    recs = ctx.current.get("integrations") or []
    return next((i for i in recs if isinstance(i, dict) and i.get("name") == bound["name"]), {})


def _integrations(ctx: Ctx, bound: Bound) -> dict:
    """keep, with the current destinations copied across environment_mapping."""
    current = _integration(ctx, bound).get("destinations")
    current = current if isinstance(current, dict) else {}
    mapping = ctx.platform.get("environment_mapping") or {}
    return {"disposition": "keep", "destinations": {t: current[c] for t, c in mapping.items() if c in current}}


REPOSITORY_LISTING = "evidence/inventory-repositories.md"


def _will_migrate(ctx: Ctx, bound: Bound) -> dict:
    """Suggest true for a repository the documents name, false for one only the listing found.

    The documents (SDD, CMDB record) are tla_info's sources other than the listing. Until the listing is a source,
    every repository came from them. An unreadable document might name the repository, so it leaves no answer.
    """
    create = {"mirror_repo_url": "create"}
    sources = ctx.info["meta"].get("sources") or {}
    if REPOSITORY_LISTING not in sources:
        return {"will_migrate": True} | create
    documents = sorted(s for s in sources if s != REPOSITORY_LISTING)
    texts = [ctx.evidence(d) for d in documents]
    name = re.compile(rf"(?<![\w-]){re.escape(bound['repository'])}(?![\w-])", re.IGNORECASE)
    if any(name.search(t) for t in texts if t):
        return {"will_migrate": True} | create | inputs(*documents)
    if not texts or None in texts:
        return create | inputs(*documents)
    reason = "Not in the SDD. Only the organization's repository listing found it."
    return {"will_migrate": False, "reason": reason} | inputs(*documents)


HOOKS: dict[str, Hook] = {
    "will_migrate": Hook(_will_migrate),
    "target_platform": Hook(_target_platform),
    "business_unit": Hook(_business_unit),
    "ckp_cluster": Hook(_ckp_cluster),
    "config": Hook(_config, more=_contract_settings),
    "capability_disposition": Hook(_capability_disposition),
    "identity_crosswalk": Hook(
        lambda c, _b: inputs(*_directory_key_lookups(c)), when=lambda c, _b: bool(_directory_key_lookups(c))
    ),
    "external_user_identity": Hook(
        lambda c, _b: inputs(*_external_user_resources(c)), when=lambda c, _b: bool(_external_user_resources(c))
    ),
    "infrastructure_configurations": Hook(_infrastructure),
    "data_storage": Hook(lambda _c, _b: {"disposition": "migrate"}, when=_data_store_here),
    "integrations": Hook(_integrations, when=lambda c, b: not _integration(c, b).get("own_route")),
    "ldap_attributes": Hook(identity.ldap_attribute),
    "graph_access": Hook(identity.graph_access, when=identity.has_lookup),
    "app_roles": Hook(identity.app_role),
    "token_contract": Hook(identity.token_contract, when=identity.serves_api),
    "runtime_profile": Hook(runtime_profile),
    "deployment": Hook(deployment),
}


def config_removable(consumers: Any, retiring: set[str]) -> bool:
    """The `remove` rule for a config item: at least one consumer, and every consumer's capability retiring.

    `consumers` is a current_state config item's `consumers`; `retiring` the capability ids decided `retire`.
    A consumer with no capability, and anything that is not a list of mappings, blocks the suggestion.
    """
    return (
        isinstance(consumers, list)
        and bool(consumers)
        and all(isinstance(c, dict) and c.get("capability") in retiring for c in consumers)
    )


def dig(value: Any, keys: list[Any]) -> Any:
    """The value at `keys` under nested mappings, None when any key is missing or a parent is not a mapping."""
    for k in keys:
        if not isinstance(value, dict) or k not in value:
            return None
        value = value[k]
    return value
