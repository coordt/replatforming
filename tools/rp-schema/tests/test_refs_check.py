"""Seam: `check_refs(root)`, the check that cited paths, Rules and ADRs exist."""

# ruff: file-ignore[start-process-with-partial-path, subprocess-without-shell-equals-true]

import subprocess

import pytest
from pytest import param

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
    for args in (["init", "-q"], ["add", "."]):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
    return check_refs(root)


class TestCheck:
    def test_resolving_citations_pass(self, tmp_path):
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
            param("`schemas/`", "`schemas/` does not exist", id="missing-directory"),
            param("`reference/gone.yaml`", "`reference/gone.yaml` does not exist", id="missing-file"),
            param("`transform-ldap.md`", "`transform-ldap.md` does not exist", id="missing-skill"),
            param("nets.yaml#{unit}.ip", "nets.yaml#{unit}.ip", id="placeholder-reference"),
            param("ADR 0012", "ADR 0012 does not exist", id="missing-adr"),
            param("ADRs (0021, 0013)", "ADR 0013 does not exist", id="second-adr-missing"),
        ],
    )
    def test_dangling_citation_is_reported_with_its_line(self, tmp_path, text, problem):
        """Each kind of dangling citation names the file, line and target."""
        [found] = write(tmp_path, {"docs/page.md": f"ok\n{text}\n"})

        assert found.startswith("docs/page.md:2: ")
        assert problem in found

    @pytest.mark.parametrize(
        ("files", "problem"),
        [
            param({"docs/flow-planning.md": "# Planning\n"}, "does not exist; add it", id="missing-planning-doc"),
            param(
                {"skills/transformations/upgrade.md": "# Skill\n"},
                "listed as not built but exists",
                id="unbuilt-skill-exists",
            ),
            param(
                {"reference/tasks.yaml": "tasks: {}\n"},
                "listed as not built but no task names it",
                id="unbuilt-skill-unnamed",
            ),
        ],
    )
    def test_skill_list_matches_the_catalog_and_the_files(self, tmp_path, files, problem):
        """A skill is either a file or listed as not built, never both or neither."""
        [found] = write(tmp_path, files)

        assert problem in found

    @pytest.mark.parametrize(
        "catalog",
        [
            param("tasks: [", id="unparsable"),
            param("tasks: 3", id="tasks-scalar"),
            param("[]", id="top-level-list"),
            param("tasks: {a: 3, b: {executor: x}}", id="malformed-entries"),
        ],
    )
    def test_malformed_task_catalog_does_not_crash(self, tmp_path, catalog):
        """A broken catalog is `check_tasks`' problem; here it names no skills."""
        assert write(tmp_path, {"reference/tasks.yaml": catalog, "docs/flow-planning.md": ""}) == []

    def test_source_glob_matching_no_files_is_an_error(self, tmp_path):
        """A moved directory must fail the check, not silently stop it being read."""
        assert write(tmp_path, {"skills/demo/SKILL.md": None}) == [
            "skills/**/*.md matches no files; fix SOURCES in rp_schema/refs_check.py"
        ]

    def test_source_glob_matching_only_skipped_files_is_an_error(self, tmp_path):
        """A glob whose every match is skipped reads nothing, so it fails like an empty one."""
        files = {"reference/notes.md": None, "reference/ldap-entra-reference.md": "# Vendored\n"}

        assert write(tmp_path, files) == ["reference/**/*.md matches no files; fix SOURCES in rp_schema/refs_check.py"]

    def test_a_file_only_in_an_ignored_folder_does_not_resolve_a_citation(self, tmp_path):
        """CI has no `node_modules`, so a name found only there is missing."""
        files = {
            ".gitignore": "node_modules/\n",
            "node_modules/x/CHANGELOG.md": "# x\n",
            "docs/page.md": "`CHANGELOG.md`\n",
        }

        assert write(tmp_path, files) == ["docs/page.md:1: `CHANGELOG.md` does not exist"]

    def test_outside_a_git_repo_is_a_problem_not_a_crash(self, tmp_path):
        """Without git there is no list of files to check names against."""
        write(tmp_path, {})
        (tmp_path / ".git").rename(tmp_path / "moved")

        [found] = check_refs(tmp_path)

        assert found.startswith("cannot list the repo's files: ")
