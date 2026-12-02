#!/usr/bin/env python3
"""Check whether Spring versions are available in NT's Spring Enterprise (Tanzu)
Nexus proxy, e.g. before upgrading to them. Python twin of
check-spring-enterprise-version.sh (same options, output and exit codes), plus a
Python-only -g/--gradle mode that reports which pinned build.gradle versions to bump.
Standard library only."""

import argparse
import base64
import netrc
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

DEFAULT_REPO = (
    "https://repository.ntrs.com:8444/nexus/repository/spring-enterprise-mvn-remote"
)
CENTRAL_REPO = "https://repo1.maven.org/maven2"
GRADLE_PLUGIN_REPO = "https://plugins.gradle.org/m2"
PRE_RELEASE = re.compile(r"[.-](M\d+|RC\d+|BUILD-SNAPSHOT|SNAPSHOT)$")
UNSTABLE = re.compile(
    r"(?i)[.-](alpha|beta|rc|cr|m|ea|preview|snapshot|build-snapshot)[.\d-]*$"
)
ALIASES = {
    "boot": "org.springframework.boot:spring-boot-dependencies",
    "boot-plugin": "org.springframework.boot:org.springframework.boot.gradle.plugin",
    "cloud": "org.springframework.cloud:spring-cloud-dependencies",
    "framework": "org.springframework:spring-framework-bom",
    "security": "org.springframework.security:spring-security-bom",
}
PROG = "check-spring-enterprise-version.py"

# Python 3.13+ enables strict X.509 checks that NT's TLS-inspection (Zscaler) CA fails
# ("CA cert does not include key usage extension"). Relax only that flag, as curl does;
# certificate chain and hostname verification stay on.
SSL_CONTEXT = ssl.create_default_context()
SSL_CONTEXT.verify_flags &= ~getattr(ssl, "VERIFY_X509_STRICT", 0)


class RepoError(Exception):
    pass


def die(code, msg):
    print(f"{PROG}: {msg}", file=sys.stderr)
    sys.exit(code)


def version_key(v):
    """Order like `sort -V`, but with pre-releases (3.5.0-RC1) before their release (3.5.0)."""
    pre = PRE_RELEASE.search(v)
    base = v[: pre.start()] if pre else v
    parts = tuple(
        (0, int(t), "") if t.isdigit() else (1, 0, t)
        for t in re.findall(r"\d+|[^\d.]+", base)
    )
    suffix = (
        tuple(
            (0, int(t), "") if t.isdigit() else (1, 0, t)
            for t in re.findall(r"\d+|\D+", pre.group(1))
        )
        if pre
        else ()
    )
    return parts, 0 if pre else 1, suffix


def fetch(url):
    """Return (HTTP status, body). Status 0 means the server couldn't be reached."""
    req = urllib.request.Request(url, headers={"User-Agent": PROG})
    host = urllib.parse.urlsplit(url).hostname
    try:
        auth = netrc.netrc().authenticators(host)
    except (OSError, netrc.NetrcParseError):
        auth = None
    if auth:
        token = base64.b64encode(f"{auth[0]}:{auth[2]}".encode()).decode()
        req.add_unredirected_header("Authorization", f"Basic {token}")
    try:
        with urllib.request.urlopen(req, timeout=30, context=SSL_CONTEXT) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except (urllib.error.URLError, OSError) as e:
        print(f"{PROG}: {url}: {getattr(e, 'reason', e)}", file=sys.stderr)
        return 0, ""


def list_versions(repo, path):
    """Sorted versions from maven-metadata.xml; [] if the repo doesn't know the artifact."""
    status, body = fetch(f"{repo}/{path}/maven-metadata.xml")
    if status == 404:
        return []
    if status != 200:
        raise RepoError(f"cannot read versions from {repo}")
    return sorted(set(re.findall(r"<version>([^<]+)</version>", body)), key=version_key)


def keep(versions, prefix, include_all):
    """Versions starting with prefix; drop pre-releases (and old named trains) unless include_all."""
    return [
        v
        for v in versions
        if v.startswith(prefix)
        and (include_all or (v[:1].isdigit() and not PRE_RELEASE.search(v)))
    ]


def is_cloud(group, name):
    return f"{group}:{name}" == ALIASES["cloud"]


