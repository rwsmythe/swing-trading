"""Phase 12 Sub-sub-bundle C.C — auto-correction service.

Spec §5 + §7. Outer functions own ``BEGIN IMMEDIATE`` / ``COMMIT`` /
``ROLLBACK`` envelopes and reject caller-held transactions. Inner
functions accept caller-controlled tx and never call ``conn.commit()``.

Public surface:
    - :func:`apply_tier1_correction` — outer (own-tx).
    - :func:`apply_tier2_resolution` — outer (own-tx).
    - :func:`apply_tier3_override` — outer (own-tx).
    - :func:`stamp_pending_ambiguity` — outer (own-tx).
    - :class:`CorrectionResult` — service-layer return shape.
    - :class:`CallerHeldTransactionError` — outer-fn precondition guard.
    - :class:`ValidatorRejectedError` — inner-fn re-raise on validator failure.
    - :class:`AlreadySupersededError` — inner-fn re-raise when target row
      already has a successor in its chain.

Inner / caller-tx helpers (intended for reconciliation-flow pivot
consumers at T-C.5 / T-C.6 / backfill T-D.6):
    - :func:`_apply_tier1_correction_inner`
    - :func:`_apply_tier2_resolution_inner`
    - :func:`_apply_tier3_override_inner`
    - :func:`_stamp_pending_ambiguity_inner`

The inner helpers never own a transaction — they expect the caller to
hold an open tx (or savepoint). The pivot loops at T-C.5/T-C.6 wrap each
per-discrepancy invocation in a SAVEPOINT.

Composability discipline (CLAUDE.md "Service-layer ``with conn:``" gotcha
+ Phase 9 Sub-bundle A precedent): outer fns ALWAYS own + commit; inner
fns NEVER call ``conn.commit()`` / ``conn.rollback()``.
"""
from __future__ import annotations

import dataclasses as _dataclasses
import functools
import json
import logging
import math
import sqlite3
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from swing.data.models import ReconciliationCorrection
from swing.data.repos.fills import _recompute_aggregates, insert_fill_with_event
from swing.data.repos.reconciliation_corrections import (
    get_correction,
    insert_correction,
    list_corrections_by_affected_row,
    list_corrections_by_discrepancy,
    update_superseded_by,
)
from swing.trades.entry_price_sync import SYNC_COMMAND as _ENTRY_PRICE_SYNC_SURFACE
from swing.trades.reconciliation_classifier import ClassificationResult
from swing.trades.reconciliation_validators import default_validator_chain

logger = logging.getLogger(__name__)


def _rollback_or_raise_discard(conn: sqlite3.Connection, original: BaseException,
                               where: str) -> None:
    """22-F S-D39 (the 22-A template, `cohort_provenance_correction.py`):
    roll back THIS function's transaction after ``original``; a rollback that
    ALSO fails is never suppressed -- it is raised CHAINED from ``original``
    with one ERROR record saying the connection must be discarded.  Returns
    normally when there is nothing to roll back or the rollback works (the
    caller then re-raises ``original``)."""
    if not conn.in_transaction:
        return
    try:
        conn.rollback()
    except BaseException as cleanup_error:  # noqa: BLE001 -- the CLASS
        from swing.trades.entry import log_contained_note
        still = conn.in_transaction
        log_contained_note(
            logger, cleanup_error,
            "22-F: %s failed (%s) AND the rollback of its transaction failed "
            "(%s); in_transaction reads %s after the failed rollback; this "
            "connection MUST BE DISCARDED either way.",
            where, original, cleanup_error, still)
        raise cleanup_error from original


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class CallerHeldTransactionError(Exception):
    """Outer (own-tx) service fn called inside an existing transaction.

    Mirrors Phase 9 Sub-bundle A ``supersede_active_policy`` +
    Sub-bundle B reconciliation precedent: caller MUST NOT hold an open
    tx. Compose by calling the corresponding ``_inner`` variant instead.
    """


class ValidatorRejectedError(Exception):
    """Validator chain returned ``(False, reason)`` for a proposed correction.

    Inner functions raise this so the caller (flow pivot at T-C.5/T-C.6
    OR explicit tier-2/tier-3 caller) can disposition the discrepancy as
    ``validator_rejected`` or surface the rejection to the operator.
    """


class ReCorrectionContradictionError(Exception):
    """20-A Task A-4 — a tier-1 auto-correction would CHANGE a fill's already-
    effective canonical value to a DIFFERENT one.

    The D25 forensic pinned #34: the corrector re-fired over its own correct
    #33 fix (35.65 -> 32.06). A canonical value that already exists and
    differs is a contradiction by definition, whatever tier set it — so this
    blocks BOTH the auto-re-fire (#34) AND a tier-1 that would clobber an
    OPERATOR OVERRIDE (the corrector can never again remove the human). The
    pivot + the backfill catch it and route to a material tier-2 stamp.

    Dedicated identity (plan §13 micro-lock) — NOT ``ValidatorRejectedError``:
    a re-correction contradiction is a distinct alarm the audit must name.
    """


# `correction_choice` codes whose correction wrote MORE THAN the single
# journal column the generic tier-3 override can write. Owned here because
# this is the module that must refuse them; each entry is added by the surface
# that mints the choice code.
_MULTI_ROW_CORRECTION_CHOICES: frozenset[str] = frozenset({
    "correct_entry_date",  # swing/trades/entry_date_correction.py
})


class ReservedJournalFieldError(Exception):
    """A generic correction path tried to write a COUPLED journal column.

    Item-5 (Codex R9 Major 1). Some columns cannot be written coherently on
    their own; the dedicated surface named in the message owns them.
    """


class ImmutableJournalFieldError(ValueError):
    """A correction path tried to write a WRITE-ONCE IDENTITY column.

    22-A4 Task 1b -- CHARC's attached condition on the arc's authorization.
    This is the SIBLING of `ReservedJournalFieldError`, not a member of it:
    that one refuses a COUPLED column and routes the operator to the surface
    that writes the coupling coherently. `trades.attempt_id` has no such
    surface -- see `_IMMUTABLE_JOURNAL_FIELDS`.

    DERIVED FROM `ValueError`, and that is load-bearing rather than
    stylistic. `ReservedJournalFieldError` inherits directly from `Exception`,
    and both delivery callers -- the CLI's `discrepancy resolve-ambiguity`
    (`ValueError` -> `click.UsageError` -> exit 2) and the web's
    `POST /reconcile/discrepancy/{id}/resolve` (`ValueError` -> 400) -- name
    `ValueError` and have no handler for a bare `Exception` subclass. A
    bare-`Exception` refusal would surface as an uncaught CLI traceback and a
    web 500: the same operator experience the condition exists to replace,
    arriving one layer out. Deriving from `ValueError` reaches both existing
    handlers with NO production caller edit.
    """


# ---------------------------------------------------------------------------
# THE ENTRY-DATE COUPLING INVARIANT (item-5; stated as an invariant after the
# review found four separate holes in a guard whose UNIT OF COUPLING had never
# been decided -- it was being discovered by counterexample).
#
#   `trades.entry_date`, the date-prefix of the AUTHORITATIVE entry fill's
#   `fills.fill_datetime`, and the `reason='entered'`
#   `watchlist_archive.removed_date` for that trade MUST always name the SAME
#   calendar date. Any write that changes one MUST change all three, in one
#   transaction.
#
# `record_entry` establishes the invariant (it derives all three from one
# input); `swing journal correct-entry-date` is the only thing that may move
# it, and it moves all three atomically.
#
# ENFORCEMENT, in two parts, chosen because they are STRUCTURAL -- neither
# depends on a correction row existing, on which discrepancy is in play, or on
# which tier is dispatching:
#
#   1. THE COLUMNS ARE RESERVED. Every generic tier-1/2/3 journal write goes
#      through `_update_journal_field`, so refusing the coupled columns there
#      closes every generic path at once. Two of the three are reachable that
#      way; `watchlist_archive` is not in the `affected_table` enum at all, so
#      no generic path can reach the third.
#   2. THE BOUND FILL CANNOT BE DESTROYED. A reservation guards a COLUMN WRITE
#      and cannot see a row DELETE (`split_into_partials` replaces the fill
#      with partials), so the `bound_fill_id` barrier covers that shape.
#
# This SUPERSEDES the correction-keyed barriers as the load-bearing defence:
# those now serve only the delete shape and a clearer message when someone
# targets the correction head itself. The item-4 precedent applies -- when one
# affordance is attacked repeatedly, REMOVE it rather than validate it a fourth
# time. Writing an entry fill's datetime WITHOUT moving the other two is
# exactly the incoherent operation, so the affordance is not worth preserving;
# the refusal names the surface that does it coherently.
# ---------------------------------------------------------------------------
_ENTRY_DATE_COUPLED_SURFACE = "swing journal correct-entry-date"

# THE THREE COHORT KEYS ARE A COUPLED TRIPLE, NOT THREE COLUMNS (Demand C).
#
# A `candidate_id` pointing at an `aplus` row beside a `trade_origin` of
# `manual_off_pipeline` is an internally CONTRADICTORY cohort assignment, and
# `_handle_multi_field_correction` applies operator-supplied fields
# SEQUENTIALLY with no cross-field coherence check. Worse, the generic path
# takes an operator-supplied VALUE -- so `hypothesis_label` reachable through
# it is precisely the free-typing surface the evidence rule forbids, with an
# audit trail attached to make it look sound. Reserving the three routes every
# cohort write to the one surface that DERIVES instead of accepting.
#
# What this closes and what it does not: it closes every generic tier-1/2/3
# journal write, which is the only other live UPDATE path to these columns
# (established by reading all 21 `UPDATE trades` sites in `swing/`, including
# the two dynamic-SQL builders). It does not close a hand-written SQL edit,
# which nothing can.
#
# Regression risk, checked rather than assumed: no live
# `reconciliation_corrections` row has ever targeted these fields, so the
# reservation cannot break a replay of anything that has happened.
_COHORT_PROVENANCE_COUPLED_SURFACE = "swing journal correct-cohort-provenance"

_ENTRY_INTENT_OWNING_SURFACE = (
    "swing trade assign-intent (unintended_execution) / "
    "swing trade review --entry-intent (other values)")

# (affected_table, field_name) -> the surface that owns the coupled write.
_RESERVED_JOURNAL_FIELDS: dict[tuple[str, str], str] = {
    ("trades", "entry_date"): _ENTRY_DATE_COUPLED_SURFACE,
    ("fills", "fill_datetime"): _ENTRY_DATE_COUPLED_SURFACE,
    ("trades", "hypothesis_label"): _COHORT_PROVENANCE_COUPLED_SURFACE,
    ("trades", "candidate_id"): _COHORT_PROVENANCE_COUPLED_SURFACE,
    ("trades", "trade_origin"): _COHORT_PROVENANCE_COUPLED_SURFACE,
    # THE ROLE COLUMNS TOO (Codex R12). `fill_datetime` alone was not enough:
    # `_handle_multi_field_correction` applies operator-supplied fields
    # SEQUENTIALLY, and `action` / `trade_id` were writable. Flipping an
    # authoritative entry fill to `trim` makes a LATER entry fill authoritative
    # -- the entry date moves without any of the three coupled columns being
    # written at all. And because the datetime reservation is evaluated against
    # CURRENT state, a payload could change `action` FIRST and then write
    # `fill_datetime` after the reservation had stopped applying. Reserving the
    # role columns kills both: on an entry fill the role cannot change through
    # the generic path, so the datetime reservation cannot be stepped around.
    ("fills", "action"): _ENTRY_DATE_COUPLED_SURFACE,
    ("fills", "trade_id"): _ENTRY_DATE_COUPLED_SURFACE,
    # Arc 22-B (F5 seam surface 8; N4 layer 2): entry_intent is reserved
    # UNCONDITIONALLY (every value, as ruled -- E14). `unintended_execution` is
    # coupled to its `entry_intent_attestations` row; the entry-time values
    # have their own review-time writer. Live corrector writes to this column:
    # 0, so no replay breaks.
    ("trades", "entry_intent"): _ENTRY_INTENT_OWNING_SURFACE,
    # D113 (C-5 (A), CHARC 2026-12-12): entry_price is DERIVED -- the entry-
    # fill VWAP (RD's ruling) -- so a free-typed value contradicting that must
    # not stay reachable. Its refusal is NOT the coupled-surface message above
    # (that sentence would be false here); `_reserved_field_refusal` gives it
    # its own class and text. Live corrector writes to this column: 0.
    ("trades", "entry_price"): _ENTRY_PRICE_SYNC_SURFACE,
}

_ENTRY_PRICE_DERIVED_MESSAGE = (
    "trades.entry_price is DERIVED: it follows the trade's entry fills (their "
    "VWAP; RD 2026-12-12) and cannot be written through the generic "
    "correction path. To change it, correct the entry FILL (the sync follows "
    f"automatically), or run '{_ENTRY_PRICE_SYNC_SURFACE} <trade_id>' to "
    "bring it back to the entry-fill VWAP. Nothing was written."
)


class EntryPriceDerivedFieldError(ValueError):
    """D113 (C-5 (A)): a generic correction path tried to write
    ``trades.entry_price``, which is DERIVED from the trade's entry fills.

    A ``ValueError`` -- the ``ImmutableJournalFieldError`` precedent -- so the
    CLI tier-2 / tier-3 handlers' ``except ValueError`` (``UsageError``, exit
    2) and the web resolve route's ``except ValueError`` (the 400 form band)
    reach it as a typed message with NO caller edit (C-5 (ii); D34).
    """


def _reserved_field_refusal(affected_table: str, field_name: str) -> Exception:
    """The refusal for a reserved ``(table, field)``: ``entry_price`` gets its
    own class and truthful text (C-5 (i)); every other member keeps today's
    ``ReservedJournalFieldError`` and today's coupled-surface text, so no other
    member's behaviour changes."""
    if (affected_table, field_name) == ("trades", "entry_price"):
        return EntryPriceDerivedFieldError(_ENTRY_PRICE_DERIVED_MESSAGE)
    return ReservedJournalFieldError(
        f"{affected_table}.{field_name} cannot be written through the "
        f"generic correction path: it is coupled to other rows and must "
        f"move through `{_RESERVED_JOURNAL_FIELDS[(affected_table, field_name)]}`"
        ", which updates all of them in one transaction. Nothing was written."
    )


def _refuse_entry_price_in_payload(
    affected_table: str, field_names: Iterable[str],
) -> None:
    """C-5 (iii): refuse a payload that carries ``trades.entry_price`` ANYWHERE
    in it, before any field is selected or written -- on the single-field
    path (which otherwise picks the FIRST key and silently drops the rest),
    at the tier-3 head, and in the multi-field preflight before its per-field
    reserved walk (which otherwise answers with the FIRST reserved key it
    meets, Codex executing R1-02). Each site calls it after the byte-exact and
    immutable whole-payload gates. Scoped to this member only (L14): the seven
    pre-existing reserved members keep their current position."""
    if affected_table == "trades" and "entry_price" in set(field_names):
        raise _reserved_field_refusal("trades", "entry_price")


def _is_entry_price_sync_row(row: Any) -> bool:
    """THE IDENTITY MARK of a D113 sync row (L-CHARC-R1, R1-02 condition 2):
    ``affected_table = 'trades' AND field_name = 'entry_price'``."""
    return row.affected_table == "trades" and row.field_name == "entry_price"

# ---------------------------------------------------------------------------
# 22-A4 Task 1b -- THE IMMUTABLE SET. A SIBLING of the reserved dict above,
# deliberately NOT a new entry in it.
#
# `_RESERVED_JOURNAL_FIELDS` means something different: its members encode
# COUPLED invariants -- columns that can only be written coherently ALONGSIDE
# other rows -- and its message DIRECTS the operator to the surface that writes
# them together. That message shape is a routing hint, and it is only truthful
# when such a surface exists.
#
# `trades.attempt_id` is WRITE-ONCE IDENTITY THAT NO SURFACE WRITES: migration
# 0038 mints it per attempt and the entry INSERT that creates the row writes it
# in that same transaction; it is never corrected and never re-assigned. So
# refusing it is not a routing hint at all -- it is a statement that the
# operation does not exist. A message copied from the coupled-surface family
# would send an operator looking for a screen that cannot be built.
#
# THE TRIGGER `trg_trades_attempt_id_immutable` REMAINS THE GUARD OF RECORD --
# it covers writers not yet written. This refusal is its LEGIBLE FACE: without
# it the corrector AUTHORIZES the write and the database ABORTs it, and the
# operator receives a raw `sqlite3.IntegrityError` (authorize-then-abort).
# ---------------------------------------------------------------------------
_IMMUTABLE_JOURNAL_FIELDS: frozenset[tuple[str, str]] = frozenset({
    ("trades", "attempt_id"),
})

_IMMUTABLE_JOURNAL_FIELD_MESSAGE = (
    "{table}.{field} is WRITE-ONCE IDENTITY that no surface writes: it is "
    "minted per attempt and set by the entry INSERT that creates the row, in "
    "that same transaction, and it is never corrected and never re-assigned. "
    "There is no coupled surface to route you to and no screen to build -- "
    "correcting this column is not an operation that exists. Nothing was "
    "written."
)


def _refuse_immutable_journal_fields(
    affected_table: str, field_names: Iterable[str],
) -> None:
    """Refuse ANY write to a write-once identity column, before it is composed.

    ONE predicate and ONE message, called from FOUR sites (see each call
    site's comment for why it is there):

      * `_update_journal_field` -- the BACKSTOP. It is the only site in this
        module that WRITES an operator-supplied journal field, so a check here
        catches every write. But it is handed ONE field -- the one a caller
        has already selected -- so it cannot see a payload's OTHER keys. The
        three ORDERING sites below exist because of that.
      * `_preflight_reserved_transitions` -- ORDERING, on the multi-field
        handler: it applies fields SEQUENTIALLY, so a backstop-only check makes
        refusal depend on JSON KEY ORDER.
      * the head of `_apply_tier3_override_inner` -- ORDERING, on the tier-3
        override surface, which the preflight above never reached.
      * `_handle_single_field_correction` -- ORDERING, on the single-field
        path: this call runs over the WHOLE payload BEFORE the
        `next(iter(...))` selection there, because a backstop-only check would
        see only the field that selection already picked, never the payload's
        other keys.

    Takes the WHOLE field set rather than one field so the answer cannot depend
    on iteration order.

    THE COMPARISON IS BYTE-EXACT, AND IT IS STRUCTURALLY SAFE TO BE
    (`A4X-R3-03`, CHARC 2026-09-08). It was briefly a comparison on a RESOLVED
    name, because ``ATTEMPT_ID`` and ``[attempt_id]`` name the same column a
    byte-exact set does not see -- and that resolver then missed
    ``'attempt_id'``, ``(attempt_id)`` and ``/*x*/attempt_id``, each of which
    reaches the column through ``UPDATE ... SET`` on this engine. THE
    ENUMERATION WAS THE DEFECT: SQLite's identifier grammar is not this
    module's to re-implement, and a resolver existing so that an EARLIER check
    could catch what a LATER byte-exact check refuses anyway is machinery
    defending an interface that should not have admitted the input.

    What replaced it is structural rather than another spelling:
    ``_assert_real_column_names`` validates the WHOLE payload BYTE-EXACT
    against ``PRAGMA table_info`` as the FIRST gate on every corrector path,
    before any check that interprets the name and before any write. So by the
    time this predicate runs, every name it is handed is already a canonical
    column of ``affected_table``, and no spelling variant can exist here to be
    missed. **The set refuses nothing that existed before this arc**: its only
    member is ``trades.attempt_id``, a column migration 0038 creates.
    """
    for field_name in field_names:
        if (affected_table, field_name) in _IMMUTABLE_JOURNAL_FIELDS:
            raise ImmutableJournalFieldError(
                _IMMUTABLE_JOURNAL_FIELD_MESSAGE.format(
                    table=affected_table, field=field_name,
                )
            )


