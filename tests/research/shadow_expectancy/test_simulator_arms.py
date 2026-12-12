"""Exit policies on `simulator.simulate` (shadow arms). ARM_A is the default and IS today's
behaviour; ARM_B / ARM_C are the ruled arms (L-RD-R0 1-8, L-RD-R1Q). Real rows from
real_arms_rows.py; boundary twins perturb ONE named value of a real row."""
from __future__ import annotations

import dataclasses
import inspect
import math
from collections import defaultdict

import pytest

from research.harness.shadow_expectancy import constants as c
from research.harness.shadow_expectancy import io
from research.harness.shadow_expectancy.constants import H2_TRAIL_LATCH_R, H2_TRAIL_MA_PERIOD
from research.harness.shadow_expectancy.run import resolve_signal
from research.harness.shadow_expectancy.simulator import (
    ARM_A,
    ARM_B,
    ARM_C,
    ARM_C_NO_ENTRY_BAR,
    ExitPolicy,
    SimParams,
    simulate,
)
from swing.data.repos.hypothesis import list_hypotheses
from tests.research.shadow_expectancy import real_arms_rows
from tests.research.shadow_expectancy.testkit import make_db

PARAMS = SimParams(
    initial_shares=c.INITIAL_SHARES, partial_session_n=c.PARTIAL_SESSION_N,
    partial_pct=c.PARTIAL_PCT, breakeven_r_trigger=c.BREAKEVEN_R_TRIGGER,
    maturity_fast_ma_r=c.MATURITY_FAST_MA_R, ma_fast_period=c.MA_FAST_PERIOD,
    ma_slow_period=c.MA_SLOW_PERIOD, horizon_sessions=c.HORIZON_SESSIONS,
    risk_floor_adr_ratio=c.RISK_FLOOR_ADR_RATIO)

# Arm A per real signal (plan section 4 prototype A column; GTLB/TLYS from the extractor's
# production run): (exit_reason, holding_sessions).
_PROTO_A = {
    "GTX": ("initial_stop", 5), "WULF": ("initial_stop", 1), "TNA": ("initial_stop", 3),
    "UNIT": ("initial_stop", 4), "DINO": ("initial_stop", 1), "TVTX": ("ma_close_below", 12),
    "LTH": ("ma_close_below", 25), "TLYS": ("initial_stop", 11), "ARMK": ("degenerate_risk", 0),
    "CXW": ("ma_close_below", 32), "GTLB": ("initial_stop", 7),
}


@pytest.fixture(scope="module")
def real(tmp_path_factory):
    """ticker -> ResolvedSignal for every real fixture signal (resolved by the production path)."""
    tmp = tmp_path_factory.mktemp("real")
    conn = make_db(tmp)
    real_arms_rows.seed(conn)
    conn.close()
    conn = io.open_ro(tmp / "t.db")
    registry = list_hypotheses(conn, status_filter="active")
    groups = defaultdict(list)
    for d in io.list_pipeline_detections(conn, source="pipeline"):
        groups[(d.pipeline_run_id, d.ticker)].append(d)
    out = {}
    for (run_id, ticker), dets in groups.items():
        out[ticker] = resolve_signal(conn, pipeline_run_id=run_id, ticker=ticker, dets=dets,
                                     registry=registry)
    conn.close()
    assert all(rs.terminal == "priceable" for rs in out.values())
    return out


def sim(rs, policy=None, *, entry_bar=None, forward_bars=None, candidate_stop="cand",
        params=PARAMS):
    kw = {} if policy is None else {"policy": policy}
    if candidate_stop == "cand":
        candidate_stop = rs.candidate.initial_stop
    if policy is not None and policy.stop_source == "candidate":
        kw["candidate_stop"] = candidate_stop
    return simulate(pivot=rs.candidate.pivot,
                    entry_bar=rs.entry_bar if entry_bar is None else entry_bar,
                    forward_bars=list(rs.forward_bars if forward_bars is None else forward_bars),
                    params=params, adr_pct=rs.candidate.adr_pct, **kw)


# ---------------------------------------------------------------- Task 3