def is_boot(group, name):
    return f"{group}:{name}" == ALIASES["boot"]


def cloud_info(repo, path, name, v):
    """Spring Cloud release trains use calendar versions (2025.0.4). Return the semantic
    versions behind train v: (Spring Cloud Commons, Spring Boot it was built on)."""
    _, pom = fetch(f"{repo}/{path}/{v}/{name}-{v}.pom")
    commons = re.search(r"<spring-cloud-commons.version>([^<]+)", pom)
    parent = re.search(
        r"<parent>.*?<version>([^<]+)</version>.*?</parent>", pom, re.DOTALL
    )
    boot = None
    if parent:
        p = parent.group(1)
        _, build = fetch(
            f"{repo}/org/springframework/cloud/spring-cloud-build/{p}/spring-cloud-build-{p}.pom"
        )
        boot = re.search(r"<spring-boot.version>([^<]+)", build)
    return (commons.group(1) if commons else "-"), (boot.group(1) if boot else "-")


def boot_framework_info(repo, version):
    """Return the Spring Framework version managed by a Spring Boot BOM."""
    url = (
        f"{repo}/org/springframework/boot/spring-boot-dependencies/"
        f"{version}/spring-boot-dependencies-{version}.pom"
    )
    _, pom = fetch(url)
    framework = re.search(r"<spring-framework.version>([^<]+)", pom)
    return framework.group(1) if framework else "-"


def check(args, group, name, path, want):
    rc = 0
    known = None
    for v in want:
        note = ""
        code, _ = fetch(f"{args.repo}/{path}/{v}/{name}-{v}.pom")
        if code == 200:
            status = "AVAILABLE"
            if args.central:
                ccode, _ = fetch(f"{CENTRAL_REPO}/{path}/{v}/{name}-{v}.pom")
                note = {200: "  [on Maven Central]", 404: "  [enterprise-only]"}.get(
                    ccode, "  [Maven Central check failed]"
                )
            if is_cloud(group, name):
                note += "  (Commons {}, Boot {})".format(
                    *cloud_info(args.repo, path, name, v)
                )
            elif is_boot(group, name):
                note += f"  (Framework {boot_framework_info(args.repo, v)})"
        elif code in (400, 404):
            status, rc = "MISSING", 1
            m = re.match(r"\d+\.\d+\.", v)
            if m:
                if known is None:
                    try:
                        known = list_versions(args.repo, path)
                    except RepoError:
                        known = []
                newest = keep(known, m.group(0), args.all)
                if newest:
                    note = f"  (newest {m.group(0)}x: {newest[-1]})"
        elif code == 0:
            die(3, f"cannot reach {args.repo}")
        elif code in (401, 403):
            die(
                3,
                f"access denied by {args.repo} (HTTP {code}); add credentials to ~/.netrc",
            )
        else:
            die(3, f"unexpected HTTP {code} checking {v} in {args.repo}")
        print(f"{status:<10} {group}:{name}:{v}{note}")
    return rc


def summary(matches, oss, latest, cloud=None, boot_framework=None):
    ent, pub = {}, {}
    for versions, newest in ((matches, ent), (oss, pub)):
        for v in versions:  # sorted, so the last one per line wins
            if not v[:1].isdigit():
                continue
            a = v.split(".") + [""]
            newest[f"{a[0]}.{a[1]}.x"] = v
    lines = sorted(set(ent) | set(pub), key=version_key)
    if latest:
        lines = lines[-1:]
    cloud_cols = f"{'COMMONS':<10} {'BOOT':<10} " if cloud else ""
    framework_cols = (
        f"{'FRAMEWORK (ENT)':<18} {'FRAMEWORK (PUBLIC)':<18} " if boot_framework else ""
    )
    print(
        f"{'LINE':<12} {'ENTERPRISE':<18} {'PUBLIC':<18} {cloud_cols}{framework_cols}NOTE"
    )
    for line in lines:
        e, p = ent.get(line, "-"), pub.get(line, "-")
        if cloud:
            commons, boot = cloud(e) if e != "-" else ("-", "-")
            cloud_cols = f"{commons:<10} {boot:<10} "
        if boot_framework:
            ent_framework = boot_framework(e) if e != "-" else "-"
            pub_framework = boot_framework(p, public=True) if p != "-" else "-"
            framework_cols = f"{ent_framework:<18} {pub_framework:<18} "
        note = ""
        if e == "-":
            note = "not in enterprise repo"
        elif p == "-":
            note = "enterprise-only line"
        elif e != p:
            note = (
                "enterprise ahead"
                if version_key(e) > version_key(p)
                else "public ahead (enterprise mirror lagging)"
            )
        print(f"{line:<12} {e:<18} {p:<18} {cloud_cols}{framework_cols}{note}")