def _refuse_entry_fill_split_that_moves_the_date(
    conn: sqlite3.Connection, disc: Any, parsed_partials: list[dict[str, Any]],
) -> None:
    """Refuse a split of an ENTRY fill that would MOVE the entry date.

    The column reservation guards a WRITE and cannot see a row DESTROYED and
    re-created, so this is the same invariant for that shape. It is scoped to
    PRESERVATION, not to the operation: the multi-leg auto-redirect legitimately
    splits a consolidated entry fill into execution-grain partials, and when
    every partial lands on the SAME session as `trades.entry_date` the three
    dates still agree and the operation is coherent. What is refused is exactly
    the incoherent case -- the EARLIEST resulting partial (the one that becomes
    authoritative under `(fill_datetime ASC, fill_id ASC)`) landing on a
    DIFFERENT date from the trade's, which moves the entry date while
    `trades.entry_date` and the archive row stay behind.
    """
    fill_id = getattr(disc, "fill_id", None)
    if fill_id is None or not parsed_partials:
        return
    # THE OWNER COMES FROM THE FILL (Codex R12). Reading `disc.trade_id`
    # independently was wrong twice over: migration 0035 declares `trade_id`
    # and `fill_id` as INDEPENDENT nullable FKs with nothing binding the fill
    # to that trade, so a schema-legal discrepancy carrying an entry `fill_id`
    # and a NULL `trade_id` skipped the guard entirely, and a MISMATCHED
    # non-NULL trade compared the proposed date against an unrelated trade's.
    # The handler itself takes the owner from the fill, so the guard must too.
    row = conn.execute(
        "SELECT action, trade_id FROM fills WHERE fill_id = ?",
        (int(fill_id),),
    ).fetchone()
    if not row or str(row[0]) != "entry":
        return
    owner_trade_id = row[1]
    disc_trade_id = getattr(disc, "trade_id", None)
    if disc_trade_id is not None and int(disc_trade_id) != int(owner_trade_id):
        raise ReservedJournalFieldError(
            f"discrepancy names trade {disc_trade_id} but entry fill "
            f"{fill_id} belongs to trade {owner_trade_id}; refusing to split "
            "an entry fill on a mismatched attribution. Nothing was written."
        )
    trade = conn.execute(
        "SELECT entry_date FROM trades WHERE id = ?", (int(owner_trade_id),),
    ).fetchone()
    if not trade:
        return
    entry_date = str(trade[0])
    # WHOLE-VALUE validation, then compare PARSED dates (Codex R13 Major 3).
    # The split handler INSERTs fills directly rather than going through
    # `update_fill_datetime`, so it bypassed that writer's canonical check
    # entirely -- `2026-07-23garbage` compared equal on `[:10]` and would have
    # been planted as a replacement, with lexically-ordered aggregates
    # recomputed off it and N+1 audit rows recorded. Same validator the write
    # boundary uses; one source, not a second copy.
    from swing.data.repos.fills import assert_canonical_fill_datetime
    partial_dates = []
    for i, partial in enumerate(parsed_partials):
        try:
            canonical = assert_canonical_fill_datetime(partial["fill_datetime"])
        except ValueError as exc:
            raise ReservedJournalFieldError(
                f"split partial #{i + 1} carries fill_datetime "
                f"{partial['fill_datetime']!r}, which is not a canonical ISO "
                f"timestamp ({exc}). Refusing to replace an ENTRY fill with a "
                "malformed one. Nothing was written."
            ) from exc
        # WRITE THE CANONICAL VALUE BACK (Codex R15). The validator strips and
        # returns the canonical form, but the handler INSERTs from
        # `parsed_partials` -- so validating a copy and storing the original
        # let `" 2026-07-23T13:30:05"` pass as date-preserving and then be
        # stored with a date prefix of `" 2026-07-2"`, disagreeing with the
        # other two coupled dates AND sorting before every canonical timestamp
        # (so it could become the authoritative entry fill). Validate the value
        # you are about to persist, not a normalized copy of it.
        partial["fill_datetime"] = canonical
        partial_dates.append(canonical[:10])
    earliest = min(partial_dates)
    if earliest != entry_date:
        raise ReservedJournalFieldError(
            f"splitting ENTRY fill {fill_id} would make {earliest} the "
            f"authoritative entry date while trades.entry_date reads "
            f"{entry_date} and the watchlist_archive row is unchanged. Those "
            "three must always name the same date. A split that PRESERVES the "
            f"date is permitted; to MOVE it use `{_ENTRY_DATE_COUPLED_SURFACE}`, "
            "which moves all three in one transaction. Nothing was written."
        )


def _assert_real_column_name(
    conn: sqlite3.Connection, affected_table: str, field_name: str,
) -> None:
    """Require `field_name` to be a BYTE-EXACT column of `affected_table`.

    SQLITE RESOLVES IDENTIFIERS CASE-INSENSITIVELY (Codex R18), and
    `_update_journal_field` interpolates this name straight into SQL -- so
    `{"ENTRY_DATE": ...}` missed every reservation, which compares
    byte-for-byte against lowercase keys, and still UPDATEd `trades.entry_date`.
    The same bypass existed for `FILL_DATETIME`, `ACTION` and `TRADE_ID`, and
    for bracket-quoted forms like `[entry_date]`.

    The allowlist is DERIVED from `PRAGMA table_info` rather than hand-listed,
    so it cannot rot as columns are added, and the comparison is exact, so no
    casing or quoting variant survives it. This also closes the standing
    contract violation `_update_journal_field`'s own docstring records:
    operator-supplied `--custom-value` keys reached an f-string identifier
    slot. They no longer can.
    """
    columns = {
        row[1] for row in conn.execute(
            f"PRAGMA table_info({affected_table})",  # noqa: S608 -- see below
        ).fetchall()
    }
    # `affected_table` is NOT operator-supplied, by EITHER of its two routes --
    # and both are named here because `A4X-R3-03` made this gate reachable from
    # the tier-3 head, where the second route is the live one:
    #   (a) `_resolve_affected_target`, whose output is one of four module
    #       constants; and
    #   (b) a persisted `reconciliation_corrections.affected_table`, read via
    #       `_select_correction_row` -> `get_correction` on the tier-3 path.
    # Route (b) is bounded by SCHEMA, not by this module: migration
    # `0019_reconciliation_corrections.sql:48` CHECK-constrains the column to
    # the same four literals. Citing only (a) was true of the callers this
    # comment was written for and FALSE of the caller `2eebfbee` added --
    # `A4X-R4-03`, a bounded search reported as a total, which is this arc's
    # most-repeated class.
    if field_name not in columns:
        raise ReservedJournalFieldError(
            f"{field_name!r} is not a column of {affected_table!r}. Correction "
            "field names must match a real column EXACTLY -- SQLite resolves "
            "identifiers case-insensitively, so an alias, a different casing "
            "or a quoted form would reach the UPDATE while missing every "
            "field-name guard. Nothing was written."
        )


def _assert_real_column_names(
    conn: sqlite3.Connection, affected_table: str, field_names: Iterable[str],
) -> None:
    """THE FIRST GATE ON EVERY CORRECTOR PATH -- byte-exact, WHOLE payload.

    CHARC's ruled invariant (2026-09-08, `A4X-R3-03`): the operator-supplied
    field name is validated BYTE-EXACT against ``PRAGMA table_info`` BEFORE any
    check that INTERPRETS the name and BEFORE any write. Every later check --
    the immutable membership, the reserved-column reservation, the validator
    chain, ``_read_journal_value``'s SELECT -- therefore compares a CANONICAL
    column name only, which is why none of them has to model SQLite's
    identifier grammar and why none of them can be defeated by a spelling
    nobody enumerated.

    IT TAKES THE WHOLE PAYLOAD, AND THAT PROPERTY IS NOT SPENDABLE.
    ``_handle_multi_field_correction`` and ``_apply_tier3_override_inner``
    apply fields SEQUENTIALLY, so a gate evaluated inside the per-field walk
    would let an earlier field's UPDATE -- and, on tier 3, steps 4 and 5's
    correction INSERT and chain-pointer UPDATE -- execute before a later
    field's spelling was reached. Measured pre-fix on the module's composition
    surface, where the CALLER owns the rollback and nothing hides it:
    ``{"current_stop": 4.5, "(attempt_id)": ...}`` left one NEW correction row,
    the seeded head's ``superseded_by_correction_id`` ADVANCED, and
    ``trades.current_stop`` at its new value. Deciding over the whole payload
    first is what makes "nothing was written" true regardless of JSON key
    order.
    """
    for field_name in field_names:
        _assert_real_column_name(
            conn, affected_table,
            _cash_column_for_field(field_name)
            if affected_table == _AFFECTED_TABLE_CASH else field_name,
        )


def _preflight_reserved_transitions(
    conn: sqlite3.Connection,
    affected_table: str,
    affected_row_id: int,
    proposed: Mapping[str, Any],
) -> None:
    """Refuse a multi-field payload that touches a reserved column, deciding
    from the ORIGINAL row rather than from state an earlier field may already
    have changed.

    Both directions of the entry role count: a payload that would move a fill
    INTO `action='entry'` is refused for its `fill_datetime` too, because the
    resulting row would be an entry fill carrying a date the coupled trade and
    archive rows never saw.
    """
    # THE BYTE-EXACT GATE RUNS FIRST, over the WHOLE payload (`A4X-R3-03`,
    # CHARC 2026-09-08). It used to sit BELOW the immutable check AND inside
    # the per-field walk; that inversion is what let a spelling variant reach a
    # check that interprets the name. Hoisting it does not spend the
    # whole-payload property Task 1b bought -- BOTH gates now decide over the
    # ENTIRE payload before the walk begins.
    _assert_real_column_names(conn, affected_table, proposed.keys())
    # 22-A4 Task 1b -- ORDERING, over the WHOLE payload, before the per-field
    # walk below. `_handle_multi_field_correction` applies fields SEQUENTIALLY,
    # so a backstop-only check in `_update_journal_field` would let an earlier
    # field's UPDATE execute before `attempt_id` was discovered second -- the
    # JSON-key-order dependence this preflight exists to eliminate.
    _refuse_immutable_journal_fields(affected_table, proposed.keys())
    # D113 C-5 (ii)-(iii), Codex executing R1-02: trades.entry_price over the
    # WHOLE payload, BEFORE the per-field walk below. The walk raises for the
    # FIRST reserved key it meets, so `{entry_intent, entry_price}` answered
    # with entry_intent's bare `ReservedJournalFieldError` (a web 500) while
    # the reversed order got the typed refusal. Same position as the single-
    # field and tier-3 heads: after the byte-exact and immutable gates.
    _refuse_entry_price_in_payload(affected_table, proposed.keys())
    for field_name, new_value in proposed.items():
        if _reservation_applies(
            conn, affected_table, affected_row_id, field_name, new_value,
        ):
            raise _reserved_field_refusal(affected_table, field_name)
    if affected_table != _AFFECTED_TABLE_FILLS:
        return
    # The row would BECOME an entry fill: its datetime is then coupled too, and
    # the per-field check on the ORIGINAL (non-entry) row would have allowed it.
    becomes_entry = str(proposed.get("action", "")) == "entry"
    if becomes_entry and "fill_datetime" in proposed:
        raise ReservedJournalFieldError(
            f"this payload would make fill {affected_row_id} an ENTRY fill AND "
            "set its datetime, which decides an entry date that "
            "trades.entry_date and the watchlist_archive row never saw. Use "
            f"`{_ENTRY_DATE_COUPLED_SURFACE}`. Nothing was written."
        )


def _reservation_applies(
    conn: sqlite3.Connection, affected_table: str, affected_row_id: int,
    field_name: str, new_value: Any = None,
) -> bool:
    """Whether the reserved-column refusal binds for THIS row.

    `fills.fill_datetime` is reserved only on an ENTRY fill: an exit / trim /
    stop fill's datetime is not part of the coupling, and a tier-2 correction
    of one is a legitimate operation this must not remove. Scoped to the row
    rather than the column so the ban is exactly as wide as the invariant.
    """
    if (affected_table, field_name) not in _RESERVED_JOURNAL_FIELDS:
        return False
    if affected_table != _AFFECTED_TABLE_FILLS:
        return True
    # `trade_id` is reserved on EVERY fill (Codex R13 Major 2), not only entry
    # ones: reassigning a fill between trades through the generic path
    # validates ONLY the destination and recomputes ONLY the destination, so
    # the OLD trade keeps stale `current_size` / `last_fill_at` denorms that
    # feed live position and sizing calculations. It is not a classifier
    # correction target and is reachable only through an operator-supplied
    # payload, so removing the affordance costs nothing real.
    if field_name == "trade_id":
        return True
    row = conn.execute(
        "SELECT action FROM fills WHERE fill_id = ?", (affected_row_id,),
    ).fetchone()
    if bool(row) and str(row[0]) == "entry":
        return True
    # ...and the TO-entry direction (Codex R13 Major 1). The reservation reads
    # CURRENT state while `_handle_multi_field_correction` applies fields
    # SEQUENTIALLY, so `{"fill_datetime": ..., "action": "entry"}` on a stop
    # fill saw a non-entry row for BOTH writes -- correctness depending on JSON
    # key order. Refusing a transition INTO the entry role closes the door the
    # ordering walked through.
    return field_name == "action" and str(new_value) == "entry"


class MultiRowCorrectionOverrideError(Exception):
    """Tier-3 override refused: the target head covers MORE THAN ONE row.

    Item-5 (Codex R4 Major 1). The generic tier-3 path writes ONE journal
    column on ONE ``affected_table``. A correction head whose real mutation
    spanned several coupled rows cannot be superseded through it without
    leaving the ledger internally inconsistent, so it is refused by
    ``correction_choice`` -- a durable key owned by the surface that wrote it.
    """


class AlreadySupersededError(Exception):
    """Tier-3 override target already carries ``superseded_by_correction_id``.

    Per spec §5.7 + OQ-15 — operator MUST override the current chain
    head, not a stale predecessor. Raised by
    :func:`_apply_tier3_override_inner` before any mutation.
    """


class InvalidOverrideComboError(ValueError):
    """Phase 12.5 #1 spec §7.3.1.a + §7.4 — developer-bug signal raised
    when the auto-redirect override kwargs to :func:`apply_tier2_resolution`
    (and its inner) are mismatched.

    NOT a data fall-back — pivot loop MUST NOT catch this + must
    propagate (F21 invariant). Subclass of :class:`ValueError` so existing
    generic ``ValueError`` catches still see it, but exception-specificity
    ordering MUST place ``except InvalidOverrideComboError: raise`` BEFORE
    any generic ``ValueError`` catch.
    """


class SourceResolutionRejected(ValueError):  # noqa: N818 — spec §4.3 name (no Error suffix); subclass of ValueError for the CLI wrap
    """Arc 4b §4.3 — a source-direction (missing_journal_row) resolution was
    rejected: the verifying choice (record_journal_row / matched_existing_row)
    could not confirm the operator's claim against the ledger. Subclass of
    ``ValueError`` so the CLI boundary's generic ValueError→ClickException wrap
    still surfaces it cleanly."""


class _SandboxAutoRedirectShortCircuit(Exception):  # noqa: N818 — spec-locked sentinel name; see docstring
    """Phase 12.5 #1 T-1.6 + spec §7.6.1 — sandbox short-circuit sentinel
    raised by :func:`_apply_tier2_resolution_inner` when the auto-redirect
    override triple is present AND ``environment == 'sandbox'``.

    Intentionally NOT a :class:`ValueError` subclass so the pivot loop's
    ``except (ValidatorRejectedError, ValueError)`` fallback at the
    tier-1 / multi-leg auto-redirect branch does NOT absorb it (the
    pivot loop dispatches its own dedicated catch that rolls back the
    SAVEPOINT + increments the sandbox-skipped counter; the §7.5
    fresh-savepoint pending-ambiguity fallback MUST NOT fire on the
    sandbox path because the stamp was rolled back).
    """


# ---------------------------------------------------------------------------
# Return shape
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CorrectionResult:
    """Spec §5.2 service-layer return.

    ``correction_id`` is ``None`` in the sandbox short-circuit path (spec
    §5.9): outer function did not write anything; the discrepancy stays
    ``unresolved``. ``notes`` describes the short-circuit in that case.
    """

    correction_id: int | None
    affected_table: str | None
    affected_row_id: int | None
    field_name: str | None
    applied_value_json: str | None
    correction_action: str | None
    notes: str | None = None
    # 22-F R2-04 (CHARC, option (b)): the writer's own report of whether
    # THIS call wrote.  Set by `_apply_tier2_resolution_inner` inside the
    # service's transaction -- True on the handler write path, False at
    # step 2's terminal-state idempotent return -- and the two callers of
    # `apply_tier2_resolution` bind their close's `durable` from it.  The
    # other constructors leave the default; no caller reads it there.
    wrote: bool = False


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------


# Discrepancy resolution states that indicate "already dispositioned" —
# inner fns short-circuit on these and return the most recent existing
# correction id (idempotent).
_TERMINAL_RESOLUTIONS = frozenset(
    {
        "auto_corrected_from_schwab",
        "operator_resolved_ambiguity",
        "operator_overridden",
        "manual_override",
        "journal_corrected",
        "source_treated_canonical",
        "acknowledged_immaterial",
    }
)


# Affected-table → journal-row PK helper. Keyed by the discrepancy's FK
# columns; the C.C service derives ``affected_table`` + ``affected_row_id``
# from the discrepancy row itself (precedence: fill_id → trade_id →
# cash_movement_id → snapshot via trade_id when ``field_name`` indicates
# snapshot scope). See :func:`_resolve_affected_target`.
_AFFECTED_TABLE_FILLS = "fills"
_AFFECTED_TABLE_TRADES = "trades"
_AFFECTED_TABLE_CASH = "cash_movements"
_AFFECTED_TABLE_SNAPSHOTS = "account_equity_snapshots"


# Phase 12.5 #1 spec §7.3.1.a R5 M1 LOCK: the ONLY ``choice_code`` valid
# with the auto-redirect override triple. Multi-leg auto-redirect synthesizes
# a ``split_into_partials`` recipe; any other choice with the auto triple
# is a developer bug (caught by :func:`_validate_override_combo`).
_AUTO_REDIRECT_SANCTIONED_CHOICE_CODE: str = "split_into_partials"


# Phase 12.5 #1 spec §7.3.1.a — the single literal ``resolved_by`` value
# used by the auto-redirect path. Per F7 invariant, ``resolved_by`` remains
# free TEXT (no closed enum) — operator-set values pass through unchecked;
# only this exact literal triggers the hybrid-row invariant checks.
_AUTO_REDIRECT_RESOLVED_BY: str = "auto_tier1_multi_leg"


def _utc_now_iso_ms() -> str:
    """ISO-8601 with millisecond precision (naive UTC), matching audit cols."""
    return datetime.now(UTC).replace(tzinfo=None).isoformat(
        timespec="milliseconds"
    )


# ---------------------------------------------------------------------------
# Outer (own-tx) functions
# ---------------------------------------------------------------------------


def apply_tier1_correction(
    conn: sqlite3.Connection,
    *,
    discrepancy_id: int,
    classification: ClassificationResult | None,
    schwab_api_call_id: int | None = None,
    risk_policy_id: int | None = None,
    correction_reason: str | None = None,
    environment: str | None = None,
) -> CorrectionResult:
    """Spec §5.4 — apply a tier-1 classification result.

    Owns ``BEGIN IMMEDIATE`` / ``COMMIT`` / ``ROLLBACK``. Rejects
    caller-held tx. Inner logic is in
    :func:`_apply_tier1_correction_inner`; the outer wrapper only owns
    the transaction lifecycle.

    Sandbox short-circuit (spec §5.9): when ``environment == 'sandbox'``,
    the INNER returns a no-op CorrectionResult (no domain writes;
    discrepancy stays unresolved) and emits a WARNING log. Codex R1
    Major #1 LOCK: the OUTER does NOT short-circuit — it ALWAYS opens
    BEGIN IMMEDIATE and commits/rolls back uniformly so transactional
    discipline applies regardless of environment. The inner's
    short-circuit fires inside the transaction envelope; the outer
    then commits the empty transaction and returns.
    """
    if conn.in_transaction:
        raise CallerHeldTransactionError(
            "apply_tier1_correction must be called with no open transaction; "
            "compose via _apply_tier1_correction_inner inside an existing tx"
        )

    try:
        conn.execute("BEGIN IMMEDIATE")
        result = _apply_tier1_correction_inner(
            conn,
            discrepancy_id=discrepancy_id,
            classification=classification,
            schwab_api_call_id=schwab_api_call_id,
            risk_policy_id=risk_policy_id,
            correction_reason=correction_reason,
            environment=environment,
        )
        conn.commit()
        return result
    except BaseException as exc:  # noqa: BLE001 -- 22-F S-D39 (F2)
        _rollback_or_raise_discard(conn, exc, "apply_tier1_correction")
        raise


