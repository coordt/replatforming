"""Seam: the public models package and its JSON Schema export (ADR 0019)."""

import json
import re

import pytest
import yaml
from pydantic import ValidationError
from pytest import param

from rp_schema import models
from rp_schema.models import SCHEMA_VERSION, export_schema
from rp_schema.models.decisions import DecisionItem
from tests.conftest import REFERENCE

FILES = ["TlaInfo", "CurrentState", "TargetState", "DecisionFile", "Readiness"]
CREATE_FIELDS = {"mirror_repo_url"}


def _schema():
    return export_schema()


def _refs(node):
    """Yield every $ref target name under node."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "$ref":
                yield v.rsplit("/", 1)[-1]
            else:
                yield from _refs(v)
    elif isinstance(node, list):
        for v in node:
            yield from _refs(v)


def _reachable(defs, root):
    seen, todo = set(), [root]
    while todo:
        name = todo.pop()
        if name not in seen:
            seen.add(name)
            todo.extend(_refs(defs[name]))
    return seen


def _mapping(node, key):
    value = node.get(key)
    return value if isinstance(value, dict) else {}


def _open_objects(node, path, inherited=()):
    """Paths in a catalog schema that leave an object with `properties` open, or add a property in `then`/`else`.

    `inherited` holds the property names of the object that an `allOf`/`oneOf`/`anyOf` branch applies to.
    """
    if not isinstance(node, dict):
        return
    if "properties" in node and node.get("additionalProperties") is not False:
        yield path
    listed = {*inherited, *_mapping(node, "properties")}
    for key in ("then", "else"):
        added = _mapping(_mapping(node, key), "properties")
        yield from (f"{path}.{key}.{name}" for name in added if name not in listed)
    for key in ("properties", "$defs"):
        for name, child in _mapping(node, key).items():
            yield from _open_objects(child, f"{path}.{name}")
    for key in ("items", "additionalProperties"):
        yield from _open_objects(node.get(key), f"{path}.{key}")
    for key in ("allOf", "oneOf", "anyOf"):
        branches = node.get(key)
        for i, child in enumerate(branches if isinstance(branches, list) else ()):
            yield from _open_objects(child, f"{path}.{key}.{i}", listed)


def _catalog_open_objects(decisions):
    return [
        found
        for did, entry in decisions.items()
        if isinstance(entry, dict)
        for found in _open_objects(entry.get("schema"), did)
    ]


def _enum_values(node):
    if isinstance(node, dict):
        yield from node.get("enum", [])
        if "const" in node:
            yield node["const"]
        for v in node.values():
            yield from _enum_values(v)
    elif isinstance(node, list):
        for v in node:
            yield from _enum_values(v)


def _create_holders(defs):
    """Property names whose schema reaches the Create sentinel."""
    out = set()
    for d in defs.values():
        for prop, s in d.get("properties", {}).items():
            if any(r == "Create" for r in _refs(s)):
                out.add(prop)
    return out


def _ts_data(platform, subnets):
    required = [
        "environments", "environment_mapping", "regions", "infrastructure",
        "key_vault_secrets", "app_config_keys", "retired_config", "capabilities",
        "data_storage", "integrations", "flows", "workload_identity", "authorization",
        "runtime_profile",
    ]  # fmt: skip
    vnet = {"name": "v", "kind": "azure", "cidr": "10.1.1.0/25", "subnets": subnets}
    return {
        "meta": {"schema_version": 1},
        "infrastructure_repos": ["https://x/a-tst-infrastructure"],
        "isolation_zone_repo": "https://x/a-tst-isolation-zone",
        "on_prem_access_required": True,
        "application_repos": {},
        "target_platform": platform,
        **dict.fromkeys(required, "pending_decision"),
        "networks": {"DEV": [vnet]},
    }


def _samples(schema):
    """Values a catalog schema accepts: one per enum value, const, and property."""
    if "enum" in schema or "const" in schema:
        return schema.get("enum", [schema.get("const")])
    if "oneOf" in schema:
        return [v for s in schema["oneOf"] for v in _samples(s)]
    kind = schema.get("type")
    if kind == "array":
        return [[v] for v in _samples(schema.get("items", {}))]
    if kind == "object":
        props = {k: _samples(v) for k, v in schema.get("properties", {}).items()}
        if not props:
            extra = schema.get("additionalProperties")
            return [{"DEV": v} for v in _samples(extra)] if extra else [{}]
        base = {k: v[0] for k, v in props.items()}
        return [base | {k: v} for k, values in props.items() for v in values]
    return [{"integer": 1, "boolean": True}.get(kind, "x")]


FLOW = {
    "kind": "integration",
    "item": "integrations.x",
    "source_network": "a",
    "destination_network": "b",
    "destination": {"ip": "10.0.0.1", "ports": [22]},
}


DEST = {"ip": "10.0.0.1", "ports": [22]}
# each environment-keyed map, by error path: the target_state fields holding that map with one key `e`
ENV_MAPS = {
    "environment_mapping": lambda e: {"environment_mapping": {e: "new"}},
    "networks": lambda e: {"networks": {e: []}},
    "flows": lambda e: {"flows": {e: []}},
    "workload_identity": lambda e: {"workload_identity": {e: {"type": "t", "permissions": []}}},
    "runtime_profile": lambda e: {"runtime_profile": {e: {}}},
    "deployment": lambda e: {"deployment": {e: {}}},
    "integrations[0].destinations": lambda e: {
        "integrations": [{"name": "n", "disposition": "keep", "item": "integrations.n", "destinations": {e: DEST}}]
    },
    "authorization.token_contract.by_environment": lambda e: {
        "authorization": {
            "token_contract": {
                "token_type": "access_token",
                "allowed_callers": [],
                "by_environment": {e: {"issuer": "i", "audience": "a", "tenant": "t"}},
            }
        }
    },
}


def _env_data(**fields):
    return {**_ts_data("ckp", {}), "environments": ["DEV"], "networks": {}, **fields}


class TestSchema:
    def test_catalog_uses_checks_and_config_is_new(self):
        """Decision types have `checks:`, not `rules:`; config requires boolean `is_new` (`true` needs `reason`)."""
        decisions = yaml.safe_load((REFERENCE / "decisions.yaml").read_text())["decisions"]

        assert all("checks" in d and "rules" not in d and "id" not in d for d in decisions.values())

        schema = decisions["config"]["schema"]
        assert "origin" not in schema["properties"] and "is_new" in schema["required"]
        assert schema["properties"]["is_new"] == {"type": "boolean"}

        rule = {
            "if": {"properties": {"is_new": {"const": True}}, "required": ["is_new"]},
            "then": {"required": ["reason"]},
        }
        assert rule in schema["allOf"]

    def test_schema_version_is_an_integer(self):
        """Schema version is an integer."""
        assert isinstance(SCHEMA_VERSION, int)

    def test_every_object_forbids_additional_properties(self):
        """Every object forbids additional properties."""
        defs = _schema()["$defs"]
        for name, d in defs.items():
            if d.get("type") == "object" and "properties" in d:
                assert d.get("additionalProperties") is False, name

    def test_every_catalog_object_with_properties_forbids_additional_properties(self):
        """A fixed-shape object in `decisions.yaml` rejects fields it doesn't list (#166)."""
        path = REFERENCE / "decisions.yaml"

        assert not _catalog_open_objects(yaml.safe_load(path.read_text(encoding="utf-8"))["decisions"])

    @pytest.mark.parametrize(
        "entry",
        [
            param(None, id="null"),
            param(5, id="scalar"),
            param({}, id="no-schema"),
            param({"schema": None}, id="null-schema"),
            param({"schema": 5}, id="scalar-schema"),
            param({"schema": []}, id="list-schema"),
            param({"schema": {"allOf": None, "anyOf": 5}}, id="non-list-branches"),
        ],
    )
    def test_catalog_guard_tolerates_a_malformed_decision_type(self, entry):
        """A missing or malformed decision type or `schema` has nothing to check."""
        assert _catalog_open_objects({"d": entry}) == []

    @pytest.mark.parametrize(
        ("schema", "found"),
        [
            param({"properties": {}}, ["d"], id="top"),
            param({"$defs": {"p": {"properties": {}}}}, ["d.p"], id="defs"),
            param(
                {"items": {"additionalProperties": {"properties": {}}}}, ["d.items.additionalProperties"], id="nested"
            ),
            param({"anyOf": [{"properties": {}}]}, ["d.anyOf.0"], id="branch"),
            param(
                {"allOf": [{"if": {"properties": {"a": {}}}, "then": {"properties": {"b": {}}}}]},
                ["d.allOf.0.then.b"],
                id="undeclared-then",
            ),
            param(
                {"properties": {"a": {}}, "additionalProperties": False, "else": {"properties": {"a": {}}}},
                [],
                id="refining-else",
            ),
            param(
                {
                    "properties": {"a": {}},
                    "additionalProperties": False,
                    "allOf": [{"then": {"properties": {"a": {}}}}],
                },
                [],
                id="refining-then",
            ),
        ],
    )
    def test_catalog_guard_finds_open_objects(self, schema, found):
        """The guard reaches every nesting keyword, ignores `if`, and flags only unlisted `then`/`else` properties."""
        assert _catalog_open_objects({"d": {"schema": schema}}) == found

    def test_all_five_file_types_are_exported(self):
        """All five file types are exported."""
        assert set(FILES) <= set(_schema()["$defs"])


