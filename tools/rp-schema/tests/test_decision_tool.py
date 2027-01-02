"""Seams: the decision tool's HTTP server (`serve`) over a real 127.0.0.1 socket, and `rp-schema decisions`.

Issue #185, docs/data-decisions.md "The decision tool". Status and fingerprint come from the planner, not from here.
"""

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path  # ruff: ignore[typing-only-standard-library-import]

import pytest
import yaml
from click.testing import CliRunner
from pytest import param

from rp_schema.cli import cli
from rp_schema.decision_tool import make_server
from rp_schema.models import DecisionFile
from rp_schema.planner import dump_json, fingerprint

CATALOG = {
    "meta": {"version": "1.0"},
    "decisions": {
        "ldap_attributes": {
            "question": "How is the attribute looked up?",
            "schema": {
                "type": "object",
                "required": ["disposition"],
                "properties": {"disposition": {"enum": ["approved_directory_lookup", "drop"]}, "target": {}},
            },
        }
    },
}
FIELDS = {"disposition": "approved_directory_lookup", "target": "department"}
SUGGESTED = {**FIELDS, "raised_by": {"inputs": ["current_state.x"]}}
DID = "ldap_attributes"


def _file(suggestions, answers):
    return DecisionFile.model_validate({"meta": {"schema_version": 1}, "suggestions": suggestions, "answers": answers})


@pytest.fixture
def root(tmp_path):
    """A repo root with a one-type catalog and `data/abc/decisions/ldap_attributes.json` holding one open item."""
    (tmp_path / "reference").mkdir()
    (tmp_path / "reference" / "decisions.yaml").write_text(yaml.safe_dump(CATALOG), encoding="utf-8")
    write(tmp_path, _file({"a.one": SUGGESTED}, {}))
    return tmp_path


def path(root: Path) -> Path:
    """The decision file the fixtures write."""
    return root / "data" / "abc" / "decisions" / f"{DID}.json"


def write(root: Path, d: DecisionFile) -> None:
    """Write `d` the way the target-state agent does."""
    path(root).parent.mkdir(parents=True, exist_ok=True)
    path(root).write_text(dump_json(d), encoding="utf-8")


@pytest.fixture
def server(root):
    """The running tool; yields `call(method, url, body, headers)` -> (status, json)."""
    httpd = make_server(root, 0)
    port = httpd.server_address[1]
    threading.Thread(target=lambda: httpd.serve_forever(poll_interval=0.01), daemon=True).start()

    def call(method, url, body=None, headers=None):
        h = {"Content-Type": "application/json", **(headers or {})}
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(f"http://127.0.0.1:{port}{url}", data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req) as r:  # ruff: ignore[suspicious-url-open-usage]
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"null")

    call.port = port
    yield call
    httpd.shutdown()
    httpd.server_close()


URL = f"/api/file?tla=abc&did={DID}"


def post(server, answers, version, by="Alice Smith", url=URL, **kw):
    """POST `answers` as `by` against file `version`."""
    return server("POST", url, {"version": version, "decided_by": by, "answers": answers}, **kw)


def version(server):
    """The file's current version token."""
    return server("GET", URL)[1]["version"]


def text(root):
    """The decision file's text."""
    return path(root).read_text(encoding="utf-8")


class TestGetFile:
    def test_get_returns_the_question_schema_and_derived_item_statuses(self, server):
        """A suggestion with no answer is `open`; the catalog's question and schema come with it."""
        status, view = server("GET", URL)

        assert status == 200
        assert view["question"] == "How is the attribute looked up?"
        assert view["schema"]["required"] == ["disposition"]
        assert view["items"]["a.one"]["status"] == "open"
        assert view["items"]["a.one"]["suggestion"] == FIELDS


