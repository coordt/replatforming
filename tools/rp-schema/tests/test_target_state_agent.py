"""Seams: `rp-schema target-state <tla> [--check]`, `planner.slices`, and the TargetState models (#216)."""

import json
import shutil
from unittest.mock import patch

import pytest
import yaml
from click.testing import CliRunner
from pydantic import TypeAdapter, ValidationError
from pytest import param

from rp_schema import planner, target_state_agent
from rp_schema.cli import cli
from rp_schema.lineage import holder, walk
from rp_schema.lineage_report import lineage_report
from rp_schema.models import CurrentState, DecisionFile, TargetState, TlaInfo
from rp_schema.planner import decision_status, fingerprint, load_catalogs, open_repositories, slices
from rp_schema.suggestions import config_removable
from rp_schema.target_state_agent import outputs
from tests.conftest import REFERENCE

from .test_planner import META, TARGET

TLA_INFO = {
    "meta": META,
    "tla": "TST",
    "apm_id": "apm1",
    "business_unit": "Testing",
    "business_unit_abbr": "TEST",
    "cost_center": 1,
    "dr_tier": 2,
    "app_owner": "o",
    "app_architect": "a",
    "health_notifications": [],
    "application_repos": {"repo1": "https://x/repo1", "repo2": "https://x/repo2"},
    "infrastructure_repos": ["https://x/apm1-tst-infrastructure"],
    "isolation_zone_repo": "https://x/apm1-tst-isolation-zone",
    "target_regions": ["eastus2"],
    "on_prem_access_required": "unknown",
}
CURRENT = {
    "meta": META,
    "repositories": {},
    "dependency_lifecycles": [],
    "data_storage": [],
    "integrations": [
        {
            "name": "settlement",
            "direction": "outbound",
            "counterparty": "bank",
            "protocol": "sftp",
            "repositories_affected": ["repo1"],
            "destinations": {"DEV": {"ip": "10.0.0.1", "ports": [22]}},
        }
    ],
    "environments": ["DEV", "PROD"],
    "runtime_profile": {},
    "deployment": {},
}
PLATFORM = {
    "target_platform": "aca",
    "environments": ["DEV", "PROD"],
    "environment_mapping": {"DEV": "DEV", "PROD": "PROD"},
}


def answered(**items):
    """A Decision whose items were added by hand with these fields (so they are decided).

    An integration needs a `name` then; where a current record holds the item, the record's name wins.
    """
    items = {i: ({"name": "by hand"} if i.startswith("integrations.") else {}) | f for i, f in items.items()}
    return {"meta": META, "suggestions": {}, "answers": {i: f | {"added_by_hand": True} for i, f in items.items()}}


def opened(*items):
    """A Decision whose items are suggested and unanswered (so they are open)."""
    return {"meta": META, "suggestions": {i: {} for i in items}, "answers": {}}


CATALOGS = load_catalogs(REFERENCE)
INVESTIGATIONS = sorted(
    c.id for c in CATALOGS.checks if (CATALOGS.tasks.tasks[c.task].executor.skill or "").startswith("investigation/")
)


def investigated(*left):
    """A readiness.yaml where every investigation but `left` is done, as when current_state.yaml exists."""
    return yaml.safe_dump({"meta": META, "checks": {c: {"status": "done"} for c in INVESTIGATIONS if c not in left}})


def tla_repo(tmp_path, **decisions):
    """A repo root with the real reference/ and data/tst holding fixtures and the given decision files."""
    shutil.copytree(REFERENCE, tmp_path / "reference")
    tla = tmp_path / "data" / "tst"
    (tla / "decisions").mkdir(parents=True)
    (tla / "tla_info.yaml").write_text(yaml.safe_dump(TLA_INFO))
    (tla / "current_state.yaml").write_text(yaml.safe_dump(CURRENT))
    (tla / "readiness.yaml").write_text(investigated())
    for did, d in decisions.items():
        (tla / "decisions" / f"{did}.json").write_text(json.dumps(d))
    return tmp_path


def target_state(root, *args):
    """Run `rp-schema target-state tst` and return (result, the target_state.yaml written, or None)."""
    result = CliRunner().invoke(cli, ["target-state", "tst", *args, "--root", str(root)])
    out = root / "data" / "tst" / "target_state.yaml"
    return result, yaml.safe_load(out.read_text()) if out.is_file() else None


SIZING = {"instances": 2, "cpu": "1", "memory": "2Gi"}


def built(tmp_path, **decisions):
    """Run on a TLA where target_platform is decided aca and repo1 migrates, plus these Decisions."""
    root = tla_repo(
        tmp_path,
        target_platform=answered(**{"target_platform.TST": PLATFORM}),
        will_migrate=answered(**{"will_migrate.repo1": {"will_migrate": True, "mirror_repo_url": "create"}}),
        **decisions,
    )
    result, ts = target_state(root)
    assert result.exit_code == 0, result.output
    return ts


# --- a fully decided TLA ---


def config_answer(name, destination, target_name, **fields):
    """A decided answer for discovered config key `name` of repo1 in DEV."""
    answer = {"is_new": False, "repository": "repo1", "name": name, "environments": ["DEV"]}
    return {f"config.repo1.{name}": answer | {"destination": destination, "target_name": target_name} | fields}


