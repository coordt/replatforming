"""Discovery: build current_state.yaml from the reports, then validate it against the ZZT repositories.

Arguments: the data/zzt folder, and the folder that holds the ZZT repositories.
Capabilities are left out: `rp-schema extract` adds them from the evidence blocks.
"""

import hashlib
import re
import sys
from pathlib import Path

import yaml
from rp_schema.models import CurrentState

TLA, WS = map(Path, sys.argv[1:3])
EV = TLA / "evidence"
ENVS = ["system", "uat", "prod"]
API, EUR, FAC, RC, UI, ZUUL = (
    f"apm9999999-zzt-{s}" for s in ("api", "eureka-server", "facade-api", "restapi-client", "ui", "zuul-server")
)
REPOS = [API, EUR, FAC, RC, UI, ZUUL]
U = "unknown"
urls = yaml.safe_load((TLA / "tla_info.yaml").read_text())["application_repos"]


def sections(name):
    text = (EV / name).read_text()
    parts = re.split(r"^## (.+)$", text, flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def rows(text, header):
    """Rows of every table whose header starts with `header`, backticks removed."""
    out, on = [], False
    for line in text.splitlines():
        if not line.startswith("|"):
            on = False
            continue
        cells = [c.strip().replace("`", "").replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)[1:-1]]
        if cells[: len(header)] == header:
            on = True
        elif on and not set(line) <= set("|- "):
            out.append(cells)
    return out


# ---- description ----
desc = sections("inventory-description.md")


def bold(repo, label):
    m = re.search(rf"\*\*{re.escape(label)}:?\*\*:? (.+)", desc[repo])
    return m.group(1).replace("`", "").strip()


KIND = {
    API: "app_service",
    EUR: "app_service",
    FAC: "app_service",
    RC: "other",
    UI: "web_frontend",
    ZUUL: "app_service",
}
descriptions = {
    r: {
        "type": KIND[r],
        "runtime": bold(r, "Runtime"),
        "framework": bold(r, "Framework"),
        "summary": bold(r, "Summary"),
    }
    for r in REPOS
}

# ---- dependencies ----
deps = sections("inventory-dependencies.md")
dependencies = {r: {c[0]: c[1] for c in rows(deps[r], ["Name", "Version", "Scope"])} for r in REPOS}
lifecycles = [
    {
        "name": c[0],
        "version": c[1],
        "repositories_affected": c[2].split(", "),
        "lifecycle": c[3],
        "target_version": c[4],
    }
    for c in rows(deps["Dependency lifecycles"], ["Name", "Version", "Repositories affected"])
]

# ---- runtime behavior ----
health = {"port": 8080, "path": "/actuator/health"}


def runtime(log, probe, fs, ready=False):
    return {
        "logging_destination": log,
        "liveness_probe": probe,
        "readiness_probe": probe,
        "startup_probe": "absent",
        "graceful_shutdown": "not_handled",
        "local_filesystem_state": fs,
        "is_container_ready": ready,
    }


behavior = {
    API: runtime("stdout", health, False),
    EUR: runtime("stdout", U, False),
    FAC: runtime("stdout", health, False),
    RC: runtime(U, U, U) | {"graceful_shutdown": U, "startup_probe": U},
    UI: runtime("stdout", "absent", False),
    ZUUL: runtime("stdout", health, False),
}

# ---- data coupling ----
none = "No database driver, entity, query or connection setting was found by text search."
coupling = {
    API: {
        "notable_observations": [
            "20 entities and 19 Spring Data repositories, all on the Oracle schema ZZTDBO.",
            "14 native queries name the ZZTDBO schema. Services call all of them, and no test runs one against a database.",
            "Every entity takes its key from an Oracle sequence.",
            "No Flyway or Liquibase. The only DDL is an H2 test fixture, which is not proof of the production schema.",
            "Hikari pool settings are configured, but the data source is an unpooled DriverManagerDataSource.",
        ],
        "configuration": "One data source, built in code from spring.datasource.*. Each profile names its own Oracle host.",
        "other_db_use": [
            {
                "description": "Builds the only data source and decrypts its password.",
                "file": "src/main/java/com/acme/zzt/dao/DataSourceConfig.java",
            }
        ],
    },
    FAC: {
        "notable_observations": [
            "13 entities and 10 Spring Data repositories, all on the Oracle schema ZZTDBO.",
            "4 native queries, each called from a service that a controller uses. No test runs one against a database.",
            "Its tables have no ZZT_ prefix, so they are not the API's tables.",
            "No Flyway or Liquibase. The only DDL is an H2 test fixture.",
        ],
        "configuration": "One data source, built in code from spring.datasource.*. The password comes from Conjur.",
        "other_db_use": [
            {
                "description": "Builds the only data source and decrypts its password.",
                "file": "src/main/java/com/acme/zzt/dao/DataSourceConfig.java",
            }
        ],
    },
}
for r in (API, FAC):
    root = WS / r
    coupling[r]["db_entry_points"] = sorted(
        str(p.relative_to(root)) for p in (root / "src/main/java").rglob("*Repository.java")
    )
    coupling[r]["discovery_methodology"] = ["Text search of source, build files and configuration. Nothing was run."]
