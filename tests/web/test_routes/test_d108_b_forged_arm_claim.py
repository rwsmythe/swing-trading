"""D108 Reviewer B -- a forged arm claim that equals the service's read.

THE LIMITATION (CHARC 20261211T130156Z, accepted; plan section 6, item 15):
the form's arm claim (``decision_entry_arm``) protects an honest form against a
night that changed under it. It is not a defence against a hand-edited hidden
field. A claim altered to equal the arm the service reads at the write is not
refused, and the entry then records exactly what a submission carrying NO claim
records: the night as the service reads it at the write. The claim is never
authority: no altered claim can make the service write a value it would not
itself derive.

THE PIN. Reviewer B's own world: the form is built for entry date D while MGNI's
arm is ``off`` (a skip-only night); a same-session complete run for D then
lands carrying MGNI as ``watch`` (candidate 2). Three POSTs, each against its
OWN fresh database built to the SAME state (so each POST starts from identical
state and none sees another's write):

  (a) the honest stale claim ``off`` with ``decision_entry_date`` = D: a 400,
      nothing written. ALREADY PINNED, not duplicated here:
      ``tests/web/test_routes/test_d108_g_arm_claim.py::
      test_g1_an_off_form_open_across_a_same_session_watch_run_is_refused``
      (the same world, the same two requests; it asserts 400, written == []
      and the recovery form carrying ``watch``).
  (b) the claim altered to ``watch``, ``decision_entry_date`` = D.
  (c) NO claim at all: ``decision_entry_arm`` absent and ``decision_entry_date``
      dropped (an older tab / a hand post).

(b) and (c) both succeed and write BYTE-IDENTICAL rows. That is the reduction
CHARC ruled load-bearing, put in a test: it makes any future divergence between
the forged-equal path and the no-claim path a red.

THE EXPECTED ROW, verified against what the code writes (not assumed):
``trade_origin='pipeline_watch_manual'``, ``candidate_id`` = the planted D
watch row (2: the world's skip row is 1), ``hypothesis_label`` NULL (the
service's default night for a bare ``watch`` row carries no label),
``pattern_evaluation_id`` NULL.

The comparison is over EVERY row the POST wrote to EVERY table (a snapshot of
all tables before the POST, a snapshot after, the difference; so the trade, its
fill, its event and the price-fetch audit row are all inside it, and a future
child row would be too), minus the columns named in ``_CLOCK``.
"""
from __future__ import annotations

import sqlite3

from fastapi.testclient import TestClient

from swing.data.db import connect
from swing.web.app import create_app
from tests.trades._d108_worlds import D, add_row, add_run
from tests.web._d108_web import (
    build,
    freeze_today,
    get_form,
    hidden,
    payload,
)
from tests.web.test_routes.test_d108_entry_post import (
    OK,
    _second_cfg,
    form_fields,
)

# Excluded from the byte comparison, measured by diffing a (b) and a (c) run
# column by column with nothing excluded (the POST wrote four tables: trades,
# fills, trade_events, yfinance_calls). Each exclusion differs between ANY two
# POSTs made at different instants whatever the arm:
#   trade_events.ts          -- the route's ``event_ts=datetime.now()``.
#   trades.attempt_id        -- the per-attempt ``uuid4`` token (entry.py
#                               ``_begin_attempt_identity``): unique per attempt
#                               BY DESIGN, so no two rows may ever agree on it.
#   yfinance_calls (the WHOLE table) -- the audit row of a LIVE yfinance
#                               download the POST triggers (the web layer's
#                               own price/bar read for MGNI; the suite does not
#                               stub it). Its ts and latency differ on
#                               every run and the row differed again in 2 of 6
#                               unexcluded runs (the run took ~11 s instead of
#                               ~4 s: the network), not with the arm; it is an
#                               outbound-call audit, not part of the entry
#                               record.
# The ``trades`` row itself carries no other wall-clock column (its dates derive
# from the typed ``entry_date``); the autoincrement ids (all 1 in a fresh
# database) are compared, not excluded.
_CLOCK: dict[tuple[str, str], str] = {
    ("trade_events", "ts"): "route event_ts = datetime.now()",
    ("trades", "attempt_id"): "per-attempt uuid4, unique by design",
}
_EXCLUDED_TABLES: dict[str, str] = {
    "yfinance_calls": "live-network outbound-call audit, not the entry record",
}


def _world(conn):
    """Reviewer B's world, built identically in every database: the form's
    night (``off``: MGNI ``skip``, no fire in the window); the D run that
    lands while the form is open is planted separately by ``_land_run``."""
    add_run(conn, 218, D, pipeline_id=232)
    add_row(conn, 218, "skip")


