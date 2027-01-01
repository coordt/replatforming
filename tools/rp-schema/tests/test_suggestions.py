"""Seam: `rp-schema target-state <tla>`, read through the suggestions it writes to each decision file (#219)."""

import json

import pytest
import yaml
from pytest import param

from rp_schema.models import DecisionFile
from rp_schema.planner import PlanError, decision_status, fingerprint, item_statuses
from rp_schema.suggestions import HOOKS, Hook

from .test_planner import META
from .test_target_state_agent import CURRENT, PLATFORM, answered, target_state, tla_repo

MIGRATE = answered(
    **{
        "will_migrate.repo1": {"will_migrate": True, "mirror_repo_url": "create"},
        "will_migrate.repo2": {"will_migrate": False, "reason": "kept"},
    }
)
DECIDED = {"target_platform": answered(**{"target_platform.TST": PLATFORM}), "will_migrate": MIGRATE}


def written(root, did):
    """The `suggestions` map of `decisions/<did>.json`, as written."""
    return json.loads((root / "data" / "tst" / "decisions" / f"{did}.json").read_text())["suggestions"]


def suggestions(root, did):
    """The suggested fields of `decisions/<did>.json`, by item ID, without `raised_by`."""
    return {i: {k: v for k, v in s.items() if k != "raised_by"} for i, s in written(root, did).items()}


def inputs(root, did):
    """Each suggestion's `raised_by.inputs`, by item ID."""
    return {i: s["raised_by"]["inputs"] for i, s in written(root, did).items()}


def with_current(root, **fields):
    """Overwrite current_state.yaml with CURRENT and these top-level fields."""
    (root / "data" / "tst" / "current_state.yaml").write_text(yaml.safe_dump(CURRENT | fields))


def run(root):
    """Run the target-state agent; it must succeed. Returns the target_state written."""
    result, ts = target_state(root)
    assert result.exit_code == 0, result.output
    return ts


def suggested(**items):
    """A Decision holding these suggestions and no answers."""
    return {"meta": META, "suggestions": items, "answers": {}}


PLATFORM_MAP = {"DEV": "DEV", "PROD": "PROD"}
POSTGRES = {
    "disposition": "migrate",
    "target_service": "Azure Database for PostgreSQL",
    "target_engine_version": "16",
    "migration_approach": "dump and restore",
}


# --- will_migrate ---


LISTING = "evidence/inventory-repositories.md"
NAMED = {"will_migrate": True, "mirror_repo_url": "create"}
LISTED_ONLY = {"will_migrate": False, "reason": "Not in the SDD. Only the organization's repository listing found it."}


def with_evidence(root, **documents):
    """Make tla_info.yaml's sources the listing (which names every repository) and these documents (None: missing)."""
    tla = root / "data" / "tst"
    (tla / "evidence").mkdir()
    files = {LISTING: "## repo1\n\n## repo2\n"} | {f"evidence/{n}.md": text for n, text in documents.items()}
    for rel, text in files.items():
        if isinstance(text, bytes):
            (tla / rel).write_bytes(text)
        elif text is not None:
            (tla / rel).write_text(text)
    info = yaml.safe_load((tla / "tla_info.yaml").read_text())
    info["meta"]["sources"] = dict.fromkeys(files, "0" * 64)
    (tla / "tla_info.yaml").write_text(yaml.safe_dump(info))


