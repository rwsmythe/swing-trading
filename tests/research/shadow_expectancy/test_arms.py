"""Arms orchestration (shadow arms): per-arm pricing on IDENTICAL entries, the per-arm funnel
(lock 4: a signal unpriceable on one arm is counted by reason THERE and priced on the others).
Real rows from real_arms_rows.py; a perturbed real row names its one changed field."""
from __future__ import annotations

import dataclasses
from collections import defaultdict

import pytest

from research.harness.shadow_expectancy import constants as c
from research.harness.shadow_expectancy import io
from research.harness.shadow_expectancy.arms import (
    ARMS,
    arm_funnels,
    price_signal,
    signal_outcomes_for_arm,
)
from research.harness.shadow_expectancy.exceptions import ShadowExpectancyError
from research.harness.shadow_expectancy.funnel import (
    DetectionLevel,
    SignalOutcome,
    build_funnel,
)
from research.harness.shadow_expectancy.run import resolve_signal
from research.harness.shadow_expectancy.simulator import SimParams
from swing.data.repos.hypothesis import list_hypotheses
from tests.research.shadow_expectancy import real_arms_rows
from tests.research.shadow_expectancy.testkit import (
    insert_candidate,
    insert_detection,
    insert_observation,
    insert_pipeline_run,
    make_db,
)

BW = "Broad-watch baseline"
TICK = 0.01


def _resolve_all(db_path):
    conn = io.open_ro(db_path)
    try:
        registry = list_hypotheses(conn, status_filter="active")
        groups = defaultdict(list)
        for d in io.list_pipeline_detections(conn, source="pipeline"):
            groups[(d.pipeline_run_id, d.ticker)].append(d)
        return {t: resolve_signal(conn, pipeline_run_id=r, ticker=t, dets=ds, registry=registry)
                for (r, t), ds in sorted(groups.items(), key=lambda kv: (kv[0][0] or -1, kv[0][1]))}
    finally:
        conn.close()


