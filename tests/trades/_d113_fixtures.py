"""D113 shared fixtures -- the production INSERT shapes (plan section 4).

Trades and fills: the raw INSERT column shape of
``tests/trades/test_run_schwab_reconciliation_pivot.py::_seed_open_trade``
(it mirrors the production columns), followed by ``_recompute_aggregates``.
Discrepancies come ONLY from the real emitters (``run_schwab_reconciliation``)
and the production stamper; correction rows ONLY from the real correctors.

The trade-30 values were read on live at round 0 (``mode=ro``, schema 43,
2026-12-11): typed ``entry_price`` 240.47, entry fill 2 sh, stop 202.50,
``managing``, entry 2026-12-02; the broker's execution price 240.70.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from typing import Any

# Live trade-30 geometry (round-0 census).
T30_TYPED = 240.47
T30_BROKER = 240.70
T30_STOP = 202.50
T30_QTY = 2.0
T30_ENTRY_DATE = "2026-12-02"
T30_FILL_DT = "2026-12-02T14:35:00"
T30_LEG_TIME = "2026-12-02T14:35:00.000Z"

A5_TYPE = "fills_trades_price_divergence"
A5_FIELD = "internal_consistency"


@dataclass
class SchwabOrder:
    """Duck-typed Schwab order (the pivot-test shape)."""

    status: str
    price: float
    quantity: float
    instrument_symbol: str
    order_type: str = "MARKET"
    instruction: str = "BUY"
    order_id: str = "ORD-d113"
    executions: object = None
    enter_time: str = T30_LEG_TIME


@dataclass
class SchwabAccount:
    net_liquidating_value: float | None = 2000.0
    positions: list[Any] | None = None


def leg(*, price: float, quantity: float, leg_id: int = 1,
        time: str = T30_LEG_TIME) -> Any:
    from swing.integrations.schwab.models import SchwabExecutionLeg
    return SchwabExecutionLeg(
        leg_id=leg_id, price=price, quantity=quantity,
        mismarked_quantity=0.0, instrument_id=None, time=time,
    )


def buy_order(ticker: str, *, price: float, quantity: float,
              order_id: str = "ORD-d113",
              time: str = T30_LEG_TIME) -> SchwabOrder:
    """One FILLED BUY order whose single execution leg carries ``price``."""
    return SchwabOrder(
        status="FILLED", price=price, quantity=quantity,
        instrument_symbol=ticker, order_id=order_id,
        executions=[leg(price=price, quantity=quantity, time=time)],
        enter_time=time,
    )


def seed_trade(
    conn: sqlite3.Connection,
    *,
    ticker: str,
    entry_price: float,
    fills: list[tuple[str, float, float, str]],
    initial_stop: float,
    current_stop: float | None = None,
    state: str = "managing",
    entry_date: str = T30_ENTRY_DATE,
    hypothesis_label: str | None = None,
    entry_intent: str | None = None,
) -> tuple[int, list[int]]:
    """Raw-INSERT a trade and its fills (``(action, qty, price, dt)``), then
    ``_recompute_aggregates`` and COMMIT. Returns ``(trade_id, fill_ids)``."""
    cur = conn.execute(
        "INSERT INTO trades (ticker, entry_date, entry_price, initial_shares, "
        "initial_stop, current_stop, state, trade_origin, pre_trade_locked_at, "
        "hypothesis_label, entry_intent) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (ticker, entry_date, entry_price,
         int(sum(q for a, q, _p, _d in fills if a == "entry")) or 1,
         initial_stop,
         initial_stop if current_stop is None else current_stop,
         state, "manual_off_pipeline", f"{entry_date}T16:00:00",
         hypothesis_label, entry_intent),
    )
    trade_id = int(cur.lastrowid)
    fill_ids: list[int] = []
    for action, qty, price, dt in fills:
        fcur = conn.execute(
            "INSERT INTO fills (trade_id, fill_datetime, action, quantity, "
            "price, reconciliation_status) VALUES (?, ?, ?, ?, ?, ?)",
            (trade_id, dt, action, qty, price, "unreconciled"),
        )
        fill_ids.append(int(fcur.lastrowid))
    from swing.data.repos.fills import _recompute_aggregates
    _recompute_aggregates(conn, trade_id)
    conn.commit()
    return trade_id, fill_ids


def seed_trade30(conn: sqlite3.Connection, *, ticker: str = "SN",
                 fill_price: float = T30_TYPED) -> tuple[int, int]:
    """The trade-30 shape BEFORE its tier-1: typed 240.47 and the entry fill
    2 @ 240.47 (both written from one value, as ``record_entry`` writes
    them). Returns ``(trade_id, fill_id)``."""
    trade_id, fill_ids = seed_trade(
        conn, ticker=ticker, entry_price=T30_TYPED,
        fills=[("entry", T30_QTY, fill_price, T30_FILL_DT)],
        initial_stop=T30_STOP,
    )
    return trade_id, fill_ids[0]


def sell_order(ticker: str, *, price: float, quantity: float,
               order_id: str = "ORD-d113-sell",
               time: str = T30_LEG_TIME) -> SchwabOrder:
    """One FILLED SELL order whose single execution leg carries ``price``."""
    return SchwabOrder(
        status="FILLED", price=price, quantity=quantity,
        instrument_symbol=ticker, order_id=order_id, instruction="SELL",
        executions=[leg(price=price, quantity=quantity, time=time)],
        enter_time=time,
    )


def run_recon(conn: sqlite3.Connection, *, orders: list[Any] | None = None,
              environment: str | None = None,
              period_start: str = T30_ENTRY_DATE,
              period_end: str = "2026-12-11") -> Any:
    from swing.trades.schwab_reconciliation import run_schwab_reconciliation
    return run_schwab_reconciliation(
        conn, account_hash="<acct>", period_start=period_start,
        period_end=period_end, schwab_orders=list(orders or []),
        schwab_transactions=[], schwab_account=SchwabAccount(),
        environment=environment,
    )


def a5_rows(conn: sqlite3.Connection, *, trade_id: int | None = None,
            run_id: int | None = None) -> list[tuple]:
    """A-5 rows in BOTH representations (the new type, or the legacy type
    carrying the discriminator field)."""
    sql = (
        "SELECT discrepancy_id, run_id, trade_id, resolution, "
        "actual_value_json FROM reconciliation_discrepancies "
        "WHERE (discrepancy_type = ? OR field_name = ?)"
    )
    params: list[Any] = [A5_TYPE, A5_FIELD]
    if trade_id is not None:
        sql += " AND trade_id = ?"
        params.append(trade_id)
    if run_id is not None:
        sql += " AND run_id = ?"
        params.append(run_id)
    return conn.execute(sql + " ORDER BY discrepancy_id", params).fetchall()


def fresh_a5_count(conn: sqlite3.Connection, trade_id: int) -> int:
    """A FRESH reconciliation run (no Schwab orders: only the A-5 emitter's
    verdict is read) -> the number of A-5 rows it emits for the trade."""
    run = run_recon(conn)
    return len(a5_rows(conn, trade_id=trade_id, run_id=run.run_id))


def sandbox_mismatch(conn: sqlite3.Connection, *, ticker: str, fill_id: int,
                     order_price: float,
                     quantity: float = T30_QTY) -> tuple[int, int]:
    """The real emitter's ``entry_price_mismatch`` ON the entry fill, left
    ``unresolved``: a SANDBOX run, where the tier-1 inner short-circuits
    before any write. Returns ``(discrepancy_id, run_id)``."""
    run = run_recon(conn, orders=[
        buy_order(ticker, price=order_price, quantity=quantity)],
        environment="sandbox")
    rows = conn.execute(
        "SELECT discrepancy_id FROM reconciliation_discrepancies "
        "WHERE run_id = ? AND fill_id = ? "
        "AND discrepancy_type = 'entry_price_mismatch' "
        "AND resolution = 'unresolved'", (run.run_id, fill_id),
    ).fetchall()
    assert len(rows) == 1, rows
    return int(rows[0][0]), int(run.run_id)


def pending_on_fill(conn: sqlite3.Connection, *, ticker: str, fill_id: int,
                    order_price: float, kind: str) -> tuple[int, int]:
    """A PENDING discrepancy on the entry fill: ``sandbox_mismatch`` stamped
    ``pending_ambiguity_resolution`` by the production stamper. Returns
    ``(discrepancy_id, run_id)``."""
    from swing.trades.reconciliation_auto_correct import (
        stamp_pending_ambiguity,
    )
    did, run_id = sandbox_mismatch(conn, ticker=ticker, fill_id=fill_id,
                                   order_price=order_price)
    stamp_pending_ambiguity(
        conn, discrepancy_id=did, ambiguity_kind=kind,
        resolution_reason="D113 fixture: pending on the entry fill",
    )
    return did, run_id


def corrections_of(conn: sqlite3.Connection, discrepancy_id: int) -> list:
    """The discrepancy's correction rows, in insertion order."""
    from swing.data.repos.reconciliation_corrections import (
        list_corrections_by_discrepancy,
    )
    return list_corrections_by_discrepancy(conn, discrepancy_id)


