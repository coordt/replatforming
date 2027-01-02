"""`rp-schema extract`: the deterministic half of the extraction agent (docs/flow-shared-context.md, ADR 0020).

Each evidence path pattern with a fixed format owns one slice of one output file:

- `evidence/capability-<id>.md` owns the `current_state` capabilities entries with that capability id.
- `evidence/tasks/<task_id>/<env>.yaml` owns `task_results/<task_id>.yaml` `environments[<env>]`,
  or `evidence/tasks/<task_id>/<repo>.yaml` owns `repositories[<repo>]` for a repository-scoped task.
- `evidence/readiness/<check_id>[/<env>][/<repo>].yaml` holds one readiness finding.

`meta.sources` (evidence path to sha256) in the outputs is the ledger. Everything is built and validated in memory
and written only if every file passes. Never commits.

`readiness.yaml` is rebuilt whole on every run, because its results also depend on the target environments,
the migrating repositories, the investigation reports and the task results (docs/data-readiness.md).
"""

import copy
import hashlib
import re
from itertools import product
from pathlib import Path
from typing import TYPE_CHECKING, Any, get_args

import yaml
from pydantic import TypeAdapter, ValidationError

from .migrate import dataio
from .migrate.runner import MigrationError, file_version, versioned_files
from .models import SCHEMA_VERSION, TASK_RESULTS
from .models.catalogs import ReadinessCatalog, TaskCatalog
from .models.current_state import Capability
from .models.decisions import NotCovered
from .models.readiness import Readiness, ReadinessFinding
from .planner import FINDINGS, PlanError, _scope_dims, in_first_of_several, load_model, read_yaml

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .models.base import Model
    from .models.catalogs import ReadinessCheck

type YamlValue = str | int | float | bool | list[YamlValue] | dict[str, YamlValue] | None

CAPABILITY = re.compile(r"evidence/capability-([a-z0-9-]+)\.md")
TASK = re.compile(r"evidence/tasks/([^/]+)/([^/]+)\.yaml")
YAML_BLOCK = re.compile(r"```ya?ml\n(.*?)```", re.DOTALL)
SECTION = re.compile(r"^## +(.+?) *$", re.MULTILINE)
SKILL_HINT = "it is not a deterministic evidence path; the extraction skill handles it"


class ExtractError(Exception):
    """One or more problems; nothing was written."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _matches(rel: str) -> bool:
    return bool(CAPABILITY.fullmatch(rel) or TASK.fullmatch(rel))


def _disk(tla: Path) -> dict[str, str]:
    """Deterministic evidence files on disk: relative path to sha256."""
    found = [*tla.glob("evidence/capability-*.md"), *tla.glob("evidence/tasks/*/*.yaml")]
    rels = {p.relative_to(tla).as_posix() for p in found if p.is_file()}
    return {rel: _sha(tla / rel) for rel in sorted(rels) if _matches(rel)}


def _sources(doc: Any) -> dict[str, str]:
    meta = doc.get("meta") if isinstance(doc, dict) else None
    sources = meta.get("sources") if isinstance(meta, dict) else None
    return sources if isinstance(sources, dict) else {}


def _yaml(rel: str, text: str) -> YamlValue:
    try:
        return yaml.safe_load(text)
    # PyYAML also raises these bare, for a scalar that does not fit its tag or an impossible date.
    except (yaml.YAMLError, ValueError, KeyError, IndexError, AttributeError) as e:
        raise ExtractError([f"{rel}: not valid YAML: {e}"]) from e


def _capability_report(rel: str, text: str, catalog: list[str]) -> tuple[str, dict[str, dict | None]]:
    """The capability id and the `present` + `active` entries of the report's trailing YAML block."""
    blocks = YAML_BLOCK.findall(text)
    if not blocks:
        raise ExtractError([f"{rel}: no trailing YAML block"])
    block = _yaml(rel, blocks[-1])
    if not isinstance(block, dict):
        raise ExtractError([f"{rel}: the YAML block is not a mapping"])
    cap = str(block.get("capability"))
    expected = rel.removeprefix("evidence/capability-").removesuffix(".md")
    if cap not in catalog:
        raise ExtractError([f"{rel}: capability {cap!r} is not in the capability catalog"])
    if cap != expected.replace("-", "_"):
        raise ExtractError(
            [f"{rel}: capability {cap!r} does not match the file name; expected capability-{cap.replace('_', '-')}.md"]
        )
    repos = block.get("repositories")
    if not isinstance(repos, dict):
        raise ExtractError([f"{rel}: `repositories` is not a mapping"])
    problems: list[str] = []
    entries: dict[str, dict | None] = {}
    for name, entry in repos.items():
        try:
            entries[name] = _entry(rel, cap, name, entry)
        except ExtractError as e:
            problems.extend(e.problems)
    if problems:
        raise ExtractError(problems)
    return cap, entries