CONFIGURATIONS = ["core", "backup_vault", "recovery_vault", "storage", "postgres", "mssql"]
CONFIGURATIONS += ["windows_vm", "data_factory", "aks", "aca", "apim"]
EVERY_DECISION = {
    "will_migrate": {"will_migrate.repo1": {"will_migrate": True, "mirror_repo_url": "create"}},
    "target_platform": {
        "target_platform.TST": {
            "target_platform": "ckp",
            "environments": ["DEV"],
            "environment_mapping": {"DEV": "DEV"},
        }
    },
    "business_unit": {"business_unit.TST": {"business_unit_abbr": "PLACEHOLDER-BU"}},
    "ckp_cluster": {
        "ckp_cluster.DEV": {
            "ckp_cluster": "PLACEHOLDER-ckp-dev-cluster",
            "hostnames": ["orders.dev.example.com"],
            "namespace": "orders",
        }
    },
    "config": config_answer("db-password", "key_vault_secret", "tst-db-password", delivery="env_var")
    | config_answer("feature", "app_config", "orders/feature")
    | config_answer("port", "helm_value", "app.port"),
    "capability_disposition": {
        "capability_disposition.directory_lookup": {"disposition": "retain"},
        "capability_disposition.security": {"disposition": "replace", "mechanism": "entra_id"},
    },
    "ldap_attributes": {
        "ldap_attributes.repo1.objectGUID": {"disposition": "token_claim", "target": "oid"},
        "ldap_attributes.repo1.mail": {"disposition": "token_claim", "target": "email"},
        "ldap_attributes.repo1.department": {"disposition": "approved_directory_lookup", "target": "department"},
    },
    "graph_access": {
        "graph_access.TST": {"calling_identity": {"type": "workload_identity"}, "permissions": ["User.ReadBasic.All"]}
    },
    "app_roles": {
        "app_roles.repo1.mmd-services-admin": {
            "oes_path": "mmd/services/admin",
            "disposition": "app_role",
            "app_role": "MMD.Admin",
        }
    },
    "token_contract": {
        "token_contract.TST": {
            "token_type": "access_token",
            "allowed_callers": ["repo2"],
            "required_roles": ["MMD.Admin"],
        }
    },
    "identity_crosswalk": {"identity_crosswalk.TST": {"from": "objectGUID", "method": "mapping_table"}},
    "external_user_identity": {"external_user_identity.TST": {"subject_claim": "sub"}},
    "infrastructure_configurations": {
        f"infrastructure_configurations.{c}": {"needed": c in ("core", "aks"), "rationale": "decided"}
        for c in CONFIGURATIONS
    },
    "runtime_profile": {"runtime_profile.DEV.repo1": {"instances": 2, "cpu": "1", "memory": "2Gi", "storage": "1Gi"}},
    "deployment": {
        "deployment.DEV.repo1": {
            "workloads": [{"name": "app", "process_type": "web", "image": "registry/app:1", "ports": [8080]}]
        }
    },
    "data_storage": {
        "data_storage.orders.DEV": {
            "disposition": "migrate",
            "target_service": "Azure Database for PostgreSQL",
            "target_engine_version": "16",
            "migration_approach": "dump and restore",
        }
    },
    "integrations": {
        "integrations.settlement-file": {
            "disposition": "keep",
            "destinations": {"DEV": {"ip": "192.0.2.10", "ports": [22]}},
        }
    },
}
DECIDED_INFO = TLA_INFO | {
    "business_unit_abbr": "PLACEHOLDER-BU",
    "application_repos": {"repo1": "https://x/repo1"},
    "on_prem_access_required": True,
    "deployed_networks": {"DEV": {"tst-dev-vnet": {"subscription": "sub1", "cidr": "10.1.1.0/25"}}},
}
DECIDED_CURRENT = CURRENT | {
    "environments": ["DEV"],
    "repositories": {
        "repo1": {
            "url": "https://x/repo1",
            "capabilities": [
                {"capability": "directory_lookup", "mechanisms": ["ldap"], "consumers": [{"file": "a.java"}]},
                {"capability": "security", "mechanisms": ["oes"], "consumers": [{"file": "s.java"}]},
            ],
            "config_items": [
                {"name": n, "kind": k, "location": n, "access": "env_var", "is_secret": s, "environments": ["DEV"]}
                for n, k, s in (
                    ("db-password", "env_var", True),
                    ("feature", "config_server", False),
                    ("port", "env_var", False),
                )
            ],
            "ldap_lookups": [{"name": "find-user", "attributes_consumed": ["objectGUID", "mail", "department"]}],
            "authorization": {
                "oes_resource_url_map": [{"path": "/admin/**", "oes_path": "mmd/services/admin"}],
                "resources": [
                    {
                        "resource": "/admin",
                        "actions": [
                            {"action": "read", "effect": "allow", "subjects": ["x"], "caller_type": "external_user"}
                        ],
                    }
                ],
            },
        }
    },
    "data_storage": [
        {
            "name": "orders",
            "category": "relational",
            "engine": "Oracle",
            "engine_version": "19",
            "hosting": {"provider": "on-prem", "location": "dc1", "environment": "DEV"},
            "purpose": "orders",
            "owner": "dba",
            "access": {"repo1": "read_write"},
            "schema_migration": "none",
        }
    ],
    "integrations": [CURRENT["integrations"][0] | {"name": "Settlement File"}],
    "runtime_profile": {"DEV": {"repo1": {"instances": 2, "cpu": "1", "memory": "2Gi"}}},
    "deployment": {"DEV": {"repo1": [{"app_name": "app", "manifest_path": "manifest.yml"}]}},
}


def decided_tla(tmp_path, info=DECIDED_INFO, deployed=None):
    """Run the agent on a TLA where every Decision is made; returns (result, the target_state.yaml text).

    `deployed` is the text of task_results/infrastructure_deployed.yaml, absent when None.
    """
    root = tla_repo(tmp_path, **{did: answered(**items) for did, items in EVERY_DECISION.items()})
    tla = root / "data" / "tst"
    (tla / "tla_info.yaml").write_text(yaml.safe_dump(info))
    (tla / "current_state.yaml").write_text(yaml.safe_dump(DECIDED_CURRENT))
    if deployed is not None:
        (tla / "task_results").mkdir()
        (tla / "task_results" / "infrastructure_deployed.yaml").write_text(deployed)
    result, _ = target_state(root)
    out = tla / "target_state.yaml"
    return result, out.read_text() if out.is_file() else ""


# --- azure networks from the deployment (#291) ---

VNET = {"subscription": "sub2", "cidr": "10.2.0.0/25", "subnets": {"private": {"cidr": "10.2.0.0/27"}}}


def deployment_result(vnet=VNET):
    """task_results/infrastructure_deployed.yaml with one VNet, `tst-dev-deployed`, in DEV."""
    env = {"networks": {"tst-dev-deployed": vnet}, "ticket": "https://x/2"}
    return yaml.safe_dump({"meta": META, "environments": {"DEV": env}})


def azure(text):
    """DEV's `azure` records."""
    return [n for n in yaml.safe_load(text)["networks"]["DEV"] if n["kind"] == "azure"]


def test_without_a_tla_info_entry_the_azure_records_come_from_the_deployment(tmp_path):
    """The record says so, which puts it in the `provisioned` layer."""
    info = {k: v for k, v in DECIDED_INFO.items() if k != "deployed_networks"}

    result, text = decided_tla(tmp_path, info, deployment_result())

    assert result.exit_code == 0, result.output
    assert azure(text) == [{"name": "tst-dev-deployed", "kind": "azure", "from_deployment": True} | VNET]


def test_a_tla_info_entry_is_used_instead_of_the_deployment(tmp_path):
    """The two aren't compared."""
    result, text = decided_tla(tmp_path, deployed=deployment_result())

    assert result.exit_code == 0, result.output
    assert azure(text) == [{"name": "tst-dev-vnet", "kind": "azure", "subscription": "sub1", "cidr": "10.1.1.0/25"}]


@pytest.mark.parametrize("vnet", ["x", {"subscription": "sub2"}], ids=["scalar", "no-cidr"])
def test_a_malformed_deployed_network_is_reported(tmp_path, vnet):
    """It is named, not crashed on."""
    result, text = decided_tla(tmp_path, deployed=deployment_result(vnet))

    assert result.exit_code == 1
    assert "task_results/infrastructure_deployed.yaml" in result.output
    assert not text


# --- the container image (#281) ---

DEPLOYMENT = {
    "deployment.DEV.repo1": {
        "workloads": [{"name": "app", "process_type": "web", "image": "pending_decision", "ports": [8080]}]
    }
}


def mirrored(tmp_path, result=None):
    """A TLA with a decided deployment and, when `result` is text, task_results/mirror_repo.yaml."""
    root = tla_repo(
        tmp_path,
        target_platform=answered(**{"target_platform.TST": PLATFORM}),
        will_migrate=answered(**{"will_migrate.repo1": {"will_migrate": True, "mirror_repo_url": "create"}}),
        deployment=answered(**DEPLOYMENT),
    )
    if result is not None:
        path = root / "data" / "tst" / "task_results" / "mirror_repo.yaml"
        path.parent.mkdir()
        path.write_text(result)
    return root


