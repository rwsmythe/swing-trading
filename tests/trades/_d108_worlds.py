"""D108 -- world builders for the fill-relative last word (package A).

Every shape is the REAL emitter's, frozen from the operator's live database
(plain ``sqlite3``, ``mode=ro``, v42, read 2026-12-11) -- plan section 5:

  - MGNI candidate 21926 (eval 218, session 2026-12-10, ``watch``): the H2
    fire, non-pass exactly ``{proximity_20ma}``. Its criteria are copied
    VERBATIM below (``H2_FIRE``).
  - MGNI candidate 22294 (eval 219, session 2026-12-11, ``skip``): the next
    night, non-pass ``{adr, proximity_20ma, tightness, vcp_volume_contraction}``
    (``SKIP_22294``), verbatim.
  - ``excluded`` and ``error`` rows carry NO criteria: the emitter writes both
    with ``criteria=()`` (``swing/evaluation/orchestration.py:265-293``; live
    429 of 429 excluded and 46 of 46 error rows). A held name's excluded row
    carries ``notes='open position'``.
  - runs: ``run_ts`` on the data-as-of evening at 17:30, the pipeline row
    finishing about five minutes later on the same date (runs 232/233 live).
  - the registry and its status history are the live shape
    (``seed_sg_registry_as_live``): H1, H2, H4, H5 active; H3
    ``closed-target-met`` since 2026-06-04.

No helper reads ``datetime.now()``; every date is frozen.
"""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from pathlib import Path

from swing.data.db import ensure_schema
from tests.trades._cohort_provenance_fixtures import seed_sg_registry_as_live

MGNI = "MGNI"
MGNI_FIRE_ID = 21926
MGNI_SKIP_ID = 22294
D = "2026-12-10"            # the fill session of trade 31 (brief section 0)
D_PLUS_1 = "2026-12-11"

# MGNI 21926 (eval 218, watch), VERBATIM from the live candidate_criteria.
H2_FIRE: tuple[tuple[str, str, str, str | None, str | None], ...] = (
    ('TT1_above_150_200', 'trend_template', 'pass', 'close=31.16 150MA=21.81 200MA=19.55', 'close > 150MA AND close > 200MA'),
    ('TT2_150_above_200', 'trend_template', 'pass', '150MA=21.81 200MA=19.55', '150MA > 200MA'),
    ('TT3_200_rising', 'trend_template', 'pass', '200MA now=19.55 vs 21bars ago=17.91', '200MA rising over 21 bars'),
    ('TT4_50_above_150_200', 'trend_template', 'pass', '50MA=25.85 150MA=21.81 200MA=19.55', '50MA > 150MA AND 50MA > 200MA'),
    ('TT5_above_50', 'trend_template', 'pass', 'close=31.16 50MA=25.85', 'close > 50MA'),
    ('TT6_above_52w_low_30pct', 'trend_template', 'pass', '+178.2% above 52w low', '>= 30.0% above 52w low'),
    ('TT7_within_52w_high_25pct', 'trend_template', 'pass', '-0.0% from 52w high', '<= 25.0% below 52w high'),
    ('TT8_rs_rank', 'trend_template', 'pass', 'fallback, excess=+35.73% vs SPY 12w', 'outside universe; pass if excess >= +20%'),
    ('prior_trend', 'vcp', 'pass', '121.3%', '>= 25.0% required'),
    ('ma_stack_10_20_50', 'vcp', 'pass', '10MA=28.68 20MA=28.18 50MA=25.85', '10MA > 20MA > 50MA'),
    ('ma_short_rising', 'vcp', 'pass', '10:True 20:True 50:True', 'all three short MAs rising over 5 bars'),
    ('proximity_20ma', 'vcp', 'fail', '+10.58%', '|price - 20MA| <= 5.0% of 20MA'),
    ('adr', 'vcp', 'pass', '4.04%', '>= 4.0% required for sufficient volatility'),
    ('pullback', 'vcp', 'pass', '0.0%', '< 25.0% from consolidation high'),
    ('tightness', 'vcp', 'pass', '2 day streak', '>= 2 consec. days with range <= 0.67 x ADR (2.71%)'),
    ('vcp_volume_contraction', 'vcp', 'pass', 'cons:2,543,100 vs trend:2,544,339', 'consolidation avg volume < prior trend avg volume'),
    ('orderliness', 'vcp', 'pass', 'max 2.30x, CV 0.44', 'max bar <= 3.0x median AND range CV <= 0.60'),
    ('risk_feasibility', 'risk', 'pass', '5 sh, $33.45 risk', '>= 1 share fits in 0.5% of equity ($37.50)'),
)

