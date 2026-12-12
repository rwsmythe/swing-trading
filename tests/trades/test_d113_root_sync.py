"""D113 T7 -- the five entry-fill corrector paths call the one sync (C-1 (B)).

Plan ``docs/superpowers/plans/2026-12-12-d113-entry-price-sync.md`` T7: each
corrector that writes an ENTRY fill's price (R1 tier-1, R2 tier-3, R3 the
single-field tier-2 handler, R4 the multi-field tier-2 handler, R5 the split)
calls ``_sync_entry_price_inner`` in ROOT mode inside its own transaction or
savepoint, citing ITS OWN discrepancy, run and correction row (C-1 (iv);
R1-01). Every act is driven through its REAL entry point, and the real A-5
emitter decides afterwards (C-1 (i), a closure test, not a roster).

Fixtures follow plan section 4: trades and fills in the production INSERT
shape; discrepancies ONLY from the real emitters and the production stamper;
correction rows ONLY from the real correctors.

Every import of a D113 symbol sits INSIDE its test, so the pre-fix red is a
per-test failure rather than a collection error for the module.
"""
from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from swing.data.db import ensure_schema
from tests.trades._d113_fixtures import (
    T30_BROKER,
    T30_FILL_DT,
    T30_QTY,
    a5_rows,
    build_exit_world,
    buy_order,
    corrections_of,
    correction_count,
    entry_price_of,
    fill_price_of,
    fresh_a5_count,
    mark_rows,
    pending_on_fill,
    run_recon,
    sandbox_mismatch,
    seed_trade,
    seed_trade30,
    sell_order,
)

_SYNC_LOGGER = "swing.trades.entry_price_sync"
_RECON_LOGGER = "swing.trades.schwab_reconciliation"
_SPLIT_DT1 = "2026-12-02T14:35:00"
_SPLIT_DT2 = "2026-12-02T14:35:30"
_SPLIT = [{"qty": 1.0, "price": 240.60, "fill_datetime": _SPLIT_DT1},
          {"qty": 1.0, "price": 240.80, "fill_datetime": _SPLIT_DT2}]


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    return ensure_schema(tmp_path / "test.db")


# ---------------------------------------------------------------------------
# Readers and drivers
# ---------------------------------------------------------------------------


def _row(conn: sqlite3.Connection, correction_id: int) -> dict[str, Any]:
    cur = conn.execute(
        "SELECT * FROM reconciliation_corrections WHERE correction_id = ?",
        (correction_id,))
    names = [d[0] for d in cur.description]
    return dict(zip(names, cur.fetchone(), strict=True))


def _max_cid(conn: sqlite3.Connection) -> int:
    return conn.execute(
        "SELECT COALESCE(MAX(correction_id), 0) FROM reconciliation_corrections",
    ).fetchone()[0]


def _mismatch_of(conn: sqlite3.Connection, run_id: int, fill_id: int) -> int:
    (did,) = conn.execute(
        "SELECT discrepancy_id FROM reconciliation_discrepancies "
        "WHERE run_id = ? AND fill_id = ? "
        "AND discrepancy_type = 'entry_price_mismatch'", (run_id, fill_id),
    ).fetchone()
    return int(did)


def _resolution(conn: sqlite3.Connection, discrepancy_id: int) -> str:
    return conn.execute(
        "SELECT resolution FROM reconciliation_discrepancies "
        "WHERE discrepancy_id = ?", (discrepancy_id,),
    ).fetchone()[0]


def _assert_sync_row(conn: sqlite3.Connection, sync_id: int, *, trade_id: int,
                     discrepancy_id: int, run_id: int, act_id: int | None,
                     applied_by: str, pre: float, applied: float) -> dict:
    """The sync row's shape (plan section 1) and its three citations
    (R1-01): the act's discrepancy, run and correction row."""
    r = _row(conn, sync_id)
    assert (r["affected_table"], r["affected_row_id"], r["field_name"]) == (
        "trades", trade_id, "entry_price")
    assert (r["discrepancy_id"], r["reconciliation_run_id"]) == (
        discrepancy_id, run_id)
    source = json.loads(r["source_canonical_value_json"])
    assert source["act_correction_id"] == act_id
    if applied_by == "auto":
        assert (r["correction_action"], r["correction_choice"],
                r["applied_by"]) == ("auto_applied", None, "auto")
    else:
        assert (r["correction_action"], r["correction_choice"],
                r["applied_by"]) == ("operator_resolved_ambiguity",
                                     "sync_entry_price", "operator")
    assert r["operator_truth_value_json"] is None
    assert json.loads(r["pre_correction_value_json"]) == {"entry_price": pre}
    assert json.loads(r["applied_value_json"]) == {"entry_price": applied}
    return r


