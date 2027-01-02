"""Network-isolated tests for Spring Enterprise and Gradle dependency lookups."""

from urllib.request import HTTPRedirectHandler

import pytest
from click.testing import CliRunner

from java_renew import spring
from java_renew.cli import cli

PRIVATE_REPO = "https://internal.example.test/maven"
METADATA = "<metadata><version>3.5.17</version><version>1.0.0</version></metadata>"
BOOT_BOM = (
    "<project><properties><internal.version>1.0.0</internal.version></properties>"
    "<dependency><groupId>com.example</groupId><artifactId>internal-lib</artifactId>"
    "<version>${internal.version}</version></dependency></project>"
)
BOOT_PLUGIN = "plugins { id 'org.springframework.boot' version '3.5.17' }\n"
MANAGEMENT = (
    "plugins { id 'org.springframework.boot' version '3.5.17'\n"
    "id 'io.spring.dependency-management' version '1.1.7' }\n"
)
BOM_IMPORT = (
    "dependencyManagement { imports { mavenBom 'org.springframework.boot:spring-boot-dependencies:3.5.17' } }\n"
)
INTERNAL_LIB = "dependencies { implementation 'com.example:internal-lib:1.0.0' }\n"


@pytest.fixture
def report(tmp_path, monkeypatch):
    """Run `spring-enterprise-version -g` on build text with a fake `fetch`; return (urls, status, output)."""

    def run(text, *options, fetch, repo=PRIVATE_REPO):
        urls = []

        def recording(url):
            urls.append(url)
            return fetch(url)

        build = tmp_path / "build.gradle"
        build.write_text(text, encoding="utf-8")
        monkeypatch.setattr(spring, "fetch", recording)
        argv = ["spring-enterprise-version", "-g", str(build), *options]
        if repo is not None:
            argv += ["--repo", repo]
        result = CliRunner().invoke(cli, argv)
        return urls, result.exit_code, result.output

    return run


def test_default_repo_is_the_private_enterprise_proxy(report):
    """Without --repo, every lookup goes to the enterprise proxy."""
    urls, status, _ = report(
        INTERNAL_LIB, fetch=lambda url: (200, "<metadata><version>1.0.0</version></metadata>"), repo=None
    )

    assert status == 0
    assert urls
    assert all(url.startswith(spring.DEFAULT_REPO + "/") for url in urls), urls


def test_default_uses_only_private_repo_including_boot_bom(report):
    """The private repository serves metadata and the Boot BOM; nothing public is queried."""

    def fetch(url):
        if url.endswith(".pom"):
            return 200, "<project><properties><internal.version>1.0.0</internal.version></properties></project>"
        return 200, METADATA

    urls, status, output = report(BOOT_PLUGIN + INTERNAL_LIB, fetch=fetch)

    assert status == 0
    assert "LATEST (PRIVATE)" in output
    assert all(url.startswith(PRIVATE_REPO + "/") for url in urls), urls


def test_default_uses_private_repo_for_cloud_compatibility_lookup(report):
    """Spring Cloud train lookups stay on the private repository."""

    def fetch(url):
        if url.endswith("maven-metadata.xml"):
            return 200, "<metadata><version>2024.1.0</version></metadata>"
        return 200, "<project><spring-cloud-commons.version>4.3.4</spring-cloud-commons.version></project>"

    urls, status, output = report(
        "dependencies { implementation 'org.springframework.cloud:spring-cloud-dependencies:2024.0.3' }\n", fetch=fetch
    )

    assert status == 0
    assert "needs Boot -" in output
    assert all(url.startswith(PRIVATE_REPO + "/") for url in urls), urls


def test_public_opt_in_queries_public_repositories(report):
    """--public adds Maven Central and the Gradle plugin portal."""
    urls, status, output = report(
        BOOT_PLUGIN + INTERNAL_LIB,
        "--public",
        fetch=lambda url: (200, "<project/>" if url.endswith(".pom") else METADATA),
    )

    assert status == 0
    assert "LATEST (PUBLIC)" in output
    assert any(url.startswith(spring.CENTRAL_REPO + "/") for url in urls)
    assert any(url.startswith(spring.GRADLE_PLUGIN_REPO + "/") for url in urls)
    assert any(url.startswith(PRIVATE_REPO + "/") for url in urls)


