"""The catalog changes the discovery page specifies, applied to a temporary copy of reference/ and to the suggestion hook.

- #266, inventory_repositories: lists the organization's repositories; every other investigation and will_migrate need it.
- #267, inventory_deployment: environments, deployment and runtime_profile from the PCF manifests.
- #266, will_migrate: suggests true for a repository the documents name, false for one only the listing found.
- #268, capability_disposition: covers every investigated repository, not only the migrating ones.
- #269, edge_routing: gets one
  mechanism per route instead of one for the TLA, and lists what the gateway does that no route's mechanism does.
"""

import re
from pathlib import Path

import yaml
from rp_schema import suggestions as S
from rp_schema.models import DecisionFile
from rp_schema.models.decisions import DecisionItem

NEW_TASKS = """  inventory_repositories:
    duration_days: 0.5
    scope: tla
    group: discovery
    executor: {skill: investigation/inventory-repositories.md}
    trigger: always
    reads: []
    requires: [tla_access]

"""
DEPLOYMENT_TASK = (
    NEW_TASKS.replace("inventory_repositories", "inventory_deployment")
    .replace("inventory-repositories", "inventory-deployment")
    .replace("[tla_access]", "[inventory_repositories]")
)


def once(text, old, new):
    assert text.count(old) == 1, (text.count(old), old)
    return text.replace(old, new)


def patch_reference(ref: Path):
    p = ref / "tasks.yaml"
    head, body = p.read_text().split("  inventory_description:\n", 1)
    disc, rest = body.split("  policy_exceptions:\n", 1)
    disc = disc.replace("requires: [tla_access", "requires: [inventory_repositories")
    disc = once(disc, "  inventory_eol:\n", DEPLOYMENT_TASK + "  inventory_eol:\n")
    p.write_text(head + NEW_TASKS + "  inventory_description:\n" + disc + "  policy_exceptions:\n" + rest)

    p = ref / "readiness-checks.yaml"
    entry = (
        "  - id: {id}\n    question: Has the {what} inventory been written for every in-scope repository?\n"
        "    scope: tla\n    task: {id}\n    discovery: *investigation_discovery\n\n"
    )
    t = once(
        p.read_text(),
        "  - id: inventory_eol\n",
        entry.format(id="inventory_repositories", what="repository")
        + entry.format(id="inventory_deployment", what="deployment")
        + "  - id: inventory_eol\n",
    )
    p.write_text(t)

    p = ref / "decisions.yaml"
    t = p.read_text()
    t = once(
        t,
        "A new repository opens an item; a removed one makes it obsolete.\n",
        "A new repository opens an item; a removed one makes it obsolete.\n    requires: [inventory_repositories]\n",
    )
    t = once(
        t,
        "requires: [inventory_description, inventory_configuration]",
        "requires: [inventory_description, inventory_configuration, inventory_deployment]",
    )
    t = once(
        t, "requires: [capability_health_reporting]", "requires: [capability_health_reporting, inventory_deployment]"
    )
    t = once(
        t,
        "requires: [capability_service_discovery, capability_messaging]",
        "requires: [capability_service_discovery, capability_messaging, capability_edge_routing]",
    )
    t, n = re.subn(
        r"(for_each: current_state\.repositories\.\{repository\}\.capabilities\.capability as capability\n"
        r"      when: )\[\*repo_migrates\]",
        r"\1[]",
        t,
    )
    assert n == 1
    t = once(
        t,
        """        disposition: {enum: [retain, replace, retire]}
        mechanism: {type: string, minLength: 1}
        reason: {type: string, minLength: 1}
      allOf:
        - if: {properties: {disposition: {const: replace}}, required: [disposition]}
          then: {required: [mechanism]}
""",
        """        disposition: {enum: [retain, replace, retire]}
        mechanism: {type: string, minLength: 1}
        routes:
          description: For edge_routing only, instead of mechanism. Inbound integration to its mechanism.
          type: object
          minProperties: 1
          additionalProperties: {enum: [central_apim, kubernetes_ingress, cluster_internal]}
        not_covered:
          description: For edge_routing only. What the old edge does that no route mechanism does.
          type: array
          items:
            type: object
            required: [name, decision]
            additionalProperties: false
            properties:
              name: {type: string, minLength: 1}
              decision: {enum: [edge_routing, security]}
        reason: {type: string, minLength: 1}
      allOf:
        - if: {properties: {disposition: {const: replace}}, required: [disposition]}
          then: {anyOf: [{required: [mechanism]}, {required: [routes]}]}
""",
    )
    p.write_text(t)

    p = ref / "capabilities.yaml"
    p.write_text(
        once(
            p.read_text(),
            """        description: Ingress rules on the target platform.
        transformations: []
""",
            """        description: Ingress rules on the target platform.
        transformations: []
      central_apim:
        description: Central API Management, for APIs called by a UI or by another TLA.
        transformations: []
      cluster_internal:
        description: A Kubernetes Service with no route from outside, for APIs called only inside the TLA.
        transformations: []
""",
        )
    )


def patch_suggestions(tla: Path):
    docs = " ".join(f.read_text().lower() for f in sorted((tla / "evidence").glob("zzt-*.md")))

    def will_migrate(_c, b):
        if b["repository"].lower() in docs:
            return {"will_migrate": True, "mirror_repo_url": "create"}
        return {
            "will_migrate": False,
            "reason": "Not in the SDD. Only the organization's repository listing found it.",
        }

    S.HOOKS["will_migrate"] = S.Hook(will_migrate)

    # the item model must accept `routes` and `not_covered`; build_discovery.py checks them against the catalog schema
    DecisionItem.model_config["extra"] = "allow"
    DecisionItem.model_rebuild(force=True)
    DecisionFile.model_rebuild(force=True)

    def edge_routing(ctx):
        repos = ctx.current["repositories"]
        web = {r for r, v in repos.items() if (v.get("description") or {}).get("type") == "web_frontend"}
        routes = {}
        for i in ctx.current["integrations"]:
            if i["direction"] != "inbound":
                continue
            caller, target = i["counterparty"], i["repositories_affected"][0]
            routes[S.slug(i["name"])] = (
                "kubernetes_ingress"
                if target in web
                else "cluster_internal"
                if caller in repos and caller not in web
                else "central_apim"
            )
        report = (tla / "evidence/capability-edge-routing.md").read_text()
        block = yaml.safe_load(re.search(r"```yaml\n(.*?)```", report, re.DOTALL)[1])
        left = [b for r in block["repositories"].values() for b in r.get("behaviors", [])]
        return {"disposition": "replace", "routes": routes, "not_covered": left} | S.inputs(
            *(
                f"current_state.integrations.{i['name']}"
                for i in ctx.current["integrations"]
                if i["direction"] == "inbound"
            ),
            "evidence/capability-edge-routing.md",
        )

    plain = S.HOOKS["capability_disposition"].suggest
    S.HOOKS["capability_disposition"] = S.Hook(
        lambda c, b: edge_routing(c) if b["capability"] == "edge_routing" else plain(c, b)
    )