def images(ts):
    """Each DEV workload's image of repo1."""
    return [w["image"] for w in ts["deployment"]["DEV"]["repo1"]["workloads"]]


def test_an_image_is_pending_until_mirror_repo_records_it(tmp_path):
    """The `deployment` answer doesn't supply the image."""
    result, ts = target_state(mirrored(tmp_path))

    assert result.exit_code == 0, result.output
    assert images(ts) == ["pending_task_result"]


def test_the_image_comes_from_the_mirror_repo_result(tmp_path):
    """One path per repository."""
    value = {"image": "registry/tst/repo1", "ticket": "https://x/1"}
    recorded = yaml.safe_dump({"meta": META, "repositories": {"repo1": value}})

    result, ts = target_state(mirrored(tmp_path, recorded))

    assert result.exit_code == 0, result.output
    assert images(ts) == ["registry/tst/repo1"]


@pytest.mark.parametrize(
    "text",
    ["- a\n", "repositories: [", "meta: {schema_version: 1}\nrepositories: x\n"],
    ids=["not-a-mapping", "not-yaml", "scalar-repositories"],
)
def test_a_malformed_mirror_repo_result_is_reported(tmp_path, text):
    """It is named, not crashed on."""
    result, ts = target_state(mirrored(tmp_path, text))

    assert result.exit_code == 1
    assert "task_results/mirror_repo.yaml" in result.output
    assert ts is None


# --- capabilities (#217) ---

LDAP = {"capability": "directory_lookup", "mechanisms": ["ldap"], "consumers": [{"file": "a.java"}]}
FLYWAY = {"capability": "schema_migration", "mechanisms": ["flyway"], "consumers": [{"file": "m.java"}]}
MIGRATING = {
    "target_platform": answered(**{"target_platform.TST": PLATFORM}),
    "will_migrate": answered(
        **{
            "will_migrate.repo1": {"will_migrate": True, "mirror_repo_url": "create"},
            "will_migrate.repo2": {"will_migrate": False, "reason": "kept"},
        }
    ),
}


def capability_repo(tmp_path, disposition, **repos):
    """A tla_repo whose current_state repositories have these capabilities, with this capability_disposition."""
    root = tla_repo(tmp_path, capability_disposition=disposition, **MIGRATING)
    current = CURRENT | {"repositories": {r: {"url": f"https://x/{r}", "capabilities": c} for r, c in repos.items()}}
    (root / "data" / "tst" / "current_state.yaml").write_text(yaml.safe_dump(current))
    return root


# --- an open item that names a repository (#290) ---


def both_repos_migrate(tmp_path, config):
    """The target state when repo1 and repo2 migrate, `repo2` has a config item `new`, and config is `config`."""
    moves = {"will_migrate": True, "mirror_repo_url": "create"}
    repos = answered(**{"will_migrate.repo1": moves, "will_migrate.repo2": moves})
    platform = answered(**{"target_platform.TST": PLATFORM})
    root = tla_repo(tmp_path, will_migrate=repos, target_platform=platform, config=config)
    item = {"name": "new", "kind": "env_var", "location": "NEW", "access": "env_var", "is_secret": False}
    record = {"url": "https://x/repo2", "capabilities": [], "config_items": [item | {"environments": ["DEV"]}]}
    path = root / "data" / "tst" / "current_state.yaml"
    path.write_text(yaml.safe_dump(CURRENT | {"repositories": {"repo2": record}}))
    result, ts = target_state(root)
    assert result.exit_code == 0, result.output
    return ts


def settled_config():
    """Decided answers: a secret, an App Config key, and a Helm value of repo1 and of repo2."""
    helm = config_answer("port", "helm_value", "app.port")["config.repo1.port"]
    return answered(
        **config_answer("db-password", "key_vault_secret", "tst-db-password", delivery="env_var"),
        **config_answer("feature", "app_config", "orders/feature"),
        **{"config.repo1.port": helm, "config.repo2.port": helm | {"repository": "repo2"}},
    )


def test_an_open_config_item_keeps_the_other_repositories_values(tmp_path):
    """repo2 has an open item: its Helm values wait; the rest keeps what was answered."""
    ts = both_repos_migrate(tmp_path, settled_config())

    assert ts["application_repos"]["repo1"]["helm_values"] == [
        {"key": "app.port", "item": "config.repo1.port", "environments": ["DEV"]}
    ]
    assert ts["application_repos"]["repo2"]["helm_values"] == "pending_decision"
    assert [s["name"] for s in ts["key_vault_secrets"]] == ["tst-db-password"]
    assert [k["key"] for k in ts["app_config_keys"]] == ["orders/feature"]


def test_an_open_config_item_of_an_unanswered_decision_leaves_every_value_pending(tmp_path):
    """With no answers there is nothing to keep."""
    ts = both_repos_migrate(tmp_path, opened())

    assert ts["key_vault_secrets"] == ts["app_config_keys"] == "pending_decision"
    assert {r["helm_values"] for r in ts["application_repos"].values()} == {"pending_decision"}


def test_an_open_item_of_a_dotted_repository_holds_back_only_that_repository():
    """`config.orders.api.flag` names `orders.api`, so the other repositories can go on."""
    d = DecisionFile.model_validate(
        answered(**{"config.repo1.port": {}}) | {"suggestions": {"config.orders.api.flag": {}}}
    )
    dtype = CATALOGS.decision_types["config"]

    assert open_repositories("config", d, dtype, {"repo1", "orders.api"}) == {"orders.api"}


def test_a_data_store_with_a_dot_in_its_name_is_built(tmp_path):
    """`data_storage.orders.db.DEV` is the store `orders.db` in DEV."""
    migrate = {
        "disposition": "migrate",
        "target_service": "postgres",
        "target_engine_version": "16",
        "migration_approach": "dump",
    }
    root = tla_repo(tmp_path, data_storage=answered(**{"data_storage.orders.db.DEV": migrate}))
    store = DECIDED_CURRENT["data_storage"][0] | {"name": "orders.db"}
    (root / "data" / "tst" / "current_state.yaml").write_text(yaml.safe_dump(CURRENT | {"data_storage": [store]}))

    result, ts = target_state(root)

    assert result.exit_code == 0, result.output
    assert [s["name"] for s in ts["data_storage"]] == ["orders.db"]


# --- retired configuration (#218) ---

RETIRE_LOOKUP = {"capability_disposition.directory_lookup": {"disposition": "retire", "reason": "unused"}}


def remove(name, repository="repo1"):
    """A decided `remove` config answer for `config.{repository}.{name}`."""
    return {
        f"config.{repository}.{name}": {
            "is_new": False,
            "repository": repository,
            "name": name,
            "environments": ["DEV"],
            "destination": "remove",
            "reason": "gone",
        }
    }


