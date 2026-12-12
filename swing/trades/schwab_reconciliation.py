"""Schwab-API reconciliation service (Phase 11 Sub-bundle B T-B.4).

Mirrors `swing/trades/reconciliation.py:run_tos_reconciliation` shape per
plan §A.4 + §H.5. The function:

  - REJECTs caller-held transactions (Phase 8 R3→R4 lesson).
  - Owns BEGIN IMMEDIATE / COMMIT / ROLLBACK.
  - INSERTs reconciliation_runs row with `source='schwab_api'` +
    `schwab_api_call_id` populated.
  - Emits discrepancies for the 8 types Schwab data can surface:
    stop_mismatch, position_qty_mismatch, close_price_mismatch,
    entry_price_mismatch, unmatched_open_fill, unmatched_close_fill,
    cash_movement_mismatch, equity_delta.
  - On mid-emit failure: PRESERVES the run row via UPDATE state='failed'
    in a separate transaction (matches Phase 9 Sub-bundle B precedent).
  - Reuses Phase 9 Sub-bundle B `MATERIAL_BY_TYPE` lookup at INSERT time
    (Codex R1 M#2 lesson — material is authoritative at the lookup, NOT
    caller-supplied).

V1 scope: detection-only. Operator-side disposition uses the existing
`swing journal discrepancy {list,show,resolve}` CLI from Phase 9 Sub-bundle
B (the resolve helper is `swing.trades.reconciliation.resolve_discrepancy`;
NO new resolution surface required).

V1 fill-matching heuristic is INTENTIONALLY conservative (per plan §H.5
notes + spec §3.7 fill-matching subset):
  - Match by `(ticker, instruction → side, quantity, price-within-tolerance)`.
  - Schwab order_type ∈ {'STOP', 'STOP_LIMIT', 'TRAILING_STOP'} feeds
    stop_mismatch checks against journal `current_stop`.
  - Unmatched journal fills with no Schwab counterpart emit
    unmatched_open_fill / unmatched_close_fill (per journal_fill.action).
  - position_qty checks compare `schwab_account.positions` quantities
    against open journal trades (best-effort; V2 strengthens fill-side
    aggregation).
"""
from __future__ import annotations

import contextlib
import functools as _functools
import json
import logging
import math
import re
import sqlite3
from dataclasses import dataclass
from datetime import date as _date
from typing import Any

from swing.data.datetime_helpers import now_ms
from swing.data.repos import reconciliation as repo
from swing.data.repos.cash import list_cash
from swing.data.repos.fills import list_fills_for_trade
from swing.data.repos.trades import list_closed_trades, list_open_trades
from swing.evaluation.dates import sessions_behind
from swing.trades.equity import current_equity, list_all_exitshape_via_fills
from swing.trades.reconciliation import (
    DISCREPANCY_TYPES,
    MATERIAL_BY_TYPE,
    DiscrepancyResolutionStateError,
    resolve_discrepancy,
)
from swing.trades.reconciliation_auto_correct import (
    InvalidOverrideComboError,
    ReCorrectionContradictionError,
    ValidatorRejectedError,
    _apply_tier1_correction_inner,
    _apply_tier2_resolution_inner,
    _SandboxAutoRedirectShortCircuit,
    _stamp_pending_ambiguity_inner,
    _validate_override_combo,
)
from swing.trades.reconciliation_classifier import (
    _MAX_TIER1_SESSION_DISTANCE,
    _expected_execution_sides,
    classify_discrepancy,
)
from swing.trades.reconciliation_validators import default_validator_chain

log = logging.getLogger(__name__)


# Stop-order types that drive stop_mismatch detection.
_STOP_ORDER_TYPES = frozenset({"STOP", "STOP_LIMIT", "TRAILING_STOP", "TRAILING_STOP_LIMIT"})


# Working/armed status values that count for active stop-detection.
_ACTIVE_STOP_STATUSES = frozenset({
    "WORKING", "WAIT_TRG", "ACCEPTED", "PENDING_ACTIVATION", "QUEUED",
})


# Schwab transaction-type sets for cash_movement_mismatch matching.
# Codex R2 M#3 fix — ELECTRONIC_FUND is direction-ambiguous (Schwab uses
# it for both inbound + outbound EFTs); we list it in BOTH sets and use
# the sign of `net_amount` to disambiguate at match time.
_SCHWAB_DEPOSIT_TYPES = frozenset({
    "ACH_RECEIPT", "WIRE_IN", "CASH_RECEIPT", "ELECTRONIC_FUND",
})
_SCHWAB_WITHDRAW_TYPES = frozenset({
    "ACH_DISBURSEMENT", "WIRE_OUT", "CASH_DISBURSEMENT", "ELECTRONIC_FUND",
})


# ===========================================================================
# Arc 4b — auto-ingestion classifier + dedup ladder (step 6.5).
# ===========================================================================

# Deterministic deposit/withdraw Schwab types (sign-independent direction).
_CASH_DEPOSIT_TX_TYPES = frozenset({"ACH_RECEIPT", "WIRE_IN", "CASH_RECEIPT"})
_CASH_WITHDRAW_TX_TYPES = frozenset(
    {"ACH_DISBURSEMENT", "WIRE_OUT", "CASH_DISBURSEMENT"}
)
# Sign-disambiguated types (direction follows net_amount sign).
_CASH_SIGNED_TX_TYPES = frozenset({"ELECTRONIC_FUND", "JOURNAL"})
# Skip BY DESIGN — trade cash already enters the ledger via realized P&L. ONLY
# the two types the spec §4.1 table authorizes; TRADE_CORRECTION is NOT here
# (Codex R5): the reference is silent on its semantics, so Arc 4 must not assume
# it is trade-cash-realized-P&L — a nonzero TRADE_CORRECTION falls through to the
# unknown-type skip_warn branch (surfaced, never silently swallowed).
_CASH_SKIP_TX_TYPES = frozenset({"TRADE", "RECEIVE_AND_DELIVER"})
# Skip but WARN when net_amount != 0 (visibility without guessing).
_CASH_SKIP_WARN_TX_TYPES = frozenset(
    {"MEMORANDUM", "MARGIN_CALL", "MONEY_MARKET", "SMA_ADJUSTMENT"}
)

# Journal-cash kind -> the Schwab transaction types that can match it (step-7
# journal→source scan, Arc 4b Task 7). interest/dividend/fee all ride
# DIVIDEND_OR_INTEREST; the SIGN of net_amount disambiguates income (+) vs
# fee (−). deposit/withdraw reuse the existing direction sets (which carry the
# sign-ambiguous ELECTRONIC_FUND in both).
_CASH_KIND_TO_SCHWAB_TYPES: dict[str, frozenset[str]] = {
    "deposit": _SCHWAB_DEPOSIT_TYPES,
    "withdraw": _SCHWAB_WITHDRAW_TYPES,
    "interest": frozenset({"DIVIDEND_OR_INTEREST"}),
    "dividend": frozenset({"DIVIDEND_OR_INTEREST"}),
    "fee": frozenset({"DIVIDEND_OR_INTEREST"}),
}
# Kinds whose matching Schwab net_amount must be POSITIVE (income/inflow).
_CASH_KIND_SIGN_POSITIVE = frozenset({"deposit", "interest", "dividend"})

# DIVIDEND_OR_INTEREST description markers. EMPTY by operator decision
# (2026-06-11): the live account has no dividend/interest history at the epoch,
# so every DIVIDEND_OR_INTEREST flags tier-2 (the safe default, spec §4.1). Real
# markers are seeded post-merge from a captured live payload (Task 11 runbook
# step 2) — NEVER invent strings (feedback_adversarial_review_verify_data_shapes).
_DIVIDEND_MARKERS: frozenset[str] = frozenset()
_INTEREST_MARKERS: frozenset[str] = frozenset()


@dataclass(frozen=True)
class CashDisposition:
    """Pure-classifier result. ``action`` ∈ {candidate, skip, flag, skip_warn}.

    ``kind`` is set only for ``candidate`` (the 5-kind vocabulary value);
    ``flag_reason`` is set only for ``flag`` (the source-direction enum).
    """
    action: str
    kind: str | None = None
    flag_reason: str | None = None


def _classify_cash_transaction(tx: Any) -> CashDisposition:
    """Map a SchwabTransactionResponse to a cash disposition (PURE — no DB, no
    Schwab calls; the Phase-12 classifier discipline). Spec §4.1 table."""
    ttype = tx.type
    net = float(tx.net_amount)
    if ttype in _CASH_DEPOSIT_TX_TYPES:
        return CashDisposition(action="candidate", kind="deposit")
    if ttype in _CASH_WITHDRAW_TX_TYPES:
        return CashDisposition(action="candidate", kind="withdraw")
    if ttype in _CASH_SIGNED_TX_TYPES:
        if net > 0:
            return CashDisposition(action="candidate", kind="deposit")
        if net < 0:
            return CashDisposition(action="candidate", kind="withdraw")
        return CashDisposition(action="skip")  # zero-amount is not a movement
    if ttype == "DIVIDEND_OR_INTEREST":
        if net < 0:
            return CashDisposition(action="flag", flag_reason="negative_income_amount")
        desc = (tx.description or "").upper()
        if any(m in desc for m in _DIVIDEND_MARKERS):
            return CashDisposition(action="candidate", kind="dividend")
        if any(m in desc for m in _INTEREST_MARKERS):
            return CashDisposition(action="candidate", kind="interest")
        return CashDisposition(
            action="flag", flag_reason="unrecognized_income_description")
    if ttype in _CASH_SKIP_TX_TYPES:
        return CashDisposition(action="skip")
    if ttype in _CASH_SKIP_WARN_TX_TYPES:
        if net != 0:
            return CashDisposition(action="skip_warn")
        return CashDisposition(action="skip")
    # Unknown type — visibility without guessing (skip_warn on nonzero).
    return CashDisposition(action="skip_warn" if net != 0 else "skip")


def _within_cash_match_window(date_a_iso: str, date_b_iso: str, *, days: int = 4) -> bool:
    """True when two ISO dates are within ``days`` calendar days INCLUSIVE.

    THE shared cash date-window predicate — used by BOTH the Task-6 ref-less
    fallback AND the Task-7 journal→source scan (the Arc-6 shared-predicate
    lesson: two implementations WILL diverge).
    """
    a = _date.fromisoformat(date_a_iso)
    b = _date.fromisoformat(date_b_iso)
    return abs((a - b).days) <= days


# SPCX §2.4 swing-NLV coherence basis tag — recorded in the fired equity_delta
# discrepancy's actual_value_json (on a swing-scoped fire) + the coherent LOG
# line, so the swing-scoping is explicit + auditable.
_SWING_COHERENCE_BASIS = "net_liq_minus_declared_oof"


# OOF-buy sentinel ref (Phase-18 deferred follow-up #1 — `swing journal oof-buy`).
# The swing cash spent to buy an out-of-framework holding is recorded as a
# `withdraw` cash_movement marked self-sourced by this deterministic `ref`. The
# SINGLE source of truth (prefix + constructor + predicate) is defined ONCE here
# (next to the step-7 matcher that recognizes it) and imported by the CLI
# command that builds it -- never two hand-duplicated string literals (the Arc-6
# shared-predicate lesson). Properties (plan §3):
#   - deterministic + recognizable: the `oof:` PREFIX is the matcher's key.
#   - idempotent: a deterministic fn of (ticker, date) -> the partial unique
#     index ux_cash_ref dedups a re-run with the same key.
#   - can NEVER collide with a real Schwab transaction_id: a transaction_id is a
#     NUMERIC string ([0-9]+); the sentinel always carries the literal 'oof:'
#     prefix (lowercase letters + a colon) at position 0, which [0-9]+ can never
#     contain. So PASS-1's `str(tx.transaction_id) == cm.ref` is never True for
#     an OOF ref, and the OOF-skip branch is never True for a numeric id (the
#     two are mutually exclusive by construction; the C2 discriminator pins it).
#     (D20: the numeric [0-9]+ tx-id is now ENFORCED at
#     SchwabTransactionResponse.__post_init__, so this disjointness is
#     self-enforcing, not merely assumed.)
_OOF_REF_PREFIX = "oof:"
# The CANONICAL OOF sentinel shape: oof:<TICKER>:<YYYY-MM-DD>[#<seq>]. The
# predicate matches this FULL shape, NOT a bare `oof:` prefix (Codex R1-MAJOR-1):
# a manual `journal cash --ref "oof:..."` value must NOT be skipped as
# self-sourced unless it is canonical-shaped (a Lock-1 violation otherwise). The
# TICKER segment is `[^:]+` -- ANY non-colon run (Codex R3-MAJOR-2): the registry
# normalizer accepts any non-empty upper-cased string (e.g. `BRK/B` with a
# slash, `BRK.B`), and the builders emit exactly that between the colons;
# tickers contain no colon (the delimiter), so `[^:]+` accepts EXACTLY the
# domain the builders can emit -- build + predicate agree. The date segment is
# the ISO YYYY-MM-DD shape.
#
# Course-correction (RD fail-loud idempotency, brief e4ae1459): the date segment
# carries an OPTIONAL `#<seq>` (seq>=2) disambiguator so the `--force` escape
# hatch can record a GENUINELY-DISTINCT second same-ticker/same-day OOF buy under
# a DISTINCT, still-recognized ref. The `#<seq>` is appended to the DATE segment
# (the 3rd colon-part), NOT a new colon-segment, so:
#   - `_oof_ref_ticker`'s `split(":")[1]` STILL returns the ticker unchanged ->
#     the matcher's declared-set gate still passes for a disambiguated ref (the
#     CRITICAL correctness constraint: the `--force` row STILL self-reconciles);
#   - a numeric Schwab transaction_id ([0-9]+) can STILL never match (no `oof:`
#     prefix, no `#`) -> C2 holds in both directions;
#   - the disambiguated ref is a DISTINCT string -> ux_cash_ref accepts it (no
#     double-record).
# `_build_oof_ref` only ever produces the bare (implicit seq-1) canonical ref;
# `_oof_ref_with_seq` produces the `#<seq>` form for seq>=2. The suffix sub-shape
# is `#(?:[2-9]|[1-9]\d+)` -- EXACTLY an integer >= 2, no leading zero (Codex R1
# course-correction MINOR-2): the predicate accepts EXACTLY the domain the
# constructor emits (bare for seq 1; `#2`.. for seq>=2), so `#0`/`#1`/`#01` (which
# no writer emits) are NOT (mis-)recognized -- predicate/parser align with the
# contract. A non-canonical `oof:`-prefixed manual ref (e.g. `oof:manual`, a
# non-ISO date, a bare `#`, or a double `#` suffix) is (correctly) NOT recognized.
_OOF_REF_RE = re.compile(r"^oof:[^:]+:\d{4}-\d{2}-\d{2}(?:#(?:[2-9]|[1-9]\d+))?$")


def _build_oof_ref(ticker: str, date: str) -> str:
    """Build the canonical OOF sentinel ref ``oof:<TICKER>:<YYYY-MM-DD>``.

    UPPER-CASES the ticker (canonical regardless of caller case -- the registry
    stores tickers upper-cased, so the ref must too, or idempotency silently
    breaks across case). ``date`` is the already-ISO-validated buy date.

    REJECTS a ticker containing the colon delimiter (Codex R4-MAJOR-2): the
    registry normalizer accepts any non-empty upper-cased string (a colon-bearing
    ticker like ``NYSE:SPCX`` is pathological but registry-legal), and a colon in
    the ticker would emit a 3-colon ref the ``[^:]+`` predicate can't match -> the
    genuine OOF row would not be skipped. Raising keeps build + predicate domains
    aligned; the CLI surfaces it as a clean ClickException.
    """
    norm = ticker.strip().upper()
    if ":" in norm:
        raise ValueError(
            f"ticker must not contain ':' (the OOF ref delimiter); got "
            f"{ticker!r}"
        )
    return f"{_OOF_REF_PREFIX}{norm}:{date}"


def _oof_ref_with_seq(ticker: str, date: str, seq: int) -> str:
    """Build the OOF sentinel ref for the ``seq``-th same-(ticker, date) OOF buy.

    Course-correction (RD fail-loud idempotency, brief e4ae1459) -- the `--force`
    escape hatch's disambiguator.

    ``seq == 1`` is the canonical BARE ref (``oof:<TICKER>:<YYYY-MM-DD>``, the
    natural first buy -- identical to ``_build_oof_ref``); ``seq >= 2`` appends a
    deterministic ``#<seq>`` suffix to the DATE segment
    (``oof:<TICKER>:<YYYY-MM-DD>#<seq>``). The suffix lives in the 3rd colon-part
    (the date), NOT a new colon-segment, so the disambiguated ref STILL satisfies
    ``_is_oof_sentinel_ref`` AND ``_oof_ref_ticker`` returns the same ticker --
    so the matcher STILL skips it as self-sourced (the critical constraint).

    REJECTS a colon-bearing ticker (delegated to ``_build_oof_ref``) and
    ``seq < 1`` (a well-defined sequence starts at 1).
    """
    if seq < 1:
        raise ValueError(f"OOF ref sequence must be >= 1; got {seq}")
    base = _build_oof_ref(ticker, date)  # validates + upper-cases the ticker
    if seq == 1:
        return base
    return f"{base}#{seq}"