@pytest.mark.parametrize(("code", "message"), [(404, "not found in repository"), (500, "lookup failed")])
def test_missing_metadata_is_an_error_not_an_up_to_date_result(report, code, message):
    """A 404 or 5xx yields exit 3 and never says 'up to date'."""
    _, status, output = report(INTERNAL_LIB, fetch=lambda url: (code, ""))

    assert status == 3
    assert message in output
    assert "up to date" not in output


def test_netrc_credentials_are_not_forwarded_on_redirect(monkeypatch):
    """Basic auth from ~/.netrc is attached unredirected, so a redirect drops it."""
    requests = []

    class Response:
        status = 200

        def read(self):
            return b"ok"

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

    class Netrc:
        def authenticators(self, _):
            return ("user", None, "password")

    def urlopen(request, **_):
        requests.append(request)
        return Response()

    monkeypatch.setattr(spring.netrc, "netrc", Netrc)
    monkeypatch.setattr(spring.urllib.request, "urlopen", urlopen)

    assert spring.fetch(PRIVATE_REPO + "/metadata") == (200, "ok")

    request = requests[0]
    assert "Authorization" in request.unredirected_hdrs
    redirected = HTTPRedirectHandler().redirect_request(
        request, None, 302, "Found", {}, "https://other.example.test/metadata"
    )
    assert not redirected.has_header("Authorization")


def test_comments_are_masked_but_url_strings_remain_intact():
    """Commented-out dependencies are ignored; comment markers inside strings are not comments."""
    entries, _ = spring.parse_gradle(
        "repositories { maven { url 'https://internal.example.test/repo' } }\n"
        "/* implementation 'com.example:lib:0.1.0' */\n"
        "dependencies { // implementation 'com.example:lib:0.2.0'\n"
        "  implementation 'com.example:lib:1.0.0' /* implementation 'com.example:bad:1.0.0' */\n"
        "}\n"
    )

    assert [(e["name"], e["version"]) for e in entries] == [("lib", "1.0.0")]


def test_def_variable_and_map_notation_are_reported(report):
    """A `def` variable inside map notation is resolved and a newer patch is suggested."""
    urls, status, output = report(
        "def libraryVersion = '1.0.0'\n"
        "dependencies { implementation group: 'com.example', name: 'internal-lib', "
        'version: "${libraryVersion}" }\n',
        fetch=lambda url: (200, "<metadata><version>1.0.0</version><version>1.0.1</version></metadata>"),
    )

    assert status == 1
    assert "bump to 1.0.1" in output
    assert any("com/example/internal-lib/" in url for url in urls)


def test_set_variable_in_maven_bom_is_resolved():
    """`set('x', 'v')` variables substitute into a BOM coordinate."""
    entries, _ = spring.parse_gradle(
        "ext { set('springBootVersion', '3.5.17') }\n"
        "dependencyManagement { imports { mavenBom "
        '"org.springframework.boot:spring-boot-dependencies:${springBootVersion}" } }\n'
    )

    assert entries[0]["version"] == "3.5.17"


def boot_fetch(url):
    """Serve the Boot BOM for POMs and the version metadata otherwise."""
    return (200, BOOT_BOM) if url.endswith(".pom") else (200, METADATA)


def test_boot_plugin_alone_does_not_manage_dependencies(report):
    """Without the dependency-management plugin no BOM is fetched and nothing is advised for removal."""
    urls, status, output = report(BOOT_PLUGIN + INTERNAL_LIB, fetch=boot_fetch)

    assert status == 0
    assert "drop version" not in output
    assert not any(url.endswith(".pom") for url in urls)


def test_managed_dependency_but_not_bom_import_can_drop_version(report):
    """A Boot-managed dependency version is redundant, but the BOM import's own version is kept."""
    _, status, output = report(MANAGEMENT + BOM_IMPORT + INTERNAL_LIB, fetch=boot_fetch)

    assert status == 1
    assert "drop version (Boot 3.5.17 manages 1.0.0)" in output
    assert "org.springframework.boot:spring-boot-dependencies" in output
    assert "drop version (Boot 3.5.17 manages 3.5.17)" not in output


