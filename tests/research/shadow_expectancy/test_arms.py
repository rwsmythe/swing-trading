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


# ---------------------------------------------------------------- Task 7b (run_arms + statistics)
# Hand arithmetic is computed in each test FROM THE FIXTURE LITERALS (the record's bar tuples),
# never through the code under test; the plan's 6-dp figures are check values (abs=1e-6).

import csv  # noqa: E402
import math  # noqa: E402

from research.harness.shadow_expectancy.arms import _mean_ci, run_arms  # noqa: E402
from research.harness.shadow_expectancy.run import run_harness  # noqa: E402
from tests.research.shadow_expectancy import real_arms_rows_both_open  # noqa: E402


@pytest.fixture(scope="module")
def fixture_db(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("arms_db")
    conn = make_db(tmp)
    real_arms_rows.seed(conn)
    conn.close()
    return tmp / "t.db"


@pytest.fixture(scope="module")
def arms_all(fixture_db, tmp_path_factory):
    return run_arms(db_path=fixture_db, output_dir=tmp_path_factory.mktemp("arms_out"))


@pytest.fixture(scope="module")
def arms_cgt(fixture_db, tmp_path_factory):
    return run_arms(db_path=fixture_db, output_dir=tmp_path_factory.mktemp("arms_cgt"),
                    only=("CXW", "GTX", "TNA"))


def _rows(art, arm=None, ticker=None):
    return [r for r in art.rows if (arm is None or r.arm == arm)
            and (ticker is None or r.results["ticker"] == ticker)]


def _bars(ticker, records=None):
    rec = (records or real_arms_rows).record(ticker)
    bars = rec["bars"]
    i = next(k for k, b in enumerate(bars) if b[2] >= rec["pivot"])
    return rec, bars[i], bars[i + 1:]


def _at(fwd, session):
    return next(k for k, b in enumerate(fwd) if b[0] == session)


def test_arm_a_rows_equal_results_csv_field_for_field(fixture_db, arms_all, tmp_path):
    results, *_ = run_harness(db_path=fixture_db, output_dir=tmp_path)
    with open(results, encoding="utf-8", newline="") as fh:
        nightly = list(csv.DictReader(fh))
    # string equality per field, as csv writes each value (str())
    projected = [{k: str(v) for k, v in r.results.items()} for r in _rows(arms_all, "A")]
    assert projected == nightly and len(nightly) == 10


def test_arm_a_per_session_equal_per_session_csv_field_for_field(fixture_db, arms_all, tmp_path):
    """Codex R1-4 (unit-1 note 7): arm A's per_session legs, in memory AND as written to
    arms_per_session.csv, projected onto PER_SESSION_HEADER, equal the nightly per_session.csv
    rows field for field, same order. The fixture has 13 legs, among them TVTX's partial and an
    exit whose favorable price differs from the realistic one."""
    from research.harness.shadow_expectancy.output import PER_SESSION_HEADER
    _r, per_session, *_ = run_harness(db_path=fixture_db, output_dir=tmp_path)
    with open(per_session, encoding="utf-8", newline="") as fh:
        nightly = list(csv.DictReader(fh))
    mem = [{k: r[k] for k in PER_SESSION_HEADER} for r in arms_all.per_session_rows
           if r["arm"] == "A"]
    with open(arms_all.paths["arms_per_session.csv"], encoding="utf-8", newline="") as fh:
        written = [{k: r[k] for k in PER_SESSION_HEADER} for r in csv.DictReader(fh)
                   if r["arm"] == "A"]
    assert mem == nightly and written == nightly and len(nightly) == 13
    assert any(r["action"] == "exit" and r["price"] != r["price_favorable"] for r in nightly)


def test_entries_identical_across_arms(arms_all):
    by_signal = defaultdict(list)
    for r in arms_all.rows:
        by_signal[(r.results["run_id"], r.results["ticker"])].append(r)
    assert len(by_signal) == 11
    for key, rows in by_signal.items():
        assert len({r.entry_fill for r in rows}) == 1, key
        assert len({r.entry_session for r in rows}) == 1, key
        assert len({r.results["entry_bar_weak_close"] for r in rows}) == 1, key
        assert {r.arm for r in rows} == ({"B", "C"} if key[1] == "ARMK" else {"A", "B", "C"})


def test_log_state_split(arms_all, tmp_path):
    for r in _rows(arms_all, ticker="TNA"):
        assert r.log_state == "LOG_TERMINATED"      # TNA's chain is `expired`
    # twin: the same record with its LAST bar's status `triggered_open` (the log still extending).
    rec = dict(real_arms_rows.record("TNA"))
    last = rec["bars"][-1]
    rec["bars"] = rec["bars"][:-1] + ((*last[:7], "triggered_open", None, last[9]),)
    conn = make_db(tmp_path)
    real_arms_rows.seed(conn, (rec,))
    conn.close()
    twin = run_arms(db_path=tmp_path / "t.db", output_dir=tmp_path / "out")
    assert {r.log_state for r in twin.rows} == {"LOG_EXTENDING"}


def _seed_two_chain_tna(tmp_path, sibling_last_status):
    """TNA run 90 (REAL bars) plus a LABELLED SYNTHETIC sibling detection in the same (run, ticker)
    group: the same bars, pattern_class cup_with_handle, and its LAST bar's status replaced by
    `sibling_last_status`. Neither live mixed group (RBRK, RNG; both run 204, a terminal `vcp`
    canonical beside a `triggered_open` cup_with_handle / double_bottom_w sibling of equal
    length; exec-r1/f1-groups.out) is in the fixture, so this is the L-RD-E1 synthetic in the real
    row shape. Equal length, so the canonical is the lower id: TNA's own `expired` chain."""
    rec = real_arms_rows.record("TNA")
    conn = make_db(tmp_path)
    ids = real_arms_rows.seed(conn, (rec,))
    sib = insert_detection(conn, ticker="TNA", pipeline_run_id=ids["TNA"],
                           pivot=rec["geometric_pivot"], data_asof_date=rec["data_asof_date"],
                           detection_date=rec["detection_date"], pattern_class="cup_with_handle")
    bars = rec["bars"]
    for k, (d, o, h, lo, cl, v, prov, status, event, since) in enumerate(bars):
        if k == len(bars) - 1:
            status, event = sibling_last_status, None
        insert_observation(conn, sib, d, o=o, h=h, l=lo, c=cl, status=status, event=event,
                           sessions_since=since, v=v, provider=prov)
    conn.close()
    return tmp_path / "t.db"


@pytest.mark.parametrize("sibling_last_status, want", [
    ("triggered_open", "LOG_EXTENDING"),    # canonical terminal + a live sibling
    ("expired", "LOG_TERMINATED"),          # both terminal (the twin)
])
def test_log_state_is_group_level_two_chain(tmp_path, sibling_last_status, want):
    """L-RD-E1 (R1-1): LOG_TERMINATED only when EVERY chain in the (run, ticker) group is
    terminal. The counterfactual is asserted: the canonical chain alone reads `expired` in both
    cases, so a canonical-only rule labels both TERMINATED."""
    db = _seed_two_chain_tna(tmp_path, sibling_last_status)
    rs = _resolve_all(db)["TNA"]
    assert rs.n_dets == 2 and rs.terminal == "priceable"
    assert rs.chain_last_status == "expired"                  # the canonical chain's own status
    assert rs.group_all_chains_terminal is (want == "LOG_TERMINATED")
    art = run_arms(db_path=db, output_dir=tmp_path / "out")
    assert {r.arm for r in art.rows} == {"A", "B", "C"}
    assert {r.log_state for r in art.rows} == {want}
    open_c = art.stats["open_split"]["C"][BW][">=60"]
    assert open_c == ({"LOG_EXTENDING": 1, "LOG_TERMINATED": 0} if want == "LOG_EXTENDING"
                      else {"LOG_EXTENDING": 0, "LOG_TERMINATED": 1})


def test_paired_intersection_drops_by_reason(arms_all):
    ba = {(p["ticker"]) for p in arms_all.paired_rows if p["pair"] == "B-A"}
    cb = {(p["ticker"]) for p in arms_all.paired_rows if p["pair"] == "C-B"}
    assert "ARMK" not in ba and "ARMK" in cb and len(ba) == 10 and len(cb) == 11
    drops = arms_all.stats["paired"]["B-A"][BW]["all"]["drops"]
    assert drops == {"A:degenerate_risk": 1}
    assert arms_all.stats["paired"]["C-B"][BW]["all"]["drops"] == {}


def test_paired_mtm_one_side_closed(arms_all):
    # TNA run 90 (L-RD-Q1 item 1): B closed ma_close_below holding 21; C open through 76 bars.
    rec, _eb, fwd = _bars("TNA")
    fill, stop = rec["pivot"], rec["initial_stop"]
    rps = fill - stop
    assert len(fwd) == 76 and fwd[-1][0] == "2026-10-09"
    sig = _at(fwd, "2026-07-15")
    b_r = (fwd[sig + 1][1] - fill) / rps                    # next open after the SMA20 signal
    c_mark = (fwd[-1][4] - fill) / rps                      # C at the last close
    (row,) = [p for p in arms_all.paired_rows if p["pair"] == "C-B" and p["ticker"] == "TNA"]
    assert (row["left_terminal"], row["right_terminal"]) == ("open_at_horizon", "closed")
    (b,) = _rows(arms_all, "B", "TNA")
    assert (b.exit_reason, b.holding_sessions) == ("ma_close_below", 21)
    assert row["left_mtm_r"] == pytest.approx(c_mark, abs=1e-12)
    assert row["right_mtm_r"] == pytest.approx(b_r, abs=1e-12)
    assert row["diff_mtm_r"] == pytest.approx(c_mark - b_r, abs=1e-12)
    assert c_mark - b_r == pytest.approx(-0.856155, abs=1e-6)
    assert row["both_closed"] is False and row["diff_closed_only_r"] is None


def test_paired_mtm_both_open(tmp_path):
    """SSL run 100 (L-RD-Q1b), its OWN fixture module. On the live log no both-open pair has 60 or
    more forward bars (467 both-open rows, maximum depth 35: arm B's SMA20 trail runs from forward
    session 20), so every decision-grade >= 60 paired C-B row is one-side-closed -- the case
    test_paired_mtm_one_side_closed pins."""
    conn = make_db(tmp_path)
    real_arms_rows_both_open.seed(conn)
    conn.close()
    art = run_arms(db_path=tmp_path / "t.db", output_dir=tmp_path / "out")
    (b,) = _rows(art, "B", "SSL")
    (c,) = _rows(art, "C", "SSL")
    # the production re-check of the prototype (section 4): B and C BOTH open, 20 forward bars.
    assert b.terminal == c.terminal == "open_at_horizon", "STOP: SSL re-check failed"
    assert b.forward_sessions == c.forward_sessions == 20
    rec, eb, fwd = _bars("SSL", real_arms_rows_both_open)
    last = fwd[-1]
    assert last[0] == "2026-10-16"
    for r in (b, c):
        mark = r.sim.legs[-1]
        assert (mark.action, mark.session, mark.price) == ("mtm", "2026-10-16", last[4])
    assert [leg.action for leg in b.sim.legs] == ["partial", "mtm"]       # B: the session-3 partial
    assert [leg.action for leg in c.sim.legs] == ["mtm"]                  # C: none
    fill, stop = max(rec["pivot"], eb[1]), rec["initial_stop"]     # entry fill = max(pivot, open)
    rps = fill - stop
    close3 = fwd[2][4]
    assert close3 > fill
    expected = 0.5 * (last[4] - close3) / rps
    (row,) = [p for p in art.paired_rows if p["pair"] == "C-B"]
    assert row["diff_mtm_r"] == pytest.approx(expected, abs=1e-12)
    assert expected != 0.0


def test_pre_ma_latch_count_and_mix(arms_all):
    (dino,) = _rows(arms_all, "C", "DINO")
    (lth,) = _rows(arms_all, "C", "LTH")
    assert (dino.latched_2r_session, dino.ma_existed_at_latch) == (11, False)
    assert (lth.latched_2r_session, lth.ma_existed_at_latch) == (21, True)
    pre = [r for r in _rows(arms_all, "C") if r.ma_existed_at_latch is False]
    assert pre == [dino]
    counts = arms_all.stats["counts"]["pre_ma_latch"]
    assert counts == {"n": 1, "exit_mix": {"ma_close_below": 1}}


def test_entry_bar_decided_count_zero_on_real_rows_and_one_on_synthetic(arms_all, tmp_path):
    from tests.research.shadow_expectancy.test_simulator_arms import synthetic_entry_bar
    assert arms_all.stats["counts"]["entry_bar"] == {
        "entry_bar_reached_1r": 0, "entry_bar_latched_2r": 0, "entry_bar_decided": 0}
    synthetic_entry_bar(tmp_path / "syn", "9b")        # SYNTHETIC: entry close exactly +1R
    art = run_arms(db_path=tmp_path / "syn" / "t.db", output_dir=tmp_path / "out")
    assert art.stats["counts"]["entry_bar"] == {
        "entry_bar_reached_1r": 1, "entry_bar_latched_2r": 0, "entry_bar_decided": 1}


def test_ci_and_suppression():
    one = _mean_ci([0.5])
    assert one["n"] == 1 and one["mean"] == 0.5 and one["ci_low"] is None and one["sd"] is None
    assert one["suppressed"] is True                        # n below SAMPLE_FLOOR_MEAN (5)
    three = _mean_ci([1.0, 2.0, 4.0])
    mean = 7.0 / 3.0
    sd = math.sqrt(((1 - mean) ** 2 + (2 - mean) ** 2 + (4 - mean) ** 2) / 2)
    half = 1.96 * sd / math.sqrt(3)
    assert three["mean"] == pytest.approx(mean, abs=1e-12)
    assert three["ci_low"] == pytest.approx(mean - half, abs=1e-12)
    assert three["ci_high"] == pytest.approx(mean + half, abs=1e-12)
    assert three["suppressed"] is True
    assert _mean_ci([1.0] * 5)["suppressed"] is False
    assert _mean_ci([])["mean"] is None


def _cgt_hand():
    """The ruling-8 population's per-arm realized R from the fixture literals (plan Task 7b)."""
    out = {}
    rec, eb, fwd = _bars("CXW")
    fill, stop = rec["pivot"], rec["initial_stop"]
    assert eb[1] < fill and eb[3] <= stop                    # open < pivot, low <= stop: FLAGGED
    rps_a, rps_b = fill - eb[3], fill - stop
    sig = _at(fwd, "2026-09-21")
    assert sig == 30 and fwd[2][4] > fill
    pnl = 50 * (fwd[2][4] - fill) + 50 * (fwd[sig + 1][1] - fill)
    cstop = _at(fwd, "2026-10-22")
    assert fwd[cstop][3] <= stop < fwd[cstop][1]
    out["CXW"] = {"A": pnl / (100 * rps_a), "B": pnl / (100 * rps_b),
                  "C": (stop - fill) / rps_b}
    for t in ("GTX", "TNA"):
        rec, eb, fwd = _bars(t)
        fill, stop = max(rec["pivot"], eb[1]), rec["initial_stop"]
        assert eb[3] > stop and fwd[2][4] < fill              # unflagged; no session-3 partial
        rps_b = fill - stop
        sig = _at(fwd, "2026-07-15")
        out[t] = {"A": -1.0, "B": (fwd[sig + 1][1] - fill) / rps_b}
    rec, _eb, fwd = _bars("GTX")
    out["GTX"]["C"] = -1.0
    rec, eb, fwd = _bars("TNA")
    fill = max(rec["pivot"], eb[1])
    out["TNA"]["C"] = (fwd[-1][4] - fill) / (fill - rec["initial_stop"])
    return out


def test_ruling8_sensitivity_both_primaries_per_arm(arms_cgt):
    """Arm C's sensitivity equals its unadjusted value: CXW's C row already ends at -1.0R."""
    h = _cgt_hand()
    assert h["CXW"]["A"] == pytest.approx(0.141091, abs=1e-6)
    assert h["CXW"]["B"] == pytest.approx(0.147105, abs=1e-6)
    assert h["CXW"]["C"] == pytest.approx(-1.0, abs=1e-9)
    assert h["GTX"]["B"] == pytest.approx(-0.409814, abs=1e-6)
    assert h["TNA"]["B"] == pytest.approx(0.004841, abs=1e-6)
    assert h["TNA"]["C"] == pytest.approx(-0.851314, abs=1e-6)
    t = ("CXW", "GTX", "TNA")
    expect = {
        "A": {"closed_only": (3, sum(h[x]["A"] for x in t) / 3, sum(h[x]["A"] for x in t) / 3),
              "mtm_at_horizon": (3, sum(h[x]["A"] for x in t) / 3,
                                 sum(h[x]["A"] for x in t) / 3)},
        "B": {"closed_only": (3, sum(h[x]["B"] for x in t) / 3,
                              (-1 + h["GTX"]["B"] + h["TNA"]["B"]) / 3),
              "mtm_at_horizon": (3, sum(h[x]["B"] for x in t) / 3,
                                 (-1 + h["GTX"]["B"] + h["TNA"]["B"]) / 3)},
        "C": {"closed_only": (2, (h["CXW"]["C"] + h["GTX"]["C"]) / 2,
                              (-1 + h["GTX"]["C"]) / 2),
              "mtm_at_horizon": (3, sum(h[x]["C"] for x in t) / 3,
                                 (-1 + h["GTX"]["C"] + h["TNA"]["C"]) / 3)},
    }
    check = {"A": (-0.619636, -0.619636), "B": (-0.085956, -0.468324)}
    for arm, scen in expect.items():
        for name, (n, mean, sens) in scen.items():
            for depth in ("all", ">=30", ">=60"):     # forward bars 70, 76, 76
                got = arms_cgt.stats["primaries"][arm][BW][name][depth]
                assert got["n"] == n, (arm, name, depth)
                assert got["mean"] == pytest.approx(mean, abs=1e-12), (arm, name, depth)
                assert got["ruling8_minus1r_mean"] == pytest.approx(sens, abs=1e-12)
            if arm in check:
                assert (mean, sens) == pytest.approx(check[arm], abs=1e-6)
    assert expect["C"]["closed_only"][1:] == pytest.approx((-1.0, -1.0), abs=1e-6)
    assert expect["C"]["mtm_at_horizon"][1:] == pytest.approx((-0.950438, -0.950438), abs=1e-6)


def test_ruling8_sensitivity_paired_mtm(arms_cgt):
    h = _cgt_hand()
    t = ("CXW", "GTX", "TNA")
    ba = [h[x]["B"] - h[x]["A"] for x in t]
    ba_sens = [(-1 - h["CXW"]["A"])] + ba[1:]            # B flagged on CXW; A never carries it
    cb = [h[x]["C"] - h[x]["B"] for x in t]
    cb_sens = [-1 - (-1)] + cb[1:]                        # both sides flagged on CXW -> 0
    for pair, vals, sens, check in (("B-A", ba, ba_sens, (0.533680, 0.151312)),
                                    ("C-B", cb, cb_sens, (-0.864482, -0.482113))):
        got = arms_cgt.stats["paired"][pair][BW]["all"]
        assert got["n"] == 3
        assert got["mean_diff_mtm_r"] == pytest.approx(sum(vals) / 3, abs=1e-12)
        assert got["ruling8_minus1r_mean"] == pytest.approx(sum(sens) / 3, abs=1e-12)
        assert (sum(vals) / 3, sum(sens) / 3) == pytest.approx(check, abs=1e-6)
