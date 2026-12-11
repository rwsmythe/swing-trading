"""Unit tests for swing.recommendations.hypothesis_prefill.

Lifted helper from swing/cli.py:_lookup_active_recommendation_label
(pre-Phase-4.5) to swing/recommendations/hypothesis_prefill.py.

D108 (`L-ENC-IC6`): ``lookup_active_recommendation_label`` is DELETED -- its
job (the label an operator who does not choose gets) collapsed into the
DEFAULT night of ``list_decision_nights``, read for the entry date. These
tests are moved onto that read (``_default_label`` below); every expected
label is unchanged.

Test seed pattern mirrors tests/cli/test_cli_trade_entry_hypothesis_prefill.py
so the helper-side and CLI-side tests exercise identical fixture shape.
"""
from __future__ import annotations

from pathlib import Path

import tomllib
from click.testing import CliRunner

from swing.cli import main
from swing.data.db import connect
from swing.recommendations.hypothesis_prefill import list_decision_nights
from tests.cli.test_cli_eval import _minimal_config


# The seeded run's action session (both seeders below).
ENTRY_DATE = "2026-04-20"


def _default_label(conn, *, ticker: str, starting_equity: float):
    """The default night's label for ``ticker`` on ``ENTRY_DATE`` (None when
    there is no default night) -- what the deleted lookup returned."""
    out: list = []
    nights = list_decision_nights(
        conn, ticker=ticker, entry_date=ENTRY_DATE,
        starting_equity=starting_equity, night_out=out)
    default = out[0].default_night
    if default is None:
        return None
    return next(n.label for n in nights
                if n.candidate_id == default.candidate_id)


def _setup(tmp_path: Path) -> Path:
    project = tmp_path / "project"
    project.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    cfg = _minimal_config(project, home)
    runner = CliRunner()
    runner.invoke(main, ["--config", str(cfg), "db-migrate"])
    return cfg


def _seed_aplus_pipeline(cfg_path: Path, ticker: str, *,
                         risk_result: str | None = None) -> None:
    """Seed a complete pipeline run with one A+ candidate for `ticker`.

    `risk_result` seeds the candidate's `risk_feasibility` row (the shape
    production always writes). The default seeds NO risk row, the EMPTY-layer
    shape R-T4.5 needs (D84 E-d); a test asserting an H1 label passes
    `risk_result="pass"`."""
    cfg_data = tomllib.loads(cfg_path.read_text())
    db_path = Path(cfg_data["paths"]["db_path"])
    conn = connect(db_path)
    try:
        with conn:
            cur = conn.execute(
                """INSERT INTO evaluation_runs
                   (run_ts, data_asof_date, action_session_date, finviz_csv_path,
                    tickers_evaluated, aplus_count, watch_count, skip_count,
                    excluded_count, error_count,
                    rs_universe_version, rs_universe_hash)
                   VALUES (?, ?, ?, NULL, 1, 1, 0, 0, 0, 0, 'v1', 'h1')""",
                ("2026-04-17T21:49:00", "2026-04-17", "2026-04-20"),
            )
            eval_id = cur.lastrowid
            cand_cur = conn.execute(
                """INSERT INTO candidates (evaluation_run_id, ticker, bucket,
                   close, pivot, initial_stop, rs_method)
                   VALUES (?, ?, 'aplus', 180.0, 181.0, 170.0, 'universe')""",
                (eval_id, ticker),
            )
            if risk_result is not None:
                conn.execute(
                    """INSERT INTO candidate_criteria (candidate_id,
                       criterion_name, layer, result)
                       VALUES (?, 'risk_feasibility', 'risk', ?)""",
                    (cand_cur.lastrowid, risk_result),
                )
            conn.execute(
                """INSERT INTO pipeline_runs
                   (started_ts, finished_ts, trigger, data_asof_date,
                    action_session_date, state, lease_token,
                    evaluation_run_id)
                   VALUES ('2026-04-17T21:49:00', '2026-04-17T21:55:00',
                           'scheduled', '2026-04-17', '2026-04-20',
                           'complete', 'tok', ?)""",
                (eval_id,),
            )
    finally:
        conn.close()


def test_lookup_active_recommendation_label_returns_exact_matcher_label(
    tmp_path: Path,
):
    """Discriminating: with an A+ candidate seeded for AAPL, the helper
    returns EXACTLY the matcher's suggested_label_descriptive output.

    Per Codex R1 Major 3, exact-equality (not prefix-match) catches
    wrong-label bugs WITHIN the same hypothesis family — e.g. a regression
    that returned `suggested_label_short`, picked the wrong prioritized
    index, or formatted the bucket-suffix differently.

    For the seed fixture (bucket='aplus', no failing criteria), the
    matcher chain produces "A+ baseline (aplus)" deterministically — see
    "Matcher output for the seed fixture" near the top of this plan.
    The plan's load-bearing constant.

    Sanity: if the helper short-circuited (wrong table query), forgot
    the prioritizer step, returned the wrong field, or read from a
    stale evaluation_run_id, this exact-equality assertion fails.
    """
    cfg = _setup(tmp_path)
    _seed_aplus_pipeline(cfg, ticker="AAPL", risk_result="pass")

    cfg_data = tomllib.loads(cfg.read_text())
    db_path = Path(cfg_data["paths"]["db_path"])
    conn = connect(db_path)
    try:
        label = _default_label(
            conn, ticker="AAPL", starting_equity=1200.0,
        )
    finally:
        conn.close()

    # Exact-equality with the matcher's deterministic output for this
    # fixture. NOT a prefix match — the matcher's full descriptive
    # label is the contract.
    assert label == "A+ baseline (aplus)", (
        f"helper must return exact matcher output; got {label!r}"
    )