def mark_rows(conn: sqlite3.Connection, trade_id: int | None = None) -> list:
    """Rows carrying THE IDENTITY MARK (``trades`` / ``entry_price``)."""
    sql = ("SELECT correction_id FROM reconciliation_corrections "
           "WHERE affected_table = 'trades' AND field_name = 'entry_price'")
    params: list[Any] = []
    if trade_id is not None:
        sql += " AND affected_row_id = ?"
        params.append(trade_id)
    return [int(r[0]) for r in conn.execute(
        sql + " ORDER BY correction_id", params).fetchall()]


def void_trade(conn: sqlite3.Connection, trade_id: int) -> None:
    """The void annotation shape ``voided_trade_ids`` reads (no production
    void writer exists: voiding is an operator/RD live-DB act)."""
    conn.execute(
        "INSERT INTO trade_events (trade_id, ts, event_type, payload_json, "
        "rationale) VALUES (?, ?, 'note', ?, ?)",
        (trade_id, "2026-12-11T00:00:00",
         json.dumps({"voided": True, "reason": "D113 fixture"}),
         "D113 void fixture"),
    )
    conn.commit()


def entry_price_of(conn: sqlite3.Connection, trade_id: int) -> float:
    return conn.execute(
        "SELECT entry_price FROM trades WHERE id = ?", (trade_id,),
    ).fetchone()[0]


