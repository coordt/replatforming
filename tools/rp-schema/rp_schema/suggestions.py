"""Step 4 of a target-state agent run (docs/flow-discovery.md): rewrite each Decision's `suggestions`.

`suggest` expands each decision type's catalog `trigger` (`for_each`, `when`, `item_id`) into items and asks the
type's `Hook` for each item's fields. `settle` loops that until nothing changes, for at most `ROUNDS` rounds.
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
from .models.decisions import DecisionFile, DecisionItem
from .planner import PlanError, item_statuses
from .workload_suggestions import deployment, runtime_profile

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from .models import CurrentState, TlaInfo

ROUNDS = 3
# The catalog clauses that need judgment over evidence (#220). The code writes the default; an existing suggestion
# with a `reason` keeps its value for these fields. Keyed by item ID, else by decision type id.
JUDGMENT = {
    "target_platform": {"target_platform"},
    "business_unit": {"business_unit_abbr"},
    "infrastructure_configurations.storage": {"needed", "rationale"},
    "infrastructure_configurations.apim": {"needed", "rationale"},
}
KEPT = ("reason", "raised_by")  # what the judgment skill writes alongside a kept value


class Ctx:
    """What a suggestion reads: the TLA's inputs, the reference files, and each Decision as it stands."""

    def __init__(
        self,
        info: TlaInfo,
        current: CurrentState,
        decisions: dict[str, DecisionFile],
        dtypes: dict[str, dict],
        reference: Path,
    ) -> None:
        self.tla = info.tla
        self.info = info.model_dump(mode="json", by_alias=True, exclude_none=True)
        self.current = current.model_dump(mode="json", by_alias=True, exclude_none=True)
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

    def of_type(self, did: str) -> list[dict]:
        """The decided answers of decision type `did`."""
        return [a for i, a in sorted(self.answers.items()) if i.startswith(f"{did}.")]

    @property
    def platform(self) -> dict:
        """The decided target_platform answer, `{}` until decided."""
        return self.decided(f"target_platform.{self.tla}")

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
    reaches, by item ID.
    """

    suggest: Callable[[Ctx, Bound], dict]
    when: Callable[[Ctx, Bound], bool] = lambda _c, _b: True
    more: Callable[[Ctx], dict[str, dict]] = lambda _c: {}


def suggest(ctx: Ctx) -> dict[str, dict[str, dict]]:
    """Every Decision's suggestions for these inputs, by decision type id then item ID."""
    out = {}
    for did, dtype in ctx.dtypes.items():
        hook = HOOKS.get(did)
        if hook is None:  # ponytail: #222 and #223 add these types' hooks
            out[did] = ctx.existing.get(did, {})
            continue
        items = {i: hook.suggest(ctx, b) for i, b in expand(dtype, ctx, hook).items()}
        items |= {i: f for i, f in hook.more(ctx).items() if i not in items}
        out[did] = {i: _keep(ctx, did, i, f) for i, f in sorted(items.items()) if i not in ctx.by_hand}
    return out


def settle(
    info: TlaInfo, current: CurrentState, decisions: dict[str, DecisionFile], dtypes: dict[str, dict], reference: Path
) -> list[str]:
    """Rewrite `decisions`' suggestions until they stop changing, for at most `ROUNDS` rounds.

    Returns the item IDs still changing when the cap is hit, `[]` once settled.
    ponytail: suggestions read the target state only through answers, so a round rebuilds no target_state;
    the caller builds it once from the settled Decisions.
    """
    for _ in range(ROUNDS):
        new = suggest(Ctx(info, current, decisions, dtypes, reference))
        if not _changed(decisions, new):
            return []
        for did, items in new.items():
            decisions[did] = decisions[did].model_copy(
                update={"suggestions": {i: _item(did, i, f) for i, f in items.items()}}
            )
    return _changed(decisions, suggest(Ctx(info, current, decisions, dtypes, reference)))


def _item(did: str, iid: str, fields: dict) -> DecisionItem:
    """A computed suggestion as a model; PlanError when a catalog value gives it a field no item has."""
    try:
        return DecisionItem.model_validate(fields)
    except ValidationError as e:
        lines = [f"decisions/{did}.json: suggestions: {iid}: {_loc(x['loc'])}: {x['msg']}" for x in e.errors()]
        raise PlanError("\n".join(lines)) from None