def _validate_override_combo(
    *,
    choice_code: str,
    applied_by_override: str | None,
    correction_action_override: str | None,
    resolved_by_override: str | None,
) -> None:
    """Phase 12.5 #1 spec §7.3.1.a — validate the auto-redirect override
    triple satisfies the hybrid-row invariant.

    Three invariants enforced:

    1. ``applied_by_override == 'auto'`` OR
       ``correction_action_override == 'auto_applied'`` requires
       ``resolved_by_override == 'auto_tier1_multi_leg'``.
    2. ``resolved_by_override == 'auto_tier1_multi_leg'`` requires
       ``applied_by_override == 'auto'`` AND
       ``correction_action_override == 'auto_applied'``.
    3. ``resolved_by_override == 'auto_tier1_multi_leg'`` requires
       ``choice_code == _AUTO_REDIRECT_SANCTIONED_CHOICE_CODE`` (i.e.,
       ``'split_into_partials'``) per spec §7.3.1.a R5 M1 LOCK.

    Returns ``None`` on all-None (legacy default) — F3 invariant.
    Raises :class:`InvalidOverrideComboError` (subclass of ``ValueError``)
    on any violation. Error messages cite all 4 input values for forensic
    clarity.
    """
    # Fast path: legacy default (all overrides None) — F3 LOCK.
    if (
        applied_by_override is None
        and correction_action_override is None
        and resolved_by_override is None
    ):
        return

    auto_applied_by = applied_by_override == "auto"
    auto_correction_action = correction_action_override == "auto_applied"
    auto_resolved_by = resolved_by_override == _AUTO_REDIRECT_RESOLVED_BY

    # Invariant 1: any "auto applied" signal requires the full auto-redirect
    # resolved_by literal.
    if (auto_applied_by or auto_correction_action) and not auto_resolved_by:
        raise InvalidOverrideComboError(
            f"auto-applied override requires resolved_by_override="
            f"{_AUTO_REDIRECT_RESOLVED_BY!r}; got "
            f"choice_code={choice_code!r}, "
            f"applied_by_override={applied_by_override!r}, "
            f"correction_action_override={correction_action_override!r}, "
            f"resolved_by_override={resolved_by_override!r}"
        )

    # Invariant 2: auto_tier1_multi_leg resolved_by requires the full
    # auto applied_by + correction_action pair.
    if auto_resolved_by and not (auto_applied_by and auto_correction_action):
        raise InvalidOverrideComboError(
            f"resolved_by_override={_AUTO_REDIRECT_RESOLVED_BY!r} requires "
            f"applied_by_override='auto' AND "
            f"correction_action_override='auto_applied'; got "
            f"choice_code={choice_code!r}, "
            f"applied_by_override={applied_by_override!r}, "
            f"correction_action_override={correction_action_override!r}, "
            f"resolved_by_override={resolved_by_override!r}"
        )

    # Invariant 3: auto-redirect triple ONLY valid under split_into_partials.
    if auto_resolved_by and choice_code != _AUTO_REDIRECT_SANCTIONED_CHOICE_CODE:
        raise InvalidOverrideComboError(
            f"auto-redirect triple is only valid under choice_code="
            f"{_AUTO_REDIRECT_SANCTIONED_CHOICE_CODE!r}; got "
            f"choice_code={choice_code!r}, "
            f"applied_by_override={applied_by_override!r}, "
            f"correction_action_override={correction_action_override!r}, "
            f"resolved_by_override={resolved_by_override!r}"
        )


def apply_tier2_resolution(
    conn: sqlite3.Connection,
    *,
    discrepancy_id: int,
    choice_code: str,
    operator_custom_payload: Any = None,
    operator_reason: str,
    risk_policy_id: int | None = None,
    schwab_api_call_id: int | None = None,
    applied_by_override: str | None = None,
    correction_action_override: str | None = None,
    resolved_by_override: str | None = None,
    environment: str = "production",
) -> CorrectionResult:
    """Spec §5.6 — operator-resolved tier-2 ambiguity.

    Owns ``BEGIN IMMEDIATE`` / ``COMMIT`` / ``ROLLBACK``. Rejects
    caller-held tx.

    Phase 12.5 #1 T-1.4 — the three ``*_override`` kwargs (all default
    ``None``) parameterize the audit-row + parent-discrepancy
    ``applied_by`` / ``correction_action`` / ``resolved_by`` columns for
    the multi-leg auto-redirect dispatch path. Pre-existing call sites
    that omit the overrides preserve byte-for-byte legacy shape per F3
    invariant. The hybrid-row invariant is validated up-front in
    :func:`_validate_override_combo` (called from
    :func:`_apply_tier2_resolution_inner` step 0).

    Phase 12.5 #1 T-1.6 — the ``environment`` kwarg (default
    ``'production'``) threads through to the inner. When the auto-redirect
    triple is present (``applied_by_override == 'auto'``) AND
    ``environment == 'sandbox'``, the inner short-circuits with
    :class:`_SandboxAutoRedirectShortCircuit` per spec §7.6.1 LOCK.
    Manual operator paths under sandbox proceed normally — operators may
    test the manual choice menu in sandbox.
    """
    if conn.in_transaction:
        raise CallerHeldTransactionError(
            "apply_tier2_resolution must be called with no open transaction; "
            "compose via _apply_tier2_resolution_inner inside an existing tx"
        )

    try:
        conn.execute("BEGIN IMMEDIATE")
        result = _apply_tier2_resolution_inner(
            conn,
            discrepancy_id=discrepancy_id,
            choice_code=choice_code,
            operator_custom_payload=operator_custom_payload,
            operator_reason=operator_reason,
            risk_policy_id=risk_policy_id,
            schwab_api_call_id=schwab_api_call_id,
            applied_by_override=applied_by_override,
            correction_action_override=correction_action_override,
            resolved_by_override=resolved_by_override,
            environment=environment,
        )
        conn.commit()
        return result
    except BaseException as exc:  # noqa: BLE001 -- 22-F S-D39 (F2)
        _rollback_or_raise_discard(conn, exc, "apply_tier2_resolution")
        raise


def _admitted_kinds_for_source_flag(*, net_amount: float, flag_reason: str) -> set[str]:
    """Arc 4b §4.3(b) — the journal kinds a record_journal_row resolution may
    link, given the flagged transaction's sign + flag_reason."""
    if flag_reason == "unrecognized_income_description" and net_amount > 0:
        return {"interest", "dividend"}
    if flag_reason == "negative_income_amount" or net_amount < 0:
        return {"fee", "withdraw"}
    if net_amount > 0:
        return {"deposit", "interest", "dividend"}
    return {"withdraw", "fee"}


_KIND_TO_CLI_FLAG = {
    "deposit": "--deposit", "withdraw": "--withdraw", "interest": "--interest",
    "dividend": "--dividend", "fee": "--fee",
}


def apply_source_direction_resolution(
    conn: sqlite3.Connection,
    *,
    discrepancy_id: int,
    choice_code: str,
    operator_reason: str,
    operator_custom_payload: Any = None,
) -> None:
    """Arc 4b §4.3 — resolve a source-direction (missing_journal_row) pending.

    A no-FK-safe terminal resolver: it NEVER calls ``_resolve_affected_target``
    (which raises on all-NULL FK). Owns BEGIN IMMEDIATE / COMMIT / ROLLBACK;
    rejects caller-held tx. Three choices (spec §4.3):

      - acknowledge_not_journal_event -> acknowledged_immaterial (ambiguity_kind
        nulled to satisfy the resolution<->ambiguity_kind CHECK).
      - record_journal_row -> VERIFYING: requires find_by_ref(transactionId) to
        return a row whose kind is direction-compatible, amount within $0.01, and
        date within ±4d of the envelope; else SourceResolutionRejected.
      - matched_existing_row -> requires {"cash_movement_id": N} where N is in
        the envelope's candidate list AND the row still exists with matching
        kind/amount; else SourceResolutionRejected.
    """
    from datetime import date as _date

    from swing.data.datetime_helpers import now_ms
    from swing.data.repos.cash import find_by_ref
    from swing.data.repos.reconciliation import get_discrepancy

    if conn.in_transaction:
        raise CallerHeldTransactionError(
            "apply_source_direction_resolution owns its own transaction; "
            "caller MUST NOT hold an open transaction."
        )

    try:
        conn.execute("BEGIN IMMEDIATE")
        disc = get_discrepancy(conn, discrepancy_id=discrepancy_id)
        if disc is None:
            raise SourceResolutionRejected(
                f"discrepancy {discrepancy_id} not found")
        if disc.field_name != "missing_journal_row":
            raise SourceResolutionRejected(
                f"discrepancy {discrepancy_id} is not a source-direction "
                f"(missing_journal_row) row")
        # Pending-state precondition (Codex R2 MAJOR; the SELECT-first terminal-
        # state discipline): the service is self-protecting — a terminal source
        # row (already operator_resolved_ambiguity / acknowledged_immaterial)
        # must NOT be re-resolved, which would rewrite the terminal audit state
        # without a correction row. The web/CLI surfaces also gate on this, but
        # the service enforces it independently.
        if disc.resolution != "pending_ambiguity_resolution":
            raise SourceResolutionRejected(
                f"discrepancy {discrepancy_id} is not pending "
                f"(resolution={disc.resolution!r}); cannot re-resolve a "
                f"terminal source-direction row")
        envelope = json.loads(disc.expected_value_json or "{}")
        tx_id = str(envelope.get("transactionId"))
        net_amount = float(envelope.get("net_amount", 0.0))
        iso_date = envelope.get("date")
        flag_reason = envelope.get("flag_reason", "")
        now = now_ms()

        def _terminal(resolution: str, reason: str, *, null_kind: bool) -> None:
            if null_kind:
                conn.execute(
                    "UPDATE reconciliation_discrepancies SET resolution=?, "
                    "ambiguity_kind=NULL, resolution_reason=?, resolved_at=?, "
                    "resolved_by='operator' WHERE discrepancy_id=?",
                    (resolution, reason, now, discrepancy_id))
            else:
                conn.execute(
                    "UPDATE reconciliation_discrepancies SET resolution=?, "
                    "resolution_reason=?, resolved_at=?, resolved_by='operator' "
                    "WHERE discrepancy_id=?",
                    (resolution, reason, now, discrepancy_id))

        if choice_code == "acknowledge_not_journal_event":
            _terminal("acknowledged_immaterial", operator_reason, null_kind=True)

        elif choice_code == "record_journal_row":
            row = find_by_ref(conn, ref=tx_id)
            admitted = _admitted_kinds_for_source_flag(
                net_amount=net_amount, flag_reason=flag_reason)
            if row is None:
                kind_hint = sorted(admitted)[0]
                flag = _KIND_TO_CLI_FLAG.get(kind_hint, "--deposit")
                raise SourceResolutionRejected(
                    "no journal row carries this transactionId yet; record it "
                    f"first: swing journal cash {flag} {abs(net_amount):.2f} "
                    f"--date {iso_date} --ref {tx_id}")
            if row.kind not in admitted:
                raise SourceResolutionRejected(
                    f"journal row kind {row.kind!r} is not direction-compatible "
                    f"with the transaction (admitted: {sorted(admitted)})")
            if abs(abs(float(row.amount)) - abs(net_amount)) > 0.01:
                raise SourceResolutionRejected(
                    f"journal row amount {row.amount} does not match the "
                    f"transaction net_amount {net_amount}")
            if iso_date and abs(
                (_date.fromisoformat(row.date) - _date.fromisoformat(iso_date)).days
            ) > 4:
                raise SourceResolutionRejected(
                    f"journal row date {row.date} is outside ±4d of {iso_date}")
            _terminal(
                "operator_resolved_ambiguity",
                f"verified journal row id={row.id} ref={tx_id}: {operator_reason}",
                null_kind=False)

        elif choice_code == "matched_existing_row":
            payload = operator_custom_payload or {}
            cm_id = payload.get("cash_movement_id")
            candidates = envelope.get("candidate_cash_movement_ids") or []
            if cm_id is None or int(cm_id) not in [int(c) for c in candidates]:
                raise SourceResolutionRejected(
                    f"cash_movement_id {cm_id} is not in the envelope's "
                    f"candidate list {sorted(candidates)}")
            r = conn.execute(
                "SELECT id, kind, amount FROM cash_movements WHERE id=?",
                (int(cm_id),)).fetchone()
            if r is None:
                raise SourceResolutionRejected(
                    f"candidate cash_movement {cm_id} no longer exists")
            # Re-validate the candidate row's EXACT classified KIND at resolve
            # time (spec §4.3(c) "matching kind/amount"; Codex R1+R3 MAJOR).
            # matched_existing_row resolves ONLY fallback_multi_match rows, whose
            # candidates were ingested via `WHERE ref IS NULL AND kind = <disp>`
            # — and the fallback never handles income/fee, so the determinate
            # kind is deposit (net>0) or withdraw (net<0). Requiring the EXACT
            # kind (not just sign-compatibility) stops a stale same-amount
            # interest/dividend row from suppressing an ACH deposit. The
            # envelope's persisted expected_kind is preferred when present.
            expected_kind = envelope.get("expected_kind") or (
                "deposit" if net_amount > 0 else "withdraw")
            if r[1] != expected_kind:
                raise SourceResolutionRejected(
                    f"candidate cash_movement {cm_id} kind {r[1]!r} does not "
                    f"match the transaction's classified kind {expected_kind!r}")
            if abs(abs(float(r[2])) - abs(net_amount)) > 0.01:
                raise SourceResolutionRejected(
                    f"candidate cash_movement {cm_id} amount {r[2]} does not "
                    f"match the transaction net_amount {net_amount}")
            _terminal(
                "operator_resolved_ambiguity",
                f"matched_existing_cash_movement_id={cm_id}: {operator_reason}",
                null_kind=False)
        else:
            raise SourceResolutionRejected(
                f"unknown source-direction choice {choice_code!r}")

        conn.commit()
    except BaseException as exc:  # noqa: BLE001 -- 22-F S-D39 (F2)
        _rollback_or_raise_discard(conn, exc, "apply_source_direction_resolution")
        raise


def apply_tier3_override(
    conn: sqlite3.Connection,
    *,
    correction_id: int,
    operator_truth_value: Mapping[str, Any],
    operator_reason: str,
    risk_policy_id: int | None = None,
) -> CorrectionResult:
    """Spec §5.7 — operator override of a prior correction.

    Owns ``BEGIN IMMEDIATE`` / ``COMMIT`` / ``ROLLBACK``. Rejects
    caller-held tx.
    """
    if conn.in_transaction:
        raise CallerHeldTransactionError(
            "apply_tier3_override must be called with no open transaction; "
            "compose via _apply_tier3_override_inner inside an existing tx"
        )

    try:
        conn.execute("BEGIN IMMEDIATE")
        result = _apply_tier3_override_inner(
            conn,
            correction_id=correction_id,
            operator_truth_value=operator_truth_value,
            operator_reason=operator_reason,
            risk_policy_id=risk_policy_id,
        )
        conn.commit()
        return result
    except BaseException as exc:  # noqa: BLE001 -- 22-F S-D39 (F2)
        _rollback_or_raise_discard(conn, exc, "apply_tier3_override")
        raise


def stamp_pending_ambiguity(
    conn: sqlite3.Connection,
    *,
    discrepancy_id: int,
    ambiguity_kind: str,
    resolution_reason: str,
    allow_pending_update: bool = False,
) -> None:
    """Spec §5.6 prelude — flip discrepancy to ``pending_ambiguity_resolution``.

    Owns ``BEGIN IMMEDIATE`` / ``COMMIT`` / ``ROLLBACK``. Rejects
    caller-held tx. No journal mutation; no audit row write.
    """
    if conn.in_transaction:
        raise CallerHeldTransactionError(
            "stamp_pending_ambiguity must be called with no open transaction; "
            "compose via _stamp_pending_ambiguity_inner inside an existing tx"
        )

    try:
        conn.execute("BEGIN IMMEDIATE")
        _stamp_pending_ambiguity_inner(
            conn,
            discrepancy_id=discrepancy_id,
            ambiguity_kind=ambiguity_kind,
            resolution_reason=resolution_reason,
            allow_pending_update=allow_pending_update,
        )
        conn.commit()
    except BaseException as exc:  # noqa: BLE001 -- 22-F S-D39 (F2)
        _rollback_or_raise_discard(conn, exc, "stamp_pending_ambiguity")
        raise


# ---------------------------------------------------------------------------
# 20-A Task A-4 — the re-correction alarm (the #34 killer + operator-override
# clobber guard). Keyed on the fill's EFFECTIVE correction chain head, not on
# a single discrepancy's resolution.
# ---------------------------------------------------------------------------

# Display precision for the effective-value contradiction compare.
_RECORRECTION_PRICE_TOLERANCE: float = 0.005


def _effective_fill_correction_head(
    conn: sqlite3.Connection, affected_row_id: int, field_name: str,
) -> ReconciliationCorrection | None:
    """Return the currently-EFFECTIVE correction chain head for a fill that
    carries an effective value for ``field_name`` (the row with
    ``superseded_by_correction_id IS NULL`` whose ``applied_value_json`` /
    ``operator_truth_value_json`` contains ``field_name``). When multiple such
    heads exist (the live AMN #33/#34 double-head anomaly), the LATEST-applied
    wins. ``None`` when no unsuperseded correction touches ``field_name``.

    Codex R1 MAJOR — the lookup MUST be field-scoped: a later unsuperseded head
    touching a DIFFERENT field (e.g. quantity) would otherwise mask an earlier
    effective price head, letting a fresh tier-1 clobber a protected price.
    """
    corrections = list_corrections_by_affected_row(
        conn, _AFFECTED_TABLE_FILLS, affected_row_id,
    )
    heads = [
        c for c in corrections
        if c.superseded_by_correction_id is None
        and _effective_head_value(c, field_name) is not None
    ]
    if not heads:
        return None
    return max(
        heads, key=lambda c: (c.applied_at or "", c.correction_id or 0),
    )


def _effective_head_value(
    head: ReconciliationCorrection, field_name: str,
) -> float | None:
    """Extract the effective canonical numeric value for ``field_name`` from a
    chain head (``applied_value_json`` preferred, then
    ``operator_truth_value_json``). ``None`` when absent/unparseable."""
    for blob in (head.applied_value_json, head.operator_truth_value_json):
        if not blob:
            continue
        try:
            data = json.loads(blob)
        except (TypeError, ValueError):
            continue
        if isinstance(data, dict) and field_name in data:
            try:
                return float(data[field_name])
            except (TypeError, ValueError):
                return None
    return None


