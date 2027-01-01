"""Seam: `rp-schema target-state <tla>`, read through the runtime_profile and deployment suggestions (#222)."""

import pytest
from pytest import param

from .test_suggestions import MIGRATE, inputs, repos, run, suggestions, with_current
from .test_target_state_agent import PLATFORM, answered, target_state, tla_repo

ENVS = {"environments": ["DEV", "QA", "PROD"], "environment_mapping": {"DEV": "DEV", "QA": "new", "PROD": "PROD"}}


def decided(platform):
    """target_platform decided `platform` over DEV, QA (new) and PROD; repo1 migrates, repo2 does not."""
    return {
        "target_platform": answered(**{"target_platform.TST": PLATFORM | ENVS | platform}),
        "will_migrate": MIGRATE,
    }


CKP = {"target_platform": "ckp"}


def deployed(root, *apps, env="DEV", **repo1):
    """current_state with these manifest apps for repo1 in `env`, then a run; returns the deployment suggestions."""
    with_current(root, repositories=repos(repo1=repo1, repo2={}), deployment={env: {"repo1": list(apps)}})
    run(root)
    return suggestions(root, "deployment")


def app(**fields):
    """A manifest app record named My_App with these declared attributes."""
    return {"app_name": "My_App", "manifest_path": "manifest.yml"} | fields


def workloads(root, *apps, **repo1):
    """The DEV item's workloads, keyed by name."""
    return {w["name"]: w for w in deployed(root, *apps, **repo1)["deployment.DEV.repo1"]["workloads"]}


class TestRuntimeProfile:
    def test_runtime_profile_is_sized_from_the_mapped_current_environment(self, tmp_path):
        """Sizing copies across environment_mapping, disk_quota as storage; `unknown` is left out; `new` gets none."""
        root = tla_repo(tmp_path, **decided({"target_platform": "aca"}))
        with_current(
            root,
            repositories=repos(repo1={}, repo2={}),
            runtime_profile={
                "DEV": {
                    "repo1": {
                        "instances": 2,
                        "cpu": "2 vCPU",
                        "memory": "4 GB",
                        "disk_quota": "1 GB",
                        "assumptions": "Peak.",
                    }
                },
                "PROD": {"repo1": {"instances": 4, "cpu": "unknown", "memory": "8 GB", "disk_quota": "unknown"}},
            },
        )
        run(root)

        assert suggestions(root, "runtime_profile") == {
            "runtime_profile.DEV.repo1": {
                "instances": 2,
                "cpu": "2 vCPU",
                "memory": "4 GB",
                "storage": "1 GB",
                "assumptions": "Sized from current_state.runtime_profile DEV.repo1. Peak.",
            },
            "runtime_profile.PROD.repo1": {
                "instances": 4,
                "memory": "8 GB",
                "storage": "1024M",
                "assumptions": "Sized from current_state.runtime_profile PROD.repo1. cpu is unknown there. "
                "storage is Cloud Foundry's default disk quota.",
            },
            "runtime_profile.QA.repo1": {},
        }
        assert (
            "current_state.runtime_profile.DEV.repo1" in inputs(root, "runtime_profile")["runtime_profile.DEV.repo1"]
        )

    @pytest.mark.parametrize(
        ("description", "cpu"),
        [
            param({"type": "app_service", "runtime": "Java 8 (sourceCompatibility = 1.8)"}, "500m", id="java"),
            param({"type": "web_frontend", "runtime": "JavaScript, built into static files"}, "250m", id="static"),
            param({"type": "app_service", "runtime": "JavaScript (Node 18)"}, None, id="neither"),
            param({"type": "app_service"}, None, id="no-runtime"),
            param({}, None, id="empty-description"),
        ],
    )
    def test_undeclared_cpu_and_disk_get_the_reference_defaults(self, tmp_path, description, cpu):
        """`unknown` or absent cpu and disk_quota take reference/default-sizing.yaml's figures, and say so."""
        root = tla_repo(tmp_path, **decided({"target_platform": "aca"}))
        rec = {"instances": 1, "cpu": "unknown", "memory": "1G"}
        with_current(
            root,
            repositories=repos(repo1={"description": description}, repo2={}),
            runtime_profile={"DEV": {"repo1": rec}, "PROD": {"repo1": rec | {"disk_quota": "unknown"}}},
        )
        run(root)

        expected = {"instances": 1, "memory": "1G", "storage": "1024M"} | ({"cpu": cpu} if cpu else {})
        for env in ("DEV", "PROD"):
            got = dict(suggestions(root, "runtime_profile")[f"runtime_profile.{env}.repo1"])
            notes = got.pop("assumptions")
            assert got == expected
            assert "storage is Cloud Foundry's default disk quota." in notes
            assert ("No CPU is declared, so cpu is a default guess" in notes) == bool(cpu)
            assert "storage is unknown there." not in notes
            assert ("cpu is unknown there." in notes) == (not cpu)

    @pytest.mark.parametrize(
        "text",
        [
            param(None, id="absent"),
            param("", id="empty-file"),
            param("5", id="file-scalar"),
            param("cpu:\ndisk:", id="null"),
            param("cpu: 5\ndisk: [1G]", id="non-mapping"),
            param("cpu: {java_service: 5}", id="not-a-string"),
            param("[", id="unreadable"),
        ],
    )
    def test_a_defaults_file_that_cannot_be_read_suggests_no_default(self, tmp_path, text):
        root = tla_repo(tmp_path, **decided({"target_platform": "aca"}))
        path = root / "reference" / "default-sizing.yaml"
        path.unlink(missing_ok=True) if text is None else path.write_text(text)
        java = {"description": {"type": "app_service", "runtime": "Java 8"}}
        with_current(
            root,
            repositories=repos(repo1=java, repo2={}),
            runtime_profile={"DEV": {"repo1": {"instances": 1, "cpu": "unknown", "memory": "1G"}}},
        )
        run(root)

        got = suggestions(root, "runtime_profile")["runtime_profile.DEV.repo1"]
        assert sorted(got) == ["assumptions", "instances", "memory"]

    def test_a_mapped_environment_current_state_does_not_record_gets_no_suggestion(self, tmp_path):
        """No sizing or manifest for the current environment: the items are raised with nothing suggested."""
        root = tla_repo(tmp_path, **decided(CKP))
        with_current(
            root, repositories=repos(repo1={}, repo2={}), deployment={"DEV": {}}, runtime_profile={"PROD": {}}
        )
        run(root)

        for did in ("deployment", "runtime_profile"):
            assert suggestions(root, did) == {f"{did}.{e}.repo1": {} for e in ("DEV", "PROD", "QA")}