def _oof_ref_seq(ref: str | None) -> int | None:
    """Return the 1-based sequence of a CANONICAL OOF ref, else None.

    The bare canonical ref (``oof:<TICKER>:<YYYY-MM-DD>``) is sequence 1; a
    ``...#<N>`` disambiguated ref is sequence ``N``. Used by the CLI `--force`
    loop to find the next free disambiguator deterministically.
    """
    if not _is_oof_sentinel_ref(ref):
        return None
    # _is_oof_sentinel_ref guaranteed the canonical shape; the `#<seq>` (if any)
    # is the only `#`-delimited tail.
    if "#" in ref:
        return int(ref.rsplit("#", 1)[1])
    return 1


def _is_oof_sentinel_ref(ref: str | None) -> bool:
    """True iff ``ref`` is a CANONICAL OOF-buy sentinel (``oof:<TICKER>:<DATE>``).

    Matches the full canonical shape, NOT a bare ``oof:`` prefix (Codex
    R1-MAJOR-1) -- a manual ``journal cash --ref "oof:..."`` value that is not a
    real OOF transfer-out must NOT be skipped as self-sourced. A numeric Schwab
    ``transaction_id`` can never match (no ``oof:`` prefix), so this stays
    mutually exclusive with PASS-1's exact-ref match. None / empty -> False (the
    matcher guards ``cm.ref and _is_oof_sentinel_ref(...)``).
    """
    return bool(ref) and _OOF_REF_RE.match(ref) is not None


def _oof_ref_ticker(ref: str | None) -> str | None:
    """Return the upper-cased TICKER segment of a CANONICAL OOF ref, else None.

    The canonical ref is ``oof:<TICKER>:<YYYY-MM-DD>[#<seq>]``; the ticker
    contains no colon (the delimiter) and the optional ``#<seq>`` disambiguator
    lives in the DATE (3rd) segment, so a canonical ref splits on ``:`` into
    exactly 3 parts and ``[1]`` is always the ticker (a `--force` disambiguated
    ref extracts the SAME ticker -- the critical constraint). Used by the matcher
    to gate the self-sourced skip on the ticker being CURRENTLY declared
    out-of-framework (Codex R5 -- a legitimate OOF transfer-out is only ever for
    a declared ticker).
    """
    if not _is_oof_sentinel_ref(ref):
        return None
    # _is_oof_sentinel_ref guaranteed the canonical 3-colon-part shape; the
    # optional `#<seq>` rides the date segment, so [1] is still the ticker.
    return ref.split(":")[1].upper()


# Phase-18 D19 (`swing journal cash-void`) -- the VOID sentinel ref helpers.
# A cash-void records a REVERSING cash_movement (a deposit reversing a
# withdraw/fee, or a withdraw reversing a deposit/interest/dividend) carrying a
# deterministic `ref` keyed on the ORIGINAL row's id: `void:<original_id>`. The
# SINGLE source of truth (prefix + regex + constructor + predicate) lives ONCE
# here (next to the step-7 matcher that recognizes it + the OOF helpers it
# mirrors) and is imported by the CLI command that builds it + the two
# free-form-ref writers that reserve the prefix -- never hand-duplicated string
# literals (the Arc-6 shared-predicate lesson). Properties (plan section 3):
#   - deterministic + recognizable: the CANONICAL `void:<id>` shape is the
#     matcher's key.
#   - idempotent: a deterministic fn of the original id -> the partial unique
#     index ux_cash_ref rejects a second void of the same id (the FAIL-LOUD
#     idempotency; the CLI is SELECT-first with an IntegrityError belt).
#   - can NEVER collide with a real Schwab transaction_id NOR an `oof:` ref: a
#     transaction_id is a NUMERIC string ([0-9]+); the sentinel always carries
#     the literal 'void:' prefix (lowercase letters + a colon) at position 0,
#     which [0-9]+ can never contain, and which `_OOF_REF_RE` (the `oof:` prefix)
#     can never match. Three disjoint ref-prefix domains ([0-9]+, oof:, void:);
#     the C2-V discriminator pins both directions.
#     (D20: the numeric [0-9]+ tx-id is now ENFORCED at
#     SchwabTransactionResponse.__post_init__, so this disjointness is
#     self-enforcing, not merely assumed.)
# KEY DIFFERENCE FROM THE OOF SENTINEL (O3): the void key is the original id,
# which is itself unique -- there is NO legitimate second void of the same id --
# so the shape is FLAT: `void:<id>` with NO `#<seq>` disambiguator and NO
# `--force` machinery (the RD course-correction fail-loud is unconditional).
_VOID_REF_PREFIX = "void:"
# The CANONICAL VOID sentinel shape: void:<original_id> where <original_id> is
# a POSITIVE INTEGER cash_movements id with NO leading zero. The predicate
# matches `^void:[1-9]\d*$` -- EXACTLY the domain `_build_void_ref` can emit
# (Codex R2-MINOR): the constructor rejects id<1 and `int()` never emits a
# leading zero, so `void:0` / `void:0005` (which no writer produces) are NOT
# recognized -- predicate/constructor domains align (the OOF R1-MAJOR-1
# canonical-shape lesson: accept EXACTLY what the builder emits, NOT a bare
# `void:` prefix). The `void:` namespace is reserved at every free-form-ref
# writer too (plan section 2.8), so a non-void row can never carry a `void:` ref -- the
# shape-tight predicate is defense-in-depth.
_VOID_REF_RE = re.compile(r"^void:[1-9]\d*$")


def _build_void_ref(original_id: int) -> str:
    """Build the canonical VOID sentinel ref ``void:<original_id>``.

    REJECTS a non-positive id (raise ``ValueError``): a well-defined
    cash_movements id is >= 1. The CLI surfaces it as a clean ClickException
    (the service-ValueError-at-the-CLI-boundary discipline), though a click
    ``type=int`` positional already constrains the input.
    """
    oid = int(original_id)
    if oid < 1:
        raise ValueError(
            f"cash_movement id must be a positive integer; got {original_id!r}"
        )
    return f"{_VOID_REF_PREFIX}{oid}"


def _is_void_sentinel_ref(ref: str | None) -> bool:
    """True iff ``ref`` is a CANONICAL VOID sentinel (``void:<original_id>``).

    Matches the full canonical shape (``^void:[1-9]\\d*$``), NOT a bare ``void:``
    prefix (mirror the OOF R1-MAJOR-1 lesson) -- a manual non-canonical
    ``void:``-prefixed ref must NOT be skipped as self-sourced. A numeric Schwab
    ``transaction_id`` can never match (no ``void:`` prefix), and an ``oof:`` ref
    can never match (different prefix), so this stays mutually exclusive with
    PASS-1's exact-ref match AND the OOF predicate. None / empty -> False (the
    matcher guards ``cm.ref and _is_void_sentinel_ref(...)``).
    """
    return bool(ref) and _VOID_REF_RE.match(ref) is not None


def _cash_coherence_tolerance(nlv: float) -> float:
    """The equity-coherence emit tolerance: ``max($5.00, 0.5% × |NLV|)`` (Arc 4b
    Task 8). Supersedes EQUITY_DELTA_EMIT_THRESHOLD_DOLLARS on the schwab path."""
    return max(5.00, 0.005 * abs(float(nlv)))


# Price-tolerance for fill matching (matches Phase 9 Sub-bundle B default).
_PRICE_TOLERANCE_DEFAULT: float = 0.01


def _compute_execution_price(so: Any) -> float | None:
    """Sub-bundle 1 T-1.4 — compute execution-grain price from a Schwab order.

    Per spec §5.1 + plan §A.1.4. Pure function (no DB, no logging).

    - ``so.executions is None`` OR empty → returns ``None`` (caller's
      responsibility to fall through to Path B sentinel emit per spec §6.1
      OQ-A LOCK).
    - Single leg → returns leg price.
    - Multi leg → returns VWAP across legs:
      ``sum(leg.price * leg.quantity) / sum(leg.quantity)``.

    Defensive ``total_qty <= 0`` guard is belt-and-suspenders — the
    ``SchwabExecutionLeg.__post_init__`` validator rejects ``quantity <= 0``
    at construction, so this branch is unreachable in practice. Retained
    for static-analysis clarity + future-proofing if the dataclass
    validator widens.
    """
    executions = getattr(so, "executions", None)
    if executions is None or not executions:
        return None
    if len(executions) == 1:
        return executions[0].price
    total_qty = sum(leg.quantity for leg in executions)
    if total_qty <= 0:
        return None
    return sum(leg.price * leg.quantity for leg in executions) / total_qty


def _is_execution_bearing_candidate(o: Any) -> bool:
    """Sub-bundle 1 T-1.6 — candidate-pool guard for the comparator.

    Per spec §5.3 + §6.4 OQ-D LOCK + Codex R1 M#1+#2 fix + plan §A.0.1 D4
    deviation closure.

    V1 filter at ``schwab_reconciliation.py:641-645`` was
    ``status=='FILLED' AND price is not None``, which excluded two
    operationally-legitimate execution-bearing cases:

    - **MARKET fills** with ``price=None`` AND ``executions=[leg @
      exec_price]`` (Schwab does not surface an order-grain price for
      MARKET orders; the execution price lives ONLY in executionLegs).
    - **Partial-then-canceled** orders (``status='CANCELED'`` with
      ``filledQuantity > 0`` AND ``executions=[leg, ...]``) where the
      operator placed an order, partial-filled, then canceled the
      remainder — Schwab keeps the executed legs visible.
    - **Partial-then-replaced** orders (``status='REPLACED'`` mirror).

    V2 filter admits:

    - ``status='FILLED'`` AND (``price is not None`` OR ``executions``
      non-empty). Preserves V1 backward-compat for FILLED-with-price +
      ``executions=None`` (legacy mapper path / sandbox / mapper-
      coherence-check collapse case) — Path B sentinel emit handles those
      downstream.
    - ``status='CANCELED'`` AND ``executions`` non-empty.
    - ``status='REPLACED'`` AND ``executions`` non-empty.

    FILLED orders where BOTH ``price is None`` AND ``executions is None``
    are REJECTED entirely (defensive — such orders carry NO data the
    comparator can compare against; they represent corrupt / truncated
    Schwab responses; near-zero in operator's production data per Codex
    R2 Major #2 fix analysis).
    """
    status = getattr(o, "status", "")
    if status == "FILLED":
        return (
            getattr(o, "price", None) is not None
            or bool(getattr(o, "executions", None))
        )
    if status in ("CANCELED", "REPLACED"):
        return bool(getattr(o, "executions", None))
    return False


def _resolve_match_quantity(so: Any) -> float:
    """Sub-bundle 1 T-1.5 — execution-grain quantity match per Codex R1 M#2.

    Per spec §5.3 + plan §A.1.5. Pure function.

    - ``so.executions`` populated (truthy) → returns ``sum(leg.quantity for
      leg in executions)``. Closes the in-row quantity comparison defect
      for partial fills where ``order.quantity`` reflects the OPEN order
      size, not the FILLED quantity (e.g., ordered 200 shares but only 100
      filled in a single leg of an in-flight order).
    - else (``None`` or empty list) → returns ``so.quantity`` (V1 behavior
      preserved for legacy V1 mapper path / sandbox / mapper-coherence-
      check collapse case).

    Comparator T-1.7 swaps the V1 ``so.quantity`` reference at
    ``schwab_reconciliation.py:658`` for this helper to admit partial
    fills into the match candidate pool correctly.
    """
    executions = getattr(so, "executions", None)
    if executions:
        return sum(leg.quantity for leg in executions)
    return so.quantity


# ===========================================================================
# 20-A Task A-2 — matcher candidate enumeration + Shape-D / LIST enrichment.
# The fill<->execution matcher no longer break-picks the first same-qty order
# (the D25 root cause: a BUY entry fill was "corrected" to a SELL exit leg's
# price). It enumerates ALL same-(ticker,qty) candidates side-agnostically,
# then suppresses ONLY when exactly one is FULLY consistent (price+side+
# within-1-session). Otherwise it enriches the emit so the classifier's A1/A2
# guards can disposition (tier-2), never a blind tier-1 auto-apply.
# ===========================================================================


def _session_distance(a: _date, b: _date) -> int:
    """Absolute NYSE-session distance between two dates (order-agnostic).

    ``sessions_behind(ref, cand)`` returns 0 when ``cand >= ref``; summing
    both directions yields the count regardless of ordering (same session ->
    0; adjacent session -> 1). PURE (calendar read only).
    """
    return sessions_behind(a, b) + sessions_behind(b, a)


def _fill_execution_session_distance(
    fill_datetime: Any, so: Any,
) -> int | None:
    """NYSE-session distance between the fill date and the execution's leg
    date(s). Returns the MAX distance across legs, or ``None`` on ANY
    resolution failure (unparseable/missing time, empty executions, helper
    raise) — the fail-safe-toward-EMIT sentinel per plan §5.3(b): a ``None``
    is treated as "not session-consistent" in ``good_matches`` (never
    suppresses) AND propagated as the Shape-D ``execution_sessions_from_fill=
    null`` sentinel (the classifier forces tier-2 on it).
    """
    try:
        fill_date = _date.fromisoformat(str(fill_datetime)[:10])
    except (TypeError, ValueError):
        return None
    executions = getattr(so, "executions", None)
    if not executions:
        return None
    distances: list[int] = []
    for leg in executions:
        raw_time = getattr(leg, "time", None)
        try:
            leg_date = _date.fromisoformat(str(raw_time)[:10])
        except (TypeError, ValueError):
            return None
        try:
            distances.append(_session_distance(fill_date, leg_date))
        except Exception:  # noqa: BLE001 — calendar defect must not crash recon
            return None
    if not distances:
        return None
    return max(distances)


def _side_matches(instruction: Any, action: Any) -> bool:
    """True when the Schwab execution ``instruction`` is in the expected
    side-set for the journal fill ``action`` (shared map with the classifier
    A2-side check). Empty/unknown instruction -> False (fail toward NOT a
    good match, i.e. surface the fill)."""
    if not instruction:
        return False
    return str(instruction) in _expected_execution_sides(action)


def _execution_legs_payload(so: Any) -> list[dict[str, Any]]:
    """The Shape-C/D ``execution_legs`` audit list for one Schwab order."""
    return [
        {
            "leg_id": leg.leg_id,
            "price": leg.price,
            "quantity": leg.quantity,
            "time": leg.time,
        }
        for leg in (getattr(so, "executions", None) or [])
    ]


def _shape_d_candidate_payload(
    so: Any, *, execution_price: float, sessions_from_fill: int | None,
) -> dict[str, Any]:
    """Per-candidate enriched dict (LIST item + the Shape-D single body base).

    ``execution_sessions_from_fill`` carries the explicit ``None`` sentinel on
    a session-resolution failure (plan §5.3(b)). The Shape-D SINGLE emit adds
    ``candidate_count`` on top of this (see step 6)."""
    return {
        "price": execution_price,
        "execution_legs": _execution_legs_payload(so),
        "schwab_order_id": so.order_id,
        "schwab_order_price": so.price,
        "execution_side": so.instruction,
        "execution_sessions_from_fill": sessions_from_fill,
    }


# ===========================================================================
# 20-A Task A-5 — fills<->trades consistency invariant (the watchdog the
# corrector's own divergence needed for six weeks). CHARC-LOCKED no-schema
# A4-i: an `entry_price_mismatch` row carrying a SINGLE NAMED discriminator so
# a future dedicated `discrepancy_type` migration is mechanical, and a shared
# classify-SKIP predicate consumed at BOTH firing sites so it can NEVER route
# into `classify_discrepancy` / the tier-1 path (auto-correct is structurally
# impossible, not merely tier-2-gated).
# ===========================================================================

# The single named discriminator (plan §13 D-A4 condition 1). The KEY marks an
# internal diagnostic; the VALUE names this specific invariant.
_INTERNAL_CONSISTENCY_KEY = "internal_consistency"
_INTERNAL_CONSISTENCY_FILLS_VS_TRADES = "fills_vs_trades"

# Display precision for the fills<->trades divergence (dollars).
_FILLS_TRADES_DISPLAY_TOLERANCE = 0.005


def _is_internal_consistency_diagnostic(disc: Any) -> bool:
    """True when a discrepancy is an A-5 internal-consistency diagnostic (its
    `actual_value_json` carries the named discriminator). Consumed at BOTH the
    pivot AND the backfill classify-skip so the two paths cannot drift.

    Item-5 A-4 (D2): this predicate DELIBERATELY keys on the DISCRIMINATOR and
    NOT on `discrepancy_type`, even now that the dedicated
    `fills_trades_price_divergence` type exists. Every A-5 row persisted BEFORE
    migration 0035 carries `entry_price_mismatch` + the discriminator; a
    type-keyed predicate would stop skipping those historical rows and route
    them into the tier-1 classification path. The emitter keeps writing the
    discriminator alongside the new type so ONE predicate covers both
    representations."""
    raw = getattr(disc, "actual_value_json", None)
    if not raw:
        return False
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError, json.JSONDecodeError):
        return False
    return (
        isinstance(payload, dict)
        and payload.get(_INTERNAL_CONSISTENCY_KEY)
        == _INTERNAL_CONSISTENCY_FILLS_VS_TRADES
    )


