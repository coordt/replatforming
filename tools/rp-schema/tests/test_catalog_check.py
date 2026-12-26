"""Seam: `check_catalog(...)`, the catalog check of `decisions.yaml` references (docs/specs/lineage-map-spec.md)."""

import pytest
import yaml
from pydantic import BaseModel
from pytest import param

from rp_schema.lineage_check import check_catalog


class Item(BaseModel):
    """A named item in the current-state catalog models."""

    name: str


class Repo(BaseModel):
    """A repository with optional configuration items."""

    config_items: list[Item] | None = None


class Cur(BaseModel):
    """The current-state model supplied to the catalog checker."""

    repositories: dict[str, Repo]
    integrations: list[Item]


class Tla(BaseModel):
    """The top-level-application model supplied to the catalog checker."""

    tla: str
    application_repos: dict[str, str]


class Roles(BaseModel):
    """A nested target-state record."""

    roles: list[str] | None = None


class Target(BaseModel):
    """The target-state model supplied to the catalog checker."""

    authorization: Roles
    application_repos: dict[str, Repo]


TARGET = {
    "id": "target_platform",
    "trigger": {"for_each": "tla", "item_id": "target_platform.{tla}"},
    "schema": {"properties": {"environments": {}, "target_platform": {}}},
    "feeds": ["authorization"],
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
    "feeds": ["authorization.roles", "application_repos.*.config_items"],
}


def run(tmp_path, *decisions, raw=None):
    """Write a temporary reference catalog and check its decisions."""
    ref = tmp_path / "reference"
    ref.mkdir(exist_ok=True)
    (ref / "nets.yaml").write_text("nets: {a: {b: 1}}\n")
    keyed = {d["id"]: {k: v for k, v in d.items() if k != "id"} for d in (TARGET, *decisions)}
    text = raw if raw is not None else yaml.safe_dump({"decisions": keyed})
    (ref / "decisions.yaml").write_text(text)
    return check_catalog(Cur, Tla, Target, ref)


def bad(d=None, **trigger):
    """Build a `GOOD` decision with overridden trigger fields and extra values."""
    return {**GOOD, "trigger": {**GOOD["trigger"], **trigger}} | (d or {})


def only(problems, *texts):
    """Assert there is exactly one problem and it contains each expected text."""
    assert len(problems) == 1 and all(t in problems[0] for t in texts), problems


def data(prose="some prose", **fields):
    """`GOOD` whose `when` is one `data:` condition."""
    return bad(when=[{"data": prose, **fields}])


DECIDED = GOOD["trigger"]["when"][0]


class TestForEach:
    def test_good_entry_passes(self, tmp_path):
        """A valid decision with resolvable references has no problems."""
        assert run(tmp_path, GOOD) == []

    @pytest.mark.parametrize(
        "for_each",
        [
            param("tla", id="tla"),
            param("tla_info.application_repos as repository", id="application-repos"),
            param(
                "target_platform.environments as environment x current_state.integrations as name",
                id="environments-by-integrations",
            ),
            param("tla x nets.yaml#nets as unit", id="tla-by-network-units"),
        ],
    )
    def test_valid_for_each(self, tmp_path, for_each):
        """Supported `for_each` sources and aliases resolve successfully."""
        entry = bad(for_each=for_each, item_id="dep", when=[])
        del entry["resolves_in"]

        assert run(tmp_path, entry) == []

    @pytest.mark.parametrize(
        "for_each",
        [
            param("nets.yaml#nope as unit", id="missing-rule-file-path"),
            param("current_state.nope as name", id="missing-current-state-field"),
            param("current_state data store records", id="prose-collection"),
            param("other.x", id="unknown-root"),
            param("target_platform.nope", id="missing-target-platform-field"),
        ],
    )
    def test_for_each_does_not_resolve(self, tmp_path, for_each):
        """Unknown or malformed `for_each` sources produce a targeted problem."""
        only(run(tmp_path, bad(for_each=for_each, item_id="dep")), "dep", "for_each")