def _tier1_via_pivot(conn: sqlite3.Connection, *, ticker: str = "SN"
                     ) -> dict[str, int]:
    """The trade-30 shape, then ONE real reconciliation run whose FILLED BUY
    carries the broker's 240.70: the pivot's tier-1 corrects the entry
    fill. Returns the ids the assertions need."""
    trade_id, fill_id = seed_trade30(conn, ticker=ticker)
    run = run_recon(conn, orders=[
        buy_order(ticker, price=T30_BROKER, quantity=T30_QTY)])
    did = _mismatch_of(conn, run.run_id, fill_id)
    return {"trade_id": trade_id, "fill_id": fill_id, "run_id": run.run_id,
            "discrepancy_id": did}


def _tier1_via_public(conn: sqlite3.Connection, *, ticker: str = "PUB"
                      ) -> dict[str, int]:
    """The same act through the public ``apply_tier1_correction`` (the
    backfill Pass-1 entry point) on the real emitter's unresolved mismatch,
    with the classifier's tier-1 shape."""
    from swing.trades.reconciliation_auto_correct import apply_tier1_correction
    from swing.trades.reconciliation_classifier import ClassificationResult

    trade_id, fill_id = seed_trade30(conn, ticker=ticker)
    did, run_id = sandbox_mismatch(conn, ticker=ticker, fill_id=fill_id,
                                   order_price=T30_BROKER)
    result = apply_tier1_correction(
        conn, discrepancy_id=did,
        classification=ClassificationResult(
            tier=1, ambiguity_kind=None,
            correction_target={"price": T30_BROKER},
            correction_reason="D113 fixture: tier-1 execution-grain price"),
    )
    return {"trade_id": trade_id, "fill_id": fill_id, "run_id": run_id,
            "discrepancy_id": did, "act_id": int(result.correction_id)}


def _fill_row_of(conn: sqlite3.Connection, discrepancy_id: int) -> int:
    rows = [c for c in corrections_of(conn, discrepancy_id)
            if c.affected_table == "fills"]
    assert len(rows) == 1, rows
    return int(rows[0].correction_id)


def _the_sync_row(conn: sqlite3.Connection, discrepancy_id: int) -> int:
    rows = [c for c in corrections_of(conn, discrepancy_id)
            if (c.affected_table, c.field_name) == ("trades", "entry_price")]
    assert len(rows) == 1, rows
    return int(rows[0].correction_id)


def _recipe_classifier(monkeypatch: pytest.MonkeyPatch, fill_id: int,
                       payload: list[dict]) -> None:
    """The multi-leg auto-redirect recipe for ONE fill's
    ``unmatched_open_fill`` (the ``test_pivot_loop_auto_redirect_dispatch``
    technique: the initial pivot cannot emit the recipe itself); every other
    discrepancy goes to the real classifier."""
    import swing.trades.schwab_reconciliation as srx
    from swing.trades.reconciliation_classifier import ClassificationResult

    real = srx.classify_discrepancy
    recipe = {
        "choice_code": "split_into_partials",
        "resolved_by": "auto_tier1_multi_leg",
        "applied_by_override": "auto",
        "correction_action_override": "auto_applied",
        "payload": payload,
    }

    def fake(disc: Any, **kwargs: Any) -> Any:
        if (disc.discrepancy_type == "unmatched_open_fill"
                and disc.fill_id == fill_id):
            return ClassificationResult(
                tier=2, ambiguity_kind="multi_partial_vs_consolidated",
                correction_target=None,
                correction_reason="D113 fixture: Schwab returned 2 partials",
                candidate_choices=None, auto_redirect_recipe=recipe)
        return real(disc, **kwargs)

    monkeypatch.setattr(srx, "classify_discrepancy", fake)


def _split_auto(conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch,
                *, ticker: str = "AUT") -> dict[str, int]:
    """R5-AUTO: the trade-30 shape; ONE real run with NO Schwab order, so the
    real emitter writes the fill's ``unmatched_open_fill``, and the pivot's
    auto-redirect splits it 1 @ 240.60 + 1 @ 240.80."""
    trade_id, fill_id = seed_trade30(conn, ticker=ticker)
    with monkeypatch.context() as m:
        _recipe_classifier(m, fill_id, _SPLIT)
        run = run_recon(conn)
    # Keyed on the TRADE: the split DELETES the original fill, and the
    # discrepancy's fill_id FK is ON DELETE SET NULL (0035:81).
    (did,) = conn.execute(
        "SELECT discrepancy_id FROM reconciliation_discrepancies "
        "WHERE run_id = ? AND trade_id = ? "
        "AND discrepancy_type = 'unmatched_open_fill'", (run.run_id, trade_id),
    ).fetchone()
    anchors = [c.correction_id for c in corrections_of(conn, did)
               if c.field_name == "__delete__"]
    assert len(anchors) == 1, anchors
    return {"trade_id": trade_id, "fill_id": fill_id, "run_id": run.run_id,
            "discrepancy_id": int(did), "act_id": int(anchors[0])}


