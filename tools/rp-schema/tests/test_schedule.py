"""Seam: `schedule(catalogs, platform)`, `make_server(root, port)` and the `rp-schema schedule` command."""

import json
import re
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from click.testing import CliRunner
from pytest import param

from rp_schema import cli as cli_module
from rp_schema.cli import cli
from rp_schema.models.catalogs import TaskCatalog
from rp_schema.planner import Catalogs, PlanError, load_catalogs
from rp_schema.schedule import schedule
from tests.conftest import HUMAN

ROOT = Path(__file__).parents[3]


def task(days, scope="tla", **extra):
    """A task catalog entry lasting `days`."""
    return {"scope": scope, "group": "g", "executor": HUMAN, "trigger": "always", "duration_days": days, **extra}


def catalogs(tasks, decisions=None):
    """In-memory catalogs, as an editor would hold them."""
    doc = {"meta": {"version": "1.0"}, "groups": {"g": "Group"}, "tasks": tasks}
    return Catalogs(TaskCatalog.model_validate(doc), [], decisions or {}, {})


def bars(result):
    """The result's bars by id."""
    return {b["id"]: b for b in result["bars"]}


def decision(days, feeds=(), when=(), requires=()):
    """A decision catalog entry."""
    return {"duration_days": days, "feeds": list(feeds), "trigger": {"when": list(when)}, "requires": list(requires)}


def reasons(result, bar):
    """What `bar` waits for, with the reasons."""
    return {w["id"]: w["reasons"] for w in bars(result)[bar]["waits"]}


@pytest.fixture
def server(page_url):
    """`get(url, method, headers)` -> (status, body) against the running page."""

    def get(url, method="GET", headers=None):
        req = urllib.request.Request(page_url + url, method=method, headers=headers or {})  # ruff: ignore[suspicious-url-open-usage] - our own 127.0.0.1
        try:
            with urllib.request.urlopen(req) as r:  # ruff: ignore[suspicious-url-open-usage] - our own 127.0.0.1
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    return get


def cdn_tags(page):
    """Every script and stylesheet tag that loads from another host."""
    return re.findall(r"<(?:script|link)\b[^>]*https?://[^>]*>", page)


