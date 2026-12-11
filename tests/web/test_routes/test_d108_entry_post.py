"""D108 A6 -- the entry POST re-derives against the SUBMITTED date (plan 5.5
W1-W14 with W4b, D1-D9, J1's POST half), through the production wiring.

Every test that models an operator submits the form the GET rendered: the
hidden fields and the selected chooser option are read off the GET response
and posted back, as a browser does. A hand-built POST is used only where the
test is about a value no rendered form carries (a stale or tampered anchor).

PRE-FIX (on `5bc1e693`): the POST re-derived the offer, the origin and the
candidate fallback from the latest complete run at submit time, and there was
no `decision_entry_date` field. Each test names its pre-fix value.
"""
from __future__ import annotations

import html
import json
import logging
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from swing.config import load
from swing.data.db import connect, ensure_schema
from swing.trades.entry import (
    _PE_ANCHOR_MESSAGE,
    EntryInputDomainError,
    _entry_date_to_iso,
)
from swing.web.app import create_app
from tests.trades._d108_worlds import (
    APLUS_H1,
    D,
    D_PLUS_1,
    MGNI,
    MGNI_FIRE_ID,
    MGNI_SKIP_ID,
    WATCH_NO_MATCH,
    add_row,
    add_run,
    build_w0,
)
from tests.web._d108_web import (
    AS_OF_LABEL,
    add_pe,
    build,
    freeze_today,
    get_form,
    hidden,
    options,
    payload,
    written,
)

OK = (200, 204)
DATE_CHANGED = ("The entry date changed from {x} to {y} after this form was "
                "built. The decision nights are recomputed for {y} below; "
                "review the night and submit again.")
NOT_OFFERED = ("Trade entry rejected: the night you chose is no longer "
               "offered")
D_PLUS_2 = "2026-12-14"          # the next NYSE session after Fri 12-11
OFF = ("manual_off_pipeline", None, None, None)
# Tier (e)'s text after the ONE LK5 amendment (W10): names the entry date's
# night, never "the latest pipeline run".
_TIER_E_TEXT = ("Trade entry rejected: pattern_evaluation_id anchor present "
                "but server-derived trade_origin is manual_off_pipeline. The "
                "candidate row may have rolled out of the entry date's night "
                "(the newest complete pipeline run for a session on or "
                "before the entry date); the form has been regenerated.")


def _client(cfg, cfg_path):
    return TestClient(create_app(cfg, cfg_path))


def _second_cfg(tmp_path: Path, name: str):
    """A second, independent web config (a parity test compares two
    worlds that differ by ONE run)."""
    from tests.cli.test_cli_eval import _minimal_config

    project = tmp_path / name / "project"
    project.mkdir(parents=True)
    home = tmp_path / name / "home"
    home.mkdir(parents=True)
    cfg_path = _minimal_config(project, home)
    cfg = load(cfg_path)
    ensure_schema(cfg.paths.db_path).close()
    return cfg, cfg_path


def form_fields(text: str) -> dict:
    """What a browser posts from the rendered form: every hidden input, and
    the SELECTED decision option (when the chooser is rendered)."""
    fields = {n: html.unescape(v) for n, v in re.findall(
        r'<input\s+type="hidden"\s+name="([^"]+)"\s+value="([^"]*)"', text)}
    selected = [o[0] for o in options(text) if o[1]]
    if selected:
        fields["decision_candidate_id"] = selected[0]
    return fields


def submit(client, text: str, entry_date: str, **over):
    """POST the rendered form, typed date ``entry_date``, plus overrides."""
    data = payload(entry_date)
    data.update(form_fields(text))
    data["entry_date"] = entry_date
    data.update({k: ("" if v is None else str(v)) for k, v in over.items()})
    return client.post("/trades/entry", data=data,
                       headers={"HX-Request": "true"})


