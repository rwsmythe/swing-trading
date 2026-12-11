"""The entry surfaces' decision-night offer and its labels -- used by the CLI
(`swing trade entry`) and the web entry form.

D108: the offer is read for the ENTRY DATE through
``swing.trades.origin.resolve_entry_night`` -- the newest COMPLETE run whose
action session is at or before the entry date -- never "the latest run at
typing time". The same read gives the origin (``resolve_trade_origin``), so
the offered nights, their bucket and the recorded origin agree by
construction.

Labels: on the aplus / watch arms each offered night carries the matcher's
suggestion against the CURRENT registry (D102, accepted limitation 1: a
suggestion the operator confirms, never evidence). The matcher's
``suggested_label_descriptive`` starts with the canonical hypothesis name, so
it is passed through unchanged. On the resting arm the one offered night (the
bounded watch fire) carries the AS-OF label the correction kinds write
(``derive_cohort_keys_for_fire``), and no progress read runs.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

# Arc 22-B RULING R1-3-SURFACES item 2: the prefill DEGRADES on both
# consuming surfaces (CLI `swing trade entry`, the web entry-form GET) --
# a bookkeeping transient must never refuse a REAL TRADE (R1-1's
# asymmetry). The suggestion is skipped and the entry PROCEEDS; the
# operator sees this exact ASCII line (the CLI prints it; the web form
# renders it beside the field). Shared here so both surfaces render the
# identical ruled text.
PREFILL_UNAVAILABLE_TEXT = (
    "hypothesis suggestion unavailable: cohort read raced an intent write; "
    "pass --hypothesis or re-run"
)

# D102 T2.3 / D108 A7: the refusal when a night the operator NAMED cannot be
# validated because the offer's governed read raced. ONE sentence, shared by
# the web POST (which appends its re-render suffix) and the CLI's
# `--decision-candidate` (which appends its own: the CLI renders no form).
DECISION_NIGHTS_UNAVAILABLE_TEXT = (
    "Trade entry rejected: the decision nights could not be re-read (the "
    "cohort read raced an intent write), so the chosen night was not "
    "validated."
)

# D102/D104 (sg-label arc, N = 5 RULED by CHARC and RD): how many of a
# ticker's newest candidates rows count as "recent" for a watch fire. ONE
# constant, read by the entry form's decision-night offer and by the
# watch-fire relabel's last-fire walk
# (`swing/trades/cohort_provenance_correction.py`), so the two paths cannot
# disagree about the window. The reason is RD's, not a measurement: a fill
# more than five of the ticker's rows after its fire is a resting order
# older than a week of briefings, and it stops counting as that fire.
WATCH_FIRE_WINDOW_ROWS = 5


@dataclass(frozen=True)
class DecisionNight:
    """One night the entry form offers as the trade's DECISION night (D102).

    ``label`` is the matcher's suggestion for that night's candidate row
    against the CURRENT registry (accepted limitation 1: a suggestion the
    operator confirms, never evidence), or ``None`` when nothing matched.
    """

    candidate_id: int
    evaluation_run_id: int
    action_session_date: str
    data_asof_date: str
    bucket: str
    label: str | None


def label_for_candidate(cand, *, registry, progress) -> str | None:
    """THE one ``include_baseline=True`` prefill call site (D102 T2.1).

    The governance tripwire
    (``tests/integration/test_include_baseline_inventory_guard.py``) pins
    the opt-in call sites by AST census, so the per-night lister reaches
    THIS function instead of adding a site (its other caller, the
    latest-night lookup, was deleted by D108).

    ``progress`` is a zero-argument callable returning the progress
    summaries, called only when the matcher returned something -- so the
    expensive cohort read still runs only after a match, exactly as before
    the extraction, and a caller labelling several nights memoizes it.
    """
    from swing.recommendations.hypothesis import (
        match_candidate_to_hypotheses,
        prioritize_recommendations,
    )

    matches = match_candidate_to_hypotheses(cand, registry=registry, include_baseline=True)
    if not matches:
        return None
    prioritized = prioritize_recommendations(
        matches, registry=registry, progress=progress(),
    )
    if not prioritized:
        return None
    return prioritized[0].suggested_label_descriptive


def _progress_reader(conn, registry, *, starting_equity, budget_seconds):
    """A memoized zero-argument progress read for ``label_for_candidate``.
    ``CohortReadRacedError`` propagates from the first call, as before."""
    from swing.web.view_models.dashboard import build_recommendation_progress

    memo: list = []

    def read():
        if not memo:
            _, summaries = build_recommendation_progress(
                conn, registry, starting_equity=starting_equity,
                budget_seconds=budget_seconds,
            )
            memo.append(summaries)
        return memo[0]

    return read


def list_decision_nights(
    conn: sqlite3.Connection, *, ticker: str, entry_date, starting_equity: float,
    budget_seconds: float | None = None, night_out: list | None = None,
) -> list[DecisionNight]:
    """The nights the entry form offers for ``ticker`` on ``entry_date``.

    ONE read of ``resolve_entry_night`` (the entry date's night, D108); its
    ``offered`` rows are labelled, newest first:

    - aplus / watch arms: the ticker's ``WATCH_FIRE_WINDOW_ROWS`` newest rows
      in complete runs at or before the entry date, restricted to the last
      word's bucket (F6 = A; a watch fire followed by an aplus night is an A+
      entry, RD); each labelled by ``label_for_candidate`` against the
      current registry, the progress read memoized;
    - resting arm: the bounded watch fire only, labelled with its AS-OF label
      (``fire.keys.hypothesis_label``) and NO progress read;
    - off: ``[]`` -- the form then behaves exactly as before.

    ``night_out`` (the Codex R1-6 precedent): when a list is passed, the
    ``EntryNight`` this call READ is appended to it right after the read and
    BEFORE any label read, so a caller naming the night names THIS read's
    night even when the label read races. ``CohortReadRacedError`` from the
    progress read propagates; the caller degrades (GET, CLI prefill) or
    refuses (POST, a named CLI night).

    Which night is the DEFAULT is ``EntryNight.default_night``'s answer, never
    position in this list (`L-FOLLOW-1`).
    """
    from swing.data.repos.candidates import fetch_candidate_by_id
    from swing.data.repos.hypothesis import list_hypotheses
    from swing.trades.origin import resolve_entry_night

    night = resolve_entry_night(conn, ticker=ticker, entry_date=entry_date)
    if night_out is not None:
        night_out.append(night)
    if not night.offered:
        return []
    if night.arm == "resting_fire":
        row = night.offered[0]
        return [DecisionNight(
            candidate_id=row.candidate_id,
            evaluation_run_id=row.evaluation_run_id,
            action_session_date=row.action_session_date,
            data_asof_date=row.data_asof_date, bucket=row.bucket,
            label=night.fire.keys.hypothesis_label)]

    registry = list_hypotheses(conn)
    progress = _progress_reader(
        conn, registry, starting_equity=starting_equity,
        budget_seconds=budget_seconds)
    nights: list[DecisionNight] = []
    for row in night.offered:
        cited = fetch_candidate_by_id(conn, row.candidate_id)
        label = (None if cited is None else label_for_candidate(
            cited.candidate, registry=registry, progress=progress))
        nights.append(DecisionNight(
            candidate_id=row.candidate_id,
            evaluation_run_id=row.evaluation_run_id,
            action_session_date=row.action_session_date,
            data_asof_date=row.data_asof_date, bucket=row.bucket,
            label=label))
    return nights