class TestSuggestedMigration:
    def test_a_repository_the_documents_name_migrates_and_one_only_the_listing_found_does_not(self, tmp_path):
        root = tla_repo(tmp_path)
        with_evidence(root, sdd="GitHub Repo: <https://x/REPO1/>", cmdb="nothing here")
        run(root)

        assert suggestions(root, "will_migrate") == {"will_migrate.repo1": NAMED, "will_migrate.repo2": LISTED_ONLY}
        assert inputs(root, "will_migrate")["will_migrate.repo2"] == [
            "evidence/cmdb.md",
            "evidence/sdd.md",
            "tla_info.application_repos.repo2",
        ]

    def test_the_cmdb_record_counts_and_a_longer_name_does_not(self, tmp_path):
        root = tla_repo(tmp_path)
        with_evidence(root, sdd="https://x/repo1-client", cmdb="The service is in repo2.")
        run(root)

        assert suggestions(root, "will_migrate") == {"will_migrate.repo1": LISTED_ONLY, "will_migrate.repo2": NAMED}

    @pytest.mark.parametrize("cmdb", [param(None, id="missing"), param(b"\xff\xfe\x00", id="not-utf8")])
    def test_an_unreadable_document_leaves_an_unnamed_repository_unanswered(self, tmp_path, cmdb):
        root = tla_repo(tmp_path)
        with_evidence(root, sdd="repo1", cmdb=cmdb)
        run(root)

        assert suggestions(root, "will_migrate") == {
            "will_migrate.repo1": NAMED,
            "will_migrate.repo2": {"mirror_repo_url": "create"},
        }

    @pytest.mark.parametrize(
        "source",
        [param("a\0b", id="nul-byte"), param("../outside.md", id="outside"), param("evidence", id="directory")],
    )
    def test_a_source_that_is_not_a_document_of_the_tla_leaves_no_answer(self, tmp_path, source):
        root = tla_repo(tmp_path)
        with_evidence(root, sdd="nothing here")
        info = root / "data" / "tst" / "tla_info.yaml"
        (info.parent.parent / "outside.md").write_text("repo2")
        doc = yaml.safe_load(info.read_text())
        doc["meta"]["sources"][source] = "0" * 64
        info.write_text(yaml.safe_dump(doc))
        run(root)

        assert suggestions(root, "will_migrate")["will_migrate.repo2"] == {"mirror_repo_url": "create"}

    def test_the_listing_alone_answers_nothing(self, tmp_path):
        root = tla_repo(tmp_path)
        with_evidence(root)
        run(root)

        assert suggestions(root, "will_migrate")["will_migrate.repo1"] == {"mirror_repo_url": "create"}


# --- target_platform ---


class TestSuggestedEnvironments:
    def test_current_names_are_suggested_under_the_reference_files_names(self, tmp_path):
        root = tla_repo(tmp_path)
        with_current(root, environments=["system", "uat", "prod"])
        run(root)

        assert suggestions(root, "target_platform")["target_platform.TST"] == {
            "target_platform": "ckp",
            "environments": ["DEV", "UAT", "PROD"],
            "environment_mapping": {"DEV": "system", "UAT": "uat", "PROD": "prod"},
        }

    @pytest.mark.parametrize(
        ("environments", "aliases"),
        [
            param(["system", "qa"], None, id="unlisted-name"),
            param(["system", "dev"], None, id="two-names-for-one-target"),
            param(["system"], "", id="empty-file"),
            param(["system"], "5", id="file-scalar"),
            param(["system"], "aliases:", id="aliases-null"),
            param(["system"], "aliases: [system]", id="aliases-list"),
            param(["system"], "aliases: {system: [DEV]}", id="alias-not-a-string"),
            param(["system"], "[", id="unreadable"),
        ],
    )
    def test_a_name_the_alias_list_cannot_place_gets_no_environments(self, tmp_path, environments, aliases):
        """A partial list would silently drop an environment, so a person answers both fields."""
        root = tla_repo(tmp_path)
        with_current(root, environments=environments)
        if aliases is not None:
            (root / "reference" / "environment-aliases.yaml").write_text(aliases)
        run(root)

        assert suggestions(root, "target_platform")["target_platform.TST"] == {"target_platform": "ckp"}


# --- config ---


def config_item(name, **fields):
    """A current_state config record, a plain non-secret env var in DEV and PROD unless overridden."""
    base = {"name": name, "kind": "env_var", "location": name.upper(), "access": "env_var", "is_secret": False}
    return base | {"environments": ["DEV", "PROD"]} | fields


LOOKUP = {"capability": "directory_lookup", "mechanisms": ["ldap"], "consumers": [{"file": "a.java"}]}


def repos(**repos):
    """current_state repositories with these fields."""
    return {r: {"url": f"https://x/{r}"} | f for r, f in repos.items()}


def store(environment):
    """A current_state data store record named orders, hosted in `environment`."""
    return {
        "name": "orders",
        "category": "relational",
        "engine": "Oracle",
        "engine_version": "19",
        "hosting": {"provider": "on-prem", "location": "dc1", "environment": environment},
        "purpose": "orders",
        "owner": "dba",
        "access": {"repo1": "read_write"},
        "schema_migration": "none",
    }


WITH_QA = PLATFORM | {"environments": ["DEV", "QA", "PROD"], "environment_mapping": PLATFORM_MAP | {"QA": "new"}}


# --- status rules and the cascade ---

SUGGESTED_PLATFORM = {"target_platform": "ckp", "environments": ["DEV", "PROD"], "environment_mapping": PLATFORM_MAP}


def accepted(fields, suggestion=None):
    """An answer accepted from `suggestion` (default: the same fields), carrying that suggestion's fingerprint."""
    return fields | {"decided_by": "A", "fingerprint": fingerprint(fields if suggestion is None else suggestion)}


