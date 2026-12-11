"""D108 Reviewer A round 1 (R1-1, R1-2) -- an ARM CHANGE between the caller's
read and the service's read is REFUSED on the ordinary path.

RD ruled Branch R (20261211T104226Z) and CHARC ruled the encoding
(20261211T104209Z): ``EntryRequest.entry_night_arm`` carries the arm of the
night the route read (``None`` = no claim); ``record_entry``, after the
derivation that is authoritative for the write, raises
``DecisionNightRefusedError(None)`` when a claimed arm differs from the arm it
read. Latched and refused-anchor entries are logged, never refused (LK7).

THE RACE PLANT. A same-session COMPLETE run is committed on a second
connection at the moment ``record_entry`` asks for its night
(``swing.trades.entry.resolve_trade_origin``), i.e. AFTER the route's own read
and validation: the window limitation 4 measures (0 live instances since
2026-07-01). The route's reads (the view model, the ladder, tier (e)) go
through ``swing.trades.origin`` directly and never see the plant.

Every case states its PRE-FIX row (the row the service wrote before the arm
check existed) and its POST-FIX outcome (a 400 and nothing written).
"""
from __future__ import annotations

import html
import logging

from fastapi.testclient import TestClient

from swing.data.db import connect
from swing.web.app import create_app
from tests.trades._d108_worlds import (
    D,
    D_PLUS_1,
    MGNI_FIRE_ID,
    WATCH_NO_MATCH,
    add_row,
    add_run,
    build_w0,
)
from tests.web._d108_web import (
    build,
    freeze_today,
    get_form,
    options,
    written,
)
from tests.web.test_routes.test_d108_entry_post import (
    NOT_OFFERED,
    OFF,
    OK,
    form_fields,
    submit,
)


def _client(cfg, cfg_path):
    return TestClient(create_app(cfg, cfg_path))


def _plant_on_first_read(monkeypatch, cfg, plant) -> list[int]:
    """Commit ``plant(conn)`` on a SECOND connection the first time
    ``record_entry`` reads its night; returns the planted candidate ids."""
    import swing.trades.entry as entry_mod

    real = entry_mod.resolve_trade_origin
    planted: list[int] = []

    def _racing(conn, ticker, entry_path, **kw):
        if not planted:
            other = connect(cfg.paths.db_path)
            try:
                planted.append(plant(other))
                other.commit()
            finally:
                other.close()
        return real(conn, ticker, entry_path, **kw)

    monkeypatch.setattr(entry_mod, "resolve_trade_origin", _racing)
    return planted


def _same_session_run(session: str, bucket: str, *, criteria=None):
    """A complete run for ``session`` that ranks ABOVE the session's existing
    run (same action session, later ``run_ts``), carrying MGNI as
    ``bucket``. Returns the planted MGNI candidate id."""
    asof = {D: "2026-12-09", D_PLUS_1: "2026-12-10"}[session]

    def plant(conn):
        add_run(conn, 240, session, asof=asof, run_ts=f"{asof}T19:00:00",
                finished=f"{asof}T19:05:00", pipeline_id=250)
        return add_row(conn, 240, bucket, criteria=criteria)
    return plant


def _spy_arm(monkeypatch) -> list:
    """Record the ``entry_night_arm`` each request carries into
    ``record_entry`` (the route's name for it)."""
    import swing.web.routes.trades as routes

    seen: list = []
    real = routes.record_entry

    def _spy(conn, req, **kw):
        seen.append(req.entry_night_arm)
        return real(conn, req, **kw)

    monkeypatch.setattr(routes, "record_entry", _spy)
    return seen


def _refused(resp, cfg) -> None:
    # The written rows FIRST, so a pre-fix run's failure names the row the
    # service wrote (the PRE-FIX value each docstring states).
    assert (resp.status_code, written(cfg)) == (400, [])
    assert NOT_OFFERED in html.unescape(resp.text)


