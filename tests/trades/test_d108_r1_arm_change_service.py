"""D108 Reviewer A round 1 -- the arm-change check at the SERVICE
(CHARC 20261211T104209Z items 2, 3 and 5; RD 20261211T104226Z condition a).

``EntryRequest.entry_night_arm`` is a CLAIM: the arm of the night the caller
read. ``None`` = no claim, and such a caller is unchanged byte for byte. A
claimed arm that differs from the arm ``record_entry`` reads REFUSES on the
ordinary path (``DecisionNightRefusedError(None)``) and is LOGGED, never
refused, on a latched entry (LK7).
"""
from __future__ import annotations

import logging

import pytest

from swing.data.db import open_connection
from swing.trades.entry import DecisionNightRefusedError
from tests.trades._d108_worlds import (
    D_PLUS_1,
    add_row,
    add_run,
    build_w0,
    fresh_db,
)
from tests.trades.test_d108_service import enter, keys, mgni_req


def _plant_watch_run_on_first_read(monkeypatch, db_path) -> list[int]:
    """A same-session D+1 complete run carrying MGNI as ``watch``, committed
    on a second connection the first time ``record_entry`` reads its night."""
    import swing.trades.entry as entry_mod

    real = entry_mod.resolve_trade_origin
    planted: list[int] = []

    def _racing(conn, ticker, entry_path, **kw):
        if not planted:
            other = open_connection(db_path)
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


def test_the_field_defaults_to_no_claim():
    # PRE-FIX: AttributeError (no such field).
    assert mgni_req(D_PLUS_1).entry_night_arm is None


def test_an_unknown_arm_is_a_typed_error():
    # A typo would make every comparison differ and refuse every entry; the
    # claim is checked against the one arm set at construction.
    with pytest.raises(ValueError, match="entry_night_arm"):
        mgni_req(D_PLUS_1, entry_night_arm="resting")


def test_a_caller_passing_no_arm_is_unchanged(tmp_path, monkeypatch):
    """CHARC item 5: no claim, no check. The R1-1 race at the service with
    ``entry_night_arm`` absent writes exactly what it wrote before the check
    existed: ``('pipeline_watch_manual', <the planted D+1 row>, None)`` (the
    fallback's default night; no label was posted)."""
    conn = fresh_db(tmp_path)
    build_w0(conn)
    db_path = tmp_path / "w" / "swing.db"
    planted = _plant_watch_run_on_first_read(monkeypatch, db_path)
    result = enter(conn, mgni_req(D_PLUS_1))
    assert keys(conn, result.trade_id)[:3] == (
        "pipeline_watch_manual", planted[0], None)


def test_a_claimed_arm_that_differs_refuses_and_writes_nothing(
        tmp_path, monkeypatch):
    """The same race with the claim the route would make (``resting_fire``):
    PRE-FIX the row above; POST-FIX ``DecisionNightRefusedError(None)`` and
    nothing written."""
    conn = fresh_db(tmp_path)
    build_w0(conn)
    db_path = tmp_path / "w" / "swing.db"
    planted = _plant_watch_run_on_first_read(monkeypatch, db_path)
    with pytest.raises(DecisionNightRefusedError) as exc:
        enter(conn, mgni_req(D_PLUS_1, entry_night_arm="resting_fire"))
    assert planted
    assert exc.value.text is None
    assert conn.execute("SELECT COUNT(*) FROM trades").fetchone()[0] == 0


def test_the_same_claimed_arm_records(tmp_path):
    """No race: the claim equals the service's read (``resting_fire`` on W0
    for D+1) and the entry records honest-unset keys, not refused."""
    conn = fresh_db(tmp_path)
    build_w0(conn)
    result = enter(conn, mgni_req(D_PLUS_1, entry_night_arm="resting_fire"))
    assert keys(conn, result.trade_id)[:3] == (
        "manual_off_pipeline", None, None)


def test_a_latched_entry_with_a_differing_arm_is_logged_and_written(
        tmp_path, caplog):
    """RD (a) / CHARC item 3: a LATCHED entry is never refused for an arm
    change; it is LOGGED (one warning) and written with exactly the keys the
    same entry writes with no claim. 22-A's latch world (case 1's shape): the
    service reads FTRE's night as ``aplus``; the claim says ``off``. PRE-FIX:
    TypeError (no such field)."""
    from tests._latch_probe_world_22a import accept_and_link
    from tests.trades.test_22a_task9_entry_wiring import (
        ACCEPT_SESSION,
        build_world,
        written,
    )
    from tests.trades.test_22a_task9_entry_wiring import enter as enter_22a
    from tests.trades.test_22a_task9_entry_wiring import req as req_22a

    rows = []
    for name, arm in (("plain", None), ("claimed", "off")):
        conn, cfg, candidate_id = build_world(tmp_path, name)
        accept_and_link(conn, candidate_id, session=ACCEPT_SESSION)
        conn.commit()
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            result = enter_22a(conn, cfg, req_22a(entry_night_arm=arm))
        rows.append(written(conn, result.trade_id))
        arm_logs = [r for r in caplog.records
                    if "arm change" in r.getMessage()]
        assert len(arm_logs) == (0 if arm is None else 1), arm_logs
    assert rows[0] == rows[1]
    assert rows[1][1] is not None, "the latch's candidate was written"
