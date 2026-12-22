"""Fixture and failure-path tests for CI preflight, recording and result comparison."""

import json
import re
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

from java_renew import checks
from java_renew.checks import RecordArgs
from java_renew.cli import checks_group

FIXTURES = Path(__file__).parent / "fixtures"


class Env:
    """A fake application checkout with an approved launcher, JDK and runner config outside it."""

    def __init__(self, base: Path) -> None:
        """Create the checkout, workflow, fake Gradle and fake JDK 21 under `base`."""
        self.base = base
        self.repo = base / "app"
        self.repo.mkdir()
        (self.repo / "build.gradle").write_text("plugins { id 'java' }\n", encoding="utf-8")
        (self.repo / "pom.xml").write_text("<project/>\n", encoding="utf-8")
        workflow = self.repo / ".github" / "workflows" / "build.yml"
        workflow.parent.mkdir(parents=True)
        workflow.write_text("run: ./gradlew test\n", encoding="utf-8")
        tools = base / "tools"
        tools.mkdir()
        self.launcher = tools / "gradle"
        self.launcher.write_text("#!/usr/bin/env python3\nprint('fake gradle')\n", encoding="utf-8")
        self.launcher.chmod(0o755)
        java = tools / "jdk" / "bin" / "java"
        java.parent.mkdir(parents=True)
        java.write_text(
            "#!/usr/bin/env python3\nimport sys\nsys.stderr.write('openjdk version \"21.0.0\"\\n')\n",
            encoding="utf-8",
        )
        java.chmod(0o755)
        self.runner = base / "runner.json"
        self.config = {
            "schema_version": 1,
            "build_tool": "gradle",
            "java_home": str(java.parent.parent),
            "java_major": 21,
            "java_sha256": checks.sha256(java),
            "launcher": str(self.launcher),
            "launcher_sha256": checks.sha256(self.launcher),
            "ci_workflow": ".github/workflows/build.yml",
        }
        self.save_config()

    def save_config(self) -> None:
        """Write the runner config."""
        self.runner.write_text(json.dumps(self.config), encoding="utf-8")

    def preflight(self, root: Path | None = None) -> dict:
        """Run preflight with baseline and target both 21."""
        return checks.preflight(root or self.repo, self.runner, 21, 21)

    def prepare(self) -> None:
        """Write a passing preflight record next to the checkout."""
        checks.write_result(self.base / "preflight.json", self.preflight())

    def create_ci(self, name: str, tests: int = 2, skipped: int = 0, failure: bool = False) -> Path:
        """Write logs and JUnit reports for one CI run under `build/ci-evidence/<name>`."""
        path = self.repo / "build" / "ci-evidence" / name
        path.mkdir(parents=True, exist_ok=True)
        for stem in ("build", "unit", "integration", "dependencies"):
            (path / f"{stem}.log").write_text(f"{stem} result\n", encoding="utf-8")
        for suite in ("unit", "integration"):
            directory = path / suite
            directory.mkdir(exist_ok=True)
            items = "".join(
                f'<testcase name="case{i}">'
                + ("<skipped/>" if i < skipped else "<failure/>" if failure and i == skipped else "")
                + "</testcase>"
                for i in range(tests)
            )
            (directory / "TEST-fixture.xml").write_text(
                f'<testsuite tests="{tests}" failures="{int(failure)}" errors="0" skipped="{skipped}">'
                f"{items}</testsuite>",
                encoding="utf-8",
            )
        return path

    def record_args(self, directory: Path, ci_run: str) -> RecordArgs:
        """Return record arguments for the run created in `directory`."""
        rel = f"build/ci-evidence/{directory.name}"
        return RecordArgs(
            preflight=self.base / "preflight.json",
            runner=self.runner,
            baseline_java=21,
            target_java=21,
            ci_run=ci_run,
            build_log=f"{rel}/build.log",
            build_exit=0,
            unit_log=f"{rel}/unit.log",
            unit_exit=0,
            dependencies_log=f"{rel}/dependencies.log",
            dependencies_exit=0,
            unit_dir=f"{rel}/unit",
            integration_dir=f"{rel}/integration",
            integration_log=f"{rel}/integration.log",
            integration_exit=0,
        )