def test_arm_a_policy_default_is_identity(real):
    assert set(real) == set(_PROTO_A)
    for ticker, rs in real.items():
        default = sim(rs)
        explicit = sim(rs, ARM_A)
        assert dataclasses.asdict(default) == dataclasses.asdict(explicit), ticker
        assert (default.exit_reason, default.holding_sessions) == _PROTO_A[ticker], ticker


_BAD_POLICIES = [
    ("name", dict(name="")),
    ("stop_source", dict(stop_source="pivot")),
    ("trail", dict(trail="ema")),
    ("entry_bar_stop", dict(entry_bar_stop=1)),
    ("partial", dict(partial=1)),
    ("entry_bar_counts", dict(entry_bar_counts=1)),
    ("trail_ma_period", dict(trail="h2", trail_ma_period=0)),
    ("h2_needs_period", dict(trail="h2", trail_ma_period=None)),
    ("staged_forbids_period", dict(trail="staged", trail_ma_period=21)),
]


@pytest.mark.parametrize("label,override", _BAD_POLICIES, ids=[b[0] for b in _BAD_POLICIES])
def test_exit_policy_rejects_unknown_values(label, override):
    fields = dict(name="X", stop_source="entry_bar_low", entry_bar_stop=False, partial=True,
                  trail="staged", trail_ma_period=None, entry_bar_counts=False)
    ExitPolicy(**fields)   # the un-overridden base is valid
    fields.update(override)
    with pytest.raises(ValueError):
        ExitPolicy(**fields)


def test_candidate_policy_without_stop_raises(real):
    pol = ExitPolicy("X", "candidate", False, True, "staged", None, False)
    with pytest.raises(ValueError):
        sim(real["UNIT"], pol, candidate_stop=None)


# ---------------------------------------------------------------- Task 4 (arm B, ruling 8)

TICK = 0.01


def _r(fill, rps, price):   # the engine's running-R expression, restated for the guards
    return (price - fill) / rps


def exact_threshold(fill, rps, k):
    """The smallest float price whose running R is >= k (the boundary member of a twin)."""
    x = fill + k * rps
    while _r(fill, rps, x) < k:
        x = math.nextafter(x, math.inf)
    while _r(fill, rps, math.nextafter(x, -math.inf)) >= k:
        x = math.nextafter(x, -math.inf)
    return x


def with_close(bar, close):
    """ONE named perturbation: the bar's close, with high/low widened only as OHLC validity needs."""
    return dataclasses.replace(bar, close=close, high=max(bar.high, close),
                               low=min(bar.low, close))


def replace_at(bars, i, bar):
    out = list(bars)
    out[i] = bar
    return out


def _fill(rs):
    return max(rs.candidate.pivot, rs.entry_bar.open)


def test_arm_b_r_denominator_is_candidate_stop(real):
    rs = real["UNIT"]   # UNIT run 96
    a, b = sim(rs, ARM_A), sim(rs, ARM_B)
    fill = _fill(rs)
    assert a.entry_fill == b.entry_fill == fill
    assert b.risk_per_share == fill - rs.candidate.initial_stop
    assert a.risk_per_share == fill - rs.entry_bar.low
    assert a.risk_per_share != b.risk_per_share
    assert b.initial_stop == rs.candidate.initial_stop and a.initial_stop == rs.entry_bar.low


def test_arm_b_breakeven_in_b_r(real):
    # GTX run 89: forward session 1's close set to exactly +1R in B's R. Forward session 2's REAL
    # low sits between the candidate stop and the fill, so a raised stop is hit there.
    rs = real["GTX"]
    fill = _fill(rs)
    rps_b = fill - rs.candidate.initial_stop
    x = exact_threshold(fill, rps_b, 1.0)
    assert _r(fill, rps_b, x) >= 1.0 and _r(fill, rps_b, x - TICK) < 1.0   # twin guards
    nxt = rs.forward_bars[1]
    assert rs.candidate.initial_stop < nxt.low <= fill
    at = sim(rs, ARM_B, forward_bars=replace_at(rs.forward_bars, 0, with_close(rs.forward_bars[0], x)))
    assert (at.exit_reason, at.holding_sessions) == ("breakeven_stop", 2)
    short = sim(rs, ARM_B,
                forward_bars=replace_at(rs.forward_bars, 0, with_close(rs.forward_bars[0], x - TICK)))
    assert (short.exit_reason, short.holding_sessions) != ("breakeven_stop", 2)
    assert short.holding_sessions > 2
    # the same close is far past +1R in A's (narrower) R: the two arms' thresholds differ.
    assert _r(fill, fill - rs.entry_bar.low, x - TICK) >= 1.0


