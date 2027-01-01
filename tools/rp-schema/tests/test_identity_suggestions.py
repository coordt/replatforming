"""Seam: `rp-schema target-state <tla>`, read through the identity group's suggestions (#223)."""

import pytest
from pytest import param

from .test_suggestions import DECIDED, LOOKUP, accepted, repos, run, suggestions, with_current
from .test_target_state_agent import PLATFORM, answered, target_state, tla_repo

REPLACE = {"disposition": "replace", "mechanism": "microsoft_graph"}
CAPS = answered(
    **{
        "capability_disposition.directory_lookup": REPLACE,
        "capability_disposition.security": {"disposition": "retain"},
    }
)
FIND = {
    "name": "find-user",
    "attributes_consumed": ["mail", "department", "sAMAccountName", "Mail", "favouriteColour"],
}
URL_MAP = [
    {"path": "/admin/**", "oes_path": "mmd/services/admin"},
    {"path": "/export/**", "oes_path": "mmd/services/view/export"},
    {"path": "/admin2/**", "oes_path": "mmd/services/admin"},
]


def identity_repo(tmp_path, **decisions):
    """repo1 migrates with a directory lookup and an OES url map; repo2 has the same but stays."""
    root = tla_repo(tmp_path, **(DECIDED | {"capability_disposition": CAPS} | decisions))
    repo = {"capabilities": [LOOKUP], "ldap_lookups": [FIND], "authorization": {"oes_resource_url_map": URL_MAP}}
    with_current(root, repositories=repos(repo1=repo, repo2=repo))
    return root


def lookup(target):
    """A decided approved_directory_lookup answer."""
    return {"disposition": "approved_directory_lookup", "target": target}


def app(**fields):
    """A deployment app record."""
    return {"app_name": "a", "manifest_path": "manifest.yml"} | fields


# --- the directory_lookup contract (left by #219) ---


def contract(*settings, repo="repo1"):
    """The new config items of the microsoft_graph contract for `repo`."""
    reason = "required by the microsoft_graph contract of the directory_lookup capability"
    item = {"is_new": True, "repository": repo, "environments": ["DEV", "PROD"], "reason": reason}
    return {f"config.{repo}.{s}": item | {"name": s} for s in settings}


def new_items(root):
    """The suggested config items that are new."""
    return {i: s for i, s in suggestions(root, "config").items() if s.get("is_new")}


class TestAttributeAndRoleNaming:
    def test_ldap_attributes_follow_the_attribute_map(self, tmp_path):
        """A claim wins, else the Graph property; unmapped gets no suggestion; names match case-insensitively."""
        root = identity_repo(tmp_path)
        run(root)

        assert suggestions(root, "ldap_attributes") == {
            "ldap_attributes.repo1.mail": {"disposition": "token_claim", "target": "email"},
            "ldap_attributes.repo1.Mail": {"disposition": "token_claim", "target": "email"},
            "ldap_attributes.repo1.department": {"disposition": "approved_directory_lookup", "target": "department"},
            "ldap_attributes.repo1.sAMAccountName": {
                "disposition": "approved_directory_lookup",
                "target": "onPremisesSamAccountName",
            },
            "ldap_attributes.repo1.favouriteColour": {},
        }  # repo2 does not migrate

    def test_app_roles_are_named_by_the_naming_function_once_per_oes_path(self, tmp_path):
        """reference/app-role-naming.md: uppercase prefix, `services` dropped, PascalCase rest."""
        root = identity_repo(tmp_path)
        run(root)

        assert suggestions(root, "app_roles") == {
            "app_roles.repo1.mmd-services-admin": {
                "oes_path": "mmd/services/admin",
                "disposition": "app_role",
                "app_role": "MMD.Admin",
            },
            "app_roles.repo1.mmd-services-view-export": {
                "oes_path": "mmd/services/view/export",
                "disposition": "app_role",
                "app_role": "MMD.ViewExport",
            },
        }

    @pytest.mark.parametrize(
        ("oes_path", "app_role"),
        [
            param("mmd/admin", "MMD.Admin", id="prefix-then-name"),
            param("mmd/services/bulk-load", "MMD.BulkLoad", id="services-dropped-hyphens-pascal-cased"),
            param("mmd/jobs/run", "MMD.JobsRun", id="segments-joined"),
        ],
    )
    def test_app_role_naming_matches_the_reference_table(self, tmp_path, oes_path, app_role):
        """The worked examples in reference/app-role-naming.md."""
        root = tla_repo(tmp_path, **DECIDED, capability_disposition=CAPS)
        authz = {"oes_resource_url_map": [{"path": "/x", "oes_path": oes_path}]}
        with_current(root, repositories=repos(repo1={"authorization": authz}))
        run(root)

        assert [s["app_role"] for s in suggestions(root, "app_roles").values()] == [app_role]