def test_lookup_active_recommendation_label_returns_None_for_non_matching(
    tmp_path: Path,
):
    """Degenerate: ticker has no candidate row → helper returns None.
    Preserves the no-match → NULL persistence guarantee (downstream
    record_entry → canonicalize_hypothesis_label semantic).

    Sanity: if the helper falsely returned the label from another
    ticker (cursor-iteration bug, missing ticker filter), this
    assertion would fail.
    """
    cfg = _setup(tmp_path)
    _seed_aplus_pipeline(cfg, ticker="AAPL")  # AAPL exists; ZZZ does not.

    cfg_data = tomllib.loads(cfg.read_text())
    db_path = Path(cfg_data["paths"]["db_path"])
    conn = connect(db_path)
    try:
        label = _default_label(
            conn, ticker="ZZZ", starting_equity=1200.0,
        )
    finally:
        conn.close()

    assert label is None


def _seed_watch_pipeline(cfg_path: Path, ticker: str) -> None:
    """Seed a completed pipeline run with one watch-bucket candidate for `ticker`.

    No criteria rows → criteria=() → label = "Broad-watch baseline (watch)".
    """
    cfg_data = tomllib.loads(cfg_path.read_text())
    db_path = Path(cfg_data["paths"]["db_path"])
    conn = connect(db_path)
    try:
        with conn:
            cur = conn.execute(
                """INSERT INTO evaluation_runs
                   (run_ts, data_asof_date, action_session_date, finviz_csv_path,
                    tickers_evaluated, aplus_count, watch_count, skip_count,
                    excluded_count, error_count,
                    rs_universe_version, rs_universe_hash)
                   VALUES (?, ?, ?, NULL, 1, 0, 1, 0, 0, 0, 'v1', 'h1')""",
                ("2026-04-17T21:49:00", "2026-04-17", "2026-04-20"),
            )
            eval_id = cur.lastrowid
            conn.execute(
                """INSERT INTO candidates (evaluation_run_id, ticker, bucket,
                   close, pivot, initial_stop, rs_method)
                   VALUES (?, ?, 'watch', 180.0, 181.0, 170.0, 'universe')""",
                (eval_id, ticker),
            )
            conn.execute(
                """INSERT INTO pipeline_runs
                   (started_ts, finished_ts, trigger, data_asof_date,
                    action_session_date, state, lease_token,
                    evaluation_run_id)
                   VALUES ('2026-04-17T21:49:00', '2026-04-17T21:55:00',
                           'scheduled', '2026-04-17', '2026-04-20',
                           'complete', 'tok', ?)""",
                (eval_id,),
            )
    finally:
        conn.close()


def test_lookup_returns_broad_watch_label_for_watch_candidate(tmp_path: Path):
    """Task 5 discriminating: watch-bucket candidate with no narrow match
    → helper returns "Broad-watch baseline (watch)" (include_baseline=True
    opt-in at the prefill call site).

    Bug (pre-fix): include_baseline=False → no match → returns None.
    Fix: include_baseline=True → baseline phase fires → returns broad-watch label.
    """
    cfg = _setup(tmp_path)
    _seed_watch_pipeline(cfg, ticker="WCH")

    cfg_data = tomllib.loads(cfg.read_text())
    db_path = Path(cfg_data["paths"]["db_path"])
    conn = connect(db_path)
    try:
        label = _default_label(
            conn, ticker="WCH", starting_equity=1200.0,
        )
    finally:
        conn.close()

    # No criteria rows → no failing criteria → label has no "; failed: " suffix.
    assert label == "Broad-watch baseline (watch)", (
        f"watch candidate with no narrow match must get broad-watch label; got {label!r}"
    )


def test_lookup_returns_narrow_label_for_aplus_candidate(tmp_path: Path):
    """Narrow-first structural guard: A+ candidate → narrow "A+ baseline (aplus)"
    label, NOT the broad-watch fallback. The two-phase gate is structural
    (baseline fires only when narrow phase returns zero matches).
    """
    cfg = _setup(tmp_path)
    _seed_aplus_pipeline(cfg, ticker="AAPL", risk_result="pass")

    cfg_data = tomllib.loads(cfg.read_text())
    db_path = Path(cfg_data["paths"]["db_path"])
    conn = connect(db_path)
    try:
        label = _default_label(
            conn, ticker="AAPL", starting_equity=1200.0,
        )
    finally:
        conn.close()

    assert label == "A+ baseline (aplus)", (
        f"A+ candidate must still return narrow label (not broad-watch); got {label!r}"
    )


def test_an_aplus_candidate_with_NO_risk_row_prefills_NOTHING(tmp_path: Path):  # noqa: N802
    """R-T4.5 -- E-d REVERSED, the prefill consumer (R3-02). An `aplus`
    candidate with no risk row is neither H1 nor H4 (an unmeasured layer is
    not a pass and not a flag), and the baseline fallback is watch-only, so the
    prefill offers NOTHING. Before D84 this returned the H1 label."""
    cfg = _setup(tmp_path)
    _seed_aplus_pipeline(cfg, ticker="AAPL")   # NO risk row

    cfg_data = tomllib.loads(cfg.read_text())
    db_path = Path(cfg_data["paths"]["db_path"])
    conn = connect(db_path)
    try:
        label = _default_label(
            conn, ticker="AAPL", starting_equity=1200.0,
        )
    finally:
        conn.close()

    assert label is None
