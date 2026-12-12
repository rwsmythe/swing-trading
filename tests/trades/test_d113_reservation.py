"""D113 T6 -- ``(trades, entry_price)`` is reserved (C-5 (A), (i)-(iv);
SF-2 (i)): the generic tier-2 / tier-3 corrector refuses it, typed and
routed to ``swing journal sync-entry-price``, by payload key AND by tier-3
target. Service level; the CLI and web surfaces are pinned in
``tests/cli/test_d113_reservation_cli.py`` and
``tests/web/test_d113_reservation_web.py``.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from swing.data.db import ensure_schema
from tests.trades._d113_fixtures import (
    AFFECTED_TABLES,
    build_exit_world,
    dump_tables,
    trade_scoped_pending,
)


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    return ensure_schema(tmp_path / "test.db")


def test_d_res_msg_the_refusal_is_truthful_and_names_the_command() -> None:
    """D-RES-MSG (C-5 (i)): the routing message names the new command and
    does NOT carry the coupled-surface sentence ("updates all of them in one
    transaction"), which would be false here; every OTHER reserved member
    keeps today's class and text."""
    from swing.trades.reconciliation_auto_correct import (
        EntryPriceDerivedFieldError,
        ReservedJournalFieldError,
        _reserved_field_refusal,
    )

    mine = _reserved_field_refusal("trades", "entry_price")
    assert isinstance(mine, EntryPriceDerivedFieldError)
    assert isinstance(mine, ValueError)
    assert "swing journal sync-entry-price" in str(mine)
    assert "correct the entry FILL" in str(mine)
    assert "updates all of them in one transaction" not in str(mine)
    other = _reserved_field_refusal("trades", "entry_date")
    assert type(other) is ReservedJournalFieldError
    assert "updates all of them in one transaction" in str(other)
    assert "swing journal correct-entry-date" in str(other)


def _tier2(conn, did, choice, payload):
    from swing.trades.reconciliation_auto_correct import apply_tier2_resolution
    return apply_tier2_resolution(
        conn, discrepancy_id=did, choice_code=choice,
        operator_custom_payload=payload, operator_reason="r")


@pytest.mark.parametrize(
    ("kind", "choice", "payload"),
    [
        ("unknown_schwab_subtype", "operator_truth",
         {"current_stop": 205.0, "entry_price": 1.0}),
        ("unknown_schwab_subtype", "operator_truth",
         {"entry_price": 1.0, "current_stop": 205.0}),
        ("validator_rejected", "operator_alternative",
         {"current_stop": 205.0, "entry_price": 1.0}),
        ("validator_rejected", "operator_alternative",
         {"entry_price": 1.0, "current_stop": 205.0}),
    ],
    ids=["multi-stop-first", "multi-entry-first", "single-entry-second",
         "single-entry-first"],
)
def test_d_res_order_every_key_is_evaluated_tier2(
    conn: sqlite3.Connection, kind: str, choice: str, payload: dict,
) -> None:
    """D-RES-ORDER (C-5 (iii)): the reservation is evaluated for EVERY key,
    in both orders, single- and multi-field. Pre-fix the single-field path
    selects the FIRST key and silently drops a second ``entry_price``."""
    from swing.trades.reconciliation_auto_correct import (
        EntryPriceDerivedFieldError,
    )

    _trade_id, did = trade_scoped_pending(conn, kind=kind)
    before = dump_tables(conn, AFFECTED_TABLES)
    with pytest.raises(EntryPriceDerivedFieldError,
                       match="swing journal sync-entry-price"):
        _tier2(conn, did, choice, payload)
    assert dump_tables(conn, AFFECTED_TABLES) == before


# R1-02 (executing round 1): ANOTHER reserved member beside entry_price. The
# multi-field preflight's per-field walk raises for the FIRST reserved key, so
# pre-fix `{entry_intent, entry_price}` raised entry_intent's bare
# `ReservedJournalFieldError` (CLI: its routing text at exit 1; web: a 500)
# while the reversed order raised the typed entry_price refusal. The single-
# field and tier-3 heads already refused entry_price over the whole payload
# first; they are pinned here beside the multi path, both orders each.
_WITH_RESERVED_SIBLING = (
    {"entry_intent": "standard", "entry_price": 1.0},
    {"entry_price": 1.0, "entry_intent": "standard"},
)


@pytest.mark.parametrize(
    ("kind", "choice", "payload"),
    [
        ("unknown_schwab_subtype", "operator_truth", _WITH_RESERVED_SIBLING[0]),
        ("unknown_schwab_subtype", "operator_truth", _WITH_RESERVED_SIBLING[1]),
        ("validator_rejected", "operator_alternative",
         _WITH_RESERVED_SIBLING[0]),
        ("validator_rejected", "operator_alternative",
         _WITH_RESERVED_SIBLING[1]),
    ],
    ids=["multi-sibling-first", "multi-entry-price-first",
         "single-sibling-first", "single-entry-price-first"],
)
def test_r1_02_a_reserved_sibling_never_shadows_the_refusal_tier2(
    conn: sqlite3.Connection, kind: str, choice: str, payload: dict,
) -> None:
    """R1-02 / C-5 (ii)-(iii): a payload carrying ``entry_price`` gets the
    typed entry_price refusal in EITHER key order, even beside another
    reserved member; nothing written."""
    from swing.trades.reconciliation_auto_correct import (
        EntryPriceDerivedFieldError,
    )

    _trade_id, did = trade_scoped_pending(conn, kind=kind)
    before = dump_tables(conn, AFFECTED_TABLES)
    with pytest.raises(EntryPriceDerivedFieldError,
                       match="swing journal sync-entry-price"):
        _tier2(conn, did, choice, payload)
    assert dump_tables(conn, AFFECTED_TABLES) == before


def _head_on(conn, did) -> int:
    from swing.trades.reconciliation_auto_correct import apply_tier2_resolution
    return apply_tier2_resolution(
        conn, discrepancy_id=did, choice_code="operator_truth",
        operator_custom_payload={"current_stop": 205.0},
        operator_reason="r").correction_id


@pytest.mark.parametrize(
    "payload",
    [{"current_stop": 206.0, "entry_price": 1.0},
     {"entry_price": 1.0, "current_stop": 206.0}],
    ids=["stop-first", "entry-first"],
)
def test_d_res_order_every_key_is_evaluated_tier3(
    conn: sqlite3.Connection, payload: dict,
) -> None:
    """D-RES-ORDER / D-RES-CLI-T3 at the service: a tier-3 payload carrying
    ``entry_price`` is refused in both key orders; the head stays the head."""
    from swing.trades.reconciliation_auto_correct import (
        EntryPriceDerivedFieldError,
        apply_tier3_override,
    )

    _trade_id, did = trade_scoped_pending(conn, kind="unknown_schwab_subtype")
    head = _head_on(conn, did)
    before = dump_tables(conn, AFFECTED_TABLES)
    with pytest.raises(EntryPriceDerivedFieldError):
        apply_tier3_override(conn, correction_id=head,
                             operator_truth_value=payload,
                             operator_reason="r")
    assert dump_tables(conn, AFFECTED_TABLES) == before


@pytest.mark.parametrize("payload", list(_WITH_RESERVED_SIBLING),
                         ids=["sibling-first", "entry-price-first"])
def test_r1_02_a_reserved_sibling_never_shadows_the_refusal_tier3(
    conn: sqlite3.Connection, payload: dict,
) -> None:
    """R1-02 on the tier-3 head (both orders): the entry_price refusal runs
    over the whole payload before any per-field step, so the reserved
    sibling never answers first; the head stays the head."""
    from swing.trades.reconciliation_auto_correct import (
        EntryPriceDerivedFieldError,
        apply_tier3_override,
    )

    _trade_id, did = trade_scoped_pending(conn, kind="unknown_schwab_subtype")
    head = _head_on(conn, did)
    before = dump_tables(conn, AFFECTED_TABLES)
    with pytest.raises(EntryPriceDerivedFieldError,
                       match="swing journal sync-entry-price"):
        apply_tier3_override(conn, correction_id=head,
                             operator_truth_value=payload,
                             operator_reason="r")
    assert dump_tables(conn, AFFECTED_TABLES) == before


def test_d_res_t3_target_a_sync_row_is_refused_whatever_the_payload(
    conn: sqlite3.Connection,
) -> None:
    """D-RES-T3-TARGET (C-5 (A) on the target; SF-2 (i); L18): a tier-3
    override whose TARGET is a sync row is refused even with a payload that
    never names ``entry_price`` -- else a ``current_stop`` row would
    supersede a sync row and cross the chain key. And the refusal comes
    BEFORE the already-superseded check (the order is pinned)."""
    from swing.trades.entry_price_sync import sync_entry_price
    from swing.trades.reconciliation_auto_correct import (
        EntryPriceDerivedFieldError,
        apply_tier3_override,
    )

    w = build_exit_world(conn)
    first = sync_entry_price(conn, trade_id=w.trade_id,
                             discrepancy_id=max(w.current_ids), reason="r")
    before = dump_tables(conn, AFFECTED_TABLES)
    with pytest.raises(EntryPriceDerivedFieldError, match="sync-entry-price"):
        apply_tier3_override(conn, correction_id=first.correction_id,
                             operator_truth_value={"current_stop": 200.0},
                             operator_reason="r")
    assert dump_tables(conn, AFFECTED_TABLES) == before

    from tests.trades._d113_fixtures import (
        T30_QTY,
        a5_rows,
        buy_order,
        plant_prefix_fill_price,
        run_recon,
    )
    plant_prefix_fill_price(conn, w.fill_id, 240.90)
    run = run_recon(conn, orders=[buy_order("SN", price=240.90,
                                            quantity=T30_QTY)])
    b = a5_rows(conn, trade_id=w.trade_id, run_id=run.run_id)[0][0]
    sync_entry_price(conn, trade_id=w.trade_id, discrepancy_id=b, reason="r")
    superseded = dump_tables(conn, AFFECTED_TABLES)
    with pytest.raises(EntryPriceDerivedFieldError, match="sync-entry-price"):
        apply_tier3_override(conn, correction_id=first.correction_id,
                             operator_truth_value={"current_stop": 200.0},
                             operator_reason="r")
    assert dump_tables(conn, AFFECTED_TABLES) == superseded


@pytest.mark.parametrize(
    "payload",
    [{"current_stop": 206.0, "entry_price": 1.0},
     {"entry_price": 1.0, "current_stop": 206.0}],
    ids=["stop-first", "entry-first"],
)
def test_d_res_order_tier3_inner_refuses_before_any_write(
    conn: sqlite3.Connection, payload: dict,
) -> None:
    """D-RES-ORDER on the module's COMPOSITION surface (the 22-A4 precedent):
    the caller owns the rollback here, so "nothing written" must be true
    INSIDE the open transaction -- the refusal fires at the tier-3 head,
    before steps 4-5 insert the row and advance the chain pointer. Through
    the public outer the rollback would hide a late (backstop) refusal."""
    from swing.trades.reconciliation_auto_correct import (
        EntryPriceDerivedFieldError,
        _apply_tier3_override_inner,
    )

    _trade_id, did = trade_scoped_pending(conn, kind="unknown_schwab_subtype")
    head = _head_on(conn, did)
    before = dump_tables(conn, AFFECTED_TABLES)
    conn.execute("BEGIN IMMEDIATE")
    try:
        with pytest.raises(EntryPriceDerivedFieldError):
            _apply_tier3_override_inner(
                conn, correction_id=head, operator_truth_value=payload,
                operator_reason="r")
        assert dump_tables(conn, AFFECTED_TABLES) == before
    finally:
        conn.rollback()
