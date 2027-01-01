# Configuration inventory

This inventory investigation writes `data/<tla>/evidence/inventory-configuration.md`.

If the document exists, do not rescan repositories already covered
unless extending their previously unsupported runtime coverage.
When resuming the artifact, normalize its existing key rows to the current value-free schema:
remove any recorded values, set `Value handling` to `not-collected`,
preserve only key/source/binding/profile metadata and citations, and before validating the full artifact.
Existing findings are not rewritten solely because the skill has changed;
older sections without an inventory status remain readable, but new or updated app sections must record one.

Title the document `<TLA> configuration findings`

Capability investigations cite this file for configuration evidence instead of re-scanning.

Record inventory facts only and never choose a target (ADR 0022).
Do not recommend target-state homes (Key Vault, App Configuration, env vars) for keys.

## Scope

1. `tla_info.yaml` is the authoritative repository scope.
   Process only repositories listed there;
   ignore other workspace checkouts and do not audit repository-list mismatches with
   `data/<tla>/evidence/inventory-description.md`.
2. Use matching `data/<tla>/evidence/inventory-description.md` entries as repository context, not as the scope selector.
   For every listed app repository, write one Java/Spring, Python, or Node.js/TypeScript inventory;
   use the short "not inventoried" section for unsupported runtimes.
   Definition-only repositories remain source evidence for listed apps.
3. Search recursively inside each listed repository for its source tree and configuration files.
   Record the discovered source/config paths under that repository section.
   A subdirectory is not a separate app solely because source or configuration is below the repository root.
4. Treat listed infrastructure, pipeline, and Config Server repositories as **definition sources**.
   Attribute key definitions to the listed app repository they supply.
   Do not scan or infer scope from other checkouts.

## Configuration sources

Tag every key with one or more of these sources:

| Source | Typical evidence |
| --- | --- |
| `app-yml` | `application.yml` / `application.properties` (base) |
| `app-profile-yml` | `application-<profile>.yml` / `.properties` |
| `bootstrap-yml` | `bootstrap.yml` / `bootstrap.properties` |
| `config-server` | Spring Cloud Config Server backing repo (`<app>.yml`, `<app>-<profile>.yml`, `application.yml`) |
| `env-var` | OS environment variable (`System.getenv`, relaxed binding of `SOME_KEY`) |
| `code-config` | Statically named Python settings or JS/TS config-module keys; names alone do not prove environment mappings |
| `pcf-vcap` | `VCAP_SERVICES` / `VCAP_APPLICATION`, user-provided services (CUPS), service bindings, `vcap.services.*` properties |
| `pcf-manifest` | `env:` block in `manifest.yml` / `manifest-*.yml` / `vars-*.yml` |
| `jvm-sysprop` | `-D` flags, `JAVA_OPTS`, `JAVA_TOOL_OPTIONS`, `JBP_CONFIG_*` |
| `cli-arg` | `--key=value` program arguments in start scripts, Dockerfile `ENTRYPOINT`/`CMD`, manifests |
| `k8s` | Helm `values*.yaml`, ConfigMap, Secret, Deployment `env`/`envFrom` |
| `secret-store` | Key Vault, CyberArk, Conjur references (SDK, CSI driver, Spring Cloud Azure Key Vault property source) |
| `app-configuration` | Azure App Configuration provider or property source |
| `iac` | Terraform `app_settings`, container app `env` blocks, `.tfvars` |
| `pipeline` | GitHub workflow / CI `env:` or build-time injection |
| `code-default` | Default in binding (`@Value("${x:default}")`, field initializer on `@ConfigurationProperties`) |
| `unresolved` | Referenced in code but no visible definition |

## Discovery approach

Run the evidence scan read-only in a subagent.
The main agent verifies scope, classifications, and citations before accepting findings.
Without subagents, run the scan yourself, then verify it as a separate pass.
Without CGC, skip step 2, find consumers by text search, and say so in the report.

1. Read repository paths from `tla_info.yaml`.
   Work from each listed repository root independently; do not search the TLA workspace root.
2. Confirm CGC is in `per-repo` mode and `cgc list` identifies the listed repository being scanned.
   Run `cgc index .` when it has no index; refresh an existing index with `cgc update` from that repository root.
