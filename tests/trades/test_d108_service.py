"""D108 A4 -- `record_entry` reads the entry date's night (roster 5.4 E1-E6,
5.6 L1-L2).

`record_entry` calls `resolve_trade_origin(..., entry_date=req.entry_date,
named_candidate_id=<the validated named night>)` at BOTH derivation points
(before validation; inside `BEGIN IMMEDIATE` on the reserved path), and the
candidate fallback reads that SAME night's `default_night` only.

PRE-FIX (on `5bc1e693`): the origin and the fallback read the latest complete
run at typing time -- W0 typed after the D+1 run recorded `manual_off_pipeline`
with NULL keys (E1), and a named resting-arm fire was refused
`DecisionNightRefusedError(None)` (E3: the origin was off, so the pairing
failed).
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from swing.data.db import open_connection
from swing.trades.entry import (
    DecisionNightRefusedError,
    DecisionNightVerdict,
    EntryInputDomainError,
    EntryRequest,
    _entry_date_to_iso,
    record_entry,
)
from swing.trades.origin import EntryPath
from tests.trades._d108_worlds import (
    D,
    D_PLUS_1,
    H2_FIRE,
    MGNI,
    MGNI_FIRE_ID,
    add_row,
    add_run,
    build_w0,
    fresh_db,
)

SOFT, HARD = 50, 60
AS_OF_LABEL = (
    "Near-A+ defensible: extension test (watch); failed: proximity_20ma")


def mgni_req(entry_date: str = D, **over) -> EntryRequest:
    """Trade 31's real shape: 4 shares at 31.26, stop 24.49, typed by hand."""
    fields = dict(
        ticker=MGNI, entry_date=entry_date, entry_price=31.26, shares=4,
        initial_stop=24.49, watchlist_entry_target=None,
        watchlist_initial_stop=None, notes=None,
        rationale="near-trigger-breakout",
        event_ts=f"{entry_date}T21:03:00",
        entry_path=EntryPath.MANUAL_WEB_FORM,
        thesis="the H2 fire", why_now="through the pivot",
        invalidation_condition="break of the stop",
        expected_scenario="20% in 4 weeks", premortem_technical="pivot fails",
        premortem_market_sector="sector breaks",
        premortem_execution="size too small", event_risk_present=0,
        event_handling="not_applicable", gap_risk_present=0,
        gap_risk_handling="not_applicable",
        emotional_state_pre_trade='["calm"]', market_regime="Bullish",
        catalyst="technical_only", manual_entry_confidence="normal",
        entry_intent="hypothesis_test_by_design",
        fill_origin="operator_typed", schwab_source_value_json=None,
    )
    fields.update(over)
    return EntryRequest(**fields)


def enter(conn, request):
    return record_entry(conn, request, soft_warn=SOFT, hard_cap=HARD,
                        force=False)


def keys(conn, trade_id) -> tuple:
    return conn.execute(
        "SELECT trade_origin, candidate_id, hypothesis_label FROM trades "
        "WHERE id = ?", (trade_id,)).fetchone()


def fire_verdict(cid: int = MGNI_FIRE_ID, label: str = AS_OF_LABEL):
    return DecisionNightVerdict(refusal=None, chosen_id=cid, candidate_id=cid,
                                label=label, bucket="watch")


def test_e1_the_fallback_reads_the_entry_dates_default_night(tmp_path):
    # PRE-FIX: ('manual_off_pipeline', None, None).
    conn = fresh_db(tmp_path)
    build_w0(conn)
    result = enter(conn, mgni_req(D))
    origin, cand, _label = keys(conn, result.trade_id)
    assert (origin, cand) == ("pipeline_watch_manual", MGNI_FIRE_ID)


def test_e2_resting_arm_nothing_named_attaches_nothing(tmp_path):
    """`L-FOLLOW-1` pin: on the resting arm nothing is attached when nothing
    is named -- a fallback reading `offered[0]` would attach the fire."""
    conn = fresh_db(tmp_path)
    build_w0(conn)
    result = enter(conn, mgni_req(D_PLUS_1))
    assert keys(conn, result.trade_id) == ("manual_off_pipeline", None, None)