def _check_recorrection_contradiction(
    conn: sqlite3.Connection,
    *,
    affected_table: str,
    affected_row_id: int,
    field_name: str,
    target_value: Any,
    discrepancy_id: int,
) -> None:
    """20-A A-4 — raise :class:`ReCorrectionContradictionError` when a tier-1
    fill correction would CHANGE the fill's already-effective canonical value
    to a DIFFERENT one. No-op for non-fills tables, a first correction, or an
    identical (idempotent) re-apply within display precision.
    """
    if affected_table != _AFFECTED_TABLE_FILLS:
        return
    head = _effective_fill_correction_head(conn, affected_row_id, field_name)
    if head is None:
        return
    prior = _effective_head_value(head, field_name)
    if prior is None:
        return
    try:
        new_val = float(target_value)
    except (TypeError, ValueError):
        return
    if abs(prior - new_val) <= _RECORRECTION_PRICE_TOLERANCE:
        return  # identical canonical value -> not a contradiction
    raise ReCorrectionContradictionError(
        f"canonical value changed - contradiction: fill {affected_row_id} "
        f"effective value {prior} (correction {head.correction_id}, "
        f"{head.correction_action}), new tier-1 proposal {new_val} differs "
        f"(discrepancy {discrepancy_id})"
    )


# ---------------------------------------------------------------------------
# Inner (caller-tx) skeletons — bodies populated in T-C.2 / T-C.3 / T-C.4 / T-C.3.1.
# ---------------------------------------------------------------------------


# The key a multi-row correction writes into its own value envelopes so a
# LATER mutation can recognise the fill it bound. `reconciliation_corrections`
# records `affected_table='trades'` + `affected_row_id=<trade_id>` for such a
# correction, which does not name the fill -- and the fill is where the
# coupling physically lives.
MULTI_ROW_BOUND_FILL_KEY = "bound_fill_id"


def _multi_row_bound_fill_ids(conn: sqlite3.Connection) -> dict[int, int]:
    """``{fill_id: correction_id}`` for every UNSUPERSEDED multi-row head.

    Read out of `applied_value_json`, which the writing surface owns.
    """
    out: dict[int, int] = {}
    rows = conn.execute(
        "SELECT correction_id, correction_choice, applied_value_json FROM "
        "reconciliation_corrections WHERE superseded_by_correction_id IS NULL",
    ).fetchall()
    for correction_id, choice, applied in rows:
        if choice not in _MULTI_ROW_CORRECTION_CHOICES:
            continue
        try:
            payload = json.loads(applied or "")
        except (TypeError, ValueError):
            continue
        bound = (
            payload.get(MULTI_ROW_BOUND_FILL_KEY)
            if isinstance(payload, Mapping) else None
        )
        if isinstance(bound, int) and not isinstance(bound, bool):
            out[bound] = int(correction_id)
    return out


def _assert_no_unsuperseded_multi_row_correction(
    conn: sqlite3.Connection,
    discrepancy_id: int,
    *,
    affected_table: str | None = None,
    affected_row_id: int | None = None,
) -> None:
    """Refuse a mutating dispatch against a discrepancy that already carries an
    unsuperseded MULTI-ROW correction head (Codex R5 Major 2).

    The tier-3 refusal alone was two-thirds of a guard. ``correct_entry_date``
    deliberately leaves its discrepancy in ``pending_ambiguity_resolution`` (the
    operator resolves it as a separate, witnessed step), and TIER 2 checks only
    that pending state. ``_resolve_affected_target`` picks ``fills`` whenever
    ``fill_id`` is present, the multi-field handler updates that fill ALONE, and
    the fill validator neither validates nor forbids ``fill_datetime`` -- so the
    supported CLI could move ``fills.fill_datetime`` without moving
    ``trades.entry_date`` or the archive row, then resolve the discrepancy and
    append a SECOND unsuperseded correction row. Both the ledger coupling and
    the correction-chain history would be false.

    Centralized here so tier-1, tier-2 and tier-3 -- and therefore the CLI, the
    reconciliation pivot and the backfill, which reach the journal only through
    them -- share ONE predicate. The non-mutating follow-up (``discrepancy
    resolve --resolution journal_corrected``) is untouched: it is the intended
    next step and writes no journal column.
    """
    # (b) THE SAME FILL, through ANY discrepancy (Codex R8 Major 2). Scoping
    # the barrier to one discrepancy id left a cross-run hole: a LATER
    # reconciliation run emits a NEW discrepancy for the same fill, that id
    # carries no multi-row correction, and its mutating tier-2 path sails
    # through -- `split_into_partials` DELETES the corrected fill and replaces
    # it with differently-dated partials, while `trades.entry_date` and the
    # archive row stay on the corrected date and the surviving correction row
    # keeps asserting a value for a fill that no longer exists. The coupling
    # lives on the FILL, so the barrier has to as well. Scoped to that fill and
    # no wider: a price-only correction on a DIFFERENT fill, or on another
    # trade, is untouched.
    if affected_table == _AFFECTED_TABLE_FILLS and affected_row_id is not None:
        bound = _multi_row_bound_fill_ids(conn)
        if int(affected_row_id) in bound:
            raise MultiRowCorrectionOverrideError(
                f"fill {affected_row_id} is bound by the unsuperseded "
                f"MULTI-ROW correction {bound[int(affected_row_id)]}, whose "
                "coupling to trades.entry_date and the watchlist_archive row "
                "lives on THIS fill. A mutation here -- including a "
                "split-into-partials that DELETES it -- would break that "
                "coupling silently. Re-run the dedicated correction surface "
                "against a current finding."
            )

    rows = conn.execute(
        "SELECT correction_id, correction_choice FROM "
        "reconciliation_corrections WHERE discrepancy_id = ? "
        "AND superseded_by_correction_id IS NULL",
        (discrepancy_id,),
    ).fetchall()
    for correction_id, choice in rows:
        if choice in _MULTI_ROW_CORRECTION_CHOICES:
            raise MultiRowCorrectionOverrideError(
                f"discrepancy_id={discrepancy_id} already carries the "
                f"unsuperseded MULTI-ROW correction {correction_id} "
                f"(correction_choice={choice!r}), which mutated more rows than "
                "this path can write. A partial re-mutation here would leave "
                "the coupled rows disagreeing. Resolve the finding, or re-run "
                "the dedicated correction surface against a current one."
            )


def _apply_tier1_correction_inner(
    conn: sqlite3.Connection,
    *,
    discrepancy_id: int,
    classification: ClassificationResult | None,
    schwab_api_call_id: int | None = None,
    risk_policy_id: int | None = None,
    correction_reason: str | None = None,
    environment: str | None = None,
) -> CorrectionResult:
    """T-C.2 — spec §5.4 11-step atomic flow. Caller owns tx.

    Step 1: SELECT discrepancy. Unknown → raise ValueError. Terminal
            resolution → idempotent return.
    Step 2: Resolve affected_table + affected_row_id from discrepancy.
    Step 3: Re-run validator chain on classification.correction_target.
            Reject → ValidatorRejectedError.
    Step 4: Read pre-correction journal value.
    Step 5: UPDATE journal table.
    Step 6: _recompute_aggregates when affected_table == 'fills'.
    Step 7: INSERT reconciliation_corrections audit row + lifecycle
            invariants.
    Step 8: Back-link schwab_api_calls.linked_correction_id when supplied.
    Step 9: UPDATE review_log.superseded_by_correction_id for affected
            cadence rows (closed-trade case only).
    Step 10: UPDATE discrepancy resolution to 'auto_corrected_from_schwab'.
    Step 11: UPDATE fills.reconciliation_status + INSERT trade_events.

    Sandbox short-circuit (plan §D.5 step 3 LOCK + spec §5.9): when
    ``environment == 'sandbox'``, skip steps 3-11 (no journal mutation,
    no correction INSERT, no discrepancy resolution update, no
    review_log supersede, no trade_events emit) and return a no-op
    ``CorrectionResult(correction_id=None, notes="sandbox: ...")``.
    Callers (the pivot dispatcher) MUST treat ``correction_id is None``
    as the no-op signal (do NOT increment ``tier1_applied_count``).
    """
    # Sandbox short-circuit (plan §D.5 step 3 + spec §5.9) FIRST — before
    # any validation of classification fields. Mirrors the outer wrapper's
    # pre-validation short-circuit so callers that pass the kwarg through
    # (the pivot dispatcher) get the same no-op contract without the
    # outer's tx-management. The pre-validation order matters: under
    # sandbox the outer never inspected classification, so a None-
    # classification call would have returned the no-op too.
    if environment == "sandbox":
        logger.warning(
            "_apply_tier1_correction_inner short-circuited under sandbox "
            "environment for discrepancy_id=%d; no domain writes",
            discrepancy_id,
        )
        return CorrectionResult(
            correction_id=None,
            affected_table=None,
            affected_row_id=None,
            field_name=None,
            applied_value_json=None,
            correction_action=None,
            notes="sandbox: domain write short-circuited",
        )

    # Codex R1 Major #2 — SELECT-first idempotency. A terminal
    # discrepancy returns its existing correction_id WITHOUT requiring a
    # valid classification payload (stale-caller-safe). The SELECT +
    # terminal-state check happens BEFORE any classification validation
    # so callers replaying a completed apply can pass `None` / stale /
    # malformed classification without getting a spurious ValueError.
    #
    # Step 1: SELECT discrepancy.
    disc = _select_discrepancy(conn, discrepancy_id)

    # Idempotency: terminal resolution → return existing (BEFORE
    # classification-payload validation per Codex R1 M#2 LOCK).
    if disc.resolution in _TERMINAL_RESOLUTIONS:
        # 20-A A-4 (terminal-path belt) — before returning idempotently, if
        # this tier-1 would change the fill's effective canonical value to a
        # DIFFERENT one, raise the contradiction instead of a silent no-op
        # (e.g. a re-apply against a B1 operator_overridden discrepancy). Only
        # when the classification is usable (tier-1 + a correction_target);
        # a stale/None replay stays idempotent.
        if (
            classification is not None
            and classification.tier == 1
            and classification.correction_target
        ):
            term_table, term_row_id = _resolve_affected_target(disc)
            if term_table == _AFFECTED_TABLE_FILLS and term_row_id is not None:
                term_field = next(iter(classification.correction_target.keys()))
                _check_recorrection_contradiction(
                    conn,
                    affected_table=term_table,
                    affected_row_id=term_row_id,
                    field_name=term_field,
                    target_value=classification.correction_target[term_field],
                    discrepancy_id=discrepancy_id,
                )
        return _idempotent_result_for(conn, discrepancy_id)

    # Item-5 (Codex R6 Major 1) -- the multi-row guard belongs HERE, AFTER the
    # sandbox short-circuit and AFTER the terminal-state idempotent return. It
    # was placed above both, so replaying a tier-1 against an already-resolved
    # entry-date discrepancy raised instead of returning the existing
    # correction id -- a guard that broke the documented stale-caller-safe
    # idempotency contract it had no business touching. A guard on MUTATION
    # must not fire on a path that mutates nothing.
    _t1_table, _t1_row = _resolve_affected_target(disc)
    _assert_no_unsuperseded_multi_row_correction(
        conn, discrepancy_id,
        affected_table=_t1_table, affected_row_id=_t1_row,
    )

    # Classification-payload validation (post-SELECT, post-idempotency).
    if classification is None:
        raise ValueError(
            "classification is required for tier-1 correction; got None"
        )
    if classification.tier != 1:
        raise ValueError(
            f"_apply_tier1_correction_inner: classification.tier must be 1; "
            f"got {classification.tier}"
        )
    if classification.correction_target is None:
        raise ValueError(
            "tier-1 classification.correction_target must not be None"
        )

    # Step 2: resolve affected target.
    affected_table, affected_row_id = _resolve_affected_target(disc)
    field_name = next(iter(classification.correction_target.keys()))

    # 20-A A-4 (primary) — the re-correction alarm, AFTER the sandbox
    # short-circuit + BEFORE any journal UPDATE. Blocks the fresh-discrepancy
    # #34 re-fire AND any tier-1 that would clobber an operator override
    # (keyed on the fill's EFFECTIVE chain head, so it persists across
    # discrepancies).
    _check_recorrection_contradiction(
        conn,
        affected_table=affected_table,
        affected_row_id=affected_row_id,
        field_name=field_name,
        target_value=classification.correction_target[field_name],
        discrepancy_id=discrepancy_id,
    )

    # Step 3: validator chain re-run.
    chain = functools.partial(
        default_validator_chain(conn),
        affected_table=affected_table,
        affected_row_id=affected_row_id,
    )
    passes, rejection_reason = chain(classification.correction_target)
    if not passes:
        raise ValidatorRejectedError(
            f"validator rejected tier-1 correction for discrepancy_id="
            f"{discrepancy_id} affected_table={affected_table} "
            f"affected_row_id={affected_row_id}: {rejection_reason}"
        )

    # Step 4: read pre-correction value.
    pre_value = _read_journal_value(
        conn, affected_table, affected_row_id, field_name,
    )

    # Step 5: UPDATE journal table.
    target_value = classification.correction_target[field_name]
    _update_journal_field(
        conn, affected_table, affected_row_id, field_name, target_value,
    )

    # Step 6: recompute aggregates for fills.
    if affected_table == _AFFECTED_TABLE_FILLS:
        trade_id = _get_fill_trade_id(conn, affected_row_id)
        _recompute_aggregates(conn, trade_id)

    # Step 7: INSERT correction audit row.
    effective_policy_id = risk_policy_id
    if effective_policy_id is None:
        effective_policy_id = _maybe_get_active_risk_policy_id(conn)

    pre_json = json.dumps({field_name: pre_value}, sort_keys=True)
    applied_json = json.dumps({field_name: target_value}, sort_keys=True)
    reason = correction_reason or classification.correction_reason

    # Lifecycle invariants enforcement (spec §5.4 step 7 + models.py
    # forward-binding from C.A): tier-1 = ('auto_applied' + 'auto' +
    # operator_truth_value_json IS NULL + correction_choice IS NULL).
    correction = ReconciliationCorrection(
        correction_id=0,  # ignored by INSERT
        discrepancy_id=discrepancy_id,
        correction_action="auto_applied",
        correction_choice=None,
        affected_table=affected_table,
        affected_row_id=affected_row_id,
        field_name=field_name,
        pre_correction_value_json=pre_json,
        source_canonical_value_json=applied_json,
        applied_value_json=applied_json,
        operator_truth_value_json=None,
        applied_at=_utc_now_iso_ms(),
        applied_by="auto",
        correction_set_id=None,
        superseded_by_correction_id=None,
        risk_policy_id_at_correction=effective_policy_id,
        schwab_api_call_id=schwab_api_call_id,
        reconciliation_run_id=disc.run_id,
        correction_reason=reason,
        notes=None,
    )
    correction_id = insert_correction(conn, correction)

    # Step 8: back-link schwab_api_calls.linked_correction_id.
    if schwab_api_call_id is not None:
        _back_link_schwab_api_call(conn, schwab_api_call_id, correction_id)

    # Step 9: review_log supersede for closed-trade case.
    if affected_table == _AFFECTED_TABLE_FILLS:
        trade_id = _get_fill_trade_id(conn, affected_row_id)
        _supersede_review_log_for_trade_close(
            conn, trade_id=trade_id, new_correction_id=correction_id,
        )

    # Step 10: UPDATE discrepancy resolution.
    conn.execute(
        "UPDATE reconciliation_discrepancies SET "
        "resolution = ?, resolution_reason = ?, "
        "resolved_at = ?, resolved_by = ? "
        "WHERE discrepancy_id = ?",
        (
            "auto_corrected_from_schwab", reason,
            _utc_now_iso_ms(), "auto", discrepancy_id,
        ),
    )

    # Step 11a: UPDATE fills.reconciliation_status (only for fills affected_table).
    if affected_table == _AFFECTED_TABLE_FILLS:
        conn.execute(
            "UPDATE fills SET reconciliation_status = ? WHERE fill_id = ?",
            ("reconciled_discrepancy_resolved", affected_row_id),
        )

    # Step 11b: INSERT trade_events when fill is attributable to a trade.
    if affected_table == _AFFECTED_TABLE_FILLS:
        trade_id = _get_fill_trade_id(conn, affected_row_id)
        _emit_trade_events_correction(
            conn,
            trade_id=trade_id,
            correction_id=correction_id,
            affected_table=affected_table,
            affected_row_id=affected_row_id,
            field_name=field_name,
            pre_value=pre_value,
            applied_value=target_value,
        )

    # D113 R1 (C-1 (B)): a tier-1 on an ENTRY fill moves the entry-fill VWAP,
    # so trades.entry_price follows it inside this same savepoint/transaction.
    if (
        affected_table == _AFFECTED_TABLE_FILLS
        and _is_entry_fill(conn, affected_row_id)
    ):
        _sync_entry_price_after_entry_fill_write(
            conn,
            trade_id=_get_fill_trade_id(conn, affected_row_id),
            discrepancy_id=discrepancy_id,
            run_id=disc.run_id,
            applied_by="auto",
            act_correction_id=correction_id,
        )

    return CorrectionResult(
        correction_id=correction_id,
        affected_table=affected_table,
        affected_row_id=affected_row_id,
        field_name=field_name,
        applied_value_json=applied_json,
        correction_action="auto_applied",
        notes=None,
    )


