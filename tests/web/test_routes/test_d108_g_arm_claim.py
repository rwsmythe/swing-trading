"""D108 Branch G -- the form POSTS the arm its night was built on.

CHARC ruled Branch G (20261211T111920Z), with two conditions, and added one
test for a future-dated form (20261211T112652Z). RD ruled (Branch R,
20261211T104226Z) that what an arm change refuses is the PREMISE THE FORM WAS
BUILT ON; the route's POST-time read is not that premise, the GET-time read
is, and only a posted claim carries it. So every form (every recovery form
included) emits ``decision_entry_arm`` beside ``decision_entry_date``: the arm
of the read the form was built on. A claim, never authority; the service's arm
stays authoritative and a mismatch only REFUSES.

CONDITION 1: the route honours ``decision_entry_arm`` ONLY when
``decision_entry_date`` is present and equals the submitted ``entry_date``;
otherwise it passes the arm of its own POST-time read, as before G. The
date-changed verdict is computed first and is unchanged.
CONDITION 2: a posted value outside ``ENTRY_NIGHT_ARMS`` is a 400 at the route
with nothing written, never handed to ``EntryRequest``.

THE WINDOW these tests plant in is the one between the GET and the POST: a
complete run lands while the form is open (the run is committed between the
two requests, not inside ``record_entry`` as the round-1 race plants do).
Every case states its PRE-FIX value, MEASURED at ``3f8b6c06`` (no
``decision_entry_arm`` existed: the route claimed the arm of its POST-time
read, which agreed with the service whenever the run landed before the POST).
"""
from __future__ import annotations

import html
import re

import pytest
from fastapi.testclient import TestClient

from swing.data.db import connect
from swing.web.app import create_app
from tests.trades._d108_worlds import (
    D,
    D_PLUS_1,
    MGNI_FIRE_ID,
    add_row,
    add_run,
    build_w0,
)
from tests.web._d108_web import (
    build,
    freeze_today,
    get_form,
    hidden,
    written,
)
from tests.web.test_routes.test_d108_entry_post import (
    NOT_OFFERED,
    OFF,
    OK,
    submit,
)

ARM_INVALID = ("Trade entry rejected: the form's decision-night arm claim is "
               "not one of aplus, off, resting_fire, watch.")


def _client(cfg, cfg_path):
    return TestClient(create_app(cfg, cfg_path))


def _commit(cfg, fn) -> int:
    """Commit ``fn(conn)`` on its own connection (a run landing while the
    form is open); returns what ``fn`` returns."""
    conn = connect(cfg.paths.db_path)
    try:
        out = fn(conn)
        conn.commit()
        return out
    finally:
        conn.close()


def _skip_only(conn):
    """D: MGNI ``skip`` and no fire in the window -> the ``off`` arm (no
    chooser, no anchor, an empty label)."""
    add_run(conn, 218, D, pipeline_id=232)
    add_row(conn, 218, "skip")


def _same_session_rerun(bucket: str):
    """A complete run for session D started ON D before the close (the
    limitation-4 shape: 06:30 HST), ranking above the D-1 evening run;
    carries MGNI as ``bucket``. Returns the MGNI candidate id."""
    def plant(conn):
        add_run(conn, 240, D, asof="2026-12-09", run_ts=f"{D}T06:30:00",
                finished=f"{D}T06:35:00", pipeline_id=250)
        return add_row(conn, 240, bucket)
    return plant


def _spy_record_entry(monkeypatch) -> list:
    import swing.web.routes.trades as routes

    seen: list = []
    real = routes.record_entry

    def _spy(conn, req, **kw):
        seen.append(req.entry_night_arm)
        return real(conn, req, **kw)

    monkeypatch.setattr(routes, "record_entry", _spy)
    return seen


