"""D113 T7b (SF-3) -- the briefing's 7-day tier-1 count counts ACTS, not rows.

After T7 one tier-1 on an ENTRY fill writes TWO ``auto_applied`` rows (the
fill row and the D113 sync row). ``_step_export``'s
``reconciliation_tier1_recent_count`` therefore excludes the sync rows by THE
IDENTITY MARK, ``NOT (affected_table = 'trades' AND field_name =
'entry_price')`` (CHARC's grant, L-CHARC-R1 item 3: that predicate only).

Driven through the REAL ``_step_export`` (the end-to-end harness of
``test_briefing_md_reconciliation_status_e2e.py``, frozen clock and all) and
the rendered briefing.md is read -- NOT the standalone-SELECT shape of
``tests/pipeline/test_step_export_briefing_reconciliation_fields.py``, which
pins a COPY of the query and would stay green against an unfiltered
production predicate. Every correction row comes from a real corrector.

Scenarios (the twins pin the TWO-column mark):
  * entry -- one tier-1 on an entry fill (fill row + sync row) -> 1
             (unfiltered: 2);
  * stop  -- plus one tier-1 on a ``stop_mismatch`` (an ``auto_applied``
             ``trades/current_stop`` row, the live shape of correction rows
             27, 29, 39, 41) -> 2 (a filter on ``affected_table`` ALONE: 1);
  * exit  -- plus one tier-1 on an EXIT fill (no sync) -> 2.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from tests.integration.test_briefing_md_reconciliation_status_e2e import (
    _make_cfg,
    _run_step_export,
    _seed_empty_evaluation_run,
    _seed_pipeline_run_running,
)
from tests.trades._d113_fixtures import (
    T30_BROKER,
    T30_FILL_DT,
    T30_QTY,
    buy_order,
    emit_via_production_emit,
    fill_price_of,
    mark_rows,
    run_recon,
    seed_trade,
    seed_trade30,
    sell_order,
)


def _entry_tier1(conn: sqlite3.Connection) -> None:
    """The D-R1-PIVOT driver: the trade-30 shape, one real run whose BUY
    carries 240.70 -> the tier-1 fill row AND the auto sync row."""
    trade_id, fill_id = seed_trade30(conn, ticker="SN")
    run_recon(conn, orders=[
        buy_order("SN", price=T30_BROKER, quantity=T30_QTY)])
    assert fill_price_of(conn, fill_id) == 240.7
    assert len(mark_rows(conn, trade_id)) == 1


def _stop_tier1(conn: sqlite3.Connection) -> None:
    """A tier-1 ``trades/current_stop`` row: the real tier-1 corrector on a
    trade-scoped ``stop_mismatch`` written by the production ``_emit``."""
    from swing.trades.reconciliation_auto_correct import apply_tier1_correction
    from swing.trades.reconciliation_classifier import ClassificationResult

    trade_id, _fill = seed_trade30(conn, ticker="STP", fill_price=240.47)
    run = run_recon(conn, orders=[
        buy_order("STP", price=240.47, quantity=T30_QTY,
                  order_id="ORD-stp")])
    did = emit_via_production_emit(
        conn, run_id=run.run_id, discrepancy_type="stop_mismatch",
        field_name="current_stop", trade_id=trade_id, ticker="STP",
        expected={"stop_price": 202.5}, actual={"stop_price": 205.0},
    )
    result = apply_tier1_correction(
        conn, discrepancy_id=did,
        classification=ClassificationResult(
            tier=1, ambiguity_kind=None,
            correction_target={"current_stop": 205.0},
            correction_reason="D113 fixture: broker working stop"),
    )
    assert (result.affected_table, result.field_name,
            result.correction_action) == (
        "trades", "current_stop", "auto_applied")


def _exit_tier1(conn: sqlite3.Connection) -> None:
    """A tier-1 on an EXIT fill's price (the D-EXITFILL-NOOP shape): one
    ``auto_applied`` fills row and no sync row."""
    trade_id, fids = seed_trade(
        conn, ticker="EXF", entry_price=240.47,
        fills=[("entry", T30_QTY, 240.47, T30_FILL_DT),
               ("trim", 1.0, 250.00, "2026-12-05T15:00:00")],
        initial_stop=202.50,
    )
    run_recon(conn, orders=[
        buy_order("EXF", price=240.47, quantity=T30_QTY, order_id="ORD-exf"),
        sell_order("EXF", price=251.00, quantity=1.0,
                   time="2026-12-05T15:00:00.000Z")])
    assert fill_price_of(conn, fids[1]) == 251.0
    assert mark_rows(conn, trade_id) == []


@pytest.mark.parametrize(
    ("acts", "expected"),
    [((_entry_tier1,), 1),
     ((_entry_tier1, _stop_tier1), 2),
     ((_entry_tier1, _exit_tier1), 2)],
    ids=["entry", "stop-twin", "exit-twin"],
)
def test_d_sf3_one_tier1_act_counts_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, acts: tuple,
    expected: int,
) -> None:
    """D-SF3-COUNT: the rendered briefing's tier-1 line counts each act once;
    the D113 sync row is excluded by the TWO-column identity mark."""
    from swing.data.db import connect

    cfg = _make_cfg(tmp_path)
    conn = connect(cfg.paths.db_path)
    try:
        for act in acts:
            act(conn)
        auto_rows = conn.execute(
            "SELECT COUNT(*) FROM reconciliation_corrections "
            "WHERE correction_action = 'auto_applied'").fetchone()[0]
        assert auto_rows == expected + 1  # exactly one sync row, the entry's
        with conn:
            eval_run_id = _seed_empty_evaluation_run(conn)
            run_id, token = _seed_pipeline_run_running(conn)
    finally:
        conn.close()
    md = _run_step_export(cfg, run_id=run_id, token=token,
                          eval_run_id=eval_run_id, monkeypatch=monkeypatch)
    # The renderer's line (`briefing_md.py:125`), read whole.
    lines = [ln for ln in md.splitlines()
             if "Tier-1 auto-corrected (last 7 days):" in ln]
    assert lines == [f"- Tier-1 auto-corrected (last 7 days): {expected}"]
