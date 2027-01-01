"""Edge routing is replaced one route at a time (#269).

Seams: `rp-schema target-state` and `extract`, the decision catalog's schema, the checks, and the decision tool.
"""

import shutil

import pytest
import yaml
from pytest import param

from rp_schema.checks import CHECKS, Inputs
from rp_schema.decision_tool import ToolError, save, view
from rp_schema.planner import PlanError, validate_answers
from tests.conftest import REFERENCE

from .test_extract import put
from .test_extract import root as extract_root  # ruff: ignore[unused-import]
from .test_extract import run as extract
from .test_suggestions import inputs, run, suggestions
from .test_target_state_agent import CURRENT, MIGRATING, answered, target_state, tla_repo

ITEM = "capability_disposition.edge_routing"
REPORT_PATH = "evidence/capability-edge-routing.md"
ZUUL = {"capability": "edge_routing", "mechanisms": ["zuul"], "consumers": [{"file": "A.java"}]}
ROUTES = {"browser-to-ui": "kubernetes_ingress", "ui-to-api": "central_apim"}
CATALOG = yaml.safe_load((REFERENCE / "decisions.yaml").read_text())["decisions"]["capability_disposition"]


def report(behaviors):
    """An edge routing report whose one repository lists these `behaviors`, as YAML text."""
    entry = "{applicability: present, activation: active, mechanisms: [zuul], consumers: [{file: A.java}]"
    return f"```yaml\ncapability: edge_routing\nrepositories:\n  repo1: {entry}, behaviors: {behaviors}}}\n```\n"


def inbound(name, caller, target, direction="inbound", protocol="https"):
    """A current_state integration record."""
    return {
        "name": name,
        "direction": direction,
        "counterparty": caller,
        "protocol": protocol,
        "repositories_affected": [target] if target else [],
        "destinations": {},
    }


def routed(tmp_path, *integrations, disposition=None):
    """A TLA with a `ui`, two services and a gateway, and these integrations."""
    decisions = {} if disposition is None else {"capability_disposition": disposition}
    root = tla_repo(tmp_path, **decisions, **MIGRATING)
    repos = {r: {"url": f"https://x/{r}"} for r in ("api", "facade", "gateway")}
    repos["ui"] = {"url": "https://x/ui", "description": {"type": "web_frontend"}}
    repos["gateway"]["capabilities"] = [ZUUL]
    current = CURRENT | {"repositories": repos, "integrations": list(integrations)}
    (root / "data" / "tst" / "current_state.yaml").write_text(yaml.safe_dump(current))
    return root


def with_report(root, behaviors):
    """Give the TLA an edge routing report with these `behaviors`."""
    (root / "data" / "tst" / "evidence").mkdir()
    (root / "data" / "tst" / REPORT_PATH).write_text(report(behaviors))


@pytest.mark.parametrize(
    ("caller", "target", "mechanism"),
    [
        param("Internal users", "ui", "kubernetes_ingress", id="into-a-user-interface"),
        param("ui", "api", "central_apim", id="into-an-api-a-user-interface-calls"),
        param("Finance Reporting", "api", "central_apim", id="into-an-api-another-tla-calls"),
        param("api", "facade", "cluster_internal", id="into-an-api-only-this-tla-calls"),
    ],
)
def test_each_route_is_suggested_from_who_calls_it(tmp_path, caller, target, mechanism):
    """One row of #269's table."""
    root = routed(tmp_path, inbound("A route", caller, target), inbound("Out", "api", "api", direction="outbound"))
    run(root)

    assert suggestions(root, "capability_disposition")[ITEM] == {
        "disposition": "replace",
        "routes": {"a-route": mechanism},
    }
    assert inputs(root, "capability_disposition")[ITEM] == [
        "current_state.integrations.A route",
        "current_state.repositories.gateway.capabilities.capability.edge_routing",
    ]


def test_an_api_with_one_outside_caller_goes_through_apim_on_every_route(tmp_path):
    """The table is per API."""
    root = routed(tmp_path, inbound("From facade", "facade", "api"), inbound("From ui", "ui", "api"))
    run(root)

    assert suggestions(root, "capability_disposition")[ITEM]["routes"] == {
        "from-facade": "central_apim",
        "from-ui": "central_apim",
    }


def test_two_records_of_one_route_share_its_key(tmp_path):
    """Same slug, target and mechanism: nothing is lost."""
    root = routed(tmp_path, inbound("From ui", "ui", "api"), inbound("from-UI", "ui", "api"))
    run(root)

    assert suggestions(root, "capability_disposition")[ITEM]["routes"] == {"from-ui": "central_apim"}
    assert "current_state.integrations.from-UI" in inputs(root, "capability_disposition")[ITEM]