@pytest.fixture
def env(tmp_path):
    """A fake checkout and toolchain."""
    return Env(tmp_path)


def test_preflight_pins_external_launcher_and_observed_jdk(env):
    """Preflight records the observed JDK and refuses wrappers and changed binaries."""
    prepared = env.preflight()
    assert prepared["status"] == "ready_for_build"
    assert prepared["java_major"] == 21
    assert prepared["secondary_build"] == "unverified"
    assert prepared["private_dependencies"] == "unverified_until_resolved"

    env.config["launcher"] = str(env.repo / "gradlew")
    env.save_config()
    with pytest.raises(ValueError, match="never a project wrapper"):
        env.preflight()

    env.config["launcher"] = str(env.launcher)
    env.config["launcher_sha256"] = "0" * 64
    env.save_config()
    with pytest.raises(ValueError, match="checksum changed"):
        env.preflight()

    env.config["launcher_sha256"] = checks.sha256(env.launcher)
    env.config["java_sha256"] = "0" * 64
    env.save_config()
    with pytest.raises(ValueError, match="Java executable checksum changed"):
        env.preflight()


def test_nested_project_uses_destination_repository_workflow_and_name(env):
    """A project below the git root takes the repository name and workflow from the root."""
    subprocess.run(["git", "init", "-q", str(env.repo)], check=True)
    project = env.repo / "doc-management"
    project.mkdir()
    for name in ("build.gradle", "pom.xml"):
        (env.repo / name).rename(project / name)

    prepared = env.preflight(project)

    assert prepared["repository"] == "app"
    assert prepared["ci_workflow"] == ".github/workflows/build.yml"
    env.repo = project
    env.prepare()
    path = env.create_ci("nested")
    result = checks.record(project, env.record_args(path, "run-nested"))
    assert (result["repository"], result["status"]) == ("app", "passed")


def test_preflight_rejects_wrong_jdk_mismatched_ci_and_unrelated_policy(env):
    """The JDK must match the runner, the named CI workflow and the baseline or target flag."""
    env.config["java_major"] = 17
    env.save_config()
    with pytest.raises(ValueError, match="Java runtime mismatch"):
        env.preflight()

    env.config["java_major"] = 21
    env.save_config()
    with pytest.raises(ValueError, match="does not match the baseline or target"):
        checks.preflight(env.repo, env.runner, 8, 25)

    (env.repo / ".github/workflows/build.yml").write_text("run: ./mvnw test\n")
    with pytest.raises(ValueError, match="not present in the named CI"):
        env.preflight()


def test_maven_requires_explicit_launcher_and_ci_selection(env):
    """A Maven runner needs `mvn` in the workflow."""
    maven = env.base / "tools/mvn"
    maven.write_text("#!/usr/bin/env python3\nprint('fake maven')\n")
    maven.chmod(0o755)
    env.config.update(build_tool="maven", launcher=str(maven), launcher_sha256=checks.sha256(maven))
    env.save_config()
    with pytest.raises(ValueError, match="not present in the named CI"):
        env.preflight()

    (env.repo / ".github/workflows/build.yml").write_text("run: mvn -B test\n")
    prepared = env.preflight()
    assert (prepared["build_tool"], prepared["secondary_build"]) == ("maven", "unverified")


@pytest.mark.parametrize("runner", ["[]", "null", '{"schema_version": 1}', "not json", '{"a": 1, "a": 2}'])
def test_malformed_runner_config_is_a_value_error(env, runner):
    """A runner file of the wrong shape raises ValueError or JSONDecodeError, never a TypeError or KeyError."""
    env.runner.write_text(runner, encoding="utf-8")

    with pytest.raises(ValueError, match=r".+"):  # JSONDecodeError is a ValueError
        env.preflight()