for r in (EUR, RC, UI, ZUUL):
    coupling[r] = {"summary": none}

# ---- configuration ----
conf = sections("inventory-configuration.md")
BUILD_ONLY = {"deployment.gradle", "distribute.gradle", "build.gradle", "distribute.gradle (sets ACME_APP_MODE)"}
CAP_FILE = {
    "DataSourceConfig": "data_access",
    "DirectoryLookup": "directory_lookup",
    "ResourceServerConfiguration": "security",
    "WebSecurityConfig": "security",
    "WebSecurityConfigLocal": "security",
    "CustomAccessDecisionManager": "security",
}
STORE = {e: f"zzt-oracle-{e}" for e in ENVS}


def source_files(repo):
    root = WS / repo
    return {
        p.stem if p.suffix == ".java" else p.name: str(p.relative_to(root))
        for p in root.rglob("*")
        if p.suffix in (".java", ".js")
        and "/src/main/" in f"{p}"
        or p.parent.name == "config"
        and p.suffix == ".js"
        or p.name in ("widgetApi.js", "httpClient.js", "AdminPage.js", "HealthLinks.js")
    }


def config_items(repo):
    table = rows(conf[repo], ["Key", "Purpose"])
    files = source_files(repo)
    # a `vcap.*` or Conjur key is the source of the property that refers to it, not an item of its own
    refs = {}
    for key, _p, binding, consumer, source, profiles, *_ in table:
        if binding == "property-reference" and source.split(", ")[0] in ("pcf-vcap", "secret-store"):
            refs.setdefault(consumer, []).append((key, source, set(profiles.split(", "))))
    items = []
    for key, purpose, binding, consumer, source, profiles, sens, _v, cite in table:
        if binding == "property-reference" or consumer in BUILD_ONLY:
            continue
        prof = set(profiles.split(", "))
        envs = ENVS if prof & {"base", U} else [e for e in ENVS if e in prof]
        if not envs:
            continue  # local, test or dev only: nothing deployed uses it
        first = source.split(", ")[0]
        paths = dict.fromkeys(re.findall(r"path:(?:workspace/)?apm[^/]+/([^|]+)\|", cite))
        where, kind = (
            {},
            "env_var"
            if first in ("pcf-manifest", "env-var", "pipeline", "cli-arg")
            else "cyberark"
            if first == "secret-store"
            else "file",
        )
        if first == "pcf-vcap":  # the REST client's documented binding
            kind = "service_binding"
        for e in envs:
            hit = next((p for p in paths if re.search(rf"[-/.]{e}[./]", p)), None) or next(
                (
                    p
                    for p in paths
                    if not re.search(r"[-/.](local|test|dev|development|production|system|uat|prod|cloud)[./]", p)
                ),
                next(iter(paths)),
            )
            where[e] = key if kind == "env_var" else hit
            for ref, src, rp in refs.get(key, []):
                if e in rp or ("base" in rp and not any(e in x[2] for x in refs[key])):
                    if src.startswith("pcf-vcap"):
                        _, _, svc, _, name = ref.split(".", 4)
                        where[e], kind = f"VCAP_SERVICES/{svc}/credentials/{name}", "service_binding"
                    else:
                        where[e], kind = f"Conjur variable {ref}", "cyberark"
        if repo == FAC and key == "spring.datasource.password":
            where = {"system": "Conjur variable ConjurSystemZztDbPassword"} | {
                e: "Conjur variable ConjurZztDbPassword" for e in ("uat", "prod")
            }
            kind = "cyberark"
        item = {"name": key, "kind": kind, "location": where[envs[-1]]}
        if len(set(where.values())) > 1:
            item["locations"] = where
        item["access"] = (
            "env_var"
            if kind == "env_var" or binding in ("process.env", "System.getenv")
            else "file_read"
            if binding == "definition"
            else "property_injection"
        )
        used = [
            {"file": files[c]} | ({"capability": CAP_FILE[c]} if c in CAP_FILE else {})
            for c in consumer.split(", ")
            if c in files
        ]
        if used:
            item["consumers"] = used
        item["is_secret"] = sens == "likely-secret"
        item["environments"] = envs
        named = [p for p in ("local", "test", *ENVS) if p in prof]
        if named:
            item["profiles"] = named
        if key.startswith("spring.datasource."):
            item["data_store"] = {e: STORE[e] for e in envs}
        items.append(item)
    return items