class TestCapabilityRepositories:
    def test_a_capability_item_lists_its_repositories_and_whether_each_migrates(self, server, root):
        """From the suggestion's `raised_by` and the decided `will_migrate` items beside it."""
        entry = {"question": "What happens?", "schema": {"type": "object"}}
        catalog = {"meta": {"version": "1.0"}, "decisions": {"capability_disposition": entry, "will_migrate": entry}}
        (root / "reference" / "decisions.yaml").write_text(yaml.safe_dump(catalog), encoding="utf-8")
        inputs = [f"current_state.repositories.{r}.capabilities.capability.resilience" for r in ("go", "stay", "new")]
        suggestions = {
            f"will_migrate.{r}": {"will_migrate": v} for r, v in [("go", True), ("stay", False), ("new", True)]
        }
        answers = {
            i: {**s, "decided_by": "A", "fingerprint": fingerprint(s)}
            for i, s in suggestions.items()
            if i != "will_migrate.new"
        }
        sugg = {"disposition": "retire", "raised_by": {"inputs": [*inputs, "evidence/x.md"]}}
        for did, d in [
            ("will_migrate", _file(suggestions, answers)),
            ("capability_disposition", _file({"capability_disposition.resilience": sugg}, {})),
        ]:
            path(root).with_name(f"{did}.json").write_text(dump_json(d), encoding="utf-8")

        view = server("GET", "/api/file?tla=abc&did=capability_disposition")[1]

        item = view["items"]["capability_disposition.resilience"]
        assert item["repositories"] == {"go": "yes", "stay": "no", "new": "not decided"}