def test_explicit_import_version_used_without_boot_plugin(report):
    """An explicit BOM import version selects the Boot BOM."""
    urls, status, output = report(
        "plugins { id 'io.spring.dependency-management' version '1.1.7' }\n" + BOM_IMPORT + INTERNAL_LIB,
        fetch=boot_fetch,
    )

    assert status == 1
    assert "drop version" in output
    assert any("/spring-boot-dependencies/3.5.17/" in url for url in urls)


def test_managed_bom_import_keeps_required_version(report):
    """A BOM import is never reported as removable."""
    _, status, output = report(
        MANAGEMENT + "dependencyManagement { imports { mavenBom 'com.example:internal-lib:1.0.0' } }\n",
        fetch=boot_fetch,
    )

    assert status == 0
    assert "drop version" not in output
    assert "com.example:internal-lib" in output


def test_mismatched_import_and_plugin_versions_do_not_advise_removal(report):
    """Differing Boot plugin and BOM versions make the managing BOM ambiguous."""
    meta = "<metadata><version>3.5.16</version><version>3.5.17</version><version>1.0.0</version></metadata>"
    urls, status, output = report(
        MANAGEMENT.replace("3.5.17", "3.5.16") + BOM_IMPORT + INTERNAL_LIB, fetch=lambda url: (200, meta)
    )

    assert status == 1
    assert "drop version" not in output
    assert not any(url.endswith(".pom") for url in urls)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "\x00\x01 not gradle",
        "dependencies { implementation 'unterminated",
        "/* unterminated",
        "'''",
        "id 'x' version",
    ],
)
def test_malformed_gradle_text_is_tolerated(text):
    """Garbage or truncated build text yields no entries rather than an exception."""
    entries, managed = spring.parse_gradle(text)

    assert entries == []
    assert managed is False


def test_unreadable_gradle_file_exits_2(tmp_path):
    """A non-UTF-8 or missing build file is a clean exit 2."""
    bad = tmp_path / "build.gradle"
    bad.write_bytes(b"\xff\xfe\x00bad")

    for path in (bad, tmp_path / "missing.gradle"):
        result = CliRunner().invoke(cli, ["spring-enterprise-version", "-g", str(path)])
        assert result.exit_code == 2, path


@pytest.mark.parametrize("body", ["", "<not-xml", "<metadata/>", "\x00\x01"])
def test_malformed_repository_metadata_lists_no_versions(monkeypatch, body):
    """Metadata that is not Maven metadata means no versions, not a crash."""
    monkeypatch.setattr(spring, "fetch", lambda url: (200, body))

    assert spring.list_versions(PRIVATE_REPO, "com/example/lib") == []


def test_check_reports_availability_and_exit_code(monkeypatch):
    """A version present is AVAILABLE (exit 0); an absent one is MISSING with the newest known (exit 1)."""

    def fetch(url):
        if url.endswith("3.5.17.pom"):
            return 200, ""
        if url.endswith(".pom"):
            return 404, ""
        return 200, "<metadata><version>3.5.1</version><version>3.5.2</version></metadata>"

    monkeypatch.setattr(spring, "fetch", fetch)

    ok = CliRunner().invoke(
        cli, ["spring-enterprise-version", "--repo", PRIVATE_REPO, "org.springframework:x", "3.5.17"]
    )
    missing = CliRunner().invoke(
        cli, ["spring-enterprise-version", "--repo", PRIVATE_REPO, "org.springframework:x", "3.5.99"]
    )

    assert ok.exit_code == 0
    assert "AVAILABLE" in ok.output
    assert missing.exit_code == 1
    assert "MISSING" in missing.output
    assert "(newest 3.5.x: 3.5.2)" in missing.output


def test_an_enterprise_only_patch_counts_as_a_bump(tmp_path, monkeypatch, capsys):
    """With --public, a newer patch only the enterprise repository has still exits 1."""
    gradle = tmp_path / "build.gradle"
    gradle.write_text("implementation 'org.springframework:spring-core:6.1.14'\n")
    monkeypatch.setattr(
        spring,
        "list_versions",
        lambda repo, path: ["6.1.14", "6.1.20"] if repo == PRIVATE_REPO else ["6.1.14"],
    )

    status = spring.gradle_report(spring.Options(repo=PRIVATE_REPO, gradle=str(gradle), public=True))

    assert status == 1
    assert "1 pinned version(s) can be bumped" in capsys.readouterr().out