# MGNI 22294 (eval 219, skip), VERBATIM.
SKIP_22294: tuple[tuple[str, str, str, str | None, str | None], ...] = (
    ('TT1_above_150_200', 'trend_template', 'pass', 'close=30.94 150MA=21.92 200MA=19.64', 'close > 150MA AND close > 200MA'),
    ('TT2_150_above_200', 'trend_template', 'pass', '150MA=21.92 200MA=19.64', '150MA > 200MA'),
    ('TT3_200_rising', 'trend_template', 'pass', '200MA now=19.64 vs 21bars ago=17.98', '200MA rising over 21 bars'),
    ('TT4_50_above_150_200', 'trend_template', 'pass', '50MA=25.96 150MA=21.92 200MA=19.64', '50MA > 150MA AND 50MA > 200MA'),
    ('TT5_above_50', 'trend_template', 'pass', 'close=30.94 50MA=25.96', 'close > 50MA'),
    ('TT6_above_52w_low_30pct', 'trend_template', 'pass', '+176.3% above 52w low', '>= 30.0% above 52w low'),
    ('TT7_within_52w_high_25pct', 'trend_template', 'pass', '-0.7% from 52w high', '<= 25.0% below 52w high'),
    ('TT8_rs_rank', 'trend_template', 'pass', 'fallback, excess=+36.81% vs SPY 12w', 'outside universe; pass if excess >= +20%'),
    ('prior_trend', 'vcp', 'pass', '121.3%', '>= 25.0% required'),
    ('ma_stack_10_20_50', 'vcp', 'pass', '10MA=29.13 20MA=28.26 50MA=25.96', '10MA > 20MA > 50MA'),
    ('ma_short_rising', 'vcp', 'pass', '10:True 20:True 50:True', 'all three short MAs rising over 5 bars'),
    ('proximity_20ma', 'vcp', 'fail', '+9.47%', '|price - 20MA| <= 5.0% of 20MA'),
    ('adr', 'vcp', 'fail', '3.98%', '>= 4.0% required for sufficient volatility'),
    ('pullback', 'vcp', 'pass', '0.7%', '< 25.0% from consolidation high'),
    ('tightness', 'vcp', 'fail', '0 day streak', '>= 2 consec. days with range <= 0.67 x ADR (2.67%)'),
    ('vcp_volume_contraction', 'vcp', 'fail', 'cons:2,550,705 vs trend:2,537,033', 'consolidation avg volume < prior trend avg volume'),
    ('orderliness', 'vcp', 'pass', 'max 2.47x, CV 0.46', 'max bar <= 3.0x median AND range CV <= 0.60'),
    ('risk_feasibility', 'risk', 'pass', '5 sh, $34.85 risk', '>= 1 share fits in 0.5% of equity ($37.50)'),
)


def _with_results(base, results: dict[str, str]):
    return tuple((n, layer, results.get(n, r), v, rule)
                 for (n, layer, r, v, rule) in base)


# An A+ row whose risk layer passes (H1): 21926's roster with proximity passed.
APLUS_H1 = _with_results(H2_FIRE, {"proximity_20ma": "pass"})
# A watch row with ZERO narrow matches (live shape class "neither", e.g.
# candidate 22205 non-pass {adr, tightness}): not H2 (not exactly
# proximity), not H3 (adr is outside the defensible set), H3 closed anyway.
WATCH_NO_MATCH = _with_results(H2_FIRE, {"adr": "fail", "tightness": "fail"})

