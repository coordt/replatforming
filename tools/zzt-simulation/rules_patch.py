"""The planner rules settled for the transformation page. Each is deleted when its issue is built.

1. #289, follow-ups: a complete node whose inputs change has its check looked up again. Still `done` or `not_needed`: it takes
   the new fingerprints. Otherwise it gets a follow-up.
2. #290, open questions: an open item that names a repository, on a Decision that already has answers, holds back only readers
   of that repository's application slice.
3. #291, azure networks: they are in the provisioned layer, because the deployment result supplies them.

Import after build_planning's and planning_patch's own changes to the planner. `_slice` is cached, only to save time.
"""

from rp_schema import cli as C
from rp_schema import planner as P
from rp_schema import target_state_agent as T

real_plan, real_slice, real_settled, real_init = P.plan, P._slice, P._Planner._settled, P._Planner.__init__


def plan(data, catalogs, previous=None):
    if previous:
        p = P._Planner(data, catalogs)
        p.expand()
        latest = {n.key[:3]: n for n in sorted(previous.nodes, key=lambda n: n.n)}
        nodes = []
        for n in previous.nodes:
            key = n.key[:3]
            if n is latest[key] and n.status == "complete" and key in p.nodes and p.status(key)[0] == "complete":
                n = n.model_copy(update={"fingerprints": p.fingerprints(key, n.fingerprints)})
            nodes.append(n)
        previous = previous.model_copy(update={"nodes": nodes})
    return real_plan(data, catalogs, previous)


cache = {}


def _slice(dump, layer, env, repo, tid):
    owner = tid if tid == "mirror_repo" or tid in P._owners()[1] else None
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
    self.only = {}  # Decision -> the repositories its open items name, when that is all that is open
    for did, d in data.decisions.items():
        opened = [i for i, s in P.item_statuses(d).items() if s in ("open", "stale")]
        named = {i.split(".")[1] for i in opened if "." in i}
        if d.answers and opened and named <= self.repo_names:
            self.only[did] = named


def settled(self, key):
    slices = self.slices(key)
    if slices is None:
        return False
    for name, s in slices.items():
        layer, *rest = name.split(".")
        repo = rest[1] if len(rest) > 1 else None
        if P._unsettled(s):
            return False
        for d in self.feeds[layer]:
            if self.decisions[d][0] == "proposed" and (d not in self.only or repo in self.only[d]):
                return False
    return True


builder_settled, builder_lists = T._Builder._settled, T._Builder.config_lists


def open_repos(b):
    """The repositories config's open items name, when it already has answers. Rule 2 for the target-state agent."""
    opened = [i for i, s in b.items.get("config", {}).items() if s in ("open", "stale")]
    return {i.split(".")[1] for i in opened} if opened and b.answers.get("config") else set()


def config_lists(self):
    builder_lists(self)
    for repo in open_repos(self):
        self.doc["application_repos"][repo]["helm_values"] = T.PENDING


T._Builder._settled = lambda self, did: builder_settled(self, did) or (did == "config" and bool(open_repos(self)))
T._Builder.config_lists = config_lists
P.plan = plan
P._slice = _slice
P._Planner.__init__ = init
P._Planner._settled = settled
for module in (C, T):
    if getattr(module, "plan", None) is real_plan:
        module.plan = plan
