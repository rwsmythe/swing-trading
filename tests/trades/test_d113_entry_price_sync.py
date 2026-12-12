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
    a5_rows,
    run_recon,
    seed_trade,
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