def answers(**items):
    """A Decision holding these answers and no suggestions."""
    return {"meta": META, "suggestions": {}, "answers": items}


STATUS_ANSWERS = answers(
    **{
        "will_migrate.repo1": accepted(
            {"will_migrate": True, "mirror_repo_url": "https://x/m"}, {"mirror_repo_url": "https://x/m"}
        ),  # its suggestion is now `create`: stale
        "will_migrate.repo2": accepted({"will_migrate": False, "reason": "kept"}, NAMED),
        "will_migrate.gone": accepted(NAMED),
    }
)


FLAPPING_ANSWER = accepted(SUGGESTED_PLATFORM, {"target_platform": "ckp"})


def flapping(tmp_path, monkeypatch):
    """A TLA whose target_platform suggestion flips each time its answer is decided; returns its root."""
    monkeypatch.setitem(
        HOOKS, "target_platform", Hook(lambda c, _b: {"target_platform": "aca" if c.platform else "ckp"})
    )
    return tla_repo(tmp_path, target_platform=answers(**{"target_platform.TST": FLAPPING_ANSWER}))


class TestSuggestedItems:
    def test_a_first_run_suggests_the_tla_wide_items_and_one_item_per_repository(self, tmp_path):
        """Items with no `when`: will_migrate per tla_info repository, target_platform and business_unit per TLA."""
        root = tla_repo(tmp_path)
        run(root)

        assert suggestions(root, "will_migrate") == {
            "will_migrate.repo1": {"will_migrate": True, "mirror_repo_url": "create"},
            "will_migrate.repo2": {"will_migrate": True, "mirror_repo_url": "create"},
        }
        assert suggestions(root, "target_platform") == {
            "target_platform.TST": {
                "target_platform": "ckp",
                "environments": ["DEV", "PROD"],
                "environment_mapping": {"DEV": "DEV", "PROD": "PROD"},
            }
        }
        assert suggestions(root, "business_unit") == {"business_unit.TST": {"business_unit_abbr": "TEST"}}
        assert suggestions(root, "integrations") == {}  # waits on a decided target_platform
        assert json.loads((root / "data" / "tst" / "decisions" / "will_migrate.json").read_text())["answers"] == {}

    # --- the override rule ---

    def test_a_judgment_field_keeps_its_value_when_the_suggestion_has_a_reason(self, tmp_path):
        """target_platform keeps `aca` and its evidence; the mechanical fields are still rewritten."""
        judged = {"target_platform": "aca", "environments": ["X"], "reason": "the evidence rules ckp out"}
        judged["raised_by"] = {"inputs": ["evidence/platform.md"]}
        root = tla_repo(
            tmp_path,
            target_platform=suggested(**{"target_platform.TST": judged}),
            business_unit=suggested(**{"business_unit.TST": {"business_unit_abbr": "OTHER"}}),  # no reason
        )
        run(root)

        assert written(root, "target_platform") == {
            "target_platform.TST": judged
            | {
                "environments": ["DEV", "PROD"],
                "environment_mapping": PLATFORM_MAP,
                "raised_by": {"inputs": ["current_state.environments", "evidence/platform.md"]},
            }
        }
        assert suggestions(root, "business_unit") == {"business_unit.TST": {"business_unit_abbr": "TEST"}}


