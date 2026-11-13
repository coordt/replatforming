"""`uv run migrate run|check` (ADR 0010)."""

import argparse
import sys
from pathlib import Path

from ..models import SCHEMA_VERSION
from .check import base_from_git, check
from .runner import MigrationError, migrate_dataset


def _run(args) -> int:
    root = Path(args.root)
    data = root / "data"
    names = args.dataset or (sorted(p.name for p in data.iterdir() if p.is_dir()) if data.is_dir() else [])
    failed = 0
    for name in names:
        try:
            written = migrate_dataset(data / name, root / "migrations", SCHEMA_VERSION)
            print(f"{name}: {len(written)} file(s) migrated")
        except MigrationError as e:
            print(f"{name}: FAILED, left unchanged: {e}", file=sys.stderr)
            failed = 1
    return failed


def _check(args) -> int:
    try:
        base = base_from_git(Path(args.root), args.base)
        problems = check(Path(args.root), base=base)
    except MigrationError as e:
        problems = [str(e)]
    for p in problems:
        print(p, file=sys.stderr)
    return 1 if problems else 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="migrate")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="migrate datasets to SCHEMA_VERSION")
    r.add_argument("--dataset", action="append", help="dataset (TLA) name; repeatable; default all")
    r.add_argument("--root", default=".", help="repo root holding data/ and migrations/")
    r.set_defaults(fn=_run)
    c = sub.add_parser("check", help="CI: drift, breaking change without bump, bump without hop, data")
    c.add_argument("--base", default="origin/main", help="git ref whose export is the baseline")
    c.add_argument("--root", default=".", help="repo root")
    c.set_defaults(fn=_check)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