def _spy_inner(monkeypatch: pytest.MonkeyPatch) -> list:
    """Wrap ``_sync_entry_price_inner`` at its lookup site (the helper
    imports it function-locally, at call time); records (kwargs, result)."""
    import swing.trades.entry_price_sync as eps

    calls: list = []
    real = eps._sync_entry_price_inner

    def spy(*args: Any, **kwargs: Any) -> Any:
        result = real(*args, **kwargs)
        calls.append((kwargs, result))
        return result

    monkeypatch.setattr(eps, "_sync_entry_price_inner", spy)
    return calls


# ---------------------------------------------------------------------------
# R1 -- the tier-1 (pivot and public)
# ---------------------------------------------------------------------------


def test_d_r1_pivot_the_trade30_shape_moves_entry_price_and_a5_is_quiet(
    conn: sqlite3.Connection,
) -> None:
    """D-R1-PIVOT (brief section 4 bullet 1): the trade-30 shape. Post-fix
    the tier-1 on the entry fill moves ``trades.entry_price`` to 240.7 inside
    the same savepoint, the discrepancy carries TWO correction rows, and the
    next run's A-5 emits nothing. Pre-fix: (240.47, one fills row, 1)."""
    w = _tier1_via_pivot(conn)
    rows = corrections_of(conn, w["discrepancy_id"])
    observed = (entry_price_of(conn, w["trade_id"]),
                [(c.affected_table, c.field_name) for c in rows],
                fresh_a5_count(conn, w["trade_id"]))
    assert observed == (240.7, [("fills", "price"), ("trades", "entry_price")],
                        0)
    assert fill_price_of(conn, w["fill_id"]) == 240.7
    fill_row = _fill_row_of(conn, w["discrepancy_id"])
    sync = _assert_sync_row(
        conn, _the_sync_row(conn, w["discrepancy_id"]),
        trade_id=w["trade_id"], discrepancy_id=w["discrepancy_id"],
        run_id=w["run_id"], act_id=fill_row, applied_by="auto",
        pre=240.47, applied=240.7)
    assert sync["correction_reason"].startswith(
        f"D113 sync after correction {fill_row} of an entry fill on trade "
        f"{w['trade_id']} (discrepancy {w['discrepancy_id']})")
    assert "seam " in sync["correction_reason"]
    assert _resolution(conn, w["discrepancy_id"]) == (
        "auto_corrected_from_schwab")


def test_d_r1_public_apply_tier1_correction_moves_entry_price(
    conn: sqlite3.Connection,
) -> None:
    """D-R1-PUBLIC: the same act through the public ``apply_tier1_correction``
    (the backfill Pass-1 entry point). Its returned ``CorrectionResult`` still
    names the ACT's row (section 7 row 14)."""
    w = _tier1_via_public(conn)
    assert w["act_id"] == _fill_row_of(conn, w["discrepancy_id"])
    assert entry_price_of(conn, w["trade_id"]) == 240.7
    _assert_sync_row(
        conn, _the_sync_row(conn, w["discrepancy_id"]),
        trade_id=w["trade_id"], discrepancy_id=w["discrepancy_id"],
        run_id=w["run_id"], act_id=w["act_id"], applied_by="auto",
        pre=240.47, applied=240.7)
    assert fresh_a5_count(conn, w["trade_id"]) == 0


# ---------------------------------------------------------------------------
# R2 -- the tier-3 override of the entry fill's correction (and SF-2 (i))
# ---------------------------------------------------------------------------


def test_d_r2_tier3_restore_moves_entry_price_back_and_chains_the_syncs(
    conn: sqlite3.Connection,
) -> None:
    """D-R2 (C-1 (iv) as clarified; the D25 restore shape; L-CHARC-R1's row
    shape): after D-R1-PUBLIC, a tier-3 override of the fill row back to
    240.47 moves ``entry_price`` back; the new sync row S2 is the operator
    shape, cites the tier-3 TARGET's discrepancy and run and the tier-3 row
    as its act; S1 is superseded by S2 (SF-2)."""
    from swing.trades.reconciliation_auto_correct import apply_tier3_override

    w = _tier1_via_public(conn)
    s1 = _the_sync_row(conn, w["discrepancy_id"])
    res = apply_tier3_override(
        conn, correction_id=w["act_id"],
        operator_truth_value={"price": 240.47}, operator_reason="restore")
    assert fill_price_of(conn, w["fill_id"]) == 240.47
    assert entry_price_of(conn, w["trade_id"]) == 240.47
    heads = [c for c in mark_rows(conn, w["trade_id"]) if c != s1]
    assert len(heads) == 1
    s2 = heads[0]
    _assert_sync_row(
        conn, s2, trade_id=w["trade_id"], discrepancy_id=w["discrepancy_id"],
        run_id=w["run_id"], act_id=res.correction_id, applied_by="operator",
        pre=240.7, applied=240.47)
    assert _row(conn, s1)["superseded_by_correction_id"] == s2
    assert _row(conn, s2)["superseded_by_correction_id"] is None
    assert res.affected_table == "fills"  # the handler returns the ACT
    assert fresh_a5_count(conn, w["trade_id"]) == 0