def hand_post(client, entry_date: str, **over):
    data = payload(entry_date)
    data.update({k: ("" if v is None else str(v)) for k, v in over.items()})
    return client.post("/trades/entry", data=data,
                       headers={"HX-Request": "true"})


def _watch_keys(rows):
    (origin, cand, label, pe), = rows
    assert label is not None and label.startswith(
        "Near-A+ defensible: extension test")
    return origin, cand, pe


def _absence_world(conn):
    add_run(conn, 218, D, pipeline_id=232)
    add_row(conn, 218, "watch", cid=MGNI_FIRE_ID)
    add_run(conn, 219, D_PLUS_1, pipeline_id=233)
    add_row(conn, 219, "skip", ticker="OTHR")


def _mirror_world(conn):
    """The D106 mirror (P2 / J1): D skip, D+1 watch with a PE row."""
    add_run(conn, 218, D, pipeline_id=232)
    add_row(conn, 218, "skip", cid=MGNI_SKIP_ID)
    add_run(conn, 219, D_PLUS_1, pipeline_id=233)
    add_row(conn, 219, "watch")
    add_pe(conn, 233, pe_id=901, composite=0.8)


# --- W1 ------------------------------------------------------------------
def test_w1_typed_after_the_next_run_records_the_d_night(
        seeded_db, monkeypatch):
    # PRE-FIX: ('manual_off_pipeline', None, None, None) -- no chooser; the
    # origin read the latest run (D+1, skip). Trade 31's recorded keys.
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        resp = submit(client, text, D)
    assert resp.status_code in OK, resp.text
    assert _watch_keys(written(cfg)) == (
        "pipeline_watch_manual", MGNI_FIRE_ID, None)


# --- W2 ------------------------------------------------------------------
def test_w2_parity_typed_before_or_after_the_next_run(
        seeded_db, monkeypatch, tmp_path):
    """THE RULE: trade 31 typed at 16:00 and at 21:00 is the same trade.
    PRE-FIX: before -> the watch keys; after -> NULL keys."""
    cfg_after, path_after = seeded_db
    cfg_before, path_before = _second_cfg(tmp_path, "before")
    build(cfg_before, monkeypatch,
          lambda conn: build_w0(conn, with_d_plus_1=False))
    build(cfg_after, monkeypatch, build_w0)
    freeze_today(monkeypatch, D)
    for cfg, path in ((cfg_before, path_before), (cfg_after, path_after)):
        with _client(cfg, path) as client:
            text = get_form(client).text
            assert submit(client, text, D).status_code in OK
    assert written(cfg_before) == written(cfg_after)
    assert _watch_keys(written(cfg_after))[:2] == (
        "pipeline_watch_manual", MGNI_FIRE_ID)


# --- W3 ------------------------------------------------------------------
def test_w3_the_d106_mirror_records_off(seeded_db, monkeypatch):
    # PRE-FIX: ('pipeline_watch_manual', <the D+1 row>, <label>, 901).
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, _mirror_world)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        resp = submit(client, text, D)
    assert resp.status_code in OK, resp.text
    assert written(cfg) == [OFF]


# --- W4 / W4b --------------------------------------------------------------
def test_w4_the_resting_arm_with_none_records_nothing_attached(
        seeded_db, monkeypatch):
    # PRE-FIX: NULL keys (no chooser). An implementation defaulting to the
    # fire would attach it.
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        assert form_fields(text)["decision_candidate_id"] == "none"
        resp = submit(client, text, D_PLUS_1)
    assert resp.status_code in OK, resp.text
    assert written(cfg) == [OFF]