def config_repo(tmp_path, config, consumers, disposition=RETIRE_LOOKUP):
    """A capability_repo whose repo1 has an `ldap-url` config item with these consumers."""
    root = capability_repo(tmp_path, answered(**disposition), repo1=[LDAP])
    path = root / "data" / "tst" / "current_state.yaml"
    current = yaml.safe_load(path.read_text())
    item = {"name": "ldap-url", "kind": "env_var", "location": "LDAP_URL", "access": "env_var", "is_secret": False}
    current["repositories"]["repo1"]["config_items"] = [
        item | {"environments": ["DEV"]} | ({} if consumers is None else {"consumers": consumers})
    ]
    path.write_text(yaml.safe_dump(current))
    (root / "data" / "tst" / "decisions" / "config.json").write_text(json.dumps(config))
    return root


RETIRING = {"directory_lookup", "resilience"}


class TestTargetStateFile:
    def test_writes_target_state_from_answers_and_tla_info(self, tmp_path):
        """Answered items and tla_info fill their fields; open items' are `pending_decision`, the rest `unknown`."""
        root = tla_repo(tmp_path, target_platform=answered(**{"target_platform.TST": PLATFORM}))

        result, ts = target_state(root)

        assert result.exit_code == 0, result.output
        assert ts["target_platform"] == "aca"
        assert ts["environments"] == ["DEV", "PROD"]
        assert ts["environment_mapping"] == {"DEV": "DEV", "PROD": "PROD"}
        assert ts["infrastructure_repos"] == ["https://x/apm1-tst-infrastructure"]
        assert ts["regions"] == ["eastus2"]
        assert ts["on_prem_access_required"] == "unknown"

        pending = {"will_migrate": "pending_decision", "mirror_repo_url": "pending_decision"}
        assert ts["application_repos"] == {"repo1": pending, "repo2": pending}  # suggested, not yet answered
        assert ts["networks"] == "pending_decision"  # waits on business_unit

    def test_open_and_stale_items_make_their_fields_pending_decision(self, tmp_path):
        """Map-keyed answers land under their item's keys; an open or stale item's fields are `pending_decision`."""
        stale = {
            "meta": META,
            "suggestions": {"will_migrate.repo2": {"mirror_repo_url": "create"}},
            "answers": {"will_migrate.repo2": {"will_migrate": True, "mirror_repo_url": "create", "fingerprint": "0"}},
        }
        stale["answers"] |= answered(**{"will_migrate.repo1": {"will_migrate": True, "mirror_repo_url": "create"}})[
            "answers"
        ]
        root = tla_repo(
            tmp_path,
            target_platform=opened("target_platform.TST"),
            will_migrate=stale,
        )

        result, ts = target_state(root)

        assert result.exit_code == 0, result.output
        assert ts["target_platform"] == ts["environments"] == ts["environment_mapping"] == "pending_decision"
        assert ts["application_repos"] == {
            "repo1": {"will_migrate": True, "mirror_repo_url": "create", "helm_values": "pending_decision"},
            "repo2": {"will_migrate": "pending_decision", "mirror_repo_url": "pending_decision"},
        }
        assert ts["networks"] == "pending_decision"  # waits on target_platform
        assert ts["data_storage"] == "pending_decision"  # no items yet, and target_platform is open

    def test_records_built_from_answers_cite_their_item_id(self, tmp_path):
        """An integration record takes its name from current_state, the rest from its answer, and cites the item."""
        dest = {"DEV": {"ip": "10.9.9.9", "ports": [22]}}
        root = tla_repo(
            tmp_path,
            target_platform=answered(**{"target_platform.TST": PLATFORM}),
            integrations=answered(**{"integrations.settlement": {"disposition": "reroute", "destinations": dest}}),
        )

        result, ts = target_state(root)

        assert result.exit_code == 0, result.output
        assert ts["integrations"] == [
            {
                "name": "settlement",
                "direction": "outbound",
                "counterparty": "bank",
                "protocol": "sftp",
                "disposition": "reroute",
                "destinations": dest,
                "item": "integrations.settlement",
            }
        ]

    def test_an_integration_item_id_is_its_name_in_lowercase_kebab_case(self, tmp_path):
        """`Settlement File` is item `integrations.settlement-file`; its record keeps the current name."""
        root = tla_repo(tmp_path, target_platform=answered(**{"target_platform.TST": PLATFORM}))
        path = root / "data" / "tst" / "current_state.yaml"
        path.write_text(
            yaml.safe_dump(CURRENT | {"integrations": [CURRENT["integrations"][0] | {"name": "Settlement File"}]})
        )

        run_ok = target_state(root)[0]

        assert run_ok.exit_code == 0, run_ok.output

        suggested = json.loads((root / "data" / "tst" / "decisions" / "integrations.json").read_text())["suggestions"]
        assert list(suggested) == ["integrations.settlement-file"]

        answer = {"disposition": "keep", "destinations": {"DEV": {"ip": "10.0.0.1", "ports": [22]}}}
        (root / "data" / "tst" / "decisions" / "integrations.json").write_text(
            json.dumps(answered(**{"integrations.settlement-file": answer}))
        )
        result, ts = target_state(root)
        assert result.exit_code == 0, result.output
        found = {k: CURRENT["integrations"][0][k] for k in ("direction", "counterparty", "protocol")}
        record = {"name": "Settlement File", **found, **answer, "item": "integrations.settlement-file"}
        assert ts["integrations"] == [record]

    def test_a_record_the_target_model_rejects_fails_the_run_naming_the_item(self, tmp_path):
        """Only `retire` means absent from the target; any other record that does not validate is an error."""
        migrate = {
            "disposition": "migrate",
            "target_service": "pg",
            "target_engine_version": "16",
            "migration_approach": "x",
        }
        root = tla_repo(
            tmp_path,
            target_platform=answered(**{"target_platform.TST": PLATFORM}),
            data_storage=answered(**{"data_storage.ghost.DEV": migrate}),  # no current_state record named ghost
        )

        result, ts = target_state(root)

        assert result.exit_code == 1
        assert "tst: target_state: data_storage: data_storage.ghost.DEV: " in result.output
        assert ts is None

    def test_two_key_items_land_under_environment_then_repository(self, tmp_path):
        """`runtime_profile.DEV.repo1` is `runtime_profile.DEV.repo1` in the target state."""
        ts = built(tmp_path, runtime_profile=answered(**{"runtime_profile.DEV.repo1": SIZING | {"storage": "1Gi"}}))

        assert ts["runtime_profile"] == {"DEV": {"repo1": SIZING | {"storage": "1Gi"}}}

    def test_a_required_field_the_answer_leaves_out_is_unknown(self, tmp_path):
        """A decided runtime_profile with no storage gives `storage: unknown`."""
        ts = built(tmp_path, runtime_profile=answered(**{"runtime_profile.DEV.repo1": SIZING}))

        assert ts["runtime_profile"]["DEV"]["repo1"]["storage"] == "unknown"

    def test_a_rule_fills_a_field_of_a_record_an_answer_built(self, tmp_path):
        """The identity crosswalk's `to` comes from ldap-attribute-map.yaml, the rest from the answer."""
        crosswalk = {"from": "sAMAccountName", "method": "mapping_table"}

        ts = built(tmp_path, identity_crosswalk=answered(**{"identity_crosswalk.TST": crosswalk}))

        assert ts["authorization"]["identity_crosswalk"] == crosswalk | {"to": ["oid", "tid"]}

    def test_a_retired_answer_adds_no_record(self, tmp_path):
        """A `retire` integration is absent from the target state."""
        retire = {"disposition": "retire", "reason": "gone"}

        ts = built(tmp_path, integrations=answered(**{"integrations.settlement": retire}))

        assert ts["integrations"] == []

    def test_meta_fingerprints_hold_each_slice_fingerprint(self, tmp_path):
        """`meta.fingerprints` has one entry per slice, each `planner.fingerprint` of that slice."""
        root = tla_repo(
            tmp_path,
            target_platform=answered(**{"target_platform.TST": PLATFORM}),
            will_migrate=answered(**{"will_migrate.repo1": {"will_migrate": True, "mirror_repo_url": "create"}}),
        )
        _, ts = target_state(root)

        expected = {k: fingerprint(s) for k, s in slices(TargetState.model_validate(ts)).items()}

        assert sorted(ts["meta"]["fingerprints"]) == [
            "application.DEV.repo1",
            "application.PROD.repo1",
            "infrastructure.DEV",
            "infrastructure.PROD",
            "provisioned.DEV",
            "provisioned.PROD",
        ]
        assert ts["meta"]["fingerprints"] == expected


