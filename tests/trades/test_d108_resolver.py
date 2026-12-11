"""D108 A1 -- the entry-night resolver (plan section 1, roster 5.1 R1-R15).

`resolve_entry_night(conn, ticker=, entry_date=)` returns the run an entry is
judged against: the newest COMPLETE run whose action session is at or before
the entry date (brief section 1), never "the latest run at typing time".

PRE-FIX (on `5bc1e693`): every reader called origin's latest-complete-run
helper (deleted by D108 A8), which returned the newest complete pipeline row
by `finished_ts` whatever the entry date -- in W0 that is eval 219
(the D+1 skip run), so trade 31's entry offered nothing and recorded
`manual_off_pipeline` with NULL keys. `resolve_entry_night` did not exist, so
each test here was RED by `ImportError` before A1.

Every world is built from the live MGNI shape (`tests/trades/_d108_worlds.py`).
"""
from __future__ import annotations

import pytest

from swing.trades.cohort_provenance_correction import (
    CohortProvenanceCorrectionError,
    NoFireInWindowError,
    _derive_last_fire,
)
from swing.trades.origin import (
    ENTRY_NIGHT_ARMS,
    EntryNight,
    resolve_entry_night,
)
from tests.trades._d108_worlds import (
    APLUS_H1,
    D,
    D_PLUS_1,
    H2_FIRE,
    MGNI,
    MGNI_FIRE_ID,
    MGNI_SKIP_ID,
    WATCH_NO_MATCH,
    add_row,
    add_run,
    build_w0,
    fresh_db,
    nyse_sessions_back,
)

H2_AS_OF_LABEL = (
    "Near-A+ defensible: extension test (watch); failed: proximity_20ma")


def _ids(rows) -> list[int]:
    return [r.candidate_id for r in rows]


# --- R1 ------------------------------------------------------------------
def test_r1_the_last_word_is_the_run_at_or_before_the_entry_date(tmp_path):
    # PRE-FIX: the latest-complete-run helper -> 219 (the D+1 skip run).
    conn = fresh_db(tmp_path)
    build_w0(conn)
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D)
    assert night.last_word.evaluation_run_id == 218
    assert night.last_word.pipeline_run_id == 232
    assert night.arm == "watch"
    assert _ids(night.offered) == [MGNI_FIRE_ID]
    assert night.default_night.candidate_id == MGNI_FIRE_ID
    assert night.ticker_row.candidate_id == MGNI_FIRE_ID
    assert night.fire is None and night.degrade_note is None


# --- R2 ------------------------------------------------------------------
def test_r2_an_entry_dated_before_every_complete_run_is_off(tmp_path):
    conn = fresh_db(tmp_path)
    build_w0(conn)
    night = resolve_entry_night(conn, ticker=MGNI, entry_date="2026-12-05")
    assert night.last_word is None
    assert night.arm == "off"
    assert night.offered == () and night.default_night is None
    assert night.degrade_note is None


# --- R3 ------------------------------------------------------------------
def test_r3_a_weekend_entry_date_reads_the_friday_session(tmp_path):
    conn = fresh_db(tmp_path)
    add_run(conn, 214, "2026-12-04", asof="2026-12-03")      # Friday session
    add_row(conn, 214, "watch")
    add_run(conn, 215, "2026-12-07", asof="2026-12-04")      # Monday session
    add_row(conn, 215, "skip")
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date="2026-12-05")
    assert night.last_word.evaluation_run_id == 214
    assert night.arm == "watch"


# --- R4 ------------------------------------------------------------------
def test_r4_aplus_after_watch_is_anchored_on_the_entry_date(tmp_path):
    # PRE-FIX: every entry date read the newest run (219, watch), so the
    # offer for an entry dated D was the D+1 watch nights.
    conn = fresh_db(tmp_path)
    add_run(conn, 217, "2026-12-09")
    w_old = add_row(conn, 217, "watch")
    add_run(conn, 218, D)
    a = add_row(conn, 218, "aplus")
    add_run(conn, 219, D_PLUS_1)
    w_new = add_row(conn, 219, "watch")
    conn.commit()
    on_d = resolve_entry_night(conn, ticker=MGNI, entry_date=D)
    assert on_d.arm == "aplus"
    assert _ids(on_d.offered) == [a]
    assert on_d.default_night.candidate_id == a
    on_d1 = resolve_entry_night(conn, ticker=MGNI, entry_date=D_PLUS_1)
    assert on_d1.arm == "watch"
    assert _ids(on_d1.offered) == [w_new, w_old]       # the aplus row excluded
    assert on_d1.default_night.candidate_id == w_new