def _loc(loc: tuple) -> str:
    return ".".join(map(str, loc))


def _changed(decisions: dict[str, DecisionFile], new: dict[str, dict[str, dict]]) -> list[str]:
    out = set()
    for did, items in new.items():
        old = _dump(decisions[did].suggestions)
        out |= {i for i in old.keys() | items.keys() if old.get(i) != items.get(i)}
    return sorted(out)


def _keep(ctx: Ctx, did: str, iid: str, fields: dict) -> dict:
    """The override rule: a judgment field keeps its existing value when that suggestion has a `reason`."""
    keep = JUDGMENT.get(iid) or JUDGMENT.get(did)
    old = ctx.existing.get(did, {}).get(iid, {})
    if not keep or "reason" not in old:
        return fields
    return fields | {k: old[k] for k in (*keep, *KEPT) if k in old}


def _dump(items: dict[str, DecisionItem]) -> dict[str, dict]:
    return {i: x.model_dump(mode="json", by_alias=True, exclude_none=True) for i, x in items.items()}


# --- trigger expander ---


def expand(dtype: Any, ctx: Ctx, hook: Hook) -> dict[str, Bound]:
    """Item ID -> bindings for every item the type's `trigger` raises. A malformed trigger raises none."""
    trigger = dtype.get("trigger") if isinstance(dtype, dict) else None
    if not isinstance(trigger, dict) or not isinstance(trigger.get("for_each"), str):
        return {}
    when = trigger.get("when") or []
    combos: list[Bound] = [{}]
    for source in trigger["for_each"].split(" x "):
        combos = [c | b for c in combos for b in _source(source.strip(), ctx)]
    out: dict[str, Bound] = {}
    for b in combos:
        iid = _format(trigger.get("item_id"), b | {"tla": ctx.tla})
        if (
            iid
            and iid not in out
            and isinstance(when, list)
            and all(_holds(w, b, ctx) for w in when)
            and hook.when(ctx, b)
        ):
            out[iid] = b
    return out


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
        root = {"tla_info": ctx.info, "current_state": ctx.current}.get(head, ctx.of_type(head))
    out = []
    for value, b in _walk(root, tokens, {}):
        if isinstance(value, dict):
            members = list(value)
        elif isinstance(value, list):
            members = [m.get(name) if isinstance(m, dict) else m for m in value]
        else:
            members = [value]
        out += [b | {name: m} for m in members if isinstance(m, str)]
    return out


def _walk(value: Any, tokens: list[str], b: Bound) -> Iterator[tuple[Any, Bound]]:
    """The values at `tokens` under `value`, with their bindings.

    `{x}` binds each map key to x, `*` takes every member, and a field name on a list of records reads it from
    each record.
    """
    if not tokens:
        yield value, b
        return
    t, rest = tokens[0], tokens[1:]
    if t == "*":
        for v in value.values() if isinstance(value, dict) else value if isinstance(value, list) else []:
            yield from _walk(v, rest, b)
    elif isinstance(value, list):
        for v in value:
            yield from _walk(v, tokens, b)
    elif isinstance(value, dict) and t.startswith("{"):
        for k, v in value.items():
            yield from _walk(v, rest, b | {t[1:-1]: k})
    elif isinstance(value, dict) and t in value:
        yield from _walk(value[t], rest, b)


def _format(template: Any, b: Bound) -> str | None:
    """Fill an item ID template; None when a placeholder has no value."""
    if not isinstance(template, str):
        return None

    def fill(m: re.Match) -> str:
        name = m[1]
        slug = re.fullmatch(r"slug\((\w+)\)", name)
        value = b.get(slug[1] if slug else name)
        if value is None:
            raise KeyError(name)
        return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") if slug else value

    try:
        return re.sub(r"\{([^}]*)\}", fill, template)
    except KeyError:
        return None


def _holds(cond: Any, b: Bound, ctx: Ctx) -> bool:
    """One `when` condition: `decided:` reads the answers; `data:` is prose, held by the type's `Hook.when`."""
    if not isinstance(cond, dict):
        return False
    if "data" in cond:
        return True
    d = cond.get("decided")
    if not isinstance(d, dict):
        return False
    answer = ctx.decided(_format(d.get("item"), b | {"tla": ctx.tla}) or "")
    field = d.get("field")
    return field in answer and ("equals" not in d or answer[field] == d["equals"])


