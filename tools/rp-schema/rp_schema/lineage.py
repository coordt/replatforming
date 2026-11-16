"""Lineage map row walker (ADR 0014): one row per real-type leaf path of a model."""

import types
from dataclasses import dataclass
from enum import Enum
from typing import Annotated, Any, Literal, Union, get_args, get_origin

from pydantic import BaseModel
from pydantic.fields import FieldInfo

SENTINEL_LITERALS = {"pending_evidence"}
EXCLUDED = {("TargetState", "meta")}  # meta is outside lineage (ADR 0014)


@dataclass(frozen=True)
class Row:
    """One Lineage map row: its path and the model fields leading to it."""

    path: str
    # (model class, field name) from the root down to the leaf. A row's x-origin is the
    # nearest entry here that carries one: its own field, or an ancestor's it inherits.
    fields: tuple[tuple[type[BaseModel], str], ...]


@dataclass(frozen=True)
class Walk:
    """The rows of a model and the dict levels of its dict fields."""

    rows: list[Row]
    dict_levels: dict[str, int]  # path of each dict field -> number of dict levels


def extra(cls: type[BaseModel], name: str) -> dict:
    """The field's `json_schema_extra` when it is a mapping, else {}."""
    e = cls.model_fields[name].json_schema_extra
    return e if isinstance(e, dict) else {}


def holder(row: Row) -> tuple[type[BaseModel], str] | None:
    """The (class, field) whose `x-origin` the row has: its own field's, or the nearest ancestor's."""
    return next(((c, n) for c, n in reversed(row.fields) if "x-origin" in extra(c, n)), None)


def under(path: str, row: Row) -> bool:
    """Is `row` at `path` or below it (a path-segment match, so `deploy` never matches `deployment`)?"""
    return row.path == path or (row.path.startswith(path) and row.path[len(path)] in ".[")


def strip(tp: Any) -> tuple[Any, str | None]:
    """Remove Opt/Annotated and sentinels. Returns (real type, discriminator or None)."""
    disc = None
    while get_origin(tp) is Annotated:
        tp, *meta = get_args(tp)
        for m in meta:
            if isinstance(m, FieldInfo) and m.discriminator:
                disc = m.discriminator
    if get_origin(tp) in (Union, types.UnionType):
        keep = [
            a
            for a in get_args(tp)
            if not (isinstance(a, type) and issubclass(a, Enum) and len(a) == 1)
            and not (get_origin(a) is Literal and set(get_args(a)) <= SENTINEL_LITERALS)
        ]
        if len(keep) == 1:
            inner, inner_disc = strip(keep[0])
            return inner, inner_disc or disc
        return Union[tuple(keep)], disc
    return tp, disc


def walk(model: type[BaseModel]) -> Walk:
    """List every Lineage map row of `model` (ADR 0014)."""
    rows: list[Row] = []
    levels: dict[str, int] = {}

    def visit(tp: Any, path: str, chain: tuple, depth: int = 0, dict_path: str = "") -> None:
        tp, _ = strip(tp)
        origin = get_origin(tp)
        if origin is dict:
            visit(get_args(tp)[1], f"{path}.*", chain, depth + 1, dict_path if depth else path)
            return
        if depth:
            levels[dict_path] = depth
        if origin is list:
            item, item_disc = strip(get_args(tp)[0])
            if item_disc:  # discriminated union: [kind=x] replaces [*]
                for m in get_args(item):
                    value = get_args(m.model_fields[item_disc].annotation)[0]
                    visit(m, f"{path}[{item_disc}={value}]", chain)
            else:
                visit(item, f"{path}[*]", chain)
        elif isinstance(tp, type) and issubclass(tp, BaseModel):
            for name, f in tp.model_fields.items():
                if (tp.__name__, name) not in EXCLUDED:
                    visit(f.annotation, f"{path}.{name}" if path else name, (*chain, (tp, name)))
        else:
            rows.append(Row(path, chain))

    visit(model, "", ())
    return Walk(rows, levels)
