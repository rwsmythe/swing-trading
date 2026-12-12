"""D113 -- ``trades.entry_price`` follows the trade's entry fills.

RD's ruling (2026-12-12): ``trades.entry_price`` is the POSITION's entry
price, the entry-fill VWAP. The typed value stays recoverable from the
correction row's pre-image and the entry ``trade_events`` payload, never from
the column. RD's precondition: the operation writes only where a FINITE
entry-fill VWAP exists; a trade with no entry fill keeps its typed price and
is refused with a COUNT, never skipped silently.

This module holds the read-only view of that operation, its typed refusals,
and ``_sync_entry_price_inner`` -- the ONE statement in ``swing/`` that
writes ``trades.entry_price`` after the entry INSERT (C-6 (A)). The inner
never owns a transaction: the caller holds one (or a savepoint) and owns the
rollback. In ``mode="exit"`` every gate is a typed refusal; in
``mode="root"`` a gate is a no-op (a refusal would roll back the caller's
own fill correction) and root-mode logging names what is abnormal and
nothing else (L-CHARC-PLAN condition 2). A RAISE from the inner in either
mode fails the caller's whole act (condition 1).

THE IDENTITY MARK of every sync row is ``affected_table = 'trades' AND
field_name = 'entry_price'``; sync rows chain per trade (SF-2 (b)): each new
sync row supersedes the trade's prior sync head, whatever discrepancy either
cites.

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
import logging
import math
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, NamedTuple

logger = logging.getLogger(__name__)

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


class AnchorRefused(EntryPriceSyncRefused):  # noqa: N818 -- plan-named refusal
    """C-4 (B) / L15: the apply's ``--discrepancy-id`` is missing, or is not an
    OPEN divergence row of this trade that THIS write answers. The message
    names the candidates and the exact apply command (or, with none, what
    produces one)."""


class ReasonRequired(EntryPriceSyncRefused):  # noqa: N818 -- plan-named refusal
    """The apply needs a non-empty operator reason."""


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
    # R1-01: why a realized R is undefined on a trade WITH exit fills (the
    # formula's two ill-defined cases); ``None`` when the R is defined or the
    # trade has no exit fill. The R itself stays ``None``: never fabricated.
    realized_R_old_undefined_reason: str | None  # noqa: N815
    realized_R_new_undefined_reason: str | None  # noqa: N815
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


def _realized_r_undefined_reason(*, basis: float, stop: float,
                                 initial_shares: int) -> str:
    """Why ``swing.data.repos.trades._share_weighted_realized_r`` returned
    ``None`` on ``basis``: its two ill-defined cases (zero risk per share,
    zero ``initial_shares``), each named. R1-01: the dry run prints this in
    place of a number -- never a traceback, never a fabricated R."""
    reasons = []
    if basis - stop == 0:  # the formula's own test: risk_per_share == 0
        reasons.append(f"risk per share is zero: the basis {basis!r} equals "
                       f"initial_stop {stop!r}")
    if initial_shares == 0:
        reasons.append("initial_shares is 0")
    return "; ".join(reasons) or "the share-weighted R formula returned None"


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

    def realized(basis: float) -> tuple[float | None, str | None]:
        """(R, why it is undefined): ``(None, None)`` with no exit fill."""
        if not exits:
            return None, None
        value = _share_weighted_realized_r(
            entry_price=basis, initial_stop=stop,
            initial_shares=t.initial_shares, fills=exits,
        )
        if value is not None:
            return value, None
        return None, _realized_r_undefined_reason(
            basis=basis, stop=stop, initial_shares=t.initial_shares)

    r_old, r_old_why = realized(pre)
    r_new, r_new_why = realized(stored)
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
        realized_R_old=r_old,
        realized_R_new=r_new,
        realized_R_old_undefined_reason=r_old_why,
        realized_R_new_undefined_reason=r_new_why,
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


# ---------------------------------------------------------------------------
# The writer (caller-tx inner): the ONE operation both callers run.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EntryPriceSyncResult:
    """What one sync wrote."""

    correction_id: int
    trade_id: int
    prior_sync_head: int | None
    pre: float
    stored: float
    vwap: float
    fill_ids: tuple[int, ...]
    stored_rule: str
    answered_ids: tuple[int, ...]
    left_open: tuple[LeftOpenRow, ...]
    review_log_ids: tuple[int, ...]
    seam_text: str


_GATE_NAMES: dict[type, str] = {
    VoidedTrade: "voided",
    NoEntryFill: "no_entry_fill",
    VwapNotFinite: "vwap_not_finite",
    NothingToDo: "not_diverging",
}

_MODES = ("exit", "root")
_APPLIED_BY = ("auto", "operator")


def _warn_left_open(trade_id: int, caller: str,
                    rows: Sequence[LeftOpenRow]) -> None:
    """Condition 2: in root mode nobody reads ``left_open``, so the rows a
    root call leaves open are named in ONE WARNING -- each id, its reason and
    the command that closes it."""
    logger.warning(
        "D113 root sync after %s: trade %d leaves %d fills-vs-trades "
        "divergence row(s) open; close each: %s",
        caller, trade_id, len(rows),
        "; ".join(f"{r.discrepancy_id} ({r.reason}): {r.resolve_command}"
                  for r in rows),
    )


def _log_root_gate(conn: sqlite3.Connection, state: _SyncState,
                   refusal: EntryPriceSyncRefused, caller: str) -> None:
    """Condition 2: voided / no entry fill / non-finite are ABNORMAL after an
    entry-fill write and log one WARNING each; not-diverging is the ORDINARY
    outcome of a quantity- or fee-only write and logs DEBUG -- unless the
    trade carries open divergence rows, which this call leaves open."""
    gate = _GATE_NAMES[type(refusal)]
    trade_id = int(state.trade.id)
    if not isinstance(refusal, NothingToDo):
        logger.warning(
            "D113 root sync after %s: trade %d gate %s, so entry_price is "
            "left as it is and no sync row is written: %s",
            caller, trade_id, gate, refusal,
        )
        return
    open_rows = _divergence_rows(conn, trade_id)
    if not open_rows:
        logger.debug(
            "D113 root sync after %s: trade %d gate %s (entry_price %r "
            "agrees with the entry-fill VWAP %r); nothing to write",
            caller, trade_id, gate, float(state.trade.entry_price),
            state.vwap,
        )
        return
    reason = (f"no divergence remains: entry_price "
              f"{float(state.trade.entry_price)!r} agrees with the entry-fill "
              f"VWAP {state.vwap!r}")
    _warn_left_open(trade_id, caller, [
        LeftOpenRow(int(r.discrepancy_id), reason,
                    _resolve_command(int(r.discrepancy_id)))
        for r in open_rows
    ])


def _sync_entry_price_inner(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    discrepancy_id: int,
    run_id: int,
    applied_by: str,
    act_correction_id: int | None,
    correction_reason: str,
    mode: str,
) -> EntryPriceSyncResult | None:
    """Set ``trades.entry_price`` to the entry-fill VWAP (C-2 (B) value) and
    record it. CALLER OWNS THE TRANSACTION: never commits, never rolls back,
    no ``with conn:``.

    ``discrepancy_id`` / ``run_id`` are what the correction row cites: the
    exit's validated anchor, or the act's own discrepancy and run (root).
    ``act_correction_id`` is the act's correction row (root) or ``None``
    (exit). Returns ``None`` only in root mode, at a gate, having written
    nothing. Steps (plan section 1): read -> gates -> the literal UPDATE ->
    the postcondition through the shared predicate -> the correction row ->
    the chain (SF-2 (b)) -> resolve the ANSWERED divergence rows (C-3 (B)) ->
    the review_log supersede (RD-3 (a)) -> the trade_events row."""
    from swing.data.models import ReconciliationCorrection
    from swing.data.repos.fills import list_fills_for_trade
    from swing.data.repos.reconciliation_corrections import (
        insert_correction,
        update_superseded_by,
    )
    from swing.trades.reconciliation_auto_correct import (
        _emit_trade_events_correction,
        _maybe_get_active_risk_policy_id,
        _supersede_review_log_for_trade_close,
        _utc_now_iso_ms,
    )
    from swing.trades.schwab_reconciliation import (
        _entry_fill_vwap,
        _fills_trades_agree,
    )

    # A root RAISE must never be a ValueError: the pivot's auto-redirect
    # branch reads ValueError as "redirect declined" (L-CHARC-PLAN cond. 1).
    if mode not in _MODES or applied_by not in _APPLIED_BY:
        raise RuntimeError(
            f"D113 sync: mode {mode!r} / applied_by {applied_by!r} is not one "
            f"of {_MODES} / {_APPLIED_BY}")
    caller = (("the exit" if act_correction_id is None
               else f"correction {act_correction_id}")
              + f" on discrepancy {discrepancy_id}")

    # 1. Read.
    try:
        state = _read_state(conn, trade_id)
    except TradeNotFound as exc:
        if mode == "exit":
            raise
        raise RuntimeError(f"D113 root sync after {caller}: {exc}") from exc

    # 2. Gates, in the ruled order.
    refusal = _gate_refusal(conn, state)
    if refusal is not None:
        if mode == "exit":
            raise refusal
        _log_root_gate(conn, state, refusal, caller)
        return None
    assert state.vwap is not None
    pre = float(state.trade.entry_price)
    stored, rule = _stored_value(state)

    # 3. THE write: a literal statement, the only one in swing/ that sets
    # trades.entry_price after the entry INSERT (C-6 (A)). It does NOT pass
    # through the generic corrector's reserved-field check (C-5 (iv)).
    cur = conn.execute(
        "UPDATE trades SET entry_price = ? WHERE id = ?", (stored, trade_id))
    if cur.rowcount != 1:
        raise RuntimeError(
            f"D113 sync: UPDATE trades touched {cur.rowcount} rows for trade "
            f"{trade_id}")

    # 4. Postcondition on what was STORED, through the shared A-5 predicate.
    written = conn.execute(
        "SELECT entry_price FROM trades WHERE id = ?", (trade_id,),
    ).fetchone()[0]
    vwap_now, _ids = _entry_fill_vwap(list_fills_for_trade(conn, trade_id))
    if vwap_now is None or not _fills_trades_agree(vwap_now, written):
        raise RuntimeError(
            f"D113 sync postcondition failed for trade {trade_id}: stored "
            f"entry_price {written!r} does not agree with the entry-fill VWAP "
            f"{vwap_now!r} under the A-5 predicate")

    # 5. The correction row (shapes: plan section 1).
    heads_before = _sync_heads(conn, trade_id)
    applied_at = _utc_now_iso_ms()
    seam = _seam_text(conn, trade_id, seam_date=applied_at[:10], pre=pre,
                      stored=stored, first_sync=not heads_before)
    if applied_by == "auto":
        action, choice = "auto_applied", None
    else:
        action, choice = "operator_resolved_ambiguity", SYNC_CORRECTION_CHOICE
    correction_id = insert_correction(conn, ReconciliationCorrection(
        correction_id=0,  # assigned by the INSERT
        discrepancy_id=discrepancy_id,
        correction_action=action,
        correction_choice=choice,
        affected_table="trades",
        affected_row_id=trade_id,
        field_name="entry_price",
        pre_correction_value_json=json.dumps({"entry_price": pre},
                                             sort_keys=True),
        source_canonical_value_json=json.dumps({
            "act_correction_id": act_correction_id,
            "entry_fill_ids": list(state.fill_ids),
            "entry_fill_vwap": state.vwap,
            "stored_rule": rule,
        }, sort_keys=True),
        applied_value_json=json.dumps({"entry_price": stored},
                                      sort_keys=True),
        operator_truth_value_json=None,
        applied_at=applied_at,
        applied_by=applied_by,
        correction_set_id=None,
        superseded_by_correction_id=None,
        risk_policy_id_at_correction=_maybe_get_active_risk_policy_id(conn),
        schwab_api_call_id=None,
        reconciliation_run_id=run_id,
        correction_reason=f"{correction_reason} -- {seam}",
        notes=None,
    ))

    # 5a. The sync chain (SF-2 (b)): key (trades, trade_id, entry_price).
    prior = _sync_heads(conn, trade_id, exclude=correction_id)
    if len(prior) > 1:
        raise RuntimeError(
            f"D113 sync: trade {trade_id} carries more than one unsuperseded "
            f"entry_price sync row {prior}; every sync supersedes its "
            "predecessor, so this is a corrupted chain")
    prior_head = prior[0] if prior else None
    if prior_head is not None:
        update_superseded_by(conn, correction_id=prior_head,
                             superseded_by_correction_id=correction_id)

    # 6. Resolve the ANSWERED divergence rows (C-3 (B)), and only those.
    answered, left_open = _classify_answered(
        _divergence_rows(conn, trade_id), fill_ids=state.fill_ids,
        stored=stored)
    resolved_at = _utc_now_iso_ms()
    for did in answered:
        cur = conn.execute(
            "UPDATE reconciliation_discrepancies SET "
            "resolution = 'journal_corrected', resolution_reason = ?, "
            "resolved_at = ?, resolved_by = ? "
            "WHERE discrepancy_id = ? AND resolution = 'unresolved'",
            (f"D113: correction {correction_id} set trades.entry_price to "
             f"{stored!r}, the entry-fill VWAP over fills "
             f"{list(state.fill_ids)}; this finding is answered",
             resolved_at, applied_by, did),
        )
        if cur.rowcount != 1:
            raise RuntimeError(
                f"D113 sync: resolving divergence row {did} touched "
                f"{cur.rowcount} rows")

    # 7. RD-3 (a): a completed review covering the close date points at the
    # row that moved the R basis (a no-op on a trade with no exit fill).
    review_ids = _review_log_ids_a_sync_supersedes(conn, trade_id)
    _supersede_review_log_for_trade_close(
        conn, trade_id=trade_id, new_correction_id=correction_id)

    # 8. The trade_events row (the existing correction payload shape).
    _emit_trade_events_correction(
        conn, trade_id=trade_id, correction_id=correction_id,
        affected_table="trades", affected_row_id=trade_id,
        field_name="entry_price", pre_value=pre, applied_value=stored)

    if mode == "root" and left_open:
        _warn_left_open(trade_id, caller, left_open)

    return EntryPriceSyncResult(
        correction_id=correction_id,
        trade_id=trade_id,
        prior_sync_head=prior_head,
        pre=pre,
        stored=stored,
        vwap=state.vwap,
        fill_ids=state.fill_ids,
        stored_rule=rule,
        answered_ids=tuple(answered),
        left_open=tuple(left_open),
        review_log_ids=review_ids,
        seam_text=seam,
    )


# ---------------------------------------------------------------------------
# The exit: the own-transaction outer the CLI drives.
# ---------------------------------------------------------------------------


def _rollback_or_raise_d73(conn: sqlite3.Connection, original: BaseException,
                           op: str) -> None:
    """Roll back only an open transaction; a rollback that ALSO fails is
    raised CHAINED with ONE ERROR record naming both and the discard.

    D113's module-local copy of the D73 shape (``swing/trades/exit.py``
    ``_rollback_or_raise``, the S-D39 template): with an INTERRUPT in flight
    (``original`` is not an ``Exception``) THE INTERRUPT PROPAGATES and the
    cleanup failure rides as its explicit cause, so an outer ``except
    Exception`` can never contain the operator's stop signal wearing an
    ``OperationalError``; with an ordinary error in flight the cleanup error
    propagates, chained from it. Neither is swallowed."""
    if not conn.in_transaction:
        return
    try:
        conn.rollback()
    except BaseException as cleanup_error:  # noqa: BLE001 -- the CLASS
        from swing.trades.entry import log_contained_note
        interrupted = not isinstance(original, Exception)
        still = conn.in_transaction
        log_contained_note(
            logger, original if interrupted else cleanup_error,
            "D113: %s failed (%s) AND the rollback of its transaction failed "
            "(%s); in_transaction reads %s after the failed rollback; this "
            "connection MUST BE DISCARDED either way.",
            op, original, cleanup_error, still)
        if interrupted:
            raise original from cleanup_error
        raise cleanup_error from original


def _anchor_refusal(view: EntryPriceSyncView, why: str) -> AnchorRefused:
    if view.candidate_anchor_ids:
        hint = (f"candidates (the open divergence rows this write answers, "
                f"newest first): {list(view.candidate_anchor_ids)}; apply "
                f"with: {view.apply_command}")
    else:
        hint = ("no open divergence row on this trade is answered by this "
                "write; the next reconciliation run produces one: swing "
                "schwab fetch --orders, or the nightly pipeline")
    return AnchorRefused(f"{why}. {hint}. Nothing was written.")


def _check_anchor(conn: sqlite3.Connection, view: EntryPriceSyncView,
                  discrepancy_id: int | None) -> None:
    """C-4 (B) within C-3 (L15): the anchor must be an OPEN divergence row of
    THIS trade that THIS write ANSWERS -- a correction row citing a finding it
    does not answer would leave its own cited finding open."""
    from swing.data.repos.reconciliation import get_discrepancy
    from swing.trades.schwab_reconciliation import (
        _is_internal_consistency_diagnostic,
    )

    trade_id = view.trade_id
    if discrepancy_id is None:
        raise _anchor_refusal(
            view, f"--discrepancy-id is required to apply the sync to trade "
                  f"{trade_id}")
    disc = get_discrepancy(conn, discrepancy_id)
    if disc is None:
        raise _anchor_refusal(view, f"discrepancy {discrepancy_id} not found")
    if disc.trade_id != trade_id:
        raise _anchor_refusal(
            view, f"discrepancy {discrepancy_id} is not on trade {trade_id} "
                  f"(it names trade {disc.trade_id})")
    if not (disc.discrepancy_type == _A5_TYPE
            or _is_internal_consistency_diagnostic(disc)):
        raise _anchor_refusal(
            view, f"discrepancy {discrepancy_id} is a "
                  f"{disc.discrepancy_type} row, not a fills-vs-trades "
                  "divergence row")
    if disc.resolution != "unresolved":
        raise _anchor_refusal(
            view, f"discrepancy {discrepancy_id} is not open (resolution "
                  f"{disc.resolution})")
    if discrepancy_id not in view.will_resolve:
        stale = {r.discrepancy_id: r for r in view.stays_open}.get(
            discrepancy_id)
        detail = (f" ({stale.reason}); close it with: {stale.resolve_command}"
                  if stale is not None else "")
        raise _anchor_refusal(
            view, f"discrepancy {discrepancy_id} is a divergence row this "
                  f"write does NOT answer{detail}")


def sync_entry_price(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    discrepancy_id: int | None,
    reason: str,
) -> EntryPriceSyncResult:
    """THE EXIT: set ``trades.entry_price`` to the entry-fill VWAP for one
    trade, citing the operator's anchor, in its own transaction.

    Rejects a caller-held transaction (``CallerHeldTransactionError``); owns
    ``BEGIN IMMEDIATE`` / COMMIT; re-reads the view INSIDE the transaction
    (a dry run's view is never trusted at apply); refuses in the ruled order
    ``TradeNotFound`` -> ``VoidedTrade`` -> ``NoEntryFill`` ->
    ``VwapNotFinite`` -> ``NothingToDo`` -> ``AnchorRefused``; on any failure
    rolls back in the D73 shape and re-raises."""
    from swing.trades.reconciliation_auto_correct import (
        CallerHeldTransactionError,
    )

    if conn.in_transaction:
        raise CallerHeldTransactionError(
            "sync_entry_price must be called with no open transaction; "
            "compose via _sync_entry_price_inner inside an existing tx")
    operator_reason = (reason or "").strip()
    if not operator_reason:
        raise ReasonRequired(
            "--reason is required to apply the sync (it is recorded on the "
            "correction row). Nothing was written.")
    try:
        conn.execute("BEGIN IMMEDIATE")
        view = compute_entry_price_sync_view(conn, trade_id=trade_id)
        _check_anchor(conn, view, discrepancy_id)
        assert discrepancy_id is not None
        run_id = conn.execute(
            "SELECT run_id FROM reconciliation_discrepancies "
            "WHERE discrepancy_id = ?", (discrepancy_id,),
        ).fetchone()[0]
        result = _sync_entry_price_inner(
            conn, trade_id=trade_id, discrepancy_id=discrepancy_id,
            run_id=int(run_id), applied_by="operator", act_correction_id=None,
            correction_reason=operator_reason, mode="exit",
        )
        assert result is not None  # exit mode refuses; it never returns None
        conn.commit()
        return result
    except BaseException as exc:  # noqa: BLE001 -- S-D39 / D73
        _rollback_or_raise_d73(conn, exc, "sync_entry_price")
        raise