def _behaviors(rel: str, name: str, entry: dict) -> list[dict]:
    """An edge routing entry's `behaviors`: what the gateway does that its replacements may not (#269)."""
    found = entry.get("behaviors")
    if found is None:
        return []
    try:
        return [b.model_dump(mode="json") for b in TypeAdapter(list[NotCovered]).validate_python(found)]
    except ValidationError as e:
        raise ExtractError([f"{rel}: {name}: behaviors: {e.errors()[0]['loc']} {e.errors()[0]['msg']}"]) from e


def behaviors(rel: str, text: str) -> list[dict]:
    """Every behavior an edge routing report lists for its `present` + `active` repositories, each once."""
    blocks = YAML_BLOCK.findall(text)
    block = _yaml(rel, blocks[-1]) if blocks else None
    repos = block.get("repositories") if isinstance(block, dict) else None
    out: list[dict] = []
    for name, entry in repos.items() if isinstance(repos, dict) else []:
        if isinstance(entry, dict) and entry.get("applicability") == "present" and entry.get("activation") == "active":
            out += [b for b in _behaviors(rel, name, entry) if b not in out]
    return out


def _entry(rel: str, cap: str, name: str, entry: Any) -> dict | None:
    """The `current_state` capabilities entry for a `present` + `active` repository entry, else None."""
    if not isinstance(entry, dict):
        raise ExtractError([f"{rel}: repositories.{name} is not a mapping"])
    if entry.get("applicability") != "present" or entry.get("activation") != "active":
        return None
    if cap == "edge_routing":
        _behaviors(rel, name, entry)  # not copied to current_state; rejected here if malformed
    consumers = entry.get("consumers")
    if isinstance(consumers, list):
        consumers = [{"file": c["file"]} if isinstance(c, dict) and "file" in c else c for c in consumers]
    try:
        return Capability.model_validate(
            {"capability": cap, "mechanisms": entry.get("mechanisms"), "consumers": consumers}
        ).model_dump(mode="json", exclude_none=True)
    except ValidationError as e:
        raise ExtractError([f"{rel}: {name}: {e.errors()[0]['loc']} {e.errors()[0]['msg']}"]) from e


def _apply_capability(state: dict, rel: str, cap: str, entries: dict[str, dict | None], catalog: list[str]) -> None:
    repos = state.get("repositories")
    repos = repos if isinstance(repos, dict) else {}
    missing = [n for n in entries if n not in repos]
    if missing:
        raise ExtractError(
            [f"{rel}: {n} is not in current_state repositories; run inventory extraction first" for n in missing]
        )
    order = {c: i for i, c in enumerate(catalog)}
    for name, repo in repos.items():
        if not isinstance(repo, dict):
            continue  # the model check rejects it if it matters
        existing = repo.get("capabilities")
        existing = existing if isinstance(existing, list) else []
        kept = [c for c in existing if not (isinstance(c, dict) and c.get("capability") == cap)]
        new = [*kept, *([entries[name]] if entries.get(name) else [])]
        if len(new) == len(existing) and not entries.get(name):
            continue  # nothing of this slice was there and nothing is added
        new.sort(key=lambda c: order.get(c.get("capability") if isinstance(c, dict) else None, len(order)))
        if new:
            repo["capabilities"] = new
        else:
            repo.pop("capabilities", None)