SERVICES = {
    API: ["zzt-eureka-service", "zzt-credential-service", "acme-observability", "acme-conjur"],
    EUR: ["zzt-eureka-service", "zzt-credential-service", "acme-observability"],
    FAC: ["zzt-registry", "zzt-credentials", "acme-observability", "acme-secrets"],
    RC: ["acme-client-service", "acme-observability"],
    UI: [],
    ZUUL: ["zzt-eureka-service", "zzt-credential-service", "zzt-config-service", "acme-observability"],
}
items = {}
for r in REPOS:
    envs = ["system", "uat"] if r == RC else ENVS
    items[r] = config_items(r)
    if r == RC:
        items[r] = [i | {"environments": envs} for i in items[r] if i["name"] != "vcap.services.acme-client-service"]
    items[r] += [
        {
            "name": s,
            "kind": "service_binding",
            "location": f"VCAP_SERVICES/{s}",
            "access": "service_binding",
            "is_secret": True,
            "environments": envs,
        }
        for s in SERVICES[r]
    ]


def loading(sources, defaults, missing):
    return {
        "sources": sources,
        "bootstrap": "Spring Boot reads bootstrap.yml, then the file of the active profile. PCF supplies bound services through VCAP_SERVICES.",
        "profile_resolution": "SPRING_PROFILES_ACTIVE is set at deployment.",
        "precedence": ["env_var", "vcap_services", "bootstrap-{profile}.yml", "bootstrap.yml"],
        "refresh": "restart",
        "defaults": defaults,
        "missing_required": missing,
    }


vs = lambda d: {"source": "vcap_services", "description": d}
va = lambda d: {"source": "vcap_application", "description": d}
behaviors = {
    API: loading(
        [
            vs(
                "OAuth client, keystore, LDAP, database and scheduler credentials from zzt-credential-service; the registry address from zzt-eureka-service."
            ),
            va("Application name, registry host name and instance id."),
        ],
        "Code defaults for service addresses, LDAP and scheduler jobs.",
        "fail_fast",
    ),
    EUR: loading(
        [vs("OAuth client from zzt-credential-service, in system only."), va("Host name, in the cloud profile only.")],
        "None for credentials.",
        "fail_fast",
    ),
    FAC: loading(
        [
            vs(
                "Database user, OAuth client, scheduler login and keystore password from zzt-credentials; the registry address from zzt-registry."
            ),
            {"source": "other", "description": "The database password from Conjur."},
        ],
        "Code defaults for the API's address and the order status.",
        "fail_fast",
    ),
    RC: loading([vs("The settings of the deployed artifact, from acme-client-service.")], U, U)
    | {"bootstrap": U, "precedence": U, "refresh": U},
    UI: {
        "sources": "none",
        "bootstrap": "ACME_APP_MODE is fixed when the UI is built.",
        "profile_resolution": "None. One build is deployed to every environment.",
        "precedence": ["build-time variable"],
        "refresh": "none",
        "defaults": "ACME_APP_MODE defaults to production.",
        "missing_required": "silent_default",
    },
    ZUUL: loading(
        [
            vs(
                "OAuth client, keystore and truststore passwords from zzt-credential-service; the registry address from zzt-eureka-service."
            ),
            va("Registry host name and instance id."),
        ],
        "Every credential reference has a placeholder default.",
        "silent_default",
    ),
}

# ---- LDAP ----
NINE = ["cn", "sn", "givenname", "mail", "telephoneNumber", "mobile", "memberOf", "mailNickname", "department"]
DL = "src/main/java/com/acme/zzt/utils/DirectoryLookup.java"


