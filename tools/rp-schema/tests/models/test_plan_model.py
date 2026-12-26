"""Seam: the `plan.yaml` model, `models.PlanFile` (ADR 0023, docs/data-plan.md)."""

import pytest
from pydantic import ValidationError
from pytest import param

from rp_schema import models
from rp_schema.models import PlanFile, export_schema


def node(task_id, status="planned", requires=(), **key):
    """A node dict with the given key fields and edges."""
    return {"task_id": task_id, **key, "status": status, "requires": list(requires)}


def edge(task_id, kind="requires", when=None, **key):
    """An edge dict pointing at the node with the given key."""
    e = {"node": {"task_id": task_id, **key}, "kind": kind}
    return e | ({"when": when} if when else {})


VALID = {
    "meta": {"schema_version": 1},
    "nodes": [
        node("tla_access", status="complete", ticket="https://t/1"),
        node("mirror_repo", repository="repo1", requires=[edge("tla_access")]),
        node(
            "helm_values",
            environment="DEV",
            repository="repo1",
            requires=[edge("mirror_repo", kind="same_repository", repository="repo1")],
        )
        | {"fingerprints": {"application.DEV.repo1": "71d4b8fa"}},
        node("migrate_secrets", environment="DEV", status="waiting_on_inputs"),
        node("app_deploy", environment="DEV", repository="repo1", status="complete"),
        node(
            "app_deploy",
            environment="DEV",
            repository="repo1",
            n=1,
            requires=[
                edge("app_deploy", kind="follow_up", environment="DEV", repository="repo1"),
                edge("migrate_secrets", when="consumes_secret", environment="DEV"),
            ],
        ),
        node(
            "app_deploy",
            environment="UAT",
            repository="repo1",
            status="withdrawn",
            requires=[edge("app_deploy", kind="environments_in_order", environment="DEV", repository="repo1", n=1)],
        ),
    ],
}


def plan_with(*nodes):
    """A valid-meta plan with exactly these nodes."""
    return {"meta": {"schema_version": 1}, "nodes": list(nodes)}


def errors(doc):
    """The validation error messages for `doc`, one per line; fails if it validates."""
    with pytest.raises(ValidationError) as e:
        PlanFile.model_validate(doc)
    return "\n".join(err["msg"] for err in e.value.errors())