# --- G1: the GET-to-POST off-arm window -------------------------------------
def test_g1_an_off_form_open_across_a_same_session_watch_run_is_refused(
        seeded_db, monkeypatch):
    """Typed on D for D: the form is built on ``off``. A same-session D run
    lands while it is open, carrying MGNI as ``watch``. PRE-FIX (measured at
    ``3f8b6c06``): 200, written ``('pipeline_watch_manual', 2, None, None)``,
    2 being the planted D row -- the route's POST-time read and the service both
    saw ``watch``, nothing refused, and the fallback attached the new default
    night with a NULL label (the off-to-watch row RD's ruling forbids).
    POST-FIX: 400, nothing written; the recovery form is built for D on the
    ``watch`` arm and carries it."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, _skip_only)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        _commit(cfg, _same_session_rerun("watch"))
        resp = submit(client, text, D)
    assert (resp.status_code, written(cfg)) == (400, [])
    assert NOT_OFFERED in html.unescape(resp.text)
    assert hidden(text, "decision_entry_arm") == "off"
    assert hidden(resp.text, "decision_entry_arm") == "watch"
    assert hidden(resp.text, "decision_entry_date") == D


def test_g2_the_same_window_with_the_arm_unchanged_records_as_today(
        seeded_db, monkeypatch):
    """The same form; the landing run carries MGNI as ``skip``, so the arm is
    still ``off``. Records the off keys, the posted claim ``off`` passed.
    PRE-FIX (measured at ``3f8b6c06``): the same row and the same claim (the
    route's POST-time read was ``off`` too) -- green on both sides BY DESIGN:
    G must not refuse a form whose arm did not move."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, _skip_only)
    freeze_today(monkeypatch, D)
    seen = _spy_record_entry(monkeypatch)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        _commit(cfg, _same_session_rerun("skip"))
        resp = submit(client, text, D)
    assert resp.status_code in OK, resp.text
    assert written(cfg) == [OFF]
    assert seen == ["off"]


# --- G3: a tampered claim cannot write a row the service would not derive ----
@pytest.mark.parametrize(("world", "claim", "pre_fix"), [
    ("w0", "off", "('pipeline_watch_manual', 21926, AS_OF_LABEL, None)"),
    ("w0", "resting_fire",
     "('pipeline_watch_manual', 21926, AS_OF_LABEL, None)"),
    ("skip_only", "watch", "('manual_off_pipeline', None, None, None)"),
    ("skip_only", "aplus", "('manual_off_pipeline', None, None, None)"),
])
def test_g3_a_tampered_arm_claim_only_refuses(
        seeded_db, monkeypatch, world, claim, pre_fix):
    """A VALID arm that is not the arm the service reads (the form altered by
    hand). The service's arm is authoritative: the mismatch REFUSES and
    nothing is written; no claim can make the service write a row it would
    not derive. PRE-FIX (measured at ``3f8b6c06``): the claim was not a
    field, so the entry recorded the service's own row (``pre_fix``).
    POST-FIX: 400, nothing written."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0 if world == "w0" else _skip_only)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        resp = submit(client, text, D, decision_entry_arm=claim)
    assert (resp.status_code, written(cfg)) == (400, []), pre_fix
    assert NOT_OFFERED in html.unescape(resp.text)


# --- CONDITION 1: the claim is bound to its date ----------------------------
def _d4_world(conn):
    """D4's world: MGNI in neither run, so ``off`` for D and for D+1 and
    nothing date-dependent on either side."""
    add_run(conn, 218, D, pipeline_id=232)
    add_row(conn, 218, "watch", ticker="OTHR")
    add_run(conn, 219, D_PLUS_1, pipeline_id=233)
    add_row(conn, 219, "watch", ticker="OTHR")


@pytest.mark.parametrize("built_for", [D_PLUS_1, ""],
                         ids=["date_edited", "date_absent"])
def test_g4_c1_a_claim_not_bound_to_the_submitted_date_is_not_used(
        seeded_db, monkeypatch, built_for):
    """CONDITION 1, D4's world. The claim is ``watch`` (what a form for X on
    the watch arm carries); a rendered watch-arm form always posts an offer,
    which the date-changed verdict refuses first (D1), so the claim pair is
    the only part of such a form that survives into D4's world, and it is set
    by hand. ``date_edited``: built for D+1 (X), the date edited to D (Y).
    ``date_absent``: no ``decision_entry_date`` (an older tab). Either way
    the route passes its own POST-time read (``off``) and the entry records
    as D4 does. PRE-FIX (measured at ``3f8b6c06``): the same row -- green on
    both sides BY DESIGN; it discriminates a G that honours the claim
    whatever the date (that mutant refuses: ``watch`` != ``off``)."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, _d4_world)
    freeze_today(monkeypatch, D_PLUS_1)
    seen = _spy_record_entry(monkeypatch)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        resp = submit(client, text, D, decision_entry_date=built_for,
                      decision_entry_arm="watch")
    assert resp.status_code in OK, resp.text
    assert written(cfg) == [OFF]
    assert seen == ["off"]


