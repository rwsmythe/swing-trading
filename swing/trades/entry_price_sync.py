"""D113 -- ``trades.entry_price`` follows the trade's entry fills.

RD's ruling (2026-12-12): ``trades.entry_price`` is the POSITION's entry
price, the entry-fill VWAP. The typed value stays recoverable from the
correction row's pre-image and the entry ``trade_events`` payload, never from
the column. RD's precondition: the operation writes only where a FINITE
entry-fill VWAP exists; a trade with no entry fill keeps its typed price and
is refused with a COUNT, never skipped silently.

This module holds the read-only view of that operation and its typed
refusals.

ONE ROUNDING AUTHORITY. "Diverges" is decided by the A-5 emitter's own
helpers -- ``schwab_reconciliation._entry_fill_vwap`` and
``schwab_reconciliation._fills_trades_agree`` -- in the Python float domain.
SQL stores the value and never rounds (the Python/SQLite rounding split,
CLAUDE.md). The STORED value is C-2 (B): exactly one entry fill -> that fill's
price verbatim; several -> the raw VWAP; nothing rounds.

C-3 (B): a divergence row is ANSWERED by a write only when its recorded
``entry_fill_ids`` equal the current entry-fill set AND its recorded
``entry_fill_vwap`` agrees with the written value under the same predicate.
Every other open divergence row stays open and is named with its reason and
the exact command that closes it.
"""
from __future__ import annotations

import json
import math
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, NamedTuple

SYNC_CORRECTION_CHOICE = "sync_entry_price"
"""The controlled ``correction_choice`` code of an operator-caused sync row.
Owned by this surface: NOT a tier-2 menu member and NOT a member of
``reconciliation_auto_correct._MULTI_ROW_CORRECTION_CHOICES``."""

SYNC_COMMAND = "swing journal sync-entry-price"

_APPLY_REASON = "entry_price follows the entry-fill VWAP (D113)"
_RESOLVE_REASON = "D113: the recorded fills-vs-trades divergence is stale"

_A5_TYPE = "fills_trades_price_divergence"

STORED_RULE_SINGLE = "single_entry_fill_price"
STORED_RULE_VWAP = "raw_vwap"


# ---------------------------------------------------------------------------
# Typed refusals. Every one is a ``ValueError``, so each CLI boundary that
# wraps ``ValueError`` turns it into a typed message, never a traceback (D34).
# The names are the plan's (``docs/superpowers/plans/2026-12-12-d113-...``).
# ---------------------------------------------------------------------------


class EntryPriceSyncRefused(ValueError):  # noqa: N818 -- plan-named refusal base
    """A typed refusal of the entry-price sync. Nothing was written."""


class TradeNotFound(EntryPriceSyncRefused):  # noqa: N818 -- plan-named refusal
    """No trade row carries the id."""


class VoidedTrade(EntryPriceSyncRefused):  # noqa: N818 -- plan-named refusal
    """The trade is voided: the void is the disposition."""


class NoEntryFill(EntryPriceSyncRefused):  # noqa: N818 -- plan-named refusal
    """RD's precondition: no entry fill, so no VWAP to follow (counted)."""


class VwapNotFinite(EntryPriceSyncRefused):  # noqa: N818 -- plan-named refusal
    """The entry-fill VWAP is ``inf`` or ``nan``."""


class NothingToDo(EntryPriceSyncRefused):  # noqa: N818 -- plan-named refusal
    """C-9 (A): ``entry_price`` already agrees with the VWAP under the A-5
    predicate; the message names every open divergence row and the command
    that closes it."""


class LeftOpenRow(NamedTuple):
    """An open divergence row a write does not answer (C-3 (B))."""

    discrepancy_id: int
    reason: str
    resolve_command: str


@dataclass(frozen=True)
class EntryPriceSyncView:
    """What the sync WOULD do for one trade, read without writing (the dry
    run; also re-read inside the apply's transaction, never trusted from a
    dry run)."""

    trade_id: int
    ticker: str
    state: str
    voided: bool
    fill_count: int
    entry_fills: tuple[tuple[int, float, float], ...]  # (fill_id, qty, price)
    vwap: float
    fill_ids: tuple[int, ...]
    pre: float
    stored: float
    stored_rule: str
    tolerance: float
    diff_before: float
    diff_after: float
    initial_stop: float
    risk_old: float
    risk_new: float
    plus1r_old: float
    plus1r_new: float
    plus2r_old: float
    plus2r_new: float
    has_exit_fills: bool
    realized_R_old: float | None  # noqa: N815 -- the R-column spelling
    realized_R_new: float | None  # noqa: N815 -- the R-column spelling
    hypothesis_label: str | None
    entry_intent: str | None
    review_log_ids: tuple[int, ...]
    prior_sync_head: int | None
    seam_text: str
    will_resolve: tuple[int, ...]
    stays_open: tuple[LeftOpenRow, ...]
    candidate_anchor_ids: tuple[int, ...]
    apply_command: str | None