def test_arm_b_ma_staging_in_b_r(real):
    # LTH run 104, forward session 31 (index 30): its close set to exactly +2R in B's R. The prior
    # 9 closes average ABOVE that price and the prior 19 BELOW it, so SMA10 exits and SMA20 does not.
    rs = real["LTH"]
    fill = _fill(rs)
    rps_b = fill - rs.candidate.initial_stop
    i = 30
    x = exact_threshold(fill, rps_b, 2.0)
    assert _r(fill, rps_b, x) >= 2.0 and _r(fill, rps_b, x - TICK) < 2.0
    closes = [b.close for b in rs.forward_bars[:i]]
    assert x < (sum(closes[-9:]) + x) / 10                          # below SMA10 at the bar
    assert x - TICK >= (sum(closes[-19:]) + x - TICK) / 20          # twin at/above SMA20
    base = sim(rs, ARM_B)
    assert base.holding_sessions > i + 2                             # no B exit before the bar
    at = sim(rs, ARM_B, forward_bars=replace_at(rs.forward_bars, i, with_close(rs.forward_bars[i], x)))
    assert (at.exit_reason, at.holding_sessions) == ("ma_close_below", i + 2)
    short = sim(rs, ARM_B,
                forward_bars=replace_at(rs.forward_bars, i, with_close(rs.forward_bars[i], x - TICK)))
    assert short.holding_sessions != i + 2


def test_arm_b_keeps_partial(real):
    rs = real["LTH"]   # LTH run 104: session-3 close 37.83 > fill 35.23
    fill = _fill(rs)
    assert rs.forward_bars[2].close > fill
    assert any(leg.action == "partial" for leg in sim(rs, ARM_B).legs)
    twin = replace_at(rs.forward_bars, 2, with_close(rs.forward_bars[2], fill))   # == fill
    assert not any(leg.action == "partial" for leg in sim(rs, ARM_B, forward_bars=twin).legs)


def test_ruling8_open_fill_stopout(real):
    rs = real["GTLB"]   # GTLB run 204: open 58.42 >= pivot 58.01, low 49.29 <= stop 49.69
    eb, stop = rs.entry_bar, rs.candidate.initial_stop
    assert eb.open >= rs.candidate.pivot and eb.low <= stop
    b = sim(rs, ARM_B)
    assert (b.exit_reason, b.holding_sessions) == ("initial_stop", 0)
    assert b.stopped_on_entry_bar and not b.entry_bar_stop_touched
    assert b.realized_r["realistic"] == pytest.approx(-1.0, abs=1e-9)
    assert b.realized_r["favorable_reprice"] == pytest.approx(-1.0, abs=1e-9)
    assert b.terminal_fill == {"realistic": stop, "favorable_reprice": stop}
    twin_eb = dataclasses.replace(eb, low=stop + TICK)
    assert twin_eb.low <= min(twin_eb.open, twin_eb.close)
    t = sim(rs, ARM_B, entry_bar=twin_eb)
    assert not t.stopped_on_entry_bar and not t.entry_bar_stop_touched
    assert t.holding_sessions > 0


def test_ruling8_flagged(real):
    rs = real["CXW"]    # CXW run 137: open 28.82 < pivot 32.69, low 28.53 <= stop 28.70
    eb, stop = rs.entry_bar, rs.candidate.initial_stop
    assert eb.open < rs.candidate.pivot and eb.low <= stop
    b = sim(rs, ARM_B)
    assert b.entry_bar_stop_touched and not b.stopped_on_entry_bar
    assert b.holding_sessions > 0
    t = sim(rs, ARM_B, entry_bar=dataclasses.replace(eb, low=stop + TICK))
    assert not t.entry_bar_stop_touched


