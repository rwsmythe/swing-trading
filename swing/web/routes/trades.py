"""Phase 3b trade-action routes. Starts with sizing-hint; entry/exit/stop
endpoints are added in later tasks. All write endpoints require HX-Request
under strict OriginGuard (spec §3.3)."""
from __future__ import annotations

import html
import logging
import sqlite3
from datetime import datetime, timedelta

from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from markupsafe import Markup

from swing.config_overrides import apply_overrides
from swing.data.db import connect
from swing.data.repos.cash import list_cash
from swing.data.repos.fills import list_fills_for_trade
from swing.data.repos.trades import get_trade, list_open_trades
from swing.recommendations.hypothesis_prefill import (
    DECISION_NIGHTS_UNAVAILABLE_TEXT,
)
from swing.recommendations.sizing import SizingResult
from swing.trades.entry import (
    DecisionNightRefusedError,
    DuplicateOpenPositionError,
    EntryInputDomainError,
    EntryRationale,
    EntryRequest,
    HardCapError,
    MissingPreTradeFieldsException,
    PatternEvaluationAnchorError,
    SoftWarnError,
    ascii_safe,
    log_contained,
    log_contained_note,
    record_entry,
    safe_text,
)
from swing.trades.equity import current_equity
from swing.trades.exit import (
    ExitReason,
    ExitRequest,
    check_exit_preconditions,
    record_exit,
    recorded_exit_identities,
)
from swing.trades.exit_auto_fill import (
    _EXIT_DATE_SOURCE_VALUES,
    ExitRecordFlag,
    anonymous_fill_matches,
    derives_from,
    exit_record_flags,
)
from swing.trades.latched_origin import (
    ENVELOPE_REFUSED,
    canonical_envelope_identity,
)
from swing.trades.origin import ENTRY_NIGHT_ARMS, EntryPath
from swing.trades.stop_adjust import (
    StopAdjustRationale,
    StopAdjustRequest,
    StopRegressionError,
    adjust_stop,
)
from swing.web.routes import append_close_notice, close_after_commit
from swing.web.trade_charts import render_trade_window_position_svg
from swing.web.view_models.dashboard import build_dashboard
from swing.web.view_models.open_positions_row import (
    build_open_positions_expanded,
    build_open_positions_row,
)
from swing.web.view_models.trades import (
    _coerce_origin,
    build_entry_form_vm,
    build_exit_form_vm,
    build_stop_form_vm,
    build_trade_detail_vm,
)

log = logging.getLogger(__name__)
router = APIRouter()

# Phase 7 Sub-C C.7 — active-trade lifecycle states (entered/managing/
# partial_exited). Used by route-level preconditions for write/management
# endpoints (exit_post, stop_post, cancel, open_position_row). Mirrors
# `_ACTIVE_STATES_SQL` in repos/trades.py and the same-named tuples in
# swing/web/view_models/trades.py + open_positions_row.py.
_ACTIVE_STATES = ("entered", "managing", "partial_exited")


def _parse_optional_float(raw: str | None) -> float | None:
    if raw is None or raw.strip() == "":
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def _validate_rationale(
    rationale: str, notes: str | None, rationale_enum,
) -> str | None:
    """Tranche B-ops T4/T5: shared rationale validator.

    Returns an error message when invalid, or ``None`` when valid. Used by
    the entry and stop-adjust POST routes to enforce closed-taxonomy
    rationale values and the ``other`` → ``notes`` required coupling.
    """
    try:
        value = rationale_enum(rationale)
    except ValueError:
        valid = ", ".join(r.value for r in rationale_enum)
        return f"Invalid rationale: {rationale!r}. Choose one of: {valid}."
    if value.value == "other" and not (notes and notes.strip()):
        return "Notes are required when rationale = Other."
    return None


def _rerender_stop_form_with_error(
    *, request: Request, templates, cfg, trade_id: int,
    new_stop: float, rationale: str, notes: str | None,
    error_message: str,
) -> HTMLResponse:
    """T7: re-render trade_stop_form with preservation fields + banner at 400.

    Preservation mirrors TradeEntryFormVM's duplicate-re-render pattern:
    typed ``new_stop`` echoes back via ``new_stop_input``; submitted
    ``rationale`` and ``notes`` pre-select/populate their inputs on the
    re-render. ``force`` is deliberately NOT preserved — spec §5 requires
    the operator to tick the Force checkbox each time they want to submit
    a regression-intentional stop, so the rerender path discards the
    submitted force value.
    """
    from dataclasses import replace as dc_replace
    vm = build_stop_form_vm(trade_id=trade_id, cfg=cfg)
    if vm is not None:
        vm = dc_replace(
            vm,
            new_stop_input=new_stop,
            rationale=rationale,
            notes=notes or "",
        )
        return templates.TemplateResponse(
            request, "partials/trade_stop_form.html.j2",
            {"vm": vm, "error_message": error_message},
            status_code=400,
        )
    return templates.TemplateResponse(
        request, "partials/trade_form_error.html.j2",
        {"error_message": error_message},
        status_code=400,
    )


def _emit_sector_tamper_audit(
    *,
    cfg,
    ticker: str,
    cached_sector: str,
    cached_industry: str,
    form_sector: str,
    form_industry: str,
    cand_session_iso: str,
    run_session_iso: str,
    field_name: str,
) -> int:
    """Phase 9 Sub-bundle D Task D.2 — emit ad-hoc system_audit
    reconciliation_run + sector_tamper discrepancy on tamper rejection.

    Owns its own connection + ``with conn:`` deferred transaction
    (plan §A.4.1: SEPARATE TRANSACTION from any entry-POST tx — entry
    POST is rejected and never commits its own tx). Uses Bundle B's repo
    entry points (``insert_run`` + ``insert_discrepancy`` +
    ``update_run_completed``) directly per plan §A.4 + Sub-bundle B
    return report §10 #1 — does NOT route through Bundle B's
    ``run_tos_reconciliation`` service (which is ``source='tos_csv'``
    only).

    Returns the inserted ``discrepancy_id`` for test plumbing.

    Spec §3.3.1 ``sector_tamper`` JSON shapes:
      expected = {"sector": cached_sector, "industry": cached_industry,
                  "session": cand_session_iso}     # cached candidate anchor
      actual   = {"sector": form_sector, "industry": form_industry}

    Plan §A.4.1: reconciliation_run row's ``period_{start,end}`` =
    ``run_session_iso`` (today's ``action_session_for_run(now())``) —
    describes WHEN the audit happened. Distinct from
    ``cand_session_iso`` which is the cached candidate's
    ``eval_run.action_session_date`` (i.e., the session anchor for the
    data the operator saw at form-render time). The two MAY differ when
    the form was rendered before today's pipeline run completed (Codex
    R1 Major #1 anchor-alignment fix).

    ``MATERIAL_BY_TYPE['sector_tamper'] = 0`` per spec §3.3.2 V1
    advisory; V2 elevates when sector-concentration becomes a hard
    gate. The lookup is authoritative per Bundle B Codex R1 M#2 —
    DO NOT hand-set inline.
    """
    import json as _json

    from swing.data.datetime_helpers import now_ms
    from swing.data.repos.reconciliation import (
        insert_discrepancy,
        insert_run,
        update_run_completed,
    )
    from swing.trades.reconciliation import MATERIAL_BY_TYPE

    expected_value_json = _json.dumps(
        {
            "sector": cached_sector,
            "industry": cached_industry,
            "session": cand_session_iso,
        },
        separators=(",", ":"),
    )
    actual_value_json = _json.dumps(
        {"sector": form_sector, "industry": form_industry},
        separators=(",", ":"),
    )
    started_ts = now_ms()
    conn = connect(cfg.paths.db_path)
    try:
        with conn:
            run_id = insert_run(
                conn,
                source="system_audit",
                started_ts=started_ts,
                state="running",
                period_start=run_session_iso,
                period_end=run_session_iso,
            )
            disc_id = insert_discrepancy(
                conn,
                run_id=run_id,
                discrepancy_type="sector_tamper",
                field_name=field_name,
                material_to_review=MATERIAL_BY_TYPE["sector_tamper"],
                created_at=started_ts,
                ticker=ticker,
                expected_value_json=expected_value_json,
                actual_value_json=actual_value_json,
            )
            update_run_completed(
                conn,
                run_id=run_id,
                finished_ts=now_ms(),
                discrepancies_count=1,
                unresolved_discrepancies_count=1,
            )
    finally:
        conn.close()
    return disc_id


def _as_exact_text_tuple(value) -> tuple[str, ...]:
    """Any CLAIMED sequence of warnings -> an EXACT tuple of EXACT ASCII str.

    **TOTALITY BEGINS AT THE BOUNDARY** (Codex A3R4-04).
    `post_commit_warnings` is a plain dataclass field on a PUBLIC result
    object, so its annotation constrains nothing: a `tuple` SUBCLASS can raise
    from `__iter__` or `__bool__` and defeat every helper downstream that is
    documented as unable to raise.  `record_entry` itself builds exact tuples
    of exact strings -- that is a SERVICE-level prevention, not a
    schema-level one, and it does not bind a caller constructing an
    `EntryResult` directly, which the dataclass permits.
    """
    # **A `str` IS ONE WARNING, NOT ONE PER CHARACTER** (Codex A3R5-04). A
    # string is iterable, so the generic `list(value)` below shredded an
    # accidentally-assigned `post_commit_warnings="do not retry"` into
    # thirteen warnings -- under this very helper's own premise that the
    # public field is runtime-unconstrained.
    if isinstance(value, str):
        return (ascii_safe(value),)
    try:
        items = (list(tuple.__iter__(value)) if type(value) is tuple
                 else list(value))
    except BaseException:  # noqa: BLE001 -- the CLASS
        return ("<the post-commit warnings could not be read>",)
    return tuple(
        ascii_safe(item) if type(item) is str else ascii_safe(safe_text(item))
        for item in items)


def _post_commit_warnings(result, close_error_text,
                          close_log_error_text=None) -> tuple[str, ...]:
    """The durable-entry warnings, ASCII-coerced, plus the contained close.

    TOTAL BY CONSTRUCTION: `ascii_safe` and `safe_text` cannot raise, tuple
    concatenation on strings cannot fail, and `trade_id` is an int.  It is a
    function rather than three inline statements so that nothing at all sits
    between the connection `finally` and the guarded refresh region, and so
    the guard's own `except` branch can rebuild the identical list.

    **THE WORDING IS OBSERVATION-ONLY**: it says the close RAISED, never that
    the connection "could not be closed".  Because the guard catches
    asynchronous `BaseException`, `close()` can TAKE EFFECT and then raise as
    control returns -- the same after-effect fallacy this project already
    corrected for rollback messages in `swing/trades/entry.py` and
    `swing/trades/cohort_provenance_correction.py`.  A cleanup warning that is
    WRONG about the state teaches an operator to distrust the right ones.

    THE COERCION IS NOT COSMETIC, AND THE REASON IS NOT THE ONE THIS
    DOCSTRING USED TO GIVE (Codex A3R3-07).  It said `record_entry` builds
    its warning strings with a raw `{exc!r}`; this arc replaced BOTH of those
    sites with `safe_text`, so that sentence became false the moment it
    shipped -- a comment that reads true while being false, which is a
    named gotcha in this codebase.  The live reason is that
    `post_commit_warnings` is a plain dataclass field on a PUBLIC result
    object: nothing constrains what a caller puts in it, `html.escape`
    PRESERVES a lone surrogate (measured), and `HTMLResponse` then raises
    `UnicodeEncodeError` encoding the body -- outside every guard here.
    """
    warnings = _as_exact_text_tuple(result.post_commit_warnings)
    if close_error_text is not None:
        warnings = warnings + (
            f"the entry is DURABLE (trade {result.trade_id}) and CLOSING the "
            f"database connection afterwards RAISED "
            f"({close_error_text}); the ledger is unaffected.",)
    # **THE CLOSE FAILURE'S OWN ERROR LOG IS SURFACED TOO** (Codex A3-AR-05).
    # The close-failure path reaches the SUCCESS branch when the refresh
    # works, and that branch emitted no ERROR record at all -- so the declared
    # limitation "the ERROR log is the only durable trace" was FALSE for a
    # reachable degraded outcome: there was no durable trace whatsoever.
    if close_log_error_text is not None:
        warnings = warnings + (
            f"the ERROR log for the close failure above could not be emitted "
            f"cleanly -- a logging handler RAISED "
            f"({close_log_error_text}). Some sinks may have received "
            f"the record and some may not; the ledger is unaffected.",)
    return warnings


def _exit_recorded_degraded_html(trade_id: int, failure_text: str, *,
                                 log_error_text: str | None) -> str:
    """22-F C1-26: the exit POST's degraded-success response.

    **THIS FUNCTION MAY NOT RAISE** -- it runs after a durable exit, and a
    guard that rendered a template to build its fallback would re-introduce
    the exposure one layer in. So: a literal, every interpolated value ASCII
    (`safe_text`) and escaped. It replaces the form's own row (the form
    targets `closest tr`), so the operator reads it where he submitted.
    """
    parts = [
        f'<tr id="open-position-{int(trade_id)}"><td colspan="99">'
        f'<div class="banner banner-degraded" role="alert">'
        f'<strong>Trade #{int(trade_id)}: the exit IS recorded.</strong> '
        f'The page could not be refreshed ({html.escape(failure_text)}). '
        f'Do NOT record this exit again. Reload the page.'
    ]
    if log_error_text is not None:
        parts.append(
            f' The ERROR log for this failure could not be emitted cleanly '
            f'-- a logging handler RAISED ({html.escape(log_error_text)}); '
            f'the ledger is unaffected.')
    parts.append('</div></td></tr>')
    return "".join(parts)


def _entry_notice_html(templates, request, *, trade_id: int,
                       warnings: tuple[str, ...],
                       render_failure: str | None) -> str:
    """The durable-entry notice, as an OOB chunk.

    **THIS FUNCTION MAY NOT RAISE.**  It runs on the path that has just
    confirmed a durable money-bearing row, and a guard that produces its
    degraded response BY RENDERING A TEMPLATE re-introduces the exposure one
    layer in: if the template machinery is what failed, the guard raises, the
    app-wide handler renders a `banner-degraded` alert into the form's own row
    at 500, and the operator reads a durable entry as a refusal.

    THE FALLBACK NAMES ITS OWN FAILURE, CARRIES THE WARNINGS, AND DOES NOT
    INVENT A REFRESH FAILURE.  The reachable case is: the dashboard and all
    four partials rendered, the result carries post-commit warnings, and only
    THIS partial failed.  A fallback that dropped the warnings would ship this
    arc's own failure mode -- a warning with no reader -- inside the fix for
    it, and one that said "the page could not be refreshed" would be telling
    the operator something false.  Escaping is `html.escape` from the stdlib,
    deliberately: Jinja is the machinery that just failed.
    """
    try:
        return templates.get_template(
            "partials/entry_notice.html.j2"
        ).render(request=request, trade_id=trade_id,
                 warnings=list(warnings), render_failure=render_failure)
    except BaseException as notice_error:  # noqa: BLE001 -- the CLASS
        return _entry_notice_literal(trade_id, warnings, render_failure,
                                     notice_error)


def _entry_notice_literal(trade_id, warnings, render_failure,
                          notice_error) -> str:
    """The hand-built fallback, itself wrapped in a last-resort guard.

    **THE FALLBACK'S OWN CONSTRUCTION CAN FAIL** (Codex A3R4-04): it tests
    `if warnings`, iterates it, and escapes `render_failure`, and a hostile
    `__bool__` / `__iter__` / `str` subclass makes any of those raise -- from
    inside the handler that exists precisely so that nothing raises.  The
    innermost literal interpolates ONE `int` and nothing else.
    """
    try:
        return _entry_notice_literal_inner(
            trade_id, warnings, render_failure, notice_error)
    except BaseException:  # noqa: BLE001 -- the CLASS
        try:
            _id = int(trade_id)
        except BaseException:  # noqa: BLE001
            _id = -1
        return (
            f'<div id="entry-notice" hx-swap-oob="true">'
            f'<div class="banner banner-degraded" role="alert">'
            f'<strong>Trade #{_id} WAS RECORDED.</strong> '
            f'The entry EXISTS -- do NOT enter it again. This notice could '
            f'not be rendered and its own fallback could not be built '
            f'either; see the application log.'
            f'</div></div>')


def _entry_notice_literal_inner(trade_id, warnings, render_failure,
                                notice_error) -> str:
    # **THE NOTICE'S OWN FAILURE IS NAMED AND LOGGED, NEVER SILENT.**
    # An earlier draft returned an EMPTY wrapper when there were no
    # warnings, so a render failure on an ordinary entry looked exactly
    # like an ordinary entry: a degraded event with no banner and no log.
    # An OOB-partial failure becomes a degraded success NAMING the trade
    # and the failure, and "no warnings" does not exempt it.
    # Rendered ONCE, before logging, and the logger is given the STRING
    # (Codex A3R4-05): a formatting handler must not be able to mutate the
    # object this fallback then describes.
    notice_error_text = safe_text(notice_error)
    notice_log_error = log_contained(
        log,
        "22-A3: trade %s IS DURABLE and its operator notice could not be "
        "rendered (%s); the literal fallback was used.",
        trade_id, notice_error_text)
    parts = [
        f'<div id="entry-notice" hx-swap-oob="true">'
        f'<div class="banner banner-degraded" role="alert">'
        f'<strong>Trade #{html.escape(safe_text(trade_id))} WAS '
        f'RECORDED.</strong> This notice could not be rendered '
        f'({html.escape(notice_error_text)}).'
    ]
    # Every interpolated value below is already ASCII (`ascii_safe` /
    # `safe_text`), which is what keeps `HTMLResponse` from raising
    # `UnicodeEncodeError` on a lone surrogate one frame outside this
    # guard.  MEASURED: `html.escape` PRESERVES a lone surrogate.
    if render_failure is not None:
        parts.append(
            f' The page could not be refreshed afterwards '
            f'({html.escape(render_failure)}). The entry EXISTS -- do NOT '
            f'enter it again. Reload the page.')
    else:
        # **NO REFRESH CLAIM** (Codex A3R2-04). The four OOB chunks
        # rendering is not the same as THIS page having refreshed:
        # `/watchlist` carries none of their target ids, and the entry
        # form is reachable from there, so "the page was refreshed" was a
        # false statement on exactly the surface the notice container was
        # put in `base.html.j2` to serve.
        parts.append(
            ' The entry EXISTS -- do NOT enter it again. Reload the page '
            'if the updated position is not visible.')
    # THE SECONDARY DIAGNOSTIC IS SURFACED, NOT DISCARDED.
    # `log_contained` RETURNS the sink's failure precisely so a caller
    # does not trade one invisible failure for another, and dropping it
    # would leave the operator seeing the notice failure and nothing at
    # all about the log that could not record it.
    if notice_log_error is not None:
        warnings = tuple(warnings) + (
            f"the ERROR log for this notice failure could not be "
            f"emitted cleanly -- a logging handler RAISED "
            f"({safe_text(notice_log_error)}). Some sinks may have "
            f"received the record and some may not; the ledger is "
            f"unaffected.",)
    if warnings:
        parts.append('<ul>')
        for warning in warnings:
            parts.append(f'<li>{html.escape(ascii_safe(warning))}</li>')
        parts.append('</ul>')
    parts.append('</div></div>')
    return "".join(parts)


# D102 T2.3 -- the decision-night ladder's refusal texts (ASCII, test 2i).
_DECISION_ANCHOR_REJECTED_PREFIX = (
    "Trade entry rejected: the decision-night anchor")
_DECISION_ANCHOR_SUFFIX = (
    " Nothing was recorded; the form has been re-rendered with the current "
    "nights, please re-submit.")
_DECISION_NIGHT_NOT_OFFERED_TEXT = (
    "Trade entry rejected: the night you chose is no longer offered (a newer "
    "run completed, or the form was altered)." + _DECISION_ANCHOR_SUFFIX)
_DECISION_NIGHT_LABEL_CHANGED_TEXT = (
    "Trade entry rejected: the suggestion for {date} changed since the form "
    "was rendered." + _DECISION_ANCHOR_SUFFIX)
# D108 A7: the sentence is single-sourced with the CLI's --decision-candidate
# refusal; this surface appends its re-render suffix.
_DECISION_NIGHTS_UNAVAILABLE_TEXT = (
    DECISION_NIGHTS_UNAVAILABLE_TEXT + _DECISION_ANCHOR_SUFFIX)
_DECISION_ANCHOR_KEYS = ("candidate_id", "evaluation_run_id", "label")
# D108 (`L-F6` = S, widened by CHARC): the form was built for one entry date
# and submitted with another, and a date-dependent anchor is posted or would
# be offered for the submitted date. ASCII.
_DECISION_DATE_CHANGED_TEXT = (
    "The entry date changed from {built} to {submitted} after this form was "
    "built. The decision nights are recomputed for {submitted} below; review "
    "the night and submit again.")
# D108 Branch G, condition 2 (CHARC 20261211T111920Z): a posted arm claim
# outside ENTRY_NIGHT_ARMS -- a value no rendered form carries. The
# posted value is not echoed. ASCII.
_DECISION_ENTRY_ARM_INVALID_TEXT = (
    "Trade entry rejected: the form's decision-night arm claim is not one "
    "of " + ", ".join(sorted(ENTRY_NIGHT_ARMS)) + "."
    + _DECISION_ANCHOR_SUFFIX)


def _in_sqlite_int_range(value: int) -> bool:
    """Codex R1-4: SQLite's INTEGER is signed 64-bit; binding a Python int
    outside it raises ``OverflowError`` (a 500), so the ladder refuses it."""
    return -(2 ** 63) <= value < 2 ** 63


def _decision_anchor_refusal(raw: str, chosen_raw: str, *, ticker: str,
                             conn) -> tuple[str | None, int | None, dict]:
    """D102 T2.3 -- the 4-tier ladder over the decision-night anchor.

    Returns ``(refusal_text, chosen_id, offered_by_id)``; ``refusal_text`` is
    None when every rung passes. (a) malformed JSON; (b) not a list; (c) an
    entry that is not an object or lacks a key; (d) invalid value shapes:
    a non-integer id (``bool`` is refused, it is an ``int`` subclass), a
    non-text label, a choice that is not an integer or not IN the submitted
    set, a chosen row that is absent, of another ticker, or of a run whose
    pipeline row is not complete. The SERVER-STAMP (the re-derived offer and
    its label) runs after this, in the caller.
    """
    import json as _json

    def _no(detail: str):
        return (f"{_DECISION_ANCHOR_REJECTED_PREFIX} {detail}."
                + _DECISION_ANCHOR_SUFFIX, None, {})

    try:
        parsed = _json.loads(raw)
    except Exception:  # noqa: BLE001 -- any decode failure is rung (a)
        return _no("is not valid JSON")
    if not isinstance(parsed, list):
        return _no("is not a JSON list")
    offered: dict[int, dict] = {}
    for entry in parsed:
        if not isinstance(entry, dict) or not all(
                k in entry for k in _DECISION_ANCHOR_KEYS):
            return _no("has an entry missing candidate_id, "
                       "evaluation_run_id or label")
        cid, run_id, label = (entry[k] for k in _DECISION_ANCHOR_KEYS)
        if (not isinstance(cid, int) or isinstance(cid, bool)
                or not isinstance(run_id, int) or isinstance(run_id, bool)
                or not _in_sqlite_int_range(cid)
                or not _in_sqlite_int_range(run_id)
                or not (label is None or isinstance(label, str))):
            return _no("carries an invalid value (ids must be integers in "
                       "SQLite's signed 64-bit range, the label text or null)")
        offered[cid] = entry
    try:
        chosen = int(chosen_raw.strip())
    except (TypeError, ValueError):
        return _no(f"choice {chosen_raw.strip()[:40]!r} is not an integer")
    if not _in_sqlite_int_range(chosen):
        return _no(f"choice {str(chosen)[:40]} is outside SQLite's signed "
                   "64-bit integer range")
    if chosen not in offered:
        return _no(f"choice {chosen} is not in the offered set")
    row = conn.execute(
        "SELECT c.ticker FROM candidates c WHERE c.id = ? AND EXISTS ("
        "SELECT 1 FROM pipeline_runs pr WHERE pr.evaluation_run_id = "
        "c.evaluation_run_id AND pr.state = 'complete')",
        (chosen,)).fetchone()
    if row is None or str(row[0]).upper() != ticker.upper():
        return _no(f"choice {chosen} is not a {ticker.upper()} row of a "
                   f"complete run")
    return None, chosen, offered


def _restore_fresh_auto_fill(vm, fresh):
    """D86 T4.3: put the rebuilt VM's FRESH auto-fill anchor back over a
    replayed one, so a recovery form never replays an anchor the identity
    authority refused (R3-01's meaning of "cleared")."""
    from dataclasses import replace as dc_replace
    if vm is None or fresh is None:
        return vm
    return dc_replace(
        vm,
        auto_fill_schwab_source_value_json=(
            fresh.auto_fill_schwab_source_value_json),
        auto_fill_audit_at=fresh.auto_fill_audit_at,
        auto_fill_fill_origin=fresh.auto_fill_fill_origin,
        auto_fill_kind=fresh.auto_fill_kind,
        auto_fill_advisory_text=fresh.auto_fill_advisory_text,
    )


def _with_decision_choice(vm, submitted: str | None):
    """D102 T2.3: re-select the operator's submitted night on a re-render, but
    ONLY if the rebuilt VM's FRESH offer still contains it. Anything else
    (None, blank, non-integer, no longer offered) keeps the fresh default."""
    from dataclasses import replace as dc_replace
    if vm is None or not submitted or not getattr(vm, "decision_nights", ()):
        return vm
    try:
        chosen = int(str(submitted).strip())
    except (TypeError, ValueError):
        return vm
    if chosen not in {n.candidate_id for n in vm.decision_nights}:
        return vm
    return dc_replace(vm, selected_decision_candidate_id=chosen)


def _with_entry_submission(
    vm, *, cfg, entry_date: str, entry_price: float, initial_stop: float,
    shares: int, rationale: str, notes: str | None, drafts: dict,
):
    """Phase 22 entry-form rider (C2): THE one re-render of a refused entry
    submit, used by every entry-side recovery form (`_rerender_entry_form_
    with_error`, the missing-field 400 and the duplicate-position 400).

    It replaces the six submitted position fields, RECOMPUTES the four
    sizing fields on the SUBMITTED geometry (D98: before this the form showed
    the submitted prices beside sizing computed on the server-resolved ones)
    through the ONE entry-form sizing (`entry_form_sizing`, floored, D97) on
    the real equity the rebuilt VM read, and sets EVERY `draft_*` field from
    `drafts` -- the operator's typed pre-trade answers, built once at the top
    of `entry_post` (`_entry_drafts`). The D47 companion: before this, only
    the missing-field 400 kept the answers and every other refusal handed
    back a blank journal. Drafts are answers, never anchors: the auto-fill /
    decision anchors stay with each caller. `input_shares` stays the
    submitted count; the sizing never reads it.
    """
    from dataclasses import replace as dc_replace

    from swing.web.view_models.trades import entry_form_sizing
    if vm is None:
        return vm
    sizing = entry_form_sizing(
        cfg=cfg, entry=entry_price, stop=initial_stop,
        real_equity=vm.sizing_real_equity)
    return dc_replace(
        vm,
        entry_date=entry_date,
        entry_price=entry_price,
        initial_stop=initial_stop,
        input_shares=shares,
        rationale=rationale,
        notes=notes or "",
        **sizing.vm_fields(),
        **drafts,
    )


def _entry_drafts(
    *, thesis, why_now, invalidation_condition, expected_scenario,
    premortem_technical, premortem_market_sector, premortem_execution,
    premortem_additional, event_risk_present, event_handling, event_type,
    event_date, gap_risk_present, gap_risk_handling, emo_clean,
    manual_entry_confidence, market_regime, catalyst,
    catalyst_other_description, entry_intent,
) -> dict:
    """The drafts object: every `draft_*` field of `TradeEntryFormVM` from
    the SUBMITTED form, with the expressions the missing-field 400 has always
    used (the cleaned emotional-state tuple; the submitted `entry_intent`
    verbatim, possibly "", so the re-rendered select keeps the operator's
    choice and never re-seeds the suggestion over it)."""
    return {
        "draft_thesis": thesis or "",
        "draft_why_now": why_now or "",
        "draft_invalidation_condition": invalidation_condition or "",
        "draft_expected_scenario": expected_scenario or "",
        "draft_premortem_technical": premortem_technical or "",
        "draft_premortem_market_sector": premortem_market_sector or "",
        "draft_premortem_execution": premortem_execution or "",
        "draft_premortem_additional": premortem_additional or "",
        "draft_event_risk_present": event_risk_present,
        "draft_event_handling": event_handling or "",
        "draft_event_type": event_type or "",
        "draft_event_date": event_date or "",
        "draft_gap_risk_present": gap_risk_present,
        "draft_gap_risk_handling": gap_risk_handling or "",
        "draft_emotional_state_pre_trade": tuple(emo_clean),
        "draft_manual_entry_confidence": manual_entry_confidence or "",
        "draft_market_regime": market_regime or "",
        "draft_catalyst": catalyst or "",
        "draft_catalyst_other_description": catalyst_other_description or "",
        # Tuition-vs-error (Task 3): the SUBMITTED design intent verbatim
        # (possibly ""); the template discriminates on `is not none`.
        "draft_entry_intent": entry_intent,
    }