def test_w4b_none_with_a_posted_label_records_a_null_label(
        seeded_db, monkeypatch):
    """`L-CHARC-C2`: empty by construction at GET is not empty at POST. PRE-
    FIX: rung (d) 400 ("choice 'none' is not an integer"), nothing written.
    An implementation letting the posted label stand writes it."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        resp = submit(client, text, D_PLUS_1,
                      decision_candidate_id="none",
                      hypothesis_label=AS_OF_LABEL)
    assert resp.status_code in OK, resp.text
    assert written(cfg) == [OFF]


# --- W5 / W6 ---------------------------------------------------------------
@pytest.mark.parametrize("origin,expected_origin", [
    ("watchlist", "pipeline_watch_manual"),
    ("hyp-recs", "pipeline_watch_hyp_recs"),
])
def test_w5_the_resting_arm_fire_named_is_recorded(
        seeded_db, monkeypatch, origin, expected_origin):
    # PRE-FIX: 400 "no longer offered" (the offer for the latest run was
    # empty), nothing written.
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        text = get_form(client, origin=origin).text
        resp = submit(client, text, D_PLUS_1,
                      decision_candidate_id=MGNI_FIRE_ID)
    assert resp.status_code in OK, resp.text
    assert written(cfg) == [
        (expected_origin, MGNI_FIRE_ID, AS_OF_LABEL, None)]


def test_w6_absence_fire_named_is_recorded(seeded_db, monkeypatch):
    # PRE-FIX: 400, nothing written.
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, _absence_world)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        resp = submit(client, text, D_PLUS_1,
                      decision_candidate_id=MGNI_FIRE_ID)
    assert resp.status_code in OK, resp.text
    assert written(cfg) == [
        ("pipeline_watch_manual", MGNI_FIRE_ID, AS_OF_LABEL, None)]


# --- W7 (the bound at POST) ------------------------------------------------
def test_w7_a_stale_fire_outside_the_bound_is_refused_at_post(
        seeded_db, monkeypatch):
    """R8's world: the fire is the ticker's 2nd newest row but its run is the
    7th newest complete run at or before D. A tampered or stale form naming
    it is refused "no longer offered"; nothing is written."""
    from tests.trades.test_d108_resolver import _bound_world

    holder = {}
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch,
          lambda conn: holder.update(fire=_bound_world(conn, runs_between=5)))
    fire = holder["fire"]
    conn = connect(cfg.paths.db_path)
    try:
        fire_eval = conn.execute(
            "SELECT evaluation_run_id FROM candidates WHERE id = ?",
            (fire,)).fetchone()[0]
    finally:
        conn.close()
    anchor = json.dumps([{"candidate_id": fire, "evaluation_run_id": fire_eval,
                          "label": AS_OF_LABEL}])
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        resp = hand_post(client, D, decision_nights_anchor=anchor,
                         decision_candidate_id=fire, decision_entry_date=D)
    assert resp.status_code == 400, resp.text
    assert NOT_OFFERED in html.unescape(resp.text)
    assert written(cfg) == []


# --- W8 ------------------------------------------------------------------
@pytest.mark.parametrize("world", ["w7", "absence"])
def test_w8_parity_on_the_resting_arm_before_and_after_the_next_run(
        seeded_db, monkeypatch, tmp_path, world):
    """The fire named on an entry dated D+1, typed before vs after a D+2 run
    that carries MGNI as WATCH (a "latest" reader would move the night to
    D+2). Identical keys."""
    base = build_w0 if world == "w7" else _absence_world

    def with_d_plus_2(conn):
        base(conn)
        add_run(conn, 220, D_PLUS_2, pipeline_id=234)
        add_row(conn, 220, "watch")

    cfg_after, path_after = seeded_db
    cfg_before, path_before = _second_cfg(tmp_path, "before")
    build(cfg_before, monkeypatch, base)
    build(cfg_after, monkeypatch, with_d_plus_2)
    freeze_today(monkeypatch, D_PLUS_1)
    for cfg, path in ((cfg_before, path_before), (cfg_after, path_after)):
        with _client(cfg, path) as client:
            text = get_form(client).text
            resp = submit(client, text, D_PLUS_1,
                          decision_candidate_id=MGNI_FIRE_ID)
            assert resp.status_code in OK, resp.text
    assert written(cfg_before) == written(cfg_after) == [
        ("pipeline_watch_manual", MGNI_FIRE_ID, AS_OF_LABEL, None)]


# --- W9 ------------------------------------------------------------------
def test_w9_none_on_a_watch_arm_runs_the_ladder(seeded_db, monkeypatch):
    # PRE-FIX and POST-FIX: rung (d) 400 (unchanged, `L-ENC-IC2`).
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        resp = submit(client, text, D, decision_candidate_id="none")
    assert resp.status_code == 400, resp.text
    assert "choice &#39;none&#39; is not an integer" in resp.text or (
        "choice 'none' is not an integer" in html.unescape(resp.text))
    assert written(cfg) == []


# --- W10 -----------------------------------------------------------------
def test_w10_tier_e_reads_the_submitted_date(seeded_db, monkeypatch):
    """J1's world, entry D, a D+1 PE anchor posted, no envelope. PRE-FIX:
    recorded (the latest run had MGNI as watch). POST-FIX: tier (e)'s 400,
    and the recovery form, built for D, carries no PE.

    THE ONE LK5 AMENDMENT (CHARC 2026-12-11T10:01:26Z, wording only): the
    rung, its condition, its order and its status code are unchanged; its
    sentence now names the entry date's night instead of "the latest pipeline
    run" (a read the code no longer makes, #31 in a user-facing string). The
    route's text and `record_entry`'s `_PE_ANCHOR_MESSAGE` stay one text."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, _mirror_world)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        resp = hand_post(client, D, pattern_evaluation_id="901",
                         claimed_pattern_evaluation_anchor="true",
                         pipeline_run_id_at_form_render="233",
                         decision_entry_date=D)
    assert resp.status_code == 400, resp.text
    assert _TIER_E_TEXT in html.unescape(resp.text)
    assert "latest pipeline run" not in html.unescape(resp.text)
    assert _PE_ANCHOR_MESSAGE == _TIER_E_TEXT
    assert _TIER_E_TEXT.isascii()
    assert hidden(resp.text, "pattern_evaluation_id") is None
    assert hidden(resp.text, "decision_entry_date") == D
    assert written(cfg) == []