def test_e3_resting_arm_the_named_fire_is_recorded(tmp_path):
    # PRE-FIX: DecisionNightRefusedError(None) -- the origin was off, so the
    # named watch night failed the bucket pairing.
    conn = fresh_db(tmp_path)
    build_w0(conn)
    result = enter(conn, mgni_req(D_PLUS_1, decision_night=fire_verdict()))
    assert keys(conn, result.trade_id) == (
        "pipeline_watch_manual", MGNI_FIRE_ID, AS_OF_LABEL)


def test_e3_resting_arm_hyp_recs_path_takes_the_hyp_recs_origin(tmp_path):
    conn = fresh_db(tmp_path)
    build_w0(conn)
    result = enter(conn, mgni_req(
        D_PLUS_1, entry_path=EntryPath.HYP_RECS_BUTTON,
        decision_night=fire_verdict()))
    assert keys(conn, result.trade_id)[0] == "pipeline_watch_hyp_recs"


def test_e4_the_applied_origin_is_never_the_derivations_trade_origin(
        tmp_path):
    """`L-C2` pin, A's arm: `derive_cohort_keys_for_fire` returns
    `trade_origin='pipeline_aplus'` for EVERY fire; the resting arm writes the
    path rule's watch origin, never that field."""
    conn = fresh_db(tmp_path)
    build_w0(conn)
    from swing.trades.origin import resolve_entry_night
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D_PLUS_1)
    assert night.fire.keys.trade_origin == "pipeline_aplus"
    result = enter(conn, mgni_req(D_PLUS_1, decision_night=fire_verdict()))
    origin = keys(conn, result.trade_id)[0]
    assert origin == "pipeline_watch_manual"
    assert origin != night.fire.keys.trade_origin


def _commit_a_racing_run(db: Path) -> None:
    """A complete run for session D+1 whose `run_ts` ranks BELOW the existing
    D+1 skip run (started earlier, committed later), carrying MGNI as `watch`
    with one narrow match: the skip run stays the last word (the arm stays
    `resting_fire`) and the bounded fire MOVES to this row."""
    other = open_connection(db)
    try:
        add_run(other, 230, D_PLUS_1, asof=D, run_ts=f"{D}T12:00:00",
                finished=f"{D}T12:05:00", pipeline_id=240)
        add_row(other, 230, "watch", criteria=H2_FIRE)
        other.commit()
    finally:
        other.close()


def test_e5_a_race_inside_the_reservation_refuses_the_named_fire(
        tmp_path, monkeypatch):
    """The reserved path (an envelope naming an order with no link) re-reads
    the night inside `BEGIN IMMEDIATE`; the named D fire is no longer offered
    there, so the origin is `manual_off_pipeline` (1.8) and the unchanged
    `_ORIGIN_NIGHT_BUCKET` pairing refuses. A racing run ranking ABOVE the
    skip run is limitation 13's case, not this one."""
    import swing.trades.entry as entry_mod

    conn = fresh_db(tmp_path)
    build_w0(conn)
    db = tmp_path / "w" / "swing.db"
    real = entry_mod.resolve_trade_origin
    returned: list = []

    def _racing(*a, **k):
        value = real(*a, **k)
        if not returned:
            _commit_a_racing_run(db)
        returned.append(value)
        return value

    monkeypatch.setattr(entry_mod, "resolve_trade_origin", _racing)
    envelope = json.dumps({
        "schwab_order_id": "1009999999999", "schwab_instrument_symbol": MGNI,
        "entry_date": D_PLUS_1, "entry_price": 31.26, "shares": 4})
    with pytest.raises(DecisionNightRefusedError) as exc:
        enter(conn, mgni_req(
            D_PLUS_1, decision_night=fire_verdict(), fill_origin="schwab_auto",
            schwab_source_value_json=envelope))
    assert exc.value.text is None
    assert len(returned) == 2, "the reserved path must re-derive the night"
    assert returned[0][0] == "pipeline_watch_manual"
    assert returned[0][1].arm == "resting_fire"
    assert returned[1][0] == "manual_off_pipeline"
    assert returned[1][1].arm == "resting_fire"
    assert returned[1][1].fire.row.candidate_id != MGNI_FIRE_ID
    assert conn.execute("SELECT COUNT(*) FROM trades").fetchone()[0] == 0