class TestDeployment:
    def test_deployment_is_raised_only_for_ckp(self, tmp_path):
        """An aca platform raises no deployment items."""
        root = tla_repo(tmp_path, **decided({"target_platform": "aca"}))

        assert deployed(root, app()) == {}

    def test_each_process_is_a_workload_with_a_pending_image_and_port_8080(self, tmp_path):
        """No processes gives one web workload; non-web names get the type; commands split; `new` gets none."""
        root = tla_repo(tmp_path, **decided(CKP))
        single = {
            "name": "my-app",
            "process_type": "web",
            "image": "pending_decision",
            "ports": [8080],
            "probes": {
                "liveness": {"type": "tcp", "port": 8080},
                "readiness": {"type": "tcp", "port": 8080},
                "startup": {"type": "tcp", "port": 8080, "period_seconds": 10, "failure_threshold": 6},
            },
        }

        assert deployed(root, app()) == {
            "deployment.DEV.repo1": {"workloads": [single]},
            "deployment.PROD.repo1": {},
            "deployment.QA.repo1": {},
        }

        got = workloads(
            root,
            app(
                command="exec java -jar app.jar", processes=[{"type": "web"}, {"type": "worker", "command": "run.sh"}]
            ),
        )
        assert list(got) == ["my-app", "my-app-worker"]
        assert got["my-app"]["command"] == got["my-app-worker"]["command"] == ["/bin/sh", "-c"]
        assert got["my-app"]["args"] == ["exec java -jar app.jar"]
        assert got["my-app-worker"]["args"] == ["run.sh"]  # process attributes override app attributes
        assert got["my-app-worker"]["process_type"] == "worker"

    def test_probes_follow_the_health_check_mapping(self, tmp_path):
        """HTTP probes with their settings, a readiness override, timeout -> startup, `process` -> no probe."""
        root = tla_repo(tmp_path, **decided(CKP))
        check = {"type": "http", "http_endpoint": "/health", "invocation_timeout": 5, "interval": 15, "timeout": 120}

        got = workloads(
            root,
            app(
                health_check=check,
                readiness_health_check={"http_endpoint": "/ready", "interval": 20},
                processes=[{"type": "web"}, {"type": "worker", "health_check_type": "process"}],
            ),
        )

        assert got["my-app"]["probes"] == {
            "liveness": {"type": "http", "port": 8080, "path": "/health", "timeout_seconds": 5, "period_seconds": 15},
            "readiness": {"type": "http", "port": 8080, "path": "/ready", "period_seconds": 20},
            "startup": {
                "type": "http",
                "port": 8080,
                "path": "/health",
                "period_seconds": 10,
                "failure_threshold": 12,
            },
        }
        assert "probes" not in got["my-app-worker"]

    def test_a_runtime_behavior_probe_replaces_the_manifest_one(self, tmp_path):
        """A probe found in code replaces the manifest-derived one on the web workload, and its port joins ports."""
        root = tla_repo(tmp_path, **decided(CKP))
        behavior = {"liveness_probe": {"port": 9090, "path": "/live"}, "readiness_probe": "absent"}

        got = workloads(root, app(processes=[{"type": "web"}, {"type": "worker"}]), runtime_behavior=behavior)

        assert got["my-app"]["probes"]["liveness"] == {"type": "http", "port": 9090, "path": "/live"}
        assert got["my-app"]["probes"]["readiness"] == {"type": "tcp", "port": 8080}
        assert got["my-app"]["ports"] == [8080, 9090]
        assert got["my-app-worker"]["probes"]["liveness"] == {"type": "tcp", "port": 8080}

    def test_an_http_route_gives_the_web_workload_an_ingress_and_a_tcp_route_none(self, tmp_path):
        """host/path on the container port, web only; tcp and no-route give no ingress."""
        root = tla_repo(tmp_path, **decided(CKP))
        routes = [{"route": "my-app.example.com/api/v1"}, {"route": "other.example.com"}]

        got = workloads(root, app(routes=routes, processes=[{"type": "web"}, {"type": "worker"}]))

        assert got["my-app"]["ingress"] == {"host": "my-app.example.com", "path": "/api/v1", "service_port": 8080}
        assert "ingress" not in got["my-app-worker"]
        assert workloads(root, app(routes=[{"route": "other.example.com"}]))["my-app"]["ingress"] == {
            "host": "other.example.com",
            "service_port": 8080,
        }
        assert (
            "ingress"
            not in workloads(root, app(routes=[{"route": "tcp.example.com:1024", "protocol": "tcp"}]))["my-app"]
        )
        assert "ingress" not in workloads(root, app(routes=routes, no_route=True))["my-app"]

    def test_valid_label_values_stay_labels_and_invalid_ones_become_annotations(self, tmp_path):
        """Manifest metadata is copied; a label value Kubernetes rejects moves to annotations."""
        root = tla_repo(tmp_path, **decided(CKP))
        metadata = {"labels": {"tier": "backend", "team": "not a label!"}, "annotations": {"contact": "a@b"}}

        got = workloads(root, app(metadata=metadata))["my-app"]

        assert got["labels"] == {"tier": "backend"}
        assert got["annotations"] == {"contact": "a@b", "team": "not a label!"}

    def test_needs_decision_and_unsupported_attributes_leave_fields_absent(self, tmp_path):
        """Sidecars give no containers; docker, lifecycle, random routes, features and the rest add nothing."""
        root = tla_repo(tmp_path, **decided(CKP))

        got = workloads(
            root,
            app(
                sidecars=[{"name": "auth", "process_types": ["web"], "command": "./auth"}],
                docker={"image": "registry/app:1"},
                lifecycle="docker",
                random_route=True,
                features={"ssh": True},
                log_rate_limit_per_second="16K",
                buildpacks=["java_buildpack"],
            ),
        )

        assert sorted(got["my-app"]) == ["image", "name", "ports", "probes", "process_type"]


class TestMalformedInput:
    @pytest.mark.parametrize(
        "current",
        [
            param({"deployment": {"DEV": {"repo1": 5}}}, id="malformed-deployment-apps-scalar"),
            param({"deployment": {"DEV": {"repo1": [{"app_name": "x"}]}}}, id="invalid-app-missing-manifest"),
            param({"runtime_profile": {"DEV": {"repo1": {"cpu": "1"}}}}, id="invalid-sizing-missing-fields"),
            param({"runtime_profile": {"DEV": "big"}}, id="malformed-runtime-profile-scalar"),
        ],
    )
    def test_malformed_current_state_fails_cleanly_naming_the_file(self, tmp_path, current):
        """A deployment or runtime_profile record of the wrong shape is a failure naming current_state.yaml."""
        root = tla_repo(tmp_path, **decided(CKP))
        with_current(root, repositories=repos(repo1={}, repo2={}), **current)

        result, _ = target_state(root)

        assert result.exit_code != 0
        assert result.exception is None or isinstance(result.exception, SystemExit), result.output
        assert "current_state.yaml" in result.output
