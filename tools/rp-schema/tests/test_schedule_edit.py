"""Seam: the `rp-schema schedule` page's `/api/preview` and `/api/save`, over a copy of the real catalogs."""

import json
import shutil
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from rp_schema.schedule_page import make_server
from rp_schema.task_check import check_tasks

ROOT = Path(__file__).parents[3]


@pytest.fixture
def root(tmp_path):
    """A repo root holding a copy of the real catalogs."""
    shutil.copytree(ROOT / "reference", tmp_path / "reference")
    return tmp_path


@pytest.fixture
def call(root):
    """The running page; `call(route, body)` -> (status, document). No body is a GET."""
    httpd = make_server(root, 0)
    threading.Thread(target=lambda: httpd.serve_forever(poll_interval=0.01), daemon=True).start()

    def send(route, body=None, content_type="application/json"):
        req = urllib.request.Request(
            f"http://127.0.0.1:{httpd.server_port}/api/{route}",
            data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": content_type},
        )
        try:
            with urllib.request.urlopen(req) as r:  # ruff: ignore[suspicious-url-open-usage]
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    yield send
    httpd.shutdown()
    httpd.server_close()


def text(root, name):
    """A catalog's exact text."""
    return (root / "reference" / f"{name}.yaml").read_bytes().decode()


def both(root):
    """Both editable catalogs."""
    return text(root, "tasks"), text(root, "decisions")


def save(call, edits):
    """Save `edits` against the version on disk now."""
    return call("save", {"version": call("schedule")[1]["version"], "edits": edits})


def swapped(source, entry, old, new):
    """`source` with the first `old` after `entry`'s key replaced: the one expected change."""
    at = source.index(f"\n  {entry}:\n")
    assert old in source[at:]
    return source[:at] + source[at:].replace(old, new, 1)


def test_durations_change_only_the_number_in_both_catalogs(call, root):
    """One value per catalog."""
    tasks, decisions = both(root)
    status, body = save(call, {"tla_access": {"duration_days": 4.5}, "will_migrate": {"duration_days": 7}})
    assert status == 200, body
    assert text(root, "tasks") == swapped(tasks, "tla_access", "duration_days: 3", "duration_days: 4.5")
    assert text(root, "decisions") == swapped(decisions, "will_migrate", "duration_days: 3", "duration_days: 7")


def test_inline_requires_lists_change_only_the_list(call, root):
    """Add to a task, remove from a decision."""
    tasks, decisions = both(root)
    status, body = save(
        call,
        {
            "certificates": {"requires": ["tla_access", "checkmarx_onboarding"]},
            "target_platform": {"requires": ["inventory_configuration"]},
        },
    )
    assert status == 200, body
    assert text(root, "tasks") == swapped(tasks, "certificates", "[tla_access]", "[tla_access, checkmarx_onboarding]")
    assert text(root, "decisions") == swapped(
        decisions, "target_platform", "[inventory_description, inventory_configuration]", "[inventory_configuration]"
    )


def test_an_entry_without_requires_gets_a_line_in_the_usual_place(call, root):
    """After `reads` in a task, after `trigger` in a decision."""
    tasks, decisions = both(root)
    status, body = save(
        call, {"java17_upgrade": {"requires": ["tla_access"]}, "business_unit": {"requires": ["tla_access"]}}
    )
    assert status == 200, body
    assert text(root, "tasks") == swapped(
        tasks, "java17_upgrade", "reads: []\n", "reads: []\n    requires: [tla_access]\n"
    )
    at = decisions.index("\n    schema:\n", decisions.index("\n  business_unit:\n"))
    assert text(root, "decisions") == decisions[:at] + "\n    requires: [tla_access]" + decisions[at:]


def test_removing_the_last_entry_removes_the_requires_key(call, root):
    """No empty list is left behind."""
    tasks = text(root, "tasks")
    status, body = save(call, {"certificates": {"requires": []}})
    assert status == 200, body
    assert text(root, "tasks") == swapped(tasks, "certificates", "    requires: [tla_access]\n", "")


def test_a_block_list_keeps_its_comments_and_conditional_entries(call, root):
    """Items are removed and added line by line."""
    block = (
        "    requires: # why\n      - tla_access  # access\n      # kept\n      - checkmarx_onboarding\n"
        "      - {task: migrate_secrets, when: consumes_secret}\n"
    )
    tasks = swapped(text(root, "tasks"), "certificates", "    requires: [tla_access]\n", block)
    (root / "reference" / "tasks.yaml").write_text(tasks, encoding="utf-8")
    status, body = save(call, {"certificates": {"requires": ["tla_access", "azure_subscription"]}})
    assert status == 200, body
    assert text(root, "tasks") == swapped(
        tasks,
        "certificates",
        "      - checkmarx_onboarding\n      - {task: migrate_secrets, when: consumes_secret}\n",
        "      - {task: migrate_secrets, when: consumes_secret}\n      - azure_subscription\n",
    )


