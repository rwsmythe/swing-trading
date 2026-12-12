"""D113 T8 -- one target-head selector for the idempotent replay and the CLI.

C-7 (A): the head of a discrepancy's chain is selected among the rows whose
``(affected_table, affected_row_id)`` match the discrepancy's OWN target,
heads only (``superseded_by_correction_id IS NULL``, C-7 (i)); a discrepancy
whose target matches no row falls back to today's answer, the last row
(C-7 (iii)). After T7 an act on an entry fill leaves a fill row AND a sync
row on its discrepancy, and the sync row targets the TRADE -- so the old
``existing[-1]`` named the sync row where the act's own row was meant.

Plan ``docs/superpowers/plans/2026-12-12-d113-entry-price-sync.md`` T8.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from swing.data.db import ensure_schema
from tests.trades._d113_fixtures import (
    T30_BROKER,
    T30_FILL_DT,
    T30_QTY,
    buy_order,
    corrections_of,
    pending_on_fill,
    run_recon,
    seed_trade,
    seed_trade30,
    sell_order,
)
from tests.trades.test_d113_root_sync import (
    _SPLIT,
    _fill_row_of,
    _the_sync_row,
    _tier1_via_public,
)


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    return ensure_schema(tmp_path / "test.db")


def _heads(conn: sqlite3.Connection, discrepancy_id: int):
    from swing.trades.reconciliation_auto_correct import (
        discrepancy_target_heads,
    )
    return discrepancy_target_heads(conn, discrepancy_id)


def test_d_c7_chain_a_tier3_chain_resolves_to_its_head(
    conn: sqlite3.Connection,
) -> None:
    """D-C7-CHAIN (C-7 (i)): a tier-1 fill row superseded by a tier-3 row on
    the same discrepancy, plus their two sync rows (the first superseded by
    the second): the head is the TIER-3 row, for the selector AND the
    replay. ``existing[-1]`` (pre-C-7) is the second sync row."""
    from swing.trades.reconciliation_auto_correct import (
        apply_tier1_correction,
        apply_tier3_override,
    )

    w = _tier1_via_public(conn)
    t3 = apply_tier3_override(
        conn, correction_id=w["act_id"],
        operator_truth_value={"price": 240.47},
        operator_reason="restore").correction_id
    existing = corrections_of(conn, w["discrepancy_id"])
    assert len(existing) == 4  # F1, S1, T3, S2
    heads = _heads(conn, w["discrepancy_id"])
    assert (heads.head.correction_id, heads.fell_back) == (t3, False)
    assert [c.correction_id for c in heads.matching] == [t3]
    replay = apply_tier1_correction(conn, discrepancy_id=w["discrepancy_id"],
                                    classification=None)
    assert replay.correction_id == t3


def test_d_c7_replay_after_chain_two_the_older_discrepancy_names_its_fill_row(
    conn: sqlite3.Connection,
) -> None:
    """D-C7-REPLAY, the D-CHAIN-TWO variant: a second act on the same entry
    fill (a tier-2 on another discrepancy) writes S2, which supersedes S1;
    the OLDER discrepancy's replay still returns its FILL row."""
    from swing.trades.reconciliation_auto_correct import (
        apply_tier1_correction,
        apply_tier2_resolution,
    )

    w = _tier1_via_public(conn)
    s1 = _the_sync_row(conn, w["discrepancy_id"])
    did_b, _run_b = pending_on_fill(conn, ticker="PUB", fill_id=w["fill_id"],
                                    order_price=240.90,
                                    kind="unknown_schwab_subtype")
    apply_tier2_resolution(
        conn, discrepancy_id=did_b, choice_code="operator_truth",
        operator_custom_payload={"price": 240.90}, operator_reason="r")
    assert corrections_of(conn, w["discrepancy_id"])[-1].correction_id == s1
    assert corrections_of(conn, w["discrepancy_id"])[
        -1].superseded_by_correction_id is not None
    replay = apply_tier1_correction(conn, discrepancy_id=w["discrepancy_id"],
                                    classification=None)
    assert replay.correction_id == w["act_id"]


