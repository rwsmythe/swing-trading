"""D113 T6 at the web (C-5 (ii)): ``POST /reconcile/discrepancy/{id}/resolve``
carrying ``entry_price`` reaches the route's EXISTING ``except ValueError``
form band -- a 400 naming ``swing journal sync-entry-price`` -- never a 500,
with NO route edit; nothing written. Request shape:
``tests/web/test_22f_r2_04_tier2_wrote_web.py``."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from swing.config import Config
from swing.web.app import create_app
from tests.trades._d113_fixtures import trade_scoped_pending

_HX = {"HX-Request": "true"}


def _state(db_path: Path, trade_id: int) -> tuple:
    from swing.data.db import connect
    conn = connect(db_path)
    try:
        return (
            conn.execute("SELECT entry_price, current_stop FROM trades "
                         "WHERE id = ?", (trade_id,)).fetchone(),
            conn.execute("SELECT COUNT(*) FROM reconciliation_corrections"
                         ).fetchone(),
            conn.execute("SELECT discrepancy_id, resolution FROM "
                         "reconciliation_discrepancies "
                         "ORDER BY discrepancy_id").fetchall(),
        )
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("kind", "choice", "payload"),
    [("unknown_schwab_subtype", "operator_truth", {"entry_price": 1.0}),
     ("validator_rejected", "operator_alternative",
      {"current_stop": 205.0, "entry_price": 1.0})],
    ids=["D-RES-WEB-MULTI", "D-RES-WEB-SINGLE"],
)
def test_d_res_web_payload_is_a_400_form_band(
    seeded_db: tuple[Config, Path], kind: str, choice: str, payload: dict,
) -> None:
    """Pre-fix: 204 (HTMX success) and the column written."""
    from swing.data.db import connect

    cfg, cfg_path = seeded_db
    conn = connect(cfg.paths.db_path)
    try:
        trade_id, did = trade_scoped_pending(conn, kind=kind)
    finally:
        conn.close()
    before = _state(cfg.paths.db_path, trade_id)
    with TestClient(create_app(cfg, cfg_path),
                    raise_server_exceptions=False) as tc:
        resp = tc.post(
            f"/reconcile/discrepancy/{did}/resolve", headers=_HX,
            data={"choice_code": choice, "resolution_reason": "r",
                  "ambiguity_kind_at_render": kind,
                  "custom_value": json.dumps(payload)},
        )
    assert resp.status_code == 400, (resp.status_code, resp.text[:600])
    assert "swing journal sync-entry-price" in resp.text
    assert _state(cfg.paths.db_path, trade_id) == before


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
def test_r1_02_web_a_reserved_sibling_never_shadows_the_refusal(
    seeded_db: tuple[Config, Path], kind: str, choice: str, payload: dict,
) -> None:
    """R1-02 (executing round 1) at the web, both key orders: beside another
    reserved member the payload still reaches the 400 form band naming
    ``sync-entry-price``. Pre-fix, multi-field with the sibling first: HTTP
    500 -- entry_intent's bare ``ReservedJournalFieldError`` is no
    ``ValueError``, so only the route's generic ``except Exception`` caught
    it (``reconcile.py``)."""
    from swing.data.db import connect

    cfg, cfg_path = seeded_db
    conn = connect(cfg.paths.db_path)
    try:
        trade_id, did = trade_scoped_pending(conn, kind=kind)
    finally:
        conn.close()
    before = _state(cfg.paths.db_path, trade_id)
    with TestClient(create_app(cfg, cfg_path),
                    raise_server_exceptions=False) as tc:
        resp = tc.post(
            f"/reconcile/discrepancy/{did}/resolve", headers=_HX,
            data={"choice_code": choice, "resolution_reason": "r",
                  "ambiguity_kind_at_render": kind,
                  "custom_value": json.dumps(payload)},
        )
    assert resp.status_code == 400, (resp.status_code, resp.text[:600])
    assert "swing journal sync-entry-price" in resp.text
    assert _state(cfg.paths.db_path, trade_id) == before