def _rerender_entry_form_with_error(
    *, request: Request, templates, cfg, cache, executor,
    ticker: str, entry_date: str, entry_price: float, shares: int,
    initial_stop: float, rationale: str, notes: str | None,
    error_message: str, drafts: dict, origin: str = "watchlist",
    # Phase 13 T3.SB1 Codex R1 Major #3 fix — preserve the submitted
    # auto-fill anchors across validation error re-renders. Without
    # these, ``build_entry_form_vm`` below fires a FRESH Schwab Trader
    # API call on every validation retry — bleeding the lookback
    # window + drifting the anchor away from the operator's original
    # submission + potentially overwriting a tampered anchor with a
    # genuine one on retry. Defaults None preserve backward compat for
    # callers without auto-fill semantics.
    submitted_schwab_source_value_json: str | None = None,
    submitted_auto_fill_audit_at: str | None = None,
    submitted_fill_origin_at_form_render: str | None = None,
    # D102 T2.3: the operator's submitted night choice. It is RE-SELECTED
    # only when the rebuilt VM's FRESH offer still contains it; the anchor is
    # always the fresh one (what the re-rendered form shows). A refused
    # decision anchor passes None, so the recovery form carries the default
    # (newest) night and the rejected anchor never comes back.
    submitted_decision_candidate_id: str | None = None,
) -> HTMLResponse:
    """T4: re-render trade_entry_form with preserved values + banner at 400.

    Mirrors the duplicate-error re-render path but called from rationale
    validation failures before record_entry is invoked.

    Task 8 (R4-Major-1): ``origin`` threads through so the re-rendered
    form's colspan + Cancel target match the originating surface
    (hyp-recs vs watchlist). Defaults to 'watchlist' for backward
    compat with any caller that omits the kwarg.

    Phase 22 entry-form rider: ``drafts`` (REQUIRED; every caller passes the
    one object `entry_post` builds) carries the operator's pre-trade answers
    back through `_with_entry_submission` (the D47 companion).
    """
    from dataclasses import replace as dc_replace
    # D108 (plan A6, 5g): the recovery form is built for the SUBMITTED date,
    # so its offer, its anchors and its `decision_entry_date` are that
    # date's -- a resubmit of it carries no stale night.
    vm = build_entry_form_vm(
        ticker=ticker.upper(), cfg=cfg, cache=cache, executor=executor,
        origin=origin, entry_date=entry_date,
    )
    if vm is not None:
        vm = _with_entry_submission(
            vm, cfg=cfg, entry_date=entry_date, entry_price=entry_price,
            initial_stop=initial_stop, shares=shares, rationale=rationale,
            notes=notes, drafts=drafts,
        )
        vm = _with_decision_choice(vm, submitted_decision_candidate_id)
        # Phase 13 T3.SB1 Codex R1 Major #3 fix — overwrite the freshly-
        # rebuilt auto-fill anchors with the SUBMITTED values, so the
        # operator's force=true / retry submit replays the same anchor
        # the original validation-failed POST carried. This prevents the
        # build_entry_form_vm-driven fresh Schwab fetch from substituting
        # a different anchor mid-flight.
        if submitted_schwab_source_value_json is not None:
            # Codex R2 Minor #1 fix — when restoring a submitted populated
            # anchor on retry, also restore ``auto_fill_kind='populated'``
            # AND clear ``auto_fill_advisory_text``. Otherwise the freshly-
            # rebuilt VM's stale kind/advisory (from the new Schwab fetch
            # that may have returned 'empty' / 'degraded') leaks into the
            # rendered banner, showing "no match" while the hidden anchor
            # still claims auto-fill — confusing the operator.
            submitted_claim = (
                submitted_fill_origin_at_form_render or "operator_typed"
            )
            preserved_kind = (
                "populated"
                if (
                    submitted_schwab_source_value_json
                    and submitted_claim in (
                        "schwab_auto",
                        "schwab_auto_then_operator_corrected",
                    )
                )
                else vm.auto_fill_kind
            )
            preserved_advisory = (
                None
                if preserved_kind == "populated"
                else vm.auto_fill_advisory_text
            )
            vm = dc_replace(
                vm,
                auto_fill_schwab_source_value_json=(
                    submitted_schwab_source_value_json or None
                ),
                auto_fill_audit_at=(
                    submitted_auto_fill_audit_at or None
                ),
                auto_fill_fill_origin=submitted_claim,
                auto_fill_kind=preserved_kind,
                auto_fill_advisory_text=preserved_advisory,
            )
        return templates.TemplateResponse(
            request, "partials/trade_entry_form.html.j2",
            {"vm": vm, "error_message": error_message},
            status_code=400,
        )
    return templates.TemplateResponse(
        request, "partials/trade_form_error.html.j2",
        {"error_message": error_message},
        status_code=400,
    )


@router.get("/trades/entry/sizing-hint", response_class=HTMLResponse)
def sizing_hint(
    request: Request,
    entry_price: str | None = None,
    initial_stop: str | None = None,
) -> HTMLResponse:
    """Tolerant sizing-hint endpoint (spec §4.6). Always 200.

    Mode contract:
      - Missing / blank / non-numeric / non-positive / stop >= entry
        → 'dim' guidance fragment ("Enter a valid entry price and stop...").
      - Valid inputs + SizingResult(feasible=True) → numbers fragment.
      - SizingResult(feasible=False) → dim fragment with the specific reason.
      - Any unexpected exception → caught, logged WARNING, dim fallback fragment.
    """
    templates = request.app.state.templates
    cfg = apply_overrides(request.app.state.cfg)
    entry = _parse_optional_float(entry_price)
    stop = _parse_optional_float(initial_stop)

    if entry is None or stop is None or entry <= 0 or stop <= 0 or stop >= entry:
        return templates.TemplateResponse(
            request, "partials/sizing_hint.html.j2",
            {"guidance": "Enter a valid entry price and stop (stop < entry) to see sizing"},
        )

    try:
        # C.10: routed through the view-model adapter so equity computation
        # consumes non-entry fills via the shared _ExitShape pattern.
        from swing.web.view_models.trades import (
            _list_all_exitshape_via_fills,
            entry_form_sizing,
        )

        conn = connect(cfg.paths.db_path)
        try:
            with conn:
                exits = _list_all_exitshape_via_fills(conn)
                cash_movements = list_cash(conn)
        finally:
            conn.close()
        equity = current_equity(
            starting_equity=cfg.account.starting_equity,
            exits=exits, cash_movements=cash_movements,
        )
        # D97 (Phase 22 entry-form rider): the ONE entry-form sizing, which
        # floors the equity exactly as the form, the nightly recommendation
        # and the latch card do.
        form_sizing = entry_form_sizing(
            cfg=cfg, entry=entry, stop=stop, real_equity=equity)
        sizing: SizingResult | None = form_sizing.sizing
        if sizing is None:
            raise ValueError(
                f"no sizable geometry for entry={entry!r} stop={stop!r}")
    except Exception as exc:
        log.warning("sizing-hint unexpected exception: %s", exc)
        return templates.TemplateResponse(
            request, "partials/sizing_hint.html.j2",
            {"guidance": "Sizing unavailable — check values"},
        )

    if not sizing.feasible:
        if sizing.constraint == "no_equity":
            reason = "No equity recorded — add a cash_movement or set account.starting_equity"
        else:
            # D84 (RD's floor (1); CHARC E-e): the STATED zero, never "too
            # tight" -- the one formatter's line on the entry basis.
            reason = form_sizing.sizing_zero_line
        return templates.TemplateResponse(
            request, "partials/sizing_hint.html.j2",
            {"guidance": reason},
        )

    return templates.TemplateResponse(
        request, "partials/sizing_hint.html.j2",
        {"sizing": sizing},
    )


@router.get("/trades/entry/form", response_class=HTMLResponse)
def entry_form(
    request: Request,
    ticker: str,
    origin: str = "watchlist",
    # Phase 13 T2.SB6c T-A.6c.4 Codex R1 MAJOR #2 closure — explicit
    # hyp-rec-emitted ``?pattern_evaluation_id=<id>`` query param so the
    # form-render binds to the operator-chosen PE row (multi-pattern-
    # class disambiguation). Falls back to highest-composite when the
    # param is absent OR the explicit id fails validation against the
    # form's (pipeline_run_id, ticker) context (defense-in-depth: a
    # malformed / cross-ticker / cross-run id is silently dropped to
    # the fallback, NOT 500'd).
    pattern_evaluation_id: int | None = Query(None),
    # Phase 13 T2.SB6c Codex R2 MAJOR #1 closure — explicit hyp-rec-
    # emitted ``?pipeline_run_id_at_form_render=<id>`` query param so
    # the form-render binds to the pipeline_run the operator SAW on the
    # expanded card. D108: the form reads the ENTRY DATE's night
    # (`entry_form_night_anchors`), so the explicit PE is accepted only
    # when its pipeline_run_id is that night's run AND, when this anchor
    # is present, the anchor is that same run -- a card rendered off a
    # different run than the entry date's night attaches nothing from it.
    # Any validation failure (run mismatch, PE missing, ticker mismatch)
    # falls back to the form night's highest-composite PE for the ticker,
    # or none. When only an explicit PE id arrives WITHOUT this run
    # anchor, it is validated against the form night's run alone; this
    # preserves backwards-compat for any external integration that links
    # without the run anchor.
    pipeline_run_id_at_form_render: int | None = Query(None),
):
    cfg = apply_overrides(request.app.state.cfg)
    cache = request.app.state.price_cache
    executor = request.app.state.price_fetch_executor
    templates = request.app.state.templates
    vm = build_entry_form_vm(
        ticker=ticker, cfg=cfg, cache=cache, executor=executor,
        origin=origin,
        explicit_pattern_evaluation_id=pattern_evaluation_id,
        explicit_pipeline_run_id_at_form_render=(
            pipeline_run_id_at_form_render
        ),
    )
    return templates.TemplateResponse(
        request, "partials/trade_entry_form.html.j2", {"vm": vm},
    )


