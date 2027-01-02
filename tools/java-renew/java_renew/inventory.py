"""Offline, read-only inventory of a Java project: file fingerprints plus lexical hazard findings."""

import hashlib
import json
import os
import re
import stat
import xml.etree.ElementTree as ET  # ruff: ignore[suspicious-xml-etree-import] -- inputs with a DTD are rejected before parsing
from contextlib import contextmanager
from pathlib import Path
from typing import IO, TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Generator

HARD_EXCLUDES = {".git", ".hg", ".svn", ".aws", ".ssh", ".codex", ".agents"}
DEFAULT_EXCLUDE_DIRS = (
    "target",
    "build",
    ".gradle",
    ".m2",
    "__pycache__",
    "node_modules",
    "vendor",
    ".idea",
    ".venv",
)
MAX_FILE_BYTES = 1024 * 1024
MAX_FILES = 50000
MAX_JSON_BYTES = 16 * 1024 * 1024
SUFFIXES = {
    ".java", ".xml", ".gradle", ".kts", ".kt", ".groovy", ".scala", ".sbt", ".toml", ".properties", ".yml",
    ".yaml", ".sh", ".bat", ".cmd", ".ps1", ".conf", ".config", ".cfg", ".json", ".mf", ".dockerfile",
    ".lockfile", ".lock", ".sql", ".jsp", ".jspx", ".tag", ".tld", ".xhtml", ".fxml", ".wsdl", ".xsd",
}  # fmt: skip
NAMES = {"Dockerfile", "Jenkinsfile", "Makefile", ".java-version", ".tool-versions", ".sdkmanrc", "mvnw", "gradlew"}
GRADLE_FILES = {"build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"}
JAVA_PROPERTIES = {"java.version", "maven.compiler.source", "maven.compiler.target", "maven.compiler.release"}
# One finding per rule per file. These are review hints, never proof of incompatibility.
RULES = [
    (
        "internal-api",
        "high",
        r"\b(?:sun\.misc|sun\.reflect|jdk\.internal|com\.sun\.(?:tools|image|xml\.internal))\b",
        "Replace unsupported internals; inspect the dependency owning each call.",
    ),
    (
        "deep-reflection",
        "high",
        r"setAccessible\s*\(|--add-(?:opens|exports)|--illegal-access",
        "Test strong encapsulation; replace reflection before adding temporary module flags.",
    ),
    (
        "removed-javaee",
        "high",
        r"\bjavax\.(?:xml\.(?:bind|ws|soap)|activation|annotation(?!\.processing\b)|jws)\b|\borg\.omg\b",
        "Review modules removed from the JDK; select API and implementation matching the framework namespace.",
    ),
    (
        "jakarta-boundary",
        "medium",
        r"\b(?:javax|jakarta)\.(?:servlet|websocket|persistence|validation|transaction(?!\.xa\b)|inject|enterprise|ws\.rs)\b",
        "Align framework, application server, API, provider, and generated code namespaces.",
    ),
    (
        "security-manager",
        "high",
        r"\b(?:SecurityManager|setSecurityManager|AccessController)\b|java\.security\.manager",
        "Review reliance on the security sandbox; Security Manager is disabled in Java 24+.",
    ),
    (
        "removed-engine",
        "high",
        r"\b(?:nashorn|Pack200|rmic|javaws|appletviewer)\b|getEngineByName\s*\(",
        "Replace removed engines or deployment tools and validate embedded scripts.",
    ),
    (
        "javafx",
        "medium",
        r"\bjavafx\.",
        "Provide a compatible standalone JavaFX distribution and platform-native modules.",
    ),
    (
        "jdk-layout",
        "high",
        r"(?:rt|tools)\.jar|java\.ext\.dirs|java\.endorsed\.dirs|BootClassLoader|URLClassLoader",
        "Remove JDK 8 image/classloader assumptions; test custom loaders and packaging.",
    ),
    (
        "obsolete-jvm-flags",
        "high",
        r"UseConcMarkSweepGC|UseParNewGC|(?:Max)?PermSize|PrintGCDetails|Xloggc|AggressiveOpts|UseBiasedLocking",
        "Verify startup flags against the actual target JVM and replace removed GC/logging options.",
    ),
    (
        "encoding-locale",
        "medium",
        r"FileReader\s*\(|FileWriter\s*\(|getBytes\s*\(\s*\)|new\s+String\s*\(|java\.locale\.providers|file\.encoding|SimpleDateFormat",
        "Test explicit encodings, CLDR formatting, time zones, and persisted text contracts.",
    ),
    (
        "native-access",
        "medium",
        r"System\.load(?:Library)?\s*\(|\b(?:JNI|JNA)\b|--enable-native-access|sun\.misc\.Unsafe",
        "Validate native architecture, restricted access warnings, and vendor compatibility.",
    ),
    (
        "agents",
        "medium",
        r"-javaagent:|ByteBuddyAgent|mockito-inline|EnableDynamicAgentLoading|VirtualMachine\.attach",
        "Verify agent classfile support and attachment behavior; test startup agent configuration.",
    ),
    (
        "annotation-processing",
        "medium",
        r"\b(?:lombok|mapstruct|querydsl|errorprone|annotationProcessor|kapt)\b",
        "Declare processors explicitly; Java 23+ no longer implicitly discovers them as before.",
    ),
    (
        "bytecode-tooling",
        "medium",
        r"\b(?:jacoco|byte-buddy|cglib|javassist|powermock|groovy|org\.ow2\.asm)\b",
        "Verify compiler/runtime support, including classfile major 69 for Java 25.",
    ),
    (
        "dependency-platform",
        "medium",
        r"spring-boot|hibernate|quarkus|micronaut|io\.netty|slf4j|log4j|flyway|liquibase",
        "Resolve the platform BOM and supported dependency combination before choosing versions.",
    ),
    (
        "tests-disabled",
        "high",
        r"maven\.test\.skip|skipTests|failIfNoTests|ignoreFailures|exclude.*[Tt]est",
        "Review skipped tests and discovery; a successful build can execute zero tests.",
    ),
    (
        "legacy-java-config",
        "medium",
        r"(?:VERSION_1_8|JavaVersion\.VERSION_1_8|java-version:\s*['\"]?8\b|(?:source|target|release)>1?\.?8<|java\.version>1?\.?8<)",
        "Reconcile build launcher, compiler release, test launcher, CI, and runtime Java versions.",
    ),
    (
        "preview",
        "medium",
        r"--enable-preview",
        "Preview bytecode requires the matching JDK release and flags at compile, test, and runtime.",
    ),
]

