"""Seam: `walk(model)`, the Lineage map row walker (ADR 0014)."""

from rp_schema.lineage import walk
from rp_schema.models.target_state import TargetState

W = walk(TargetState)
PATHS = [r.path for r in W.rows]


def test_current_target_state_row_count():
    # Not the ticket's 133: that figure is the inventory's 135 minus meta, counted with the three network
    # kinds as one row each (9) and by_environment split into issuer/audience/tenant (3). The ADR 0014
    # walk of the current models gives 15 network-branch rows and one by_environment row: 133 + 6 - 2.
    # #53: DataStore.destination adds destination.ip and destination.ports (+2).
    # #54: EnvironmentToken replaces the one by_environment row with issuer, audience, tenant (+2).
    assert len(PATHS) == 141
    assert len(set(PATHS)) == 141


def test_no_sentinel_or_meta_rows():
    assert not [p for p in PATHS if "pending_evidence" in p or p.startswith("meta")]
    assert "flows" not in PATHS  # real type is list[Flow]; only its leaves are rows


def test_union_branches_are_separate_rows():
    for kind in ("azure", "on_prem", "ckp_cluster"):
        assert f"networks.*[kind={kind}].name" in PATHS


def test_dict_levels():
    assert W.dict_levels["runtime_profile"] == 2
    assert W.dict_levels["networks"] == 1


def test_row_carries_field_chain_for_origin_lookup():
    row = next(r for r in W.rows if r.path == "networks.*[kind=azure].name")
    assert [(m.__name__, n) for m, n in row.fields] == [("TargetState", "networks"), ("AzureNetwork", "name")]