class TestSuggestionReasons:
    # --- raised_by ---

    def test_every_suggestion_names_the_inputs_behind_it(self, tmp_path):
        """Item IDs it waits on, and the current_state and tla_info fields it reads."""
        accepted_repo1 = accepted(NAMED)
        root = tla_repo(tmp_path, **DECIDED | {"will_migrate": answers(**{"will_migrate.repo1": accepted_repo1})})
        with_current(root, repositories=repos(repo1={"config_items": [config_item("port")]}))
        run(root)

        assert inputs(root, "will_migrate") == {
            "will_migrate.repo1": ["tla_info.application_repos.repo1"],
            "will_migrate.repo2": ["tla_info.application_repos.repo2"],
        }
        assert inputs(root, "business_unit") == {"business_unit.TST": ["tla_info.business_unit_abbr"]}
        assert inputs(root, "config") == {
            "config.repo1.port": [
                "current_state.repositories.repo1.config_items.port",
                "target_platform.TST",
                "will_migrate.repo1",
            ]
        }
        assert inputs(root, "integrations") == {
            "integrations.settlement": ["current_state.integrations.settlement", "target_platform.TST"]
        }

    def test_a_judgment_item_keeps_the_evidence_files_the_skill_listed_even_without_a_reason(self, tmp_path):
        """The skill may list evidence without overriding; evidence on any other item is the command's to drop."""
        evidence = {"raised_by": {"inputs": ["evidence/bu.md"]}}
        root = tla_repo(
            tmp_path,
            business_unit=suggested(**{"business_unit.TST": {"business_unit_abbr": "OTHER"} | evidence}),
            will_migrate=suggested(**{"will_migrate.repo1": evidence}),
        )
        run(root)

        assert written(root, "business_unit") == {
            "business_unit.TST": {
                "business_unit_abbr": "TEST",
                "raised_by": {"inputs": ["evidence/bu.md", "tla_info.business_unit_abbr"]},
            }
        }
        assert inputs(root, "will_migrate")["will_migrate.repo1"] == ["tla_info.application_repos.repo1"]

    @pytest.mark.parametrize(
        ("iid", "status"),
        [
            param("target_platform.TST", "decided", id="judgment-target-platform-reason-is-envelope"),
            param("business_unit.TST", "decided", id="judgment-business-unit-reason-is-envelope"),
            param("infrastructure_configurations.storage", "decided", id="judgment-storage-reason-is-envelope"),
            param("infrastructure_configurations.apim", "decided", id="judgment-apim-reason-is-envelope"),
            param("infrastructure_configurations.core", "stale", id="core-reason-is-content"),
            param("config.repo1.port", "stale", id="config-reason-is-content"),
            param("capability_disposition.audit", "stale", id="capability-disposition-reason-is-content"),
        ],
    )
    def test_reason_is_suggestion_envelope_only_on_the_four_judgment_items(self, iid, status):
        """An answer fingerprinted without `reason` stays decided only where `reason` is envelope."""
        fields = {"name": "x"}
        d = DecisionFile.model_validate(
            {
                "meta": META,
                "suggestions": {iid: fields | {"reason": "because"}},
                "answers": {iid: fields | {"fingerprint": fingerprint(fields)}},
            }
        )

        assert item_statuses(d)[iid] == status

    def test_reason_outside_the_judgment_items_is_validated_against_the_catalog_schema(self):
        """A config suggestion's empty `reason` breaks the catalog's minLength; a target_platform one is envelope."""
        schema = {"type": "object", "properties": {"reason": {"type": "string", "minLength": 1}}}
        bad = {"meta": META, "suggestions": {"config.repo1.port": {"reason": ""}}, "answers": {}}

        with pytest.raises(PlanError, match=r"config\.repo1\.port: reason: "):
            decision_status("config", DecisionFile.model_validate(bad), {"schema": schema})

        judged = {"meta": META, "suggestions": {"target_platform.TST": {"reason": ""}}, "answers": {}}
        assert (
            decision_status("target_platform", DecisionFile.model_validate(judged), {"schema": schema})[0]
            == "proposed"
        )

    def test_business_unit_keeps_a_value_with_a_reason(self, tmp_path):
        """The evidence-backed abbreviation survives the rerun."""
        judged = {"business_unit_abbr": "OTHER", "reason": "the CMDB says OTHER"}
        root = tla_repo(tmp_path, business_unit=suggested(**{"business_unit.TST": judged}))
        run(root)

        assert suggestions(root, "business_unit") == {"business_unit.TST": judged}


