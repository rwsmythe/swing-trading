"""Anti-drift pins for the shadow-arms constants (test_constants.py is untouched, CHARC 14)."""
from __future__ import annotations

import inspect

from research.harness.shadow_expectancy import constants as c


def test_arm_excluded_reasons_disjoint_from_existing_vocabularies():
    assert c.ARM_EXCLUDED_REASONS == ("no_candidate_stop", "candidate_stop_at_or_above_entry")
    assert not set(c.ARM_EXCLUDED_REASONS) & set(c.UNATTRIBUTED_REASONS)
    assert not set(c.ARM_EXCLUDED_REASONS) & set(c.ATTRIBUTED_EXCLUDED_REASONS)


def test_h2_trail_ma_period_matches_the_row_the_rule_names():
    from swing.trades.daily_management import compute_daily_approximate_snapshot
    default = inspect.signature(compute_daily_approximate_snapshot).parameters[
        "trail_MA_period_days_default"].default
    assert c.H2_TRAIL_MA_PERIOD == default == 21


def test_h2_trail_latch_r_matches_maturity_stage():
    from swing.trades.daily_management import compute_maturity_stage
    assert compute_maturity_stage(c.H2_TRAIL_LATCH_R) == ">=+2R_trail_eligible"
    assert compute_maturity_stage(1.9999) != ">=+2R_trail_eligible"


def test_log_terminal_statuses_match_the_observe_step():
    from swing.pipeline.runner import _OBS_TERMINAL_STATUSES
    assert c.LOG_TERMINAL_STATUSES == _OBS_TERMINAL_STATUSES
