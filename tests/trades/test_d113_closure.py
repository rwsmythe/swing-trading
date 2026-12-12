"""D113 T9 -- closure, exclusion and single-writer pins (C-1 (i), (ii); C-6;
C-5 (iv)).

THE INSTRUMENTS ARE STATIC WALKS, NOT ROSTERS. A hand-kept list of "the fill
writers" or "the entry_price writers" fails the way the counts it replaces
fail (recipe section 3, "a hand-enumerated roster ..."), so each test walks
EVERY ``swing/**/*.py`` with ``ast`` and asserts that what the code actually
contains is EXACTLY the classified set -- a new writer anywhere reds the test
until someone classifies it.

What a walk can and cannot see (stated, not hidden): it reads string
constants, f-strings (``JoinedStr``) and ``str.format`` templates, and calls
by name. It cannot see SQL assembled by ``+`` from fragments, nor a call
through an alias of another name; the census (plan sections 7 and 8) read
for both and found none.
"""
from __future__ import annotations

import ast
import re
import sqlite3
from pathlib import Path

import pytest

from swing.data.db import ensure_schema
from tests.trades._d113_fixtures import (
    a5_rows,
    entry_price_of,
    run_recon,
    seed_trade30,
)

_SWING = Path(__file__).resolve().parents[2] / "swing"
_RAC = "swing/trades/reconciliation_auto_correct.py"

_FILL_WRITE_SQL = re.compile(
    r"(?i)\b(UPDATE\s+fills\b|DELETE\s+FROM\s+fills\b|INSERT\s+INTO\s+fills\b)")
_FILL_WRITE_CALLS = frozenset(
    {"_recompute_aggregates", "insert_fill_with_event", "update_fill_datetime"})

# C-1 (B): the five corrector paths that write an entry fill's price.
SYNCED = frozenset({
    f"{_RAC}::_apply_tier1_correction_inner",
    f"{_RAC}::_apply_tier3_override_inner",
    f"{_RAC}::_handle_single_field_correction",
    f"{_RAC}::_handle_multi_field_correction",
    f"{_RAC}::_handle_split_into_partials",
})
# C-1 (ii): the excluded writers, each with WHY it needs no call.
EXCLUDED = {
    "swing/trades/entry.py::_record_entry_inner":
        "equal by construction: the entry writes trades.entry_price and the "
        "entry fill's price from ONE value (D-EXCL-ENTRY)",
    "swing/trades/exit.py::record_exit":
        "an exit fill cannot move the entry-fill VWAP (D-EXCL-EXIT)",
    "swing/trades/entry_date_correction.py::_correct_entry_date_inner":
        "a datetime move leaves the entry-fill VWAP unchanged (D-EXCL-DATE)",
}
# The repo/helper primitives the callers above wrap.
PRIMITIVES = frozenset({
    "swing/data/repos/fills.py::insert_fill_with_event",
    "swing/data/repos/fills.py::update_fill_datetime",
    f"{_RAC}::_update_journal_field",
})


def _functions() -> list[tuple[str, ast.FunctionDef]]:
    out = []
    for path in sorted(_SWING.rglob("*.py")):
        rel = "swing/" + path.relative_to(_SWING).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append((f"{rel}::{node.name}", node))
    return out


def _called_names(fn: ast.AST) -> set[str]:
    names = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name):
                names.add(f.id)
            elif isinstance(f, ast.Attribute):
                names.add(f.attr)
    return names