class TestSuggestionValues:
    def test_infrastructure_configurations_follow_the_mechanical_clauses_and_requires(self, tmp_path):
        """Own clauses, then requires; storage keeps a judged `needed`; apim defaults to not needed."""
        storage = {"needed": True, "rationale": "blob storage in evidence", "reason": "evidence/storage.md"}
        root = tla_repo(
            tmp_path,
            **DECIDED,
            data_storage=answered(**{"data_storage.orders.DEV": POSTGRES}),
            infrastructure_configurations=suggested(
                **{
                    "infrastructure_configurations.storage": storage,
                    "infrastructure_configurations.apim": {"needed": True, "rationale": "no reason, so not kept"},
                }
            ),
        )
        with_current(root, data_storage=[store("DEV")])
        run(root)

        got = suggestions(root, "infrastructure_configurations")

        assert {i.removeprefix("infrastructure_configurations."): s["needed"] for i, s in got.items()} == {
            "core": True,
            "backup_vault": True,  # postgres and storage require it
            "recovery_vault": True,  # windows_vm requires it
            "storage": True,  # kept
            "postgres": True,
            "mssql": False,
            "windows_vm": True,
            "data_factory": True,
            "aks": False,
            "aca": True,
            "apim": False,
        }
        assert got["infrastructure_configurations.storage"] == storage
        assert got["infrastructure_configurations.backup_vault"]["rationale"] == "required by postgres, storage"
        assert got["infrastructure_configurations.aca"]["rationale"] == "target_platform is aca"

    def test_infrastructure_rationales_state_why_not_the_catalog_prose(self, tmp_path):
        """windows_vm and data_factory are migration only; a configuration not needed says why."""
        root = tla_repo(tmp_path, **DECIDED, data_storage=answered(**{"data_storage.orders.DEV": POSTGRES}))
        with_current(root, data_storage=[store("DEV")])
        run(root)

        rationale = {
            i.removeprefix("infrastructure_configurations."): s["rationale"]
            for i, s in suggestions(root, "infrastructure_configurations").items()
        }

        assert rationale == {
            "core": "always needed: holds the Key Vault for key_vault_secrets",
            "backup_vault": "required by postgres",
            "recovery_vault": "required by windows_vm",
            "storage": "not needed: no evidence of blob or file storage",
            "postgres": "a data_storage item migrates to PostgreSQL",
            "mssql": "not needed: no data_storage item migrates to SQL Server",
            "windows_vm": "migration only: the migration method for data stores decided migrate",
            "data_factory": "migration only: the migration method for data stores decided migrate",
            "aks": "not needed: target_platform is not ckp",
            "aca": "target_platform is aca",
            "apim": "not needed: no evidence calls for a dedicated APIM",
        }
        assert inputs(root, "infrastructure_configurations")["infrastructure_configurations.postgres"] == [
            "data_storage.orders.DEV",
            "target_platform.TST",
        ]

    def test_a_configuration_another_needs_is_needed_over_a_kept_judgment(self, tmp_path):
        """An mssql migration requires storage, so a judged `needed: false` storage is needed; override dropped."""
        mssql = POSTGRES | {"target_service": "Azure SQL Database"}
        judged = {"needed": False, "rationale": "no blob storage", "reason": "evidence/storage.md shows none"}
        root = tla_repo(
            tmp_path,
            **DECIDED,
            data_storage=answered(**{"data_storage.orders.DEV": mssql}),
            infrastructure_configurations=suggested(**{"infrastructure_configurations.storage": judged}),
        )
        with_current(root, data_storage=[store("DEV")])
        run(root)

        assert suggestions(root, "infrastructure_configurations")["infrastructure_configurations.storage"] == {
            "needed": True,
            "rationale": "required by mssql",
        }

    def test_config_destinations_follow_secrecy_kind_and_retiring_consumers(self, tmp_path):
        """key_vault_secret, app_config, helm_value, none for unknown secrecy, remove when every consumer retires."""
        retiring = [{"file": "a.java", "capability": "directory_lookup"}]
        platform = PLATFORM | {
            "environments": ["DEV", "QA", "PROD"],
            "environment_mapping": PLATFORM_MAP | {"QA": "new"},
        }
        root = tla_repo(
            tmp_path,
            target_platform=answered(**{"target_platform.TST": platform}),
            will_migrate=MIGRATE,
            capability_disposition=answered(
                **{"capability_disposition.directory_lookup": {"disposition": "retire", "reason": "unused"}}
            ),
        )
        items = [
            config_item("db-password", is_secret=True),
            config_item("feature", kind="config_server", environments=["PROD"]),
            config_item("port"),
            config_item("token", is_secret="unknown"),
            config_item("ldap-url", consumers=retiring),
            config_item("mixed", consumers=[*retiring, {"file": "b.java"}]),  # a consumer with no capability blocks
        ]
        with_current(root, repositories=repos(repo1={"config_items": items}, repo2={"config_items": [items[0]]}))
        run(root)

        def item(name, **fields):
            return {"is_new": False, "repository": "repo1", "name": name, "environments": ["DEV", "PROD"]} | fields

        assert suggestions(root, "config") == {
            "config.repo1.db-password": item("db-password", destination="key_vault_secret"),
            "config.repo1.feature": item("feature", destination="app_config", environments=["PROD"]),
            "config.repo1.port": item("port", destination="helm_value"),
            "config.repo1.token": item("token"),
            "config.repo1.ldap-url": item("ldap-url", destination="remove"),
            "config.repo1.mixed": item("mixed", destination="helm_value"),
        }  # repo2 does not migrate
        assert "capability_disposition.directory_lookup" in inputs(root, "config")["config.repo1.ldap-url"]

    def test_a_decided_replace_mechanism_adds_its_required_contract_settings_as_new_items(self, tmp_path):
        """One new item per required setting, per migrating repository with an approved lookup, naming capability."""
        lookup = {"disposition": "approved_directory_lookup", "target": "department"}
        root = tla_repo(
            tmp_path,
            **DECIDED,
            ldap_attributes=answered(**{"ldap_attributes.repo1.department": lookup}),
            capability_disposition=answered(
                **{
                    "capability_disposition.directory_lookup": {
                        "disposition": "replace",
                        "mechanism": "microsoft_graph",
                    }
                }
            ),
        )
        with_current(root, repositories=repos(repo1={"capabilities": [LOOKUP]}, repo2={"capabilities": [LOOKUP]}))
        run(root)
        reason = "required by the microsoft_graph contract of the directory_lookup capability"

        assert suggestions(root, "config") == {
            f"config.repo1.{s}": {
                "is_new": True,
                "repository": "repo1",
                "name": s,
                "environments": ["DEV", "PROD"],
                "reason": reason,
            }
            for s in (
                "app_client_id",
                "authority",
                "graph_host",
                "scope",
                "tenant_id",
            )  # aca; client_id is not required
        }
        assert inputs(root, "config")["config.repo1.scope"] == [
            "capability_disposition.directory_lookup",
            "current_state.repositories.repo1.capabilities",
            "ldap_attributes.repo1.department",
            "target_platform.TST",
        ]

    # --- per-item types ---

    def test_capability_disposition_takes_the_catalog_suggestion_once_per_capability(self, tmp_path):
        """One item per capability across investigated repositories, from capabilities.yaml."""
        flyway = {"capability": "schema_migration", "mechanisms": ["flyway"], "consumers": [{"file": "m.java"}]}
        audit = {"capability": "audit", "mechanisms": ["log"], "consumers": [{"file": "z.java"}]}
        root = tla_repo(tmp_path, **DECIDED)
        with_current(
            root, repositories=repos(repo1={"capabilities": [LOOKUP, flyway]}, repo2={"capabilities": [audit]})
        )
        run(root)

        assert suggestions(root, "capability_disposition") == {
            "capability_disposition.directory_lookup": {"disposition": "replace", "mechanism": "microsoft_graph"},
            "capability_disposition.schema_migration": {"disposition": "retain"},
            "capability_disposition.audit": {},  # repo2 doesn't migrate; the catalog lacks `audit`
        }

    @pytest.mark.parametrize("decided", [DECIDED, {}], ids=["not-migrating", "will-migrate-undecided"])
    def test_a_capability_of_a_repository_that_does_not_migrate_raises_an_item(self, tmp_path, decided):
        """The item doesn't depend on `will_migrate`, and its inputs name the repositories that have it."""
        root = tla_repo(tmp_path, **decided)
        with_current(root, repositories=repos(repo2={"capabilities": [LOOKUP]}))
        run(root)

        assert inputs(root, "capability_disposition") == {
            "capability_disposition.directory_lookup": [
                "current_state.repositories.repo2.capabilities.capability.directory_lookup"
            ]
        }

    def test_ckp_cluster_suggests_the_only_candidate(self, tmp_path):
        """Exactly one candidate is suggested; several give no suggestion."""
        ckp = PLATFORM | {"target_platform": "ckp"}
        root = tla_repo(
            tmp_path,
            target_platform=answered(**{"target_platform.TST": ckp}),
            business_unit=answered(**{"business_unit.TST": {"business_unit_abbr": "BU"}}),
        )
        cluster = {"kind": "ckp_cluster", "subscription": "s", "egress_ranges": ["10.0.0.0/24"]}
        networks = {
            "ckp_cluster": {
                "BU": {
                    "DEV": [cluster | {"name": "dev-1"}],
                    "PROD": [cluster | {"name": "p-1"}, cluster | {"name": "p-2"}],
                }
            }
        }
        (root / "reference" / "networks.yaml").write_text(yaml.safe_dump(networks))
        run(root)

        assert suggestions(root, "ckp_cluster") == {
            "ckp_cluster.DEV": {"ckp_cluster": "dev-1"},
            "ckp_cluster.PROD": {},
        }


