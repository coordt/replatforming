"""Network-isolated tests for Gradle dependency lookups."""

import importlib.util
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.request import HTTPRedirectHandler

SCRIPT = Path(__file__).with_name("check-spring-enterprise-version.py")
SPEC = importlib.util.spec_from_file_location("spring_enterprise_check", SCRIPT)
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)
PRIVATE_REPO = "https://internal.example.test/maven"


class GradleLookupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.build = Path(self.temp.name) / "build.gradle"

    def run_report(self, text, *options, fetch, repo=PRIVATE_REPO):
        self.build.write_text(text, encoding="utf-8")
        output = io.StringIO()
        argv = [str(SCRIPT), "-g", str(self.build), *options]
        if repo is not None:
            argv.extend(("--repo", repo))
        with (
            patch.object(sys, "argv", argv),
            patch.object(checker, "fetch", side_effect=fetch),
            redirect_stdout(output),
        ):
            status = checker.main()
        return status, output.getvalue()

    def test_default_repo_is_the_private_enterprise_proxy(self):
        urls = []

        def fetch(url):
            urls.append(url)
            return 200, "<metadata><version>1.0.0</version></metadata>"

        status, _ = self.run_report(
            "dependencies { implementation 'com.example:internal-lib:1.0.0' }\n",
            fetch=fetch,
            repo=None,
        )
        self.assertEqual(status, 0)
        self.assertTrue(urls)
        self.assertTrue(
            all(url.startswith(checker.DEFAULT_REPO + "/") for url in urls), urls
        )

    def test_default_uses_only_private_repo_including_boot_bom(self):
        urls = []

        def fetch(url):
            urls.append(url)
            if url.endswith(".pom"):
                return (
                    200,
                    "<project><properties><internal.version>1.0.0</internal.version></properties></project>",
                )
            return (
                200,
                "<metadata><version>3.5.17</version><version>1.0.0</version></metadata>",
            )

        status, output = self.run_report(
            "plugins { id 'org.springframework.boot' version '3.5.17' }\n"
            "dependencies { implementation 'com.example:internal-lib:1.0.0' }\n",
            fetch=fetch,
        )
        self.assertEqual(status, 0)
        self.assertIn("LATEST (PRIVATE)", output)
        self.assertTrue(urls)
        self.assertTrue(all(url.startswith(PRIVATE_REPO + "/") for url in urls), urls)

    def test_default_uses_private_repo_for_cloud_compatibility_lookup(self):
        urls = []

        def fetch(url):
            urls.append(url)
            if url.endswith("maven-metadata.xml"):
                return 200, "<metadata><version>2024.1.0</version></metadata>"
            return (
                200,
                "<project><spring-cloud-commons.version>4.3.4</spring-cloud-commons.version></project>",
            )

        status, output = self.run_report(
            "dependencies { implementation 'org.springframework.cloud:spring-cloud-dependencies:2024.0.3' }\n",
            fetch=fetch,
        )
        self.assertEqual(status, 0)
        self.assertIn("needs Boot -", output)
        self.assertTrue(all(url.startswith(PRIVATE_REPO + "/") for url in urls), urls)

    def test_public_opt_in_queries_public_repositories(self):
        urls = []

        def fetch(url):
            urls.append(url)
            if url.endswith(".pom"):
                return 200, "<project/>"
            return (
                200,
                "<metadata><version>3.5.17</version><version>1.0.0</version></metadata>",
            )

        status, output = self.run_report(
            "plugins { id 'org.springframework.boot' version '3.5.17' }\n"
            "dependencies { implementation 'com.example:internal-lib:1.0.0' }\n",
            "--public",
            fetch=fetch,
        )
        self.assertEqual(status, 0)
        self.assertIn("LATEST (PUBLIC)", output)
        self.assertTrue(any(url.startswith(checker.CENTRAL_REPO + "/") for url in urls))
        self.assertTrue(
            any(url.startswith(checker.GRADLE_PLUGIN_REPO + "/") for url in urls)
        )
        self.assertTrue(any(url.startswith(PRIVATE_REPO + "/") for url in urls))

    def test_missing_metadata_is_an_error_not_an_up_to_date_result(self):
        for code, message in ((404, "not found in repository"), (500, "lookup failed")):
            with self.subTest(code=code):
                status, output = self.run_report(
                    "dependencies { implementation 'com.example:internal-lib:1.0.0' }\n",
                    fetch=lambda url: (code, ""),
                )
                self.assertEqual(status, 3)
                self.assertIn(message, output)
                self.assertNotIn("up to date", output)

    def test_netrc_credentials_are_not_forwarded_on_redirect(self):
        requests = []
        response = Mock()
        response.status = 200
        response.read.return_value = b"ok"
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=None)

        def urlopen(request, **_):
            requests.append(request)
            return response

        with (
            patch.object(
                checker.netrc,
                "netrc",
                return_value=Mock(
                    authenticators=Mock(return_value=("user", None, "password"))
                ),
            ),
            patch.object(checker.urllib.request, "urlopen", side_effect=urlopen),
        ):
            self.assertEqual(checker.fetch(PRIVATE_REPO + "/metadata"), (200, "ok"))

        request = requests[0]
        self.assertIn("Authorization", request.unredirected_hdrs)
        redirected = HTTPRedirectHandler().redirect_request(
            request, None, 302, "Found", {}, "https://other.example.test/metadata"
        )
        self.assertFalse(redirected.has_header("Authorization"))

    def test_comments_are_masked_but_url_strings_remain_intact(self):
        entries, _ = checker.parse_gradle(
            "repositories { maven { url 'https://internal.example.test/repo' } }\n"
            "/* implementation 'com.example:lib:0.1.0' */\n"
            "dependencies { // implementation 'com.example:lib:0.2.0'\n"
            "  implementation 'com.example:lib:1.0.0' /* implementation 'com.example:bad:1.0.0' */\n"
            "}\n"
        )
        self.assertEqual(
            [(e["name"], e["version"]) for e in entries], [("lib", "1.0.0")]
        )

    def test_def_variable_and_map_notation_are_reported(self):
        urls = []

        def fetch(url):
            urls.append(url)
            return (
                200,
                "<metadata><version>1.0.0</version><version>1.0.1</version></metadata>",
            )

        status, output = self.run_report(
            "def libraryVersion = '1.0.0'\n"
            "dependencies { implementation group: 'com.example', name: 'internal-lib', "
            'version: "${libraryVersion}" }\n',
            fetch=fetch,
        )
        self.assertEqual(status, 1)
        self.assertIn("bump to 1.0.1", output)
        self.assertTrue(any("com/example/internal-lib/" in url for url in urls))

    def test_set_variable_in_maven_bom_is_resolved(self):
        entries, _ = checker.parse_gradle(
            "ext { set('springBootVersion', '3.5.17') }\n"
            "dependencyManagement { imports { mavenBom "
            '"org.springframework.boot:spring-boot-dependencies:${springBootVersion}" } }\n'
        )
        self.assertEqual(entries[0]["version"], "3.5.17")

    def test_boot_plugin_alone_does_not_manage_dependencies(self):
        urls = []

        def fetch(url):
            urls.append(url)
            if url.endswith(".pom"):
                return 200, self.boot_bom_pom()
            return (
                200,
                "<metadata><version>3.5.17</version><version>1.0.0</version></metadata>",
            )

        status, output = self.run_report(
            "plugins { id 'org.springframework.boot' version '3.5.17' }\n"
            "dependencies { implementation 'com.example:internal-lib:1.0.0' }\n",
            fetch=fetch,
        )
        self.assertEqual(status, 0)
        self.assertNotIn("drop version", output)
        self.assertFalse(any(url.endswith(".pom") for url in urls))

    @staticmethod
    def boot_bom_pom():
        return (
            "<project><properties><internal.version>1.0.0</internal.version></properties>"
            "<dependency><groupId>com.example</groupId><artifactId>internal-lib</artifactId>"
            "<version>${internal.version}</version></dependency></project>"
        )

    def test_managed_dependency_but_not_bom_import_can_drop_version(self):
        def fetch(url):
            if url.endswith(".pom"):
                return 200, self.boot_bom_pom()
            return (
                200,
                "<metadata><version>3.5.17</version><version>1.0.0</version></metadata>",
            )

        status, output = self.run_report(
            "plugins { id 'org.springframework.boot' version '3.5.17'\n"
            "id 'io.spring.dependency-management' version '1.1.7' }\n"
            "dependencyManagement { imports { mavenBom 'org.springframework.boot:"
            "spring-boot-dependencies:3.5.17' } }\n"
            "dependencies { implementation 'com.example:internal-lib:1.0.0' }\n",
            fetch=fetch,
        )
        self.assertEqual(status, 1)
        self.assertIn("drop version (Boot 3.5.17 manages 1.0.0)", output)
        self.assertIn("org.springframework.boot:spring-boot-dependencies", output)
        self.assertNotIn("drop version (Boot 3.5.17 manages 3.5.17)", output)

    def test_explicit_import_version_used_without_boot_plugin(self):
        urls = []

        def fetch(url):
            urls.append(url)
            if url.endswith(".pom"):
                return 200, self.boot_bom_pom()
            return (
                200,
                "<metadata><version>3.5.17</version><version>1.0.0</version></metadata>",
            )

        status, output = self.run_report(
            "plugins { id 'io.spring.dependency-management' version '1.1.7' }\n"
            "dependencyManagement { imports { mavenBom 'org.springframework.boot:"
            "spring-boot-dependencies:3.5.17' } }\n"
            "dependencies { implementation 'com.example:internal-lib:1.0.0' }\n",
            fetch=fetch,
        )
        self.assertEqual(status, 1)
        self.assertIn("drop version", output)
        self.assertTrue(any("/spring-boot-dependencies/3.5.17/" in url for url in urls))

    def test_managed_bom_import_keeps_required_version(self):
        def fetch(url):
            if url.endswith(".pom"):
                return 200, self.boot_bom_pom()
            return (
                200,
                "<metadata><version>3.5.17</version><version>1.0.0</version></metadata>",
            )

        status, output = self.run_report(
            "plugins { id 'org.springframework.boot' version '3.5.17'\n"
            "id 'io.spring.dependency-management' version '1.1.7' }\n"
            "dependencyManagement { imports { mavenBom 'com.example:internal-lib:1.0.0' } }\n",
            fetch=fetch,
        )
        self.assertEqual(status, 0)
        self.assertNotIn("drop version", output)
        self.assertIn("com.example:internal-lib", output)

    def test_mismatched_import_and_plugin_versions_do_not_advise_removal(self):
        urls = []

        def fetch(url):
            urls.append(url)
            return 200, "<metadata><version>3.5.16</version><version>3.5.17</version>"
            "<version>1.0.0</version></metadata>"

        status, output = self.run_report(
            "plugins { id 'org.springframework.boot' version '3.5.16'\n"
            "id 'io.spring.dependency-management' version '1.1.7' }\n"
            "dependencyManagement { imports { mavenBom 'org.springframework.boot:"
            "spring-boot-dependencies:3.5.17' } }\n"
            "dependencies { implementation 'com.example:internal-lib:1.0.0' }\n",
            fetch=fetch,
        )
        self.assertEqual(status, 1)
        self.assertNotIn("drop version", output)
        self.assertFalse(any(url.endswith(".pom") for url in urls))


if __name__ == "__main__":
    unittest.main()