def _entry_fill_vwap(fills: list[Any]) -> tuple[float | None, list[int]]:
    """VWAP of a trade's entry-action fills + the contributing fill ids.

    Returns ``(None, [])`` when there are no entry fills / zero total qty."""
    entry_fills = [f for f in fills if f.action == "entry"]
    total_qty = sum(float(f.quantity) for f in entry_fills)
    if not entry_fills or total_qty <= 0:
        return None, []
    vwap = sum(float(f.price) * float(f.quantity) for f in entry_fills) / total_qty
    return vwap, [int(f.fill_id) for f in entry_fills if f.fill_id is not None]


def _fills_trades_agree(vwap: float, entry_price: float) -> bool:
    """D113 -- THE A-5 agreement test, the one rounding authority.

    True when the entry-fill VWAP and ``trades.entry_price`` agree within the
    display tolerance, in the Python float domain. The A-5 emitter skips a
    trade on True; the D113 entry-price sync
    (``swing/trades/entry_price_sync.py``) refuses "nothing to do" on True and
    asserts True after its write. ONE function, so the two cannot disagree.

    The operator is ``<=`` on purpose (R1-04): ``abs(nan - x) <= tol`` is
    False, so a NaN VWAP keeps being EMITTED, exactly as the inline expression
    this replaced did."""
    return abs(vwap - float(entry_price)) <= _FILLS_TRADES_DISPLAY_TOLERANCE


def _emit_fills_trades_consistency(
    conn: sqlite3.Connection,
    *,
    run_id: int,
    counters: dict,
    dedup_seen: set,
) -> None:
    """20-A A-5 — iterate ALL trades with entry fills (open AND closed/reviewed
    — the six-week divergence lived on CLOSED trades) and emit a MATERIAL
    diagnostic where the entry-fill VWAP disagrees with `trades.entry_price`
    beyond display precision. The row is NEVER auto-corrected (the shared
    classify-skip fires at both firing sites)."""
    # 20-A B-2 (Codex R9) — a voided (phantom) trade's fills-vs-trades
    # divergence is irrelevant; skip it (the void is the disposition).
    from swing.trades.voided_trades import voided_trade_ids
    voided = voided_trade_ids(conn)
    all_trades = list(list_open_trades(conn)) + list(list_closed_trades(conn))
    for t in all_trades:
        entry_price = getattr(t, "entry_price", None)
        if entry_price is None or t.id is None:
            continue
        if t.id in voided:
            continue
        fills = list_fills_for_trade(conn, trade_id=t.id)
        vwap, fill_ids = _entry_fill_vwap(fills)
        if vwap is None:
            continue
        if _fills_trades_agree(vwap, entry_price):
            continue
        _emit(
            conn,
            run_id=run_id,
            # Item-5 A-4 (D1) -- the dedicated type. Until migration 0035 this
            # emit borrowed `entry_price_mismatch` because the taxonomy had no
            # word for a fills-vs-trades PRICE divergence internal to the
            # journal. It has one now, and this is the whole point of A-4.
            #
            # The `internal_consistency` discriminator below is KEPT, not
            # replaced: every A-5 row persisted BEFORE 0035 carries
            # `entry_price_mismatch` + the discriminator, and
            # `_is_internal_consistency_diagnostic` keys on the discriminator
            # so ONE predicate covers both representations. Re-keying that
            # predicate on the TYPE would stop skipping the historical rows and
            # route real journal-internal diagnostics into the tier-1 path.
            discrepancy_type="fills_trades_price_divergence",
            field_name=_INTERNAL_CONSISTENCY_KEY,
            counters=counters,
            dedup_seen=dedup_seen,
            ticker=t.ticker,
            trade_id=t.id,
            # `price` mirrors the mismatch grain so the EXISTING
            # entry_price_mismatch render consumers (reconciliation_render +
            # the reconcile pre-resolution VM, which subscript expected/actual
            # `price`) degrade gracefully — the consumer audit fix (D-A4
            # condition 2). The `internal_consistency` discriminator drives the
            # classify-SKIP so this row is never auto-corrected.
            expected_value_json=json.dumps(
                {
                    "price": float(entry_price),
                    "trades_entry_price": float(entry_price),
                },
                sort_keys=True,
            ),
            actual_value_json=json.dumps(
                {
                    _INTERNAL_CONSISTENCY_KEY: (
                        _INTERNAL_CONSISTENCY_FILLS_VS_TRADES
                    ),
                    "price": vwap,
                    "entry_fill_vwap": vwap,
                    "trades_entry_price": float(entry_price),
                    "entry_fill_ids": fill_ids,
                },
                sort_keys=True,
            ),
            delta_text=(
                f"entry-fill VWAP ${vwap:.4f} vs trades.entry_price "
                f"${float(entry_price):.4f} (20-A A5 fills<->trades)"
            ),
        )


def _fill_good_matches(
    fill: Any, available: list[int], schwab_filled: list[Any],
    price_tolerance: float,
) -> list[int]:
    """Return the AVAILABLE candidate indices FULLY consistent with the fill
    being correctly recorded (execution price within tol AND side AND within-1
    NYSE-session). All three required -- a strict subset of a classifier tier-1
    -- so a good match can never bypass a demotion (plan §5.2)."""
    good: list[int] = []
    for idx in available:
        so = schwab_filled[idx]
        exec_price = _compute_execution_price(so)
        if exec_price is None:
            continue
        if abs(exec_price - float(fill.price)) > price_tolerance:
            continue
        if not _side_matches(so.instruction, fill.action):
            continue
        dist = _fill_execution_session_distance(fill.fill_datetime, so)
        if dist is None or dist > _MAX_TIER1_SESSION_DISTANCE:
            continue
        good.append(idx)
    return good


class CallerHeldTransactionError(RuntimeError):
    """Raised when a caller invokes `run_schwab_reconciliation` while holding
    an open transaction.

    Phase 8 R3→R4 lesson + CLAUDE.md gotcha — single-transaction services
    own BEGIN IMMEDIATE / COMMIT / ROLLBACK; they REJECT caller-held
    transactions rather than silently auto-detecting.
    """


def _find_working_stop_for_ticker(
    orders: list[Any], ticker: str,
) -> Any | None:
    """Return the most-recent working stop order for ticker, or None."""
    candidates = [
        o for o in orders
        if (
            getattr(o, "instrument_symbol", "") == ticker
            and getattr(o, "order_type", "") in _STOP_ORDER_TYPES
            and getattr(o, "status", "") in _ACTIVE_STOP_STATUSES
            and getattr(o, "price", None) is not None
        )
    ]
    if not candidates:
        return None
    # Most-recent by enter_time (string-comparable ISO format).
    return sorted(
        candidates,
        key=lambda o: getattr(o, "enter_time", ""),
        reverse=True,
    )[0]


def _find_position_qty(
    schwab_positions: list[dict], ticker: str,
) -> float | None:
    """Return |longQuantity - shortQuantity| for ticker; None if absent.

    Schwab's positions entries shape:
      {"instrument": {"symbol": "AAPL", ...},
       "longQuantity": 50, "shortQuantity": 0, ...}
    """
    for p in schwab_positions:
        if not isinstance(p, dict):
            continue
        instr = p.get("instrument") or {}
        if not isinstance(instr, dict):
            continue
        sym = instr.get("symbol")
        if sym != ticker:
            continue
        long_q = float(p.get("longQuantity", 0) or 0)
        short_q = float(p.get("shortQuantity", 0) or 0)
        # Convention: long position positive; short position negative
        # (journal qty is signed too on the fill side; we compare absolute
        # values here for simplicity — V2 hardens for short-side trades).
        return long_q - short_q
    return None


def _emit(
    conn: sqlite3.Connection,
    *,
    run_id: int,
    discrepancy_type: str,
    field_name: str,
    counters: dict,
    dedup_seen: set,
    ticker: str | None = None,
    trade_id: int | None = None,
    fill_id: int | None = None,
    cash_movement_id: int | None = None,
    expected_value_json: str | None = None,
    actual_value_json: str | None = None,
    delta_text: str | None = None,
    dedup_key_override: tuple | None = None,
) -> int:
    """Phase 9 Sub-bundle B emit pattern — MATERIAL_BY_TYPE lookup at INSERT
    time + within-run dedup tuple (orphan-fill payload disambiguator).

    ``dedup_key_override`` (Arc 4b) REPLACES the ``payload_key`` slot of the
    within-run dedup tuple. Source-direction cash emits all carry the CONSTANT
    ``actual_value_json = {"matched": null}`` so the default payload_key would
    collide; passing ``("missing_journal_row", transaction_id)`` keeps two
    distinct unmatched transactions in one run as two rows (spec §4.3).
    """
    if discrepancy_type not in DISCREPANCY_TYPES:
        raise ValueError(
            f"emit: unknown discrepancy_type {discrepancy_type!r}"
        )
    payload_key: tuple | str | None = None
    if dedup_key_override is not None:
        payload_key = dedup_key_override
    elif fill_id is None and cash_movement_id is None:
        payload_key = actual_value_json
    key = (
        trade_id, discrepancy_type, field_name, ticker,
        fill_id, cash_movement_id, payload_key,
    )
    if key in dedup_seen:
        return -1
    dedup_seen.add(key)

    material = MATERIAL_BY_TYPE[discrepancy_type]
    did = repo.insert_discrepancy(
        conn,
        run_id=run_id,
        discrepancy_type=discrepancy_type,
        field_name=field_name,
        material_to_review=int(material),
        created_at=now_ms(),
        trade_id=trade_id,
        fill_id=fill_id,
        cash_movement_id=cash_movement_id,
        ticker=ticker,
        expected_value_json=expected_value_json,
        actual_value_json=actual_value_json,
        delta_text=delta_text,
        resolution="unresolved",
    )
    counters["discrepancies_count"] += 1
    counters["unresolved_discrepancies_count"] += 1
    return did


def _extract_source_payload(
    disc: Any,
    schwab_orders: list[Any],
) -> Any | None:
    """T-C.5 helper — derive a classifier-friendly source_payload from
    the emitted discrepancy's `actual_value_json` shape.

    For entry_price_mismatch / close_price_mismatch the V1 emitter
    persists ``{"price": so.price}`` (single-match shape) so the
    classifier reads it directly via JSON deserialization.

    For unmatched_open_fill / unmatched_close_fill the emitter persists
    ``{"matched": null}`` (spec §4 sentinel) so the classifier emits
    tier-2 schwab_returned_no_match. We pass ``None`` as the
    source_payload — the classifier's "None → schwab_returned_no_match"
    fallthrough handles it (matches the spec §10.3 walkthrough shape).

    For stop_mismatch / position_qty_mismatch / cash_movement_mismatch
    / equity_delta we read the actual_value_json as-is.
    """
    if disc.actual_value_json is None:
        return None
    try:
        payload = json.loads(disc.actual_value_json)
    except (TypeError, ValueError, json.JSONDecodeError):
        return None
    # Sentinel: unmatched_*_fill emits {"matched": null} → no Schwab record.
    # Check the "matched" key is explicitly present + null to avoid
    # mis-classifying single-key payloads like {"price": 5.30}.
    if (
        isinstance(payload, dict)
        and "matched" in payload
        and payload["matched"] is None
        and len(payload) == 1
    ):
        return None
    return payload


def _fetch_journal_row(
    conn: sqlite3.Connection, disc: Any,
) -> dict[str, Any] | None:
    """T-C.5 helper — read the journal row associated with the
    discrepancy's FK columns.

    For fill_id → fills row; for trade_id → trades row; for
    cash_movement_id → cash_movements row. Returns ``None`` for
    discrepancies whose FK columns are all NULL (e.g., equity_delta
    where the snapshot is implicit).
    """
    if disc.fill_id is not None:
        row = conn.execute(
            "SELECT fill_id, trade_id, fill_datetime, action, quantity, price "
            "FROM fills WHERE fill_id = ?",
            (int(disc.fill_id),),
        ).fetchone()
        if row is None:
            return None
        return {
            "fill_id": row[0], "trade_id": row[1],
            "fill_datetime": row[2], "action": row[3],
            "quantity": row[4], "price": row[5],
        }
    if disc.trade_id is not None:
        row = conn.execute(
            "SELECT id, ticker, current_stop FROM trades WHERE id = ?",
            (int(disc.trade_id),),
        ).fetchone()
        if row is None:
            return None
        return {"id": row[0], "ticker": row[1], "current_stop": row[2]}
    if disc.cash_movement_id is not None:
        row = conn.execute(
            "SELECT id, date, kind, amount FROM cash_movements WHERE id = ?",
            (int(disc.cash_movement_id),),
        ).fetchone()
        if row is None:
            return None
        return {
            "id": row[0], "date": row[1], "kind": row[2], "amount": row[3],
        }
    return None


def _resolve_affected_table(disc: Any) -> str:
    """T-C.5 helper — mirror of
    ``swing.trades.reconciliation_auto_correct._resolve_affected_target``
    but returns only the table name (the row_id is derived in C.C
    inner from the FK columns directly)."""
    if disc.fill_id is not None:
        return "fills"
    if disc.cash_movement_id is not None:
        return "cash_movements"
    if disc.trade_id is not None:
        return "trades"
    return "account_equity_snapshots"


def _resolve_affected_row_id(disc: Any) -> int | None:
    if disc.fill_id is not None:
        return int(disc.fill_id)
    if disc.cash_movement_id is not None:
        return int(disc.cash_movement_id)
    if disc.trade_id is not None:
        return int(disc.trade_id)
    return None


class _SavepointRollbackError(sqlite3.OperationalError):
    """22-F T-F5 (C2-08, S-D39): a per-discrepancy ``ROLLBACK TO SAVEPOINT``
    FAILED, so that discrepancy's partial writes may still sit inside the
    run's transaction.  Raised CHAINED from the per-discrepancy error; the
    pivot's own handlers let it pass, and ``run_schwab_reconciliation`` rolls
    the WHOLE run back instead of preserving a 'failed' run row (the
    preserve path would COMMIT the partial writes)."""


def _rollback_to_savepoint_or_raise(
    conn: sqlite3.Connection, sp_name: str, original: BaseException,
) -> None:
    """``ROLLBACK TO`` + ``RELEASE`` the savepoint ``sp_name``.

    A failed ``ROLLBACK TO`` is raised as :class:`_SavepointRollbackError`
    chained from ``original`` with one ERROR record (it was suppressed before
    22-F).  A failed ``RELEASE`` after a successful ``ROLLBACK TO`` stays
    suppressed: the partial writes are already undone, and a savepoint left
    on the stack is committed or rolled back with the run."""
    try:
        conn.execute(f"ROLLBACK TO SAVEPOINT {sp_name}")
    except sqlite3.Error as cleanup_error:
        from swing.trades.entry import log_contained_note
        err = _SavepointRollbackError(
            f"ROLLBACK TO SAVEPOINT {sp_name} failed ({cleanup_error}) "
            f"after {type(original).__name__}: {original}")
        log_contained_note(
            log, err,
            "22-F: ROLLBACK TO SAVEPOINT %s failed (%s) after the "
            "per-discrepancy error (%s); the partial writes may still be in "
            "the run's transaction, so the WHOLE run is rolled back.",
            sp_name, cleanup_error, original)
        raise err from original
    except BaseException as interrupt:  # noqa: BLE001 -- 22-F R1-09
        # 22-F R1-09: an INTERRUPT (not a `sqlite3.Error`) raised by the
        # ROLLBACK TO itself.  It is NOT retyped -- an interrupt stays an
        # interrupt -- but it is recorded and chained from the
        # per-discrepancy error; the run's BaseException handler then rolls
        # the WHOLE run back.
        from swing.trades.entry import log_contained_note
        log_contained_note(
            log, interrupt,
            "22-F: ROLLBACK TO SAVEPOINT %s was interrupted (%s) after the "
            "per-discrepancy error (%s); the savepoint's state is unknown, "
            "the interrupt propagates to the run, which rolls the WHOLE run "
            "back; this connection MUST BE DISCARDED after the run.",
            sp_name, type(interrupt).__name__, original)
        raise interrupt from original
    try:
        with contextlib.suppress(sqlite3.Error):
            conn.execute(f"RELEASE SAVEPOINT {sp_name}")
    except BaseException as interrupt:  # noqa: BLE001 -- 22-F SS (R2 class)
        # 22-F self-sweep (CHARC's Round 2 class rule): an INTERRUPT at the
        # RELEASE that completes this cleanup (the ROLLBACK TO succeeded, so
        # the partial writes are undone) is recorded and re-raised CHAINED
        # from the per-discrepancy error -- never swallowed, never retyped.
        from swing.trades.entry import log_contained_note
        log_contained_note(
            log, interrupt,
            "22-F: RELEASE SAVEPOINT %s was interrupted (%s) after a "
            "successful ROLLBACK TO and the per-discrepancy error (%s); the "
            "interrupt propagates to the run, which rolls the WHOLE run back; "
            "this connection MUST BE DISCARDED after the run.",
            sp_name, type(interrupt).__name__, original)
        raise interrupt from original