def test_junit_counts_reads_namespaces_and_rejects_bad_reports(env):
    """Reports are summed per directory; contradictions, DTDs, malformed XML, empties and symlinks are rejected."""
    folder = env.repo / "reports"
    folder.mkdir()
    report = folder / "TEST-fixture.xml"
    shutil.copyfile(FIXTURES / "TEST-namespaced.xml", report)
    assert checks.junit_counts(env.repo, "reports")["counts"] == {"tests": 2, "failures": 0, "errors": 0, "skipped": 1}

    for content, message in [
        ('<testsuite tests="10"><testcase name="a"/></testsuite>', "contradicts"),
        ('<!DOCTYPE x [<!ENTITY a "hello">]><testsuite/>', "DTD/entity"),
        ("<testsuite><testcase", "invalid JUnit XML"),
        ("", "empty or oversized"),
        ("<testsuite tests='1' skipped='1'><testcase name='c'><skipped/></testcase></testsuite>", "no executed tests"),
    ]:
        report.write_text(content)
        with pytest.raises(ValueError, match=message):
            checks.junit_counts(env.repo, "reports")

    report.unlink()
    report.symlink_to(FIXTURES / "TEST-namespaced.xml")
    with pytest.raises(ValueError, match="not a regular file"):
        checks.junit_counts(env.repo, "reports")


def test_records_failures_missing_integration_and_stale_preflight(env):
    """Record blocks on failures and missing evidence and refuses a changed project."""
    env.prepare()
    args = env.record_args(env.create_ci("base"), "ci-base")
    result = checks.record(env.repo, args)
    assert result["status"] == "passed"
    assert result["checks"]["unit"]["counts"]["tests"] == 2

    blocked = checks.record(env.repo, replace(args, integration_dir=None))
    assert "integration test results not supplied" in blocked["blockers"]

    blocked = checks.record(env.repo, replace(args, build_exit=1))
    assert "compile/build exited 1" in blocked["blockers"]

    (env.repo / "build.gradle").write_text("plugins { id 'java-library' }\n")
    with pytest.raises(ValueError, match="changed since preflight"):
        checks.record(env.repo, args)


@pytest.mark.parametrize(
    ("change", "blocker"),
    [({"integration_exit": 1}, "integration tests exited 1"), ({}, "unit test failures/errors reported")],
    ids=["integration exit code", "failures in the XML"],
)
def test_record_blocks_failing_tests(env, change, blocker):
    """A non-zero integration exit, or a failure in the XML despite exit 0, blocks the record."""
    env.prepare()
    args = env.record_args(env.create_ci("base", failure=not change), "ci-base")

    result = checks.record(env.repo, replace(args, **change))

    assert result["status"] == "blocked"
    assert blocker in result["blockers"]


def test_record_needs_a_ready_preflight_and_a_ci_run(env):
    """An unsuccessful preflight record or a blank CI run ID is refused."""
    env.prepare()
    args = env.record_args(env.create_ci("base"), "ci-base")

    with pytest.raises(ValueError, match="nonempty trusted CI run ID"):
        checks.record(env.repo, replace(args, ci_run="  "))

    checks.write_result(args.preflight, env.preflight() | {"status": "blocked"})
    with pytest.raises(ValueError, match="successful preflight record is required"):
        checks.record(env.repo, args)


@pytest.mark.parametrize("tool", ["launcher", "java"])
def test_preflight_rejects_tools_inside_the_checkout(env, tool):
    """A correctly named, checksummed launcher or JDK is still refused when the checkout supplies it."""
    if tool == "launcher":
        inside = Path(shutil.copy(env.launcher, env.repo / "gradle"))
        env.config["launcher"] = str(inside)
    else:
        home = shutil.copytree(env.config["java_home"], env.repo / "jdk")
        env.config["java_home"] = str(home)
    env.save_config()

    with pytest.raises(ValueError, match=r"inside application checkout|outside the application checkout"):
        env.preflight()