def _keyed_by(task_id: str) -> str:
    """The field of `task_id`'s results file that holds its entries."""
    return "repositories" if "repositories" in TASK_RESULTS[task_id].model_fields else "environments"


def _apply_task(doc: dict, rel: str, task_id: str, key: str, text: str | None) -> None:
    field = _keyed_by(task_id)
    entries = doc.setdefault(field, {})
    if text is None:
        entries.pop(key, None)
        return
    model = get_args(TASK_RESULTS[task_id].model_fields[field].annotation)[1]
    raw = _yaml(rel, text)
    try:
        entries[key] = model.model_validate(raw).model_dump(mode="json", exclude_none=True)
    except ValidationError as e:
        raise ExtractError([f"{rel}: not a {task_id} result: {e.errors()[0]['loc']} {e.errors()[0]['msg']}"]) from e


def _targets(
    tla: Path,
    files: Sequence[str],
    everything: bool,
    disk: dict[str, str],
    recorded: dict[str, set[str]],
    readiness_sources: dict[str, str],
) -> tuple[list[str], list[str]]:
    """Split the work into (files to extract, files deleted from disk), as relative paths."""
    if files:
        rels, problems = [], []
        for f in dict.fromkeys(files):
            path = Path(f) if Path(f).is_absolute() else tla / f
            if not path.exists() and not Path(f).is_absolute() and (Path.cwd() / f).exists():
                path = Path.cwd() / f
            try:
                rel = path.resolve().relative_to(tla.resolve()).as_posix()
            except ValueError:
                problems.append(f"{f}: not under {tla}")
                continue
            if not (_matches(rel) or rel.startswith(FINDINGS)):
                problems.append(f"{rel}: {SKILL_HINT}")
            elif not (rel in recorded or rel in readiness_sources or (tla / rel).is_file()):
                problems.append(f"{rel}: not found")
            else:
                rels.append(rel)
        if problems:
            raise ExtractError(problems)
        rels = [r for r in rels if _matches(r)]  # findings need no targeting: every run rebuilds readiness.yaml
        return [r for r in rels if r in disk], [r for r in rels if r not in disk]
    deleted = sorted(r for r in recorded if r not in disk)
    if everything:
        return list(disk), deleted
    return [r for r, h in disk.items() if recorded.get(r) != {h}], deleted


def _load(tla: Path) -> tuple[dict[Path, Any], dict[Path, type[Model]]]:
    """Every versioned file of the TLA, refusing any whose schema version is not the current one."""
    docs: dict[Path, Any] = {}
    models: dict[Path, type[Model]] = {}
    problems: list[str] = []
    for path, _, model in versioned_files(tla):
        name = path.relative_to(tla)
        try:
            doc = dataio.read(path)
            v = file_version(doc)
        except MigrationError as e:
            problems.append(f"{name}: {e}")
            continue
        if v < SCHEMA_VERSION:
            problems.append(f"{name}: version {v} is older than {SCHEMA_VERSION}; run `rp-schema migrate` first")
        elif v > SCHEMA_VERSION:
            problems.append(f"{name}: schema version {v} is newer than {SCHEMA_VERSION}")
        docs[path], models[path] = doc, model
    if problems:
        raise ExtractError(problems)
    return docs, models


def _recorded(docs: dict[Path, Any]) -> dict[str, set[str]]:
    """The ledger: each deterministic evidence path recorded in any output, with every hash recorded for it."""
    recorded: dict[str, set[str]] = {}
    for doc in docs.values():
        for rel, h in _sources(doc).items():
            if isinstance(rel, str) and isinstance(h, str) and _matches(rel):
                recorded.setdefault(rel, set()).add(h)
    return recorded


def _catalog(catalog_file: Path) -> list[str]:
    try:
        caps = yaml.safe_load(catalog_file.read_text(encoding="utf-8"))["capabilities"]
    except (OSError, yaml.YAMLError, KeyError, TypeError) as e:
        raise ExtractError([f"cannot read the capability catalog {catalog_file}: {e}"]) from e
    if not isinstance(caps, dict):
        raise ExtractError([f"the capability catalog {catalog_file}: `capabilities` is not a mapping"])
    return list(caps)