class TestSentinels:
    def test_unknown_is_never_a_member_of_a_fields_own_enum(self):
        """Unknown is never a member of a fields own enum."""
        defs = _schema()["$defs"]
        for name, d in defs.items():
            if name != "Unknown":
                assert "unknown" not in set(_enum_values(d)), name

    def test_sentinels_are_single_member_shared_definitions(self):
        """Sentinels are single member shared definitions."""
        defs = _schema()["$defs"]

        assert defs["Unknown"]["enum"] == ["unknown"]
        assert defs["PendingDecision"]["enum"] == ["pending_decision"]
        assert defs["Create"]["enum"] == ["create"]
        assert defs["PendingTaskResult"]["enum"] == ["pending_task_result"]

    def test_pending_decision_only_reachable_from_target_state(self):
        """Pending decision only reachable from target state."""
        defs = _schema()["$defs"]

        for f in FILES:
            reaches = "PendingDecision" in _reachable(defs, f)
            assert reaches == (f == "TargetState"), f

    def test_create_only_on_mirror_repo_url(self):
        """Create only on mirror repo url."""
        defs = _schema()["$defs"]

        assert _create_holders(defs) == CREATE_FIELDS
        assert "Create" in _reachable(defs, "TargetState")
        for f in set(FILES) - {"TargetState"}:
            assert "Create" not in _reachable(defs, f), f

    def test_maybe_and_pending_compose_sentinels(self):
        """Maybe and pending compose sentinels."""
        assert models.Maybe[int] == int | models.Unknown
        assert models.Pending[int] == int | models.Unknown | models.PendingDecision

    def test_unknown_accepted_where_docs_say_and_rejected_elsewhere(self):
        """Unknown accepted where docs say and rejected elsewhere."""
        from rp_schema.models import TlaInfo

        base = {
            "meta": {"schema_version": 1},
            "tla": "TST",
            "apm_id": "a",
            "business_unit": "b",
            "business_unit_abbr": "B",
            "cost_center": 1,
            "dr_tier": 4,
            "app_owner": "o",
            "app_architect": "a",
            "health_notifications": [],
            "application_repos": {},
            "infrastructure_repos": ["https://x/a-tst-infrastructure"],
            "isolation_zone_repo": "https://x/a-tst-isolation-zone",
            "target_regions": "unknown",
            "on_prem_access_required": "unknown",
        }

        assert TlaInfo(**base).target_regions == "unknown"
        for field in ("business_unit_abbr", "cost_center", "app_architect"):
            assert getattr(TlaInfo(**{**base, field: "unknown"}), field) == "unknown"
        assert TlaInfo(**{**base, "on_prem_access_required": True}).on_prem_access_required is True
        with pytest.raises(ValidationError):  # the SDD fact is required, `unknown` when the SDD is silent
            TlaInfo(**{k: v for k, v in base.items() if k != "on_prem_access_required"})
        with pytest.raises(ValidationError):  # the conventional infrastructure repository is always there
            TlaInfo(**{**base, "infrastructure_repos": []})
        with pytest.raises(ValidationError):  # `tla` is a plain str, so only dr_tier can refuse the sentinel
            TlaInfo(**{**base, "dr_tier": "unknown"})
        with pytest.raises(ValidationError):
            TlaInfo(**base, surprise=1)

    def test_schema_version_must_be_an_integer_not_a_quoted_string(self):
        """Schema version must be an integer not a quoted string."""
        from rp_schema.models import Meta

        assert Meta(schema_version=1).schema_version == 1
        with pytest.raises(ValidationError):
            Meta(schema_version="1.0")
        with pytest.raises(ValidationError):
            Meta(schema_version="1")


