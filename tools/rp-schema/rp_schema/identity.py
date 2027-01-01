"""The identity group's suggestions (#223): `ldap_attributes`, `graph_access`, `app_roles`, `token_contract`.

Each function is a `suggestions.Hook` part; `suggestions.HOOKS` wires them. They cascade through answers:
ldap_attributes raises graph_access and narrows the directory_lookup contract, app_roles feeds token_contract.
"""

import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .suggestions import Bound, Ctx

# reference/ldap-graph.md#permissions: selecting only these needs User.ReadBasic.All.
BASIC_PROPERTIES = {"id", "displayName", "givenName", "surname", "mail", "userPrincipalName"}
CALLING_IDENTITY = {"ckp": "workload_identity", "aca": "user_assigned"}


def ldap_attribute(ctx: Ctx, bound: Bound) -> dict:
    """reference/ldap-attribute-map.yaml: a claim gives token_claim, else a Graph property; unmapped gives none.

    LDAP attribute names are case-insensitive (reference/ldap-graph.md).
    """
    attributes = ctx.file("ldap-attribute-map.yaml")
    attributes = attributes.get("attributes") if isinstance(attributes, dict) else None
    by_name = (
        {k.lower(): v for k, v in attributes.items() if isinstance(k, str)} if isinstance(attributes, dict) else {}
    )
    target = by_name.get(bound["attribute"].lower())
    target = target if isinstance(target, dict) else {}
    if isinstance(target.get("claim"), str):
        return {"disposition": "token_claim", "target": target["claim"]}
    if isinstance(target.get("graph_property"), str):
        return {"disposition": "approved_directory_lookup", "target": target["graph_property"]}
    return {}


def _lookups(ctx: Ctx) -> dict[str, dict]:
    """The decided approved_directory_lookup answers, by item ID."""
    return {
        i: a for i, a in ctx.of_type("ldap_attributes").items() if a.get("disposition") == "approved_directory_lookup"
    }


def has_lookup(ctx: Ctx, _b: Bound) -> bool:
    """graph_access's `data:`: some ldap_attributes item is decided approved_directory_lookup."""
    return bool(_lookups(ctx))


def lookups(ctx: Ctx, repo: str) -> list[str]:
    """The item IDs of `repo`'s decided approved_directory_lookups (`ldap_attributes.{repository}.{attribute}`)."""
    return [i for i in _lookups(ctx) if i.removeprefix("ldap_attributes.").rpartition(".")[0] == repo]


def user_assigned(ctx: Ctx) -> bool:
    """Is graph_access decided with a user_assigned calling identity?"""
    identity = ctx.decided(f"graph_access.{ctx.tla}").get("calling_identity")
    return isinstance(identity, dict) and identity.get("type") == "user_assigned"


def lookup_settings(ctx: Ctx) -> set[str]:
    """The optional directory_lookup contract settings this TLA needs (reference/ldap-graph.md#credentials).

    An aca app is told its app registration; on ckp, Workload Identity supplies it.
    """
    out = {"client_id"} if user_assigned(ctx) else set()
    return out | {"app_client_id", "tenant_id"} if ctx.platform.get("target_platform") == "aca" else out


def graph_access(ctx: Ctx, _b: Bound) -> dict:
    """The calling identity from the platform; the least-privilege permission for the consumed properties."""
    consumed = {a.get("target") for a in _lookups(ctx).values()}
    out: dict[str, Any] = {"permissions": ["User.ReadBasic.All" if consumed <= BASIC_PROPERTIES else "User.Read.All"]}
    out["raised_by"] = {"inputs": [*_lookups(ctx), f"target_platform.{ctx.tla}"]}
    if identity := CALLING_IDENTITY.get(ctx.platform.get("target_platform")):
        out["calling_identity"] = {"type": identity}
    return out


def app_role(_ctx: Ctx, bound: Bound) -> dict:
    """Disposition app_role, named by reference/app-role-naming.md; no app_role when nothing follows the prefix."""
    prefix, *rest = [s for s in bound["oes_path"].split("/") if s] or [""]
    name = "".join(w[:1].upper() + w[1:] for s in rest if s != "services" for w in re.split(r"[-_]", s))
    out = {"oes_path": bound["oes_path"], "disposition": "app_role"}
    return out | {"app_role": f"{prefix.upper()}.{name}"} if name else out


def token_contract(ctx: Ctx, _b: Bound) -> dict:
    """access_token, requiring the union of the decided app_role values; allowed_callers has no suggestion."""
    decided = ctx.of_type("app_roles")
    roles = {a.get("app_role") for a in decided.values() if a.get("disposition") == "app_role"}
    out = {"token_type": "access_token", "required_roles": sorted(r for r in roles if isinstance(r, str))}
    return out | {"raised_by": {"inputs": list(decided)}}


def serves_api(ctx: Ctx, _b: Bound) -> bool:
    """token_contract's `data:`: an app_roles item exists, or a migrating repository's app declares an http route."""
    if ctx.existing.get("app_roles") or ctx.of_type("app_roles"):
        return True
    deployment = ctx.current.get("deployment")
    repos = ctx.repos()
    for by_repo in deployment.values() if isinstance(deployment, dict) else []:
        for repo, apps in by_repo.items() if isinstance(by_repo, dict) else []:
            for a in apps if repo in repos and isinstance(apps, list) else []:
                if isinstance(a, dict) and a.get("no_route") is not True and _http(a.get("routes")):
                    return True
    return False


def _http(routes: Any) -> bool:
    return isinstance(routes, list) and any(isinstance(r, dict) and r.get("protocol") != "tcp" for r in routes)