3. Search each listed repository root recursively for key names only, never values: Java, Python, and JS/TS source
   (`.js`, `.jsx`, `.mjs`, `.cjs`, `.ts`, `.tsx`),
   named settings/config modules, properties and `.env` files, selected application/bootstrap YAML/JSON, manifests,
   Helm/Kubernetes configuration, workflows, Terraform `app_settings`/`env` blocks and `.tfvars`, shell assignments,
   and Dockerfile `ENV`/`ARG` names.
   Exclude `.git`, build output, `node_modules`, Python virtual environments/caches, and nested Git repositories.
   Record each key with its binding, file path, and line number.
   If a file cannot be parsed, record its path as an unresolved gap without values,
   and do not claim a complete inventory until it is reviewed.
4. Use CGC or targeted key-only searches to navigate binding consumers, including Java annotations,
   Python `os.getenv`/`os.environ`, JS/TS `process.env` and `import.meta.env`.
   Inspect indirect settings-library access, destructuring, imported aliases, dynamic expressions, template literals,
   nested config objects, and framework conventions without displaying values.
   Record missed/ambiguous access under `Unresolved keys` with a cited location and artifact or owner needed.
   Review `package.json` and `pyproject.toml` for runtime/config clues only;
   do not inventory dependency or build-tool metadata as app keys.
5. Cross-reference keys to definitions using binding rules.
   For Spring Boot `@ConfigurationProperties`, convert dots to underscores, remove dashes,
   and uppercase for environment-variable names
   (`my.key-name` → `MY_KEYNAME`); use exact names for direct runtime access.
   Preserve case and spelling for Python/JS settings and config keys;
   a matching name alone does not establish an env-var binding.
   Treat Django settings, Pydantic settings,
   and JS framework config indirection as possible consumers requiring explicit source evidence;
   otherwise leave the mapping unresolved.
6. Record listed repository roots, discovered source/config roots,
   and generated-directory exclusions in a `Scan scope` table.
   Within an app repository, keep findings under one repository section even when source
   and configuration live in subdirectories.

## Recording rules

1. **Granularity:** one row per app-owned or custom key.
   Collapse framework-owned namespaces
   (for example `spring.jpa.*`, `spring.datasource.hikari.*`, `logging.level.*`, `management.*`, `server.*`)
   into the framework namespace summary with a key count.
   Keep framework keys as individual rows only when key names or source metadata indicate endpoints, credentials,
   or environment-specific configuration.
2. **Values:** do not inspect, print, summarize, or record raw configuration values,
   including non-secret values and code defaults.
   Record key names, binding metadata, source locations,
   and profile/environment names inferred from source filenames only.
   For active-profile or Config Server details whose values are not collected,
   record the setting location and mark the value `not-collected` or `unknown`.
3. **Sensitivity:** classify each key using only its name and binding/source metadata:
   - `likely-secret` for secret-like names
     (`password`, `pass`, `pwd`, `secret`, `token`, `credential`, `connection-string`, `key`, `jks`, `keystore`)
     or secret-store/CUPS bindings.
   - `not-indicated` when available key and binding metadata do not indicate secret handling.
   - `unknown` when metadata is insufficient; name the owner or artifact needed for review.
     A `likely-secret` key may be committed as a literal.
     Find these with a search that prints only file and line,
     such as `rg --no-config --hidden --no-ignore-vcs -g '!.git' -nHo -r '' <pattern>`,
     which searches hidden and ignored files too, replaces each match with nothing and prints no other text of the line,
     for a definition that doesn't start with `${`.
     List each under `Possible hardcoded secrets` by key and location, without reading the value.
4. **Value handling:** set `Value handling` to `not-collected` on every key row.
   Do not use `[redacted]`, because values are not collected at all.
5. **Profiles/environments:** infer profile names from file names and source labels
   (for example `application-prod.yml` implies `prod`).
   Do not read active profile or per-environment values.
6. **Multiple sources and conflicts:** list all observed definition sources.
   Do not compare values or claim an effective source.
   If a key has multiple definitions, record the locations and state that precedence/value conflict is not assessed
   because values were not collected.
