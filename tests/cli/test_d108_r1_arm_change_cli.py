"""D108 Reviewer A round 1 -- RD condition (c): the CLI carries the arm of its
OWN single night read, and the same check refuses an arm change.

W0, ``--entry-date`` D+1: the CLI's read is ``resting_fire`` (D+1 skip, the
D fire), no ``--hypothesis`` and no ``--decision-candidate``. A same-session
D+1 complete run lands carrying MGNI as ``watch`` at the moment
``record_entry`` reads its night (committed on a second connection).
"""
from __future__ import annotations

from swing.data.db import connect
from tests.cli.test_d108_trade_entry_night import _db, _enter, _keys, _setup
from tests.trades._d108_worlds import D_PLUS_1, add_row, add_run, build_w0


def _plant(monkeypatch, db_path) -> list[int]:
    import swing.trades.entry as entry_mod

    real = entry_mod.resolve_trade_origin
    planted: list[int] = []

    def _racing(conn, ticker, entry_path, **kw):
        if not planted:
            other = connect(db_path)
            try:
                add_run(other, 240, D_PLUS_1, asof="2026-12-10",
                        run_ts="2026-12-10T19:00:00",
                        finished="2026-12-10T19:05:00", pipeline_id=250)
                planted.append(add_row(other, 240, "watch"))
                other.commit()
            finally:
                other.close()
        return real(conn, ticker, entry_path, **kw)

    monkeypatch.setattr(entry_mod, "resolve_trade_origin", _racing)
    return planted


def test_the_cli_refuses_an_arm_change_and_records_nothing(
        tmp_path, monkeypatch):
    """PRE-FIX (measured at ``d67d6697``): exit 0 and
    ``[('pipeline_watch_manual', 22295, None)]`` -- the planted D+1 row
    attached by the fallback, no label. POST-FIX: exit 1, an ASCII message
    saying the night changed and nothing was recorded, no trade."""
    runner, cfg = _setup(tmp_path, build_w0)
    planted = _plant(monkeypatch, _db(cfg))
    result = _enter(runner, cfg, D_PLUS_1)
    assert planted, "the race plant never ran"
    assert (result.exit_code, _keys(cfg)) == (1, []), result.output
    assert "Nothing was recorded" in result.output
    assert "--decision-candidate None" not in result.output
    assert result.output.isascii()


def test_the_cli_same_arm_records_unset(tmp_path):
    """No race: the CLI's read and the service's agree (``resting_fire``)
    and the entry records honest-unset keys (C5's shape), not refused."""
    runner, cfg = _setup(tmp_path, build_w0)
    result = _enter(runner, cfg, D_PLUS_1)
    assert result.exit_code == 0, result.output
    assert _keys(cfg) == [("manual_off_pipeline", None, None)]
