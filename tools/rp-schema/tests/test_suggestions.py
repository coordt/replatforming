"""Seam: `rp-schema target-state <tla>`, read through the suggestions it writes to each decision file (#219)."""

import json

import yaml

from .test_target_state_agent import CURRENT, PLATFORM, answered, target_state, tla_repo

MIGRATE = answered(
    **{
        "will_migrate.repo1": {"will_migrate": True, "mirror_repo_url": "create"},
        "will_migrate.repo2": {"will_migrate": False, "reason": "kept"},
    }
)
DECIDED = {"target_platform": answered(**{"target_platform.TST": PLATFORM}), "will_migrate": MIGRATE}


def suggestions(root, did):
    """The `suggestions` map of `decisions/<did>.json`."""
    return json.loads((root / "data" / "tst" / "decisions" / f"{did}.json").read_text())["suggestions"]


def with_current(root, **fields):
    """Overwrite current_state.yaml with CURRENT and these top-level fields."""
    (root / "data" / "tst" / "current_state.yaml").write_text(yaml.safe_dump(CURRENT | fields))


def run(root):
    """Run the target-state agent; it must succeed. Returns the target_state written."""
    result, ts = target_state(root)
    assert result.exit_code == 0, result.output
    return ts


def test_a_first_run_suggests_the_tla_wide_items_and_one_item_per_repository(tmp_path):
    """Items with no `when`: will_migrate per tla_info repository, target_platform and business_unit per TLA."""
    root = tla_repo(tmp_path)
    run(root)
    assert suggestions(root, "will_migrate") == {
        "will_migrate.repo1": {"mirror_repo_url": "create"},
        "will_migrate.repo2": {"mirror_repo_url": "create"},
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