# --- W11 -----------------------------------------------------------------
def test_w11_a_malformed_date_is_refused_by_the_same_raiser(
        seeded_db, monkeypatch):
    # PRE-FIX and POST-FIX: the identical 400 text, nothing written (LK1/LK3).
    bad = "2026-12-10T16:00"
    with pytest.raises(EntryInputDomainError) as raised:
        _entry_date_to_iso(bad)
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        resp = hand_post(client, bad, decision_entry_date=bad)
    assert resp.status_code == 400, resp.text
    assert f"Trade entry rejected: {raised.value}" in html.unescape(resp.text)
    assert written(cfg) == []


# --- R1-3 (Reviewer A round 1, minor) ---------------------------------------
def test_r1_3_the_classification_gate_names_the_entry_dates_night(
        seeded_db, monkeypatch):
    """The route's cached-only classification gate is the CLI's twin (plan A7
    amended the CLI's text). PRE-FIX the route still said the ticker is
    "out-of-scope for the latest pipeline run" -- a read the form no longer
    makes (the classification is read off the entry date's night, J3).
    POST-FIX the same 400, the sentence naming the entry date's night, ASCII,
    nothing written."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        resp = hand_post(client, D, chart_pattern_operator="vcp",
                         chart_pattern_algo="",
                         chart_pattern_classification_pipeline_run_id="",
                         decision_entry_date=D)
    assert resp.status_code == 400, resp.text
    body = html.unescape(resp.text)
    expected = (f"Chart-pattern override requires a cached classification for "
                f"{MGNI}; ticker is out-of-scope for the pipeline run of the "
                f"entry date's night. (V1 cached-only; manual fallback "
                f"deferred to V2.)")
    assert expected in body
    assert expected.isascii()
    assert "latest" not in body.split("Chart-pattern override", 1)[1][:200]
    assert written(cfg) == []


# --- W12 -----------------------------------------------------------------
def test_w12_a_recovery_form_is_built_for_the_submitted_date(
        seeded_db, monkeypatch):
    # PRE-FIX: the recovery offer was computed for the latest run (none),
    # beside the submitted date D.
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        resp = hand_post(client, D, rationale="other", notes="",
                         decision_entry_date=D)
    assert resp.status_code == 400, resp.text
    assert "Notes are required when rationale = Other." in resp.text
    assert [(o[0], o[1]) for o in options(resp.text)] == [
        (str(MGNI_FIRE_ID), True)]
    assert hidden(resp.text, "decision_entry_date") == D


# --- W13 -----------------------------------------------------------------
def test_w13_r2_an_entry_dated_before_every_run_is_off(
        seeded_db, monkeypatch):
    # PRE-FIX: keyed by the latest run at typing time (D+1 skip): off.
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, "2026-12-05")
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        resp = submit(client, text, "2026-12-05")
    assert resp.status_code in OK, resp.text
    assert written(cfg) == [OFF]


def test_w13_r3_a_weekend_entry_takes_fridays_night(seeded_db, monkeypatch):
    # PRE-FIX: keyed by the latest run (Monday's, MGNI skip): off.
    holder = {}

    def world(conn):
        add_run(conn, 214, "2026-12-04", asof="2026-12-03", pipeline_id=228)
        holder["fri"] = add_row(conn, 214, "watch")
        add_run(conn, 215, "2026-12-07", asof="2026-12-04", pipeline_id=229)
        add_row(conn, 215, "skip")
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, world)
    freeze_today(monkeypatch, "2026-12-05")
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        resp = submit(client, text, "2026-12-05")
    assert resp.status_code in OK, resp.text
    assert _watch_keys(written(cfg)) == (
        "pipeline_watch_manual", holder["fri"], None)


def test_w13_r4_aplus_after_watch_on_the_entry_date(seeded_db, monkeypatch):
    # PRE-FIX: keyed by the latest run (D+1 watch): a watch origin and the
    # D+1 row.
    holder = {}

    def world(conn):
        add_run(conn, 217, "2026-12-09", pipeline_id=231)
        add_row(conn, 217, "watch")
        add_run(conn, 218, D, pipeline_id=232)
        holder["aplus"] = add_row(conn, 218, "aplus", criteria=APLUS_H1)
        add_run(conn, 219, D_PLUS_1, pipeline_id=233)
        add_row(conn, 219, "watch")
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, world)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        resp = submit(client, text, D)
    assert resp.status_code in OK, resp.text
    (origin, cand, label, pe), = written(cfg)
    assert (origin, cand, pe) == ("pipeline_aplus", holder["aplus"], None)
    assert label is not None


# --- W14 -----------------------------------------------------------------
def test_w14_no_fire_in_the_window_records_off(seeded_db, monkeypatch):
    # A fire test of "any watch row" would attach the D row.
    def world(conn):
        add_run(conn, 218, D, pipeline_id=232)
        add_row(conn, 218, "watch", criteria=WATCH_NO_MATCH)
        add_run(conn, 219, D_PLUS_1, pipeline_id=233)
        add_row(conn, 219, "skip")
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, world)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        assert options(text) == []
        resp = submit(client, text, D_PLUS_1)
    assert resp.status_code in OK, resp.text
    assert written(cfg) == [OFF]


# --- J1 (POST half) -------------------------------------------------------
def test_j1_post_the_d106_mirror_records_off_with_no_pe(
        seeded_db, monkeypatch):
    # PRE-FIX: ('pipeline_watch_manual', <the D+1 row>, <label>, 901).
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, _mirror_world)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        resp = submit(client, text, D)
    assert resp.status_code in OK, resp.text
    assert written(cfg) == [OFF]


# --- D1-D9: the date-changed verdict ----------------------------------------
def test_d1_a_changed_date_with_a_decision_anchor_is_one_400(
        seeded_db, monkeypatch):
    """The form built for D+1 (resting arm: "none" + the fire), the date
    edited to D. PRE-FIX: no such verdict (the field did not exist)."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        assert hidden(text, "decision_entry_date") == D_PLUS_1
        resp = submit(client, text, D, thesis="my thesis, kept")
    assert resp.status_code == 400, resp.text
    assert DATE_CHANGED.format(x=D_PLUS_1, y=D) in html.unescape(resp.text)
    assert [(o[0], o[1]) for o in options(resp.text)] == [
        (str(MGNI_FIRE_ID), True)]           # the watch arm for D, default
    assert hidden(resp.text, "decision_entry_date") == D
    assert "my thesis, kept" in resp.text    # drafts kept
    assert written(cfg) == []


