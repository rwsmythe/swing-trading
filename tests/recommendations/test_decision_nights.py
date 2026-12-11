"""D102 T2.1 -- per-night labels from the single prefill call site.

Tests 2a (and the 2h keeper is `tests/integration/
test_include_baseline_inventory_guard.py`, unchanged and green). Seeded from
trade 29's LIVE shape (`build_sg_case`): SG rows on evals 192/193/194, all
`watch`, the latest complete run eval 194.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from swing.data.db import ensure_schema
from swing.recommendations.hypothesis_prefill import (
    WATCH_FIRE_WINDOW_ROWS,
    DecisionNight,
    list_decision_nights,
)
from tests.trades._cohort_provenance_fixtures import (
    SG_BASELINE_LABEL,
    SG_FIRE_LABEL,
    build_sg_case,
)

EQUITY = 7500.0
# D108: the offer is read for the ENTRY DATE. Trade 29 (SG) filled on session
# 2026-11-06, eval 194's session -- the last word for every SG case below.
SG_DATE = "2026-11-06"


def _sg(tmp_path: Path, **case) -> sqlite3.Connection:
    conn = ensure_schema(tmp_path / "swing.db", backup_dir=tmp_path / "bak")
    build_sg_case(conn, **case)
    conn.commit()
    return conn


def test_2a_three_nights_newest_first_with_dates_and_labels(tmp_path) -> None:
    conn = _sg(tmp_path)
    nights = list_decision_nights(
        conn, ticker="SG", entry_date=SG_DATE, starting_equity=EQUITY)
    assert [n.candidate_id for n in nights] == [15980, 15901, 15811]
    assert [n.action_session_date for n in nights] == [
        "2026-11-06", "2026-11-05", "2026-11-04"]
    assert [n.evaluation_run_id for n in nights] == [194, 193, 192]
    assert [n.bucket for n in nights] == ["watch"] * 3
    assert nights[0].label == SG_BASELINE_LABEL
    assert nights[1].label == SG_FIRE_LABEL
    # 15811 carries the batch-night shape (proximity_20ma AND tightness
    # failed), so the matcher's suggestion is the broad-watch baseline.
    assert nights[2].label == SG_BASELINE_LABEL
    assert all(isinstance(n, DecisionNight) for n in nights)
    conn.close()


def test_2a_the_default_night_is_the_last_word_row(tmp_path) -> None:
    """An operator who does not choose gets the last word's row and its
    label. D108: the latest-night lookup this test compared against is
    DELETED (`L-ENC-IC6`: its job collapses into the default night), so the
    comparison is now against the read's own ``default_night``."""
    conn = _sg(tmp_path)
    out: list = []
    nights = list_decision_nights(
        conn, ticker="SG", entry_date=SG_DATE, starting_equity=EQUITY,
        night_out=out)
    assert out[0].default_night.candidate_id == nights[0].candidate_id == 15980
    assert nights[0].label == SG_BASELINE_LABEL
    conn.close()


def test_2a_an_incomplete_run_offers_no_night(tmp_path) -> None:
    conn = _sg(tmp_path, pipeline_complete={193: False})
    nights = list_decision_nights(
        conn, ticker="SG", entry_date=SG_DATE, starting_equity=EQUITY)
    assert [n.candidate_id for n in nights] == [15980, 15811]
    conn.close()


def test_2a_the_offer_is_the_latest_nights_bucket_only(tmp_path) -> None:
    """F6 = A: an aplus row inside the window is not offered under a watch
    latest night (its origin would be pipeline_aplus)."""
    conn = _sg(tmp_path, buckets={15901: "aplus"})
    nights = list_decision_nights(
        conn, ticker="SG", entry_date=SG_DATE, starting_equity=EQUITY)
    assert [n.candidate_id for n in nights] == [15980, 15811]
    conn.close()


def test_2k_no_row_in_the_last_word_is_the_resting_arm(tmp_path) -> None:
    """F6 edge, MOVED BY DESIGN (D108, RD's absence change `L-RD-F1`): the
    last-word run (eval 195) holds no SG row. Before D108 the lister returned
    [] here; absence is now the RESTING arm, so the bounded watch fire in the
    window -- 15901 (eval 193), SG's last narrow-rule fire -- is offered
    (never the default) with its AS-OF label."""
    conn = _sg(tmp_path)
    conn.execute(
        "INSERT INTO evaluation_runs (id, run_ts, data_asof_date, "
        "action_session_date, tickers_evaluated, aplus_count, watch_count, "
        "skip_count, excluded_count, error_count) VALUES (195, "
        "'2026-11-06T17:30:00', '2026-11-06', '2026-11-09', 1, 0, 0, 0, 0, "
        "0)")
    conn.execute(
        "INSERT INTO pipeline_runs (id, started_ts, finished_ts, trigger, "
        "data_asof_date, action_session_date, state, lease_token, "
        "evaluation_run_id) VALUES (209, '2026-11-06T17:30:00', "
        "'2026-11-06T17:35:00', 'scheduled', '2026-11-06', '2026-11-09', "
        "'complete', 'lease-209', 195)")
    conn.commit()
    out: list = []
    nights = list_decision_nights(
        conn, ticker="SG", entry_date="2026-11-09", starting_equity=EQUITY,
        night_out=out)
    assert out[0].arm == "resting_fire"
    assert out[0].default_night is None
    assert [n.candidate_id for n in nights] == [15901]
    assert nights[0].label == SG_FIRE_LABEL
    conn.close()


