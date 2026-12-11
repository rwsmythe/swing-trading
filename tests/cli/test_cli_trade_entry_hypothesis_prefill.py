"""CLI: `swing trade entry` pre-fills --hypothesis from active recommendation.

Frontend brief §4.3: when the operator names a ticker that has an active
hypothesis match on the ENTRY DATE's night, the CLI auto-fills the
--hypothesis flag with the matcher's suggested label and prints what was
chosen. Explicit --hypothesis still wins as an override; tickers with no
match proceed without pre-fill (current behavior preserved).

D108: the night is the newest complete run whose action session is at or
before --entry-date, never the latest run at typing time. The seeded run's
action session is 2026-04-20, so every entry below in a world WITH a run is
dated on or after it (they were dated 2026-04-15, BEFORE their world's only
run, which only a "latest run" reader could key -- moved by design, plan
section 1; the explicit-override test was moved in round 2, R2-2). The two
entries still dated 2026-04-15 are in worlds with no run at all.
"""
from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from swing.cli import main
from swing.data.db import connect
from tests.cli.test_cli_eval import _minimal_config
from tests.conftest import cli_entry_pre_trade_args


def _setup(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    cfg = _minimal_config(project, home)
    runner = CliRunner()
    runner.invoke(main, ["--config", str(cfg), "db-migrate"])
    return runner, cfg


def _seed_aplus_pipeline(cfg_path: Path, ticker: str) -> None:
    """Seed a complete pipeline run with one A+ candidate for `ticker`."""
    import tomllib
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
            # The risk row production always writes (D84 E-d: an A+ with NO
            # risk row is neither H1 nor H4).
            conn.execute(
                """INSERT INTO candidate_criteria (candidate_id, criterion_name,
                   layer, result) VALUES (?, 'risk_feasibility', 'risk', 'pass')""",
                (cand_cur.lastrowid,),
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


def _read_hypothesis_label(cfg_path: Path, ticker: str) -> str | None:
    import tomllib
    from swing.data.repos.trades import find_any_open_trade
    cfg_data = tomllib.loads(cfg_path.read_text())
    db_path = Path(cfg_data["paths"]["db_path"])
    conn = connect(db_path)
    try:
        t = find_any_open_trade(conn, ticker=ticker)
        return t.hypothesis_label if t is not None else None
    finally:
        conn.close()


def test_entry_pre_fills_hypothesis_from_active_recommendation(tmp_path: Path):
    """Ticker has an active A+ recommendation → --hypothesis auto-fills with
    the suggested label, which starts with the canonical hypothesis name."""
    runner, cfg = _setup(tmp_path)
    _seed_aplus_pipeline(cfg, ticker="AAPL")

    result = runner.invoke(main, [
        "--config", str(cfg), "trade", "entry",
        "--ticker", "AAPL", "--entry-date", "2026-04-20",
        "--entry-price", "180.0", "--shares", "5",
        "--initial-stop", "170.0", "--rationale", "aplus-setup",
        *cli_entry_pre_trade_args(),
    ])
    assert result.exit_code == 0, result.output
    # Operator-visible signal that pre-fill happened.
    assert "Pre-filled --hypothesis" in result.output
    label = _read_hypothesis_label(cfg, "AAPL")
    assert label is not None
    # Brief §0 + Session 1 R1 fix: pre-fill default value MUST start with
    # the canonical hypothesis name so future tripwire/progress
    # aggregation (case-insensitive prefix) attributes the trade correctly.
    assert label.lower().startswith("a+ baseline"), (
        f"pre-fill must preserve canonical prefix; got {label!r}"
    )


def test_entry_explicit_hypothesis_wins_over_pre_fill(tmp_path: Path):
    """When operator passes --hypothesis explicitly, it overrides the
    pre-fill — even when a recommendation exists for the ticker.

    D108 Reviewer A round 2 (R2-2): dated on the run's session, 2026-04-20,
    where the same world DOES offer a suggestion (asserted first). Dated
    2026-04-15 (before the world's only run) there was no competing
    suggestion under D108, and the test passed against a CLI that overwrote
    an explicit label whenever a suggestion existed (measured: a mutant
    pre-filling regardless of --hypothesis passed at 2026-04-15 and fails
    here)."""
    from swing.config import load
    from swing.recommendations.hypothesis_prefill import list_decision_nights

    runner, cfg = _setup(tmp_path)
    _seed_aplus_pipeline(cfg, ticker="AAPL")
    loaded = load(cfg)
    conn = connect(loaded.paths.db_path)
    try:
        night_out: list = []
        offered = list_decision_nights(
            conn, ticker="AAPL", entry_date="2026-04-20",
            starting_equity=loaded.account.starting_equity,
            night_out=night_out)
    finally:
        conn.close()
    default = night_out[0].default_night
    assert default is not None
    suggestion = next(n.label for n in offered
                      if n.candidate_id == default.candidate_id)
    assert suggestion is not None

    explicit = "Operator-overridden hypothesis label"
    assert explicit != suggestion
    result = runner.invoke(main, [
        "--config", str(cfg), "trade", "entry",
        "--ticker", "AAPL", "--entry-date", "2026-04-20",
        "--entry-price", "180.0", "--shares", "5",
        "--initial-stop", "170.0", "--rationale", "aplus-setup",
        "--hypothesis", explicit,
        *cli_entry_pre_trade_args(),
    ])
    assert result.exit_code == 0, result.output
    # Pre-fill message must NOT appear when explicit override is in play.
    assert "Pre-filled --hypothesis" not in result.output
    assert _read_hypothesis_label(cfg, "AAPL") == explicit


def test_entry_no_recommendation_no_prefill(tmp_path: Path):
    """Ticker has no active recommendation → no pre-fill, no message,
    label stored as NULL (preserves Session 1 / pre-existing behavior)."""
    runner, cfg = _setup(tmp_path)
    # No candidate seeded — pipeline_runs has zero rows, so the prefill
    # lookup returns no candidates.
    result = runner.invoke(main, [
        "--config", str(cfg), "trade", "entry",
        "--ticker", "ZZZ", "--entry-date", "2026-04-15",
        "--entry-price", "100.0", "--shares", "1",
        "--initial-stop", "90.0", "--rationale", "vcp-breakout",
        *cli_entry_pre_trade_args(),
    ])
    assert result.exit_code == 0, result.output
    assert "Pre-filled --hypothesis" not in result.output
    assert _read_hypothesis_label(cfg, "ZZZ") is None


def test_entry_pre_fill_idempotent_across_re_runs(tmp_path: Path):
    """Brief §5 watch item: pre-fill must be deterministic. Two entry
    invocations on the same ticker yield the same suggested label."""
    runner, cfg = _setup(tmp_path)
    _seed_aplus_pipeline(cfg, ticker="MSFT")

    r1 = runner.invoke(main, [
        "--config", str(cfg), "trade", "entry",
        "--ticker", "MSFT", "--entry-date", "2026-04-20",
        "--entry-price", "180.0", "--shares", "5",
        "--initial-stop", "170.0", "--rationale", "aplus-setup",
        *cli_entry_pre_trade_args(),
    ])
    assert r1.exit_code == 0, r1.output
    line1 = next(
        ln for ln in r1.output.splitlines() if "Pre-filled --hypothesis" in ln
    )
    label1 = _read_hypothesis_label(cfg, "MSFT")

    # Exit the trade so the second entry doesn't trip the duplicate-open
    # guard, then re-enter.
    runner.invoke(main, [
        "--config", str(cfg), "trade", "exit",
        "--trade-id", "1", "--exit-date", "2026-04-22",
        "--exit-price", "200.0", "--shares", "5", "--reason", "target",
    ])

    r2 = runner.invoke(main, [
        "--config", str(cfg), "trade", "entry",
        "--ticker", "MSFT", "--entry-date", "2026-04-23",
        "--entry-price", "180.0", "--shares", "5",
        "--initial-stop", "170.0", "--rationale", "aplus-setup",
        *cli_entry_pre_trade_args(),
    ])
    assert r2.exit_code == 0, r2.output
    line2 = next(
        ln for ln in r2.output.splitlines() if "Pre-filled --hypothesis" in ln
    )
    label2 = _read_hypothesis_label(cfg, "MSFT")
    assert line1 == line2
    assert label1 == label2


def test_entry_pre_fill_does_not_fall_back_to_a_standalone_eval_d108(
    tmp_path: Path,
):
    """D108 (plan limitation 9, packet D9, CHARC-accepted): the entry
    path's night is an evaluation run OWNED by a complete pipeline row, so
    the standalone-eval fallback the deleted latest-night lookup used (a
    complete pipeline row with a NULL ``evaluation_run_id`` -> the newest
    ``evaluation_runs`` row) leaves the entry path. Live: 13 such pipeline
    rows (ids 8-20), the last 2026-04-24, 0 since. This test inverted from
    the R1-Major-1 fallback it pinned before D108: same world, entry dated
    on the eval's session, and NO prefill.
    """
    runner, cfg = _setup(tmp_path)
    # Seed a complete pipeline_run with NULL evaluation_run_id (legacy) +
    # a standalone eval that DOES have an A+ candidate.
    import tomllib
    cfg_data = tomllib.loads(cfg.read_text())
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
                   VALUES (?, 'AAPL', 'aplus', 180.0, 181.0, 170.0, 'universe')""",
                (eval_id,),
            )
            # The risk row production always writes (D84 E-d).
            conn.execute(
                """INSERT INTO candidate_criteria (candidate_id, criterion_name,
                   layer, result) VALUES (?, 'risk_feasibility', 'risk', 'pass')""",
                (cand_cur.lastrowid,),
            )
            # Pipeline row with NULL FK — exercises the fallback path.
            conn.execute(
                """INSERT INTO pipeline_runs
                   (started_ts, finished_ts, trigger, data_asof_date,
                    action_session_date, state, lease_token,
                    evaluation_run_id)
                   VALUES ('2026-04-17T21:49:00', '2026-04-17T21:55:00',
                           'scheduled', '2026-04-17', '2026-04-20',
                           'complete', 'tok', NULL)""",
            )
    finally:
        conn.close()

    result = runner.invoke(main, [
        "--config", str(cfg), "trade", "entry",
        "--ticker", "AAPL", "--entry-date", "2026-04-20",
        "--entry-price", "180.0", "--shares", "5",
        "--initial-stop", "170.0", "--rationale", "aplus-setup",
        *cli_entry_pre_trade_args(),
    ])
    assert result.exit_code == 0, result.output
    # The standalone eval is not the entry path's night: no pre-fill.
    assert "Pre-filled --hypothesis" not in result.output


def test_entry_pre_fill_when_no_pipeline_run_yet(tmp_path: Path):
    """Fresh-install path: no pipeline_runs row at all → no candidate to
    look up → no pre-fill, no crash."""
    runner, cfg = _setup(tmp_path)
    result = runner.invoke(main, [
        "--config", str(cfg), "trade", "entry",
        "--ticker", "AAPL", "--entry-date", "2026-04-15",
        "--entry-price", "180.0", "--shares", "5",
        "--initial-stop", "170.0", "--rationale", "aplus-setup",
        *cli_entry_pre_trade_args(),
    ])
    assert result.exit_code == 0, result.output
    assert "Pre-filled --hypothesis" not in result.output


def test_t24_the_prefill_line_names_the_night_it_used(tmp_path: Path):
    """D102 T2.4: the prefill line NAMES the night -- `eval <id>, session
    <date>` -- so the operator can see which night's suggestion he is
    accepting. D108: that night is the ENTRY DATE's (its default night)."""
    import tomllib

    runner, cfg = _setup(tmp_path)
    _seed_aplus_pipeline(cfg, ticker="AAPL")
    db_path = Path(tomllib.loads(cfg.read_text())["paths"]["db_path"])
    conn = connect(db_path)
    try:
        eval_id = conn.execute(
            "SELECT id FROM evaluation_runs ORDER BY id DESC LIMIT 1"
        ).fetchone()[0]
    finally:
        conn.close()

    result = runner.invoke(main, [
        "--config", str(cfg), "trade", "entry",
        "--ticker", "AAPL", "--entry-date", "2026-04-20",
        "--entry-price", "180.0", "--shares", "5",
        "--initial-stop", "170.0", "--rationale", "aplus-setup",
        *cli_entry_pre_trade_args(),
    ])
    assert result.exit_code == 0, result.output
    line = [ln for ln in result.output.splitlines()
            if "Pre-filled --hypothesis" in ln]
    assert len(line) == 1, result.output
    label = _read_hypothesis_label(cfg, "AAPL")
    assert line[0] == (
        f"Pre-filled --hypothesis: {label} "
        f"(eval {eval_id}, session 2026-04-20)")
    line[0].encode("ascii")


def test_r1_6_the_prefill_line_names_the_night_the_read_handed_back(
        tmp_path: Path, monkeypatch):
    """Codex R1-6 (sg-label exec round 1): the line must name the night the
    label came from, not a SECOND read of "the latest run". D108: the CLI
    makes ONE night read (the entry date's, handed back through
    ``night_out``) and NO read of "the latest" at all -- so the dashboard's
    latest-run reader is planted to RAISE, and the line still names the
    night the label came from. (Before D108 the plant raced that reader's
    second call; the reader is no longer on this path, so a racing plant
    would be vacuous.)"""
    import tomllib

    import swing.web.view_models.dashboard as dash

    runner, cfg = _setup(tmp_path)
    _seed_aplus_pipeline(cfg, ticker="AAPL")
    db_path = Path(tomllib.loads(cfg.read_text())["paths"]["db_path"])
    conn = connect(db_path)
    try:
        eval_id = conn.execute(
            "SELECT id FROM evaluation_runs ORDER BY id DESC LIMIT 1"
        ).fetchone()[0]
    finally:
        conn.close()
    def _no_latest_read(c):
        raise AssertionError("the entry path read 'the latest run'")

    monkeypatch.setattr(dash, "latest_evaluation_run_id", _no_latest_read)
    result = runner.invoke(main, [
        "--config", str(cfg), "trade", "entry",
        "--ticker", "AAPL", "--entry-date", "2026-04-20",
        "--entry-price", "180.0", "--shares", "5",
        "--initial-stop", "170.0", "--rationale", "aplus-setup",
        *cli_entry_pre_trade_args(),
    ])
    assert result.exit_code == 0, result.output
    line = [ln for ln in result.output.splitlines()
            if "Pre-filled --hypothesis" in ln]
    assert len(line) == 1, result.output
    assert line[0].endswith(f"(eval {eval_id}, session 2026-04-20)"), line