class TestSchedule:
    def test_a_bar_starts_when_everything_it_requires_has_ended_and_the_longest_chain_is_critical(self):
        """Days, total and the critical path on a small catalog."""
        result = schedule(catalogs({"a": task(2), "b": task(0.5), "c": task(1, requires=["a", "b"])}), "ckp")

        b = bars(result)

        assert [(b[i]["start"], b[i]["end"]) for i in "abc"] == [(0, 2), (0, 0.5), (2, 3)]
        assert [b[i]["critical"] for i in "abc"] == [True, False, True]
        assert result["total"] == 3
        assert b["c"]["waits"] == [{"id": "a", "reasons": ["requires"]}, {"id": "b", "reasons": ["requires"]}]

    def test_each_kind_of_wait_is_listed_with_its_reason(self):
        """The planner's edges and the chart-only ones."""
        decisions = {
            "platform": decision(1, feeds=["networks"], requires=["start"]),
            "size": decision(1, when=[{"decided": {"item": "platform.{tla}"}}]),
            "graph": decision(1),
            "capability_disposition": decision(1),
        }

        result = schedule(
            catalogs(
                {
                    "start": task(1),
                    "infrastructure_deployed": task(3, "environment", environments_in_order=True),
                    "entra_onboarding": task(1, "environment"),
                    "mirror": task(1, "repository", changes_repository="application"),
                    "upgrade": task(1, "repository", changes_repository="application"),
                    "grant": task(1, trigger={"applies_when": {"item": "graph.*"}}),
                    "replace": task(1, "repository", trigger="capability_outcome"),
                    "values": task(1, "environment_repository", reads=["provisioned"]),
                    "deploy": task(
                        1,
                        "environment_repository",
                        reads=["infrastructure"],
                        requires=[{"task": "start", "when": "consumes_secret"}, {"transformations": "application"}],
                    ),
                },
                decisions,
            ),
            "ckp",
        )

        assert reasons(result, "platform") == {"start": ["the decision requires it"]}
        assert reasons(result, "size") == {"platform": ["the decision requires it"]}
        assert reasons(result, "infrastructure_deployed(UAT)") == {
            "infrastructure_deployed(DEV)": ["the previous environment goes first"]
        }
        assert reasons(result, "upgrade(repo)") == {
            "mirror(repo)": ["transformation chain: one change to a repository at a time"]
        }
        assert reasons(result, "grant") == {"graph": ["this decision says whether the task is needed"]}
        assert reasons(result, "replace(repo)") == {
            "capability_disposition": ["this decision says whether the task is needed"]
        }
        # only the same environment's deployed values
        assert reasons(result, "values(UAT, repo)") == {
            "infrastructure_deployed(UAT)": ["reads a deployed value"],
            "entra_onboarding(UAT)": ["reads a deployed value"],
        }
        assert reasons(result, "deploy(DEV, repo)") == {
            "start": ["requires (when consumes_secret)"],
            "mirror(repo)": ["requires every application transformation"],
            "upgrade(repo)": ["requires every application transformation"],
            "platform": ["reads infrastructure, which this decision feeds"],
        }

    def test_each_platform_leaves_the_other_platforms_tasks_and_decisions_out_of_the_real_catalogs(self):
        """Both platforms schedule, and every bar starts when its last wait ends."""
        catalog = load_catalogs(ROOT / "reference")
        ckp, aca = (schedule(catalog, p) for p in ("ckp", "aca"))
        everything = set(catalog.tasks.tasks) | set(catalog.decision_types)
        missing = {p: everything - {b["task"] for b in r["bars"]} for p, r in (("ckp", ckp), ("aca", aca))}

        assert missing["ckp"] == {"app_deploy_aca", "app_verify_aca", "data_store_connectivity_aca"}
        assert missing["aca"] == {
            "app_deploy_ckp", "app_verify_ckp", "data_store_connectivity_ckp", "argocd_onboarding", "ckp_intake",
            "dynatrace_onboarding", "helm_values", "idm_groups", "permit_to_build", "repository_layout",
            "tufin_request", "ckp_cluster", "deployment",
        }  # fmt: skip
        for result, verify in ((ckp, "app_verify_ckp"), (aca, "app_verify_aca")):
            b = bars(result)
            # one bar per task, three for each environment-scoped one
            for t, spec in catalog.tasks.tasks.items():
                expected = 3 if "environment" in spec.scope else 1
                assert sum(x["task"] == t for x in result["bars"]) in {0, expected}, t
            for bar in result["bars"]:
                assert bar["start"] == max((b[w["id"]]["end"] for w in bar["waits"]), default=0), bar["id"]
            assert result["total"] == max(x["end"] for x in result["bars"]) == b[f"{verify}(PROD, repo)"]["end"]
            mirror = [w["id"] for w in b["mirror_repo(repo)"]["waits"]]
            assert [w for w in mirror if w not in catalog.decision_types] == ["tla_access"]

    @pytest.mark.parametrize(
        ("tasks", "decisions", "message"),
        [
            param(
                {"a": task(None)},
                {},
                "a.duration_days: must be a positive multiple of 0.5, not None",
                id="duration-null",
            ),
            param({"a": task("two")}, {}, "a.duration_days", id="duration-string"),
            param({"a": task(1)}, {"d": {}}, "decisions.yaml: d.duration_days", id="decision-without-duration"),
            param({"a": task(1, requires=["ghost"])}, {}, "unknown task id 'ghost'", id="unknown-requirement"),
            param(
                {"a": task(1, requires=["b"]), "b": task(1, requires=["a"])},
                {},
                "wait cycle: a -> b -> a",
                id="wait-cycle",
            ),
            param({"a": task(1, group="nope")}, {}, "unknown group 'nope'", id="unknown-group"),
            param(
                {"a": task(1, trigger={"applies_when": {"item": "ghost.*"}})},
                {},
                "unknown decision type 'ghost'",
                id="unknown-decision-type",
            ),
        ],
    )
    def test_a_catalog_that_cannot_be_scheduled_is_a_plan_error(self, tasks, decisions, message):
        """In-memory catalogs are validated too."""
        with pytest.raises(PlanError, match=re.escape(message)):
            schedule(catalogs(tasks, decisions), "ckp")

    @pytest.mark.parametrize(
        "trigger",
        [
            param(None, id="null"),
            param("always", id="string"),
            param({"when": "x"}, id="when-string"),
            param({"when": ["x", {"decided": "x"}]}, id="when-mixed"),
            param({"when": [{"decided": {"field": "target_platform", "equals": ["ckp"]}}]}, id="equals-list"),
            param({"when": [{"decided": {"field": "target_platform", "equals": {"a": 1}}}]}, id="equals-mapping"),
        ],
    )
    def test_a_malformed_decision_trigger_is_scheduled_without_a_traceback(self, trigger):
        """`rp-schema check` reports the shape; the chart does not crash on it."""
        result = schedule(catalogs({"a": task(1)}, {"d": {"duration_days": 1, "trigger": trigger}}), "ckp")

        assert set(bars(result)) == {"a", "d"}


