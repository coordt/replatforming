"""Own routes (#276), hand-added integrations (#277) and destination host names (#271).

Seams: `rp-schema target-state`, the decision catalog's schema, and the current_state model.
"""

import pytest
from pydantic import ValidationError
from pytest import param

from rp_schema.models.current_state import CurrentIntegration

from .test_edge_routes import inbound, routed
from .test_suggestions import run, suggestions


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
