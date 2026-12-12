"""D113 T6 at the CLI (C-5 (ii)): the ``(trades, entry_price)`` reservation
reaches every CLI surface that can submit a correction payload as a TYPED
message (exit 2, ``UsageError``), never a traceback (D34); nothing written."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from click.testing import CliRunner

from swing.cli import main
from tests.cli.test_cli_eval import _minimal_config
from tests.trades._d113_fixtures import (
    build_exit_world,
    trade_scoped_pending,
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


def _invoke(runner: CliRunner, cfg: Path, *args: str):
    return runner.invoke(main, ["--config", str(cfg), *args])


def _state(db_path: Path, trade_id: int) -> tuple:
    conn = _open(db_path)
    try:
        return (
            conn.execute("SELECT entry_price, current_stop FROM trades "
                         "WHERE id = ?", (trade_id,)).fetchone(),
            conn.execute("SELECT correction_id, superseded_by_correction_id "
                         "FROM reconciliation_corrections "
                         "ORDER BY correction_id").fetchall(),
            conn.execute("SELECT discrepancy_id, resolution FROM "
                         "reconciliation_discrepancies "
                         "ORDER BY discrepancy_id").fetchall(),
        )
    finally:
        conn.close()


def _assert_typed_refusal(result) -> None:
    assert result.exit_code == 2, result.output
    assert "swing journal sync-entry-price" in result.output
    assert "Traceback" not in result.output


@pytest.mark.parametrize(
    ("kind", "choice"),
    [("unknown_schwab_subtype", "operator_truth"),
     ("validator_rejected", "operator_alternative")],
    ids=["D-RES-CLI-MULTI", "D-RES-CLI-SINGLE"],
)
def test_d_res_cli_tier2_payload_is_refused_typed(cli, kind, choice) -> None:
    """Pre-fix: exit 0 and ``trades.entry_price == 1.0``."""
    runner, cfg, db_path = cli
    conn = _open(db_path)
    try:
        trade_id, did = trade_scoped_pending(conn, kind=kind)
    finally:
        conn.close()
    before = _state(db_path, trade_id)
    result = _invoke(runner, cfg, "journal", "discrepancy",
                     "resolve-ambiguity", str(did), "--choice", choice,
                     "--custom-value", json.dumps({"entry_price": 1.0}),
                     "--reason", "r")
    _assert_typed_refusal(result)
    assert _state(db_path, trade_id) == before


@pytest.mark.parametrize(
    ("kind", "choice", "payload"),
    [
        ("unknown_schwab_subtype", "operator_truth",
         {"entry_intent": "standard", "entry_price": 1.0}),
        ("unknown_schwab_subtype", "operator_truth",
         {"entry_price": 1.0, "entry_intent": "standard"}),
        ("validator_rejected", "operator_alternative",
         {"entry_intent": "standard", "entry_price": 1.0}),
        ("validator_rejected", "operator_alternative",
         {"entry_price": 1.0, "entry_intent": "standard"}),
    ],
    ids=["multi-sibling-first", "multi-entry-price-first",
         "single-sibling-first", "single-entry-price-first"],
)
def test_r1_02_cli_a_reserved_sibling_never_shadows_the_refusal(
    cli, kind: str, choice: str, payload: dict,
) -> None:
    """R1-02 (executing round 1) at the CLI, both key orders: beside another
    reserved member (``entry_intent``) the payload still gets the TYPED
    entry_price refusal (exit 2, ``sync-entry-price``). Pre-fix, multi-field
    with the sibling first: exit 1 and entry_intent's routing message, the
    entry_price refusal never reached."""
    runner, cfg, db_path = cli
    conn = _open(db_path)
    try:
        trade_id, did = trade_scoped_pending(conn, kind=kind)
    finally:
        conn.close()
    before = _state(db_path, trade_id)
    result = _invoke(runner, cfg, "journal", "discrepancy",
                     "resolve-ambiguity", str(did), "--choice", choice,
                     "--custom-value", json.dumps(payload), "--reason", "r")
    _assert_typed_refusal(result)
    assert "assign-intent" not in result.output
    assert _state(db_path, trade_id) == before


def test_d_res_cli_t3_payload_carrying_entry_price_is_refused(cli) -> None:
    """D-RES-CLI-T3: a tier-2 ``current_stop`` head, then an override whose
    payload adds ``entry_price`` -> typed refusal; the head stays the head
    and no row is added."""
    from swing.trades.reconciliation_auto_correct import apply_tier2_resolution

    runner, cfg, db_path = cli
    conn = _open(db_path)
    try:
        trade_id, did = trade_scoped_pending(conn,
                                             kind="unknown_schwab_subtype")
        head = apply_tier2_resolution(
            conn, discrepancy_id=did, choice_code="operator_truth",
            operator_custom_payload={"current_stop": 205.0},
            operator_reason="r").correction_id
    finally:
        conn.close()
    before = _state(db_path, trade_id)
    result = _invoke(runner, cfg, "journal", "discrepancy",
                     "override-correction", str(head), "--truth-value",
                     json.dumps({"current_stop": 206.0, "entry_price": 1.0}),
                     "--reason", "r", "--force")
    _assert_typed_refusal(result)
    assert _state(db_path, trade_id) == before


def test_d_res_t3_target_cli_overriding_a_sync_row_is_refused(cli) -> None:
    """D-RES-T3-TARGET at the CLI: pre-fix exit 0 and the sync row superseded
    by an ``operator_overridden`` ``trades/current_stop`` row."""
    from swing.trades.entry_price_sync import sync_entry_price

    runner, cfg, db_path = cli
    conn = _open(db_path)
    try:
        w = build_exit_world(conn)
        sync = sync_entry_price(conn, trade_id=w.trade_id,
                                discrepancy_id=max(w.current_ids),
                                reason="r")
    finally:
        conn.close()
    before = _state(db_path, w.trade_id)
    result = _invoke(runner, cfg, "journal", "discrepancy",
                     "override-correction", str(sync.correction_id),
                     "--truth-value", json.dumps({"current_stop": 200.0}),
                     "--reason", "r", "--force")
    _assert_typed_refusal(result)
    assert _state(db_path, w.trade_id) == before
