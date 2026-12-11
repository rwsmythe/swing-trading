"""D108 A7 -- `swing trade entry` reads the entry date's night (plan 5.5
C1-C10, and the CLI halves of W13/W14), through the production command.

ONE night read per invocation (`list_decision_nights` when a label is needed,
else `resolve_entry_night`); the classification, its parity gate and the
sector are read off that night's FORM NIGHT. `--decision-candidate <id>`
(declared LAST) names a night, validated against the offer for
`--entry-date` on every arm; on the resting arm nothing is pre-filled and the
line names the fire and the option.

PRE-FIX (on `5bc1e693`): the CLI keyed the classification, the sector, the
label prefill and the origin on the latest complete run at typing time, and
had no `--decision-candidate`. Each test names its pre-fix value.
"""
from __future__ import annotations

import tomllib
from pathlib import Path

from click.testing import CliRunner

from swing.cli import main, trade_entry_cmd
from swing.data.db import connect
from tests.cli.test_cli_eval import _minimal_config
from tests.conftest import cli_entry_pre_trade_args
from tests.trades._cohort_provenance_fixtures import seed_sg_registry_as_live
from tests.trades._d108_worlds import (
    APLUS_H1,
    D,
    D_PLUS_1,
    MGNI,
    MGNI_FIRE_ID,
    MGNI_SKIP_ID,
    WATCH_NO_MATCH,
    add_row,
    add_run,
    build_w0,
)
from tests.web._d108_web import AS_OF_LABEL, add_classification

OFF = ("manual_off_pipeline", None, None)


def _setup(tmp_path: Path, world, name: str = "cli"):
    root = tmp_path / name
    project = root / "project"
    project.mkdir(parents=True)
    home = root / "home"
    home.mkdir(parents=True)
    cfg = _minimal_config(project, home)
    runner = CliRunner()
    runner.invoke(main, ["--config", str(cfg), "db-migrate"])
    conn = connect(_db(cfg))
    try:
        seed_sg_registry_as_live(conn)
        world(conn)
        conn.commit()
    finally:
        conn.close()
    return runner, cfg


def _db(cfg_path: Path) -> Path:
    return Path(tomllib.loads(cfg_path.read_text())["paths"]["db_path"])


def _enter(runner, cfg, entry_date: str, *extra: str):
    return runner.invoke(main, [
        "--config", str(cfg), "trade", "entry",
        "--ticker", MGNI, "--entry-date", entry_date,
        "--entry-price", "31.26", "--shares", "4",
        "--initial-stop", "24.49", "--rationale", "near-trigger-breakout",
        "--entry-intent", "hypothesis_test_by_design",
        *cli_entry_pre_trade_args(), *extra,
    ])


def _keys(cfg) -> list[tuple]:
    conn = connect(_db(cfg))
    try:
        return conn.execute(
            "SELECT trade_origin, candidate_id, hypothesis_label FROM trades "
            "WHERE ticker = ? ORDER BY id", (MGNI,)).fetchall()
    finally:
        conn.close()


def _watch(rows, cid):
    (origin, cand, label), = rows
    assert (origin, cand) == ("pipeline_watch_manual", cid)
    assert label is not None and label.startswith(
        "Near-A+ defensible: extension test")


# --- C1 ------------------------------------------------------------------
def test_c1_decision_candidate_is_declared_last():
    # PRE-FIX: no such option.
    assert trade_entry_cmd.params[-1].name == "decision_candidate_id"
    assert trade_entry_cmd.params[-2].name == "force"


# --- C2 ------------------------------------------------------------------
def test_c2_typed_after_the_next_run_records_the_d_night(tmp_path):
    # PRE-FIX: ('manual_off_pipeline', None, None), no prefill line.
    runner, cfg = _setup(tmp_path, build_w0)
    result = _enter(runner, cfg, D)
    assert result.exit_code == 0, result.output
    _watch(_keys(cfg), MGNI_FIRE_ID)
    assert "Pre-filled --hypothesis: Near-A+ defensible: extension test" in (
        result.output)
    assert f"(eval 218, session {D})" in result.output


