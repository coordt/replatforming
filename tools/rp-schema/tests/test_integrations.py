"""Own routes (#276), hand-added integrations (#277) and destination host names (#271).

Seams: `rp-schema target-state`, the decision catalog's schema, and the current_state model.
"""

import pytest
from pydantic import ValidationError
from pytest import param

from rp_schema.models.current_state import CurrentIntegration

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