class TestGraphAccessAndTokenContract:
    @pytest.mark.parametrize(
        ("platform", "targets", "identity", "permission"),
        [
            param(
                "ckp", ["mail", "displayName"], "workload_identity", "User.ReadBasic.All", id="ckp-basic-properties"
            ),
            param("aca", ["mail", "department"], "user_assigned", "User.Read.All", id="aca-other-property"),
        ],
    )
    def test_graph_access_follows_the_platform_and_the_consumed_properties(
        self, tmp_path, platform, targets, identity, permission
    ):
        """Raised by a decided approved lookup; least-privilege permission from reference/ldap-graph.md."""
        attributes = answered(**{f"ldap_attributes.repo1.a{n}": lookup(t) for n, t in enumerate(targets)})
        root = identity_repo(
            tmp_path,
            target_platform=answered(**{"target_platform.TST": PLATFORM | {"target_platform": platform}}),
            ldap_attributes=attributes,
        )
        run(root)

        assert suggestions(root, "graph_access") == {
            "graph_access.TST": {"calling_identity": {"type": identity}, "permissions": [permission]}
        }

    def test_graph_access_waits_for_an_approved_lookup(self, tmp_path):
        """Only token claims decided: no Graph call, so no item."""
        claim = {"disposition": "token_claim", "target": "email"}
        root = identity_repo(tmp_path, ldap_attributes=answered(**{"ldap_attributes.repo1.mail": claim}))
        run(root)

        assert suggestions(root, "graph_access") == {}

    def test_token_contract_requires_the_union_of_the_decided_app_roles(self, tmp_path):
        """access_token; required_roles from app_role answers, dropped ones excluded; no allowed_callers."""
        roles = answered(
            **{
                "app_roles.repo1.a": {"oes_path": "mmd/a", "disposition": "app_role", "app_role": "MMD.B"},
                "app_roles.repo1.b": {"oes_path": "mmd/b", "disposition": "app_role", "app_role": "MMD.A"},
                "app_roles.repo1.c": {"oes_path": "mmd/c", "disposition": "app_role", "app_role": "MMD.A"},
                "app_roles.repo1.d": {"oes_path": "mmd/d", "disposition": "drop", "reason": "unused"},
            }
        )
        root = identity_repo(tmp_path, app_roles=roles)
        run(root)

        assert suggestions(root, "token_contract") == {
            "token_contract.TST": {"token_type": "access_token", "required_roles": ["MMD.A", "MMD.B"]}
        }

    @pytest.mark.parametrize(
        ("apps", "raised"),
        [
            param([app(routes=[{"route": "a.example.com"}])], True, id="http-route-raises"),
            param([app(routes=[{"route": "a.example.com", "protocol": "http2"}])], True, id="http2-route-raises"),
            param([app(routes=[{"route": "a.example.com", "protocol": "tcp"}])], False, id="tcp-route-does-not"),
            param([app(routes=[{"route": "a.example.com"}], no_route=True)], False, id="no-route-does-not"),
            param([app()], False, id="no-routes-does-not"),
        ],
    )
    def test_token_contract_is_raised_by_an_http_route_with_no_app_roles(self, tmp_path, apps, raised):
        """The second half of its `data:` condition, read from the migrating repositories' deployment records."""
        root = tla_repo(tmp_path, **DECIDED)
        deployment = {"DEV": {"repo1": apps, "repo2": [app(routes=[{"route": "b"}])]}}
        with_current(root, repositories=repos(repo1={}, repo2={}), deployment=deployment)
        run(root)
        want = {"token_contract.TST": {"token_type": "access_token", "required_roles": []}}

        assert suggestions(root, "token_contract") == (want if raised else {})