class TestDecidedAndItemId:
    def test_decided_names_missing_decision(self, tmp_path):
        """A `decided` condition referencing an unknown decision is reported."""
        cond = {"decided": {"item": "ghost.{tla}", "field": "target_platform"}}
        only(run(tmp_path, bad(when=[cond])), "decided", "ghost")

    def test_decided_names_missing_field(self, tmp_path):
        """A `decided` condition referencing an unknown field is reported."""
        cond = {"decided": {"item": "target_platform.{tla}", "field": "nope"}}
        only(run(tmp_path, bad(when=[cond])), "decided", "nope")

    def test_item_id_placeholder_unbound(self, tmp_path):
        """An `item_id` placeholder without a matching binding is reported."""
        only(run(tmp_path, bad(item_id="dep.{repository}.{ghost}")), "item_id", "ghost")

    def test_resolves_in_bad_address(self, tmp_path):
        """A `resolves_in` address that does not resolve is reported."""
        only(run(tmp_path, GOOD | {"resolves_in": "nets.yaml#nope"}), "resolves_in", "nope")


class TestTrigger:
    @pytest.mark.parametrize(
        "trigger",
        [
            param(None, id="null"),
            param("x", id="string"),
            param(["a"], id="list"),
            param(3, id="number"),
            param({}, id="empty-mapping"),
            param({"for_each": 3, "item_id": 4, "when": "x"}, id="wrong-typed-keys"),
        ],
    )
    def test_malformed_trigger_is_reported(self, tmp_path, trigger):
        """Missing or malformed trigger values produce a problem for the decision."""
        problems = run(tmp_path, {"id": "dep", "trigger": trigger, "feeds": GOOD["feeds"]})

        assert problems and all("dep" in p for p in problems)

    def test_absent_trigger_is_reported(self, tmp_path):
        """A decision without a trigger is reported."""
        only(run(tmp_path, {"id": "dep", "schema": GOOD["schema"], "feeds": GOOD["feeds"]}), "dep", "trigger")

    @pytest.mark.parametrize(
        "schema", [param(..., id="missing"), param(None, id="null"), param("x", id="scalar"), param(["a"], id="list")]
    )
    def test_schema_not_a_mapping_is_reported(self, tmp_path, schema):
        """A missing, null, scalar or list `schema` is reported once, naming the entry."""
        d = {k: v for k, v in GOOD.items() if k != "schema"} | ({} if schema is ... else {"schema": schema})
        only(run(tmp_path, d), "dep: schema: missing or not a mapping")

    @pytest.mark.parametrize(
        "when",
        [
            param(None, id="null"),
            param("x", id="string"),
            param(
                [None, "x", {"decided": 3}, {"decided": {"item": 1, "field": 2}}, {"unknown": 1}],
                id="malformed-entries",
            ),
        ],
    )
    def test_malformed_when_is_reported(self, tmp_path, when):
        """Malformed `when` values and conditions produce problems."""
        assert run(tmp_path, bad(when=when))


class TestDataCondition:
    def test_data_condition_listing_the_decisions_its_prose_names_passes(self, tmp_path):
        """A known decision type id that `decisions:` lists is fine."""
        assert run(tmp_path, data("any target_platform item exists", decisions=["target_platform"])) == []

    @pytest.mark.parametrize(
        "decisions",
        [
            param(["target_platform"], id="valid-list"),
            param(None, id="null"),
            param("target_platform", id="string"),
            param([3], id="list-of-numbers"),
        ],
    )
    def test_decisions_on_a_decided_condition_is_reported(self, tmp_path, decisions):
        """`decisions:` is only read on a `data:` condition; elsewhere, whatever its value, it is reported once."""
        only(
            run(tmp_path, bad(when=[{**DECIDED, "decisions": decisions}])), "dep: trigger.when: decisions is only read"
        )

    def test_condition_with_only_decisions_is_only_malformed(self, tmp_path):
        """A condition with nothing but `decisions:` keeps its single `malformed condition` report."""
        only(run(tmp_path, bad(when=[{"decisions": ["target_platform"]}])), "dep: trigger.when: malformed condition")

    @pytest.mark.parametrize(
        ("decisions", "text"),
        [
            param(["nope"], "unknown decision type 'nope'", id="unknown"),
            param(["dep"], "names its own decision type", id="self"),
            param(None, "list of decision type ids", id="null"),
            param("target_platform", "list of decision type ids", id="scalar"),
            param({"target_platform": 1}, "list of decision type ids", id="mapping"),
            param(["target_platform", 3], "list of decision type ids", id="non-string-item"),
        ],
    )
    def test_bad_data_condition_decisions_is_reported(self, tmp_path, decisions, text):
        """`decisions:` is a list of other, known decision type ids."""
        only(run(tmp_path, data(decisions=decisions)), "dep", "decisions", text)

    @pytest.mark.parametrize(
        "prose",
        [
            param("any target_platform item exists", id="bare-name"),
            param("target_platform.abc is ckp", id="dotted-field"),
            param("(target_platform)", id="parenthesized"),
            param("See target_platform.", id="sentence-end"),
            param("a target_platform-based choice", id="hyphenated-suffix"),
            param("a non-target_platform case", id="negated-compound"),
        ],
    )
    def test_data_prose_naming_an_unlisted_decision_is_reported(self, tmp_path, prose):
        """A decision type id named as a whole word must be in `decisions:`, or the plan misses an edge."""
        only(run(tmp_path, data(prose)), "dep", "'target_platform'", "decisions")

    @pytest.mark.parametrize(
        "prose",
        [
            param("current_state.target_platform is set", id="current-state-path"),
            param("see reference/target_platform.md", id="reference-file"),
            param("my_target_platform and target_platforms", id="longer-identifiers"),
            param("a dep item", id="own-type"),  # its own id can't be listed
            param(5, id="not-a-string"),
        ],
    )
    def test_data_prose_that_names_no_other_decision_passes(self, tmp_path, prose):
        """Path segments, longer words and the condition's own decision type are not references."""
        assert run(tmp_path, data(prose)) == []


