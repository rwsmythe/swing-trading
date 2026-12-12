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
