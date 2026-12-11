"""D108 A5 -- the entry form reads the ENTRY DATE's night (plan 5.5 V1-V8,
J1 GET half, J2-J5), through the production GET route.

The form's date-dependent anchors -- the decision chooser and its label, the
chart-pattern classification, the sector / industry / pivot / stop row and
the pattern-evaluation anchor -- are read off ONE night: the entry date's
(the auto-fill's date when populated, else today), never "the latest run".

PRE-FIX (on `5bc1e693`): every one of them read the latest complete run at
the moment the form was opened, so a form for an entry dated D opened after
the D+1 run showed D+1's night (or none, when D+1 had the ticker as skip).
Each test names its pre-fix value.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from fastapi.testclient import TestClient

from swing.web.app import create_app
from tests.trades._d108_worlds import (
    D,
    D_PLUS_1,
    MGNI_FIRE_ID,
    MGNI_SKIP_ID,
    WATCH_NO_MATCH,
    add_row,
    add_run,
    build_w0,
)
from tests.web._d108_web import (
    AS_OF_LABEL,
    add_classification,
    add_pe,
    build,
    freeze_today,
    get_form,
    hidden,
    options,
    stub_auto_fill,
)

# 21926's current-registry suggestion (D102) starts with the H2 name.
D_LABEL_PREFIX = f"{D} (eval 218, watch): Near-A+ defensible: extension test"


def _client(cfg, cfg_path):
    return TestClient(create_app(cfg, cfg_path))


def _w7(conn):
    """W7: D watch with the narrow fire, D+1 skip (22294's real shape);
    the entry dated D+1 (brief section 7)."""
    build_w0(conn)


# --- V1 ------------------------------------------------------------------
def test_v1_the_default_date_is_the_auto_fill_date(seeded_db, monkeypatch):
    # PRE-FIX: no chooser -- the latest run (D+1) has MGNI as skip.
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D_PLUS_1)     # today is NOT the fill date
    stub_auto_fill(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
    opts = options(text)
    assert [(o[0], o[1]) for o in opts] == [(str(MGNI_FIRE_ID), True)]
    assert opts[0][2].startswith(D_LABEL_PREFIX)
    assert hidden(text, "decision_entry_date") == D


# --- V2 ------------------------------------------------------------------
def test_v2_without_auto_fill_the_default_date_is_today(
        seeded_db, monkeypatch):
    # PRE-FIX: no chooser (latest = D+1 skip).
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, build_w0)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
    assert [o[0] for o in options(text)] == [str(MGNI_FIRE_ID)]
    assert hidden(text, "decision_entry_date") == D


# --- V3 ------------------------------------------------------------------
def test_v3_the_resting_arm_renders_none_and_the_fire_none_selected(
        seeded_db, monkeypatch):
    # PRE-FIX: no chooser at all (latest = D+1 skip, nothing offered).
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, _w7)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
    assert options(text) == [
        ("none", True, "no decision night (off-pipeline)"),
        (str(MGNI_FIRE_ID), False, f"{D} (eval 218, watch): {AS_OF_LABEL}"),
    ]
    assert ("The last word for 2026-12-11 (eval 219, session 2026-12-11) "
            "does not carry MGNI as aplus or watch; this fire is inside the "
            "window.") in text
    # Nothing is the default: no label rides the hidden field.
    assert hidden(text, "hypothesis_label") == ""
    assert hidden(text, "decision_entry_date") == D_PLUS_1


# --- V4 ------------------------------------------------------------------
def test_v4_absence_renders_the_same_two_choices(seeded_db, monkeypatch):
    def world(conn):
        add_run(conn, 218, D, pipeline_id=232)
        add_row(conn, 218, "watch", cid=MGNI_FIRE_ID)
        add_run(conn, 219, D_PLUS_1, pipeline_id=233)
        add_row(conn, 219, "skip", ticker="OTHR")   # the run, no MGNI row
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, world)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
    assert [(o[0], o[1]) for o in options(text)] == [
        ("none", True), (str(MGNI_FIRE_ID), False)]
    assert "does not carry MGNI as aplus or watch" in text


# --- V5 ------------------------------------------------------------------
def test_v5_no_fire_in_the_window_offers_nothing(seeded_db, monkeypatch):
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
    assert 'name="decision_nights_anchor"' not in text
    assert "does not carry" not in text


# --- V6 ------------------------------------------------------------------
def test_v6_a_degrade_note_renders_beside_the_field(seeded_db, monkeypatch):
    # PRE-FIX: no note (the surface did not exist).
    def world(conn):
        build_w0(conn)
        add_run(conn, 220, D_PLUS_1, run_ts="2026-12-10T19:00:00",
                complete=False)
        add_row(conn, 220, "skip")
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, world)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
    assert options(text) == []
    assert 'class="muted decision-night-note"' in text
    assert "has no single COMPLETE pipeline_runs row" in text
    assert "Nothing was written" not in text


# --- V7 ------------------------------------------------------------------
def test_v7_the_watch_chooser_is_unchanged_and_has_no_none(
        seeded_db, monkeypatch):
    def world(conn):
        add_run(conn, 217, "2026-12-09", pipeline_id=231)
        add_row(conn, 217, "watch", criteria=WATCH_NO_MATCH)
        build_w0(conn)
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, world)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
    opts = options(text)
    assert [o[0] for o in opts][0] == str(MGNI_FIRE_ID)
    assert len(opts) == 2
    assert [o[1] for o in opts] == [True, False]       # newest selected
    assert all(o[0] != "none" for o in opts)
    assert opts[0][2].startswith(D_LABEL_PREFIX)
    assert hidden(text, "hypothesis_label") == opts[0][2].split(": ", 1)[1]


# --- V8 ------------------------------------------------------------------
_SIZING_HINT_SHA256_AT_5BC1E693 = (
    "9a6c78f21c4ea48dc5655794120a12ecb2ff8fd832814c6f6080616a8c24650b")


def test_v8_the_sizing_hint_markup_is_byte_identical_and_stays_at_98():
    """Brief A2: the template's :98 line and the once-only sizing hint (D47)
    are NOT touched by this arc. Lines 97-114 hashed at `5bc1e693`
    (`git show 5bc1e693:...trade_entry_form.html.j2 | sed -n 97,114p`)."""
    path = (Path(__file__).resolve().parents[3] / "swing" / "web"
            / "templates" / "partials" / "trade_entry_form.html.j2")
    lines = path.read_bytes().replace(b"\r\n", b"\n").split(b"\n")
    block = b"\n".join(lines[96:114]) + b"\n"
    assert hashlib.sha256(block).hexdigest() == (
        _SIZING_HINT_SHA256_AT_5BC1E693)
    assert lines[97].strip() == b'hx-get="/trades/entry/sizing-hint"'


# --- J1 (GET half; the POST half is A6's) ---------------------------------
def test_j1_get_the_d106_mirror_attaches_no_pattern_evaluation(
        seeded_db, monkeypatch):
    # PRE-FIX: the GET attached D+1's PE (pipeline run 233, the latest).
    def world(conn):
        add_run(conn, 218, D, pipeline_id=232)
        add_row(conn, 218, "skip", cid=MGNI_SKIP_ID)
        add_run(conn, 219, D_PLUS_1, pipeline_id=233)
        add_row(conn, 219, "watch")
        add_pe(conn, 233, pe_id=901, composite=0.8)
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, world)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
    assert hidden(text, "pattern_evaluation_id") is None
    assert options(text) == []


# --- J2 ------------------------------------------------------------------
def test_j2_sector_pivot_and_stop_come_from_the_form_night(
        seeded_db, monkeypatch):
    # PRE-FIX: sector B (the latest run's row) and its eval id 219.
    from swing.web.view_models.trades import build_entry_form_vm

    def world(conn):
        add_run(conn, 218, D, pipeline_id=232)
        add_row(conn, 218, "watch", sector="Sector A", industry="Ind A",
                pivot=31.18, stop=24.49)
        add_run(conn, 219, D_PLUS_1, pipeline_id=233)
        add_row(conn, 219, "watch", sector="Sector B", industry="Ind B",
                pivot=33.00, stop=26.00)
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, world)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client, origin="hyp-recs").text
    assert hidden(text, "sector") == "Sector A"
    assert hidden(text, "industry") == "Ind A"
    assert hidden(text, "sector_industry_evaluation_run_id") == "218"
    from unittest.mock import MagicMock
    cache = MagicMock()
    cache.get_many.return_value = {}
    vm = build_entry_form_vm(ticker="MGNI", cfg=cfg, cache=cache,
                             executor=MagicMock(), origin="hyp-recs")
    assert vm.initial_stop == 24.49          # the D row's stop (hyp-recs)
    assert vm.entry_price == 31.18           # the D row's pivot (no price)


# --- J3 ------------------------------------------------------------------
def test_j3_classification_comes_from_the_form_nights_run(
        seeded_db, monkeypatch):
    # PRE-FIX: D+1's classification (run 233, confidence 0.91).
    def world(conn):
        add_run(conn, 218, D, pipeline_id=232)
        add_row(conn, 218, "watch")
        add_run(conn, 219, D_PLUS_1, pipeline_id=233)
        add_row(conn, 219, "watch")
        add_classification(conn, 232, confidence=0.62)
        add_classification(conn, 233, confidence=0.91)
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, world)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
    assert hidden(text, "chart_pattern_classification_pipeline_run_id") == (
        "232")
    assert hidden(text, "chart_pattern_algo_confidence") == "0.62"


# --- J4 ------------------------------------------------------------------
def test_j4_the_resting_arm_attaches_no_pe_and_reads_the_last_word_row(
        seeded_db, monkeypatch):
    def world(conn):
        add_run(conn, 218, D, pipeline_id=232)
        add_row(conn, 218, "watch", cid=MGNI_FIRE_ID, sector="Fire Sector")
        add_run(conn, 219, D_PLUS_1, pipeline_id=233)
        add_row(conn, 219, "skip", cid=MGNI_SKIP_ID, sector="Skip Sector")
        add_pe(conn, 232, pe_id=902, composite=0.7)   # the FIRE night's PE
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, world)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
    assert hidden(text, "sector") == "Skip Sector"
    assert hidden(text, "sector_industry_evaluation_run_id") == "219"
    assert hidden(text, "pattern_evaluation_id") is None


def test_j4_an_absent_ticker_has_no_sector(seeded_db, monkeypatch):
    def world(conn):
        add_run(conn, 218, D, pipeline_id=232)
        add_row(conn, 218, "watch", cid=MGNI_FIRE_ID)
        add_run(conn, 219, D_PLUS_1, pipeline_id=233)
        add_row(conn, 219, "skip", ticker="OTHR")
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, world)
    freeze_today(monkeypatch, D_PLUS_1)
    with _client(cfg, cfg_path) as client:
        text = get_form(client).text
    assert hidden(text, "sector") == ""
    assert hidden(text, "sector_industry_evaluation_run_id") == ""
    assert hidden(text, "pattern_evaluation_id") is None


# --- J5 ------------------------------------------------------------------
def test_j5_an_explicit_pe_is_validated_against_the_form_night(
        seeded_db, monkeypatch):
    # PRE-FIX: the explicit D+1 PE (911) was accepted against its own run.
    def world(conn):
        add_run(conn, 218, D, pipeline_id=232)
        add_row(conn, 218, "watch")
        add_run(conn, 219, D_PLUS_1, pipeline_id=233)
        add_row(conn, 219, "watch")
        add_pe(conn, 232, pe_id=910, composite=0.4)
        add_pe(conn, 232, pe_id=912, composite=0.6,   # D's highest
               pattern_class="flat_base")
        add_pe(conn, 233, pe_id=911, composite=0.9)
    cfg, cfg_path = seeded_db
    build(cfg, monkeypatch, world)
    freeze_today(monkeypatch, D)
    with _client(cfg, cfg_path) as client:
        text = get_form(client, origin="hyp-recs", pattern_evaluation_id=911,
                         pipeline_run_id_at_form_render=233).text
    assert hidden(text, "pattern_evaluation_id") == "912"
    assert hidden(text, "pipeline_run_id_at_form_render") == "232"