def _apply_tier2_resolution_inner(
    conn: sqlite3.Connection,
    *,
    discrepancy_id: int,
    choice_code: str,
    operator_custom_payload: Any = None,
    operator_reason: str,
    risk_policy_id: int | None = None,
    schwab_api_call_id: int | None = None,
    applied_by_override: str | None = None,
    correction_action_override: str | None = None,
    resolved_by_override: str | None = None,
    environment: str = "production",
) -> CorrectionResult:
    """T-C.3 — spec §5.6 per-(kind, choice_code) dispatch. Caller owns tx.

    Phase 12.5 #1 T-1.4 introduces three ``*_override`` kwargs (all
    default ``None``) for the multi-leg auto-redirect dispatch path. The
    inner-fn step layout reserves room for T-1.6's sandbox short-circuit
    (between step 2.5 and step 3 below); T-1.4 ONLY adds steps 0 / 1.5 /
    2.5 — pure validation that fires before any handler dispatch.

    Step 0 (NEW T-1.4): :func:`_validate_override_combo` — fires BEFORE
            any DB I/O. Pure validation of the override-kwarg shape.
    Step 1 (existing): SELECT discrepancy. Unknown → raise.
    Step 1.5 (NEW T-1.4): post-SELECT secondary invariant —
            ``resolved_by_override == 'auto_tier1_multi_leg'`` requires
            ``disc.ambiguity_kind == 'multi_partial_vs_consolidated'``
            (spec §7.3.1.a R5 M1 LOCK; no other ambiguity_kind supports
            the auto-redirect path V1).
    Step 2 (existing): terminal-state idempotent return.
    Step 2.5 (NEW T-1.4): shape-aware terminal-state guard per spec
            §7.3.1.a R6 M1 LOCK — auto-redirect overrides against a
            terminal-state discrepancy whose chain head was NOT
            auto-resolved (``disc.resolved_by != 'auto_tier1_multi_leg'``)
            raise to prevent overwriting an operator decision.
    Step 2.6 (NEW T-1.6): sandbox short-circuit per spec §7.6.1 LOCK —
            when ``applied_by_override == 'auto'`` AND
            ``environment == 'sandbox'``, log a warning + raise
            :class:`_SandboxAutoRedirectShortCircuit`. Manual operator
            paths under sandbox proceed normally. Fires AFTER step 0
            (developer-bug guard still fires) AND AFTER step 1
            (SELECT-first idempotency contract honored per C.C lesson
            #3) but BEFORE handler dispatch.
    Step 3 (existing): verify resolution == 'pending_ambiguity_resolution'.
    Step 4 (existing): look up + dispatch handler by
            (ambiguity_kind, choice_code).
    """
    # Step 0 — fire override-shape validation BEFORE any DB I/O.
    _validate_override_combo(
        choice_code=choice_code,
        applied_by_override=applied_by_override,
        correction_action_override=correction_action_override,
        resolved_by_override=resolved_by_override,
    )

    # Step 1 — SELECT discrepancy.
    disc = _select_discrepancy(conn, discrepancy_id)

    # Step 1.5 — post-SELECT secondary invariant: the auto-redirect path is
    # only valid against multi_partial_vs_consolidated discrepancies.
    if (
        resolved_by_override == _AUTO_REDIRECT_RESOLVED_BY
        and disc.ambiguity_kind != "multi_partial_vs_consolidated"
    ):
        raise InvalidOverrideComboError(
            f"auto-redirect triple requires ambiguity_kind="
            f"'multi_partial_vs_consolidated'; discrepancy_id="
            f"{discrepancy_id} has ambiguity_kind={disc.ambiguity_kind!r}"
        )

    # Step 2 — terminal-state idempotent return.
    if disc.resolution in _TERMINAL_RESOLUTIONS:
        # Step 2.5 — shape-aware idempotency: prevent auto-redirect from
        # silently no-op'ing against a manually-resolved chain head.
        if resolved_by_override == _AUTO_REDIRECT_RESOLVED_BY:
            existing_resolved_by = _read_discrepancy_resolved_by(
                conn, discrepancy_id,
            )
            if existing_resolved_by != _AUTO_REDIRECT_RESOLVED_BY:
                raise InvalidOverrideComboError(
                    f"discrepancy_id={discrepancy_id} is already in "
                    f"terminal state {disc.resolution!r} with "
                    f"resolved_by={existing_resolved_by!r} (manual "
                    f"operator decision); cannot re-resolve via "
                    f"auto-redirect override"
                )
        # 22-F R2-04: step 2 writes nothing -- reported, not inferred.
        return _dataclasses.replace(
            _idempotent_result_for(conn, discrepancy_id), wrote=False)

    # Step 2.6 (NEW T-1.6) — sandbox short-circuit per spec §7.6.1 LOCK.
    # Gated on the auto-redirect path (``applied_by_override == 'auto'``):
    # manual operator paths under sandbox proceed to the handler so
    # operators can test the menu choices in a sandbox environment.
    # Fires BEFORE the resolution precondition check + handler dispatch
    # (the sandbox is read-only for auto-redirect; the pivot loop catches
    # the sentinel + rolls back the immediately-preceding
    # ``_stamp_pending_ambiguity_inner`` stamp within its SAVEPOINT).
    if applied_by_override == "auto" and environment == "sandbox":
        logger.warning(
            "_apply_tier2_resolution_inner auto-redirect short-circuited "
            "under sandbox environment for discrepancy_id=%d; no domain "
            "writes",
            discrepancy_id,
        )
        raise _SandboxAutoRedirectShortCircuit(discrepancy_id)

    if disc.resolution != "pending_ambiguity_resolution":
        raise ValueError(
            f"apply_tier2_resolution requires discrepancy in "
            f"pending_ambiguity_resolution state; "
            f"discrepancy_id={discrepancy_id} is in {disc.resolution!r}"
        )

    if disc.ambiguity_kind is None:
        raise ValueError(
            f"discrepancy_id={discrepancy_id} has resolution="
            f"pending_ambiguity_resolution but ambiguity_kind IS NULL; "
            f"schema cross-CHECK is violated (data corruption?)"
        )

    handler_key = _resolve_handler_key(disc.ambiguity_kind, choice_code)
    if handler_key is None:
        raise ValueError(
            f"incompatible (ambiguity_kind={disc.ambiguity_kind!r}, "
            f"choice_code={choice_code!r}) — no handler registered; valid "
            f"choices for this ambiguity_kind are per spec §6.2.1 menu"
        )

    handler = _TIER2_HANDLERS[handler_key]

    # Item-5 (Codex R6 Major 1) -- the multi-row guard fires ONLY for a handler
    # that writes a journal column, and only AFTER terminal idempotency, the
    # sandbox short-circuit and handler resolution. Placed at the top of this
    # function it also rejected `keep_journal_as_is`, `mark_unmatched`,
    # `acknowledge` and `custom` -- four dispositions that change no journal
    # value and are exactly what an operator needs in order to CLOSE the
    # finding -- and it pre-empted the auto-redirect sandbox short-circuit,
    # violating that contract. A guard against a partial MUTATION must not
    # block a NON-mutation.
    if handler not in _AUDIT_ONLY_TIER2_HANDLERS:
        _t2_table, _t2_row = _resolve_affected_target(disc)
        _assert_no_unsuperseded_multi_row_correction(
            conn, discrepancy_id,
            affected_table=_t2_table, affected_row_id=_t2_row,
        )

    result = handler(
        conn,
        disc=disc,
        choice_code=choice_code,
        operator_custom_payload=operator_custom_payload,
        operator_reason=operator_reason,
        risk_policy_id=risk_policy_id,
        schwab_api_call_id=schwab_api_call_id,
        applied_by_override=applied_by_override,
        correction_action_override=correction_action_override,
        resolved_by_override=resolved_by_override,
    )
    # 22-F R2-04: every tier-2 handler writes its audit row and flips the
    # discrepancy on this path (a handler that cannot write RAISES).
    return _dataclasses.replace(result, wrote=True)


def _apply_tier3_override_inner(
    conn: sqlite3.Connection,
    *,
    correction_id: int,
    operator_truth_value: Mapping[str, Any],
    operator_reason: str,
    risk_policy_id: int | None = None,
) -> CorrectionResult:
    """T-C.4 — spec §5.7 + Codex R1 Minor #1 reorder (validator BEFORE mutation).

    Step 1: SELECT target correction row by correction_id.
    Step 2: Reject if superseded_by_correction_id IS NOT NULL.
    Step 3: Validator chain re-run on operator_truth_value BEFORE any
            mutation (defense-in-depth — operator-truth may violate
            invariants).
    Step 4: INSERT new correction row with correction_action=
            'operator_overridden' + operator_truth_value_json populated.
    Step 5: UPDATE prior row's superseded_by_correction_id = new id.
    Step 6: UPDATE journal column to operator-truth value.
    Step 7: _recompute_aggregates when affected_table == 'fills'.
    Step 8: UPDATE discrepancy resolution to 'operator_overridden'.
    Step 9: UPDATE review_log.superseded_by_correction_id (closed-trade).
    Step 10: INSERT trade_events row.
    """
    target = _select_correction_row(conn, correction_id)

    # D113 (C-5 (A); SF-2 (i); L18): a D113 sync row is never a tier-3 target,
    # WHATEVER the payload, and BEFORE the already-superseded check. A payload
    # reservation alone would admit `{"current_stop": X}` against a sync row
    # and supersede it with a non-sync row, crossing the sync chain's key
    # `(trades, trade_id, entry_price)`. The operator's undo for a sync is to
    # correct the entry FILL (the sync follows) or to run sync-entry-price.
    if _is_entry_price_sync_row(target):
        raise EntryPriceDerivedFieldError(
            f"correction {correction_id} is a D113 entry_price sync row and "
            "is never a tier-3 override target. "
            + _ENTRY_PRICE_DERIVED_MESSAGE
        )

    # 22-A4 Task 1b -- ORDERING, on the surface `_preflight_reserved_transitions`
    # never reached. That preflight is called from exactly ONE place
    # (`_handle_multi_field_correction`) and NOT from here, yet this is a
    # supported operator surface (`swing journal discrepancy
    # override-correction`). Steps 4 and 5 below INSERT the new correction row
    # and advance the prior row's chain pointer BEFORE step 6 walks the payload
    # field by field -- so with `attempt_id` LAST, a backstop-only refusal fires
    # after two writes and every earlier field's UPDATE.
    #
    # The PUBLIC entry point owns BEGIN IMMEDIATE / ROLLBACK, so "nothing was
    # written" stays true THERE; what a backstop cannot establish is (a) this
    # module's own documented composition surface, where the caller owns the
    # rollback, and (b) order-independence on this path at all.
    #
    # SCOPED TO THE NEW IMMUTABLE SET ONLY. Calling
    # `_preflight_reserved_transitions` here instead is DECLINED: that would
    # newly refuse the seven pre-existing `_RESERVED_JOURNAL_FIELDS` members
    # earlier on this path too -- a behaviour change to shipped functionality.
    # Refusing `attempt_id` early changes the behaviour of nothing that exists,
    # because the column did not exist before this arc.
    #
    # THE BYTE-EXACT GATE RUNS FIRST, over the WHOLE payload (`A4X-R3-03`,
    # CHARC 2026-09-08). Until it did, the ONLY byte-exact check on this path
    # was `_update_journal_field`'s, at step 6 -- BELOW steps 4 and 5. Measured
    # pre-fix on the composition surface with `(attempt_id)` LAST: the new
    # correction row was INSERTed, the prior head's chain pointer was ADVANCED,
    # and `current_stop`'s UPDATE executed, all three persisted because on that
    # surface the caller owns the rollback. Refusing here refuses before any of
    # it, and over the whole payload, so the answer does not depend on which
    # key came first. It also newly refuses nothing: every key reached
    # `_assert_real_column_name` at step 6 already, so a name that is not a
    # column was always rejected -- only LATER, and after those writes.
    _assert_real_column_names(
        conn, target.affected_table, operator_truth_value.keys(),
    )
    _refuse_immutable_journal_fields(
        target.affected_table, operator_truth_value.keys(),
    )
    # D113 C-5 (iii): the whole tier-3 payload, before steps 4-6 write.
    _refuse_entry_price_in_payload(
        target.affected_table, operator_truth_value.keys(),
    )

    if target.superseded_by_correction_id is not None:
        raise AlreadySupersededError(
            f"correction_id={correction_id} is already superseded by "
            f"{target.superseded_by_correction_id}; override the current "
            f"chain head"
        )

    # Item-5 (Codex R4 Major 1) — REFUSE to override a MULTI-ROW correction
    # head. This generic path updates ONE journal column on ONE affected_table
    # and recomputes aggregates only for `fills`. The entry-date correction
    # writes THREE coupled rows (`trades.entry_date`, the bound entry fill's
    # `fill_datetime`, the `watchlist_archive` row) under one transaction and
    # records them as a single `affected_table='trades'` head, so overriding it
    # here would move `trades.entry_date` ALONE -- leaving the fill and the
    # archive on the previous date, emitting no coupled event, and stamping the
    # discrepancy `operator_overridden` while the ledger is internally
    # inconsistent. The trade validator checks only `current_stop` and `state`,
    # so it would not even reject a malformed date.
    #
    # Keyed on `correction_choice`, which is DURABLE and owned by the surface
    # that wrote it -- not on `affected_table`, which is the very thing that
    # under-describes the mutation. Re-correcting an entry date goes back
    # through `swing journal correct-entry-date` against a fresh finding, so
    # the whole evidence chain is revalidated rather than partially replayed.
    # DISCREPANCY-WIDE, not just this row (Codex R7 Major 1). Checking only
    # the SELECTED head left a supported three-command bypass: an AUDIT-ONLY
    # tier-2 disposition appends its OWN unsuperseded correction (with a
    # harmless choice) without superseding the multi-row head, and a tier-3
    # override aimed at THAT newer head sailed past a per-row check -- moving
    # `fills.fill_datetime` alone, leaving `trades.entry_date` and the archive
    # row behind, and terminally resolving the discrepancy. The barrier belongs
    # to the FINDING, not to one row of its chain.
    _assert_no_unsuperseded_multi_row_correction(
        conn, target.discrepancy_id,
        affected_table=target.affected_table,
        affected_row_id=target.affected_row_id,
    )

    if target.correction_choice in _MULTI_ROW_CORRECTION_CHOICES:
        raise MultiRowCorrectionOverrideError(
            f"correction_id={correction_id} has correction_choice="
            f"{target.correction_choice!r}, a MULTI-ROW correction covering "
            "more than the one journal column this generic override can "
            "write. Overriding it here would update trades.entry_date alone "
            "and leave the bound fill and the watchlist_archive row on the "
            "old date. Re-run `swing journal correct-entry-date` against a "
            "current finding instead."
        )

    # Step 3: validator chain re-run on operator-truth (BEFORE mutation).
    chain = functools.partial(
        default_validator_chain(conn),
        affected_table=target.affected_table,
        affected_row_id=target.affected_row_id,
    )
    passes, rejection_reason = chain(operator_truth_value)
    if not passes:
        raise ValidatorRejectedError(
            f"validator rejected tier-3 operator_truth for "
            f"correction_id={correction_id} affected_table="
            f"{target.affected_table} affected_row_id="
            f"{target.affected_row_id}: {rejection_reason}"
        )

    # Determine the canonical field anchor.
    field_name = (
        "price" if "price" in operator_truth_value
        else next(iter(operator_truth_value.keys()))
    )

    # Step 4: INSERT new correction row.
    effective_policy_id = risk_policy_id
    if effective_policy_id is None:
        effective_policy_id = _maybe_get_active_risk_policy_id(conn)

    operator_truth_json = json.dumps(
        dict(operator_truth_value), sort_keys=True, default=str,
    )
    new_correction = ReconciliationCorrection(
        correction_id=0,
        discrepancy_id=target.discrepancy_id,
        correction_action="operator_overridden",
        correction_choice=None,
        affected_table=target.affected_table,
        affected_row_id=target.affected_row_id,
        field_name=field_name,
        pre_correction_value_json=target.applied_value_json,
        source_canonical_value_json=target.source_canonical_value_json,
        applied_value_json=operator_truth_json,
        operator_truth_value_json=operator_truth_json,
        applied_at=_utc_now_iso_ms(),
        applied_by="operator",
        correction_set_id=None,
        superseded_by_correction_id=None,
        risk_policy_id_at_correction=effective_policy_id,
        schwab_api_call_id=None,
        reconciliation_run_id=target.reconciliation_run_id,
        correction_reason=operator_reason,
        notes=None,
    )
    new_correction_id = insert_correction(conn, new_correction)

    # Step 5: chain pointer.
    update_superseded_by(
        conn,
        correction_id=correction_id,
        superseded_by_correction_id=new_correction_id,
    )

    # Step 6: UPDATE journal column to operator-truth value(s).
    pre_values_for_event: dict[str, Any] = {}
    for fname, fvalue in operator_truth_value.items():
        pre_values_for_event[fname] = _read_journal_value(
            conn, target.affected_table, target.affected_row_id, fname,
        )
        _update_journal_field(
            conn, target.affected_table, target.affected_row_id, fname, fvalue,
        )

    # Step 7: recompute aggregates for fills.
    if target.affected_table == _AFFECTED_TABLE_FILLS:
        trade_id = _get_fill_trade_id(conn, target.affected_row_id)
        _recompute_aggregates(conn, trade_id)

    # Step 8: UPDATE discrepancy resolution.
    conn.execute(
        "UPDATE reconciliation_discrepancies SET "
        "resolution = ?, resolution_reason = ?, "
        "resolved_at = ?, resolved_by = ? "
        "WHERE discrepancy_id = ?",
        (
            "operator_overridden", operator_reason,
            _utc_now_iso_ms(), "operator", target.discrepancy_id,
        ),
    )

    # Step 9: review_log supersede pointer for the new correction id.
    if target.affected_table == _AFFECTED_TABLE_FILLS:
        trade_id = _get_fill_trade_id(conn, target.affected_row_id)
        _supersede_review_log_for_trade_close(
            conn, trade_id=trade_id, new_correction_id=new_correction_id,
        )

    # Step 10: trade_events emit when affected_table is fills.
    if target.affected_table == _AFFECTED_TABLE_FILLS:
        trade_id = _get_fill_trade_id(conn, target.affected_row_id)
        _emit_trade_events_correction(
            conn,
            trade_id=trade_id,
            correction_id=new_correction_id,
            affected_table=target.affected_table,
            affected_row_id=target.affected_row_id,
            field_name=field_name,
            pre_value=pre_values_for_event.get(field_name),
            applied_value=operator_truth_value.get(field_name),
        )

    # D113 R2 (C-1 (B); C-1 (iv) as clarified by L-CHARC-R1): the sync row is
    # written inside the tier-3 act's transaction and cites the tier-3
    # TARGET's discrepancy and run; its act is the tier-3 row.
    if (
        target.affected_table == _AFFECTED_TABLE_FILLS
        and _is_entry_fill(conn, target.affected_row_id)
    ):
        _sync_entry_price_after_entry_fill_write(
            conn,
            trade_id=_get_fill_trade_id(conn, target.affected_row_id),
            discrepancy_id=target.discrepancy_id,
            run_id=target.reconciliation_run_id,
            applied_by="operator",
            act_correction_id=new_correction_id,
        )

    return CorrectionResult(
        correction_id=new_correction_id,
        affected_table=target.affected_table,
        affected_row_id=target.affected_row_id,
        field_name=field_name,
        applied_value_json=operator_truth_json,
        correction_action="operator_overridden",
        notes=None,
    )


def _stamp_pending_ambiguity_inner(
    conn: sqlite3.Connection,
    *,
    discrepancy_id: int,
    ambiguity_kind: str,
    resolution_reason: str,
    allow_pending_update: bool = False,
) -> None:
    """T-C.3.1 — UPDATE discrepancy to pending_ambiguity_resolution.

    Per plan §D.3.1 contract (Codex R4/R5 LOCK):
      - resolution='unresolved' → UPDATE (standard backfill stamp).
      - resolution='pending_ambiguity_resolution' AND
        allow_pending_update=False (default) → no-op (idempotent).
      - resolution='pending_ambiguity_resolution' AND
        allow_pending_update=True → UPDATE (T-D.9 --retry-pass-2-failures).
      - resolution in terminal state → raise ValueError.

    No journal mutation; no audit row write.
    """
    disc = _select_discrepancy(conn, discrepancy_id)

    if disc.resolution == "unresolved":
        pass  # standard backfill stamp; proceed to UPDATE
    elif disc.resolution == "pending_ambiguity_resolution":
        if not allow_pending_update:
            return  # idempotent no-op
        # else: T-D.9 retry — proceed to UPDATE
    else:
        raise ValueError(
            f"cannot stamp pending_ambiguity on discrepancy in terminal "
            f"state {disc.resolution!r} (discrepancy_id={discrepancy_id})"
        )

    conn.execute(
        "UPDATE reconciliation_discrepancies SET "
        "resolution = ?, ambiguity_kind = ?, resolution_reason = ? "
        "WHERE discrepancy_id = ?",
        (
            "pending_ambiguity_resolution", ambiguity_kind,
            resolution_reason, discrepancy_id,
        ),
    )


# ---------------------------------------------------------------------------
# Private helpers (shared by tier-1 / tier-2 / tier-3 flows)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _DiscrepancyInfo:
    """Subset of reconciliation_discrepancies columns needed by the service."""

    discrepancy_id: int
    run_id: int
    discrepancy_type: str
    trade_id: int | None
    fill_id: int | None
    cash_movement_id: int | None
    field_name: str
    resolution: str
    ambiguity_kind: str | None
    expected_value_json: str | None


def _select_correction_row(
    conn: sqlite3.Connection, correction_id: int,
) -> ReconciliationCorrection:
    """Wrapper around ``get_correction`` that raises on unknown id."""
    row = get_correction(conn, correction_id)
    if row is None:
        raise ValueError(
            f"correction_id={correction_id} not found in "
            f"reconciliation_corrections"
        )
    return row


def _select_discrepancy(
    conn: sqlite3.Connection, discrepancy_id: int,
) -> _DiscrepancyInfo:
    row = conn.execute(
        "SELECT discrepancy_id, run_id, discrepancy_type, trade_id, "
        "fill_id, cash_movement_id, field_name, resolution, ambiguity_kind, "
        "expected_value_json "
        "FROM reconciliation_discrepancies WHERE discrepancy_id = ?",
        (discrepancy_id,),
    ).fetchone()
    if row is None:
        raise ValueError(
            f"discrepancy_id={discrepancy_id} not found in "
            f"reconciliation_discrepancies"
        )
    return _DiscrepancyInfo(
        discrepancy_id=row[0],
        run_id=row[1],
        discrepancy_type=row[2],
        trade_id=row[3],
        fill_id=row[4],
        cash_movement_id=row[5],
        field_name=row[6],
        resolution=row[7],
        ambiguity_kind=row[8],
        expected_value_json=row[9],
    )