@dataclass(frozen=True)
class _SyncState:
    """The trade-level facts every gate and the writer read, in one place."""

    trade: Any  # swing.data.models.Trade
    voided: bool
    fills: tuple[Any, ...]  # swing.data.models.Fill, (fill_datetime, id) order
    entry_fills: tuple[Any, ...]
    vwap: float | None
    fill_ids: tuple[int, ...]


def _read_state(conn: sqlite3.Connection, trade_id: int) -> _SyncState:
    from swing.data.repos.fills import list_fills_for_trade
    from swing.data.repos.trades import get_trade
    from swing.trades.schwab_reconciliation import _entry_fill_vwap
    from swing.trades.voided_trades import voided_trade_ids

    trade = get_trade(conn, trade_id)
    if trade is None:
        raise TradeNotFound(f"trade {trade_id} not found. Nothing was written.")
    fills = tuple(list_fills_for_trade(conn, trade_id))
    vwap, fill_ids = _entry_fill_vwap(list(fills))
    return _SyncState(
        trade=trade,
        voided=trade_id in voided_trade_ids(conn),
        fills=fills,
        entry_fills=tuple(f for f in fills if f.action == "entry"),
        vwap=vwap,
        fill_ids=tuple(fill_ids),
    )


def _stored_value(state: _SyncState) -> tuple[float, str]:
    """C-2 (B): one entry fill -> its price verbatim; several -> raw VWAP."""
    if len(state.entry_fills) == 1:
        return float(state.entry_fills[0].price), STORED_RULE_SINGLE
    assert state.vwap is not None  # the gates ran first
    return state.vwap, STORED_RULE_VWAP


def _resolve_command(discrepancy_id: int) -> str:
    return (
        f"swing journal discrepancy resolve {discrepancy_id} "
        f"--resolution journal_corrected --reason \"{_RESOLVE_REASON}\""
    )


def _apply_command(trade_id: int, discrepancy_id: int) -> str:
    return (
        f"{SYNC_COMMAND} {trade_id} --discrepancy-id {discrepancy_id} "
        f"--reason \"{_APPLY_REASON}\""
    )


def _divergence_rows(conn: sqlite3.Connection, trade_id: int) -> list[Any]:
    """The trade's OPEN divergence rows, in BOTH representations: the
    dedicated type, or a pre-0035 row carrying the discriminator (the A-5
    classify-skip predicate itself, so the two cannot drift)."""
    from swing.data.repos.reconciliation import (
        _DISCREPANCY_SELECT_COLUMNS,
        _row_to_discrepancy,
    )
    from swing.trades.schwab_reconciliation import (
        _is_internal_consistency_diagnostic,
    )

    rows = conn.execute(
        f"SELECT {_DISCREPANCY_SELECT_COLUMNS} "  # noqa: S608 -- a constant
        "FROM reconciliation_discrepancies "
        "WHERE trade_id = ? AND resolution = 'unresolved' "
        "ORDER BY discrepancy_id ASC",
        (trade_id,),
    ).fetchall()
    return [
        d for d in (_row_to_discrepancy(r) for r in rows)
        if d.discrepancy_type == _A5_TYPE
        or _is_internal_consistency_diagnostic(d)
    ]