class TestSuggestedStores:
    def test_a_data_store_gets_an_item_where_a_target_environment_replaces_its_own(self, tmp_path):
        """Stores in DEV and PROD give DEV and PROD items; QA is `new`, so none."""
        root = tla_repo(tmp_path, target_platform=answered(**{"target_platform.TST": WITH_QA}))
        with_current(root, data_storage=[store("DEV"), store("PROD")])
        run(root)

        assert suggestions(root, "data_storage") == {
            "data_storage.orders.DEV": {"disposition": "migrate"},
            "data_storage.orders.PROD": {"disposition": "migrate"},
        }

    def test_an_integration_keeps_its_destinations_across_environment_mapping(self, tmp_path):
        """keep, with each mapped environment's current destination; `new` QA gets none."""
        root = tla_repo(tmp_path, target_platform=answered(**{"target_platform.TST": WITH_QA}))
        run(root)

        assert suggestions(root, "integrations") == {
            "integrations.settlement": {
                "disposition": "keep",
                "destinations": {"DEV": {"ip": "10.0.0.1", "ports": [22]}},
            }
        }

    def test_prose_data_conditions_raise_the_identity_items(self, tmp_path):
        """identity_crosswalk if a migrating lookup uses objectGUID; external_user_identity on external callers."""
        lookup = {"name": "find-user", "attributes_consumed": ["objectGUID", "mail"]}
        external = {"action": "read", "effect": "allow", "subjects": ["anyone"], "caller_type": "external_user"}
        authz = {"resources": [{"resource": "/orders", "actions": [external]}]}
        root = tla_repo(tmp_path, **DECIDED)
        with_current(root, repositories=repos(repo1={"ldap_lookups": [lookup], "authorization": authz}))
        run(root)

        assert suggestions(root, "identity_crosswalk") == {"identity_crosswalk.TST": {}}
        assert suggestions(root, "external_user_identity") == {"external_user_identity.TST": {}}

    def test_prose_data_conditions_ignore_repositories_that_do_not_migrate(self, tmp_path):
        """The same evidence in repo2, which stays, raises nothing."""
        lookup = {"name": "find-user", "attributes_consumed": ["objectGUID"]}
        root = tla_repo(tmp_path, **DECIDED)
        with_current(root, repositories=repos(repo2={"ldap_lookups": [lookup]}))
        run(root)

        assert suggestions(root, "identity_crosswalk") == {}

    def test_a_type_with_no_hook_keeps_its_suggestions(self, tmp_path, monkeypatch):
        """A decision type with no `HOOKS` entry is not rewritten."""
        monkeypatch.delitem(HOOKS, "runtime_profile")
        sizing = {"instances": 2, "cpu": "1", "memory": "2Gi"}
        root = tla_repo(tmp_path, **DECIDED, runtime_profile=suggested(**{"runtime_profile.DEV.repo1": sizing}))
        run(root)

        assert suggestions(root, "runtime_profile") == {"runtime_profile.DEV.repo1": sizing}


