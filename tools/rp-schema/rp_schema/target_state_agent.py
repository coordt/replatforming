"""The target-state agent's deterministic run (docs/flow-discovery.md, "What a target-state agent run does", step 5).

`outputs` reads a TLA's inputs and returns every file the run writes, by path, in write order:
`target_state.yaml`, each `decisions/<did>.json`, then `plan.yaml` (the planner runs last). It writes nothing,
so `--check` and a real run share it.

`target_state.yaml` is built from the Lineage map: a field takes its `x-origin` value from `tla_info`, a Rule
or a decided answer, `pending_decision` while an item it waits on is open or stale, else `unknown`.
Two Origin shapes are built generically from the Lineage map:
- a field with no `*` or `[*]` above it, or map keys (`*`) that line up with its decision's item ID placeholders;
- a top-level list of records citing one decision's item ID in `item` (one record per live item).
The rest have a `_Builder` method each: target capabilities (steps 1-2), one per live `capability_disposition`
item; retired configuration (step 3), one per decided `remove` config item; `networks`; the config lists
(`key_vault_secrets`, `app_config_keys`, `helm_values`); `workload_identity` and the derived `authorization` fields;
`flows`. Each workload `image` comes from `task_results/mirror_repo.yaml`. The other task-sourced fields
(`audience`, `flows`, `deployed_endpoint`) are `pending_task_result` or absent.
Suggestions (step 4) come from `suggestions.suggest`; `_cascade` loops suggestions -> target state -> suggestions.
"""

import re
from typing import TYPE_CHECKING, Any, get_args

from pydantic import BaseModel, TypeAdapter, ValidationError

from .checks import split_item_id
from .lineage import Row, holder, strip, walk
from .lineage_check import load_rule_file, rule_values
from .lineage_report import lineage_report
from .models import SCHEMA_VERSION, CurrentState, DecisionFile, Readiness, TargetState, TlaInfo
from .models.decisions import replacements
from .models.target_state import ContractSetting
from .models.task_results import InfrastructureDeployed, MirrorRepo
from .planner import (
    Catalogs,
    PlanError,
    TlaData,
    check_inputs,
    decision_status,
    dump,
    dump_json,
    fingerprint,
    item_statuses,
    load_model,
    load_plan,
    load_readiness,
    open_repositories,
    placeholders,
    plan,
    read_yaml,
    slices,
    unfilled,
)
from .suggestions import ROUNDS, Ctx, apply, changed, dig, loc, suggest
from .workload_suggestions import slug

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

UNKNOWN, PENDING, PENDING_TASK = "unknown", "pending_decision", "pending_task_result"
LIVE = {"decided", "open", "stale"}
_TOKENS = re.compile(r"[^.\[\]]+|\[[^\]]*\]")


def outputs(reference: Path, tla: Path, catalogs: Catalogs) -> tuple[dict[Path, str], list[str]]:
    """Every file the run writes (path -> text, in write order), and the items still changing at the cascade cap.

    Those items' fields are built as `pending_decision`. PlanError names a missing or malformed input.
    """
    info = load_model(TlaInfo, tla / "tla_info.yaml", "tla_info.yaml")
    current = _load_current(tla)
    readiness = load_readiness(tla)
    decisions = {}
    for did in catalogs.decision_types:
        path = tla / "decisions" / f"{did}.json"
        decisions[did] = (
            load_model(DecisionFile, path, f"decisions/{did}.json")
            if path.exists()  # first run: an empty Decision; this run never writes `answers`
            else DecisionFile(meta={"schema_version": SCHEMA_VERSION}, suggestions={}, answers={})
        )
    images, deployed = _load_images(tla), _load_deployed(tla)
    oscillating, target = _cascade(info, current, readiness, decisions, catalogs, reference, tla, images, deployed)
    out = {tla / "target_state.yaml": dump(target)}
    out |= {tla / "decisions" / f"{did}.json": dump_json(d) for did, d in decisions.items()}
    without_oscillating = _without_answers(decisions, oscillating)  # plan.yaml agrees with target_state.yaml
    plan_path = tla / "plan.yaml"
    data = TlaData(target, readiness, without_oscillating, _dumped(current))
    out[plan_path] = dump(plan(data, catalogs, load_plan(plan_path)))
    return out, oscillating