def test_ruling8_equality_is_a_touch(real):
    rs = real["TLYS"]   # TLYS run 105: low 4.0 == stop 4.0, open < pivot
    eb, stop = rs.entry_bar, rs.candidate.initial_stop
    assert eb.low == stop and eb.open < rs.candidate.pivot
    assert sim(rs, ARM_B).entry_bar_stop_touched
    assert not sim(rs, ARM_B, candidate_stop=stop - TICK).entry_bar_stop_touched


def test_ruling8_never_applies_to_arm_a(real):
    rs = real["GTLB"]
    a = sim(rs, ARM_A)
    assert (a.exit_reason, a.holding_sessions) == _PROTO_A["GTLB"]
    assert not a.stopped_on_entry_bar and not a.entry_bar_stop_touched


# ---------------------------------------------------------------- Task 5 (arm C, the H2 rule)


def test_arm_c_no_partial(real):
    rs = real["LTH"]   # session-3 close 37.83 > fill 35.23: A and B take the partial, C does not
    assert any(leg.action == "partial" for leg in sim(rs, ARM_A).legs)
    assert any(leg.action == "partial" for leg in sim(rs, ARM_B).legs)
    assert not any(leg.action == "partial" for leg in sim(rs, ARM_C).legs)


def test_arm_c_no_ma_exit_below_2r(real):
    rs = real["TVTX"]  # TVTX run 100: A's SMA20 fires at holding 12; C's latch comes at 48
    a = sim(rs, ARM_A)
    assert (a.exit_reason, a.holding_sessions) == ("ma_close_below", 12)
    c_full = sim(rs, ARM_C)
    assert c_full.latched_2r_session == 48 and c_full.latched_2r_session > 12
    # truncated at A's exit session: C is still open there (the counterfactual fields).
    c_cut = sim(rs, ARM_C, forward_bars=rs.forward_bars[:12])
    assert c_cut.open_at_horizon and c_cut.exit_reason == "horizon_mtm"
    assert c_cut.latched_2r_session is None and c_cut.holding_sessions == 12


def test_arm_c_latch_on_high_exact(real):
    # LTH run 104: forward session 21 (index 20) is the real latch bar. Its HIGH set to exactly
    # +2R in C's R latches there; one tick short does not latch at that session.
    rs = real["LTH"]
    fill = _fill(rs)
    rps_c = fill - rs.candidate.initial_stop
    x = exact_threshold(fill, rps_c, H2_TRAIL_LATCH_R)
    assert _r(fill, rps_c, x) >= 2.0 and _r(fill, rps_c, x - TICK) < 2.0
    assert sim(rs, ARM_C).latched_2r_session == 21
    bar = rs.forward_bars[20]
    for high in (x, x - TICK):
        assert high >= max(bar.open, bar.close)   # one-value perturbation stays valid OHLC
    at = sim(rs, ARM_C, forward_bars=replace_at(rs.forward_bars, 20,
                                                 dataclasses.replace(bar, high=x)))
    assert at.latched_2r_session == 21 and at.ma_existed_at_latch is True
    short = sim(rs, ARM_C, forward_bars=replace_at(rs.forward_bars, 20,
                                                    dataclasses.replace(bar, high=x - TICK)))
    assert short.latched_2r_session != 21


def test_arm_c_latch_persists_after_pullback(real):
    # LTH: latched at 21, then exits on the SMA21 at a bar whose close is BELOW +2R. A per-close
    # (un-latched) +2R rule would have no trail on that bar, so the outcomes differ.
    rs = real["LTH"]
    c_res = sim(rs, ARM_C)
    assert (c_res.exit_reason, c_res.holding_sessions) == ("ma_close_below", 36)
    i = c_res.holding_sessions - 2          # the signal bar (next-open fill)
    fill = _fill(rs)
    rps_c = fill - rs.candidate.initial_stop
    bar = rs.forward_bars[i]
    closes = [b.close for b in rs.forward_bars[: i + 1]]
    sma21 = sum(closes[-21:]) / 21
    assert bar.close < sma21                                  # the latched trail fires
    assert _r(fill, rps_c, bar.close) < 2.0                   # ...below +2R on the close
    unlatched_trail_active = _r(fill, rps_c, bar.close) >= 2.0
    assert unlatched_trail_active is False                    # the control would not exit here