@router.post("/trades/entry", response_class=HTMLResponse)
def entry_post(
    request: Request,
    ticker: str = Form(...),
    entry_date: str = Form(...),
    entry_price: float = Form(...),
    shares: int = Form(...),
    initial_stop: float = Form(...),
    rationale: str = Form(...),
    notes: str | None = Form(None),
    watchlist_target: float | None = Form(None),
    watchlist_stop: float | None = Form(None),
    force: str | None = Form(None),
    # Phase 5 spec §3.6 — chart-pattern snapshot from hidden form
    # fields populated by build_entry_form_vm at form-render time;
    # operator override + free-text companion field. Each is Optional
    # so existing form submitters (CLI tests; bare cURL) keep working.
    chart_pattern_algo: str | None = Form(None),
    chart_pattern_algo_confidence: float | None = Form(None),
    chart_pattern_classification_pipeline_run_id: int | None = Form(None),
    chart_pattern_operator: str | None = Form(None),
    chart_pattern_operator_other: str | None = Form(None),
    # Task 6 — sector/industry snapshot from hidden form fields populated
    # by build_entry_form_vm at form-render time (snapshot-at-entry-surface
    # ToCToU pattern). Default to "" so existing form submitters (CLI tests;
    # bare cURL) keep working.
    sector: str = Form(""),
    industry: str = Form(""),
    # Phase 9 Bundle D — sector/industry tamper-hardening anchor (Codex
    # R2 Major #1 fix). Carries the form-render's evaluation_run_id so
    # POST validation reaches the same authoritative candidate row the
    # operator saw. None when the form-render found no cached candidate
    # OR when the form posts no anchor (bare cURL / CLI tests) — both
    # cases route to the backward-compat skip path. Mirrors
    # chart_pattern's pipeline_run_id hidden anchor.
    sector_industry_evaluation_run_id: int | None = Form(None),
    # Phase 4.5 — hypothesis_label snapshot from hidden form field
    # populated by build_entry_form_vm at form-render time (snapshot-
    # at-entry-surface ToCToU pattern). Default "" so existing form
    # submitters (CLI tests; bare cURL) keep working. Empty-string is
    # coerced to None at the EntryRequest construction site below;
    # record_entry's canonicalize_hypothesis_label persists NULL.
    hypothesis_label: str = Form(""),
    # Task 8 (R4-Major-1) — origin discriminator survives POST round-trips.
    # The hidden form field emitted by trade_entry_form.html.j2 carries the
    # value resolved at form-render time. Default 'watchlist' preserves
    # behavior for existing callers (CLI tests / bare cURL) that don't post
    # the field. Whitelist-coerced via _coerce_origin to defend against
    # tampered POSTs (XSS / open-redirect into the rendered Cancel target).
    origin: str = Form("watchlist"),
    # Tuition-vs-error (Task 3 / spec §5 + §7.3). The operator's explicit
    # design-intent <select>. Default "" (unselected / bare cURL) is coerced
    # to None at the EntryRequest construction below via `... or None`
    # (the nullability gotcha — empty string would trip the CHECK enum). This
    # is a server-stamp: the value flows straight to record_entry/Trade and
    # is NEVER re-derived from the label.
    entry_intent: str = Form(""),
    # Phase 7 Sub-C C.3 — 18 pre-trade required fields (spec §1, §3.5.1).
    # All `Form(None)` so legacy callers (existing tests, bare cURL) keep
    # working until C.4 wires the operator-facing fieldset; the
    # MissingPreTradeFieldsException catch path below re-renders a
    # banner-only error fragment when any required field is missing.
    # Nullable+CHECK columns persist via `... or None` (per CLAUDE.md
    # gotcha 2026-05-04 — empty string would fail the CHECK enum).
    thesis: str | None = Form(None),
    why_now: str | None = Form(None),
    invalidation_condition: str | None = Form(None),
    expected_scenario: str | None = Form(None),
    premortem_technical: str | None = Form(None),
    premortem_market_sector: str | None = Form(None),
    premortem_execution: str | None = Form(None),
    premortem_additional: str | None = Form(None),
    event_risk_present: int | None = Form(None),
    event_handling: str | None = Form(None),
    event_type: str | None = Form(None),
    event_date: str | None = Form(None),
    gap_risk_present: int | None = Form(None),
    gap_risk_handling: str | None = Form(None),
    # Multi-select: HTML `<select multiple name="emotional_state_pre_trade">`
    # posts repeated keys; FastAPI binds these to a list. JSON-encoded at
    # the EntryRequest construction site (matches CLI's
    # `_json.dumps(list(emotional_state))` pattern in swing/cli.py).
    emotional_state_pre_trade: list[str] | None = Form(None),  # noqa: B008
    market_regime: str | None = Form(None),
    catalyst: str | None = Form(None),
    catalyst_other_description: str | None = Form(None),
    manual_entry_confidence: str | None = Form(None),
    # Phase 13 T3.SB1 T-B.1.4 — auto-fill hidden audit anchors emitted by
    # the form-render path (T-B.1.3 template additions). Default ""/None
    # so legacy callers (CLI tests, bare cURL, pre-Phase-13 form submits)
    # keep working — the POST handler infers fill_origin='operator_typed'
    # when these are absent. Per CLAUDE.md gotcha "Form-render hidden
    # anchors driving POST-time validation MUST round-trip through
    # soft-warn confirm form_values dict" + Phase 9 Sub-bundle D R3
    # Critical #1 LOCK: these 3 anchors MUST also be added to the
    # soft-warn confirm form_values dict below (T-B.1.4 +5.5 watch
    # item 9 BINDING).
    schwab_source_value_json: str = Form(""),
    auto_fill_audit_at: str = Form(""),
    fill_origin_at_form_render: str = Form(""),
    # Phase 13 T2.SB6c T-A.6c.4 §C.5 anchor-threading (OQ-12 CLOSURE):
    # 3 hidden anchors propagated from the form-render's resolved
    # pattern_evaluations row. All Form("") so legacy callers (CLI
    # tests, bare cURL, manual_off_pipeline submits) keep working.
    pattern_evaluation_id: str = Form(""),
    claimed_pattern_evaluation_anchor: str = Form(""),
    pipeline_run_id_at_form_render: str = Form(""),
    # D102 T2.3 -- the decision-night chooser: the operator's choice and the
    # hidden anchor carrying the offered set. Both Form("") so an anchor-less
    # POST (bare cURL, CLI tests, a latched form, the F6 edge) takes today's
    # path verbatim. Both round-trip through the soft-warn form_values.
    decision_candidate_id: str = Form(""),
    decision_nights_anchor: str = Form(""),
    # D108 -- the entry date the form's night was read for (the hidden
    # field beside the date input). A CLAIM, never authority: the POST
    # re-derives everything for the SUBMITTED date and reads this only to
    # tell a changed date. Round-trips through the soft-warn form_values
    # and every recovery form (each is built for the submitted date).
    decision_entry_date: str = Form(""),
    # D108 Branch G (CHARC 20261211T111920Z): the ARM of the read the form
    # was built on, beside ``decision_entry_date`` with the same lifecycle: a
    # CLAIM, never authority. Honoured only when ``decision_entry_date`` is
    # present and equals the submitted date (condition 1); a value outside
    # ``ENTRY_NIGHT_ARMS`` is a 400 here (condition 2). Round-trips through
    # the soft-warn form_values; every recovery form carries its own read's.
    decision_entry_arm: str = Form(""),
):
    cfg = apply_overrides(request.app.state.cfg)
    cache = request.app.state.price_cache
    executor = request.app.state.price_fetch_executor
    templates = request.app.state.templates

    # Task 8 — coerce once at the request boundary; thread the coerced
    # value through every re-render path so the operator sees a stable
    # layout on each round-trip.
    origin_coerced = _coerce_origin(origin)

    # Phase 7 Sub-C C.3 — emotional_state_pre_trade cleaning (the JSON
    # encoding below consumes it). Drops empty strings so a bare-cURL POST
    # submitting "emotional_state_pre_trade=" doesn't encode `[""]` and dodge
    # the gate. Computed HERE (Phase 22 entry-form rider) because the drafts
    # object below needs it before the first early 400.
    emo_clean = [
        s for s in (emotional_state_pre_trade or []) if s and s.strip()
    ]
    # Phase 22 entry-form rider (D47 companion): the operator's pre-trade
    # answers, built ONCE and handed to EVERY recovery form, so a refusal
    # never blanks the journal entry.
    drafts = _entry_drafts(
        thesis=thesis, why_now=why_now,
        invalidation_condition=invalidation_condition,
        expected_scenario=expected_scenario,
        premortem_technical=premortem_technical,
        premortem_market_sector=premortem_market_sector,
        premortem_execution=premortem_execution,
        premortem_additional=premortem_additional,
        event_risk_present=event_risk_present,
        event_handling=event_handling, event_type=event_type,
        event_date=event_date, gap_risk_present=gap_risk_present,
        gap_risk_handling=gap_risk_handling, emo_clean=emo_clean,
        manual_entry_confidence=manual_entry_confidence,
        market_regime=market_regime, catalyst=catalyst,
        catalyst_other_description=catalyst_other_description,
        entry_intent=entry_intent,
    )

    # D86 T4.3, FORM C (RD, FX-1 ruled 2026-11-11). COHORT-GUARD REFUSES:
    # LABEL. ========== THIS GUARD REFUSES THE **LABEL**, NEVER THE **ENTRY**.
    #
    # NO RUNG ON THE ENTRY POST: the exit ladder's raw rung is NOT copied
    # here. The ONE identity authority judges the RAW anchor string once
    # (`_exit_raw_anchor_is_refused` IS that call -- `canonical_envelope_
    # identity`, whose own warnings name the malformation), and a refused
    # anchor (a duplicate, padded, blank or non-text order or symbol key, or
    # an undecodable document) changes exactly two things:
    #   * the request carries `anchor_refused_by_authority=True`, so
    #     `record_entry` records the entry with honest-unset cohort keys
    #     (manual_off_pipeline, NULL label, NULL candidate) whether or not
    #     the anchor was claimed -- the latch binding and the keys are
    #     refused, the ENTRY is written;
    #   * every RECOVERY FORM (a 400 re-render) renders the rebuilt VM's
    #     FRESH auto-fill anchor and never replays the rejected string
    #     (R3-01's meaning of "cleared").
    # The soft-warn confirm is not a recovery form: it is the SAME
    # submission's confirmation, so the anchor round-trips there verbatim and
    # the force resubmit is refused the label exactly as the first was.
    # The pre-existing claim-consistency 400 for a CLAIMED UNDECODABLE anchor
    # below is unchanged (pinned by test_entry_post_audit_columns and the
    # 22-A ext2 module).
    anchor_refused_by_authority = bool(
        schwab_source_value_json.strip()
    ) and _exit_raw_anchor_is_refused(schwab_source_value_json)
    if anchor_refused_by_authority:
        log.warning(
            "D86: the submitted auto-fill anchor for %s is refused by the "
            "identity authority; the route refuses the LABEL, not the ENTRY "
            "(honest-unset cohort keys; the rejected anchor is never "
            "replayed on a recovery form)", ticker.upper())

    def _anchor_replay() -> dict:
        """The three auto-fill anchors a recovery form replays: the
        submitted ones, or None (the fresh fetch) for a refused anchor."""
        if anchor_refused_by_authority:
            return {"submitted_schwab_source_value_json": None,
                    "submitted_auto_fill_audit_at": None,
                    "submitted_fill_origin_at_form_render": None}
        return {
            "submitted_schwab_source_value_json": schwab_source_value_json,
            "submitted_auto_fill_audit_at": auto_fill_audit_at,
            "submitted_fill_origin_at_form_render": fill_origin_at_form_render,
        }

    # Tranche B-ops T4: enum-validate the rationale *before* constructing
    # EntryRequest. On failure, re-render the form (preserving user inputs)
    # with an error banner and HTTP 400. Service-layer EntryRequest.rationale
    # stays typed as str per spec §6; validation happens here, not in the
    # dataclass, so CLI callers that already enforce click.Choice aren't
    # double-validated.
    rationale_error = _validate_rationale(rationale, notes, EntryRationale)
    if rationale_error is not None:
        return _rerender_entry_form_with_error(
            request=request, templates=templates, cfg=cfg, cache=cache,
            executor=executor, ticker=ticker, entry_date=entry_date,
            entry_price=entry_price, shares=shares, initial_stop=initial_stop,
            rationale=rationale, notes=notes, error_message=rationale_error,
            origin=origin_coerced,
            drafts=drafts,
            **_anchor_replay(),
            submitted_decision_candidate_id=decision_candidate_id,
        )

    # Bug 2 (2026-04-25): validate stop < entry at the request boundary so
    # the form re-renders gracefully (400 + row-shaped fragment) instead of
    # bubbling record_entry's internal ValueError to the generic 500 handler,
    # which returns a bare <div> the HTML parser hoists out of <tbody>,
    # vanishing the form-row. Validating here also keeps the catch tightly
    # typed: we don't risk silently swallowing future, unrelated ValueErrors
    # raised by deeper service/persistence layers as if they were operator
    # input errors.
    #
    # The same invariant is also enforced in record_entry
    # (swing/trades/entry.py). This is intentional defense-in-depth: the
    # service-layer check guards CLI / programmatic callers; this UI-layer
    # check guards the form swap-shape contract. Drift risk: if the
    # service-layer check ever tightens (e.g. requires a minimum stop
    # distance), this copy must be updated to match — otherwise
    # record_entry will raise ValueError from a case the route admits as
    # valid, the row-vanish bug returns, and
    # `test_post_entry_stop_ge_entry_unhandled_value_error_still_500` will
    # NOT catch it (that test guards against re-introducing a blanket
    # ValueError catch, not against this specific drift case).
    if initial_stop >= entry_price:
        return _rerender_entry_form_with_error(
            request=request, templates=templates, cfg=cfg, cache=cache,
            executor=executor, ticker=ticker, entry_date=entry_date,
            entry_price=entry_price, shares=shares, initial_stop=initial_stop,
            rationale=rationale, notes=notes,
            error_message=(
                f"stop must be < entry; got entry={entry_price}, "
                f"stop={initial_stop}"
            ),
            origin=origin_coerced,
            drafts=drafts,
            **_anchor_replay(),
            submitted_decision_candidate_id=decision_candidate_id,
        )

    # Tuition-vs-error (Codex R1 Major): early-validate entry_intent at the
    # request boundary, mirroring the stop>=entry idiom above. EntryRequest
    # .__post_init__ raises ValueError for a non-member value, and that
    # construction (~L1258) is intentionally NOT inside a ValueError catch
    # (we validate operator-input boundaries here, not via a blanket catch —
    # see `test_post_entry_stop_ge_entry_unhandled_value_error_still_500`).
    # entry_intent is Form("") so empty == unclassified == VALID; only a
    # NON-EMPTY non-member is rejected. Re-rendering WITHOUT the bad anchor
    # clears it (4-tier-ladder behavior).
    from swing.data.models import (
        ENTRY_INTENTS_ASSERTABLE,
        SEAM_MESSAGE,
        UNINTENDED_EXECUTION,
    )
    if entry_intent and entry_intent not in ENTRY_INTENTS_ASSERTABLE:
        # Arc 22-B (F5 seam): the evidence-bearing value gets the typed message
        # naming its one writer; any other non-member keeps today's text.
        return _rerender_entry_form_with_error(
            request=request, templates=templates, cfg=cfg, cache=cache,
            executor=executor, ticker=ticker, entry_date=entry_date,
            entry_price=entry_price, shares=shares, initial_stop=initial_stop,
            rationale=rationale, notes=notes,
            error_message=(
                SEAM_MESSAGE if entry_intent == UNINTENDED_EXECUTION
                else f"invalid entry_intent {entry_intent!r}"),
            origin=origin_coerced,
            drafts=drafts,
            **_anchor_replay(),
            submitted_decision_candidate_id=decision_candidate_id,
        )

    # Phase 5 spec §3.6 — resolve the operator override.
    #   "" (Accept algo)  → None
    #   "other"           → use chart_pattern_operator_other (None if empty)
    #   "flag" / "none"   → pass through verbatim (record_entry canonicalizes)
    if chart_pattern_operator == "other":
        cp_operator_value = chart_pattern_operator_other or None
    else:
        cp_operator_value = chart_pattern_operator or None

    # Empty-string Form values from hidden inputs (e.g. when the form
    # rendered the "Not classified" stub but a CLI replay still posts
    # the field) arrive as "" — coerce to None for the dataclass.
    cp_algo_value = chart_pattern_algo or None
    cp_conf_value = chart_pattern_algo_confidence  # already typed float|None
    cp_anchor_value = chart_pattern_classification_pipeline_run_id

    # Cached-only consumption gate (spec §1.1 #5 + §3.7 R1 C1; symmetric
    # with the CLI's refusal gate in Task 5.5). If the operator submitted
    # an override but no cached snapshot rode along, refuse — out-of-scope
    # ticker has no V1 surface for an override. The form's "Not
    # classified" stub gates the dropdown out of the UI; this is the
    # server-side defense for hand-crafted POSTs and Js-bypass cases.
    cache_evaluated = cp_algo_value is not None and cp_anchor_value is not None
    if cp_operator_value is not None and not cache_evaluated:
        return _rerender_entry_form_with_error(
            request=request, templates=templates, cfg=cfg, cache=cache,
            executor=executor, ticker=ticker, entry_date=entry_date,
            entry_price=entry_price, shares=shares, initial_stop=initial_stop,
            rationale=rationale, notes=notes,
            error_message=(
                "Chart-pattern override requires a cached classification for "
                f"{ticker.upper()}; ticker is out-of-scope for the pipeline "
                "run of the entry date's night. (V1 cached-only; manual "
                "fallback deferred to V2.)"
            ),
            origin=origin_coerced,
            drafts=drafts,
            **_anchor_replay(),
            submitted_decision_candidate_id=decision_candidate_id,
        )

    # Codex R1 Major 1 (Phase 7 Sub-C) — schema-layer guards that used to
    # fire at INSERT time were lost when migration 0014 rebuilt the trades
    # table without the chart_pattern_algo CHECK enum and without enforcing
    # the FK on chart_pattern_classification_pipeline_run_id. Restore them
    # at the route boundary so a tampered hidden-form POST renders the
    # standard 400 + banner instead of either silently persisting a bogus
    # value or bubbling a generic 500. (Repo-layer
    # _validate_chart_pattern_invariant only checks NULL/cross-column
    # shape; it doesn't enforce enum values or FK existence — and Sub-A
    # owns that file, so app-layer guards live here.)
    if cp_algo_value is not None and cp_algo_value not in ("flag", "none"):
        return _rerender_entry_form_with_error(
            request=request, templates=templates, cfg=cfg, cache=cache,
            executor=executor, ticker=ticker, entry_date=entry_date,
            entry_price=entry_price, shares=shares, initial_stop=initial_stop,
            rationale=rationale, notes=notes,
            error_message=(
                f"chart_pattern_algo must be one of 'flag' or 'none'; "
                f"got {cp_algo_value!r}."
            ),
            origin=origin_coerced,
            drafts=drafts,
            **_anchor_replay(),
            submitted_decision_candidate_id=decision_candidate_id,
        )
    if cp_anchor_value is not None:
        from swing.data.repos.pattern_classifications import get_classification
        _conn = connect(cfg.paths.db_path)
        try:
            _row = _conn.execute(
                "SELECT 1 FROM pipeline_runs WHERE id = ?",
                (cp_anchor_value,),
            ).fetchone()
            # Codex R2 Major 1 — restore the cached-only contract for
            # tampered POSTs. The FK + enum checks reject obvious tampering
            # (bogus run_id, algo not in enum). This adds the missing
            # snapshot-vs-cache match check: the submitted (run_id, ticker)
            # tuple MUST correspond to a cached classification, otherwise
            # the snapshot is forged. We deliberately do NOT also assert
            # cls.pattern == cp_algo_value or cls.confidence == cp_conf_value
            # — spec §3.6 R2 M3 requires snapshot values flow AS-IS, and a
            # legit "cache changed during form fill" path would false-reject
            # under stricter equality checks.
            _cls_row = (
                get_classification(
                    _conn,
                    pipeline_run_id=cp_anchor_value,
                    ticker=ticker.upper(),
                )
                if _row is not None
                else None
            )
        finally:
            _conn.close()
        if _row is None:
            return _rerender_entry_form_with_error(
                request=request, templates=templates, cfg=cfg, cache=cache,
                executor=executor, ticker=ticker, entry_date=entry_date,
                entry_price=entry_price, shares=shares,
                initial_stop=initial_stop,
                rationale=rationale, notes=notes,
                error_message=(
                    "chart_pattern_classification_pipeline_run_id "
                    f"{cp_anchor_value} does not reference an existing "
                    "pipeline_runs row."
                ),
                origin=origin_coerced,
                drafts=drafts,
                **_anchor_replay(),
                submitted_decision_candidate_id=decision_candidate_id,
            )
        if _cls_row is None:
            return _rerender_entry_form_with_error(
                request=request, templates=templates, cfg=cfg, cache=cache,
                executor=executor, ticker=ticker, entry_date=entry_date,
                entry_price=entry_price, shares=shares,
                initial_stop=initial_stop,
                rationale=rationale, notes=notes,
                error_message=(
                    f"chart_pattern snapshot rejected: no cached "
                    f"classification exists for {ticker.upper()} under "
                    f"pipeline_runs.id={cp_anchor_value}"
                ),
                origin=origin_coerced,
                drafts=drafts,
                **_anchor_replay(),
                submitted_decision_candidate_id=decision_candidate_id,
            )

    # Phase 9 Sub-bundle D Task D.1 + D.2 — sector/industry tamper
    # hardening (mirrors chart_pattern hardening pattern; recon at
    # docs/phase9-bundle-D-task-D0-recon.md).
    #
    # Codex R2 fix (Critical #1 + Major #1 + #2): the form-render emits
    # an explicit ``sector_industry_evaluation_run_id`` hidden anchor
    # (analogous to chart_pattern's ``classification_pipeline_run_id``).
    # POST validates against that exact eval_run's candidate row — NOT
    # a POST-time recomputation of "latest". This closes:
    #
    # - R2 Critical #1: previously the both-blank check was an outer
    #   guard that bypassed the entire tamper check; a tampered HTMX
    #   POST with both sector="" + industry="" silently passed. The
    #   anchor flip changes the backward-compat path: if NO anchor was
    #   posted (bare cURL / CLI not going through the form), skip the
    #   check entirely; otherwise — including both-blank with a valid
    #   posted anchor — strict comparison fires.
    # - R2 Major #1: anchor stability across GET → POST. A pipeline run
    #   landing between form render and submit can no longer (a)
    #   false-reject a legitimate POST against the freshly-landed row
    #   nor (b) false-accept a tampered POST whose values happen to
    #   match the new row.
    # - R2 Major #2: the implementation now matches the chart_pattern-
    #   mirror semantics named in plan §A.4 + spec §7 (extension);
    #   plan §A.4 + the D0 recon note are updated in this commit.
    if sector_industry_evaluation_run_id is not None:
        from swing.evaluation.dates import action_session_for_run
        today_session_iso = (
            action_session_for_run(datetime.now()).isoformat()
        )
        _conn = connect(cfg.paths.db_path)
        try:
            _cand_row = _conn.execute(
                "SELECT c.sector, c.industry, "
                "e.action_session_date "
                "FROM candidates c "
                "JOIN evaluation_runs e "
                "ON c.evaluation_run_id = e.id "
                "WHERE c.evaluation_run_id = ? AND c.ticker = ? "
                "LIMIT 1",
                (sector_industry_evaluation_run_id, ticker.upper()),
            ).fetchone()
        finally:
            _conn.close()
        if _cand_row is None:
            # Posted anchor doesn't reference an existing candidate row
            # for this ticker — tampered or operator-supplied bogus
            # eval_run_id. Reject without emitting an audit row (no
            # cached values to attribute the discrepancy against).
            return _rerender_entry_form_with_error(
                request=request, templates=templates, cfg=cfg,
                cache=cache, executor=executor,
                ticker=ticker, entry_date=entry_date,
                entry_price=entry_price, shares=shares,
                initial_stop=initial_stop,
                rationale=rationale, notes=notes,
                error_message=(
                    "sector/industry anchor rejected: no cached "
                    f"candidate exists for {ticker.upper()} under "
                    f"evaluation_run_id="
                    f"{sector_industry_evaluation_run_id}. Re-render "
                    "the form to bind a current anchor."
                ),
                origin=origin_coerced,
                drafts=drafts,
                **_anchor_replay(),
                submitted_decision_candidate_id=decision_candidate_id,
            )
        cached_sector = _cand_row[0] or ""
        cached_industry = _cand_row[1] or ""
        # Spec §3.3.1 ``session`` is the cached candidate's anchor —
        # carry the eval_run's action_session_date verbatim (matches
        # form-render's anchor and the data the operator saw).
        cand_session_iso = _cand_row[2] or today_session_iso
        mismatch_field: str | None = None
        # Strict ``!=`` comparison — empty form value against
        # non-empty cached IS a tamper (R1 Critical #1 close
        # preserved); both-blank-with-cached-non-empty fires here.
        if cached_sector != sector:
            mismatch_field = "sector"
        elif cached_industry != industry:
            mismatch_field = "industry"
        if mismatch_field is not None:
            # T-D.2 — emit ad-hoc system_audit reconciliation_run +
            # sector_tamper discrepancy in a SEPARATE TRANSACTION
            # (plan §A.4.1). The audit must persist regardless of
            # what happens to the rejected entry POST — record_entry
            # is never invoked on this path, so no entry-tx is open
            # to interleave with the audit-tx.
            #
            # cand_session_iso: spec §3.3.1 ``expected.session`` —
            # the cached candidate's anchor (eval_run's
            # action_session_date), matching the data the operator
            # saw at form-render time.
            # today_session_iso: plan §A.4.1 — the
            # reconciliation_run row's ``period_{start,end}``
            # describing WHEN the audit happened (today).
            _emit_sector_tamper_audit(
                cfg=cfg,
                ticker=ticker.upper(),
                cached_sector=cached_sector,
                cached_industry=cached_industry,
                form_sector=sector,
                form_industry=industry,
                cand_session_iso=cand_session_iso,
                run_session_iso=today_session_iso,
                field_name=mismatch_field,
            )
            return _rerender_entry_form_with_error(
                request=request, templates=templates, cfg=cfg,
                cache=cache, executor=executor,
                ticker=ticker, entry_date=entry_date,
                entry_price=entry_price, shares=shares,
                initial_stop=initial_stop,
                rationale=rationale, notes=notes,
                error_message=(
                    f"Trade entry rejected: {mismatch_field} "
                    f"mismatch for {ticker.upper()}. Cached "
                    f"sector={cached_sector!r} industry="
                    f"{cached_industry!r}; form submitted "
                    f"sector={sector!r} industry={industry!r}. "
                    f"Re-render the form or update the pipeline "
                    f"candidate; audit row recorded for review."
                ),
                origin=origin_coerced,
                drafts=drafts,
                **_anchor_replay(),
                submitted_decision_candidate_id=decision_candidate_id,
            )

    # Phase 7 Sub-C C.3 — emotional_state_pre_trade JSON-encoding.
    # Matches CLI's `_json.dumps(list(emotional_state))` (swing/cli.py).
    # Empty list / None → None so the validator's required-field check
    # fires (NULL is treated as missing). `emo_clean` is the cleaned list
    # computed at the top of this handler (the drafts object needs it).
    import json as _json
    emo_json: str | None = _json.dumps(emo_clean) if emo_clean else None

    # Phase 13 T3.SB1 T-B.1.4 — fill_origin transition resolution.
    # Compare submitted entry_date / entry_price / shares against the
    # form-render anchor (``schwab_source_value_json`` JSON envelope).
    # Three outcomes:
    #   - No anchor (empty/missing JSON) → operator_typed; all audit
    #     columns NULL.
    #   - Anchor matches submitted values exactly → schwab_auto.
    #   - Anchor differs from submitted values (operator edited any of
    #     the 3 fields) → schwab_auto_then_operator_corrected;
    #     ``operator_corrected_value_json`` carries the submitted values.
    # Per spec §6.1 + §6.4 + plan §G.2 T-B.1.4 + brief §5 watch item 10.
    resolved_fill_origin = "operator_typed"
    resolved_schwab_source_value_json: str | None = None
    resolved_operator_corrected_value_json: str | None = None
    resolved_auto_fill_audit_at: str | None = None
    # Codex R1 Major #1 + #2 fix — consistency check across the 3 hidden
    # anchors (schwab_source_value_json + auto_fill_audit_at +
    # fill_origin_at_form_render). When the operator claims
    # fill_origin_at_form_render='schwab_auto' (or
    # 'schwab_auto_then_operator_corrected') but the anchor JSON envelope
    # is missing / empty / malformed, the POST is internally inconsistent
    # — either a tampered submit OR a stale form (operator submitted the
    # page after server-side state evicted). Reject with 400 + descriptive
    # error so the operator re-renders. The legacy / bare-cURL backward-
    # compat path (no anchor, no claim) still flows through as
    # operator_typed.
    # Codex R3 Minor #1 fix — normalize ``fill_origin_at_form_render``
    # via ``.strip()`` ONCE here so the same canonical value is consulted
    # by both the consistency-check predicate (``claimed_auto_fill``) and
    # the re-render preservation kwargs (`submitted_*`). Without this,
    # whitespace-padded input could be treated as auto-fill for validation
    # purposes but not restored as populated on retry.
    fill_origin_at_form_render = fill_origin_at_form_render.strip()
    claimed_auto_fill = fill_origin_at_form_render in (
        "schwab_auto", "schwab_auto_then_operator_corrected",
    )
    if schwab_source_value_json.strip():
        try:
            anchor_envelope = _json.loads(schwab_source_value_json)
        except Exception:  # noqa: BLE001 -- the TYPE ROSTER is the failure
            # Codex 22A-R10-04, and the MISS was this arc's own.  SS-2 stated
            # the class -- enumerating the types `json.loads` can raise is the
            # hand-maintained-roster failure 22A-R8-03 ruled against -- and
            # widened "the three envelope readers" in the SERVICE.  The re-grep
            # stopped at the service boundary and never entered `swing/web/`,
            # so the PRODUCTION ENTRY ROUTE kept the roster: a deeply nested
            # envelope raises `RecursionError` (a `RuntimeError`) HERE, before
            # `record_entry` is reached, and the operator gets a 500 with no
            # trade, no fill and no legible refusal over an unreadable audit
            # blob.  A blocked ENTRY and a blocked FILL are the same
            # money-bearing failure.
            #
            # `None` is exactly the malformed-anchor state the ladder below
            # already handles: with a claim it becomes a 400 naming the anchor,
            # and without one it flows through as `operator_typed` as it always
            # has.
            anchor_envelope = None
        # Codex R2 Major #1 fix — reject non-dict JSON (e.g., ``[]``, ``"x"``)
        # when the claim is auto-fill. Without this guard, a valid-JSON
        # non-dict slips past the ``isinstance(anchor_envelope, dict)``
        # branch below and silently persists as ``operator_typed`` despite
        # the claim, re-opening the "claim present but provenance erased"
        # failure mode the R1 Major #1 fix was meant to close.
        # Codex R3 Major #2 fix — when rejecting due to tampered/invalid
        # anchor, pass empty submitted_* kwargs (instead of the raw
        # rejected anchor) so the recovery form receives a FRESH
        # auto-fill anchor from build_entry_form_vm. Without this, the
        # 400 response re-emits the same invalid anchor + the operator
        # gets trapped in repeated 400s on every retry.
        def _reject_anchor(error_message: str):
            return _rerender_entry_form_with_error(
                request=request, templates=templates, cfg=cfg,
                cache=cache, executor=executor,
                ticker=ticker, entry_date=entry_date,
                entry_price=entry_price, shares=shares,
                initial_stop=initial_stop, rationale=rationale, notes=notes,
                error_message=error_message,
                origin=origin_coerced,
                drafts=drafts,
                # Anchor was rejected as invalid — DON'T preserve it.
                # Leaving these None tells _rerender_entry_form_with_error
                # to use the rebuilt VM's fresh auto-fill anchor.
                submitted_schwab_source_value_json=None,
                submitted_auto_fill_audit_at=None,
                submitted_fill_origin_at_form_render=None,
                submitted_decision_candidate_id=decision_candidate_id,
            )

        if (
            (anchor_envelope is None
             or not isinstance(anchor_envelope, dict))
            and claimed_auto_fill
        ):
            return _reject_anchor(
                "Trade entry rejected: fill_origin_at_form_render="
                f"{fill_origin_at_form_render!r} claims auto-fill "
                "provenance but schwab_source_value_json is malformed, "
                "unparseable, or not a JSON object. The form has been "
                "regenerated with a fresh Schwab fetch; please re-submit."
            )
        # Codex R2 Major #2 fix — when the anchor IS a dict but lacks one
        # of the 3 required keys (entry_date, entry_price, shares) AND
        # the operator claims auto-fill, reject. Without this guard, an
        # empty-dict ``{}`` or a partial envelope classifies the row as
        # ``schwab_auto_then_operator_corrected`` (every missing key
        # counts as an edit) and persists the junk source JSON.
        if (
            isinstance(anchor_envelope, dict)
            and claimed_auto_fill
            and not all(
                k in anchor_envelope
                # `entry_date_source` joins the required set (item-5, Codex
                # R20). This arc made the envelope LOAD-BEARING: the
                # entry-date correction surface reads it as AUTHORIZATION
                # evidence and treats the ABSENCE of this key as proof that
                # the fill predates the D31 fix. A submit that dropped the
                # marker while keeping `fill_origin='schwab_auto'` would
                # therefore turn a POST-fix fill -- one whose auto-fill
                # deliberately fell back to `enter_time` -- into a warrant for
                # a correction whose audit reason blames D31. Every envelope
                # this server renders has carried the key since T1, so
                # requiring it costs nothing and closes that door at the same
                # ladder tier the other required keys use.
                for k in (
                    "entry_date", "entry_price", "shares", "entry_date_source",
                )
            )
        ):
            return _reject_anchor(
                "Trade entry rejected: fill_origin_at_form_render="
                f"{fill_origin_at_form_render!r} claims auto-fill "
                "provenance but schwab_source_value_json is missing "
                "one or more required keys (entry_date, entry_price, "
                "shares, entry_date_source). The form has been regenerated; "
                "please re-submit."
            )
        # Codex R3 Major #1 fix — value-validation for the 3 required
        # keys when ``claimed_auto_fill``. Without this guard, an
        # ``entry_price=NaN`` slips past the ``abs(... - ...) > 1e-9``
        # comparison (NaN comparisons all return False), persisting the
        # junk source JSON as ``schwab_auto``; an ``entry_date='foo'``
        # would persist as junk; a non-int ``shares`` would coerce
        # noisily. Validate value shapes here BEFORE the transition
        # logic at L957 onward.
        if isinstance(anchor_envelope, dict) and claimed_auto_fill:
            import math as _math
            v_entry_date = anchor_envelope.get("entry_date")
            v_entry_price = anchor_envelope.get("entry_price")
            v_shares = anchor_envelope.get("shares")
            # Codex R4 Minor #1 fix — tighten date validation to calendar
            # validity (rejects 2026-99-99 etc.). ``date.fromisoformat``
            # raises ValueError on invalid date strings; tolerate by
            # catching to set the flag False.
            from datetime import date as _date_cls
            entry_date_ok = isinstance(v_entry_date, str)
            if entry_date_ok:
                try:
                    _date_cls.fromisoformat(v_entry_date)
                except (TypeError, ValueError):
                    entry_date_ok = False
            entry_price_ok = (
                isinstance(v_entry_price, (int, float))
                and not isinstance(v_entry_price, bool)
                and _math.isfinite(float(v_entry_price))
            )
            shares_ok = (
                isinstance(v_shares, int) and not isinstance(v_shares, bool)
            )
            if not (entry_date_ok and entry_price_ok and shares_ok):
                return _reject_anchor(
                    "Trade entry rejected: fill_origin_at_form_render="
                    f"{fill_origin_at_form_render!r} claims auto-fill "
                    "provenance but schwab_source_value_json contains "
                    "invalid values (entry_date must be ISO YYYY-MM-DD; "
                    "entry_price must be finite numeric; shares must be "
                    "an integer). The form has been regenerated; please "
                    "re-submit."
                )
        # 22-A EXT-2(b) — THE ``schwab_order_id`` SHAPE RUNG (plan S2.4.1 /
        # F4). The ladder above validates entry_date / entry_price / shares
        # and did NOT validate ``schwab_order_id`` at all. That was harmless
        # while nothing read it; this arc makes it decide PROVENANCE, so a
        # tampered value silently changes which mandate a fill is bound to.
        #
        # PRESENT-BUT-MALFORMED is the finding; ABSENT and JSON-NULL are
        # UNREMARKABLE, and that is deliberate rather than lax:
        # ``entry_auto_fill`` writes the key from
        # ``getattr(chosen, "order_id", None)``, so a JSON null is a shape
        # THE SERVER ITSELF RENDERS, and an absent key is every pre-22-A
        # envelope. A rung remarking on either would flag the form's own
        # output.
        #
        # COHORT-GUARD REFUSES: LABEL.
        # ============ THIS GUARD REFUSES THE **LATCH BINDING**, NEVER THE
        # ============ **ENTRY** (RD, ruled 2026-09-01; the standing
        # ============ ENTRY-or-LABEL site declaration).
        #
        # As introduced by `bc85c5e1` this rung `return`ed a 400 BEFORE
        # `record_entry` — so a malformed cohort key BLOCKED A MONEY-BEARING
        # ENTRY. That is RD's governing principle (`0036:26-38`, cohort
        # bookkeeping never blocks a money-bearing entry) for the FOURTH time
        # in this one arc, and the class he named from it is that every guard
        # written to protect the cohort keys has defaulted to blocking the
        # entry. The detection is right; the DISPOSITION was the error.
        #
        # WHAT HAPPENS INSTEAD, and it needs no new machinery. Every
        # malformed shape here — blank, whitespace, int, float, bool, list,
        # dict — is NON-CANONICAL, so `envelope_recognises_an_order` answers
        # TRUE (Python reads absence where `json_extract` reads a value), the
        # request RESERVES, and `resolve_latched_provenance` refuses
        # `envelope_not_canonical` as recognised-but-underivable. The row
        # therefore lands honest-unset — `manual_off_pipeline` + NULL
        # candidate + NULL label — rather than taking the ordinary chain and
        # being stamped with TODAY's candidate. MEASURED for all seven
        # shapes. JSON-null and absent are canonical and unrecognised, so
        # they still take the ordinary path exactly as before.
        #
        # The warning is what remains of the rung: the malformation is named
        # at the surface that saw it, so the operator's entry succeeds and
        # the tamper is still on the record.
        if isinstance(anchor_envelope, dict) and claimed_auto_fill:
            from swing.trades.latched_origin import (
                SCHWAB_ORDER_ID_ENVELOPE_KEY,
            )
            if SCHWAB_ORDER_ID_ENVELOPE_KEY in anchor_envelope:
                _v_order_id = anchor_envelope[SCHWAB_ORDER_ID_ENVELOPE_KEY]
                _order_id_ok = _v_order_id is None or (
                    isinstance(_v_order_id, str)
                    and not isinstance(_v_order_id, bool)
                    and bool(_v_order_id.strip())
                )
                if not _order_id_ok:
                    log.warning(
                        "22-A: the submitted entry envelope for %s carries a "
                        "schwab_order_id that is not a non-empty string "
                        "(%s); the LATCH BINDING is refused and the entry "
                        "records with honest-unset cohort keys. The ENTRY is "
                        "NOT refused -- cohort bookkeeping never blocks a "
                        "money-bearing entry. WARRANTS INVESTIGATION",
                        ticker.upper(), type(_v_order_id).__name__,
                    )
        # Codex R4 Major #1 fix — require ``claimed_auto_fill`` to be true
        # before any non-operator_typed fill_origin stamping. Without this
        # gate, an attacker can submit a valid-JSON anchor with EMPTY
        # ``fill_origin_at_form_render`` and have it persist as
        # 'schwab_auto' (the JSON envelope present + claim absent is
        # internally inconsistent + the previous code path would have
        # stamped Schwab provenance anyway). With the gate, the
        # provenance-stamping branch only fires when BOTH halves of the
        # consistency check agree.
        if isinstance(anchor_envelope, dict) and claimed_auto_fill:
            # The form-render anchor exists; default to schwab_auto unless
            # operator edited any of the 3 auto-populated fields.
            anchor_entry_date = anchor_envelope.get("entry_date")
            anchor_entry_price = anchor_envelope.get("entry_price")
            anchor_shares = anchor_envelope.get("shares")
            # Compare entry_price as float (tolerant of 150 vs 150.0 vs
            # "150.00" form-text drift); shares as int (form Field(int)
            # already coerced); entry_date as exact str (ISO YYYY-MM-DD).
            try:
                anchor_price_float = (
                    float(anchor_entry_price)
                    if anchor_entry_price is not None else None
                )
            except (TypeError, ValueError):
                anchor_price_float = None
            try:
                anchor_shares_int = (
                    int(anchor_shares) if anchor_shares is not None else None
                )
            except (TypeError, ValueError):
                anchor_shares_int = None
            entry_date_diff = anchor_entry_date != entry_date
            price_diff = (
                anchor_price_float is None
                or abs(anchor_price_float - entry_price) > 1e-9
            )
            shares_diff = (
                anchor_shares_int is None or anchor_shares_int != shares
            )
            if entry_date_diff or price_diff or shares_diff:
                resolved_fill_origin = "schwab_auto_then_operator_corrected"
                # Stamp the submitted values so future reads can compare.
                resolved_operator_corrected_value_json = _json.dumps(
                    {
                        "entry_date": entry_date,
                        "entry_price": entry_price,
                        "shares": shares,
                    },
                    sort_keys=True,
                )
            else:
                resolved_fill_origin = "schwab_auto"
            resolved_schwab_source_value_json = schwab_source_value_json
            # ``auto_fill_audit_at`` is a separate hidden input alongside
            # the JSON envelope (per T-B.1.3 template emission). Use the
            # submitted value verbatim; fall back to None on empty/missing.
            resolved_auto_fill_audit_at = auto_fill_audit_at or None
    elif claimed_auto_fill:
        # Codex R1 Major #1 + #2 fix — claim of schwab_auto with EMPTY
        # anchor (operator stripped the JSON envelope but kept the
        # claim). Reject with 400 (cannot trust the claim without the
        # anchor). Same UX as the malformed-JSON branch above.
        return _rerender_entry_form_with_error(
            request=request, templates=templates, cfg=cfg,
            cache=cache, executor=executor,
            ticker=ticker, entry_date=entry_date,
            entry_price=entry_price, shares=shares,
            initial_stop=initial_stop, rationale=rationale, notes=notes,
            error_message=(
                "Trade entry rejected: fill_origin_at_form_render="
                f"{fill_origin_at_form_render!r} claims auto-fill "
                "provenance but schwab_source_value_json is empty. "
                "Re-render the form to recover."
            ),
            origin=origin_coerced,
            drafts=drafts,
            **_anchor_replay(),
            submitted_decision_candidate_id=decision_candidate_id,
        )

    # Phase 13 T2.SB6c T-A.6c.4 §C.5 anchor-threading (OQ-12 CLOSURE) —
    # 5-tier rejection ladder + claim-consistency gate per plan §C.5.
    # All 3 form fields (pattern_evaluation_id + claim + pipeline_run_id
    # anchor) default to "" so legacy callers (CLI tests, bare cURL,
    # manual_off_pipeline submits) flow through cleanly. Server-recompute
    # discipline (T3.SB3 R1 M#2 LOCK): the authoritative
    # pattern_evaluation_id value passed downstream is the
    # server-re-derived row from tier (b)'s fetch, NOT the operator-
    # submitted hidden input verbatim.
    pe_anchor_raw = pattern_evaluation_id.strip()
    pe_pipeline_raw = pipeline_run_id_at_form_render.strip()
    pe_claim_raw = claimed_pattern_evaluation_anchor.strip()
    # Default-safe coercion per R5 MAJOR #3.
    if pe_claim_raw == "":
        pe_claim_raw = "false"
    claimed_pe_anchor = pe_claim_raw == "true"
    pe_anchor_present = bool(pe_anchor_raw)
    pe_pipeline_present = bool(pe_pipeline_raw)

    def _reject_pe_anchor(error_message: str) -> HTMLResponse:
        """Mirror of T3.SB1 _reject_anchor for the pattern_evaluations
        anchor. On 400, clear the bad anchor on the recovery form so
        the operator's next submit replays a fresh anchor (T3.SB1 R3
        M#2 LOCK + T2.SB6c §C.5 recovery-clear discipline).
        """
        return _rerender_entry_form_with_error(
            request=request, templates=templates, cfg=cfg,
            cache=cache, executor=executor,
            ticker=ticker, entry_date=entry_date,
            entry_price=entry_price, shares=shares,
            initial_stop=initial_stop, rationale=rationale, notes=notes,
            error_message=error_message,
            origin=origin_coerced,
            drafts=drafts,
            **_anchor_replay(),
            submitted_decision_candidate_id=decision_candidate_id,
        )

    resolved_pe_id: int | None = None
    if pe_anchor_present:
        # Tier (a) — malformed integer.
        try:
            parsed_pe_id = int(pe_anchor_raw)
        except (TypeError, ValueError):
            return _reject_pe_anchor(
                "Trade entry rejected: pattern_evaluation_id "
                f"{pe_anchor_raw!r} is not an integer. The form has been "
                "regenerated; please re-submit."
            )
        # Tier (b) — row not found.
        _conn = connect(cfg.paths.db_path)
        try:
            pe_row = _conn.execute(
                "SELECT pipeline_run_id, ticker FROM pattern_evaluations "
                "WHERE id = ?", (parsed_pe_id,),
            ).fetchone()
        finally:
            _conn.close()
        if pe_row is None:
            return _reject_pe_anchor(
                "Trade entry rejected: pattern_evaluation_id "
                f"{parsed_pe_id} does not reference an existing "
                "pattern_evaluations row. The form has been "
                "regenerated; please re-submit."
            )
        row_pipeline_run_id = int(pe_row[0])
        row_ticker = pe_row[1]
        # Tier (c) — ticker mismatch.
        if (row_ticker or "").upper() != ticker.upper():
            return _reject_pe_anchor(
                "Trade entry rejected: pattern_evaluation_id "
                f"{parsed_pe_id} ticker={row_ticker!r} does not match "
                f"submitted ticker {ticker.upper()!r}. The form has been "
                "regenerated; please re-submit."
            )
        # Tier (d) — pipeline_run_id_at_form_render missing-anchor
        # symmetry + value mismatch.
        if not pe_pipeline_present:
            return _reject_pe_anchor(
                "Trade entry rejected: pattern_evaluation_id anchor "
                "present but pipeline_run_id_at_form_render is missing. "
                "The form has been regenerated; please re-submit."
            )
        try:
            parsed_pipe_id = int(pe_pipeline_raw)
        except (TypeError, ValueError):
            return _reject_pe_anchor(
                "Trade entry rejected: pipeline_run_id_at_form_render "
                f"{pe_pipeline_raw!r} is not an integer. The form has "
                "been regenerated; please re-submit."
            )
        if parsed_pipe_id != row_pipeline_run_id:
            return _reject_pe_anchor(
                "Trade entry rejected: pipeline_run_id_at_form_render "
                f"{parsed_pipe_id} does not match the pattern_evaluations "
                f"row's pipeline_run_id={row_pipeline_run_id}. The form "
                "has been regenerated; please re-submit."
            )
        # Tier (e) — server-derived trade_origin guard (per R6 MAJOR #1).
        #
        # 22-A EXT-2(a) — SKIPPED ENTIRELY FOR A REQUEST CARRYING A USABLE
        # BROKER ORDER ID, and this is a NARROWING rather than a deletion.
        #
        # WHY (review 22A-R7-10 + 22A-R9-03). This block opens its OWN
        # connection, computes a verdict and closes it BEFORE `record_entry`
        # opens another, so the route could observe "no link + manual origin",
        # reject, and never reach the authoritative transaction at all --
        # even for a link that landed immediately afterwards. `BEGIN
        # IMMEDIATE` inside `record_entry` closes the SERVICE race and does
        # nothing for this one. Worse, for a genuinely latched fill submitted
        # WITH a `pattern_evaluation_id` anchor, the rejection made the arc's
        # own mechanism UNREACHABLE through the production form (#31,
        # cross-site composition).
        #
        # THE GUARD IS NOT DELETED. `record_entry` now holds it, evaluated
        # inside the transaction that also writes, on the origin re-derived
        # there (see `swing/trades/entry.py`); a request with NO usable order
        # id keeps this route behaviour byte-for-byte, which is what bounds
        # the LOCK's scope.
        #
        # THE PREDICATE IS THE RESOLVER'S OWN (self-sweep SS-1). It was
        # `broker_order_id_from_envelope(...) is None`, the PYTHON reader
        # alone -- so this route and `record_entry` could disagree about
        # whether the same request names an order, which is the
        # two-spellings-that-agree-today class 22A-R8-01 ruled against, on the
        # very question that decides which mandate a fill is bound to.
        from swing.trades.latched_origin import envelope_recognises_an_order
        if not envelope_recognises_an_order(
            resolved_schwab_source_value_json,
        ):
            # Map UI origin → EntryPath before invoking derive_trade_origin.
            _ui_origin = origin_coerced
            if _ui_origin == "hyp-recs":
                _mapped_path = EntryPath.HYP_RECS_BUTTON
            else:
                _mapped_path = EntryPath.MANUAL_WEB_FORM
            _conn = connect(cfg.paths.db_path)
            try:
                from swing.trades.origin import derive_trade_origin
                _server_origin = derive_trade_origin(
                    _conn, ticker.upper(), _mapped_path,
                    entry_date=entry_date,
                )
            finally:
                _conn.close()
            if _server_origin == "manual_off_pipeline":
                return _reject_pe_anchor(
                    "Trade entry rejected: pattern_evaluation_id anchor "
                    "present but server-derived trade_origin is "
                    "manual_off_pipeline. The candidate row may have rolled "
                    "out of the entry date's night (the newest complete "
                    "pipeline run for a session on or before the entry "
                    "date); the form has been regenerated."
                )
        resolved_pe_id = parsed_pe_id

    # Claim-consistency gate per §C.5.
    if claimed_pe_anchor and not pe_anchor_present:
        return _reject_pe_anchor(
            "Trade entry rejected: claimed_pattern_evaluation_anchor=true "
            "but pattern_evaluation_id is missing. The form has been "
            "regenerated; please re-submit."
        )
    if (not claimed_pe_anchor) and pe_anchor_present:
        return _reject_pe_anchor(
            "Trade entry rejected: pattern_evaluation_id present but "
            "claimed_pattern_evaluation_anchor is not 'true'. The form "
            "has been regenerated; please re-submit."
        )
    # Claim-gate (iii) — server-derived manual_off_pipeline + claim true
    # is already covered by tier (e) when an anchor is present. When
    # anchor is absent but claim is true → covered above. No additional
    # branch needed here.

    # D102 T2.3 -- THE DECISION NIGHT. Anchor ABSENT (bare cURL, CLI tests, a
    # latched form, the F6 edge): today's path verbatim -- no verdict is
    # passed and the posted hypothesis_label stands. Anchor PRESENT: the
    # 4-tier ladder (`_decision_anchor_refusal`), then the SERVER-STAMP. The
    # submitted set is the operator's CLAIM about what he saw, never the
    # authority on what is eligible (Codex R2-01): the eligible set is
    # RE-DERIVED here through the same function that rendered the form, ONCE.
    # The chosen row is validated AS THAT ROW (the TOCTOU gotcha), never
    # re-picked as a "latest", and its label is the SERVER's.
    #
    # THE VERDICT IS READ HERE AND ENFORCED IN `record_entry` (RD item A = B,
    # CHARC's form ruling, 2026-11-12). The route does NOT refuse: the latch
    # outcome exists only inside `record_entry` (`_record_entry_inner` ->
    # `resolve_latched_provenance`, the ONE latch resolution), and RD's
    # entry-refusal rule lets the night refuse the ENTRY only where the write
    # would use it -- a non-latched entry whose anchor the identity authority
    # did not refuse. There the service raises `DecisionNightRefusedError`,
    # mapped below to this same 400 (fresh offer, decision anchor cleared,
    # auto-fill anchors kept). The eligible set is read HERE, outside the
    # service's transaction, because the progress read inside it runs the
    # tier-2 replay, which refuses under a caller-held transaction
    # (`frozen_value_evidence.py`, REASON_CALLER_HOLDS_TRANSACTION) and must
    # not run git inside one; the service closes the pairing window instead
    # by refusing a night whose bucket disagrees with the origin it derived.
    #
    # D108 -- THE DATE THE FORM WAS BUILT FOR (plan A6). Everything above is
    # re-derived for the SUBMITTED `entry_date`. Two things are read BEFORE
    # the ladder, off ONE read of the submitted date's night and anchors:
    #   * THE DATE-CHANGED VERDICT (`L-F6` = S, widened by CHARC): the form
    #     was built for another date (`decision_entry_date`, a claim) AND a
    #     date-dependent anchor is posted non-empty or would be non-empty for
    #     the submitted date. The ladder is then SKIPPED; the verdict is
    #     enforced by `record_entry` on the ordinary path only (LK7) as the
    #     standing decision 400, whose recovery form is built for the
    #     submitted date (drafts and auto-fill anchors kept).
    #   * THE RESTING ARM'S "none" (`L-ENC-IC2`, `L-CHARC-C2`): honoured ONLY
    #     when the submitted date's night is on `resting_fire` -- the anchor
    #     is then ABSENT (no verdict) and `hypothesis_label=None` is passed
    #     whatever was posted. On any other arm the ladder runs as today and
    #     rung (d) refuses the non-integer choice.
    decision_verdict = None
    decision_anchor_present = bool(decision_nights_anchor.strip())
    resting_arm_none = False
    # D108 round 1 (CHARC 20261211T104209Z item 2): the night THIS request
    # read, whose arm rides on the request as `entry_night_arm`.
    _route_night = None
    _built_date = decision_entry_date.strip()
    _date_changed = bool(_built_date) and _built_date != entry_date.strip()
    _posted_choice = decision_candidate_id.strip()
    if _date_changed or _posted_choice == "none":
        from swing.trades.entry import DecisionNightVerdict
        from swing.web.view_models.trades import entry_form_night_anchors
        _conn = connect(cfg.paths.db_path)
        try:
            _submitted = entry_form_night_anchors(
                _conn, ticker=ticker, entry_date=entry_date)
        finally:
            _conn.close()
        _route_night = _submitted.night
        # The date-dependent hidden fields (plan A6, enumerated by grep over
        # the form and the chart-pattern partial, then read): the five
        # carriers plus sector / industry / chart_pattern_algo; each
        # companion is emitted only with its carrier.
        _posted_date_dependent = any(str(v or "").strip() for v in (
            decision_nights_anchor, pattern_evaluation_id,
            chart_pattern_classification_pipeline_run_id,
            sector_industry_evaluation_run_id, hypothesis_label,
            sector, industry, chart_pattern_algo))
        if _date_changed and (
                _posted_date_dependent or _submitted.any_date_dependent):
            try:
                _changed_choice = int(_posted_choice)
            except (TypeError, ValueError):
                _changed_choice = None
            decision_verdict = DecisionNightVerdict(
                refusal=_DECISION_DATE_CHANGED_TEXT.format(
                    built=_built_date, submitted=entry_date.strip()),
                chosen_id=_changed_choice)
        elif (_posted_choice == "none"
                and _submitted.night.arm == "resting_fire"):
            resting_arm_none = True
    if (decision_anchor_present and decision_verdict is None
            and not resting_arm_none):
        from swing.metrics.cohort import CohortReadRacedError
        from swing.recommendations.hypothesis_prefill import (
            list_decision_nights,
        )
        from swing.trades.entry import DecisionNightVerdict
        from swing.trades.frozen_value_evidence import (
            WEB_REPLAY_BUDGET_SECONDS,
        )
        _conn = connect(cfg.paths.db_path)
        _ladder_night_out: list = []
        try:
            refusal, chosen_id, offered_claim = _decision_anchor_refusal(
                decision_nights_anchor, decision_candidate_id,
                ticker=ticker, conn=_conn)
            server_nights = None
            if refusal is None:
                try:
                    # D108: the offer for the SUBMITTED date (the POST is
                    # authoritative), never "the latest run".
                    server_nights = list_decision_nights(
                        _conn, ticker=ticker.upper(), entry_date=entry_date,
                        starting_equity=cfg.account.starting_equity,
                        budget_seconds=WEB_REPLAY_BUDGET_SECONDS,
                        night_out=_ladder_night_out,
                    )
                except CohortReadRacedError:
                    refusal = _DECISION_NIGHTS_UNAVAILABLE_TEXT
        finally:
            _conn.close()
        if _ladder_night_out:
            # The read the ladder validated against is the request's read.
            _route_night = _ladder_night_out[0]
        try:
            parsed_choice = int(decision_candidate_id.strip())
        except (TypeError, ValueError):
            parsed_choice = None
        if refusal is None:
            server_by_id = {n.candidate_id: n for n in server_nights}
            if (chosen_id not in server_by_id
                    or offered_claim[chosen_id]["evaluation_run_id"]
                    != server_by_id[chosen_id].evaluation_run_id):
                refusal = _DECISION_NIGHT_NOT_OFFERED_TEXT
            elif offered_claim[chosen_id]["label"] != (
                    server_by_id[chosen_id].label):
                refusal = _DECISION_NIGHT_LABEL_CHANGED_TEXT.format(
                    date=server_by_id[chosen_id].action_session_date)
        if refusal is not None:
            decision_verdict = DecisionNightVerdict(
                refusal=refusal, chosen_id=parsed_choice)
        else:
            night = server_by_id[chosen_id]
            decision_verdict = DecisionNightVerdict(
                refusal=None, chosen_id=chosen_id,
                candidate_id=night.candidate_id, label=night.label,
                bucket=night.bucket)

    def _reject_decision_anchor(error_message: str) -> HTMLResponse:
        return _rerender_entry_form_with_error(
            request=request, templates=templates, cfg=cfg,
            cache=cache, executor=executor,
            ticker=ticker, entry_date=entry_date,
            entry_price=entry_price, shares=shares,
            initial_stop=initial_stop, rationale=rationale, notes=notes,
            error_message=error_message,
            origin=origin_coerced,
            drafts=drafts,
            **_anchor_replay(),
            submitted_decision_candidate_id=None,
        )

    # D108 Branch G (CHARC 20261211T111920Z). RD ruled that an arm change
    # refuses the PREMISE THE FORM WAS BUILT ON; that premise is the GET-time
    # read, and only the posted claim carries it. The date-changed verdict
    # above is computed first and is unchanged.
    #   CONDITION 2: a claim outside ENTRY_NIGHT_ARMS is refused HERE (the
    #   hidden-anchor ladder's rule for an invalid value shape), never handed
    #   to `EntryRequest`, whose `__post_init__` would raise from inside the
    #   service. The recovery form carries its own read's arm.
    #   CONDITION 1: the claim is a statement about ONE entry date; it is
    #   honoured only when `decision_entry_date` is present and equals the
    #   submitted date. Otherwise (absent, an older tab, or a changed date the
    #   verdict did not refuse) the arm of this request's own read is passed,
    #   as before G. The service's arm stays authoritative: a claim that
    #   differs from it refuses (`record_entry`), it never writes.
    _arm_claim = decision_entry_arm.strip()
    if _arm_claim and _arm_claim not in ENTRY_NIGHT_ARMS:
        return _reject_decision_anchor(_DECISION_ENTRY_ARM_INVALID_TEXT)
    _arm_claim_bound = bool(_arm_claim) and bool(_built_date) and (
        not _date_changed)

    req = EntryRequest(
        ticker=ticker.upper(),
        entry_date=entry_date,
        entry_price=entry_price,
        shares=shares,
        initial_stop=initial_stop,
        watchlist_entry_target=watchlist_target,
        watchlist_initial_stop=watchlist_stop,
        notes=notes,
        rationale=rationale,
        event_ts=datetime.now().isoformat(timespec="seconds"),
        # Phase 4.5 — empty-string-to-None coercion at the route boundary.
        # record_entry's canonicalize_hypothesis_label also handles
        # empty/whitespace-only → None, but explicit boundary coercion
        # documents the contract.
        # D102 T2.3: on the anchored path the SERVER's label for the chosen
        # night (possibly None) replaces the posted hidden label.
        # D102 T2.3: on the anchored path the label and the candidate are the
        # SERVER's for the named night, set by `record_entry` from
        # `decision_night` on the ordinary path only (the latch's own, or
        # honest-unset, everywhere else); the posted hidden label is ignored.
        # D108 (`L-CHARC-C2`): the resting arm's "none" passes NO label
        # whatever was posted -- empty by construction at GET is not empty
        # at POST.
        hypothesis_label=(
            None if (decision_anchor_present or resting_arm_none)
            else (hypothesis_label or None)),
        candidate_id=None,
        decision_night=decision_verdict,
        # D108 round 1 (RD Branch R; CHARC 20261211T104209Z items 2-3) and
        # Branch G (CHARC 20261211T111920Z): the FORM's claim when it is bound
        # to the submitted date (condition 1, above); else the ARM of this
        # request's read, on EVERY arm (`off` included) -- the night the
        # ladder or the date check read; when neither ran, it is read on the
        # WRITE connection just before `record_entry` (below), so this path
        # opens no connection of its own (22-A3's one-connection write
        # premise). `record_entry` refuses on the ordinary path when the
        # night its write reads is on another arm.
        entry_night_arm=(
            _arm_claim if _arm_claim_bound
            else None if _route_night is None else _route_night.arm),
        # D86 T4.3 (form C): a refused anchor refuses the LABEL in
        # `record_entry` (honest-unset keys); the ENTRY is written.
        anchor_refused_by_authority=anchor_refused_by_authority,
        chart_pattern_operator=cp_operator_value,
        chart_pattern_algo=cp_algo_value,
        chart_pattern_algo_confidence=cp_conf_value,
        chart_pattern_classification_pipeline_run_id=cp_anchor_value,
        sector=sector,
        industry=industry,
        # Phase 7 Sub-C C.3 — 18 pre-trade required fields.
        # ``or None`` coerces empty form strings to NULL so nullable+CHECK
        # columns don't trip CHECK constraint failures at INSERT time
        # (CLAUDE.md gotcha 2026-05-04 — Phase 6 mistake_cost_confidence).
        # Phase 13 T2.SB6c T-A.6c.4 R6 MAJOR #2 — entry-path mapping
        # fix: UI origin=hyp-recs → EntryPath.HYP_RECS_BUTTON;
        # everything else → EntryPath.MANUAL_WEB_FORM. Without this,
        # derive_trade_origin cannot distinguish pipeline_watch_hyp_recs
        # from pipeline_watch_manual + tier (e) coverage is weak.
        entry_path=(
            EntryPath.HYP_RECS_BUTTON
            if origin_coerced == "hyp-recs"
            else EntryPath.MANUAL_WEB_FORM
        ),
        thesis=thesis or None,
        why_now=why_now or None,
        invalidation_condition=invalidation_condition or None,
        expected_scenario=expected_scenario or None,
        premortem_technical=premortem_technical or None,
        premortem_market_sector=premortem_market_sector or None,
        premortem_execution=premortem_execution or None,
        premortem_additional=premortem_additional or None,
        event_risk_present=event_risk_present,
        event_handling=event_handling or None,
        event_type=event_type or None,
        event_date=event_date or None,
        # Phase 13 T3.SB1 T-B.1.4 — auto-fill audit columns persisted on
        # the fills row by ``record_entry`` → ``insert_fill_with_event``.
        fill_origin=resolved_fill_origin,
        schwab_source_value_json=resolved_schwab_source_value_json,
        operator_corrected_value_json=(
            resolved_operator_corrected_value_json
        ),
        auto_fill_audit_at=resolved_auto_fill_audit_at,
        # Phase 13 T2.SB6c T-A.6c.4 §C.5 OQ-12 lifecycle — server-
        # re-derived pattern_evaluation_id from the 5-tier ladder
        # above (NOT operator-submitted hidden input verbatim).
        pattern_evaluation_id=resolved_pe_id,
        # Tuition-vs-error (Task 3): server-stamp the operator's explicit
        # design-intent. `... or None` coerces an unselected "" to NULL so
        # the trades.entry_intent CHECK enum isn't tripped (nullability
        # gotcha). NEVER a trusted hidden input / never label-derived.
        entry_intent=entry_intent or None,
        gap_risk_present=gap_risk_present,
        gap_risk_handling=gap_risk_handling or None,
        emotional_state_pre_trade=emo_json,
        market_regime=market_regime or None,
        catalyst=catalyst or None,
        catalyst_other_description=catalyst_other_description or None,
        manual_entry_confidence=manual_entry_confidence or None,
    )

    # 22-A3: bound BEFORE the outer try so the `finally` and the outer handler
    # can tell "the entry is durable" from "nothing landed".
    result = None
    close_error_text = None
    close_log_error_text = None
    # ================= ONE CONTINUOUS OUTER GUARD =================
    #
    # It opens BEFORE the connection and closes only after the response has
    # been returned. TWO ADJACENT guarded regions would leave an uncovered
    # instruction boundary between their exception-table ranges -- exactly
    # where a pending asynchronous exception can land.
    #
    # `BaseException`, not a roster: this is `record_entry`'s own post-commit
    # guard continued one frame out, and the contract's direction governs --
    # a durable money-bearing row reported as a failed entry is the direction
    # that causes a DOUBLE ENTRY.
    #
    # WHAT THIS DOES NOT COVER, stated rather than implied by the word
    # "continuous": the frame's own terminal return handoff lies outside this
    # suite's exception-table range, and RESPONSE DELIVERY (ASGI send,
    # streaming, client disconnect) happens after the route returns at all.
    # The guarantee is about what this route CONSTRUCTS and RETURNS.
    try:
        conn = connect(cfg.paths.db_path)
        try:
            try:
                # Bug-fix-AB: result.trade_id is no longer needed — the
                # dashboard rebuild's open_positions partial picks the new row
                # up via list_open_trades. Soft-warn / duplicate / hard-cap /
                # ValueError paths raise to the except blocks below; the
                # success path returns into the OOB-only response below.
                #
                # **22-A3 RESTORES THE ASSIGNMENT**, for a DIFFERENT reason
                # than Bug-fix-AB removed it: `EntryResult` is a statement
                # about the DURABLE STATE OF THE LEDGER, the refresh below is
                # best-effort, and the degraded response must NAME the trade.
                if req.entry_night_arm is None:
                    # D108 round 1: the route's own read when neither the
                    # ladder nor the date check read the night -- on the
                    # write connection (no transaction is open: SELECTs only),
                    # inside this guard, immediately before the write.
                    from dataclasses import replace as _dc_replace

                    from swing.trades.origin import resolve_entry_night
                    req = _dc_replace(req, entry_night_arm=resolve_entry_night(
                        conn, ticker=req.ticker,
                        entry_date=req.entry_date).arm)
                result = record_entry(
                    conn, req,
                    soft_warn=cfg.position_limits.soft_warn_open,
                    hard_cap=cfg.position_limits.hard_cap_open,
                    force=(force == "true"),
                    # 22-A: see the CLI call site. This is the surface the
                    # operator actually uses, so an omission here would make the
                    # acceptance suite's green mean nothing in production.
                    cfg=cfg,
                )
            except MissingPreTradeFieldsException as exc:
                # Phase 7 Sub-C C.4 — non-bypassable pre-trade required-field
                # gate (spec §9.3). Re-render the FULL entry form fragment
                # so the operator sees:
                #   1. an inline banner naming the missing fields,
                #   2. per-field error class markers on the missing inputs
                #      (template gates on `{% if name in vm.missing_fields %}`),
                #   3. their typed values round-tripped via the `draft_*`
                #      preservation fields (rationale/notes pattern extended
                #      to the 18 new pre-trade fields).
                # On `vm is None` (watchlist row vanished between GET and POST),
                # fall through to the banner-only error fragment — there's no
                # form context to re-render against.
                from dataclasses import replace as dc_replace
                # D108 (plan A6, 5g): built for the SUBMITTED date.
                vm = build_entry_form_vm(
                    ticker=ticker.upper(), cfg=cfg, cache=cache,
                    executor=executor, origin=origin_coerced,
                    entry_date=entry_date,
                )
                error_message = (
                    "Missing required pre-trade fields: "
                    + ", ".join(exc.missing_fields)
                )
                fresh_vm = vm
                if vm is not None:
                    # Phase 22 entry-form rider (C2): the six submitted fields
                    # and EVERY draft (the 18 pre-trade answers + the SUBMITTED
                    # design intent, verbatim, possibly "" -- the template
                    # discriminates on `is not none`, Codex R1-Major-1) come
                    # from the ONE helper every entry recovery form uses.
                    vm = _with_entry_submission(
                        vm, cfg=cfg, entry_date=entry_date,
                        entry_price=entry_price,
                        initial_stop=initial_stop, shares=shares,
                        rationale=rationale, notes=notes, drafts=drafts,
                    )
                    vm = dc_replace(
                        vm,
                        missing_fields=frozenset(exc.missing_fields),
                        # Phase 13 T3.SB1 Codex R1 Major #3 fix — preserve
                        # the submitted auto-fill anchors so the
                        # MissingPreTradeFieldsException re-render carries
                        # them back into the form (force=true retry replays
                        # the same anchor instead of substituting a fresh
                        # Schwab fetch's result).
                        # Codex R2 Minor #1 fix — also restore kind +
                        # clear advisory text when the submitted claim is
                        # populated, so the banner doesn't drift to "no
                        # match" while the hidden anchor still claims
                        # auto-fill.
                        auto_fill_schwab_source_value_json=(
                            schwab_source_value_json or None
                        ),
                        auto_fill_audit_at=auto_fill_audit_at or None,
                        auto_fill_fill_origin=(
                            fill_origin_at_form_render or "operator_typed"
                        ),
                        auto_fill_kind=(
                            "populated"
                            if (
                                schwab_source_value_json
                                and fill_origin_at_form_render in (
                                    "schwab_auto",
                                    "schwab_auto_then_operator_corrected",
                                )
                            )
                            else vm.auto_fill_kind
                        ),
                        auto_fill_advisory_text=(
                            None
                            if (
                                schwab_source_value_json
                                and fill_origin_at_form_render in (
                                    "schwab_auto",
                                    "schwab_auto_then_operator_corrected",
                                )
                            )
                            else vm.auto_fill_advisory_text
                        ),
                    )
                    # D102 T2.3: keep the operator's night if still offered.
                    vm = _with_decision_choice(vm, decision_candidate_id)
                    # D86 T4.3: a refused anchor is never replayed here.
                    if anchor_refused_by_authority:
                        vm = _restore_fresh_auto_fill(vm, fresh_vm)
                    return templates.TemplateResponse(
                        request, "partials/trade_entry_form.html.j2",
                        {"vm": vm, "error_message": error_message},
                        status_code=400,
                    )
                return templates.TemplateResponse(
                    request, "partials/trade_form_error.html.j2",
                    {
                        "error_message": error_message,
                        "missing_fields": list(exc.missing_fields),
                    },
                    status_code=400,
                )
            except SoftWarnError:
                # First submit at soft cap — render the 2-step confirm fragment.
                # Re-serialize the submitted form values so the next submit carries
                # them + force=true (spec §4.3 step 4).
                # R2 Minor 1: show the ACTUAL open_count in the banner numerator,
                # not the threshold — "5/4" when 5 are open with soft_warn=4.
                conn_count = connect(cfg.paths.db_path)
                try:
                    # 20-A B-2 (Codex R8) — a voided (phantom) open trade must not
                    # inflate the soft-warn "actual open" count.
                    from swing.trades.voided_trades import voided_trade_ids
                    _voided_oc = voided_trade_ids(conn_count)
                    actual_open = len([
                        t for t in list_open_trades(conn_count)
                        if t.id not in _voided_oc
                    ])
                finally:
                    conn_count.close()
                # Codex R1 Major 2 — soft-warn confirm must preserve the
                # chart_pattern snapshot AS-IS (spec §3.6). Without these 5
                # fields, the force=true resubmit drops the snapshot →
                # persists NULL columns or trips the cached-only gate
                # differently than what the operator saw at first submit.
                # Use the raw incoming form values (not the canonicalized
                # ``cp_*_value`` locals) so the second submit re-runs the
                # exact same canonicalization path as the first — single
                # source of truth.
                form_values = {
                    "ticker": req.ticker,
                    "entry_date": req.entry_date,
                    "entry_price": req.entry_price,
                    "shares": req.shares,
                    "initial_stop": req.initial_stop,
                    "rationale": req.rationale,
                    "notes": req.notes or "",
                    "watchlist_target": req.watchlist_entry_target or "",
                    "watchlist_stop": req.watchlist_initial_stop or "",
                    "chart_pattern_algo": chart_pattern_algo or "",
                    "chart_pattern_algo_confidence": (
                        chart_pattern_algo_confidence
                        if chart_pattern_algo_confidence is not None else ""
                    ),
                    "chart_pattern_classification_pipeline_run_id": (
                        chart_pattern_classification_pipeline_run_id
                        if chart_pattern_classification_pipeline_run_id is not None
                        else ""
                    ),
                    "chart_pattern_operator": chart_pattern_operator or "",
                    "chart_pattern_operator_other": chart_pattern_operator_other or "",
                    # Task 6 — sector/industry must round-trip through the
                    # soft-warn confirm so the force=true resubmit persists
                    # the original snapshot AS-IS. soft_warn_confirm.html.j2
                    # iterates form_values with an exclusion list; adding
                    # these keys auto-emits hidden inputs.
                    "sector": sector,
                    "industry": industry,
                    # Phase 9 Sub-bundle D Codex R3 Critical #1 — the
                    # sector/industry tamper-hardening anchor must also
                    # round-trip through soft-warn confirm. Without it the
                    # ``force=true`` resubmit arrives with no anchor and
                    # falls into the bare-cURL backward-compat skip path,
                    # silently accepting tampered sector/industry on the
                    # confirm submit. Re-emit as "" when None so the hidden
                    # input is consistent with the form's GET render.
                    "sector_industry_evaluation_run_id": (
                        sector_industry_evaluation_run_id
                        if sector_industry_evaluation_run_id is not None
                        else ""
                    ),
                    # Phase 4.5 — hypothesis_label must round-trip through
                    # the soft-warn confirm so the force=true resubmit
                    # persists the SAME label the operator saw at first
                    # submit. Without this entry, soft_warn_confirm.html.j2
                    # would emit no hidden input for the field, the second
                    # POST's hypothesis_label would default to "", and the
                    # persisted Trade.hypothesis_label would be NULL —
                    # silently dropping the snapshot. Multi-path-data-
                    # ingestion lesson 2026-04-29.
                    "hypothesis_label": hypothesis_label,
                    # Tuition-vs-error (Task 3): entry_intent must round-trip
                    # through the soft-warn confirm so a force=true resubmit
                    # persists the operator's design-intent choice (and an
                    # explicit Unclassified "" stays "" -> NULL, never re-
                    # suggested). Verbatim submitted string; the confirm
                    # template's form_values.items() loop auto-emits the hidden
                    # input (recurring CLAUDE.md gotcha: hidden anchors driving
                    # POST-time behavior MUST round-trip through form_values).
                    "entry_intent": entry_intent,
                    # Task 8 (R4-Major-1) — origin must round-trip through the
                    # soft-warn confirm so (a) the force=true resubmit's POST
                    # carries origin back; (b) the confirm partial's colspan +
                    # Cancel target match the originating surface. The
                    # form_values.items() loop in soft_warn_confirm.html.j2
                    # auto-emits the hidden <input name="origin"> because
                    # 'origin' is not in the banner-only exclusion list.
                    "origin": origin_coerced,
                    # Phase 7 Sub-C C.4 follow-up — the 18 pre-trade fields
                    # must round-trip through the soft-warn confirm fragment
                    # so the force=true resubmit carries them back through.
                    # Without this, the second POST loses the operator's
                    # typed values → MissingPreTradeFieldsException → 400 +
                    # data loss. ``or ""`` is correct here (these are HTML
                    # form values; the route's downstream ``or None`` coerces
                    # empty strings to NULL where columns allow it). The
                    # int-typed event/gap_risk_present fields render as "0"
                    # / "1" / "" so the second POST's ``int | None = Form()``
                    # binding succeeds.
                    "thesis": thesis or "",
                    "why_now": why_now or "",
                    "invalidation_condition": invalidation_condition or "",
                    "expected_scenario": expected_scenario or "",
                    "premortem_technical": premortem_technical or "",
                    "premortem_market_sector": premortem_market_sector or "",
                    "premortem_execution": premortem_execution or "",
                    "premortem_additional": premortem_additional or "",
                    "event_risk_present": (
                        str(event_risk_present)
                        if event_risk_present is not None else ""
                    ),
                    "event_handling": event_handling or "",
                    "event_type": event_type or "",
                    "event_date": event_date or "",
                    "gap_risk_present": (
                        str(gap_risk_present)
                        if gap_risk_present is not None else ""
                    ),
                    "gap_risk_handling": gap_risk_handling or "",
                    # Multi-select: store as list so the template emits ONE
                    # hidden input per vocabulary value selected. The
                    # soft_warn_confirm.html.j2 special-cases list values to
                    # avoid the str(["calm","focused"]) → "['calm', 'focused']"
                    # round-trip-lossy degenerate case.
                    "emotional_state_pre_trade": list(emo_clean),
                    "manual_entry_confidence": manual_entry_confidence or "",
                    "market_regime": market_regime or "",
                    "catalyst": catalyst or "",
                    "catalyst_other_description": (
                        catalyst_other_description or ""
                    ),
                    # Phase 13 T3.SB1 T-B.1.4 — auto-fill hidden anchors MUST
                    # round-trip through the soft-warn confirm fragment per
                    # CLAUDE.md gotcha "Form-render hidden anchors driving
                    # POST-time validation MUST round-trip through soft-warn
                    # confirm form_values dict" + Phase 9 Sub-bundle D R3
                    # Critical #1 LOCK + dispatch brief §5 watch item 9.
                    # Without this, a tampered force=true resubmit would
                    # silently drop the anchors → fill_origin defaults to
                    # 'operator_typed' on the persisted fill row even when
                    # the original submit was 'schwab_auto'.
                    "schwab_source_value_json": schwab_source_value_json or "",
                    "auto_fill_audit_at": auto_fill_audit_at or "",
                    "fill_origin_at_form_render": (
                        fill_origin_at_form_render or ""
                    ),
                    # Phase 13 T2.SB6c T-A.6c.4 Codex R1 MAJOR #1 closure —
                    # PE anchor fields MUST round-trip through the soft-warn
                    # confirm fragment. Without these 3 keys, a hyp-rec-
                    # anchored entry that hits the soft cap would resubmit
                    # with force=true but no pattern_evaluation_id; the
                    # 5-tier ladder treats anchor-absent as bare-cURL path
                    # and persists trade with pattern_evaluation_id=NULL,
                    # violating OQ-12 closure + the recurring CLAUDE.md
                    # gotcha "Form-render hidden anchors driving POST-time
                    # validation MUST round-trip through soft-warn confirm".
                    # Values come verbatim from the operator-submitted form;
                    # the force=true resubmit re-validates via the 5-tier
                    # ladder so any tampered anchor is rejected.
                    "pattern_evaluation_id": pe_anchor_raw,
                    "claimed_pattern_evaluation_anchor": pe_claim_raw,
                    "pipeline_run_id_at_form_render": pe_pipeline_raw,
                    # D102 T2.3: the decision-night choice and its anchor
                    # round-trip VERBATIM, so the force=true resubmit
                    # re-runs the same ladder and server-stamp (the
                    # hidden-anchor round-trip gotcha).
                    "decision_candidate_id": decision_candidate_id,
                    "decision_nights_anchor": decision_nights_anchor,
                    # D108: the date the form was built for round-trips
                    # VERBATIM, so the force=true resubmit reads the same
                    # date-changed verdict (here: none, the dates agreed).
                    "decision_entry_date": decision_entry_date,
                    # D108 Branch G: the arm claim round-trips VERBATIM
                    # beside its date, so the force=true resubmit binds the
                    # same claim to the same date.
                    "decision_entry_arm": decision_entry_arm,
                    "open_count": actual_open,
                    "soft_warn": cfg.position_limits.soft_warn_open,
                    "hard_cap": cfg.position_limits.hard_cap_open,
                }
                return templates.TemplateResponse(
                    request, "partials/soft_warn_confirm.html.j2",
                    {"form_values": form_values},
                )
            except DuplicateOpenPositionError as exc:
                # Spec §5.1 case 1: re-render form with submitted values preserved
                # so the user sees the conflict without losing typed inputs.
                # Task 8 (R4-Major-1): pass ``origin=origin_coerced`` so the
                # re-render's colspan + Cancel target match the originating
                # surface (hyp-recs vs watchlist).
                from dataclasses import replace as dc_replace
                # D108 (plan A6, 5g): built for the SUBMITTED date.
                vm = build_entry_form_vm(
                    ticker=ticker.upper(), cfg=cfg, cache=cache, executor=executor,
                    origin=origin_coerced, entry_date=entry_date,
                )
                fresh_vm = vm
                if vm is not None:
                    # Phase 22 entry-form rider (C2): the six submitted fields
                    # (`input_shares` is the user's submitted count) and every
                    # draft come from the ONE helper every entry recovery form
                    # uses -- the duplicate 400 kept no answers before.
                    vm = _with_entry_submission(
                        vm, cfg=cfg, entry_date=entry_date,
                        entry_price=entry_price,
                        initial_stop=initial_stop, shares=shares,
                        rationale=rationale, notes=notes, drafts=drafts,
                    )
                    vm = dc_replace(
                        vm,
                        # Phase 13 T3.SB1 Codex R1 Major #3 + R2 Minor #1
                        # fix — preserve the submitted auto-fill anchors AND
                        # restore kind/advisory on the duplicate-position
                        # re-render path so the operator's original anchor +
                        # banner state isn't overwritten by a fresh Schwab
                        # fetch's stale advisory.
                        auto_fill_schwab_source_value_json=(
                            schwab_source_value_json or None
                        ),
                        auto_fill_audit_at=auto_fill_audit_at or None,
                        auto_fill_fill_origin=(
                            fill_origin_at_form_render or "operator_typed"
                        ),
                        auto_fill_kind=(
                            "populated"
                            if (
                                schwab_source_value_json
                                and fill_origin_at_form_render in (
                                    "schwab_auto",
                                    "schwab_auto_then_operator_corrected",
                                )
                            )
                            else vm.auto_fill_kind
                        ),
                        auto_fill_advisory_text=(
                            None
                            if (
                                schwab_source_value_json
                                and fill_origin_at_form_render in (
                                    "schwab_auto",
                                    "schwab_auto_then_operator_corrected",
                                )
                            )
                            else vm.auto_fill_advisory_text
                        ),
                    )
                    # D102 T2.3: keep the operator's night if still offered.
                    vm = _with_decision_choice(vm, decision_candidate_id)
                    # D86 T4.3: a refused anchor is never replayed here.
                    if anchor_refused_by_authority:
                        vm = _restore_fresh_auto_fill(vm, fresh_vm)
                    return templates.TemplateResponse(
                        request, "partials/trade_entry_form.html.j2",
                        {"vm": vm, "error_message": str(exc)},
                        status_code=400,
                    )
                # Fallback (watchlist row gone between GET and POST): use banner-only fragment.
                return templates.TemplateResponse(
                    request, "partials/trade_form_error.html.j2",
                    {"error_message": str(exc)},
                    status_code=400,
                )
            except HardCapError as exc:
                # Hard cap: do NOT re-render the form — re-submitting won't succeed
                # until a position is closed (spec §8 "No UI bypass for hard-cap").
                return templates.TemplateResponse(
                    request, "partials/trade_form_error.html.j2",
                    {"error_message": str(exc)},
                    status_code=400,
                )
            except DecisionNightRefusedError as exc:
                # D102 T2.3's 400, raised by `record_entry` after the latch
                # outcome, only where the write would use the named night (RD
                # item A = B). Nothing was written.
                return _reject_decision_anchor(
                    exc.text or _DECISION_NIGHT_NOT_OFFERED_TEXT)
            except EntryInputDomainError as exc:
                # D86 / Codex R1-3: the service's input-domain refusal (a
                # subclass of `ValueError`, so ABOVE the generic handler, which
                # re-raises) is the standing 400 with the form handed back.
                return _rerender_entry_form_with_error(
                    request=request, templates=templates, cfg=cfg, cache=cache,
                    executor=executor, ticker=ticker, entry_date=entry_date,
                    entry_price=entry_price, shares=shares,
                    initial_stop=initial_stop, rationale=rationale, notes=notes,
                    error_message=f"Trade entry rejected: {exc}",
                    origin=origin_coerced,
                    drafts=drafts,
                    **_anchor_replay(),
                    submitted_decision_candidate_id=decision_candidate_id,
                )
            except PatternEvaluationAnchorError as exc:
                # 22-A EXT-2 — THE RELOCATED GUARD'S REFUSAL, RENDERED AS THE
                # SAME 400 THIS ROUTE USED TO MAKE (review 22A-R9-03).
                #
                # `PatternEvaluationAnchorError` subclasses `ValueError`, so
                # WITHOUT this clause the handler below re-raises it (its message
                # carries no "chart_pattern") and the operator gets a 500 on a
                # refusal the system means to make. The clause must stay ABOVE the
                # `except ValueError` for the same reason.
                return _reject_pe_anchor(str(exc))
            except ValueError as exc:
                # Code-review I1 (plan §Task 5.4 lines 3801-3802) —
                # _validate_chart_pattern_invariant in
                # swing/data/repos/trades.py raises ValueError when a tampered
                # POST passes the cached-only gate but violates the
                # cross-column rule (e.g. algo='flag' + confidence=None +
                # valid run_id). Convert to the standard 400 + re-rendered
                # form pattern so a hand-crafted POST cannot produce a generic
                # 500. Only catch chart_pattern-flagged messages — re-raise
                # any other ValueError from deeper service/persistence layers
                # so we don't silently swallow unrelated failures as if they
                # were operator input errors.
                if "chart_pattern" not in str(exc):
                    raise
                return _rerender_entry_form_with_error(
                    request=request, templates=templates, cfg=cfg, cache=cache,
                    executor=executor, ticker=ticker, entry_date=entry_date,
                    entry_price=entry_price, shares=shares,
                    initial_stop=initial_stop, rationale=rationale, notes=notes,
                    error_message=(
                        f"Chart-pattern fields failed validation: {exc}. Please "
                        "contact a developer if the form was not manually altered."
                    ),
                    origin=origin_coerced,
                    drafts=drafts,
                    **_anchor_replay(),
                    submitted_decision_candidate_id=decision_candidate_id,
                )
            except sqlite3.IntegrityError as exc:
                # Codex R1 Major 1 — tampered hidden-form-field POST that slips
                # past the cross-column ValueError invariant can still trip the
                # schema-level guards at INSERT time:
                #   (a) CHECK constraint on chart_pattern_algo (algo not in the
                #       ('none','flag') enum). The error message includes the
                #       column name verbatim, e.g.:
                #         "CHECK constraint failed: chart_pattern_algo IS NULL
                #          OR chart_pattern_algo IN ('none','flag')"
                #   (b) FOREIGN KEY constraint on
                #       chart_pattern_classification_pipeline_run_id (anchor id
                #       does not point to an existing pipeline_runs row). The
                #       FK error message is GENERIC ("FOREIGN KEY constraint
                #       failed") with no column hint — but the trades table has
                #       exactly one FK column (this one), so an FK failure on
                #       this code path is unambiguous when ``cp_anchor_value``
                #       was non-None.
                # Both cases must surface as the standard 400 + re-rendered
                # form pattern, not a generic 500. Re-raise IntegrityErrors
                # not attributable to chart_pattern (e.g., the partial unique
                # index ux_trades_one_open_per_ticker, already mapped to
                # DuplicateOpenPositionError upstream — but defense in
                # depth).
                msg = str(exc)
                # V1: schema-message-coupled — substring-matches CHECK constraint
                # text; forward hardening = pre-insert FK existence check.
                chart_pattern_check = any(col in msg for col in (
                    "chart_pattern_algo",
                    "chart_pattern_algo_confidence",
                    "chart_pattern_classification_pipeline_run_id",
                ))
                chart_pattern_fk = (
                    "FOREIGN KEY constraint failed" in msg
                    and cp_anchor_value is not None
                )
                if not (chart_pattern_check or chart_pattern_fk):
                    raise
                return _rerender_entry_form_with_error(
                    request=request, templates=templates, cfg=cfg, cache=cache,
                    executor=executor, ticker=ticker, entry_date=entry_date,
                    entry_price=entry_price, shares=shares,
                    initial_stop=initial_stop, rationale=rationale, notes=notes,
                    error_message=(
                        f"Chart-pattern fields failed validation: {exc}. Please "
                        "contact a developer if the form was not manually altered."
                    ),
                    origin=origin_coerced,
                    drafts=drafts,
                    **_anchor_replay(),
                    submitted_decision_candidate_id=decision_candidate_id,
                )
        finally:
            # **THE DURABILITY BOUNDARY IS THE BINDING OF `result`.**
            # `close()` can raise, and the pre-arc code ran it AFTER a durable
            # result existed and BEFORE anything could catch it -- so a
            # failing close became the refusal-shaped 500 over a durable row.
            #
            # THE ASYMMETRY IS THE POINT: before the durable fact exists an
            # error is the honest answer, so `result is None` RE-RAISES and
            # every pre-existing refusal path is byte-unchanged. After it
            # exists, an error is a wrong answer in the expensive direction.
            try:
                conn.close()
            except BaseException as exc:  # noqa: BLE001 -- the CLASS
                if result is None:
                    raise
                # AND IT IS RECORDED DURABLY, NOT ONLY SHOWN (Codex
                # A3-AR-05). When the refresh SUCCEEDS this path returns an
                # ordinary 200 carrying the warning, and before this call it
                # left NO durable trace at all.
                #
                # **THE DIAGNOSTIC IS RENDERED BEFORE LOGGING, AND THE LOGGER
                # IS GIVEN THE STRING** (Codex A3R4-05). Handing the exception
                # OBJECT to a formatting handler lets a hostile `__str__`
                # mutate it, so a warning built from it AFTERWARDS would
                # describe a failure other than the one caught. The six
                # cleanup sites got full evidence preservation; these
                # arc-owned diagnostic paths get the cheaper half of the same
                # idea -- render once, then log the render.
                close_error_text = safe_text(exc)
                _close_log_error = log_contained(
                    log,
                    "22-A3: trade %s IS DURABLE and CLOSING the database "
                    "connection afterwards RAISED (%s); the ledger is "
                    "unaffected and a degraded-success response is returned.",
                    result.trade_id, close_error_text)
                if _close_log_error is not None:
                    close_log_error_text = safe_text(_close_log_error)

        # ============ POST-DURABILITY, INSIDE THE SAME OUTER TRY ============
        #
        # `record_entry` HAS RETURNED, so the entry is DURABLE by contract.
        # Everything below is a PAGE REFRESH. Before 22-A3 a failure here
        # reached the app-wide handler at `swing/web/app.py` which -- because
        # `entry-form-` is a row-swap target and `base.html.j2` makes 5xx
        # SWAP -- put a `banner-degraded` alert in the form's OWN ROW at 500:
        # the same surface, class and position the duplicate-position and
        # hard-cap REFUSALS use. The operator could not tell a refused entry
        # from a durable one, and the refusal reading is retry-inviting.
        post_commit_warnings = _post_commit_warnings(
            result, close_error_text, close_log_error_text)

        # Bug-fix-AB (2026-04-29): pure-OOB response architecture.
        #
        # Background. The prior architecture emitted the new open-position
        # `<tr>` as PRIMARY content (no `hx-swap-oob`) plus OOB chunks for
        # `#status-strip`, `#watchlist-top5`, and (on hyp-recs origin)
        # `#hypothesis-recommendations`. Two production-confirmed bugs:
        #
        #   Bug A: the form's `hx-target="closest tr" hx-swap="outerHTML"`
        #     directs HTMX to replace the form's `<tr>` (in the SOURCE tbody —
        #     watchlist or hyp-recs). The new open-position row briefly lands
        #     in that source tbody, then OOB rebuilds nuke it. Nothing in the
        #     response targets `#open-positions`, so the open-positions table
        #     never updates without a hard refresh.
        #
        #   Bug B: a leading `<tr>` in the response triggers HTMX's
        #     `makeFragment` to wrap the whole response in a synthetic
        #     `<table><tbody>` for parsing. HTML5 nested-table parse rules
        #     then DROP the `<table>`s inside the OOB `<section>` chunks
        #     during the browser-side fragment parse. Operator's DevTools
        #     capture (2026-04-29) confirmed `htmx:oobAfterSwap` fires for
        #     `#watchlist-top5` but the post-swap DOM contains only the `<h2>`
        #     heading — the `<table>` and rows vanished at parse time.
        #
        # Fix. Make the response purely OOB: NO `<tr>` at fragment root.
        # The new row reaches `#open-positions` via an OOB swap that mirrors
        # `partials/prices_refresh_container.html.j2`'s pattern. Primary swap
        # content is empty; HTMX's `makeFragment` does not wrap-in-`<table>`;
        # foster-parenting/nested-table-stripping does not fire; OOB chunks
        # parse and apply cleanly. The form's `<tr>` (in the source tbody)
        # disappears as a side-effect of the watchlist-top5 / hyp-recs OOB
        # rebuild that replaces its containing section.
        dashboard_vm = build_dashboard(cfg=cfg, cache=cache, executor=executor,
                                       ohlcv_cache=request.app.state.ohlcv_cache)

        status_strip_html = templates.get_template("partials/status_strip.html.j2").render(
            request=request, vm=dashboard_vm,
        )
        open_positions_html = templates.get_template(
            "partials/open_positions.html.j2"
        ).render(request=request, vm=dashboard_vm)
        watchlist_section_html = templates.get_template(
            "partials/watchlist_top5_section.html.j2"
        ).render(request=request, vm=dashboard_vm)

        # Emit the `#hypothesis-recommendations` OOB rebuild on EVERY origin
        # (R1 Codex review of the pure-OOB architecture, 2026-04-29). The
        # prior gating on `origin_coerced == "hyp-recs"` was unsound: the
        # SAME ticker can plausibly appear on the watchlist AND in hyp-recs
        # simultaneously (both surfaces source from candidates + watchlist
        # under the latest eval). A watchlist-origin entry that traded such
        # a ticker would update open-positions + watchlist correctly but
        # leave the hyp-recs panel STALE — the just-traded ticker would
        # remain visible in the recommendations table on the dashboard until
        # the next interaction. Always-rebuild ensures cross-section
        # consistency on every successful entry.
        #
        # Render the OOB chunk from `dashboard_vm` directly (R2 Codex review
        # 2026-04-29 Major 1). `build_dashboard` already ran (line above) AND
        # already applies the Bug-fix-C exclude-open-positions filter to its
        # inline hyp-recs construction, so `dashboard_vm.active_recommendations`
        # is the correct post-write hyp-recs state. Reusing it (instead of a
        # second `build_hyp_recs_section(...)` call) avoids a redundant DB
        # snapshot + matcher run + price fetch AFTER `record_entry` has
        # already committed — narrowing the post-write failure surface so a
        # transient downstream error cannot flip a successful entry into a
        # 500 response. Single source of truth for the hyp-recs panel state
        # within this request.
        #
        # The partial is the SOLE source of the section markup (CLAUDE.md
        # "HTMX OOB-swap partial drift" gotcha) — render it via
        # `.render(..., oob=True)`. The `oob=True` branch ALWAYS emits the
        # `#hypothesis-recommendations` element (with `hx-swap-oob="true"`),
        # even when the rebuild surfaces zero recommendations, so HTMX always
        # has a valid swap target on the dashboard. On pages that don't
        # carry the target id (e.g., standalone /watchlist), HTMX silently
        # skips the OOB swap — emitting the chunk is harmless there.
        #
        # `vm=dashboard_vm` works because the partial reads only
        # `vm.active_recommendations` — the same field name on both
        # `DashboardVM` and `HypRecsSectionVM`. Duck-typed VM contract
        # (CLAUDE.md base-layout VM rule applies only when base.html.j2
        # dereferences the field; here it's the per-section partial that
        # consumes the field, with the same shape on both VM types).
        hyp_recs_section_html = templates.get_template(
            "partials/hypothesis_recommendations.html.j2"
        ).render(request=request, vm=dashboard_vm, oob=True)

        # **ALWAYS EMITTED.** `#entry-notice` is STATEFUL: a prior warning
        # response replaced the empty container with a visible banner and
        # kept the id. Emitting nothing here would leave trade N's "WAS
        # RECORDED" banner on screen beside trade N+1. An ordinary entry
        # therefore emits the chunk EMPTY, which clears it.
        notice_html = _entry_notice_html(
            templates, request, trade_id=result.trade_id,
            warnings=post_commit_warnings, render_failure=None)
        return HTMLResponse(Markup(
            f'{notice_html}'
            f'<div id="status-strip" hx-swap-oob="true">{status_strip_html}</div>'
            f'<div id="open-positions" hx-swap-oob="true">'
            f'{open_positions_html}'
            f'</div>'
            f'<section id="watchlist-top5" hx-swap-oob="true">'
            f'{watchlist_section_html}'
            f'</section>'
            f'{hyp_recs_section_html}'
        ))
    # THE SINGLE OUTER HANDLER. It covers the connection block and its
    # `finally`'s tail, the warning assembly, the refresh, the four renders
    # and the response construction, with NO GAP anywhere between them.
    except BaseException as post_bind_error:  # noqa: BLE001 -- the CLASS
        if result is None:
            raise
        # Rendered ONCE, before logging (Codex A3R4-05).
        post_bind_error_text = safe_text(post_bind_error)
        log_error = log_contained(
            log,
            "22-A3: trade %s IS DURABLE and a step AFTER the entry failed "
            "(%s). A DEGRADED-SUCCESS response is returned naming the trade; "
            "reporting a durable write as a failure is what causes a double "
            "entry.",
            result.trade_id, post_bind_error_text)
        notice_warnings = _post_commit_warnings(
            result, close_error_text, close_log_error_text)
        if log_error is not None:
            notice_warnings = notice_warnings + (
                f"the ERROR log for this degraded response could not be "
                f"emitted cleanly -- a logging handler RAISED "
                f"({safe_text(log_error)}). Some sinks may have received the "
                f"record and some may not; the ledger is unaffected.",)
        return HTMLResponse(Markup(_entry_notice_html(
            templates, request, trade_id=result.trade_id,
            warnings=notice_warnings,
            render_failure=post_bind_error_text)))


