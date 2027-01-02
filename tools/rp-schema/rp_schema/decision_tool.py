"""The decision tool: a local page that reviews a decision file's items and writes only `answers` back.

Behavior: docs/data-decisions.md, "The decision tool". `rp-schema decisions` serves it on 127.0.0.1.
Item status and fingerprints come from the planner, so the page cannot disagree with `rp-schema plan`.
"""

import hashlib
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, NamedTuple
from urllib.parse import parse_qs, urlsplit

from .models import DecisionFile
from .models.decisions import DecisionItem
from .planner import ENVELOPE, PlanError, fingerprint, item_statuses, read_yaml, suggestion_envelope, validate_answers

PAGE = Path(__file__).with_name("decision_tool.html")
NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")  # a TLA directory or a decision type id: no separators, no `..`
MAX_ID = 200  # longest item id a human may add by hand
_WRITE = threading.Lock()  # one save at a time: the version check and the replace must not interleave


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


class Target(NamedTuple):
    """The decision file a request names: where it is, its decision type id, and that type's catalog entry."""

    path: Path
    did: str
    dtype: dict


def _inside_data(root: Path, path: Path) -> bool:
    """Whether `path` really lies under `<root>/data/`, symlinks followed."""
    return path.resolve().is_relative_to((root / "data").resolve())


def _locate(root: Path, query: dict[str, list[str]]) -> Target:
    """The decision file named by `tla` and `did`, confined to data/<tla>/decisions/, and its catalog entry."""
    tla, did = (query.get(k, [""])[0] for k in ("tla", "did"))
    if not (NAME.fullmatch(tla) and NAME.fullmatch(did)):
        raise ToolError(400, "tla and did must be plain names")
    dtype = _catalog(root).get(did)
    if dtype is None:
        raise ToolError(404, f"{did}: not a decision type in decisions.yaml")
    path = root / "data" / tla / "decisions" / f"{did}.json"
    if not _inside_data(root, path):
        raise ToolError(400, "tla and did must be plain names")
    if not path.is_file():
        raise ToolError(404, f"data/{tla}/decisions/{did}.json: missing")
    return Target(path, did, dtype)


def _read(path: Path) -> tuple[bytes, dict, DecisionFile]:
    """The file's bytes, its JSON, and the validated model; ToolError when it is not a decision file."""
    raw = path.read_bytes()
    try:
        doc = json.loads(raw)
        return raw, doc, DecisionFile.model_validate(doc)
    except (ValueError, TypeError) as e:  # JSON and pydantic validation errors are both ValueErrors
        raise ToolError(422, f"{path.name}: not a valid decision file: {type(e).__name__}") from None


def _fields(model: DecisionItem, exclude: set[str]) -> dict:
    """The item's fields in model order, without the `exclude`d ones and without absent fields."""
    return model.model_dump(mode="json", by_alias=True, exclude_none=True, exclude=exclude)


def _suggested(sugg: DecisionItem, iid: str) -> dict:
    """A suggestion's fields without its envelope: what the fingerprint covers and what a human accepts."""
    return _fields(sugg, suggestion_envelope(iid))


def _migration(root: Path, path: Path) -> dict[str, str]:
    """`yes` or `no` by repository, from the decided items of the will_migrate file beside `path`."""
    other = path.with_name("will_migrate.json")
    if not (_inside_data(root, other) and other.is_file()):
        return {}
    try:
        d = _read(other)[2]
    except ToolError:  # an unreadable file decides nothing
        return {}
    out = {}
    for iid, status in item_statuses(d).items():
        value = _fields(d.answers[iid], set()).get("will_migrate") if status == "decided" else None
        if isinstance(value, bool):
            out[iid.removeprefix("will_migrate.")] = "yes" if value else "no"
    return out


def _having(sugg: DecisionItem, iid: str, migration: dict[str, str]) -> dict[str, str]:
    """The repositories that have a `capability_disposition` item's capability, and whether each is migrating."""
    cap = re.escape(iid.removeprefix("capability_disposition."))
    read = re.compile(rf"current_state\.repositories\.(.+)\.capabilities\.capability\.{cap}")
    inputs = _fields(sugg, set()).get("raised_by", {}).get("inputs", [])
    return {m[1]: migration.get(m[1], "not decided") for i in inputs if (m := read.fullmatch(i))}


def _also_settles(d: DecisionFile) -> list[str]:
    """What the old edge does that the `security` item settles, from the `edge_routing` suggestion (#269)."""
    edge = d.suggestions.get("capability_disposition.edge_routing")
    return [b.name for b in (edge.not_covered or []) if b.decision == "security"] if edge else []


def files(root: Path) -> list[dict[str, str]]:
    """Every `data/<tla>/decisions/<decision type id>.json` whose type is in the catalog."""
    types = _catalog(root)
    return [
        {"tla": p.parts[-3], "did": p.stem}
        for p in sorted((root / "data").glob("*/decisions/*.json"))
        if p.stem in types and NAME.fullmatch(p.parts[-3]) and _inside_data(root, p)
    ]


