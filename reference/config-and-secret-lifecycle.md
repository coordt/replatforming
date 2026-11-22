# Configuration and Secret Lifecycle Handoff

## Summary

Configuration and secret work is one coordinated part of TLA replatforming, spanning current-state evidence,
approved planning, repository transformations, platform readiness, delivery, and runtime validation.
Discovery establishes the target; planning chooses and sequences the work.
BSC Analytics owns the process and repository transformations,
while the app team confirms whether each key or binding is sensitive.
BSC records that determination and the key's transformation disposition.

Repository changes declare value homes, configuration keys, and value-free secret references;
they do not provision platform resources or carry sensitive values.
For non-sensitive values, planning assigns one authoritative repository home.
The app team manages sensitive values in CyberArk synchronized to Azure Key Vault.
Platform provisioning and value delivery happen outside repository transformations.
Reproducible repository checks run in PR/CI;
required runtime injection is checked only after deployment and prerequisites are ready.
The existing run-scoped ledger remains the validation record and links to detailed evidence.

The generic process does not select a TLA's target platform, identity/access model,
or environment-specific acceptance behavior.
Resolve those through approved discovery and planning inputs.
Never collect or expose raw configuration or secret values.

## Lifecycle

```mermaid
flowchart TD
    A[Discovery and investigation<br/>Establish target; gather value-free evidence] --> B[Planning<br/>Choose transformations, repository scope, value homes, dependencies]
    B --> C{Ready to transform?}
    C -- No: missing or conflicting input --> P[Pause affected work; return clarification to owner or planning]
    C -- Yes --> D[Run independent transformations in parallel]
    D --> E[Application repository transformations<br/>PCF settings, config management, secret references]
    D --> F[Infrastructure repository transformation]
    E --> G[PR and CI<br/>Transformation evidence and required reproducible checks]
    F --> H[Infrastructure validation and deployment<br/>BSC provisions with Terraform]
    H --> I{Required infrastructure ready?}
    I -- No --> P
    I -- Yes --> J[Deploy application when required<br/>Use the approved TLA delivery path]
    G --> J
    J --> K[Runtime validation<br/>Check approved behavior and required injection]
    K --> L[Shared run-scoped ledger<br/>Record validation status and link detailed evidence]
    P --> M[Keep unrelated, independent work moving]
    M --> D
```

Discovery/investigation establishes the target before planning.
Planning defines the required transformations for each repository, including any common infrastructure repository,
and owns dependency sequencing.
Do not impose a universal order: independent transformations may proceed in parallel,
including alongside infrastructure work.
Prepare dependent application transformations while infrastructure work proceeds,
but wait to validate them until their required infrastructure is provisioned.

BSC Analytics owns the process and transformations, including application and infrastructure repository changes.
BSC provisions infrastructure with Terraform.
For Kubernetes targets, BSC deploys applications with Helm; otherwise, follow the approved TLA delivery path.
Application repositories deploy automatically when merged; infrastructure repositories may be deployed without merging.
Deployment is a prerequisite to applicable runtime validation, not a separate status in the shared ledger.

## Per-Key Determination and Value Handoff

Inventory metadata such as `likely-secret`, `not-indicated`, and `unknown` is a sensitivity signal, not a determination.
The app team confirms sensitive or non-sensitive status for each key or binding
and its applicable profile/environment scope.
BSC records the determination and owns the disposition using repository evidence and the approved plan.
A key cannot progress without a definitive sensitivity determination and supported disposition.

```mermaid
flowchart TD
    A[Value-free inventory and repository evidence] --> B[App team confirms sensitivity<br/>per key or binding and scope]
    B --> C{Confirmed and mapping supported?}
    C -- No --> P[Pause affected key or transformation<br/>Request clarification; no silent fallback]
    C -- Yes --> D[BSC records determination and disposition<br/>in transformation PR evidence]
    D --> E{Sensitive?}
    E -- No --> F[Planning assigns one authoritative repository value home]
    F --> G{Required value present?}
    G -- No --> H[Obtain missing value before provisioning]
    G -- Yes --> I[BSC records/provisions value in that repository home]
    H --> I
    I --> J[Consumers reference the single home]
    E -- Yes --> K[App team manages value in CyberArk]
    K --> L[CyberArk synchronizes value to Azure Key Vault]
    L --> M[Share key names/references only for integration]
    M --> N[Validate required injection after deployment]
    J --> O[Validate approved behavior after deployment when required]
```

### Disposition and ownership

- BSC records a disposition for each in-scope key or binding: remove, retain, map/rename/reformat, replace,
  or unresolved.
  Sensitivity classification and disposition are separate decisions.
- Planning assigns each non-sensitive value one authoritative repository home,
  such as the infrastructure repository or Helm values.
  Consumers reference that home; teams do not copy or pass the value between repositories.
  BSC provisions/records non-sensitive values there.
  If a required value is absent from all repositories, obtain it before provisioning.