# --- R1-1: resting arm, "none" untouched, a watch run lands ------------------
def test_r1_1_none_on_the_resting_arm_then_a_watch_run_is_refused(
        seeded_db, monkeypatch):
    """W0, typed on D+1 for D+1: the form is on ``resting_fire`` (D+1 skip,
    the D fire offered), "none" selected and posted untouched. A same-session
    D+1 run lands carrying MGNI as ``watch``. PRE-FIX (measured at
    ``d67d6697``): written ``('pipeline_watch_manual', 22295, None, None)``,
    22295 being the planted D+1 row -- the fallback attached the new default
    night under the label the route forced to None, a row no submission
    produces (Reviewer A's probe row, reproduced). POST-FIX: 400, nothing
    written."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D_PLUS_1)
    planted = _plant_on_first_read(
        monkeypatch, cfg, _same_session_run(D_PLUS_1, "watch"))
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        assert form_fields(text)["decision_candidate_id"] == "none"
        resp = submit(client, text, D_PLUS_1)
    assert planted, "the race plant never ran"
    _refused(resp, cfg)


# --- R1-2: watch arm, an older fire named, an excluded run lands -------------
def _watch_then_no_match(conn):
    """D: the H2 fire (21926). D+1: a WATCH row with zero narrow matches, so
    the D+1 last word is on the watch arm and the D fire is an OLDER offered
    watch night."""
    add_run(conn, 218, D, pipeline_id=232)
    add_row(conn, 218, "watch", cid=MGNI_FIRE_ID)
    add_run(conn, 219, D_PLUS_1, finished="2026-12-10T17:36:01",
            pipeline_id=233)
    add_row(conn, 219, "watch", criteria=WATCH_NO_MATCH)


def test_r1_2_a_named_watch_night_then_an_excluded_run_is_refused(
        seeded_db, monkeypatch):
    """Typed on D+1 for D+1: the form is on ``watch`` (offered: the D+1 row
    and the older D fire); the operator names the D fire. A same-session D+1
    run lands carrying MGNI as ``excluded``, so the service's night is
    ``resting_fire`` whose fire IS the named candidate: membership and the
    bucket pairing both pass. PRE-FIX (measured at ``d67d6697``): written
    ``('pipeline_watch_manual', 21926, 'Near-A+ defensible: extension test
    (watch); failed: proximity_20ma', None)`` -- the label the route
    validated on the WATCH arm (the current-registry suggestion) copied onto a
    resting-arm entry. In THIS world the registry did not move, so that label
    equals the as-of label; the refused premise is the arm, which is what the
    ruling keys on. POST-FIX: 400, nothing written."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, _watch_then_no_match)
    freeze_today(monkeypatch, D_PLUS_1)
    planted = _plant_on_first_read(
        monkeypatch, cfg, _same_session_run(D_PLUS_1, "excluded"))
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        assert str(MGNI_FIRE_ID) in [o[0] for o in options(text)]
        resp = submit(client, text, D_PLUS_1,
                      decision_candidate_id=MGNI_FIRE_ID)
    assert planted, "the race plant never ran"
    _refused(resp, cfg)


# --- the mirror: resting arm, the fire named, a watch run lands --------------
def test_r1_mirror_the_named_fire_then_a_watch_run_is_refused(
        seeded_db, monkeypatch):
    """W0 on D+1, the resting arm's fire (21926) named. A same-session D+1 run
    lands carrying MGNI as ``watch``: the service's night is ``watch``, the
    named 21926 is still an offered watch night, and the bucket pairs.
    PRE-FIX (measured at ``d67d6697``): written ``('pipeline_watch_manual',
    21926, 'Near-A+ defensible: extension test (watch); failed:
    proximity_20ma', None)`` -- the resting arm's as-of label on a watch-arm
    entry. POST-FIX: 400, nothing written."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D_PLUS_1)
    planted = _plant_on_first_read(
        monkeypatch, cfg, _same_session_run(D_PLUS_1, "watch"))
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        resp = submit(client, text, D_PLUS_1,
                      decision_candidate_id=MGNI_FIRE_ID)
    assert planted, "the race plant never ran"
    _refused(resp, cfg)


# --- off to watch: CHARC's third door ------------------------------------------
def _skip_only(conn):
    """D: MGNI ``skip`` and no fire anywhere in the window -> the ``off``
    arm: no chooser, no anchor, an empty label."""
    add_run(conn, 218, D, pipeline_id=232)
    add_row(conn, 218, "skip")


def test_r1_off_to_watch_is_refused(seeded_db, monkeypatch):
    """CHARC's third door, CONFIRMED by this test: typed on D for D, the form
    is ``off`` (D skip, no fire), so it posts no anchor and no label and the
    route sends no verdict. A same-session D run lands carrying MGNI as
    ``watch``. PRE-FIX (measured at ``d67d6697``): written
    ``('pipeline_watch_manual', 2, None, None)``, 2 being the planted D row --
    the fallback attached the new default night with a NULL label. POST-FIX:
    400, nothing written."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, _skip_only)
    freeze_today(monkeypatch, D)
    planted = _plant_on_first_read(
        monkeypatch, cfg, _same_session_run(D, "watch"))
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        assert options(text) == []
        assert not form_fields(text).get("decision_nights_anchor")
        resp = submit(client, text, D)
    assert planted, "the race plant never ran"
    _refused(resp, cfg)


# --- RD's (d): the SAME arm at both reads is not refused -------------------------
def test_rd_d_same_arm_resting_none_untouched_records_unset(
        seeded_db, monkeypatch):
    """RD's condition (d): the arm check must not turn into a refusal of every
    resting-arm default. W0 on D+1, "none" untouched, NO race: the route
    claims ``resting_fire``, the service reads ``resting_fire``, and the entry
    records honest-unset keys (C-2: label NULL). PRE-FIX: the same row (W4);
    the claim itself is new and asserted here so the test is not vacuous."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D_PLUS_1)
    seen = _spy_arm(monkeypatch)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        resp = submit(client, text, D_PLUS_1)
    assert resp.status_code in OK, resp.text
    assert seen == ["resting_fire"]
    assert written(cfg) == [OFF]


def test_the_route_claims_the_arm_it_read_on_every_arm(
        seeded_db, monkeypatch, caplog):
    """CHARC item 2: the route sets the arm on EVERY arm, ``off`` included,
    from its own read. W0 typed on D (watch) records the D night; the skip-only
    world typed on D (off) records off. No race, no refusal."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D)
    seen = _spy_arm(monkeypatch)
    with caplog.at_level(logging.WARNING), _client(cfg, cfg_path) as client:
        text = get_form(client).text
        assert submit(client, text, D).status_code in OK
    assert seen == ["watch"]
    (origin, cand, _label, _pe), = written(cfg)
    assert (origin, cand) == ("pipeline_watch_manual", MGNI_FIRE_ID)
    assert not [r for r in caplog.records if "arm" in r.getMessage()
                and "D108" in r.getMessage()]


def test_the_route_claims_off_on_the_off_arm(seeded_db, monkeypatch):
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, _skip_only)
    freeze_today(monkeypatch, D)
    seen = _spy_arm(monkeypatch)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        assert submit(client, text, D).status_code in OK
    assert seen == ["off"]
    assert written(cfg) == [OFF]