def _dumped(model: BaseModel) -> dict[str, Any]:
    """A model as the plain data the catalog checks and builder read."""
    return model.model_dump(mode="json", by_alias=True, exclude_none=True)


def _load_current(tla: Path) -> CurrentState:
    """`current_state.yaml`, or one with no records until it is built."""
    path = tla / "current_state.yaml"
    if path.exists():
        return load_model(CurrentState, path, "current_state.yaml")
    return CurrentState(
        meta={"schema_version": SCHEMA_VERSION},
        repositories={},
        dependency_lifecycles=[],
        data_storage=[],
        integrations=[],
        environments=[],
        runtime_profile={},
        deployment={},
    )


def _load_images(tla: Path) -> dict[str, str]:
    """Each repository's image path from `task_results/mirror_repo.yaml`, none until it is extracted."""
    path = tla / "task_results" / "mirror_repo.yaml"
    if not path.exists():
        return {}
    results = load_model(MirrorRepo, path, "task_results/mirror_repo.yaml")
    return {repo: r.image for repo, r in results.repositories.items()}


def _load_deployed(tla: Path) -> dict[str, dict[str, dict]]:
    """Each environment's VNets from `task_results/infrastructure_deployed.yaml`, none until it is extracted."""
    path = tla / "task_results" / "infrastructure_deployed.yaml"
    if not path.exists():
        return {}
    results = load_model(InfrastructureDeployed, path, "task_results/infrastructure_deployed.yaml")
    return {
        env: {name: vnet.model_dump(exclude_none=True) for name, vnet in e.networks.items()}
        for env, e in results.environments.items()
    }


def azure_records(info: dict, deployed: dict[str, dict[str, dict]], env: str) -> list[dict]:
    """`env`'s `azure` records: tla_info's VNets, else the deployed ones, marked `from_deployment`."""
    if known := dig(info, ["deployed_networks", env]):
        return [{"name": n, "kind": "azure"} | v for n, v in known.items()]
    return [{"name": n, "kind": "azure", "from_deployment": True} | v for n, v in deployed.get(env, {}).items()]


def set_images(deployment: Any, images: dict[str, str]) -> None:
    """Give every workload of `deployment` (environment, repository) its repository's image path."""
    for repos in deployment.values() if isinstance(deployment, dict) else ():
        for repo, dep in repos.items():
            for w in dep.get("workloads") or () if isinstance(dep, dict) else ():
                if isinstance(w, dict):
                    w["image"] = images.get(repo, PENDING_TASK)


def _cascade(
    info: TlaInfo,
    current: CurrentState,
    readiness: Readiness,
    decisions: dict[str, DecisionFile],
    catalogs: Catalogs,
    reference: Path,
    tla: Path,
    images: dict[str, str],
    deployed: dict[str, dict[str, dict]],
) -> tuple[list[str], TargetState]:
    """Loop suggestions -> target state -> suggestions until nothing changes, for at most `ROUNDS` rounds.

    Rewrites `decisions`' suggestions in place. Returns the item IDs still changing at the cap (`[]` once settled)
    and the target state, built with those items' answers left out so their fields are `pending_decision`.
    """

    def round_of(target: TargetState) -> dict[str, dict[str, dict]]:
        return suggest(Ctx(info, current, decisions, catalogs.decision_types, reference, target, tla))

    report = lineage_report(TargetState, CurrentState, TlaInfo, reference)["rows"]

    def rebuild(ds: dict[str, DecisionFile]) -> TargetState:
        # Some catalog checks read the target state, so what a Decision waits on is judged against a draft.
        draft = build(info, current, ds, catalogs, reference, report, {}, images, deployed)
        given = check_inputs(ds, catalogs, _dumped(draft), _dumped(current))
        waits = unfilled(ds, readiness, catalogs, given)
        return build(info, current, ds, catalogs, reference, report, waits, images, deployed)

    target = rebuild(decisions)
    for _ in range(ROUNDS):
        new = round_of(target)
        if not changed(decisions, new):
            return [], target
        apply(decisions, new)
        target = rebuild(decisions)
    oscillating = changed(decisions, round_of(target))
    if not oscillating:
        return [], target
    return oscillating, rebuild(_without_answers(decisions, oscillating))


