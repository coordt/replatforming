"""`rp-schema docs`: generated field regions in `docs/*.md` (docs/specs/reference-docs-spec.md)."""

import re
import types
from enum import Enum
from typing import TYPE_CHECKING, Annotated, Any, Literal, Union, get_args, get_origin

from pydantic import BaseModel

from .docs_catalog import catalog_problems, hide_catalog_markers
from .docs_examples import example_problems

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from pathlib import Path

OPEN_RE = re.compile(r"^<!--\s*rp-schema:fields\s+(\w+)\s*-->\s*$")
CLOSE_RE = re.compile(r"^<!--\s*/rp-schema\s*-->\s*$")

# Shared plumbing with no region of its own.
SKIP = frozenset({"Meta", "TargetMeta"})

# Classes whose pages are not moved to generated regions yet; #138 empties this.
PENDING = frozenset(
    [
        "AppConfigKey",
        "ApplicationRepo",
        "Authorization",
        "AuthzAction",
        "AuthzResource",
        "Autoscaling",
        "AzureNetwork",
        "AzureSubnet",
        "Binding",
        "CallingIdentity",
        "Capability",
        "CkpClusterNetwork",
        "ConfigBehavior",
        "ConfigItem",
        "ConfigSource",
        "Consumer",
        "Container",
        "ContractSetting",
        "CurrentState",
        "DataCoupling",
        "DataStore",
        "DecisionFile",
        "DecisionItem",
        "DependencyLifecycle",
        "DeployedAzureNetwork",
        "DeployedAzureSubnet",
        "DeployedNetwork",
        "DeployedSubnet",
        "DeploymentApp",
        "Description",
        "Destination",
        "DockerSpec",
        "Edge",
        "EntraOnboarding",
        "EntraOnboardingEnvironment",
        "EnvironmentToken",
        "ExternalUserIdentity",
        "FileConsumer",
        "Flow",
        "HealthCheck",
        "HealthNotification",
        "HelmValue",
        "Hosting",
        "IdentityCrosswalk",
        "InfraConfiguration",
        "Infrastructure",
        "InfrastructureDeployed",
        "InfrastructureDeployedEnvironment",
        "Ingress",
        "Integration",
        "KeyVaultSecret",
        "LdapLookup",
        "Metadata",
        "Node",
        "NodeKey",
        "OnPremNetwork",
        "OtherDbUse",
        "Outcomes",
        "PlanFile",
        "Probe",
        "Probes",
        "Process",
        "RaisedBy",
        "RegionProfile",
        "Repository",
        "RetiredConfig",
        "Route",
        "RuntimeBehavior",
        "RuntimeProfile",
        "Sidecar",
        "TargetCapability",
        "TargetDeployment",
        "TargetRuntimeProfile",
        "TargetState",
        "TlaInfo",
        "TokenContract",
        "UrlMapping",
        "VulnerabilityCounts",
        "Workload",
        "WorkloadIdentity",
    ]
)


def _parts(tp: Any) -> tuple[list[type[BaseModel]], list[Any], bool]:
    """The models, Literal values and `unknown` sentinel found in a field type, through unions, lists and dicts."""
    models: list[type[BaseModel]] = []
    values: list[Any] = []
    unknown = False

    def visit(t: Any) -> None:
        nonlocal unknown
        if get_origin(t) is Annotated:
            t = get_args(t)[0]
        if get_origin(t) is Literal:
            values.extend(get_args(t))
        elif isinstance(t, type) and issubclass(t, BaseModel):
            if t not in models:
                models.append(t)
        elif isinstance(t, type) and issubclass(t, Enum) and len(t) == 1:
            unknown = unknown or t.__name__ == "Unknown"
        elif get_origin(t) in (Union, types.UnionType) or get_origin(t) in (list, dict, set, tuple):
            for a in get_args(t):
                visit(a)

    visit(tp)
    return models, values, unknown


def reachable(roots: Iterable[type[BaseModel]]) -> list[type[BaseModel]]:
    """Every model class reachable from `roots`, in discovery order."""
    found: list[type[BaseModel]] = []
    todo = list(roots)
    while todo:
        cls = todo.pop(0)
        if cls in found:
            continue
        found.append(cls)
        for f in cls.model_fields.values():
            todo.extend(_parts(f.annotation)[0])
    return found


