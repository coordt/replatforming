"""The catalog changes the planning page needs, applied to the temporary copy of reference/.

- #231: one repository transformation moves the application code to the new database engine.
- #285: BSC's basic check comes before the app team's verification.
- #284: an environment's deployment and data move wait until every repository is validated in the previous one.
"""

from pathlib import Path

from rp_schema import planner as P

from catalog_patch import once

VALIDATION = ("app_basic_check_ckp", "app_verify_ckp")  # ponytail: ckp only, ZZT has no aca nodes
_generated_edges = P._Planner.generated_edges


def _with_gate(self):
    """#284. The catalog has no way to say this yet, so the edges are added here."""
    _generated_edges(self)
    envs = self.envs or []
    for key in list(self.nodes):
        if key[0] in ("app_deploy_ckp", "data_store_move") and envs.index(key[1]):
            previous = envs[envs.index(key[1]) - 1]
            self.nodes[key] |= {((t, previous, r), "requires", None) for t in VALIDATION for r in self.migrating}


P._Planner.generated_edges = _with_gate


def patch_planning(ref: Path):
    p = ref / "tasks.yaml"
    p.write_text(
        once(
            p.read_text(),
            "  helm_values:\n",
            """  database_engine_change:
    duration_days: 0.5
    scope: repository
    group: data_stores
    executor: {skill: transformations/database_engine_change.md}
    trigger: {applies_when: {item: "data_storage.*", disposition: migrate}}
    reads: [infrastructure]
    requires: [data_store_schema]
    changes_repository: application

  helm_values:
""",
        )
    )

    t = p.read_text()
    head, verify = t.split("  app_verify_ckp:\n", 1)
    verify, rest = verify.split("  app_verify_aca:\n", 1)
    requires = """    requires:
      - app_deploy_ckp
      - data_store_connectivity_ckp
      - {task: data_store_move, when: moves_data_store}
"""
    p.write_text(
        head
        + """  app_basic_check_ckp:
    duration_days: 1
    scope: environment_repository
    group: deployment
    executor: {human: {role: bsc_team, instructions: docs/tasks/app_basic_check_ckp.md}}
    trigger: {applies_when: {item: "target_platform.*", target_platform: ckp}}
    reads: [application, provisioned]
"""
        + requires
        + "    environments_in_order: true\n\n  app_verify_ckp:\n"
        + once(verify, requires, "    requires: [app_basic_check_ckp]\n")
        + "  app_verify_aca:\n"
        + rest
    )

    p = ref / "readiness-checks.yaml"
    p.write_text(
        p.read_text().rstrip("\n")
        + """

  - id: app_basic_check_ckp
    question: Has the repository's application passed the basic check in the CKP environment?
    scope: environment_repository
    task: app_basic_check_ckp
    missing_finding: not_started
    discovery:
      performer: human
      source: The basic check ticket
      lookup: Confirm the environment's basic check passed and is recorded on the ticket.

  - id: database_engine_change
    question: Does the mirror's code work with the engine of the migrating data stores it uses?
    scope: repository
    task: database_engine_change
    discovery:
      performer: agent
      source: The mirror repository and its CI
      lookup: >
        Inspect the mirror's default branch for the change the question names, and confirm its CI build is green.
        A repository with no database means not_needed.
"""
    )