class TestReadiness:
    def test_readiness_status_has_unknown_via_sentinel_not_enum(self):
        """Readiness status has unknown via sentinel not enum."""
        from rp_schema.models import Readiness

        r = Readiness(
            meta={"schema_version": 1},
            checks={
                "app_registration": {
                    "DEV": {"status": "unknown"},
                    "UAT": {"status": "requested", "ticket": "https://t"},
                }
            },
        )

        assert r.checks["app_registration"]["DEV"].status == "unknown"
        with pytest.raises(ValidationError):
            Readiness(meta={"schema_version": 1}, checks={"x": {"status": "bogus"}})

    def test_readiness_environment_repository_result_nests_environment_then_repository(self):
        """An `environment_repository` check is a map of environment to repository to result."""
        from rp_schema.models import Readiness

        r = Readiness(meta={"schema_version": 1}, checks={"app_deployed": {"DEV": {"repo1": {"status": "done"}}}})

        assert r.checks["app_deployed"]["DEV"]["repo1"].status == "done"

    def test_readiness_rejects_results_nested_deeper_than_environment_then_repository(self):
        """No scope nests a result three maps deep."""
        from rp_schema.models import Readiness

        with pytest.raises(ValidationError):
            Readiness(meta={"schema_version": 1}, checks={"x": {"DEV": {"repo1": {"r": {"status": "done"}}}}})