def _rollback_run_or_raise(
    conn: sqlite3.Connection, original: BaseException,
) -> None:
    """Roll back the run's transaction (22-F T-F5, the 22-A template): only
    an open transaction; a rollback that ALSO fails is raised CHAINED from
    ``original`` with one ERROR record -- never suppressed."""
    if not conn.in_transaction:
        return
    try:
        conn.rollback()
    except BaseException as cleanup_error:  # noqa: BLE001
        from swing.trades.entry import log_contained_note
        still = conn.in_transaction
        log_contained_note(
            log, cleanup_error,
            "22-F: run_schwab_reconciliation failed (%s) AND the rollback of "
            "its transaction failed (%s); in_transaction reads %s after the "
            "failed rollback; this connection MUST BE DISCARDED either way.",
            original, cleanup_error, still)
        raise cleanup_error from original


def _pivot_classify_and_dispatch_for_run(
    conn: sqlite3.Connection,
    *,
    run_id: int,
    schwab_orders: list[Any],
    schwab_api_call_id: int | None,
    environment: str | None,
    counters: dict[str, int],
) -> None:
    """Spec §7.1 LOCKED pivot — savepoint-per-discrepancy classify +
    dispatch. Called inside the outer reconciliation_run transaction
    AFTER all emitters have landed; the function NEVER raises out
    (graceful-degradation per spec §7.4), EXCEPT for
    :class:`InvalidOverrideComboError` (developer-bug signal per Phase
    12.5 #1 spec §7.4 R4 M2 LOCK + plan §F invariant F16 + F21) which
    propagates out so the overall reconciliation_run fails-fast at
    integration time rather than being hidden inside
    ``tier_errored_count`` graceful-degradation.
    """
    counters.setdefault("tier1_applied_count", 0)
    counters.setdefault("tier2_pending_count", 0)
    counters.setdefault("tier_errored_count", 0)
    counters.setdefault("tier1_multi_leg_auto_redirected_count", 0)
    counters.setdefault("sandbox_auto_redirect_skipped_count", 0)

    # Read the newly-emitted discrepancies for this run.
    discrepancies = repo.list_discrepancies_for_run(conn, run_id=run_id)
    if not discrepancies:
        return

    for disc in discrepancies:
        # Only act on still-unresolved rows — pre-resolved rows (rare
        # via pre-Phase-12 import paths) are passed-through.
        if disc.resolution != "unresolved":
            continue

        # Phase 18 Arc 18-H.6.1 Part 3 + the equity_delta limbo-routing fix
        # (the 18-H.6.1 twin) — neither `untracked_broker_position` (18-H.6,
        # all-FK-null orphan) nor `equity_delta` (an account-level
        # ledger-vs-NLV coherence discrepancy) is a fill-matching ambiguity:
        # there is no broker-vs-journal RECORD to disposition. The orphan has
        # no sub-classifier (tier-2 'unsupported'); `equity_delta` DOES have a
        # sub-classifier (`_classify_equity_delta` -> tier-2
        # 'field_shape_incompatible'); EITHER way the else-branch below would
        # stamp `pending_ambiguity_resolution` (the wrong, uncleanable limbo).
        # Skip the classify/dispatch entirely so both stay `unresolved` — real
        # unaddressed findings that are run-level-counted and cleared via the
        # manual resolver (`resolve_discrepancy` -> `acknowledged_immaterial`)
        # once the operator acknowledges them. Every OTHER discrepancy type's
        # classify/dispatch behavior below is byte-identical (C1).
        if disc.discrepancy_type in (
            "untracked_broker_position",
            "equity_delta",
        ):
            continue

        # 20-A A-5 — the fills<->trades diagnostic is an internal invariant,
        # NOT a broker-vs-journal mismatch: skip classify/dispatch so it can
        # never route into `classify_discrepancy` / the tier-1 path (auto-
        # correct is structurally impossible). Stays `unresolved` + material;
        # cleared via the manual resolver. Shared predicate with the backfill.
        if _is_internal_consistency_diagnostic(disc):
            continue

        sp_name = f"correction_sp_{disc.discrepancy_id}"
        conn.execute(f"SAVEPOINT {sp_name}")
        # 22-F T-F5: the per-discrepancy handlers below roll back ONLY a
        # savepoint still on the stack (a released one has nothing to undo).
        sp_released = False
        try:
            source_payload = _extract_source_payload(disc, schwab_orders)
            journal_row = _fetch_journal_row(conn, disc)
            affected_table = _resolve_affected_table(disc)
            affected_row_id = _resolve_affected_row_id(disc)
            # Build validator chain partial (kwargs-only binding).
            if affected_row_id is not None:
                validator_chain = _functools.partial(
                    default_validator_chain(conn),
                    affected_table=affected_table,
                    affected_row_id=affected_row_id,
                )
            else:
                validator_chain = None

            classification = classify_discrepancy(
                disc,
                source_payload=source_payload,
                journal_row=journal_row,
                validator_chain=validator_chain,
            )

            if classification.tier == 1:
                try:
                    result = _apply_tier1_correction_inner(
                        conn,
                        discrepancy_id=disc.discrepancy_id,
                        classification=classification,
                        schwab_api_call_id=schwab_api_call_id,
                        environment=environment,
                    )
                    conn.execute(f"RELEASE SAVEPOINT {sp_name}")
                    sp_released = True
                    # Plan §D.5 step 1 LOCK: increment counter ONLY when
                    # the inner returned a real correction_id. Sandbox
                    # short-circuit returns id=None → counter stays at 0
                    # naturally (no journal mutation occurred).
                    if result.correction_id is not None:
                        counters["tier1_applied_count"] += 1
                except (
                    ValidatorRejectedError,
                    ReCorrectionContradictionError,
                ) as e:
                    # ROLLBACK TO undoes partial UPDATEs, but does NOT
                    # release the savepoint (SQLite semantics). 20-A A-4:
                    # ReCorrectionContradictionError (the #34/override-clobber
                    # block) routes to the SAME material tier-2 fresh-savepoint
                    # stamp as a validator rejection — a distinct ambiguity_
                    # kind so the audit names the contradiction.
                    try:
                        conn.execute(f"ROLLBACK TO SAVEPOINT {sp_name}")
                    except sqlite3.Error:
                        # Unchanged: the per-discrepancy handler below
                        # retries the ROLLBACK TO through the helper.
                        raise
                    except BaseException as interrupt:  # noqa: BLE001
                        # 22-F R2-05 (CHARC's Round 2 class ruling): an
                        # INTERRUPT at this ROLLBACK TO is recorded and
                        # re-raised CHAINED from the rejection -- never
                        # swallowed, never retyped; the run's BaseException
                        # handler rolls the WHOLE run back.
                        from swing.trades.entry import log_contained_note
                        log_contained_note(
                            log, interrupt,
                            "22-F: ROLLBACK TO SAVEPOINT %s was interrupted "
                            "(%s) after the tier-1 rejection (%s); the "
                            "interrupt propagates to the run, which rolls the "
                            "WHOLE run back; this connection MUST BE "
                            "DISCARDED after the run.",
                            sp_name, type(interrupt).__name__, e)
                        raise interrupt from e
                    try:
                        conn.execute(f"RELEASE SAVEPOINT {sp_name}")
                    except sqlite3.Error:
                        raise  # unchanged
                    except BaseException as interrupt:  # noqa: BLE001
                        # 22-F self-sweep (the R2 class rule): an INTERRUPT
                        # at the RELEASE completing this cleanup, recorded
                        # and re-raised CHAINED from the rejection.
                        from swing.trades.entry import log_contained_note
                        log_contained_note(
                            log, interrupt,
                            "22-F: RELEASE SAVEPOINT %s was interrupted (%s) "
                            "after a successful ROLLBACK TO and the tier-1 "
                            "rejection (%s); the interrupt propagates to the "
                            "run, which rolls the WHOLE run back; this "
                            "connection MUST BE DISCARDED after the run.",
                            sp_name, type(interrupt).__name__, e)
                        raise interrupt from e
                    sp_released = True
                    kind = (
                        "multi_match_within_window"
                        if isinstance(e, ReCorrectionContradictionError)
                        else "validator_rejected"
                    )
                    # Fall through to tier-2 stamp in a FRESH savepoint
                    # so failures here don't try to ROLLBACK TO an
                    # already-released sp_name (Codex R2 Minor #1).
                    fb_sp = f"correction_fallback_sp_{disc.discrepancy_id}"
                    conn.execute(f"SAVEPOINT {fb_sp}")
                    try:
                        _stamp_pending_ambiguity_inner(
                            conn,
                            discrepancy_id=disc.discrepancy_id,
                            ambiguity_kind=kind,
                            resolution_reason=str(e),
                        )
                        conn.execute(f"RELEASE SAVEPOINT {fb_sp}")
                        counters["tier2_pending_count"] += 1
                    except Exception as fb_exc:  # noqa: BLE001
                        _rollback_to_savepoint_or_raise(conn, fb_sp, fb_exc)
                        log.warning(
                            "tier-2 fallback stamp failed for discrepancy "
                            "%d: %s", disc.discrepancy_id, fb_exc,
                        )
                        counters["tier_errored_count"] += 1
            elif (
                classification.tier == 2
                and classification.auto_redirect_recipe is not None
            ):
                # Phase 12.5 #1 T-1.5 — multi-leg auto-redirect path.
                # Defensive future-proofing per F20: the initial pivot
                # cannot currently emit the recipe (source_payload reads
                # the persisted ``{"matched": null}`` sentinel for
                # ``unmatched_*_fill`` discrepancies; the classifier
                # treats that as the no-payload sentinel), so this branch
                # is a guard for any future emit-shape widening AND a
                # symmetry mirror of the backfill operational firing site
                # at ``reconciliation_backfill._handle_pass_2`` (where
                # ``_orders_to_classifier_payload`` builds the rich
                # list-shape source_payload from freshly-fetched Schwab
                # orders WITH execution-grain data).
                recipe = classification.auto_redirect_recipe
                try:
                    # Defense-in-depth: validate override combo BEFORE
                    # any mutation. Mirrors the T-1.4 service-layer
                    # guard. InvalidOverrideComboError MUST propagate
                    # per F21 (handled by the outer catch ladder below).
                    _validate_override_combo(
                        choice_code=recipe["choice_code"],
                        applied_by_override=recipe["applied_by_override"],
                        correction_action_override=recipe[
                            "correction_action_override"
                        ],
                        resolved_by_override=recipe["resolved_by"],
                    )
                    _stamp_pending_ambiguity_inner(
                        conn,
                        discrepancy_id=disc.discrepancy_id,
                        ambiguity_kind=classification.ambiguity_kind
                        or "multi_partial_vs_consolidated",
                        resolution_reason=classification.correction_reason,
                    )
                    _apply_tier2_resolution_inner(
                        conn,
                        discrepancy_id=disc.discrepancy_id,
                        choice_code=recipe["choice_code"],
                        operator_custom_payload=recipe["payload"],
                        operator_reason=(
                            f"multi-leg auto-redirect: "
                            f"{classification.correction_reason}"
                        ),
                        applied_by_override=recipe["applied_by_override"],
                        correction_action_override=recipe[
                            "correction_action_override"
                        ],
                        resolved_by_override=recipe["resolved_by"],
                        risk_policy_id=None,
                        schwab_api_call_id=schwab_api_call_id,
                        environment=environment or "production",
                    )
                    conn.execute(f"RELEASE SAVEPOINT {sp_name}")
                    sp_released = True
                    counters["tier1_multi_leg_auto_redirected_count"] += 1
                except _SandboxAutoRedirectShortCircuit as sandbox_exc:
                    # T-1.6 sandbox short-circuit. ROLLBACK TO unwinds
                    # the immediately-preceding stamp + RELEASE clears
                    # the savepoint. Discrepancy state returns to
                    # 'unresolved'.
                    _rollback_to_savepoint_or_raise(
                        conn, sp_name, sandbox_exc)
                    sp_released = True
                    counters["sandbox_auto_redirect_skipped_count"] += 1
                    log.warning(
                        "auto-redirect short-circuited under sandbox "
                        "for discrepancy %d",
                        disc.discrepancy_id,
                    )
                except InvalidOverrideComboError as combo_exc:
                    # Developer-bug per F21 + spec §7.4 R4 M2 LOCK:
                    # clean savepoint + re-raise out of the per-disc
                    # try-block so the outer catch ladder propagates
                    # (the outer ``except InvalidOverrideComboError``
                    # added below MUST come BEFORE the generic
                    # ``except Exception``).
                    _rollback_to_savepoint_or_raise(conn, sp_name, combo_exc)
                    sp_released = True
                    raise
                except (ValidatorRejectedError, ValueError) as e:
                    # Spec §7.5 fallback: roll back the auto-redirect
                    # attempt + fresh-savepoint stamp
                    # pending_ambiguity_resolution for manual operator
                    # review. NOTE: InvalidOverrideComboError is a
                    # ValueError subclass — the earlier
                    # ``except InvalidOverrideComboError`` catch above
                    # guarantees it never reaches this catch.
                    _rollback_to_savepoint_or_raise(conn, sp_name, e)
                    sp_released = True
                    fb_sp = (
                        f"correction_fallback_sp_{disc.discrepancy_id}"
                    )
                    conn.execute(f"SAVEPOINT {fb_sp}")
                    try:
                        _stamp_pending_ambiguity_inner(
                            conn,
                            discrepancy_id=disc.discrepancy_id,
                            ambiguity_kind="multi_partial_vs_consolidated",
                            resolution_reason=(
                                f"multi-leg auto-redirect declined "
                                f"post-classifier: {e}"
                            ),
                        )
                        conn.execute(f"RELEASE SAVEPOINT {fb_sp}")
                        counters["tier2_pending_count"] += 1
                    except Exception as fb_exc:  # noqa: BLE001
                        _rollback_to_savepoint_or_raise(conn, fb_sp, fb_exc)
                        log.warning(
                            "auto-redirect §7.5 fallback stamp failed "
                            "for discrepancy %d: %s",
                            disc.discrepancy_id, fb_exc,
                        )
                        counters["tier_errored_count"] += 1
            else:
                # Tier-2 — stamp pending_ambiguity_resolution via the
                # canonical service helper inside the active savepoint.
                _stamp_pending_ambiguity_inner(
                    conn,
                    discrepancy_id=disc.discrepancy_id,
                    ambiguity_kind=classification.ambiguity_kind
                    or "unsupported",
                    resolution_reason=classification.correction_reason,
                )
                conn.execute(f"RELEASE SAVEPOINT {sp_name}")
                sp_released = True
                counters["tier2_pending_count"] += 1
        except _SavepointRollbackError:
            # 22-F T-F5: a savepoint's ROLLBACK TO already failed; the run's
            # transaction state is unknown, so no per-discrepancy handler
            # degrades it -- it reaches the run, which rolls back WHOLE.
            raise
        except InvalidOverrideComboError as combo_exc:
            # Phase 12.5 #1 spec §7.4 R4 M2 LOCK + F21 — developer-bug
            # propagates out of the pivot loop. SAVEPOINT cleanup was
            # already performed by the per-disc auto-redirect catch
            # above before re-raise; defense-in-depth here in case the
            # exception was raised outside that try-block (e.g., from
            # _validate_override_combo at the dispatcher seam).
            if not sp_released:
                _rollback_to_savepoint_or_raise(conn, sp_name, combo_exc)
            raise
        except Exception as e:  # noqa: BLE001 — graceful degradation
            if not sp_released:
                _rollback_to_savepoint_or_raise(conn, sp_name, e)
            log.warning(
                "classifier or apply exception for discrepancy %d: %s",
                disc.discrepancy_id, e,
            )
            counters["tier_errored_count"] += 1


# ===========================================================================
# Arc 4b — ingestion helpers (source-direction emit, suppression, coverage-gap,
# the dedup-ladder ingest). All run INSIDE run_schwab_reconciliation's BEGIN.
# ===========================================================================

# Resolution states that make a source-direction transactionId terminal-or-
# pending (durably suppressed). A terminal disposition is FINAL for the txid.
_SOURCE_SUPPRESSION_STATES = (
    "pending_ambiguity_resolution",
    "operator_resolved_ambiguity",
    "operator_overridden",
    "acknowledged_immaterial",
)


def _source_direction_suppressed(conn: sqlite3.Connection, tx_id: str) -> bool:
    """True when a pending-or-terminal source-direction discrepancy already
    exists for this transactionId (spec §4.3 cross-run suppression belt)."""
    placeholders = ",".join("?" * len(_SOURCE_SUPPRESSION_STATES))
    row = conn.execute(
        "SELECT 1 FROM reconciliation_discrepancies "
        "WHERE discrepancy_type='cash_movement_mismatch' "
        "AND field_name='missing_journal_row' "
        "AND json_extract(expected_value_json, '$.transactionId') = ? "
        f"AND resolution IN ({placeholders}) LIMIT 1",
        (str(tx_id), *_SOURCE_SUPPRESSION_STATES),
    ).fetchone()
    return row is not None