# The claims ``exit_post`` treats as an auto-fill claim (its
# ``claimed_auto_fill``). A restore requires one (ruling (c)).
_EXIT_AUTO_FILL_CLAIMS = ("schwab_auto", "schwab_auto_then_operator_corrected")

_EXIT_AUTO_FILL_REFRESH_NOTICE = (
    "Schwab auto-fill: the Schwab fill list changed since this form was "
    "rendered, or could not be re-read, so the auto-fill selection was "
    "refreshed. Check the date, price, shares and selected fill before "
    "re-submitting."
)

# D79 (orchestrator K5): the exit POST's three confirm-protocol messages.
# ASKED: the flags render with their texts and a Confirm button. RE-CONFIRM:
# a claimed anchor's flags were dropped because the form can no longer carry
# the selection they ask about (FORK 3, G1). VOID: a Confirm whose Schwab
# list changed (or could not be re-read) since the question was asked.
_EXIT_FLAGS_ASKED_TEXT = "Confirm or retype before recording."
_EXIT_FLAGS_RECONFIRM_TEXT = (
    "Nothing was recorded: the Schwab order list must be re-confirmed before "
    "this exit can be recorded. Check the selected fill and the values below, "
    "then submit again."
)
_EXIT_CONFIRM_VOID_TEXT = (
    "Nothing was recorded: the Schwab order list changed since the question "
    "was asked, or could not be re-read, so the confirmation is void. Check "
    "the selected fill and the values below, then submit again."
)