def test_arm_c_ma21_close_exactly_at_ma_does_not_exit(real):
    # LTH forward session 35 (index 34), C's real exit-signal bar. Its close is set to the float at
    # which the engine's own SMA21 expression equals the close EXACTLY (found by search; asserted).
    rs = real["LTH"]
    i = 34
    prev = [b.close for b in rs.forward_bars[i - 20:i]]
    x = sum(prev) / 20
    while sum(prev + [x]) / 21 != x:          # deterministic; the search ends on the first hit
        x = math.nextafter(x, math.inf)
    assert sum(prev + [x]) / 21 == x
    bar = rs.forward_bars[i]
    assert bar.low <= x - TICK and x <= bar.high              # no widening needed either way
    at = sim(rs, ARM_C, forward_bars=replace_at(rs.forward_bars, i, with_close(bar, x)))
    assert at.holding_sessions != i + 2                       # strict <: no exit at the MA
    below = sim(rs, ARM_C, forward_bars=replace_at(rs.forward_bars, i, with_close(bar, x - TICK)))
    assert (below.exit_reason, below.holding_sessions) == ("ma_close_below", i + 2)


def test_arm_c_ma21_not_before_21_closes(real):
    rs = real["DINO"]  # DINO run 97: latch at forward session 11, before 21 closes exist
    c_res = sim(rs, ARM_C)
    assert c_res.latched_2r_session == 11 and c_res.ma_existed_at_latch is False
    assert c_res.exit_reason == "ma_close_below" and c_res.holding_sessions >= 22
    # On the real row every post-latch close before session 21 sits ABOVE the mean of the closes
    # available so far, so a partial-window MA would not have fired either. ONE named perturbation
    # makes the clause bite: forward session 16's close (index 15) set below that running mean.
    i = 15
    prev = [b.close for b in rs.forward_bars[:i]]
    lowered = round(sum(prev) / len(prev) - 0.5, 2)
    assert lowered < (sum(prev) + lowered) / (i + 1)          # below the available-closes SMA
    bar = rs.forward_bars[i]
    assert dataclasses.replace(bar, low=min(bar.low, lowered)).low > fill_of(rs)   # no stop
    twin = sim(rs, ARM_C, forward_bars=replace_at(rs.forward_bars, i, with_close(bar, lowered)))
    assert twin.latched_2r_session == 11
    assert twin.holding_sessions >= 22                        # no MA exit before session 21


def fill_of(rs):
    return _fill(rs)


def test_arm_c_breakeven_on_close_in_c_r(real):
    # GTX run 89 (as Task 4 item 2, under ARM_C): forward session 1's close at exactly +1R in C's R.
    rs = real["GTX"]
    fill = _fill(rs)
    rps_c = fill - rs.candidate.initial_stop
    x = exact_threshold(fill, rps_c, 1.0)
    assert _r(fill, rps_c, x) >= 1.0 and _r(fill, rps_c, x - TICK) < 1.0
    assert rs.candidate.initial_stop < rs.forward_bars[1].low <= fill
    at = sim(rs, ARM_C, forward_bars=replace_at(rs.forward_bars, 0, with_close(rs.forward_bars[0], x)))
    assert (at.exit_reason, at.holding_sessions) == ("breakeven_stop", 2)
    short = sim(rs, ARM_C,
                forward_bars=replace_at(rs.forward_bars, 0, with_close(rs.forward_bars[0], x - TICK)))
    assert short.holding_sessions > 2


def test_arm_c_price_stop_is_candidate_until_close_1r(real):
    # RD 5 on a twin of LTH: forward session 1's HIGH latches +2R while its close stays below +1R,
    # and forward session 2's low is set between the candidate stop and the entry -> NOT stopped
    # (the MA is never a price stop; the stop is still the candidate's). Control twin: the same
    # bars with session 1's close also at exactly +1R -> stopped at entry (breakeven_stop).
    rs = real["LTH"]
    fill = _fill(rs)
    stop = rs.candidate.initial_stop
    rps_c = fill - stop
    x2 = exact_threshold(fill, rps_c, 2.0)
    x1 = exact_threshold(fill, rps_c, 1.0)
    b0, b1 = rs.forward_bars[0], rs.forward_bars[1]
    assert _r(fill, rps_c, b0.close) < 1.0
    mid = (stop + fill) / 2
    bars = replace_at(rs.forward_bars, 0, dataclasses.replace(b0, high=x2))
    bars = replace_at(bars, 1, dataclasses.replace(b1, low=mid))
    latched_only = sim(rs, ARM_C, forward_bars=bars)
    assert latched_only.latched_2r_session == 1
    assert (latched_only.exit_reason, latched_only.holding_sessions) != ("breakeven_stop", 2)
    assert latched_only.holding_sessions > 2
    ctrl = replace_at(bars, 0, dataclasses.replace(b0, high=x2, close=x1))
    control = sim(rs, ARM_C, forward_bars=ctrl)
    assert (control.exit_reason, control.holding_sessions) == ("breakeven_stop", 2)