def _without_answers(decisions: dict[str, DecisionFile], items: list[str]) -> dict[str, DecisionFile]:
    """`decisions` with the answers of `items` left out, so those items are open."""
    return {
        did: d.model_copy(update={"answers": {i: a for i, a in d.answers.items() if i not in items}})
        for did, d in decisions.items()
    }


def build(
    info: TlaInfo,
    current: CurrentState,
    decisions: dict[str, DecisionFile],
    catalogs: Catalogs,
    reference: Path,
    report: list[dict],
    unfilled_now: dict[str, list[str]],
    images: dict[str, str],
    deployed: dict[str, dict[str, dict]],
) -> TargetState:
    """The target state for these inputs, with `meta.fingerprints`. PlanError when the result is invalid.

    `report` is the Lineage map report's rows for `reference` (`lineage_report(...)["rows"]`);
    `unfilled_now` is what `unfilled` returns for these decisions.
    """
    builder = _Builder(info, current, decisions, catalogs, reference, unfilled_now)
    rows = {r.path: r for r in walk(TargetState).rows}
    for r in report:
        builder.row(rows[r["path"]], r["kind"], r["value"])
    for name in TargetState.model_fields:
        if f"{name}[*].item" in rows:
            builder.records(name, [r for p, r in rows.items() if p.startswith(f"{name}[*].")])
    builder.capabilities(catalogs.capabilities)
    builder.retired_config()
    builder.networks(deployed)
    builder.config_lists()
    builder.identity()
    builder.flows()
    set_images(builder.doc.get("deployment"), images)
    given = check_inputs(decisions, catalogs, builder.doc, _dumped(current))
    proposed = {
        did
        for did, dt in catalogs.decision_types.items()
        if decision_status(did, decisions[did], dt, given, unfilled_now.get(did))[0] == "proposed"
    }
    waits = {r["path"]: {w["decision"] for w in r["waits"]} & proposed for r in report}
    for name, value in builder.doc.items():  # a list an unfilled Decision feeds isn't "none"
        if isinstance(value, list) and any(name in _feeds(catalogs.decision_types[did]) for did in unfilled_now):
            builder.doc[name] = PENDING
    _fill_gaps(builder.doc, rows, waits, proposed, catalogs, info)
    try:
        target = TargetState.model_validate(builder.doc | {"meta": {"schema_version": SCHEMA_VERSION}})
    except ValidationError as e:
        raise PlanError("\n".join(f"target_state: {loc(x['loc'])}: {x['msg']}" for x in e.errors())) from None
    prints = {name: fingerprint(s) for name, s in sorted(slices(target).items())}
    if prints:
        target.meta.fingerprints = prints
    return target


def _fill_gaps(
    doc: dict, rows: dict[str, Row], waits: dict[str, set[str]], proposed: set[str], catalogs: Catalogs, info: TlaInfo
) -> None:
    """Fill what the answers left unbuilt: `pending_decision` if it waits on an open or stale item, else `unknown`."""
    for path, w in waits.items():
        tokens = _location(rows[path])
        if w and tokens and not _wild(tokens):
            _put(doc, tokens, PENDING, overwrite=False)
    for repo in info.application_repos:  # ponytail: the one map whose keys come from tla_info (x-keys)
        _put(doc, ["application_repos", repo, "will_migrate"], UNKNOWN, overwrite=False)
    for name, f in TargetState.model_fields.items():
        if name in doc or name == "meta" or not f.is_required():
            continue
        feeding = {did for did in proposed if name in _feeds(catalogs.decision_types[did])}
        waiting = any(w for p, w in waits.items() if _TOKENS.findall(p)[0] == name)
        doc[name] = PENDING if feeding or waiting else UNKNOWN


