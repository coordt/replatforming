"""#284: an environment's deployment and data move wait until every repository is validated in the previous one."""

from rp_schema import planner as P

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
