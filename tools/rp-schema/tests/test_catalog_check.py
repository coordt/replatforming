"""Seam: `check_catalog(...)`, the catalog check of `decisions.yaml` internal references (spec: Follow-up work 7)."""

import pytest
import yaml
from pydantic import BaseModel

from rp_schema.lineage_check import check_catalog


class Item(BaseModel):
    name: str


class Repo(BaseModel):
    config_items: list[Item] | None = None


class Cur(BaseModel):
    repositories: dict[str, Repo]
    integrations: list[Item]


class Tla(BaseModel):
    tla: str
    application_repos: dict[str, str]


TARGET = {
    "id": "target_platform",
    "trigger": {"for_each": "tla", "item_id": "target_platform.{tla}"},
    "schema": {"properties": {"environments": {}, "target_platform": {}}},
}
GOOD = {
    "id": "dep",
    "trigger": {
        "for_each": "current_state.repositories.{repository}.config_items as name",
        "when": [
            {"decided": {"item": "target_platform.{tla}", "field": "target_platform", "equals": "ckp"}},
            {"data": "prose is never checked"},
        ],
        "item_id": "dep.{repository}.{name}",
    },
    "schema": {"properties": {"x": {}}},
    "resolves_in": "nets.yaml#nets.{unit}",
}


def run(tmp_path, *decisions, raw=None):
    ref = tmp_path / "reference"
    ref.mkdir(exist_ok=True)
    (ref / "nets.yaml").write_text("nets: {a: {b: 1}}\n")
    text = raw if raw is not None else yaml.safe_dump({"decisions": [TARGET, *decisions]})
    (ref / "decisions.yaml").write_text(text)
    return check_catalog(Cur, Tla, ref)


def bad(d=None, **trigger):
    return {**GOOD, "trigger": {**GOOD["trigger"], **trigger}} | (d or {})


def only(problems, *texts):
    assert len(problems) == 1 and all(t in problems[0] for t in texts), problems


def test_good_entry_passes(tmp_path):
    assert run(tmp_path, GOOD) == []


@pytest.mark.parametrize(
    "for_each",
    [
        "tla",
        "tla_info.application_repos as repository",
        "target_platform.environments as environment x current_state.integrations as name",
        "tla x nets.yaml#nets as unit",
    ],
)
def test_valid_for_each(tmp_path, for_each):
    entry = bad(for_each=for_each, item_id="dep", when=[])
    del entry["resolves_in"]
    assert run(tmp_path, entry) == []


@pytest.mark.parametrize(
    "for_each",
    [
        "nets.yaml#nope as unit",
        "current_state.nope as name",
        "current_state data store records",
        "other.x",
        "target_platform.nope",
    ],
)
def test_for_each_does_not_resolve(tmp_path, for_each):
    only(run(tmp_path, bad(for_each=for_each, item_id="dep")), "dep", "for_each")


def test_decided_names_missing_decision(tmp_path):
    cond = {"decided": {"item": "ghost.{tla}", "field": "target_platform"}}
    only(run(tmp_path, bad(when=[cond])), "decided", "ghost")


def test_decided_names_missing_field(tmp_path):
    cond = {"decided": {"item": "target_platform.{tla}", "field": "nope"}}
    only(run(tmp_path, bad(when=[cond])), "decided", "nope")


def test_item_id_placeholder_unbound(tmp_path):
    only(run(tmp_path, bad(item_id="dep.{repository}.{ghost}")), "item_id", "ghost")


def test_resolves_in_bad_address(tmp_path):
    only(run(tmp_path, GOOD | {"resolves_in": "nets.yaml#nope"}), "resolves_in", "nope")


@pytest.mark.parametrize("trigger", [None, "x", ["a"], 3, {}, {"for_each": 3, "item_id": 4, "when": "x"}])
def test_malformed_trigger_is_reported(tmp_path, trigger):
    problems = run(tmp_path, {"id": "dep", "trigger": trigger})
    assert problems and all("dep" in p for p in problems)


def test_absent_trigger_is_reported(tmp_path):
    only(run(tmp_path, {"id": "dep"}), "dep", "trigger")


@pytest.mark.parametrize(
    "when", [None, "x", [None, "x", {"decided": 3}, {"decided": {"item": 1, "field": 2}}, {"unknown": 1}]]
)
def test_malformed_when_is_reported(tmp_path, when):
    assert run(tmp_path, bad(when=when))


@pytest.mark.parametrize("raw", ["", "[1]", "decisions: x", "decisions: [1, null]", ": : :"])
def test_malformed_catalog_never_raises(tmp_path, raw):
    assert isinstance(run(tmp_path, raw=raw), list)


def test_missing_catalog_is_reported(tmp_path):
    ref = tmp_path / "reference"
    ref.mkdir()
    only(check_catalog(Cur, Tla, ref), "decisions.yaml")
