"""Shadow arms (arc 1): the same shadow entries priced under three exit regimes.

Arm A is the nightly engine's own path (simulate's default policy); B and C are the ruled arms
(L-RD-R0). Signal resolution is run.resolve_signal, the ONE path shared with run_harness (CHARC
15); this module only prices and aggregates. Read-only, on demand, never nightly.
"""
from __future__ import annotations

from dataclasses import dataclass

from research.harness.shadow_expectancy import constants as c
from research.harness.shadow_expectancy.funnel import SignalOutcome, build_funnel
from research.harness.shadow_expectancy.simulator import (
    ARM_A,
    ARM_B,
    ARM_C,
    SimResult,
    _entry_fill,
    simulate,
)

ARMS = ("A", "B", "C")
POLICIES = {"A": ARM_A, "B": ARM_B, "C": ARM_C}
ARMS_EXCLUDED_REASONS = c.ATTRIBUTED_EXCLUDED_REASONS + c.ARM_EXCLUDED_REASONS


@dataclass(frozen=True)
class ArmOutcome:
    terminal: str            # 'closed' | 'open_at_horizon' | 'excluded'
    reason: str | None       # the per-arm exclusion reason; None when priced
    sim: SimResult | None    # None when excluded


def price_policy(rs, policy, *, params) -> ArmOutcome:
    """One priceable signal on one exit policy (lock 4: classified ON THIS ARM)."""
    if rs.terminal != "priceable":
        raise ValueError(f"price_policy needs a priceable signal; got {rs.terminal!r}")
    cand = rs.candidate
    kw = {}
    if policy.stop_source == "candidate":
        stop = cand.initial_stop
        if stop is None:
            return ArmOutcome("excluded", "no_candidate_stop", None)
        if stop >= _entry_fill(cand.pivot, rs.entry_bar):
            return ArmOutcome("excluded", "candidate_stop_at_or_above_entry", None)
        kw["candidate_stop"] = stop
    sim = simulate(pivot=cand.pivot, entry_bar=rs.entry_bar, forward_bars=list(rs.forward_bars),
                   params=params, adr_pct=cand.adr_pct, policy=policy, **kw)
    if sim.degenerate:
        return ArmOutcome("excluded", "degenerate_risk", None)
    return ArmOutcome("open_at_horizon" if sim.open_at_horizon else "closed", None, sim)


def price_signal(rs, *, params) -> dict[str, ArmOutcome]:
    """A priceable signal on each arm, independently."""
    return {arm: price_policy(rs, POLICIES[arm], params=params) for arm in ARMS}


def signal_outcomes_for_arm(rs, arm_outcome: ArmOutcome | None) -> list[SignalOutcome]:
    """The funnel outcomes one signal contributes to ONE arm. The shared terminals (unattributed,
    excluded before entry, never_triggered) are identical on every arm, as run_harness emits
    them; a priceable signal takes that arm's own terminal."""
    if rs.terminal == "unattributed":
        return [SignalOutcome(None, "unattributed", rs.reason)]
    if rs.terminal in ("excluded", "never_triggered"):
        return [SignalOutcome(h, rs.terminal, rs.reason) for h in rs.hyps]
    if arm_outcome is None:
        raise ValueError("a priceable signal needs its arm outcome")
    reason = arm_outcome.reason if arm_outcome.terminal == "excluded" else None
    return [SignalOutcome(h, arm_outcome.terminal, reason) for h in rs.hyps]


def arm_funnels(detection_level, outcomes_by_arm) -> dict[str, dict]:
    """The nightly funnel, built per arm, with the arms reason vocabulary accepted."""
    return {arm: build_funnel(detection_level, signal_outcomes=outcomes_by_arm[arm],
                              excluded_reasons=ARMS_EXCLUDED_REASONS)
            for arm in outcomes_by_arm}
