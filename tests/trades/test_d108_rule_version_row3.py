"""D108 -- correction row 3 reads CLEAN under the derivation-rule head.

CHARC (20261211T084532Z, item 2): rule version ``2026-12-11.1`` is accepted
("appended, never edited, stored rows keep their own versions, the drift
reader compares against the stored value"), and "a read of row 3 under the
new head emits no drift line: the pre-review suite shows that or a test is
added". The existing ``test_1p_a_kind2_row_reads_clean`` writes its row
UNDER the head, so it stamps the head's version and cannot show that an
OLDER-stamped row reads clean. This test writes correction 3's shape (trade
29 SG, fire 15901, eval 193, run 207, fill 2026-11-06: ``build_sg_case``,
trade 29's live shape) stamped with row 3's LIVE version ``2026-11-12.1``
(read 2026-12-11, plain ``sqlite3``, ``mode=ro``), then reads it under the
head.

The head is package B's ``2026-12-11.2`` (CHARC 20261211T154317Z, B0-F1 item
4: "The row-3 no-drift test from A is re-run under the new head and stays
green"). It records the entry-night resolver joining the manifest as the
third closure root; it changed no code, so kind 2's reader is untouched. The
D108 A change ``2026-12-11.1`` recorded (``_derive_last_fire``'s final
refusal raises ``NoFireInWindowError``, a subclass with the text unchanged)
reaches this reader through ``_last_fire_drift``, which catches the BASE
class; on row 3's shape the walk FINDS the fire, so the re-derivation names
15901 and no line is emitted.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from swing.data.db import ensure_schema
from swing.data.repos.provenance_corrections import get_correction_for_trade
from swing.trades import cohort_provenance_correction as cpc
from tests.trades._cohort_provenance_fixtures import (
    SG_FIRE_CANDIDATE_ID,
    SG_TRADE_ID,
    build_sg_case,
)

ROW_3_LIVE_VERSION = "2026-11-12.1"


def _sg(tmp_path: Path) -> sqlite3.Connection:
    root = tmp_path / "sg"
    root.mkdir(parents=True, exist_ok=True)
    conn = ensure_schema(root / "swing.db", backup_dir=root / "bak")
    build_sg_case(conn)
    conn.commit()
    return conn


def test_row_3_stamped_under_its_own_version_reads_clean_under_the_head(
        tmp_path, monkeypatch) -> None:
    # Not vacuous: the head MOVED past row 3's version (D108's appends, A's
    # 2026-12-11.1 then B's 2026-12-11.2), and row 3's version is still in
    # the history (appended, never edited).
    assert cpc.DERIVATION_RULE_VERSION == "2026-12-11.2"
    assert ROW_3_LIVE_VERSION in dict(cpc.DERIVATION_RULE_HISTORY)
    conn = _sg(tmp_path)
    # The row is WRITTEN under row 3's version (the writer reads the module
    # constant at call time) ...
    monkeypatch.setattr(cpc, "DERIVATION_RULE_VERSION", ROW_3_LIVE_VERSION)
    cpc.correct_watch_fire_label(
        conn, trade_id=SG_TRADE_ID, fire_candidate_id=SG_FIRE_CANDIDATE_ID,
        reason="D104: the SG fire was eval 193 (RD-witnessed)")
    monkeypatch.undo()
    stored = get_correction_for_trade(conn, SG_TRADE_ID)
    assert stored.derivation_rule_version == ROW_3_LIVE_VERSION
    assert stored.derivation_rule_version != cpc.DERIVATION_RULE_VERSION
    # ... and READ under the head: no drift line.
    (report,) = cpc.read_provenance_corrections(conn, trade_id=SG_TRADE_ID)
    assert report.correction.correction_kind == "watch_fire_relabel"
    assert report.correction.cited_candidate_id == SG_FIRE_CANDIDATE_ID
    assert report.drift_lines == ()
    conn.close()