class TestTargetState:
    def test_target_state_accepts_pending_decision_and_create(self):
        """Target state accepts pending decision and create."""
        from rp_schema.models import TargetState

        required = [
            "networks", "environments", "environment_mapping", "regions", "infrastructure",
            "key_vault_secrets", "app_config_keys", "retired_config", "capabilities",
            "data_storage", "integrations", "flows", "workload_identity", "authorization",
            "runtime_profile",
        ]  # fmt: skip
        data = {
            "meta": {"schema_version": 1},
            "infrastructure_repos": ["https://x/a-tst-infrastructure"],
            "isolation_zone_repo": "https://x/a-tst-isolation-zone",
            "on_prem_access_required": True,
            "application_repos": {
                "a": {"will_migrate": True, "mirror_repo_url": "create"},
                "b": {"will_migrate": "pending_decision"},
            },
            "target_platform": "pending_decision",
            **dict.fromkeys(required, "pending_decision"),
        }

        ts = TargetState.model_validate(data)

        assert ts.application_repos["a"].mirror_repo_url == "create"
        with pytest.raises(ValidationError):  # copied from tla_info: a list of URLs, never create
            TargetState.model_validate({**data, "infrastructure_repos": "create"})
        assert ts.deployment is None  # the one optional top-level field
        with pytest.raises(ValidationError):
            TargetState.model_validate({**data, "target_platform": "bogus"})
        with pytest.raises(ValidationError):  # required: absent is not allowed
            TargetState.model_validate({k: v for k, v in data.items() if k != "regions"})

    def test_aca_allows_only_one_aca_delegated_subnet_per_environment(self):
        """#86: two `Microsoft.App/environments` subnets fail on `aca`, and are ignored on `ckp`."""
        from rp_schema.models import TargetState

        d = {"cidr": "10.1.1.0/27", "delegation": "Microsoft.App/environments"}
        two = {"a": d, "b": {**d, "cidr": "10.1.1.32/27"}}
        TargetState.model_validate(_ts_data("aca", {"a": d, "b": {"cidr": "10.1.1.32/27"}}))
        TargetState.model_validate(_ts_data("ckp", two))

        with pytest.raises(ValidationError, match="DEV"):
            TargetState.model_validate(_ts_data("aca", two))

    def test_deployed_networks_reject_malformed_input(self):
        """#86: the old list form and a subnet that is not a mapping fail cleanly."""
        from pydantic import TypeAdapter

        from rp_schema.models import TlaInfo

        ta = TypeAdapter(TlaInfo.model_fields["deployed_networks"].annotation)
        ta.validate_python({"DEV": {"v": {"cidr": "10.1.1.0/25", "subnets": {"a": {"cidr": "10.1.1.0/27"}}}}})

        for bad in (
            {"DEV": [{"name": "v", "kind": "azure"}]},  # the old list form
            {"DEV": {"v": {"subnets": {"a": "10.1.1.0/27"}}}},  # subnet not a mapping
            {"DEV": {"v": {"subnets": ["a"]}}},  # subnets not keyed
        ):
            with pytest.raises(ValidationError):
                ta.validate_python(bad)


