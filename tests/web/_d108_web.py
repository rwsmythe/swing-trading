"""D108 -- shared helpers for the entry form / route tests (plan 5.5).

Every world comes from ``tests/trades/_d108_worlds.py`` (the real emitter's
shapes, frozen from live). These helpers only put that world into a web
test's database, freeze the form's default date, and read the rendered
fragment.
"""
from __future__ import annotations

import html
import re
from datetime import date, datetime

from swing.data.db import connect
from swing.web.price_cache import PriceCache, PriceSnapshot
from tests.trades._cohort_provenance_fixtures import seed_sg_registry_as_live
from tests.trades._d108_worlds import MGNI
from tests.web.conftest import full_phase7_entry_payload

AS_OF_LABEL = (
    "Near-A+ defensible: extension test (watch); failed: proximity_20ma")


def patch_price_cache(monkeypatch, price: float = 31.26) -> None:
    monkeypatch.setattr(
        PriceCache, "get_many",
        lambda self, tickers, deadline_seconds, *, executor=None: {
            t: PriceSnapshot(ticker=t, price=price, asof=datetime.now(),
                             is_stale=False, source="live")
            for t in tickers})
    monkeypatch.setattr(PriceCache, "is_degraded", lambda self: False)
    monkeypatch.setattr(PriceCache, "degraded_until", lambda self: None)


def freeze_today(monkeypatch, iso: str) -> None:
    """The form's default entry date is ``date.today()`` (the VM module's
    ``date``); freeze it so a test names the day it types on."""
    import swing.web.view_models.trades as vmt

    frozen = date.fromisoformat(iso)

    class _Today(date):
        @classmethod
        def today(cls):
            return frozen

    monkeypatch.setattr(vmt, "date", _Today)


def stub_auto_fill(monkeypatch, entry_date: str, *, price: float = 31.26,
                   shares: int = 4) -> None:
    """A populated Schwab auto-fill carrying ``entry_date`` (no order id in
    the envelope, so no latch is recognised)."""
    import json

    from swing.trades import entry_auto_fill
    from swing.trades.entry_auto_fill import EntryAutoFillResult

    envelope = json.dumps({"entry_date": entry_date, "entry_price": price,
                           "shares": shares})

    def _fake(*, ticker, cfg, conn):  # noqa: ARG001
        return EntryAutoFillResult(
            kind="populated", fill_origin="schwab_auto",
            entry_date=entry_date, entry_price=price, shares=shares,
            schwab_source_value_json=envelope,
            auto_fill_audit_at=f"{entry_date}T09:00:00")

    monkeypatch.setattr(entry_auto_fill, "resolve_entry_auto_fill", _fake)


def build(cfg, monkeypatch, fn) -> None:
    """Seed the live registry shape, then ``fn(conn)`` (a D108 world)."""
    patch_price_cache(monkeypatch)
    conn = connect(cfg.paths.db_path)
    try:
        seed_sg_registry_as_live(conn)
        fn(conn)
        conn.commit()
    finally:
        conn.close()


def get_form(client, ticker: str = MGNI, **params):
    query = "&".join([f"ticker={ticker}"]
                     + [f"{k}={v}" for k, v in params.items()])
    resp = client.get(f"/trades/entry/form?{query}")
    assert resp.status_code == 200, resp.text
    return resp


def hidden(text: str, name: str) -> str | None:
    m = re.search(
        rf'<input\s+type="hidden"\s+name="{name}"\s+value="([^"]*)"', text)
    return None if m is None else html.unescape(m.group(1))


def options(text: str) -> list[tuple[str, bool, str]]:
    """The decision chooser's options as (value, selected, text)."""
    m = re.search(
        r'<select[^>]*name="decision_candidate_id"[^>]*>(.*?)</select>',
        text, re.S)
    if m is None:
        return []
    return [(v, bool(sel), html.unescape(t).strip())
            for v, sel, t in re.findall(
                r'<option value="(\d+|none)"( selected)?>([^<]*)</option>',
                m.group(1))]


def payload(entry_date: str, **over) -> dict:
    """Trade 31's real shape: 4 shares at 31.26, stop 24.49, typed by hand."""
    data = full_phase7_entry_payload(
        ticker=MGNI, entry_date=entry_date, entry_price="31.26",
        shares="4", initial_stop="24.49", rationale="near-trigger-breakout",
        notes="", origin="watchlist",
        entry_intent="hypothesis_test_by_design")
    data.update({k: ("" if v is None else str(v)) for k, v in over.items()})
    return data


def post(client, entry_date: str, **over):
    return client.post("/trades/entry", data=payload(entry_date, **over),
                       headers={"HX-Request": "true"})


def written(cfg, ticker: str = MGNI) -> list[tuple]:
    conn = connect(cfg.paths.db_path)
    try:
        return conn.execute(
            "SELECT trade_origin, candidate_id, hypothesis_label, "
            "pattern_evaluation_id FROM trades WHERE ticker = ? ORDER BY id",
            (ticker,)).fetchall()
    finally:
        conn.close()


def add_pe(conn, pipeline_run_id: int, *, pe_id: int, composite: float,
           ticker: str = MGNI, pattern_class: str = "vcp") -> int:
    conn.execute(
        "INSERT INTO pattern_evaluations (id, pipeline_run_id, ticker, "
        "pattern_class, detector_version, geometric_score, "
        "geometric_score_json, composite_score, structural_evidence_json, "
        "feature_distribution_log_json, window_start_date, "
        "window_end_date, created_at) "
        "VALUES (?, ?, ?, ?, 'v1', ?, '{}', ?, '{}', '{}', "
        "'2026-11-20', '2026-12-09', '2026-12-09T17:33:00')",
        (pe_id, pipeline_run_id, ticker, pattern_class, composite, composite))
    return pe_id


def add_classification(conn, pipeline_run_id: int, *, confidence: float,
                       ticker: str = MGNI) -> None:
    from swing.data.repos.pattern_classifications import insert_classification
    from swing.evaluation.patterns.flag_classifier import (
        FlagClassificationResult,
    )
    insert_classification(
        conn, pipeline_run_id=pipeline_run_id, ticker=ticker,
        result=FlagClassificationResult(
            detected=True, confidence=confidence, pattern="flag",
            pole_start_date=date(2026, 11, 10),
            pole_end_date=date(2026, 11, 20),
            flag_start_date=date(2026, 11, 21),
            flag_end_date=date(2026, 12, 8),
            pole_high=31.5, flag_low=28.0, pivot=31.18,
            components={"pole_gain": 0.45}),
        computed_at="2026-12-09T17:33:00")
