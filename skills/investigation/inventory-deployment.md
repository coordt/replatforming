# Deployment inventory

This inventory investigation writes `data/<tla>/evidence/inventory-deployment.md`.
It records inventory facts only and never chooses a target (ADR 0022).
Extraction builds `environments`, `deployment` and `runtime_profile` in `current_state.yaml` from it.
`docs/data-current-state.md`, "Runtime Profile" and "Deployment", defines those fields.

If the document exists, refresh its entries and add any newly discovered repositories.

Title the document `<TLA> deployment inventory`

`data/<tla>/tla_info.yaml` is the authoritative repository scope.
Search each repository it lists, checked out under `workspace/`.

## What to read

Any of these can be a deployment source, and a manifest is not preferred over the others.

- PCF manifests (`manifest*.yml`) and their `vars-file`s
- Build files and scripts that push to PCF, such as a Gradle `cloudfoundry` block
- CI/CD workflows, for `cf push` and for which manifest, build file or profile each environment deploys

## Rules

1. **The deployment source is the file the deployment uses:** a manifest, a build file or a workflow.
   It is what `manifest_path` names in `current_state`.
2. **When sources disagree, the one that the workflow's push step names wins.**
   If the push step names none, record both, call it a conflict and ask the platform team.
3. **An environment is real when some workflow, manifest or build file deploys to it.**
   A profile such as `local` or `test` is not enough.
   A workflow that only rolls back shows that the environment exists, not that the application runs there,
   so ask the application team.
4. **A manifest that no environment uses goes in the report and not in `current_state`.**
5. **Record `SPRING_PROFILES_ACTIVE` by name, and report its value when it names an environment.**
   It isn't a secret, and nothing else ties a manifest to a profile file.

For every question, record who was asked, the date and the answer, or `unknown`.

## What to record

1. **Environments:** every environment the application is deployed to, under the name the repositories use,
   and the evidence that it is deployed to.
   When repositories use different names for what may be one environment, list the names side by side.
   Don't merge them.
2. **Deployed apps:** for each environment and repository,
   each PCF app with its deployment source and the attributes that source declares.
   Leave out anything that isn't declared, and don't fill in PCF defaults.
   List names of `env` entries and bound `services`, never their values, except as rule 5 says.
3. **Sizing:** declared instances, CPU, memory and disk quota per environment.
   CPU is `unknown` when no source declares it, and PCF manifests don't.
   Where `instances` isn't declared, ask the platform team.
   Actual utilization and peak load are `unknown` unless evidence gives them.
4. **Conflicts:** places where a manifest, a build file and a workflow disagree.
   Cite each side and say which one the deployment uses, or `unknown`.
5. **Unused manifests:** each manifest that no environment uses.

Cite every fact, and every answer someone gave, in this form:
`[source:<type>|path:workspace/<repository>/<file>|ref:<line-or-anchor>|observed:<YYYY-MM-DD>]`,
where `type` is `repo-file`, `tla-artifact`, `sdd`, `cmdb` or `user-statement`.
Don't claim that a source default is what runs in PCF.

## Layout

Use these sections: `Scope and provenance`, `Environments`, one `## <repository>` section per listed repository,
`Unknowns and conflicts`.
Use a table per repository (`Environment`, `App`, `Attribute`, `Declared value`, `Evidence`).
Say `none found in source` for a repository that deploys nothing.

Done when every listed repository has one section,
and every manifest found is either the source of a deployed app or listed as unused.