def _emit_source_direction_cash(
    conn: sqlite3.Connection,
    *,
    run_id: int,
    tx: Any,
    flag_reason: str,
    counters: dict,
    dedup_seen: set,
    candidate_cash_movement_ids: list[int] | None = None,
    expected_kind: str | None = None,
) -> int:
    """Emit a source→journal cash_movement_mismatch (field_name=
    'missing_journal_row', all FK NULL). actual_value_json is EXACTLY
    {"matched": null} (the sole-key shape is LOAD-BEARING — _extract_source_
    payload maps it to None → the classifier routes schwab_returned_no_match).
    The flag_reason lives in expected_value_json, never in actual.

    ``expected_kind`` (fallback_multi_match only): the candidate transaction's
    classified deposit/withdraw kind, persisted so the matched_existing_row
    resolver can require an EXACT kind match (Codex R3) rather than re-deriving."""
    expected: dict[str, Any] = {
        "transactionId": str(tx.transaction_id),
        "date": tx.transaction_date,
        "type": tx.type,
        "net_amount": float(tx.net_amount),
        "description": tx.description,
        "flag_reason": flag_reason,
    }
    if candidate_cash_movement_ids is not None:
        expected["candidate_cash_movement_ids"] = sorted(candidate_cash_movement_ids)
    if expected_kind is not None:
        expected["expected_kind"] = expected_kind
    return _emit(
        conn,
        run_id=run_id,
        discrepancy_type="cash_movement_mismatch",
        field_name="missing_journal_row",
        counters=counters,
        dedup_seen=dedup_seen,
        expected_value_json=json.dumps(expected, sort_keys=True),
        actual_value_json=json.dumps({"matched": None}, sort_keys=True),
        dedup_key_override=("missing_journal_row", str(tx.transaction_id)),
    )


def _detect_coverage_gap(
    conn: sqlite3.Connection, *, period_start: str, cash_warnings: list[dict],
) -> None:
    """Spec §4.5 — read the most-recent COMPLETED schwab_api run's period_end;
    if older than the current run's period_start, a window was never scanned →
    warn. First-ever run emits an informational note (not a warning). The
    current run's own row is state='running' so it is excluded by construction.
    """
    row = conn.execute(
        "SELECT period_end FROM reconciliation_runs "
        "WHERE source='schwab_api' AND state='completed' "
        "AND finished_ts IS NOT NULL "
        "ORDER BY finished_ts DESC LIMIT 1"
    ).fetchone()
    if row is None or row[0] is None:
        cash_warnings.append({
            "step": "schwab_orders",
            "reason": "coverage_first_run",
            "detail": "coverage_first_run: no prior completed schwab_api run",
        })
        return
    prior_period_end = row[0]
    if prior_period_end < period_start:  # ISO string compare valid for ISO dates
        cash_warnings.append({
            "step": "schwab_orders",
            "reason": "coverage_gap",
            "detail": f"coverage_gap: {prior_period_end} .. {period_start}",
        })
        log.warning(
            "cash coverage gap: %s .. %s never scanned",
            prior_period_end, period_start,
        )


def _empty_cash_counters() -> dict[str, int]:
    return {
        "cash_transactions_checked": 0,
        "cash_candidates": 0,
        "cash_ingested_count": 0,
        "cash_matched_by_ref_count": 0,
        "cash_matched_by_fallback_count": 0,
        "cash_flagged_count": 0,
        "cash_skipped_trade_count": 0,
        "cash_pending_suppressed_count": 0,
        "cash_sandbox_skipped_insert_count": 0,
        # OOF-buy self-sourced rows recognized + excluded from the
        # cash_movement_mismatch emit at the step-7 PASS-2 top (auditable skip,
        # consistent with cash_pending_suppressed_count). Phase-18 follow-up #1.
        "cash_oof_self_sourced_count": 0,
        # VOID reversing-entry rows (void:<original_id>) recognized + excluded
        # from the cash_movement_mismatch emit at the step-7 PASS-2 top
        # (auditable skip, consistent with cash_oof_self_sourced_count). The gate
        # is the canonical VOID ref shape ALONE (kind-agnostic, registry-
        # independent -- plan O1). Phase-18 register D19 (`swing journal
        # cash-void`).
        "cash_void_self_sourced_count": 0,
    }


def _ingest_cash_transactions(
    conn: sqlite3.Connection,
    *,
    run_id: int,
    schwab_transactions: list[Any],
    price_tolerance: float,
    cash_warnings: list[dict],
    dedup_seen: set | None = None,
    counters: dict | None = None,
    ingested_rows: list[dict] | None = None,
    environment: str | None = None,
) -> dict[str, int]:
    """The ref-idempotent, append-only ingestion ladder (spec §4.2). Returns a
    cash-counters dict. Runs INSIDE the caller's transaction (step 6.5).

    ``ingested_rows`` (optional accumulator): per-INSERT redaction-safe
    (date,kind,amount) dicts the caller folds into the #27 cash_ingest_summary
    envelope AFTER step 7 (so the shared suppressed counter is final — Codex R7)."""
    from swing.data.models import CashMovement
    from swing.data.repos.cash import find_by_ref, insert_cash

    if dedup_seen is None:
        dedup_seen = set()
    if counters is None:
        # Standalone use (unit tests): a throwaway run-counter for _emit.
        counters = {"discrepancies_count": 0, "unresolved_discrepancies_count": 0}
    if ingested_rows is None:
        ingested_rows = []

    cc = _empty_cash_counters()
    claimed_ids: set[int] = set()

    for tx in schwab_transactions:
        cc["cash_transactions_checked"] += 1
        disp = _classify_cash_transaction(tx)

        if disp.action == "skip":
            if tx.type in ("TRADE", "RECEIVE_AND_DELIVER"):
                cc["cash_skipped_trade_count"] += 1
            continue
        if disp.action == "skip_warn":
            cash_warnings.append({
                "step": "schwab_orders",
                "reason": "skipped_nonzero_noncash",
                "detail": (
                    f"skipped {tx.type} netAmount={float(tx.net_amount):+.2f} "
                    f"(non-cash type)"
                ),
            })
            continue
        if disp.action == "flag":
            # Income flags (unrecognized / negative). Suppression-belt first.
            if _source_direction_suppressed(conn, str(tx.transaction_id)):
                cc["cash_pending_suppressed_count"] += 1
                continue
            _emit_source_direction_cash(
                conn, run_id=run_id, tx=tx, flag_reason=disp.flag_reason,
                counters=counters, dedup_seen=dedup_seen)
            cc["cash_flagged_count"] += 1
            continue

        # --- candidate: the dedup ladder ---
        cc["cash_candidates"] += 1
        tx_id = str(tx.transaction_id)
        # 1. Primary: transactionId-in-ref.
        if find_by_ref(conn, ref=tx_id) is not None:
            cc["cash_matched_by_ref_count"] += 1
            continue
        # 2. Cross-run suppression belt.
        if _source_direction_suppressed(conn, tx_id):
            cc["cash_pending_suppressed_count"] += 1
            continue
        # 3. Ref-less fallback among same-kind journal rows in the ±4d window.
        target = abs(float(tx.net_amount))
        cands: list[int] = []
        for r in conn.execute(
            "SELECT id, date, amount FROM cash_movements "
            "WHERE ref IS NULL AND kind = ?", (disp.kind,),
        ).fetchall():
            cid, cdate, camount = r[0], r[1], r[2]
            if cid in claimed_ids:
                continue
            if abs(float(camount) - target) > price_tolerance:
                continue
            if not _within_cash_match_window(cdate, tx.transaction_date, days=4):
                continue
            cands.append(cid)
        if len(cands) == 1:
            claimed_ids.add(cands[0])
            cc["cash_matched_by_fallback_count"] += 1
            continue
        if len(cands) >= 2:
            _emit_source_direction_cash(
                conn, run_id=run_id, tx=tx, flag_reason="fallback_multi_match",
                counters=counters, dedup_seen=dedup_seen,
                candidate_cash_movement_ids=cands, expected_kind=disp.kind)
            cc["cash_flagged_count"] += 1
            continue
        # 4. No match → INSERT (append-only; ref = the idempotency key).
        # Sandbox gate (Codex R9): cash_movements is a DOMAIN row — under sandbox
        # the insert is short-circuited (audit-rows-only / production-only domain
        # writes lock), mirroring the tier-1 correction sandbox short-circuit. The
        # classification + dedup still ran (counters/flags reflect the decision);
        # the would-be insert is counted separately, not as a real ingest.
        if environment == "sandbox":
            cc["cash_sandbox_skipped_insert_count"] += 1
            continue
        desc = tx.description
        note = (
            f"auto-ingested from Schwab: {desc} [reconciliation run {run_id}]"
            if desc else f"auto-ingested from Schwab [reconciliation run {run_id}]"
        )
        insert_cash(conn, CashMovement(
            id=None, date=tx.transaction_date, kind=disp.kind,
            amount=target, ref=tx_id, note=note))
        cc["cash_ingested_count"] += 1
        # Redaction-safe per-row metadata (date/kind/amount ONLY — NO
        # description prose; spec §8). The caller folds these into the #27
        # cash_ingest_summary envelope after step 7 (Codex R7).
        ingested_rows.append(
            {"date": tx.transaction_date, "kind": disp.kind, "amount": target})

    return cc


def _append_cash_ingest_summary(
    cash_warnings: list[dict],
    cash_counters: dict[str, int],
    ingested_rows: list[dict],
) -> None:
    """#27 discipline (spec §8, Codex R6+R7): append the cash-reconciliation
    summary envelope EVERY run — work or no-work — so a silent no-op is
    distinguishable from a dead path. Built AFTER step 7 so the shared
    cash_pending_suppressed_count is final. Counters always; per-row
    (date,kind,amount) when work happened; NO descriptions (redaction-safe)."""
    summary_entry: dict[str, Any] = {
        "step": "schwab_orders",
        "reason": "cash_ingest_summary",
        **cash_counters,
    }
    if ingested_rows:
        summary_entry["ingested_rows"] = ingested_rows
    cash_warnings.append(summary_entry)


_OUT_OF_FRAMEWORK_RESOLUTION_PREFIX = "out-of-framework"


def resolve_out_of_framework_orphans(
    conn: sqlite3.Connection,
    *,
    out_of_framework_tickers: tuple[str, ...],
    resolution_reason_prefix: str = _OUT_OF_FRAMEWORK_RESOLUTION_PREFIX,
) -> int:
    """Clear EXISTING declared-ticker ``untracked_broker_position`` orphan rows
    to ``acknowledged_immaterial`` with an audited reason (CHARC C3 / Ruling 3).

    SCOPED to the declared set ONLY (``UPPER(ticker) IN (<set>)``); idempotent
    (the resolution filter means a second call matches zero rows); atomic per
    row via the existing :func:`swing.trades.reconciliation.resolve_discrepancy`
    service (which owns its OWN ``BEGIN IMMEDIATE`` — so this function MUST NOT
    be called from inside ``run_schwab_reconciliation``'s outer tx; the
    operator-driven CLI surface is the clean post-COMMIT call site).

    The carve-out (the orphan pass) prevents FUTURE orphans; this clears the
    banner for rows ALREADY in the DB. ``resolve_discrepancy`` auto-clears a
    non-NULL ``ambiguity_kind`` (the live-ID-68 ``pending_ambiguity_resolution``
    path; the 0031 cross-column CHECK would otherwise reject the transition)
    and decrements the parent run's unresolved counter.

    Args:
        out_of_framework_tickers: the operator-declared set (empty -> no-op).
        resolution_reason_prefix: audit-reason prefix.

    Returns:
        The number of orphan rows resolved.
    """
    if conn.in_transaction:
        raise CallerHeldTransactionError(
            "resolve_out_of_framework_orphans calls resolve_discrepancy, which "
            "owns its own BEGIN IMMEDIATE per row; caller MUST NOT hold an open "
            "transaction (do NOT call this from inside run_schwab_reconciliation)."
        )
    declared = sorted({t.upper() for t in out_of_framework_tickers if t})
    if not declared:
        return 0

    # Build the dynamic `?` IN-clause (sqlite cannot bind a list to one
    # placeholder; empty `IN ()` is invalid SQL -> guarded above).
    placeholders = ",".join("?" * len(declared))
    candidate_rows = conn.execute(
        "SELECT discrepancy_id, resolution, ticker FROM "
        "reconciliation_discrepancies WHERE "
        "discrepancy_type = 'untracked_broker_position' "
        f"AND UPPER(ticker) IN ({placeholders}) "
        "AND resolution IN ('unresolved', 'pending_ambiguity_resolution')",
        tuple(declared),
    ).fetchall()

    resolved = 0
    for discrepancy_id, current_resolution, ticker in candidate_rows:
        try:
            resolve_discrepancy(
                conn,
                discrepancy_id=int(discrepancy_id),
                resolution="acknowledged_immaterial",
                resolution_reason=(
                    f"{resolution_reason_prefix}: {ticker} declared "
                    f"out-of-framework"
                ),
                require_current_resolution=current_resolution,
            )
        except DiscrepancyResolutionStateError:
            # TOCTOU: a concurrent resolver committed first -> skip this row.
            log.info(
                "resolve_out_of_framework_orphans: discrepancy_id=%s no longer "
                "%r; skipped", discrepancy_id, current_resolution,
            )
            continue
        resolved += 1
    return resolved