def lookup(name, entry, wrapper, purpose, key, filt, no_match, file):
    return {
        "name": name,
        "entrypoint": entry,
        "caller": wrapper,
        "purpose": purpose,
        "search_key": key,
        "filter": filt,
        "scope": "subtree",
        "base_dn": "dc=acme,dc=example",
        "bind_identity": U,
        "config_source": "ldap.url",
        "subject": "supplied_id",
        "authorization_check": "none",
        "attributes_requested": NINE,
        "attributes_consumed": ["cn", "mail", "department"],
        "result_limit": U,
        "reads_past_first_page": False,
        "ordering": "none",
        "paging": "none",
        "input_handling": "Escapes backslash, asterisk and parentheses. Doesn't escape NUL or check for blank input.",
        "outcomes": {
            "match": "Returns a list with the entry.",
            "no_match": no_match,
            "multiple": "Returns every entry, in the order received.",
            "truncated": U,
            "missing_attributes": "Leaves the attribute out, so reading it gives null.",
            "failure": "Throws DirectoryLookupException and discards the entries already read. No retry.",
        },
        "tests": [
            "src/test/java/com/acme/zzt/utils/DirectoryLookupTest.java",
            "src/test/java/com/acme/zzt/utils/LdapFiltersTest.java",
        ],
        "consumers": [{"file": DL, "capability": "directory_lookup"}, {"file": file}],
    }


svc = "src/main/java/com/acme/zzt/service/"
ldap = {r: "none" for r in REPOS} | {
    API: [
        lookup(
            "find-profile",
            "DirectoryLookup.findProfile",
            "UserProfileService.directoryProfile",
            "Show a person's profile information.",
            "mailNickname",
            "(&(objectClass=user)(mailNickname={userId}))",
            "Returns an empty list; directoryProfile answers 404.",
            svc + "UserProfileService.java",
        ),
        lookup(
            "find-by-name-prefix",
            "DirectoryLookup.findByNamePrefix",
            "ValidationService.isKnownUser",
            "Find people whose name starts with the text given.",
            "cn",
            "(&(objectClass=user)(cn={prefix}*))",
            "Returns an empty list; isKnownUser returns false.",
            svc + "ValidationService.java",
        ),
        lookup(
            "find-by-department",
            "DirectoryLookup.findByDepartment",
            "ReferenceCodeService.departmentMembers",
            "List the members of a department.",
            "department",
            "(&(objectClass=user)(department={department}))",
            "Returns an empty list.",
            svc + "ReferenceCodeService.java",
        ),
    ]
}

# ---- authorization ----
MAP = {
    "/api/access-roles": "zzt/services/admin/update",
    "/api/export-jobs": "zzt/services/view/export",
    "/api/ledgers/export": "zzt/services/view/export",
    "/api/home": "zzt/services/home",
}
ADM = "src/test/java/com/acme/zzt/"
roles = dict(re.findall(r"(\w+): '(zzt-[\w-]+)'", (WS / UI / "src/utils/roles.js").read_text()))
gates = {
    "createOrder": ["admin", "requestor"],
    "exportLedger": ["admin", "treasury", "backoffice"],
    "administer": ["admin"],
}


def anyone(where, level, caller):
    return [
        {
            "action": "any",
            "effect": "allow",
            "subjects": ["authenticated callers"],
            "attribute_dependent": False,
            "enforcement_point": where,
            "check_level": level,
            "caller_type": caller,
        }
    ]


authz = {
    API: {
        "oes_resource_url_map": [{"path": k, "oes_path": v} for k, v in MAP.items()],
        "resources": [
            {
                "resource": k,
                "actions": [
                    {
                        "action": "access",
                        "effect": U,
                        "subjects": U,
                        "attribute_dependent": False,
                        "representable_as_role": U,
                        "enforcement_point": "api",
                        "check_level": "url_resource",
                        "role_mapping": U,
                        "tests": [],
                        "caller_type": "internal_user",
                    }
                ],
            }
            for k in MAP
        ],
    },
    EUR: "none",
    RC: "none",
    FAC: {"resources": [{"resource": "/**", "actions": anyone("api", "url_resource", "service")}]},
    UI: {
        "resources": [
            {
                "resource": g,
                "actions": [
                    {
                        "action": "show",
                        "effect": "allow",
                        "subjects": [roles[x] for x in rs],
                        "attribute_dependent": False,
                        "check_level": "user_interface",
                        "caller_type": "internal_user",
                    }
                ],
            }
            for g, rs in gates.items()
        ]
    },
    ZUUL: {"resources": [{"resource": "/**", "actions": anyone("gateway", "url_resource", "internal_user")}]},
}
ntappsec = {API: "present", FAC: "present", EUR: U, RC: U, UI: "none", ZUUL: U}

