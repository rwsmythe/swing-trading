"""D113 -- ``trades.entry_price`` follows the entry fills (the service half).

Plan ``docs/superpowers/plans/2026-12-12-d113-entry-price-sync.md``:
T1 (the one shared A-5 predicate), T2 (the read-only view and the typed
refusals), T3 (the caller-tx inner writer and its chain), T4 (the own-tx
outer). Fixtures follow plan section 4 (``tests/trades/_d113_fixtures.py``).

Every import of a D113 symbol sits INSIDE its test, so the pre-fix red is a
per-test ``ImportError`` rather than a collection error for the module.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from swing.data.db import ensure_schema
from tests.trades._d113_fixtures import (
    T30_BROKER,
    T30_QTY,
    a5_rows,
    build_exit_world,
    buy_order,
    emit_via_production_emit,
    entry_price_of,
    plant_prefix_fill_price,
    run_recon,
    seed_trade,
    seed_trade30,
    void_trade,
)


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
