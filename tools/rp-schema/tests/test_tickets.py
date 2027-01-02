"""Seams: `rp-schema tickets <tla> [--all]` and `rp-schema ticket set <tla> <node> <url>`.

ADR 0023, issue #78.
"""

import json

import pytest
import yaml
from click.testing import CliRunner
from pytest import param

from rp_schema.cli import cli
from rp_schema.planner import load_plan

from .test_planner import AUTH, META, TARGET, proposed

SKILL = {"skill": "skills/entra.md"}
HUMAN = {"human": {"role": "platform", "instructions": "docs/tasks/h.md"}}
TASKS = {
    # entra_onboarding sources each environment's audience, so its slices leave the audience out.
    "entra_onboarding": {"scope": "environment", "reads": ["application", "provisioned"], "executor": SKILL},
    "other": {
        "scope": "environment",
        "reads": ["application", "provisioned"],
        "executor": SKILL,
    },  # DEV audience unsettled
    "h": {"scope": "tla", "executor": HUMAN, "requires": ["entra_onboarding"]},
    "c": {"scope": "tla", "executor": SKILL},  # its check is done
    "gone": {"scope": "tla", "executor": SKILL},  # leaves the catalog, so it is withdrawn
}
RESULTS = {
    "chk_entra_onboarding": {"DEV": {"status": "not_started"}, "UAT": {"status": "not_started"}},
    "chk_other": {"DEV": {"status": "not_started"}, "UAT": {"status": "not_started"}},
    "chk_h": {"status": "not_started"},
    "chk_c": {"status": "done"},
    "chk_gone": {"status": "not_started"},
}
URL = "https://example.com/tickets/1"


def write_reference(root, tasks):
    """reference/ with `tasks`, one check `chk_<task>` each, and no decision types."""
    ref = root / "reference"
    ref.mkdir(exist_ok=True)
    full = {tid: {"group": "g", "trigger": "always"} | t for tid, t in tasks.items()}
    (ref / "tasks.yaml").write_text(yaml.safe_dump({"meta": {"version": "1"}, "groups": {"g": "G"}, "tasks": full}))
    discovery = {"performer": "agent", "source": "s", "lookup": "l"}
    checks = [
        {"id": f"chk_{tid}", "question": "?", "scope": t["scope"], "discovery": discovery, "task": tid}
        for tid, t in tasks.items()
    ]
    (ref / "readiness-checks.yaml").write_text(yaml.safe_dump({"meta": {"version": "1"}, "checks": checks}))
    (ref / "decisions.yaml").write_text(yaml.safe_dump({"decisions": {}}))


def invoke(*args):
    """Run `rp-schema` with `args` as strings."""
    return CliRunner().invoke(cli, [str(a) for a in args])


@pytest.fixture
def root(tmp_path):
    """A repo whose committed plan has a withdrawn node `gone` and is fresh."""
    tla = tmp_path / "data" / "tst"
    (tla / "decisions").mkdir(parents=True)
    (tla / "target_state.yaml").write_text(yaml.safe_dump(TARGET | {"authorization": AUTH}))
    (tla / "readiness.yaml").write_text(yaml.safe_dump({"meta": META, "checks": RESULTS}))
    write_reference(tmp_path, TASKS)
    assert invoke("plan", "--root", tmp_path).exit_code == 0
    write_reference(tmp_path, {k: v for k, v in TASKS.items() if k != "gone"})
    assert invoke("plan", "--root", tmp_path).exit_code == 0
    return tmp_path


def plan_path(root):
    """The TLA's plan.yaml."""
    return root / "data" / "tst" / "plan.yaml"


def tickets(root, *flags):
    """`rp-schema tickets tst` stdout, asserting success."""
    result = invoke("tickets", "tst", *flags, "--root", root)
    assert result.exit_code == 0, result.output
    return result.stdout


def specs(root, *flags):
    """The printed specs by node name."""
    return {s["node"]: s for s in json.loads(tickets(root, *flags))}


def committed(root):
    """The committed plan's nodes by `str(NodeKey)`, in plan order."""
    return {str(n): n for n in load_plan(plan_path(root)).nodes}