def fill_price_of(conn: sqlite3.Connection, fill_id: int) -> float:
    return conn.execute(
        "SELECT price FROM fills WHERE fill_id = ?", (fill_id,),
    ).fetchone()[0]


def correction_count(conn: sqlite3.Connection) -> int:
    return conn.execute(
        "SELECT COUNT(*) FROM reconciliation_corrections",
    ).fetchone()[0]


def dump_tables(conn: sqlite3.Connection, tables: tuple[str, ...]) -> bytes:
    """Byte dump of tables (``repr`` of every row in rowid order)."""
    parts: list[str] = []
    for t in tables:
        rows = conn.execute(f"SELECT * FROM {t} ORDER BY rowid").fetchall()  # noqa: S608
        parts.append(t + "\n" + "\n".join(repr(tuple(r)) for r in rows))
    return "\n".join(parts).encode("utf-8")


AFFECTED_TABLES = (
    "trades", "fills", "reconciliation_corrections",
    "reconciliation_discrepancies", "trade_events", "review_log",
    "daily_management_records",
)


def plant_prefix_fill_price(conn: sqlite3.Connection, fill_id: int,
                            price: float) -> None:
    """Plant a HISTORICAL state only the PRE-fix corrector could produce: an
    entry fill's price moved while ``trades.entry_price`` stayed as typed.
    Live instance: correction 46 (trade 30, fill 61, 240.47 -> 240.70).
    A raw UPDATE followed by the aggregate recompute the corrector ran (the
    documented technique for a state the post-fix writers refuse to make)."""
    conn.execute("UPDATE fills SET price = ? WHERE fill_id = ?",
                 (price, fill_id))
    trade_id = conn.execute(
        "SELECT trade_id FROM fills WHERE fill_id = ?", (fill_id,),
    ).fetchone()[0]
    from swing.data.repos.fills import _recompute_aggregates
    _recompute_aggregates(conn, trade_id)
    conn.commit()


