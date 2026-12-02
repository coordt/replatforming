#!/usr/bin/env python3
"""Scan .java-modernize for common secrets; optionally export a redacted copy."""

import argparse
import re
import sys
from pathlib import Path

REDACTED = "[REDACTED]"
PATTERNS = (
    re.compile(
        r"-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----.*?"
        r"-----END (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----",
        re.DOTALL,
    ),
    re.compile(
        r"(?i)(\b(?:password|passwd|(?:edm[_-]?)?pwd|client[_-]?secret|secret|"
        r"(?:access[_-]?|refresh[_-]?|id[_-]?)?token|api[_-]?key|authorization)"
        r"\b[\"']?[ \t]*[:=][ \t]*)"
        r"(Bearer\s+[A-Za-z0-9._~+/-]+|\"(?:\\.|[^\"\\])*\"|"
        r"'(?:\\.|[^'\\])*'|[^\s,;}\]\[{]+)"
    ),
    re.compile(r"(?i)(\bBearer\s+)([A-Za-z0-9._~+/-]{8,})"),
    re.compile(
        r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
        r"AKIA[0-9A-Z]{16})\b"
    ),
    re.compile(r"(?i)(\b[a-z][a-z0-9+.-]*://[^/\s:@]+:)[^@/\s]+(?=@)"),
)


def scrub(text):
    total = 0
    text, count = PATTERNS[0].subn(REDACTED + " PRIVATE KEY", text)
    total += count

    def assignment(match):
        value = match.group(2)
        if value.startswith(("'", '"')) and value.endswith(value[0]):
            value = value[0] + REDACTED + value[0]
        else:
            value = REDACTED
        return match.group(1) + value

    text, count = PATTERNS[1].subn(assignment, text)
    total += count
    text, count = PATTERNS[2].subn(lambda m: m.group(1) + REDACTED, text)
    total += count
    text, count = PATTERNS[3].subn(REDACTED, text)
    total += count
    text, count = PATTERNS[4].subn(lambda m: m.group(1) + REDACTED, text)
    total += count
    return text, total


def scan(project):
    project = project.resolve(strict=True)
    source = project / ".java-modernize"
    if source.is_symlink() or not source.is_dir():
        raise ValueError("project must contain a real .java-modernize directory")
    files = {}
    hits = 0
    for path in sorted(source.rglob("*")):
        if path.is_symlink():
            raise ValueError("evidence contains a symlink; review it before export")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError("evidence contains a non-regular file")
        try:
            original = path.read_text(encoding="utf-8")
        except UnicodeError as exc:
            raise ValueError(
                "evidence contains non-UTF-8 data; review it before export"
            ) from exc
        if "\x00" in original:
            raise ValueError("evidence contains binary data; review it before export")
        redacted, count = scrub(original)
        files[path.relative_to(source)] = redacted
        hits += count
    return project, source, files, hits


def export(project, source, files, destination):
    destination = destination.resolve()
    if destination.is_relative_to(project) or destination == source:
        raise ValueError("redacted export must be outside the project checkout")
    if any((parent / ".git").exists() for parent in destination.parents):
        raise ValueError("redacted export must be outside Git checkouts")
    if destination.exists():
        raise ValueError("redacted export destination already exists")
    destination.mkdir(mode=0o700)
    for name, content in files.items():
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        target.write_text(content, encoding="utf-8")
        target.chmod(0o600)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project",
        type=Path,
        required=True,
        help="application build directory containing .java-modernize",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="new directory outside the project for a redacted review copy",
    )
    args = parser.parse_args(argv)
    try:
        project, source, files, hits = scan(args.project)
        if args.output:
            export(project, source, files, args.output)
        print(
            f"Scanned {len(files)} text files; {hits} candidate matches. "
            + ("Redacted review copy created." if args.output else "No files changed.")
        )
        print(
            "Regex matches are not a guarantee of secret-free evidence; "
            "review before sharing. Original evidence and hashes are unchanged."
        )
        return 0
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