def view(root: Path, query: dict[str, list[str]]) -> dict:
    """What the page shows for one decision file: the question, the schema and every item with its status."""
    target = _locate(root, query)
    dtype = target.dtype
    raw, _, d = _read(target.path)
    statuses = item_statuses(d)
    migration = _migration(root, target.path) if target.did == "capability_disposition" else None
    items: dict[str, dict[str, Any]] = {}
    for iid in sorted(statuses):
        sugg, ans = d.suggestions.get(iid), d.answers.get(iid)
        items[iid] = {
            "status": statuses[iid],
            "suggestion": _suggested(sugg, iid) if sugg else None,
            "answer": _fields(ans, set()) if ans else None,
        }
        if migration is not None and sugg and (having := _having(sugg, iid, migration)):
            items[iid]["repositories"] = having
        if iid == "capability_disposition.security" and (left := _also_settles(d)):
            items[iid]["also_settles"] = left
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
    sugg, existing = d.suggestions.get(iid), d.answers.get(iid)
    hand_answer = existing is not None and existing.added_by_hand is True
    added = fields.pop("hand", False) is True  # a new hand item is marked `hand: true` by the page
    if added or hand_answer:
        if sugg is not None:
            raise ToolError(400, f"{iid}: has a suggestion, so it cannot be added by hand")
        if added and existing is not None and _fields(existing, ENVELOPE) != fields:
            raise ToolError(400, f"{iid}: already exists; change it on its own card")
        if not iid.strip() or len(iid) > MAX_ID:
            raise ToolError(400, f"an item id must be 1 to {MAX_ID} characters")
        if existing is not None and _fields(existing, ENVELOPE) == fields:
            return _fields(existing, set())
        return {**fields, "decided_by": name, "added_by_hand": True}
    if sugg is None:
        raise ToolError(400, f"{iid}: has no suggestion to answer; obsolete answers stay as a record")
    fp = fingerprint(_suggested(sugg, iid))
    if existing is not None and existing.fingerprint == fp and _fields(existing, ENVELOPE) == fields:
        return _fields(existing, set())
    return {**fields, "decided_by": name, "fingerprint": fp}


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
    with _WRITE:
        raw, doc, d = _read(path)
        if body.get("version") != hashlib.sha256(raw).hexdigest():
            raise ToolError(409, "the file changed on disk since it was loaded; reload it")
        changed = {iid: _stamp(d, iid, fields, name.strip()) for iid, fields in body["answers"].items()}
        items = {}
        for iid, answer in changed.items():
            try:
                items[iid] = DecisionItem.model_validate(answer)
            except ValueError as e:
                raise ToolError(400, f"{iid}: not a valid item: {type(e).__name__}") from None
        try:
            validate_answers(did, changed, dtype.get("schema"))
        except PlanError as e:
            raise ToolError(400, str(e)) from None
        # answers in model field order, as `dump_json` writes them: the target-state agent's next run changes nothing
        ordered = {i: _fields(a, set()) for i, a in {**d.answers, **items}.items()}
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps({**doc, "answers": ordered}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(path)
    return view(root, query)


class Handler(BaseHTTPRequestHandler):
    """The tool's routes: `/` the page, `/api/files`, and `/api/file` (GET a view, POST answers)."""

    root: Path
    port: int  # the port actually bound, which a Host header must name

    def _send(self, status: int, body: Any, content_type: str = "application/json") -> None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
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

    def _run(self, work: Any, content_type: str = "application/json") -> None:
        """Send `work()` as a 200 after the guard, or its ToolError or PlanError as an error."""
        try:
            self._guard()
            self._send(200, work(), content_type)
        except (ToolError, PlanError) as e:
            self._send(getattr(e, "status", 500), {"error": str(e)})

    def _json_body(self) -> Any:
        """A POST's JSON body; ToolError when it is not declared as JSON or does not parse."""
        if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            raise ToolError(415, "Content-Type must be application/json")  # a plain form post cannot send it
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            raise ToolError(400, "bad Content-Length") from None
        try:
            return json.loads(self.rfile.read(length))
        except ValueError:
            raise ToolError(400, "body is not JSON") from None

    def do_GET(self) -> None:
        """Serve the page, the file list, or one file's view."""
        url = urlsplit(self.path)
        if url.path == "/":
            return self._run(PAGE.read_bytes, "text/html; charset=utf-8")

        def work() -> Any:
            if url.path == "/api/files":
                return files(self.root)
            if url.path != "/api/file":
                raise ToolError(404, "not found")
            return view(self.root, parse_qs(url.query))

        return self._run(work)

    def do_POST(self) -> None:
        """Save answers into one file."""
        url = urlsplit(self.path)

        def work() -> Any:
            if url.path != "/api/file":
                raise ToolError(404, "not found")
            body = self._json_body()
            return save(self.root, parse_qs(url.query), body)

        self._run(work)

    def log_message(self, format: str, *args: Any) -> None:  # ruff: ignore[builtin-argument-shadowing]
        """Stay quiet: the command prints the address once."""


def make_server(root: Path, port: int) -> ThreadingHTTPServer:
    """The tool bound to 127.0.0.1 only; port 0 picks a free one."""

    class Bound(Handler):
        """The handler for this root."""

    Bound.root = root
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Bound)
    Bound.port = httpd.server_port  # the real port when `port` was 0
    return httpd