def run_schwab_reconciliation(
    conn: sqlite3.Connection,
    *,
    account_hash: str,
    period_start: str,
    period_end: str,
    schwab_orders: list[Any],
    schwab_transactions: list[Any],
    schwab_account: Any,
    pipeline_run_id: int | None = None,
    schwab_api_call_id: int | None = None,
    price_tolerance: float = _PRICE_TOLERANCE_DEFAULT,
    environment: str | None = None,
    starting_equity: float = 0.0,
    out_of_framework_tickers: tuple[str, ...] = (),
) -> Any:
    """Reconcile Schwab API responses against the journal.

    ``starting_equity`` (Arc 4b Task 8): the account starting equity used by the
    ledger-vs-NLV coherence check (step 8). The production caller
    (``_step_schwab_orders``) passes ``cfg.account.starting_equity``; the default
    is for test ergonomics only.

    Algorithm:
      1. Reject caller-held tx.
      2. BEGIN IMMEDIATE.
      3. INSERT reconciliation_runs (source='schwab_api', ...).
      4. Emit stop_mismatch per open journal trade vs Schwab working-stops.
      5. Emit position_qty_mismatch per open trade vs Schwab positions.
      6. Emit unmatched_open_fill / unmatched_close_fill / price_mismatch
         per journal-fill ↔ Schwab-order matching.
      7. Emit cash_movement_mismatch per journal-cash-movement vs Schwab
         transactions (V1 single-direction emit — journal cash movements
         absent on Schwab side).
      8. Emit equity_delta if |journal_equity − source_NLV| > $10.
      9. UPDATE state='completed', finished_ts, summary.
     10. COMMIT.

    Failure-path: outer rollback + open NEW transaction to UPDATE state='failed'
    (preserves audit row per spec §3.3.3). Discrepancies emitted prior to the
    failure are LOST (we ROLLBACK the whole run) — this differs from Phase 9
    Sub-bundle B which preserves partial discrepancies because TOS-CSV emits
    via a generator-style emitter that already committed. For V1 Schwab path,
    the all-or-nothing semantic is simpler + the discrepancy state is fully
    re-deriveable from the same source response.

    Returns:
        The persisted `ReconciliationRun` dataclass (final state =
        'completed' or 'failed').

    Raises:
        CallerHeldTransactionError on caller-held tx.
        Any exception during emit propagates (after the failure-path UPDATE
        is applied + committed).
    """
    if conn.in_transaction:
        raise CallerHeldTransactionError(
            "run_schwab_reconciliation owns its own transaction; caller MUST "
            "NOT hold an open transaction. See CLAUDE.md gotcha "
            "'in_transaction auto-detect outer transaction guards re-introduce "
            "the very race the explicit lock was meant to close'."
        )

    started_ts = now_ms()

    # SPCX out-of-framework carve-out — the operator-declared set of tickers
    # held OUTSIDE the swing framework. Normalize to an uppercased frozenset
    # once (O(1) case-insensitive membership against the Schwab symbol). The
    # orphan pass below SKIPS emitting an `untracked_broker_position` for a
    # declared ticker and surfaces the exclusion as a #27 cash_warnings line
    # (never silent). Default empty -> byte-identical to pre-carve-out behavior.
    out_of_framework_set = frozenset(
        t.upper() for t in out_of_framework_tickers if t
    )

    # Pre-compute the FRESH broker NLV BEFORE BEGIN. Arc 4b Task 8: the old
    # pre-BEGIN journal_snap read (broker-vs-broker compare) is DROPPED — the
    # authoritative journal equity is the LEDGER, computed AFTER ingestion
    # inside the txn (step 8). The run row's journal-equity/delta columns are
    # stamped at completion with the ledger value, not a stale snapshot.
    source_nlv: float | None = (
        float(schwab_account.net_liquidating_value)
        if schwab_account is not None else None
    )
    # The SINGLE normalized broker NLV (SPCX §2.4 / Codex R1 MAJOR 2). The mapper
    # does `float(nlv)` with NO finiteness check, so a NaN/inf NLV is reachable.
    # ReconciliationRun.__post_init__ rejects NaN/inf on the equity columns, so a
    # raw non-finite NLV stamped to `account_equity_source_dollars` (the run-row
    # INSERT below + the completion stamp) would crash `get_run`/`list_recent_runs`
    # on read-back — on EVERY path including a FAILED run (whose preserved row is
    # read later). Normalize ONCE here so a non-finite NLV degrades to None on the
    # stamped column everywhere; step 8 reuses this value. §9.4: this is the only
    # behavior change on the column vs today (finite NLVs are byte-identical).
    finite_source_nlv: float | None = (
        source_nlv
        if (source_nlv is not None and math.isfinite(source_nlv))
        else None
    )

    # Pre-read open trades + their fills + journal cash_movements (read-side;
    # uses implicit auto-tx if any but won't conflict because we haven't
    # BEGIN-ed yet).
    # 20-A B-2 (Codex R9) — a voided (phantom) trade never executed at the
    # broker; exclude it from reconciliation entirely (no stop-mismatch tier-1
    # mutation, no unmatched-fill noise, no journal_open_tickers masking of a
    # real untracked broker position, no journal_flat / equity-delta skew). The
    # base repos + trade-detail stay voided-visible (D19).
    from swing.trades.voided_trades import voided_trade_ids
    _voided_trade_ids = voided_trade_ids(conn)
    open_trades = [
        t for t in list_open_trades(conn) if t.id not in _voided_trade_ids
    ]
    trade_fills: dict[int, list] = {
        t.id: list_fills_for_trade(conn, trade_id=t.id) for t in open_trades
    }
    # Filter journal cash_movements to the reconciliation period.
    all_journal_cash = list_cash(conn)
    journal_cash_in_period = [
        cm for cm in all_journal_cash
        if (
            cm.date and period_start <= cm.date <= period_end
        )
    ]

    counters: dict[str, int] = {
        "discrepancies_count": 0,
        "unresolved_discrepancies_count": 0,
        "trades_reconciled_count": len(open_trades),
        "fills_reconciled_count": 0,
    }
    dedup_seen: set = set()
    cash_warnings: list[dict] = []  # Arc 4b — #27 channel (Task 9 surfaces it)
    cash_counters: dict[str, int] = _empty_cash_counters()

    # Outer transaction. We INSERT the run row, emit discrepancies, then
    # UPDATE state='completed' (or UPDATE state='failed' on mid-emit error).
    #
    # Codex R1 M#5 fix — mirror swing/trades/reconciliation.py:run_tos_reconciliation
    # failure-path semantics per spec §3.3.3: PRESERVE the run row + any
    # partial discrepancies emitted prior to the failure via UPDATE state='failed'
    # in the SAME outer transaction, then COMMIT (audit-trail integrity over
    # rollback purity). The previous design rolled back the whole transaction
    # and INSERTed a fresh failed-state row, which (a) lost partial discrepancy
    # rows and (b) diverged from Phase 9 Sub-bundle B's contract.
    run_id: int | None = None
    try:
        conn.execute("BEGIN IMMEDIATE")
        run_id = repo.insert_run(
            conn,
            source="schwab_api",
            state="running",
            started_ts=started_ts,
            source_artifact_path=(
                f"schwab_api:call/{schwab_api_call_id}"
                if schwab_api_call_id is not None
                else "schwab_api:run"
            ),
            source_artifact_sha256=None,
            period_start=period_start,
            period_end=period_end,
            # Arc 4b Task 8: the authoritative ledger equity + coherence delta
            # are computed POST-ingestion and stamped at completion (below);
            # the run row starts with them NULL. Codex R1 MAJOR 2: stamp the
            # NORMALIZED finite_source_nlv (None on a non-finite NLV) so a FAILED
            # run (whose row is preserved by update_run_failed without clearing
            # the equity columns) can never carry a non-finite source value that
            # crashes __post_init__ on a later read.
            account_equity_journal_dollars=None,
            account_equity_source_dollars=finite_source_nlv,
            equity_delta_dollars=None,
            schwab_api_call_id=schwab_api_call_id,
        )

        # --- 4. Stop mismatch ---
        for t in open_trades:
            if t.current_stop is None:
                continue
            stop_order = _find_working_stop_for_ticker(schwab_orders, t.ticker)
            if stop_order is None:
                # Open trade with no Schwab-side working stop is NOT itself a
                # discrepancy (operator may not have placed a working stop;
                # the journal carries the mental-stop value). V2 may add a
                # "missing_working_stop" advisory; V1 silent.
                continue
            schwab_price = float(stop_order.price)
            if abs(schwab_price - t.current_stop) > price_tolerance:
                _emit(
                    conn,
                    run_id=run_id,
                    discrepancy_type="stop_mismatch",
                    field_name="current_stop",
                    counters=counters,
                    dedup_seen=dedup_seen,
                    ticker=t.ticker,
                    trade_id=t.id,
                    expected_value_json=json.dumps(
                        {"current_stop": t.current_stop}, sort_keys=True,
                    ),
                    actual_value_json=json.dumps(
                        {"stop_price": schwab_price}, sort_keys=True,
                    ),
                    delta_text=(
                        f"${schwab_price - t.current_stop:+.2f} "
                        f"(schwab minus journal)"
                    ),
                )

        # --- 5. Position qty mismatch ---
        schwab_positions = getattr(schwab_account, "positions", []) or []
        for t in open_trades:
            schwab_qty = _find_position_qty(schwab_positions, t.ticker)
            if schwab_qty is None:
                continue
            # Journal qty = sum of entry-side fill quantities - close-side fill quantities.
            journal_qty = 0.0
            for f in trade_fills.get(t.id, []):
                sign = 1.0 if f.action == "entry" else -1.0
                journal_qty += sign * float(f.quantity)
            if abs(schwab_qty - journal_qty) > price_tolerance:
                _emit(
                    conn,
                    run_id=run_id,
                    discrepancy_type="position_qty_mismatch",
                    field_name="position_qty",
                    counters=counters,
                    dedup_seen=dedup_seen,
                    ticker=t.ticker,
                    trade_id=t.id,
                    expected_value_json=json.dumps(
                        {"qty": journal_qty}, sort_keys=True,
                    ),
                    actual_value_json=json.dumps(
                        {"qty": schwab_qty}, sort_keys=True,
                    ),
                    delta_text=(
                        f"{schwab_qty - journal_qty:+.2f} "
                        f"(schwab minus journal)"
                    ),
                )

        # --- 5.1. Untracked broker position (Phase 18 Arc 18-H.6) ---
        # The SCHWAB-driven orphan pass — the REVERSE of step 5's journal-driven
        # loop. Step 5 walks the journal's open_trades and looks each up in the
        # Schwab positions; it NEVER inspects a broker holding that has no
        # journal trade. So an off-framework purchase (e.g. the operator's IPO
        # shares) is invisible on the next pull, and the ledger-derived equity
        # silently drifts from the broker NLV by the orphan's unrealized P&L.
        #
        # Here we loop schwab_positions (independent of journal state) and, for
        # each whose ticker has NO matching journal open_trade, emit a
        # first-class `untracked_broker_position` discrepancy carrying the
        # equity impact (qty + market value). Additive-only: the existing
        # journal-driven checks above are byte-identical. Mirrors every other
        # `_emit` (the discrepancy row is the reconciliation OUTPUT; the
        # production-only gate that protects journal MUTATIONS lives at the
        # caller `_step_schwab_orders` + the tier-1 sandbox short-circuit).
        journal_open_tickers = {t.ticker for t in open_trades}
        for p in schwab_positions:
            if not isinstance(p, dict):
                continue
            instr = p.get("instrument") or {}
            if not isinstance(instr, dict):
                continue
            sym = instr.get("symbol")
            if not sym or sym in journal_open_tickers:
                continue
            long_q = float(p.get("longQuantity", 0) or 0)
            short_q = float(p.get("shortQuantity", 0) or 0)
            broker_qty = long_q - short_q
            # Codex R1 Major #2 — a non-finite broker qty (NaN/Inf) would
            # serialize to non-RFC-7159 JSON (`NaN`/`Infinity`) that the
            # ReconciliationDiscrepancy validator rejects on the pivot's read
            # -> a failed run with a committed invalid row. Skip the emit + warn
            # rather than poison the run (the F6-family fail-soft posture).
            if not math.isfinite(broker_qty):
                log.warning(
                    "untracked_broker_position skipped for %s: non-finite "
                    "broker qty (long=%r short=%r)", sym, long_q, short_q,
                )
                continue
            if abs(broker_qty) <= price_tolerance:
                # A zero-net (fully-closed / sweep-vehicle) broker row is not an
                # orphan holding; skip.
                continue
            # marketValue is a top-level numeric field on each Schwab position
            # dict (sibling of `instrument`; account-specification.md L176).
            # A non-finite MV is carried as None (same as absent) so the JSON
            # payload stays RFC-7159-valid (Codex R1 Major #2).
            raw_mv = p.get("marketValue")
            broker_mv: float | None
            if raw_mv is None:
                broker_mv = None
            else:
                broker_mv = float(raw_mv)
                if not math.isfinite(broker_mv):
                    broker_mv = None
            mv_text = (
                f"${broker_mv:+.2f}" if broker_mv is not None else "MV unknown"
            )
            # SPCX carve-out (CHARC C1/C2) — a ticker the operator declared
            # out-of-framework is NOT an orphan to banner: skip the emit and
            # SURFACE the exclusion as a #27 cash_warnings line (never silent;
            # the L3 auditability without a registry table). An UNDECLARED
            # untracked position still falls through to _emit below.
            if sym.upper() in out_of_framework_set:
                counters["out_of_framework_excluded_count"] = (
                    counters.get("out_of_framework_excluded_count", 0) + 1
                )
                cash_warnings.append({
                    "step": "schwab_orders",
                    "reason": "out_of_framework_excluded",
                    "detail": (
                        f"{sym}: {broker_qty:+.2f} sh @ {mv_text} excluded "
                        f"(operator-declared out-of-framework)"
                    ),
                })
                log.info(
                    "untracked_broker_position carved out for %s "
                    "(operator-declared out-of-framework): %+.2f sh @ %s",
                    sym, broker_qty, mv_text,
                )
                continue
            _emit(
                conn,
                run_id=run_id,
                discrepancy_type="untracked_broker_position",
                field_name="broker_position",
                counters=counters,
                dedup_seen=dedup_seen,
                ticker=sym,
                trade_id=None,
                expected_value_json=json.dumps(
                    {"journal_qty": 0}, sort_keys=True,
                ),
                actual_value_json=json.dumps(
                    {"qty": broker_qty, "market_value": broker_mv},
                    sort_keys=True,
                ),
                delta_text=(
                    f"{sym}: {broker_qty:+.2f} sh @ {mv_text} held at broker, "
                    f"not in journal"
                ),
            )

        # --- 5.5. A-5 fills<->trades consistency invariant (20-A) ---
        # Runs over ALL trades with entry fills (open + closed/reviewed) —
        # the corrector's own divergence sat six weeks on CLOSED trades. A
        # material, never-auto-corrected diagnostic (the shared classify-skip
        # fires at both firing sites).
        _emit_fills_trades_consistency(
            conn, run_id=run_id, counters=counters, dedup_seen=dedup_seen,
        )

        # --- 6. Fill matching (price + unmatched) ---
        # Sub-bundle 1 T-1.6: candidate-pool widening via
        # `_is_execution_bearing_candidate` per plan §A.0.1 D4 + Codex R1
        # M#1+M#2. Admits MARKET fills with price=None + executions populated,
        # AND partial-then-canceled / partial-then-replaced orders with
        # non-empty executions, AND legacy FILLED-with-price-no-executions
        # (V1 backward compat → Path B sentinel emit downstream).
        schwab_filled = [
            o for o in schwab_orders
            if _is_execution_bearing_candidate(o)
        ]
        # 20-A A-2 — TWO-PHASE fill<->execution matcher (Codex R8 MAJOR): a
        # greedy single pass let an EARLIER ambiguous fill CLAIM an execution a
        # LATER correct sibling fill needed -> false-demote. Phase 1 RESERVES
        # every unequivocal good match (price+side+within-1-session) across ALL
        # fills BEFORE Phase 2 emits/claims for the ambiguous/mismatch
        # remainder, and Phase 2's LIST (ambiguity) emit claims NOTHING
        # (evidence only), so an ambiguity can never steal a good match.
        matched_schwab_idx: set = set()
        all_fills = [
            (t, f) for t in open_trades for f in trade_fills.get(t.id, [])
        ]

        # --- Phase 1: reserve every unequivocal good match. ---
        suppressed_fill_ids: set = set()
        for t, f in all_fills:
            counters["fills_reconciled_count"] += 1
            available = [
                idx for idx, so in enumerate(schwab_filled)
                if idx not in matched_schwab_idx
                and so.instrument_symbol == t.ticker
                and abs(
                    _resolve_match_quantity(so) - float(f.quantity)
                ) <= price_tolerance
            ]
            good = _fill_good_matches(
                f, available, schwab_filled, price_tolerance,
            )
            if good:
                matched_schwab_idx.add(good[0])
                suppressed_fill_ids.add(f.fill_id)

        # --- Phase 2: emit for the NON-suppressed fills. ---
        for t, f in all_fills:
            if f.fill_id in suppressed_fill_ids:
                continue
            # The A1 ambiguity count basis is the FULL same-(ticker,qty) set,
            # SIDE-AGNOSTIC, INDEPENDENT of prior claims (Codex R3 MAJOR).
            all_qty_candidates = [
                idx for idx, so in enumerate(schwab_filled)
                if so.instrument_symbol == t.ticker
                and abs(
                    _resolve_match_quantity(so) - float(f.quantity)
                ) <= price_tolerance
            ]
            dtype = (
                "entry_price_mismatch" if f.action == "entry"
                else "close_price_mismatch"
            )
            dtype_unmatched = (
                "unmatched_open_fill" if f.action == "entry"
                else "unmatched_close_fill"
            )
            if not all_qty_candidates:
                # No same-qty broker execution at all -> unmatched.
                _emit(
                    conn, run_id=run_id, discrepancy_type=dtype_unmatched,
                    field_name="fill_match", counters=counters,
                    dedup_seen=dedup_seen, ticker=t.ticker, trade_id=t.id,
                    fill_id=f.fill_id,
                    expected_value_json=json.dumps(
                        {"qty": float(f.quantity), "price": float(f.price),
                         "action": f.action}, sort_keys=True,
                    ),
                    actual_value_json=json.dumps(
                        {"matched": None}, sort_keys=True,
                    ),
                )
                continue

            available = [
                idx for idx in all_qty_candidates
                if idx not in matched_schwab_idx
            ]

            if len(all_qty_candidates) >= 2:
                # A1 ambiguity: >=2 same-qty candidates and (by Phase 1) NO
                # reserved good match for THIS fill -> LIST-shaped emit over
                # ALL candidates -> classifier multi_match_within_window
                # (NEVER tier-1). Claim NOTHING (Codex R8 MAJOR): the ambiguity
                # is EVIDENCE only, so it can never steal a good match a sibling
                # correct fill needed (Phase 1 already reserved all good ones).
                list_payload: list[dict[str, Any]] = []
                for idx in all_qty_candidates:
                    so = schwab_filled[idx]
                    exec_price = _compute_execution_price(so)
                    dist = _fill_execution_session_distance(
                        f.fill_datetime, so,
                    )
                    list_payload.append(
                        _shape_d_candidate_payload(
                            so,
                            execution_price=(
                                exec_price if exec_price is not None
                                else so.price
                            ),
                            sessions_from_fill=dist,
                        )
                    )
                _emit(
                    conn, run_id=run_id, discrepancy_type=dtype,
                    field_name="price", counters=counters,
                    dedup_seen=dedup_seen, ticker=t.ticker, trade_id=t.id,
                    fill_id=f.fill_id,
                    expected_value_json=json.dumps(
                        {"price": float(f.price)}, sort_keys=True,
                    ),
                    actual_value_json=json.dumps(list_payload, sort_keys=True),
                    delta_text=(
                        f"{len(all_qty_candidates)} same-qty candidates; "
                        f"ambiguous match -> tier-2 (20-A A1)"
                    ),
                )
                continue

            # len(all_qty_candidates) == 1 and NOT a reserved good match.
            if not available:
                # The sole same-qty candidate was reserved by another fill in
                # Phase 1 -> THIS fill has no available execution -> unmatched
                # (never match/suppress against a claimed candidate; a
                # duplicate/missing execution must surface). Codex R4 MAJOR.
                _emit(
                    conn, run_id=run_id, discrepancy_type=dtype_unmatched,
                    field_name="fill_match", counters=counters,
                    dedup_seen=dedup_seen, ticker=t.ticker, trade_id=t.id,
                    fill_id=f.fill_id,
                    expected_value_json=json.dumps(
                        {"qty": float(f.quantity), "price": float(f.price),
                         "action": f.action}, sort_keys=True,
                    ),
                    actual_value_json=json.dumps(
                        {"matched": None}, sort_keys=True,
                    ),
                )
                continue

            idx = available[0]
            so = schwab_filled[idx]
            execution_price = _compute_execution_price(so)
            if execution_price is None:
                # OQ-A Path B sentinel emit (executions unavailable).
                matched_schwab_idx.add(idx)
                _emit(
                    conn, run_id=run_id, discrepancy_type=dtype_unmatched,
                    field_name="fill_match", counters=counters,
                    dedup_seen=dedup_seen, ticker=t.ticker, trade_id=t.id,
                    fill_id=f.fill_id,
                    expected_value_json=json.dumps(
                        {"qty": float(f.quantity), "price": float(f.price),
                         "action": f.action}, sort_keys=True,
                    ),
                    actual_value_json=json.dumps(
                        {"matched": None, "execution_unavailable": True,
                         "schwab_order_id": so.order_id,
                         "schwab_order_price": so.price}, sort_keys=True,
                    ),
                )
                continue
            # The sole available candidate is NOT a good match (it failed price
            # OR side OR session). Emit Shape-D -> classifier A2-side /
            # A2-date / A2-magnitude -> tier-2, EXCEPT a legitimate sub-2%
            # same-side same-session price fix which resolves tier-1. Claiming
            # here is safe: by Phase 2 every good match is already reserved, so
            # this candidate is good for no fill (Codex R4/R8).
            matched_schwab_idx.add(idx)
            dist = _fill_execution_session_distance(f.fill_datetime, so)
            shape_d = _shape_d_candidate_payload(
                so, execution_price=execution_price, sessions_from_fill=dist,
            )
            shape_d["candidate_count"] = 1
            _emit(
                conn, run_id=run_id, discrepancy_type=dtype,
                field_name="price", counters=counters, dedup_seen=dedup_seen,
                ticker=t.ticker, trade_id=t.id, fill_id=f.fill_id,
                expected_value_json=json.dumps(
                    {"price": float(f.price)}, sort_keys=True,
                ),
                actual_value_json=json.dumps(shape_d, sort_keys=True),
                # 4-decimal precision per plan §A.1.6: covers CVGI $0.0056 +
                # LION $0.0001 sub-cent debugging.
                delta_text=(
                    f"${execution_price - float(f.price):+.4f} "
                    f"(schwab execution minus journal)"
                ),
            )

        # --- 6.5. Arc 4b auto-ingestion (runs INSIDE this BEGIN, BEFORE the
        # step-7 journal->source scan). Coverage-gap detection first, then the
        # ref-idempotent append-only ingest ladder. INSERTs into cash_movements
        # mean step 7 + the equity check (Task 8) RE-READ list_cash afterwards.
        _detect_coverage_gap(
            conn, period_start=period_start, cash_warnings=cash_warnings)
        cash_ingested_rows: list[dict] = []
        cash_counters = _ingest_cash_transactions(
            conn,
            run_id=run_id,
            schwab_transactions=schwab_transactions,
            price_tolerance=price_tolerance,
            cash_warnings=cash_warnings,
            dedup_seen=dedup_seen,
            counters=counters,
            ingested_rows=cash_ingested_rows,
            environment=environment,
        )
        # Re-read journal cash after ingestion so step 7 scans the updated
        # ledger (freshly-ingested rows match their own source tx by ref).
        all_journal_cash = list_cash(conn)
        journal_cash_in_period = [
            cm for cm in all_journal_cash
            if (cm.date and period_start <= cm.date <= period_end)
        ]

        # --- 7. Cash-movement mismatch (Codex R1 M#6 fix) ---
        # For each journal cash_movement in the period, try to match against
        # a Schwab transaction by (date, amount within tolerance) + the
        # `kind` -> Schwab-type mapping (deposit -> ACH_RECEIPT/WIRE_IN/...;
        # withdraw -> ACH_DISBURSEMENT/WIRE_OUT/...). When the journal-side
        # has a row with no Schwab counterpart, emit cash_movement_mismatch.
        # V1 conservative: this is the journal-without-source direction;
        # source-side-without-journal (Schwab has TX not in journal) is a
        # V2 widening (operator may post-hoc the cash_movement after running
        # reconciliation).
        _matched_schwab_tx: set = set()
        # Arc 4b (Codex R8) — PASS 1: exact transactionId-in-ref reservations
        # (spec §4.1 "Primary dedup = transactionId exact"; §4.4 "freshly-ingested
        # rows match their own source transaction by ref"). Done across ALL rows
        # FIRST so a ref-backed row always claims its own (unique) transaction
        # before any same-date/same-amount ref-less manual row can steal it via
        # the heuristic — and a ref-backed row whose tx sits outside the ±4d
        # window still matches.
        _ref_matched_cm_ids: set = set()
        _ref_mismatch_cm_ids: set = set()
        for cm in journal_cash_in_period:
            if not cm.ref:
                continue
            for idx, tx in enumerate(schwab_transactions):
                if idx in _matched_schwab_tx:
                    continue
                if str(tx.transaction_id) == cm.ref:
                    # Reserve the (unique) tx so a ref-less heuristic row can't
                    # steal it. But still VALIDATE the row's value against its
                    # referenced tx (Codex R9): the exact-ref reservation must NOT
                    # silently hide value drift (the pre-Arc-4 matcher used amount
                    # as a criterion). A clean ref+value match is excluded from
                    # pass 2 (no emit). A ref-match with a WRONG amount/kind/sign
                    # is FORCED straight to the emit path in pass 2 (Codex R10:
                    # it must NOT be allowed to heuristically match a DIFFERENT
                    # same-date/same-amount tx, which would re-hide the drift).
                    _matched_schwab_tx.add(idx)
                    expected_types = _CASH_KIND_TO_SCHWAB_TYPES.get(
                        cm.kind, frozenset())
                    want_pos = cm.kind in _CASH_KIND_SIGN_POSITIVE
                    kind_ok = tx.type in expected_types
                    sign_ok = (tx.net_amount > 0) if want_pos else (tx.net_amount < 0)
                    amount_ok = (
                        abs(abs(tx.net_amount) - abs(float(cm.amount)))
                        <= price_tolerance
                    )
                    if cm.id is not None:
                        if kind_ok and sign_ok and amount_ok:
                            _ref_matched_cm_ids.add(cm.id)
                        else:
                            _ref_mismatch_cm_ids.add(cm.id)
                    break
        # PASS 2: heuristic for the rows not matched by exact ref.
        for cm in journal_cash_in_period:
            if cm.id is not None and cm.id in _ref_matched_cm_ids:
                continue  # already matched by exact transactionId in pass 1
            # Phase-18 follow-up #1 (`swing journal oof-buy`) — self-sourced OOF
            # transfer-out skip. The swing cash that bought an out-of-framework
            # holding is recorded as a `withdraw` cash_movement carrying a
            # CANONICAL OOF sentinel `ref` (oof:<TICKER>:<YYYY-MM-DD>). Its Schwab
            # counterpart is a TRADE (skipped at ingest BY DESIGN,
            # _CASH_SKIP_TX_TYPES) so there is NO cash-side source transaction to
            # match -- it is self-sourced. Exclude it from the
            # cash_movement_mismatch emit (treated as matched). ADDITIVE-ONLY:
            #   - the OOF command ALWAYS writes kind="withdraw", so the
            #     `cm.kind == "withdraw"` guard (Codex R2-MAJOR-1) means a NON-
            #     withdraw manual row carrying a canonical-looking oof: ref
            #     (deposit/interest/dividend/fee) is NOT skipped -- it runs the
            #     byte-unchanged heuristic below;
            #   - the canonical-shape predicate (Codex R1-MAJOR-1) means a
            #     non-canonical oof:-prefixed manual ref is NOT skipped;
            #   - the ticker MUST be CURRENTLY declared out-of-framework (Codex
            #     R5): a legitimate OOF transfer-out is only ever for a declared
            #     ticker (the oof-buy registry guard enforces it at write time),
            #     so an oof:<undeclared>:<date> row is NOT skipped;
            #   - the OOF sentinel ref never ref-matches in PASS 1 (numeric
            #     transaction_id vs the 'oof:' prefix are mutually exclusive).
            # Combined with the reserved `oof:` namespace at every free-form-ref
            # production writer (journal cash rejects, TOS neutralizes, the
            # Schwab cash-ingest writes numeric refs), `journal oof-buy` is the
            # SOLE producer of an oof:<declared>:<date> withdraw -> every non-OOF
            # row below runs the byte-unchanged existing code (C3 lock).
            _oof_ticker = _oof_ref_ticker(cm.ref) if cm.kind == "withdraw" else None
            if _oof_ticker is not None and _oof_ticker in out_of_framework_set:
                cash_counters["cash_oof_self_sourced_count"] += 1
                continue
            # Phase-18 D19 (`swing journal cash-void`) -- self-sourced VOID
            # reversing-entry skip. A cash-void records a REVERSING
            # cash_movement (a deposit reversing a withdraw/fee, or a withdraw
            # reversing a deposit/interest/dividend) carrying a CANONICAL VOID
            # sentinel `ref` (void:<original_id>). A void row has NO Schwab
            # counterpart -- it is a pure ledger correction -- so it is
            # self-sourced. Excluded from the cash_movement_mismatch emit
            # (treated as matched).
            #
            # KEY DIFFERENCE FROM THE OOF BRANCH ABOVE (plan O1): the gate is the
            # canonical VOID ref SHAPE ALONE -- NOT `cm.kind` and NOT a ticker
            # registry. A void row is a deposit OR a withdraw (the negation of
            # the original's sign-class), so a kind=='withdraw' gate (like OOF's)
            # would FAIL to skip a void-of-a-deposit (a void WITHDRAW) and FAIL
            # to skip a void-of-a-withdraw (a void DEPOSIT) -> a spurious
            # cash_movement_mismatch. And there is no ticker in a void ref to
            # gate on. The canonical-shape predicate (the OOF R1 canonical-shape
            # lesson) + the reserved `void:` namespace at every free-form-ref
            # writer (journal cash rejects, TOS neutralizes) make
            # `journal cash-void` the SOLE producer of a void:<id> ref -> every
            # non-void row runs the byte-unchanged existing code below (C3-V
            # lock). The numeric Schwab transaction_id vs the 'void:' prefix are
            # mutually exclusive, so a void ref never ref-matches in PASS 1.
            if cm.ref and _is_void_sentinel_ref(cm.ref):
                cash_counters["cash_void_self_sourced_count"] += 1
                continue
            j_amount = abs(float(cm.amount))
            # Arc 4b Task 7 — the 5-kind kind->type map (interest/dividend/fee
            # ride DIVIDEND_OR_INTEREST; sign disambiguates). Unknown kinds
            # cannot occur (the CHECK + validator constrain to the 5).
            expected_types = _CASH_KIND_TO_SCHWAB_TYPES.get(cm.kind, frozenset())
            # Sign: deposit/interest/dividend match a POSITIVE net_amount;
            # withdraw/fee match a NEGATIVE one. Disambiguates the sign-
            # ambiguous ELECTRONIC_FUND + the income/fee split on DIVIDEND_OR_
            # INTEREST. Strict inequalities — zero net_amount matches neither.
            want_sign_positive = cm.kind in _CASH_KIND_SIGN_POSITIVE
            match_idx = None
            # Codex R10 — a ref-match that FAILED value validation goes STRAIGHT
            # to the emit path: it must not heuristically match a DIFFERENT
            # same-date/same-amount tx (which would re-hide the drift). Its own
            # referenced tx is already consumed in pass 1.
            ref_mismatch = cm.id is not None and cm.id in _ref_mismatch_cm_ids
            for idx, tx in enumerate(schwab_transactions):
                if ref_mismatch:
                    break  # force the emit path; skip the heuristic entirely
                if idx in _matched_schwab_tx:
                    continue
                if tx.type not in expected_types:
                    continue
                if (
                    (want_sign_positive and tx.net_amount <= 0)
                    or (not want_sign_positive and tx.net_amount >= 0)
                ):
                    continue
                # Arc 4b Task 7 — ±4-day shared window predicate (was an
                # exact-date equality; the brittleness that produced 66/67).
                if not _within_cash_match_window(
                    tx.transaction_date, cm.date, days=4,
                ):
                    continue
                if abs(abs(tx.net_amount) - j_amount) > price_tolerance:
                    continue
                match_idx = idx
                break
            if match_idx is None:
                # Journal-direction pending-only suppression (spec §4.3): skip
                # the emit when an OPEN pending already exists for this cm.id
                # (counted, so the run record still shows the condition).
                if cm.id is not None and conn.execute(
                    "SELECT 1 FROM reconciliation_discrepancies "
                    "WHERE discrepancy_type='cash_movement_mismatch' "
                    "AND cash_movement_id = ? "
                    "AND resolution='pending_ambiguity_resolution' LIMIT 1",
                    (int(cm.id),),
                ).fetchone() is not None:
                    cash_counters["cash_pending_suppressed_count"] += 1
                    continue
                _emit(
                    conn,
                    run_id=run_id,
                    discrepancy_type="cash_movement_mismatch",
                    field_name="net_amount",
                    counters=counters,
                    dedup_seen=dedup_seen,
                    cash_movement_id=cm.id,
                    expected_value_json=json.dumps(
                        {
                            "date": cm.date,
                            "kind": cm.kind,
                            "amount": cm.amount,
                        },
                        sort_keys=True,
                    ),
                    actual_value_json=json.dumps(
                        {"matched": None}, sort_keys=True,
                    ),
                )
            else:
                _matched_schwab_tx.add(match_idx)

        # #27 cash_ingest_summary envelope — built HERE (after step 7) so the
        # shared cash_pending_suppressed_count reflects BOTH the ingest belt and
        # the journal-direction suppression above (Codex R7). Every run.
        _append_cash_ingest_summary(
            cash_warnings, cash_counters, cash_ingested_rows)

        # --- 8. Equity coherence (Arc 4b Task 8; SPCX §2.4 swing-NLV) ---
        # Compute the LEDGER equity AFTER ingestion (the same function + inputs
        # the dashboard tile uses) and compare it to a SWING-SCOPED broker NLV.
        #
        # SPCX §2.4 — "flat for swing", drift-only. The old gate fired only when
        # flat on BOTH sides where `broker_flat = len(schwab_positions) == 0`. A
        # declared out-of-framework holding (SPCX) made broker_flat False and
        # SUPPRESSED the whole check, hiding a real swing-ledger-vs-broker drift
        # for as long as the declared position was held. §2.4 generalizes the
        # gate to `broker_flat_swing` (the broker positions MINUS the declared
        # out-of-framework set is empty) and reconciles the ledger against a
        # `swing_nlv = source_nlv - Σ(declared marketValue)` taken from the SAME
        # account snapshot (C1). The check fires when swing is flat-for-swing
        # even while a declared holding is open.
        #
        # Phase 18 Arc 18-H.6 (refinement 2): the old journal-flat-but-broker-
        # position case used to append an `orphan_broker_position` cash-warning
        # here; that warning is REPLACED by the first-class
        # `untracked_broker_position` discrepancy emitted in step 5.1 above. An
        # UNDECLARED broker position still makes broker_flat_swing False, so a
        # mis-attributable equity_delta is NOT emitted while it is held.
        ledger_equity = current_equity(
            starting_equity=starting_equity,
            exits=list_all_exitshape_via_fills(conn),
            cash_movements=list_cash(conn),
        )
        # finite_source_nlv is normalized ONCE pre-BEGIN (above) so the run-row
        # INSERT + the completion stamp + step 8 all share the single value.
        # finite_ledger_equity normalizes the LEDGER the same way (Codex R1
        # MAJOR 1): cfg.account.starting_equity has NO finiteness validator, so a
        # non-finite starting_equity (or cash/realized component) propagates a
        # non-finite ledger. A non-finite ledger would (a) make the coherent LOG
        # emit a spurious "coherent" on a NaN comparison, and (b) crash
        # ReconciliationRun.__post_init__ on the `account_equity_journal_dollars`
        # stamp at read-back. Normalize to finite-or-None; the journal column
        # stamps None on non-finite (raw otherwise) and the fire/log are gated on
        # a finite ledger (no fire, no coherent log).
        finite_ledger_equity: float | None = (
            ledger_equity if math.isfinite(ledger_equity) else None
        )
        # RAW columns (§9.4): account_equity_source_dollars stays the raw broker
        # NLV (finite or None) and equity_delta_dollars stays the raw
        # `ledger - source_nlv` on EVERY path. The swing-scoped values never
        # touch these columns. coherence_delta is finite-or-None because both
        # inputs are normalized to finite-or-None.
        coherence_delta: float | None = (
            finite_ledger_equity - finite_source_nlv
            if (finite_ledger_equity is not None
                and finite_source_nlv is not None) else None
        )

        # broker_flat_swing := the broker positions MINUS the declared
        # out-of-framework set is empty. Defined over the SAME schwab_positions
        # elements legacy `broker_flat = len(schwab_positions) == 0` counts (NO
        # nonzero-qty filter) so it reduces EXACTLY to broker_flat when the
        # declared set is empty (C3). REUSES the orphan pass's symbol-upper read.
        def _declared(p: object) -> bool:
            if not isinstance(p, dict):
                return False
            instr = p.get("instrument") or {}
            sym = instr.get("symbol", "") if isinstance(instr, dict) else ""
            return bool(sym) and sym.upper() in out_of_framework_set

        declared_held = [p for p in schwab_positions if _declared(p)]
        undeclared_positions = [p for p in schwab_positions if not _declared(p)]
        broker_flat_swing = len(undeclared_positions) == 0
        # A declared position is actually PRESENT/held in this snapshot (an
        # un-held declared ticker is simply absent from schwab_positions, so it
        # never appears in declared_held — §9.3 Σ scope).
        swing_scope_active = len(declared_held) > 0
        journal_flat = len(open_trades) == 0

        # Σ(declared marketValue) over the PRESENT declared positions, from the
        # SAME snapshot (C1). C2 — suppress NEVER treat-as-0: any declared MV
        # that is None / non-numeric / non-finite makes the swing-scoped check
        # UNAVAILABLE (declared_mv_available=False). Coercing a missing MV to 0
        # would compute swing_nlv = full NLV -> a FALSE DRIFT of ~the declared MV
        # (the OTHER L2 direction). Mirrors the orphan pass MV handling.
        declared_oof_mv = 0.0
        declared_mv_available = True
        for p in declared_held:
            raw_mv = p.get("marketValue") if isinstance(p, dict) else None
            if raw_mv is None:
                declared_mv_available = False
                break
            try:
                mv = float(raw_mv)
            except (TypeError, ValueError):
                declared_mv_available = False
                break
            if not math.isfinite(mv):
                declared_mv_available = False
                break
            declared_oof_mv += mv

        # swing_nlv is computable only on the swing-scoped path with all declared
        # MVs available AND a finite broker NLV AND a finite ledger (Codex R1
        # MAJOR 1 — a non-finite ledger must not produce a swing-scoped fire/log).
        swing_nlv_computable = (
            swing_scope_active
            and declared_mv_available
            and finite_source_nlv is not None
            and finite_ledger_equity is not None
        )
        swing_nlv: float | None = None
        if swing_nlv_computable:
            swing_nlv = finite_source_nlv - declared_oof_mv
            # Belt — both inputs already finite.
            if not math.isfinite(swing_nlv):
                swing_nlv = None
                swing_nlv_computable = False

        # Derive ONE evaluated (eval_nlv, eval_delta, eval_basis) governing the
        # FIRE decision + the emitted actual_value_json (on fire) + the
        # swing-scoped LOG (on coherence). It does NOT govern the RAW run-row
        # columns (§9.4).
        #   - legacy path (nothing declared/held): eval against finite_source_nlv,
        #     basis "net_liq" (byte-identical to today; broker_flat_swing ==
        #     broker_flat here).
        #   - swing-scoped path (declared held, MVs+NLV available): eval against
        #     swing_nlv, basis "net_liq_minus_declared_oof".
        #   - C2 degrade (declared held but MV/NLV unavailable): NEVER fires; no log.
        if swing_nlv_computable:
            eval_nlv = swing_nlv
            eval_delta = finite_ledger_equity - swing_nlv
            eval_basis = _SWING_COHERENCE_BASIS
        elif not swing_scope_active:
            eval_nlv = finite_source_nlv
            eval_delta = coherence_delta
            eval_basis = "net_liq"
        else:
            # C2 degrade (swing_scope_active but not swing_nlv_computable):
            # suppress entirely (no fire, no swing-scoped log).
            eval_nlv = None
            eval_delta = None
            eval_basis = None

        fired = False
        if (
            journal_flat
            and broker_flat_swing
            and eval_nlv is not None
            and eval_delta is not None
            and abs(eval_delta) > _cash_coherence_tolerance(eval_nlv)
        ):
            fired = True
            if eval_basis == _SWING_COHERENCE_BASIS:
                actual_payload = {
                    # Legacy key preserved so the existing consumers
                    # (reconciliation_render._pairs_equity_delta + the
                    # reconcile resolution VM) render the "actual" equity cell
                    # as swing_nlv (the value the ledger was compared against),
                    # NOT blank. On the swing-scoped path eval_nlv IS swing_nlv.
                    "equity_dollars": eval_nlv,
                    "swing_nlv": eval_nlv,
                    "source_nlv": finite_source_nlv,
                    "declared_oof_mv": declared_oof_mv,
                    "basis": _SWING_COHERENCE_BASIS,
                }
                delta_text = f"${eval_delta:+.2f} (ledger minus swing_nlv)"
            else:
                actual_payload = {"equity_dollars": eval_nlv, "basis": "net_liq"}
                delta_text = f"${eval_delta:+.2f} (ledger minus net_liq)"
            _emit(
                conn,
                run_id=run_id,
                discrepancy_type="equity_delta",
                field_name="net_liquidating_value",
                counters=counters,
                dedup_seen=dedup_seen,
                expected_value_json=json.dumps(
                    {"equity_dollars": finite_ledger_equity, "basis": "ledger"},
                    sort_keys=True,
                ),
                actual_value_json=json.dumps(actual_payload, sort_keys=True),
                delta_text=delta_text,
            )

        # Swing-scoped coherent LOG (§9.4) — the coherent-case artifact + the
        # operator/test (a) distinguisher. Emitted ONLY on the swing-scoped path
        # when eligible (journal_flat AND broker_flat_swing AND swing_nlv
        # computable) and the check did NOT fire (|delta| <= tol -> coherent).
        # Proves the swing-scoped evaluation RAN and found coherence (a real
        # drift would have fired). NO log line on the legacy or C2-degrade paths.
        # The fire/log paths are mutually exclusive. ASCII-only (rides the
        # pipeline.log seam; mirrors the Arc-4b cash INFO line).
        if (
            swing_nlv_computable
            and journal_flat
            and broker_flat_swing
            and not fired
        ):
            log.info(
                "swing-nlv coherence: basis=%s source_nlv=%.2f swing_nlv=%.2f "
                "declared_oof_mv=%.2f swing_coherence_delta=%+.2f (coherent)",
                _SWING_COHERENCE_BASIS,
                finite_source_nlv,
                swing_nlv,
                declared_oof_mv,
                finite_ledger_equity - swing_nlv,
            )

        # --- 8.5. PHASE 12 C.C PIVOT: classify + dispatch per discrepancy ---
        # Spec §7.1 LOCKED savepoint-per-discrepancy discipline. NEVER raises
        # out (graceful degradation per spec §7.4). Plan §D.5 step 3 LOCK:
        # under sandbox we STILL iterate + classify (so classifier counters
        # reflect what would have happened) but pass environment='sandbox'
        # through to `_apply_tier1_correction_inner` which short-circuits
        # the journal mutation. tier1_applied_count stays 0 naturally
        # because the inner returns correction_id=None and the counter
        # increment guards on that.
        _pivot_classify_and_dispatch_for_run(
            conn,
            run_id=run_id,
            schwab_orders=schwab_orders,
            schwab_api_call_id=schwab_api_call_id,
            environment=environment,
            counters=counters,
        )

        # --- 9. UPDATE state='completed' ---
        finished_ts = now_ms()
        if finished_ts < started_ts:
            finished_ts = started_ts

        # Codex R1 Major #3 — recompute unresolved_discrepancies_count
        # post-pivot. _emit increments at INSERT time; the pivot flips
        # rows OFF 'unresolved' (tier-1 → auto_corrected_from_schwab;
        # tier-2 → pending_ambiguity_resolution). Recomputing from the
        # canonical resolution column is more robust than tracking
        # decrement deltas in counter state.
        unresolved_now = conn.execute(
            "SELECT COUNT(*) FROM reconciliation_discrepancies "
            "WHERE run_id = ? AND resolution = 'unresolved'",
            (run_id,),
        ).fetchone()[0]
        counters["unresolved_discrepancies_count"] = int(unresolved_now)

        summary = {
            "open_trades_checked": len(open_trades),
            "schwab_orders_checked": len(schwab_orders),
            "schwab_transactions_checked": len(schwab_transactions),
            "discrepancies_emitted": counters["discrepancies_count"],
            "tier1_applied_count": counters.get("tier1_applied_count", 0),
            "tier2_pending_count": counters.get("tier2_pending_count", 0),
            "tier3_overridden_count": 0,  # always 0 — tier-3 is post-run operator-initiated
            "tier_errored_count": counters.get("tier_errored_count", 0),
            # SPCX carve-out (#27) — count of broker positions skipped because
            # the operator declared the ticker out-of-framework (the exclusion
            # detail rides the cash_warnings channel below).
            "out_of_framework_excluded_count": counters.get(
                "out_of_framework_excluded_count", 0
            ),
            # Arc 4b — auto-ingestion counters + the #27 cash_warnings channel.
            **cash_counters,
            "cash_warnings": cash_warnings,
        }
        repo.update_run_completed(
            conn,
            run_id=run_id,
            finished_ts=finished_ts,
            trades_reconciled_count=counters["trades_reconciled_count"],
            fills_reconciled_count=counters["fills_reconciled_count"],
            discrepancies_count=counters["discrepancies_count"],
            unresolved_discrepancies_count=counters["unresolved_discrepancies_count"],
            summary_json=json.dumps(summary, sort_keys=True),
            # Arc 4b Task 8: stamp the LEDGER equity + coherence delta (computed
            # post-ingestion), not a stale pre-run snapshot. SPCX §2.4 §9.4: the
            # columns STAY RAW — account_equity_source_dollars is the RAW broker
            # NLV (finite or None on a non-finite NLV; the only behavior change
            # vs today, closing the latent __post_init__ NaN/inf crash) and
            # equity_delta_dollars is the RAW `ledger - source_nlv` (NOT
            # swing-scoped). The swing-scoped values ride the equity_delta
            # discrepancy's actual_value_json on fire + the coherent LOG line.
            # Codex R1 MAJOR 1: stamp finite_ledger_equity (None on a non-finite
            # ledger) so __post_init__'s NaN/inf rejection on the journal column
            # never trips at read-back.
            account_equity_journal_dollars=finite_ledger_equity,
            account_equity_source_dollars=finite_source_nlv,
            equity_delta_dollars=coherence_delta,
        )
        # Arc 4b — one INFO cash summary line (rides the pipeline.log seam; the
        # two-belt redactor scrubs any description prose). #27: every run emits
        # the expected-vs-actual envelope so a silent no-op is distinguishable.
        log.info(
            "cash ingest: checked=%d candidates=%d ingested=%d "
            "matched_ref=%d matched_fallback=%d flagged=%d skipped_trade=%d "
            "suppressed=%d warnings=%d",
            cash_counters["cash_transactions_checked"],
            cash_counters["cash_candidates"],
            cash_counters["cash_ingested_count"],
            cash_counters["cash_matched_by_ref_count"],
            cash_counters["cash_matched_by_fallback_count"],
            cash_counters["cash_flagged_count"],
            cash_counters["cash_skipped_trade_count"],
            cash_counters["cash_pending_suppressed_count"],
            len(cash_warnings),
        )
        conn.commit()
    except CallerHeldTransactionError:
        raise
    except BaseException as exc:  # noqa: BLE001 -- 22-F T-F5 (C2-08, S-D39)
        # Codex R1 M#5 — failure-path PRESERVES the run row + partial
        # discrepancies inside the SAME outer transaction per spec §3.3.3.
        # Mirrors run_tos_reconciliation: UPDATE state='failed', COMMIT.
        # If run_id is None (failure BEFORE the run-row INSERT landed),
        # rollback semantics apply (outer-layer failure; nothing to preserve).
        # 22-F T-F5: so do a non-Exception (an interrupt) and a failed
        # per-discrepancy ROLLBACK TO (`_SavepointRollbackError`) -- the
        # preserve path would COMMIT that discrepancy's partial writes. The
        # rollback follows the 22-A template: a rollback that ALSO fails is
        # raised chained from the original with one ERROR record.
        if (run_id is None or not isinstance(exc, Exception)
                or isinstance(exc, _SavepointRollbackError)):
            _rollback_run_or_raise(conn, exc)
            raise
        try:
            failed_finished_ts = now_ms()
            if failed_finished_ts < started_ts:
                failed_finished_ts = started_ts
            # Best-effort UPDATE in the same outer transaction (the BEGIN
            # IMMEDIATE write-lock may have been lost to a concurrent
            # force_clear). What propagates when the preserve write fails:
            # - sqlite3.Error: rolled back; the run's `exc` propagates.
            # - an ordinary non-sqlite Exception: rolled back; the preserve
            #   error propagates IN PLACE OF `exc` (pre-arc behaviour, banked
            #   as a D39 facet at the bare `raise` below).
            # - an interrupt (non-Exception): rolled back; one record names
            #   `exc`, and the interrupt is raised from it.
            # In every case, if the rollback itself fails, the rollback error
            # propagates chained from the preserve error (S-D39; AL-13).
            try:
                repo.update_run_failed(
                    conn,
                    run_id=run_id,
                    finished_ts=failed_finished_ts,
                    error_message=f"{type(exc).__name__}: {exc!s}"[:200],
                )
                conn.commit()
            except BaseException as preserve_error:  # noqa: BLE001
                # 22-F R4-01 (ii): the S-D39 `original` is the exception in
                # flight WHEN THE CLEANUP RUNS -- here `preserve_error`.
                _rollback_run_or_raise(conn, preserve_error)
                if not isinstance(preserve_error, sqlite3.Error):
                    if not isinstance(preserve_error, Exception):
                        # 22-F R4-01 (i): an interrupt at the preserve write
                        # gets ONE record naming the run's error and is
                        # raised FROM it -- implicit context is not a record.
                        from swing.trades.entry import log_contained_note
                        log_contained_note(
                            log, preserve_error,
                            "22-F: run_schwab_reconciliation failed (%s) and "
                            "its failed-run PRESERVE write was interrupted "
                            "(%s: %s); a transaction still open was rolled "
                            "back, and the interrupt propagates chained from "
                            "the run's error.",
                            exc, type(preserve_error).__name__,
                            preserve_error)
                        raise preserve_error from exc
                    raise
        finally:
            # Always propagate the original exception.
            pass
        raise

    out = repo.get_run(conn, run_id)
    assert out is not None  # we just committed
    return out