# --- CONDITION 2: the claim is validated before use --------------------------
@pytest.mark.parametrize("claim", ["bogus", "WATCH"])
def test_g5_c2_an_arm_outside_the_set_is_a_400_at_the_route(
        seeded_db, monkeypatch, claim):
    """A posted ``decision_entry_arm`` outside ``ENTRY_NIGHT_ARMS``: a 400 AT
    THE ROUTE, nothing written, ``record_entry`` never called (the value
    never reaches ``EntryRequest``, whose ``__post_init__`` would raise from
    inside the service); the recovery form carries the fresh read's arm, so
    the bad anchor does not come back. PRE-FIX (measured at ``3f8b6c06``):
    200, written ``('manual_off_pipeline', None, None, None)`` (the field was
    ignored)."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, _skip_only)
    freeze_today(monkeypatch, D)
    seen = _spy_record_entry(monkeypatch)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        resp = submit(client, text, D, decision_entry_arm=claim)
    assert (resp.status_code, written(cfg)) == (400, [])
    assert seen == []
    assert ARM_INVALID in html.unescape(resp.text)
    assert ARM_INVALID.isascii()
    assert hidden(resp.text, "decision_entry_arm") == "off"


# --- CHARC 20261211T112652Z item 3: a FUTURE-dated form across the nightly ----
def test_g6_a_future_dated_off_form_open_across_the_nightly_is_refused(
        seeded_db, monkeypatch):
    """On HST day T = D the operator types next(T) = D+1. The submit is
    refused (rationale ``other`` with no notes), and the recovery form is
    built for the SUBMITTED date D+1 -- as the code reaches a future-dated
    form: nothing on the entry path refuses a future date. Its night is the
    run for session D (MGNI ``skip``): ``off``. While it is open, T's 17:30
    nightly lands carrying session D+1 with MGNI as ``watch``. PRE-FIX
    (measured at ``3f8b6c06``): 200, written ``('pipeline_watch_manual', 2,
    None, None)``, 2 being the nightly's MGNI row, entry date ``2026-12-11``
    (the nightly: started ``2026-12-10T17:30:04``, session ``2026-12-11``).
    POST-FIX:
    400, nothing written; the recovery form is built for D+1 on the
    ``watch`` arm and carries it."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, _skip_only)
    freeze_today(monkeypatch, D)

    def nightly(conn):
        # The 17:30 HST nightly on T (the default nightly stamps: data as of
        # D, run_ts 2026-12-10T17:30:04) carries session D+1.
        add_run(conn, 219, D_PLUS_1, pipeline_id=233)
        return add_row(conn, 219, "watch")

    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        refused = submit(client, text, D_PLUS_1, rationale="other", notes="")
        assert refused.status_code == 400, refused.text
        assert written(cfg) == []
        assert hidden(refused.text, "decision_entry_date") == D_PLUS_1
        _commit(cfg, nightly)
        resp = submit(client, refused.text, D_PLUS_1)
    assert (resp.status_code, written(cfg)) == (400, [])
    assert NOT_OFFERED in html.unescape(resp.text)
    assert hidden(refused.text, "decision_entry_arm") == "off"
    assert hidden(resp.text, "decision_entry_arm") == "watch"
    assert hidden(resp.text, "decision_entry_date") == D_PLUS_1


# --- the lifecycle: emitted on every form, round-trips the soft-warn ---------
@pytest.mark.parametrize(("today", "arm"), [
    (D, "watch"), (D_PLUS_1, "resting_fire"), ("2026-12-05", "off")])
def test_g7_every_get_form_carries_the_arm_it_was_built_on(
        seeded_db, monkeypatch, today, arm):
    """W0: D is the watch arm, D+1 the resting arm, a date before every run
    the off arm. PRE-FIX (measured at ``3f8b6c06``): no such field (None)."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, today)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
    assert hidden(text, "decision_entry_arm") == arm
    assert hidden(text, "decision_entry_date") == today


@pytest.mark.parametrize("recovery", ["missing_field", "rerender_with_error"])
def test_g8_every_recovery_form_carries_the_arm_of_its_own_read(
        seeded_db, monkeypatch, recovery):
    """Built for D+1 (resting arm), submitted for D: each recovery form is
    built for the SUBMITTED date and carries D's arm (``watch``), never the
    posted claim. PRE-FIX (measured at ``3f8b6c06``): no such field."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D_PLUS_1)
    over = ({"thesis": ""} if recovery == "missing_field"
            else {"rationale": "other", "notes": ""})
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        assert hidden(text, "decision_entry_arm") == "resting_fire"
        resp = submit(client, text, D, **over)
    assert resp.status_code == 400, resp.text
    assert hidden(resp.text, "decision_entry_arm") == "watch"
    assert hidden(resp.text, "decision_entry_date") == D


def test_g9_the_arm_claim_round_trips_the_soft_warn_confirm(
        seeded_db, monkeypatch):
    """The force=true resubmit carries the claim VERBATIM (the hidden-anchor
    round-trip gotcha), and records the D keys. PRE-FIX (measured at
    ``3f8b6c06``): the confirm form carried no ``decision_entry_arm``."""
    from tests.web.test_routes.test_decision_night_entry import (
        _seed_open_trades,
    )
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    _seed_open_trades(cfg, cfg.position_limits.soft_warn_open)
    freeze_today(monkeypatch, D)
    seen = _spy_record_entry(monkeypatch)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        first = submit(client, text, D)
        assert first.status_code == 200, first.text
        assert "Soft cap reached" in first.text
        confirm = {k: html.unescape(v) for k, v in re.findall(
            r'<input\s+type="hidden"\s+name="([^"]+)"\s+value="([^"]*)"',
            first.text)}
        assert confirm.get("decision_entry_arm") == "watch"
        confirm["emotional_state_pre_trade"] = "calm"
        second = client.post("/trades/entry", data=confirm,
                             headers={"HX-Request": "true"})
    assert second.status_code in OK, second.text
    assert seen == ["watch", "watch"]
    (origin, cand, _label, _pe), = written(cfg)
    assert (origin, cand) == ("pipeline_watch_manual", MGNI_FIRE_ID)
