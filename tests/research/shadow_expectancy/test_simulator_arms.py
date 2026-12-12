"""Exit policies on `simulator.simulate` (shadow arms). ARM_A is the default and IS today's
behaviour; ARM_B / ARM_C are the ruled arms (L-RD-R0 1-8, L-RD-R1Q). Real rows from
real_arms_rows.py; boundary twins perturb ONE named value of a real row."""
from __future__ import annotations

import dataclasses
import math
from collections import defaultdict

import pytest

from research.harness.shadow_expectancy import constants as c
from research.harness.shadow_expectancy import io
from research.harness.shadow_expectancy.run import resolve_signal
from research.harness.shadow_expectancy.simulator import (
    ARM_A,
    ARM_B,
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