class _Run:
    """The outputs being built in memory: `out` starts as a copy of what is on disk."""

    def __init__(self, tla: Path, docs: dict[Path, Any], models: dict[Path, type[Model]], catalog: list[str]) -> None:
        self.tla, self.models, self.catalog = tla, models, catalog
        self.out = copy.deepcopy(docs)
        self.state = tla / "current_state.yaml"

    def owner(self, rel: str) -> Path:
        """The output file that records `rel` in its `meta.sources`."""
        m = TASK.fullmatch(rel)
        return self.tla / "task_results" / f"{m.group(1)}.yaml" if m else self.state

    def record(self, rel: str, digest: str | None) -> None:
        """Record `rel` only in its owner, and drop it everywhere else (all outputs when deleted)."""
        for doc in self.out.values():
            _sources(doc).pop(rel, None)
        if digest:
            meta = self.out[self.owner(rel)]["meta"]
            meta["sources"] = {**_sources(self.out[self.owner(rel)]), rel: digest}
        for doc in self.out.values():
            meta = doc["meta"]
            if not _sources(doc):
                meta.pop("sources", None)
            else:
                meta["sources"] = dict(sorted(meta["sources"].items()))

    def apply(self, rel: str, text: str | None) -> bool:
        """Rebuild the slice `rel` owns from its content, or remove it when `text` is None.

        False when `rel` is left pending: a capability report while `current_state.yaml` isn't built yet.
        """
        if cap_match := CAPABILITY.fullmatch(rel):
            cap, entries = cap_match.group(1).replace("-", "_"), {}
            if text is not None:
                cap, entries = _capability_report(rel, text, self.catalog)
            if self.state not in self.out:
                return False
            _apply_capability(self.out[self.state], rel, cap, entries, self.catalog)
            return True
        self._apply_task(rel, text)
        return True

    def _apply_task(self, rel: str, text: str | None) -> None:
        task_match = TASK.fullmatch(rel)
        assert task_match, rel  # callers pass matching paths
        task_id, key = task_match.groups()
        if task_id not in TASK_RESULTS:
            if text is not None:
                raise ExtractError([f"{rel}: no task result model for task id {task_id!r}"])
            return
        path = self.tla / "task_results" / f"{task_id}.yaml"
        if path not in self.out:
            if text is None:
                return  # nothing was extracted, so there is nothing to remove
            self.out[path] = {"meta": {"schema_version": SCHEMA_VERSION}, _keyed_by(task_id): {}}
            self.models[path] = TASK_RESULTS[task_id]
        _apply_task(self.out[path], rel, task_id, key, text)


def _finding(rel: str, path: Path, by_id: dict[str, ReadinessCheck]) -> tuple[tuple[str, ...], dict]:
    """The finding's key (check id, then environment and repository as its scope has them) and its check result."""
    if path.suffix != ".yaml":
        raise ExtractError([f"{rel}: a readiness finding's name must end in .yaml"])
    cid, *dims = rel.removeprefix(FINDINGS).removesuffix(".yaml").split("/")
    check = by_id.get(cid)
    if check is None:
        raise ExtractError([f"{rel}: no readiness check {cid!r} in the catalog"])
    if len(dims) != sum(_scope_dims(check.scope)):
        raise ExtractError([f"{rel}: the path does not fit {cid}'s scope {check.scope}"])
    try:
        found = ReadinessFinding.model_validate(_yaml(rel, path.read_text(encoding="utf-8")))
    except (OSError, UnicodeDecodeError) as e:
        raise ExtractError([f"{rel}: cannot read: {type(e).__name__}"]) from e
    except ValidationError as e:
        raise ExtractError([f"{rel}: not a readiness finding: {e.errors()[0]['loc']} {e.errors()[0]['msg']}"]) from e
    if check.discovery.performer == "extraction" and found.status == "done":
        raise ExtractError([f"{rel}: {cid} is derived by extraction, so its finding can't be `done`"])
    result = found.model_dump(mode="json", exclude_none=True, exclude={"source", "observed_at", "basis"})
    return (cid, *dims), result