# --- R5 ------------------------------------------------------------------
def test_r5_absence_from_the_last_word_is_the_resting_arm(tmp_path):
    conn = fresh_db(tmp_path)
    add_run(conn, 218, D)
    fire = add_row(conn, 218, "watch")
    add_run(conn, 219, D_PLUS_1)
    add_row(conn, 219, "skip", ticker="OTHR")      # the run exists, no MGNI row
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D_PLUS_1)
    assert night.last_word.evaluation_run_id == 219
    assert night.ticker_row is None
    assert night.arm == "resting_fire"
    assert _ids(night.offered) == [fire]
    assert night.default_night is None                    # never the default
    assert night.fire.row.candidate_id == fire


# --- R6 ------------------------------------------------------------------
@pytest.mark.parametrize("skip_criteria", ["real_22294", "counterfactual_h2"])
def test_r6_a_skip_last_word_is_the_resting_arm(tmp_path, skip_criteria):
    """W7: fire on D, skip on D+1, entry dated D+1. The real skip row is
    MGNI 22294; the counterfactual plants the D row's H2 criteria on the skip
    row (a shape the emitter never writes, 0 of 17,882 live skip rows), so
    only the matcher's BUCKET test passes it over (`L-RD-C1`)."""
    conn = fresh_db(tmp_path)
    add_run(conn, 218, D, pipeline_id=232)
    add_row(conn, 218, "watch", cid=MGNI_FIRE_ID)
    add_run(conn, 219, D_PLUS_1, pipeline_id=233)
    add_row(conn, 219, "skip", cid=MGNI_SKIP_ID,
            criteria=None if skip_criteria == "real_22294" else H2_FIRE)
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D_PLUS_1)
    assert night.arm == "resting_fire"
    assert night.ticker_row.candidate_id == MGNI_SKIP_ID
    assert night.ticker_row.bucket == "skip"
    assert night.fire.row.candidate_id == MGNI_FIRE_ID
    assert night.fire.keys.hypothesis_label == H2_AS_OF_LABEL
    assert _ids(night.offered) == [MGNI_FIRE_ID]
    assert night.default_night is None


# --- R7 ------------------------------------------------------------------
@pytest.mark.parametrize("bucket,criteria", [
    ("excluded", None), ("error", None), ("excluded", H2_FIRE)])
def test_r7_excluded_and_error_last_words_are_the_resting_arm(
        tmp_path, bucket, criteria):
    conn = fresh_db(tmp_path)
    add_run(conn, 218, D)
    fire = add_row(conn, 218, "watch")
    add_run(conn, 219, D_PLUS_1)
    add_row(conn, 219, bucket, criteria=criteria)
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D_PLUS_1)
    assert night.arm == "resting_fire"
    assert night.ticker_row.bucket == bucket
    assert night.fire.row.candidate_id == fire


# --- R8, R8a, R8b: THE BOUND ----------------------------------------------
def _bound_world(conn, *, runs_between: int) -> int:
    """Complete runs, newest first: run 1 = D (MGNI skip), then
    ``runs_between`` complete runs WITHOUT MGNI, then the fire run (MGNI
    watch, one narrow match), then three older MGNI skip rows. The ticker's
    window (its five newest rows at or before D) is therefore IDENTICAL for
    every ``runs_between``: [D skip, the fire, three older skips] -- the fire
    is always the ticker's 2nd newest row, so only the RUN bound moves."""
    # Real NYSE sessions, newest first (the walk validates each row's session).
    chosen = nyse_sessions_back(D, 1 + runs_between + 1 + 3)
    eval_id = 400
    add_run(conn, eval_id, chosen[0])
    add_row(conn, eval_id, "skip")
    for s in chosen[1:1 + runs_between]:
        eval_id -= 1
        add_run(conn, eval_id, s)
        add_row(conn, eval_id, "watch", ticker="OTHR")
    eval_id -= 1
    add_run(conn, eval_id, chosen[1 + runs_between])
    fire = add_row(conn, eval_id, "watch")
    for s in chosen[2 + runs_between:]:
        eval_id -= 1
        add_run(conn, eval_id, s)
        add_row(conn, eval_id, "skip")
    conn.commit()
    return fire


