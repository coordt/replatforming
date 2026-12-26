"""Fixtures and constants shared across the tests."""

import json
import shutil
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from rp_schema.schedule_page import make_server

REFERENCE = Path(__file__).parents[3] / "reference"
HUMAN = {"human": {"role": "app_team", "instructions": "docs/how.md"}}


@pytest.fixture
def root(tmp_path):
    """A repo root holding a copy of the real catalogs."""
    shutil.copytree(REFERENCE, tmp_path / "reference")
    return tmp_path


@pytest.fixture
def fake_server():
    """A server that stops at once; `make` stands in for a server factory and records its calls in `seen`."""

    class Fake:
        server_address = ("127.0.0.1", 4321)
        closed = False

        def __init__(self):
            self.seen = []

        def make(self, root, port):
            self.seen.append((root, port))
            return self

        def serve_forever(self):
            raise KeyboardInterrupt

        def server_close(self):
            self.closed = True

    return Fake()


@pytest.fixture
def page_url(root):
    """The URL of the schedule page running over `root`."""
    httpd = make_server(root, 0)
    assert httpd.server_address[0] == "127.0.0.1"
    threading.Thread(target=lambda: httpd.serve_forever(poll_interval=0.01), daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture
def call(page_url):
    """`call(route, body)` -> (status, document) against the running page. No body is a GET."""

    def send(route, body=None, content_type="application/json"):
        req = urllib.request.Request(  # ruff: ignore[suspicious-url-open-usage] - our own 127.0.0.1
            f"{page_url}/api/{route}",
            data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": content_type},
        )
        try:
            with urllib.request.urlopen(req) as r:  # ruff: ignore[suspicious-url-open-usage] - our own 127.0.0.1
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    return send