def stable(versions):
    """Release versions only: also drops alpha/beta/CR/EA builds used outside Spring."""
    return [v for v in versions if v[:1].isdigit() and not UNSTABLE.search(v)]


def strip_groovy_comments(text):
    """Mask comments without changing offsets or comment-like text inside strings."""
    out = list(text)
    i = 0
    while i < len(text):
        if text[i] in ("'", '"'):
            quote = text[i]
            delimiter = quote * 3 if text.startswith(quote * 3, i) else quote
            i += len(delimiter)
            while i < len(text):
                if text[i] == "\\":
                    i += 2
                elif text.startswith(delimiter, i):
                    i += len(delimiter)
                    break
                else:
                    i += 1
        elif text.startswith("//", i) or text.startswith("/*", i):
            line = text.startswith("//", i)
            end = text.find("\n" if line else "*/", i + 2)
            end = len(text) if end < 0 else end + (0 if line else 2)
            for pos in range(i, end):
                if text[pos] != "\n":
                    out[pos] = " "
            i = end
        else:
            i += 1
    return "".join(out)


def parse_gradle(text):
    """Pinned versions in a build.gradle: plugins, ext['x.version'] overrides of Boot-managed
    versions, and string/map dependency coordinates (including mavenBom imports)."""
    text = strip_groovy_comments(text)
    variables = dict(
        re.findall(r"""(?m)^\s*(?:def\s+)?(\w+)\s*=\s*['"]([^'"$]+)['"]""", text)
    )
    variables.update(
        re.findall(r"""set\(\s*['"](\w+)['"]\s*,\s*['"]([^'"$]+)['"]\s*\)""", text)
    )
    text = re.sub(
        r"\$\{?(\w+)\}?", lambda m: variables.get(m.group(1), m.group(0)), text
    )
    entries = {}
    for pid, v in re.findall(
        r"""id\s*\(?\s*['"]([\w.-]+)['"]\s*\)?\s+version\s*\(?\s*['"]([^'"]+)['"]""",
        text,
    ):
        entries[pid] = {
            "kind": "plugin",
            "group": pid,
            "name": f"{pid}.gradle.plugin",
            "version": v,
        }
    for prop, v in re.findall(
        r"""ext\[\s*['"]([\w.-]+\.version)['"]\s*\]\s*=\s*['"]([^'"]+)['"]""", text
    ):
        entries[prop] = {"kind": "override", "prop": prop, "version": v}
    for kind, g, a, v in re.findall(
        r"""(\w+)\s*\(?\s*['"]([\w.-]+):([\w.-]+):([\w.+-]+)['"]""", text
    ):
        entries.setdefault(
            f"{g}:{a}", {"kind": kind, "group": g, "name": a, "version": v}
        )
    for kind, g, a, v in re.findall(
        r"""(\w+)\s*\(?\s*group\s*:\s*['"]([\w.-]+)['"]\s*,\s*"""
        r"""name\s*:\s*['"]([\w.-]+)['"]\s*,\s*version\s*:\s*['"]([\w.+-]+)['"]""",
        text,
    ):
        entries.setdefault(
            f"{g}:{a}", {"kind": kind, "group": g, "name": a, "version": v}
        )
    managed = bool(
        re.search(
            r"""(?:\bid\s*\(?\s*['"]io\.spring\.dependency-management['"]|"""
            r"""apply\s+plugin\s*:\s*['"]io\.spring\.dependency-management['"])""",
            text,
        )
    )
    return list(entries.values()), managed


