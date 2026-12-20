"""The decision tool: a local page that reviews a decision file's items and writes only `answers` back.

Behavior: docs/data-decisions.md, "The decision tool". `rp-schema decisions` serves it on 127.0.0.1.
Item status and fingerprints come from the planner, so the page cannot disagree with `rp-schema plan`.
"""

import hashlib
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from .models import DecisionFile
from .models.decisions import DecisionItem
from .planner import ENVELOPE, PlanError, _validate_items, fingerprint, item_statuses, read_yaml, suggestion_envelope

PAGE = Path(__file__).with_name("decision_tool.html")
NAME = re.compile(r"[A-Za-z0-9_.-]+")  # a TLA directory or a decision type id; no separators, so no traversal


class ToolError(Exception):
    """A request the tool refuses; `status` is the HTTP code and the message is shown to the human."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def _catalog(root: Path) -> dict[str, dict]:
    entries = read_yaml(root / "reference" / "decisions.yaml", "decisions.yaml").get("decisions")
    if not isinstance(entries, dict):
        raise ToolError(500, "decisions.yaml: decisions is not a mapping")
    return {k: v for k, v in entries.items() if isinstance(k, str) and isinstance(v, dict)}


def _locate(root: Path, query: dict[str, list[str]]) -> tuple[Path, str, dict]:
    """The decision file named by `tla` and `did`, confined to data/<tla>/decisions/, and its catalog entry."""
    tla, did = (query.get(k, [""])[0] for k in ("tla", "did"))
    if not (NAME.fullmatch(tla) and NAME.fullmatch(did)):
        raise ToolError(400, "tla and did must be plain names")
    dtype = _catalog(root).get(did)
    if dtype is None:
        raise ToolError(404, f"{did}: not a decision type in decisions.yaml")
    path = root / "data" / tla / "decisions" / f"{did}.json"
    if not path.is_file():
        raise ToolError(404, f"data/{tla}/decisions/{did}.json: missing")
    return path, did, dtype


def _read(path: Path) -> tuple[bytes, dict, DecisionFile]:
    """The file's bytes, its JSON, and the validated model; ToolError when it is not a decision file."""
    raw = path.read_bytes()
    try:
        doc = json.loads(raw)
        return raw, doc, DecisionFile.model_validate(doc)
    except (ValueError, TypeError) as e:  # JSON and pydantic validation errors are both ValueErrors
        raise ToolError(422, f"{path.name}: not a valid decision file: {type(e).__name__}") from None


def _fields(model: Any, iid: str, exclude: set[str]) -> dict:
    return model.model_dump(mode="json", by_alias=True, exclude_none=True, exclude=exclude)


def files(root: Path) -> list[dict[str, str]]:
    """Every `data/<tla>/decisions/<decision type id>.json` whose type is in the catalog."""
    types = _catalog(root)
    found = [
        {"tla": p.parent.parent.name, "did": p.stem}
        for p in sorted((root / "data").glob("*/decisions/*.json"))
        if p.stem in types and NAME.fullmatch(p.parent.parent.name)
    ]
    return found


def view(root: Path, query: dict[str, list[str]]) -> dict:
    """What the page shows for one decision file: the question, the schema and every item with its status."""
    path, _, dtype = _locate(root, query)
    raw, _, d = _read(path)
    statuses = item_statuses(d)
    items = {}
    for iid in sorted(statuses):
        sugg, ans = d.suggestions.get(iid), d.answers.get(iid)
        items[iid] = {
            "status": statuses[iid],
            "suggestion": _fields(sugg, iid, suggestion_envelope(iid)) if sugg else None,
            "answer": _fields(ans, iid, set()) if ans else None,
        }
    return {
        "question": dtype.get("question"),
        "schema": dtype.get("schema"),
        "version": hashlib.sha256(raw).hexdigest(),
        "items": items,
    }


def _stamp(d: DecisionFile, iid: str, fields: Any, name: str) -> dict:
    """The answer to store for `iid`: its item fields plus `decided_by` and the suggestion's `fingerprint`.

    An answer that already says exactly this is kept as it is, so saving never re-signs another person's answer.
    """
    if not isinstance(fields, dict):
        raise ToolError(400, f"{iid}: an answer must be a mapping of item fields")
    fields = {k: v for k, v in fields.items() if k not in ENVELOPE}
    hand = fields.pop("hand", False) is True  # the page marks a hand-added item with `hand: true`
    sugg, existing = d.suggestions.get(iid), d.answers.get(iid)
    if hand:
        if sugg is not None:
            raise ToolError(400, f"{iid}: has a suggestion, so it cannot be added by hand")
        stamped = {**fields, "decided_by": name, "added_by_hand": True}
    elif sugg is None:
        raise ToolError(400, f"{iid}: has no suggestion to answer; obsolete answers stay as a record")
    else:
        fp = fingerprint(_fields(sugg, iid, suggestion_envelope(iid)))
        stamped = {**fields, "decided_by": name, "fingerprint": fp}
        if existing is not None and not existing.added_by_hand and existing.fingerprint == fp:
            kept = _fields(existing, iid, ENVELOPE)
            if kept == fields:
                return _fields(existing, iid, set())
    if existing is not None and existing.added_by_hand is not True and iid not in d.suggestions:
        raise ToolError(400, f"{iid}: obsolete answers stay as a record")
    return stamped