def test_2a_the_window_is_the_ruled_n(tmp_path) -> None:
    assert WATCH_FIRE_WINDOW_ROWS == 5
    conn = _sg(tmp_path)
    # D108 (`L-ENC-IC12`): the dead `n=` override (0 callers) is removed;
    # the resolver owns the window.
    import pytest
    with pytest.raises(TypeError):
        list_decision_nights(conn, ticker="SG", entry_date=SG_DATE,
                             starting_equity=EQUITY, n=2)
    nights = list_decision_nights(
        conn, ticker="SG", entry_date=SG_DATE, starting_equity=EQUITY)
    assert [n.candidate_id for n in nights] == [15980, 15901, 15811]
    conn.close()


# ---------------------------------------------------------------------------
# D108 A3 -- the offer is read for the ENTRY DATE (plan roster 5.3, P1-P4).
#
# PRE-FIX (on `5bc1e693`): `list_decision_nights` read the latest complete run
# at typing time and took no entry date; P1 and P3 gave `[]` and P2 gave the
# D+1 night (measured on the pre-fix code, 2026-12-11).
# ---------------------------------------------------------------------------
from tests.trades._d108_worlds import (  # noqa: E402
    D,
    D_PLUS_1,
    MGNI,
    MGNI_FIRE_ID,
    add_row,
    add_run,
    build_w0,
    fresh_db,
)

MGNI_AS_OF_LABEL = (
    "Near-A+ defensible: extension test (watch); failed: proximity_20ma")


def test_d108_p1_the_d_night_is_offered_after_the_next_run(tmp_path) -> None:
    # PRE-FIX: [] (the latest run, 219, has MGNI as skip).
    conn = fresh_db(tmp_path)
    build_w0(conn)
    nights = list_decision_nights(
        conn, ticker=MGNI, entry_date=D, starting_equity=EQUITY)
    assert [n.candidate_id for n in nights] == [MGNI_FIRE_ID]
    assert nights[0].bucket == "watch"
    assert nights[0].evaluation_run_id == 218
    # the current-registry suggestion (D102), not the as-of derivation
    assert nights[0].label is not None
    assert nights[0].label.startswith("Near-A+ defensible: extension test")


def test_d108_p2_a_night_after_the_fill_is_never_offered(tmp_path) -> None:
    """The D106 mirror (packet D8: no in-window narrow fire at or before D):
    D skip, D+1 watch, entry dated D. PRE-FIX: [the D+1 night]."""
    conn = fresh_db(tmp_path)
    add_run(conn, 218, D)
    add_row(conn, 218, "skip")
    add_run(conn, 219, D_PLUS_1)
    add_row(conn, 219, "watch")
    conn.commit()
    assert list_decision_nights(
        conn, ticker=MGNI, entry_date=D, starting_equity=EQUITY) == []


def test_d108_p3_the_resting_arm_label_is_the_as_of_label_with_no_progress_read(
        tmp_path, monkeypatch) -> None:
    """W7 (entry D+1). The progress reader is patched to RAISE: the resting
    arm's label is `derive_cohort_keys_for_fire`'s and no cohort read runs
    (`L-RD-F3` (v) = (a)). PRE-FIX: [] and no raise."""
    import swing.web.view_models.dashboard as dash

    def _boom(*a, **k):
        raise AssertionError("the progress read must not run on this arm")

    monkeypatch.setattr(dash, "build_recommendation_progress", _boom)
    conn = fresh_db(tmp_path)
    build_w0(conn)
    nights = list_decision_nights(
        conn, ticker=MGNI, entry_date=D_PLUS_1, starting_equity=EQUITY)
    assert [n.candidate_id for n in nights] == [MGNI_FIRE_ID]
    assert nights[0].label == MGNI_AS_OF_LABEL
    assert nights[0].bucket == "watch"


def test_d108_p4_night_out_hands_back_the_night_read(tmp_path) -> None:
    conn = fresh_db(tmp_path)
    build_w0(conn)
    out: list = []
    nights = list_decision_nights(
        conn, ticker=MGNI, entry_date=D, starting_equity=EQUITY,
        night_out=out)
    assert len(out) == 1
    night = out[0]
    assert night.arm == "watch"
    assert [r.candidate_id for r in night.offered] == [
        n.candidate_id for n in nights]
