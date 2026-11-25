"""Key-path check of the hand-written YAML examples in `docs/data-*.md` (docs/specs/reference-docs-spec.md)."""

import re
import types
from typing import TYPE_CHECKING, Annotated, Any, Union, get_args, get_origin

import yaml
from pydantic import BaseModel

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

FENCE_RE = re.compile(r"^```yaml\s*$")
MARKER_RE = re.compile(r"^<!--\s*rp-schema:example\s+(\w+)\s*-->\s*$")


def _arms(tp: Any) -> list[Any]:
    """The non-union, non-Annotated arms of a field type."""
    if get_origin(tp) is Annotated:
        return _arms(get_args(tp)[0])
    if get_origin(tp) in (Union, types.UnionType):
        return [a for t in get_args(tp) for a in _arms(t)]
    return [tp]


def _walk(node: yaml.Node, tp: Any, path: str, out: list[tuple[int, str]]) -> None:
    """Collect (0-based block line, key path) for every mapping key under `node` that `tp` has no field for."""
    arms = _arms(tp)
    if isinstance(node, yaml.SequenceNode):
        for a in arms:
            if get_origin(a) in (list, set, tuple) and (args := get_args(a)):
                for item in node.value:
                    _walk(item, args[0], f"{path}[]", out)
    elif isinstance(node, yaml.MappingNode):
        for k, v in node.value:
            key = str(getattr(k, "value", k))
            sub = f"{path}.{key}" if path else key
            types_ = _child_types(arms, key)
            if types_ is None:
                out.append((k.start_mark.line, sub))
            for t in types_ or []:
                _walk(v, t, sub, out)


def _child_types(arms: list[Any], key: str) -> list[Any] | None:
    """Types the value under `key` may have, or None when no arm has that key. Non-mapping arms are ignored."""
    maps = [a for a in arms if get_origin(a) is dict and len(get_args(a)) == 2]
    if maps:  # map-typed level: any key, continue into the value type
        return [get_args(maps[0])[1]]
    models = [a for a in arms if isinstance(a, type) and issubclass(a, BaseModel)]
    if not models or key in ("...", "<<"):
        return []
    found = [f.annotation for m in models for n, f in m.model_fields.items() if key in (n, f.alias)]
    return found or None


def example_problems(docs: Path, roots: Iterable[type[BaseModel]], classes: dict[str, type[BaseModel]]) -> list[str]:
    """Unknown keys, unparsable YAML and untied blocks in the `yaml` examples of `docs/data-*.md`.

    A block is checked against the class named by an `<!-- rp-schema:example Class -->` line directly above its fence,
    else against the root file model named for the page: `data-current-state.md` is `CurrentState`, `data-plan.md`
    is `PlanFile`, the `File` suffix being dropped.
    """
    by_page = {re.sub(r"(?<!^)(?=[A-Z])", "-", r.__name__).lower().removesuffix("-file"): r for r in roots}
    out: list[str] = []
    for path in sorted(docs.glob("data-*.md")) if docs.is_dir() else []:
        lines = path.read_text(encoding="utf-8").split("\n")
        default = by_page.get(path.stem.removeprefix("data-"))
        i = 0
        while i < len(lines):
            if not FENCE_RE.match(lines[i]):
                i += 1
                continue
            start = i
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                i += 1
            where = f"{path.name}:{start + 1}"
            marker = MARKER_RE.match(lines[start - 1]) if start else None
            model = classes.get(marker[1]) if marker else default
            if model is None:
                out.append(f"{where}: example has no model; add `<!-- rp-schema:example Class -->` above it")
                continue
            try:
                node = yaml.compose("\n".join("" if x.strip() == "..." else x for x in lines[start + 1 : i]))
            except yaml.YAMLError as e:
                out.append(f"{where}: example is not valid YAML: {str(e).splitlines()[0]}")
                continue
            if node is None:
                continue
            if not isinstance(node, yaml.MappingNode):
                out.append(f"{where}: example is not a mapping")
                continue
            found: list[tuple[int, str]] = []
            _walk(node, model, "", found)
            out += [f"{path.name}:{start + 2 + n}: unknown key `{p}` (in {model.__name__})" for n, p in found]
    return out