def emit_via_production_emit(
    conn: sqlite3.Connection, *, run_id: int, discrepancy_type: str,
    field_name: str, trade_id: int | None, ticker: str | None,
    expected: dict | None, actual: dict | None,
    fill_id: int | None = None, delta_text: str | None = None,
) -> int:
    """One discrepancy through the production ``_emit`` writer (the call
    shape the emitters make), committed. Returns the discrepancy id."""
    from swing.trades.schwab_reconciliation import _emit
    did = _emit(
        conn, run_id=run_id, discrepancy_type=discrepancy_type,
        field_name=field_name,
        counters={"discrepancies_count": 0,
                  "unresolved_discrepancies_count": 0},
        dedup_seen=set(), ticker=ticker, trade_id=trade_id, fill_id=fill_id,
        expected_value_json=(None if expected is None
                             else json.dumps(expected, sort_keys=True)),
        actual_value_json=(None if actual is None
                           else json.dumps(actual, sort_keys=True)),
        delta_text=delta_text,
    )
    conn.commit()
    return did


@dataclass
class ExitWorld:
    trade_id: int
    fill_id: int
    stale_id: int
    current_ids: list[int]
    stop_id: int
    run_ids: list[int]


def build_exit_world(conn: sqlite3.Connection, *, ticker: str = "SN",
                     current_runs: int = 3) -> ExitWorld:
    """D-EXIT's trade-30 LIVE shape (plan T3): typed 240.47; one STALE
    divergence row emitted by the real emitter while the fill read 240.60;
    ``current_runs`` rows emitted at the current state (fill 240.70); and an
    unrelated open ``stop_mismatch`` through the production ``_emit``. Every
    run passes the matching Schwab order, so no tier-1 fires and the fill is
    never unmatched."""
    trade_id, fill_id = seed_trade30(conn, ticker=ticker)
    plant_prefix_fill_price(conn, fill_id, 240.60)
    stale_run = run_recon(conn, orders=[
        buy_order(ticker, price=240.60, quantity=T30_QTY)])
    stale = a5_rows(conn, trade_id=trade_id, run_id=stale_run.run_id)
    assert len(stale) == 1
    plant_prefix_fill_price(conn, fill_id, T30_BROKER)
    current_ids: list[int] = []
    run_ids = [stale_run.run_id]
    for _ in range(current_runs):
        run = run_recon(conn, orders=[
            buy_order(ticker, price=T30_BROKER, quantity=T30_QTY)])
        rows = a5_rows(conn, trade_id=trade_id, run_id=run.run_id)
        assert len(rows) == 1
        current_ids.append(int(rows[0][0]))
        run_ids.append(run.run_id)
    stop_id = emit_via_production_emit(
        conn, run_id=run_ids[-1], discrepancy_type="stop_mismatch",
        field_name="current_stop", trade_id=trade_id, ticker=ticker,
        expected={"stop_price": T30_STOP}, actual={"stop_price": 205.0},
        delta_text="D113 fixture: unrelated open stop_mismatch",
    )
    return ExitWorld(trade_id=trade_id, fill_id=fill_id,
                     stale_id=int(stale[0][0]), current_ids=current_ids,
                     stop_id=stop_id, run_ids=run_ids)


def insert_review_log(conn: sqlite3.Connection, *, period_start: str,
                      period_end: str, completed: bool = True,
                      review_type: str = "weekly") -> int:
    """A ``review_log`` row in the raw INSERT shape of
    ``tests/data/test_review_log_superseded_by_correction_id_roundtrip.py``
    (the completion writer takes no supersede pointer)."""
    cur = conn.execute(
        "INSERT INTO review_log (review_type, period_start, period_end, "
        "scheduled_date, completed_date, skipped, duration_minutes, "
        "n_trades_reviewed, total_mistake_cost_R, total_lucky_violation_R, "
        "primary_lesson, next_period_focus, created_at, "
        "superseded_by_correction_id) "
        "VALUES (?, ?, ?, ?, ?, 0, NULL, 0, 0.0, 0.0, NULL, NULL, ?, NULL)",
        (review_type, period_start, period_end, period_end,
         period_end if completed else None, "2026-06-01T00:00:00.000"),
    )
    conn.commit()
    return int(cur.lastrowid)