class TestPlanFile:
    def test_valid_plan_loads_with_every_key_shape_edge_kind_and_a_conditional_edge(self):
        """A plan with each key shape, a follow-up, each edge kind and a conditional edge loads."""
        plan = PlanFile.model_validate(VALID)
        follow_up = plan.nodes[5]

        assert follow_up.n == 1 and plan.nodes[0].n == 0
        assert follow_up.requires[1].when == "consumes_secret"
        assert {e.kind for n in plan.nodes for e in n.requires} == {
            "requires",
            "same_repository",
            "follow_up",
            "environments_in_order",
        }
        assert plan.nodes[2].fingerprints == {"application.DEV.repo1": "71d4b8fa"}

    def test_plan_is_a_file_model_in_the_schema_export(self):
        """The plan model is exported alongside the other file types."""
        assert PlanFile in models.FILE_MODELS
        assert "PlanFile" in export_schema()["$defs"]

    def test_edge_condition_set_is_shared_with_the_task_catalog(self):
        """`when` uses the task catalog's edge-condition set, not a copy."""
        from rp_schema.models import catalogs, plan

        assert plan.EdgeCondition is catalogs.EdgeCondition

    def test_duplicate_node_keys_are_rejected(self):
        """Two nodes with the same key are rejected."""
        msg = errors(plan_with(node("a", environment="DEV"), node("a", environment="DEV", status="complete")))

        assert "duplicate" in msg and "a(DEV)" in msg

    def test_same_task_with_different_n_is_not_a_duplicate(self):
        """A follow-up differs from its predecessor only by `n`."""
        PlanFile.model_validate(plan_with(node("a"), node("a", n=1, requires=[edge("a", kind="follow_up")])))

    def test_edge_to_unknown_node_is_rejected(self):
        """An edge whose node matches no node in the file is rejected."""
        msg = errors(plan_with(node("a", environment="DEV"), node("b", requires=[edge("a", environment="UAT")])))

        assert "unknown node a(UAT)" in msg

    def test_edge_from_a_node_to_itself_is_rejected(self):
        """A self edge is rejected as such, not as a one-node cycle."""
        msg = errors(plan_with(node("a", requires=[edge("a")])))

        assert "to itself" in msg

    def test_cycle_is_rejected_naming_every_node_in_it(self):
        """A cycle is rejected and the error names each node on it."""
        msg = errors(
            plan_with(
                node("alpha", requires=[edge("gamma", repository="r")]),
                node("beta", requires=[edge("alpha")]),
                node("gamma", repository="r", requires=[edge("beta")]),
                node("delta", requires=[edge("alpha")]),
            )
        )

        cycle = msg.split("cycle: ", 1)[1]

        assert set(cycle.split(" -> ")) == {"alpha", "beta", "gamma(r)"}

    @pytest.mark.parametrize(
        "kind",
        [
            param("environments_in_order", id="environments-in-order"),
            param("same_repository", id="same-repository"),
            param("follow_up", id="follow-up"),
        ],
    )
    def test_when_on_a_non_requires_edge_is_rejected(self, kind):
        """`when` is only allowed on a `requires` edge."""
        msg = errors(plan_with(node("a"), node("b", requires=[edge("a", kind=kind, when="consumes_secret")])))

        assert "when" in msg

    @pytest.mark.parametrize(
        "nodes",
        [
            param("missing", id="missing"),
            param(None, id="null"),
            param(5, id="number"),
            param("a", id="string"),
            param([None], id="list-of-null"),
            param([5], id="list-of-number"),
            param(["a"], id="list-of-string"),
            param([["a"]], id="nested-list"),
            param([{}], id="empty-node"),
            param([{"status": "planned"}], id="status-only"),
        ],
    )
    def test_malformed_nodes_are_validation_errors(self, nodes):
        """A missing, null, scalar or non-mapping node, or a scalar `nodes`, is a validation error."""
        doc = {"meta": {"schema_version": 1}} | ({} if nodes == "missing" else {"nodes": nodes})
        errors(doc)

    @pytest.mark.parametrize(
        "change",
        [
            param({"status": "blocked"}, id="unknown-status"),
            param({"status": None}, id="null-status"),
            param({"n": -1}, id="negative-n"),
            param({"n": 1.5}, id="float-n"),
            param({"n": "1"}, id="string-n"),
            param({"task_id": None}, id="null-task-id"),
            param({"ticket": None}, id="null-ticket"),
            param({"fingerprints": "abc"}, id="fingerprints-string"),
            param({"fingerprints": ["abc"]}, id="fingerprints-list"),
            param({"fingerprints": {"s": 1}}, id="fingerprint-number"),
            param({"fingerprints": {"s": None}}, id="fingerprint-null"),
            param({"surprise": 1}, id="extra-key"),
        ],
    )
    def test_malformed_node_fields_are_validation_errors(self, change):
        """Unknown status, bad `n`, null optional fields, and non-string fingerprints are rejected."""
        errors(plan_with(node("a") | change))

    @pytest.mark.parametrize(
        "bad_edge",
        [
            param("a", id="string"),
            param(None, id="null"),
            param(["a"], id="list"),
            param({"kind": "requires"}, id="kind-only"),
            param({"node": "a", "kind": "requires"}, id="node-string"),
            param({"node": {"task_id": "a"}}, id="no-kind"),
            param({"node": {"task_id": "a"}, "kind": "chain"}, id="unknown-kind"),
            param(
                {"node": {"task_id": "a"}, "kind": "requires", "when": "consumes_db"}, id="when-on-unknown-node-kind"
            ),
            param({"node": {"task_id": "a", "n": -1}, "kind": "requires"}, id="negative-n"),
        ],
    )
    def test_malformed_edges_are_validation_errors(self, bad_edge):
        """A bare-string edge, one without `node` or `kind`, or with unknown `kind` or `when`, is rejected."""
        errors(plan_with(node("a"), node("b", requires=[bad_edge])))

    def test_requires_that_is_not_a_list_is_a_validation_error(self):
        """A scalar `requires` is a validation error, not a crash."""
        errors(plan_with(node("a") | {"requires": "a"}))