class TestDecisions:
    def test_decision_file_round_trip(self):
        """Decision file round trip."""
        from rp_schema.models import DecisionFile

        d = DecisionFile(
            meta={"schema_version": 1},
            suggestions={
                "x": {
                    "disposition": "token_claim",
                    "target": "department",
                    "raised_by": {"inputs": ["a"]},
                }
            },
            answers={"x": {"disposition": "token_claim", "decided_by": "A", "fingerprint": "9f2c41d7"}},
        )

        assert d.answers["x"].fingerprint == "9f2c41d7"
        assert DecisionFile.model_validate(d.model_dump(mode="json", exclude_none=True)) == d

    def test_decision_item_holds_every_catalog_value(self):
        """Every item property and value in `decisions.yaml` can be stored in a `DecisionItem`."""
        path = REFERENCE / "decisions.yaml"
        rejected = []
        for did, entry in yaml.safe_load(path.read_text(encoding="utf-8"))["decisions"].items():
            for prop, schema in entry["schema"]["properties"].items():
                for value in _samples(schema):
                    try:
                        DecisionItem.model_validate({prop: value})
                    except ValidationError:
                        rejected.append(f"{did}.{prop}={value!r}")

        assert not rejected


class TestTaskResults:
    def test_entra_onboarding_results_are_keyed_by_environment_with_a_ticket(self):
        """Entra onboarding results are keyed by environment, each with its client ID and ticket."""
        from rp_schema.models import TASK_RESULTS

        m = TASK_RESULTS["entra_onboarding"]

        r = m.model_validate(
            {"meta": {"schema_version": 1}, "environments": {"DEV": {"client_id": "c", "ticket": "https://t/1"}}}
        )

        assert r.environments["DEV"].client_id == "c"
        with pytest.raises(ValidationError):  # the ticket URL is required
            m.model_validate({"meta": {"schema_version": 1}, "environments": {"DEV": {"client_id": "c"}}})
        assert m.__name__ in _schema()["$defs"]

    def test_infrastructure_deployed_results_hold_networks_and_store_endpoints_per_environment(self):
        """#68: the deployed azure records and migrated store endpoints, keyed by environment, with a ticket."""
        from rp_schema.models import TASK_RESULTS

        m = TASK_RESULTS["infrastructure_deployed"]
        net = {"v": {"subscription": "s", "cidr": "10.0.0.0/24", "subnets": {"a": {"cidr": "10.0.0.0/27"}}}}
        env = {"networks": net, "data_stores": {"tst-orders": {"ip": "10.0.0.5", "ports": [5432]}}, "ticket": "u"}

        r = m.model_validate({"meta": {"schema_version": 1}, "environments": {"DEV": env}})

        assert r.environments["DEV"].data_stores["tst-orders"].ports == [5432]
        with pytest.raises(ValidationError):  # the ticket URL is required
            m.model_validate({"meta": {"schema_version": 1}, "environments": {"DEV": {"networks": [net]}}})
        assert m.__name__ in _schema()["$defs"]

    @pytest.mark.parametrize(
        "networks",
        [
            param(
                [{"name": "v", "subscription": "s", "cidr": "c", "subnets": {}}], id="vnets-list"
            ),  # the old list form
            param(
                {"v": {"subscription": "s", "cidr": "c", "subnets": {"a": "10.0.0.0/27"}}}, id="subnet-string"
            ),  # subnet not a mapping
            param(
                {"v": {"subscription": "s", "cidr": "c", "subnets": {"a": {}}}}, id="subnet-empty-mapping"
            ),  # subnet cidr is required
        ],
    )
    def test_infrastructure_deployed_rejects_malformed_networks(self, networks):
        """#86: the task result's networks must be VNet name -> VNet with keyed subnets that carry a cidr."""
        from rp_schema.models import TASK_RESULTS

        env = {"networks": networks, "ticket": "u"}

        with pytest.raises(ValidationError):
            TASK_RESULTS["infrastructure_deployed"].model_validate(
                {"meta": {"schema_version": 1}, "environments": {"DEV": env}}
            )

    def test_flow_source_network_is_derived_from_networks_not_a_gap(self):
        """#86: `source_network` is a Derived Origin, so aca no longer leaves it undefined."""
        from rp_schema.models import TargetState  # ruff: ignore[unused-import] - ensures models are built

        origin = _schema()["$defs"]["Flow"]["properties"]["source_network"]["x-origin"]

        assert origin["derived"] == "networks"
        assert "gap" not in origin

    def test_audience_is_pending_task_result_until_onboarded_but_tenant_is_not(self):
        """Only the task-sourced `audience` names the `pending_task_result` sentinel in the export."""
        props = _schema()["$defs"]["EnvironmentToken"]["properties"]

        assert {"$ref": "#/$defs/PendingTaskResult"} in props["audience"]["anyOf"]
        assert "PendingTaskResult" not in json.dumps({k: v for k, v in props.items() if k != "audience"})