def test_r8a_the_bound_edge_inside_the_fifth_run_is_offered(tmp_path):
    # Counted newest first among complete runs at or before D: D skip = 1,
    # three runs without MGNI = 2, 3, 4, the fire = 5. 5 <= WATCH_FIRE_WINDOW_ROWS
    # (5), so the fire is IN the bound: offered, never the default. An
    # implementation bounding at FOUR runs fails here.
    conn = fresh_db(tmp_path)
    fire = _bound_world(conn, runs_between=3)
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D)
    assert night.arm == "resting_fire"
    assert _ids(night.offered) == [fire]
    assert night.default_night is None


def test_r8b_the_bound_edge_outside_the_sixth_run_is_not_offered(tmp_path):
    # D skip = 1, four runs without MGNI = 2..5, the fire = 6 > 5: OUT of the
    # bound although it is still MGNI's 2nd newest row. An implementation
    # bounding at SIX runs (or by the ticker's rows) offers it and fails here.
    conn = fresh_db(tmp_path)
    _bound_world(conn, runs_between=4)
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D)
    assert night.arm == "off"
    assert night.offered == () and night.fire is None
    assert night.degrade_note is None


def test_r8_the_bound_five_absent_runs(tmp_path):
    # D = 1, five runs without MGNI = 2..6, the fire = 7: an unbounded
    # (ticker-row) window would offer it.
    conn = fresh_db(tmp_path)
    _bound_world(conn, runs_between=5)
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D)
    assert night.arm == "off" and night.offered == ()
    assert night.degrade_note is None          # off by the BOUND, not a degrade


# --- R9 ------------------------------------------------------------------
def test_r9_an_aplus_stop_is_no_fire_even_with_an_older_watch_fire(tmp_path):
    """RD test 2 (`L-RD-C1`): D-1 watch (one narrow match, H2), D aplus (one
    narrow match, H1), D+1 skip; entry D+1. The walk stops on the aplus row
    and step 2 gives NO FIRE; a walk continuing past it would offer D-1."""
    conn = fresh_db(tmp_path)
    add_run(conn, 217, "2026-12-09")
    add_row(conn, 217, "watch")
    add_run(conn, 218, D)
    add_row(conn, 218, "aplus", criteria=APLUS_H1)
    add_run(conn, 219, D_PLUS_1)
    add_row(conn, 219, "skip")
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D_PLUS_1)
    assert night.arm == "off"
    assert night.offered == () and night.fire is None
    assert night.degrade_note is None


# --- R10 -----------------------------------------------------------------
def test_r10_watch_rows_with_no_narrow_match_are_not_a_fire(tmp_path):
    conn = fresh_db(tmp_path)
    add_run(conn, 218, D)
    add_row(conn, 218, "watch", criteria=WATCH_NO_MATCH)
    add_run(conn, 219, D_PLUS_1)
    add_row(conn, 219, "skip")
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D_PLUS_1)
    assert night.arm == "off" and night.offered == ()
    assert night.degrade_note is None


# --- R11 -----------------------------------------------------------------
def test_r11_an_unreadable_newer_window_row_degrades_without_raising(tmp_path):
    """W7 plus a newer window row (same session D+1, later run_ts) in an
    evaluation run with NO complete pipeline row (packet D4 shape). The last
    word ignores it (not complete); the walk cannot read it and refuses; the
    resolver turns that into a degrade note (`L-F8` = D)."""
    conn = fresh_db(tmp_path)
    add_run(conn, 218, D)
    add_row(conn, 218, "watch")
    add_run(conn, 219, D_PLUS_1)
    add_row(conn, 219, "skip")
    add_run(conn, 220, D_PLUS_1, run_ts="2026-12-10T19:00:00", complete=False)
    add_row(conn, 220, "skip")
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D_PLUS_1)
    assert night.last_word.evaluation_run_id == 219
    assert night.arm == "off" and night.offered == ()
    assert night.degrade_note is not None
    assert "has no single COMPLETE pipeline_runs row" in night.degrade_note
    assert "Nothing was written" not in night.degrade_note