def test_d2_a_changed_date_with_an_offer_only_for_the_new_date(
        seeded_db, monkeypatch):
    # PRE-FIX: recorded NULL keys (the late-typing defect).
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, "2026-12-05")      # before every run
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        assert options(text) == []
        resp = submit(client, text, D)
    assert resp.status_code == 400, resp.text
    assert DATE_CHANGED.format(x="2026-12-05", y=D) in html.unescape(
        resp.text)
    assert [o[0] for o in options(resp.text)] == [str(MGNI_FIRE_ID)]
    assert written(cfg) == []


def test_d3_a_changed_date_with_only_a_sector_anchor(seeded_db, monkeypatch):
    # PRE-FIX: recorded (no offer on either side, no verdict existed).
    def world(conn):
        add_run(conn, 218, D, pipeline_id=232)
        add_row(conn, 218, "skip", sector="S-on-D")
        add_run(conn, 219, D_PLUS_1, pipeline_id=233)
        add_row(conn, 219, "skip", sector="S-on-D1")
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, world)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        assert options(text) == [] and hidden(text, "sector") == "S-on-D1"
        resp = submit(client, text, D)
    assert resp.status_code == 400, resp.text
    assert DATE_CHANGED.format(x=D_PLUS_1, y=D) in html.unescape(resp.text)
    assert written(cfg) == []


