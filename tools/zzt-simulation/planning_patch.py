"""The catalog changes the planning page needs, applied to the temporary copy of reference/.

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
"""
    )