class TestSchedulePage:
    def test_the_page_is_served_and_builds_catalog_text_safely(self, server):
        """Catalog text is untrusted: no HTML is assigned to the page's own elements."""
        status, page = server("/")

        assert status == 200
        assert "<title>Schedule chart</title>" in page
        assert ".innerHTML" not in page

    def test_the_page_loads_only_pinned_and_hash_checked_files_from_jsdelivr(self, server):
        """An exact version and an integrity hash on each, and no other outside URL."""
        _, page = server("/")

        tags = cdn_tags(page)

        assert len(tags) == 5
        for tag in tags:
            assert re.search(r'"https://cdn\.jsdelivr\.net/npm/[a-z-]+@\d+\.\d+\.\d+/', tag), tag
            assert re.search(r'integrity="sha384-[A-Za-z0-9+/]{64}"', tag), tag
            assert 'crossorigin="anonymous"' in tag, tag
        assert len(re.findall(r"https?://", page)) == len(tags)

    def test_the_page_uses_the_decision_tools_styling(self, server):
        """The same BeerCSS files and brand colors."""
        _, page = server("/")

        tool = (ROOT / "tools/rp-schema/rp_schema/decision_tool.html").read_text(encoding="utf-8")

        assert set(cdn_tags(tool)) < set(cdn_tags(page))

        brand = tool[tool.index("const brand = {") : tool.index("const toCss")]
        assert brand in page

    @pytest.mark.parametrize(
        ("platform", "expected"),
        [param("ckp", 200, id="ckp"), param("aca", 200, id="aca"), param("pcf", 400, id="pcf")],
    )
    def test_only_the_two_target_platforms_have_a_schedule(self, server, platform, expected):
        """The served document names its platform."""
        status, body = server(f"/api/schedule?platform={platform}")

        assert status == expected
        assert json.loads(body).get("platform", platform) == platform

    @pytest.mark.parametrize(
        ("url", "method", "headers"),
        [
            param("/api/schedule?platform=ckp", "GET", {"Host": "evil.example"}, id="foreign-host"),
            param("/", "GET", {"Origin": "http://evil.example"}, id="foreign-origin"),
            param("/api/save", "POST", {"Origin": "http://evil.example"}, id="foreign-origin-post"),
        ],
    )
    def test_requests_not_from_the_page_are_refused(self, server, url, method, headers):
        """The decision tool's Host and Origin checks, on reads and writes."""
        assert server(url, method=method, headers=headers)[0] == 403

    def test_the_schedule_route_takes_no_writes(self, server):
        """POST is only for preview and save."""
        assert server("/api/schedule", method="POST")[0] == 404


class TestScheduleCommand:
    @pytest.mark.parametrize(
        ("file", "text"),
        [
            param("tasks.yaml", "tasks: [", id="tasks-unparsable"),
            param("tasks.yaml", "- a list", id="tasks-list"),
            param("decisions.yaml", "decisions: 3", id="decisions-scalar"),
        ],
    )
    def test_a_malformed_catalog_is_a_readable_error_from_the_command_and_the_page(self, server, root, file, text):
        """No traceback; the file is named."""
        (root / "reference" / file).write_text(text, encoding="utf-8")

        result = CliRunner().invoke(cli, ["schedule", "--root", str(root), "--port", "0"])

        assert result.exit_code == 1
        assert file in result.output and "Traceback" not in result.output

        status, body = server("/api/schedule?platform=ckp")
        assert status == 500 and file in json.loads(body)["error"]

    def test_the_schedule_command_serves_the_root_on_the_given_port(self, root, monkeypatch):
        """`rp-schema schedule --port N --root R` serves R and stops on Ctrl-C."""

        class Fake:
            server_address = ("127.0.0.1", 4321)

            def serve_forever(self):
                raise KeyboardInterrupt

            def server_close(self):
                self.closed = True

        fake, seen = Fake(), []
        monkeypatch.setattr(cli_module, "make_schedule_server", lambda r, p: seen.append((r, p)) or fake)

        result = CliRunner().invoke(cli, ["schedule", "--port", "4321", "--root", str(root)])

        assert result.exit_code == 0, result.output
        assert seen == [(root, 4321)] and fake.closed
        assert "http://127.0.0.1:4321/" in result.output
