"""Exit policies on `simulator.simulate` (shadow arms). ARM_A is the default and IS today's
behaviour; ARM_B / ARM_C are the ruled arms (L-RD-R0 1-8, L-RD-R1Q). Real rows from
real_arms_rows.py; boundary twins perturb ONE named value of a real row."""
from __future__ import annotations

import dataclasses
from collections import defaultdict

import pytest

from research.harness.shadow_expectancy import constants as c
from research.harness.shadow_expectancy import io
from research.harness.shadow_expectancy.run import resolve_signal
from research.harness.shadow_expectancy.simulator import (
    ARM_A,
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