def test_editing_the_alias_leaves_the_anchored_list_alone(call, root):
    """`capability_disposition` gets its own list."""
    decisions = text(root, "decisions")
    have = call("schedule")[1]["entries"]["capability_disposition"]["requires"]
    status, body = save(call, {"capability_disposition": {"requires": have[1:]}})
    assert status == 200, body
    assert text(root, "decisions") == swapped(
        decisions, "capability_disposition", "*capability_investigations", f"[{', '.join(have[1:])}]"
    )


def test_editing_the_anchored_list_moves_the_anchor_to_the_entry_that_keeps_it(call, root):
    """`config` changes; `capability_disposition` still requires what it did."""
    decisions = text(root, "decisions")
    before = call("schedule")[1]["entries"]
    start = decisions.index("    requires: &capability_investigations\n")
    block = decisions[start : decisions.index("\n    schema:", start)]
    status, body = save(call, {"config": {"requires": before["config"]["requires"][1:]}})
    assert status == 200, body
    expected = decisions.replace(
        "requires: &capability_investigations\n      - capability_security\n", "requires:\n", 1
    )
    expected = expected.replace("requires: *capability_investigations", block.removeprefix("    "), 1)
    assert text(root, "decisions") == expected
    assert call("schedule")[1]["entries"]["capability_disposition"] == before["capability_disposition"]


def test_both_users_of_the_anchor_can_be_edited_together(call, root):
    """Each ends with what was asked."""
    have = call("schedule")[1]["entries"]["config"]["requires"]
    status, body = save(call, {"config": {"requires": have[1:]}, "capability_disposition": {"requires": have[:1]}})
    assert status == 200, body
    entries = call("schedule")[1]["entries"]
    assert entries["config"]["requires"] == have[1:]
    assert entries["capability_disposition"]["requires"] == have[:1]
    assert check_tasks(root / "reference") == []


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        ({"tla_access": {"requires": ["checkmarx_onboarding"]}}, "cycle"),
        ({"certificates": {"requires": ["ghost"]}}, "unknown task id 'ghost'"),
        ({"certificates": {"duration_days": 0.3}}, "positive multiple of 0.5"),
        ({"certificates": {"duration_days": "x: ["}}, "positive multiple of 0.5"),
        ({"certificates": {"requires": ["a]\n    evil: [b"]}}, "requires"),
        ({"certificates": {"requires": ["target_platform"]}}, "target_platform"),
        ({"ghost": {"duration_days": 1}}, "ghost"),
    ],
)
def test_a_rejected_save_leaves_both_files_unchanged(call, root, edit, message):
    """Each bad edit comes with a good one in the other file."""
    before = both(root)
    status, body = save(call, {"will_migrate": {"duration_days": 9}} | edit)
    assert status in {400, 422}, body
    assert message in body["error"]
    assert both(root) == before


@pytest.mark.parametrize("name", ["tasks", "decisions"])
def test_save_refuses_a_catalog_that_changed_on_disk(call, root, name):
    """As the decision tool does."""
    version = call("schedule")[1]["version"]
    path = root / "reference" / f"{name}.yaml"
    path.write_bytes(path.read_bytes() + b"# someone else\n")
    before = both(root)
    for route in ("save", "preview"):
        status, body = call(route, {"version": version, "edits": {"tla_access": {"duration_days": 9}}})
        assert status == 409
        assert "changed on disk" in body["error"]
    assert both(root) == before


def test_preview_redraws_with_the_edits_and_writes_nothing(call, root):
    """Totals before and after."""
    before, loaded = both(root), call("schedule")[1]
    status, body = call(
        "preview?platform=aca", {"version": loaded["version"], "edits": {"tla_access": {"duration_days": 13}}}
    )
    assert status == 200, body
    assert body["platform"] == "aca"
    assert body["total"] == body["before"] + 10
    assert both(root) == before


def test_the_page_is_told_what_it_may_edit(call):
    """Plain requires are editable; the rest is listed as fixed. No decision type is offered."""
    data = call("schedule")[1]
    assert data["entries"]["secret_management"]["requires"] == []
    assert "requires migrate_secrets when consumes_secret" in data["entries"]["secret_management"]["fixed"]
    assert "tla_access" in data["choices"]
    assert not set(data["choices"]) & {"target_platform", "will_migrate", "config"}


def test_only_a_json_post_is_a_write(call):
    """A plain form post cannot send it."""
    assert call("save", {}, content_type="text/plain")[0] == 415
    assert call("save", [])[0] == 400