@pytest.mark.parametrize(
    ("second", "message"),
    [
        param(inbound("from-ui", "x", "facade"), "'From ui' and 'from-ui'", id="same-slug-other-mechanism"),
        param(inbound("from-ui", "ui", "facade"), "'From ui' and 'from-ui'", id="same-slug-other-target"),
        param(inbound("Orphan", "ui", None), "'Orphan' has no repositories_affected", id="no-target"),
    ],
)
def test_a_route_is_never_dropped(tmp_path, second, message):
    """The run fails instead."""
    root = routed(tmp_path, inbound("From ui", "ui", "api"), second)
    result, _ = target_state(root)

    assert result.exit_code == 1 and message in result.output, result.output


@pytest.mark.parametrize(
    ("protocol", "is_route"),
    [("http", True), ("HTTPS", True), ("unknown", True), ("sftp", False), ("mq", False), ("jdbc", False)],
)
def test_only_http_integrations_are_routes(tmp_path, protocol, is_route):
    """A gateway routes HTTP."""
    root = routed(tmp_path, inbound("A route", "ui", "api"), inbound("Other", "x", "api", protocol=protocol))
    run(root)

    assert ("other" in suggestions(root, "capability_disposition")[ITEM]["routes"]) is is_route


def test_with_no_inbound_integration_no_mechanism_is_suggested(tmp_path):
    """Never one mechanism for the whole TLA."""
    root = routed(tmp_path)
    run(root)

    assert suggestions(root, "capability_disposition")[ITEM] == {"disposition": "replace"}


def test_the_catalogs_route_mechanisms_are_the_capabilitys():
    """decisions.yaml repeats capabilities.yaml."""
    edge = yaml.safe_load((REFERENCE / "capabilities.yaml").read_text())["capabilities"]["edge_routing"]
    routes = CATALOG["schema"]["properties"]["routes"]

    assert set(routes["additionalProperties"]["enum"]) == set(edge["mechanisms"])


@pytest.mark.parametrize(
    ("cap", "fields", "message"),
    [
        ("resilience", {"routes": ROUTES}, "resilience: routes"),
        ("resilience", {"mechanism": "x", "not_covered": []}, "resilience: not_covered"),
        ("edge_routing", {"mechanism": "kubernetes_ingress"}, "edge_routing: mechanism"),
    ],
)
def test_each_capability_takes_only_its_own_fields(tmp_path, cap, fields, message):
    """Rejected when the answer is saved."""
    iid = f"capability_disposition.{cap}"
    suggestion = {"disposition": "replace"}
    decision = {"meta": {"schema_version": 1}, "suggestions": {iid: suggestion}, "answers": {}}
    root = tla_repo(tmp_path, capability_disposition=decision)
    query = {"tla": ["tst"], "did": ["capability_disposition"]}
    body = {"version": view(root, query)["version"], "decided_by": "Alice", "answers": {iid: suggestion | fields}}

    with pytest.raises(ToolError, match=message):
        save(root, query, body)


def test_the_reports_behaviors_are_copied_to_not_covered(tmp_path):
    """The suggestion lists what may be lost."""
    root = routed(tmp_path, inbound("A route", "ui", "api"))
    with_report(root, "[{name: Drops cookies, decision: edge_routing}, {name: CSRF token, decision: security}]")
    run(root)

    assert suggestions(root, "capability_disposition")[ITEM]["not_covered"] == [
        {"name": "Drops cookies", "decision": "edge_routing"},
        {"name": "CSRF token", "decision": "security"},
    ]
    assert REPORT_PATH in inputs(root, "capability_disposition")[ITEM]


@pytest.mark.parametrize(
    "behaviors",
    ["5", "{name: x}", "[x]", "[{name: x}]", "[{name: '', decision: security}]", "[{name: x, decision: other}]"],
)
def test_malformed_behaviors_fail_extraction_and_the_agent(tmp_path, extract_root, behaviors):  # ruff: ignore[redefined-while-unused]
    """Never dropped silently."""
    put(extract_root, REPORT_PATH, report(behaviors))
    shutil.copy(REFERENCE / "capabilities.yaml", extract_root / "reference")
    result = extract(extract_root, REPORT_PATH)
    assert result.exit_code == 1 and "repo1: behaviors" in result.output, result.output

    root = routed(tmp_path / "agent", inbound("A route", "ui", "api"))
    with_report(root, behaviors)
    result, _ = target_state(root)
    assert result.exit_code == 1 and "repo1: behaviors" in result.output, result.output


def decided(**fields):
    """An answered `replace` of edge_routing."""
    return answered(**{ITEM: {"disposition": "replace", **fields}})


def test_the_target_state_records_the_mechanism_of_each_route(tmp_path):
    """`routes` instead of `mechanism`."""
    root = routed(tmp_path, disposition=decided(routes=ROUTES))

    assert run(root)["capabilities"] == [
        {
            "capability": "edge_routing",
            "status": "replace",
            "from_mechanisms": [],
            "repositories": [],
            "routes": ROUTES,
        }
    ]