COMPILED_RULES = [(key, level, re.compile(pattern, re.IGNORECASE), message) for key, level, pattern, message in RULES]


def digest(value: object) -> str:
    """Return the SHA-256 of a canonical JSON encoding of `value`."""
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    ).hexdigest()


@contextmanager
def open_regular(path: Path) -> Generator[IO[bytes]]:
    """Open a regular file for binary reading, rejecting symlinks and special files, even if swapped during open.

    Args:
        path: The file to open.

    Yields:
        IO[bytes]: The open binary stream.

    Raises:
        ValueError: If the path is a symlink or not a regular file.
    """
    path = Path(path)
    if path.is_symlink():
        raise ValueError("symlink file is unsupported")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    descriptor = os.open(path, flags)
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode) or path.is_symlink():
            raise ValueError("expected a regular file")
        stream = os.fdopen(descriptor, "rb")
    except BaseException:
        os.close(descriptor)
        raise
    with stream:
        yield stream


def _no_duplicates(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in items:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _non_finite(_: str) -> None:
    raise ValueError("non-finite JSON number")


def load_json(path: Path) -> Any:
    """Load a bounded JSON file, rejecting duplicate keys and non-finite numbers.

    Args:
        path: The JSON file.

    Returns:
        The decoded value.

    Raises:
        ValueError: If the file is too large or the JSON is invalid.
    """
    with open_regular(path) as stream:
        data = stream.read(MAX_JSON_BYTES + 1)
    if len(data) > MAX_JSON_BYTES:
        raise ValueError("JSON input exceeds 16 MiB limit")
    return json.loads(data.decode("utf-8"), object_pairs_hook=_no_duplicates, parse_constant=_non_finite)


def text_candidate(path: Path) -> bool:
    """Tell whether `path` is a file type worth scanning for hazards."""
    return path.suffix.lower() in SUFFIXES or path.name in NAMES or path.name.startswith("Dockerfile.")


def kind(path: Path) -> str:
    """Classify a file as a build descriptor, source, configuration or resource."""
    if path.name == "pom.xml":
        return "maven"
    if path.name in GRADLE_FILES:
        return "gradle"
    if path.name == "build.xml":
        return "ant"
    if path.suffix == ".sbt":
        return "sbt"
    if path.suffix in {".java", ".kt", ".scala", ".groovy"}:
        return "source"
    return "configuration" if text_candidate(path) else "resource"


def pom_metadata(content: str) -> dict[str, Any]:
    """Extract declared coordinates, modules and Java properties without resolving anything.

    Args:
        content: POM text.

    Returns:
        The declared coordinates, modules and Java version properties.

    Raises:
        ValueError: If the POM declares a DTD or entity.
    """
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", content, re.IGNORECASE):
        raise ValueError("XML DTD/entity declarations are unsupported")
    tree = ET.fromstring(content)  # ruff: ignore[suspicious-xml-element-tree-usage] -- DTD and entity declarations are rejected above
    for element in tree.iter():
        element.tag = element.tag.rsplit("}", 1)[-1]
    coordinates = [
        {
            "kind": element.tag,
            **{
                key: (element.findtext(key) or "").strip()
                for key in ("groupId", "artifactId", "version", "scope", "type")
            },
        }
        for element in tree.iter()
        if element.tag in {"dependency", "plugin", "parent"}
    ]
    properties = tree.find("properties")
    return {
        "declared_coordinates": coordinates,
        "modules": [item.text or "" for item in tree.findall("./modules/module")],
        "java_properties": {item.tag: item.text or "" for item in properties if item.tag in JAVA_PROPERTIES}
        if properties is not None
        else {},
    }


def _hash_stream(stream: IO[bytes]) -> tuple[str, int]:
    """Return the SHA-256 and size of a stream of any length, read in chunks."""
    hasher, size = hashlib.sha256(), 0
    while chunk := stream.read(MAX_FILE_BYTES):
        hasher.update(chunk)
        size += len(chunk)
    return hasher.hexdigest(), size


def _scan_file(path: Path, relative: str, files: list[dict[str, Any]], findings: list[dict[str, Any]]) -> None:
    """Fingerprint one file into `files` and add hazard findings for text candidates to `findings`."""
    with open_regular(path) as stream:
        info = os.fstat(stream.fileno())
        if text_candidate(path):  # only scanned files are held in memory, so only they have a limit
            data = stream.read(MAX_FILE_BYTES + 1)
            if len(data) > MAX_FILE_BYTES:
                raise ValueError("file size limit exceeded during read")
            sha, size = hashlib.sha256(data).hexdigest(), len(data)
        else:
            sha, size = _hash_stream(stream)
    item: dict[str, Any] = {
        "path": relative,
        "sha256": sha,
        "bytes": size,
        "kind": kind(path),
        "executable": bool(info.st_mode & 0o111),
    }
    files.append(item)
    if not text_candidate(path):
        return
    try:
        content = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        if path.suffix.lower() != ".properties":
            raise
        content = data.decode("latin-1")  # the format's encoding before Java 9
    if "\x00" in content:
        raise ValueError("binary data in text candidate")
    if item["kind"] == "maven":
        item.update(pom_metadata(content))
    for rule, severity, pattern, message in COMPILED_RULES:
        match = pattern.search(content)
        if match:
            line = content.count("\n", 0, match.start()) + 1
            findings.append({"rule": rule, "severity": severity, "path": relative, "line": line, "message": message})


def inventory(root: Path, exclude_dirs: tuple[str, ...] = DEFAULT_EXCLUDE_DIRS) -> dict[str, Any]:  # ruff: ignore[complex-structure] -- one walk
    """Walk `root` and fingerprint its files, collecting hazard findings and warnings.

    A POM or other file that cannot be read or parsed becomes a warning (and a fingerprint-only entry for a POM),
    never an exception.

    Args:
        root: The project directory.
        exclude_dirs: Directory names to skip, in addition to VCS and credential directories.

    Returns:
        The files, findings, warnings, completeness flag and a digest of all of them.
    """
    files: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    warnings: list[dict[str, str]] = []
    excluded = HARD_EXCLUDES | set(exclude_dirs)

    def warn(path: str, reason: str) -> None:
        warnings.append({"path": path, "reason": reason})

    def walk_error(error: OSError) -> None:
        warn(os.path.relpath(error.filename or root, root), "directory could not be read")

    considered = 0
    stopped = False
    for parent_name, dirs, names in os.walk(root, followlinks=False, onerror=walk_error):
        parent = Path(parent_name)
        kept = []
        for name in sorted(dirs):
            if name in excluded:
                continue
            if (parent / name).is_symlink():
                relative = (parent / name).relative_to(root).as_posix()
                warn(relative, "symlink directory not followed; scope explicitly if reviewed elsewhere")
            else:
                kept.append(name)
        dirs[:] = kept
        for name in sorted(names):
            path = parent / name
            relative = path.relative_to(root).as_posix()
            if considered >= MAX_FILES:
                warn(relative, "file count limit exceeded")
                stopped = True
                break
            considered += 1
            try:
                if not stat.S_ISREG(path.lstat().st_mode):
                    warn(relative, "non-regular file or symlink not read")
                    continue
                _scan_file(path, relative, files, findings)
            except (OSError, UnicodeError, ValueError, ET.ParseError) as error:
                warn(relative, "unreadable file" if isinstance(error, OSError) else "unsupported file content")
        if stopped:
            break
    result: dict[str, Any] = {
        "schema_version": 1,
        "scan_complete": not warnings,
        "files": sorted(files, key=lambda x: x["path"]),
        "findings": sorted(findings, key=lambda x: (x["path"], x["rule"])),
        "warnings": sorted(warnings, key=lambda x: (x["path"], x["reason"])),
    }
    result["inventory_sha256"] = digest(result)
    return result