# ---------------------------------------------------------------------------
# Arc 19-F — orphan-tolerant discrepancy resolution (the D19 raw-delete case).
#
# A discrepancy can reference an FK subject row (fill / cash_movement / trade)
# that was RAW-DELETED out from under it (D19's interim doctrine keeps raw
# DELETE as the only manual row removal, so recurrence across those three
# tables is EXPECTED). The tier-2 resolver reads that row to snapshot its
# pre-correction value and RAISES when it is gone, trapping the discrepancy
# in ``pending_ambiguity_resolution`` with no supported clear path. These two
# helpers let the web + CLI resolve surfaces recognize the FK-orphan state and
# route it to a terminal ``acknowledged_immaterial`` resolution carrying an
# orphan-marked reason -- the MECHANISM (F3), not a one-time patch.
# ---------------------------------------------------------------------------


def orphaned_affected_target(
    conn: sqlite3.Connection, disc: Any,
) -> tuple[str, int] | None:
    """Return ``(table, row_id)`` of a discrepancy's referenced FK subject row
    when that row NO LONGER EXISTS (a raw-delete orphan, e.g. D19's
    ``cash_movement_id=5``), else ``None``.

    Mirrors ``reconciliation_auto_correct._resolve_affected_target``'s FK
    precedence (fill_id -> cash_movement_id -> trade_id) so it names the EXACT
    row the tier-2 resolver would fail to read. Returns ``None`` when:

      - no FK is set (all-NULL: equity_delta / snapshot_mismatch / the
        source-direction ``missing_journal_row`` rows -> handled by their own
        branches, NOT FK-orphans), OR
      - the referenced FK row EXISTS (a live tier-2 row -> must reach the
        tier-2 form unchanged; the no-regression lock).

    The ``table`` / column values come from a CLOSED internal set (never
    operator input) so the f-string interpolation is safe (same discipline as
    ``_read_journal_value``).
    """
    if getattr(disc, "fill_id", None) is not None:
        table, rid, col = "fills", int(disc.fill_id), "fill_id"
    elif getattr(disc, "cash_movement_id", None) is not None:
        table, rid, col = "cash_movements", int(disc.cash_movement_id), "id"
    elif getattr(disc, "trade_id", None) is not None:
        table, rid, col = "trades", int(disc.trade_id), "id"
    else:
        return None
    exists = conn.execute(
        f"SELECT 1 FROM {table} WHERE {col} = ?", (rid,)  # noqa: S608 (closed set)
    ).fetchone()
    return None if exists is not None else (table, rid)


def compose_orphan_reason(
    table: str, row_id: int, operator_reason: str | None = None,
) -> str:
    """Compose the orphan-marked ``resolution_reason`` (F1 audit discipline).

    ALWAYS non-empty: the system marker names the exact missing subject row so
    the audit trail explicitly says WHY the discrepancy was resolved
    subject-less. An optional operator rationale is appended when supplied.
    ASCII-only (the Windows cp1252 gotcha).
    """
    marker = (
        f"orphan-resolved (subject row gone): {table} id={row_id} no longer "
        f"exists (raw-deleted; e.g. D19 double-debit correction)."
    )
    extra = (operator_reason or "").strip()
    return f"{marker} {extra}" if extra else marker


__all__ = [
    "CallerHeldTransactionError",
    "compose_orphan_reason",
    "orphaned_affected_target",
    "run_schwab_reconciliation",
]