EMITTER_NO_CRITERIA: tuple = ()


def fresh_db(tmp_path: Path, name: str = "w") -> sqlite3.Connection:
    root = tmp_path / name
    root.mkdir(parents=True, exist_ok=True)
    conn = ensure_schema(root / "swing.db", backup_dir=root / "bak")
    seed_sg_registry_as_live(conn)
    conn.commit()
    return conn


def _prev_day(session: str) -> str:
    return (date.fromisoformat(session) - timedelta(days=1)).isoformat()


def nyse_sessions_back(newest: str, n: int) -> list[str]:
    """The ``n`` NYSE sessions ending at ``newest``, NEWEST FIRST. The walk
    validates every row's ``action_session_date`` as a real session
    (``_require_session_date``), so a fixture session must be one."""
    from swing.evaluation.dates import is_trading_session

    out: list[str] = []
    day = date.fromisoformat(newest)
    while len(out) < n:
        if is_trading_session(day):
            out.append(day.isoformat())
        day -= timedelta(days=1)
    return out


def add_run(
    conn: sqlite3.Connection, eval_id: int, session: str, *,
    asof: str | None = None, run_ts: str | None = None,
    finished: str | None = None, complete: bool = True,
    pipeline_id: int | None = None, state: str = "complete",
) -> int:
    """One ``evaluation_runs`` row and (``complete``) its owning pipeline
    row. Default stamps are the nightly shape: data as of the evening BEFORE
    the action session, ``run_ts`` 17:30:04 that evening, finished 17:35:48
    the same evening (eval 218 / run 232 live)."""
    asof = asof or _prev_day(session)
    run_ts = run_ts or f"{asof}T17:30:04"
    finished = finished or f"{run_ts[:10]}T17:35:48"
    conn.execute(
        "INSERT INTO evaluation_runs (id, run_ts, data_asof_date, "
        "action_session_date, finviz_csv_path, tickers_evaluated, "
        "aplus_count, watch_count, skip_count, excluded_count, error_count) "
        "VALUES (?, ?, ?, ?, NULL, 367, 0, 88, 277, 2, 0)",
        (eval_id, run_ts, asof, session))
    if complete:
        pid = pipeline_id if pipeline_id is not None else eval_id + 14
        conn.execute(
            "INSERT INTO pipeline_runs (id, started_ts, finished_ts, trigger,"
            " data_asof_date, action_session_date, state, lease_token, "
            "evaluation_run_id) VALUES (?, ?, ?, 'scheduled', ?, ?, ?, ?, ?)",
            (pid, run_ts, finished, asof, session, state, f"lease-{pid}",
             eval_id))
    return eval_id


def add_row(
    conn: sqlite3.Connection, eval_id: int, bucket: str, *,
    ticker: str = MGNI, cid: int | None = None, criteria=None,
    notes: str | None = None, sector: str = "Communication Services",
    industry: str = "Advertising Agencies", pivot: float | None = 31.18,
    stop: float | None = 24.49, close: float | None = 31.16,
) -> int:
    """One ``candidates`` row with its criteria. ``criteria`` defaults by
    bucket to the REAL emitter shape: watch -> ``H2_FIRE``, skip ->
    ``SKIP_22294``, aplus -> ``APLUS_H1``, excluded/error -> none (and
    pivot/stop None, as the emitter writes them)."""
    if criteria is None:
        criteria = {"watch": H2_FIRE, "skip": SKIP_22294,
                    "aplus": APLUS_H1}.get(bucket, EMITTER_NO_CRITERIA)
    if bucket in ("excluded", "error"):
        pivot = stop = None
        if notes is None:
            notes = ("open position" if bucket == "excluded"
                     else "OHLCV fetch failed")
    cur = conn.execute(
        "INSERT INTO candidates (id, evaluation_run_id, ticker, bucket, "
        "close, pivot, initial_stop, adr_pct, tight_streak, pullback_pct, "
        "prior_trend_pct, rs_rank, rs_return_12w_vs_spy, rs_method, "
        "pattern_tag, notes, sector, industry) VALUES "
        "(?, ?, ?, ?, ?, ?, ?, 4.04, 2, 0.0, 121.25, NULL, 0.357, "
        "'fallback_spy', NULL, ?, ?, ?)",
        (cid, eval_id, ticker, bucket, close, pivot, stop, notes, sector,
         industry))
    new_id = int(cur.lastrowid)
    conn.executemany(
        "INSERT INTO candidate_criteria (candidate_id, criterion_name, layer,"
        " result, value, rule) VALUES (?, ?, ?, ?, ?, ?)",
        [(new_id, *c) for c in criteria])
    return new_id