class TestFeeds:
    @pytest.mark.parametrize(
        "sections",
        [
            param(["authorization.roles"], id="list"),
            param(None, id="null"),
            param("authorization", id="string"),
            param({"a": 1}, id="mapping"),
        ],
    )
    def test_retired_sections_key_is_reported(self, tmp_path, sections):
        """A decision type still using `sections`, whatever its value, is told to use `feeds`."""
        only(run(tmp_path, bad({"sections": sections})), "sections", "feeds")

    def test_feeds_key_passes(self, tmp_path):
        """The `feeds` key raises no problem."""
        assert run(tmp_path, bad({"feeds": ["authorization.roles"]})) == []

    @pytest.mark.parametrize(
        "entry",
        [
            param("authorization.nope", id="unknown-field"),
            param("authorization for every environment", id="trailing-prose"),
            param("application_repos.<repository>.config_items", id="placeholder-path"),
            param("", id="empty-string"),
            param(None, id="null"),
            param(3, id="number"),
            param({"a": 1}, id="mapping"),
        ],
    )
    def test_feeds_entry_not_a_target_state_path_is_reported(self, tmp_path, entry):
        """Each `feeds` entry must be a path that resolves in the target-state model."""
        only(run(tmp_path, bad({"feeds": ["authorization.roles", entry]})), "dep", "feeds", repr(entry))

    @pytest.mark.parametrize(
        "feeds",
        [
            param(None, id="null"),
            param([], id="empty-list"),
            param("authorization", id="string"),
            param(3, id="number"),
            param({"authorization": 1}, id="mapping"),
        ],
    )
    def test_feeds_not_a_non_empty_list_is_reported(self, tmp_path, feeds):
        """A null, empty, scalar or mapping `feeds` is reported."""
        only(run(tmp_path, bad({"feeds": feeds})), "dep", "feeds")

    def test_absent_feeds_is_reported(self, tmp_path):
        """A decision type without `feeds` is reported."""
        entry = bad()
        del entry["feeds"]
        only(run(tmp_path, entry), "dep", "feeds")


class TestMalformedCatalog:
    @pytest.mark.parametrize(
        ("raw", "text"),
        [
            param("", "decisions.yaml", id="empty-file"),
            param("[1]", "decisions.yaml", id="top-level-list"),
            param("decisions: x", "decisions.yaml", id="decisions-scalar"),
            param("meta: {version: '1.0'}", "decisions.yaml", id="meta-only"),
            param("decisions:", "decisions.yaml", id="decisions-null"),
            param("decisions: [{id: a}]", "decisions.yaml", id="decisions-list"),
            param("decisions: {a: 1, b: null, c: [x]}", "decisions.a", id="malformed-entries"),
            param(": : :", "decisions.yaml", id="unparsable"),
        ],
    )
    def test_malformed_catalog_never_raises(self, tmp_path, raw, text):
        """Malformed catalog documents are returned as problems rather than raised."""
        problems = run(tmp_path, raw=raw)

        assert problems and text in problems[0], problems

    def test_missing_catalog_is_reported(self, tmp_path):
        """A missing `decisions.yaml` catalog is reported as one problem."""
        ref = tmp_path / "reference"
        ref.mkdir()
        only(check_catalog(Cur, Tla, Target, ref), "decisions.yaml")