def test_d_chain_key_no_pointer_crosses_the_identity_mark(
    conn: sqlite3.Connection,
) -> None:
    """D-CHAIN-KEY (SF-2 (i)): after D-R2's sequence, every superseded row
    and its successor either BOTH carry the identity mark or NEITHER does:
    the fill rows chain F1 -> T3, the sync rows chain S1 -> S2."""
    from swing.trades.reconciliation_auto_correct import apply_tier3_override

    w = _tier1_via_public(conn)
    s1 = _the_sync_row(conn, w["discrepancy_id"])
    t3 = apply_tier3_override(
        conn, correction_id=w["act_id"],
        operator_truth_value={"price": 240.47},
        operator_reason="restore").correction_id
    (s2,) = [c for c in mark_rows(conn, w["trade_id"]) if c != s1]
    links = conn.execute(
        "SELECT correction_id, superseded_by_correction_id FROM "
        "reconciliation_corrections WHERE superseded_by_correction_id "
        "IS NOT NULL ORDER BY correction_id").fetchall()
    assert dict(links) == {w["act_id"]: t3, s1: s2}

    def marked(cid: int) -> bool:
        r = _row(conn, cid)
        return (r["affected_table"], r["field_name"]) == (
            "trades", "entry_price")

    for row, successor in links:
        assert marked(row) == marked(successor), (row, successor)


# ---------------------------------------------------------------------------
# R3 / R4 -- the tier-2 single- and multi-field handlers
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "choice"),
    [("multi_partial_vs_consolidated", "consolidate_using_operator_vwap"),
     ("unknown_schwab_subtype", "operator_truth")],
    ids=["D-R3-single-field", "D-R4-multi-field"],
)
def test_d_r3_r4_tier2_on_the_entry_fill_moves_entry_price(
    conn: sqlite3.Connection, kind: str, choice: str,
) -> None:
    """D-R3 / D-R4: a tier-2 price write on a pending discrepancy of the
    entry fill (the real emitter + the production stamper) -> the sync
    follows, citing the act's discrepancy, run and row."""
    from swing.trades.reconciliation_auto_correct import apply_tier2_resolution

    trade_id, fill_id = seed_trade30(conn, ticker="TW2")
    did, run_id = pending_on_fill(conn, ticker="TW2", fill_id=fill_id,
                                  order_price=T30_BROKER, kind=kind)
    res = apply_tier2_resolution(
        conn, discrepancy_id=did, choice_code=choice,
        operator_custom_payload={"price": T30_BROKER}, operator_reason="r")
    assert entry_price_of(conn, trade_id) == 240.7
    _assert_sync_row(
        conn, _the_sync_row(conn, did), trade_id=trade_id,
        discrepancy_id=did, run_id=run_id, act_id=res.correction_id,
        applied_by="operator", pre=240.47, applied=240.7)
    assert res.affected_table == "fills"
    assert fresh_a5_count(conn, trade_id) == 0


# ---------------------------------------------------------------------------
# R5 -- the split (operator and the multi-leg auto-redirect)
# ---------------------------------------------------------------------------


def test_d_r5_op_split_of_the_entry_fill_stores_the_raw_vwap(
    conn: sqlite3.Connection,
) -> None:
    """D-R5-OP: an operator ``split_into_partials`` of the typed entry fill
    (2 @ 240.47) into 1 @ 240.60 + 1 @ 240.80 -> two entry fills whose VWAP
    is 240.7 in float; the sync stores the raw VWAP and names the split's
    ANCHOR as its act; ``current_avg_cost`` stays the first fill's 240.6
    (L1, pinned)."""
    from swing.trades.reconciliation_auto_correct import apply_tier2_resolution

    trade_id, fill_id = seed_trade30(conn, ticker="SPL")
    did, run_id = pending_on_fill(
        conn, ticker="SPL", fill_id=fill_id, order_price=T30_BROKER,
        kind="multi_partial_vs_consolidated")
    res = apply_tier2_resolution(
        conn, discrepancy_id=did, choice_code="split_into_partials",
        operator_custom_payload=_SPLIT, operator_reason="r")
    anchor = _row(conn, res.correction_id)
    assert anchor["field_name"] == "__delete__"
    assert anchor["correction_set_id"] == res.correction_id
    assert entry_price_of(conn, trade_id) == 240.7
    sync = _assert_sync_row(
        conn, _the_sync_row(conn, did), trade_id=trade_id,
        discrepancy_id=did, run_id=run_id, act_id=res.correction_id,
        applied_by="operator", pre=240.47, applied=240.7)
    assert json.loads(sync["source_canonical_value_json"])["stored_rule"] == (
        "raw_vwap")
    assert conn.execute(
        "SELECT current_avg_cost FROM trades WHERE id = ?", (trade_id,),
    ).fetchone()[0] == 240.6
    assert fresh_a5_count(conn, trade_id) == 0


