"""The shared per-signal resolver (CHARC 15): `run.resolve_signal` is run_harness's loop body up to
pricing, extracted byte-neutral, so run_harness and the arms orchestration share ONE path.
One test per terminal; real rows where a real row exists, testkit minimal shapes otherwise."""
from __future__ import annotations

from research.harness.shadow_expectancy import io
from research.harness.shadow_expectancy.run import resolve_signal
from swing.data.repos.hypothesis import list_hypotheses
from tests.research.shadow_expectancy import real_arms_rows
from tests.research.shadow_expectancy.testkit import (
    insert_candidate,
    insert_detection,
    insert_observation,
    insert_pipeline_run,
    make_db,
)

_RISK_PASS = (("risk_feasibility", "risk", "pass"),)


def _resolve(tmp_path, ticker):
    conn = io.open_ro(tmp_path / "t.db")
    try:
        registry = list_hypotheses(conn, status_filter="active")
        dets = [d for d in io.list_pipeline_detections(conn, source="pipeline")
                if d.ticker == ticker]
        assert dets
        return resolve_signal(conn, pipeline_run_id=dets[0].pipeline_run_id, ticker=ticker,
                              dets=dets, registry=registry)
    finally:
        conn.close()


def _seed(conn, ticker, *, bucket="aplus", pivot=10.0, criteria=_RISK_PASS, bars=(),
          bind_run=True):
    eval_id = insert_candidate(conn, ticker=ticker, bucket=bucket, pivot=pivot,
                               initial_stop=9.0, close=10.0, criteria=criteria)
    pr_id = insert_pipeline_run(conn, eval_id if bind_run else None)
    det_id = insert_detection(conn, ticker=ticker, pipeline_run_id=pr_id, pivot=10.0,
                              data_asof_date="2026-05-28", detection_date="2026-05-29")
    for (d, o, h, lo, c) in bars:
        insert_observation(conn, det_id, d, o=o, h=h, l=lo, c=c, status="pending")
    conn.commit()


def test_resolve_unattributed_no_candidate_join(tmp_path):
    conn = make_db(tmp_path)
    _seed(conn, "NJ", bars=[("2026-06-01", 10.0, 10.4, 9.6, 10.2)], bind_run=False)
    conn.close()
    rs = _resolve(tmp_path, "NJ")
    assert (rs.terminal, rs.reason) == ("unattributed", "no_candidate_join")
    assert rs.hyps == () and rs.n_dets == 1


def test_resolve_unattributed_matched_no_hypothesis(tmp_path):
    conn = make_db(tmp_path)
    _seed(conn, "NH", bucket="skip", criteria=(),
          bars=[("2026-06-01", 10.0, 10.4, 9.6, 10.2)])
    conn.close()
    rs = _resolve(tmp_path, "NH")
    assert (rs.terminal, rs.reason) == ("unattributed", "matched_no_hypothesis")


def test_resolve_excluded_missing_observations(tmp_path):
    conn = make_db(tmp_path)
    _seed(conn, "MO", bars=())
    conn.close()
    rs = _resolve(tmp_path, "MO")
    assert (rs.terminal, rs.reason) == ("excluded", "missing_observations")
    assert rs.hyps == ("A+ baseline",)
    assert rs.clamp_events == ()   # the clamp step is never reached


def test_resolve_excluded_invalid_ohlc(tmp_path):
    conn = make_db(tmp_path)
    # high 9.0 below the open 10.0 by 10% of close: far above the 1% clamp -> invalid_ohlc.
    _seed(conn, "IO", bars=[("2026-06-01", 10.0, 9.0, 8.5, 8.8)])
    conn.close()
    rs = _resolve(tmp_path, "IO")
    assert (rs.terminal, rs.reason) == ("excluded", "invalid_ohlc")


def test_resolve_excluded_no_candidate_pivot(tmp_path):
    conn = make_db(tmp_path)
    _seed(conn, "NP", pivot=None, bars=[("2026-06-01", 10.0, 10.4, 9.6, 10.2)])
    conn.close()
    rs = _resolve(tmp_path, "NP")
    assert (rs.terminal, rs.reason) == ("excluded", "no_candidate_pivot")


def test_resolve_never_triggered(tmp_path):
    conn = make_db(tmp_path)
    _seed(conn, "NT", bars=[("2026-06-01", 9.0, 9.5, 8.8, 9.2),
                            ("2026-06-02", 9.1, 9.6, 8.9, 9.3)])
    conn.close()
    rs = _resolve(tmp_path, "NT")
    assert (rs.terminal, rs.reason) == ("never_triggered", "never_triggered")
    assert rs.entry_bar is None and rs.forward_bars == ()


def test_resolve_insufficient_forward_depth(tmp_path):
    conn = make_db(tmp_path)
    _seed(conn, "FD", bars=[("2026-06-01", 9.0, 9.5, 8.8, 9.2),
                            ("2026-06-02", 10.0, 10.4, 9.6, 10.2)])
    conn.close()
    rs = _resolve(tmp_path, "FD")
    assert (rs.terminal, rs.reason) == ("excluded", "insufficient_forward_depth")


def test_resolve_priceable_real_row(tmp_path):
    # UNIT run 96 (real): entry = first bar with high >= pivot; the canonical chain's dates.
    conn = make_db(tmp_path)
    real_arms_rows.seed(conn)
    conn.close()
    rec = real_arms_rows.record("UNIT")
    rs = _resolve(tmp_path, "UNIT")
    assert (rs.terminal, rs.reason) == ("priceable", None)
    assert rs.hyps == ("Broad-watch baseline",)
    entry_idx = next(i for i, b in enumerate(rec["bars"]) if b[2] >= rec["pivot"])
    assert rs.entry_bar.session == rec["bars"][entry_idx][0]
    assert [b.session for b in rs.forward_bars] == [b[0] for b in rec["bars"][entry_idx + 1:]]
    assert rs.candidate.initial_stop == rec["initial_stop"]
    assert rs.detection_date == rec["detection_date"]
    assert rs.chain_last_status == rec["bars"][-1][7]
    assert rs.entry_bar_weak_close == (rs.entry_bar.close < rec["pivot"])