class TestCascade:
    def test_a_cascade_settles_and_a_rerun_changes_nothing(self, tmp_path):
        """Round 1 suggests target_platform, which decides the accepted answer; round 2 raises the items it gates."""
        root = tla_repo(tmp_path, target_platform=answers(**{"target_platform.TST": accepted(SUGGESTED_PLATFORM)}))

        ts = run(root)

        assert ts["target_platform"] == "ckp"
        assert list(suggestions(root, "integrations")) == ["integrations.settlement"]
        assert target_state(root, "--check")[0].exit_code == 0

    def test_answers_are_never_written(self, tmp_path):
        """Decided, stale and obsolete answers all come back exactly as they were."""
        root = tla_repo(tmp_path, will_migrate=STATUS_ANSWERS)
        run(root)

        written = json.loads((root / "data" / "tst" / "decisions" / "will_migrate.json").read_text())

        assert written["answers"] == STATUS_ANSWERS["answers"]

    def test_the_cascade_cap_leaves_oscillating_items_pending_and_fails_naming_them(self, tmp_path, monkeypatch):
        """A suggestion that flips each time its answer is decided never settles: 3 rounds, then a non-zero exit."""
        root = flapping(tmp_path, monkeypatch)

        result, ts = target_state(root)

        assert result.exit_code == 1

        message = result.output.strip().splitlines()[-1]
        assert message.startswith("tst: suggestions still changing after 3 rounds, left pending_decision: ")

        named = message.partition("pending_decision: ")[2].split(", ")
        assert {"target_platform.TST", "integrations.settlement"} <= set(named)  # and what it gates flaps with it
        assert ts["target_platform"] == ts["environments"] == "pending_decision"

        written = json.loads((root / "data" / "tst" / "decisions" / "target_platform.json").read_text())
        assert written["answers"] == {"target_platform.TST": FLAPPING_ANSWER}

    def test_at_the_cascade_cap_the_plan_agrees_the_held_decision_is_open(self, tmp_path, monkeypatch):
        """plan.yaml is planned from the held answers, so it does not count the oscillating Decision as made."""
        root = flapping(tmp_path, monkeypatch)

        assert target_state(root)[0].exit_code == 1

        plan = yaml.safe_load((root / "data" / "tst" / "plan.yaml").read_text())
        assert next(n for n in plan["nodes"] if n["task_id"] == "target_platform")["status"] == "planned"

    def test_suggestions_read_the_target_state_rebuilt_each_round(self, tmp_path, monkeypatch):
        """Round 1 raises target_platform, which decides the accepted answer; round 2 sees it in the target state."""
        monkeypatch.setitem(
            HOOKS, "business_unit", Hook(lambda c, _b: {"business_unit_abbr": str(c.target["target_platform"])})
        )
        root = tla_repo(tmp_path, target_platform=answers(**{"target_platform.TST": accepted(SUGGESTED_PLATFORM)}))
        run(root)

        assert suggestions(root, "business_unit") == {"business_unit.TST": {"business_unit_abbr": "ckp"}}

    @pytest.mark.parametrize(
        ("file", "edit"),
        [
            param("decisions.yaml", {"for_each": 5}, id="malformed-for-each-scalar"),
            param("decisions.yaml", {"when": "always"}, id="malformed-when-scalar"),
            param("decisions.yaml", {"when": [5, {"decided": "x"}]}, id="malformed-when-entries"),
            param("decisions.yaml", {"item_id": None}, id="malformed-item-id-null"),
            param("decisions.yaml", {"item_id": "integrations.{nope}"}, id="item-id-unbound-placeholder"),
            param("infrastructure-configurations.yaml", "5", id="malformed-configurations-file-scalar"),
            param("infrastructure-configurations.yaml", "[1, 2]", id="malformed-configurations-file-list"),
            param(
                "infrastructure-configurations.yaml",
                "configurations: {core: {requires: 5}}",
                id="malformed-requires-scalar",
            ),
            param(
                "capabilities.yaml",
                "capabilities: {directory_lookup: {suggestion: 5}}",
                id="malformed-suggestion-scalar",
            ),
            param(
                "capabilities.yaml",
                "capabilities: {directory_lookup: {suggestion: {colour: red}}}",
                id="suggestion-field-no-item-has",
            ),
            param("networks.yaml", "ckp_cluster: 5", id="malformed-ckp-cluster-scalar"),
        ],
    )
    def test_a_malformed_trigger_or_reference_file_raises_no_items_and_does_not_crash(self, tmp_path, file, edit):
        """A trigger or reference file of the wrong shape gives no item or no suggested value, never a traceback."""
        root = tla_repo(tmp_path, **DECIDED)
        with_current(root, repositories=repos(repo1={"capabilities": [LOOKUP]}))
        path = root / "reference" / file
        if isinstance(edit, dict):
            doc = yaml.safe_load(path.read_text())
            doc["decisions"]["integrations"]["trigger"] |= edit
            path.write_text(yaml.safe_dump(doc))
        else:
            path.write_text(edit)

        result, _ = target_state(root)

        assert result.exception is None or isinstance(result.exception, SystemExit), result.output

        if isinstance(edit, dict):
            assert result.exit_code == 0, result.output
            assert suggestions(root, "integrations") == {}


class TestAnswerStatus:
    def test_a_matching_fingerprint_decides_the_item(self, tmp_path):
        """repo2's answer was accepted from today's suggestion, so its field is the answer."""
        ts = run(tla_repo(tmp_path, will_migrate=STATUS_ANSWERS))

        assert ts["application_repos"]["repo2"] == {"will_migrate": False}

    def test_a_moved_suggestion_makes_its_answer_stale(self, tmp_path):
        """repo1's answer was accepted from another suggestion, so its fields are `pending_decision`."""
        ts = run(tla_repo(tmp_path, will_migrate=STATUS_ANSWERS))

        assert ts["application_repos"]["repo1"] == {
            "will_migrate": "pending_decision",
            "mirror_repo_url": "pending_decision",
        }

    def test_an_item_no_longer_raised_is_obsolete(self, tmp_path):
        """`gone` is not in tla_info, so it gets no suggestion and no target field."""
        root = tla_repo(tmp_path, will_migrate=STATUS_ANSWERS)

        ts = run(root)

        assert sorted(suggestions(root, "will_migrate")) == ["will_migrate.repo1", "will_migrate.repo2"]
        assert "gone" not in ts["application_repos"]