def test_d_r5_auto_the_multi_leg_auto_redirect_syncs_as_auto(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-R5-AUTO: the multi-leg auto-redirect through the pivot on an ENTRY
    fill -> the sync row is the AUTO shape and names the split's anchor."""
    w = _split_auto(conn, monkeypatch)
    assert entry_price_of(conn, w["trade_id"]) == 240.7
    _assert_sync_row(
        conn, _the_sync_row(conn, w["discrepancy_id"]),
        trade_id=w["trade_id"], discrepancy_id=w["discrepancy_id"],
        run_id=w["run_id"], act_id=w["act_id"], applied_by="auto",
        pre=240.47, applied=240.7)
    assert fresh_a5_count(conn, w["trade_id"]) == 0


# ---------------------------------------------------------------------------
# D-MARK -- the identity mark over the five root paths and the exit
# ---------------------------------------------------------------------------


def _mark_r1(conn: sqlite3.Connection, mp: pytest.MonkeyPatch):
    before = _max_cid(conn)
    w = _tier1_via_pivot(conn, ticker="MK1")
    return before, _fill_row_of(conn, w["discrepancy_id"]), "auto"


def _mark_r2(conn: sqlite3.Connection, mp: pytest.MonkeyPatch):
    from swing.trades.reconciliation_auto_correct import apply_tier3_override
    w = _tier1_via_public(conn, ticker="MK2")
    before = _max_cid(conn)
    res = apply_tier3_override(conn, correction_id=w["act_id"],
                               operator_truth_value={"price": 240.47},
                               operator_reason="r")
    return before, res.correction_id, "operator"


def _mark_tier2(kind: str, choice: str, payload: Any, ticker: str):
    def drive(conn: sqlite3.Connection, mp: pytest.MonkeyPatch):
        from swing.trades.reconciliation_auto_correct import (
            apply_tier2_resolution,
        )
        _trade_id, fill_id = seed_trade30(conn, ticker=ticker)
        did, _run = pending_on_fill(conn, ticker=ticker, fill_id=fill_id,
                                    order_price=T30_BROKER, kind=kind)
        before = _max_cid(conn)
        res = apply_tier2_resolution(
            conn, discrepancy_id=did, choice_code=choice,
            operator_custom_payload=payload, operator_reason="r")
        return before, res.correction_id, "operator"
    return drive


def _mark_r5_auto(conn: sqlite3.Connection, mp: pytest.MonkeyPatch):
    before = _max_cid(conn)
    w = _split_auto(conn, mp, ticker="MK6")
    return before, w["act_id"], "auto"


def _mark_exit(conn: sqlite3.Connection, mp: pytest.MonkeyPatch):
    from swing.trades.entry_price_sync import sync_entry_price
    w = build_exit_world(conn, ticker="MK7")
    before = _max_cid(conn)
    sync_entry_price(conn, trade_id=w.trade_id,
                     discrepancy_id=max(w.current_ids), reason="r")
    return before, None, "operator"


@pytest.mark.parametrize(
    "drive",
    [_mark_r1, _mark_r2,
     _mark_tier2("multi_partial_vs_consolidated",
                 "consolidate_using_operator_vwap", {"price": T30_BROKER},
                 "MK3"),
     _mark_tier2("unknown_schwab_subtype", "operator_truth",
                 {"price": T30_BROKER}, "MK4"),
     _mark_tier2("multi_partial_vs_consolidated", "split_into_partials",
                 _SPLIT, "MK5"),
     _mark_r5_auto, _mark_exit],
    ids=["R1-pivot", "R2-tier3", "R3-single", "R4-multi", "R5-split-op",
         "R5-split-auto", "exit"],
)
def test_d_mark_the_identity_mark_selects_exactly_the_sync_rows(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch, drive: Any,
) -> None:
    """D-MARK (L-CHARC-R1, R1-02 condition 2): over the five root paths and
    the exit, (1) exactly ONE new row carries the mark and it is the sync
    row (its source names the act's row, or null on the exit); (2) its
    lifecycle triple is the auto or the operator shape; (3) table-wide the
    mark selects exactly the rows the sync wrote, and the SQL negation
    section 7's readers use selects exactly the rest."""
    before, act_id, applied_by = drive(conn, monkeypatch)
    new = conn.execute(
        "SELECT correction_id, affected_table, field_name, correction_action, "
        "correction_choice, applied_by, source_canonical_value_json FROM "
        "reconciliation_corrections WHERE correction_id > ? "
        "ORDER BY correction_id", (before,)).fetchall()
    marked = [r for r in new if (r[1], r[2]) == ("trades", "entry_price")]
    assert len(marked) == 1, new
    (cid, _t, _f, action, choice, by, src) = marked[0]
    source = json.loads(src)
    assert "stored_rule" in source
    assert source["act_correction_id"] == act_id
    assert [r[1] for r in new if r[0] != cid] == (
        ["fills"] * (len(new) - 1))
    if applied_by == "auto":
        assert (action, choice, by) == ("auto_applied", None, "auto")
    else:
        assert (action, choice, by) == (
            "operator_resolved_ambiguity", "sync_entry_price", "operator")
    every = conn.execute(
        "SELECT correction_id, source_canonical_value_json FROM "
        "reconciliation_corrections ORDER BY correction_id").fetchall()

    def written_by_the_sync(src_json: str | None) -> bool:
        try:
            s = json.loads(src_json or "")
        except ValueError:
            return False
        return (isinstance(s, dict) and "stored_rule" in s
                and "act_correction_id" in s)

    sync_ids = [c for c, s in every if written_by_the_sync(s)]
    assert mark_rows(conn) == sync_ids
    rest = [int(r[0]) for r in conn.execute(
        "SELECT correction_id FROM reconciliation_corrections WHERE NOT "
        "(affected_table = 'trades' AND field_name = 'entry_price') "
        "ORDER BY correction_id").fetchall()]
    assert rest == [c for c, _s in every if c not in sync_ids]


# ---------------------------------------------------------------------------
# The fire condition is a closure property, not a field roster
# ---------------------------------------------------------------------------


def test_d_exitfill_noop_a_tier1_on_an_exit_fill_never_reaches_the_sync(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-EXITFILL-NOOP: a tier-1 on an EXIT fill's price writes no sync row
    and never CALLS the writer (an implementation firing on every fill
    write would call it, and return None at the not-diverging gate)."""
    calls = _spy_inner(monkeypatch)
    trade_id, fids = seed_trade(
        conn, ticker="EXF", entry_price=240.47,
        fills=[("entry", T30_QTY, 240.47, T30_FILL_DT),
               ("trim", 1.0, 250.00, "2026-12-05T15:00:00")],
        initial_stop=202.50,
    )
    run_recon(conn, orders=[
        buy_order("EXF", price=240.47, quantity=T30_QTY),
        sell_order("EXF", price=251.00, quantity=1.0,
                   time="2026-12-05T15:00:00.000Z")])
    assert fill_price_of(conn, fids[1]) == 251.0  # the tier-1 fired
    assert calls == []
    assert mark_rows(conn) == []
    assert entry_price_of(conn, trade_id) == 240.47


def test_d_qty_noop_a_quantity_only_write_reaches_the_gate_and_writes_none(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """D-QTY-NOOP: a tier-2 ``operator_truth {"quantity": 3.0}`` on a SINGLE
    entry fill -> the sync IS called (the fill is an entry fill) and returns
    None at the not-diverging gate (the VWAP did not move): no row, DEBUG
    only (CONDITION 2)."""
    from swing.trades.reconciliation_auto_correct import apply_tier2_resolution

    trade_id, fill_id = seed_trade30(conn, ticker="QTY")
    did, _run = pending_on_fill(conn, ticker="QTY", fill_id=fill_id,
                                order_price=T30_BROKER,
                                kind="unknown_schwab_subtype")
    calls = _spy_inner(monkeypatch)
    caplog.set_level(logging.DEBUG, logger=_SYNC_LOGGER)
    apply_tier2_resolution(
        conn, discrepancy_id=did, choice_code="operator_truth",
        operator_custom_payload={"quantity": 3.0}, operator_reason="r")
    assert conn.execute("SELECT quantity FROM fills WHERE fill_id = ?",
                        (fill_id,)).fetchone()[0] == 3.0
    assert [r for _k, r in calls] == [None]
    assert mark_rows(conn) == []
    assert entry_price_of(conn, trade_id) == 240.47
    mine = [r for r in caplog.records if r.name == _SYNC_LOGGER]
    assert [r for r in mine if r.levelno >= logging.WARNING] == []
    assert any("not_diverging" in r.getMessage() for r in mine
               if r.levelno == logging.DEBUG)


def test_d_sandbox_the_tier1_short_circuit_still_writes_nothing(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-SANDBOX (C-1 (iii)): under ``environment='sandbox'`` the tier-1 inner
    returns before any write, so the sync is never reached."""
    calls = _spy_inner(monkeypatch)
    trade_id, fill_id = seed_trade30(conn, ticker="SBX")
    run = run_recon(conn, orders=[
        buy_order("SBX", price=T30_BROKER, quantity=T30_QTY)],
        environment="sandbox")
    assert (fill_price_of(conn, fill_id), entry_price_of(conn, trade_id),
            correction_count(conn)) == (240.47, 240.47, 0)
    assert a5_rows(conn, trade_id=trade_id, run_id=run.run_id) == []
    assert calls == []


# ---------------------------------------------------------------------------
# CONDITION 1 -- the act and its sync are atomic; a root RAISE is a failed
# tier-1, recorded exactly as one is today
# ---------------------------------------------------------------------------


def _root_raise_run(db: Path, monkeypatch: pytest.MonkeyPatch,
                    caplog: pytest.LogCaptureFixture, target: str
                    ) -> dict[str, Any]:
    """Trade A (the trade-30 shape, its broker order at 240.70) and trade B
    (an entry fill with NO Schwab order, so the same run emits B's
    ``unmatched_open_fill`` AFTER A's mismatch). ``target`` names the
    function patched to raise. One run; the observables a failed tier-1
    leaves, read back."""
    conn = ensure_schema(db)
    a_tid, a_fid = seed_trade30(conn, ticker="SN")
    # B's ticker sorts AFTER A's: the matcher walks `list_open_trades`, which
    # orders by (entry_date, ticker), so B's row is emitted after A's.
    _b_tid, b_fids = seed_trade(
        conn, ticker="ZZB", entry_price=50.0,
        fills=[("entry", 3.0, 50.0, T30_FILL_DT)], initial_stop=45.0)

    def boom(*_a: Any, **_k: Any) -> Any:
        raise RuntimeError("D113 planted failure")

    module, name = target.rsplit(".", 1)
    caplog.clear()
    with monkeypatch.context() as m:
        m.setattr(module + "." + name, boom)
        run = run_recon(conn, orders=[
            buy_order("SN", price=T30_BROKER, quantity=T30_QTY)])
    a_did = _mismatch_of(conn, run.run_id, a_fid)
    (b_did,) = conn.execute(
        "SELECT discrepancy_id FROM reconciliation_discrepancies "
        "WHERE run_id = ? AND fill_id = ? "
        "AND discrepancy_type = 'unmatched_open_fill'",
        (run.run_id, b_fids[0])).fetchone()
    summary = json.loads(run.summary_json)
    observed = {
        "a_before_b": a_did < b_did,
        "a_resolution": _resolution(conn, a_did),
        "b_resolution": _resolution(conn, b_did),
        "counters": {k: summary.get(k) for k in (
            "tier1_applied_count", "tier2_pending_count",
            "tier_errored_count")},
        "a_fill": fill_price_of(conn, a_fid),
        "a_entry_price": entry_price_of(conn, a_tid),
        "corrections": correction_count(conn),
        "state": run.state,
        "warnings": [r.getMessage() for r in caplog.records
                     if r.name == _RECON_LOGGER
                     and r.levelno == logging.WARNING
                     and r.getMessage().startswith(
                         "classifier or apply exception")],
        "a_did": a_did,
    }
    conn.close()
    return observed


def test_d_root_raise_fails_the_act_atomically_and_records_a_failed_tier1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """D-ROOT-RAISE (L-CHARC-PLAN CONDITION 1): ``_sync_entry_price_inner``
    patched to raise at its lookup site -> the tier-1's own fill correction
    rolls back with it (fill and entry_price 240.47, ZERO correction rows),
    A stays ``unresolved``, the run continues (B stamped pending), the run
    completes with ``tier_errored_count == 1`` in its summary_json and ONE
    per-discrepancy WARNING. CONTROL on a fresh DB: a failed tier-1 TODAY
    (the pivot's own ``_apply_tier1_correction_inner`` patched to raise)
    leaves the same observables, field for field."""
    caplog.set_level(logging.WARNING)
    sync = _root_raise_run(
        tmp_path / "sync.db", monkeypatch, caplog,
        "swing.trades.entry_price_sync._sync_entry_price_inner")
    control = _root_raise_run(
        tmp_path / "control.db", monkeypatch, caplog,
        "swing.trades.schwab_reconciliation._apply_tier1_correction_inner")
    assert sync["a_before_b"] is True
    assert (sync["a_fill"], sync["a_entry_price"], sync["corrections"]) == (
        240.47, 240.47, 0)
    assert sync["a_resolution"] == "unresolved"
    assert sync["b_resolution"] == "pending_ambiguity_resolution"
    assert sync["state"] == "completed"
    assert sync["counters"]["tier_errored_count"] == 1
    assert sync["counters"]["tier1_applied_count"] == 0
    assert sync["warnings"] == [
        f"classifier or apply exception for discrepancy {sync['a_did']}: "
        "D113 planted failure"]
    assert sync == control


# ---------------------------------------------------------------------------
# CONDITION 2 -- the left-open WARNING on D-R2's sequence (the live shape)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("price", "writes", "reason"),
    [(240.47, False, "no divergence remains: entry_price 240.47 agrees with "
      "the entry-fill VWAP 240.47"),
     (240.90, True, "recorded VWAP 240.7 != written 240.9")],
    ids=["restore", "move"],
)
def test_d_root_leftopen_one_warning_names_every_left_open_row(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture, price: float, writes: bool,
    reason: str,
) -> None:
    """D-ROOT-LEFTOPEN (CONDITION 2, the reverse gap): D-R2's act on the
    trade-30 LIVE shape. F1 is made by the real tier-1 with the root call
    patched to a no-op -- exactly the pre-fix act (correction 46 is the live
    instance); three fresh real-emitter runs then leave three open divergence
    rows; the no-op is removed. (restore) the root reaches the not-diverging
    gate; (move) it writes 240.9. Either way the three rows stay open and ONE
    WARNING names each id, its reason and its resolve command."""
    import swing.trades.reconciliation_auto_correct as rac
    from swing.trades.reconciliation_auto_correct import apply_tier3_override

    trade_id, fill_id = seed_trade30(conn)
    with monkeypatch.context() as m:
        # raising=False: before T7 the helper does not exist and the act is
        # already the pre-fix act, so the fixture is the same either way.
        m.setattr(rac, "_sync_entry_price_after_entry_fill_write",
                  lambda *_a, **_k: None, raising=False)
        run1 = run_recon(conn, orders=[
            buy_order("SN", price=T30_BROKER, quantity=T30_QTY)])
    f1 = _fill_row_of(conn, _mismatch_of(conn, run1.run_id, fill_id))
    assert entry_price_of(conn, trade_id) == 240.47
    open_ids = []
    for _ in range(3):
        run = run_recon(conn, orders=[
            buy_order("SN", price=T30_BROKER, quantity=T30_QTY)])
        rows = a5_rows(conn, trade_id=trade_id, run_id=run.run_id)
        assert len(rows) == 1
        open_ids.append(int(rows[0][0]))
    caplog.clear()
    caplog.set_level(logging.DEBUG, logger=_SYNC_LOGGER)
    apply_tier3_override(conn, correction_id=f1,
                         operator_truth_value={"price": price},
                         operator_reason="r")
    assert [_resolution(conn, d) for d in open_ids] == ["unresolved"] * 3
    assert entry_price_of(conn, trade_id) == (price if writes else 240.47)
    assert len(mark_rows(conn, trade_id)) == (1 if writes else 0)
    warnings = [r for r in caplog.records
                if r.name == _SYNC_LOGGER and r.levelno >= logging.WARNING]
    assert len(warnings) == 1
    text = warnings[0].getMessage()
    for did in open_ids:
        assert (f"{did} ({reason}): swing journal discrepancy resolve {did} "
                "--resolution journal_corrected --reason") in text


# ---------------------------------------------------------------------------
# SF-2 (b) at the root: a root sync supersedes the trade's prior sync head
# ---------------------------------------------------------------------------


def test_d_chain_two_root_sync_supersedes_the_exits_head_across_discrepancies(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-CHAIN-TWO (SF-2 (b), (iv)) through a ROOT path: the exit writes S_a
    citing divergence row A; a tier-2 ``operator_truth {"price": 240.90}`` on
    a pending ``unknown_schwab_subtype`` discrepancy B of the entry fill (the
    D-R4 driver) then moves the fill, and its root sync S_b, citing B,
    supersedes S_a. One head remains."""
    from swing.trades.entry_price_sync import sync_entry_price
    from swing.trades.reconciliation_auto_correct import apply_tier2_resolution

    w = build_exit_world(conn)
    s_a = sync_entry_price(conn, trade_id=w.trade_id,
                           discrepancy_id=max(w.current_ids),
                           reason="r").correction_id
    did_b, run_b = pending_on_fill(conn, ticker="SN", fill_id=w.fill_id,
                                   order_price=240.90,
                                   kind="unknown_schwab_subtype")
    calls = _spy_inner(monkeypatch)
    apply_tier2_resolution(
        conn, discrepancy_id=did_b, choice_code="operator_truth",
        operator_custom_payload={"price": 240.90}, operator_reason="r")
    heads = conn.execute(
        "SELECT correction_id FROM reconciliation_corrections WHERE "
        "affected_table = 'trades' AND field_name = 'entry_price' AND "
        "affected_row_id = ? AND superseded_by_correction_id IS NULL",
        (w.trade_id,)).fetchall()
    assert len(heads) == 1
    s_b = int(heads[0][0])
    assert s_b != s_a
    assert _row(conn, s_a)["superseded_by_correction_id"] == s_b
    assert _row(conn, s_a)["discrepancy_id"] != _row(conn, s_b)["discrepancy_id"]
    assert (_row(conn, s_b)["discrepancy_id"],
            _row(conn, s_b)["reconciliation_run_id"]) == (did_b, run_b)
    (result,) = [r for _k, r in calls]
    assert result.prior_sync_head == s_a
    assert entry_price_of(conn, w.trade_id) == 240.9


# ---------------------------------------------------------------------------
# C-7 -- the idempotent replay (red until T8 lands)
# ---------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="T8: the C-7 target-head selector")
def test_d_c7_replay_returns_the_fill_row_not_the_sync_row(
    conn: sqlite3.Connection,
) -> None:
    """D-C7-REPLAY: replaying ``apply_tier1_correction`` for D-R1's
    discrepancy (terminal) returns the FILL row; ``existing[-1]`` (pre-C-7)
    is the sync row."""
    from swing.trades.reconciliation_auto_correct import apply_tier1_correction

    w = _tier1_via_pivot(conn)
    res = apply_tier1_correction(conn, discrepancy_id=w["discrepancy_id"],
                                 classification=None)
    assert res.correction_id == _fill_row_of(conn, w["discrepancy_id"])
