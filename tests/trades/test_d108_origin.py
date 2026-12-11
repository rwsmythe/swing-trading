"""D108 A2 -- the origin (plan 1.8, roster 5.2 O1-O4).

`resolve_trade_origin(conn, ticker, entry_path, *, entry_date,
named_candidate_id=None) -> (origin, EntryNight)`; `derive_trade_origin`
returns its `[0]` with the SAME REQUIRED keyword-only `entry_date` (a default
would keep "latest" silently).

PRE-FIX (on `5bc1e693`): `derive_trade_origin(conn, ticker, entry_path)` read
the latest complete run whatever the entry date -- W0 typed after the D+1 run
gave `manual_off_pipeline` (measured on the pre-fix code, 2026-12-11), and the
resting arm did not exist (every W7 row `manual_off_pipeline`).
"""
from __future__ import annotations

import pytest

from swing.trades.entry import _ORIGIN_NIGHT_BUCKET
from swing.trades.origin import (
    EntryPath,
    derive_trade_origin,
    resolve_trade_origin,
)
from tests.trades._d108_worlds import (
    D,
    D_PLUS_1,
    MGNI,
    MGNI_FIRE_ID,
    MGNI_SKIP_ID,
    add_row,
    add_run,
    build_w0,
    fresh_db,
)


def test_o1_entry_date_is_required(tmp_path):
    conn = fresh_db(tmp_path)
    build_w0(conn)
    with pytest.raises(TypeError):
        derive_trade_origin(conn, MGNI, EntryPath.MANUAL_WEB_FORM)
    with pytest.raises(TypeError):
        resolve_trade_origin(conn, MGNI, EntryPath.MANUAL_WEB_FORM)


def test_o2_w0_typed_after_the_next_run_is_watch_manual(tmp_path):
    # PRE-FIX: manual_off_pipeline (the latest run, 219, has MGNI as skip).
    conn = fresh_db(tmp_path)
    build_w0(conn)
    assert derive_trade_origin(
        conn, MGNI, EntryPath.MANUAL_WEB_FORM, entry_date=D,
    ) == "pipeline_watch_manual"
    assert derive_trade_origin(
        conn, MGNI, EntryPath.HYP_RECS_BUTTON, entry_date=D,
    ) == "pipeline_watch_hyp_recs"


@pytest.mark.parametrize("path,named,expected", [
    (EntryPath.MANUAL_WEB_FORM, MGNI_FIRE_ID, "pipeline_watch_manual"),
    (EntryPath.CLI_MANUAL, MGNI_FIRE_ID, "pipeline_watch_manual"),
    (EntryPath.HYP_RECS_BUTTON, MGNI_FIRE_ID, "pipeline_watch_hyp_recs"),
    (EntryPath.MANUAL_WEB_FORM, None, "manual_off_pipeline"),
    (EntryPath.HYP_RECS_BUTTON, None, "manual_off_pipeline"),
    (EntryPath.MANUAL_WEB_FORM, MGNI_SKIP_ID, "manual_off_pipeline"),
    (EntryPath.MANUAL_WEB_FORM, 999_999, "manual_off_pipeline"),
])
def test_o3_the_resting_arm_origin_is_a_function_of_the_named_night(
        tmp_path, path, named, expected):
    # W7: fire on D, skip on D+1, entry dated D+1. PRE-FIX: every row
    # manual_off_pipeline (the latest run's bucket is skip).
    conn = fresh_db(tmp_path)
    build_w0(conn)
    origin, night = resolve_trade_origin(
        conn, MGNI, path, entry_date=D_PLUS_1, named_candidate_id=named)
    assert night.arm == "resting_fire"
    assert origin == expected
    assert derive_trade_origin(
        conn, MGNI, path, entry_date=D_PLUS_1, named_candidate_id=named,
    ) == expected


def test_o4_the_origin_night_bucket_pairing_holds_on_every_non_off_row(
        tmp_path):
    conn = fresh_db(tmp_path)
    # aplus: D-1 watch, D aplus (entry D).
    add_run(conn, 217, "2026-12-09")
    add_row(conn, 217, "watch", ticker="APLS")
    add_run(conn, 218, D, pipeline_id=232)
    add_row(conn, 218, "aplus", ticker="APLS")
    add_row(conn, 218, "watch", cid=MGNI_FIRE_ID)
    add_run(conn, 219, D_PLUS_1, pipeline_id=233)
    add_row(conn, 219, "skip", cid=MGNI_SKIP_ID)
    conn.commit()
    pairs = [
        resolve_trade_origin(conn, "APLS", EntryPath.MANUAL_WEB_FORM,
                             entry_date=D),
        resolve_trade_origin(conn, MGNI, EntryPath.MANUAL_WEB_FORM,
                             entry_date=D),
        resolve_trade_origin(conn, MGNI, EntryPath.HYP_RECS_BUTTON,
                             entry_date=D_PLUS_1,
                             named_candidate_id=MGNI_FIRE_ID),
    ]
    assert [p[0] for p in pairs] == [
        "pipeline_aplus", "pipeline_watch_manual", "pipeline_watch_hyp_recs"]
    for origin, night in pairs:
        named = night.default_night or night.offered[0]
        assert _ORIGIN_NIGHT_BUCKET[origin] == named.bucket