class TestListTickets:
    # --- tickets ---

    def test_default_prints_only_planned_nodes_without_a_ticket(self, root):
        """other(DEV) waits, c is complete, gone is withdrawn, and entra_onboarding(DEV) gets a ticket."""
        assert invoke("ticket", "set", "tst", "entra_onboarding(DEV)", URL, "--root", root).exit_code == 0

        by_status = {name: n.status for name, n in committed(root).items()}
        assert by_status == {
            "c": "complete",
            "entra_onboarding(DEV)": "planned",
            "entra_onboarding(UAT)": "planned",
            "gone": "withdrawn",
            "h": "planned",
            "other(DEV)": "waiting_on_inputs",
            "other(UAT)": "planned",
        }
        assert list(specs(root)) == ["entra_onboarding(UAT)", "h", "other(UAT)"]  # plan order

    def test_all_prints_every_node_including_withdrawn(self, root):
        """`--all` prints the whole plan in its order."""
        assert list(specs(root, "--all")) == list(committed(root))

    def test_two_runs_print_identical_bytes(self, root):
        """Unchanged inputs print the same bytes."""
        assert tickets(root, "--all") == tickets(root, "--all")

    @pytest.mark.parametrize(
        "text",
        [
            param(None, id="missing"),  # missing
            param("# edited\n", id="edited"),  # stale
            param("  ticket: 5\n", id="numeric-ticket"),  # malformed ticket (appended to the last node)
            param("  requires: x\n", id="requires-string"),  # malformed requires
        ],
    )
    def test_stale_missing_or_malformed_plan_prints_nothing(self, root, text):
        """Like `plan --check`, a missing, stale or malformed plan.yaml fails, with the reason on stderr."""
        path = plan_path(root)
        if text is None:
            path.unlink()
        else:
            path.write_text(path.read_text() + text)

        result = invoke("tickets", "tst", "--root", root)

        assert result.exit_code != 0
        assert not result.stdout
        assert "tst" in result.stderr


class TestSpecFields:
    def test_spec_fields(self, root):
        """A spec has the key fields that are present, status, ticket, edges, executor and slice names."""
        spec = specs(root)["entra_onboarding(UAT)"]

        assert {k: spec[k] for k in ("task_id", "environment", "status", "ticket", "requires", "executor")} == {
            "task_id": "entra_onboarding",
            "environment": "UAT",
            "status": "planned",
            "ticket": None,
            "requires": [],
            "executor": SKILL,
        }
        assert "repository" not in spec and "n" not in spec
        assert [s["name"] for s in spec["slices"]] == ["application.UAT.repo1", "provisioned.UAT"]

    def test_slice_fingerprints_equal_the_plans(self, root):
        """Every node whose slices can be listed prints the fingerprints plan.yaml records for it."""
        plan_nodes = committed(root)
        for name, s in specs(root, "--all").items():
            if s["slices"] is not None and s["status"] != "withdrawn":
                assert {x["name"]: x["fingerprint"] for x in s["slices"]} == plan_nodes[name].fingerprints, name

    def test_slices_leave_out_the_nodes_own_task_fields(self, root):
        """entra_onboarding sources the audience; `other` reads it."""
        by_name = specs(root, "--all")
        own = json.dumps(by_name["entra_onboarding(DEV)"]["slices"])

        theirs = json.dumps(by_name["other(DEV)"]["slices"])

        assert '"issuer"' in own and '"audience"' not in own
        assert '"audience": "pending_task_result"' in theirs

    def test_edge_carries_the_other_nodes_ticket(self, root):
        """Node h requires both entra_onboarding nodes; only DEV has a ticket."""
        assert invoke("ticket", "set", "tst", "entra_onboarding(DEV)", URL, "--root", root).exit_code == 0
        assert specs(root)["h"]["requires"] == [
            {"node": "entra_onboarding(DEV)", "kind": "requires", "ticket": URL},
            {"node": "entra_onboarding(UAT)", "kind": "requires", "ticket": None},
        ]

    def test_executor_is_a_skill_path_or_a_human_role_and_instructions(self, root):
        """The executor comes from the task catalog."""
        by_name = specs(root, "--all")

        assert by_name["h"]["executor"] == HUMAN
        assert by_name["c"]["executor"] == SKILL
        assert by_name["gone"]["executor"] is None  # its task left the catalog

    def test_every_ticket_names_a_responsible_role(self, root):
        """A human task's own role, a skill task's `responsible`, or the default; null once the task is gone."""
        tasks = {k: v for k, v in TASKS.items() if k != "gone"}
        tasks["other"] = TASKS["other"] | {"responsible": "app_team"}
        before = plan_path(root).read_bytes()
        write_reference(root, tasks)

        got = {name: s["responsible"] for name, s in specs(root, "--all").items()}

        assert got == {
            "c": "bsc_team",
            "entra_onboarding(DEV)": "bsc_team",
            "entra_onboarding(UAT)": "bsc_team",
            "gone": None,
            "h": "platform",
            "other(DEV)": "app_team",
            "other(UAT)": "app_team",
        }
        assert plan_path(root).read_bytes() == before  # still fresh: the planner ignores the role

    @pytest.mark.parametrize(
        ("fields", "role"),
        [param({}, "bsc_team", id="default-role"), param({"responsible": "app_team"}, "app_team", id="explicit-role")],
    )
    def test_decision_ticket_names_a_responsible_role(self, root, fields, role):
        """A decision ticket has no executor, but it does have a responsible role."""
        dec = {"trigger": {"for_each": "tla", "item_id": "dec.{tla}"}} | fields
        (root / "reference" / "decisions.yaml").write_text(yaml.safe_dump({"decisions": {"dec": dec}}))
        (root / "data" / "tst" / "decisions" / "dec.json").write_text(json.dumps(proposed("dec.tst")))

        assert invoke("plan", "--root", root).exit_code == 0

        spec = specs(root)["dec"]
        assert (spec["executor"], spec["responsible"]) == (None, role)