class TestDecisionFiles:
    def test_first_run_creates_decision_files_and_runs_the_planner(self, tmp_path):
        """Missing decision files are created with no answers; plan.yaml is written and matches `plan --check`."""
        root = tla_repo(tmp_path)

        result, _ = target_state(root)

        assert result.exit_code == 0, result.output

        tla = root / "data" / "tst"
        assert json.loads((tla / "decisions" / "config.json").read_text()) == {
            "meta": META,
            "suggestions": {},
            "answers": {},
        }
        assert result.output.strip().splitlines()[-1] == f"wrote {tla / 'plan.yaml'}"
        assert CliRunner().invoke(cli, ["plan", "tst", "--check", "--root", str(root)]).exit_code == 0

    def test_a_hand_formatted_answer_is_kept_and_rewritten_canonically(self, tmp_path):
        """The run keeps every answer; it only normalises the file's layout."""
        d = answered(**{"target_platform.TST": PLATFORM})
        root = tla_repo(tmp_path, target_platform=d)
        path = root / "data" / "tst" / "decisions" / "target_platform.json"
        path.write_text(json.dumps(d, indent=4))
        target_state(root)

        assert json.loads(path.read_text()) == d
        assert path.read_text().startswith('{\n  "meta": {\n    "schema_version": 1\n  },\n  "suggestions": {},\n')
        assert target_state(root, "--check")[0].exit_code == 0

    @pytest.mark.parametrize(
        "name",
        [
            param("target_state.yaml", id="target-state"),
            param("plan.yaml", id="plan"),
            param("decisions/will_migrate.json", id="decision-file"),
        ],
    )
    def test_check_writes_nothing_and_fails_on_any_stale_output(self, tmp_path, name):
        """`--check` passes right after a run, and names the one output that changed since."""
        root = tla_repo(tmp_path)

        assert target_state(root)[0].exit_code == 0
        assert target_state(root, "--check")[0].exit_code == 0

        path = root / "data" / "tst" / name
        edited = path.read_text() + ("\n" if name.endswith(".json") else "# edited\n")
        path.write_text(edited)
        result, _ = target_state(root, "--check")
        assert result.exit_code == 1
        assert result.output.strip() == f"tst: {name} is stale; run `rp-schema target-state tst`"
        assert path.read_text() == edited

    def test_check_on_a_first_run_fails_and_writes_nothing(self, tmp_path):
        """Nothing written yet means every output would change; `--check` creates none of them."""
        root = tla_repo(tmp_path)

        result, ts = target_state(root, "--check")

        assert result.exit_code == 1 and ts is None
        assert not (root / "data" / "tst" / "plan.yaml").exists()
        assert list((root / "data" / "tst" / "decisions").iterdir()) == []


class TestWriteFailures:
    def test_an_answer_saved_during_the_run_is_kept_and_nothing_is_written(self, tmp_path, monkeypatch):
        """The run read the decision files before the save, so writing its copies would erase the answer."""
        root = tla_repo(tmp_path)
        path = root / "data" / "tst" / "decisions" / "will_migrate.json"
        answer = json.dumps(answered(**{"will_migrate.repo1": {"will_migrate": False}}))

        def outputs_then_save(*args):
            out = outputs(*args)
            path.write_text(answer)
            return out

        monkeypatch.setattr("rp_schema.cli.outputs", outputs_then_save)
        result, ts = target_state(root)

        assert result.exit_code == 1
        assert "changed during the run" in result.output
        assert path.read_text() == answer
        assert ts is None

    @pytest.mark.parametrize(
        "name",
        [
            param("tla_info.yaml", id="tla-info"),
            param("current_state.yaml", id="current-state"),
            param("readiness.yaml", id="readiness"),
            param("decisions/config.json", id="decision-file"),
        ],
    )
    @pytest.mark.parametrize(
        "text",
        [
            param(None, id="missing"),
            param("null", id="malformed-null"),
            param("5", id="malformed-scalar"),
            param("[1, 2]", id="malformed-list"),
            param("{", id="malformed-unparsable"),
            param("{meta: {schema_version: 1}}", id="invalid-model"),
        ],
    )
    def test_malformed_input_fails_naming_the_file_and_writes_nothing(self, tmp_path, name, text):
        """A missing, null, scalar, non-mapping, unparsable or invalid input names itself; nothing is written."""
        if text is None and name in ("current_state.yaml", "readiness.yaml"):
            pytest.skip("not built yet at intake (#260)")
        if text is None and name.startswith("decisions/"):
            pytest.skip("a missing decision file is a first run, covered above")
        root = tla_repo(tmp_path, config=opened())
        path = root / "data" / "tst" / name
        if text is None:
            path.unlink()
        else:
            path.write_text(text)

        result, ts = target_state(root)

        assert result.exit_code == 1 and f"tst: {name}:" in result.output
        assert ts is None and not (root / "data" / "tst" / "plan.yaml").exists()

    def test_an_answer_the_target_state_rejects_fails_the_run(self, tmp_path):
        """Answers that build an invalid target state fail with the field named, and nothing is written."""
        bad = PLATFORM | {"environment_mapping": {"QA": "DEV"}}  # QA is not a target environment
        root = tla_repo(tmp_path, target_platform=answered(**{"target_platform.TST": bad}))

        result, ts = target_state(root)

        assert result.exit_code == 1 and "tst: target_state: " in result.output and "'QA'" in result.output
        assert ts is None

    def test_every_decision_sourced_leaf_accepts_pending_decision(self):
        """A leaf whose Lineage map row waits on a decision can hold `pending_decision` (discriminators aside)."""
        waits = {
            r["path"] for r in lineage_report(TargetState, CurrentState, TlaInfo, REFERENCE)["rows"] if r["waits"]
        }
        refused = []
        for row in walk(TargetState).rows:
            cls, name = holder(row) or row.fields[-1]
            if row.path not in waits or name == "kind":  # `kind` picks the record type; the record is pending instead
                continue
            try:
                TypeAdapter(cls.model_fields[name].annotation).validate_python("pending_decision")
            except ValidationError:
                refused.append(f"{cls.__name__}.{name}")

        assert sorted(set(refused)) == []


