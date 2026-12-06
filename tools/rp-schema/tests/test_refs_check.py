"""Seam: `check_refs(root)`, the check that cited paths, Rules and ADRs exist."""

import pytest

from rp_schema.refs_check import check_refs

TASKS = "tasks:\n  upgrade:\n    executor: {skill: transformations/upgrade.md}\n"
PLANNED = "## What is not built yet\n\n- `transformations/upgrade.md`\n"


def write(root, files):
    """Write `files` (path to text, or None to leave out) under `root`, over a repo whose citations all resolve."""
    base = {
        "reference/tasks.yaml": TASKS,
        "reference/nets.yaml": "nets: {a: {ip: 1}}\n",
        "docs/flow-planning.md": PLANNED,
        "docs/adr/0021-lineage.md": "# Lineage\n",
        "README.md": "# Repo\n",
        "skills/demo/SKILL.md": "# Skill\n",
        "reference/notes.md": "# Notes\n",
    }
    for name, text in (base | files).items():
        if text is None:
            continue
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return check_refs(root)


def test_resolving_citations_pass(tmp_path):
    """Real files, placeholders, planned skills, good Rules and live ADRs are all accepted."""
    text = (
        "`docs/flow-planning.md` `flow-planning.md` `data/<tla>/plan.yaml` `docs/tasks/<id>.md`\n"
        "`transformations/upgrade.md` {rule: nets.yaml#nets.{unit}.ip} ADR 0021, ADRs (0021, 0021)\n"
        "ADRs 0001-0018 no longer exist.\n"
    )
    assert write(tmp_path, {"docs/page.md": text}) == []


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("`schemas/`", "`schemas/` does not exist"),
        ("`reference/gone.yaml`", "`reference/gone.yaml` does not exist"),
        ("`transform-ldap.md`", "`transform-ldap.md` does not exist"),
        ("nets.yaml#{unit}.ip", "nets.yaml#{unit}.ip"),
        ("ADR 0012", "ADR 0012 does not exist"),
        ("ADRs (0021, 0013)", "ADR 0013 does not exist"),
    ],
)
def test_dangling_citation_is_reported_with_its_line(tmp_path, text, problem):
    """Each kind of dangling citation names the file, line and target."""
    [found] = write(tmp_path, {"docs/page.md": f"ok\n{text}\n"})
    assert found.startswith("docs/page.md:2: ")
    assert problem in found


@pytest.mark.parametrize(
    ("files", "problem"),
    [
        ({"docs/flow-planning.md": "# Planning\n"}, "does not exist; add it"),
        ({"skills/transformations/upgrade.md": "# Skill\n"}, "listed as not built but exists"),
        ({"reference/tasks.yaml": "tasks: {}\n"}, "listed as not built but no task names it"),
    ],
)
def test_skill_list_matches_the_catalog_and_the_files(tmp_path, files, problem):
    """A skill is either a file or listed as not built, never both or neither."""
    [found] = write(tmp_path, files)
    assert problem in found


@pytest.mark.parametrize("catalog", ["tasks: [", "tasks: 3", "[]", "tasks: {a: 3, b: {executor: x}}"])
def test_malformed_task_catalog_does_not_crash(tmp_path, catalog):
    """A broken catalog is `check_tasks`' problem; here it names no skills."""
    assert write(tmp_path, {"reference/tasks.yaml": catalog, "docs/flow-planning.md": ""}) == []


def test_source_glob_matching_no_files_is_an_error(tmp_path):
    """A moved directory must fail the check, not silently stop it being read."""
    assert write(tmp_path, {"skills/demo/SKILL.md": None}) == [
        "skills/**/*.md matches no files; fix SOURCES in rp_schema/refs_check.py"
    ]


def test_source_glob_matching_only_skipped_files_is_an_error(tmp_path):
    """A glob whose every match is skipped reads nothing, so it fails like an empty one."""
    files = {"reference/notes.md": None, "reference/ldap-entra-reference.md": "# Vendored\n"}
    assert write(tmp_path, files) == ["reference/**/*.md matches no files; fix SOURCES in rp_schema/refs_check.py"]
