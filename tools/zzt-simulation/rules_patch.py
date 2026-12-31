"""The planner rule settled for the transformation page. It is deleted when its issue is built.

#291, azure networks: they are in the provisioned layer, because the deployment result supplies them.

Import after build_planning's own changes to the planner. `_slice` is cached, only to save time.
"""

from rp_schema import planner as P

real_slice, real_init = P._slice, P._Planner.__init__


cache = {}


def _slice(dump, layer, env, repo, tid):
    owner = tid if tid in P._owners()[1] else None
    if cache.get("dump") is not dump:
        cache.clear()
        cache["dump"] = dump
    key = (layer, env, repo, owner)
    if key not in cache:
        out = real_slice(dump, layer, env, repo, tid)
        nets = dump.get("networks")
        here = nets.get(env) if isinstance(nets, dict) else None
        azure = [n for n in here if n["kind"] == "azure"] if isinstance(here, list) else []
        if azure and layer == "infrastructure":
            out["networks"] = {env: [n for n in here if n["kind"] != "azure"]}
        elif azure and layer == "provisioned":
            out["networks"] = {env: azure}
        cache[key] = out
    return cache[key]


dumped = {}


def init(self, data, catalogs):
    real_init(self, data, catalogs)
    if dumped.get("target") is not data.target:  # one dump per target, so that _slice's cache is reused
        dumped.update(target=data.target, dump=self.dump)
    self.dump = dumped["dump"]


P._slice = _slice
P._Planner.__init__ = init