# SYNTHETIC (L-RD-R1Q): rulings 1/2 decide 0 live rows, so the entry-bar clause is pinned on a
# LABELLED SYNTHETIC in the real row shape -- a watch candidate carrying UNIT run 96's real
# criteria rows, a pipeline run, a detection, and an observation chain with the live emitter's
# status columns. Dyadic prices: pivot 10.0, entry open 9.5 (fill = pivot = 10.0), candidate stop
# 8.0 (rps_C = 2.0), entry low 9.25 (above the stop: ruling 8 untouched).
SYNTHETIC_ENTRY_BAR_FORWARD = {
    "9a": ((10.6, 11.0, 10.2, 10.8), (10.8, 11.2, 10.5, 11.0), (11.0, 11.4, 10.7, 11.2)),
    "9b": ((10.0, 10.2, 9.0, 9.8), (9.8, 10.4, 9.6, 10.2), (10.2, 10.6, 10.0, 10.4)),
}
SYNTHETIC_ENTRY_BAR_ENTRY = {"9a": (14.0, 10.5), "9b": (12.5, 12.0)}   # (high, close)


def synthetic_entry_bar(tmp_path, kind, *, entry_high=None, entry_close=None):
    """SYNTHETIC: seed one labelled synthetic signal and resolve it by the production path."""
    from tests.research.shadow_expectancy.testkit import (
        insert_candidate,
        insert_detection,
        insert_observation,
        insert_pipeline_run,
    )
    unit = real_arms_rows.record("UNIT")
    h0, c0 = SYNTHETIC_ENTRY_BAR_ENTRY[kind]
    h = h0 if entry_high is None else entry_high
    cl = c0 if entry_close is None else entry_close
    tmp_path.mkdir(parents=True, exist_ok=True)
    conn = make_db(tmp_path)
    eval_id = insert_candidate(conn, ticker="SYNEB", bucket="watch", pivot=10.0,
                               initial_stop=8.0, close=9.6, criteria=unit["criteria"],
                               adr_pct=unit["adr_pct"])
    pr = insert_pipeline_run(conn, eval_id)
    det = insert_detection(conn, ticker="SYNEB", pipeline_run_id=pr, pivot=10.0,
                           data_asof_date="2026-06-08", detection_date="2026-06-09")
    insert_observation(conn, det, "2026-06-09", o=9.4, h=9.8, l=9.2, c=9.6, status="pending",
                       sessions_since=1)
    insert_observation(conn, det, "2026-06-10", o=9.5, h=h, l=9.25, c=cl,
                       status="triggered_open", event="entry_fired", sessions_since=2)
    for k, (o, hh, lo, cc) in enumerate(SYNTHETIC_ENTRY_BAR_FORWARD[kind]):
        insert_observation(conn, det, f"2026-06-1{1 + k}", o=o, h=hh, l=lo, c=cc,
                           status="triggered_open", sessions_since=3 + k)
    conn.close()
    conn = io.open_ro(tmp_path / "t.db")
    try:
        registry = list_hypotheses(conn, status_filter="active")
        dets = io.list_pipeline_detections(conn, source="pipeline")
        rs = resolve_signal(conn, pipeline_run_id=pr, ticker="SYNEB", dets=dets,
                            registry=registry)
    finally:
        conn.close()
    assert rs.terminal == "priceable" and rs.hyps == ("Broad-watch baseline",)
    assert _fill(rs) == 10.0 and rs.candidate.initial_stop == 8.0
    return rs