def test_d_c7_fallback_a_target_matching_no_row_keeps_todays_answer(
    conn: sqlite3.Connection,
) -> None:
    """D-C7-FALLBACK (C-7 (iii)): a ``correct_entry_date`` discrepancy (its
    row targets ``trades``, the discrepancy targets the fill) matches no row,
    so the selector falls back to ``existing[-1]`` -- the pre-change answer
    -- and says it fell back. Seeded by that surface's own live-shape
    fixture (``test_entry_date_correction._seed``)."""
    from swing.trades.reconciliation_auto_correct import _idempotent_result_for
    from tests.trades.test_entry_date_correction import _apply, _seed

    ids = _seed(conn)
    _apply(conn, ids)
    existing = corrections_of(conn, ids["discrepancy_id"])
    assert [c.affected_table for c in existing] == ["trades"]
    heads = _heads(conn, ids["discrepancy_id"])
    assert heads.fell_back is True
    assert heads.matching == ()
    assert heads.head.correction_id == existing[-1].correction_id
    assert _idempotent_result_for(
        conn, ids["discrepancy_id"]).correction_id == existing[-1].correction_id


def _split_world(conn: sqlite3.Connection, action: str):
    """A split discrepancy on an ENTRY fill that moves the VWAP (T7 adds a
    sync row, last), on an ENTRY fill that keeps the VWAP (the sync's
    not-diverging gate: no sync row; R2-02), or on an EXIT fill (no sync row;
    its last row is an insertion sentinel)."""
    from swing.trades.reconciliation_auto_correct import (
        apply_tier2_resolution,
        stamp_pending_ambiguity,
    )

    if action in ("entry", "entry-vwap-kept"):
        _trade_id, fill_id = seed_trade30(conn, ticker="SPE")
        did, _run = pending_on_fill(
            conn, ticker="SPE", fill_id=fill_id, order_price=T30_BROKER,
            kind="multi_partial_vs_consolidated")
        payload = _SPLIT if action == "entry" else [
            {**part, "price": 240.47} for part in _SPLIT]
    else:
        _trade_id, fids = seed_trade(
            conn, ticker="SPX", entry_price=240.47,
            fills=[("entry", T30_QTY, 240.47, T30_FILL_DT),
                   ("trim", 1.0, 250.00, "2026-12-05T15:00:00")],
            initial_stop=202.50)
        fill_id = fids[1]
        run = run_recon(conn, orders=[
            buy_order("SPX", price=240.47, quantity=T30_QTY,
                      order_id="ORD-spx"),
            sell_order("SPX", price=251.00, quantity=1.0,
                       time="2026-12-05T15:00:00.000Z")],
            environment="sandbox")
        (did,) = conn.execute(
            "SELECT discrepancy_id FROM reconciliation_discrepancies "
            "WHERE run_id = ? AND fill_id = ? "
            "AND discrepancy_type = 'close_price_mismatch'",
            (run.run_id, fill_id)).fetchone()
        stamp_pending_ambiguity(
            conn, discrepancy_id=did,
            ambiguity_kind="multi_partial_vs_consolidated",
            resolution_reason="D113 fixture: pending on the exit fill")
        payload = [
            {"qty": 0.5, "price": 250.90, "fill_datetime": "2026-12-05T15:00:00"},
            {"qty": 0.5, "price": 251.10, "fill_datetime": "2026-12-05T15:00:20"},
        ]
    res = apply_tier2_resolution(
        conn, discrepancy_id=did, choice_code="split_into_partials",
        operator_custom_payload=payload, operator_reason="r")
    return did, res.correction_id, payload