def boot_bom(version, repo, public=False):
    """(property -> version, property -> (group, artifact), (group, artifact) -> version)
    from the Spring Boot BOM; how Boot manages versions you might be overriding."""
    for r in (CENTRAL_REPO, repo) if public else (repo,):
        status, pom = fetch(
            f"{r}/org/springframework/boot/spring-boot-dependencies/"
            f"{version}/spring-boot-dependencies-{version}.pom"
        )
        if status == 200:
            break
        if status not in (400, 404):
            raise RepoError(f"cannot read Spring Boot BOM from {r} (HTTP {status})")
    else:
        raise RepoError(f"Spring Boot BOM {version} not found")
    props = dict(re.findall(r"<([\w.-]+\.version)>([^<]+)</\1>", pom))
    coords, managed = {}, {}
    for g, a, p in re.findall(
        r"<dependency>\s*<groupId>([^<]+)</groupId>\s*<artifactId>([^<]+)"
        r"</artifactId>\s*<version>\$\{([^}]+)\}</version>",
        pom,
    ):
        coords.setdefault(p, (g, a))
        managed.setdefault((g, a), props.get(p))
    return props, coords, managed


def gradle_report(args):
    try:
        with open(args.gradle, encoding="utf-8") as f:
            entries, has_management = parse_gradle(f.read())
    except OSError as e:
        die(2, f"cannot read {args.gradle}: {e.strerror}")
    boot_plugin = next(
        (
            e["version"]
            for e in entries
            if e.get("group") == "org.springframework.boot" and e["kind"] == "plugin"
        ),
        None,
    )
    boot_imports = [
        e["version"]
        for e in entries
        if e["kind"] == "mavenBom" and is_boot(e["group"], e["name"])
    ]
    versions = set(boot_imports + ([boot_plugin] if boot_plugin else []))
    boot = versions.pop() if has_management and len(versions) == 1 else None
    props, coords, managed = (
        boot_bom(boot, args.repo, args.public) if boot else ({}, {}, {})
    )
    for e in entries:
        if e["kind"] == "override":
            e["group"], e["name"] = coords.get(e["prop"], (None, None))
            e["managed"] = props.get(e["prop"])
        else:
            e["managed"] = (
                None if e["kind"] == "plugin" else managed.get((e["group"], e["name"]))
            )

    def lookup(e):
        if not e["group"]:
            return e, None, None
        path = f"{e['group'].replace('.', '/')}/{e['name']}"
        source = (
            (GRADLE_PLUGIN_REPO if e["kind"] == "plugin" else CENTRAL_REPO)
            if args.public
            else args.repo
        )
        try:
            available = stable(list_versions(source, path))
            ent = (
                stable(list_versions(args.repo, path))
                if args.public and e["group"].startswith("org.springframework")
                else None
            )
        except RepoError:
            return e, "error", None
        return e, available, ent

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lookup, entries))

    rows, bumps, failed = [], 0, False
    for e, available, ent in results:
        cur, key = e["version"], version_key(e["version"])
        label = f"{e['group']}:{e['name']}" if e["group"] else e["prop"]
        if e["kind"] == "override":
            label = f"ext['{e['prop']}']" + (
                f" ({e['group']}:{e['name']})" if e["group"] else ""
            )
        if e["kind"] == "plugin":
            label = f"plugin {e['group']}"
        if available is None or available == "error" or not available:
            action = (
                "unknown override"
                if available is None
                else "lookup failed"
                if available == "error"
                else "not found in repository"
            )
            columns = (label, cur, "-", "-", "-")
            if args.public:
                columns += ("-",)
            rows.append((*columns, action))
            failed = True
            continue
        a = cur.split(".")
        minor = [
            v
            for v in available
            if v.startswith(f"{a[0]}.{a[1] if len(a) > 1 else ''}.")
        ]
        major = [v for v in available if v.split(".")[0] == a[0]]
        ent_minor = [
            v
            for v in (ent or [])
            if v.startswith(f"{a[0]}.{a[1] if len(a) > 1 else ''}.")
        ]
        newest = lambda vs: vs[-1] if vs else "-"
        actions = []
        if (
            e["managed"]
            and e["kind"] not in ("mavenBom", "platform", "enforcedPlatform")
            and version_key(e["managed"]) >= key
        ):
            what = "remove override" if e["kind"] == "override" else "drop version"
            actions.append(f"{what} (Boot {boot} manages {e['managed']})")
        elif minor and version_key(minor[-1]) > key:
            actions.append(f"bump to {minor[-1]}")
        elif major and version_key(major[-1]) > key:
            consider = f"consider {major[-1]} (newer minor"
            if is_cloud(e["group"], e["name"]):
                cloud_path = f"{e['group'].replace('.', '/')}/{e['name']}"
                source = CENTRAL_REPO if args.public else args.repo
                consider += f", needs Boot {cloud_info(source, cloud_path, e['name'], major[-1])[1]}"
            actions.append(consider + ")")
        if ent_minor and version_key(ent_minor[-1]) > max(
            key, version_key(newest(minor) if minor else cur)
        ):
            actions.append(f"enterprise-only {ent_minor[-1]}")
        if e["managed"] and version_key(e["managed"]) < key:
            actions.append(f"pinned above Boot's {e['managed']}")
        if any(x.startswith(("bump", "remove", "drop")) for x in actions):
            bumps += 1
        columns = (label, cur, newest(minor), newest(major), newest(available))
        if args.public:
            columns += (newest(ent_minor) if ent is not None else "-",)
        rows.append((*columns, "; ".join(actions) or "up to date"))

    head = (
        "DEPENDENCY",
        "CURRENT",
        "SAME MINOR",
        "SAME MAJOR",
        "LATEST (PUBLIC)" if args.public else "LATEST (PRIVATE)",
    )
    if args.public:
        head += ("ENTERPRISE",)
    head += ("ACTION",)
    widths = [max(len(r[i]) for r in rows + [head]) for i in range(len(head) - 1)]
    for r in [head] + rows:
        print("  ".join(c.ljust(w) for c, w in zip(r, widths)) + "  " + r[-1])
    print(
        f"\n{bumps} pinned version(s) can be bumped or dropped within their current line "
        f"({'public releases' if args.public else 'private repository'}). "
        "Newer minors/majors need a compatibility check first."
    )
    return 3 if failed else 1 if bumps else 0


