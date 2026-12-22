"""The schedule chart's local page: `rp-schema schedule` serves it on 127.0.0.1, read-only.

The catalogs are read again on each request, so a reload shows an edit to `reference/`.
"""

from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from .decision_tool import Handler, ToolError
from .planner import Catalogs, PlanError, load_catalogs
from .schedule import schedule
from .task_check import check_tasks

PAGE = Path(__file__).with_name("schedule.html")
PLATFORMS = ("ckp", "aca")


def load(root: Path) -> Catalogs:
    """The catalogs under `root`, held to `rp-schema check`'s task rules; PlanError listing every problem."""
    catalogs = load_catalogs(root / "reference")  # first: a file of the wrong shape is one clear error
    if problems := check_tasks(root / "reference"):
        raise PlanError("\n".join(problems))
    return catalogs


class ScheduleHandler(Handler):
    """The page's routes, `/` and `/api/schedule`, behind the decision tool's Host and Origin checks."""

    def do_GET(self) -> None:  # ruff: ignore[invalid-function-name]
        """Serve the page, or one platform's schedule."""
        url = urlsplit(self.path)
        if url.path == "/":
            return self._run(PAGE.read_bytes, "text/html; charset=utf-8")

        def work() -> Any:
            if url.path != "/api/schedule":
                raise ToolError(404, "not found")
            platform = parse_qs(url.query).get("platform", ["ckp"])[0]
            if platform not in PLATFORMS:
                raise ToolError(400, f"platform must be one of {', '.join(PLATFORMS)}")
            return schedule(load(self.root), platform)

        return self._run(work)

    def do_POST(self) -> None:  # ruff: ignore[invalid-function-name]
        """Refuse: the chart is read-only."""

        def work() -> Any:
            raise ToolError(404, "not found")

        self._run(work)


def make_server(root: Path, port: int) -> ThreadingHTTPServer:
    """The page bound to 127.0.0.1 only; port 0 picks a free one."""

    class Bound(ScheduleHandler):
        """The handler for this root."""

    Bound.root = root
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Bound)
    Bound.port = httpd.server_port
    return httpd