TRADE_31 = 31
FILL_62 = 62


def add_unset_trade(
    conn: sqlite3.Connection, *, entry_date: str = D,
    fill_datetime: str | None = None,
    entry_intent: str = "hypothesis_test_by_design", ticker: str = MGNI,
) -> int:
    """Trade 31's live shape, the package-B case (read 2026-12-11, plain
    ``sqlite3``, ``mode=ro``, v42: ``~/swing-data/review-transcripts/d108-b/
    u2/u2_live_read.txt``): MGNI, ``entered``, ``manual_off_pipeline`` with a
    NULL label and candidate, ``hypothesis_test_by_design``, 4 shares at
    31.26, stop 24.49; its entry fill 62 ``operator_typed`` with NO envelope
    (so no ``fill_envelope_identity`` row and no latch link).
    ``fill_datetime`` defaults to the entry date at the synthetic 16:00:00,
    as live; a test that plants a divergence passes its own."""
    fill_datetime = fill_datetime or f"{entry_date}T16:00:00"
    conn.execute(
        "INSERT INTO trades (id, ticker, entry_date, entry_price, "
        "initial_shares, initial_stop, current_stop, state, trade_origin, "
        "pre_trade_locked_at, current_size, current_avg_cost, last_fill_at, "
        "hypothesis_label, candidate_id, entry_intent, sector, industry) "
        "VALUES (?, ?, ?, 31.26, 4, 24.49, 24.49, 'entered', "
        "'manual_off_pipeline', ?, 4.0, 31.26, ?, NULL, NULL, ?, "
        "'Communication Services', 'Advertising Agencies')",
        (TRADE_31, ticker, entry_date, fill_datetime, fill_datetime,
         entry_intent))
    conn.execute(
        "INSERT INTO fills (fill_id, trade_id, fill_datetime, action, "
        "quantity, price, manual_entry_confidence, reconciliation_status, "
        "fill_origin) VALUES (?, ?, ?, 'entry', 4.0, 31.26, 'normal', "
        "'unreconciled', 'operator_typed')",
        (FILL_62, TRADE_31, fill_datetime))
    return TRADE_31


def build_w0(conn: sqlite3.Connection, *, with_d_plus_1: bool = True) -> dict:
    """W0 (brief section 0 / A4): session D ``watch`` with the narrow H2 fire
    (MGNI 21926, eval 218, run 232), session D+1 ``skip`` (22294, eval 219,
    run 233). ``with_d_plus_1=False`` is the world BEFORE run 233 existed."""
    add_run(conn, 218, D, pipeline_id=232)
    add_row(conn, 218, "watch", cid=MGNI_FIRE_ID)
    if with_d_plus_1:
        add_run(conn, 219, D_PLUS_1, finished="2026-12-10T17:36:01",
                pipeline_id=233)
        add_row(conn, 219, "skip", cid=MGNI_SKIP_ID, pivot=31.46)
    conn.commit()
    return {"fire": MGNI_FIRE_ID, "skip": MGNI_SKIP_ID}