def main():
    parser = argparse.ArgumentParser(
        prog=PROG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Check whether versions of a Spring artifact are available in the Spring\n"
        "Enterprise Nexus proxy. With no version given, list the versions it has.\n\n"
        "<artifact> is groupId:artifactId[:version] or one of these aliases:\n"
        + "\n".join(f"  {k:<13} {v}" for k, v in ALIASES.items()),
        epilog=f"""examples:
  {PROG} boot 3.5.17              # is Spring Boot 3.5.17 available?
  {PROG} -c boot 3.5.17 3.5.18    # check several; flag enterprise-only ones
  {PROG} -l -p 3.5. boot          # newest Spring Boot 3.5.x
  {PROG} -s -m 3 boot             # newest enterprise vs public per 3.x line
  {PROG} -c -p 2025.0. cloud      # Spring Cloud 2025.0.x releases
  {PROG} org.springframework.boot:spring-boot-starter-web:3.5.17
  {PROG} -g build.gradle         # compare pinned versions using the private repository
  {PROG} -g build.gradle --public  # also query Maven Central and Gradle Plugin Portal

-g/--gradle reports every pinned version in a build.gradle (plugins, ext['x.version']
overrides, explicit group:artifact:version deps, BOMs and dependency pins) against
the private --repo by default. --public opts in to querying Maven Central for the
Boot BOM and dependencies and Gradle Plugin Portal for plugins; pinned coordinates
are sent to those services. It also compares Spring artifacts with the private repo.
Use --repo to select an internal repository that contains all project dependencies.
When the dependency-management plugin applies an unambiguous Boot BOM, redundant
dependency versions and ext overrides are flagged as removable; BOM import versions
are always retained. This is a lexical build.gradle check, not a resolved graph.
Exits 1 for bumps, 3 for missing metadata/lookup errors.

For 'boot', output also shows the Spring Framework version managed by each Boot
release (the Boot BOM is the source of truth for that mapping).
Spring Cloud release trains use calendar versions (2025.0.4). For 'cloud' the
output also shows the semantic version of Spring Cloud Commons in that train
and the Spring Boot version it was built against, e.g. (Commons 4.3.4, Boot 3.5.17).
That takes two extra lookups per train, so narrow long listings with -p or -m.

Exit status: 0 = all found (or nothing to bump), 1 = not found (or bumps available), 2 = usage error, 3 = repository error.
Credentials, if the repository ever requires them, are read from ~/.netrc.
Nexus caches upstream metadata, so a brand-new release can take a while to show.""",
    )
    parser.add_argument(
        "artifact", nargs="?", help="alias or groupId:artifactId[:version]"
    )
    parser.add_argument(
        "versions", nargs="*", metavar="version", help="versions to check"
    )
    parser.add_argument(
        "-c",
        "--central",
        action="store_true",
        help="also check Maven Central and flag enterprise-only versions",
    )
    parser.add_argument(
        "-r",
        "--repo",
        default=DEFAULT_REPO,
        metavar="URL",
        help="repository to query (default: %(default)s)",
    )
    parser.add_argument(
        "-g",
        "--gradle",
        metavar="FILE",
        help="report which pinned versions in a build.gradle can be bumped",
    )
    parser.add_argument(
        "--public",
        action="store_true",
        help="with --gradle, also query public Maven Central and Gradle Plugin Portal",
    )
    listing = parser.add_argument_group("listing options (when no version is given)")
    listing.add_argument(
        "-p",
        "--prefix",
        default="",
        help="only versions starting with PREFIX, e.g. 3.5.",
    )
    listing.add_argument(
        "-m",
        "--major",
        metavar="N",
        help="only versions in major line N (same as -p N.)",
    )
    listing.add_argument(
        "-s",
        "--summary",
        action="store_true",
        help="newest enterprise and public (Maven Central) version for each minor line",
    )
    listing.add_argument(
        "-l",
        "--latest",
        action="store_true",
        help="only the newest matching version (or line with -s)",
    )
    listing.add_argument(
        "-a",
        "--all",
        action="store_true",
        help="include milestones, release candidates and snapshots",
    )
    args = parser.parse_args()

    args.repo = args.repo.rstrip("/")
    if args.gradle:
        if args.artifact:
            die(2, "--gradle takes no artifact")
        if args.central:
            die(2, "use --public, not --central, with --gradle")
        try:
            return gradle_report(args)
        except RepoError as e:
            die(3, str(e))
    if args.public:
        die(2, "--public requires --gradle")
    if not args.artifact:
        parser.error("the following arguments are required: artifact")
    prefix = args.major.rstrip(".") + "." if args.major else args.prefix
    parts = ALIASES.get(args.artifact, args.artifact).split(":")
    if len(parts) not in (2, 3) or not parts[0] or not parts[1]:
        die(2, f"unknown alias or bad coordinates: {args.artifact} (see --help)")
    group, name = parts[0], parts[1]
    want = ([parts[2]] if len(parts) == 3 and parts[2] else []) + args.versions
    path = f"{group.replace('.', '/')}/{name}"
    if args.summary and want:
        die(2, "--summary lists versions; don't pass a version")

    try:
        if want:
            return check(args, group, name, path, want)

        known = list_versions(args.repo, path)
        if not known:
            die(1, f"{group}:{name} not found in {args.repo}")
        matches = keep(known, prefix, args.all)
        if not matches:
            what = "versions" if args.all else "release versions"
            hint = "" if args.all else " (try --all for pre-releases)"
            die(1, f"no {what}" + (f" starting with {prefix}" if prefix else "") + hint)

        cloud = (
            (lambda v: cloud_info(args.repo, path, name, v))
            if is_cloud(group, name)
            else None
        )
        boot = (
            (
                lambda v, public=False: boot_framework_info(
                    CENTRAL_REPO if public else args.repo, v
                )
            )
            if is_boot(group, name)
            else None
        )
        if args.summary:
            summary(
                matches,
                keep(list_versions(CENTRAL_REPO, path), prefix, args.all),
                args.latest,
                cloud,
                boot,
            )
            return 0
        if args.latest:
            matches = matches[-1:]
        oss = set(list_versions(CENTRAL_REPO, path)) if args.central else None
        for v in matches:
            out = v if oss is None or v in oss else f"{v}  [enterprise-only]"
            if cloud:
                out += "  (Commons {}, Boot {})".format(*cloud(v))
            elif boot:
                out += f"  (Framework {boot(v)})"
            print(out)
        return 0
    except RepoError as e:
        die(3, str(e))


if __name__ == "__main__":
    sys.exit(main())
