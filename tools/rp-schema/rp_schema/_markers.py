"""Plumbing shared by the `docs` checks: `<!-- rp-schema:... -->` marker scanning and type unwrapping."""

import re
import types
from typing import TYPE_CHECKING, Annotated, Any, Union, get_args, get_origin

if TYPE_CHECKING:
    from collections.abc import Callable, Container

CLOSE_RE = re.compile(r"^\s*<!--\s*/rp-schema\s*-->\s*$")


def open_re(kind: str, name: str) -> re.Pattern[str]:
    """The opening marker `<!-- rp-schema:{kind} NAME -->`, NAME matching `name`."""
    return re.compile(rf"^\s*<!--\s*rp-schema:{kind}\s+({name})\s*-->\s*$")


def scan_blocks(
    lines: list[str],
    where: str,
    kind: str,
    opener: re.Pattern[str],
    known: Container[str],
    *,
    noun: str,
    unknown_noun: str,
    stray_close: bool,
    inside: Callable[[str, int, str], None] = lambda *_: None,
) -> tuple[list[tuple[int, int, str]], list[str]]:
    """(open index, close index, name) per closed block of `kind`, and the marker problems.

    `inside(name, index, line)` sees every line within a block, closed or not.
    """
    out: list[tuple[int, int, str]] = []
    problems = [
        f"{where}:{i + 1}: unknown {unknown_noun} {m[1]}"
        for i, line in enumerate(lines)
        if (m := opener.match(line)) and m[1] not in known
    ]
    opened: tuple[int, str] | None = None
    for i, line in enumerate(lines):
        if f"rp-schema:{kind}" in line and not opener.match(line):
            problems.append(f"{where}:{i + 1}: malformed rp-schema:{kind} marker")
        elif m := opener.match(line):
            if opened:
                problems.append(f"{where}:{opened[0] + 1}: unclosed {noun} {opened[1]}")
            opened = (i, m[1])
        elif CLOSE_RE.match(line):
            if opened:
                out.append((opened[0], i, opened[1]))
                opened = None
            elif stray_close:
                problems.append(f"{where}:{i + 1}: closing marker without an opening one")
        elif opened:
            inside(opened[1], i, line)
    if opened:
        problems.append(f"{where}:{opened[0] + 1}: unclosed {noun} {opened[1]}")
    return out, problems


def arms(tp: Any) -> list[Any]:
    """The non-union, non-Annotated arms of a type."""
    if get_origin(tp) is Annotated:
        return arms(get_args(tp)[0])
    if get_origin(tp) in (Union, types.UnionType):
        return [a for t in get_args(tp) for a in arms(t)]
    return [tp]
