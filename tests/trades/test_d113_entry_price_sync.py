"""D113 -- ``trades.entry_price`` follows the entry fills (the service half).

Plan ``docs/superpowers/plans/2026-12-12-d113-entry-price-sync.md``:
T1 (the one shared A-5 predicate), T2 (the read-only view and the typed
refusals), T3 (the caller-tx inner writer and its chain), T4 (the own-tx
outer). Fixtures follow plan section 4 (``tests/trades/_d113_fixtures.py``).

Every import of a D113 symbol sits INSIDE its test, so the pre-fix red is a
per-test ``ImportError`` rather than a collection error for the module.
"""
from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path

import pytest

from swing.data.db import ensure_schema
from tests.trades._d113_fixtures import (
    AFFECTED_TABLES,
    T30_BROKER,
    T30_QTY,
    a5_rows,
    build_exit_world,
    buy_order,
    correction_count,
    dump_tables,
    emit_via_production_emit,
    entry_price_of,
    insert_daily_snapshot,
    insert_review_log,
    plant_prefix_fill_price,
    review_fields,
    run_recon,
    seed_pten_reviewed,
    seed_trade,
    seed_trade30,
    void_trade,
)

_SYNC_LOGGER = "swing.trades.entry_price_sync"


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    return ensure_schema(tmp_path / "test.db")


# ---------------------------------------------------------------------------
# T1 -- one predicate, shared (schwab_reconciliation.py)
# ---------------------------------------------------------------------------


