"""Run from the repo root, `pytest` collects only the tests of the project whose environment it runs in."""

from importlib.util import find_spec
from pathlib import Path

PACKAGES = {"rp-schema": "rp_schema", "java-renew": "java_renew"}


def pytest_ignore_collect(collection_path: Path) -> bool | None:
    """Skip `tools/<project>` when its package is not installed here; defer to pytest's defaults otherwise."""
    path = f"{collection_path.as_posix()}/"
    if any(
        f"/tools/{project}/" in path and not find_spec(package)
        for project, package in PACKAGES.items()
    ):
        return True
    return None