def test_arm_c_entry_bar_high_exactly_2r_latches(tmp_path):
    assert (14.0 - 10.0) / 2.0 == 2.0 and (13.99 - 10.0) / 2.0 < 2.0   # twin guards
    rs = synthetic_entry_bar(tmp_path / "at", "9a")
    on = sim(rs, ARM_C)
    assert on.latched_2r_session == 0 and on.entry_bar_latched_2r
    assert on.ma_existed_at_latch is False
    off = sim(rs, ARM_C_NO_ENTRY_BAR)
    assert off.latched_2r_session != 0 and not off.entry_bar_latched_2r
    twin = synthetic_entry_bar(tmp_path / "short", "9a", entry_high=13.99)
    for pol in (ARM_C, ARM_C_NO_ENTRY_BAR):
        t = sim(twin, pol)
        assert t.latched_2r_session != 0 and not t.entry_bar_latched_2r


def test_arm_c_entry_bar_close_exactly_1r_moves_stop(tmp_path):
    assert (12.0 - 10.0) / 2.0 == 1.0 and (11.99 - 10.0) / 2.0 < 1.0   # twin guards
    rs = synthetic_entry_bar(tmp_path / "at", "9b")
    assert 8.0 < rs.forward_bars[0].low <= 10.0
    on = sim(rs, ARM_C)
    assert on.entry_bar_reached_1r
    assert (on.exit_reason, on.holding_sessions) == ("breakeven_stop", 1)
    off = sim(rs, ARM_C_NO_ENTRY_BAR)
    assert not off.entry_bar_reached_1r and off.holding_sessions != 1
    twin = synthetic_entry_bar(tmp_path / "short", "9b", entry_close=11.99)
    t = sim(twin, ARM_C)
    assert not t.entry_bar_reached_1r and t.holding_sessions != 1