def _strings(fn: ast.AST) -> list[str]:
    return [n.value for n in ast.walk(fn)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def test_d_closure_static_every_fill_writer_is_classified() -> None:
    """D-CLOSURE-STATIC (C-1 (i)): every function in ``swing/`` that writes
    a fill -- calls ``_recompute_aggregates`` / ``insert_fill_with_event`` /
    ``update_fill_datetime``, or holds an UPDATE / DELETE / INSERT of
    ``fills`` -- is EXACTLY SYNCED + EXCLUDED + PRIMITIVES (a disjoint union),
    and every SYNCED member really calls the D113 root helper.

    Measured at T9: 11 functions (``_recompute_aggregates`` itself writes the
    TRADES aggregates and holds no fills write, so the walk does not list
    it; the entry's write sits in ``_record_entry_inner``)."""
    found = set()
    for qual, fn in _functions():
        if (_called_names(fn) & _FILL_WRITE_CALLS
                or any(_FILL_WRITE_SQL.search(s) for s in _strings(fn))):
            found.add(qual)
    groups = [SYNCED, frozenset(EXCLUDED), PRIMITIVES]
    assert sum(len(g) for g in groups) == len(frozenset().union(*groups))
    assert found == frozenset().union(*groups), (
        sorted(found - frozenset().union(*groups)),
        sorted(frozenset().union(*groups) - found))
    by_name = dict(_functions())
    for qual in SYNCED:
        assert "_sync_entry_price_after_entry_fill_write" in _called_names(
            by_name[qual]), qual
    for qual in set(EXCLUDED) | PRIMITIVES:
        assert "_sync_entry_price_after_entry_fill_write" not in (
            _called_names(by_name[qual])), qual


# ---------------------------------------------------------------------------
# C-1 (ii): the three excluded writers, each pinned by behaviour
# ---------------------------------------------------------------------------


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    return ensure_schema(tmp_path / "test.db")


def _vwap(conn: sqlite3.Connection, trade_id: int):
    from swing.data.repos.fills import list_fills_for_trade
    from swing.trades.schwab_reconciliation import _entry_fill_vwap
    return _entry_fill_vwap(list_fills_for_trade(conn, trade_id))


def test_d_excl_entry_record_entry_writes_both_from_one_value(
    conn: sqlite3.Connection,
) -> None:
    """D-EXCL-ENTRY: the production entry writes ``trades.entry_price`` and
    the entry fill's price from ONE value (bit-equal), so the real A-5
    emitter is quiet. If the entry ever wrote them apart, this reds and the
    entry joins the synced set."""
    from swing.trades.entry import record_entry
    from tests.trades.test_entry import _req

    result = record_entry(conn, _req("XQX"), soft_warn=10, hard_cap=20,
                          force=False)
    trade_id = int(result.trade_id)
    (fill_price,) = conn.execute(
        "SELECT price FROM fills WHERE trade_id = ? AND action = 'entry'",
        (trade_id,)).fetchone()
    assert entry_price_of(conn, trade_id) == fill_price
    assert _vwap(conn, trade_id)[0] == fill_price
    run = run_recon(conn)
    assert a5_rows(conn, trade_id=trade_id, run_id=run.run_id) == []


def test_d_excl_exit_record_exit_cannot_move_the_entry_vwap(
    conn: sqlite3.Connection,
) -> None:
    """D-EXCL-EXIT: an exit fill leaves the entry-fill VWAP and
    ``trades.entry_price`` exactly as they were."""
    from swing.trades.exit import ExitReason, ExitRequest, record_exit

    trade_id, _fill = seed_trade30(conn, ticker="XEX")
    before = (_vwap(conn, trade_id), entry_price_of(conn, trade_id))
    record_exit(conn, ExitRequest(
        trade_id=trade_id, exit_date="2026-12-05", exit_price=250.0,
        shares=1, reason=ExitReason.TARGET, notes=None, rationale="trim",
        event_ts="2026-12-05T16:00:00"))
    assert conn.execute(
        "SELECT COUNT(*) FROM fills WHERE trade_id = ? AND action != 'entry'",
        (trade_id,)).fetchone()[0] == 1
    assert (_vwap(conn, trade_id), entry_price_of(conn, trade_id)) == before


def test_d_excl_date_correct_entry_date_leaves_the_vwap(
    conn: sqlite3.Connection,
) -> None:
    """D-EXCL-DATE: ``correct_entry_date`` moves the entry fill's datetime,
    never its price or quantity, so the VWAP and ``trades.entry_price`` are
    unchanged (seeded by that surface's own live-shape fixture)."""
    from tests.trades.test_entry_date_correction import _apply, _seed

    ids = _seed(conn)
    before = (_vwap(conn, ids["trade_id"]),
              entry_price_of(conn, ids["trade_id"]))
    dt_before = conn.execute("SELECT fill_datetime FROM fills WHERE "
                             "fill_id = ?", (ids["fill_id"],)).fetchone()[0]
    _apply(conn, ids)
    assert conn.execute("SELECT fill_datetime FROM fills WHERE fill_id = ?",
                        (ids["fill_id"],)).fetchone()[0] != dt_before
    assert (_vwap(conn, ids["trade_id"]),
            entry_price_of(conn, ids["trade_id"])) == before


# ---------------------------------------------------------------------------
# C-6 (A) / C-5 (iv): the one entry_price writer
# ---------------------------------------------------------------------------

_UPDATE_TRADES_SET = re.compile(r"(?i)\bUPDATE\s+trades\s+SET\b")
_HOLE = "\x00"  # stands in for an interpolation


def _sql_templates(fn: ast.AST) -> list[str]:
    """Every UPDATE-trades-SET text in ``fn``: plain constants, f-strings
    (each interpolation replaced by ``_HOLE``) and ``.format`` templates
    (each ``{...}`` replaced by ``_HOLE``). A plain constant that is one
    PART of an f-string is read through the f-string, not twice."""
    parts = set()
    out = []
    for node in ast.walk(fn):
        if isinstance(node, ast.JoinedStr):
            text = "".join(v.value if isinstance(v, ast.Constant) else _HOLE
                           for v in node.values)
            parts.update(id(v) for v in node.values)
            if _UPDATE_TRADES_SET.search(text):
                out.append(text)
        elif (isinstance(node, ast.Call)
              and isinstance(node.func, ast.Attribute)
              and node.func.attr == "format"
              and isinstance(node.func.value, ast.Constant)
              and isinstance(node.func.value.value, str)):
            parts.add(id(node.func.value))
            text = re.sub(r"\{[^{}]*\}", _HOLE, node.func.value.value)
            if _UPDATE_TRADES_SET.search(text):
                out.append(text)
    for node in ast.walk(fn):
        if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                and id(node) not in parts
                and _UPDATE_TRADES_SET.search(node.value)):
            out.append(node.value)
    return out