def _read_discrepancy_resolved_by(
    conn: sqlite3.Connection, discrepancy_id: int,
) -> str | None:
    """Phase 12.5 #1 T-1.4 — narrow helper for the shape-aware terminal-
    state idempotency guard. Returns the discrepancy row's current
    ``resolved_by`` value (free TEXT; may be ``NULL`` for legacy rows).

    Kept separate from :func:`_select_discrepancy` to avoid widening the
    :class:`_DiscrepancyInfo` dataclass — ``resolved_by`` is consulted
    only by the auto-redirect override path.
    """
    row = conn.execute(
        "SELECT resolved_by FROM reconciliation_discrepancies "
        "WHERE discrepancy_id = ?",
        (discrepancy_id,),
    ).fetchone()
    if row is None:
        return None
    return row[0]


@dataclass(frozen=True)
class TargetHeads:
    """D113 C-7 (A): a discrepancy's chain head, scoped to its OWN target.

    ``matching`` -- the unsuperseded rows whose ``(affected_table,
    affected_row_id)`` equal the discrepancy's target, in the repo's order
    (``applied_at``, then ``correction_id``); ``head`` -- the last of them;
    ``fell_back`` -- True when no row matches the target, in which case
    ``head`` is TODAY's answer, the discrepancy's last row (``None`` when it
    has none)."""

    matching: tuple[ReconciliationCorrection, ...]
    head: ReconciliationCorrection | None
    fell_back: bool


def discrepancy_target_heads(
    conn: sqlite3.Connection, discrepancy_id: int,
) -> TargetHeads:
    """D113 C-7 (A), (i), (iii) -- the ONE head selector the idempotent
    replay and ``swing journal discrepancy override-correction`` share (SF-1).

    A discrepancy's rows need not all target the discrepancy's own row: a
    D113 sync row targets the TRADE while its act's discrepancy targets the
    FILL, a split writes N insertion sentinels on NEW fills beside its anchor
    on the original, and a ``correct_entry_date`` row targets the trade. So
    the head is chosen among HEADS (``superseded_by_correction_id IS NULL``,
    C-7 (i): a tier-3 chain still resolves to its chain head) that match the
    target. When none matches -- a ``correct_entry_date`` discrepancy, or a
    target that cannot be resolved -- the answer FALLS BACK to today's, the
    last row (C-7 (iii)).

    L9 (declared): a ``split_into_partials`` DELETEs the original fill and
    the discrepancy's ``fill_id`` FK is ``ON DELETE SET NULL`` (0035:81), so
    afterwards the discrepancy's own target is the TRADE: an entry-fill
    split that moves the VWAP has the D113 sync row as its head, while an
    exit-fill split, or an entry-fill split that keeps the VWAP (no sync row
    is written), matches no row and falls back. That is a DECLARED
    LIMITATION (CHARC K1 (a)), not the contract: the sync-row answer is the
    one C-7 exists to prevent, and neither answer is the split's anchor; it
    is re-ruled at the first live split. Live incidence 0 splits."""
    disc = _select_discrepancy(conn, discrepancy_id)
    existing = list_corrections_by_discrepancy(conn, discrepancy_id)
    try:
        target: tuple[str, int] | None = _resolve_affected_target(disc)
    except ValueError:
        target = None
    matching = tuple(
        c for c in existing
        if target is not None
        and c.superseded_by_correction_id is None
        and (c.affected_table, c.affected_row_id) == target
    )
    if matching:
        return TargetHeads(matching=matching, head=matching[-1],
                           fell_back=False)
    return TargetHeads(matching=(), head=existing[-1] if existing else None,
                       fell_back=True)


def _idempotent_result_for(
    conn: sqlite3.Connection, discrepancy_id: int,
) -> CorrectionResult:
    """Spec §5.3 idempotent return — the discrepancy's chain head, chosen by
    the D113 C-7 target selector (:func:`discrepancy_target_heads`), returned
    by shape without writing."""
    head = discrepancy_target_heads(conn, discrepancy_id).head
    if head is None:
        # Terminal resolution without a corresponding correction row.
        # This is legal for legacy resolutions like 'manual_override' that
        # pre-date the auto-correct service. Return a no-op result.
        return CorrectionResult(
            correction_id=None,
            affected_table=None,
            affected_row_id=None,
            field_name=None,
            applied_value_json=None,
            correction_action=None,
            notes=(
                f"discrepancy_id={discrepancy_id} already in terminal state "
                f"with no correction row; idempotent no-op"
            ),
        )
    return CorrectionResult(
        correction_id=head.correction_id,
        affected_table=head.affected_table,
        affected_row_id=head.affected_row_id,
        field_name=head.field_name,
        applied_value_json=head.applied_value_json,
        correction_action=head.correction_action,
        notes="idempotent: discrepancy already in terminal state",
    )


def _resolve_affected_target(
    disc: _DiscrepancyInfo,
) -> tuple[str, int]:
    """Map a discrepancy row to (affected_table, affected_row_id).

    Precedence (the first non-NULL FK wins):
      - fill_id present → fills
      - cash_movement_id present → cash_movements
      - trade_id present → trades

    Raises ``ValueError`` when fill_id, cash_movement_id and trade_id are
    all NULL.
    """
    if disc.fill_id is not None:
        return (_AFFECTED_TABLE_FILLS, int(disc.fill_id))
    if disc.cash_movement_id is not None:
        return (_AFFECTED_TABLE_CASH, int(disc.cash_movement_id))
    if disc.trade_id is not None:
        return (_AFFECTED_TABLE_TRADES, int(disc.trade_id))
    raise ValueError(
        f"discrepancy_id={disc.discrepancy_id} has no resolvable "
        f"affected_table FK (fill_id/trade_id/cash_movement_id all NULL); "
        f"discrepancy_type={disc.discrepancy_type}"
    )


def _cash_column_for_field(field_name: str) -> str:
    """Map a cash discrepancy's field_name to the LEDGER column.

    Gate-run #100 witness fix: the journal-direction cash emitter writes
    field_name='net_amount' (the honest Schwab-envelope semantic name; live
    rows 66/67 carry it), but the cash_movements ledger column is `amount`.
    The fills/trades field_names ARE column names, so the generic helpers
    assumed identity -- for the CASH branch the envelope name must translate.
    Any other field_name passes through unchanged."""
    return "amount" if field_name == "net_amount" else field_name


def _read_journal_value(
    conn: sqlite3.Connection,
    affected_table: str,
    affected_row_id: int,
    field_name: str,
) -> Any:
    """SELECT the current value of the column being corrected."""
    if affected_table == _AFFECTED_TABLE_FILLS:
        sql = f"SELECT {field_name} FROM fills WHERE fill_id = ?"
    elif affected_table == _AFFECTED_TABLE_TRADES:
        sql = f"SELECT {field_name} FROM trades WHERE id = ?"
    elif affected_table == _AFFECTED_TABLE_CASH:
        sql = (
            f"SELECT {_cash_column_for_field(field_name)} "
            f"FROM cash_movements WHERE id = ?"
        )
    elif affected_table == _AFFECTED_TABLE_SNAPSHOTS:
        sql = (
            f"SELECT {field_name} FROM account_equity_snapshots "
            f"WHERE snapshot_id = ?"
        )
    else:
        raise ValueError(f"unsupported affected_table: {affected_table!r}")
    row = conn.execute(sql, (affected_row_id,)).fetchone()
    if row is None:
        raise ValueError(
            f"{affected_table} row id={affected_row_id} not found while "
            f"reading pre-correction value"
        )
    return row[0]


def _update_journal_field(
    conn: sqlite3.Connection,
    affected_table: str,
    affected_row_id: int,
    field_name: str,
    new_value: Any,
) -> None:
    """UPDATE the affected row's single column.

    Note: column name is interpolated from ``field_name`` (NOT parameterized
    — SQLite does not bind identifiers). Callers MUST source ``field_name``
    from a closed enum (the discrepancy emitter or classifier output);
    never accept raw operator input here. Tier-2 handlers that surface
    operator-supplied fields validate the field name against the per-
    (kind, choice_code) menu before invoking this helper.

    RESERVED COLUMNS (item-5, Codex R9 Major 1). A few journal columns can only
    be written coherently ALONGSIDE other rows, so a generic single-column
    write to them is wrong by construction no matter which tier reaches it.
    `trades.entry_date` is one: `record_entry` fans that date into the entry
    fill's `fill_datetime` and the `watchlist_archive` row, and moving it alone
    leaves those two behind. The route in was concrete -- a later
    `position_qty_mismatch` for the same trade resolves to `trades` (it has a
    `trade_id` and no `fill_id`), sails past the fill-scoped multi-row barrier,
    and the tier-2 `operator_truth` handler accepts an arbitrary key because
    `validate_trade_correction` checks only `current_stop` and `state`.
    Refusing the COLUMN closes it for every generic path at once, and holds
    even when no multi-row correction exists to compare against.

    IMMUTABLE COLUMNS (22-A4 Task 1b). This is the BACKSTOP for the write-once
    identity set: this is the only site in the module that writes an
    OPERATOR-SUPPLIED journal field, so refusing here reaches every operator
    surface. It now fires AFTER the byte-exact column-name gate, not before
    (`A4X-R3-03`, CHARC 2026-09-08). The earlier ordering existed so the
    immutable refusal would not depend on the caller's schema version, and it
    cost the invariant that matters more: a name-INTERPRETING check ran on a
    name SQLite had not yet been asked to resolve, so the module had to model
    SQLite's identifier grammar itself -- and every spelling that model did not
    carry (`'attempt_id'`, `(attempt_id)`, `/*x*/attempt_id`) walked straight
    past it. Byte-exact first means this predicate only ever sees canonical
    column names, so its comparison is exact AND complete. A non-canonical
    spelling is refused one line above, by `_assert_real_column_name`, naming
    the column that does not exist; that refusal's legibility -- it is a
    bare-`Exception` `ReservedJournalFieldError`, which neither delivery
    handler catches -- is the register's, not this module's to fix here.
    """
    _assert_real_column_name(
        conn, affected_table, _cash_column_for_field(field_name)
        if affected_table == _AFFECTED_TABLE_CASH else field_name,
    )
    _refuse_immutable_journal_fields(affected_table, (field_name,))
    if _reservation_applies(
        conn, affected_table, affected_row_id, field_name, new_value,
    ):
        raise _reserved_field_refusal(affected_table, field_name)
    if affected_table == _AFFECTED_TABLE_FILLS:
        sql = f"UPDATE fills SET {field_name} = ? WHERE fill_id = ?"
    elif affected_table == _AFFECTED_TABLE_TRADES:
        sql = f"UPDATE trades SET {field_name} = ? WHERE id = ?"
    elif affected_table == _AFFECTED_TABLE_CASH:
        sql = (
            f"UPDATE cash_movements SET {_cash_column_for_field(field_name)} = ? "
            f"WHERE id = ?"
        )
    elif affected_table == _AFFECTED_TABLE_SNAPSHOTS:
        sql = (
            f"UPDATE account_equity_snapshots SET {field_name} = ? "
            f"WHERE snapshot_id = ?"
        )
    else:
        raise ValueError(f"unsupported affected_table: {affected_table!r}")
    conn.execute(sql, (new_value, affected_row_id))


