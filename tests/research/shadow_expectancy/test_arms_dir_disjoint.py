"""CHARC 13: an arms directory is invisible to the readers of shadow-expectancy-* artifacts.

Pinned against the REAL functions on a tmp root (not against today's glob strings): the monitor's
newest-artifact resolution and manifest read (swing.monitoring.research_health), and the runner's
keep-last-N prune (swing.pipeline.runner). The arms dir's name is taken from the path run_arms
returns, never from a literal."""
from __future__ import annotations

import shutil

import pytest

from research.harness.shadow_expectancy.arms import run_arms
from research.harness.shadow_expectancy.run import run_harness
from tests.research.shadow_expectancy import real_arms_rows
from tests.research.shadow_expectancy.testkit import make_db

EXPECTANCY_NAME = "shadow-expectancy-20261201T000000Z"


@pytest.fixture(scope="module")
def fixture_db(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("disjoint_db")
    conn = make_db(tmp)
    real_arms_rows.seed(conn)
    conn.close()
    return tmp / "t.db"


@pytest.fixture(scope="module")
def valid_manifest(fixture_db, tmp_path_factory):
    """A real nightly manifest.json (the harness's own output), so the monitor's shape gate sees
    a production-shape manifest."""
    paths = run_harness(db_path=fixture_db, output_dir=tmp_path_factory.mktemp("nightly"))
    return paths[3].read_bytes()


def _arms_dir(fixture_db, root):
    art = run_arms(db_path=fixture_db, output_dir=root)
    d = art.paths["dir"]
    assert d.parent == root and d.is_dir()
    return d


def test_arms_dir_beside_expectancy_dir_is_not_newest(fixture_db, valid_manifest, tmp_path):
    from swing.monitoring.research_health import _newest_artifact_dir, _read_newest_manifest
    root = tmp_path / "root"
    exp = root / EXPECTANCY_NAME
    exp.mkdir(parents=True)
    (exp / "manifest.json").write_bytes(valid_manifest)
    arms = _arms_dir(fixture_db, root)
    assert arms.exists()
    assert _newest_artifact_dir(root) == exp
    status, parsed = _read_newest_manifest(root)
    assert status == "ok" and parsed is not None
    assert parsed["funnel"]["detection_level"]["unique_signals"] == 11


def test_arms_dir_alone_is_not_an_artifact(fixture_db, tmp_path):
    from swing.monitoring.research_health import _newest_artifact_dir, _read_newest_manifest
    root = tmp_path / "root"
    root.mkdir()
    arms = _arms_dir(fixture_db, root)
    assert _newest_artifact_dir(root) is None
    assert _read_newest_manifest(root) == ("absent", None)
    # counterfactual: the same root with a nightly dir IS resolved (the function is live here)
    (root / EXPECTANCY_NAME).mkdir()
    assert _newest_artifact_dir(root) == root / EXPECTANCY_NAME
    assert arms.exists()


def test_runner_prune_leaves_arms_dir(fixture_db, tmp_path):
    from swing.pipeline.runner import _prune_shadow_expectancy_artifacts
    root = tmp_path / "root"
    exp = root / EXPECTANCY_NAME
    exp.mkdir(parents=True)
    arms = _arms_dir(fixture_db, root)
    _prune_shadow_expectancy_artifacts(root, keep=0)
    assert arms.is_dir() and sorted(p.name for p in arms.iterdir())
    assert not exp.exists()        # counterfactual: the prune ran and removed the nightly dir
    shutil.rmtree(arms)