#: ``_rerender_exit_form_with_error``'s "no VM was prefetched" default,
#: distinct from a prefetched ``None`` (RA-04).
_EXIT_VM_NOT_PREFETCHED = object()

# D79 executing Fork R6-01 (CHARC, branch A): the raw rung's refusal text.
_EXIT_RAW_ANCHOR_UNREADABLE_TEXT = (
    "Trade exit rejected: the order identity in the submitted auto-fill "
    "anchor is unreadable (a padded, blank, non-text or repeated order or "
    "symbol key, or a document that cannot be decoded), so nothing was "
    "recorded. The form has been regenerated with a fresh anchor; re-open the "
    "form to recover."
)


def _exit_raw_anchor_is_refused(raw: str) -> bool:
    """THE RAW RUNG, the FIRST rung of the exit anchor ladder (D79 executing
    Fork R6-01, CHARC branch A): does the ONE authority,
    ``canonical_envelope_identity``, REFUSE the browser's raw anchor string?

    WHY IT IS FIRST, before ``json.loads``. Every later rung reads the
    anchor through ``json.loads``, which keeps the LAST of duplicate keys --
    a third reading of identity beside the authority's, the reason the plan
    stage named for having ONE authority. And the selected map entry's order
    id later REPLACES the top-level one, so a document the authority refuses
    would be REPAIRED on input instead of refused: normalisation on input,
    the thing CHARC's FORK 2 forbade on write. The authority's refusal set is
    this codebase's definition of an unreadable identity document, and a
    refused raw anchor says something about the CLIENT, which is what the
    ladder exists to act on. A canonical reading, including one that names
    no order, passes to the existing tiers unchanged. A document that cannot
    be decoded is refused here (the authority fails closed on it), so tier
    (a) below now answers only the one decodable non-object it still sees,
    a JSON ``null``.

    WHAT FORK 2'S PRODUCER RUNG STILL OWNS. This rung reads the ROOT keys of
    the INPUT (RD's FORK 1 width, the authority's top-level id). The
    producer check over the envelope ABOUT TO BE PERSISTED guards the
    PERSISTED identity: a padded id inside the SELECTED MAP ENTRY is nested,
    so it passes this rung, becomes the produced envelope's top-level id,
    and is refused there. The two rungs are not redundant.

    NOT GATED ON THE CLAIM (encoding 22, cell 7). The browser never sends an
    anchor without its claim, so only a non-browser client reaches the
    unclaimed case; the refusal is a statement about that client either way.
    """
    return canonical_envelope_identity(raw).state == ENVELOPE_REFUSED


def _exit_values_well_formed(date_value: object, price_value: object,
                             shares_value: object) -> bool:
    """Tier (d)'s value-shape predicate, ONE spelling for every place an
    exit POST reads date / price / quantity out of the client-editable
    envelope: an ISO ``YYYY-MM-DD`` string, a finite number that is not a
    bool, an int that is not a bool. The top-level quartet is judged by it
    at tier (d); the SELECTED map entry is judged by it before its values
    are written to the persisted top level (D79 T6).

    A JSON int too large for a float (``float()`` raises ``OverflowError``)
    is not a finite number, so it is NOT well formed (D79-A-02): the caller
    answers 400 with the anchor cleared, never a 500. The quantity is held
    to the same bound as the price (A-F02): an int that cannot convert to a
    finite float is not well formed either."""
    import math as _math
    from datetime import date as _date_cls

    if not isinstance(date_value, str):
        return False
    try:
        _date_cls.fromisoformat(date_value)
    except (TypeError, ValueError):
        return False
    if not (
        isinstance(price_value, (int, float))
        and not isinstance(price_value, bool)
    ):
        return False
    if not (
        isinstance(shares_value, int) and not isinstance(shares_value, bool)
    ):
        return False
    try:
        return (_math.isfinite(float(price_value))
                and _math.isfinite(float(shares_value)))
    except OverflowError:
        return False


def _exit_candidates_maps_equal(vm, submitted_envelope: dict) -> bool:
    """Ruling (d), d2-strict: may a refused exit POST's SUBMITTED anchor be
    restored over the fresh re-render?  True ONLY when the fresh fetch is
    ``populated`` AND its ``candidates_map`` equals the submitted
    ``candidates_map`` as parsed JSON.

    The two maps are compared as their canonical serializations
    (``json.dumps(..., sort_keys=True)``) of the PARSED values: key order and
    whitespace do not count, and JSON types do -- a bare Python ``==`` over
    the parsed maps would call ``3``, ``3.0`` and ``true`` equal. The fresh
    map is built by ``resolve_exit_auto_fill`` from a fetch that excludes
    every broker order id the authority (``canonical_envelope_identity``,
    through ``swing.trades.exit.recorded_exit_identities``) reads from ANY
    recorded non-entry fill, on any trade, so equality means the restored
    envelope offers exactly the fresh list.
    """
    import json as _json

    if vm.auto_fill_kind != "populated":
        return False
    if "candidates_map" not in submitted_envelope:
        return False
    try:
        fresh_envelope = _json.loads(vm.auto_fill_schwab_source_value_json or "")
    except Exception:  # noqa: BLE001 -- any unparseable fresh anchor: no restore
        return False
    if not isinstance(fresh_envelope, dict):
        return False
    fresh_map = fresh_envelope.get("candidates_map")
    if not isinstance(fresh_map, dict) or not fresh_map:
        return False
    try:
        return (
            _json.dumps(fresh_map, sort_keys=True)
            == _json.dumps(submitted_envelope["candidates_map"], sort_keys=True)
        )
    except Exception:  # noqa: BLE001 -- e.g. RecursionError: no restore
        return False


def _rerender_exit_form_with_error(
    *, request: Request, templates, cfg, cache, executor, trade_id: int,
    exit_date: str, exit_price: float, shares: int, reason: str,
    notes: str | None, error_message: str,
    submitted_schwab_source_value_json: str | None = None,
    submitted_envelope: dict | None = None,
    submitted_auto_fill_audit_at: str | None = None,
    submitted_fill_origin_at_form_render: str | None = None,
    submitted_selected_signature_hash: str | None = None,
    flags: tuple = (),
    flags_void_error_message: str | None = None,
    fresh_vm=_EXIT_VM_NOT_PREFETCHED,
    refresh_notice: bool = False,
) -> HTMLResponse:
    """Re-render the exit form at 400 after a refused POST, KEEPING what the
    operator typed and, when it is safe, the anchor he submitted (RD 1(iii) /
    22-F AL-6; the rulings are in
    ``docs/superpowers/plans/2026-09-28-exit-rerender-anchor.ledger.md``).
    The exit twin of ``_rerender_entry_form_with_error``, and deliberately
    NOT a copy of it.

    The VM is rebuilt by ``build_exit_form_vm``, which FETCHES: the fresh
    candidate list, anchor and advisory are the baseline. The typed date,
    price, shares, notes and reason are laid over it (ruling (e)). Typed
    shares are kept even after an "exceeds remaining" refusal; the template
    still renders the DB's ``remaining_shares`` as ``max=``, so the browser
    blocks the resubmit until they are corrected.

    The ``submitted_*`` arguments are passed ONLY for a CLAIMED anchor whose
    envelope parsed to a dict (ruling (c), the same gate as the POST's
    stamping branch); ``_reject_anchor`` never passes them, so a rejected
    anchor is never echoed. Given them, the SUBMITTED triple is restored only
    under ruling (d)'s gate (``_exit_candidates_maps_equal``): kind
    ``populated``, the submitted claim, and the FRESH advisory, which keeps
    the D31 possible-duplicate notices (ruling (b)). Otherwise the fresh
    anchor stands -- under a degraded or parity re-fetch that is no anchor at
    all, so the retry records ``operator_typed`` -- and the refresh notice
    says so. Unlike entry, exit does NOT restore under parity: the fresh
    list is what enforces the already-recorded-order exclusion.

    D79 (orchestrator K5; executing FORK 3, G1): ``flags`` are the questions
    a POST must ask before it records. For a CLAIMED anchor they render ONLY
    when the anchor is restored: a flag is about a selection, and when the
    form can no longer carry that selection (a map-less legacy envelope, a
    fresh fetch that is not ``populated``, or a fresh list that differs) the
    question cannot be answered truthfully, so the flags are DROPPED, the
    refresh notice shows, and ``flags_void_error_message`` replaces the
    error. An unclaimed submission's flags always render. ``fresh_vm`` is a
    VM the caller already fetched (the d2 check of a confirm), so the
    re-render does not fetch Schwab a second time; ``refresh_notice`` shows
    the notice when no submitted anchor is offered (a VOID confirmation).
    """
    from dataclasses import replace as dc_replace
    # A PREFETCHED ``None`` (the trade is gone or closed) is a result, not
    # an absence: it renders the banner-only fragment without a second
    # build (Reviewer A R2, RA-04). Only the sentinel means "not fetched".
    vm = build_exit_form_vm(
        trade_id=trade_id, cfg=cfg, cache=cache, executor=executor,
    ) if fresh_vm is _EXIT_VM_NOT_PREFETCHED else fresh_vm
    if vm is None:
        # The trade is closed or gone: banner-only fragment.
        return templates.TemplateResponse(
            request, "partials/trade_form_error.html.j2",
            {"error_message": error_message},
            status_code=400,
        )
    vm = dc_replace(
        vm,
        exit_date=exit_date,
        exit_price=exit_price,
        input_shares=shares,
        notes=notes or "",
        selected_reason=reason,
    )
    claimed_anchor = (
        submitted_schwab_source_value_json is not None
        and isinstance(submitted_envelope, dict)
        and submitted_fill_origin_at_form_render in _EXIT_AUTO_FILL_CLAIMS
    )
    restored = False
    if claimed_anchor:
        if _exit_candidates_maps_equal(vm, submitted_envelope):
            restored = True
            # Ruling (a): re-check the operator's pick BY HASH in the FRESH
            # list. Under the gate the hashes are the submitted ones by
            # construction; a hash not in the list leaves the default.
            selected_index = next(
                (
                    i for i, cand in enumerate(vm.auto_fill_candidates or ())
                    if submitted_selected_signature_hash is not None
                    and cand.signature_hash == submitted_selected_signature_hash
                ),
                None,
            )
            vm = dc_replace(
                vm,
                auto_fill_schwab_source_value_json=(
                    submitted_schwab_source_value_json
                ),
                # VERBATIM, not ``or None``: the template renders the value
                # into a hidden input, and a None would render as the text
                # "None" and be persisted as the audit stamp on the retry.
                auto_fill_audit_at=submitted_auto_fill_audit_at or "",
                auto_fill_fill_origin=submitted_fill_origin_at_form_render,
                auto_fill_kind="populated",
                selected_candidate_index=selected_index,
            )
        else:
            vm = dc_replace(
                vm, auto_fill_refresh_notice=_EXIT_AUTO_FILL_REFRESH_NOTICE,
            )
    if refresh_notice:
        vm = dc_replace(
            vm, auto_fill_refresh_notice=_EXIT_AUTO_FILL_REFRESH_NOTICE,
        )
    if flags and claimed_anchor and not restored:
        # FORK 3 (G1): a question about a selection the form no longer
        # carries is void; the operator re-confirms on the fresh list.
        flags = ()
        if flags_void_error_message is not None:
            error_message = flags_void_error_message
    vm = dc_replace(vm, exit_flags=tuple(flags))
    return templates.TemplateResponse(
        request, "partials/trade_exit_form.html.j2",
        {"vm": vm, "error_message": error_message},
        status_code=400,
    )


