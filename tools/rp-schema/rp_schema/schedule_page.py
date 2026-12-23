"""The schedule chart's local page: `rp-schema schedule` serves it on 127.0.0.1.

The catalogs are read again on each request, so a reload shows an edit to `reference/`.
Editing them from the page is `schedule_edit`.
"""

from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from .decision_tool import Handler, ToolError
from .schedule_edit import PLATFORMS, preview, save, view

PAGE = Path(__file__).with_name("schedule.html")


def _platform(query: str) -> str:
    platform = parse_qs(query).get("platform", ["ckp"])[0]
    if platform not in PLATFORMS:
        raise ToolError(400, f"platform must be one of {', '.join(PLATFORMS)}")
    return platform


class ScheduleHandler(Handler):
    """The page's routes, `/` and `/api/{schedule,preview,save}`, behind the Host and Origin checks."""

    def do_GET(self) -> None:  # ruff: ignore[invalid-function-name] - http.server's name
        """Serve the page, or one platform's schedule."""
        url = urlsplit(self.path)
        if url.path == "/":
            return self._run(PAGE.read_bytes, "text/html; charset=utf-8")
        if url.path == "/gantt":  # PROTOTYPE: DHTMLX view of the same data, not for merging
            proto = PAGE.with_name("schedule_gantt_prototype.html")
            return self._run(proto.read_bytes, "text/html; charset=utf-8")

        def work() -> Any:
            if url.path != "/api/schedule":
                raise ToolError(404, "not found")
            return view(self.root, _platform(url.query))

        return self._run(work)

    def do_POST(self) -> None:  # ruff: ignore[invalid-function-name] - http.server's name
        """Preview or save the page's edits."""
        url = urlsplit(self.path)

        def work() -> Any:
            handle = {"/api/preview": preview, "/api/save": save}.get(url.path)
            if handle is None:
                raise ToolError(404, "not found")
            return handle(self.root, _platform(url.query), self._json_body())

        self._run(work)


def make_server(root: Path, port: int) -> ThreadingHTTPServer:
    """The page bound to 127.0.0.1 only; port 0 picks a free one."""

    class Bound(ScheduleHandler):
        """The handler for this root."""

    Bound.root = root
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Bound)
    Bound.port = httpd.server_port
    return httpd