@pytest.fixture(scope="module")
def real(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("real")
    conn = make_db(tmp)
    real_arms_rows.seed(conn)
    conn.close()
    return _resolve_all(tmp / "t.db")


PARAMS = SimParams(
    initial_shares=c.INITIAL_SHARES, partial_session_n=c.PARTIAL_SESSION_N,
    partial_pct=c.PARTIAL_PCT, breakeven_r_trigger=c.BREAKEVEN_R_TRIGGER,
    maturity_fast_ma_r=c.MATURITY_FAST_MA_R, ma_fast_period=c.MA_FAST_PERIOD,
    ma_slow_period=c.MA_SLOW_PERIOD, horizon_sessions=c.HORIZON_SESSIONS,
    risk_floor_adr_ratio=c.RISK_FLOOR_ADR_RATIO)


def _with_stop(rs, stop):
    return dataclasses.replace(rs, candidate=dataclasses.replace(rs.candidate, initial_stop=stop))


def test_lock4_a_unpriceable_bc_priced(real):
    rs = real["ARMK"]   # ARMK run 111: A's entry-bar-low risk is under the ADR floor
    out = price_signal(rs, params=PARAMS)
    assert (out["A"].terminal, out["A"].reason, out["A"].sim) == ("excluded", "degenerate_risk",
                                                                   None)
    assert out["B"].terminal in ("closed", "open_at_horizon") and out["B"].sim is not None
    assert out["C"].terminal in ("closed", "open_at_horizon") and out["C"].sim is not None
    funnels = arm_funnels(DetectionLevel(1, 0, 1),
                          {arm: signal_outcomes_for_arm(rs, out[arm]) for arm in ARMS})
    assert funnels["A"]["per_hypothesis"][BW]["excluded"] == {"degenerate_risk": 1}
    for arm in ("B", "C"):
        card = funnels[arm]["per_hypothesis"][BW]
        assert card["excluded"] == {} and card["closed"] + card["open_at_horizon"] == 1


def test_lock4_no_candidate_stop(real):
    # PERTURBED real row: UNIT run 96 with candidate.initial_stop set to None (0 live rows).
    rs = _with_stop(real["UNIT"], None)
    out = price_signal(rs, params=PARAMS)
    for arm in ("B", "C"):
        assert (out[arm].terminal, out[arm].reason) == ("excluded", "no_candidate_stop")
    assert out["A"].terminal == "closed" and out["A"].sim.exit_reason == "initial_stop"


def test_lock4_stop_at_or_above_entry(real):
    # PERTURBED real row: UNIT run 96 with candidate.initial_stop set to the entry fill (0 live).
    rs = real["UNIT"]
    fill = max(rs.candidate.pivot, rs.entry_bar.open)
    out = price_signal(_with_stop(rs, fill), params=PARAMS)
    for arm in ("B", "C"):
        assert (out[arm].terminal, out[arm].reason) == ("excluded",
                                                        "candidate_stop_at_or_above_entry")
    # Twin: the stop one tick BELOW the fill passes this pre-classifier and reaches simulate.
    # rps = 0.01 is under the ADR risk floor, so with the production floor it is degenerate_risk
    # (NOT this reason); with the floor disabled the same twin is priced.
    twin = price_signal(_with_stop(rs, fill - TICK), params=PARAMS)
    for arm in ("B", "C"):
        assert (twin[arm].terminal, twin[arm].reason) == ("excluded", "degenerate_risk"), arm
    no_floor = dataclasses.replace(PARAMS, risk_floor_adr_ratio=0.0)
    twin = price_signal(_with_stop(rs, fill - TICK), params=no_floor)
    for arm in ("B", "C"):
        assert twin[arm].terminal in ("closed", "open_at_horizon"), arm


def test_build_funnel_default_rejects_arm_reasons():
    outcomes = [SignalOutcome(BW, "excluded", "no_candidate_stop")]
    with pytest.raises(ShadowExpectancyError):
        build_funnel(DetectionLevel(1, 0, 1), signal_outcomes=outcomes)


def test_build_funnel_accepts_arm_reasons_when_passed():
    outcomes = [SignalOutcome(BW, "excluded", "no_candidate_stop")]
    f = build_funnel(DetectionLevel(1, 0, 1), signal_outcomes=outcomes,
                     excluded_reasons=c.ATTRIBUTED_EXCLUDED_REASONS + c.ARM_EXCLUDED_REASONS)
    assert f["per_hypothesis"][BW]["excluded"] == {"no_candidate_stop": 1}


def test_shared_terminals_identical_across_arms(tmp_path):
    conn = make_db(tmp_path)
    risk = (("risk_feasibility", "risk", "pass"),)
    # no_candidate_join (unattributed): the run's eval run has no row for this ticker.
    ev = insert_candidate(conn, ticker="OTHER", bucket="aplus", pivot=10.0, initial_stop=9.0,
                          close=10.0, criteria=risk)
    pr = insert_pipeline_run(conn, ev)
    det = insert_detection(conn, ticker="NJ", pipeline_run_id=pr, pivot=10.0,
                           data_asof_date="2026-05-28", detection_date="2026-05-29")
    insert_observation(conn, det, "2026-06-01", o=10.0, h=10.4, l=9.6, c=10.2, status="pending")
    # never_triggered (attributed).
    ev = insert_candidate(conn, ticker="NT", bucket="aplus", pivot=10.0, initial_stop=9.0,
                          close=10.0, criteria=risk)
    pr = insert_pipeline_run(conn, ev)
    det = insert_detection(conn, ticker="NT", pipeline_run_id=pr, pivot=10.0,
                           data_asof_date="2026-05-28", detection_date="2026-05-29")
    insert_observation(conn, det, "2026-06-01", o=9.0, h=9.5, l=8.8, c=9.2, status="pending")
    # missing_observations (attributed, excluded before entry).
    ev = insert_candidate(conn, ticker="MO", bucket="aplus", pivot=10.0, initial_stop=9.0,
                          close=10.0, criteria=risk)
    pr = insert_pipeline_run(conn, ev)
    insert_detection(conn, ticker="MO", pipeline_run_id=pr, pivot=10.0,
                     data_asof_date="2026-05-28", detection_date="2026-05-29")
    conn.commit()
    conn.close()
    resolved = _resolve_all(tmp_path / "t.db")
    assert {rs.terminal for rs in resolved.values()} == {"unattributed", "never_triggered",
                                                          "excluded"}
    per_arm = {arm: [o for rs in resolved.values() for o in signal_outcomes_for_arm(rs, None)]
               for arm in ARMS}
    funnels = arm_funnels(DetectionLevel(3, 0, 3), per_arm)
    for arm in ARMS:
        assert funnels[arm]["unattributed"] == {"no_candidate_join": 1}
        card = funnels[arm]["per_hypothesis"]["A+ baseline"]
        assert card["never_triggered"] == 1
        assert card["excluded"] == {"missing_observations": 1}
    assert funnels["A"] == funnels["B"] == funnels["C"]
