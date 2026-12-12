"""D113 T5 -- the CLI exit ``swing journal sync-entry-price`` (plan T5).

CliRunner over a migrated tmp DB with ``USERPROFILE`` and ``HOME`` both
monkeypatched (the ``correct-entry-date`` harness). Worlds are built through
the production connect and the real emitters (``tests/trades/_d113_fixtures``),
then the connection is closed before the CLI opens its own.
"""
from __future__ import annotations

import shlex
import sqlite3
from pathlib import Path

import pytest
from click.testing import CliRunner

from swing.cli import main
from tests.cli.test_cli_eval import _minimal_config
from tests.trades._d113_fixtures import (
    AFFECTED_TABLES,
    T30_BROKER,
    T30_QTY,
    a5_rows,
    build_exit_world,
    buy_order,
    dump_tables,
    plant_prefix_fill_price,
    run_recon,
    seed_pten_reviewed,
    seed_trade,
    seed_trade30,
    void_trade,
)

_DT = "2026-12-02T14:35:00"


@pytest.fixture
def cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    project = tmp_path / "project"
    project.mkdir(parents=True)
    home = tmp_path / "home"
    home.mkdir(parents=True)
    cfg = _minimal_config(project, home)
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("HOME", str(home))
    runner = CliRunner()
    r = runner.invoke(main, ["--config", str(cfg), "db-migrate"])
    assert r.exit_code == 0, r.output
    return runner, cfg, home / "swing-data" / "swing.db"


def _open(db_path: Path) -> sqlite3.Connection:
    from swing.data.db import connect
    return connect(db_path)


def _invoke(runner: CliRunner, cfg: Path, *args: str):
    return runner.invoke(main, ["--config", str(cfg), *args])


def _sync(runner, cfg, trade_id, *args: str):
    return _invoke(runner, cfg, "journal", "sync-entry-price", str(trade_id),
                   *args)


def _line_after(output: str, prefix: str) -> str:
    for line in output.splitlines():
        stripped = line.strip()
        if stripped.startswith(prefix):
            return stripped[len(prefix):].strip()
    raise AssertionError(f"no line starting {prefix!r} in:\n{output}")


# ---------------------------------------------------------------------------
# D-ESCAPE (brief section 4 bullet 5): every refusal is a ClickException
# ---------------------------------------------------------------------------

_CASES = [
    "not_found", "voided", "no_entry_fill", "non_finite", "nothing",
    "anchor_missing", "anchor_wrong", "reason_required", "caller_held",
]


def _escape_world(conn: sqlite3.Connection, case: str
                  ) -> tuple[int, list[str], str]:
    """(trade_id, extra CLI args, the refusal text the output must carry)."""
    reason = ["--reason", "r"]
    if case == "not_found":
        return 999, ["--discrepancy-id", "1", *reason], "trade 999 not found"
    if case == "voided":
        trade_id, fill_id = seed_trade30(conn, ticker="VOID")
        plant_prefix_fill_price(conn, fill_id, T30_BROKER)
        void_trade(conn, trade_id)
        return trade_id, ["--discrepancy-id", "1", *reason], (
            "the void is the disposition")
    if case == "no_entry_fill":
        trade_id, _ = seed_trade(conn, ticker="NOF", entry_price=20.0,
                                 fills=[], initial_stop=18.0)
        return trade_id, ["--discrepancy-id", "1", *reason], (
            "entry fills: 0 of 0 fills")
    if case == "non_finite":
        trade_id, _ = seed_trade(
            conn, ticker="INF", entry_price=30.0,
            fills=[("entry", 2.0, float("inf"), _DT)], initial_stop=28.0)
        return trade_id, ["--discrepancy-id", "1", *reason], "not finite"
    if case == "nothing":
        trade_id, _ = seed_trade30(conn, ticker="AGR")
        return trade_id, ["--discrepancy-id", "1", *reason], "nothing to do"
    w = build_exit_world(conn)
    newest = str(max(w.current_ids))
    if case == "anchor_missing":
        return w.trade_id, reason, "--discrepancy-id is required"
    if case == "anchor_wrong":
        return w.trade_id, ["--discrepancy-id", str(w.stop_id), *reason], (
            "not a fills-vs-trades divergence row")
    if case == "reason_required":
        return w.trade_id, ["--discrepancy-id", newest, "--reason", "  "], (
            "--reason is required")
    return w.trade_id, ["--discrepancy-id", newest, *reason], (
        "planted caller-held transaction")