def _findings(tla: Path, checks: list[ReadinessCheck]) -> tuple[dict[tuple[str, ...], dict], dict[str, str]]:
    """Every readiness finding by key, and the sources: finding path to sha256."""
    by_id = {c.id: c for c in checks}
    results: dict[tuple[str, ...], dict] = {}
    sources: dict[str, str] = {}
    problems: list[str] = []
    for path in sorted(p for p in (tla / FINDINGS).rglob("*") if p.suffix in {".yaml", ".yml"} and p.is_file()):
        rel = path.relative_to(tla).as_posix()
        try:
            key, result = _finding(rel, path, by_id)
        except ExtractError as e:
            problems.extend(e.problems)
            continue
        results[key] = result
        sources[rel] = _sha(path)
    if problems:
        raise ExtractError(problems)
    return results, sources


def _covered(tla: Path, skill: str, catalog: list[str]) -> set[str]:
    """The repositories the investigation's evidence file has an entry for; none when it is absent or malformed."""
    rel = f"evidence/{Path(skill).stem}.md"
    try:
        text = (tla / rel).read_text(encoding="utf-8")
        if CAPABILITY.fullmatch(rel):
            return set(_capability_report(rel, text, catalog)[1])
    except OSError, UnicodeDecodeError, ExtractError:
        return set()
    return {h.strip("`") for h in SECTION.findall(text)}


def _mapping(doc: Any, field: str) -> dict:
    value = doc.get(field) if isinstance(doc, dict) else None
    return value if isinstance(value, dict) else {}


def _derived(run: _Run, check: ReadinessCheck, tasks: TaskCatalog, env: str | None) -> bool | None:
    """Whether a `performer: extraction` check is done, or None when the data can't say."""
    if check.task in TASK_RESULTS:
        results = run.out.get(run.tla / "task_results" / f"{check.task}.yaml")
        return env in _mapping(results, "environments")
    repos = _mapping(run.out.get(run.tla / "tla_info.yaml"), "application_repos")
    task = tasks.tasks.get(check.task)
    if not repos or task is None or not task.executor.skill:
        return None
    return repos.keys() <= _covered(run.tla, task.executor.skill, run.catalog)


def _rebuild_readiness(run: _Run, reference: Path) -> None:
    """Build `readiness.yaml` from the findings and the derived checks, for the scopes the target state has."""
    try:
        checks = load_model(ReadinessCatalog, reference / "readiness-checks.yaml", "readiness-checks.yaml").checks
        tasks = load_model(TaskCatalog, reference / "tasks.yaml", "tasks.yaml")
        # Not in run.out: the target-state agent recomputes it, so migrations and extraction leave it alone.
        state = run.tla / "target_state.yaml"
        target = read_yaml(state, "target_state.yaml") if state.exists() else {}
    except PlanError as e:
        raise ExtractError([str(e)]) from e
    findings, sources = _findings(run.tla, checks)
    envs = target.get("environments")
    envs = [e for e in envs if isinstance(e, str)] if isinstance(envs, list) else []
    repos = [
        name
        for name, repo in _mapping(target, "application_repos").items()
        if isinstance(repo, dict) and repo.get("will_migrate") is True
    ]
    results: dict[str, Any] = {}
    for check in checks:
        has_env, has_repo = _scope_dims(check.scope)
        for dims in product(*([envs] if has_env else []), *([repos] if has_repo else [])):
            first = in_first_of_several(dims[0] if has_env else None, envs)
            status = (first and check.first_environment) or check.missing_finding
            default = {"status": status} if status else None
            result = findings.get((check.id, *dims), default)
            if check.discovery.performer == "extraction":
                done = _derived(run, check, tasks, dims[0] if has_env else None)
                if done:
                    result = {"status": "done"}
                elif done is False:
                    result = result or {"status": "not_started"}
            if result is None:
                continue  # no result: the planner and the gate treat it as unknown
            *parents, last = check.id, *dims
            at = results
            for k in parents:
                at = at.setdefault(k, {})
            at[last] = result
    path = run.tla / "readiness.yaml"
    if path not in run.out and not results and not sources:
        return
    meta: dict[str, Any] = {"schema_version": SCHEMA_VERSION}
    run.out[path] = {"meta": meta | ({"sources": sources} if sources else {}), "checks": results}
    run.models[path] = Readiness


