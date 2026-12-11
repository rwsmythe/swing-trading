"""Trade-origin derivation service (Phase 7 §10; D108 fill-relative).

Maps (the entry night's bucket × entry_path × the named night) to the
4-value trade_origin enum. The night is ``resolve_entry_night``'s: the newest
COMPLETE run whose ``action_session_date`` is at or before the entry's
``entry_date`` (D108, brief section 1) -- never the latest run at the moment
of typing. ``aplus`` -> ``pipeline_aplus``; ``watch`` -> the path rule
(``HYP_RECS_BUTTON`` -> ``pipeline_watch_hyp_recs``, else
``pipeline_watch_manual``); the RESTING arm (the last word does not carry the
ticker as aplus or watch, but a bounded watch fire is in the window) -> the
path rule only when the operator NAMED the offered fire on this submission,
else ``manual_off_pipeline``; ``off`` -> ``manual_off_pipeline``.

The pipeline_runs.state CHECK enum is ('running','complete','failed',
'blocked','force_cleared') -- we filter on 'complete' (not 'completed').
candidates.evaluation_run_id (NOT pipeline_run_id) is the join key into
evaluation_runs.id, which pipeline_runs.evaluation_run_id references once
the evaluate step finishes.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Any


class EntryPath(StrEnum):
    APLUS_TODAY_DECISION = "aplus_today_decision"
    HYP_RECS_BUTTON = "hyp_recs_button"
    MANUAL_WEB_FORM = "manual_web_form"
    CLI_MANUAL = "cli_manual"


def _latest_complete_evaluation_run_id(conn: sqlite3.Connection) -> int | None:
    """Return the evaluation_run_id of the most-recent COMPLETE pipeline run.

    Returns None when no pipeline run has reached state='complete' with a
    non-NULL evaluation_run_id (legacy pre-0006 rows, or a fresh DB).
    """
    row = conn.execute(
        "SELECT evaluation_run_id FROM pipeline_runs "
        "WHERE state = 'complete' AND evaluation_run_id IS NOT NULL "
        "ORDER BY finished_ts DESC, id DESC LIMIT 1"
    ).fetchone()
    return int(row[0]) if row and row[0] is not None else None


# ---------------------------------------------------------------------------
# D108 -- THE ENTRY NIGHT, relative to the FILL (plan section 1).
#
# The run an entry is judged against is the newest COMPLETE run whose
# `action_session_date` is at or before the entry's `entry_date` -- never the
# latest run at the moment of typing (brief section 1, RD position a). One
# read, `resolve_entry_night`, serves the origin, the offered decision nights,
# the candidate fallback and the form's date-dependent anchors; package B's
# eligibility reads it too.
# ---------------------------------------------------------------------------

ENTRY_NIGHT_ARMS: frozenset[str] = frozenset(
    {"aplus", "watch", "resting_fire", "off"})

# The buckets whose last word carries a pipeline origin (aplus -> pipeline_aplus,
# watch -> a watch origin). Any other bucket -- or no row -- is the resting arm.
_PIPELINE_BUCKETS = frozenset({"aplus", "watch"})


@dataclass(frozen=True)
class LastWord:
    """A complete evaluation run and the pipeline row that owns it."""

    evaluation_run_id: int
    pipeline_run_id: int
    action_session_date: str
    data_asof_date: str
    run_ts: str
    pipeline_finished_ts: str | None


@dataclass(frozen=True)
class NightRow:
    """One ticker row in a complete run."""

    candidate_id: int
    evaluation_run_id: int
    pipeline_run_id: int
    bucket: str
    action_session_date: str
    data_asof_date: str


@dataclass(frozen=True)
class EntryFire:
    """The bounded watch fire (plan 1.5): its row and its as-of keys
    (``derive_cohort_keys_for_fire``'s ``_FireKeys``)."""

    row: NightRow
    keys: Any


@dataclass(frozen=True)
class FormNight:
    """The night the form's date-dependent anchors read (`L-F7` = J, exact in
    `L-FOLLOW-4`): the default night when there is one, else the last word.
    ``candidate_id`` is None when the ticker is absent from that run."""

    evaluation_run_id: int
    pipeline_run_id: int
    pipeline_finished_ts: str | None
    candidate_id: int | None


@dataclass(frozen=True)
class EntryNight:
    """What `resolve_entry_night` read for (ticker, entry date).

    ``offered`` is newest first; ``default_night`` is the last-word row on
    the aplus / watch arms and None on ``resting_fire`` and ``off`` -- no
    consumer reads ``offered[0]`` as a default (`L-FOLLOW-1`). ``fire`` is
    the bounded watch fire on ``resting_fire`` (and on ``watch`` only when
    asked, package B). ``degrade_note`` is set when a read the arm needed
    could not be made (`L-F8` = D); the arm is then ``off``.
    """

    entry_date: str | None
    last_word: LastWord | None
    ticker_row: NightRow | None
    arm: str
    offered: tuple[NightRow, ...] = ()
    default_night: NightRow | None = None
    fire: EntryFire | None = None
    degrade_note: str | None = None

    def __post_init__(self) -> None:
        if self.arm not in ENTRY_NIGHT_ARMS:
            raise ValueError(
                f"EntryNight.arm {self.arm!r} is not one of "
                f"{sorted(ENTRY_NIGHT_ARMS)}")

    @property
    def form_night(self) -> FormNight | None:
        if self.default_night is not None:
            row = self.default_night
            return FormNight(
                evaluation_run_id=row.evaluation_run_id,
                pipeline_run_id=row.pipeline_run_id,
                pipeline_finished_ts=(
                    self.last_word.pipeline_finished_ts
                    if self.last_word is not None
                    and self.last_word.evaluation_run_id
                    == row.evaluation_run_id else None),
                candidate_id=row.candidate_id)
        if self.last_word is None:
            return None
        return FormNight(
            evaluation_run_id=self.last_word.evaluation_run_id,
            pipeline_run_id=self.last_word.pipeline_run_id,
            pipeline_finished_ts=self.last_word.pipeline_finished_ts,
            candidate_id=(None if self.ticker_row is None
                          else self.ticker_row.candidate_id))


def _complete_runs_at_or_before(
    conn: sqlite3.Connection, entry_date: str,
) -> list[LastWord]:
    """Plan 1.2: evaluation runs owned by a COMPLETE pipeline row (non-NULL
    ``evaluation_run_id``) whose session and run stamp PARSE, with session
    ``<=`` the entry date, newest first by ``(action_session_date, run_ts,
    evaluation_run_id)`` on PARSED values. An unparseable run is LEFT OUT, as
    D102's offer leaves it out. More than one complete pipeline row for one
    evaluation run (0 live): the newest by ``(finished_ts, id)`` owns it."""
    bound = date.fromisoformat(entry_date)
    rows = conn.execute(
        "SELECT er.id, er.action_session_date, er.data_asof_date, er.run_ts, "
        "pr.id, pr.finished_ts FROM evaluation_runs er "
        "JOIN pipeline_runs pr ON pr.evaluation_run_id = er.id "
        "WHERE pr.state = 'complete'").fetchall()
    owner: dict[int, tuple] = {}
    for run_id, session, asof, run_ts, pr_id, finished in rows:
        key = (str(finished or ""), int(pr_id))
        held = owner.get(int(run_id))
        if held is None or key > held[0]:
            owner[int(run_id)] = (key, session, asof, run_ts, int(pr_id),
                                  finished)
    ranked = []
    for run_id, (_k, session, asof, run_ts, pr_id, finished) in owner.items():
        try:
            parsed_session = date.fromisoformat(str(session))
            parsed_ts = datetime.fromisoformat(str(run_ts))
        except (TypeError, ValueError):
            continue
        if parsed_session > bound:
            continue
        ranked.append(((parsed_session, parsed_ts, run_id), LastWord(
            evaluation_run_id=run_id, pipeline_run_id=pr_id,
            action_session_date=str(session), data_asof_date=str(asof),
            run_ts=str(run_ts),
            pipeline_finished_ts=None if finished is None else str(finished))))
    ranked.sort(key=lambda r: r[0], reverse=True)
    return [r[1] for r in ranked]


def _ticker_rows_in(
    conn: sqlite3.Connection, ticker: str, runs: list[LastWord],
) -> list[tuple[tuple, NightRow]]:
    """Every row of ``ticker`` in ``runs``, keyed by the last-word ranking
    ``(action_session_date, run_ts, candidate_id)`` on parsed values."""
    by_run = {r.evaluation_run_id: r for r in runs}
    out = []
    for cid, run_id, bucket in conn.execute(
            "SELECT id, evaluation_run_id, bucket FROM candidates "
            "WHERE ticker = ?", (ticker,)).fetchall():
        run = by_run.get(int(run_id))
        if run is None:
            continue
        key = (date.fromisoformat(run.action_session_date),
               datetime.fromisoformat(run.run_ts), int(cid))
        out.append((key, NightRow(
            candidate_id=int(cid), evaluation_run_id=run.evaluation_run_id,
            pipeline_run_id=run.pipeline_run_id, bucket=str(bucket),
            action_session_date=run.action_session_date,
            data_asof_date=run.data_asof_date)))
    out.sort(key=lambda r: r[0], reverse=True)
    return out


def _note(exc: BaseException) -> str:
    """A walk refusal as an entry-path note. The surface's terminal "Nothing
    was written." is dropped: on the entry path the ENTRY is written."""
    return str(exc).removesuffix(" Nothing was written.")


def _bounded_watch_fire(
    conn: sqlite3.Connection, *, ticker: str, entry_date: str,
    runs: list[LastWord],
) -> tuple[EntryFire | None, str | None]:
    """Plan 1.5 -- the ticker's bounded watch fire for an entry dated D.

    1. kind 2's walk, UNCHANGED and bucket-blind: the first window row with
       exactly one AS-OF narrow match;
    2. that row's bucket must be ``watch``, else NO FIRE: the walk does not
       continue past a non-watch stop (`L-RD-C1`). The matcher reads the
       STORED bucket and every narrow rule tests it first, so the one
       non-watch stop is an ``aplus`` row (H1/H4), OUT by F3 (iii) = (a);
    3. its run must be among the first ``WATCH_FIRE_WINDOW_ROWS`` complete
       runs at or before D (RD's bound);
    4. its keys through the ONE derivation, with kind 2's same-session
       creation-order gate at ``fill_session = D`` (A offers only what B
       admits), and the derived hypothesis must equal the walk's;
    5. every other refusal inside 1-4 is CAUGHT and becomes a note.
    "No fire in the window" (`NoFireInWindowError`) is not a degrade.

    Returns ``(fire, None)``, ``(None, None)`` for no fire, or
    ``(None, note)`` for a degrade. Never raises a correction refusal.
    """
    from swing.data.repos.candidates import fetch_candidate_by_id
    from swing.recommendations.hypothesis_prefill import WATCH_FIRE_WINDOW_ROWS
    from swing.trades import cohort_provenance_correction as cpc

    try:
        last = cpc._derive_last_fire(
            conn, ticker=ticker, fill_session=entry_date)
    except cpc.NoFireInWindowError:
        return None, None
    except cpc.CohortProvenanceCorrectionError as exc:
        return None, _note(exc)
    fire = fetch_candidate_by_id(conn, last.candidate_id)
    if fire is None:  # pragma: no cover -- read one statement ago
        return None, f"candidate {last.candidate_id} vanished mid-read."
    if fire.candidate.bucket != "watch":
        return None, None
    bounded = {r.evaluation_run_id: r
               for r in runs[:WATCH_FIRE_WINDOW_ROWS]}
    run = bounded.get(int(last.evaluation_run_id))
    if run is None:
        return None, None
    try:
        keys = cpc.derive_cohort_keys_for_fire(
            conn, candidate=fire.candidate, candidate_id=last.candidate_id,
            evaluation_run_id=run.evaluation_run_id,
            run_ts_parsed=datetime.fromisoformat(run.run_ts),
            gate=cpc._same_session_creation_order_gate(
                ((run.action_session_date, "the fire's evaluation run"),),
                fill_session=entry_date))
        if keys.hypothesis_id != last.hypothesis_id:
            raise cpc._refuse(
                f"the derivation for candidate {last.candidate_id} selected "
                f"hypothesis {keys.hypothesis_id}, but the last-fire walk "
                f"matched hypothesis {last.hypothesis_id} on the same row. "
                "Two reads of one record disagree, so neither is evidence.")
    except cpc.CohortProvenanceCorrectionError as exc:
        return None, _note(exc)
    return EntryFire(row=NightRow(
        candidate_id=int(last.candidate_id),
        evaluation_run_id=run.evaluation_run_id,
        pipeline_run_id=run.pipeline_run_id, bucket="watch",
        action_session_date=run.action_session_date,
        data_asof_date=run.data_asof_date), keys=keys), None


def resolve_entry_night(
    conn: sqlite3.Connection, *, ticker: str, entry_date, with_fire: bool = False,
) -> EntryNight:
    """THE entry night for (``ticker``, ``entry_date``) -- plan 1.6.

    - the date does not parse, or no complete run is at or before it ->
      ``off``, nothing offered (a malformed date carries a note; this
      function NEVER raises on the date -- each caller's own raiser refuses
      it before any key is persisted, plan 1.7);
    - the last word carries the ticker as ``aplus`` / ``watch`` -> that arm;
      ``offered`` = the ticker's ``WATCH_FIRE_WINDOW_ROWS`` newest rows in
      complete runs at or before D, restricted to that bucket (F6 = A);
      ``default_night`` = the last-word row (the framework's own statement);
      ``with_fire=True`` on ``watch`` also reads the bounded fire (B only);
    - otherwise (``skip``, ``excluded``, ``error`` or NO ROW, `L-RD-F1`) ->
      the bounded fire (``_bounded_watch_fire``): a fire -> ``resting_fire``,
      ``offered = (fire,)``, ``default_night`` None (the fire is never the
      default, `L-RD-F3`); no fire -> ``off``.
    """
    from swing.recommendations.hypothesis_prefill import WATCH_FIRE_WINDOW_ROWS
    from swing.trades.entry import _entry_date_to_iso

    try:
        d = _entry_date_to_iso(entry_date)[:10]
    except (ValueError, TypeError) as exc:
        return EntryNight(
            entry_date=None, last_word=None, ticker_row=None, arm="off",
            degrade_note=(f"the entry date {entry_date!r} does not parse "
                          f"({exc}); no decision night was read."))
    runs = _complete_runs_at_or_before(conn, d)
    if not runs:
        return EntryNight(entry_date=d, last_word=None, ticker_row=None,
                          arm="off")
    last_word = runs[0]
    rows = _ticker_rows_in(conn, ticker, runs)
    ticker_row = next((row for _k, row in rows
                       if row.evaluation_run_id == last_word.evaluation_run_id),
                      None)
    if ticker_row is not None and ticker_row.bucket in _PIPELINE_BUCKETS:
        window = [row for _k, row in rows[:WATCH_FIRE_WINDOW_ROWS]]
        offered = tuple(r for r in window if r.bucket == ticker_row.bucket)
        fire = note = None
        if with_fire and ticker_row.bucket == "watch":
            fire, note = _bounded_watch_fire(
                conn, ticker=ticker, entry_date=d, runs=runs)
        return EntryNight(
            entry_date=d, last_word=last_word, ticker_row=ticker_row,
            arm=ticker_row.bucket, offered=offered,
            default_night=ticker_row, fire=fire, degrade_note=note)
    fire, note = _bounded_watch_fire(conn, ticker=ticker, entry_date=d,
                                     runs=runs)
    if fire is None:
        return EntryNight(entry_date=d, last_word=last_word,
                          ticker_row=ticker_row, arm="off", degrade_note=note)
    return EntryNight(
        entry_date=d, last_word=last_word, ticker_row=ticker_row,
        arm="resting_fire", offered=(fire.row,), default_night=None,
        fire=fire)


def _path_origin(entry_path: EntryPath) -> str:
    if entry_path == EntryPath.HYP_RECS_BUTTON:
        return "pipeline_watch_hyp_recs"
    return "pipeline_watch_manual"


def resolve_trade_origin(
    conn: sqlite3.Connection, ticker: str, entry_path: EntryPath, *,
    entry_date, named_candidate_id: int | None = None,
) -> tuple[str, EntryNight]:
    """The origin AND the night it was read from, from ONE read (plan 1.8).

    | arm            | named night                | origin               |
    | aplus          | any                        | pipeline_aplus       |
    | watch          | any                        | the path rule        |
    | resting_fire   | the offered fire           | the path rule        |
    | resting_fire   | none, or an id not offered | manual_off_pipeline  |
    | off            | any                        | manual_off_pipeline  |

    ``entry_date`` is REQUIRED and keyword-only: a default would keep
    "latest" silently. ``named_candidate_id`` is the night the operator named
    on THIS submission (D102), or None.
    """
    night = resolve_entry_night(conn, ticker=ticker, entry_date=entry_date)
    if night.arm == "aplus":
        return "pipeline_aplus", night
    if night.arm == "watch":
        return _path_origin(entry_path), night
    if (night.arm == "resting_fire" and named_candidate_id is not None
            and named_candidate_id in {r.candidate_id for r in night.offered}):
        return _path_origin(entry_path), night
    return "manual_off_pipeline", night


def derive_trade_origin(
    conn: sqlite3.Connection, ticker: str, entry_path: EntryPath, *,
    entry_date, named_candidate_id: int | None = None,
) -> str:
    """``resolve_trade_origin(...)[0]``, the same REQUIRED ``entry_date``.

    Returns one of: pipeline_aplus, pipeline_watch_hyp_recs,
    pipeline_watch_manual, manual_off_pipeline.
    """
    return resolve_trade_origin(
        conn, ticker, entry_path, entry_date=entry_date,
        named_candidate_id=named_candidate_id)[0]