# --- C3 ------------------------------------------------------------------
def test_c3_parity_typed_before_or_after_the_next_run(tmp_path):
    # PRE-FIX: before -> the watch keys; after -> NULL keys.
    r_before, cfg_before = _setup(
        tmp_path, lambda c: build_w0(c, with_d_plus_1=False), "before")
    r_after, cfg_after = _setup(tmp_path, build_w0, "after")
    assert _enter(r_before, cfg_before, D).exit_code == 0
    assert _enter(r_after, cfg_after, D).exit_code == 0
    assert _keys(cfg_before) == _keys(cfg_after)
    _watch(_keys(cfg_after), MGNI_FIRE_ID)


# --- C4 ------------------------------------------------------------------
def test_c4_the_d106_mirror_records_off(tmp_path):
    # PRE-FIX: candidate = the D+1 row, origin watch.
    def world(conn):
        add_run(conn, 218, D)
        add_row(conn, 218, "skip", cid=MGNI_SKIP_ID)
        add_run(conn, 219, D_PLUS_1)
        add_row(conn, 219, "watch")
    runner, cfg = _setup(tmp_path, world)
    result = _enter(runner, cfg, D)
    assert result.exit_code == 0, result.output
    assert _keys(cfg) == [OFF]
    assert "Pre-filled" not in result.output


# --- C5 ------------------------------------------------------------------
def test_c5_the_resting_arm_prefills_nothing_and_names_the_fire(tmp_path):
    # PRE-FIX: NULL keys, no fire line.
    runner, cfg = _setup(tmp_path, build_w0)
    result = _enter(runner, cfg, D_PLUS_1)
    assert result.exit_code == 0, result.output
    assert _keys(cfg) == [OFF]
    assert "Pre-filled --hypothesis" not in result.output
    assert (
        f"No --hypothesis pre-filled: the last word for {D_PLUS_1} (eval 219) "
        f"does not carry {MGNI} as aplus or watch. The fire {MGNI_FIRE_ID} "
        f"(eval 218, session {D}): {AS_OF_LABEL} is inside the window; pass "
        f"--decision-candidate {MGNI_FIRE_ID} to name it.") in result.output


# --- C6 ------------------------------------------------------------------
def test_c6_the_resting_arm_fire_named_is_recorded(tmp_path):
    # PRE-FIX: exit 2 (no such option).
    runner, cfg = _setup(tmp_path, build_w0)
    result = _enter(runner, cfg, D_PLUS_1,
                    "--decision-candidate", str(MGNI_FIRE_ID))
    assert result.exit_code == 0, result.output
    assert _keys(cfg) == [
        ("pipeline_watch_manual", MGNI_FIRE_ID, AS_OF_LABEL)]


# --- C7 ------------------------------------------------------------------
def test_c7_a_night_not_offered_is_refused_and_nothing_written(tmp_path):
    # PRE-FIX: exit 2 (no such option).
    runner, cfg = _setup(tmp_path, build_w0)
    result = _enter(runner, cfg, D_PLUS_1,
                    "--decision-candidate", str(MGNI_SKIP_ID))
    assert result.exit_code == 1, result.output
    assert (f"--decision-candidate {MGNI_SKIP_ID} is not offered for {MGNI} "
            f"on {D_PLUS_1}; offered: {MGNI_FIRE_ID}. Nothing was "
            "recorded.") in result.output
    assert _keys(cfg) == []


# --- C8 ------------------------------------------------------------------
def test_c8_an_older_watch_night_named_on_the_watch_arm(tmp_path):
    # PRE-FIX: exit 2 (no such option).
    holder = {}

    def world(conn):
        add_run(conn, 217, "2026-12-09")
        holder["older"] = add_row(conn, 217, "watch")
        build_w0(conn)
    runner, cfg = _setup(tmp_path, world)
    result = _enter(runner, cfg, D, "--decision-candidate",
                    str(holder["older"]))
    assert result.exit_code == 0, result.output
    _watch(_keys(cfg), holder["older"])
    assert "Pre-filled" not in result.output


# --- C9 ------------------------------------------------------------------
def test_c9_hypothesis_with_decision_candidate_is_a_usage_error(
        tmp_path, monkeypatch):
    """`L-ENC-IC1`: refused before any connection opens. PRE-FIX: exit 2
    (no such option)."""
    runner, cfg = _setup(tmp_path, build_w0)
    import swing.data.db as db_mod

    def _no_connection(*a, **k):
        raise AssertionError("a connection was opened")

    monkeypatch.setattr(db_mod, "connect", _no_connection)
    result = _enter(runner, cfg, D_PLUS_1, "--hypothesis", "my label",
                    "--decision-candidate", str(MGNI_FIRE_ID))
    assert result.exit_code == 2, result.output
    assert "--hypothesis" in result.output
    assert "--decision-candidate" in result.output
    monkeypatch.undo()
    assert _keys(cfg) == []


