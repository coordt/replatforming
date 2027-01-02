"""Per-file hop runner. Hops never import the models; only validation does."""

import importlib.util
from typing import TYPE_CHECKING, Any

from pydantic import ValidationError

from .. import models
from . import dataio

if TYPE_CHECKING:
    from collections.abc import Callable, Generator
    from pathlib import Path

    from ..models.base import Model


# versioned file -> (file_type passed to hops, model)
SINGLES = {
    "tla_info.yaml": ("tla_info", models.TlaInfo),
    "current_state.yaml": ("current_state", models.CurrentState),
    "readiness.yaml": ("readiness", models.Readiness),
    "plan.yaml": ("plan", models.PlanFile),
}
DECISIONS = ("decisions", models.DecisionFile)


class MigrationError(Exception):
    """Raised when a migration fails."""

    pass


def versioned_files(dataset: Path) -> Generator[tuple[Path, str, type[Model]], None, None]:
    """Yield (path, file_type, model) for every versioned file present in a dataset."""
    for name, (file_type, model) in SINGLES.items():
        if (dataset / name).is_file():
            yield dataset / name, file_type, model
    for path in sorted((dataset / "decisions").glob("*.json")):
        yield path, *DECISIONS
    for task_id, model in models.TASK_RESULTS.items():
        if (path := dataset / "task_results" / f"{task_id}.yaml").is_file():
            yield path, "task_results", model


def file_version(doc: dict) -> int:
    """The stamped version, or MigrationError if absent / not an unquoted integer."""
    meta = doc.get("meta") if isinstance(doc, dict) else None
    v = meta.get("schema_version") if isinstance(meta, dict) else None
    if not isinstance(v, int) or isinstance(v, bool):
        raise MigrationError(f"meta.schema_version is not an integer: {v!r}")
    return v


def load_hop(migrations: Path, n: int) -> Callable[..., Any]:
    """
    Loads a single migration hop module and resolves its migration entry point.

    The hop is expected to be represented by a filesystem module following the
    migration naming convention. Dynamic import machinery is used so the hop can be
    loaded independently of package membership.

    Args:
        migrations: Directory containing migration hop modules.
        n: Source migration version number used to locate the next hop.

    Returns:
        Migration callable exported by the loaded hop module.

    Raises:
        MigrationError: The hop file is missing or cannot be prepared for loading.
    """
    path = migrations / f"v{n}_to_v{n + 1}.py"
    if not path.is_file():
        raise MigrationError(f"missing hop {path.name}")

    spec = importlib.util.spec_from_file_location(f"_hop_v{n}_to_v{n + 1}", path)
    if spec is None or spec.loader is None:
        raise MigrationError(f"cannot load hop {path.name}")

    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    return mod.migrate


def migrate_dataset(dataset: Path, migrations: Path, target: int) -> list[Path]:
    """Hop, stamp and validate each file; write all only if all pass. Returns files written."""
    if not dataset.is_dir():
        raise MigrationError(f"{dataset} is not a directory")
    pending = []
    for path, file_type, model in versioned_files(dataset):
        doc = dataio.read(path)
        v = file_version(doc)
        if v > target:
            raise MigrationError(f"version {v} is newer than {target}")
        if v == target:
            continue

        for n in range(v, target):
            doc = load_hop(migrations, n)(file_type, doc)

        doc["meta"]["schema_version"] = target

        try:
            model.model_validate(doc)
        except ValidationError as e:
            raise MigrationError(f"{path}: {e}") from e
        pending.append((path, doc))

    for path, doc in pending:
        dataio.write(path, doc)

    return [p for p, _ in pending]