def save(root: Path, query: dict[str, list[str]], body: Any) -> dict:
    """Write the submitted answers into `answers` and nothing else.

    ToolError when the file moved on disk or an answer is invalid.
    """
    if not isinstance(body, dict) or not isinstance(body.get("answers"), dict):
        raise ToolError(400, "body must be {version, decided_by, answers}")
    name = body.get("decided_by")
    if not isinstance(name, str) or not name.strip():
        raise ToolError(400, "decided_by is required: enter your name")
    path, did, dtype = _locate(root, query)
    raw, doc, d = _read(path)
    if body.get("version") != hashlib.sha256(raw).hexdigest():
        raise ToolError(409, "the file changed on disk since it was loaded; reload it")
    changed = {iid: _stamp(d, iid, fields, name.strip()) for iid, fields in body["answers"].items()}
    problems = []
    for iid, answer in changed.items():
        try:
            DecisionItem.model_validate(answer)
        except ValueError as e:
            problems.append(f"{iid}: {type(e).__name__}: not a valid item")
    if problems:
        raise ToolError(400, "\n".join(problems))
    try:
        _validate_items(did, {}, changed, dtype.get("schema"))
    except PlanError as e:
        raise ToolError(400, str(e)) from None
    # answers in model field order, as `dump_json` writes them, so the target-state agent's next run changes nothing
    merged = {**doc.get("answers", {}), **changed}
    ordered = {i: _fields(DecisionItem.model_validate(a), i, set()) for i, a in merged.items()}
    out = {**doc, "answers": ordered}
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)
    return view(root, query)


class Handler(BaseHTTPRequestHandler):
    """The tool's routes: `/` the page, `/api/files`, and `/api/file` (GET a view, POST answers)."""

    root: Path
    port: int  # the port actually bound, which a Host header must name

    def _send(self, status: int, body: Any) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _guard(self) -> None:
        """Refuse a request that did not come from a page this server served (DNS rebinding, cross-site POST)."""
        host = self.headers.get("Host")
        if host not in (f"127.0.0.1:{self.port}", f"localhost:{self.port}"):
            raise ToolError(403, "bad Host")
        origin = self.headers.get("Origin")
        if origin is not None and origin != f"http://{host}":
            raise ToolError(403, "bad Origin")

    def _run(self, work: Any) -> None:
        try:
            self._guard()
            self._send(200, work())
        except (ToolError, PlanError) as e:
            self._send(getattr(e, "status", 500), {"error": str(e)})

    def do_GET(self) -> None:  # ruff: ignore[undocumented-public-method]
        url = urlsplit(self.path)
        if url.path == "/":
            try:
                self._guard()
            except ToolError as e:
                return self._send(e.status, {"error": str(e)})
            data = PAGE.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        def work() -> Any:
            if url.path == "/api/files":
                return files(self.root)
            if url.path != "/api/file":
                raise ToolError(404, "not found")
            return view(self.root, parse_qs(url.query))

        self._run(work)

    def do_POST(self) -> None:  # ruff: ignore[undocumented-public-method]
        url = urlsplit(self.path)

        def work() -> Any:
            if url.path != "/api/file":
                raise ToolError(404, "not found")
            if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
                raise ToolError(415, "Content-Type must be application/json")  # a plain form post cannot send it
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            except ValueError:
                raise ToolError(400, "body is not JSON") from None
            return save(self.root, parse_qs(url.query), body)

        self._run(work)

    def log_message(self, format: str, *args: Any) -> None:  # ruff: ignore[builtin-argument-shadowing, undocumented-public-method]
        pass


def make_server(root: Path, port: int) -> ThreadingHTTPServer:
    """The tool bound to 127.0.0.1 only; port 0 picks a free one."""

    class Bound(Handler):
        """The handler for this root."""

    Bound.root = root
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Bound)
    Bound.port = httpd.server_port  # the real port when `port` was 0
    return httpd