def _parse_evidence(tla: Path, rel: str, catalog: list[str]) -> None:
    """Parse one capability report or task result as `extract` does, keeping nothing."""
    text = (tla / rel).read_text(encoding="utf-8")
    if CAPABILITY.fullmatch(rel):
        _capability_report(rel, text, catalog)
        return
    match = TASK.fullmatch(rel)
    assert match, rel  # `_disk` yields only matching paths
    task_id, key = match.groups()
    if task_id not in TASK_RESULTS:
        raise ExtractError([f"{rel}: no task result model for task id {task_id!r}"])
    doc: dict = {"meta": {"schema_version": SCHEMA_VERSION}}
    _apply_task(doc, rel, task_id, key, text)
    TASK_RESULTS[task_id].model_validate(doc)  # the environment or repository name in the path


def malformed_evidence(tla: Path, reference: Path) -> list[str]:
    """What is wrong within each deterministic evidence file alone, parsed as `extract` parses it (#259).

    Nothing is compared with another file of the TLA, so a TLA still in progress has no problems.
    """
    problems: list[str] = []
    try:
        catalog = _catalog(reference / "capabilities.yaml")
        checks = load_model(ReadinessCatalog, reference / "readiness-checks.yaml", "readiness-checks.yaml").checks
    except ExtractError as e:
        return e.problems
    except PlanError as e:
        return [str(e)]
    for rel in _disk(tla):
        try:
            _parse_evidence(tla, rel, catalog)
        except ExtractError as e:
            problems.extend(e.problems)
        except ValidationError as e:
            problems.append(f"{rel}: {e.errors()[0]['loc']} {e.errors()[0]['msg']}")
        except (OSError, UnicodeDecodeError) as e:
            problems.append(f"{rel}: cannot read: {type(e).__name__}")
    try:
        _findings(tla, checks)
    except ExtractError as e:
        problems.extend(e.problems)
    return problems


def _evidence_text(tla: Path, rel: str) -> str:
    try:
        return (tla / rel).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise ExtractError([f"{rel}: cannot read: {type(e).__name__}"]) from e


def extract(tla: Path, catalog_file: Path, files: Sequence[str] = (), *, everything: bool = False) -> list[Path]:
    """Extract into `tla` (a `data/<tla>` directory). Returns the files written; raises ExtractError."""
    docs, models = _load(tla)
    disk = _disk(tla)
    readiness_sources = _sources(docs.get(tla / "readiness.yaml"))
    todo, gone = _targets(tla, files, everything, disk, _recorded(docs), readiness_sources)
    run = _Run(tla, docs, models, _catalog(catalog_file))

    problems: list[str] = []
    for rel in [*todo, *gone]:
        try:
            applied = run.apply(rel, _evidence_text(tla, rel) if rel in disk else None)
        except ExtractError as e:
            problems.extend(e.problems)
        else:
            if applied:
                run.record(rel, disk.get(rel))
    try:
        _rebuild_readiness(run, catalog_file.parent)
    except ExtractError as e:
        problems.extend(e.problems)

    changed = [p for p, doc in run.out.items() if docs.get(p) != doc]
    for path in changed:
        try:
            run.models[path].model_validate(run.out[path])
        except ValidationError as e:
            problems.append(f"{path.relative_to(tla)}: {e.errors()[0]['loc']} {e.errors()[0]['msg']}")
    if problems:
        raise ExtractError(problems)
    for path in changed:
        path.parent.mkdir(parents=True, exist_ok=True)
        dataio.write(path, run.out[path])
    return changed