class TestTicketSet:
    # --- ticket set ---

    def test_ticket_set_changes_only_that_ticket_and_stays_fresh(self, root):
        """The only new bytes are h's ticket line, and the planner keeps it."""
        before = plan_path(root).read_text()

        assert invoke("ticket", "set", "tst", "h", URL, "--root", root).exit_code == 0

        after = plan_path(root).read_text()
        assert after.replace(f"  ticket: {URL}\n", "", 1) == before
        assert committed(root)["h"].ticket == URL
        assert invoke("plan", "tst", "--check", "--root", root).exit_code == 0

    def test_ticket_set_same_url_again_is_a_no_op(self, root):
        """Repeating the same URL succeeds and writes nothing new."""
        assert invoke("ticket", "set", "tst", "h", URL, "--root", root).exit_code == 0

        before = plan_path(root).read_text()
        assert invoke("ticket", "set", "tst", "h", URL, "--root", root).exit_code == 0
        assert plan_path(root).read_text() == before

    @pytest.mark.parametrize(
        ("node", "url", "message"),
        [
            param("nope(DEV)", URL, "no node nope(DEV)", id="unknown-node"),
            param("h", "https://example.com/other", "already has ticket", id="different-ticket"),
            param("c", "", "empty", id="empty-url"),  # the planner would drop it, leaving plan.yaml stale
        ],
    )
    def test_ticket_set_refuses_and_writes_nothing(self, root, node, url, message):
        """An unknown node, a different URL over h's ticket, or an empty URL fails and leaves the file alone."""
        invoke("ticket", "set", "tst", "h", URL, "--root", root)
        before = plan_path(root).read_text()

        result = invoke("ticket", "set", "tst", node, url, "--root", root)

        assert result.exit_code != 0 and message in result.stderr
        assert plan_path(root).read_text() == before

    def test_ticket_set_refuses_a_hand_edited_plan(self, root):
        """Rewriting would drop the hand edit, so nothing is written."""
        path = plan_path(root)
        path.write_text(path.read_text() + "# kept by hand\n")
        before = path.read_text()

        result = invoke("ticket", "set", "tst", "h", URL, "--root", root)

        assert result.exit_code != 0 and "not as the planner wrote it" in result.stderr
        assert path.read_text() == before

    @pytest.mark.parametrize(
        "text",
        [
            param(None, id="missing"),
            param("5", id="scalar"),
            param("  ticket: [1]\n", id="list-ticket"),
            param("  requires: null\n", id="requires-null"),
        ],
    )
    def test_ticket_set_refuses_a_missing_or_malformed_plan(self, root, text):
        """A missing, scalar, or malformed `ticket`/`requires` plan.yaml fails, naming plan.yaml."""
        path = plan_path(root)
        if text is None:
            path.unlink()
        else:
            path.write_text(text if text == "5" else path.read_text() + text)
        before = path.read_text() if path.exists() else None

        result = invoke("ticket", "set", "tst", "h", URL, "--root", root)

        assert result.exit_code != 0 and "plan.yaml" in result.stderr
        assert (path.read_text() if path.exists() else None) == before
