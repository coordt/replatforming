"""Own routes (#276), hand-added integrations (#277) and destination host names (#271).

Seams: `rp-schema target-state`, the decision catalog's schema, and the current_state model.
"""

import pytest
import yaml
from pydantic import ValidationError
from pytest import param

from rp_schema.models.current_state import CurrentIntegration
from rp_schema.models.decisions import Destination
from rp_schema.planner import PlanError, validate_answers
from tests.conftest import REFERENCE

from .test_edge_routes import inbound, routed
from .test_suggestions import run, suggestions
from .test_target_state_agent import PLATFORM, answered, built, target_state, tla_repo


def test_an_own_route_is_left_to_edge_routing(tmp_path):
    """A flagged record raises no `integrations` item; a call from another TLA is still asked about."""
    root = routed(
        tmp_path,
        inbound("Browser to UI", "Internal users", "ui") | {"own_route": True},
        inbound("Ledger calls the API", "Ledger", "api"),
    )
    run(root)

    assert list(suggestions(root, "integrations")) == ["integrations.ledger-calls-the-api"]
    routes = suggestions(root, "capability_disposition")["capability_disposition.edge_routing"]["routes"]
    assert routes == {"browser-to-ui": "kubernetes_ingress", "ledger-calls-the-api": "central_apim"}


@pytest.mark.parametrize(
    "change",
    [
        param({"own_route": "yes"}, id="string"),
        param({"own_route": None}, id="null"),
        param({"own_route": 1}, id="number"),
        param({"own_route": {"a": 1}}, id="mapping"),
        param({"own_route": True, "direction": "outbound"}, id="outbound"),
        param({"own_route": True, "protocol": "sftp"}, id="not-a-route"),
    ],
)
def test_a_bad_own_route_is_rejected(change):
    """A record nothing would decide must not be flagged."""
    with pytest.raises(ValidationError):
        CurrentIntegration.model_validate(inbound("A", "ui", "api") | change)


def _schema():
    return yaml.safe_load((REFERENCE / "decisions.yaml").read_text())["decisions"]["integrations"]["schema"]


HAND = {
    "name": "OFSAA database",
    "direction": "outbound",
    "counterparty": "OFSAA",
    "protocol": "jdbc",
    "disposition": "keep",
    "destinations": {"DEV": {"ip": "10.0.0.2", "ports": [1521]}},
}


def test_a_hand_added_integration_is_in_the_target_state(tmp_path):
    """No current_state record holds it, so its answer gives its name and the rest."""
    ts = built(tmp_path, integrations=answered(**{"integrations.ofsaa-database": HAND}))

    assert HAND | {"item": "integrations.ofsaa-database"} in ts["integrations"]


def test_a_discovered_integration_keeps_what_current_state_says(tmp_path):
    """A name in a discovered item's answer does not replace the current record's."""
    answer = {"disposition": "keep", "destinations": HAND["destinations"], "name": "Other"}
    ts = built(tmp_path, integrations=answered(**{"integrations.settlement": answer}))

    record = ts["integrations"][0]
    assert {k: record[k] for k in ("name", "direction", "counterparty", "protocol")} == {
        "name": "settlement",
        "direction": "outbound",
        "counterparty": "bank",
        "protocol": "sftp",
    }


@pytest.mark.parametrize("field", ["name", "direction", "counterparty", "protocol"])
def test_a_discovered_integration_cannot_be_redescribed(field):
    """Saving rejects what would be silently ignored."""
    answer = {"disposition": "retire", "reason": "gone", field: HAND[field]}
    message = rf"integrations\.settlement: {field}: only for an integration added by hand"
    with pytest.raises(PlanError, match=message):
        validate_answers("integrations", {"integrations.settlement": answer}, _schema())


def test_a_hand_added_integration_needs_a_name():
    """Without one the target state cannot be built, so saving rejects it."""
    answer = {k: v for k, v in HAND.items() if k != "name"} | {"added_by_hand": True}
    with pytest.raises(PlanError, match=r"integrations\.ofsaa: name: required on an integration added by hand"):
        validate_answers("integrations", {"integrations.ofsaa": answer}, _schema())


@pytest.mark.parametrize(
    "change",
    [
        param({"name": ""}, id="empty-name"),
        param({"name": 1}, id="number-name"),
        param({"direction": "sideways"}, id="direction"),
        param({"counterparty": {"a": 1}}, id="mapping-counterparty"),
        param({"protocol": ["jdbc"]}, id="list-protocol"),
    ],
)
def test_a_bad_hand_added_field_is_rejected(tmp_path, change):
    """The catalog schema rejects it, naming the item."""
    root = tla_repo(
        tmp_path,
        target_platform=answered(**{"target_platform.TST": PLATFORM}),
        integrations=answered(**{"integrations.ofsaa-database": HAND | change}),
    )
    result, _ = target_state(root)

    assert result.exit_code != 0
    assert "integrations.ofsaa-database" in result.output


@pytest.mark.parametrize(
    "endpoint",
    [
        param({"ip": "unknown", "host": "mail.example"}, id="host-only"),
        param({"ip": "10.0.0.2"}, id="ip-only"),
    ],
)
def test_a_destination_needs_a_host_or_a_known_ip(tmp_path, endpoint):
    """Either one will do, in current_state and in an answer."""
    destinations = {"DEV": endpoint | {"ports": [25]}}
    ts = built(tmp_path, integrations=answered(**{"integrations.mail": HAND | {"destinations": destinations}}))

    assert Destination.model_validate(destinations["DEV"])
    assert destinations in [i["destinations"] for i in ts["integrations"]]


@pytest.mark.parametrize(
    "endpoint",
    [
        param({"ip": "unknown"}, id="neither"),
        param({"ip": "unknown", "host": ""}, id="empty-host"),
        param({"ip": "unknown", "host": None}, id="null-host"),
        param({"ip": "", "host": "mail.example"}, id="empty-ip"),
        param({"host": "mail.example"}, id="no-ip"),
        param({"ip": "10.0.0.2", "host": {"a": 1}}, id="mapping-host"),
    ],
)
def test_a_bad_destination_is_rejected(tmp_path, endpoint):
    """The model and the catalog schema agree."""
    destinations = {"DEV": endpoint | {"ports": [25]}}
    with pytest.raises(ValidationError):
        Destination.model_validate(destinations["DEV"])
    root = tla_repo(
        tmp_path,
        target_platform=answered(**{"target_platform.TST": PLATFORM}),
        integrations=answered(**{"integrations.mail": HAND | {"destinations": destinations}}),
    )
    result, _ = target_state(root)

    assert result.exit_code != 0
    assert "integrations.mail" in result.output
