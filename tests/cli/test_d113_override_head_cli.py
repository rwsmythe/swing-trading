"""D113 T8 at the CLI (SF-1): ``override-correction`` computes its chain head
with the C-7 target selector, and the C-5 refusal-to-undo path works end to
end.

After T7 a tier-1 on an entry fill leaves TWO unsuperseded rows on its
discrepancy (the fill row F1 and the sync row S1, which targets the TRADE).
The old all-siblings head computation read that as a corrupted chain: it
printed the MULTIPLE-chain-heads WARNING and called F1 "mid-chain" -- on
exactly the path the C-5 refusal sends the operator down ("correct the entry
FILL instead"). The selector scopes the head to the discrepancy's own target.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from click.testing import CliRunner

from swing.cli import main
from tests.cli.test_cli_eval import _minimal_config
from tests.trades._d113_fixtures import (
    T30_BROKER,
    T30_QTY,
    buy_order,
    corrections_of,
    entry_price_of,
    fill_price_of,
    fresh_a5_count,
    run_recon,
    seed_trade30,
)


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


def _all(result) -> str:
    """stdout and stderr together (the WARNING is echoed with err=True)."""
    err = ""
    try:
        err = result.stderr or ""
    except ValueError:  # an older click without separate stderr capture
        err = ""
    return (result.output or "") + err


def _row(conn: sqlite3.Connection, cid: int) -> dict:
    cur = conn.execute(
        "SELECT * FROM reconciliation_corrections WHERE correction_id = ?",
        (cid,))
    names = [d[0] for d in cur.description]
    return dict(zip(names, cur.fetchone(), strict=True))


def test_d_sf1_undo_refused_on_the_sync_row_then_done_on_the_fill_row(
    cli,
) -> None:
    """D-SF1-UNDO. (1) D-R1-PIVOT's state: F1 and S1 on discrepancy D1,
    entry_price 240.7. (2) Overriding S1 to put the typed price back is
    refused with the C-5 message, nothing written. (3) Following the message
    -- override F1 back to 240.47, through the prompt -- prints "IS the
    current chain head" and no WARNING, no "MULTIPLE chain heads", no
    "mid-chain"; afterwards the fill and entry_price read 240.47, F1 is
    superseded by the tier-3 row, S1 by a new operator sync row S2 citing D1
    and its run, and a fresh run emits no A-5 row. Pre-fix (all other tasks
    in), step (3) printed the multiple-chain-heads WARNING naming F1 and S1
    and the mid-chain line."""
    runner, cfg, db_path = cli
    conn = _open(db_path)
    try:
        trade_id, fill_id = seed_trade30(conn)
        run = run_recon(conn, orders=[
            buy_order("SN", price=T30_BROKER, quantity=T30_QTY)])
        (d1,) = conn.execute(
            "SELECT discrepancy_id FROM reconciliation_discrepancies "
            "WHERE run_id = ? AND fill_id = ? "
            "AND discrepancy_type = 'entry_price_mismatch'",
            (run.run_id, fill_id)).fetchone()
        rows = corrections_of(conn, d1)
        assert [(c.affected_table, c.field_name) for c in rows] == [
            ("fills", "price"), ("trades", "entry_price")]
        f1, s1 = rows[0].correction_id, rows[1].correction_id
        assert entry_price_of(conn, trade_id) == 240.7
        before = conn.execute(
            "SELECT * FROM reconciliation_corrections ORDER BY correction_id",
        ).fetchall()
    finally:
        conn.close()

    # (2) The typed price back on the column, through the sync row: refused.
    r2 = runner.invoke(main, [
        "--config", str(cfg), "journal", "discrepancy", "override-correction",
        str(s1), "--truth-value", json.dumps({"entry_price": 240.47}),
        "--reason", "r", "--force"])
    assert r2.exit_code == 2, _all(r2)
    assert "correct the entry FILL" in _all(r2)
    assert "sync-entry-price" in _all(r2)
    assert "Traceback" not in _all(r2)
    conn = _open(db_path)
    try:
        assert conn.execute(
            "SELECT * FROM reconciliation_corrections ORDER BY correction_id",
        ).fetchall() == before
        assert entry_price_of(conn, trade_id) == 240.7
    finally:
        conn.close()

    # (3) He follows the message: override the FILL's correction, prompted.
    r3 = runner.invoke(main, [
        "--config", str(cfg), "journal", "discrepancy", "override-correction",
        str(f1), "--truth-value", json.dumps({"price": 240.47}),
        "--reason", "r"], input="y\n")
    out = _all(r3)
    assert r3.exit_code == 0, out
    assert "IS the current chain head" in out
    for absent in ("WARNING", "MULTIPLE chain heads", "mid-chain"):
        assert absent not in out, (absent, out)
    conn = _open(db_path)
    try:
        assert fill_price_of(conn, fill_id) == 240.47
        assert entry_price_of(conn, trade_id) == 240.47
        t3 = _row(conn, f1)["superseded_by_correction_id"]
        assert t3 is not None
        assert (_row(conn, t3)["affected_table"],
                _row(conn, t3)["correction_action"]) == (
            "fills", "operator_overridden")
        s2 = _row(conn, s1)["superseded_by_correction_id"]
        assert s2 is not None
        s2_row = _row(conn, s2)
        assert (s2_row["affected_table"], s2_row["field_name"],
                s2_row["correction_action"], s2_row["correction_choice"],
                s2_row["applied_by"]) == (
            "trades", "entry_price", "operator_resolved_ambiguity",
            "sync_entry_price", "operator")
        assert (s2_row["discrepancy_id"], s2_row["reconciliation_run_id"]) == (
            d1, run.run_id)
        assert fresh_a5_count(conn, trade_id) == 0
    finally:
        conn.close()


def test_d_sf1_prompt_on_a_sync_row_names_it_and_the_service_refuses(
    cli,
) -> None:
    """SF-1's identity-mark branch: prompted (no ``--force``), an override of
    a SYNC row prints that it is a derived-entry_price sync row in place of
    the chain-head line, and the service then refuses it (T6) -- exit 2,
    nothing written. Pre-fix it printed the MULTIPLE-chain-heads WARNING and
    called the row the chain head of a corrupted chain."""
    runner, cfg, db_path = cli
    conn = _open(db_path)
    try:
        _trade_id, fill_id = seed_trade30(conn)
        run = run_recon(conn, orders=[
            buy_order("SN", price=T30_BROKER, quantity=T30_QTY)])
        (d1,) = conn.execute(
            "SELECT discrepancy_id FROM reconciliation_discrepancies "
            "WHERE run_id = ? AND fill_id = ? "
            "AND discrepancy_type = 'entry_price_mismatch'",
            (run.run_id, fill_id)).fetchone()
        s1 = corrections_of(conn, d1)[1].correction_id
        before = conn.execute(
            "SELECT * FROM reconciliation_corrections ORDER BY correction_id",
        ).fetchall()
    finally:
        conn.close()
    r = runner.invoke(main, [
        "--config", str(cfg), "journal", "discrepancy", "override-correction",
        str(s1), "--truth-value", json.dumps({"current_stop": 205.0}),
        "--reason", "r"], input="y\n")
    out = _all(r)
    assert r.exit_code == 2, out
    # The PROMPT's line (the service's T6 refusal also says "is a D113
    # entry_price sync row", so only this wording pins the prompt branch).
    assert (f"correction {s1} is a D113 entry_price sync row: "
            "trades.entry_price is derived and cannot be overridden; correct "
            "the entry FILL's correction instead (the sync follows).") in out
    for absent in ("WARNING", "MULTIPLE chain heads", "mid-chain",
                   "IS the current chain head", "Traceback"):
        assert absent not in out, (absent, out)
    conn = _open(db_path)
    try:
        assert conn.execute(
            "SELECT * FROM reconciliation_corrections ORDER BY correction_id",
        ).fetchall() == before
    finally:
        conn.close()