def test_record_rejects_evidence_paths_that_leave_the_project(env):
    """`..`, absolute and symlinked evidence paths are refused even when they name a real file."""
    env.prepare()
    args = env.record_args(env.create_ci("base"), "ci-base")
    outside = env.base / "outside.log"
    outside.write_text("result\n", encoding="utf-8")
    (env.repo / "build/ci-evidence/base/link.log").symlink_to(outside)

    for log in ("../outside.log", str(outside)):
        with pytest.raises(ValueError, match="expected a project-relative file"):
            checks.record(env.repo, replace(args, build_log=log))
    with pytest.raises(ValueError, match="symlink in project artifact path"):
        checks.record(env.repo, replace(args, build_log="build/ci-evidence/base/link.log"))


@pytest.mark.parametrize("link", ["out.json", "out.json.tmp"])
def test_write_result_refuses_symlinked_outputs(tmp_path, link):
    """Neither the output nor its temporary file is written through a symlink."""
    victim = tmp_path / "victim"
    victim.write_text("keep", encoding="utf-8")
    (tmp_path / link).symlink_to(victim)

    with pytest.raises(ValueError, match="refusing symlink output"):
        checks.write_result(tmp_path / "out.json", {})

    assert victim.read_text(encoding="utf-8") == "keep"


def test_comparison_needs_two_ci_runs_of_one_repository(env):
    """A run compared with itself is blocked; records of different repositories are refused."""
    env.prepare()
    base = checks.record(env.repo, env.record_args(env.create_ci("base"), "ci-base"))
    base_path, other_path = env.base / "base.json", env.base / "other.json"
    checks.write_result(base_path, base)

    comparison = checks.compare(env.repo, base_path, base_path)
    assert comparison["blockers"] == ["baseline and target need distinct trusted CI run identities"]

    checks.write_result(other_path, base | {"repository": "other", "ci_run": "ci-other"})
    with pytest.raises(ValueError, match="must refer to the same repository"):
        checks.compare(env.repo, base_path, other_path)


def test_record_rejects_zero_tests_and_hash_drift(env):
    """Zero executed tests block, and a changed launcher invalidates the preflight."""
    env.prepare()
    args = env.record_args(env.create_ci("base", tests=0), "ci-base")
    assert "no executed tests" in " ".join(checks.record(env.repo, args)["blockers"])

    env.create_ci("base", tests=2)
    env.launcher.write_text("#!/usr/bin/env python3\nprint('changed')\n")
    with pytest.raises(ValueError, match="checksum changed"):
        checks.record(env.repo, args)


def test_record_blocks_undiscovered_junit4_and_mixed_extensions(env):
    """JUnit 4 classes absent from the XML, or mixed with Jupiter extensions, block the record."""
    source = env.repo / "src/test/java/example/LegacyTest.java"
    source.parent.mkdir(parents=True)
    source.write_text(
        "package example;\nimport org.junit.Test;\n"
        "import org.junit.jupiter.api.extension.ExtendWith;\n"
        "@ExtendWith(SpringExtension.class)\n"
        "class LegacyTest {\n @Test void testCase() {}\n}\n",
        encoding="utf-8",
    )
    env.prepare()
    directory = env.create_ci("base")
    args = env.record_args(directory, "ci-base")
    blockers = " ".join(checks.record(env.repo, args)["blockers"])
    assert "mixed JUnit 4 @Test" in blockers
    assert "JUnit 4 test class absent" in blockers

    (directory / "unit/TEST-fixture.xml").write_text(
        '<testsuite tests="1"><testcase classname="example.LegacyTest" name="testCase"/></testsuite>',
        encoding="utf-8",
    )
    blockers = " ".join(checks.record(env.repo, args)["blockers"])
    assert "class absent" not in blockers
    assert "mixed JUnit 4 @Test" in blockers

    source.write_text(
        "package example;\nimport org.junit.jupiter.api.Test;\n@ExtendWith(SpringExtension.class)\n"
        "class LegacyTest {\n @Test void testCase() {}\n}\n",
        encoding="utf-8",
    )
    env.prepare()
    assert checks.record(env.repo, args)["status"] == "passed"