def test_a_route_mechanism_brings_its_transformations_into_the_plan(tmp_path):
    """As a `mechanism` does."""
    root = routed(tmp_path, disposition=decided(routes=ROUTES))
    caps = root / "reference" / "capabilities.yaml"
    doc = yaml.safe_load(caps.read_text())
    doc["capabilities"]["edge_routing"]["mechanisms"]["central_apim"]["transformations"] = ["logging_update"]
    caps.write_text(yaml.safe_dump(doc))
    current = root / "data" / "tst" / "current_state.yaml"
    state = yaml.safe_load(current.read_text())
    state["repositories"]["repo1"] = {"url": "https://x/repo1", "capabilities": [ZUUL]}
    current.write_text(yaml.safe_dump(state))
    run(root)

    plan = yaml.safe_load((root / "data" / "tst" / "plan.yaml").read_text())
    assert "logging_update" in {n["task_id"] for n in plan["nodes"]}


@pytest.mark.parametrize(
    ("item", "routes", "message"),
    [
        param(ITEM, {"a": "graph_sdk"}, "'graph_sdk' is not a mechanism", id="unknown-route-mechanism"),
        param(
            "capability_disposition.resilience",
            ROUTES,
            "replace has no mechanism",
            id="routes-on-another-capability",
        ),
    ],
)
def test_routes_the_agent_cannot_use_fail_the_run(tmp_path, item, routes, message):
    """Naming the item."""
    root = routed(tmp_path, disposition=answered(**{item: {"disposition": "replace", "routes": routes}}))
    catalog = root / "reference" / "decisions.yaml"
    doc = yaml.safe_load(catalog.read_text())
    # the agent's own guard, behind the schema's
    del doc["decisions"]["capability_disposition"]["schema"]["properties"]["routes"]["additionalProperties"]
    catalog.write_text(yaml.safe_dump(doc))

    result, ts = target_state(root)

    assert result.exit_code == 1 and message in result.output, result.output
    assert ts is None


@pytest.mark.parametrize(
    ("fields", "valid"),
    [
        ({"mechanism": "kubernetes_ingress"}, False),
        ({"routes": ROUTES, "not_covered": [{"name": "x", "decision": "security"}]}, True),
        ({}, False),
        ({"routes": {}}, False),
        ({"routes": {"a": "kubernetes_dns"}}, False),
        ({"routes": ROUTES, "mechanism": "central_apim"}, False),
        ({"routes": ROUTES, "not_covered": [{"name": "x"}]}, False),
    ],
)
def test_replace_needs_a_mechanism_or_routes(fields, valid):
    """The catalog schema of the item."""
    answers = {ITEM: {"disposition": "replace", **fields}}
    if valid:
        validate_answers("capability_disposition", answers, CATALOG["schema"])
    else:
        with pytest.raises(PlanError):
            validate_answers("capability_disposition", answers, CATALOG["schema"])


@pytest.mark.parametrize(
    ("cap", "message"),
    [("edge_routing", "for the required setting 'host'"), ("resilience", "replace has no mechanism")],
)
def test_a_contract_is_still_checked_when_the_answer_has_routes(cap, message):
    """A route mechanism's contract counts; `routes` on another capability is no mechanism."""
    item = {f"capability_disposition.{cap}": {"disposition": "replace", "routes": ROUTES}}
    given = Inputs(
        decided={"capability_disposition": item},
        reference={
            "capabilities.yaml": {"contracts": {cap: {"central_apim": [{"setting": "host", "required": True}]}}}
        },
        raised={"config": set()},
    )

    [problem] = CHECKS["config_capability_settings"]({}, given)

    assert message in problem


def test_the_security_item_shows_the_behaviors_it_settles(tmp_path):
    """Only the `security` ones."""
    left = [{"name": "Drops cookies", "decision": "edge_routing"}, {"name": "CSRF token", "decision": "security"}]
    items = {
        ITEM: {"disposition": "replace", "routes": ROUTES, "not_covered": left},
        "capability_disposition.security": {"disposition": "replace", "mechanism": "entra_id"},
    }
    decision = {"meta": {"schema_version": 1}, "suggestions": items, "answers": {}}
    root = tla_repo(tmp_path, capability_disposition=decision)

    shown = view(root, {"tla": ["tst"], "did": ["capability_disposition"]})["items"]

    assert shown["capability_disposition.security"]["also_settles"] == ["CSRF token"]
    assert "also_settles" not in shown[ITEM]


def test_a_person_can_answer_routes_and_not_covered(tmp_path):
    """The decision tool saves an edited route map and behavior list."""
    suggestion = {"disposition": "replace", "routes": ROUTES}
    decision = {"meta": {"schema_version": 1}, "suggestions": {ITEM: suggestion}, "answers": {}}
    root = tla_repo(tmp_path, capability_disposition=decision)
    query = {"tla": ["tst"], "did": ["capability_disposition"]}
    answer = {
        "disposition": "replace",
        "routes": ROUTES | {"ui-to-api": "cluster_internal"},
        "not_covered": [{"name": "Drops cookies", "decision": "edge_routing"}],
        "reason": "The UI keeps no cookies, so that is dropped.",
    }
    body = {"version": view(root, query)["version"], "decided_by": "Alice", "answers": {ITEM: answer}}

    saved = save(root, query, body)["items"][ITEM]

    assert saved["status"] == "decided"
    assert {k: saved["answer"][k] for k in answer} == answer