# ---- TLA-wide ----
stores = [
    {
        "name": STORE[e],
        "category": "relational",
        "engine": "Oracle",
        "engine_version": "19c",
        "hosting": {"provider": "on-prem", "location": f"oracle.{e}.acme.example:1521", "environment": e},
        "purpose": "All ZZT business records, in schema ZZTDBO. The API's tables start with ZZT_ and the facade's don't.",
        "owner": "Database Services",
        "access": {API: "read_write", FAC: "read_only"},
        "schema_migration": "none",
    }
    for e in ENVS
]


def link(name, who, protocol, repos, ports, host, direction="outbound", envs=ENVS, own=False):
    record = {
        "name": name,
        "direction": direction,
        "counterparty": who,
        "protocol": protocol,
        "repositories_affected": repos,
        "destinations": {e: {"ip": U, "host": host.format(e=e), "ports": ports} for e in envs},
    }
    return record | ({"own_route": True} if own else {})


NINE_APIS = [
    "reference",
    "report",
    "notification",
    "profile",
    "workflow",
    "document",
    "ledger",
    "audit",
    "authorization",
]
integrations = [
    link("Browser to UI", "Internal users", "https", [UI], [443], "zzt-ui.{e}.acme.example", "inbound", own=True),
    link(
        "Browser to API, through the gateway",
        UI,
        "https",
        [API, ZUUL],
        [443],
        "zzt-zuul-server-{e}.apps.acme.example",
        "inbound",
        own=True,
    ),
    link("API to facade", API, "https", [FAC], [443], "zzt-facade-api.apps.acme.example", "inbound", own=True),
    link("Token service", "Identity team", "https", [API, FAC], [443], "auth.{e}.acme.example"),
    link("Single sign-on", "Identity team", "https", [ZUUL], [443], "sso-{e}.acme.example"),
    link("Authorization policy service", "Identity team", "https", [API], [443], "authz.{e}.acme.example"),
    link("Directory", "Identity team", "ldaps", [API], [636], "directory.{e}.acme.example"),
    link("Job scheduler", "Control-M", "https", [API, FAC], [443], "scheduler.{e}.acme.example"),
    link("Mail relay", "AppMail", "smtp", [API], [25], "smtp.{e}.acme.example"),
    *(
        link(f"{n.capitalize()} service", f"{n}.acme.example", "https", [API], [443], f"{n}.acme.example")
        for n in NINE_APIS
    ),
]


def size(n, mem, disk=None, notes=None):
    out = {"instances": n, "cpu": U, "memory": mem}
    if disk:
        out["disk_quota"] = disk
    out |= {"utilization": U, "peak_load": U, "assumptions": "Declared sizes. Actual use was not measured."}
    return out | ({"notes": notes} if notes else {})


EN = dict(zip(ENVS, (1, 2, 3), strict=True))
profile = {
    e: {
        API: size(3, "2G")
        if e == "prod"
        else size(
            1,
            "1536M",
            notes="The build file says 2 instances in system. Deployments use the manifest."
            if e == "system"
            else None,
        ),
        EUR: size(
            EN[e], "1024M", notes="From the build file, which the deployment uses. manifest.yml says 1 instance."
        ),
        FAC: size(2 if e == "prod" else 1, "1G"),
        RC: size(1, "1G", "1G"),
        UI: size(
            2, "256M", "1024M", "The build file says 1 instance and 512 MB of disk. Deployments use the manifest."
        ),
        ZUUL: size(2, "1024M"),
    }
    for e in ENVS
}
del profile["prod"][RC]

JAVA_ENV = ["SPRING_PROFILES_ACTIVE"]