def test_record_accepts_discovered_pure_junit4_class(env):
    """A JUnit 4 class that appears in the XML passes."""
    source = env.repo / "src/test/java/example/LegacyTest.java"
    source.parent.mkdir(parents=True)
    source.write_text(
        "package example;\nimport org.junit.Test;\nclass LegacyTest {\n @Test public void works() {}\n}\n",
        encoding="utf-8",
    )
    env.prepare()
    directory = env.create_ci("base")
    args = env.record_args(directory, "ci-base")
    assert "JUnit 4 test class absent" in " ".join(checks.record(env.repo, args)["blockers"])

    (directory / "unit/TEST-fixture.xml").write_text(
        '<testsuite tests="1"><testcase classname="example.LegacyTest" name="works"/></testsuite>', encoding="utf-8"
    )
    assert checks.record(env.repo, args)["status"] == "passed"


def test_record_survives_malformed_pom(env):
    """A malformed POM makes the inventory incomplete, which preflight reports instead of crashing."""
    (env.repo / "pom.xml").write_text("<project><dependencies>", encoding="utf-8")

    with pytest.raises(ValueError, match="empty or incomplete"):
        env.preflight()


def test_comparison_rejects_test_loss_or_changed_artifacts(env):
    """Compare blocks lost tests, missing evidence, vanished identities and tampered artifacts."""
    env.prepare()
    base = checks.record(env.repo, env.record_args(env.create_ci("base", tests=3), "ci-base"))
    target = checks.record(env.repo, env.record_args(env.create_ci("target", tests=2), "ci-target"))
    base_path, target_path = env.base / "base.json", env.base / "target.json"
    checks.write_result(base_path, base)
    checks.write_result(target_path, target)
    assert "count decreased" in " ".join(checks.compare(env.repo, base_path, target_path)["blockers"])

    target = checks.record(env.repo, env.record_args(env.create_ci("target", tests=3), "ci-target"))
    checks.write_result(target_path, target)
    assert checks.compare(env.repo, base_path, target_path)["status"] == "passed"

    missing = json.loads(json.dumps(target))
    missing["checks"]["unit"].pop("artifacts")
    checks.write_result(target_path, missing)
    assert "no retained JUnit evidence" in " ".join(checks.compare(env.repo, base_path, target_path)["blockers"])

    checks.write_result(target_path, target)
    replaced = env.repo / "build/ci-evidence/target/unit/TEST-fixture.xml"
    replaced.write_text(replaced.read_text().replace('name="case0"', 'name="replacement"'))
    target = checks.record(env.repo, env.record_args(env.repo / "build/ci-evidence/target", "ci-target"))
    checks.write_result(target_path, target)
    assert "test identities disappeared" in " ".join(checks.compare(env.repo, base_path, target_path)["blockers"])

    (env.repo / "build/ci-evidence/base/build.log").write_text("tampered\n")
    assert "evidence changed" in " ".join(checks.compare(env.repo, base_path, target_path)["blockers"])


def test_comparison_rejects_skipped_baseline_test_even_when_new_tests_replace_it(env):
    """A previously passing test that is now skipped blocks even if the executed count grows."""
    env.prepare()
    base_dir = env.create_ci("base", tests=2)
    target_dir = env.create_ci("target", tests=3)
    (target_dir / "unit/TEST-fixture.xml").write_text(
        '<testsuite tests="3" skipped="1"><testcase name="case0"><skipped/></testcase>'
        '<testcase name="case1"/><testcase name="case2"/></testsuite>',
        encoding="utf-8",
    )
    base = checks.record(env.repo, env.record_args(base_dir, "ci-base"))
    target = checks.record(env.repo, env.record_args(target_dir, "ci-target"))
    assert (base["status"], target["status"]) == ("passed", "passed")
    base_path, target_path = env.base / "base.json", env.base / "target.json"
    checks.write_result(base_path, base)
    checks.write_result(target_path, target)

    comparison = checks.compare(env.repo, base_path, target_path)

    assert comparison["status"] == "blocked"
    assert "previously executed tests became skipped" in " ".join(comparison["blockers"])
    base["checks"]["unit"].pop("case_outcomes")
    checks.write_result(base_path, base)
    assert "testcase outcomes are missing" in " ".join(checks.compare(env.repo, base_path, target_path)["blockers"])