# --- C10 -----------------------------------------------------------------
def _classification_world(*, on_d: bool):
    def world(conn):
        add_run(conn, 218, D, pipeline_id=232)
        add_row(conn, 218, "watch")
        add_run(conn, 219, D_PLUS_1, pipeline_id=233)
        add_row(conn, 219, "watch")
        if on_d:
            add_classification(conn, 232, confidence=0.62)
        add_classification(conn, 233, confidence=0.91)
    return world


def test_c10_the_classification_is_the_entry_dates_night(tmp_path):
    # PRE-FIX: D+1's classification (run 233, confidence 0.91).
    runner, cfg = _setup(tmp_path, _classification_world(on_d=True))
    result = _enter(runner, cfg, D, "--chart-pattern-operator", "flag")
    assert result.exit_code == 0, result.output
    conn = connect(_db(cfg))
    try:
        row = conn.execute(
            "SELECT chart_pattern_classification_pipeline_run_id, "
            "chart_pattern_algo_confidence FROM trades").fetchone()
    finally:
        conn.close()
    assert tuple(row) == (232, 0.62)


def test_c10_the_parity_gate_names_the_entry_dates_night(tmp_path):
    # PRE-FIX: accepted (the latest run, 233, has a classification).
    runner, cfg = _setup(tmp_path, _classification_world(on_d=False))
    result = _enter(runner, cfg, D, "--chart-pattern-operator", "flag")
    assert result.exit_code == 1, result.output
    assert ("is out-of-scope for the pipeline run of the entry date's "
            "night") in result.output
    assert _keys(cfg) == []


# --- W13 / W14 (CLI halves) -----------------------------------------------
def test_w13_cli_r2_an_entry_dated_before_every_run_is_off(tmp_path):
    runner, cfg = _setup(tmp_path, build_w0)
    assert _enter(runner, cfg, "2026-12-05").exit_code == 0
    assert _keys(cfg) == [OFF]


def test_w13_cli_r3_a_weekend_entry_takes_fridays_night(tmp_path):
    # PRE-FIX: keyed by Monday's run (skip): off.
    holder = {}

    def world(conn):
        add_run(conn, 214, "2026-12-04", asof="2026-12-03")
        holder["fri"] = add_row(conn, 214, "watch")
        add_run(conn, 215, "2026-12-07", asof="2026-12-04")
        add_row(conn, 215, "skip")
    runner, cfg = _setup(tmp_path, world)
    assert _enter(runner, cfg, "2026-12-05").exit_code == 0
    _watch(_keys(cfg), holder["fri"])


def test_w13_cli_r4_aplus_after_watch_on_the_entry_date(tmp_path):
    # PRE-FIX: keyed by the latest run (D+1 watch).
    holder = {}

    def world(conn):
        add_run(conn, 217, "2026-12-09")
        add_row(conn, 217, "watch")
        add_run(conn, 218, D)
        holder["aplus"] = add_row(conn, 218, "aplus", criteria=APLUS_H1)
        add_run(conn, 219, D_PLUS_1)
        add_row(conn, 219, "watch")
    runner, cfg = _setup(tmp_path, world)
    result = _enter(runner, cfg, D)
    assert result.exit_code == 0, result.output
    (origin, cand, label), = _keys(cfg)
    assert (origin, cand) == ("pipeline_aplus", holder["aplus"])
    assert label is not None


def test_w14_cli_no_fire_in_the_window_records_off(tmp_path):
    def world(conn):
        add_run(conn, 218, D)
        add_row(conn, 218, "watch", criteria=WATCH_NO_MATCH)
        add_run(conn, 219, D_PLUS_1)
        add_row(conn, 219, "skip")
    runner, cfg = _setup(tmp_path, world)
    result = _enter(runner, cfg, D_PLUS_1)
    assert result.exit_code == 0, result.output
    assert _keys(cfg) == [OFF]
    assert "No --hypothesis pre-filled" not in result.output
