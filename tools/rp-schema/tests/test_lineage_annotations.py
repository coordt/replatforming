"""Annotate (#45): the TLA-level fields and the infrastructure part have no Lineage map problems."""

import re

from rp_schema.lineage_check import check_lineage, rule_problem
from rp_schema.models import TASK_RESULTS, CurrentState, TargetState, TlaInfo
from rp_schema.models.target_state import (
    AppConfigKey,
    ContractSetting,
    DataStore,
    HelmValue,
    Integration,
    KeyVaultSecret,
    RetiredConfig,
)
from tests.conftest import REFERENCE

GROUP = {
    "infrastructure_repos",
    "isolation_zone_repo",
    "on_prem_access_required",
    "target_platform",
    "environments",
    "environment_mapping",
    "regions",
    "infrastructure",
    "networks",
    "workload_identity",
    "key_vault_secrets",
    "data_storage",
    "application_repos",
    "app_config_keys",
    "retired_config",
    "capabilities",
    "integrations",
    "flows",
    "authorization",
    "runtime_profile",
    "deployment",
}


class TestTargetStateOrigins:
    def test_identity_crosswalk_to_is_a_resolving_rule(self):
        """#55: `identity_crosswalk.to` is stated in `ldap-attribute-map.yaml`."""
        from rp_schema.lineage_check import rule_problem

        origin = TargetState.model_json_schema()["$defs"]["IdentityCrosswalk"]["properties"]["to"]["x-origin"]

        assert origin == {"rule": "ldap-attribute-map.yaml#identity_crosswalk.to"}
        assert rule_problem(REFERENCE, origin["rule"]) is None

    def test_group_has_no_lineage_problems(self):
        """Gaps are counted, not failed."""
        problems = check_lineage(TargetState, CurrentState, TlaInfo, REFERENCE, TASK_RESULTS)

        # a problem is `<row path>: <why>`; the group is the path's first segment
        mine = [p for p in problems if re.split(r"[.\[]", p.partition(":")[0])[0] in GROUP]

        assert mine == []

    def test_authorization_claims_is_the_ldap_attributes_target_decision_alone(self):
        """#52: `claims` no longer copies `oid`/`tid` from the crosswalk."""
        claims = TargetState.model_json_schema()["$defs"]["Authorization"]["properties"]["claims"]

        assert set(claims["x-origin"]) <= {"decision", "note"}
        assert claims["x-origin"]["decision"] == "ldap_attributes.target"
        assert "oid" not in claims["x-origin"].get("note", "")

    def test_ckp_cluster_network_is_the_ckp_cluster_decision_not_a_gap(self):
        """The `ckp_cluster` network record is the `ckp_cluster` decision, not a Gap."""
        from rp_schema.models.target_state import CkpClusterNetwork

        for name, f in CkpClusterNetwork.model_fields.items():
            assert "gap" not in f.json_schema_extra["x-origin"], name
        assert (
            CkpClusterNetwork.model_fields["name"].json_schema_extra["x-origin"]["decision"]
            == "ckp_cluster.ckp_cluster"
        )

    def test_ckp_cluster_decision_resolves_in_the_networks_catalog(self):
        """The `ckp_cluster` decision resolves in the networks catalog."""
        import yaml

        from rp_schema.lineage_check import rule_problem

        decisions = yaml.safe_load((REFERENCE / "decisions.yaml").read_text())["decisions"]
        entry = decisions["ckp_cluster"]

        assert rule_problem(REFERENCE, entry["resolves_in"]) is None

    def test_data_storage_catalog_requires_destination_only_for_keep(self):
        """#53: a kept store's endpoint is decided; a migrated store's is not."""
        import yaml

        decisions = yaml.safe_load((REFERENCE / "decisions.yaml").read_text())["decisions"]
        schema = decisions["data_storage"]["schema"]

        # No JSON Schema validator is installed, so read the conditional rules directly.
        requires = {
            frozenset(
                c["if"]["properties"]["disposition"].get("enum") or [c["if"]["properties"]["disposition"]["const"]]
            ): set(c["then"]["required"])
            for c in schema["allOf"]
        }

        assert "destination" in requires[frozenset({"keep"})]
        assert not any("destination" in r for k, r in requires.items() if "keep" not in k)
        assert set(schema["properties"]["destination"]["required"]) == {"ip", "ports"}

    def test_datastore_destination_is_the_data_storage_destination_decision(self):
        """A kept store's `destination` is the `data_storage.destination` decision."""
        defs = TargetState.model_json_schema()["$defs"]

        assert defs["DataStore"]["properties"]["destination"]["x-origin"]["decision"] == "data_storage.destination"
        assert "destination" not in defs["DataStore"].get("required", [])

    def test_migrated_store_endpoint_is_a_task_origin_not_a_gap(self):
        """#68: a migrated store's endpoint comes from the infrastructure_deployed result."""
        props = TargetState.model_json_schema()["$defs"]["DataStore"]["properties"]

        assert props["deployed_endpoint"]["x-origin"]["task"] == "infrastructure_deployed.{environment}.data_stores.*"
        assert "gap" not in props["destination"]["x-origin"]
        assert {"$ref": "#/$defs/PendingTaskResult"} in props["deployed_endpoint"]["anyOf"]
        assert not [
            p
            for p in check_lineage(TargetState, CurrentState, TlaInfo, REFERENCE, TASK_RESULTS)
            if "data_storage" in p
        ]

    def test_flow_destination_is_derived_from_the_deployed_endpoint(self):
        """#68: the flow endpoint is Derived from the task-sourced endpoint."""
        flow = TargetState.model_json_schema()["$defs"]["Flow"]["properties"]["destination"]

        assert flow["x-origin"]["derived"] == "data_storage[*].deployed_endpoint"

    def test_by_environment_is_environment_keyed_environment_token_model(self):
        """#54: the fixed issuer/audience/tenant key set is a model; each field is its own Gap row."""
        defs = TargetState.model_json_schema()["$defs"]
        by_env = defs["TokenContract"]["properties"]["by_environment"]

        assert by_env["x-keys"] == [{"derived": "environments"}]
        assert "x-origin" not in by_env  # a dict field is not a row; its leaves are

        token = defs["EnvironmentToken"]
        assert set(token["properties"]) == {"issuer", "audience", "tenant"}
        assert set(token["required"]) == {"issuer", "audience", "tenant"}

        origins = {
            k: {kind: v for kind, v in p["x-origin"].items() if kind != "note"} for k, p in token["properties"].items()
        }
        assert origins == {  # #67, ADR 0021
            "tenant": {"rule": "entra-tenants.yaml#tenants.{environment}.tenant"},
            "audience": {"task": "entra_onboarding.{environment}.client_id"},
            "issuer": {"derived": "authorization.token_contract.by_environment.*.tenant"},
        }
        assert not [
            p
            for p in check_lineage(TargetState, CurrentState, TlaInfo, REFERENCE, TASK_RESULTS)
            if "by_environment" in p
        ]

    def test_a_rule_can_cite_a_decision_types_item_id_template(self):
        """#84: `decisions.<type>.trigger.item_id` resolves."""
        assert rule_problem(REFERENCE, "decisions.yaml#decisions.config.trigger.item_id") is None

    def test_a_rule_citing_an_unknown_decision_type_is_reported(self):
        """#84: an unknown decision type in a Rule address does not resolve."""
        assert "nope" in rule_problem(REFERENCE, "decisions.yaml#decisions.nope.trigger.item_id")

    def test_item_id_fields_cite_their_types_template_not_a_gap(self):
        """#84: every item ID field is a Rule Origin on its decision type item_id, never a Gap."""
        classes = (HelmValue, KeyVaultSecret, AppConfigKey, RetiredConfig, ContractSetting, DataStore, Integration)
        origins = [
            c.model_fields[n].json_schema_extra["x-origin"]
            for c in classes
            for n in ("item", "items")
            if n in c.model_fields
        ]

        assert len(origins) == 7
        assert all("gap" not in o and o["rule"].endswith(".trigger.item_id") for o in origins)