# --- the decision types ---


def _target_platform(ctx: Ctx, _b: Bound) -> dict:
    envs = [e for e in ctx.current.get("environments") or [] if isinstance(e, str)]
    out: dict[str, Any] = {"target_platform": "ckp"}
    return out | ({"environments": envs, "environment_mapping": {e: e for e in envs}} if envs else {})


def _business_unit(ctx: Ctx, _b: Bound) -> dict:
    abbr = ctx.info.get("business_unit_abbr")
    return {"business_unit_abbr": abbr} if isinstance(abbr, str) and abbr != "unknown" else {}


def _ckp_cluster(ctx: Ctx, b: Bound) -> dict:
    """The candidate cluster when there is exactly one."""
    bu = ctx.decided(f"business_unit.{ctx.tla}").get("business_unit_abbr")
    candidates = _dig(ctx.file("networks.yaml"), ["ckp_cluster", bu, b["environment"]])
    names = [c.get("name") for c in candidates if isinstance(c, dict)] if isinstance(candidates, list) else []
    return {"ckp_cluster": names[0]} if len(names) == 1 and isinstance(names[0], str) else {}


def _config(ctx: Ctx, b: Bound) -> dict:
    """A discovered config key: its destination by secrecy and kind, or `remove` when every consumer retires."""
    repo, name = b["repository"], b["name"]
    items = _dig(ctx.current, ["repositories", repo, "config_items"])
    rec = (
        next((i for i in items if isinstance(i, dict) and i.get("name") == name), {})
        if isinstance(items, list)
        else {}
    )
    out: dict[str, Any] = {"is_new": False, "repository": repo, "name": name}
    if envs := ctx.translate(rec.get("environments")):
        out["environments"] = envs
    retiring = {
        i.removeprefix("capability_disposition.")
        for i, a in ctx.answers.items()
        if i.startswith("capability_disposition.") and a.get("disposition") == "retire"
    }
    if config_removable(rec.get("consumers"), retiring):
        out["destination"] = "remove"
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
    for iid, answer in sorted(ctx.answers.items()):
        if not iid.startswith("capability_disposition.") or answer.get("disposition") != "replace":
            continue
        cap, mech = iid.removeprefix("capability_disposition."), answer.get("mechanism")
        settings = _dig(ctx.file("capabilities.yaml"), ["contracts", cap, mech])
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
            if cap == "directory_lookup" and repo not in identity.lookup_repos(ctx):
                continue
            for name in names:
                out[f"config.{repo}.{name}"] = {
                    "is_new": True,
                    "repository": repo,
                    "name": name,
                    "environments": envs,
                    "reason": f"required by the {mech} contract of the {cap} capability",
                }
    return out


def _capability_disposition(ctx: Ctx, b: Bound) -> dict:
    s = _dig(ctx.file("capabilities.yaml"), ["capabilities", b["capability"], "suggestion"])
    return dict(s) if isinstance(s, dict) else {}


def _lookups_consume_directory_key(ctx: Ctx, _b: Bound) -> bool:
    """identity_crosswalk's `data:`: a migrating lookup consumes the old directory key.

    ponytail: the old directory key is objectGUID (reference/ldap-entra-reference.md).
    """
    for r in ctx.repos().values():
        lookups = r.get("ldap_lookups")
        for lookup in lookups if isinstance(lookups, list) else []:
            consumed = lookup.get("attributes_consumed") if isinstance(lookup, dict) else None
            if isinstance(consumed, list) and "objectGUID" in consumed:
                return True
    return False


def _external_users(ctx: Ctx, _b: Bound) -> bool:
    """external_user_identity's `data:`: some migrating authorization record has caller_type external_user."""
    for r in ctx.repos().values():
        resources = _dig(r, ["authorization", "resources"])
        for res in resources if isinstance(resources, list) else []:
            actions = res.get("actions") if isinstance(res, dict) else None
            if any(isinstance(a, dict) and a.get("caller_type") == "external_user" for a in actions or []):
                return True
    return False


def _migrated_targets(ctx: Ctx, *names: str) -> bool:
    """Is some data_storage item decided `migrate` with a target_service naming one of `names`?"""
    return any(
        a.get("disposition") == "migrate" and any(n in str(a.get("target_service", "")).lower() for n in names)
        for a in ctx.of_type("data_storage")
    )