@pytest.mark.parametrize("action", ["entry", "entry-vwap-kept", "exit"])
def test_d_c7_split_pins_declared_limitation_l9_not_the_contract(
    conn: sqlite3.Connection, action: str,
) -> None:
    """D-C7-SPLIT pins a DECLARED LIMITATION (L9), NOT the contract.

    CHARC K1 (a), L-CHARC-E2: the measured behaviour is accepted as a
    declared limitation; the split questions are re-ruled together at the
    first live ``split_into_partials`` (live incidence 0 splits). Measured:
    the split DELETEs the original fill and the discrepancy's ``fill_id`` FK
    is ``ON DELETE SET NULL`` (0035:81), so afterwards the discrepancy's OWN
    target -- the one CHARC's C-7 (A) selects by -- resolves to the TRADE.
    On an ENTRY-fill split that moves the VWAP the selector and the replay
    therefore name the D113 sync row, which is the answer C-7 exists to
    prevent on every other path; an entry-fill split that keeps the VWAP
    writes no sync row (the not-diverging gate; R2-02) and, like an EXIT-fill
    split, matches nothing and falls back to the last insertion sentinel.
    Neither answer is the split's anchor. This pins today's answers so the
    re-ruling at the first live split reds it."""
    from swing.trades.reconciliation_auto_correct import apply_tier2_resolution

    did, anchor, payload = _split_world(conn, action)
    assert conn.execute(
        "SELECT fill_id FROM reconciliation_discrepancies "
        "WHERE discrepancy_id = ?", (did,)).fetchone()[0] is None
    existing = corrections_of(conn, did)
    synced = action == "entry"
    assert [c.affected_table == "trades" and c.field_name == "entry_price"
            for c in existing].count(True) == (1 if synced else 0)
    last = existing[-1]
    assert last.correction_id != anchor
    assert (last.affected_table, last.field_name) == (
        ("trades", "entry_price") if synced else ("fills", "__insert__"))
    heads = _heads(conn, did)
    expected = (last.correction_id, not synced)
    assert (heads.head.correction_id, heads.fell_back) == expected
    replay = apply_tier2_resolution(
        conn, discrepancy_id=did, choice_code="split_into_partials",
        operator_custom_payload=payload, operator_reason="r")
    assert replay.correction_id == last.correction_id


def test_d_c7_selector_on_a_divergence_discrepancy_names_the_exit_sync_row(
    conn: sqlite3.Connection,
) -> None:
    """A divergence row targets the TRADE (``fill_id`` NULL), so after the
    exit anchored on it, the selector's head is the exit's sync row: the
    mark and the target agree, no fallback."""
    from swing.trades.entry_price_sync import sync_entry_price
    from tests.trades._d113_fixtures import build_exit_world

    w = build_exit_world(conn)
    anchor = max(w.current_ids)
    sync = sync_entry_price(conn, trade_id=w.trade_id,
                            discrepancy_id=anchor, reason="r")
    heads = _heads(conn, anchor)
    assert (heads.head.correction_id, heads.fell_back) == (
        sync.correction_id, False)


def test_d_c7_pivot_tier1_replay_is_the_fill_row(
    conn: sqlite3.Connection,
) -> None:
    """The selector's answer on D-R1-PIVOT's discrepancy, read directly: the
    fill row is the one matching head; the sync row is not a candidate."""
    _trade_id, fill_id = seed_trade30(conn, ticker="PIV")
    run = run_recon(conn, orders=[
        buy_order("PIV", price=T30_BROKER, quantity=T30_QTY)])
    (did,) = conn.execute(
        "SELECT discrepancy_id FROM reconciliation_discrepancies "
        "WHERE run_id = ? AND fill_id = ? "
        "AND discrepancy_type = 'entry_price_mismatch'",
        (run.run_id, fill_id)).fetchone()
    # Both rows exist on the discrepancy; only the fill row is a candidate.
    assert _the_sync_row(conn, did) != _fill_row_of(conn, did)
    heads = _heads(conn, did)
    assert [c.correction_id for c in heads.matching] == [
        _fill_row_of(conn, did)]
    assert heads.fell_back is False