class TestCurrentState:
    def test_current_state_accepts_doc_example_and_sentinels(self):
        """Current state accepts doc example and sentinels."""
        from rp_schema.models import CurrentState

        kwargs = {
            "meta": {"schema_version": 1},
            "repositories": {
                "r": {
                    "url": "https://x",
                    "runtime_behavior": {
                        "liveness_probe": {"port": 443, "path": "/health"},
                        "readiness_probe": "absent",
                        "graceful_shutdown": "unknown",
                    },
                    "config_items": [
                        {
                            "name": "n",
                            "kind": "unknown",
                            "location": "unknown",
                            "access": "env_var",
                            "is_secret": "unknown",
                            "environments": ["DEV"],
                        }
                    ],
                    "ldap_lookups": "none",
                    "ntappsec": "unknown",
                    "authorization": "unknown",
                }
            },
            "dependency_lifecycles": [],
            "data_storage": [],
            "integrations": [],
            "environments": ["DEV"],
            "runtime_profile": {"DEV": {"r": {"instances": 1, "cpu": "unknown", "memory": "1 GB"}}},
            "deployment": {"DEV": {"r": [{"app_name": "a", "manifest_path": "m.yml", "command": None}]}},
        }

        assert CurrentState(**kwargs).repositories["r"].ntappsec == "unknown"
        with pytest.raises(ValidationError):  # pending_decision is target_state only
            CurrentState(**{**kwargs, "environments": "pending_decision"})

    def test_explicit_null_for_optional_field_is_rejected_but_absent_key_is_accepted(self):
        """Explicit null for optional field is rejected but absent key is accepted."""
        from rp_schema.models import TargetMeta

        assert TargetMeta.model_validate({"schema_version": 1}).fingerprints is None
        with pytest.raises(ValidationError):
            TargetMeta.model_validate({"schema_version": 1, "fingerprints": None})