class _Builder:
    def __init__(
        self,
        info: TlaInfo,
        current: CurrentState,
        decisions: dict[str, DecisionFile],
        catalogs: Catalogs,
        reference: Path,
        unfilled_now: dict[str, list[str]],
    ) -> None:
        self.unfilled = unfilled_now
        self.info = info.model_dump(mode="json", by_alias=True, exclude_none=True)
        self.current = _dumped(current)
        self.dtypes = catalogs.decision_types
        self.decisions = decisions
        self.reference = reference
        self.items = {did: item_statuses(d) for did, d in decisions.items()}
        self.answers = {
            did: {i: a.model_dump(mode="json", by_alias=True, exclude_none=True) for i, a in d.answers.items()}
            for did, d in decisions.items()
        }
        self.doc: dict[str, Any] = {}

    def row(self, row: Row, kind: str | None, value: str) -> None:
        """Set the row's holder field from its Origin, when the shape is one this skeleton builds."""
        tokens = _location(row)
        if tokens is None or any(t.startswith("[") for t in tokens):
            return
        if kind == "direct" and value.startswith("tla_info.") and "*" not in value and "*" not in tokens:
            found = dig(self.info, value.removeprefix("tla_info.").split("."))
            if found is not None:
                _put(self.doc, tokens, found)
        elif (
            kind == "rule" and "{" not in value and "*" not in tokens and isinstance(dig(self.doc, tokens[:-1]), dict)
        ):
            doc, path, problem = load_rule_file(self.reference, value)
            values, problem = rule_values(doc, path) if problem is None else ([], problem)
            if problem is None and len(values) == 1:
                _put(self.doc, tokens, values[0])
        elif kind == "decision":
            did = value.partition(".")[0]
            for iid, keys, status in self._items(did):
                if len(keys) == tokens.count("*"):
                    remaining = iter(keys)
                    at = [next(remaining) if t == "*" else t for t in tokens]
                    self._answer(row, at, iid, value, status)

    def records(self, name: str, rows: list[Row]) -> None:
        """A top-level list of records, one per live item of the decision its `item` field cites."""
        tp, _ = strip(TargetState.model_fields[name].annotation)
        record_model = get_args(tp)[0]
        cite = re.fullmatch(r"decisions\.yaml#decisions\.(\w+)\.trigger\.item_id", _origin(rows, f"{name}[*].item"))
        if cite is None or not any(_origin(rows, r.path).startswith(f"{cite[1]}.") for r in rows):
            return  # not built from that decision's answers (retired configuration: #218)
        did = cite[1]
        out = []
        for iid, keys, status in self._items(did):
            if status == "decided" and self.answers[did][iid].get("disposition") == "retire":
                continue  # retired: absent from the target state
            rec = self._record(did, iid, dict(zip(placeholders(self.dtypes[did]), keys, strict=True)), status, rows)
            try:
                TypeAdapter(record_model).validate_python(rec)
            except ValidationError as e:
                lines = [f"target_state: {name}: {iid}: {loc(x['loc'])}: {x['msg']}" for x in e.errors()]
                raise PlanError("\n".join(lines)) from None
            out.append(rec)
        self.doc[name] = out

    def _record(self, did: str, iid: str, bound: dict[str, str], status: str, rows: list[Row]) -> dict[str, Any]:
        """Item `iid`'s record: its answer's fields, its item ID, and the fields of the current record it names.

        An item added by hand names none, so those fields come from its answer.
        """
        rec: dict[str, Any] = {}
        for r in rows:
            at, origin = _location(r), _origin(rows, r.path)
            if at is None or len(at) != 3:
                continue
            if origin.startswith(f"{did}."):
                self._answer(r, at[2:], iid, origin, status, into=rec)
            elif origin == f"decisions.yaml#decisions.{did}.trigger.item_id":
                rec[at[2]] = iid
            elif m := re.fullmatch(r"current_state\.(\w+)\[\*\]\.([\w.]+)", origin):
                # ponytail: the current record is the one whose `name` (or its slug) the item ID binds
                src = next((x for x in self.current.get(m[1], []) if _binds(x, bound)), None)
                # no current record: the item was added by hand, so its answer describes it
                found = dig(src, m[2].split(".")) if src else self.answers[did].get(iid, {}).get(at[2])
                if found is not None:
                    rec[at[2]] = found
        return rec

    def capabilities(self, catalog: dict) -> None:
        """One target capability per live `capability_disposition` item, over the migrating repositories.

        A `replace` carries its mechanism's `capabilities.yaml#contracts` settings, unless no migrating
        repository has the capability, so none would bind them. PlanError names a decided mechanism the
        catalog lacks, or a malformed contract.
        """
        migrating = {
            r: v.get("capabilities", [])
            for r, v in self.current.get("repositories", {}).items()
            if dig(self.doc, ["application_repos", r, "will_migrate"]) is True
        }
        out = []
        for iid, (cap,), status in self._items("capability_disposition"):
            uses = {r: c["mechanisms"] for r, cs in migrating.items() for c in cs if c["capability"] == cap}
            answer = self.answers["capability_disposition"][iid] if status == "decided" else {}
            rec: dict[str, Any] = {
                "capability": cap,
                "status": answer.get("disposition", PENDING),
                "from_mechanisms": sorted({m for ms in uses.values() for m in ms}),
                "repositories": sorted(uses),
            }
            fields = ("mechanism", "routes", "reason") if cap == "edge_routing" else ("mechanism", "reason")
            rec |= {k: answer[k] for k in fields if k in answer}
            if rec["status"] == "replace":
                mechs = replacements(cap, answer.get("mechanism"), answer.get("routes"))
                if None in mechs:
                    raise PlanError(f"decisions/capability_disposition.json: {iid}: replace has no mechanism")
                found = [c for m in mechs if (c := self._contract(iid, cap, m, catalog)) is not None]
                rec["contract"] = [s for c in found for s in c] if uses and found else None
            out.append({k: v for k, v in rec.items() if v is not None})
        self.doc["capabilities"] = out

    def retired_config(self) -> None:
        """One record per decided `remove` config item, from its current consumers and the retiring capabilities.

        Open and stale items give no record: until decided, nothing says the item is removed.
        ponytail: a consumer with no capability is left out, since `FileConsumer.capability` is required.
        """
        retiring = {c["capability"] for c in self.doc.get("capabilities", []) if c["status"] == "retire"}
        out = []
        for iid, (repo, name), status in self._items("config"):
            if status != "decided" or self.answers["config"][iid].get("destination") != "remove":
                continue
            consumers = [c for c in _consumers(self.current, repo, name) if c.get("capability")]
            out.append(
                {
                    "item": iid,
                    "retired_capabilities": sorted({c["capability"] for c in consumers} & retiring),
                    "consumers": consumers,
                }
            )
        self.doc["retired_config"] = out

    def networks(self, deployed: dict[str, dict[str, dict]]) -> None:
        """Per target environment: the `azure`, `on_prem` and `ckp_cluster` network records.

        The `azure` VNets (see `azure_records`), the catalog `on_prem` record when access is required,
        and on ckp the decided
        cluster with its catalog subscription and egress ranges.

        Left to `_fill_gaps` while a Decision feeding it (target_platform, business_unit, ckp_cluster) is open or
        stale, and while `on_prem_access_required` is unknown, since that decides whether `on_prem` is present.
        """
        platform, envs = self.doc.get("target_platform"), self.doc.get("environments")
        feeding = ("target_platform", "business_unit", "ckp_cluster")
        if not all(map(self._settled, feeding)) or not isinstance(self.info.get("on_prem_access_required"), bool):
            return
        if platform not in ("aca", "ckp") or not isinstance(envs, list):
            return
        bu = self._decided("business_unit").get(f"business_unit.{self.info['tla']}", {}).get("business_unit_abbr")
        clusters = self._decided("ckp_cluster")
        out = {}
        for env in envs:
            records = azure_records(self.info, deployed, env)
            if self.info.get("on_prem_access_required") is True:
                records += self._rule("networks.yaml", "on_prem", env) or []
            if platform == "ckp":
                answer = clusters.get(f"ckp_cluster.{env}")
                if bu is None or answer is None:
                    return
                listed = self._rule("networks.yaml", "ckp_cluster", bu, env) or []
                found = next((c for c in listed if isinstance(c, dict) and c.get("name") == answer["ckp_cluster"]), {})
                records.append(
                    {"name": answer["ckp_cluster"], "kind": "ckp_cluster"}
                    | {k: answer[k] for k in ("namespace", "hostnames") if k in answer}
                    | {k: found[k] for k in ("subscription", "egress_ranges") if k in found}
                )
            out[env] = records
        self.doc["networks"] = out

    def config_lists(self) -> None:
        """`key_vault_secrets` and `app_config_keys` grouped by target_name, and each repository's `helm_values`.

        All `pending_decision` while config isn't settled; with open or stale items that each name a repository,
        only those repositories' `helm_values` are.
        ponytail: a secret shared by repositories takes the first item's `delivery`; the catalog check flags a clash.
        """
        if not self._settled("config") or "config" in self.unfilled:
            self._pend_helm_values(self.doc.get("application_repos", {}))
            return
        grouped: dict[str, dict[str, dict[str, Any]]] = {"key_vault_secret": {}, "app_config": {}}
        for iid, answer in self._decided("config").items():
            dest, name, repo = answer.get("destination"), answer.get("target_name"), answer.get("repository")
            envs = answer.get("environments", [])
            if dest in grouped:
                fresh: dict[str, Any] = {"items": [], "environments": [], "consumers": []}
                rec = grouped[dest].setdefault(str(name), fresh)
                rec.setdefault("delivery", answer.get("delivery"))
                rec["items"].append(iid)
                rec["environments"] += [e for e in envs if e not in rec["environments"]]
                rec["consumers"] += [] if {"repository": repo} in rec["consumers"] else [{"repository": repo}]
            elif dest == "helm_value" and isinstance(self.doc.get("application_repos", {}).get(repo), dict):
                values = self.doc["application_repos"][repo].setdefault("helm_values", [])
                values.append({"key": name, "item": iid, "environments": envs})
        self.doc["key_vault_secrets"] = [{"name": n} | r for n, r in grouped["key_vault_secret"].items()]
        self.doc["app_config_keys"] = [
            {"key": k} | {f: v for f, v in r.items() if f != "delivery"} for k, r in grouped["app_config"].items()
        ]
        self._pend_helm_values(self._open_repositories("config"))

    def _pend_helm_values(self, repos: Iterable[str]) -> None:
        """Mark `helm_values` of each of `repos` that migrates `pending_decision`."""
        for repo in repos:
            v = self.doc.get("application_repos", {}).get(repo)
            if isinstance(v, dict) and v.get("will_migrate") is True:
                v["helm_values"] = PENDING

    def identity(self) -> None:
        """`workload_identity` from graph_access per environment, and the derived authorization fields.

        roles, claims, the APIM policies and each environment's token issuer and tenant; audience waits on the
        entra_onboarding task.
        """
        envs = self.doc.get("environments")
        if not isinstance(envs, list):
            return
        if self._settled("graph_access") and "graph_access" not in self.unfilled:
            access = next(iter(self._decided("graph_access").values()), None)
            self.doc["workload_identity"] = (
                {e: {"type": access["calling_identity"]["type"], "permissions": access["permissions"]} for e in envs}
                if access
                else {}
            )
        authz = self.doc.get("authorization")
        if not isinstance(authz, dict):
            return
        if self._settled("app_roles") and (roles := self._values("app_roles", "app_role", "app_role")):
            authz["roles"] = roles
        if self._settled("ldap_attributes") and (claims := self._values("ldap_attributes", "token_claim", "target")):
            authz["claims"] = claims
        contract = authz.get("token_contract")
        if self._settled("token_contract") and isinstance(contract, dict):
            tenants = {e: self._rule("entra-tenants.yaml", "tenants", e, "tenant") for e in envs}
            contract["by_environment"] = {
                e: {"issuer": f"https://login.microsoftonline.com/{t}/v2.0", "audience": PENDING_TASK, "tenant": t}
                for e, t in tenants.items()
                if isinstance(t, str)
            }
            policies = ["issuer", "audience", "tenant", "allowed_callers"]
            authz["apim_policies"] = policies + (["required_roles"] if "required_roles" in contract else [])

    def flows(self) -> None:
        """Every environment's flows wait on its infrastructure_deployed task result.

        ponytail: the run reads no task results yet, so every environment is `pending_task_result`; computing the
        flows themselves comes with reading `task_results/infrastructure_deployed.yaml`.
        """
        envs = self.doc.get("environments")
        if isinstance(envs, list):
            self.doc["flows"] = dict.fromkeys(envs, PENDING_TASK)

    def _settled(self, did: str) -> bool:
        """Can `did`'s decided answers be built from: nothing open or stale, or only items of some repositories?"""
        return not {"open", "stale"} & set(self.items.get(did, {}).values()) or bool(self._open_repositories(did))

    def _open_repositories(self, did: str) -> set[str]:
        """`open_repositories` for `did`: the repositories its open and stale items hold back, if only those."""
        if did not in self.decisions:
            return set()
        return open_repositories(did, self.decisions[did], self.dtypes[did], set(self.info["application_repos"]))

    def _decided(self, did: str) -> dict[str, dict]:
        """The decided answers of `did`, by item ID, in item ID order."""
        return {iid: self.answers[did][iid] for iid, s in sorted(self.items.get(did, {}).items()) if s == "decided"}

    def _values(self, did: str, disposition: str, field: str) -> list[str]:
        """The distinct `field` values of `did`'s answers decided `disposition`, sorted."""
        found = {a.get(field) for a in self._decided(did).values() if a.get("disposition") == disposition}
        return sorted(v for v in found if isinstance(v, str))

    def _rule(self, file: str, *keys: str) -> Any:
        """The value at `keys` in reference file `file`, None when the file or the keys are missing."""
        doc, _, problem = load_rule_file(self.reference, f"{file}#{'.'.join(keys)}")
        return None if problem else dig(doc, list(keys))

    def _contract(self, iid: str, cap: str, mech: str, catalog: dict) -> list[dict] | None:
        """The `capabilities.yaml#contracts.{cap}.{mech}` settings, None when the mechanism needs none."""
        mechs = dig(catalog, [cap, "mechanisms"])
        if not isinstance(mechs, dict) or mech not in mechs:
            raise PlanError(
                f"decisions/capability_disposition.json: {iid}: mechanism: "
                f"{mech!r} is not a mechanism of {cap} in capabilities.yaml"
            )
        path = self.reference / "capabilities.yaml"
        settings = dig(read_yaml(path, "capabilities.yaml"), ["contracts", cap, mech]) if path.exists() else None
        if settings is None:
            return None
        try:
            return [
                s.model_dump(mode="json", exclude_none=True)
                for s in TypeAdapter(list[ContractSetting]).validate_python(settings)
            ]
        except ValidationError as e:
            raise PlanError(
                "\n".join(
                    f"capabilities.yaml: contracts.{cap}.{mech}: {loc(x['loc'])}: {x['msg']}" for x in e.errors()
                )
            ) from None

    def _items(self, did: str) -> list[tuple[str, list[str], str]]:
        """(item ID, its placeholder values in template order, status) for every live item of `did`."""
        names = placeholders(self.dtypes.get(did, {}))
        out = []
        for iid, status in sorted(self.items.get(did, {}).items()):
            keys = split_item_id(iid.removeprefix(f"{did}."), names, self.info["application_repos"])
            if status in LIVE and len(keys) == len(names):
                out.append((iid, keys, status))
        return out

    def _answer(self, row: Row, at: list[str], iid: str, origin: str, status: str, into: dict | None = None) -> None:
        """Put item `iid`'s answer for `origin` (`<did>.<field>`) at `at`.

        `pending_decision` while the item is not decided, `unknown` for a required field the answer leaves out.
        """
        did, _, field = origin.partition(".")
        cls, name = holder(row) or row.fields[-1]
        missing = UNKNOWN if cls.model_fields[name].is_required() else None
        value = PENDING if status != "decided" else self.answers[did][iid].get(field, missing)
        if value is not None:
            _put(self.doc if into is None else into, at, value)