def app(repo, e):
    if repo == API:
        return {
            "app_name": f"{API}-{e}",
            "manifest_path": f"manifest-{e}.yml",
            "buildpacks": ["java_buildpack_offline"],
            "path": "build/libs/apm9999999-zzt-api-1.0.0-SNAPSHOT.jar",
            "config_refs": [*JAVA_ENV, "JBP_CONFIG_OPEN_JDK_JRE", *SERVICES[API]],
        }
    if repo == FAC:
        return {
            "app_name": f"zzt-facade-api-{e}",
            "manifest_path": f"manifest-{e}.yml",
            "buildpacks": ["java_buildpack_offline"],
            "path": "build/libs/zzt-facade-api.jar",
            "health_check": {"type": "http", "http_endpoint": "/actuator/health"},
            "config_refs": [*JAVA_ENV, "SECRETS_FILE", *SERVICES[FAC]],
        }
    if repo == EUR:
        return {
            "app_name": f"zzt-eureka-server-{e}",
            "manifest_path": "gradlebuild/config.groovy",
            "routes": [{"route": f"zzt-eureka-server-{e}.apps.acme.example"}],
            "config_refs": [*JAVA_ENV, *SERVICES[EUR]],
        }
    if repo == RC:
        return {
            "app_name": "zzt-restapi-client",
            "manifest_path": "gradlebuild/deployment.gradle",
            "config_refs": SERVICES[RC],
        }
    if repo == UI:
        return {
            "app_name": "zzt-ui",
            "manifest_path": "manifest.yml",
            "normalized_from": ["buildpack"],
            "buildpacks": ["java_static_app_buildpack"],
            "path": "buildgradle/distributions",
            "health_check": {"timeout": 120},
            "random_route": False,
        }
    return {
        "app_name": "zzt-zuul-server",
        "manifest_path": "gradlebuild/deployment.gradle",
        "routes": [{"route": f"zzt-zuul-server-{e}.apps.acme.example"}],
        "config_refs": [*JAVA_ENV, *SERVICES[ZUUL]],
    }


deployment = {e: {r: [app(r, e)] for r in REPOS if not (r == RC and e == "prod")} for e in ENVS}

inventory = [
    f"evidence/inventory-{n}.md"
    for n in ("configuration", "dependencies", "deployment", "description", "eol", "java", "repositories")
]
state = {
    # capability files are left out of `sources`: `extract` records them when it copies their entries
    "meta": {
        "schema_version": 1,
        "sources": {
            f: hashlib.sha256((TLA / f).read_bytes()).hexdigest()
            for f in [*inventory, "evidence/discovery-answers.md"]
        },
    },
    "repositories": {
        r: {
            "url": urls[r],
            "description": descriptions[r],
            "dependencies": dependencies[r],
            "runtime_behavior": behavior[r],
            "vulnerability_scan": U,
            "data_coupling": coupling[r],
            "config_behavior": behaviors[r],
            "config_items": items[r],
            "ldap_lookups": ldap[r],
            "ntappsec": ntappsec[r],
            "authorization": authz[r],
        }
        for r in REPOS
    },
    "dependency_lifecycles": lifecycles,
    "data_storage": stores,
    "integrations": integrations,
    "environments": ENVS,
    "runtime_profile": profile,
    "deployment": deployment,
}
CurrentState.model_validate(state)

# ---- checks ----
assert sum(map(len, dependencies.values())) >= 100 and len(lifecycles) == 84, (
    sum(map(len, dependencies.values())),
    len(lifecycles),
)
for e, repos in deployment.items():
    for r, apps in repos.items():
        names = {i["name"] for i in items[r]}
        for a in apps:
            assert (WS / r / a["manifest_path"]).is_file(), (r, a["manifest_path"])
            assert set(a.get("config_refs", [])) <= names, (r, e, set(a["config_refs"]) - names)
for r in REPOS:
    names = [i["name"] for i in items[r]]
    assert len(names) == len(set(names)), r
    for i in items[r]:
        for c in i.get("consumers", []):
            assert (WS / r / c["file"]).is_file(), (r, c)
for r in (API, FAC):
    assert all((WS / r / p).is_file() for p in coupling[r]["db_entry_points"])
secret_words = re.findall(r"REPLACE_ME|password: \S+", yaml.safe_dump(state))
assert not secret_words, secret_words[:3]


class D(yaml.SafeDumper):
    def ignore_aliases(self, data):
        return True


(TLA / "current_state.yaml").write_text(yaml.dump(state, Dumper=D, sort_keys=False, width=1000, allow_unicode=True))
print(
    "valid;",
    {
        r.removeprefix("apm9999999-zzt-"): (
            len(dependencies[r]),
            len(items[r]),
            len(coupling[r].get("db_entry_points", [])),
        )
        for r in REPOS
    },
    "integrations",
    len(integrations),
)