class TestFlowsAndProcesses:
    def test_flows_are_pending_per_environment(self):
        """One environment's flows can be pending while another's are listed."""
        from rp_schema.models import TargetState

        flows = {"DEV": [FLOW], "PROD": "pending_task_result"}

        ts = TargetState.model_validate({**_ts_data("ckp", {}), "flows": flows})

        assert ts.flows["PROD"] == "pending_task_result"

    @pytest.mark.parametrize(
        "flows",
        [
            param("pending_task_result", id="bare sentinel"),
            param([FLOW], id="bare list"),
            param({"DEV": [{**FLOW, "environment": "DEV"}]}, id="environment on a flow"),
        ],
    )
    def test_flows_reject_the_unkeyed_shapes(self, flows):
        """`flows` is keyed by environment, and a flow doesn't repeat it."""
        from rp_schema.models import TargetState

        with pytest.raises(ValidationError):
            TargetState.model_validate({**_ts_data("ckp", {}), "flows": flows})

    def test_process_type_is_separate_from_health_check_type(self):
        """`type` names the process; `health_check_type` names its health check."""
        from rp_schema.models.current_state import Process

        process = Process.model_validate({"type": "worker", "command": None, "health_check_type": "process"})

        assert (process.type, process.health_check_type) == ("worker", "process")

    def test_process_type_is_required(self):
        """A process record without its type is rejected."""
        from rp_schema.models.current_state import Process

        with pytest.raises(ValidationError):
            Process.model_validate({"command": None})

    @pytest.mark.parametrize(
        "extra",
        [
            param({}, id="absent"),
            param({"disk_quota": "1G"}, id="quota"),
            param({"disk_quota": "unknown"}, id="unknown"),
        ],
    )
    def test_runtime_profile_disk_quota_is_optional(self, extra):
        """`disk_quota` may be recorded, `unknown`, or absent."""
        from rp_schema.models.current_state import RuntimeProfile

        data = {"instances": 1, "cpu": "unknown", "memory": "1 GB", **extra}

        assert RuntimeProfile.model_validate(data).disk_quota == extra.get("disk_quota")


class TestEnvironmentKeyedMaps:
    @pytest.mark.parametrize("path", [param(p, id=p) for p in ENV_MAPS])
    def test_environment_keyed_maps_reject_unknown_environments(self, path):
        """#160: a key outside `environments` fails, naming the map and the key."""
        from rp_schema.models import TargetState

        TargetState.model_validate(_env_data(**ENV_MAPS[path]("DEV")))

        with pytest.raises(ValidationError, match=re.escape(f"{path}: 'QA' is not in environments")):
            TargetState.model_validate(_env_data(**ENV_MAPS[path]("QA")))

    @pytest.mark.parametrize(
        "pending", [param("unknown", id="unknown"), param("pending_decision", id="pending-decision")]
    )
    def test_unknown_environment_check_waits_for_environments(self, pending):
        """#160: while `environments` isn't a list yet, no key can be unknown."""
        from rp_schema.models import TargetState

        TargetState.model_validate(_env_data(environments=pending, flows={"QA": []}))

    @pytest.mark.parametrize("bad", [param(None, id="null"), param(5, id="number"), param("DEV", id="string")])
    @pytest.mark.parametrize(
        "field",
        [
            param("flows", id="flows"),
            param("environment_mapping", id="environment-mapping"),
            param("deployment", id="deployment"),
        ],
    )
    def test_environment_keyed_maps_reject_non_mappings(self, field, bad):
        """#160: a scalar or null where a map is expected is a validation error, not a crash."""
        from rp_schema.models import TargetState

        with pytest.raises(ValidationError):
            TargetState.model_validate(_env_data(**{field: bad}))