def _consumers(current: dict, repo: str, name: str) -> list[dict]:
    """The `consumers` of current_state config item `name` of `repo`, `[]` when it has none."""
    items = dig(current, ["repositories", repo, "config_items"])
    item = next((i for i in items if i.get("name") == name), {}) if isinstance(items, list) else {}
    return item.get("consumers") or []


def _binds(record: dict, bound: dict[str, str]) -> bool:
    """Is `record` the current record whose `name` the item ID's `{name}` or `{slug(name)}` binds?"""
    if "slug(name)" in bound:
        return isinstance(record.get("name"), str) and slug(record["name"]) == bound["slug(name)"]
    return record.get("name") == bound.get("name")


def _feeds(dtype: dict) -> set[str]:
    """The top-level target_state fields a decision type's catalog `feeds` names."""
    feeds = dtype.get("feeds")
    return {str(s).split(".")[0] for s in feeds} if isinstance(feeds, list) else set()


def _origin(rows: list[Row], path: str) -> str:
    """The `x-origin` value of the row at `path`, `""` when there is none."""
    row = next((r for r in rows if r.path == path), None)
    held_by = holder(row) if row else None
    if held_by is None:
        return ""
    e = held_by[0].model_fields[held_by[1]].json_schema_extra
    origin = e.get("x-origin") if isinstance(e, dict) else None
    return (
        next((v for k, v in origin.items() if k != "note" and isinstance(v, str)), "")
        if isinstance(origin, dict)
        else ""
    )


def _location(row: Row) -> list[str] | None:
    """The path tokens down to the field holding the row's `x-origin`, that field by its alias. None without one."""
    held_by = holder(row)
    if held_by is None:
        return None
    cls, name = held_by
    depth = row.fields.index(held_by) + 1
    out, seen = [], 0
    for t in _TOKENS.findall(row.path):
        out.append(t)
        if t != "*" and not t.startswith("["):
            seen += 1
            if seen == depth:
                out[-1] = cls.model_fields[name].alias or name
                return out
    return None


def _wild(tokens: list[str]) -> bool:
    return any(t == "*" or t.startswith("[") for t in tokens)


def _put(doc: dict, keys: list[str], value: Any, *, overwrite: bool = True) -> None:
    """Set `doc[k0][k1]...`, creating mappings; a parent that holds a sentinel is left alone."""
    for k in keys[:-1]:
        doc = doc.setdefault(k, {})
        if not isinstance(doc, dict):
            return
    if overwrite or keys[-1] not in doc:
        doc[keys[-1]] = value