# Arms A and B on the 9a/9b exact-threshold members, captured at the END OF TASK 4 (906e49b6),
# before any Task-5 code existed (capture script and output: the shadow-arms evidence root,
# exec/capture_task5_item10.py / .out).
_TASK4_CAPTURE = {
    ('9a', 'A'): {'entry_fill': 10.0, 'initial_stop': 9.25, 'risk_per_share': 0.75, 'entry_bar_ambiguous': True, 'degenerate': False, 'exit_reason': 'horizon_mtm', 'open_at_horizon': True, 'realized_r': {'realistic': 1.599999999999999, 'favorable_reprice': 1.599999999999999}, 'legs': [{'action': 'partial', 'qty': 50.0, 'price': 11.2, 'session': '2026-06-13'}, {'action': 'mtm', 'qty': 50.0, 'price': 11.2, 'session': '2026-06-13'}], 'holding_sessions': 3, 'terminal_fill': None, 'censoring_scenarios': {'closed_only': {'realistic': 0.7999999999999995, 'favorable_reprice': 0.7999999999999995}, 'mtm_at_horizon': {'realistic': 1.599999999999999, 'favorable_reprice': 1.599999999999999}, 'forced_exit_at_horizon_open': {'realistic': 1.599999999999999, 'favorable_reprice': 1.599999999999999}, 'stop_level_adverse': {'realistic': 0.7999999999999995, 'favorable_reprice': 0.7999999999999995}}, 'forced_exit_collapsed_to_mtm': True, 'entry_bar_stop_touched': False, 'stopped_on_entry_bar': False, 'latched_2r_session': None, 'ma_existed_at_latch': None, 'entry_bar_reached_1r': False, 'entry_bar_latched_2r': False},
    ('9a', 'B'): {'entry_fill': 10.0, 'initial_stop': 8.0, 'risk_per_share': 2.0, 'entry_bar_ambiguous': True, 'degenerate': False, 'exit_reason': 'horizon_mtm', 'open_at_horizon': True, 'realized_r': {'realistic': 0.5999999999999996, 'favorable_reprice': 0.5999999999999996}, 'legs': [{'action': 'partial', 'qty': 50.0, 'price': 11.2, 'session': '2026-06-13'}, {'action': 'mtm', 'qty': 50.0, 'price': 11.2, 'session': '2026-06-13'}], 'holding_sessions': 3, 'terminal_fill': None, 'censoring_scenarios': {'closed_only': {'realistic': 0.2999999999999998, 'favorable_reprice': 0.2999999999999998}, 'mtm_at_horizon': {'realistic': 0.5999999999999996, 'favorable_reprice': 0.5999999999999996}, 'forced_exit_at_horizon_open': {'realistic': 0.5999999999999996, 'favorable_reprice': 0.5999999999999996}, 'stop_level_adverse': {'realistic': -0.20000000000000018, 'favorable_reprice': -0.20000000000000018}}, 'forced_exit_collapsed_to_mtm': True, 'entry_bar_stop_touched': False, 'stopped_on_entry_bar': False, 'latched_2r_session': None, 'ma_existed_at_latch': None, 'entry_bar_reached_1r': False, 'entry_bar_latched_2r': False},
    ('9b', 'A'): {'entry_fill': 10.0, 'initial_stop': 9.25, 'risk_per_share': 0.75, 'entry_bar_ambiguous': True, 'degenerate': False, 'exit_reason': 'initial_stop', 'open_at_horizon': False, 'realized_r': {'realistic': -1.0, 'favorable_reprice': -1.0}, 'legs': [{'action': 'exit', 'qty': 100.0, 'price': 9.25, 'session': '2026-06-11'}], 'holding_sessions': 1, 'terminal_fill': {'realistic': 9.25, 'favorable_reprice': 9.25}, 'censoring_scenarios': None, 'forced_exit_collapsed_to_mtm': False, 'entry_bar_stop_touched': False, 'stopped_on_entry_bar': False, 'latched_2r_session': None, 'ma_existed_at_latch': None, 'entry_bar_reached_1r': False, 'entry_bar_latched_2r': False},
    ('9b', 'B'): {'entry_fill': 10.0, 'initial_stop': 8.0, 'risk_per_share': 2.0, 'entry_bar_ambiguous': True, 'degenerate': False, 'exit_reason': 'horizon_mtm', 'open_at_horizon': True, 'realized_r': {'realistic': 0.20000000000000018, 'favorable_reprice': 0.20000000000000018}, 'legs': [{'action': 'partial', 'qty': 50.0, 'price': 10.4, 'session': '2026-06-13'}, {'action': 'mtm', 'qty': 50.0, 'price': 10.4, 'session': '2026-06-13'}], 'holding_sessions': 3, 'terminal_fill': None, 'censoring_scenarios': {'closed_only': {'realistic': 0.10000000000000009, 'favorable_reprice': 0.10000000000000009}, 'mtm_at_horizon': {'realistic': 0.20000000000000018, 'favorable_reprice': 0.20000000000000018}, 'forced_exit_at_horizon_open': {'realistic': 0.20000000000000018, 'favorable_reprice': 0.20000000000000018}, 'stop_level_adverse': {'realistic': -0.3999999999999999, 'favorable_reprice': -0.3999999999999999}}, 'forced_exit_collapsed_to_mtm': True, 'entry_bar_stop_touched': False, 'stopped_on_entry_bar': False, 'latched_2r_session': None, 'ma_existed_at_latch': None, 'entry_bar_reached_1r': False, 'entry_bar_latched_2r': False},
}


def test_arm_c_entry_bar_addition_never_reaches_arm_a_or_b(tmp_path):
    for kind in ("9a", "9b"):
        rs = synthetic_entry_bar(tmp_path / kind, kind)
        for pol in (ARM_A, ARM_B):
            got = dataclasses.asdict(sim(rs, pol))
            assert got == _TASK4_CAPTURE[(kind, pol.name)], (kind, pol.name)


def test_entry_bar_counts_set_only_on_arm_c():
    assert ARM_A.entry_bar_counts is False and ARM_B.entry_bar_counts is False
    assert ARM_C.entry_bar_counts is True and ARM_C_NO_ENTRY_BAR.entry_bar_counts is False
    assert inspect.signature(simulate).parameters["policy"].default is ARM_A
    assert ARM_C.trail == "h2" and ARM_C.trail_ma_period == H2_TRAIL_MA_PERIOD == 21
    assert ARM_C.partial is False and ARM_C.stop_source == "candidate"
