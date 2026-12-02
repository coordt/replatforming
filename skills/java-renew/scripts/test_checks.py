"""Fixture and failure-path tests for CI preflight and result comparison."""

import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import checks

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.repo = self.base / "app"
        self.repo.mkdir()
        (self.repo / "build.gradle").write_text(
            "plugins { id 'java' }\n", encoding="utf-8"
        )
        (self.repo / "pom.xml").write_text("<project/>\n", encoding="utf-8")
        (self.repo / ".java-modernize.json").write_text(
            '{"baseline_java":21,"target_java":21,"source_release":21}\n',
            encoding="utf-8",
        )
        workflow = self.repo / ".github" / "workflows" / "build.yml"
        workflow.parent.mkdir(parents=True)
        workflow.write_text("run: ./gradlew test\n", encoding="utf-8")
        tools = self.base / "tools"
        tools.mkdir()
        self.launcher = tools / "gradle"
        self.launcher.write_text(
            "#!/usr/bin/env python3\nprint('fake gradle')\n", encoding="utf-8"
        )
        self.launcher.chmod(0o755)
        java = tools / "jdk" / "bin" / "java"
        java.parent.mkdir(parents=True)
        java.write_text(
            "#!/usr/bin/env python3\n"
            "import sys\nsys.stderr.write('openjdk version \"21.0.0\"\\n')\n",
            encoding="utf-8",
        )
        java.chmod(0o755)
        self.runner = self.base / "runner.json"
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

    def save_config(self):
        self.runner.write_text(json.dumps(self.config), encoding="utf-8")

    def create_ci(self, name, tests=2, skipped=0, failure=False):
        path = self.repo / ".java-modernize" / name
        path.mkdir(parents=True, exist_ok=True)
        for stem in ("build", "unit", "integration", "dependencies"):
            (path / f"{stem}.log").write_text(f"{stem} result\n", encoding="utf-8")
        for suite in ("unit", "integration"):
            directory = path / suite
            directory.mkdir(exist_ok=True)
            items = "".join(
                f'<testcase name="case{i}">'
                + (
                    "<skipped/>"
                    if i < skipped
                    else "<failure/>"
                    if failure and i == skipped
                    else ""
                )
                + "</testcase>"
                for i in range(tests)
            )
            (directory / "TEST-fixture.xml").write_text(
                f'<testsuite tests="{tests}" failures="{int(failure)}" errors="0" '
                f'skipped="{skipped}">{items}</testsuite>',
                encoding="utf-8",
            )
        return path

    def record_args(self, directory, ci_run):
        return checks.argparse.Namespace(
            preflight=self.base / "preflight.json",
            runner=self.runner,
            override=[],
            ci_run=ci_run,
            build_log=f".java-modernize/{directory.name}/build.log",
            build_exit=0,
            unit_log=f".java-modernize/{directory.name}/unit.log",
            unit_exit=0,
            dependencies_log=f".java-modernize/{directory.name}/dependencies.log",
            dependencies_exit=0,
            unit_dir=f".java-modernize/{directory.name}/unit",
            integration_dir=f".java-modernize/{directory.name}/integration",
            integration_log=f".java-modernize/{directory.name}/integration.log",
            integration_exit=0,
        )

    def prepare(self):
        checks.write_result(
            self.base / "preflight.json", checks.preflight(self.repo, self.runner, [])
        )

    def test_preflight_pins_external_launcher_and_observed_jdk(self):
        prepared = checks.preflight(self.repo, self.runner, [])
        self.assertEqual(prepared["status"], "ready_for_build")
        self.assertEqual(prepared["java_major"], 21)
        self.assertEqual(prepared["secondary_build"], "unverified")
        self.assertEqual(prepared["private_dependencies"], "unverified_until_resolved")
        self.config["launcher"] = str(self.repo / "gradlew")
        self.save_config()
        with self.assertRaisesRegex(ValueError, "never a project wrapper"):
            checks.preflight(self.repo, self.runner, [])
        self.config["launcher"] = str(self.launcher)
        self.config["launcher_sha256"] = "0" * 64
        self.save_config()
        with self.assertRaisesRegex(ValueError, "checksum changed"):
            checks.preflight(self.repo, self.runner, [])
        self.config["launcher_sha256"] = checks.sha256(self.launcher)
        self.config["java_sha256"] = "0" * 64
        self.save_config()
        with self.assertRaisesRegex(ValueError, "Java executable checksum changed"):
            checks.preflight(self.repo, self.runner, [])

    def test_nested_project_uses_destination_repository_workflow_and_name(self):
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        project = self.repo / "doc-management"
        project.mkdir()
        for name in ("build.gradle", "pom.xml", ".java-modernize.json"):
            (self.repo / name).rename(project / name)
        prepared = checks.preflight(project, self.runner, [])
        self.assertEqual(prepared["repository"], "app")
        self.assertEqual(prepared["ci_workflow"], ".github/workflows/build.yml")
        self.assertEqual(prepared["status"], "ready_for_build")
        self.repo = project
        self.prepare()
        path = self.create_ci("nested")
        result = checks.record(project, self.record_args(path, "run-nested"))
        self.assertEqual(result["repository"], "app")
        self.assertEqual(result["status"], "passed")

    def test_preflight_rejects_wrong_jdk_and_mismatched_ci(self):
        self.config["java_major"] = 17
        self.save_config()
        with self.assertRaisesRegex(ValueError, "Java runtime mismatch"):
            checks.preflight(self.repo, self.runner, [])
        self.config["java_major"] = 21
        self.save_config()
        (self.repo / ".github/workflows/build.yml").write_text("run: ./mvnw test\n")
        with self.assertRaisesRegex(ValueError, "not present in the named CI"):
            checks.preflight(self.repo, self.runner, [])

    def test_maven_requires_explicit_launcher_and_ci_selection(self):
        maven = self.base / "tools/mvn"
        maven.write_text("#!/usr/bin/env python3\nprint('fake maven')\n")
        maven.chmod(0o755)
        self.config.update(
            build_tool="maven",
            launcher=str(maven),
            launcher_sha256=checks.sha256(maven),
        )
        self.save_config()
        with self.assertRaisesRegex(ValueError, "not present in the named CI"):
            checks.preflight(self.repo, self.runner, [])
        (self.repo / ".github/workflows/build.yml").write_text("run: mvn -B test\n")
        prepared = checks.preflight(self.repo, self.runner, [])
        self.assertEqual(prepared["build_tool"], "maven")
        self.assertEqual(prepared["secondary_build"], "unverified")

    def test_junit_namespaces_and_invalid_reports(self):
        folder = self.repo / "reports"
        folder.mkdir()
        report = folder / "TEST-fixture.xml"
        shutil.copyfile(FIXTURES / "TEST-namespaced.xml", report)
        self.assertEqual(
            checks.junit_counts(self.repo, "reports")["counts"],
            {"tests": 2, "failures": 0, "errors": 0, "skipped": 1},
        )
        report.write_text('<testsuite tests="10"><testcase name="a"/></testsuite>')
        with self.assertRaisesRegex(ValueError, "contradicts"):
            checks.junit_counts(self.repo, "reports")
        report.write_text('<!DOCTYPE x [<!ENTITY a "hello">]><testsuite/>')
        with self.assertRaisesRegex(ValueError, "DTD/entity"):
            checks.junit_counts(self.repo, "reports")
        report.write_text(
            '<testsuite tests="1" skipped="1"><testcase name="case">'
            "<skipped/></testcase></testsuite>"
        )
        with self.assertRaisesRegex(ValueError, "no executed tests"):
            checks.junit_counts(self.repo, "reports")
        report.unlink()
        report.symlink_to(FIXTURES / "TEST-namespaced.xml")
        with self.assertRaisesRegex(ValueError, "not a regular file"):
            checks.junit_counts(self.repo, "reports")

    def test_records_failures_missing_integration_and_stale_preflight(self):
        self.prepare()
        directory = self.create_ci("base")
        args = self.record_args(directory, "ci-base")
        result = checks.record(self.repo, args)
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["checks"]["unit"]["counts"]["tests"], 2)
        args.integration_dir = None
        self.assertIn(
            "integration test results not supplied",
            checks.record(self.repo, args)["blockers"],
        )
        args.integration_dir = ".java-modernize/base/integration"
        args.build_exit = 1
        self.assertIn(
            "compile/build exited 1", checks.record(self.repo, args)["blockers"]
        )
        args.build_exit = 0
        (self.repo / "build.gradle").write_text("plugins { id 'java-library' }\n")
        with self.assertRaisesRegex(ValueError, "changed since preflight"):
            checks.record(self.repo, args)

    def test_record_rejects_zero_tests_and_hash_drift(self):
        self.prepare()
        directory = self.create_ci("base", tests=0)
        args = self.record_args(directory, "ci-base")
        self.assertIn(
            "no executed tests", " ".join(checks.record(self.repo, args)["blockers"])
        )
        self.create_ci("base", tests=2)
        self.launcher.write_text("#!/usr/bin/env python3\nprint('changed')\n")
        with self.assertRaisesRegex(ValueError, "checksum changed"):
            checks.record(self.repo, args)

    def test_record_blocks_undiscovered_junit4_and_mixed_extensions(self):
        source = self.repo / "src/test/java/example/LegacyTest.java"
        source.parent.mkdir(parents=True)
        source.write_text(
            "package example;\nimport org.junit.Test;\n"
            "import org.junit.jupiter.api.extension.ExtendWith;\n"
            "@ExtendWith(SpringExtension.class)\n"
            "class LegacyTest {\n @Test void testCase() {}\n}\n",
            encoding="utf-8",
        )
        self.prepare()
        directory = self.create_ci("base")
        args = self.record_args(directory, "ci-base")
        result = checks.record(self.repo, args)
        self.assertIn("mixed JUnit 4 @Test", " ".join(result["blockers"]))
        self.assertIn("JUnit 4 test class absent", " ".join(result["blockers"]))

        report = directory / "unit/TEST-fixture.xml"
        report.write_text(
            '<testsuite tests="1"><testcase classname="example.LegacyTest" '
            'name="testCase"/></testsuite>',
            encoding="utf-8",
        )
        result = checks.record(self.repo, args)
        self.assertNotIn("class absent", " ".join(result["blockers"]))
        self.assertIn("mixed JUnit 4 @Test", " ".join(result["blockers"]))

        source.write_text(
            "package example;\nimport org.junit.jupiter.api.Test;\n"
            "@ExtendWith(SpringExtension.class)\n"
            "class LegacyTest {\n @Test void testCase() {}\n}\n",
            encoding="utf-8",
        )
        self.prepare()
        self.assertEqual(checks.record(self.repo, args)["status"], "passed")

    def test_record_accepts_discovered_pure_junit4_class(self):
        source = self.repo / "src/test/java/example/LegacyTest.java"
        source.parent.mkdir(parents=True)
        source.write_text(
            "package example;\nimport org.junit.Test;\n"
            "class LegacyTest {\n @Test public void works() {}\n}\n",
            encoding="utf-8",
        )
        self.prepare()
        directory = self.create_ci("base")
        args = self.record_args(directory, "ci-base")
        self.assertIn(
            "JUnit 4 test class absent",
            " ".join(checks.record(self.repo, args)["blockers"]),
        )
        report = directory / "unit/TEST-fixture.xml"
        report.write_text(
            '<testsuite tests="1"><testcase classname="example.LegacyTest" '
            'name="works"/></testsuite>',
            encoding="utf-8",
        )
        self.assertEqual(checks.record(self.repo, args)["status"], "passed")

    def test_comparison_rejects_test_loss_or_changed_artifacts(self):
        self.prepare()
        base = checks.record(
            self.repo, self.record_args(self.create_ci("base", tests=3), "ci-base")
        )
        target = checks.record(
            self.repo, self.record_args(self.create_ci("target", tests=2), "ci-target")
        )
        base_path, target_path = self.base / "base.json", self.base / "target.json"
        checks.write_result(base_path, base)
        checks.write_result(target_path, target)
        self.assertIn(
            "count decreased",
            " ".join(checks.compare(self.repo, base_path, target_path)["blockers"]),
        )
        target = checks.record(
            self.repo, self.record_args(self.create_ci("target", tests=3), "ci-target")
        )
        checks.write_result(target_path, target)
        self.assertEqual(
            checks.compare(self.repo, base_path, target_path)["status"], "passed"
        )
        missing = json.loads(json.dumps(target))
        missing["checks"]["unit"].pop("artifacts")
        checks.write_result(target_path, missing)
        self.assertIn(
            "no retained JUnit evidence",
            " ".join(checks.compare(self.repo, base_path, target_path)["blockers"]),
        )
        checks.write_result(target_path, target)
        replaced = self.repo / ".java-modernize/target/unit/TEST-fixture.xml"
        replaced.write_text(
            replaced.read_text().replace('name="case0"', 'name="replacement"')
        )
        target = checks.record(
            self.repo,
            self.record_args(self.repo / ".java-modernize/target", "ci-target"),
        )
        checks.write_result(target_path, target)
        self.assertIn(
            "test identities disappeared",
            " ".join(checks.compare(self.repo, base_path, target_path)["blockers"]),
        )
        (self.repo / ".java-modernize/base/build.log").write_text("tampered\n")
        self.assertIn(
            "evidence changed",
            " ".join(checks.compare(self.repo, base_path, target_path)["blockers"]),
        )

    def test_comparison_rejects_skipped_baseline_test_even_when_new_tests_replace_it(
        self,
    ):
        self.prepare()
        base_dir = self.create_ci("base", tests=2)
        target_dir = self.create_ci("target", tests=3)
        report = target_dir / "unit/TEST-fixture.xml"
        report.write_text(
            '<testsuite tests="3" skipped="1"><testcase name="case0"><skipped/></testcase>'
            '<testcase name="case1"/><testcase name="case2"/></testsuite>',
            encoding="utf-8",
        )
        base = checks.record(self.repo, self.record_args(base_dir, "ci-base"))
        target = checks.record(self.repo, self.record_args(target_dir, "ci-target"))
        self.assertEqual((base["status"], target["status"]), ("passed", "passed"))
        base_path, target_path = self.base / "base.json", self.base / "target.json"
        checks.write_result(base_path, base)
        checks.write_result(target_path, target)
        comparison = checks.compare(self.repo, base_path, target_path)
        self.assertEqual(comparison["status"], "blocked")
        self.assertIn(
            "previously executed tests became skipped", " ".join(comparison["blockers"])
        )
        base["checks"]["unit"].pop("case_outcomes")
        checks.write_result(base_path, base)
        self.assertIn(
            "testcase outcomes are missing",
            " ".join(checks.compare(self.repo, base_path, target_path)["blockers"]),
        )

    def test_blocked_comparison_cli_writes_machine_readable_result(self):
        self.prepare()
        base = checks.record(
            self.repo, self.record_args(self.create_ci("base"), "ci-base")
        )
        target_dir = self.create_ci("target", tests=0)
        target = checks.record(self.repo, self.record_args(target_dir, "ci-target"))
        before, after, output = (
            self.base / name for name in ("base.json", "target.json", "comparison.json")
        )
        checks.write_result(before, base)
        checks.write_result(after, target)
        with redirect_stdout(io.StringIO()):
            code = checks.main(
                [
                    "compare",
                    "--root",
                    str(self.repo),
                    "--baseline",
                    str(before),
                    "--target",
                    str(after),
                    "--output",
                    str(output),
                ]
            )
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(output.read_text())["status"], "blocked")
        self.assertTrue(json.loads(output.read_text())["blockers"])

    def test_fixture_compiles_and_runs_on_jdk21(self):
        javac = shutil.which("javac")
        java = shutil.which("java")
        self.assertIsNotNone(javac, "fixture needs a JDK with javac")
        self.assertIsNotNone(java)
        version = subprocess.run(
            [java, "-version"], capture_output=True, text=True, check=True
        )
        self.assertIn('version "21.', version.stderr + version.stdout)
        out = self.base / "classes"
        out.mkdir()
        subprocess.run(
            [javac, "--release", "21", "-d", str(out), str(FIXTURES / "Fixture.java")],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [java, "-cp", str(out), "Fixture"], check=True, capture_output=True
        )
        classfile = (out / "Fixture.class").read_bytes()
        self.assertEqual(classfile[:4], b"\xca\xfe\xba\xbe")
        self.assertEqual(int.from_bytes(classfile[6:8], "big"), 65)
        invalid = self.base / "Broken.java"
        invalid.write_text("class Broken { this is not Java; }\n", encoding="utf-8")
        failed = subprocess.run(
            [javac, "--release", "21", "-d", str(out), str(invalid)],
            capture_output=True,
        )
        self.assertNotEqual(failed.returncode, 0)


if __name__ == "__main__":
    unittest.main()