@pytest.mark.parametrize("case", _CASES)
def test_d_escape_every_refusal_is_a_click_exception(
    cli, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    runner, cfg, db_path = cli
    conn = _open(db_path)
    try:
        trade_id, args, text = _escape_world(conn, case)
    finally:
        conn.close()
    if case == "caller_held":
        import swing.trades.entry_price_sync as eps
        from swing.trades.reconciliation_auto_correct import (
            CallerHeldTransactionError,
        )

        def _held(*_a, **_k):
            raise CallerHeldTransactionError(
                "planted caller-held transaction")
        monkeypatch.setattr(eps, "sync_entry_price", _held)
    result = _sync(runner, cfg, trade_id, *args)
    assert result.exit_code == 1, result.output
    assert isinstance(result.exception, SystemExit)
    assert text in result.output
    assert "Traceback" not in result.output


# ---------------------------------------------------------------------------
# The dry run
# ---------------------------------------------------------------------------


def test_d_dry_bytes_the_dry_run_writes_nothing(cli) -> None:
    """D-DRY-BYTES (brief section 4 bullet 6): seven table dumps byte-equal,
    and ``PRAGMA data_version`` on a second connection unchanged."""
    runner, cfg, db_path = cli
    conn = _open(db_path)
    try:
        w = build_exit_world(conn)
    finally:
        conn.close()
    watcher = sqlite3.connect(db_path)
    try:
        before = dump_tables(watcher, AFFECTED_TABLES)
        version_before = watcher.execute("PRAGMA data_version").fetchone()[0]
        result = _sync(runner, cfg, w.trade_id, "--dry-run",
                       "--discrepancy-id", str(max(w.current_ids)))
        assert result.exit_code == 0, result.output
        assert dump_tables(watcher, AFFECTED_TABLES) == before
        assert watcher.execute("PRAGMA data_version").fetchone()[0] == (
            version_before)
    finally:
        watcher.close()


def test_d_dry_run_prints_the_ruled_content(cli) -> None:
    """The dry run's content (plan T5): fills, VWAP, rule, the move, the A-5
    difference, RD-2's figures on both bases, the supersede targets, the seam,
    WILL-RESOLVE and STAYS-OPEN, the candidates and the apply command."""
    runner, cfg, db_path = cli
    conn = _open(db_path)
    try:
        w = build_exit_world(conn)
    finally:
        conn.close()
    result = _sync(runner, cfg, w.trade_id, "--dry-run")
    assert result.exit_code == 0, result.output
    out = result.output
    assert "DRY RUN -- nothing written" in out
    assert f"entry fill {w.fill_id}: 2.0 @ 240.7" in out
    assert "entry-fill VWAP: 240.7" in out
    assert "stored rule: single_entry_fill_price" in out
    assert "entry_price 240.47 -> 240.7" in out
    assert "tolerance 0.005" in out
    assert "risk/share: 37.97 -> 38.20" in out
    assert "+1R: 278.44 -> 278.90" in out
    assert "+2R: 316.41 -> 317.10" in out
    assert "prior sync head that would be superseded: none" in out
    assert "seam " in out
    newest_first = sorted(w.current_ids, reverse=True)
    assert "WILL-RESOLVE: " + ", ".join(
        str(i) for i in sorted(w.current_ids)) in out
    assert (f"STAYS-OPEN {w.stale_id}: recorded VWAP 240.6 != written "
            "240.7; close it with: swing journal discrepancy resolve "
            f"{w.stale_id} --resolution journal_corrected --reason") in out
    assert f"candidates (newest first): {newest_first}" in out
    assert (f"apply with: swing journal sync-entry-price {w.trade_id} "
            f"--discrepancy-id {newest_first[0]} --reason") in out


def test_d_dry_cmd_the_printed_apply_command_round_trips(cli) -> None:
    """D-DRY-CMD (C-4): the printed apply command, re-parsed and fed back to
    the CLI, applies."""
    runner, cfg, db_path = cli
    conn = _open(db_path)
    try:
        w = build_exit_world(conn)
    finally:
        conn.close()
    dry = _sync(runner, cfg, w.trade_id, "--dry-run")
    assert dry.exit_code == 0, dry.output
    argv = shlex.split(_line_after(dry.output, "apply with:"))
    assert argv[:3] == ["swing", "journal", "sync-entry-price"]
    applied = _invoke(runner, cfg, *argv[1:])
    assert applied.exit_code == 0, applied.output
    conn = _open(db_path)
    try:
        assert conn.execute(
            "SELECT entry_price FROM trades WHERE id = ?", (w.trade_id,),
        ).fetchone()[0] == 240.7
    finally:
        conn.close()


def test_d_dry_r_the_dry_run_prints_realized_r_and_the_cohort(cli) -> None:
    """D-DRY-R (CLI half, RD-3 (i))."""
    runner, cfg, db_path = cli
    conn = _open(db_path)
    try:
        trade_id, _ = seed_pten_reviewed(conn)
        run_recon(conn)
    finally:
        conn.close()
    result = _sync(runner, cfg, trade_id, "--dry-run")
    assert result.exit_code == 0, result.output
    assert "realized R (typed basis 13.00): 2.0000" in result.output
    assert "realized R (position basis 12.305): 8.8361" in result.output
    assert ("cohort label: hypothesis_label=H-alpha "
            "entry_intent=hypothesis_test_by_design") in result.output


_ZERO_RISK = ("undefined (risk per share is zero: the basis 12.0 equals "
              "initial_stop 12.0)")


@pytest.mark.parametrize(
    ("typed", "fill_price", "zero_shares", "typed_line", "position_line"),
    [
        (13.00, 12.00, False,
         "realized R (typed basis 13.00): 2.0000",
         f"realized R (position basis 12.00): {_ZERO_RISK}"),
        (12.00, 12.305, False,
         f"realized R (typed basis 12.00): {_ZERO_RISK}",
         "realized R (position basis 12.305): 8.8361"),
        (13.00, 12.305, True,
         "realized R (typed basis 13.00): undefined (initial_shares is 0)",
         "realized R (position basis 12.305): undefined "
         "(initial_shares is 0)"),
    ],
    ids=["position-basis-zero-risk", "typed-basis-zero-risk",
         "zero-initial-shares"],
)
def test_r1_01_an_undefined_realized_r_prints_with_its_reason(
    cli, typed: float, fill_price: float, zero_shares: bool,
    typed_line: str, position_line: str,
) -> None:
    """R1-01 (executing round 1): ``_share_weighted_realized_r`` returns
    ``None`` when the basis equals ``initial_stop`` (zero risk per share) or
    ``initial_shares`` is 0. On EITHER basis the dry run prints that R as
    undefined WITH ITS REASON and the preview continues -- never a traceback,
    never a fabricated number. Pre-fix: ``TypeError`` (``None`` under
    ``:.4f``), the preview cut off before the cohort, the findings and the
    apply command."""
    runner, cfg, db_path = cli
    conn = _open(db_path)
    try:
        trade_id, _ = seed_trade(
            conn, ticker="ZR", entry_price=typed,
            fills=[("entry", 15.0, fill_price, "2026-05-19T14:00:00"),
                   ("exit", 15.0, 15.00, "2026-05-25T14:00:00")],
            initial_stop=12.00, state="closed", entry_date="2026-05-19",
            hypothesis_label="H-alpha",
            entry_intent="hypothesis_test_by_design",
        )
        if zero_shares:
            conn.execute("UPDATE trades SET initial_shares = 0 WHERE id = ?",
                         (trade_id,))
            conn.commit()
        run_recon(conn)
    finally:
        conn.close()
    result = _sync(runner, cfg, trade_id, "--dry-run")
    assert result.exception is None, repr(result.exception)
    assert result.exit_code == 0, result.output
    lines = [line.strip() for line in result.output.splitlines()]
    assert typed_line in lines, result.output
    assert position_line in lines, result.output
    assert ("cohort label: hypothesis_label=H-alpha "
            "entry_intent=hypothesis_test_by_design") in lines
    assert any(line.startswith("candidates (newest first):") for line in lines)
    assert any(line.startswith("apply with: swing journal sync-entry-price")
               for line in lines), result.output


# ---------------------------------------------------------------------------
# The apply
# ---------------------------------------------------------------------------


def test_d_apply_leftopen_names_the_stale_row_and_its_command_round_trips(
    cli,
) -> None:
    """D-APPLY-LEFTOPEN (R1-03; C-3 at the user surface)."""
    runner, cfg, db_path = cli
    conn = _open(db_path)
    try:
        w = build_exit_world(conn)
    finally:
        conn.close()
    result = _sync(runner, cfg, w.trade_id, "--discrepancy-id",
                   str(max(w.current_ids)), "--reason", "operator words")
    assert result.exit_code == 0, result.output
    prefix = f"STAYS-OPEN {w.stale_id}: recorded VWAP 240.6 != written 240.7"
    assert prefix in result.output
    line = _line_after(result.output, prefix)
    command = line.split("close it with:", 1)[1].strip()
    assert command.startswith(
        f"swing journal discrepancy resolve {w.stale_id} "
        "--resolution journal_corrected --reason")
    resolved = _invoke(runner, cfg, *shlex.split(command)[1:])
    assert resolved.exit_code == 0, resolved.output
    conn = _open(db_path)
    try:
        assert conn.execute(
            "SELECT resolution FROM reconciliation_discrepancies "
            "WHERE discrepancy_id = ?", (w.stale_id,),
        ).fetchone()[0] == "journal_corrected"
    finally:
        conn.close()


def test_d_apply_without_a_stale_row_prints_no_stays_open(cli) -> None:
    runner, cfg, db_path = cli
    conn = _open(db_path)
    try:
        trade_id, fill_id = seed_trade30(conn)
        plant_prefix_fill_price(conn, fill_id, T30_BROKER)
        run = run_recon(conn, orders=[
            buy_order("SN", price=T30_BROKER, quantity=T30_QTY)])
        anchor = a5_rows(conn, trade_id=trade_id, run_id=run.run_id)[0][0]
    finally:
        conn.close()
    result = _sync(runner, cfg, trade_id, "--discrepancy-id", str(anchor),
                   "--reason", "operator words")
    assert result.exit_code == 0, result.output
    assert "STAYS-OPEN" not in result.output
    assert "entry_price 240.47 -> 240.7" in result.output
    assert f"resolved divergence rows: {anchor}" in result.output


def test_d_ascii_every_output_line_is_ascii(cli) -> None:
    """D-ASCII: cp1252 stdout -- every dry-run and apply line encodes and
    carries no byte above 0x7F."""
    runner, cfg, db_path = cli
    conn = _open(db_path)
    try:
        w = build_exit_world(conn)
    finally:
        conn.close()
    dry = _sync(runner, cfg, w.trade_id, "--dry-run")
    applied = _sync(runner, cfg, w.trade_id, "--discrepancy-id",
                    str(max(w.current_ids)), "--reason", "operator words")
    for result in (dry, applied):
        assert result.exit_code == 0, result.output
        for line in result.output.splitlines():
            encoded = line.encode("cp1252")
            assert all(b < 0x80 for b in encoded), line