def test_d4_a_changed_date_with_nothing_on_either_side_records(
        seeded_db, monkeypatch):
    def world(conn):
        add_run(conn, 218, D, pipeline_id=232)
        add_row(conn, 218, "watch", ticker="OTHR")
        add_run(conn, 219, D_PLUS_1, pipeline_id=233)
        add_row(conn, 219, "watch", ticker="OTHR")
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, world)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        resp = submit(client, text, D)
    assert resp.status_code in OK, resp.text
    assert written(cfg) == [OFF]


def test_d5_equal_dates_record_with_no_verdict(seeded_db, monkeypatch):
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        assert hidden(text, "decision_entry_date") == D
        resp = submit(client, text, D)
    assert resp.status_code in OK, resp.text
    assert _watch_keys(written(cfg))[:2] == (
        "pipeline_watch_manual", MGNI_FIRE_ID)


def test_d6_a_latched_entry_with_a_changed_date_is_logged_not_refused(
        seeded_db, monkeypatch, caplog):
    """LK7: the date-changed verdict reaches a latched entry (a posted
    sector anchor; the latched form carries no chooser) and is LOGGED, never
    refused; the latch's keys are written. PRE-FIX: recorded, no log line."""
    from tests.web.test_routes.test_22a_task10_entry_route_ext2 import (
        TICKER,
        _build_route_world,
        _envelope,
        _post_data,
    )

    cfg, cfg_path = seeded_db
    candidate_id, pipeline_run_id = _build_route_world(cfg, with_link=True)
    data = _post_data(pipeline_run_id=pipeline_run_id, envelope=_envelope())
    data["sector"] = "Technology"
    data["decision_entry_date"] = "2026-07-24"
    assert data["entry_date"] != data["decision_entry_date"]
    with caplog.at_level(logging.WARNING), _client(cfg, cfg_path) as client:
        resp = client.post("/trades/entry", data=data,
                           headers={"HX-Request": "true"})
    assert resp.status_code == 200, resp.text
    conn = connect(cfg.paths.db_path)
    try:
        rows = conn.execute(
            "SELECT ticker, trade_origin, candidate_id, hypothesis_label "
            "FROM trades").fetchall()
    finally:
        conn.close()
    assert rows == [(TICKER, "pipeline_aplus", candidate_id,
                     "A+ baseline (aplus)")]
    refused = [r for r in caplog.records
               if "the submitted decision night was refused" in r.getMessage()]
    assert len(refused) == 1
    assert "The entry date changed from 2026-07-24" in refused[0].getMessage()