def _recorded_evidence(row: Any) -> tuple[list[int], float] | None:
    """A divergence row's recorded ``(entry_fill_ids, entry_fill_vwap)``, or
    ``None`` when either is missing or malformed."""
    try:
        payload = json.loads(row.actual_value_json or "")
    except (TypeError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    ids = payload.get("entry_fill_ids")
    vwap = payload.get("entry_fill_vwap")
    if not isinstance(ids, list) or isinstance(vwap, bool) \
            or not isinstance(vwap, (int, float)):
        return None
    try:
        return [int(x) for x in ids], float(vwap)
    except (TypeError, ValueError):
        return None


def _classify_answered(
    rows: Sequence[Any], *, fill_ids: Sequence[int], stored: float,
) -> tuple[list[int], list[LeftOpenRow]]:
    """C-3 (B): split open divergence rows into those a write of ``stored``
    over the entry-fill set ``fill_ids`` ANSWERS, and those it leaves open."""
    from swing.trades.schwab_reconciliation import _fills_trades_agree

    current = sorted(set(int(i) for i in fill_ids))
    answered: list[int] = []
    left_open: list[LeftOpenRow] = []
    for row in rows:
        did = int(row.discrepancy_id)
        evidence = _recorded_evidence(row)
        if evidence is None:
            reason = "evidence lacks entry_fill_ids/entry_fill_vwap"
        else:
            recorded_ids, recorded_vwap = evidence
            if sorted(set(recorded_ids)) != current:
                reason = (f"recorded entry_fill_ids {sorted(recorded_ids)} "
                          f"!= current {current}")
            elif not _fills_trades_agree(recorded_vwap, stored):
                reason = (f"recorded VWAP {recorded_vwap!r} "
                          f"!= written {stored!r}")
            else:
                answered.append(did)
                continue
        left_open.append(LeftOpenRow(did, reason, _resolve_command(did)))
    return answered, left_open


def _sync_heads(conn: sqlite3.Connection, trade_id: int,
                *, exclude: int | None = None) -> list[int]:
    """The trade's unsuperseded sync rows (the identity mark: ``trades`` /
    ``entry_price``), oldest first."""
    sql = (
        "SELECT correction_id FROM reconciliation_corrections "
        "WHERE affected_table = 'trades' AND field_name = 'entry_price' "
        "AND affected_row_id = ? AND superseded_by_correction_id IS NULL"
    )
    params: list[Any] = [trade_id]
    if exclude is not None:
        sql += " AND correction_id != ?"
        params.append(exclude)
    rows = conn.execute(sql + " ORDER BY correction_id", params).fetchall()
    return [int(r[0]) for r in rows]


def _review_log_ids_a_sync_supersedes(
    conn: sqlite3.Connection, trade_id: int,
) -> tuple[int, ...]:
    """The ``review_log`` rows ``_supersede_review_log_for_trade_close``
    points at a correction on this trade: completed reviews whose period
    covers the trade's latest non-entry fill date. A READ of the same
    predicate, for the dry run; the apply test compares the two."""
    row = conn.execute(
        "SELECT MAX(fill_datetime) FROM fills "
        "WHERE trade_id = ? AND action IN ('exit', 'trim', 'stop')",
        (trade_id,),
    ).fetchone()
    if row is None or row[0] is None:
        return ()
    close_date = str(row[0])[:10]
    rows = conn.execute(
        "SELECT review_id FROM review_log WHERE completed_date IS NOT NULL "
        "AND period_start <= ? AND ? <= period_end ORDER BY review_id",
        (close_date, close_date),
    ).fetchall()
    return tuple(int(r[0]) for r in rows)


def _seam_text(conn: sqlite3.Connection, trade_id: int, *, seam_date: str,
               pre: float, stored: float, first_sync: bool) -> str:
    """RD-4's seam: the persisted ``daily_management_records`` are history,
    written on the basis in effect before this correction."""
    n, first, last = conn.execute(
        "SELECT COUNT(*), MIN(data_asof_session), MAX(data_asof_session) "
        "FROM daily_management_records WHERE trade_id = ?",
        (trade_id,),
    ).fetchone()
    if n:
        records = (f"{n} persisted daily_management_records for this trade "
                   f"(data_asof_session {first}..{last})")
    else:
        records = "no persisted daily_management_records for this trade"
    if first_sync:
        basis = f"are on the typed entry_price basis {pre!r}"
    else:
        basis = (f"predate this correction (the entry_price basis "
                 f"immediately before it: {pre!r}; the prior sync rows name "
                 f"the earlier seams)")
    return (f"seam {seam_date}: {records} {basis}; snapshots written after "
            f"this correction use {stored!r}.")


def _gate_refusal(conn: sqlite3.Connection, state: _SyncState,
                  ) -> EntryPriceSyncRefused | None:
    """The first failing gate, in the ruled order: voided -> no entry fill ->
    VWAP not finite -> not diverging. ``None`` when the pair DIVERGES."""
    from swing.trades.schwab_reconciliation import (
        _FILLS_TRADES_DISPLAY_TOLERANCE,
        _fills_trades_agree,
    )

    t = state.trade
    pre = float(t.entry_price)
    if state.voided:
        return VoidedTrade(
            f"trade {t.id} ({t.ticker}) is voided: the void is the "
            f"disposition, so entry_price stays {pre!r}. Nothing was written."
        )
    if state.vwap is None:
        return NoEntryFill(
            f"trade {t.id} ({t.ticker}) has no entry fill (entry fills: 0 of "
            f"{len(state.fills)} fills on this trade): there is no entry-fill "
            f"VWAP to follow, so entry_price stays {pre!r} as typed. Nothing "
            "was written."
        )
    if not math.isfinite(state.vwap):
        return VwapNotFinite(
            f"trade {t.id} ({t.ticker}): the entry-fill VWAP is not finite "
            f"({state.vwap!r}, over entry fills {list(state.fill_ids)}); "
            f"entry_price stays {pre!r}. Nothing was written."
        )
    if _fills_trades_agree(state.vwap, pre):
        open_rows = _divergence_rows(conn, int(t.id))
        tail = ""
        if open_rows:
            tail = (
                f" {len(open_rows)} open fills-vs-trades divergence row(s) on "
                "this trade no longer describe a divergence; close each "
                "with: " + "; ".join(
                    _resolve_command(int(r.discrepancy_id))
                    for r in open_rows) + "."
            )
        return NothingToDo(
            f"nothing to do: trade {t.id} ({t.ticker}) entry_price {pre!r} "
            f"already agrees with the entry-fill VWAP {state.vwap!r} "
            f"(difference {abs(state.vwap - pre)!r} <= tolerance "
            f"{_FILLS_TRADES_DISPLAY_TOLERANCE!r}).{tail} Nothing was written."
        )
    return None


def compute_entry_price_sync_view(
    conn: sqlite3.Connection, *, trade_id: int,
) -> EntryPriceSyncView:
    """The dry run: what the sync would write for ``trade_id``. A pure read.

    Raises the gate refusals in the ruled order -- ``TradeNotFound`` ->
    ``VoidedTrade`` -> ``NoEntryFill`` -> ``VwapNotFinite`` ->
    ``NothingToDo``."""
    from swing.data.repos.trades import _share_weighted_realized_r
    from swing.trades.schwab_reconciliation import (
        _FILLS_TRADES_DISPLAY_TOLERANCE,
    )

    state = _read_state(conn, trade_id)
    refusal = _gate_refusal(conn, state)
    if refusal is not None:
        raise refusal
    assert state.vwap is not None
    t = state.trade
    pre = float(t.entry_price)
    stored, rule = _stored_value(state)
    stop = float(t.initial_stop)
    exits = [(float(f.price), float(f.quantity))
             for f in state.fills if f.action != "entry"]

    def realized(basis: float) -> float | None:
        if not exits:
            return None
        return _share_weighted_realized_r(
            entry_price=basis, initial_stop=stop,
            initial_shares=t.initial_shares, fills=exits,
        )

    answered, left_open = _classify_answered(
        _divergence_rows(conn, trade_id), fill_ids=state.fill_ids,
        stored=stored,
    )
    candidates = tuple(sorted(answered, reverse=True))
    heads = _sync_heads(conn, trade_id)
    return EntryPriceSyncView(
        trade_id=trade_id,
        ticker=t.ticker,
        state=t.state,
        voided=state.voided,
        fill_count=len(state.fills),
        entry_fills=tuple((int(f.fill_id), float(f.quantity), float(f.price))
                          for f in state.entry_fills),
        vwap=state.vwap,
        fill_ids=state.fill_ids,
        pre=pre,
        stored=stored,
        stored_rule=rule,
        tolerance=_FILLS_TRADES_DISPLAY_TOLERANCE,
        diff_before=abs(state.vwap - pre),
        diff_after=abs(state.vwap - stored),
        initial_stop=stop,
        risk_old=pre - stop,
        risk_new=stored - stop,
        plus1r_old=pre + (pre - stop),
        plus1r_new=stored + (stored - stop),
        plus2r_old=pre + 2 * (pre - stop),
        plus2r_new=stored + 2 * (stored - stop),
        has_exit_fills=bool(exits),
        realized_R_old=realized(pre),
        realized_R_new=realized(stored),
        hypothesis_label=t.hypothesis_label,
        entry_intent=t.entry_intent,
        review_log_ids=_review_log_ids_a_sync_supersedes(conn, trade_id),
        prior_sync_head=heads[-1] if heads else None,
        seam_text=_seam_text(
            conn, trade_id,
            seam_date=datetime.now(UTC).date().isoformat(),
            pre=pre, stored=stored, first_sync=not heads,
        ),
        will_resolve=tuple(answered),
        stays_open=tuple(left_open),
        candidate_anchor_ids=candidates,
        apply_command=(_apply_command(trade_id, candidates[0])
                       if candidates else None),
    )