class TestDerivedFields:
    def test_a_fully_decided_tla_leaves_no_field_pending_or_unknown(self, tmp_path):
        """Every Decision made, every answer giving its values: nothing is `pending_decision` or `unknown`."""
        result, text = decided_tla(tmp_path)

        assert result.exit_code == 0, result.output
        assert "pending_decision" not in text
        assert "unknown" not in text

    def test_every_target_state_field_has_an_origin_in_the_lineage_map(self):
        """`rp-schema lineage` lists every field with where it comes from: no gaps for the agent to fill."""
        rows = lineage_report(TargetState, CurrentState, TlaInfo, REFERENCE)["rows"]

        assert {r["path"] for r in rows} == {r.path for r in walk(TargetState).rows}
        assert [r["path"] for r in rows if r["kind"] in (None, "gap")] == []

    def test_networks_come_from_tla_info_the_network_catalog_and_the_ckp_cluster_answer(self, tmp_path):
        """VNets from deployed_networks; on_prem from networks.yaml when access is required; the decided cluster."""
        _, text = decided_tla(tmp_path)

        assert yaml.safe_load(text)["networks"] == {
            "DEV": [
                {"name": "tst-dev-vnet", "kind": "azure", "subscription": "sub1", "cidr": "10.1.1.0/25"},
                {"name": "PLACEHOLDER-on-prem-dev", "kind": "on_prem", "ranges": ["192.0.2.0/24"]},
                {
                    "name": "PLACEHOLDER-ckp-dev-cluster",
                    "kind": "ckp_cluster",
                    "namespace": "orders",
                    "subscription": "PLACEHOLDER-subscription",
                    "hostnames": ["orders.dev.example.com"],
                    "egress_ranges": ["192.0.2.128/25"],
                },
            ]
        }

    def test_config_answers_give_secrets_keys_and_helm_values_citing_their_items(self, tmp_path):
        """Each config destination lands in its list, named by target_name, with its environments and consumers."""
        _, text = decided_tla(tmp_path)
        ts = yaml.safe_load(text)
        consumers = [{"repository": "repo1"}]

        assert ts["key_vault_secrets"] == [
            {
                "name": "tst-db-password",
                "delivery": "env_var",
                "items": ["config.repo1.db-password"],
                "environments": ["DEV"],
                "consumers": consumers,
            }
        ]
        assert ts["app_config_keys"] == [
            {
                "key": "orders/feature",
                "items": ["config.repo1.feature"],
                "environments": ["DEV"],
                "consumers": consumers,
            }
        ]
        assert ts["application_repos"]["repo1"]["helm_values"] == [
            {"key": "app.port", "item": "config.repo1.port", "environments": ["DEV"]}
        ]

    def test_identity_answers_give_the_workload_identity_and_authorization(self, tmp_path):
        """graph_access per environment; roles, claims, APIM policies and per-environment tokens from the answers."""
        _, text = decided_tla(tmp_path)

        ts = yaml.safe_load(text)

        assert ts["workload_identity"] == {"DEV": {"type": "workload_identity", "permissions": ["User.ReadBasic.All"]}}

        tenant = "00000000-0000-0000-0000-000000000001"
        assert ts["authorization"] == {
            "token_contract": {
                "token_type": "access_token",
                "allowed_callers": ["repo2"],
                "required_roles": ["MMD.Admin"],
                "by_environment": {
                    "DEV": {
                        "issuer": f"https://login.microsoftonline.com/{tenant}/v2.0",
                        "audience": "pending_task_result",
                        "tenant": tenant,
                    }
                },
            },
            "roles": ["MMD.Admin"],
            "claims": ["email", "oid"],
            "apim_policies": ["issuer", "audience", "tenant", "allowed_callers", "required_roles"],
            "identity_crosswalk": {"from": "objectGUID", "to": ["oid", "tid"], "method": "mapping_table"},
            "external_user_identity": {"subject_claim": "sub"},
        }

    def test_flows_wait_on_the_infrastructure_deployed_task_per_environment(self, tmp_path):
        """Every environment's flows are `pending_task_result` until infrastructure_deployed reports it."""
        _, text = decided_tla(tmp_path)

        assert yaml.safe_load(text)["flows"] == {"DEV": "pending_task_result"}