def insert_daily_snapshot(conn: sqlite3.Connection, *, trade_id: int,
                          session: str, current_avg_cost: float) -> int:
    """A persisted ``daily_snapshot`` row (the migration-0041 test shape plus
    the snapshot fields the open-R writer fills)."""
    cur = conn.execute(
        "INSERT INTO daily_management_records (trade_id, record_type, "
        "review_date, data_asof_session, created_at, "
        "mfe_mae_precision_level, is_superseded, current_price, "
        "current_stop, current_size, current_avg_cost, open_R_effective) "
        "VALUES (?, 'daily_snapshot', ?, ?, ?, 'daily_approximate', 0, "
        "?, ?, ?, ?, ?)",
        (trade_id, session, session, f"{session}T21:00:00.000",
         250.0, T30_STOP, T30_QTY, current_avg_cost, 0.25),
    )
    conn.commit()
    return int(cur.lastrowid)


REVIEW_FIELDS = (
    "reviewed_at", "entry_grade", "management_grade", "exit_grade",
    "process_grade", "realized_R_if_plan_followed",
    "mistake_cost_confidence", "lesson_learned", "mistake_tags",
    "failure_mode",
)


def seed_pten_reviewed(conn: sqlite3.Connection) -> tuple[int, int]:
    """The PTEN geometry (round-0 census; RD-3 (i)): typed 13.00, entry fill
    15 @ 12.305, stop 12.00, exit 15 @ 15.00, REVIEWED with every operator
    review field set. Returns ``(trade_id, entry_fill_id)``."""
    trade_id, fill_ids = seed_trade(
        conn, ticker="PTEN", entry_price=13.00,
        fills=[("entry", 15.0, 12.305, "2026-05-19T14:00:00"),
               ("exit", 15.0, 15.00, "2026-05-25T14:00:00")],
        initial_stop=12.00, state="reviewed", entry_date="2026-05-19",
        hypothesis_label="H-alpha", entry_intent="hypothesis_test_by_design",
    )
    conn.execute(
        "UPDATE trades SET reviewed_at = ?, entry_grade = 'B', "
        "management_grade = 'A', exit_grade = 'A', process_grade = 'B', "
        "realized_R_if_plan_followed = 1.5, mistake_cost_confidence = "
        "'medium', lesson_learned = 'fixture lesson', mistake_tags = "
        "'[\"late_entry\"]', failure_mode = 'other' WHERE id = ?",
        ("2026-05-26T10:00:00", trade_id),
    )
    conn.commit()
    return trade_id, fill_ids[0]


def review_fields(conn: sqlite3.Connection, trade_id: int) -> tuple:
    return conn.execute(
        f"SELECT {', '.join(REVIEW_FIELDS)} FROM trades WHERE id = ?",  # noqa: S608
        (trade_id,),
    ).fetchone()


def trade_scoped_pending(conn: sqlite3.Connection, *, kind: str,
                         ticker: str = "RES") -> tuple[int, int]:
    """A pending TRADE-scoped discrepancy (``trade_id`` set, ``fill_id``
    NULL -- the borrowed-discrepancy route of census P9): a ``stop_mismatch``
    through the production ``_emit``, stamped ``pending_ambiguity_resolution``
    by the production stamper. Returns ``(trade_id, discrepancy_id)``."""
    from swing.trades.reconciliation_auto_correct import (
        stamp_pending_ambiguity,
    )
    trade_id, _fill_id = seed_trade30(conn, ticker=ticker)
    run = run_recon(conn, orders=[
        buy_order(ticker, price=T30_TYPED, quantity=T30_QTY)])
    did = emit_via_production_emit(
        conn, run_id=run.run_id, discrepancy_type="stop_mismatch",
        field_name="current_stop", trade_id=trade_id, ticker=ticker,
        expected={"stop_price": T30_STOP}, actual={"stop_price": 205.0},
    )
    stamp_pending_ambiguity(
        conn, discrepancy_id=did, ambiguity_kind=kind,
        resolution_reason="D113 fixture: a trade-scoped pending row",
    )
    return trade_id, did
