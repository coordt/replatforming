"""Fixtures shared by the schedule chart's tests."""

import shutil
import threading
from pathlib import Path

import pytest

from rp_schema.schedule_page import make_server


@pytest.fixture
def root(tmp_path):
    """A repo root holding a copy of the real catalogs."""
    shutil.copytree(Path(__file__).parents[3] / "reference", tmp_path / "reference")
    return tmp_path


@pytest.fixture
def page_url(root):
    """The URL of the schedule page running over `root`."""
    httpd = make_server(root, 0)
    assert httpd.server_address[0] == "127.0.0.1"
    threading.Thread(target=lambda: httpd.serve_forever(poll_interval=0.01), daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()
    httpd.server_close()