class TestCapabilities:
    def test_replace_moves_a_capability_to_its_mechanism_with_the_catalog_contract(self, tmp_path):
        """`replace` names the target mechanism and carries its contract settings, never a value."""
        disposition = answered(
            **{"capability_disposition.directory_lookup": {"disposition": "replace", "mechanism": "microsoft_graph"}}
        )
        root = capability_repo(tmp_path, disposition, repo1=[LDAP], repo2=[LDAP])

        result, ts = target_state(root)

        assert result.exit_code == 0, result.output

        graph = {"sensitivity": "not_secret", "required": True}
        assert ts["capabilities"] == [
            {
                "capability": "directory_lookup",
                "status": "replace",
                "mechanism": "microsoft_graph",
                "from_mechanisms": ["ldap"],
                "repositories": ["repo1"],  # repo2 does not migrate
                "contract": [
                    {"setting": "graph_host", "purpose": "Microsoft Graph endpoint"} | graph,
                    {"setting": "authority", "purpose": "Entra token authority for the Graph call"} | graph,
                    {"setting": "scope", "purpose": "Graph token scope"} | graph,
                    {
                        "setting": "client_id",
                        "purpose": "Client ID of a user_assigned calling identity only",
                        "sensitivity": "not_secret",
                        "required": False,
                    },
                    *[
                        {"setting": s, "purpose": f"{p} of the API's app registration, on aca only"}
                        | {"sensitivity": "not_secret", "required": False}
                        for s, p in [("app_client_id", "Client ID"), ("tenant_id", "Tenant ID")]
                    ],
                ],
            }
        ]

    def test_a_capability_only_a_non_migrating_repository_has_is_listed_without_repositories(self, tmp_path):
        """It has no contract: no migrating repository would bind its settings."""
        disposition = answered(
            **{"capability_disposition.directory_lookup": {"disposition": "replace", "mechanism": "microsoft_graph"}}
        )
        root = capability_repo(tmp_path, disposition, repo2=[LDAP])

        result, ts = target_state(root)

        assert result.exit_code == 0, result.output
        assert ts["capabilities"] == [
            {
                "capability": "directory_lookup",
                "status": "replace",
                "mechanism": "microsoft_graph",
                "from_mechanisms": [],
                "repositories": [],
            }
        ]

    def test_retain_and_retire_keep_the_current_mechanisms_with_no_contract(self, tmp_path):
        """`retain` keeps its mechanisms; `retire` carries its reason; neither has a contract."""
        disposition = answered(
            **{
                "capability_disposition.directory_lookup": {"disposition": "retire", "reason": "lookup is unused"},
                "capability_disposition.schema_migration": {"disposition": "retain"},
            }
        )
        liquibase = FLYWAY | {"mechanisms": ["liquibase"]}
        root = capability_repo(tmp_path, disposition, repo1=[LDAP, FLYWAY], repo2=[liquibase])

        result, ts = target_state(root)

        assert result.exit_code == 0, result.output
        assert ts["capabilities"] == [
            {
                "capability": "directory_lookup",
                "status": "retire",
                "from_mechanisms": ["ldap"],
                "repositories": ["repo1"],
                "reason": "lookup is unused",
            },
            {
                "capability": "schema_migration",
                "status": "retain",
                "from_mechanisms": ["flyway"],
                "repositories": ["repo1"],
            },
        ]

    def test_an_open_or_stale_disposition_makes_the_status_pending_decision(self, tmp_path):
        """Until its item is decided, a capability's status is `pending_decision` and it has no contract."""
        replace = {"disposition": "replace", "mechanism": "microsoft_graph"}
        disposition = {
            "meta": META,
            "suggestions": {
                "capability_disposition.directory_lookup": replace,
                "capability_disposition.schema_migration": {},
            },
            "answers": {"capability_disposition.directory_lookup": replace | {"fingerprint": "0"}},
        }
        root = capability_repo(tmp_path, disposition, repo1=[LDAP, FLYWAY])

        result, ts = target_state(root)

        assert result.exit_code == 0, result.output
        assert [(c["capability"], c["status"], "contract" in c) for c in ts["capabilities"]] == [
            ("directory_lookup", "pending_decision", False),
            ("schema_migration", "pending_decision", False),
        ]

    @pytest.mark.parametrize(
        ("mechanism", "contracts", "message"),
        [
            param(
                "graph_sdk",
                None,
                "decisions/capability_disposition.json: capability_disposition.directory_lookup: mechanism",
                id="mechanism-not-in-catalog",
            ),
            param(
                "microsoft_graph",
                "5",
                "capabilities.yaml: contracts.directory_lookup.microsoft_graph: ",
                id="malformed-contract-scalar",
            ),
            param(
                "microsoft_graph",
                "[{setting: x}]",
                "capabilities.yaml: contracts.directory_lookup.microsoft_graph: 0.purpose",
                id="malformed-contract-setting-missing-purpose",
            ),
        ],
    )
    def test_an_unknown_mechanism_or_malformed_contract_fails_and_writes_nothing(
        self, tmp_path, mechanism, contracts, message
    ):
        """A replace mechanism the catalog lacks, or a contract that is not a list of settings, names itself."""
        disposition = answered(
            **{"capability_disposition.directory_lookup": {"disposition": "replace", "mechanism": mechanism}}
        )
        root = capability_repo(tmp_path, disposition, repo1=[LDAP])
        if contracts is not None:
            caps = root / "reference" / "capabilities.yaml"
            doc = yaml.safe_load(caps.read_text())
            doc["contracts"]["directory_lookup"]["microsoft_graph"] = yaml.safe_load(contracts)
            caps.write_text(yaml.safe_dump(doc))

        result, ts = target_state(root)

        assert result.exit_code == 1 and f"tst: {message}" in result.output, result.output
        assert ts is None


class TestSlices:
    # --- slices ---

    def test_slices_cut_each_layer_by_environment_and_migrating_repository(self):
        """Infrastructure and provisioned slices per environment, application ones per environment and repo."""
        target = TargetState.model_validate(
            TARGET | {"networks": {"DEV": [], "UAT": [{"name": "corp", "kind": "on_prem", "ranges": ["10.0.0.0/8"]}]}}
        )

        s = slices(target)

        assert sorted(s) == [
            "application.DEV.repo1",
            "application.UAT.repo1",
            "infrastructure.DEV",
            "infrastructure.UAT",
            "provisioned.DEV",
            "provisioned.UAT",
        ]
        assert s["infrastructure.DEV"]["networks"] == {"DEV": []}
        assert "application_repos" not in s["infrastructure.DEV"]
        assert list(s["application.UAT.repo1"]["application_repos"]) == ["repo1"]

    def test_no_slices_while_environments_are_pending(self):
        """Until environments are decided there is nothing to cut by."""
        assert slices(TargetState.model_validate(TARGET | {"environments": "pending_decision"})) == {}


class TestRetiredConfig:
    def test_a_decided_remove_gives_a_retired_config_record(self, tmp_path):
        """One record per `remove` answer: its consumers, and the retiring capabilities among theirs."""
        consumers = [{"file": "a.java", "capability": "directory_lookup"}, {"file": "b.java", "capability": "audit"}]
        root = config_repo(tmp_path, answered(**remove("ldap-url")), consumers)

        result, ts = target_state(root)

        assert result.exit_code == 0, result.output
        assert ts["retired_config"] == [
            {"item": "config.repo1.ldap-url", "retired_capabilities": ["directory_lookup"], "consumers": consumers}
        ]

    def test_only_decided_remove_answers_give_records(self, tmp_path):
        """An open item or a decided non-remove gives no record; a consumer with no capability is left out."""
        keep = remove("kept")["config.repo1.kept"] | {"destination": "helm_value", "target_name": "kept"}
        config = answered(**{"config.repo1.kept": keep}, **remove("ldap-url"), **remove("new-key"))
        config["suggestions"]["config.repo1.open"] = {}
        lookup = {"file": "b.java", "capability": "directory_lookup"}
        root = config_repo(tmp_path, config, [{"file": "a.java"}, lookup])

        result, ts = target_state(root)

        assert result.exit_code == 0, result.output
        assert ts["retired_config"] == [
            {"item": "config.repo1.ldap-url", "retired_capabilities": ["directory_lookup"], "consumers": [lookup]},
            {"item": "config.repo1.new-key", "retired_capabilities": [], "consumers": []},  # no current record
        ]

    @pytest.mark.parametrize(
        ("consumers", "removable"),
        [
            param(
                [{"file": "a", "capability": "directory_lookup"}, {"file": "b", "capability": "resilience"}],
                True,
                id="every-consumer-retires",
            ),
            param([], False, id="no-consumers-maybe-a-discovery-gap"),
            param(None, False, id="consumers-absent"),
            param([{"file": "a", "capability": "directory_lookup"}, {"file": "b"}], False, id="no-capability-blocks"),
            param(
                [{"file": "a", "capability": "directory_lookup"}, {"file": "b", "capability": None}],
                False,
                id="null-capability-blocks",
            ),
            param(
                [{"file": "a", "capability": "directory_lookup"}, {"file": "b", "capability": "data_access"}],
                False,
                id="one-consumer-not-retiring",
            ),
            param("directory_lookup", False, id="malformed-not-a-list"),
            param({"capability": "directory_lookup"}, False, id="malformed-a-mapping"),
            param(["directory_lookup"], False, id="malformed-not-a-list-of-mappings"),
        ],
    )
    def test_config_removable_needs_consumers_that_all_retire(self, consumers, removable):
        """The `remove` rule #219 suggests by: >=1 consumer, each with a retiring capability."""
        assert config_removable(consumers, RETIRING) is removable