def test_d7_decision_entry_date_round_trips_the_soft_warn_confirm(
        seeded_db, monkeypatch):
    from tests.web.test_routes.test_decision_night_entry import (
        _seed_open_trades,
    )
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    _seed_open_trades(cfg, cfg.position_limits.soft_warn_open)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        first = submit(client, text, D)
        assert first.status_code == 200, first.text
        assert "Soft cap reached" in first.text
        assert hidden(first.text, "decision_entry_date") == D
        confirm = dict(re.findall(
            r'<input\s+type="hidden"\s+name="([^"]+)"\s+value="([^"]*)"',
            first.text))
        data = {k: html.unescape(v) for k, v in confirm.items()}
        data["emotional_state_pre_trade"] = "calm"
        second = client.post("/trades/entry", data=data,
                             headers={"HX-Request": "true"})
    assert second.status_code in OK, second.text
    assert _watch_keys(written(cfg))[:2] == (
        "pipeline_watch_manual", MGNI_FIRE_ID)


@pytest.mark.parametrize("recovery", ["missing_field", "duplicate",
                                      "rerender_with_error"])
def test_d8_decision_entry_date_round_trips_every_recovery_form(
        seeded_db, monkeypatch, recovery):
    cfg, cfg_path = seeded_db

    def world(conn):
        build_w0(conn)
        if recovery == "duplicate":
            from swing.data.models import Trade
            from swing.data.repos.trades import insert_trade_with_event
            insert_trade_with_event(conn, Trade(
                id=None, ticker=MGNI, entry_date="2026-12-01",
                entry_price=30.0, initial_shares=1, initial_stop=24.0,
                current_stop=24.0, state="entered",
                watchlist_entry_target=None, watchlist_initial_stop=None,
                notes=None), event_ts="2026-12-01T09:30:00")
    build(cfg, monkeypatch, world)
    freeze_today(monkeypatch, D_PLUS_1)
    over = {"decision_entry_date": D}
    if recovery == "missing_field":
        over["thesis"] = ""
    elif recovery == "rerender_with_error":
        over.update(rationale="other", notes="")
    with _client(cfg, cfg_path) as client:
        resp = hand_post(client, D, **over)
    assert resp.status_code == 400, resp.text
    assert hidden(resp.text, "decision_entry_date") == D
    assert [o[0] for o in options(resp.text)] == [str(MGNI_FIRE_ID)]


def test_d9_the_stated_cost_one_400_then_the_d_keys(seeded_db, monkeypatch):
    """A past date typed over today's default, no auto-fill: ONE 400, drafts
    kept, D's night offered; the resubmit records D's keys. PRE-FIX: recorded
    NULL keys at once (the late-typing defect)."""
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
        first = submit(client, text, D, why_now="my why-now, kept")
        assert first.status_code == 400, first.text
        assert "my why-now, kept" in first.text
        assert written(cfg) == []
        second = submit(client, first.text, D, why_now="my why-now, kept")
    assert second.status_code in OK, second.text
    assert _watch_keys(written(cfg))[:2] == (
        "pipeline_watch_manual", MGNI_FIRE_ID)