def _set_clause(sql: str) -> str:
    """The text between SET and WHERE (or the end)."""
    after = _UPDATE_TRADES_SET.split(sql, maxsplit=1)[1]
    return re.split(r"(?i)\bWHERE\b", after, maxsplit=1)[0]


def _dynamic_columns(set_clause: str) -> bool:
    """True when an interpolation stands where a COLUMN NAME goes (before an
    ``=``, or the whole clause list) -- not merely where a value goes."""
    for assignment in set_clause.split(","):
        column = assignment.split("=", 1)[0]
        if _HOLE in column:
            return True
    return False


def test_d_c6_static_the_sync_is_the_one_entry_price_writer() -> None:
    """D-C6-STATIC (C-6 (A); C-5 (iv)). THE SEARCH, stated: every
    ``UPDATE trades SET`` statement text in ``swing/**/*.py`` -- string
    constants, f-strings and ``.format`` templates -- with its SET clause
    READ (the plan's ``UPDATE\\s+trades\\b`` token grep also matches prose
    such as docstrings and error text, so the clause is read instead).

    (1) The only statement whose literal SET clause names ``entry_price`` is
    in ``_sync_entry_price_inner``. (2) The statements whose COLUMN list is
    interpolated are exactly ``_update_journal_field`` (closed for
    ``entry_price`` by C-5) and ``update_trade_review_fields`` (its clause
    list is literal and names no ``entry_price``, read below); an
    interpolated VALUE (the sector backfill's restore script) or an
    interpolated WHERE (``update_stop_with_event``) is not a dynamic column.
    (3) ``_update_journal_field`` has no bypass parameter (its base
    signature, ``8eeed659``) and the sync's choice is not a multi-row
    choice."""
    import inspect

    from swing.trades.entry_price_sync import SYNC_CORRECTION_CHOICE
    from swing.trades.reconciliation_auto_correct import (
        _MULTI_ROW_CORRECTION_CHOICES,
        _RESERVED_JOURNAL_FIELDS,
        _update_journal_field,
    )

    literal_writers = set()
    dynamic_writers = set()
    by_name = {}
    for qual, fn in _functions():
        by_name[qual] = fn
        for sql in _sql_templates(fn):
            clause = _set_clause(sql)
            if _dynamic_columns(clause):
                dynamic_writers.add(qual)
            elif re.search(r"\bentry_price\b", clause):
                literal_writers.add(qual)
    assert literal_writers == {
        "swing/trades/entry_price_sync.py::_sync_entry_price_inner"}
    assert dynamic_writers == {
        f"{_RAC}::_update_journal_field",
        "swing/data/repos/trades.py::update_trade_review_fields",
    }
    review = by_name["swing/data/repos/trades.py::update_trade_review_fields"]
    assert not any("entry_price" in s for s in _strings(review))
    assert ("trades", "entry_price") in _RESERVED_JOURNAL_FIELDS
    assert list(inspect.signature(_update_journal_field).parameters) == [
        "conn", "affected_table", "affected_row_id", "field_name",
        "new_value"]
    assert SYNC_CORRECTION_CHOICE not in _MULTI_ROW_CORRECTION_CHOICES