# --- start a plan at intake (#260) ---


def intake(tmp_path):
    """A new TLA: tla_info only, so no current_state, readiness or decisions/."""
    root = tla_repo(tmp_path)
    tla = root / "data" / "tst"
    for name in ("current_state.yaml", "readiness.yaml"):
        (tla / name).unlink()
    (tla / "decisions").rmdir()
    return root


def invoke(root, *args):
    """Run `rp-schema` with `args` on `root`."""
    return CliRunner().invoke(cli, [*args, "--root", str(root)])


def test_a_tla_with_only_tla_info_gets_a_target_state_and_a_plan(tmp_path):
    """Planning starts at intake (#260)."""
    root = intake(tmp_path)
    result, _ = target_state(root)
    assert result.exit_code == 0, result.output
    assert not (root / "data/tst/current_state.yaml").exists()
    assert not (root / "data/tst/readiness.yaml").exists()
    for command in ("plan", "readiness", "tickets"):
        args = [command, "tst"] if command != "plan" else ["plan", "tst", "--check"]
        done = invoke(root, *args)
        assert done.exit_code == 0, done.output
    assert invoke(root, "target-state", "tst", "--check").exit_code == 0


@pytest.mark.parametrize("name", ["current_state.yaml", "readiness.yaml"])
@pytest.mark.parametrize("text", ["null", "[", "meta: 1"])
def test_a_malformed_input_is_still_an_error(tmp_path, name, text):
    """Only a missing file reads as empty."""
    root = intake(tmp_path)
    (root / "data/tst" / name).write_text(text)
    result, ts = target_state(root)
    assert result.exit_code == 1
    assert name in result.output
    assert ts is None


def statuses(root):
    """Each node's status in plan.yaml, by task id."""
    nodes = yaml.safe_load((root / "data/tst/plan.yaml").read_text())["nodes"]
    return {n["task_id"]: n["status"] for n in nodes}


def test_at_intake_an_empty_decision_waits_and_its_list_is_pending(tmp_path):
    """Nothing is looked at, so nothing is finished."""
    root = intake(tmp_path)
    result, ts = target_state(root)
    assert result.exit_code == 0, result.output
    got = statuses(root)
    for did in ("config", "data_storage", "integrations", "identity_crosswalk", "runtime_profile"):
        assert got[did] == "waiting_on_inputs", did
    for did in ("will_migrate", "target_platform", "business_unit"):
        assert got[did] == "planned", did
    for name in ("data_storage", "integrations", "capabilities", "key_vault_secrets", "app_config_keys"):
        assert ts[name] == "pending_decision", name
    assert ts["retired_config"] == "pending_decision"


def no_integrations(tmp_path, readiness, **decisions):
    """target_platform decided and current_state holding no integration."""
    root = tla_repo(tmp_path, target_platform=answered(**{"target_platform.TST": PLATFORM}), **decisions)
    (root / "data/tst/current_state.yaml").write_text(yaml.safe_dump(CURRENT | {"integrations": []}))
    (root / "data/tst/readiness.yaml").write_text(readiness)
    result, ts = target_state(root)
    assert result.exit_code == 0, result.output
    return root, ts


def test_an_empty_decision_is_made_once_everything_is_investigated(tmp_path):
    """A TLA with no integrations ends with none."""
    root, ts = no_integrations(tmp_path, investigated())
    assert statuses(root)["integrations"] == "complete"
    assert ts["integrations"] == []


@pytest.mark.parametrize("left", ["capability_messaging", "capability_security"])
def test_an_empty_decision_waits_for_every_investigation(tmp_path, left):
    """capability_security is not in what `integrations` requires."""
    check = next(c.id for c in CATALOGS.checks if c.task == left)
    root, ts = no_integrations(tmp_path, investigated(check))
    assert statuses(root)["integrations"] == "waiting_on_inputs"
    assert ts["integrations"] == "pending_decision"


def test_an_empty_decision_waits_for_the_decisions_it_requires(tmp_path):
    """Investigations alone are not enough."""
    root = tla_repo(tmp_path)  # target_platform is not answered
    result, _ = target_state(root)
    assert result.exit_code == 0, result.output
    assert statuses(root)["data_storage"] == "waiting_on_inputs"


def test_a_list_two_decisions_feed_is_pending_while_either_is_empty_and_waiting(tmp_path):
    """`key_vault_secrets` comes from config, answered here, and ldap_attributes."""
    check = next(c.id for c in CATALOGS.checks if c.task == "capability_security")
    root = tla_repo(
        tmp_path,
        config=answered(**config_answer("db-password", "key_vault_secret", "p", delivery="env_var")),
    )
    (root / "data/tst/readiness.yaml").write_text(investigated(check))
    result, ts = target_state(root)
    assert result.exit_code == 0, result.output
    assert ts["key_vault_secrets"] == "pending_decision"


def test_filling_current_state_later_adds_no_follow_up(tmp_path):
    """No unanswered Decision was complete before."""
    root = intake(tmp_path)
    assert target_state(root)[0].exit_code == 0
    (root / "data/tst/current_state.yaml").write_text(yaml.safe_dump(CURRENT))
    (root / "data/tst/readiness.yaml").write_text(investigated())
    result, _ = target_state(root)
    assert result.exit_code == 0, result.output
    nodes = yaml.safe_load((root / "data/tst/plan.yaml").read_text())["nodes"]
    assert not [n for n in nodes if n.get("n")]
    assert target_state(root, "--check")[0].exit_code == 0


def test_the_gate_says_what_an_empty_decision_waits_on(tmp_path):
    """There is no open item to name, so it names the wait."""
    check = next(c.id for c in CATALOGS.checks if c.task == "capability_messaging")
    root, _ = no_integrations(tmp_path, investigated(check))
    result = invoke(root, "gate", "tst")
    assert "integrations: no items yet; waiting on capability_messaging" in result.output


def test_workload_identity_is_pending_while_graph_access_is_empty_and_waiting(tmp_path):
    """`{}` would say no identity is needed, before anyone has looked."""
    check = next(c.id for c in CATALOGS.checks if c.task == "capability_security")
    _, ts = no_integrations(tmp_path, investigated(check))
    assert ts["workload_identity"] == "pending_decision"


def test_the_agent_and_the_planner_agree_on_a_check_that_reads_the_target_state(tmp_path):
    """A false repo with a mirror_repo_url breaks `will_migrate_false_kept`, so the agent holds it `proposed` too."""
    answer = {"will_migrate": False, "reason": "r", "mirror_repo_url": "create"}
    root = tla_repo(tmp_path, will_migrate=answered(**{"will_migrate.repo1": answer}))
    seen = []

    def spy(did, *args):
        status, items = decision_status(did, *args)
        if did == "will_migrate":
            seen.append(status)
        return status, items

    with patch.object(target_state_agent, "decision_status", spy), patch.object(planner, "decision_status", spy):
        result, _ = target_state(root)

    assert result.exit_code == 0, result.output
    assert set(seen) == {"proposed"}