# --- R12 -----------------------------------------------------------------
@pytest.mark.parametrize("bad", ["2026-13-40", "2026-12-10T16:00", "", None])
def test_r12_a_malformed_entry_date_never_raises(tmp_path, bad):
    conn = fresh_db(tmp_path)
    build_w0(conn)
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=bad)
    assert night.arm == "off"
    assert night.entry_date is None
    assert night.last_word is None and night.offered == ()
    assert night.degrade_note


# --- R13 -----------------------------------------------------------------
def test_r13_a_same_session_rerun_marking_the_name_excluded(tmp_path):
    """F2 note: fire on D-1; two complete runs on session D -- the nightly
    (MGNI skip, 22294's real criteria) and an intraday re-run AFTER the fill
    that writes MGNI as a held name (`excluded`, `notes='open position'`, no
    criteria). The re-run is the last word (same session, later run_ts)."""
    conn = fresh_db(tmp_path)
    add_run(conn, 217, "2026-12-09")
    fire = add_row(conn, 217, "watch")
    add_run(conn, 218, D)
    add_row(conn, 218, "skip")
    add_run(conn, 220, D, asof="2026-12-09", run_ts="2026-12-10T10:00:00",
            finished="2026-12-10T10:05:00")
    add_row(conn, 220, "excluded")
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D)
    assert night.last_word.evaluation_run_id == 220
    assert night.ticker_row.bucket == "excluded"
    assert night.arm == "resting_fire"
    assert night.fire.row.candidate_id == fire


# --- R14 -----------------------------------------------------------------
def test_r14_with_fire_reads_the_watch_arm_fire_only_when_asked(tmp_path):
    conn = fresh_db(tmp_path)
    build_w0(conn)
    plain = resolve_entry_night(conn, ticker=MGNI, entry_date=D)
    asked = resolve_entry_night(conn, ticker=MGNI, entry_date=D, with_fire=True)
    assert plain.arm == asked.arm == "watch"
    assert plain.fire is None
    assert asked.fire.row.candidate_id == MGNI_FIRE_ID
    assert asked.fire.keys.hypothesis_label == H2_AS_OF_LABEL


# --- R15 -----------------------------------------------------------------
def test_r15_no_fire_is_not_a_degrade(tmp_path):
    conn = fresh_db(tmp_path)
    build_w0(conn)
    add_run(conn, 221, "2026-12-14")                     # a Monday session
    add_row(conn, 221, "skip", ticker="ZZZZ")
    conn.commit()
    # A ticker with NO candidates rows at all.
    none_at_all = resolve_entry_night(conn, ticker="NOPE", entry_date=D_PLUS_1)
    assert none_at_all.arm == "off" and none_at_all.degrade_note is None
    # A ticker whose rows carry zero narrow matches.
    no_match = resolve_entry_night(conn, ticker="ZZZZ", entry_date="2026-12-14")
    assert no_match.arm == "off" and no_match.degrade_note is None
    # Kind 2's walk raises the identical text, as the base class AND the
    # new subclass (kind 2's callers catch the base class).
    with pytest.raises(CohortProvenanceCorrectionError) as exc:
        _derive_last_fire(conn, ticker="NOPE", fill_session=D_PLUS_1)
    assert isinstance(exc.value, NoFireInWindowError)
    assert str(exc.value) == (
        "no row among the 0 newest NOPE candidates rows at or before the "
        "entry fill's session (2026-12-11; window 5) has exactly one narrow "
        "hypothesis match against the registry as of its run, so there is "
        "no fire to relabel this trade to. Nothing was written.")


def test_the_arm_set_is_validated_at_construction():
    assert ENTRY_NIGHT_ARMS == frozenset(
        {"aplus", "watch", "resting_fire", "off"})
    with pytest.raises(ValueError):
        EntryNight(entry_date=None, last_word=None, ticker_row=None,
                   arm="latest")