def test_e6_a_degrade_writes_honest_unset_with_one_warning(tmp_path, caplog):
    """R11's world through `record_entry`: the walk cannot read a newer row,
    the entry is WRITTEN honest-unset, and exactly ONE warning names the
    ticker, the entry date and the note (`L-F8` = D). PRE-FIX: written unset,
    no warning."""
    conn = fresh_db(tmp_path)
    build_w0(conn)
    add_run(conn, 220, D_PLUS_1, run_ts=f"{D}T19:00:00", complete=False)
    add_row(conn, 220, "skip")
    conn.commit()
    with caplog.at_level(logging.WARNING, logger="swing.trades.entry"):
        result = enter(conn, mgni_req(D_PLUS_1))
    assert keys(conn, result.trade_id) == ("manual_off_pipeline", None, None)
    notes = [r for r in caplog.records
             if r.name == "swing.trades.entry" and "D108" in r.getMessage()]
    assert len(notes) == 1, [r.getMessage() for r in notes]
    text = notes[0].getMessage()
    assert MGNI in text and D_PLUS_1 in text
    assert "has no single COMPLETE pipeline_runs row" in text


def test_l1_a_malformed_date_raises_the_same_exception_text_and_point(
        tmp_path):
    """LK1/LK3: the resolver NEVER raises on the date, so the writer's own
    raiser (`_entry_date_to_iso`, before validation) refuses it with the
    unchanged text. The AST pin on `record_entry`'s guarded region is
    `test_22a4_clause2_settlement.py::test_k3a_...`, unchanged."""
    conn = fresh_db(tmp_path)
    build_w0(conn)
    bad = "2026-12-10T16:00"
    with pytest.raises(EntryInputDomainError) as expected:
        _entry_date_to_iso(bad)
    with pytest.raises(EntryInputDomainError) as exc:
        enter(conn, mgni_req(bad))
    assert str(exc.value) == str(expected.value)
    assert conn.execute("SELECT COUNT(*) FROM trades").fetchone()[0] == 0


def _trace(conn, request, **kw) -> list[str]:
    seen: list[str] = []
    conn.set_trace_callback(seen.append)
    try:
        record_entry(conn, request, soft_warn=SOFT, hard_cap=HARD,
                     force=False, **kw)
    finally:
        conn.set_trace_callback(None)
    return seen


def test_l2_clause_d_still_measures_the_seam_with_the_resolver_present(
        tmp_path):
    """LK4: 22-A LOCK clause (d) compares `cfg=None` against `cfg` on one
    path. The entry-night resolver runs on BOTH sides (not vacuous: its
    complete-run read is in both traces), neither side touches the latch
    table (the seam's delta is zero), and the counts are equal."""
    conn_a = fresh_db(tmp_path, "a")
    build_w0(conn_a)
    conn_b = fresh_db(tmp_path, "b")
    build_w0(conn_b)
    from tests.trades.test_22a_task9_entry_wiring import build_world

    _c, cfg, _id = build_world(tmp_path, "cfgsrc")
    a = _trace(conn_a, mgni_req(D))
    b = _trace(conn_b, mgni_req(D), cfg=cfg)
    resolver_read = "JOIN pipeline_runs pr ON pr.evaluation_run_id = er.id"
    assert any(resolver_read in s for s in a)
    assert any(resolver_read in s for s in b)
    assert not [s for s in a + b if "latch_order_mandate_links" in s]
    assert len(a) == len(b)


@pytest.fixture(autouse=True)
def _no_real_user_config(monkeypatch, tmp_path):
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / "home").mkdir(exist_ok=True)