def _land_run(conn) -> None:
    """A complete run for session D started ON D before the close (the
    limitation-4 shape: 06:30), ranking above the D-1 evening run, carrying
    MGNI as ``watch``: the arm becomes ``watch`` under the open form."""
    add_run(conn, 240, D, asof="2026-12-09", run_ts=f"{D}T06:30:00",
            finished=f"{D}T06:35:00", pipeline_id=250)
    add_row(conn, 240, "watch")


def _dump(cfg) -> dict[str, list[tuple]]:
    """Every table's rows (every column, in rowid order) from a fresh
    connection."""
    conn = connect(cfg.paths.db_path)
    conn.row_factory = sqlite3.Row
    try:
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        out: dict[str, list[tuple]] = {}
        for t in tables:
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info({t})")]
            rows = conn.execute(f"SELECT * FROM {t} ORDER BY rowid").fetchall()
            out[t] = [tuple((c, r[c]) for c in cols) for r in rows]
        return out
    finally:
        conn.close()


def _written(before: dict, after: dict) -> dict[str, list[tuple]]:
    """What the POST wrote: per table, the rows of ``after`` not in ``before``
    (the world and the schema's own seed rows, including their creation
    stamps, cancel out), with the ``_CLOCK`` columns blanked."""
    out: dict[str, list[tuple]] = {}
    for t, rows in after.items():
        if t in _EXCLUDED_TABLES:
            continue
        new = [r for r in rows if r not in before[t]]
        if new:
            out[t] = [tuple((c, None if (t, c) in _CLOCK else v)
                            for c, v in r) for r in new]
    return out


def _trades(cfg) -> list[dict]:
    conn = connect(cfg.paths.db_path)
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM trades ORDER BY id").fetchall()]
    finally:
        conn.close()


def _scenario(tmp_path, monkeypatch, name: str, *, claim: str | None):
    """Build the world in a fresh database, build the form for D while the
    arm is ``off``, land the ``watch`` run, then POST the form with its arm
    claim set to ``claim`` (``None``: no claim, no ``decision_entry_date``).
    Returns ``(response, cfg, what the POST wrote)``."""
    cfg, cfg_path = _second_cfg(tmp_path, name)
    build(cfg, monkeypatch, _world)
    freeze_today(monkeypatch, D)
    with TestClient(create_app(cfg, cfg_path)) as client:
        text = get_form(client).text
        assert hidden(text, "decision_entry_arm") == "off"
        assert hidden(text, "decision_entry_date") == D
        conn = connect(cfg.paths.db_path)
        try:
            _land_run(conn)
            conn.commit()
        finally:
            conn.close()
        before = _dump(cfg)
        data = payload(D)
        data.update(form_fields(text))
        data["entry_date"] = D
        if claim is None:
            data.pop("decision_entry_arm", None)
            data.pop("decision_entry_date", None)
        else:
            data["decision_entry_arm"] = claim
        resp = client.post("/trades/entry", data=data,
                           headers={"HX-Request": "true"})
    return resp, cfg, _written(before, _dump(cfg))


def test_b1_a_forged_claim_equal_to_the_service_read_records_what_no_claim_records(
        tmp_path, monkeypatch):
    """(b) vs (c): the claim altered to the arm the service reads (``watch``)
    and no claim at all write the SAME trade row and the SAME child rows, and
    that row is the service's own default night. (a) is
    ``test_d108_g_arm_claim.py::test_g1_an_off_form_open_across_a_same_
    session_watch_run_is_refused``."""
    resp_b, cfg_b, wrote_b = _scenario(tmp_path, monkeypatch, "b_forged", claim="watch")
    resp_c, cfg_c, wrote_c = _scenario(tmp_path, monkeypatch, "c_none", claim=None)

    assert resp_b.status_code in OK, resp_b.text
    assert resp_c.status_code in OK, resp_c.text

    rows_b, rows_c = _trades(cfg_b), _trades(cfg_c)
    assert len(rows_b) == len(rows_c) == 1
    expected = ("pipeline_watch_manual", 2, None, None)
    for rows in (rows_b, rows_c):
        got = rows[0]
        assert (got["trade_origin"], got["candidate_id"],
                got["hypothesis_label"],
                got["pattern_evaluation_id"]) == expected

    # Every table, every row the POST wrote: the trade and its children
    # (fills, events, anything else the entry writes) are byte-identical.
    assert {"trades", "fills", "trade_events"} <= set(wrote_b)
    assert wrote_b == wrote_c