def render_fields(cls: type[BaseModel], pages: dict[str, str]) -> str:
    """The body of `cls`'s region. `pages` maps a class name to the page holding its region."""
    # The page's linter wants semantic line breaks, which a generated bullet can't satisfy; it is switched off here.
    lines = ["<!-- rumdl-disable MD013 -->", f'<a id="{cls.__name__.lower()}"></a>', ""]
    for name, f in cls.model_fields.items():
        models, values, unknown = _parts(f.annotation)
        text = (f.description or "").strip()
        if text and not text.endswith("."):
            text += "."
        facts = []
        if values:
            facts.append("One of " + ", ".join(f"`{v}`" for v in values) + ".")
        if unknown:
            facts.append("May be `unknown`.")
        if "optional" in f.metadata:
            facts.append("Optional.")
        if models:
            links = [
                f"[`{m.__name__}`]({pages[m.__name__]}#{m.__name__.lower()})"
                if m.__name__ in pages
                else f"`{m.__name__}`"
                for m in models
            ]
            facts.append("See " + ", ".join(links) + ".")
        lines.append(f"- **{name}:** " + " ".join([text, *facts]).strip())
    return "\n".join([*lines, "<!-- rumdl-enable MD013 -->"]) + "\n"


def _regions(text: str, where: str, known: set[str]) -> tuple[list[tuple[int, int, str]], list[str]]:
    """(open line, close line, class) per well-formed region, and the marker problems."""
    out: list[tuple[int, int, str]] = []
    problems: list[str] = []
    opened: tuple[int, str] | None = None
    for i, line in enumerate(text.split("\n")):
        if "rp-schema:fields" in line and not OPEN_RE.match(line):
            problems.append(f"{where}:{i + 1}: malformed rp-schema:fields marker")
        elif m := OPEN_RE.match(line):
            if opened:
                problems.append(f"{where}:{opened[0] + 1}: unclosed region {opened[1]}")
            opened = (i, m[1])
            if m[1] not in known:
                problems.append(f"{where}:{i + 1}: unknown class {m[1]}")
        elif CLOSE_RE.match(line):
            if opened:
                out.append((opened[0], i, opened[1]))
                opened = None
            else:
                problems.append(f"{where}:{i + 1}: closing marker without an opening one")
    if opened:
        problems.append(f"{where}:{opened[0] + 1}: unclosed region {opened[1]}")
    return out, problems


def docs_problems(
    docs: Path,
    roots: Sequence[type[BaseModel]],
    *,
    pending: Iterable[str] = PENDING,
    skip: Iterable[str] = SKIP,
    write: bool = False,
) -> list[str]:
    """Check `docs/*.md` against the models, and with `write` rewrite stale regions of pages that have no problem."""
    classes = {c.__name__: c for c in reachable(roots)}
    exempt = set(pending)
    problems = [
        f"{c.__name__}.{n}: field has no description"
        for c in classes.values()
        if c.__name__ not in exempt
        for n, f in c.model_fields.items()
        if not (f.description or "").strip()
    ]
    pages: dict[str, Path] = {}
    parsed: dict[Path, tuple[str, list[tuple[int, int, str]], list[str]]] = {}
    counts: dict[str, int] = {}
    for path in sorted(docs.glob("*.md")) if docs.is_dir() else []:
        text = path.read_text(encoding="utf-8")
        regions, errs = _regions(hide_catalog_markers(text), path.name, set(classes))
        parsed[path] = (text, regions, errs)
        for _, _, name in regions:
            counts[name] = counts.get(name, 0) + 1
            pages.setdefault(name, path)
    for name in sorted(classes.keys() - exempt - set(skip)):
        if counts.get(name, 0) == 0:
            problems.append(f"{name}: no region; add `<!-- rp-schema:fields {name} -->` to a page in docs/")
        elif counts[name] > 1:
            problems.append(f"{name}: {counts[name]} regions; there must be exactly one")
    links = {n: p.name for n, p in pages.items()}
    for path, (text, regions, errs) in parsed.items():
        problems += errs
        if not errs:
            problems += _sync_page(path, text, regions, classes, links, write=write)
    return [
        *problems,
        *example_problems(docs, roots, classes),
        *catalog_problems(docs, docs.parent / "reference"),
    ]


def _sync_page(
    path: Path,
    text: str,
    regions: list[tuple[int, int, str]],
    classes: dict[str, type[BaseModel]],
    links: dict[str, str],
    *,
    write: bool,
) -> list[str]:
    """Report stale regions of one page, or rewrite them with `write`."""
    problems: list[str] = []
    lines = text.split("\n")
    for start, end, name in reversed(regions):
        body = render_fields(classes[name], links).rstrip("\n").split("\n")
        if lines[start + 1 : end] != body:
            if not write:
                problems.append(f"{path.name}: region {name} is out of date; run `rp-schema docs`")
            lines[start + 1 : end] = body
    if write and "\n".join(lines) != text:
        path.write_text("\n".join(lines), encoding="utf-8")
    return problems