def test_d_src_emitter_routes_through_the_shared_predicate(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-SRC: the A-5 emitter consults ``_fills_trades_agree`` at call time.

    A trade whose entry fill EQUALS its ``entry_price``: the real emitter is
    quiet; with the shared predicate patched to "never agree" it emits one
    row. An emitter that re-implemented the comparison inline would stay
    quiet under the patch (0 rows, red)."""
    import swing.trades.schwab_reconciliation as srx
    from swing.trades.schwab_reconciliation import _fills_trades_agree

    assert callable(_fills_trades_agree)
    trade_id, _ = seed_trade(
        conn, ticker="EQL", entry_price=50.0,
        fills=[("entry", 2.0, 50.0, "2026-12-02T14:35:00")],
        initial_stop=45.0,
    )
    quiet = run_recon(conn)
    assert a5_rows(conn, trade_id=trade_id, run_id=quiet.run_id) == []

    monkeypatch.setattr(srx, "_fills_trades_agree", lambda v, e: False)
    loud = run_recon(conn)
    assert len(a5_rows(conn, trade_id=trade_id, run_id=loud.run_id)) == 1


def test_d_agree_nonfinite_is_false_so_the_emitter_still_emits() -> None:
    """D-AGREE-NONFINITE (R1-04): the extracted predicate keeps the emitter's
    exact ``<=``. ``abs(nan - x) <= tol`` is False, so a NaN VWAP is still
    EMITTED, as ``schwab_reconciliation.py:726`` does today. A
    ``not (... > tol)`` form returns True on NaN (red)."""
    from swing.trades.schwab_reconciliation import _fills_trades_agree

    assert _fills_trades_agree(float("nan"), 240.47) is False
    assert _fills_trades_agree(float("inf"), 240.47) is False


@pytest.mark.parametrize(
    ("typed", "fill", "expected_rows", "diff"),
    [
        # D-TWIN-AT: diff 0.0049999999999954525 <= 0.005 -> agree.
        (240.47, 240.475, 0, 0.0049999999999954525),
        # D-TWIN-OVER: one tick (0.001) over -> diverges.
        (240.47, 240.476, 1, 0.006000000000000227),
        # D-TWIN-SRC: 0.005000000000000782 > 0.005 -> diverges (a round()
        # or Decimal gate would call it equal: the absorbing state again).
        (10.0, 10.005, 1, 0.005000000000000782),
    ],
    ids=["at-tolerance", "one-tick-over", "float-over-at-print"],
)
def test_d_twin_emitter_boundary(
    conn: sqlite3.Connection, typed: float, fill: float,
    expected_rows: int, diff: float,
) -> None:
    """D-TWIN (emitter half): characterisation -- green before and after T1.
    Two-share fills keep the VWAP bit-equal to the fill price (``p*2/2``)."""
    assert abs(fill - typed) == diff
    trade_id, _ = seed_trade(
        conn, ticker="TWN", entry_price=typed,
        fills=[("entry", 2.0, fill, "2026-12-02T14:35:00")],
        initial_stop=typed - 5.0,
    )
    run = run_recon(conn)
    assert len(a5_rows(conn, trade_id=trade_id, run_id=run.run_id)) == (
        expected_rows
    )


# ---------------------------------------------------------------------------
# T2 -- the read-only view and the typed refusals (entry_price_sync.py)
# ---------------------------------------------------------------------------

_DT = "2026-12-02T14:35:00"


def _view(conn: sqlite3.Connection, trade_id: int):
    from swing.trades.entry_price_sync import compute_entry_price_sync_view
    return compute_entry_price_sync_view(conn, trade_id=trade_id)


def test_d_trade_not_found_refuses(conn: sqlite3.Connection) -> None:
    from swing.trades.entry_price_sync import TradeNotFound

    with pytest.raises(TradeNotFound, match="trade 999"):
        _view(conn, 999)


def test_d_nofill_refuses_with_rds_count(conn: sqlite3.Connection) -> None:
    """D-NOFILL (RD's precondition): a trade with no entry fill is a typed
    refusal that COUNTS (zero fills; an exit fill only), never a silent skip;
    the column is unchanged."""
    from swing.trades.entry_price_sync import NoEntryFill

    bare, _ = seed_trade(conn, ticker="BARE", entry_price=20.0, fills=[],
                         initial_stop=18.0)
    exit_only, _ = seed_trade(
        conn, ticker="EXO", entry_price=20.0,
        fills=[("exit", 5.0, 22.0, "2026-12-03T15:00:00")],
        initial_stop=18.0, state="closed",
    )
    with pytest.raises(NoEntryFill, match=r"entry fills: 0 of 0 fills"):
        _view(conn, bare)
    with pytest.raises(NoEntryFill, match=r"entry fills: 0 of 1 fills"):
        _view(conn, exit_only)
    assert entry_price_of(conn, bare) == 20.0
    assert entry_price_of(conn, exit_only) == 20.0


def test_d_nonfinite_refuses(conn: sqlite3.Connection) -> None:
    """D-NONFINITE: ``CHECK (price > 0)`` admits ``+inf`` (NaN binds NULL and
    NOT NULL refuses it), so ``inf`` is the reachable non-finite shape."""
    from swing.trades.entry_price_sync import VwapNotFinite

    trade_id, fill_ids = seed_trade(
        conn, ticker="INF", entry_price=30.0,
        fills=[("entry", 2.0, float("inf"), _DT)], initial_stop=28.0,
    )
    with pytest.raises(VwapNotFinite) as ei:
        _view(conn, trade_id)
    assert "inf" in str(ei.value)
    assert str(fill_ids[0]) in str(ei.value)
    assert entry_price_of(conn, trade_id) == 30.0


def test_d_void_refuses_before_any_other_gate(
    conn: sqlite3.Connection,
) -> None:
    """D-VOID: a voided trade that DIVERGES is refused as voided (the void is
    the disposition), not written and not reported as anything else."""
    from swing.trades.entry_price_sync import VoidedTrade

    trade_id, fill_id = seed_trade30(conn)
    plant_prefix_fill_price(conn, fill_id, T30_BROKER)
    void_trade(conn, trade_id)
    with pytest.raises(VoidedTrade, match="the void is the disposition"):
        _view(conn, trade_id)
    assert entry_price_of(conn, trade_id) == 240.47


def test_d_nothing_refuses_at_the_tolerance(conn: sqlite3.Connection) -> None:
    """D-NOTHING (C-9 (A)): agreement under the A-5 predicate is "nothing to
    do"; the message names both values, the difference and the tolerance."""
    from swing.trades.entry_price_sync import NothingToDo

    trade_id, _ = seed_trade(
        conn, ticker="AT", entry_price=240.47,
        fills=[("entry", 2.0, 240.475, _DT)], initial_stop=202.5,
    )
    with pytest.raises(NothingToDo) as ei:
        _view(conn, trade_id)
    msg = str(ei.value)
    assert "240.47" in msg
    assert "240.475" in msg
    assert "0.0049999999999954525" in msg
    assert "0.005" in msg


def test_d_nothing_open_names_every_open_row_and_its_command(
    conn: sqlite3.Connection,
) -> None:
    """D-NOTHING-OPEN (C-9 (A)): two divergence rows emitted at an earlier
    divergent state stay open after the pair agrees again; the refusal names
    each with the exact command that closes it."""
    from swing.trades.entry_price_sync import NothingToDo

    trade_id, fill_id = seed_trade30(conn)
    plant_prefix_fill_price(conn, fill_id, T30_BROKER)
    ids = []
    for _ in range(2):
        run = run_recon(conn, orders=[
            buy_order("SN", price=T30_BROKER, quantity=T30_QTY)])
        ids.append(a5_rows(conn, trade_id=trade_id, run_id=run.run_id)[0][0])
    plant_prefix_fill_price(conn, fill_id, 240.475)
    with pytest.raises(NothingToDo) as ei:
        _view(conn, trade_id)
    msg = str(ei.value)
    for did in ids:
        assert (f"swing journal discrepancy resolve {did} --resolution "
                f"journal_corrected --reason") in msg


def test_d_c2_single_view_stores_the_one_fill_price_verbatim(
    conn: sqlite3.Connection,
) -> None:
    """D-C2-SINGLE (view half): one entry fill -> that fill's price, bit-equal;
    the raw VWAP is 44.20000000000001 (``44.2*3/3``), which rule C-2 (A) would
    have stored."""
    trade_id, fill_ids = seed_trade(
        conn, ticker="C2S", entry_price=44.0,
        fills=[("entry", 3.0, 44.2, _DT)], initial_stop=40.0,
    )
    v = _view(conn, trade_id)
    fill_price = conn.execute(
        "SELECT price FROM fills WHERE fill_id = ?", (fill_ids[0],),
    ).fetchone()[0]
    assert v.stored == 44.2
    assert v.stored == fill_price
    assert v.vwap == 44.20000000000001
    assert v.stored_rule == "single_entry_fill_price"


def test_d_c2_multi_view_stores_the_raw_vwap(conn: sqlite3.Connection) -> None:
    """D-C2-MULTI (view half): several entry fills -> the raw VWAP."""
    trade_id, _ = seed_trade(
        conn, ticker="C2M", entry_price=10.0,
        fills=[("entry", 100.0, 10.0, _DT),
               ("entry", 50.0, 10.30, "2026-12-02T15:00:00")],
        initial_stop=9.0,
    )
    v = _view(conn, trade_id)
    assert v.vwap == 10.1
    assert v.stored == 10.1
    assert v.stored_rule == "raw_vwap"


def test_d_c3_classification_answers_only_matching_evidence() -> None:
    """D-C3 (C-3 (B)): a row is ANSWERED only when its recorded entry-fill set
    equals the current one AND its recorded VWAP agrees with the written value
    under the A-5 predicate; every other row stays open with its reason and
    its closing command."""
    import json
    from types import SimpleNamespace

    from swing.trades.entry_price_sync import _classify_answered

    def row(did: int, payload: dict) -> SimpleNamespace:
        return SimpleNamespace(discrepancy_id=did,
                               actual_value_json=json.dumps(payload))

    rows = [
        row(1, {"entry_fill_ids": [7], "entry_fill_vwap": 240.7}),
        row(2, {"entry_fill_ids": [7], "entry_fill_vwap": 240.6}),
        row(3, {"entry_fill_ids": [7, 8], "entry_fill_vwap": 240.7}),
        row(4, {"entry_fill_vwap": 240.7}),
        row(5, {"entry_fill_ids": [7]}),
        row(6, {"entry_fill_ids": [7], "entry_fill_vwap": 240.704}),
    ]
    answered, left_open = _classify_answered(rows, fill_ids=[7], stored=240.7)
    assert answered == [1, 6]
    by_id = {r.discrepancy_id: r for r in left_open}
    assert sorted(by_id) == [2, 3, 4, 5]
    assert by_id[2].reason == "recorded VWAP 240.6 != written 240.7"
    assert by_id[3].reason == "recorded entry_fill_ids [7, 8] != current [7]"
    assert by_id[4].reason == "evidence lacks entry_fill_ids/entry_fill_vwap"
    assert by_id[5].reason == "evidence lacks entry_fill_ids/entry_fill_vwap"
    for did, r in by_id.items():
        assert r.resolve_command.startswith(
            f"swing journal discrepancy resolve {did} "
            "--resolution journal_corrected --reason ")


def test_d_c3_legacy_row_is_classified_as_the_new_type(
    conn: sqlite3.Connection,
) -> None:
    """D-C3-LEGACY (C-3 (B), both representations): a pre-0035 row --
    ``entry_price_mismatch`` plus the ``internal_consistency`` discriminator,
    through the production ``_emit`` call the old emitter made -- is a
    divergence row and is answered exactly as the new type is."""
    trade_id, fill_id = seed_trade30(conn)
    plant_prefix_fill_price(conn, fill_id, T30_BROKER)
    run = run_recon(conn, orders=[
        buy_order("SN", price=T30_BROKER, quantity=T30_QTY)])
    new_id = a5_rows(conn, trade_id=trade_id, run_id=run.run_id)[0][0]
    legacy_id = emit_via_production_emit(
        conn, run_id=run.run_id, discrepancy_type="entry_price_mismatch",
        field_name="internal_consistency", trade_id=trade_id, ticker="SN",
        expected={"price": 240.47, "trades_entry_price": 240.47},
        actual={"internal_consistency": "fills_vs_trades", "price": 240.7,
                "entry_fill_vwap": 240.7, "trades_entry_price": 240.47,
                "entry_fill_ids": [fill_id]},
    )
    v = _view(conn, trade_id)
    assert sorted(v.will_resolve) == sorted([new_id, legacy_id])
    assert v.stays_open == ()


def test_d_dry_r_view_realized_r_on_both_bases_and_the_cohort_label(
    conn: sqlite3.Connection,
) -> None:
    """D-DRY-R (view half, RD-3 (i)): the PTEN geometry; realized R through
    the repo's own ``_share_weighted_realized_r`` on both bases."""
    trade_id, _ = seed_trade(
        conn, ticker="PTEN", entry_price=13.00,
        fills=[("entry", 15.0, 12.305, "2026-05-19T14:00:00"),
               ("exit", 15.0, 15.00, "2026-05-25T14:00:00")],
        initial_stop=12.00, state="reviewed", entry_date="2026-05-19",
        hypothesis_label="H-alpha", entry_intent="hypothesis_test_by_design",
    )
    v = _view(conn, trade_id)
    assert v.has_exit_fills is True
    assert v.realized_R_old == 2.0
    assert v.realized_R_new == 8.836065573770501
    assert (v.hypothesis_label, v.entry_intent) == (
        "H-alpha", "hypothesis_test_by_design")


_ZERO_RISK_REASON = ("risk per share is zero: the basis 12.0 equals "
                     "initial_stop 12.0")


@pytest.mark.parametrize(
    ("typed", "fill_price", "zero_shares", "old", "new"),
    [
        (13.00, 12.305, False, (2.0, None), (8.836065573770501, None)),
        (13.00, 12.00, False, (2.0, None), (None, _ZERO_RISK_REASON)),
        (12.00, 12.305, False, (None, _ZERO_RISK_REASON),
         (8.836065573770501, None)),
        (13.00, 12.305, True, (None, "initial_shares is 0"),
         (None, "initial_shares is 0")),
    ],
    ids=["both-defined", "position-basis-zero-risk", "typed-basis-zero-risk",
         "zero-initial-shares"],
)
def test_r1_01_view_an_undefined_realized_r_carries_its_reason(
    conn: sqlite3.Connection, typed: float, fill_price: float,
    zero_shares: bool, old: tuple, new: tuple,
) -> None:
    """R1-01 (view half): where ``_share_weighted_realized_r`` returns
    ``None`` on a basis (zero risk per share, or ``initial_shares`` 0), the
    view keeps the R ``None`` -- never a fabricated number -- and carries the
    reason the dry run prints; a defined R carries no reason."""
    trade_id, _ = seed_trade(
        conn, ticker="ZR", entry_price=typed,
        fills=[("entry", 15.0, fill_price, "2026-05-19T14:00:00"),
               ("exit", 15.0, 15.00, "2026-05-25T14:00:00")],
        initial_stop=12.00, state="closed", entry_date="2026-05-19",
    )
    if zero_shares:
        conn.execute("UPDATE trades SET initial_shares = 0 WHERE id = ?",
                     (trade_id,))
        conn.commit()
    v = _view(conn, trade_id)
    assert v.has_exit_fills is True
    assert (v.realized_R_old, v.realized_R_old_undefined_reason) == old
    assert (v.realized_R_new, v.realized_R_new_undefined_reason) == new


def test_d_rd2_fig_view_trade30_figures(conn: sqlite3.Connection) -> None:
    """D-RD2-FIG (view half): risk/share, +1R and +2R on both bases; RD-2's
    figures 38.20 / 278.90 / 317.10 at 2 dp."""
    trade_id, fill_id = seed_trade30(conn)
    plant_prefix_fill_price(conn, fill_id, T30_BROKER)
    v = _view(conn, trade_id)
    assert v.risk_old == 37.97
    assert v.risk_new == 38.19999999999999
    assert [f"{x:.2f}" for x in (v.risk_old, v.plus1r_old, v.plus2r_old)] == [
        "37.97", "278.44", "316.41"]
    assert [f"{x:.2f}" for x in (v.risk_new, v.plus1r_new, v.plus2r_new)] == [
        "38.20", "278.90", "317.10"]
    assert v.has_exit_fills is False
    assert v.realized_R_old is None and v.realized_R_new is None


def test_d_view_candidates_answered_newest_first_and_the_apply_command(
    conn: sqlite3.Connection,
) -> None:
    """C-4 (B) + C-3 (B) on the D-EXIT world: candidates are the ANSWERED
    open divergence rows, newest first; the apply command names the newest;
    the stale row stays open with its reason; the stop row is no divergence
    row at all."""
    w = build_exit_world(conn)
    v = _view(conn, w.trade_id)
    assert v.pre == 240.47
    assert v.stored == 240.7
    assert v.prior_sync_head is None
    assert v.will_resolve == tuple(sorted(w.current_ids))
    assert v.candidate_anchor_ids == tuple(sorted(w.current_ids, reverse=True))
    assert v.apply_command == (
        f"swing journal sync-entry-price {w.trade_id} --discrepancy-id "
        f"{max(w.current_ids)} --reason "
        "\"entry_price follows the entry-fill VWAP (D113)\"")
    assert [r.discrepancy_id for r in v.stays_open] == [w.stale_id]
    assert v.stays_open[0].reason == "recorded VWAP 240.6 != written 240.7"
    assert w.stop_id not in v.will_resolve
    assert "no persisted daily_management_records" in v.seam_text


@pytest.mark.parametrize(
    ("typed", "fill", "stored"),
    [(240.47, 240.475, None), (240.47, 240.476, 240.476),
     (10.0, 10.005, 10.005)],
    ids=["at-tolerance", "one-tick-over", "float-over-at-print"],
)
def test_d_twin_view_boundary(
    conn: sqlite3.Connection, typed: float, fill: float,
    stored: float | None,
) -> None:
    """D-TWIN (view half): the same predicate as the emitter, so at the
    tolerance the view refuses "nothing to do" and one tick over -- or a float
    a hair over at the printed boundary -- it proposes the write."""
    from swing.trades.entry_price_sync import NothingToDo

    trade_id, _ = seed_trade(
        conn, ticker="TWV", entry_price=typed,
        fills=[("entry", 2.0, fill, _DT)], initial_stop=typed - 5.0,
    )
    if stored is None:
        with pytest.raises(NothingToDo):
            _view(conn, trade_id)
    else:
        assert _view(conn, trade_id).stored == stored


# ---------------------------------------------------------------------------
# T3 -- the one entry_price writer (caller-tx inner) and its chain
# ---------------------------------------------------------------------------


def _run_of(conn: sqlite3.Connection, discrepancy_id: int) -> int:
    """The discrepancy's run (0 for a placeholder id a refusal never uses)."""
    row = conn.execute(
        "SELECT run_id FROM reconciliation_discrepancies "
        "WHERE discrepancy_id = ?", (discrepancy_id,),
    ).fetchone()
    return int(row[0]) if row else 0


def _exit(conn: sqlite3.Connection, trade_id: int, discrepancy_id: int | None,
          reason: str = "operator reason"):
    """The exit: the own-transaction outer (T4), which validates the anchor
    and runs the inner in exit mode."""
    from swing.trades.entry_price_sync import sync_entry_price

    return sync_entry_price(conn, trade_id=trade_id,
                            discrepancy_id=discrepancy_id, reason=reason)


def _root(conn: sqlite3.Connection, trade_id: int, *, discrepancy_id: int = 0,
          run_id: int = 0):
    """A root-mode call in its own transaction (what a corrector path does
    inside its savepoint)."""
    from swing.trades.entry_price_sync import _sync_entry_price_inner

    conn.execute("BEGIN IMMEDIATE")
    try:
        result = _sync_entry_price_inner(
            conn, trade_id=trade_id, discrepancy_id=discrepancy_id,
            run_id=run_id, applied_by="auto", act_correction_id=None,
            correction_reason="root", mode="root",
        )
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    return result


def _sync_rows(conn: sqlite3.Connection, trade_id: int) -> list[tuple]:
    return conn.execute(
        "SELECT correction_id, discrepancy_id, superseded_by_correction_id "
        "FROM reconciliation_corrections WHERE affected_table = 'trades' "
        "AND field_name = 'entry_price' AND affected_row_id = ? "
        "ORDER BY correction_id", (trade_id,),
    ).fetchall()


def test_d_pre_the_typed_price_reads_back_from_the_correction_row_alone(
    conn: sqlite3.Connection,
) -> None:
    """D-PRE (CHARC's added condition; RD-2): the typed price is read back
    from the correction row ALONE -- no trade_events, no module constant."""
    w = build_exit_world(conn)
    _exit(conn, w.trade_id, max(w.current_ids))
    (pre_json,) = conn.execute(
        "SELECT pre_correction_value_json FROM reconciliation_corrections "
        "WHERE affected_table = 'trades' AND field_name = 'entry_price' "
        "AND affected_row_id = ? ORDER BY correction_id LIMIT 1",
        (w.trade_id,),
    ).fetchone()
    assert json.loads(pre_json)["entry_price"] == 240.47


def test_d_exit_writes_one_row_and_resolves_exactly_the_answered_rows(
    conn: sqlite3.Connection,
) -> None:
    """D-EXIT (brief section 4 bullet 2; C-3 (B)): the column moves; ONE
    correction row; the three current rows resolved; the stale row left open
    and named with its reason and command; the unrelated open stop_mismatch
    on the same trade untouched."""
    w = build_exit_world(conn)
    anchor = max(w.current_ids)
    stop_before = conn.execute(
        "SELECT * FROM reconciliation_discrepancies WHERE discrepancy_id = ?",
        (w.stop_id,),
    ).fetchone()
    assert correction_count(conn) == 0
    result = _exit(conn, w.trade_id, anchor)
    assert entry_price_of(conn, w.trade_id) == 240.7
    rows = conn.execute(
        "SELECT correction_id, discrepancy_id, correction_action, "
        "correction_choice, affected_table, affected_row_id, field_name, "
        "pre_correction_value_json, applied_value_json, "
        "operator_truth_value_json, applied_by, reconciliation_run_id, "
        "source_canonical_value_json, superseded_by_correction_id "
        "FROM reconciliation_corrections",
    ).fetchall()
    assert len(rows) == 1
    (cid, did, action, choice, table, row_id, field, pre, applied, truth,
     by, run_id, src, sup) = rows[0]
    assert cid == result.correction_id
    assert did == anchor
    assert (action, choice, table, row_id, field) == (
        "operator_resolved_ambiguity", "sync_entry_price", "trades",
        w.trade_id, "entry_price")
    assert json.loads(pre) == {"entry_price": 240.47}
    assert json.loads(applied) == {"entry_price": 240.7}
    assert truth is None
    assert by == "operator"
    assert run_id == _run_of(conn, anchor)
    assert sup is None
    source = json.loads(src)
    assert source == {"act_correction_id": None, "entry_fill_ids": [w.fill_id],
                      "entry_fill_vwap": 240.7,
                      "stored_rule": "single_entry_fill_price"}
    for current in w.current_ids:
        res, reason, resolved_by = conn.execute(
            "SELECT resolution, resolution_reason, resolved_by FROM "
            "reconciliation_discrepancies WHERE discrepancy_id = ?",
            (current,),
        ).fetchone()
        assert res == "journal_corrected"
        assert resolved_by == "operator"
        assert str(cid) in reason
    assert result.answered_ids == tuple(sorted(w.current_ids))
    assert conn.execute(
        "SELECT resolution FROM reconciliation_discrepancies "
        "WHERE discrepancy_id = ?", (w.stale_id,),
    ).fetchone()[0] == "unresolved"
    assert [r.discrepancy_id for r in result.left_open] == [w.stale_id]
    assert result.left_open[0].reason == "recorded VWAP 240.6 != written 240.7"
    assert result.left_open[0].resolve_command.startswith(
        f"swing journal discrepancy resolve {w.stale_id} "
        "--resolution journal_corrected --reason ")
    assert conn.execute(
        "SELECT * FROM reconciliation_discrepancies WHERE discrepancy_id = ?",
        (w.stop_id,),
    ).fetchone() == stop_before


def test_d_c2_single_write_keeps_the_breakeven_comparison_exact(
    conn: sqlite3.Connection,
) -> None:
    """D-C2-SINGLE (write half): stored 44.2, so a stop set at 44.2 satisfies
    ``suggest_breakeven``'s ``current_stop >= entry_price``; under C-2 (A) the
    stored 44.20000000000001 would fail it. The real emitter is quiet after."""
    from swing.data.repos.trades import get_trade

    trade_id, _ = seed_trade(
        conn, ticker="C2S", entry_price=44.0,
        fills=[("entry", 3.0, 44.2, _DT)], initial_stop=40.0,
    )
    order = buy_order("C2S", price=44.2, quantity=3.0)
    run = run_recon(conn, orders=[order])
    anchor = a5_rows(conn, trade_id=trade_id, run_id=run.run_id)[0][0]
    _exit(conn, trade_id, anchor)
    assert entry_price_of(conn, trade_id) == 44.2
    conn.execute("UPDATE trades SET current_stop = 44.2 WHERE id = ?",
                 (trade_id,))
    conn.commit()
    trade = get_trade(conn, trade_id)
    assert trade.current_stop >= trade.entry_price
    after = run_recon(conn, orders=[order])
    assert a5_rows(conn, trade_id=trade_id, run_id=after.run_id) == []


def test_d_c2_multi_write_stores_the_vwap_and_avg_cost_disagrees(
    conn: sqlite3.Connection,
) -> None:
    """D-C2-MULTI (write half; C-8 / L1 / L2 pin): entry_price 10.1 (the raw
    VWAP) while current_avg_cost stays 10.0 (the FIRST fill, fills.py) -- the
    declared disagreement, pinned so a later change reds and the declaration
    is revisited. The real emitter is quiet after."""
    trade_id, _ = seed_trade(
        conn, ticker="C2M", entry_price=10.0,
        fills=[("entry", 100.0, 10.0, _DT),
               ("entry", 50.0, 10.30, "2026-12-02T15:00:00")],
        initial_stop=9.0,
    )
    run = run_recon(conn)
    anchor = a5_rows(conn, trade_id=trade_id, run_id=run.run_id)[0][0]
    _exit(conn, trade_id, anchor)
    entry_price, avg_cost = conn.execute(
        "SELECT entry_price, current_avg_cost FROM trades WHERE id = ?",
        (trade_id,),
    ).fetchone()
    assert entry_price == 10.1
    assert avg_cost == 10.0
    after = run_recon(conn)
    assert a5_rows(conn, trade_id=trade_id, run_id=after.run_id) == []


def test_d_rd3_reviewed_trade_syncs_and_the_review_fields_stay(
    conn: sqlite3.Connection,
) -> None:
    """D-RD3-REVIEWED (RD-3 (a), (ii)): a REVIEWED trade syncs; every
    operator-entered review field is byte-equal before and after."""
    trade_id, _ = seed_pten_reviewed(conn)
    before = review_fields(conn, trade_id)
    run = run_recon(conn)
    anchor = a5_rows(conn, trade_id=trade_id, run_id=run.run_id)[0][0]
    _exit(conn, trade_id, anchor)
    assert entry_price_of(conn, trade_id) == 12.305
    assert review_fields(conn, trade_id) == before


def test_d_rd3_supersede_points_the_covering_review_at_the_sync_row(
    conn: sqlite3.Connection,
) -> None:
    """D-RD3-SUPERSEDE (RD-3 (a)): on a trade with exit fills the completed
    review covering its close date points at the sync row; a review that does
    not cover it is untouched; the dry run named exactly the rows the write
    superseded (the comparator over the view's mirror of the writer's
    predicate). An OPEN trade touches no review_log row."""
    trade_id, _ = seed_pten_reviewed(conn)
    covering = insert_review_log(conn, period_start="2026-05-25",
                                 period_end="2026-05-31")
    other = insert_review_log(conn, period_start="2026-06-01",
                              period_end="2026-06-07")
    run = run_recon(conn)
    anchor = a5_rows(conn, trade_id=trade_id, run_id=run.run_id)[0][0]
    named = _view(conn, trade_id).review_log_ids
    result = _exit(conn, trade_id, anchor)
    pointers = dict(conn.execute(
        "SELECT review_id, superseded_by_correction_id FROM review_log",
    ).fetchall())
    assert pointers[covering] == result.correction_id
    assert pointers[other] is None
    assert named == (covering,)
    assert result.review_log_ids == named

    open_world = build_exit_world(conn, ticker="OPN")
    snapshot = dump_tables(conn, ("review_log",))
    _exit(conn, open_world.trade_id, max(open_world.current_ids))
    assert dump_tables(conn, ("review_log",)) == snapshot


def test_d_rd4_history_rows_stay_and_the_reason_names_the_seam(
    conn: sqlite3.Connection,
) -> None:
    """D-RD4 (RD-4 (a)): the persisted daily_management_records are history
    (byte-equal); the correction reason names the seam date, the count and
    the session span on the typed basis."""
    w = build_exit_world(conn)
    for session in ("2026-12-09", "2026-12-10", "2026-12-11"):
        insert_daily_snapshot(conn, trade_id=w.trade_id, session=session,
                              current_avg_cost=240.7)
    before = dump_tables(conn, ("daily_management_records",))
    result = _exit(conn, w.trade_id, max(w.current_ids))
    assert dump_tables(conn, ("daily_management_records",)) == before
    reason, applied_at = conn.execute(
        "SELECT correction_reason, applied_at FROM reconciliation_corrections "
        "WHERE correction_id = ?", (result.correction_id,),
    ).fetchone()
    assert f"seam {applied_at[:10]}:" in reason
    assert "3 persisted daily_management_records" in reason
    assert "2026-12-09..2026-12-11" in reason
    assert "typed entry_price basis 240.47" in reason
    assert reason.startswith("operator reason")


def test_d_root_noop_gates_write_nothing_and_log_only_the_abnormal(
    conn: sqlite3.Connection, caplog: pytest.LogCaptureFixture,
) -> None:
    """D-ROOT-NOOP (L8, CONDITION 2): in root mode every gate returns None
    and writes nothing; voided, no-entry-fill and non-finite each log ONE
    WARNING naming the gate; not-diverging (no open divergence row) is the
    ordinary outcome of a quantity- or fee-only write and logs DEBUG only."""
    voided, vfill = seed_trade30(conn, ticker="VOID")
    plant_prefix_fill_price(conn, vfill, T30_BROKER)
    void_trade(conn, voided)
    nofill, _ = seed_trade(conn, ticker="NOF", entry_price=20.0, fills=[],
                           initial_stop=18.0)
    nonfinite, _ = seed_trade(
        conn, ticker="INF", entry_price=30.0,
        fills=[("entry", 2.0, float("inf"), _DT)], initial_stop=28.0,
    )
    agree, _ = seed_trade30(conn, ticker="AGR")
    caplog.set_level(logging.DEBUG, logger=_SYNC_LOGGER)
    for trade_id, gate, level in (
        (voided, "voided", logging.WARNING),
        (nofill, "no_entry_fill", logging.WARNING),
        (nonfinite, "vwap_not_finite", logging.WARNING),
        (agree, "not_diverging", logging.DEBUG),
    ):
        before = dump_tables(conn, AFFECTED_TABLES)
        caplog.clear()
        assert _root(conn, trade_id) is None
        assert dump_tables(conn, AFFECTED_TABLES) == before
        mine = [r for r in caplog.records if r.name == _SYNC_LOGGER]
        warnings = [r for r in mine if r.levelno >= logging.WARNING]
        if level == logging.WARNING:
            assert len(warnings) == 1, gate
            assert gate in warnings[0].getMessage()
            assert f"trade {trade_id}" in warnings[0].getMessage()
        else:
            assert warnings == [], gate
            debugs = [r for r in mine if r.levelno == logging.DEBUG]
            assert len(debugs) == 1
            assert gate in debugs[0].getMessage()


def test_d_chain_two_syncs_from_two_discrepancies_leave_one_head(
    conn: sqlite3.Connection,
) -> None:
    """D-CHAIN-TWO (SF-2 (b), (iv)): a second sync on the same trade, citing
    a DIFFERENT discrepancy, supersedes the first; one head remains."""
    w = build_exit_world(conn)
    first = _exit(conn, w.trade_id, max(w.current_ids))
    plant_prefix_fill_price(conn, w.fill_id, 240.90)
    run = run_recon(conn, orders=[
        buy_order("SN", price=240.90, quantity=T30_QTY)])
    b = a5_rows(conn, trade_id=w.trade_id, run_id=run.run_id)[0][0]
    second = _exit(conn, w.trade_id, b)
    rows = _sync_rows(conn, w.trade_id)
    assert [r[0] for r in rows if r[2] is None] == [second.correction_id]
    by_id = {r[0]: r for r in rows}
    assert by_id[first.correction_id][2] == second.correction_id
    assert by_id[first.correction_id][1] != by_id[second.correction_id][1]
    assert second.prior_sync_head == first.correction_id
    assert first.prior_sync_head is None
    assert entry_price_of(conn, w.trade_id) == 240.9


def test_d_chain_xtrade_a_sync_on_x_never_touches_y(
    conn: sqlite3.Connection,
) -> None:
    """D-CHAIN-XTRADE (SF-2 (iv)): the chain key includes the trade."""
    x = build_exit_world(conn, ticker="XXX")
    x1 = _exit(conn, x.trade_id, max(x.current_ids))
    y = build_exit_world(conn, ticker="YYY")
    y1 = _exit(conn, y.trade_id, max(y.current_ids))
    y_head = conn.execute(
        "SELECT * FROM reconciliation_corrections WHERE correction_id = ?",
        (y1.correction_id,),
    ).fetchone()
    plant_prefix_fill_price(conn, x.fill_id, 240.90)
    run = run_recon(conn, orders=[
        buy_order("XXX", price=240.90, quantity=T30_QTY),
        buy_order("YYY", price=T30_BROKER, quantity=T30_QTY,
                  order_id="ORD-y")])
    b = a5_rows(conn, trade_id=x.trade_id, run_id=run.run_id)[0][0]
    x2 = _exit(conn, x.trade_id, b)
    assert conn.execute(
        "SELECT * FROM reconciliation_corrections WHERE correction_id = ?",
        (y1.correction_id,),
    ).fetchone() == y_head
    assert dict((r[0], r[2]) for r in _sync_rows(conn, x.trade_id)) == {
        x1.correction_id: x2.correction_id, x2.correction_id: None}


@pytest.mark.parametrize(
    ("typed", "fill"),
    [(240.47, 240.476), (10.0, 10.005)],
    ids=["one-tick-over", "float-over-at-print"],
)
def test_d_twin_write_half(conn: sqlite3.Connection, typed: float,
                           fill: float) -> None:
    """D-TWIN-OVER / D-TWIN-SRC (write half): the emitter flags the pair, the
    sync writes the fill's price, and the emitter is quiet after -- the one
    rounding authority closes what it flags."""
    trade_id, _ = seed_trade(
        conn, ticker="TWW", entry_price=typed,
        fills=[("entry", 2.0, fill, _DT)], initial_stop=typed - 5.0,
    )
    run = run_recon(conn)
    rows = a5_rows(conn, trade_id=trade_id, run_id=run.run_id)
    assert len(rows) == 1
    _exit(conn, trade_id, rows[0][0])
    assert entry_price_of(conn, trade_id) == fill
    after = run_recon(conn)
    assert a5_rows(conn, trade_id=trade_id, run_id=after.run_id) == []


def test_d_twin_at_tolerance_exit_refuses_nothing_to_do(
    conn: sqlite3.Connection,
) -> None:
    """D-TWIN-AT (write half): at the tolerance the exit refuses and writes
    nothing."""
    from swing.trades.entry_price_sync import NothingToDo

    trade_id, _ = seed_trade(
        conn, ticker="TWA", entry_price=240.47,
        fills=[("entry", 2.0, 240.475, _DT)], initial_stop=200.0,
    )
    before = dump_tables(conn, AFFECTED_TABLES)
    with pytest.raises(NothingToDo):
        _exit(conn, trade_id, 0)
    assert dump_tables(conn, AFFECTED_TABLES) == before


def test_d_postcond_the_write_is_checked_through_the_shared_predicate(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The in-code postcondition (plan section 1 step 4) consults the SHARED
    A-5 predicate on what was stored: with the predicate forced to "never
    agree" the gate passes, the write happens, and the postcondition raises
    ``RuntimeError`` -- so the caller's rollback leaves nothing written.

    Drives the INNER (the step under test) in a caller-held transaction: the
    outer's anchor check consults the same patched predicate and would refuse
    before the write."""
    import swing.trades.schwab_reconciliation as srx
    from swing.trades.entry_price_sync import _sync_entry_price_inner

    w = build_exit_world(conn)
    anchor = max(w.current_ids)
    before = dump_tables(conn, AFFECTED_TABLES)
    monkeypatch.setattr(srx, "_fills_trades_agree", lambda v, e: False)
    conn.execute("BEGIN IMMEDIATE")
    try:
        with pytest.raises(RuntimeError, match="postcondition"):
            _sync_entry_price_inner(
                conn, trade_id=w.trade_id, discrepancy_id=anchor,
                run_id=_run_of(conn, anchor), applied_by="operator",
                act_correction_id=None, correction_reason="r", mode="exit",
            )
    finally:
        conn.rollback()
    assert dump_tables(conn, AFFECTED_TABLES) == before


# ---------------------------------------------------------------------------
# T4 -- the outer: transaction discipline, the anchor, D73
# ---------------------------------------------------------------------------


def _db_path(conn: sqlite3.Connection) -> str:
    return conn.execute("PRAGMA database_list").fetchone()[2]


def test_d_tx_a_caller_held_transaction_is_rejected(
    conn: sqlite3.Connection,
) -> None:
    """D-TX: the outer REJECTS a caller-held transaction (never joins it)."""
    from swing.trades.reconciliation_auto_correct import (
        CallerHeldTransactionError,
    )

    w = build_exit_world(conn)
    before = dump_tables(conn, AFFECTED_TABLES)
    conn.execute("BEGIN")
    try:
        with pytest.raises(CallerHeldTransactionError):
            _exit(conn, w.trade_id, max(w.current_ids))
    finally:
        conn.rollback()
    assert dump_tables(conn, AFFECTED_TABLES) == before


def test_d_apply_commits_and_a_fresh_connection_sees_it(
    conn: sqlite3.Connection,
) -> None:
    """The outer owns BEGIN IMMEDIATE / COMMIT: after it returns no
    transaction is open, and a FRESH connection reads the write."""
    w = build_exit_world(conn)
    result = _exit(conn, w.trade_id, max(w.current_ids))
    assert not conn.in_transaction
    fresh = sqlite3.connect(_db_path(conn))
    try:
        assert fresh.execute(
            "SELECT entry_price FROM trades WHERE id = ?", (w.trade_id,),
        ).fetchone()[0] == 240.7
        assert fresh.execute(
            "SELECT COUNT(*) FROM reconciliation_corrections "
            "WHERE correction_id = ?", (result.correction_id,),
        ).fetchone()[0] == 1
    finally:
        fresh.close()


def test_d_reason_required(conn: sqlite3.Connection) -> None:
    from swing.trades.entry_price_sync import ReasonRequired

    w = build_exit_world(conn)
    before = dump_tables(conn, AFFECTED_TABLES)
    with pytest.raises(ReasonRequired):
        _exit(conn, w.trade_id, max(w.current_ids), reason="   ")
    assert dump_tables(conn, AFFECTED_TABLES) == before


_NEXT_RUN = ("the next reconciliation run produces one: swing schwab fetch "
             "--orders, or the nightly pipeline")


@pytest.mark.parametrize("case", [
    "missing", "other_trade", "non_divergence", "resolved", "stale",
])
def test_d_anchor_every_refusal_shape_writes_nothing(
    conn: sqlite3.Connection, case: str,
) -> None:
    """D-ANCHOR (C-4 (B); L15): the anchor must be an OPEN divergence row of
    THIS trade that THIS write answers. Each refusal writes nothing and names
    the candidates and the exact apply command."""
    from swing.trades.entry_price_sync import AnchorRefused
    from swing.trades.reconciliation import resolve_discrepancy

    other = build_exit_world(conn, ticker="OTH")
    w = build_exit_world(conn)
    if case == "resolved":
        resolve_discrepancy(
            conn, discrepancy_id=w.current_ids[0],
            resolution="journal_corrected", resolution_reason="fixture",
        )
    anchor = {
        "missing": None,
        "other_trade": other.current_ids[0],
        "non_divergence": w.stop_id,
        "resolved": w.current_ids[0],
        "stale": w.stale_id,
    }[case]
    before = dump_tables(conn, AFFECTED_TABLES)
    with pytest.raises(AnchorRefused) as ei:
        _exit(conn, w.trade_id, anchor)
    assert dump_tables(conn, AFFECTED_TABLES) == before
    msg = str(ei.value)
    newest = max(w.current_ids)
    assert (f"swing journal sync-entry-price {w.trade_id} --discrepancy-id "
            f"{newest} --reason") in msg
    if case == "stale":
        assert "recorded VWAP 240.6 != written 240.7" in msg
        assert (f"swing journal discrepancy resolve {w.stale_id} "
                "--resolution journal_corrected --reason") in msg


def test_d_anchor_no_open_divergence_row_names_what_produces_one(
    conn: sqlite3.Connection,
) -> None:
    """D-ANCHOR (C-4 (B)): a diverging trade with NO open divergence row yet
    is refused with the instrument that produces one."""
    from swing.trades.entry_price_sync import AnchorRefused

    trade_id, fill_id = seed_trade30(conn)
    plant_prefix_fill_price(conn, fill_id, T30_BROKER)
    before = dump_tables(conn, AFFECTED_TABLES)
    with pytest.raises(AnchorRefused, match=_NEXT_RUN):
        _exit(conn, trade_id, None)
    assert dump_tables(conn, AFFECTED_TABLES) == before


def _d73_world(conn: sqlite3.Connection, planted: BaseException):
    from tests._22f_proxies import FailingVerbsConn

    w = build_exit_world(conn)
    proxy = FailingVerbsConn(
        conn, fail_sql_prefix="UPDATE trades SET entry_price",
        raise_on_sql=planted, fail_rollback=True,
    )
    return w, proxy


def test_d_d73_a_an_interrupt_wins_over_a_failed_rollback(
    conn: sqlite3.Connection, caplog: pytest.LogCaptureFixture,
) -> None:
    """D-D73-a: an interrupt in flight AND a failing rollback -> the raised
    object IS the interrupt, its ``__cause__`` the rollback failure, and ONE
    ERROR record names both and the discard."""
    planted = KeyboardInterrupt("planted interrupt at the UPDATE")
    w, proxy = _d73_world(conn, planted)
    caplog.set_level(logging.ERROR, logger=_SYNC_LOGGER)
    try:
        with pytest.raises(KeyboardInterrupt) as ei:
            _exit(proxy, w.trade_id, max(w.current_ids))
    finally:
        conn.rollback()
    assert ei.value is planted
    assert isinstance(ei.value.__cause__, sqlite3.OperationalError)
    assert proxy.calls["failed_sql"] == 1
    assert proxy.calls["rollback"] >= 1
    errors = [r for r in caplog.records
              if r.name == _SYNC_LOGGER and r.levelno >= logging.ERROR]
    assert len(errors) == 1
    text = errors[0].getMessage()
    assert "planted interrupt at the UPDATE" in text
    assert "cannot rollback" in text
    assert "DISCARDED" in text


def test_d_d73_b_an_ordinary_error_keeps_the_s_d39_branch(
    conn: sqlite3.Connection,
) -> None:
    """D-D73-b (the boundary twin): an ordinary error in flight -> the
    rollback failure propagates, chained from it (unchanged S-D39)."""
    planted = ValueError("planted ordinary error at the UPDATE")
    w, proxy = _d73_world(conn, planted)
    try:
        with pytest.raises(sqlite3.OperationalError) as ei:
            _exit(proxy, w.trade_id, max(w.current_ids))
    finally:
        conn.rollback()
    assert ei.value.__cause__ is planted


def test_d_d73_c_the_interrupt_escapes_an_outer_except_exception(
    conn: sqlite3.Connection,
) -> None:
    """D-D73-c: case (a) under an outer ``except Exception`` is NOT caught --
    the operator's stop signal never wears an OperationalError."""
    planted = KeyboardInterrupt("planted interrupt at the UPDATE")
    w, proxy = _d73_world(conn, planted)
    caught: list[BaseException] = []
    try:
        with pytest.raises(KeyboardInterrupt):
            try:
                _exit(proxy, w.trade_id, max(w.current_ids))
            except Exception as exc:  # noqa: BLE001 -- the assertion target
                caught.append(exc)
    finally:
        conn.rollback()
    assert caught == []