@router.get("/trades/{trade_id}/exit/form", response_class=HTMLResponse)
def exit_form(request: Request, trade_id: int):
    cfg = apply_overrides(request.app.state.cfg)
    cache = request.app.state.price_cache
    executor = request.app.state.price_fetch_executor
    templates = request.app.state.templates
    vm = build_exit_form_vm(trade_id=trade_id, cfg=cfg, cache=cache, executor=executor)
    if vm is None:
        raise HTTPException(status_code=404, detail=f"Trade #{trade_id} not found or not open")
    return templates.TemplateResponse(
        request, "partials/trade_exit_form.html.j2", {"vm": vm},
    )


@router.post("/trades/{trade_id}/exit", response_class=HTMLResponse)
async def exit_post(
    request: Request,
    trade_id: int,
    exit_date: str = Form(...),
    exit_price: float = Form(...),
    shares: int = Form(...),
    reason: str = Form(...),
    notes: str | None = Form(None),
    # Phase 13 T3.SB2 T-B.2.3 — exit auto-fill hidden audit anchors emitted
    # by the form-render path (T-B.2.2 template additions). Defaults ""/None
    # so legacy callers (CLI tests, bare cURL, pre-Phase-13 form submits)
    # keep working — the POST handler infers fill_origin='operator_typed'
    # when these are absent. Per CLAUDE.md gotcha "Form-render hidden
    # anchors driving POST-time validation MUST round-trip" + forward-
    # binding lesson #13 BINDING. Per-candidate hidden inputs
    # (candidate_signature_hash_<i> + radio candidate_index) are read from
    # request.form() below since their names are dynamic; the template's
    # candidate_order_id_<i> inputs are not read (D79-A-05).
    schwab_source_value_json: str = Form(""),
    auto_fill_audit_at: str = Form(""),
    fill_origin_at_form_render: str = Form(""),
):
    import json as _json

    cfg = apply_overrides(request.app.state.cfg)
    cache = request.app.state.price_cache
    executor = request.app.state.price_fetch_executor
    templates = request.app.state.templates

    # Validate reason.
    try:
        reason_enum = ExitReason(reason)
    except ValueError:
        return templates.TemplateResponse(
            request, "partials/trade_form_error.html.j2",
            {"error_message": f"Invalid reason: {reason}"},
            status_code=400,
        )

    # ------------------------------------------------------------------
    # Phase 13 T3.SB2 T-B.2.3 — read dynamic per-candidate hidden inputs
    # from the raw form (FastAPI's Form(...) bindings only cover known
    # keys; multi-partial provenance uses dynamic candidate_<n> names).
    # ------------------------------------------------------------------
    form_data = await request.form()
    candidate_index_raw = form_data.get("candidate_index")
    # D79 (orchestrator K5): the ONE confirm shape. ``force`` is the Confirm
    # button's name/value; the acknowledgements are the flag IDENTITIES the
    # flagged re-render emitted, honoured ONLY with ``force`` -- a plain
    # Submit re-checks from scratch. ``getlist`` is read through ``getattr``
    # because a direct-drive test (22-F) stubs the form as a plain dict,
    # which carries no acknowledgements.
    force = form_data.get("force") == "true"
    getlist = getattr(form_data, "getlist", None)
    acknowledged: set[str] = (
        {str(v) for v in getlist("acknowledged_flag")}
        if force and getlist is not None else set()
    )

    # Collect every candidate_signature_hash_<i> the form sent. Indices are
    # 0-based; gaps OK (template emits contiguous indices but
    # defense-in-depth tolerates sparsity). The template's
    # ``candidate_order_id_<i>`` inputs are NOT read: the selected order id
    # comes from the ``candidates_map`` entry alone (Codex R2 Major #2; the
    # hidden-input fallback was removed as unreachable, D79-A-05).
    candidate_sigs: dict[int, str] = {}
    for key in form_data:
        if key.startswith("candidate_signature_hash_"):
            try:
                idx = int(key[len("candidate_signature_hash_"):])
            except ValueError:
                continue
            candidate_sigs[idx] = str(form_data.get(key) or "")

    # ------------------------------------------------------------------
    # Phase 13 T3.SB2 T-B.2.3 — fill_origin transition resolution.
    # Compare submitted exit_date / exit_price / shares against the
    # form-render anchor (``schwab_source_value_json`` JSON envelope).
    # Three outcomes:
    #   - No anchor (empty/missing JSON) → operator_typed; audit cols NULL.
    #   - Anchor matches submitted values → schwab_auto.
    #   - Anchor differs from submitted values → schwab_auto_then_operator_corrected.
    # Per spec §6.2 + §6.4 + dispatch brief BINDING.
    # ------------------------------------------------------------------
    resolved_fill_origin = "operator_typed"
    resolved_schwab_source_value_json: str | None = None
    resolved_operator_corrected_value_json: str | None = None
    resolved_auto_fill_audit_at: str | None = None

    # Normalize claim via strip() once so the consistency-check predicate +
    # any re-render path consult the same canonical value (mirrors entry_post
    # Codex R3 Minor #1 fix).
    fill_origin_at_form_render = fill_origin_at_form_render.strip()
    claimed_auto_fill = fill_origin_at_form_render in _EXIT_AUTO_FILL_CLAIMS
    # Bound here, not only inside the anchor block below, because the
    # ``record_exit`` refusal re-render reads it to decide whether the
    # submitted anchor is restorable (ruling (c): a claim AND a dict) and
    # which candidate the operator had picked (ruling (a)).
    anchor_envelope: object = None
    selected_index: int | None = None
    # D79: what the F1 question is asked against. Set only on the claimed
    # dict-envelope path below; an unclaimed submission has no selected
    # entry, so it is never asked F1 (its (c) value-tuple flag still is).
    flag_selected_entry: dict | None = None
    flag_selected_order_id: str | None = None
    flag_candidates_map: dict | None = None
    # The ``candidates_map`` key of the selected entry: the picked
    # candidate's submitted hash, or the key Fork D79-A-01 resolves for a
    # map-bearing claim with no selection. Stamped as
    # ``selected_candidate_signature_hash`` and handed to a re-render so the
    # restored form checks that entry's radio. ``None`` for a synthesized
    # (map-less) entry.
    flag_selected_signature_hash: str | None = None

    # Helper: 400 + recovery-form re-render with anchor CLEARED (T3.SB1 R3
    # M#2 anchor-clear discipline BINDING). Recovery form is rebuilt from
    # build_exit_form_vm which re-runs the Schwab fetch (or fallbacks to
    # operator_typed); the bad submitted anchor is NOT echoed back so the
    # operator's next retry sees a fresh anchor instead of replaying the
    # tampered one. The operator's TYPED values are kept (ruling (e), exit
    # re-render anchor ledger); none of them is part of the anchor.
    def _reject_anchor(error_message: str) -> HTMLResponse:
        return _rerender_exit_form_with_error(
            request=request, templates=templates, cfg=cfg, cache=cache,
            executor=executor, trade_id=trade_id, exit_date=exit_date,
            exit_price=exit_price, shares=shares, reason=reason_enum.value,
            notes=notes, error_message=error_message,
        )

    # 4-tier rejection ladder (mirrors entry_post pattern), behind the raw
    # rung (D79 executing Fork R6-01):
    #   (raw) the authority REFUSES the raw anchor → 400 + clear (any claim)
    #   (a) malformed JSON → 400 + clear
    #   (b) non-dict JSON → 400 + clear
    #   (c) dict missing required keys → 400 + clear
    #   (d) dict with invalid value shapes → 400 + clear
    #   plus claim-vs-anchor consistency.
    if schwab_source_value_json.strip():
        if _exit_raw_anchor_is_refused(schwab_source_value_json):
            return _reject_anchor(_EXIT_RAW_ANCHOR_UNREADABLE_TEXT)
        try:
            anchor_envelope = _json.loads(schwab_source_value_json)
        except Exception:  # noqa: BLE001 -- the TYPE ROSTER is the failure
            # THE SAME CLASS, THE SAME FILE, THE OTHER ROUTE (22A-R10-04's
            # whole-envelope re-grep): a deeply nested envelope used to 500
            # the exit POST for the same reason it 500ed the entry POST.
            # Since D79 executing Fork R6-01 the raw rung above refuses every
            # document the authority cannot decode (it decodes with the same
            # ``json.loads``), so this branch is a BELT: kept so the parse can
            # never escape as a 500 if the two readers ever diverge.
            anchor_envelope = None

        # (a) a claimed anchor that parsed to no value → 400. Malformed JSON
        # no longer reaches here (the raw rung refused it); the one document
        # this tier still answers is a JSON ``null``.
        if anchor_envelope is None and claimed_auto_fill:
            return _reject_anchor(
                "Trade exit rejected: fill_origin_at_form_render="
                f"{fill_origin_at_form_render!r} claims auto-fill "
                "provenance but schwab_source_value_json is malformed, "
                "unparseable, or not a JSON object. The form has been "
                "regenerated with a fresh Schwab fetch; please re-submit."
            )
        # (b) non-dict JSON + claim → 400
        if (
            anchor_envelope is not None
            and not isinstance(anchor_envelope, dict)
            and claimed_auto_fill
        ):
            return _reject_anchor(
                "Trade exit rejected: fill_origin_at_form_render="
                f"{fill_origin_at_form_render!r} claims auto-fill "
                "provenance but schwab_source_value_json is not a JSON "
                "object. The form has been regenerated; please re-submit."
            )
        # (c) dict missing one or more of the 3 required keys + claim → 400
        if (
            isinstance(anchor_envelope, dict)
            and claimed_auto_fill
            and not all(
                k in anchor_envelope
                for k in ("exit_date", "exit_price", "closed_shares")
            )
        ):
            return _reject_anchor(
                "Trade exit rejected: fill_origin_at_form_render="
                f"{fill_origin_at_form_render!r} claims auto-fill "
                "provenance but schwab_source_value_json is missing one or "
                "more required keys (exit_date, exit_price, closed_shares). "
                "The form has been regenerated; please re-submit."
            )
        # (d) dict with invalid value shapes + claim → 400
        if (
            isinstance(anchor_envelope, dict)
            and claimed_auto_fill
            and not _exit_values_well_formed(
                anchor_envelope.get("exit_date"),
                anchor_envelope.get("exit_price"),
                anchor_envelope.get("closed_shares"))
        ):
            return _reject_anchor(
                "Trade exit rejected: fill_origin_at_form_render="
                f"{fill_origin_at_form_render!r} claims auto-fill "
                "provenance but schwab_source_value_json contains "
                "invalid values (exit_date must be ISO YYYY-MM-DD; "
                "exit_price must be finite numeric; closed_shares must "
                "be a finite integer). The form has been regenerated; "
                "please re-submit."
            )

        # (e) D31 — the provenance stamps, when PRESENT, must be members of the
        # closed enum the resolver emits. The envelope is a hidden input and so
        # a tampering surface (the CLAUDE.md gotcha this whole ladder exists
        # for); without this tier an arbitrary string persists into
        # `fills.schwab_source_value_json` wearing the shape of a provenance
        # claim, which is worse than no claim at all. ABSENCE IS LEGAL AND
        # STAYS LEGAL: every envelope written before D31 lacks both keys, and a
        # resubmitted one must not be rejected for that.
        # ABSENCE is keyed on the KEY, and membership is tested only after the
        # value is known to be a str (Codex R2 Major). `.get()` collapses
        # "key missing" and "key present with JSON null" into the same `None`,
        # which would persist an explicit null as though it were a legacy
        # envelope; and `<list> in <frozenset>` raises TypeError, so a
        # `"date_source": []` in a tampered anchor produced a 500 instead of
        # the 400 this tier exists to return.
        def _bad_source(container: dict, key: str) -> bool:
            if key not in container:
                return False
            value = container[key]
            return not (
                isinstance(value, str) and value in _EXIT_DATE_SOURCE_VALUES
            )

        if isinstance(anchor_envelope, dict) and claimed_auto_fill:
            bad_sources: list[str] = []
            if _bad_source(anchor_envelope, "exit_date_source"):
                bad_sources.append(
                    f"exit_date_source={anchor_envelope['exit_date_source']!r}"
                )
            # A MALFORMED MAP IS REJECTED HERE RATHER THAN SKIPPED PAST (Codex
            # R3 Major). The gap predates this tier: a dict map whose SELECTED
            # entry is a non-dict passes the membership check (its KEY is there),
            # becomes ``authoritative_selected`` below, and then meets
            # ``.get("date")`` -- AttributeError, uncaught, 500. A 500 is worse
            # than a wrong answer on this ladder, whose recovery contract is a
            # 400 that re-renders with the bad anchor CLEARED; a 500 leaves the
            # operator no form to retry from. The tier already iterates these
            # entries, so it closes the hole it can see. ABSENCE of the key
            # stays legal for legacy envelopes; PRESENCE must be well-formed.
            if "candidates_map" in anchor_envelope:
                envelope_map = anchor_envelope["candidates_map"]
                if not isinstance(envelope_map, dict):
                    bad_sources.append(
                        f"candidates_map={envelope_map!r} is not an object"
                    )
                else:
                    for sig, entry in envelope_map.items():
                        if not isinstance(entry, dict):
                            bad_sources.append(
                                f"candidates_map[{sig!r}]={entry!r} is not an "
                                "object"
                            )
                        elif _bad_source(entry, "date_source"):
                            bad_sources.append(
                                f"candidates_map[{sig!r}].date_source="
                                f"{entry['date_source']!r}"
                            )
            if bad_sources:
                return _reject_anchor(
                    "Trade exit rejected: schwab_source_value_json carries a "
                    "malformed auto-fill candidate map or an unrecognized "
                    "date provenance value ("
                    + "; ".join(sorted(bad_sources))
                    + "). Allowed provenance values are "
                    + ", ".join(sorted(_EXIT_DATE_SOURCE_VALUES))
                    + ". The form has been regenerated; please re-submit."
                )

        # Multi-partial: parse candidate_index + verify it maps to a candidate
        # the SUBMISSION itself carries (its candidate_signature_hash_<i>
        # hidden input must be present — a consistency check on the submitted
        # form, not proof the candidate came from this server).
        # Single-fill case: candidate_index omitted
        # → treat as 0 (the template emits no radio at length 1; the form
        # may or may not emit candidate_signature_hash_0; both shapes OK).
        # (``selected_index`` is bound with ``anchor_envelope`` above.)
        if isinstance(anchor_envelope, dict) and claimed_auto_fill:
            if candidate_index_raw is not None and str(
                candidate_index_raw,
            ).strip() != "":
                try:
                    selected_index = int(str(candidate_index_raw).strip())
                except ValueError:
                    return _reject_anchor(
                        "Trade exit rejected: candidate_index "
                        f"{candidate_index_raw!r} is not an integer. The "
                        "form has been regenerated; please re-submit."
                    )
                # Out-of-range: selected index has no matching
                # candidate_signature_hash_<i> hidden input.
                if selected_index not in candidate_sigs:
                    return _reject_anchor(
                        "Trade exit rejected: candidate_index="
                        f"{selected_index} does not map to a candidate "
                        "carried by this submission (no "
                        f"candidate_signature_hash_{selected_index} hidden "
                        "input). The form has been regenerated; please "
                        "re-submit."
                    )
            elif candidate_sigs:
                # candidate_index omitted but per-candidate hidden inputs
                # ARE present. Index 0 is inferred ONLY when the submitted
                # ``candidates_map`` has exactly ONE entry (the single-fill
                # case, where index 0 is the only candidate there is). Anywhere
                # else an omitted radio is NO SELECTION (Reviewer A R2, RA-03).
                # On a map-bearing claim that takes the Fork D79-A-01
                # resolution: the selected entry is the UNIQUE map entry naming
                # the top-level order whose values the top-level quartet
                # derives from (the default the form showed checked), and zero
                # or several such entries take the G1 re-confirm. On a
                # map-less envelope it takes the Fork 2 synthesis of the
                # visible default. Inferring index 0 instead would link
                # candidate 0, which is not the default the form showed
                # checked (the last), and on a map-less envelope it would
                # invent a selection the Fork RA-02 re-confirm then refuses.
                inferred_map = anchor_envelope.get("candidates_map")
                selected_index = (
                    0 if 0 in candidate_sigs
                    and isinstance(inferred_map, dict)
                    and len(inferred_map) == 1
                    else None
                )
            else:
                # D79 (RD K3 precondition (4)): THE SINGLE-CANDIDATE SHAPE
                # STAMPS ``selected_*`` TOO. A one-entry ``candidates_map`` with
                # no per-candidate inputs at all (a bare or legacy submission)
                # names exactly one candidate, so that entry IS the selection;
                # without this the envelope carried no selected id, and a
                # confirmation with no selected id is anonymous and cannot keep
                # an id. Server-side, so it does not depend on the template
                # (which now also emits the index-0 inputs for one candidate).
                single_map = anchor_envelope.get("candidates_map")
                if isinstance(single_map, dict) and len(single_map) == 1:
                    [only_sig] = single_map
                    selected_index = 0
                    candidate_sigs[0] = str(only_sig)

        # Provenance-stamping branch — fires only when both halves of the
        # consistency check agree (valid dict envelope + claim present).
        # Mirrors entry_post Codex R4 Major #1 gate.
        if isinstance(anchor_envelope, dict) and claimed_auto_fill:
            # Codex R1 Critical #1 + Major #1 fix — the ``candidates_map``
            # (added by ``resolve_exit_auto_fill`` at form render) is keyed by
            # signature_hash and carries the per-candidate
            # date/price/quantity/order_id that this handler treats as
            # authoritative OVER THE VISIBLE INPUT BOXES.
            #
            # IT IS NOT UNFORGEABLE, and the earlier wording here ("server-side
            # authoritative", "server-stamped", "server-issued", "forgery
            # surface closed") overstated it (cold audit; the same correction
            # was made at the emitting site in
            # ``swing/trades/exit_auto_fill.py`` and this half was left behind
            # for one commit, which is the partial-cleanup shape). The WHOLE
            # envelope round-trips through a hidden form field, so a client can
            # alter the map and the signature together; what the membership
            # check below establishes is CONSISTENCY WITHIN THE SUBMITTED
            # ENVELOPE, not provenance from the server. Making it unforgeable
            # needs a signed envelope, which is a design decision outside this
            # arc and is flagged rather than improvised.
            #
            # The template's radio does NOT rebind the visible date / price /
            # shares inputs, so a non-default pick submits the inputs the
            # DEFAULT filled in. D79 (orchestrator K4, K7.3) settles what that
            # means: the selected entry is the operator's claim of WHICH order,
            # the typed values are his claim of HOW it executed, and when the
            # two disagree the POST ASKS (the F1 flag) instead of guessing. It
            # records nothing until he confirms or retypes.
            candidates_map = anchor_envelope.get("candidates_map")
            if not isinstance(candidates_map, dict):
                candidates_map = {}

            # When a multi-partial selection is present, verify the
            # operator's submitted signature_hash appears in the SUBMITTED
            # ``candidates_map``. ``selected_index`` was already validated to
            # be in ``candidate_sigs`` above; this goes one step further and
            # confirms the two halves of the submission agree with each other.
            # See the note above on what that does and does not prove.
            submitted_sig_hash: str | None = None
            authoritative_selected: dict | None = None
            if selected_index is not None and selected_index in candidate_sigs:
                submitted_sig_hash = candidate_sigs[selected_index]
                if (
                    candidates_map
                    and submitted_sig_hash not in candidates_map
                ):
                    return _reject_anchor(
                        "Trade exit rejected: candidate_signature_hash_"
                        f"{selected_index}={submitted_sig_hash!r} does not "
                        "match any candidate in the submitted auto-fill "
                        "envelope. The form has been regenerated; please "
                        "re-submit."
                    )
                if candidates_map:
                    authoritative_selected = candidates_map.get(
                        submitted_sig_hash,
                    )

            # D79 executing Fork RA-02 (orchestrator, branch A): AN EXPLICIT
            # SELECTION THE SERVER CANNOT RESOLVE IS RE-ASKED, NEVER
            # SYNTHESIZED. A claimed envelope with no ``candidates_map``
            # carrying a selection names an order (the client's
            # ``candidate_order_id_<i>``) that no list here can verify;
            # recording it would link the TOP-LEVEL order while the audit
            # trail claims the pick -- a recorded link that is not the
            # operator's. So it takes the Fork 3 (G1) response: 400, the
            # refresh notice, the FRESH map-bearing anchor (no submitted
            # anchor is offered for restore), the typed values kept, nothing
            # recorded -- even when the typed values derive from the
            # top-level quartet. ``selected_index`` is set here only by an
            # explicit ``candidate_index`` or by a ONE-entry map (RA-03), so
            # with no map it is always an explicit selection.
            if selected_index is not None and not candidates_map:
                return _rerender_exit_form_with_error(
                    request=request, templates=templates, cfg=cfg,
                    cache=cache, executor=executor, trade_id=trade_id,
                    exit_date=exit_date, exit_price=exit_price,
                    shares=shares, reason=reason_enum.value, notes=notes,
                    error_message=_EXIT_FLAGS_RECONFIRM_TEXT,
                    refresh_notice=True,
                )

            # D79 executing Fork D79-A-01 (orchestrator, branch B): A
            # MAP-BEARING CLAIM WITH NO SELECTION IS RESOLVED, NEVER
            # SYNTHESIZED. Its selected entry IS the unique map entry whose
            # ``order_id`` equals the top-level ``schwab_order_id`` and whose
            # values the top-level quartet derives from (``derives_from``,
            # the one grain; no second comparator). From here it is treated
            # exactly as a picked candidate: its map-side flags are asked,
            # its order id scopes the flag identities, and its key is
            # stamped as the selected hash. One source -- the map entry --
            # never values from the top level beside flags from the map.
            # Zero or several such entries name no single order the server
            # can show the operator, so the POST takes the Fork 3 (G1)
            # re-confirm, exactly as Fork RA-02's unresolvable selection
            # does. Presence of the key decides, as at the retention rule: an
            # envelope that carries an EMPTY map resolves to nothing.
            if selected_index is None and "candidates_map" in anchor_envelope:
                top_order_id = anchor_envelope.get("schwab_order_id")
                resolved = [
                    (sig, entry) for sig, entry in candidates_map.items()
                    if isinstance(entry, dict)
                    and entry.get("order_id") == top_order_id
                    and derives_from(
                        entry,
                        exit_date=anchor_envelope["exit_date"],
                        exit_price=anchor_envelope["exit_price"],
                        shares=anchor_envelope["closed_shares"])
                ]
                if len(resolved) != 1:
                    return _rerender_exit_form_with_error(
                        request=request, templates=templates, cfg=cfg,
                        cache=cache, executor=executor, trade_id=trade_id,
                        exit_date=exit_date, exit_price=exit_price,
                        shares=shares, reason=reason_enum.value, notes=notes,
                        error_message=_EXIT_FLAGS_RECONFIRM_TEXT,
                        refresh_notice=True,
                    )
                [(submitted_sig_hash, authoritative_selected)] = resolved
            flag_selected_signature_hash = (
                submitted_sig_hash if authoritative_selected is not None
                else None)

            # D79 T6 (orchestrator K7.3): the selected entry's values are
            # about to become the persisted envelope's TOP-LEVEL values, so
            # they are held to the same shape tier (d) holds the top level to
            # (one predicate). A malformed entry is a tampered anchor: 400 and
            # cleared, like every other rung of the ladder.
            if (
                authoritative_selected is not None
                and not _exit_values_well_formed(
                    authoritative_selected.get("date"),
                    authoritative_selected.get("price"),
                    authoritative_selected.get("quantity"))
            ):
                return _reject_anchor(
                    "Trade exit rejected: the selected auto-fill candidate "
                    "carries invalid values (date must be ISO YYYY-MM-DD; "
                    "price must be finite numeric; quantity must be a "
                    "finite integer). The form has been regenerated; please "
                    "re-submit."
                )

            # D79 T6 item 2 + executing FORK 2 (orchestrator, as narrowed by
            # Fork RA-02 and then by Fork D79-A-01): THE SELECTED ENTRY the F1
            # question is asked against, and THE ONE SYNTHESIS SITE. Whenever
            # the envelope carries a ``candidates_map`` the selected entry is
            # a MAP ENTRY: the picked candidate's, or the unique entry Fork
            # D79-A-01 resolves when no selection was sent (above). THE
            # SYNTHESIS IS FOR THE MAP-LESS, NO-SELECTION SHAPE ONLY -- a
            # legacy envelope with no ``candidates_map`` and no selection --
            # where the entry is built from the envelope's top-level quartet,
            # the one candidate that envelope describes. An explicit
            # selection on a map-less envelope never reaches this point (the
            # Fork RA-02 re-confirm above). So every claimed shape reaches
            # F1, and no shape reaches the corrected branch without an
            # acknowledged F1 (orchestrator K5). For the synthesized shape F1
            # can only be NO_CANDIDATE (there is no other entry); for a
            # multi-entry map OTHER_ORDER is reachable.
            if authoritative_selected is not None:
                flag_selected_entry = authoritative_selected
            else:
                flag_selected_entry = {
                    "date": anchor_envelope.get("exit_date"),
                    "price": anchor_envelope.get("exit_price"),
                    "quantity": anchor_envelope.get("closed_shares"),
                    "order_id": anchor_envelope.get("schwab_order_id"),
                }
            selected_raw_order_id = flag_selected_entry.get("order_id")
            flag_selected_order_id = (
                selected_raw_order_id
                if isinstance(selected_raw_order_id, str)
                and selected_raw_order_id.strip() else None
            )
            flag_candidates_map = candidates_map or None

            # THE COMPARATOR (T6 item 2): ``derives_from``, the one grain --
            # date exact, price at the template's 2 decimals (an
            # execution-grain VWAP like 120.505 renders, and so compares, as
            # 120.50 -- Codex R4 Major #2), quantity as a float at
            # ``_quantities_equal``'s ``math.isclose`` grain, never truncated
            # (D79-A1: a 5.9 is not a 5). The typed
            # values either derive from the selected entry (``schwab_auto``)
            # or they do not, and then the row is a correction of that order
            # -- reachable ONLY through an acknowledged F1 flag.
            f1_pending = not derives_from(
                flag_selected_entry, exit_date=exit_date,
                exit_price=exit_price, shares=shares)
            if f1_pending:
                resolved_fill_origin = "schwab_auto_then_operator_corrected"
                resolved_operator_corrected_value_json = _json.dumps(
                    {
                        "exit_date": exit_date,
                        "exit_price": exit_price,
                        "closed_shares": shares,
                    },
                    sort_keys=True,
                )
            else:
                resolved_fill_origin = "schwab_auto"

            # Re-stamp envelope with operator-selection provenance (multi-
            # partial threading per dispatch brief). The persisted envelope
            # extends the form-render envelope with:
            #   - ``selected_candidate_signature_hash`` (chosen candidate)
            #   - ``selected_candidate_order_id`` (chosen candidate's order)
            #   - ``other_candidate_signature_hashes`` (audit history)
            # Architectural decision: keep the original envelope keys
            # + ADD provenance fields rather than rebuilding, so downstream
            # consumers reading e.g. ``schwab_order_id`` from the legacy
            # single-fill shape continue to work.
            extended = dict(anchor_envelope)
            if (selected_index is None
                    and flag_selected_signature_hash is not None):
                # Fork D79-A-01: the RESOLVED entry (no selection was sent,
                # so there are no submitted indices to read): its key, its
                # order id, and every other key of the map it came from.
                # ``is not None``, never truthiness: a client-edited map can
                # hold the resolved entry under the key "" (R5-04).
                extended["selected_candidate_signature_hash"] = (
                    flag_selected_signature_hash)
                resolved_order_id = authoritative_selected.get("order_id")
                extended["selected_candidate_order_id"] = (
                    resolved_order_id if isinstance(resolved_order_id, str)
                    and resolved_order_id else None
                )
                extended["other_candidate_signature_hashes"] = sorted(
                    sig for sig in candidates_map
                    if sig != flag_selected_signature_hash
                )
            elif selected_index is not None and selected_index in candidate_sigs:
                extended["selected_candidate_signature_hash"] = (
                    candidate_sigs[selected_index]
                )
                # Codex R2 Major #2 fix — persist the ``order_id`` from the
                # ``candidates_map`` entry, NOT from the separately-submitted
                # ``candidate_order_id_<i>`` hidden input. Reading ONE source
                # keeps the persisted order_id consistent with the values
                # compared above instead of letting two client-supplied fields
                # disagree; it does NOT make either unforgeable (see the trust
                # note at the membership check). There is NO fallback to the
                # hidden input: a selection reaches this point only with its
                # hash in a non-empty map (an explicit selection on a map-less
                # or empty-map envelope took the Fork RA-02 re-confirm above),
                # so the map entry always exists (D79-A-05).
                auth_order_id = authoritative_selected.get("order_id")
                extended["selected_candidate_order_id"] = (
                    auth_order_id if isinstance(auth_order_id, str)
                    and auth_order_id else None
                )
                others = sorted(
                    sig for idx, sig in candidate_sigs.items()
                    if idx != selected_index
                )
                # Always emit the key for audit clarity (empty list when
                # single-fill case). Wrapping audit history is the V1
                # contract per the dispatch brief.
                extended["other_candidate_signature_hashes"] = others

            # D79 T6 item 1 (orchestrator K7.3; RD K3): THE TOP LEVEL NAMES
            # THE SELECTED ORDER. The form-render envelope's top-level
            # quartet is the DEFAULT candidate's; once a selection is made it
            # is replaced, UNCONDITIONALLY, by the SELECTED entry's own date,
            # price, quantity, date provenance and order id -- so the
            # top-level id names the order the operator picked, and the
            # top-level values are THAT order's values (the typed values, when
            # they differ, ride in ``operator_corrected_value_json``: fill
            # 40's shape). The default's id never survives a non-default
            # pick, which is the link round 0 measured going to an order the
            # operator did not pick (Item 2). An entry with no date provenance
            # drops the top-level stamp rather than leaving the DEFAULT's
            # describing it; an id that is not a non-blank string is POPPED
            # (Codex R4 Major #1's pop, kept: a blank token asserts no link).
            if authoritative_selected is not None:
                extended["exit_date"] = authoritative_selected["date"]
                extended["exit_price"] = authoritative_selected["price"]
                extended["closed_shares"] = authoritative_selected["quantity"]
                if "date_source" in authoritative_selected:
                    extended["exit_date_source"] = (
                        authoritative_selected["date_source"])
                else:
                    extended.pop("exit_date_source", None)
                if flag_selected_order_id is not None:
                    extended["schwab_order_id"] = flag_selected_order_id
                else:
                    extended.pop("schwab_order_id", None)

            # ---------------------------------------------------------------
            # THE RETENTION RULE: WHAT A TOP-LEVEL ``schwab_order_id`` ASSERTS,
            # STATED WHERE IT IS ENFORCED (RD, 2026-08-11 and D79 K3).
            #
            #   The top-level id is the LINK: the operator affirmatively tied
            #   this row to that broker order. The link is established by
            #   SELECTION plus EITHER value-derivation (the typed values derive
            #   from the order's own map entry) OR an explicit confirmation
            #   (the F1 flag for THAT order, acknowledged -- RD K3 (iv)). An id
            #   with neither is RESIDUE and is DROPPED: the row is then
            #   anonymous-in-substance and enters the flag channel, which is
            #   built for exactly that evidence state.
            #
            # THAT IS THE TEST THAT ESTABLISHES THE LINK, AT THE ONE MOMENT IT
            # CAN BE APPLIED -- NOT AN INVARIANT THE ROW CARRIES FOREVER (RD,
            # 2026-08-11). Once written, the id asserts a HISTORICAL FACT --
            # that this link was made -- and later movement of the row's values
            # does not revoke it. A correction moves the row toward being a
            # MORE accurate record of THE SAME order; the id names WHICH order,
            # the values describe HOW it executed, and drift between them is a
            # data-quality question, never an identity question. A
            # re-derivation on the READ path is ruled out:
            # `swing/web/view_models/trades.py` carries the case -- fill 40,
            # whose hand-corrected date is the TRUEST thing about it -- and why
            # re-deriving would demote the best-evidenced row on the ledger and
            # re-offer its order.
            #
            # WHAT THE DROP BRANCH COVERS NOW (D79, after Forks RA-02 and
            # D79-A-01): an UNCONFIRMED divergence cannot reach this point
            # through the form -- the F1 flag stops the POST before
            # ``record_exit`` until it is acknowledged -- so the drop is the
            # BACKSTOP for a tampered or malformed anchor, and two shapes
            # remain for it. (1) A map-bearing claim whose map carries
            # SEVERAL entries naming the selected id: the top-level id is the
            # selected map entry's own, so at least one entry names it and
            # zero cannot occur. (2) A map-less claim with no selection whose
            # top-level id is not a non-blank string. A map-less claim whose
            # typed values diverge from its top-level quartet never records:
            # its F1 is asked on a form that cannot be restored, so FORK 3
            # drops it and re-confirms, and its confirm is VOID under d2. An
            # explicit selection on a map-less or empty-map claim, and a
            # map-bearing claim with no unique entry for its top-level id,
            # never get here (the re-confirms above).
            # The evidence hierarchy is VALUES->ORDER, never TOKEN->ORDER:
            # ``selected_candidate_order_id`` still records what the operator
            # picked, and the flag channel alarms rather than asserts.
            #
            # The confirmation branch reads ``f1_pending``: the POST reaches
            # ``record_exit`` only when every flag the dispatch below computes
            # is acknowledged, so at the moment this envelope is RECORDED an
            # F1 flag for the selected order has been confirmed. Computing the
            # envelope as-if-confirmed is also what lets the dispatch know, at
            # the FIRST POST, whether the exit it asks about is linked (the
            # unreadable-envelope flag fires only on a linked exit).
            # Comparison grain: ``derives_from``, the same comparison the F1
            # question uses, so a row cannot be corrected by one measure and
            # linked by the other.
            #
            # EVERY PRESENT VALUE IS JUDGED, not only the string-shaped ones
            # (Codex R2 minor): a numeric / list / object id asserts no link
            # and is dropped without further inquiry. A BELT since D79: a
            # non-string ROOT id is refused by the raw rung (Fork R6-01), and a
            # non-string SELECTED-entry id is popped where the top level is
            # rewritten above, so no id reaching this point is non-string.
            if "schwab_order_id" in extended:
                top_order_id = extended["schwab_order_id"]
                usable = (
                    isinstance(top_order_id, str) and bool(top_order_id.strip())
                )
                named: list = []
                # PRESENCE, not truthiness (Codex R1 major): the map governs
                # whenever it is present. An envelope that CARRIES an EMPTY
                # ``candidates_map`` asserts a manifest containing nothing; it
                # no longer reaches this point (Fork D79-A-01 and Fork RA-02
                # re-confirm it above), and the presence test is kept as the
                # belt, so an empty map can never fall to the legacy branch.
                if usable and "candidates_map" in anchor_envelope:
                    # The id's own candidate is the map entry naming it.
                    # Several -> the id names no single offered fill, so it
                    # cannot evidence a link either way.
                    named = [
                        entry for entry in candidates_map.values()
                        if isinstance(entry, dict)
                        and entry.get("order_id") == top_order_id
                    ]
                elif usable:
                    # Legacy envelope with no map: ``resolve_exit_auto_fill``
                    # emits the top-level date/price/shares/order_id quartet
                    # from ONE chosen candidate, so the top-level values ARE
                    # the id's own candidate's values.
                    named = [{
                        "date": anchor_envelope.get("exit_date"),
                        "price": anchor_envelope.get("exit_price"),
                        "quantity": anchor_envelope.get("closed_shares"),
                    }]
                f1_confirmed_for_this_order = (
                    f1_pending and flag_selected_order_id == top_order_id
                )
                if not (
                    usable
                    and len(named) == 1
                    and (derives_from(named[0], exit_date=exit_date,
                                      exit_price=exit_price, shares=shares)
                         or f1_confirmed_for_this_order)
                ):
                    extended.pop("schwab_order_id", None)
            resolved_schwab_source_value_json = _json.dumps(
                extended, sort_keys=True,
            )
            # D79 T6 item 4 (CHARC FORK 2, the PRODUCER): never persist an
            # envelope the one authority cannot read. The retention rule's
            # ``usable`` test above admits a PADDED id (" 123" strips
            # non-blank) that ``canonical_envelope_identity`` REFUSES; the
            # authority read here, over the envelope ABOUT TO BE PERSISTED,
            # dominates it. Since Fork R6-01 a padded ROOT id is refused by
            # the raw rung at the top of the ladder, so what this rung owns is
            # the PERSISTED identity: a padded id carried in the SELECTED MAP
            # ENTRY, which becomes the top-level id above. No normalisation on
            # write -- stripping a value the authority refuses would be a
            # second spelling of the id.
            if canonical_envelope_identity(
                    resolved_schwab_source_value_json,
            ).state == ENVELOPE_REFUSED:
                return _reject_anchor(
                    "Trade exit rejected: the auto-fill envelope's order id "
                    "is malformed (padded or blank) and cannot be recorded; "
                    "the form has been regenerated."
                )
            # ``... or None`` not ``... or ''`` (Phase 6 gotcha).
            resolved_auto_fill_audit_at = auto_fill_audit_at or None
    elif claimed_auto_fill:
        # Empty anchor with claim → 400 (claim cannot be trusted without
        # anchor). Mirrors entry_post Codex R1 Major #1 fix.
        return _reject_anchor(
            "Trade exit rejected: fill_origin_at_form_render="
            f"{fill_origin_at_form_render!r} claims auto-fill provenance "
            "but schwab_source_value_json is empty. Re-render the form "
            "to recover."
        )

    # Tranche B-ops T6: rationale is no longer a separate form input.
    # The service still persists trade_events.rationale; derive it from
    # reason_enum.value per spec §3 "Decision — exit rationale: reuse
    # ExitReason." Accepted semantic cost: values like 'partial' and
    # 'manual' appear as rationale rows (spec §3 "Known limitation").
    req = ExitRequest(
        trade_id=trade_id, exit_date=exit_date, exit_price=exit_price,
        shares=shares, reason=reason_enum, notes=notes,
        rationale=reason_enum.value,
        event_ts=datetime.now().isoformat(timespec="seconds"),
        # Phase 13 T3.SB2 T-B.2.3 — auto-fill audit columns persisted on
        # the fills row by ``record_exit`` → ``insert_fill_with_event``.
        fill_origin=resolved_fill_origin,
        schwab_source_value_json=resolved_schwab_source_value_json,
        operator_corrected_value_json=resolved_operator_corrected_value_json,
        auto_fill_audit_at=resolved_auto_fill_audit_at,
    )

    # 22-F C1-26 (D68) + the F4 close: THE 22-A3 OUTER-GUARD SHAPE. Once
    # `record_exit` RETURNS the exit is DURABLE, and every step after it (the
    # connection close, the dashboard rebuild, the renders) is a PAGE
    # REFRESH. Before this guard a failure there reached the app-wide 500,
    # telling the operator a durable exit had failed -- the double-exit
    # direction. `result is None` RE-RAISES, so every pre-bind path (the
    # `ValueError` 400 re-render included) is byte-unchanged.
    #
    # 22-F R3-04 (CHARC's Round 3 ruling, item 3; the STOP-6 shape): both
    # guards contain `Exception` exactly as before; an INTERRUPT (a
    # BaseException that is not an Exception) after the bind gets the record
    # -- the durable fact stated -- and is RE-RAISED, never answered with a
    # success or degraded-success body.  Bare: with `result` bound nothing
    # else can be in flight at either guard (the close runs after a completed
    # `try` body; the outer handler's own error IS the in-flight one), so there
    # is no `from` branch to add.
    #
    # 22-F STOP-7 (CHARC, (a); R3-01's shape): at both `except Exception`
    # branches, an interrupt RETURNED by `log_contained` (the record's SINK
    # raised it) is raised `from` the error being recorded -- never retyped,
    # never rendered as text into a degraded-success body.
    # R: spec §5.1 case 2 — a refusal re-renders the form with the
    # authoritative remaining shares (``max=``), keeping the typed values. The
    # helper falls back to the banner-only fragment when the trade is
    # closed/gone. The submitted anchor is offered for restore only when it
    # passed the ladder as a CLAIMED dict envelope (ruling (c)); the helper
    # restores it only under ruling (d)'s gate. ONE closure, so a service
    # refusal and a D79 flag re-render take the same restore path.
    def _refusal_rerender(
        error_message: str, *, flags: tuple[ExitRecordFlag, ...] = (),
        prefetched_vm=None,
    ) -> HTMLResponse:
        restorable = claimed_auto_fill and isinstance(anchor_envelope, dict)
        return _rerender_exit_form_with_error(
            request=request, templates=templates, cfg=cfg,
            cache=cache, executor=executor, trade_id=trade_id,
            exit_date=exit_date, exit_price=exit_price,
            shares=shares, reason=reason_enum.value, notes=notes,
            error_message=error_message,
            submitted_schwab_source_value_json=(
                schwab_source_value_json if restorable else None
            ),
            submitted_envelope=(
                anchor_envelope if restorable else None
            ),
            submitted_auto_fill_audit_at=(
                auto_fill_audit_at if restorable else None
            ),
            submitted_fill_origin_at_form_render=(
                fill_origin_at_form_render if restorable else None
            ),
            submitted_selected_signature_hash=(
                flag_selected_signature_hash if restorable else None
            ),
            flags=flags,
            flags_void_error_message=(
                _EXIT_FLAGS_RECONFIRM_TEXT if flags else None),
            # At these call sites a ``None`` means no confirm fetch ran: a
            # confirm fetch that returned ``None`` is VOID and returns
            # before any of them (RA-04).
            fresh_vm=(prefetched_vm if prefetched_vm is not None
                      else _EXIT_VM_NOT_PREFETCHED),
        )

    # D79 T7 step 1 (orchestrator K5; RD K3 (2)): a CONFIRMATION of a claimed
    # auto-fill is honoured only against the list the operator was asked
    # about. The fresh list is fetched ONCE; if it is not the submitted one
    # (d2-strict, ``_exit_candidates_maps_equal``) the confirmation is VOID:
    # no restore, no flags, the refresh notice, nothing recorded. The same
    # fetch serves any later re-render of this POST, so there is no second
    # Schwab fetch. It runs before the database connection opens; it is a
    # fetch, not one of the advisory reads below.
    confirm_vm = None
    if force and claimed_auto_fill and isinstance(anchor_envelope, dict):
        confirm_vm = build_exit_form_vm(
            trade_id=trade_id, cfg=cfg, cache=cache, executor=executor,
        )
        if confirm_vm is None or not _exit_candidates_maps_equal(
                confirm_vm, anchor_envelope):
            return _rerender_exit_form_with_error(
                request=request, templates=templates, cfg=cfg, cache=cache,
                executor=executor, trade_id=trade_id, exit_date=exit_date,
                exit_price=exit_price, shares=shares,
                reason=reason_enum.value, notes=notes,
                error_message=_EXIT_CONFIRM_VOID_TEXT,
                fresh_vm=confirm_vm, refresh_notice=True,
            )

    # Whether the exit about to be recorded is LINKED -- its persisted
    # envelope carries an order id the authority reads. Only a linked exit
    # is asked the unreadable-envelope question (CHARC FORK 2).
    linked = (
        resolved_schwab_source_value_json is not None
        and canonical_envelope_identity(
            resolved_schwab_source_value_json).broker_order_id is not None
    )

    result = None
    unacked: list[ExitRecordFlag] = []
    flags: tuple[ExitRecordFlag, ...] = ()
    close_interrupt: BaseException | None = None
    conn = connect(cfg.paths.db_path)
    try:
        try:
            try:
                # D79 executing FORK 1 (CHARC, A1) and the T7 read-connection
                # ruling: THE REFUSALS BEFORE THE QUESTION, on this ONE
                # connection. The trade row is read here OUTSIDE any lock, so
                # this precheck is NOT the barrier: ``record_exit`` re-runs
                # ``check_exit_preconditions`` on the row it reads under its
                # own ``BEGIN IMMEDIATE``. This call only ORDERS a refusal
                # that does not depend on the operator's answer before the
                # flags ask him a question it would make moot. A refusal takes
                # the same re-render a service refusal takes.
                check_exit_preconditions(get_trade(conn, trade_id), req)
                # D79 T7 step 2: the flags, from the SAME connection, with no
                # transaction open (a SELECT in the default isolation mode
                # leaves ``in_transaction`` False, so ``record_exit``'s
                # caller-held check is satisfied). ADVISORY reads: the (a)
                # identity guard is ``record_exit``'s, under its lock.
                anonymous = anonymous_fill_matches(
                    conn, trade_id=trade_id, exit_date=exit_date,
                    exit_price=exit_price, shares=shares)
                unreadable = (recorded_exit_identities(conn).unreadable
                              if linked else ())
                flags = exit_record_flags(
                    typed=(exit_date, exit_price, shares),
                    selected_entry=flag_selected_entry,
                    selected_order_id=flag_selected_order_id,
                    candidates_map=flag_candidates_map,
                    anonymous_matches=anonymous,
                    unreadable_fills=unreadable,
                    linked=linked,
                )
                # D79 T7 step 3 (orchestrator K5): every flag must be
                # acknowledged BY IDENTITY on a ``force`` resubmit; an
                # identity binds the typed values, so a retype re-asks.
                unacked = [f for f in flags if f.identity not in acknowledged]
                if not unacked:
                    # T7 step 4: ``force`` never reaches the service; an (a)
                    # refusal arrives as ``ExitOrderAlreadyRecordedError``
                    # through the ``except ValueError`` below.
                    result = record_exit(conn, req)
            except ValueError as exc:
                return _refusal_rerender(str(exc), prefetched_vm=confirm_vm)
            if unacked:
                return _refusal_rerender(
                    _EXIT_FLAGS_ASKED_TEXT, flags=flags,
                    prefetched_vm=confirm_vm)
        finally:
            try:
                conn.close()
            except Exception as exc:  # noqa: BLE001 -- the CLASS
                if result is None:
                    raise
                # Rendered ONCE, before logging; the logger gets the string.
                close_error_text = safe_text(exc)
                close_log_error = log_contained(
                    log,
                    "22-F: trade %s exit IS RECORDED and CLOSING the database "
                    "connection afterwards RAISED (%s); the ledger is "
                    "unaffected.",
                    trade_id, close_error_text)
                if close_log_error is not None:
                    if not isinstance(close_log_error, Exception):
                        # STOP-7: the sink returned the operator's interrupt.
                        raise close_log_error from exc
                    # The log could not record it: surface it instead of
                    # trading one invisible failure for another.
                    raise RuntimeError(
                        f"the connection close failed ({close_error_text}) "
                        f"and its ERROR log could not be emitted "
                        f"({safe_text(close_log_error)})"
                    ) from exc
            except BaseException as interrupt:  # noqa: BLE001 -- R3-04
                if result is None:
                    raise
                close_interrupt = interrupt
                log_contained_note(
                    log, interrupt,
                    "22-F: trade %s exit IS RECORDED and an INTERRUPT arrived "
                    "while CLOSING the database connection afterwards (%s); "
                    "the ledger is unaffected; the interrupt is re-raised.",
                    trade_id, safe_text(interrupt))
                raise

        # Two-call rebuild.
        dashboard_vm = build_dashboard(cfg=cfg, cache=cache, executor=executor,
                                       ohlcv_cache=request.app.state.ohlcv_cache)
        status_strip_html = templates.get_template("partials/status_strip.html.j2").render(
            request=request, vm=dashboard_vm,
        )

        if result.fully_closed:
            # Primary target: empty/hidden stub so the row disappears.
            soft_warn_html = templates.get_template(
                "partials/review_soft_warn_close.html.j2"
            ).render(
                request=request,
                trade_id=trade_id,
                window_days=cfg.review.review_window_days,
            )
            return HTMLResponse(Markup(
                f'<tr id="open-position-{trade_id}" style="display:none"></tr>'
                f'<div id="status-strip" hx-swap-oob="true">{status_strip_html}</div>'
                f'<div id="trade-close-soft-warn" hx-swap-oob="true">{soft_warn_html}</div>'
            ))

        # Partial: re-render the row.
        conn2 = connect(cfg.paths.db_path)
        try:
            updated = get_trade(conn2, trade_id)
        finally:
            conn2.close()
        row_vm = build_open_positions_row(
            trade=updated, cfg=cfg, cache=cache,
            ohlcv_cache=request.app.state.ohlcv_cache, executor=executor,
        )
        row_html = templates.get_template("partials/open_positions_row.html.j2").render(
            request=request, row=row_vm,
        )
        return HTMLResponse(Markup(
            f'{row_html}'
            f'<div id="status-strip" hx-swap-oob="true">{status_strip_html}</div>'
        ))
    # THE SINGLE OUTER HANDLER: the close, the rebuild, the renders and the
    # response construction, with no gap between them.
    except Exception as post_bind_error:  # noqa: BLE001 -- the CLASS
        if result is None:
            raise
        post_bind_error_text = safe_text(post_bind_error)
        log_error = log_contained(
            log,
            "22-F: trade %s exit IS RECORDED and a step AFTER it failed (%s). "
            "A degraded-success response is returned naming the trade; "
            "reporting a durable exit as a failure is what causes a double "
            "exit.",
            trade_id, post_bind_error_text)
        if log_error is not None and not isinstance(log_error, Exception):
            # STOP-7: the sink returned the operator's interrupt.
            raise log_error from post_bind_error
        return HTMLResponse(_exit_recorded_degraded_html(
            trade_id, post_bind_error_text,
            log_error_text=(None if log_error is None
                            else safe_text(log_error))))
    except BaseException as interrupt:  # noqa: BLE001 -- R3-04
        # The operator's stop signal after the exit is durable: recorded
        # (unless the close guard above already recorded this same
        # interrupt) and re-raised BARE.
        if result is None or interrupt is close_interrupt:
            raise
        log_contained_note(
            log, interrupt,
            "22-F: trade %s exit IS RECORDED and a step AFTER it was "
            "INTERRUPTED (%s); the ledger is unaffected; the interrupt is "
            "re-raised.",
            trade_id, safe_text(interrupt))
        raise