class TestSaveAnswers:
    def test_accepting_a_suggestion_records_the_planner_fingerprint_and_changes_only_answers(self, server, root):
        """The answer is the item fields plus `decided_by` and the planner's fingerprint; the rest is unchanged."""
        before = json.loads(path(root).read_text(encoding="utf-8"))

        status, _ = post(server, {"a.one": FIELDS}, version(server))

        assert status == 200

        after = json.loads(path(root).read_text(encoding="utf-8"))
        assert after["answers"] == {
            "a.one": {**FIELDS, "decided_by": "Alice Smith", "fingerprint": fingerprint(FIELDS)}
        }
        assert after["meta"] == before["meta"] and after["suggestions"] == before["suggestions"]
        assert path(root).read_text(encoding="utf-8") == dump_json(DecisionFile.model_validate(after))
        assert server("GET", URL)[1]["items"]["a.one"]["status"] == "decided"

    def test_editing_an_answer_still_records_the_suggestions_fingerprint(self, server, root):
        """A changed field is a human override; the fingerprint is still the suggestion's, so the item is decided."""
        post(server, {"a.one": {"disposition": "drop"}}, version(server))
        answer = json.loads(text(root))["answers"]["a.one"]

        assert answer["disposition"] == "drop" and answer["fingerprint"] == fingerprint(FIELDS)
        assert server("GET", URL)[1]["items"]["a.one"]["status"] == "decided"

    def test_confirming_a_stale_answer_restamps_it_and_an_unchanged_answer_keeps_its_author(self, server, root):
        """A moved suggestion makes the answer stale; confirming records the new fingerprint under the new name."""
        post(server, {"a.one": FIELDS}, version(server))
        moved = {"disposition": "drop"}
        write(root, _file({"a.one": {**moved, "raised_by": {"inputs": ["x"]}}}, json.loads(text(root))["answers"]))

        _, view = server("GET", URL)

        assert view["items"]["a.one"]["status"] == "stale"

        post(server, {"a.one": FIELDS}, view["version"], by="Bob")  # stale: confirmed against the new suggestion
        assert json.loads(text(root))["answers"]["a.one"]["decided_by"] == "Bob"
        assert server("GET", URL)[1]["items"]["a.one"]["status"] == "decided"

        post(server, {"a.one": FIELDS}, version(server), by="Carol")  # unchanged and current: not re-signed
        assert json.loads(text(root))["answers"]["a.one"]["decided_by"] == "Bob"

    def test_an_item_can_be_added_by_hand_and_answers_an_open_item_with_no_values(self, server, root):
        """A hand item has no suggestion or fingerprint; an open item without suggestions takes any valid answer."""
        write(root, _file({"a.one": {"raised_by": {"inputs": ["x"]}}}, {}))
        body = {"a.one": {"disposition": "drop"}, "a.two": {"hand": True, "disposition": "drop"}}

        assert post(server, body, version(server))[0] == 200

        answers = json.loads(text(root))["answers"]
        assert answers["a.two"] == {"disposition": "drop", "decided_by": "Alice Smith", "added_by_hand": True}
        assert answers["a.one"]["fingerprint"] == fingerprint({})
        assert server("GET", URL)[1]["items"]["a.two"]["status"] == "decided"

    @pytest.mark.parametrize(
        ("body", "status"),
        [
            param({"a.one": {"disposition": "bogus"}}, 400, id="unknown-disposition"),  # enum
            param({"a.one": {"target": "department"}}, 400, id="field-of-another-type"),  # required field missing
            param({"a.one": "drop"}, 400, id="answer-not-a-mapping"),  # not a mapping
            param({"a.one": {"disposition": "drop", "nonsense": 1}}, 400, id="extra-field"),  # not an item field
            param({"nope": {"disposition": "drop"}}, 400, id="unknown-item"),  # no suggestion, not by hand
            param(
                {"a.one": {"hand": True, "disposition": "drop"}}, 400, id="hand-flag-on-raised-item"
            ),  # has a suggestion
        ],
    )
    def test_an_invalid_answer_is_refused_and_the_file_is_left_alone(self, server, root, body, status):
        """Schema violations and malformed answers never reach the disk."""
        before = text(root)

        code, out = post(server, body, version(server))

        assert code == status and out["error"]
        assert text(root) == before

    def test_an_obsolete_answer_stays_as_a_record(self, server, root):
        """An answer whose suggestion is gone cannot be edited, and saving other items keeps it."""
        old = {"disposition": "drop", "decided_by": "Zed", "fingerprint": "00000000"}
        write(root, _file({"a.one": SUGGESTED}, {"gone": old}))

        assert post(server, {"gone": {"disposition": "drop"}}, version(server))[0] == 400
        assert post(server, {"a.one": FIELDS}, version(server))[0] == 200
        assert json.loads(text(root))["answers"]["gone"] == old

    def test_saving_needs_a_name_and_the_file_as_it_was_loaded(self, server, root):
        """No `decided_by` is refused; so is a version that is not the file's bytes now (409)."""
        before = text(root)

        assert post(server, {"a.one": FIELDS}, version(server), by="  ")[0] == 400
        assert post(server, {"a.one": FIELDS}, "0" * 64)[0] == 409
        assert text(root) == before

    @pytest.mark.parametrize(
        "body",
        [param([], id="list"), param({"answers": []}, id="answers a list"), param({"version": "x"}, id="no answers")],
    )
    def test_a_malformed_body_is_refused(self, server, body):
        """Defensive parsing: a body that is not {version, decided_by, answers} is a 400, not a crash."""
        assert server("POST", URL, body)[0] == 400

    def test_a_malformed_decision_file_is_reported_not_crashed_on(self, server, root):
        """Not JSON, a non-mapping, and a wrong shape each give 422 on read and on write."""
        for bad in ("{not json", "[]", '{"meta": 1, "suggestions": [], "answers": null}'):
            path(root).write_text(bad, encoding="utf-8")
            assert server("GET", URL)[0] == 422
            assert post(server, {"a.one": FIELDS}, "x")[0] == 422

    def test_a_non_canonical_file_keeps_its_meta_and_suggestions_and_is_normalised(self, server, root):
        """A hand-indented file is read fine; its meta and suggestions survive as data; the file becomes canonical."""
        doc = json.loads(text(root))
        path(root).write_text(json.dumps(doc, indent=4, sort_keys=True), encoding="utf-8")

        assert post(server, {"a.one": FIELDS}, version(server))[0] == 200

        after = json.loads(text(root))
        assert after["meta"] == doc["meta"] and after["suggestions"] == doc["suggestions"]
        assert after["answers"]["a.one"]["fingerprint"] == fingerprint(FIELDS)
        assert text(root).startswith('{\n  "meta"') or text(root).startswith('{\n  "answers"')  # indent 2

    def test_a_hand_added_item_can_be_edited_and_its_id_must_be_sane(self, server, root):
        """Editing a hand-added answer needs no `hand` flag from the client; an empty or oversized id is refused."""
        post(server, {"h.one": {"hand": True, "disposition": "drop"}}, version(server))

        assert post(server, {"h.one": {"disposition": "approved_directory_lookup"}}, version(server))[0] == 200

        answer = json.loads(text(root))["answers"]["h.one"]
        assert answer["disposition"] == "approved_directory_lookup" and answer["added_by_hand"] is True
        for bad in ("", "  ", "x" * 201):
            assert post(server, {bad: {"hand": True, "disposition": "drop"}}, version(server))[0] == 400


def test_adding_an_existing_id_is_refused_and_an_unchanged_item_keeps_its_author(server, root):
    """Adding never replaces an item, and saving one as it is does not re-sign it."""
    post(server, {"h.one": {"hand": True, "disposition": "drop"}}, version(server))
    before = text(root)

    again = {"h.one": {"hand": True, "disposition": "approved_directory_lookup"}}
    assert post(server, again, version(server), by="Bob")[0] == 400
    assert post(server, {"h.one": {"disposition": "drop"}}, version(server), by="Bob")[0] == 200
    assert text(root) == before