7. **Config Server not in scope:** if key references or Config Server metadata indicate an external backing repository,
   record the missing repository as an unresolved artifact.
   Do not copy its URI, label, or any configured value.
8. **Purpose categories:** `endpoint`, `credential`, `feature-flag`, `tuning`, `identity`, `messaging`, `datasource`,
   `other`; infer from key names and binding metadata only.
9. **Binding values:** `@Value`, `@ConfigurationProperties`, `Environment.getProperty`, `System.getenv`,
   `System.getProperty`, `@ConditionalOnProperty`, `os.getenv`, `os.environ[]`, `os.environ.get`, `process.env`,
   `import.meta.env`, `framework-auto-config`, `none-found`, `property-reference`, `definition`, or `[dynamic]`.
   Use `[dynamic]` as the key for a computed access; retain its actual binding label.
10. **Coverage:** record `**Inventory status:** complete` only after definition and consumer checks,
    with no known indirect/dynamic or unsupported-syntax gaps.
    If a key has no consumer, explicitly use `none-found` after checking;
    absence of search matches alone is insufficient.
    Use `incomplete` when any gap remains, cite the affected path,
    and state what artifact or owner could resolve it under `Unresolved keys`.
    Legacy sections without a status remain accepted.

## Templates

For each supported Java/Spring, Python, or Node.js/TypeScript app repository:

```markdown
## <repository name>

**Application source/config root(s):** <repository-relative paths>

**Inventory status:** <complete/incomplete>

**Config Server:** <not used / used: yes/no; metadata citation, with values not collected / not applicable>

**Active profile evidence:** <setting location citation, or unknown; profile value not collected>

### Keys

| Key | Purpose | Binding | Consumer(s) | Source(s) | Profiles/Envs | Sensitivity | Value handling | Citation |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `<key>` | <purpose> | <binding> | <class or file> | <source tags> | <profile names inferred from file names, or `unknown`> | `<likely-secret/not-indicated/unknown>` | `not-collected` | `[source:repo-file\|path:workspace/<repository>/<file>\|ref:L<line>\|observed:<YYYY-MM-DD>]` |

### Framework namespace summary

| Namespace | Key count | Source(s) | Notes |
| --- | --- | --- | --- |

### Unresolved keys

<Keys referenced in code with no visible definition; dynamic access, indirect bindings, and scan gaps with a cited path and artifact or owner needed to resolve each. Say `None identified.` when there are no gaps.>

### Possible hardcoded secrets

<`likely-secret` keys defined without a property reference: key and citation. Say `None identified.` when there are none.>

### Conflicts

<Keys defined in multiple sources. List every definition location and state that precedence/value conflicts are not assessed because values were not collected. If none are found, say so explicitly.>

```

For each unsupported runtime or non-app repository:

```markdown
## <repository name>

Not inventoried: unsupported runtime (<runtime or repo type>).

```

Add a `Scan scope` section before repository sections:

```markdown
## Scan scope

| Repository | Searched roots | Excluded generated paths |
| --- | --- | --- |
| <repository listed in tla_info.yaml> | <repository-relative roots searched> | `.git/`, `build/`, `target/`, `bin/`, `.gradle/`, `node_modules/`, `.venv/`, `venv/`, `__pycache__/`, `dist/`, `coverage/`, `.next/`, `.nuxt/`, `.tox/`, `.mypy_cache/`, `.pytest_cache/`, nested Git repositories |
```

The scan scope section records only repositories listed in `tla_info.yaml`;
it does not audit repository-list mismatches with the description inventory.

End the document with:

```markdown
## TLA-wide shared keys

| Key | Repositories | Source(s) | Notes |
| --- | --- | --- | --- |

```

Completion check:

1. Every repository listed in `tla_info.yaml` has one section; other workspace checkouts are outside scope.
2. Each app section records the actual source/config root paths found inside its repository, including subdirectories.
3. Every app-owned key has source, binding, consumer, profile/environment, sensitivity, `Value handling=not-collected`,
   and a resolving citation; supported apps have a justified inventory status.
4. No raw configuration values appear in tool output or the findings artifact.
   Unknown sensitivity and unresolved keys name the owner or artifact needed.
5. Generated paths are excluded and the exact listed repositories, searched roots,
   and exclusions appear in `Scan scope`.