@router.get("/trades/{trade_id}/stop/form", response_class=HTMLResponse)
def stop_form(request: Request, trade_id: int):
    cfg = apply_overrides(request.app.state.cfg)
    templates = request.app.state.templates
    vm = build_stop_form_vm(trade_id=trade_id, cfg=cfg)
    if vm is None:
        raise HTTPException(status_code=404, detail=f"Trade #{trade_id} not found or not open")
    return templates.TemplateResponse(
        request, "partials/trade_stop_form.html.j2", {"vm": vm},
    )


@router.get("/trades/{trade_id}/cancel", response_class=HTMLResponse)
def trade_cancel(request: Request, trade_id: int):
    """Return the normal open-position row (no form). Used by Cancel buttons."""
    cfg = apply_overrides(request.app.state.cfg)
    cache = request.app.state.price_cache
    executor = request.app.state.price_fetch_executor
    templates = request.app.state.templates

    conn = connect(cfg.paths.db_path)
    try:
        trade = get_trade(conn, trade_id)
    finally:
        conn.close()
    if trade is None or trade.state not in _ACTIVE_STATES:
        raise HTTPException(status_code=404, detail=f"Trade #{trade_id} not found or not open")

    row_vm = build_open_positions_row(
        trade=trade, cfg=cfg, cache=cache,
        ohlcv_cache=request.app.state.ohlcv_cache, executor=executor,
    )
    # Single-contract partial: pass only `row` (R1 Major 3 fix).
    return templates.TemplateResponse(
        request, "partials/open_positions_row.html.j2", {"row": row_vm},
    )


@router.post("/trades/{trade_id}/stop", response_class=HTMLResponse)
def stop_post(
    request: Request, trade_id: int,
    new_stop: float = Form(...), rationale: str = Form(...),
    notes: str | None = Form(None),
    force: str | None = Form(None),
):
    cfg = apply_overrides(request.app.state.cfg)
    cache = request.app.state.price_cache
    executor = request.app.state.price_fetch_executor
    templates = request.app.state.templates

    # Collapse blank textarea submissions to NULL (matches entry/exit form
    # convention — `trades.notes`/`exits.notes` store NULL, not "", when the
    # operator leaves the box empty).
    notes_value = notes.strip() if notes and notes.strip() else None
    # Tranche B-ops T7: Force is an opt-in checkbox; the HTML submits
    # "true" only when ticked. Everything else (absent, empty, anything
    # unexpected) is False by construction.
    force_flag = force == "true"

    # Tranche B-ops T5: enum-validate the rationale before constructing the
    # service request. On failure, re-render the stop form with an error
    # banner at HTTP 400. T7 layers field preservation across this re-render.
    rationale_error = _validate_rationale(rationale, notes, StopAdjustRationale)
    if rationale_error is not None:
        return _rerender_stop_form_with_error(
            request=request, templates=templates, cfg=cfg,
            trade_id=trade_id, new_stop=new_stop, rationale=rationale,
            notes=notes,
            error_message=rationale_error,
        )

    req = StopAdjustRequest(
        trade_id=trade_id, new_stop=new_stop, rationale=rationale,
        notes=notes_value,
        event_ts=datetime.now().isoformat(timespec="seconds"),
        force=force_flag,
    )
    # 22-F T-G2 (F4): `durable` is bound at `adjust_stop`'s OWN return;
    # every close after it (the write connection's and the re-read's) is
    # contained, never a 500 over a durable stop change.
    durable = False
    close_notice = None
    conn = connect(cfg.paths.db_path)
    try:
        # Guard: trade must exist and be open before attempting stop adjust.
        # adjust_stop only raises ValueError for not-found, not for closed.
        trade_check = get_trade(conn, trade_id)
        if trade_check is None or trade_check.state not in _ACTIVE_STATES:
            raise HTTPException(
                status_code=404,
                detail=f"Trade #{trade_id} not found or not open",
            )
        try:
            wrote = adjust_stop(conn, req)
        except ValueError as exc:
            # Trade not found or already closed — surface as 404 so the
            # HTMX-aware handler renders trade_form_error.html.j2 (§5.2).
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except StopRegressionError as exc:
            # R: spec §5.1 case 3 — re-render form with updated current_stop.
            # T7: preservation fields populated from the submitted form
            # (force is intentionally NOT preserved — spec §5).
            error_message = (
                f"{exc}. Tick Force to submit intentionally, or adjust new_stop."
            )
            return _rerender_stop_form_with_error(
                request=request, templates=templates, cfg=cfg,
                trade_id=trade_id, new_stop=new_stop, rationale=rationale,
                notes=notes,
                error_message=error_message,
            )
        # 22-F R1-05 (CHARC): bound from what the writer REPORTS -- the
        # equal-stop no-op wrote nothing, so its closes stay bare.
        durable = wrote
    finally:
        if durable:
            close_notice = close_after_commit(
                conn, log, what=f"The stop change on trade #{trade_id}")
        else:
            conn.close()

    # Row-only render (no OOB).
    conn = connect(cfg.paths.db_path)
    try:
        updated = get_trade(conn, trade_id)
    finally:
        if durable:
            # Post-durable (the stop change committed above): contained too.
            close_notice = close_after_commit(
                conn, log, what=f"The stop change on trade #{trade_id}",
            ) or close_notice
        else:
            conn.close()
    row_vm = build_open_positions_row(
        trade=updated, cfg=cfg, cache=cache,
        ohlcv_cache=request.app.state.ohlcv_cache, executor=executor,
    )
    row_html = templates.get_template("partials/open_positions_row.html.j2").render(
        request=request, row=row_vm,
    )
    return append_close_notice(HTMLResponse(Markup(row_html)), close_notice)


# Tier-2 #3 — open-positions row click-to-expand (chart-display fragment).
# trade_id is the route key (more unambiguous than ticker — defends against
# the closed/reopened-position edge case where two trades exist for the
# same ticker).


@router.get("/trades/open/{trade_id}/expand", response_class=HTMLResponse)
def open_position_expand(request: Request, trade_id: int):
    """Render the open-positions expanded fragment for `trade_id`. 404 when
    the trade does not exist OR is not currently open (closed trades must
    not display the open-positions UI).

    3e.8 Bundle 1 (§4.F B.AC.5) — threads the same caches as the dashboard
    route so the expanded row can compose advisories that mirror the
    dashboard list view's content via the shared partial.
    """
    cfg = apply_overrides(request.app.state.cfg)
    templates = request.app.state.templates
    conn = connect(cfg.paths.db_path)
    try:
        with conn:
            expanded = build_open_positions_expanded(
                conn=conn, cfg=cfg, trade_id=trade_id,
                cache=request.app.state.price_cache,
                executor=request.app.state.price_fetch_executor,
                ohlcv_cache=request.app.state.ohlcv_cache,
            )
    finally:
        conn.close()
    if expanded is None:
        raise HTTPException(
            status_code=404,
            detail=f"Trade #{trade_id} not found or not open",
        )
    return templates.TemplateResponse(
        request, "partials/open_positions_expanded.html.j2",
        {"expanded": expanded},
    )


@router.get("/trades/{trade_id}/review", response_class=HTMLResponse)
def review_form_page(request: Request, trade_id: int):
    """Phase 6: post-trade review form page."""
    cfg = apply_overrides(request.app.state.cfg)
    templates = request.app.state.templates
    from swing.web.view_models.trades import build_review_vm
    vm = build_review_vm(
        trade_id=trade_id, cfg=cfg,
        ohlcv_cache=request.app.state.ohlcv_cache,
    )
    if vm is None:
        raise HTTPException(
            status_code=404,
            detail=f"Trade #{trade_id} not found, not closed, or already reviewed",
        )
    return templates.TemplateResponse(
        request, "review.html.j2", {"vm": vm},
    )


@router.get("/trades/{trade_id}/review/chart", response_class=HTMLResponse)
def review_chart_fragment(request: Request, trade_id: int):
    """Phase 14 SB4 Slice 0 CR.1: lazy review-chart fragment.

    Three contracts: 200 + SVG / 200 + unavailable / 200 + not-found-distinct
    (with a WARNING log). Render exceptions are isolated (logged, never
    raised). ``Cache-Control: private`` keeps the per-trade chart out of any
    shared cache. Read-only: zero domain writes (only ``read_or_fetch_archive``
    inside the renderer).
    """
    cfg = apply_overrides(request.app.state.cfg)
    templates = request.app.state.templates
    conn = connect(cfg.paths.db_path)
    try:
        with conn:
            trade = get_trade(conn, trade_id)
            if trade is None:
                log.warning(
                    "review chart: trade not found trade_id=%s", trade_id,
                )
                resp = templates.TemplateResponse(
                    request, "partials/review_chart.html.j2",
                    {"chart_svg_bytes": None, "not_found": True},
                )
                resp.headers["Cache-Control"] = "private, max-age=60"
                return resp
            fills = list_fills_for_trade(conn, trade_id)
    finally:
        conn.close()
    try:
        svg = render_trade_window_position_svg(
            trade=trade, fills=fills, cfg=cfg,
        )
    except Exception:
        log.warning(
            "review chart render failed trade_id=%s ticker=%s",
            trade_id, trade.ticker, exc_info=True,
        )
        svg = None
    if svg is None:
        log.warning(
            "review chart unavailable trade_id=%s ticker=%s",
            trade_id, trade.ticker,
        )
    resp = templates.TemplateResponse(
        request, "partials/review_chart.html.j2",
        {"chart_svg_bytes": svg, "not_found": False},
    )
    # A None render can be a TRANSIENT no-coverage read (yfinance-empty / F6),
    # not only the permanent "predates archive" case -- caching it 60s would
    # block a quick reload from retrying. Successful SVG is safe to cache 60s.
    if svg is None:
        resp.headers["Cache-Control"] = "private, max-age=0"
    else:
        resp.headers["Cache-Control"] = "private, max-age=60"
    return resp