def _get_fill_trade_id(
    conn: sqlite3.Connection, fill_id: int,
) -> int:
    row = conn.execute(
        "SELECT trade_id FROM fills WHERE fill_id = ?",
        (fill_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"fill_id={fill_id} not found")
    return int(row[0])


def _maybe_get_active_risk_policy_id(
    conn: sqlite3.Connection,
) -> int | None:
    """Best-effort lookup of the active risk_policy row.

    Returns None when no active policy exists (legal for legacy DBs per
    spec §9.4 backwards-compat). Callers MUST handle a NULL stamp at
    INSERT time — ``reconciliation_corrections.risk_policy_id_at_correction``
    is nullable.
    """
    row = conn.execute(
        "SELECT policy_id FROM risk_policy WHERE is_active = 1 LIMIT 1"
    ).fetchone()
    return int(row[0]) if row else None


def _back_link_schwab_api_call(
    conn: sqlite3.Connection,
    call_id: int,
    correction_id: int,
) -> None:
    """Bidirectional audit chain: schwab_api_calls -> reconciliation_corrections."""
    conn.execute(
        "UPDATE schwab_api_calls SET linked_correction_id = ? "
        "WHERE call_id = ?",
        (correction_id, call_id),
    )


def _supersede_review_log_for_trade_close(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    new_correction_id: int,
) -> None:
    """Spec §5.4 step 9 — UPDATE review_log.superseded_by_correction_id
    for any completed review whose period bracket covers the trade's
    effective close date (MAX non-entry fill_datetime).

    Mirrors ``complete_review_atomic`` derivation pattern. Open trades
    (no non-entry fills) → zero rows touched.
    """
    row = conn.execute(
        """
        SELECT MAX(fill_datetime) FROM fills
        WHERE trade_id = ? AND action IN ('exit', 'trim', 'stop')
        """,
        (trade_id,),
    ).fetchone()
    if row is None or row[0] is None:
        return  # open trade; no close-date to anchor against
    close_dt_text = str(row[0])
    # Pull just the date portion (YYYY-MM-DD); accept both
    # ``YYYY-MM-DDTHH:MM:SS`` and bare date forms.
    close_date = close_dt_text[:10]
    conn.execute(
        """
        UPDATE review_log SET superseded_by_correction_id = ?
        WHERE completed_date IS NOT NULL
          AND period_start <= ?
          AND ? <= period_end
        """,
        (new_correction_id, close_date, close_date),
    )


def _emit_trade_events_correction(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    correction_id: int,
    affected_table: str,
    affected_row_id: int,
    field_name: str,
    pre_value: Any,
    applied_value: Any,
) -> None:
    """INSERT a 'reconciliation_auto_correct' trade_events row.

    Spec §9.3 single-event-per-correction discipline. Payload carries
    the {correction_id, affected_table, affected_row_id, field_name,
    pre, applied} tuple for forensic replay.
    """
    payload = {
        "correction_id": correction_id,
        "affected_table": affected_table,
        "affected_row_id": affected_row_id,
        "field_name": field_name,
        "pre": pre_value,
        "applied": applied_value,
    }
    conn.execute(
        "INSERT INTO trade_events (trade_id, ts, event_type, payload_json) "
        "VALUES (?, ?, ?, ?)",
        (
            trade_id, _utc_now_iso_ms(), "reconciliation_auto_correct",
            json.dumps(payload, sort_keys=True, default=str),
        ),
    )


def _is_entry_fill(conn: sqlite3.Connection, fill_id: int) -> bool:
    """D113 C-1 (B) fire condition, decided AFTER the act's write by reading
    ``fills.action`` (the generic path cannot change an entry fill's
    ``action``, it is reserved). A deleted fill reads False."""
    row = conn.execute(
        "SELECT action FROM fills WHERE fill_id = ?", (fill_id,),
    ).fetchone()
    return row is not None and row[0] == "entry"


def _sync_entry_price_after_entry_fill_write(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    discrepancy_id: int,
    run_id: int,
    applied_by: str,
    act_correction_id: int,
) -> None:
    """D113 C-1 (B) -- THE ROOT. Every corrector path that writes an ENTRY
    fill calls this once, inside its own transaction or savepoint, after its
    own correction row, discrepancy flip and ``trade_events`` row exist, and
    before it returns. It runs the ONE operation in ROOT mode, citing the
    act's OWN discrepancy and run and naming the act's correction row (C-1
    (iv); R1-01).

    It catches NOTHING (L-CHARC-PLAN condition 1): a raise leaves the
    handler, and the caller's existing rollback undoes the act's own fill
    correction together with every partial write of the sync, so there is
    never a corrected fill without its sync. A gate (voided, no entry fill,
    non-finite, not diverging) is a no-op inside the inner, never a refusal.

    The inner is imported HERE, at call time: ``schwab_reconciliation``
    imports this module at its top, so ``entry_price_sync`` (which reads the
    A-5 helpers from ``schwab_reconciliation``) is reached lazily."""
    from swing.trades.entry_price_sync import _sync_entry_price_inner

    _sync_entry_price_inner(
        conn,
        trade_id=trade_id,
        discrepancy_id=discrepancy_id,
        run_id=run_id,
        applied_by=applied_by,
        act_correction_id=act_correction_id,
        correction_reason=(
            f"D113 sync after correction {act_correction_id} of an entry "
            f"fill on trade {trade_id} (discrepancy {discrepancy_id})"
        ),
        mode="root",
    )


# ===========================================================================
# Tier-2 handler registry — spec §6.2.1 LOCKED.
# ===========================================================================
#
# 17 exact-key entries + 1 parametric-prefix entry. The
# ``_PICK_SCHWAB_RECORD_PREFIX`` value is registered as a single key in
# the dispatch table; ``_resolve_handler_key`` performs prefix-matching
# at runtime when the operator-supplied ``choice_code`` starts with the
# prefix and the discrepancy's ``ambiguity_kind`` is
# ``multi_match_within_window``.

_PICK_SCHWAB_RECORD_PREFIX = "pick_schwab_record_"


def _resolve_handler_key(
    ambiguity_kind: str, choice_code: str,
) -> tuple[str, str] | None:
    """Map (ambiguity_kind, choice_code) → registry key.

    Direct lookup for the 17 exact-key entries. For
    ``multi_match_within_window`` discrepancies whose ``choice_code``
    starts with ``pick_schwab_record_``, the registry key is
    ``(ambiguity_kind, _PICK_SCHWAB_RECORD_PREFIX)`` — the handler then
    parses the integer suffix at dispatch time.
    """
    direct = (ambiguity_kind, choice_code)
    if direct in _TIER2_HANDLERS:
        return direct
    if (
        ambiguity_kind == "multi_match_within_window"
        and choice_code.startswith(_PICK_SCHWAB_RECORD_PREFIX)
    ):
        return (ambiguity_kind, _PICK_SCHWAB_RECORD_PREFIX)
    return None


# Shared payload helpers


def _require_custom_value(
    payload: Any, choice_code: str,
) -> Any:
    """Raise ValueError("--custom-value required for choice ...") when
    payload is missing-or-empty.

    Accepts:
      - dict / Mapping with at least one key
      - non-empty list (for split_into_partials)
      - non-empty string (defensive; unused V1)

    Rejects: None, empty dict, empty list, empty string.
    """
    if payload is None:
        raise ValueError(
            f"--custom-value required for choice {choice_code!r} "
            f"(operator_custom_payload is None)"
        )
    if isinstance(payload, Mapping):
        if not payload:
            raise ValueError(
                f"--custom-value required for choice {choice_code!r} "
                f"(operator_custom_payload dict is empty)"
            )
        return payload
    if isinstance(payload, Sequence) and not isinstance(payload, (str, bytes)):
        if not payload:
            raise ValueError(
                f"--custom-value required for choice {choice_code!r} "
                f"(operator_custom_payload list is empty)"
            )
        return payload
    if isinstance(payload, str):
        if not payload.strip():
            raise ValueError(
                f"--custom-value required for choice {choice_code!r} "
                f"(operator_custom_payload string is empty)"
            )
        return payload
    raise ValueError(
        f"--custom-value for choice {choice_code!r} has unsupported "
        f"shape {type(payload).__name__!r}; expected dict or list"
    )


def _validate_correction_target(
    conn: sqlite3.Connection,
    *,
    affected_table: str,
    affected_row_id: int,
    correction_target: Mapping[str, Any],
) -> None:
    """Re-run the validator chain on a tier-2 correction target.

    Raises ValueError with a descriptive message when the validator
    rejects. Tier-2 callers translate this to a per-handler-shape error
    (e.g., operator_alternative re-runs after the operator supplies a
    new payload).
    """
    chain = functools.partial(
        default_validator_chain(conn),
        affected_table=affected_table,
        affected_row_id=affected_row_id,
    )
    passes, reason = chain(correction_target)
    if not passes:
        raise ValueError(
            f"validator rejected tier-2 correction_target for "
            f"affected_table={affected_table} affected_row_id="
            f"{affected_row_id}: {reason}"
        )


def _build_tier2_correction(
    *,
    disc: _DiscrepancyInfo,
    correction_action: str,
    correction_choice: str,
    affected_table: str,
    affected_row_id: int,
    field_name: str,
    pre_correction_value_json: str,
    applied_value_json: str,
    correction_reason: str,
    risk_policy_id: int | None,
    schwab_api_call_id: int | None,
    correction_set_id: int | None,
    source_canonical_value_json: str | None = None,
    applied_by: str = "operator",
) -> ReconciliationCorrection:
    """Construct a ReconciliationCorrection row for the tier-2 audit emit.

    Phase 12.5 #1 T-1.4 — ``correction_action`` and ``applied_by`` are
    parameterized so multi-leg auto-redirect handlers can write the
    hybrid (auto_applied / auto) shape per F15 invariant. The legacy
    default for ``applied_by`` is ``'operator'`` (matches pre-T-1.4
    behavior byte-for-byte); ``correction_action`` was already a required
    parameter so no default change applies there.
    """
    return ReconciliationCorrection(
        correction_id=0,  # ignored at INSERT
        discrepancy_id=disc.discrepancy_id,
        correction_action=correction_action,
        correction_choice=correction_choice,
        affected_table=affected_table,
        affected_row_id=affected_row_id,
        field_name=field_name,
        pre_correction_value_json=pre_correction_value_json,
        source_canonical_value_json=source_canonical_value_json,
        applied_value_json=applied_value_json,
        operator_truth_value_json=None,
        applied_at=_utc_now_iso_ms(),
        applied_by=applied_by,
        correction_set_id=correction_set_id,
        superseded_by_correction_id=None,
        risk_policy_id_at_correction=risk_policy_id,
        schwab_api_call_id=schwab_api_call_id,
        reconciliation_run_id=disc.run_id,
        correction_reason=correction_reason,
        notes=None,
    )


def _flip_discrepancy_to_resolved_ambiguity(
    conn: sqlite3.Connection,
    *,
    discrepancy_id: int,
    resolution_reason: str,
    resolved_by: str = "operator",
) -> None:
    """Phase 12.5 #1 T-1.4 — ``resolved_by`` parameterized for the
    multi-leg auto-redirect path (callers pass
    ``'auto_tier1_multi_leg'``). Legacy default ``'operator'`` preserves
    byte-for-byte pre-T-1.4 behavior.
    """
    conn.execute(
        "UPDATE reconciliation_discrepancies SET "
        "resolution = ?, resolution_reason = ?, "
        "resolved_at = ?, resolved_by = ? "
        "WHERE discrepancy_id = ?",
        (
            "operator_resolved_ambiguity", resolution_reason,
            _utc_now_iso_ms(), resolved_by, discrepancy_id,
        ),
    )


def _handle_no_mutation_audit(
    conn: sqlite3.Connection,
    *,
    disc: _DiscrepancyInfo,
    choice_code: str,
    operator_reason: str,
    risk_policy_id: int | None,
    schwab_api_call_id: int | None,
    correction_reason_suffix: str | None = None,
    applied_by_override: str | None = None,
    correction_action_override: str | None = None,
    resolved_by_override: str | None = None,
) -> CorrectionResult:
    """Shared implementation for the no-journal-mutation choices.

    Used by keep_journal_as_is / mark_unmatched / acknowledge / custom
    (the V1 audit-only family per spec §6.2.1 + Codex R1 Critical #1).
    The audit row carries applied_value_json == pre_correction_value_json
    bytewise — the canonical no-mutation marker.

    Phase 12.5 #1 T-1.4 — accepts override kwargs for hybrid-row shape
    parity with the auto-redirect path (though no-mutation handlers are
    not the auto-redirect-sanctioned choice, the threading keeps the
    handler signature uniform across the family per F22).
    """
    affected_table, affected_row_id = _resolve_affected_target(disc)
    field_name = disc.field_name
    # Unmatched-fill discrepancies use a synthetic field_name='fill_match'
    # (set by swing/trades/schwab_reconciliation.py:672 for unmatched_open_fill
    # / unmatched_close_fill) which is NOT a real column on the fills table.
    # For these, skip the column read and use the discrepancy's
    # expected_value_json (the journal-recorded state at emit time) as the
    # no-mutation audit shape per spec §6.2.1 Codex R1 Critical #1 LOCK.
    if disc.discrepancy_type in ("unmatched_open_fill", "unmatched_close_fill"):
        pre_json = disc.expected_value_json or json.dumps(
            {field_name: None}, sort_keys=True,
        )
    else:
        pre_value = _read_journal_value(
            conn, affected_table, affected_row_id, field_name,
        )
        pre_json = json.dumps({field_name: pre_value}, sort_keys=True, default=str)

    if risk_policy_id is None:
        risk_policy_id = _maybe_get_active_risk_policy_id(conn)

    full_reason = operator_reason
    if correction_reason_suffix:
        full_reason = f"{operator_reason} | {correction_reason_suffix}"

    correction = _build_tier2_correction(
        disc=disc,
        correction_action=(
            correction_action_override
            if correction_action_override is not None
            else "operator_resolved_ambiguity"
        ),
        correction_choice=choice_code,
        affected_table=affected_table,
        affected_row_id=affected_row_id,
        field_name=field_name,
        pre_correction_value_json=pre_json,
        applied_value_json=pre_json,  # bytewise no-mutation marker
        correction_reason=full_reason,
        risk_policy_id=risk_policy_id,
        schwab_api_call_id=schwab_api_call_id,
        correction_set_id=None,
        applied_by=(
            applied_by_override
            if applied_by_override is not None
            else "operator"
        ),
    )
    correction_id = insert_correction(conn, correction)
    _flip_discrepancy_to_resolved_ambiguity(
        conn,
        discrepancy_id=disc.discrepancy_id,
        resolution_reason=full_reason,
        resolved_by=(
            resolved_by_override
            if resolved_by_override is not None
            else "operator"
        ),
    )
    return CorrectionResult(
        correction_id=correction_id,
        affected_table=affected_table,
        affected_row_id=affected_row_id,
        field_name=field_name,
        applied_value_json=pre_json,
        correction_action=(
            correction_action_override
            if correction_action_override is not None
            else "operator_resolved_ambiguity"
        ),
        notes="no journal mutation (audit-only)",
    )


def _handle_single_field_correction(
    conn: sqlite3.Connection,
    *,
    disc: _DiscrepancyInfo,
    choice_code: str,
    correction_target: Mapping[str, Any],
    operator_reason: str,
    risk_policy_id: int | None,
    schwab_api_call_id: int | None,
    revalidate: bool = True,
    applied_by_override: str | None = None,
    correction_action_override: str | None = None,
    resolved_by_override: str | None = None,
) -> CorrectionResult:
    """Shared implementation for single-field UPDATE handlers.

    Used by consolidate_using_operator_vwap (price-only) +
    operator_alternative (validator-rejected re-run).

    Updates the journal column for the discrepancy's field_name with
    ``correction_target[field_name]``. Validates via the chain when
    ``revalidate=True``; raises ValueError("validator rejected ...")
    on rejection.

    Phase 12.5 #1 T-1.4 — accepts override kwargs for hybrid-row shape
    parity (F22).
    """
    affected_table, affected_row_id = _resolve_affected_target(disc)

    # THE BYTE-EXACT GATE RUNS FIRST on this path too (`A4X-R3-03`, CHARC
    # 2026-09-08). `operator_alternative` reaches here carrying an
    # OPERATOR-SUPPLIED payload, and BOTH `_validate_correction_target` (which
    # interprets the name semantically) and `_read_journal_value` (which
    # interpolates it into a SELECT SQLite resolves case-insensitively) run
    # before `_update_journal_field`'s gate. Byte-exact first means neither is
    # ever handed a name SQLite would resolve to a column the guards did not
    # see. This is the third of the four corrector paths; the fourth, tier-1,
    # sources its field name from the classifier rather than the operator and
    # keeps `_update_journal_field` as its backstop.
    _assert_real_column_names(conn, affected_table, correction_target.keys())

    # `B-1` (Reviewer B, CHARC ruled 2026-09-08): the immutable guard, over
    # the COMPLETE payload, BEFORE the `next(iter(...))` selection below --
    # not after it. This function used to select ONE key first and hand the
    # guard inside `_update_journal_field` only THAT key, so on a two-key
    # payload the answer depended on which key `next(iter(...))` picked: with
    # `attempt_id` selected the single-key backstop caught it, and with an
    # ordinary field selected first, `attempt_id` was silently dropped and
    # never reached a guard at all. Same ordering as the two existing
    # whole-payload sites (`_preflight_reserved_transitions`,
    # `_apply_tier3_override_inner`): deciding over the whole payload first is
    # what makes the answer independent of JSON key order.
    _refuse_immutable_journal_fields(affected_table, correction_target.keys())
    # D113 C-5 (iii): the same whole-payload ordering for trades.entry_price.
    _refuse_entry_price_in_payload(affected_table, correction_target.keys())

    field_name = next(iter(correction_target.keys()))

    if revalidate:
        _validate_correction_target(
            conn,
            affected_table=affected_table,
            affected_row_id=affected_row_id,
            correction_target=correction_target,
        )

    pre_value = _read_journal_value(
        conn, affected_table, affected_row_id, field_name,
    )
    target_value = correction_target[field_name]

    _update_journal_field(
        conn, affected_table, affected_row_id, field_name, target_value,
    )
    if affected_table == _AFFECTED_TABLE_FILLS:
        trade_id = _get_fill_trade_id(conn, affected_row_id)
        _recompute_aggregates(conn, trade_id)

    if risk_policy_id is None:
        risk_policy_id = _maybe_get_active_risk_policy_id(conn)

    pre_json = json.dumps({field_name: pre_value}, sort_keys=True, default=str)
    applied_json = json.dumps(
        {field_name: target_value}, sort_keys=True, default=str,
    )
    effective_correction_action = (
        correction_action_override
        if correction_action_override is not None
        else "operator_resolved_ambiguity"
    )
    effective_applied_by = (
        applied_by_override if applied_by_override is not None else "operator"
    )
    effective_resolved_by = (
        resolved_by_override if resolved_by_override is not None else "operator"
    )
    correction = _build_tier2_correction(
        disc=disc,
        correction_action=effective_correction_action,
        correction_choice=choice_code,
        affected_table=affected_table,
        affected_row_id=affected_row_id,
        field_name=field_name,
        pre_correction_value_json=pre_json,
        applied_value_json=applied_json,
        source_canonical_value_json=applied_json,
        correction_reason=operator_reason,
        risk_policy_id=risk_policy_id,
        schwab_api_call_id=schwab_api_call_id,
        correction_set_id=None,
        applied_by=effective_applied_by,
    )
    correction_id = insert_correction(conn, correction)

    _flip_discrepancy_to_resolved_ambiguity(
        conn,
        discrepancy_id=disc.discrepancy_id,
        resolution_reason=operator_reason,
        resolved_by=effective_resolved_by,
    )

    if affected_table == _AFFECTED_TABLE_FILLS:
        conn.execute(
            "UPDATE fills SET reconciliation_status = ? WHERE fill_id = ?",
            ("reconciled_discrepancy_resolved", affected_row_id),
        )
        trade_id = _get_fill_trade_id(conn, affected_row_id)
        _emit_trade_events_correction(
            conn,
            trade_id=trade_id,
            correction_id=correction_id,
            affected_table=affected_table,
            affected_row_id=affected_row_id,
            field_name=field_name,
            pre_value=pre_value,
            applied_value=target_value,
        )

    # D113 R3 (C-1 (B)): the single-field tier-2 write on an ENTRY fill.
    if (
        affected_table == _AFFECTED_TABLE_FILLS
        and _is_entry_fill(conn, affected_row_id)
    ):
        _sync_entry_price_after_entry_fill_write(
            conn,
            trade_id=_get_fill_trade_id(conn, affected_row_id),
            discrepancy_id=disc.discrepancy_id,
            run_id=disc.run_id,
            applied_by=effective_applied_by,
            act_correction_id=correction_id,
        )

    return CorrectionResult(
        correction_id=correction_id,
        affected_table=affected_table,
        affected_row_id=affected_row_id,
        field_name=field_name,
        applied_value_json=applied_json,
        correction_action=effective_correction_action,
        notes=None,
    )


def _handle_multi_field_correction(
    conn: sqlite3.Connection,
    *,
    disc: _DiscrepancyInfo,
    choice_code: str,
    correction_target: Mapping[str, Any],
    operator_reason: str,
    risk_policy_id: int | None,
    schwab_api_call_id: int | None,
    applied_by_override: str | None = None,
    correction_action_override: str | None = None,
    resolved_by_override: str | None = None,
) -> CorrectionResult:
    """Multi-column UPDATE handler — used by operator_truth /
    pick_schwab_record_<N> when the operator's payload carries multiple
    field-value pairs.

    Validator runs ONCE against the merged proposed-updates dict.
    INSERTs ONE correction row whose ``applied_value_json`` carries the
    full merged dict + ``field_name`` is the canonical 'price' anchor
    when present (else first key) for forward-compat with single-field
    queries.

    Phase 12.5 #1 T-1.4 — accepts override kwargs for hybrid-row shape
    parity (F22).
    """
    affected_table, affected_row_id = _resolve_affected_target(disc)

    # PREFLIGHT THE WHOLE PAYLOAD AGAINST THE ORIGINAL, IMMUTABLE ROW, before
    # any write (Codex R13 Major 1). The per-field reservation inside
    # `_update_journal_field` is evaluated against CURRENT state, and this
    # handler applies fields SEQUENTIALLY -- so whether a payload was refused
    # depended on JSON KEY ORDER, which is not a property anything should
    # depend on. The preflight decides once, from the state that existed before
    # the first write, so both orderings get the same answer.
    _preflight_reserved_transitions(
        conn, affected_table, affected_row_id, correction_target,
    )

    _validate_correction_target(
        conn,
        affected_table=affected_table,
        affected_row_id=affected_row_id,
        correction_target=correction_target,
    )

    # Read pre-values for all touched fields.
    pre_values = {
        fname: _read_journal_value(
            conn, affected_table, affected_row_id, fname,
        )
        for fname in correction_target
    }
    pre_json = json.dumps(pre_values, sort_keys=True, default=str)
    applied_json = json.dumps(
        dict(correction_target), sort_keys=True, default=str,
    )

    # UPDATE each column.
    for fname, fvalue in correction_target.items():
        _update_journal_field(
            conn, affected_table, affected_row_id, fname, fvalue,
        )
    if affected_table == _AFFECTED_TABLE_FILLS:
        trade_id = _get_fill_trade_id(conn, affected_row_id)
        _recompute_aggregates(conn, trade_id)

    if risk_policy_id is None:
        risk_policy_id = _maybe_get_active_risk_policy_id(conn)

    # Canonical field_name anchor for downstream queries: prefer 'price'.
    canonical_field = (
        "price" if "price" in correction_target
        else next(iter(correction_target.keys()))
    )

    effective_correction_action = (
        correction_action_override
        if correction_action_override is not None
        else "operator_resolved_ambiguity"
    )
    effective_applied_by = (
        applied_by_override if applied_by_override is not None else "operator"
    )
    effective_resolved_by = (
        resolved_by_override if resolved_by_override is not None else "operator"
    )
    correction = _build_tier2_correction(
        disc=disc,
        correction_action=effective_correction_action,
        correction_choice=choice_code,
        affected_table=affected_table,
        affected_row_id=affected_row_id,
        field_name=canonical_field,
        pre_correction_value_json=pre_json,
        applied_value_json=applied_json,
        source_canonical_value_json=applied_json,
        correction_reason=operator_reason,
        risk_policy_id=risk_policy_id,
        schwab_api_call_id=schwab_api_call_id,
        correction_set_id=None,
        applied_by=effective_applied_by,
    )
    correction_id = insert_correction(conn, correction)

    _flip_discrepancy_to_resolved_ambiguity(
        conn,
        discrepancy_id=disc.discrepancy_id,
        resolution_reason=operator_reason,
        resolved_by=effective_resolved_by,
    )

    if affected_table == _AFFECTED_TABLE_FILLS:
        conn.execute(
            "UPDATE fills SET reconciliation_status = ? WHERE fill_id = ?",
            ("reconciled_discrepancy_resolved", affected_row_id),
        )
        trade_id = _get_fill_trade_id(conn, affected_row_id)
        _emit_trade_events_correction(
            conn,
            trade_id=trade_id,
            correction_id=correction_id,
            affected_table=affected_table,
            affected_row_id=affected_row_id,
            field_name=canonical_field,
            pre_value=pre_values.get(canonical_field),
            applied_value=correction_target.get(canonical_field),
        )

    # D113 R4 (C-1 (B)): the multi-field tier-2 write on an ENTRY fill.
    if (
        affected_table == _AFFECTED_TABLE_FILLS
        and _is_entry_fill(conn, affected_row_id)
    ):
        _sync_entry_price_after_entry_fill_write(
            conn,
            trade_id=_get_fill_trade_id(conn, affected_row_id),
            discrepancy_id=disc.discrepancy_id,
            run_id=disc.run_id,
            applied_by=effective_applied_by,
            act_correction_id=correction_id,
        )

    return CorrectionResult(
        correction_id=correction_id,
        affected_table=affected_table,
        affected_row_id=affected_row_id,
        field_name=canonical_field,
        applied_value_json=applied_json,
        correction_action=effective_correction_action,
        notes=None,
    )


# ---------------------------------------------------------------------------
# Per-(kind, choice_code) handlers — small, focused functions.
# ---------------------------------------------------------------------------


def _handle_keep_journal_as_is(
    conn, *, disc, choice_code, operator_custom_payload,
    operator_reason, risk_policy_id, schwab_api_call_id,
    applied_by_override=None, correction_action_override=None,
    resolved_by_override=None,
):
    return _handle_no_mutation_audit(
        conn, disc=disc, choice_code=choice_code,
        operator_reason=operator_reason,
        risk_policy_id=risk_policy_id,
        schwab_api_call_id=schwab_api_call_id,
        applied_by_override=applied_by_override,
        correction_action_override=correction_action_override,
        resolved_by_override=resolved_by_override,
    )


def _handle_consolidate_using_operator_vwap(
    conn, *, disc, choice_code, operator_custom_payload,
    operator_reason, risk_policy_id, schwab_api_call_id,
    applied_by_override=None, correction_action_override=None,
    resolved_by_override=None,
):
    payload = _require_custom_value(operator_custom_payload, choice_code)
    if not isinstance(payload, Mapping) or "price" not in payload:
        raise ValueError(
            f"choice {choice_code!r} requires --custom-value with a "
            f"dict containing 'price'; got {payload!r}"
        )
    return _handle_single_field_correction(
        conn, disc=disc, choice_code=choice_code,
        correction_target={"price": payload["price"]},
        operator_reason=operator_reason,
        risk_policy_id=risk_policy_id,
        schwab_api_call_id=schwab_api_call_id,
        applied_by_override=applied_by_override,
        correction_action_override=correction_action_override,
        resolved_by_override=resolved_by_override,
    )


def _handle_split_into_partials(
    conn, *, disc, choice_code, operator_custom_payload,
    operator_reason, risk_policy_id, schwab_api_call_id,
    applied_by_override=None, correction_action_override=None,
    resolved_by_override=None,
):
    """spec §6.2.1 split_into_partials — DELETE consolidated fill, INSERT
    N partial fills, write N+1 correction rows under one correction_set_id.

    Per spec §3.1.1 anchor-self-reference pattern: anchor (delete) row's
    correction_set_id = its own correction_id; the N insert rows share
    that correction_set_id.

    Phase 12.5 #1 T-1.4 — when the auto-redirect override triple is
    threaded in, ALL N+1 correction rows + the parent discrepancy carry
    the hybrid (auto_applied / auto / auto_tier1_multi_leg) shape per
    F15 invariant. Legacy default (no overrides) preserves byte-for-byte
    operator-shape behavior per F3.
    """
    # THE ENTRY-DATE COUPLING INVARIANT, second enforcement leg, completed
    # (item-5, Codex R11). This handler DELETES the bound fill and INSERTs
    # replacements carrying operator-supplied `fill_datetime` values, bypassing
    # `_update_journal_field` and therefore its reserved-column refusal. On an
    # `action='entry'` fill that is a coupled write in disguise: the
    # replacements keep `action='entry'`, so the AUTHORITATIVE entry fill's
    # date moves while `trades.entry_date` and the `watchlist_archive` row stay
    # where they were -- and splitting a later scale-in can introduce an
    # EARLIER partial that becomes authoritative, with the same effect.
    #
    # The barrier keyed on an existing multi-row correction could not see this:
    # it permits the operation outright when no correction row exists, which is
    # the ordinary case. Keyed on the ROW'S ACTION instead, matching the column
    # reservation, so the rule is the same shape in both enforcement legs and
    # holds from a standing start.
    payload = _require_custom_value(operator_custom_payload, choice_code)
    if not isinstance(payload, Sequence) or isinstance(payload, (str, bytes)):
        raise ValueError(
            f"choice {choice_code!r} requires --custom-value with a "
            f"list of partial-fill dicts; got {type(payload).__name__}"
        )
    parsed_partials: list[dict[str, Any]] = []
    for i, item in enumerate(payload):
        if not isinstance(item, Mapping):
            raise ValueError(
                f"choice {choice_code!r} partial #{i + 1}: must be a "
                f"dict with keys {{qty, price, fill_datetime}}; got "
                f"{type(item).__name__}"
            )
        for k in ("qty", "price", "fill_datetime"):
            if k not in item:
                raise ValueError(
                    f"choice {choice_code!r} partial #{i + 1}: missing "
                    f"required key {k!r}"
                )
        if not isinstance(item["qty"], (int, float)) or item["qty"] <= 0:
            raise ValueError(
                f"choice {choice_code!r} partial #{i + 1}: qty must be "
                f"positive numeric; got {item['qty']!r}"
            )
        if not isinstance(item["price"], (int, float)) or item["price"] <= 0:
            raise ValueError(
                f"choice {choice_code!r} partial #{i + 1}: price must "
                f"be positive numeric; got {item['price']!r}"
            )
        if not math.isfinite(float(item["qty"])) or not math.isfinite(
            float(item["price"])
        ):
            raise ValueError(
                f"choice {choice_code!r} partial #{i + 1}: qty + price "
                f"must be finite; got qty={item['qty']!r} "
                f"price={item['price']!r}"
            )
        parsed_partials.append(
            {
                "qty": float(item["qty"]),
                "price": float(item["price"]),
                "fill_datetime": str(item["fill_datetime"]),
            }
        )

    if disc.fill_id is None:
        raise ValueError(
            f"split_into_partials requires discrepancy.fill_id to be set; "
            f"discrepancy_id={disc.discrepancy_id} has fill_id IS NULL"
        )

    _refuse_entry_fill_split_that_moves_the_date(conn, disc, parsed_partials)
    original_fill_id = int(disc.fill_id)

    # Read the original fill to (a) sanity-check quantity sum + (b)
    # capture the trade_id + (c) preserve the original payload for the
    # deletion-sentinel audit row.
    #
    # 22-A task 11a (plan S2.4a, review 22A-R3-02): ``fill_origin`` and
    # ``schwab_source_value_json`` are read HERE and carried onto every
    # replacement below. A partial of a Schwab fill is still a Schwab fill --
    # and 22-A establishes CONSUMPTION of an accepted broker order by scanning
    # entry-fill envelopes for that order id, so stripping the envelope here
    # DESTROYS the evidence and lets the same accepted order be admitted for a
    # second trade. Forward-only: rows already rebuilt without it are already
    # blind, which is why rung 7 (``consumption_evidence_unavailable``) still
    # refuses where the envelope is missing on a reconciled-resolved fill.
    orig_row = conn.execute(
        "SELECT fill_id, trade_id, fill_datetime, action, quantity, price, "
        "reason, rule_based, fees, manual_entry_confidence, "
        "reconciliation_status, tos_match_id, "
        "fill_origin, schwab_source_value_json, auto_fill_audit_at "
        "FROM fills WHERE fill_id = ?",
        (original_fill_id,),
    ).fetchone()
    if orig_row is None:
        raise ValueError(
            f"original fill_id={original_fill_id} not found for "
            f"split_into_partials handler"
        )
    original_payload = {
        "fill_id": orig_row[0],
        "trade_id": orig_row[1],
        "fill_datetime": orig_row[2],
        "action": orig_row[3],
        "quantity": orig_row[4],
        "price": orig_row[5],
    }
    trade_id = int(orig_row[1])
    original_action = str(orig_row[3])
    orig_quantity = float(orig_row[4])
    # 22-A task 11a -- the identity columns carried onto every replacement.
    original_fill_origin = str(orig_row[12])
    original_schwab_envelope_json = orig_row[13]
    original_auto_fill_audit_at = orig_row[14]

    partials_qty_sum = sum(p["qty"] for p in parsed_partials)
    qty_tolerance = 1e-6
    if abs(partials_qty_sum - orig_quantity) > qty_tolerance:
        raise ValueError(
            f"split_into_partials: partial-fill quantities sum to "
            f"{partials_qty_sum} which does not match original fill "
            f"quantity {orig_quantity} (tolerance {qty_tolerance})"
        )

    if risk_policy_id is None:
        risk_policy_id = _maybe_get_active_risk_policy_id(conn)

    pre_json = json.dumps(original_payload, sort_keys=True, default=str)

    # T-1.4 — compute effective override values ONCE; applied uniformly
    # to ALL N+1 correction rows + the parent discrepancy flip per F15.
    effective_correction_action = (
        correction_action_override
        if correction_action_override is not None
        else "operator_resolved_ambiguity"
    )
    effective_applied_by = (
        applied_by_override if applied_by_override is not None else "operator"
    )
    effective_resolved_by = (
        resolved_by_override if resolved_by_override is not None else "operator"
    )

    # Step 1: DELETE the consolidated fill + recompute aggregates ONCE.
    conn.execute("DELETE FROM fills WHERE fill_id = ?", (original_fill_id,))
    _recompute_aggregates(conn, trade_id)

    # Step 2: INSERT anchor (deletion-sentinel) correction row.
    anchor_correction = _build_tier2_correction(
        disc=disc,
        correction_action=effective_correction_action,
        correction_choice=choice_code,
        affected_table=_AFFECTED_TABLE_FILLS,
        affected_row_id=original_fill_id,
        field_name="__delete__",
        pre_correction_value_json=pre_json,
        applied_value_json=json.dumps(
            {"deleted": True}, sort_keys=True, default=str,
        ),
        source_canonical_value_json=None,
        correction_reason=operator_reason,
        risk_policy_id=risk_policy_id,
        schwab_api_call_id=schwab_api_call_id,
        correction_set_id=None,  # set in step 2.5 (self-reference)
        applied_by=effective_applied_by,
    )
    anchor_id = insert_correction(conn, anchor_correction)
    # Step 2.5: UPDATE anchor's correction_set_id to itself.
    conn.execute(
        "UPDATE reconciliation_corrections SET correction_set_id = ? "
        "WHERE correction_id = ?",
        (anchor_id, anchor_id),
    )

    # Step 3: INSERT N partial fills via the existing shipped helper
    # (which recomputes aggregates internally; cost is N × O(N) on
    # current_size but N is small in V1 + sub-millisecond cost).
    from swing.data.models import Fill

    inserted_fill_ids: list[int] = []
    for partial in parsed_partials:
        new_fill = Fill(
            fill_id=None,
            trade_id=trade_id,
            fill_datetime=partial["fill_datetime"],
            # Codex R2 Critical #1 fix — PRESERVE the original fill's
            # action (entry / exit / trim / stop) so close-fill
            # discrepancies (parent ``action='exit'``) do NOT silently
            # convert their N partials to ``'entry'`` rows. The
            # classifier's ``_classify_unmatched_fill_shared`` is shared
            # between ``unmatched_open_fill`` AND ``unmatched_close_fill``
            # per Sub-bundle C.B; both branches reach this handler.
            action=original_action,
            quantity=partial["qty"],
            price=partial["price"],
            reason=None,
            rule_based=None,
            fees=None,
            manual_entry_confidence=None,
            reconciliation_status="reconciled_discrepancy_resolved",
            tos_match_id=None,
            # 22-A task 11a: a partial of a Schwab fill is still a Schwab
            # fill. Preserving these three keeps the broker order id visible
            # to 22-A's order-linked consumption scan (plan S2.4a fix 1).
            fill_origin=original_fill_origin,
            schwab_source_value_json=original_schwab_envelope_json,
            auto_fill_audit_at=original_auto_fill_audit_at,
        )
        # Suppress the per-fill action trade_event — the correction
        # event is emitted separately below as
        # 'reconciliation_auto_correct' (single audit-event-per-
        # corrected-row).
        new_fid = insert_fill_with_event(
            conn, new_fill,
            event_ts=partial["fill_datetime"],
            rationale=None,
            emit_event=False,
        )
        inserted_fill_ids.append(int(new_fid))

    # Step 4: INSERT N insertion-sentinel correction rows under the same
    # correction_set_id.
    for new_fid, partial in zip(
        inserted_fill_ids, parsed_partials, strict=True,
    ):
        insert_payload_json = json.dumps(
            {
                "fill_id": new_fid,
                "trade_id": trade_id,
                "fill_datetime": partial["fill_datetime"],
                # Codex R2 Critical #1 fix — mirror the original fill's
                # action in the audit-row payload as well (see fix at
                # the partial-fill construction above).
                "action": original_action,
                "quantity": partial["qty"],
                "price": partial["price"],
            },
            sort_keys=True, default=str,
        )
        sub_correction = _build_tier2_correction(
            disc=disc,
            correction_action=effective_correction_action,
            correction_choice=choice_code,
            affected_table=_AFFECTED_TABLE_FILLS,
            affected_row_id=new_fid,
            field_name="__insert__",
            pre_correction_value_json=json.dumps(
                {"existed_before": False}, sort_keys=True, default=str,
            ),
            applied_value_json=insert_payload_json,
            source_canonical_value_json=insert_payload_json,
            correction_reason=operator_reason,
            risk_policy_id=risk_policy_id,
            schwab_api_call_id=schwab_api_call_id,
            correction_set_id=anchor_id,
            applied_by=effective_applied_by,
        )
        sub_id = insert_correction(conn, sub_correction)

        # spec §9.3: one trade_event per RESULTING fill.
        _emit_trade_events_correction(
            conn,
            trade_id=trade_id,
            correction_id=sub_id,
            affected_table=_AFFECTED_TABLE_FILLS,
            affected_row_id=new_fid,
            field_name="__insert__",
            pre_value=None,
            applied_value=insert_payload_json,
        )

    # Step 5: flip discrepancy to operator_resolved_ambiguity.
    _flip_discrepancy_to_resolved_ambiguity(
        conn,
        discrepancy_id=disc.discrepancy_id,
        resolution_reason=operator_reason,
        resolved_by=effective_resolved_by,
    )

    # D113 R5 (C-1 (B); R1-01): splitting an ENTRY fill replaces it with N
    # entry fills whose VWAP is the new basis. The split's act IS the anchor
    # (the row this call returns); the N sub rows are its members. Under the
    # multi-leg auto-redirect `effective_applied_by` is 'auto'.
    if original_action == "entry":
        _sync_entry_price_after_entry_fill_write(
            conn,
            trade_id=trade_id,
            discrepancy_id=disc.discrepancy_id,
            run_id=disc.run_id,
            applied_by=effective_applied_by,
            act_correction_id=anchor_id,
        )

    return CorrectionResult(
        correction_id=anchor_id,
        affected_table=_AFFECTED_TABLE_FILLS,
        affected_row_id=original_fill_id,
        field_name="__delete__",
        applied_value_json=anchor_correction.applied_value_json,
        correction_action=effective_correction_action,
        notes=f"split into {len(inserted_fill_ids)} partial fills",
    )


def _handle_custom_audit_only(
    conn, *, disc, choice_code, operator_custom_payload,
    operator_reason, risk_policy_id, schwab_api_call_id,
    applied_by_override=None, correction_action_override=None,
    resolved_by_override=None,
):
    """V1 LOCK (Codex R2 Major #5): the ``custom`` choice is audit-only;
    no journal mutation regardless of payload shape. Spec §6.2.1
    earmarks V2 widening for operator-defined transformations.
    """
    # Validate the payload is present even though we don't mutate from it.
    payload = _require_custom_value(operator_custom_payload, choice_code)
    operator_intent = ""
    if isinstance(payload, Mapping):
        operator_intent = str(payload.get("operator_intent", ""))
    suffix = (
        f"operator_intent={operator_intent}"
        if operator_intent else
        "operator-supplied payload (V1 audit-only)"
    )
    return _handle_no_mutation_audit(
        conn, disc=disc, choice_code=choice_code,
        operator_reason=operator_reason,
        risk_policy_id=risk_policy_id,
        schwab_api_call_id=schwab_api_call_id,
        correction_reason_suffix=suffix,
        applied_by_override=applied_by_override,
        correction_action_override=correction_action_override,
        resolved_by_override=resolved_by_override,
    )


def _handle_mark_unmatched(
    conn, *, disc, choice_code, operator_custom_payload,
    operator_reason, risk_policy_id, schwab_api_call_id,
    applied_by_override=None, correction_action_override=None,
    resolved_by_override=None,
):
    return _handle_no_mutation_audit(
        conn, disc=disc, choice_code=choice_code,
        operator_reason=operator_reason,
        risk_policy_id=risk_policy_id,
        schwab_api_call_id=schwab_api_call_id,
        applied_by_override=applied_by_override,
        correction_action_override=correction_action_override,
        resolved_by_override=resolved_by_override,
    )


def _handle_acknowledge(
    conn, *, disc, choice_code, operator_custom_payload,
    operator_reason, risk_policy_id, schwab_api_call_id,
    applied_by_override=None, correction_action_override=None,
    resolved_by_override=None,
):
    return _handle_no_mutation_audit(
        conn, disc=disc, choice_code=choice_code,
        operator_reason=operator_reason,
        risk_policy_id=risk_policy_id,
        schwab_api_call_id=schwab_api_call_id,
        applied_by_override=applied_by_override,
        correction_action_override=correction_action_override,
        resolved_by_override=resolved_by_override,
    )


def _handle_operator_truth(
    conn, *, disc, choice_code, operator_custom_payload,
    operator_reason, risk_policy_id, schwab_api_call_id,
    applied_by_override=None, correction_action_override=None,
    resolved_by_override=None,
):
    payload = _require_custom_value(operator_custom_payload, choice_code)
    if not isinstance(payload, Mapping):
        raise ValueError(
            f"choice {choice_code!r} requires --custom-value with a dict; "
            f"got {type(payload).__name__}"
        )
    return _handle_multi_field_correction(
        conn, disc=disc, choice_code=choice_code,
        correction_target=dict(payload),
        operator_reason=operator_reason,
        risk_policy_id=risk_policy_id,
        schwab_api_call_id=schwab_api_call_id,
        applied_by_override=applied_by_override,
        correction_action_override=correction_action_override,
        resolved_by_override=resolved_by_override,
    )


def _handle_operator_alternative(
    conn, *, disc, choice_code, operator_custom_payload,
    operator_reason, risk_policy_id, schwab_api_call_id,
    applied_by_override=None, correction_action_override=None,
    resolved_by_override=None,
):
    payload = _require_custom_value(operator_custom_payload, choice_code)
    if not isinstance(payload, Mapping):
        raise ValueError(
            f"choice {choice_code!r} requires --custom-value with a dict; "
            f"got {type(payload).__name__}"
        )
    return _handle_single_field_correction(
        conn, disc=disc, choice_code=choice_code,
        correction_target=dict(payload),
        operator_reason=operator_reason,
        risk_policy_id=risk_policy_id,
        schwab_api_call_id=schwab_api_call_id,
        applied_by_override=applied_by_override,
        correction_action_override=correction_action_override,
        resolved_by_override=resolved_by_override,
    )


def _handle_pick_schwab_record_n(
    conn, *, disc, choice_code, operator_custom_payload,
    operator_reason, risk_policy_id, schwab_api_call_id,
    applied_by_override=None, correction_action_override=None,
    resolved_by_override=None,
):
    """Parametric handler — dispatched via prefix-match in _resolve_handler_key.

    Parses the N suffix from choice_code; surfaces a clear error when
    the suffix is non-numeric. Validates payload presence + then
    delegates to ``_handle_multi_field_correction`` for the actual
    UPDATE (since operator supplies the execution-level field-values
    per Codex R7 Major #2 lock).
    """
    suffix = choice_code[len(_PICK_SCHWAB_RECORD_PREFIX):]
    try:
        n = int(suffix)
    except (TypeError, ValueError):
        raise ValueError(
            f"choice {choice_code!r}: pick_schwab_record_<N> requires "
            f"an integer N suffix; got {suffix!r}"
        ) from None
    if n < 1:
        raise ValueError(
            f"choice {choice_code!r}: N must be >= 1; got {n}"
        )
    payload = _require_custom_value(operator_custom_payload, choice_code)
    if not isinstance(payload, Mapping):
        raise ValueError(
            f"choice {choice_code!r} requires --custom-value with a dict "
            f"of operator-supplied execution-level field values; got "
            f"{type(payload).__name__}"
        )
    return _handle_multi_field_correction(
        conn, disc=disc, choice_code=choice_code,
        correction_target=dict(payload),
        operator_reason=operator_reason,
        risk_policy_id=risk_policy_id,
        schwab_api_call_id=schwab_api_call_id,
        applied_by_override=applied_by_override,
        correction_action_override=correction_action_override,
        resolved_by_override=resolved_by_override,
    )


# Registry — 17 exact-key entries + 1 parametric-prefix entry.
_TIER2_HANDLERS: dict[tuple[str, str], Callable[..., CorrectionResult]] = {
    ("multi_partial_vs_consolidated", "keep_journal_as_is"):
        _handle_keep_journal_as_is,
    ("multi_partial_vs_consolidated", "consolidate_using_operator_vwap"):
        _handle_consolidate_using_operator_vwap,
    ("multi_partial_vs_consolidated", "split_into_partials"):
        _handle_split_into_partials,
    ("multi_partial_vs_consolidated", "custom"):
        _handle_custom_audit_only,
    ("multi_match_within_window", _PICK_SCHWAB_RECORD_PREFIX):
        _handle_pick_schwab_record_n,
    ("multi_match_within_window", "mark_unmatched"):
        _handle_mark_unmatched,
    ("multi_match_within_window", "custom"):
        _handle_custom_audit_only,
    ("unknown_schwab_subtype", "acknowledge"):
        _handle_acknowledge,
    ("unknown_schwab_subtype", "operator_truth"):
        _handle_operator_truth,
    ("unknown_schwab_subtype", "custom"):
        _handle_custom_audit_only,
    ("field_shape_incompatible", "acknowledge"):
        _handle_acknowledge,
    ("field_shape_incompatible", "custom"):
        _handle_custom_audit_only,
    ("schwab_returned_no_match", "mark_unmatched"):
        _handle_mark_unmatched,
    ("schwab_returned_no_match", "operator_truth"):
        _handle_operator_truth,
    ("validator_rejected", "acknowledge"):
        _handle_acknowledge,
    ("validator_rejected", "operator_alternative"):
        _handle_operator_alternative,
    ("unsupported", "operator_truth"):
        _handle_operator_truth,
    ("unsupported", "acknowledge"):
        _handle_acknowledge,
}

# Handlers that delegate STRAIGHT to `_handle_no_mutation_audit` and write no
# journal column. Enumerated explicitly (not inferred) and pinned by a test
# asserting every OTHER registered handler reaches a journal writer, so the
# classification cannot silently rot as handlers are added.
_AUDIT_ONLY_TIER2_HANDLERS: frozenset = frozenset({
    _handle_keep_journal_as_is,
    _handle_custom_audit_only,
    _handle_mark_unmatched,
    _handle_acknowledge,
})