# The mechanical `suggested_needed_when` clauses in reference/infrastructure-configurations.yaml. A configuration
# with none (judgment, or "only through requires") is needed only through another's `requires`.
NEEDED_WHEN: dict[str, Callable[[Ctx], bool]] = {
    "core": lambda _c: True,
    "aks": lambda c: c.platform.get("target_platform") == "ckp",
    "aca": lambda c: c.platform.get("target_platform") == "aca",
    "postgres": lambda c: _migrated_targets(c, "postgres"),
    "mssql": lambda c: _migrated_targets(c, "sql server", "mssql", "azure sql"),
    "windows_vm": lambda c: _migrated_targets(c, ""),  # any migrate: "" is in every target_service
    "data_factory": lambda c: _migrated_targets(c, ""),
}


def _infrastructure(ctx: Ctx, b: Bound) -> dict:
    """`needed` from the configuration's own clause or a kept judgment, then everything in a needed one's requires."""
    configs = _dig(ctx.file("infrastructure-configurations.yaml"), ["configurations"])
    configs = configs if isinstance(configs, dict) else {}
    own = set()
    for name in configs:
        old = ctx.existing.get("infrastructure_configurations", {}).get(f"infrastructure_configurations.{name}", {})
        if f"infrastructure_configurations.{name}" in JUDGMENT and "reason" in old:
            needed = old.get("needed") is True
        else:
            needed = name in NEEDED_WHEN and NEEDED_WHEN[name](ctx)
        if needed:
            own.add(name)
    by: dict[str, set[str]] = {}
    todo = list(own)
    while todo:
        name = todo.pop()
        requires = _dig(configs, [name, "requires"])
        for r in requires if isinstance(requires, list) else []:
            if isinstance(r, str) and r not in own and r not in by:
                todo.append(r)
            by.setdefault(r, set()).add(name)
    name = b["configuration"]
    when = " ".join(str(_dig(configs, [name, "suggested_needed_when"]) or "").split())
    if name in own:
        return {"needed": True, "rationale": when or "needed"}
    if name in by:
        return {"needed": True, "rationale": f"required by {', '.join(sorted(by[name]))}"}
    return {"needed": False, "rationale": f"not needed; suggested when: {when}" if when else "not needed"}


def _data_store_here(ctx: Ctx, b: Bound) -> bool:
    """data_storage's description: an item only where the target environment replaces the store's environment."""
    current = (ctx.platform.get("environment_mapping") or {}).get(b["environment"])
    stores = ctx.current.get("data_storage") or []
    return any(
        isinstance(s, dict) and s.get("name") == b["name"] and _dig(s, ["hosting", "environment"]) == current
        for s in stores
    )


def _integrations(ctx: Ctx, b: Bound) -> dict:
    """keep, with the current destinations copied across environment_mapping."""
    recs = ctx.current.get("integrations") or []
    rec = next((i for i in recs if isinstance(i, dict) and i.get("name") == b["name"]), {})
    current = rec.get("destinations")
    current = current if isinstance(current, dict) else {}
    mapping = ctx.platform.get("environment_mapping") or {}
    return {"disposition": "keep", "destinations": {t: current[c] for t, c in mapping.items() if c in current}}


HOOKS: dict[str, Hook] = {
    "will_migrate": Hook(lambda _c, _b: {"mirror_repo_url": "create"}),
    "target_platform": Hook(_target_platform),
    "business_unit": Hook(_business_unit),
    "ckp_cluster": Hook(_ckp_cluster),
    "config": Hook(_config, more=_contract_settings),
    "capability_disposition": Hook(_capability_disposition),
    "identity_crosswalk": Hook(lambda _c, _b: {}, when=_lookups_consume_directory_key),
    "external_user_identity": Hook(lambda _c, _b: {}, when=_external_users),
    "infrastructure_configurations": Hook(_infrastructure),
    "data_storage": Hook(lambda _c, _b: {"disposition": "migrate"}, when=_data_store_here),
    "integrations": Hook(_integrations),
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


def _dig(value: Any, keys: list[Any]) -> Any:
    for k in keys:
        if not isinstance(value, dict) or k not in value:
            return None
        value = value[k]
    return value
