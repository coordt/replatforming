"""Rebuild ZZT's files with the real rp-schema code and compare them with docs/walkthrough/zzt/. See README.md."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
WALK = HERE.parents[1] / "docs/walkthrough/zzt"
STAGES = ["1-intake", "2-discovery", "3-decisions", "4-planning", "5-transformation"]
# Written by hand, so no build makes them. The committed copy is the only one.
HAND_WRITTEN = {
    "3-decisions": [
        "evidence/data-storage-profile.md",
        "evidence/decision-answers.md",
        "evidence/network-addresses.md",
    ],
    "5-transformation": [
        "evidence/config_management/apm9999999-zzt-facade-api.md",
        "evidence/data-store-assessment.md",
        "evidence/data_store_schema/apm9999999-zzt-api.md",
        "evidence/data_store_schema/apm9999999-zzt-facade-api.md",
        "evidence/database_engine_change/apm9999999-zzt-api.md",
        "evidence/database_engine_change/apm9999999-zzt-facade-api.md",
        "evidence/ldap_to_graph/apm9999999-zzt-api.md",
        "stopped-run/config_management-zzt-facade-api.md",
    ],
}


def script(name: str, *args: Path) -> subprocess.CompletedProcess[str]:
    """Run one of the scripts beside this one and return its result."""
    return subprocess.run([sys.executable, "-B", HERE / name, *args], capture_output=True, text=True, check=False)


def files(folder: Path) -> dict[str, bytes]:
    """Every file under `folder`: relative path to contents."""
    return {str(p.relative_to(folder)): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


def stage_files(stage: str, built: Path, earlier: list[dict[str, bytes]]) -> dict[str, bytes]:
    """What `stage` added or changed. `earlier` holds the files of the stages before it, newest first."""
    out = files(built / "zzt")
    if stage != "4-planning":  # only the planning page shows a ticket spec
        out = {rel: data for rel, data in out.items() if not rel.startswith("tickets/")}
    if stage == "5-transformation":
        out |= {f"stopped-run/{rel}": data for rel, data in files(built / "stopped-run").items()}
    out |= {rel: (WALK / stage / rel).read_bytes() for rel in HAND_WRITTEN.get(stage, [])}
    return {rel: data for rel, data in out.items() if next((e[rel] for e in earlier if rel in e), None) != data}


def differences(stage: str, new: dict[str, bytes]) -> list[str]:
    """One line per file that isn't the same in the build and in the committed stage."""
    old = files(WALK / stage)
    lines = []
    for rel in sorted(old.keys() | new.keys()):
        if old.get(rel) != new.get(rel):
            what = "not built" if rel not in new else "not committed" if rel not in old else "differs"
            lines.append(f"{stage}/{rel}: {what}")
    return lines


def write(stage: str, new: dict[str, bytes]) -> None:
    """Replace the committed files of `stage` with the build."""
    shutil.rmtree(WALK / stage)
    for rel, data in new.items():
        path = WALK / stage / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def main() -> int:
    """Build every stage, compare or write it, then check the pages. Returns the exit code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="replace the committed files with the build")
    parser.add_argument("--repos", type=Path, help="folder with the ZZT repositories: rebuild current_state.yaml too")
    parser.add_argument("--keep", type=Path, help="copy the builds to this new folder, to look at or to diff")
    args = parser.parse_args()
    if args.repos:
        os.environ["ZZT_REPOS"] = str(args.repos.resolve(strict=True))
    failed = False
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor() as pool:
        root = Path(tmp)
        names = [f"build_{s.split('-')[1]}.py" for s in STAGES]
        for name, r in zip(names, pool.map(lambda s, n: script(n, root / s / "zzt"), STAGES, names), strict=True):
            if r.returncode:
                print(f"{name} failed:\n{r.stdout[-2000:]}{r.stderr[-4000:]}")
                failed = True
        if args.keep:
            shutil.copytree(root, args.keep)
        if failed:
            return 1
        built: list[dict[str, bytes]] = []
        for stage in STAGES:
            built.insert(0, stage_files(stage, root / stage, built))
    for stage, new in zip(STAGES, reversed(built), strict=True):
        changed = differences(stage, new)
        print(*changed or [f"{stage}: same, {len(new)} files"], sep="\n")
        if args.write:
            write(stage, new)
        failed |= bool(changed) and not args.write
    for check in sorted(HERE.glob("verify_*.py")):
        if (r := script(check.name)).returncode:
            print(f"{check.name} failed:\n{r.stderr[-2000:]}")
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