class TestLookupContractAndCascade:
    def test_the_directory_lookup_contract_goes_only_to_repositories_with_an_approved_lookup(self, tmp_path):
        """A token claim alone needs no Graph settings."""
        root = identity_repo(tmp_path, ldap_attributes=answered(**{"ldap_attributes.repo1.mail": lookup("mail")}))
        run(root)

        assert new_items(root) == contract("app_client_id", "authority", "graph_host", "scope", "tenant_id")

        claim = {"disposition": "token_claim", "target": "email"}
        root = identity_repo(tmp_path / "claims", ldap_attributes=answered(**{"ldap_attributes.repo1.mail": claim}))
        run(root)
        assert new_items(root) == {}

    def test_a_user_assigned_calling_identity_adds_client_id(self, tmp_path):
        """client_id is not required, but the catalog asks for it for a user_assigned identity."""
        graph = {"calling_identity": {"type": "user_assigned"}, "permissions": ["User.ReadBasic.All"]}
        root = identity_repo(
            tmp_path,
            ldap_attributes=answered(**{"ldap_attributes.repo1.mail": lookup("mail")}),
            graph_access=answered(**{"graph_access.TST": graph}),
        )
        run(root)

        assert new_items(root) == contract(
            "app_client_id", "authority", "client_id", "graph_host", "scope", "tenant_id"
        )

    def test_ckp_gets_no_app_registration_settings(self, tmp_path):
        """Workload Identity gives a ckp pod the app registration's client ID and tenant ID."""
        root = identity_repo(
            tmp_path,
            target_platform=answered(**{"target_platform.TST": PLATFORM | {"target_platform": "ckp"}}),
            ldap_attributes=answered(**{"ldap_attributes.repo1.mail": lookup("mail")}),
        )
        run(root)

        assert new_items(root) == contract("authority", "graph_host", "scope")

    # --- the cascade ---

    def test_the_identity_cascade_settles_in_one_run(self, tmp_path):
        """Accepted ldap_attributes and app_roles decide in round 1; graph_access, token_contract, contract follow."""
        department = {"disposition": "approved_directory_lookup", "target": "department"}
        admin = {"oes_path": "mmd/services/admin", "disposition": "app_role", "app_role": "MMD.Admin"}
        root = identity_repo(
            tmp_path,
            ldap_attributes={
                "meta": DECIDED["will_migrate"]["meta"],
                "suggestions": {},
                "answers": {"ldap_attributes.repo1.department": accepted(department)},
            },
            app_roles={
                "meta": DECIDED["will_migrate"]["meta"],
                "suggestions": {},
                "answers": {"app_roles.repo1.mmd-services-admin": accepted(admin)},
            },
        )
        run(root)

        assert suggestions(root, "graph_access") == {
            "graph_access.TST": {"calling_identity": {"type": "user_assigned"}, "permissions": ["User.Read.All"]}
        }
        assert suggestions(root, "token_contract") == {
            "token_contract.TST": {"token_type": "access_token", "required_roles": ["MMD.Admin"]}
        }
        assert new_items(root) == contract("app_client_id", "authority", "graph_host", "scope", "tenant_id")
        assert target_state(root, "--check")[0].exit_code == 0

    # --- malformed input ---

    @pytest.mark.parametrize(
        "attribute_map",
        [
            param("5", id="malformed-scalar"),
            param("[1, 2]", id="malformed-list"),
            param("attributes: 5", id="malformed-attributes-scalar"),
            param(
                "attributes: {mail: 5, department: {claim: 7, graph_property: [x]}}", id="malformed-attribute-entries"
            ),
        ],
    )
    def test_a_malformed_attribute_map_gives_no_suggestion_and_does_not_crash(self, tmp_path, attribute_map):
        """A wrong-shaped reference/ldap-attribute-map.yaml leaves every ldap_attributes item without a suggestion."""
        root = identity_repo(tmp_path)
        (root / "reference" / "ldap-attribute-map.yaml").write_text(attribute_map)
        run(root)

        got = suggestions(root, "ldap_attributes")

        assert got and all(s == {} for s in got.values())

    def test_an_oes_path_with_nothing_after_the_prefix_gets_no_app_role(self, tmp_path):
        """Empty and `services`-only segments leave no role name to suggest."""
        root = tla_repo(tmp_path, **DECIDED, capability_disposition=CAPS)
        authz = {"oes_resource_url_map": [{"path": "/x", "oes_path": "/mmd/services/"}]}
        with_current(root, repositories=repos(repo1={"authorization": authz}))
        run(root)

        assert suggestions(root, "app_roles") == {
            "app_roles.repo1.mmd-services": {"oes_path": "/mmd/services/", "disposition": "app_role"}
        }