@router.post("/trades/{trade_id}/review")
async def review_post(
    request: Request, trade_id: int,
    entry_grade: str = Form(...),
    management_grade: str = Form(...),
    exit_grade: str = Form(...),
    lesson_learned: str = Form(...),
    disqualifying_process_violation: str | None = Form(None),
    realized_R_if_plan_followed: float | None = Form(None),  # noqa: N803
    mistake_cost_confidence: str = Form(""),
    mistake_tags: list[str] = Form(default=[]),  # noqa: B008
    failure_mode: str | None = Form(None),
    entry_intent: str | None = Form(None),
):
    """Phase 6: persist a post-trade review.

    Success: 204 + HX-Redirect: /reviews/pending (browser re-navigates via htmx.js;
    NOT a 303 swap — Phase 5 lesson, brief §6.2 watch item 6).
    """
    import json
    from datetime import datetime as _dt

    from fastapi.responses import Response

    from swing.data.db import connect
    from swing.data.repos.trades import get_trade
    from swing.trades.review import (
        canonicalize_mistake_tags,
        complete_trade_review,
        compute_process_grade,
        validate_mistake_tags,
    )

    cfg = apply_overrides(request.app.state.cfg)
    templates = request.app.state.templates

    disq = (disqualifying_process_violation or "").lower() == "true"

    canonical_tags = canonicalize_mistake_tags(list(mistake_tags))
    if not canonical_tags:
        from swing.web.view_models.trades import build_review_vm
        vm = build_review_vm(trade_id=trade_id, cfg=cfg)
        empty_tags_msg = (
            "At least one mistake tag is required "
            "(select 'none_observed' if no mistakes observed)"
        )
        if vm is None:
            return templates.TemplateResponse(
                request, "partials/trade_form_error.html.j2",
                {"error_message": empty_tags_msg},
                status_code=400,
            )
        return templates.TemplateResponse(
            request, "partials/review_form.html.j2",
            {"vm": vm, "error_message": empty_tags_msg},
            status_code=400,
        )
    try:
        validate_mistake_tags(canonical_tags)
    except ValueError as exc:
        from swing.web.view_models.trades import build_review_vm
        vm = build_review_vm(trade_id=trade_id, cfg=cfg)
        if vm is None:
            return templates.TemplateResponse(
                request, "partials/trade_form_error.html.j2",
                {"error_message": str(exc)},
                status_code=400,
            )
        return templates.TemplateResponse(
            request, "partials/review_form.html.j2",
            {"vm": vm, "error_message": str(exc)},
            status_code=400,
        )

    try:
        process_grade = compute_process_grade(
            entry=entry_grade, management=management_grade, exit_=exit_grade,
            disqualifying=disq,
        )
    except ValueError as exc:
        return templates.TemplateResponse(
            request, "partials/trade_form_error.html.j2",
            {"error_message": str(exc)},
            status_code=400,
        )

    from swing.data.models import FAILURE_MODES
    fm = failure_mode or None  # ... or None: empty string -> NULL (nullable CHECK)
    if fm is not None and fm not in FAILURE_MODES:
        from swing.web.view_models.trades import build_review_vm
        vm = build_review_vm(trade_id=trade_id, cfg=cfg)
        fm_err = f"Invalid failure_mode {fm!r}"
        if vm is None:
            return templates.TemplateResponse(
                request, "partials/trade_form_error.html.j2",
                {"error_message": fm_err}, status_code=400)
        return templates.TemplateResponse(
            request, "partials/review_form.html.j2",
            {"vm": vm, "error_message": fm_err}, status_code=400)

    # Task 4 (tuition-vs-error): correct entry_intent at review. The 4-tier
    # rejection ladder mirrors the failure_mode gate. Codex R1 Major:
    # PRESENCE-gated (absence != clear). entry_intent is Form(None):
    #   - field ABSENT (None) -> skip the ladder AND the update writer entirely
    #     -> the persisted operator-stamped intent is PRESERVED (symmetric with
    #     the CLI's omitted --entry-intent). Absence is not a correction.
    #   - field present + "" (operator chose Unclassified) -> ei=None ->
    #     explicit clear to NULL (the ``... or None`` nullability gotcha).
    #   - field present + a member -> set it.
    #   - field present + a non-member token -> 400 + re-rendered review form
    #     with the bad anchor CLEARED (the rebuilt VM reads the still-
    #     persisted value, so "foo" never re-renders -> operator not trapped).
    # Persisted via the dedicated update_entry_intent writer BELOW (its OWN
    # transaction) -- complete_trade_review is NOT widened.
    from swing.data.models import (
        ENTRY_INTENTS_ASSERTABLE,
        SEAM_MESSAGE,
        UNINTENDED_EXECUTION,
    )
    # FastAPI collapses a present-but-empty form field ("") to the Form(None)
    # default, making it indistinguishable from an ABSENT field at the
    # parameter level. To honor absence != clear (Codex R1 Major), detect
    # field PRESENCE from the raw form body: a present field (even "") means
    # the operator submitted a deliberate choice; an absent field is a
    # legacy/bare POST that must preserve the persisted intent (CLI-symmetric).
    raw_form = await request.form()
    entry_intent_present = "entry_intent" in raw_form
    ei = entry_intent or None  # ... or None: empty string -> NULL (nullable CHECK)
    if (entry_intent_present and ei is not None
            and ei not in ENTRY_INTENTS_ASSERTABLE):
        from swing.web.view_models.trades import build_review_vm
        vm = build_review_vm(trade_id=trade_id, cfg=cfg)
        # Arc 22-B (F5 seam): the evidence-bearing value is refused typed.
        ei_err = (SEAM_MESSAGE if ei == UNINTENDED_EXECUTION
                  else f"Invalid entry_intent {ei!r}")
        if vm is None:
            return templates.TemplateResponse(
                request, "partials/trade_form_error.html.j2",
                {"error_message": ei_err}, status_code=400)
        return templates.TemplateResponse(
            request, "partials/review_form.html.j2",
            {"vm": vm, "error_message": ei_err}, status_code=400)

    # 22-F T-G2 (F4): `durable` is bound at `complete_trade_review`'s OWN
    # return; a close failure after it is contained (logged), never a 500
    # over a durable review.
    durable = False
    conn = connect(cfg.paths.db_path)
    try:
        trade = get_trade(conn, trade_id)
        # Phase 7 Sub-C C.7: closed-but-not-reviewed precondition. Use the
        # explicit single-state check rather than `state not in
        # ("closed","reviewed")` — the latter would re-allow already-reviewed
        # trades through this guard. Already-reviewed gets caught a few lines
        # below by the `reviewed_at is not None` 409 branch.
        if trade is None or trade.state != "closed":
            raise HTTPException(status_code=404)
        if trade.reviewed_at is not None:
            raise HTTPException(
                status_code=409,
                detail="Trade already reviewed; V1 supports single-review only",
            )
        # Arc 22-B N4 layer 1, BEFORE the review commits (R2-02): an attested
        # `unintended_execution` is TERMINAL. The form renders it read-only and
        # omits the field, so only a handcrafted POST reaches this; it gets the
        # typed refusal as a 4xx fragment, and the pre-check itself writes
        # nothing. On the concurrent path (an assign committing after this
        # pre-check, caught by the second call below) the review persists as
        # submitted and the intent is never written (AL-6, RULING R1-1).
        from swing.data.models import AttestedIntentError

        def _attested_refusal(exc: AttestedIntentError, *,
                              review_committed: bool):
            # The route's ONE 409 refusal fragment for an attested intent:
            # the pre-check below AND the second call after the review
            # committed (RULING R1-1 fix (1)) both render through it. ONE
            # fragment, TWO texts (RULING R3-1): after the review committed
            # the message names the committed review FIRST and the refused
            # intent change SECOND; the pre-check recorded nothing, so its
            # message is the refusal alone, unchanged.
            from swing.web.view_models.trades import build_review_vm
            if review_committed:
                message = (f"Review for trade #{trade_id} was recorded "
                           f"(state reviewed). The intent change was refused: "
                           f"{exc}.")
            else:
                message = str(exc)
            vm = build_review_vm(trade_id=trade_id, cfg=cfg)
            if vm is None:
                return templates.TemplateResponse(
                    request, "partials/trade_form_error.html.j2",
                    {"error_message": message}, status_code=409)
            return templates.TemplateResponse(
                request, "partials/review_form.html.j2",
                {"vm": vm, "error_message": message}, status_code=409)

        if entry_intent_present:
            from swing.data.repos.trades import assert_entry_intent_change_allowed
            try:
                assert_entry_intent_change_allowed(
                    conn, trade_id=trade_id, entry_intent=ei)
            except AttestedIntentError as exc:
                return _attested_refusal(exc, review_committed=False)
        # Hotfix 2026-05-05 (operator-witnessed gate finding S6): the prior
        # implementation called update_trade_review_fields directly inside
        # `with conn:`, persisting Phase 6 review fields BUT never firing the
        # `closed → reviewed` state transition that Phase 7 Sub-B B.6 wired
        # into the complete_trade_review service wrapper. Result: review-
        # completed trades stayed in `state='closed'` (with reviewed_at
        # populated), violating spec §3 terminal-state semantics. Sub-B
        # return report explicitly flagged this Sub-C T1 territory item;
        # implementation didn't switch. Fix now: route through the service.
        review_ts = _dt.now().isoformat(timespec="seconds")
        complete_trade_review(
            conn, trade_id=trade_id,
            reviewed_at=review_ts,
            mistake_tags_json=json.dumps(canonical_tags),
            entry_grade=entry_grade,
            management_grade=management_grade,
            exit_grade=exit_grade,
            process_grade=process_grade,
            disqualifying_process_violation=disq,
            realized_R_if_plan_followed=realized_R_if_plan_followed,
            mistake_cost_confidence=mistake_cost_confidence or None,
            lesson_learned=lesson_learned,
            failure_mode=fm,
            event_ts=review_ts,
            rationale=None,
        )
        # 22-F T-G2 (F4): bound at `complete_trade_review`'s OWN return.
        durable = True
        # Task 4: persist the (optional) entry_intent correction via the
        # dedicated writer in its OWN transaction. entry_intent is independent
        # of review state, so it is NOT folded into complete_trade_review (L2/L5
        # lock). complete_trade_review opened + committed its OWN ``with conn:``
        # above; this is a SEPARATE ``with conn:`` AFTER it returned (the
        # service-tx-nesting gotcha: never nest update_entry_intent inside an
        # outer tx).
        # Codex R1 Major: PRESENCE-gated. Only touch the persisted intent
        # when the field was actually submitted -- an absent field preserves
        # the operator-stamped value (symmetric with the CLI).
        # RULING R1-1 fix (1): an `assign-intent` committing between the
        # pre-check and the review's commit makes THIS call refuse (typed, by
        # update_entry_intent's in-transaction re-check). The review has
        # already committed as submitted and the intent is never written
        # (AL-6, declared); the refusal renders the route's 409 fragment,
        # never a 500, and names the committed review first (RULING R3-1).
        if entry_intent_present:
            from swing.data.repos.trades import update_entry_intent
            try:
                with conn:
                    update_entry_intent(conn, trade_id=trade_id, entry_intent=ei)
            except AttestedIntentError as exc:
                return _attested_refusal(exc, review_committed=True)
    finally:
        if durable:
            close_after_commit(
                conn, log, what=f"The review of trade #{trade_id}")
        else:
            conn.close()
    # code-review I3 (operator-witnessed S5): /trades is unrouted — htmx.js
    # honors the HX-Redirect header but the browser then 404s. Land on
    # /reviews/pending instead: workflow-natural ("after reviewing, see
    # what's still pending") and the route exists.
    return Response(status_code=204, headers={"HX-Redirect": "/reviews/pending"})


@router.get("/reviews/pending", response_class=HTMLResponse)
def reviews_pending(request: Request):
    """Phase 6: list ALL closed-and-unreviewed trades.

    Linked from the dashboard 'Needs review (N)' badge. The badge itself
    counts only trades closed >= cfg.review.review_window_days ago, but
    this list view shows every closed-unreviewed trade so the operator
    can review fresh trades early. (Codex R1 Major 1 + R2 Minor 1.)
    """
    cfg = apply_overrides(request.app.state.cfg)
    templates = request.app.state.templates
    from swing.web.view_models.trades import build_reviews_pending_vm
    vm = build_reviews_pending_vm(cfg=cfg)
    return templates.TemplateResponse(
        request, "reviews_pending.html.j2", {"vm": vm},
    )


@router.get("/reviews/{review_id}/complete", response_class=HTMLResponse)
def cadence_complete_form(request: Request, review_id: int):
    cfg = apply_overrides(request.app.state.cfg)
    templates = request.app.state.templates
    from swing.web.view_models.trades import build_cadence_complete_vm
    vm = build_cadence_complete_vm(review_id=review_id, cfg=cfg)
    if vm is None:
        raise HTTPException(
            status_code=404,
            detail=f"Review #{review_id} not found or already completed",
        )
    return templates.TemplateResponse(
        request, "cadence_complete.html.j2", {"vm": vm},
    )


@router.post("/reviews/{review_id}/complete")
def cadence_complete_post(
    request: Request, review_id: int,
    duration_minutes: int = Form(...),
    primary_lesson: str = Form(...),
    next_period_focus: str = Form(...),
):
    """Phase 13 T3.SB3 (T-B.3.4) — persist period review.

    Audit envelope ``auto_populated_field_keys_json`` is SERVER-RECOMPUTED
    at POST time from the review's period (NOT trusted from a hidden form
    input). This honors the Phase 8 R2-R5 server-stamping family + L10
    LOCK + CLAUDE.md hidden-audit-field-as-tampering-surface gotcha:
    accepting the value from the form would let an operator submit a
    fabricated envelope. Recomputing from the canonical period helpers at
    POST time matches what was actually shown at form-render time (the
    GET-side build_cadence_complete_vm uses the same helpers); any
    GET→POST drift surfaces in the audit row faithfully.
    """
    import json as _json
    from datetime import date as _date

    from fastapi.responses import Response

    from swing.data.repos.review_log import (
        ReviewAlreadyCompletedError,
        complete_review_atomic,
        get,
    )
    from swing.trades.review import (
        get_period_cohort_health_deltas,
        get_period_lessons_summary,
        get_period_mistake_tag_aggregate,
    )
    cfg = apply_overrides(request.app.state.cfg)
    conn = connect(cfg.paths.db_path)
    try:
        review = get(conn, review_id)
        if review is None:
            raise HTTPException(status_code=404)
        if review.completed_date is not None:
            raise HTTPException(
                status_code=409,
                detail="Review already completed",
            )
        # Server-recompute the audit envelope from the canonical period
        # helpers. Mirrors build_cadence_complete_vm's GET-side logic so
        # the persisted envelope reflects what the operator actually saw.
        ps = _date.fromisoformat(review.period_start)
        pe = _date.fromisoformat(review.period_end)
        period_length_days = (pe - ps).days + 1
        prior_pe = ps - timedelta(days=1)
        prior_ps = prior_pe - timedelta(days=period_length_days - 1)
        period_lessons = get_period_lessons_summary(
            conn, period_start=ps, period_end=pe,
        )
        period_mistake_agg = get_period_mistake_tag_aggregate(
            conn, period_start=ps, period_end=pe,
        )
        period_cohort_deltas = get_period_cohort_health_deltas(
            conn,
            current_period_start=ps,
            current_period_end=pe,
            prior_period_start=prior_ps,
            prior_period_end=prior_pe,
        )
        recomputed_keys: list[str] = []
        if period_lessons:
            recomputed_keys.append("primary_lesson")
        if period_mistake_agg:
            recomputed_keys.append("most_common_mistake_tags")
        if period_cohort_deltas:
            recomputed_keys.append("cohort_health_summary")
        audit_envelope = _json.dumps(recomputed_keys) if recomputed_keys else None
        # ``... or None`` per Phase 6 deviation #3 CLAUDE.md gotcha —
        # nullable JSON column rejects empty string under future
        # validation; persist NULL when no auto-fill keys produced.
        # 22-I Codex R1 Major 1 (CHARC-ruled): the pre-check above reads
        # OUTSIDE the service's BEGIN IMMEDIATE, so a concurrent completion
        # can land between it and this call; the service twin's SELECT-first
        # refusal is translated to the same 409, never a 500.
        try:
            complete_review_atomic(
                conn, review_id=review_id,
                completed_date=_date.today().isoformat(),
                duration_minutes=duration_minutes,
                primary_lesson=primary_lesson,
                next_period_focus=next_period_focus,
                auto_populated_field_keys_json=audit_envelope or None,
            )
        except ReviewAlreadyCompletedError:
            raise HTTPException(
                status_code=409,
                detail="Review already completed",
            ) from None
    finally:
        conn.close()
    # 204 + HX-Redirect to dashboard so cadence card flips to "completed":
    return Response(status_code=204, headers={"HX-Redirect": "/"})


@router.get("/trades/open/{trade_id}/row", response_class=HTMLResponse)
def open_position_row(request: Request, trade_id: int):
    """Return the compact open-positions row partial for `trade_id`. Used by
    the close button on an expanded row to swap back to the compact state
    without a full page reload. Mirrors /watchlist/<ticker>/row contract:
    404 on unknown/closed trade, 200 + <tr> body on success."""
    cfg = apply_overrides(request.app.state.cfg)
    cache = request.app.state.price_cache
    executor = request.app.state.price_fetch_executor
    templates = request.app.state.templates

    conn = connect(cfg.paths.db_path)
    try:
        trade = get_trade(conn, trade_id)
    finally:
        conn.close()
    if trade is None or trade.state not in _ACTIVE_STATES:
        raise HTTPException(
            status_code=404,
            detail=f"Trade #{trade_id} not found or not open",
        )

    row_vm = build_open_positions_row(
        trade=trade, cfg=cfg, cache=cache,
        ohlcv_cache=request.app.state.ohlcv_cache, executor=executor,
    )
    return templates.TemplateResponse(
        request, "partials/open_positions_row.html.j2", {"row": row_vm},
    )


# Phase 8 Task 5.0 — daily-management event-log POST. Registered BEFORE the
# bare `/trades/{trade_id}` wildcard so the more-specific path is matched
# first by FastAPI/Starlette's registration-order routing. The route
# delegates to ``record_event_log`` (T3.2's single-transaction service)
# and emits 204 + ``HX-Redirect: /`` on success per Phase 5 R1 M2 lesson
# (htmx.js swallows 303 → swap-target transparently; real-browser
# navigation requires the 204 + HX-Redirect pair).
# Polish-bundle-2026-05-09 Task B.1: redirect target was changed from
# ``/trades/{trade_id}`` to ``/`` so the operator returns to the dashboard
# after submitting a daily-management event.
@router.post("/trades/{trade_id}/daily-management/event")
async def daily_management_event_post(request: Request, trade_id: int):
    """POST handler for the daily-management event-log form.

    Constructs an :class:`EventLogRequest` dataclass from the form payload
    and calls ``record_event_log`` (T3.2 single-transaction service). On
    ``ValidationException`` re-renders the form partial with a 422 + error
    banner; on success returns ``204 No Content`` + ``HX-Redirect: /`` so
    htmx.js navigates the real browser back to the dashboard
    (polish-bundle-2026-05-09 Task B.1).

    HTMX failure-surface mitigations (CLAUDE.md HTMX form gotcha; Phase 5
    R1 M1/M2 + Phase 6 R5 I3 lessons):

    * (a) The form partial includes ``hx-headers='{"HX-Request": "true"}'``
      so OriginGuard strict-mode admits nested submits — verified by a
      template literal-string assertion (real-browser only failure).
    * (b) Success-path response = 204 + HX-Redirect, NOT 303 → swap-target.
    * (c) HX-Redirect target ``/`` IS a registered GET route (the
      dashboard) — verified by route-table + GET-resolves assertion in
      the regression test (Phase 6 I3 lesson).
    """
    from fastapi.responses import Response

    from swing.trades.daily_management import (
        EventLogRequest,
        ValidationException,
        record_event_log,
    )

    cfg = apply_overrides(request.app.state.cfg)
    templates = request.app.state.templates
    form = await request.form()

    def _opt(name: str) -> str | None:
        # Form-input fallback: prefer None to "" so nullable text columns
        # with CHECK enums (CLAUDE.md `or "" vs or None` gotcha) accept the
        # absent input cleanly. Empty-string survives only as the explicit
        # JSON-list emotional_state default ("[]") set in the form template.
        raw = form.get(name)
        if raw is None:
            return None
        s = str(raw).strip()
        return s or None

    def _int_flag(name: str) -> int:
        raw = form.get(name)
        return 1 if str(raw or "").strip() == "1" else 0

    def _opt_float(name: str) -> float | None:
        raw = form.get(name)
        if raw is None or str(raw).strip() == "":
            return None
        try:
            return float(raw)
        except ValueError:
            return None

    def _emotional_state_from_form(form_data) -> str:
        # code-review I1 fix — multi-checkbox: form.getlist returns the list
        # of values for each checked box. Filter empties + dedupe (preserve
        # first-seen order). Returns JSON-encoded string for record_event_log
        # service-layer contract (emotional_state TEXT JSON-list per spec §1.2).
        import json as _json
        raw_values = form_data.getlist("emotional_state")
        seen: set[str] = set()
        clean: list[str] = []
        for v in raw_values:
            s = str(v).strip()
            if s and s not in seen:
                seen.add(s)
                clean.append(s)
        return _json.dumps(clean)

    # Codex R2 Major #2 fix: SERVER-STAMP ``created_at`` at handler entry.
    # The hidden form input is removed from the rendered partial — a stale
    # form (page open across sessions) or a tampered POST would otherwise
    # persist the wrong audit timestamp. Format matches spec §8.4 + the
    # service-layer convention used by ``compute_daily_approximate_snapshot``
    # (naive UTC ISO, microseconds stripped for stable comparison).
    from datetime import UTC as _UTC
    from datetime import datetime as _dt_now
    server_created_at = (
        _dt_now.now(_UTC).replace(tzinfo=None, microsecond=0).isoformat()
    )

    # Codex R3 Major #2 fix: SERVER-STAMP session anchors at handler entry.
    # ``review_date`` and ``data_asof_session`` default to
    # ``last_completed_session(now)`` per spec §4.5 — never trust hidden
    # form values (a stale form across sessions, weekend/holiday submission,
    # or tampered POST would otherwise anchor the row to a non-session
    # date and break same-session snapshot context). The form template no
    # longer renders hidden inputs for these fields; values arrive (if at
    # all) from the previous render's display + are IGNORED here.
    from swing.evaluation.dates import last_completed_session
    server_session_anchor = last_completed_session(_dt_now.now()).isoformat()

    # Codex R4 Major #2 fix: SERVER-STAMP ``mfe_mae_precision_level``. V1
    # only emits ``daily_approximate`` (spec §10.7); the form template no
    # longer renders a hidden input for this field. A tampered POST
    # (``mfe_mae_precision_level=intraday_exact``) would otherwise persist
    # misleading audit metadata that doesn't match the actual data source.
    # Future V2 (Schwab API intraday ingestion) will route through
    # ``tier_upgrade_to_intraday`` rather than the operator-driven event_log
    # form, so this constant is correct for the lifetime of the form route.
    server_mfe_mae_precision_level = "daily_approximate"

    # Build EventLogRequest from the form payload. Required NOT-NULL
    # metadata fields fall back to safe defaults so the dataclass
    # constructor never raises on missing keys (the service-layer
    # validator surfaces missing-required-field errors via
    # ValidationException → 422 below).
    try:
        req = EventLogRequest(
            trade_id=trade_id,
            # NOTE: review_date / data_asof_session are server-stamped above
            # (Codex R3 Major #2); the route does NOT read them from form data.
            review_date=server_session_anchor,
            data_asof_session=server_session_anchor,
            # NOTE: ``created_at`` is server-stamped above; the route does
            # NOT read it from form data (Codex R2 Major #2).
            created_at=server_created_at,
            # NOTE: ``mfe_mae_precision_level`` is server-stamped above; the
            # route does NOT read it from form data (Codex R4 Major #2).
            mfe_mae_precision_level=server_mfe_mae_precision_level,
            stop_changed=_int_flag("stop_changed"),
            action_taken=_opt("action_taken"),
            rule_violation_suspected=_int_flag("rule_violation_suspected"),
            # code-review I1 fix — emotional_state is multi-checkbox; collect
            # via form.getlist + JSON-encode (mirrors Phase 7 entry-form's
            # `_json.dumps(list(emotional_state))` pattern in the route +
            # CLI). Filter empties + dedupe (preserve first-seen order) so
            # bare-cURL POST submitting "emotional_state=" doesn't survive
            # as the literal empty-string member; an explicitly empty list
            # serializes to "[]" — matching the previous default value.
            emotional_state=_emotional_state_from_form(form),
            prior_stop=_opt_float("prior_stop"),
            new_stop=_opt_float("new_stop"),
            stop_change_reason=_opt("stop_change_reason"),
            action_reason=_opt("action_reason"),
            management_notes=_opt("management_notes"),
        )
    except (TypeError, ValueError) as exc:
        return templates.TemplateResponse(
            request, "partials/trade_form_error.html.j2",
            {"error_message": str(exc)},
            status_code=422,
        )

    # 22-F T-G2 (F4): `durable` is bound at `record_event_log`'s OWN
    # return; a close failure after it is contained, never a 500.
    durable = False
    conn = connect(cfg.paths.db_path)
    try:
        try:
            record_event_log(conn, trade_id=trade_id, req=req)
        except ValidationException as exc:
            from swing.web.view_models.trades import build_event_log_form_vm
            vm = build_event_log_form_vm(trade_id=trade_id, cfg=cfg)
            if vm is None:
                # Trade not found / not active — bubble up as 422 with the
                # service-layer error message rather than re-render an
                # absent form. (Active-state precondition is the operator's
                # discriminating signal.)
                return templates.TemplateResponse(
                    request, "partials/trade_form_error.html.j2",
                    {"error_message": str(exc)},
                    status_code=422,
                )
            return templates.TemplateResponse(
                request, "partials/daily_management_event_form.html.j2",
                {"vm": vm, "error_message": str(exc)},
                status_code=422,
            )
        except ValueError as exc:
            # Trade not found / Phase 7 service rejection (terminal state).
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        durable = True
    finally:
        if durable:
            close_after_commit(
                conn, log,
                what=f"The daily-management event on trade #{trade_id}")
        else:
            conn.close()

    # Success: 204 + HX-Redirect. Target route ``/`` (dashboard) IS
    # registered (Phase 6 R5 I3 lesson — verified by route-table + GET-
    # resolves assertion in the regression test). Redirect target was
    # changed from ``/trades/{trade_id}`` to ``/`` in
    # polish-bundle-2026-05-09 Task B.1 so the operator returns to the
    # dashboard after submitting a daily-management event.
    return Response(
        status_code=204,
        headers={"HX-Redirect": "/"},
    )


# Phase 7 Sub-C C.5 — canonical trade-detail page. REGISTERED LAST so the
# bare `/trades/{trade_id}` path-template wildcard does NOT shadow the more
# specific `/trades/entry/form`, `/trades/{trade_id}/exit`, etc. routes
# above. FastAPI/Starlette matches in registration order; the literal
# `entry` segment in /trades/entry/form is matched before this route's
# `{trade_id}` parameter sees the request.
@router.get("/trades/{trade_id}", response_class=HTMLResponse)
def trade_detail(request: Request, trade_id: int):
    """Phase 7 — canonical trade-detail page.

    Renders the Pre-Trade Decision section (gated on
    ``vm.has_pre_trade_data``), the audit log of pre-trade edits, and a
    read-only summary of the trade. Position-management actions remain on
    the dashboard's open-positions row in V1.
    """
    from swing.web.view_models.trades import (
        build_daily_management_timeline_vm,
        build_event_log_form_vm,
    )
    cfg = apply_overrides(request.app.state.cfg)
    templates = request.app.state.templates
    # 3e.8 Bundle 1 (§4.F B.AC.6) — thread the price + OHLCV caches so the
    # detail-page VM can compose per-trade advisories. Mirrors the dashboard
    # route's pattern; closed/reviewed trades short-circuit to advisories=()
    # inside the builder.
    vm = build_trade_detail_vm(
        trade_id=trade_id, cfg=cfg,
        cache=request.app.state.price_cache,
        executor=request.app.state.price_fetch_executor,
        ohlcv_cache=request.app.state.ohlcv_cache,
    )
    if vm is None:
        raise HTTPException(
            status_code=404, detail=f"Trade #{trade_id} not found",
        )
    # Phase 8 Task 5.1 — per-trade timeline section. Always rendered (state-
    # agnostic per spec §7.2; closed trades surface their history). Returns
    # None only when the trade does not exist; the trade_detail VM build
    # above already returned 404 in that case, so the timeline VM is
    # guaranteed non-None here unless a race deletes the trade between the
    # two reads (acceptable: the section will simply render its empty
    # state via the partial's `{% if not timeline_vm.rows %}` branch when
    # rows is empty; the None branch is defensive for the race window).
    timeline_vm = build_daily_management_timeline_vm(
        trade_id=trade_id, cfg=cfg,
    )
    # Codex R1 Major 2 fix — surface the event-log form for active trades.
    # ``build_event_log_form_vm`` returns None for non-active states (closed,
    # reviewed), so the template's ``{% if event_form_vm is not none %}``
    # gate naturally hides the form on those trades. Without this, the POST
    # endpoint exists but the operator has no UI surface to reach it.
    event_form_vm = build_event_log_form_vm(trade_id=trade_id, cfg=cfg)
    return templates.TemplateResponse(
        request, "trades/detail.html.j2",
        {
            "vm": vm,
            "timeline_vm": timeline_vm,
            "event_form_vm": event_form_vm,
        },
    )
