# Coding Standards

Rules for code in this repository.
Run everything from the repo root through `uv run --project tools/rp-schema`.

## Style

- Python 3.14+ compatible; line length 119; format with `ruff format`.
- Lint with `ruff check` (preview mode).
  Don't add `# noqa` without a reason in the same comment.
- Type annotations on every function signature outside `tests/` (ruff exempts tests from `ANN`).
- Imports used only for typing go under `if TYPE_CHECKING:` (ruff `TC`).
- Keep functions simple (McCabe `C90`); prefer early returns over deep nesting.
- No bare `except`; catch the narrowest exception and chain with `raise ... from`.

## Docstrings

- Google style, required on all public modules, classes, functions and methods (ruff `D`).
- One-line summary in present tense ending with a period.
- Tests are exempt from `pydoclint`.

## Tests

- pytest, under `tests/`.
- Arrange / Act / Assert; one behavior per test; names say what and why.
- Prefer `tmp_path` and fixtures over hand-made temp files; parametrize instead of copy-pasting;
  mock only external boundaries (subprocess, SCM, clock).
- Bug fixes start with a failing regression test.

## Pre-commit gate

```bash
prek run --all-files
uv run --project tools/rp-schema pytest
```

`prek.toml` at the repo root is the single list of lint checks, and CI runs it.
The settings of each Python linter are in `tools/rp-schema/pyproject.toml`.

## Topic guidance

Detailed, task-specific guidance lives in [docs/agents/python/](docs/agents/python/).
Load only the file that matches the task; the repo rules above win on conflict.

| When you are... | Read |
| ----------------- | ------ |
| Writing or reviewing docstrings | [writing-python-docstrings.md](docs/agents/python/writing-python-docstrings.md) |
| Doing TDD / naming tests | [tdd-best-practices.md](docs/agents/python/tdd-best-practices.md) |
| Writing any pytest test (index of patterns) | [SKILL.md](docs/agents/python/SKILL.md) |
| Setting up fixtures / `conftest.py` | [custom-fixtures-and-conftest.md](docs/agents/python/custom-fixtures-and-conftest.md), [fixtures-for-setup-or-teardown.md](docs/agents/python/fixtures-for-setup-or-teardown.md) |
| Parametrizing tests | [parameterized-tests.md](docs/agents/python/parameterized-tests.md) |
| Mocking | [mocking.md](docs/agents/python/mocking.md) |
| Asserting exceptions | [testing-exceptions.md](docs/agents/python/testing-exceptions.md) |
| Touching the filesystem in tests | [temporary-files-and-dirs.md](docs/agents/python/temporary-files-and-dirs.md) |

To add guidance: drop a markdown file in `docs/agents/python/` and add one row to the table above.