@pytest.mark.parametrize("record", ["[]", "null", '{"schema_version": 1, "status": "passed"}', "{"])
def test_malformed_result_record_is_rejected(env, record):
    """Compare rejects a result record of the wrong shape with a ValueError."""
    bad = env.base / "bad.json"
    bad.write_text(record, encoding="utf-8")

    with pytest.raises(ValueError, match=r".+"):
        checks.compare(env.repo, bad, bad)


def test_blocked_comparison_cli_writes_machine_readable_result(env):
    """The `checks compare` CLI exits 1 and writes the blocked result."""
    from click.testing import CliRunner

    from java_renew.cli import cli

    env.prepare()
    base = checks.record(env.repo, env.record_args(env.create_ci("base"), "ci-base"))
    target = checks.record(env.repo, env.record_args(env.create_ci("target", tests=0), "ci-target"))
    before, after, output = (env.base / name for name in ("base.json", "target.json", "comparison.json"))
    checks.write_result(before, base)
    checks.write_result(after, target)

    result = CliRunner().invoke(
        cli,
        [
            "checks",
            "compare",
            "--root",
            str(env.repo),
            "--baseline",
            str(before),
            "--target",
            str(after),
            "--output",
            str(output),
        ],
    )

    assert result.exit_code == 1
    assert json.loads(output.read_text())["status"] == "blocked"
    assert json.loads(output.read_text())["blockers"]


def test_cli_reports_errors_with_exit_code_2(env):
    """A usage-level failure prints ERROR and exits 2."""
    from click.testing import CliRunner

    from java_renew.cli import cli

    result = CliRunner().invoke(
        cli,
        [
            "checks",
            "preflight",
            "--root",
            str(env.repo),
            "--runner",
            str(env.base / "nope.json"),
            "--baseline-java",
            "21",
            "--target-java",
            "21",
            "--output",
            str(env.base / "out.json"),
        ],
    )

    assert result.exit_code == 2
    assert "ERROR" in result.output


def test_fixture_compiles_and_runs_at_release_21(tmp_path):
    """The Java fixture builds with `--release 21`, runs, and a broken source fails to compile."""
    javac, java = shutil.which("javac"), shutil.which("java")
    if javac is None or java is None:
        pytest.skip("needs a JDK with javac")
    # `javac 17.0.2` on stdout; JDK 8 prints `javac 1.8.0_x` to stderr, maybe after a `Picked up ...` line.
    version = subprocess.run([javac, "-version"], capture_output=True, text=True, timeout=10, check=False)
    match = re.search(r"\bjavac (?:1\.)?(\d+)", version.stdout + version.stderr)
    if match is None or int(match.group(1)) < 21:
        pytest.skip(f"needs javac 21 or later for --release 21, found {match and match.group(0)}")
    out = tmp_path / "classes"
    out.mkdir()
    subprocess.run([javac, "--release", "21", "-d", str(out), str(FIXTURES / "Fixture.java")], check=True)
    subprocess.run([java, "-cp", str(out), "Fixture"], check=True)
    classfile = (out / "Fixture.class").read_bytes()
    assert classfile[:4] == b"\xca\xfe\xba\xbe"
    assert int.from_bytes(classfile[6:8], "big") == 65
    invalid = tmp_path / "Broken.java"
    invalid.write_text("class Broken { this is not Java; }\n", encoding="utf-8")
    failed = subprocess.run([javac, "--release", "21", "-d", str(out), str(invalid)], capture_output=True, check=False)
    assert failed.returncode != 0


@pytest.mark.parametrize("command", ["preflight", "record"])
@pytest.mark.parametrize("option", ["baseline_java", "target_java"])
def test_java_versions_are_required(command, option):
    """Neither Java major may silently default."""
    param = next(p for p in checks_group.commands[command].params if p.name == option)
    assert param.required
    assert param.default not in (8, 25)