class TestPathSafety:
    @pytest.mark.parametrize(
        "url",
        [
            param("/api/file?tla=..&did=ldap_attributes", id="dot-dot-tla"),
            param("/api/file?tla=abc&did=../../reference/decisions", id="dot-dot-decision-id"),
            param("/api/file?tla=a/b&did=ldap_attributes", id="slash-in-tla"),
            param("/api/file?tla=abc&did=not_a_type", id="unknown-decision-type"),
            param("/api/file?tla=zzz&did=ldap_attributes", id="unknown-tla"),
            param("/api/file", id="no-query"),
        ],
    )
    def test_only_catalogued_files_under_data_tla_decisions_are_reachable(self, server, url):
        """Path traversal, unknown types and missing files are refused before any read."""
        assert server("GET", url)[0] in (400, 404)
        assert post(server, {}, "x", url=url)[0] in (400, 404)

    def test_dot_dot_cannot_escape_data(self, server, root):
        """`tla=..` would name <root>/decisions/<did>.json; even when that file exists it is refused."""
        (root / "decisions").mkdir()
        (root / "decisions" / f"{DID}.json").write_text(text(root), encoding="utf-8")

        assert server("GET", f"/api/file?tla=..&did={DID}")[0] == 400
        assert server("GET", f"/api/file?tla=.hidden&did={DID}")[0] == 400

    def test_a_symlinked_tla_pointing_outside_data_is_refused(self, server, root, tmp_path_factory):
        """A plain-looking name can still be a symlink out of `data/`; the resolved path must stay inside it."""
        outside = tmp_path_factory.mktemp("outside")
        (outside / "decisions").mkdir()
        (outside / "decisions" / f"{DID}.json").write_text(text(root), encoding="utf-8")
        (root / "data" / "linked").symlink_to(outside, target_is_directory=True)

        assert server("GET", f"/api/file?tla=linked&did={DID}")[0] == 400
        assert {"tla": "linked", "did": DID} not in server("GET", "/api/files")[1]


class TestServe:
    def test_requests_not_from_the_tools_own_page_are_refused(self, server, root):
        """A foreign Host (DNS rebinding), a foreign Origin, or a non-JSON content type (form post) is refused."""
        before = text(root)

        assert server("GET", URL, headers={"Host": "evil.example"})[0] == 403
        assert post(server, {"a.one": FIELDS}, version(server), headers={"Origin": "http://evil.example"})[0] == 403
        assert post(server, {"a.one": FIELDS}, version(server), headers={"Content-Type": "text/plain"})[0] == 415
        assert text(root) == before

    def test_the_page_and_the_file_list_are_served(self, server, root):
        """`/` is the HTML page; `/api/files` lists each catalogued decision file under data/<tla>/decisions/."""
        (root / "data" / "abc" / "decisions" / "stray.json").write_text("{}", encoding="utf-8")  # not in the catalog

        assert server("GET", "/api/files")[1] == [{"tla": "abc", "did": DID}]

        with urllib.request.urlopen(f"http://127.0.0.1:{server.port}/") as r:
            page = r.read().decode()
            assert r.headers["Content-Type"].startswith("text/html")
        assert "<title>Decision tool</title>" in page
        assert ".innerHTML" not in page  # file contents are untrusted; the page builds its DOM with textContent

    def test_the_decisions_command_serves_the_root_on_the_given_port(self, root, monkeypatch, fake_server):
        """`rp-schema decisions --port N --root R` serves R on N, prints the address, and stops on Ctrl-C."""
        from rp_schema import cli as cli_mod

        monkeypatch.setattr(cli_mod, "make_server", fake_server.make)

        result = CliRunner().invoke(cli, ["decisions", "--port", "4321", "--root", str(root)])

        assert result.exit_code == 0, result.output
        assert fake_server.seen == [(root, 4321)] and fake_server.closed
        assert "http://127.0.0.1:4321/" in result.output

    def test_the_server_listens_on_loopback_only(self, root):
        """Bound to 127.0.0.1, never all interfaces."""
        httpd = make_server(root, 0)
        try:
            assert httpd.server_address[0] == "127.0.0.1"
        finally:
            httpd.server_close()