- The app team manages sensitive values in CyberArk synchronized to Azure Key Vault.
  Repositories, PRs, logs, handoffs, and the shared ledger may contain key names and value-free references,
  never sensitive values.
- Compatible existing secret references may remain.
  Missing secret material is an external provisioning dependency: it does not prevent supported repository work,
  but it blocks runtime validation that requires injection.
  Ambiguous mappings or unsupported access patterns pause affected work without a silent fallback.
- PCF-bound settings and service bindings retain their separate conversion contract.
  Use repository evidence and documented target-platform conventions;
  do not silently drop or substitute behavior when a mapping is unsupported or unclear.

## Evidence and Validation

Each transformation creates value-free evidence in the target repository for only its own work and outputs.
The PR summarizes that evidence.
At minimum, record the repository, transformation, approved scope, applicability or skip rationale, supporting evidence,
and for each in-scope key or binding its name, profile/environment scope, app-team sensitivity determination,
BSC disposition, mapping rationale, changes, and unresolved transformation outcomes.
Do not put external dependency status or scheduling in transformation evidence;
the planner/orchestrator owns dependencies and scheduling.

CI records required repository validation evidence.
PR/CI checks cover reproducible, documented configuration behavior,
including supported refresh/reload behavior and expected handling of missing required settings.
Do not require exhaustive profile/path coverage, invent unsupported behavior,
or use CI to claim runtime injection has been proven.
After merge and deployment, validate required injection when the approved design requires it
and check the agreed runtime behavior in the target environment.
Human PR approval is sufficient for acceptance; unmet checks remain explicitly unverified or blocked.

The existing shared run-scoped ledger records concise validation status and links to detailed PR/CI
or deployed-environment evidence.
It is not a second inventory, a copy of transformation evidence, or a record of secret values.
Repository evidence does not claim that external provisioning is complete or that runtime validation passed.

## Readiness, Pauses, and Handoffs

- Missing or conflicting approved inputs, unknown sensitivity, ambiguous disposition,
  or unsupported mappings pause only the affected key or transformation and work that depends on it.
  Return the gap to the app team or planning owner; do not silently guess.
- A required shared prerequisite failure pauses all work that depends on it.
  Independent transformations continue where dependencies permit.
- Infrastructure transformation validation requires deployment so infrastructure is provisioned.
  Dependent application validation waits for that readiness.
  Runtime acceptance failure holds promotion for the affected application/environment and its dependents,
  not unrelated work.
- Repository transformation completion and platform readiness are separate.
  Repository descriptors/templates may declare required keys, references, profiles, and access needs;
  platform/resource/identity/access provisioning and applying or publishing values remain external handoffs.
- PR-linked transformation evidence records repository changes and outputs.
  The shared ledger links validation results.
  Do not create a deployment/provisioning status record or change the current-state inventory or ledger contracts.

## TLA Planning Inputs

Resolve these for each TLA through approved discovery, planning, and validation;
this generic process does not invent the answers:

- The target platform, configuration store, secret backend, and integration constraints.
  The approved secret backend is CyberArk synchronized to Azure Key Vault;
  planning must state integration and identity/access assumptions.
- In-scope repositories and transformations, dependencies, authoritative repository homes for non-sensitive values,
  and the approved delivery path.
- App-team sensitivity determinations per key/binding and profile/environment scope, plus BSC-recorded dispositions.
- Environment-specific runtime acceptance behavior,
  including which values/references must be injected and how supported bootstrap, precedence, refresh/reload,
  and missing-value behavior is verified.

## Source Decisions

This handoff consolidates
[Wayfinder Map 249](https://github.com/northerntrust-internal/apm0009577-bzl-replatform/issues/249) and its resolved
decisions: [237](https://github.com/northerntrust-internal/apm0009577-bzl-replatform/issues/237),
[238](https://github.com/northerntrust-internal/apm0009577-bzl-replatform/issues/238),
[241](https://github.com/northerntrust-internal/apm0009577-bzl-replatform/issues/241),
[242](https://github.com/northerntrust-internal/apm0009577-bzl-replatform/issues/242),
[243](https://github.com/northerntrust-internal/apm0009577-bzl-replatform/issues/243),
[250](https://github.com/northerntrust-internal/apm0009577-bzl-replatform/issues/250),
[251](https://github.com/northerntrust-internal/apm0009577-bzl-replatform/issues/251),
[252](https://github.com/northerntrust-internal/apm0009577-bzl-replatform/issues/252),
[253](https://github.com/northerntrust-internal/apm0009577-bzl-replatform/issues/253),
[254](https://github.com/northerntrust-internal/apm0009577-bzl-replatform/issues/254),
[255](https://github.com/northerntrust-internal/apm0009577-bzl-replatform/issues/255), and
[256](https://github.com/northerntrust-internal/apm0009577-bzl-replatform/issues/256).

Wayfinder Map 249 has no unresolved questions for the generic process;
TLA-specific choices remain for approved planning and validation.
