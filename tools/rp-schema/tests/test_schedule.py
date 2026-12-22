"""Seam: `schedule(catalogs, platform)`, `make_server(root, port)` and the `rp-schema schedule` command."""

import json
import re
import shutil
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from click.testing import CliRunner

from rp_schema import cli as cli_module
from rp_schema.cli import cli
from rp_schema.models.catalogs import TaskCatalog
from rp_schema.planner import Catalogs, PlanError, load_catalogs
from rp_schema.schedule import schedule
from rp_schema.schedule_page import make_server

ROOT = Path(__file__).parents[3]
HUMAN = {"human": {"role": "app_team", "instructions": "docs/how.md"}}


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


def test_a_bar_starts_when_everything_it_requires_has_ended_and_the_longest_chain_is_critical():
    """Days, total and the critical path on a small catalog."""
    result = schedule(catalogs({"a": task(2), "b": task(0.5), "c": task(1, requires=["a", "b"])}), "ckp")
    b = bars(result)
    assert [(b[i]["start"], b[i]["end"]) for i in "abc"] == [(0, 2), (0, 0.5), (2, 3)]
    assert [b[i]["critical"] for i in "abc"] == [True, False, True]
    assert result["total"] == 3
    assert b["c"]["waits"] == [{"id": "a", "reasons": ["requires"]}, {"id": "b", "reasons": ["requires"]}]


def decision(days, feeds=(), when=(), requires=()):
    """A decision catalog entry."""
    return {"duration_days": days, "feeds": list(feeds), "trigger": {"when": list(when)}, "requires": list(requires)}


def reasons(result, bar):
    """What `bar` waits for, with the reasons."""
    return {w["id"]: w["reasons"] for w in bars(result)[bar]["waits"]}


def test_each_kind_of_wait_is_listed_with_its_reason():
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


def test_each_platform_leaves_the_other_platforms_tasks_and_decisions_out_of_the_real_catalogs():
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
        ({"a": task(None)}, {}, "a.duration_days: must be a positive multiple of 0.5, not None"),
        ({"a": task("two")}, {}, "a.duration_days"),
        ({"a": task(1)}, {"d": {}}, "decisions.yaml: d.duration_days"),
        ({"a": task(1, requires=["ghost"])}, {}, "unknown task id 'ghost'"),
        ({"a": task(1, requires=["b"]), "b": task(1, requires=["a"])}, {}, "wait cycle: a -> b -> a"),
        ({"a": task(1, group="nope")}, {}, "unknown group 'nope'"),
        ({"a": task(1, trigger={"applies_when": {"item": "ghost.*"}})}, {}, "unknown decision type 'ghost'"),
    ],
)
def test_a_catalog_that_cannot_be_scheduled_is_a_plan_error(tasks, decisions, message):
    """In-memory catalogs are validated too."""
    with pytest.raises(PlanError, match=re.escape(message)):
        schedule(catalogs(tasks, decisions), "ckp")


@pytest.fixture
def root(tmp_path):
    """A repo root holding a copy of the real catalogs."""
    shutil.copytree(ROOT / "reference", tmp_path / "reference")
    return tmp_path


@pytest.fixture
def server(root):
    """The running page; yields `get(url, method, headers)` -> (status, body)."""
    httpd = make_server(root, 0)
    assert httpd.server_address[0] == "127.0.0.1"
    threading.Thread(target=lambda: httpd.serve_forever(poll_interval=0.01), daemon=True).start()

    def get(url, method="GET", headers=None):
        req = urllib.request.Request(
            f"http://127.0.0.1:{httpd.server_port}{url}", method=method, headers=headers or {}
        )
        try:
            with urllib.request.urlopen(req) as r:  # ruff: ignore[suspicious-url-open-usage]
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    yield get
    httpd.shutdown()
    httpd.server_close()


def test_the_page_and_both_schedules_are_served_and_the_page_works_offline(server):
    """`/` and `/api/schedule` are served, with no outside URL."""
    status, page = server("/")
    assert status == 200
    assert "<title>Schedule chart</title>" in page
    assert "http://" not in page and "https://" not in page
    assert ".innerHTML" not in page  # catalog text is built with textContent
    for platform in ("ckp", "aca"):
        status, body = server(f"/api/schedule?platform={platform}")
        assert status == 200 and json.loads(body)["platform"] == platform
    assert server("/api/schedule?platform=pcf")[0] == 400


def test_requests_not_from_the_page_and_writes_are_refused(server):
    """The decision tool's Host and Origin checks, on reads and writes."""
    assert server("/api/schedule?platform=ckp", headers={"Host": "evil.example"})[0] == 403
    assert server("/", headers={"Origin": "http://evil.example"})[0] == 403
    assert server("/api/schedule", method="POST")[0] == 404
    assert server("/api/save", method="POST", headers={"Origin": "http://evil.example"})[0] == 403


@pytest.mark.parametrize(
    ("file", "text"),
    [("tasks.yaml", "tasks: ["), ("tasks.yaml", "- a list"), ("decisions.yaml", "decisions: 3")],
)
def test_a_malformed_catalog_is_a_readable_error_from_the_command_and_the_page(server, root, file, text):
    """No traceback; the file is named."""
    (root / "reference" / file).write_text(text, encoding="utf-8")
    result = CliRunner().invoke(cli, ["schedule", "--root", str(root), "--port", "0"])
    assert result.exit_code == 1
    assert file in result.output and "Traceback" not in result.output
    status, body = server("/api/schedule?platform=ckp")
    assert status == 500 and file in json.loads(body)["error"]


def test_the_schedule_command_serves_the_root_on_the_given_port(root, monkeypatch):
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
