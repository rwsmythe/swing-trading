"""D108 B2 -- kind 3, ``watch_fire_fill_unset`` (plan section 4 B2, roster 5.7).

An UNSET, by-design trade whose fill's entry night carries a bounded watch
fire is repaired to what package A's entry path records for a fill whose fire
the operator named: the fire's AS-OF label, the fire's candidate, and the
watch-manual origin (`L-B2`). WHICH fire, and whether the arm admits one, is
A's one definition, ``resolve_entry_night(..., with_fire=True)`` at the fill
session (`L-FOLLOW-6`); this module also holds the derivation pin's THIRD
closure root (`L-CHARC-B0F1`), S12, kind 2 unchanged by B, and the KIND
DETECTION ``--cite-fire-candidate`` runs (`L-F12` = D: S13, S14, and S1's,
S11's and S12's detecting-entry-point columns).

Every world is the live MGNI shape (``tests/trades/_d108_worlds.py``) or, for
S12, correction 3's (``build_sg_case``, trade 29's live shape).
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import replace

import pytest

from swing.data.db import ensure_schema
from swing.data.repos.provenance_corrections import get_correction_for_trade
from swing.trades import cohort_provenance_correction as cpc
from swing.trades.cohort_provenance_correction import (
    CallerHeldTransactionError,
    CohortProvenanceCorrectionError,
)
from swing.trades.origin import resolve_entry_night
from tests.trades._cohort_provenance_fixtures import (
    SG_FIRE_CANDIDATE_ID,
    SG_FIRE_LABEL,
    SG_TRADE_ID,
    build_cadl_case,
    build_sg_case,
)
from tests.trades._d108_worlds import (
    APLUS_H1,
    D_PLUS_1,
    H2_FIRE,
    MGNI,
    MGNI_FIRE_ID,
    MGNI_SKIP_ID,
    SKIP_22294,
    TRADE_31,
    D,
    _with_results,
    add_row,
    add_run,
    add_unset_trade,
    build_w0,
    fresh_db,
)

# Package B's rule-version head (`L-CHARC-B0F1` item 3: one version appended
# in U2, in the commit that adds the third root).
B_HEAD = "2026-12-11.2"


# ---------------------------------------------------------------------------
# The derivation pin's THIRD closure root (`L-CHARC-B0F1`, branch (i))
# ---------------------------------------------------------------------------
def test_the_kind3_closure_is_fully_accounted_for() -> None:
    """A THIRD root for the closure check: ``resolve_entry_night`` decides
    which row a kind-3 correction cites AND the arm that admits or refuses it
    (B2 step 7 calls it), and kind 3 writes the head version, so everything it
    reaches is manifested or excluded with a reason -- the same check
    ``_derive`` (kind 1) and ``_derive_watch_fire`` (kind 2) get.

    The required members are asserted so the walk cannot pass vacuously: the
    selection is reached THROUGH the resolver's function-local module alias
    (``cpc._derive_last_fire``), which the walker did not resolve before this
    root existed (20 members then, 80 now)."""
    from swing.trades.cohort_provenance_correction import (
        DERIVATION_RULE_DEPENDENCIES,
    )
    from tests.trades.test_cohort_provenance_derivation import (
        DERIVATION_CLOSURE_EXCLUSIONS,
        _derivation_closure,
    )

    root = "swing.trades.origin:resolve_entry_night"
    manifested = {spec for _kind, spec in DERIVATION_RULE_DEPENDENCIES}
    closure = _derivation_closure(root)
    for required in (
        root,
        "swing.trades.origin:_bounded_watch_fire",
        "swing.trades.origin:_complete_runs_at_or_before",
        "swing.trades.cohort_provenance_correction:_derive_last_fire",
        "swing.trades.cohort_provenance_correction:derive_cohort_keys_for_fire",
        "swing.trades.cohort_provenance_correction"
        ":_same_session_creation_order_gate",
        "swing.recommendations.hypothesis_prefill:WATCH_FIRE_WINDOW_ROWS",
        "swing.trades.entry:_entry_date_to_iso",
    ):
        assert required in closure, required
    assert root in manifested
    unaccounted = sorted(
        closure - manifested - set(DERIVATION_CLOSURE_EXCLUSIONS))
    assert not unaccounted, unaccounted


# ---------------------------------------------------------------------------
# S12 -- kind 2 unchanged by package B
# ---------------------------------------------------------------------------
# THE PRE-ARC RESULT, BY EXECUTION. `correct_watch_fire_label` on
# `build_sg_case` (correction 3's world) with the audit clock frozen at
# S12_APPLIED_AT, run on the PRE-ARC tree (`5bc1e693`, extracted by
# `git archive`; schema v42; rule head 2026-11-12.1) by
# `~/swing-data/review-transcripts/d108-b/u2/s12_capture.py` (output, with
# every value in clear: `s12_prearc_5bc1e693.txt`). Column -> (typeof, sha256
# of the column's SQLite `quote()`).
S12_APPLIED_AT = "2026-12-11T12:00:00.000"
S12_PRE_ARC_VERSION = "2026-11-12.1"
S12_PRE_ARC_ROW: dict[str, tuple[str, str]] = {
    "provenance_correction_id": (
        "integer", "6b86b273ff34fce19d6b804eff5a3f5747ada4eaa22f1d49c01e52ddb7875b4b"),
    "trade_id": (
        "integer", "35135aaa6cc23891b40cb3f378c53a17a1127210ce60e125ccf03efcfdaec458"),
    "entry_fill_id": (
        "integer", "39fa9ec190eee7b6f4dff1100d6343e10918d044c75eac8f9e9a2596173f80c9"),
    "entry_fill_id_at_correction": (
        "integer", "39fa9ec190eee7b6f4dff1100d6343e10918d044c75eac8f9e9a2596173f80c9"),
    "entry_fill_snapshot_json": (
        "text", "e29434fd865135247202b88c9a776d8b58c98447ab66d7ce3dd79a8c98360740"),
    "cited_candidate_id": (
        "integer", "c70b3fd31a2a78076a923acb2f8231d2426d5cb3eb63e2e971f024ec7995458d"),
    "cited_daily_recommendation_id": (
        "null", "fb329000228cc5a24c264c57139de8bf854fc86fc18bf1c04ab61a2b5cb4b921"),
    "cited_evaluation_run_id": (
        "integer", "684fe39f03758de6a882ae61fa62312b67e5b1e665928cbf3dc3d8f4f53e3562"),
    "cited_hypothesis_id": (
        "integer", "d4735e3a265e16eee03f59718b9b5d03019c07d8b6c51f90da3a666eec13ab35"),
    "cited_hypothesis_status_history_id": (
        "integer", "e7f6c011776e8db7cd330b54174fd76f7d0216b612387a5ffcfb81e6f0919683"),
    "cited_hypothesis_status_at_record": (
        "text", "880684c199f7f20d14b8d1c1300fd60114d8049634f8d423bf3dfc5de839f2e1"),
    "cited_pipeline_finished_ts_raw": (
        "text", "5dd26a68c9650b75d535c5ddc37b9e72bd6ca13ea170134ebb2c1aca36b8c875"),
    "cited_run_ts_utc": (
        "text", "74059e96943fb203052a31db058071b4221aca2b4b5d0f80a6bfcd179d2aa63d"),
    "cited_status_window_upper_utc": (
        "text", "7f59dca06dfa6b28aabf00fb770b89a7e26f98bd42381c4641fbb3eda37d923d"),
    "cited_pipeline_run_id": (
        "integer", "968076be2e38cf897d4d6cea3faca9c037e1a4e3b4b7744fb2533e07751bd30a"),
    "cited_pipeline_run_snapshot_json": (
        "text", "ca8ca618b9389c5c54b7fe1f06d375edddf5fbeff5ca06ee3d2f27e4c708d0fa"),
    "cited_hypothesis_status_recorded_at": (
        "text", "f40b87b96427ef53f9b0abf8af9dd760f575179a4175e23857d68b72d5d1d6d9"),
    "cited_hypothesis_status_effective_from": (
        "text", "f40b87b96427ef53f9b0abf8af9dd760f575179a4175e23857d68b72d5d1d6d9"),
    "cited_hypothesis_status_effective_to": (
        "null", "fb329000228cc5a24c264c57139de8bf854fc86fc18bf1c04ab61a2b5cb4b921"),
    "cited_hypothesis_name_at_correction": (
        "text", "49a403f3b6f76a309dfbab07d012f59c03574f5a164fefb2de5c9dbe45b780a9"),
    "cited_candidate_action_session_date": (
        "text", "de45e01df0cb843cfba13bf45248d7c3c9b0e19295a51cbc948cc66a9e68a7d2"),
    "cited_recommendation_action_session_date": (
        "null", "fb329000228cc5a24c264c57139de8bf854fc86fc18bf1c04ab61a2b5cb4b921"),
    "entry_fill_session_date": (
        "text", "8796088c188836a5db2bdffb50720bad1eaf22e6da5b8515a7f47f47d507c870"),
    "cited_run_ts_raw": (
        "text", "e604961dca82efd52f555951b57be5aab4c95a620153365c3a0afca848f8a614"),
    "cited_recommendation_snapshot_json": (
        "null", "fb329000228cc5a24c264c57139de8bf854fc86fc18bf1c04ab61a2b5cb4b921"),
    "cited_candidate_snapshot_json": (
        "text", "0201dd66b2acaf4968ace68cbf838851f747d8b04b376c5812c343aeef0bc7bc"),
    "derivation_rule_version": (
        "text", "b7bb92c6f087166fc49aad1761f061db669168066ff0d278c562adf517f4ed1c"),
    "pre_value_json": (
        "text", "0b92bc5e27b28ea4a734a53d0411be33dd6d2f1f997146de880158810ee2e638"),
    "applied_value_json": (
        "text", "86999e1f71ef62761074842193781fd1098836c3f3ad0115a5300e893b80e9b8"),
    "corrected_fields_json": (
        "text", "670c0be1810a7ed477955086be84eabdefcad5b4d1dacd641652702a2cc7a62d"),
    "applied_at": (
        "text", "9b281c85496f8178f6095fa7a845430742eebe4a29f0558535a1f373d739fbf8"),
    "applied_by": (
        "text", "e38499fc5eb2616f3e8af9f822c72b731e66d8104066a385d67aeb1ffedbe36f"),
    "correction_reason": (
        "text", "755dffcfea4bc6e903e960d64d8fc51205441253b4bdf8272e9e3d69f762f9da"),
    "risk_policy_id_at_correction": (
        "integer", "6b86b273ff34fce19d6b804eff5a3f5747ada4eaa22f1d49c01e52ddb7875b4b"),
    "admission_tier": (
        "text", "f3207f458a9802a15e100fea35ef8636d1e99a8cc8fab48fd74b6cb6dea13691"),
    "cited_latch_link_id": (
        "null", "fb329000228cc5a24c264c57139de8bf854fc86fc18bf1c04ab61a2b5cb4b921"),
    "cited_latch_validity_intent_id": (
        "null", "fb329000228cc5a24c264c57139de8bf854fc86fc18bf1c04ab61a2b5cb4b921"),
    "cited_latch_place_intent_id": (
        "null", "fb329000228cc5a24c264c57139de8bf854fc86fc18bf1c04ab61a2b5cb4b921"),
    "cited_latch_broker_order_id": (
        "null", "fb329000228cc5a24c264c57139de8bf854fc86fc18bf1c04ab61a2b5cb4b921"),
    "cited_latch_probe_json": (
        "null", "fb329000228cc5a24c264c57139de8bf854fc86fc18bf1c04ab61a2b5cb4b921"),
    "cited_frozen_value_evidence_json": (
        "null", "fb329000228cc5a24c264c57139de8bf854fc86fc18bf1c04ab61a2b5cb4b921"),
    "correction_kind": (
        "text", "35430761c017ec1291ab19b0faf9883953eef0e6889de2bdb246b535f03eab70"),
}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_s12_kind_2_is_unchanged_but_for_the_stamped_version(
        tmp_path, monkeypatch) -> None:
    """S12 (`L-CHARC-A-RV` item 2; `L-CHARC-B0F1` item 4): correction 3's
    world is admitted as KIND 2 and every column of the row is byte-equal to
    the pre-arc result except the stamped rule version, whose expected value
    is B's head.

    THE VERSION VALUE IS IN TWO PLACES ON A KIND-2 ROW: the
    ``derivation_rule_version`` column AND the server clause of
    ``correction_reason`` ("... (derivation rule <v>): ..."), which
    ``_compose_watch_fire_reason`` composes from the same constant. Measured
    by executing both trees: those are the only two columns that differ. So
    the reason is compared with its one version token restored to the
    pre-arc value; nothing else is normalised."""
    _s12(tmp_path, monkeypatch, cpc.correct_watch_fire_label)


def _s12(tmp_path, monkeypatch, apply):
    """S12's world and pin, through ``apply`` (kind 2's own apply, or the
    detecting entry point); returns the result."""
    assert cpc.DERIVATION_RULE_VERSION == B_HEAD
    root = tmp_path / "sg"
    root.mkdir()
    conn = ensure_schema(root / "swing.db", backup_dir=root / "bak")
    build_sg_case(conn)
    conn.commit()
    monkeypatch.setattr(cpc, "_APPLIED_AT_CLOCK", lambda: S12_APPLIED_AT)
    result = apply(
        conn, trade_id=SG_TRADE_ID, fire_candidate_id=SG_FIRE_CANDIDATE_ID,
        reason="D104: the SG fire was eval 193 (RD-witnessed)")
    assert result.correction_kind == "watch_fire_relabel"
    assert result.already_applied is False
    columns = [r[1] for r in conn.execute(
        "PRAGMA table_info(provenance_corrections)")]
    assert sorted(columns) == sorted(S12_PRE_ARC_ROW)
    row: dict[str, tuple[str, str]] = {}
    for column in columns:
        typ, quoted = conn.execute(
            f"SELECT typeof({column}), quote({column}) "
            "FROM provenance_corrections").fetchone()
        row[column] = (typ, quoted)
    # The ONE expected difference: the stamped version, B's head ...
    assert row.pop("derivation_rule_version") == ("text", f"'{B_HEAD}'")
    # ... which the reason's server clause carries once, as text.
    typ, reason = row.pop("correction_reason")
    token = f"derivation rule {B_HEAD}"
    assert reason.count(token) == 1, reason
    restored = reason.replace(token, f"derivation rule {S12_PRE_ARC_VERSION}")
    assert (typ, _sha(restored)) == S12_PRE_ARC_ROW["correction_reason"]
    for column, (typ, quoted) in sorted(row.items()):
        assert (typ, _sha(quoted)) == S12_PRE_ARC_ROW[column], column
    trade = conn.execute(
        "SELECT hypothesis_label, candidate_id, trade_origin, entry_intent "
        "FROM trades WHERE id = ?", (SG_TRADE_ID,)).fetchone()
    assert trade == (SG_FIRE_LABEL, SG_FIRE_CANDIDATE_ID,
                     "pipeline_watch_manual", "hypothesis_test_by_design")
    conn.close()
    return result


# ---------------------------------------------------------------------------
# Kind 3's service -- S1-S11, S4a, S4b, S9b, S16 (roster 5.7)
#
# PRE-FIX: the three kind-3 entry points did not exist, so every test below
# was RED by AttributeError. The roster's pre-fix column is what the existing
# fire surface (kind 2's ``correct_watch_fire_label``, the one
# ``--cite-fire-candidate`` reaches before B) answers on the same world:
# "eligibility (a)" for every unset trade (measured; executing ledger U2).
# Every refusal asserts its COUNTERFACTUAL too: zero audit rows and the
# trade's keys unchanged.
# ---------------------------------------------------------------------------
REASON = "D108: trade 31 filled on the MGNI watch fire (eval 218)"
AS_OF_LABEL = (
    "Near-A+ defensible: extension test (watch); failed: proximity_20ma")
UNSET_KEYS = (None, None, "manual_off_pipeline", "hypothesis_test_by_design")
UNSET_PRE = {"trades.hypothesis_label": None, "trades.candidate_id": None,
             "trades.trade_origin": "manual_off_pipeline"}
NO_FIRE = "no bounded watch fire"


def _trade_keys(conn: sqlite3.Connection, trade_id: int = TRADE_31) -> tuple:
    return conn.execute(
        "SELECT hypothesis_label, candidate_id, trade_origin, entry_intent "
        "FROM trades WHERE id = ?", (trade_id,)).fetchone()


def _row_count(conn: sqlite3.Connection) -> int:
    return conn.execute(
        "SELECT COUNT(*) FROM provenance_corrections").fetchone()[0]


def _apply(conn, cited: object = MGNI_FIRE_ID, reason: object = REASON,
           trade_id: int = TRADE_31, **kw):
    return cpc.correct_watch_fire_fill_unset(
        conn, trade_id=trade_id, fire_candidate_id=cited, reason=reason, **kw)


def _preview(conn, cited: object = MGNI_FIRE_ID, reason: object = REASON,
             trade_id: int = TRADE_31, **kw):
    return cpc.preview_watch_fire_fill_unset(
        conn, trade_id=trade_id, fire_candidate_id=cited, reason=reason, **kw)


def _refused(conn, *fragments: str, cited: object = MGNI_FIRE_ID,
             trade_id: int = TRADE_31, before: tuple = UNSET_KEYS, **kw) -> str:
    """Apply, require a refusal naming every fragment, and the counterfactual:
    nothing written. The preview refuses identically (one ladder)."""
    with pytest.raises(CohortProvenanceCorrectionError) as exc:
        _apply(conn, cited=cited, trade_id=trade_id, **kw)
    message = str(exc.value)
    for fragment in fragments:
        assert fragment in message, (fragment, message)
    assert message.endswith("Nothing was written.")
    assert _row_count(conn) == 0
    assert _trade_keys(conn, trade_id) == before
    with pytest.raises(CohortProvenanceCorrectionError) as again:
        _preview(conn, cited=cited, trade_id=trade_id, **kw)
    assert str(again.value) == message
    assert _row_count(conn) == 0 and not conn.in_transaction
    return message


def _w7(conn) -> None:
    """W7 (plan section 7 / R6): session D ``watch`` with the narrow fire
    (21926, eval 218), session D+1 ``skip`` (22294's real criteria)."""
    add_run(conn, 218, D, pipeline_id=232)
    add_row(conn, 218, "watch", cid=MGNI_FIRE_ID)
    add_run(conn, 219, D_PLUS_1, pipeline_id=233)
    add_row(conn, 219, "skip", cid=MGNI_SKIP_ID)


# --- S1 / S10: THE CASE, trade 31's shape on the watch arm ------------------
def test_s1_the_case_on_the_watch_arm_dry_run_then_apply(tmp_path) -> None:
    conn = fresh_db(tmp_path)
    build_w0(conn)
    add_unset_trade(conn)
    conn.commit()
    # The live arm (U0's read of trade 31): the last word at the fill session
    # is eval 218, MGNI watch, and its bounded fire is 21926 itself.
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D, with_fire=True)
    assert night.arm == "watch"
    assert night.fire.row.candidate_id == MGNI_FIRE_ID
    preview = _preview(conn)
    assert preview.correction_kind == "watch_fire_fill_unset"
    assert preview.admission_tier == "last_fire"
    assert preview.cited_daily_recommendation_id is None
    assert preview.recommendation_action_session_date is None
    assert preview.pre_values == UNSET_PRE
    assert preview.post_values == {
        "trades.hypothesis_label": AS_OF_LABEL,
        "trades.candidate_id": MGNI_FIRE_ID,
        "trades.trade_origin": "pipeline_watch_manual"}
    assert (preview.cited_evaluation_run_id, preview.cited_pipeline_run_id) == (
        218, 232)
    assert preview.entry_fill_session_date == D
    assert preview.candidate_action_session_date == D
    assert preview.derivation_rule_version == B_HEAD
    assert preview.already_applied_correction_id is None
    assert _row_count(conn) == 0 and _trade_keys(conn) == UNSET_KEYS
    assert not conn.in_transaction

    result = _apply(conn)
    assert result.already_applied is False
    assert result.correction_kind == "watch_fire_fill_unset"
    assert result.admission_tier == "last_fire"
    assert result.cited_daily_recommendation_id is None
    assert result.pre_values == UNSET_PRE
    assert result.applied_values == preview.post_values
    assert _trade_keys(conn) == (AS_OF_LABEL, MGNI_FIRE_ID,
                                 "pipeline_watch_manual",
                                 "hypothesis_test_by_design")
    row = get_correction_for_trade(conn, TRADE_31)
    assert row.provenance_correction_id == result.correction_id
    assert (row.correction_kind, row.admission_tier) == (
        "watch_fire_fill_unset", "last_fire")
    assert row.cited_candidate_id == MGNI_FIRE_ID
    assert (row.cited_evaluation_run_id, row.cited_pipeline_run_id) == (218, 232)
    assert row.cited_daily_recommendation_id is None
    assert row.cited_recommendation_action_session_date is None
    assert row.cited_recommendation_snapshot_json is None
    assert (row.cited_latch_link_id, row.cited_latch_validity_intent_id,
            row.cited_latch_place_intent_id, row.cited_latch_broker_order_id,
            row.cited_latch_probe_json) == (None,) * 5
    assert row.entry_fill_session_date == D
    assert row.cited_candidate_action_session_date == D
    assert row.derivation_rule_version == B_HEAD
    assert json.loads(row.corrected_fields_json) == [
        "trades.hypothesis_label", "trades.candidate_id",
        "trades.trade_origin"]
    assert json.loads(row.pre_value_json) == UNSET_PRE
    assert json.loads(row.applied_value_json) == preview.post_values
    assert row.correction_reason.startswith(REASON)
    for fragment in ("watch_fire_fill_unset", "arm watch",
                     "5 newest complete runs",
                     "trade_origin moved from manual_off_pipeline to "
                     "pipeline_watch_manual"):
        assert fragment in row.correction_reason, fragment
    assert not conn.in_transaction
    conn.close()


def test_s10_the_applied_origin_is_never_the_fire_keys_origin(tmp_path) -> None:
    """`L-C2` (REQUIRED for B): ``derive_cohort_keys_for_fire`` returns
    ``pipeline_aplus`` for every fire (EN-5), so writing ``keys.trade_origin``
    would stamp a watch fire with the A+ origin. The dry run shows it without
    the CHECK's help; the apply stores the constant."""
    conn = fresh_db(tmp_path)
    build_w0(conn)
    add_unset_trade(conn)
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D, with_fire=True)
    assert night.fire.keys.trade_origin == "pipeline_aplus"   # the premise
    preview = _preview(conn)
    assert preview.post_values["trades.trade_origin"] == "pipeline_watch_manual"
    _apply(conn)
    row = get_correction_for_trade(conn, TRADE_31)
    applied = json.loads(row.applied_value_json)
    assert applied["trades.trade_origin"] == "pipeline_watch_manual"
    assert applied["trades.trade_origin"] != night.fire.keys.trade_origin
    assert _trade_keys(conn)[2] == "pipeline_watch_manual"
    conn.close()


def test_step_7_reads_the_night_through_the_resolver(
        tmp_path, monkeypatch) -> None:
    """B never re-spells A's rule (`L-B2`, `L-FOLLOW-6`): the night, the arm
    and the fire come from ONE call of the entry-night resolver at the fill
    session with ``with_fire=True`` -- the third closure root is the function
    step 7 actually calls (`L-CHARC-B0F1` item 1)."""
    import swing.trades.origin as origin

    conn = fresh_db(tmp_path)
    build_w0(conn)
    add_unset_trade(conn)
    conn.commit()
    calls = []
    real = origin.resolve_entry_night

    def spy(*args, **kwargs):
        calls.append((args[1:], kwargs))
        return real(*args, **kwargs)

    monkeypatch.setattr(origin, "resolve_entry_night", spy)
    _apply(conn)
    assert calls == [((), {"ticker": MGNI, "entry_date": D, "with_fire": True})]
    conn.close()


# --- S2 / S3: the resting arm, and absence ----------------------------------
def test_s2_the_resting_arm_w7_filled_on_d_plus_1(tmp_path) -> None:
    conn = fresh_db(tmp_path)
    _w7(conn)
    add_unset_trade(conn, entry_date=D_PLUS_1)
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D_PLUS_1,
                                with_fire=True)
    assert night.arm == "resting_fire"
    assert night.fire.row.candidate_id == MGNI_FIRE_ID
    result = _apply(conn)
    assert result.correction_kind == "watch_fire_fill_unset"
    assert _trade_keys(conn)[:3] == (AS_OF_LABEL, MGNI_FIRE_ID,
                                     "pipeline_watch_manual")
    row = get_correction_for_trade(conn, TRADE_31)
    assert row.cited_candidate_id == MGNI_FIRE_ID
    assert row.entry_fill_session_date == D_PLUS_1
    assert row.cited_candidate_action_session_date == D
    assert "arm resting_fire" in row.correction_reason
    conn.close()


def test_s3_absence_from_the_last_word_filled_on_d_plus_1(tmp_path) -> None:
    """R5's world: the D+1 run is complete and carries NO MGNI row (`L-RD-F1`:
    absence is the resting arm)."""
    conn = fresh_db(tmp_path)
    add_run(conn, 218, D)
    add_row(conn, 218, "watch", cid=MGNI_FIRE_ID)
    add_run(conn, 219, D_PLUS_1)
    add_row(conn, 219, "skip", ticker="OTHR")
    add_unset_trade(conn, entry_date=D_PLUS_1)
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D_PLUS_1,
                                with_fire=True)
    assert night.ticker_row is None and night.arm == "resting_fire"
    _apply(conn)
    assert _trade_keys(conn)[:3] == (AS_OF_LABEL, MGNI_FIRE_ID,
                                     "pipeline_watch_manual")
    conn.close()


# --- S4, S4a, S4b: THE BOUND, by the resolver's predicate -------------------
def _bound(conn, runs_between: int) -> int:
    """R8 / R8a / R8b's world (``test_d108_resolver._bound_world``, reused so
    A and B are tested on ONE world), filled on D."""
    from tests.trades.test_d108_resolver import _bound_world

    fire = _bound_world(conn, runs_between=runs_between)
    add_unset_trade(conn)
    conn.commit()
    return fire


def test_s4_the_bound_r8_world_is_refused_by_the_resolvers_predicate(
        tmp_path) -> None:
    conn = fresh_db(tmp_path)
    fire = _bound(conn, runs_between=5)
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D, with_fire=True)
    assert night.arm == "off" and night.fire is None    # R8: off by the BOUND
    assert night.degrade_note is None
    _refused(conn, NO_FIRE, D, cited=fire)
    conn.close()


def test_s4a_the_bound_edge_inside_is_admitted(tmp_path) -> None:
    # RD test 1, B's half. Newest first among complete runs at or before D:
    # D skip = 1, three runs without MGNI = 2..4, the fire = 5 <= 5: IN the
    # bound. A kind 3 bounding at FOUR runs refuses here.
    conn = fresh_db(tmp_path)
    fire = _bound(conn, runs_between=3)
    result = _apply(conn, cited=fire)
    assert result.correction_kind == "watch_fire_fill_unset"
    assert _trade_keys(conn)[:3] == (AS_OF_LABEL, fire,
                                     "pipeline_watch_manual")
    assert get_correction_for_trade(conn, TRADE_31).cited_candidate_id == fire
    conn.close()


def test_s4b_the_bound_edge_outside_is_refused(tmp_path) -> None:
    # RD test 1, B's half: four runs without MGNI = 2..5, the fire = 6 > 5,
    # still MGNI's 2nd newest row. A kind 3 bounding at SIX runs (or by the
    # ticker's rows, as kind 2's own walk does) admits it and fails here.
    conn = fresh_db(tmp_path)
    fire = _bound(conn, runs_between=4)
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D, with_fire=True)
    assert night.arm == "off" and night.fire is None    # R8b
    assert cpc._derive_last_fire(
        conn, ticker=MGNI, fill_session=D).candidate_id == fire
    _refused(conn, NO_FIRE, cited=fire)
    conn.close()


# --- S5 / S6: intent and the date -------------------------------------------
def test_s5_a_standard_intent_unset_trade_is_refused(tmp_path) -> None:
    conn = fresh_db(tmp_path)
    build_w0(conn)
    add_unset_trade(conn, entry_intent="standard")
    conn.commit()
    _refused(conn, "entry_intent", "'standard'", "hypothesis_test_by_design",
             before=(None, None, "manual_off_pipeline", "standard"))
    conn.close()


def test_s6_a_fill_session_unequal_to_the_entry_date_is_refused(
        tmp_path) -> None:
    """`L-F5` sub-ruling: the authoritative fill's session must EQUAL
    ``trades.entry_date``. Planted: the trade says D, its only fill is on D+1
    (both real sessions, so the refusal is the date, not a parse)."""
    conn = fresh_db(tmp_path)
    build_w0(conn)
    add_unset_trade(conn, fill_datetime=f"{D_PLUS_1}T16:00:00")
    conn.commit()
    _refused(conn, "trades.entry_date", D, D_PLUS_1)
    conn.close()


# --- S7: the cited row is not the derived fire --------------------------------
@pytest.mark.parametrize("d_minus_1", ["live_21593", "counterfactual_fire"])
def test_s7_citing_a_row_that_is_not_the_derived_fire_names_it(
        tmp_path, d_minus_1) -> None:
    """Cite D-1 (MGNI 21593, eval 217, watch). Its live criteria (non-pass
    {proximity_20ma, tightness}) match no narrow rule; the counterfactual
    plants the fire's own H2 criteria, so 21593 is a FIRE in its own right
    and only the LAST-fire rule refuses it."""
    conn = fresh_db(tmp_path)
    build_w0(conn)
    add_run(conn, 217, "2026-12-09", pipeline_id=231)
    criteria = (_with_results(H2_FIRE, {"tightness": "fail"})
                if d_minus_1 == "live_21593" else H2_FIRE)
    add_row(conn, 217, "watch", cid=21593, criteria=criteria)
    add_unset_trade(conn)
    conn.commit()
    _refused(conn, "cited 21593", f"the derived fire is {MGNI_FIRE_ID}",
             cited=21593)
    conn.close()


# --- S8: a latched fill (the 22-A latch world, an unset by-design trade) ----
def test_s8_a_latched_fill_is_refused_at_the_latch_rung(tmp_path) -> None:
    """The 22-A latch world of ``test_22a_task11_correction_dispatch`` (CADL,
    a POST-BARRIER link minted by 0037's trigger from a real place +
    validity pair, the fill's envelope naming the order), with the trade
    by-design so the ladder reaches the rung. Kind 3 never repairs a
    latched fill: its keys are the latch ladder's (kind 1's latch tier)."""
    import pandas as pd

    from tests._latch_link_fixtures_22a import (
        insert_intent,
        place_row,
        validity_row,
    )
    from tests.trades._cohort_provenance_fixtures import (
        CADL_TICKER,
        build_cadl_case,
    )
    from tests.trades.test_22a_task11_correction_dispatch import (
        ACCEPTED_QUANTITY,
        ANCHOR_SESSION,
        ARCHIVE_CLOSE,
        BARS_THROUGH,
        FRAMEWORK_CAP,
        _cfg,
    )

    root = tmp_path / "latch"
    root.mkdir()
    cfg = _cfg(root)
    conn = ensure_schema(root / "swing.db")
    ids = build_cadl_case(conn, entry_intent="hypothesis_test_by_design")
    run_id, candidate_id = ids["evaluation_run_id"], ids["candidate_id"]
    place = place_row(candidate_id, run_id=run_id)
    place.update(ticker=CADL_TICKER, detection_date=ANCHOR_SESSION,
                 action_session_date=ANCHOR_SESSION,
                 recorded_ts=ANCHOR_SESSION + "T12:00:00")
    place_id = insert_intent(conn, place)
    validity = validity_row(candidate_id, place_id, run_id=run_id)
    validity.update(ticker=CADL_TICKER, detection_date=ANCHOR_SESSION,
                    action_session_date=ANCHOR_SESSION,
                    recorded_ts=ANCHOR_SESSION + "T12:05:00",
                    actual_quantity=ACCEPTED_QUANTITY,
                    actual_limit_price=FRAMEWORK_CAP)
    insert_intent(conn, validity)
    link_id, order_id, tier = conn.execute(
        "SELECT link_id, broker_order_id, freeze_tier FROM "
        "latch_order_mandate_links").fetchone()
    assert tier == "live_at_acceptance"
    conn.execute(
        "UPDATE fills SET fill_origin = 'schwab_auto', "
        "schwab_source_value_json = ? WHERE fill_id = ?",
        (json.dumps({"schwab_order_id": order_id,
                     "schwab_instrument_symbol": CADL_TICKER}),
         ids["fill_id"]))
    conn.commit()
    pd.DataFrame([{"asof_date": BARS_THROUGH.isoformat(), "open": ARCHIVE_CLOSE,
                   "high": ARCHIVE_CLOSE + 0.1, "low": ARCHIVE_CLOSE - 0.1,
                   "close": ARCHIVE_CLOSE, "volume": 100.0}]).to_parquet(
        cfg.paths.prices_cache_dir / (CADL_TICKER + ".yfinance.parquet"))
    before = _trade_keys(conn, ids["trade_id"])
    assert before == (None, None, "manual_off_pipeline",
                      "hypothesis_test_by_design")
    _refused(conn, "latch", order_id, f"link {link_id}",
             cited=candidate_id, trade_id=ids["trade_id"], before=before,
             cfg=cfg)
    conn.close()


# --- S9 / S9b: the aplus arm, and an aplus stop -------------------------------
def test_s9_the_aplus_arm_is_kind_1s_shape(tmp_path) -> None:
    """The last word at the fill session carries MGNI as aplus. The cited row
    is the D-1 watch fire, so step 6 passes and the ARM refuses."""
    conn = fresh_db(tmp_path)
    add_run(conn, 217, "2026-12-09")
    watch_fire = add_row(conn, 217, "watch")
    add_run(conn, 218, D)
    add_row(conn, 218, "aplus", criteria=APLUS_H1)
    add_unset_trade(conn)
    conn.commit()
    assert resolve_entry_night(
        conn, ticker=MGNI, entry_date=D, with_fire=True).arm == "aplus"
    _refused(conn, "aplus", "fill_unset_provenance", cited=watch_fire)
    conn.close()


def test_s9b_an_aplus_stop_with_an_older_watch_fire_is_no_fire(
        tmp_path) -> None:
    """RD test 2, B's half (`L-RD-C1`), R9's world filled on D+1: D-1 watch
    (H2), D aplus (H1), D+1 skip. The walk stops on the aplus row and that is
    NO FIRE; a walk continuing past it would admit the cited D-1 fire, and a
    service comparing kind 2's unbounded walk would refuse with a mismatch
    instead of no-fire."""
    conn = fresh_db(tmp_path)
    add_run(conn, 217, "2026-12-09")
    watch_fire = add_row(conn, 217, "watch")
    add_run(conn, 218, D)
    add_row(conn, 218, "aplus", criteria=APLUS_H1)
    add_run(conn, 219, D_PLUS_1)
    add_row(conn, 219, "skip", criteria=SKIP_22294)
    add_unset_trade(conn, entry_date=D_PLUS_1)
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D_PLUS_1,
                                with_fire=True)
    assert night.arm == "off" and night.degrade_note is None   # R9
    message = _refused(conn, NO_FIRE, cited=watch_fire)
    assert "cited" not in message
    conn.close()


# --- S11: SELECT-first after the apply ----------------------------------------
def test_s11_a_replay_returns_the_stored_kind_3_row(tmp_path) -> None:
    """After the apply the trade LOOKS like kind 2's shape (watch-manual,
    label set, candidate set). The replay with the same id and no reason is
    answered by kind 3's SELECT-first from the STORED row, before the
    unset-state gate could refuse it; a different fire is refused by name."""
    conn = fresh_db(tmp_path)
    build_w0(conn)
    add_unset_trade(conn)
    conn.commit()
    first = _apply(conn)
    again = _apply(conn, reason=None)
    assert again.already_applied is True
    assert again.correction_id == first.correction_id
    assert again.correction_kind == "watch_fire_fill_unset"
    assert again.admission_tier == "last_fire"
    assert again.cited_daily_recommendation_id is None
    assert again.applied_values == first.applied_values
    preview = _preview(conn, reason=None)
    assert preview.already_applied_correction_id == first.correction_id
    assert preview.correction_kind == "watch_fire_fill_unset"
    assert preview.cited_daily_recommendation_id is None
    assert _row_count(conn) == 1
    with pytest.raises(CohortProvenanceCorrectionError) as exc:
        _apply(conn, cited=MGNI_SKIP_ID)
    assert "watch_fire_fill_unset" in str(exc.value)
    assert f"provenance correction {first.correction_id}" in str(exc.value)
    # The other kinds on the kind-3-corrected trade refuse BY NAME too.
    with pytest.raises(CohortProvenanceCorrectionError) as exc2:
        cpc.correct_watch_fire_label(
            conn, trade_id=TRADE_31, fire_candidate_id=MGNI_FIRE_ID,
            reason=REASON)
    assert "watch_fire_fill_unset" in str(exc2.value)
    assert _row_count(conn) == 1
    conn.close()


def test_s11_a_trade_holding_another_kind_is_refused_by_name(tmp_path) -> None:
    """Step 2's other half: correction 3's world, kind 2 applied, then kind 3
    asked -- refused naming the row the trade already has."""
    root = tmp_path / "sg"
    root.mkdir()
    conn = ensure_schema(root / "swing.db", backup_dir=root / "bak")
    build_sg_case(conn)
    conn.commit()
    cpc.correct_watch_fire_label(
        conn, trade_id=SG_TRADE_ID, fire_candidate_id=SG_FIRE_CANDIDATE_ID,
        reason="D104: the SG fire was eval 193 (RD-witnessed)")
    with pytest.raises(CohortProvenanceCorrectionError) as exc:
        _apply(conn, cited=SG_FIRE_CANDIDATE_ID, trade_id=SG_TRADE_ID)
    assert "watch_fire_relabel" in str(exc.value)
    assert _row_count(conn) == 1
    conn.close()


# --- S16: a degrade at B is A's degrade ---------------------------------------
def test_s16_a_degrade_is_refused_with_the_walks_text(tmp_path) -> None:
    """R11's world filled on D+1: a newer same-session row in an evaluation
    run with no COMPLETE pipeline row cannot be read, the walk refuses, and
    the resolver turns that into a degrade note. Kind 3 refuses with THAT
    text (A and B never diverge)."""
    conn = fresh_db(tmp_path)
    add_run(conn, 218, D)
    add_row(conn, 218, "watch", cid=MGNI_FIRE_ID)
    add_run(conn, 219, D_PLUS_1)
    add_row(conn, 219, "skip")
    add_run(conn, 220, D_PLUS_1, run_ts="2026-12-10T19:00:00", complete=False)
    add_row(conn, 220, "skip")
    add_unset_trade(conn, entry_date=D_PLUS_1)
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D_PLUS_1,
                                with_fire=True)
    assert night.arm == "off" and night.degrade_note
    message = _refused(conn, "has no single COMPLETE pipeline_runs row")
    assert night.degrade_note in message
    conn.close()


# --- the transaction contract (kind 2's 1o, for kind 3) ------------------------
def test_the_apply_rejects_a_caller_held_transaction(tmp_path) -> None:
    conn = fresh_db(tmp_path)
    build_w0(conn)
    add_unset_trade(conn)
    conn.commit()
    conn.execute("BEGIN")
    with pytest.raises(CallerHeldTransactionError):
        _apply(conn)
    conn.rollback()
    assert _row_count(conn) == 0 and _trade_keys(conn) == UNSET_KEYS
    conn.close()


def test_a_failure_after_the_trade_update_rolls_back_both(
        tmp_path, monkeypatch) -> None:
    import swing.data.repos.provenance_corrections as repo

    conn = fresh_db(tmp_path)
    build_w0(conn)
    add_unset_trade(conn)
    conn.commit()

    def boom(*_a, **_k):
        raise RuntimeError("insert failed after the trade UPDATE")

    monkeypatch.setattr(repo, "insert_provenance_correction", boom)
    with pytest.raises(RuntimeError):
        _apply(conn)
    assert not conn.in_transaction
    assert _row_count(conn) == 0 and _trade_keys(conn) == UNSET_KEYS
    conn.close()


# ---------------------------------------------------------------------------
# KIND DETECTION (`L-F12` = D; plan B2, unit U3). ONE flag,
# ``--cite-fire-candidate``, two kinds: the detecting entry points read the
# trade and its existing correction FIRST (a stored kind-2 or kind-3 row is
# answered by ITS kind), else DETECT -- all three keys unset -> kind 3,
# origin ``pipeline_watch_manual`` -> kind 2, anything else refused naming
# the shape found and the two admitted shapes. Every refusal after detection
# carries the detected kind as a prefix.
#
# PRE-FIX: ``preview_fire_correction`` / ``correct_fire_provenance`` did not
# exist, so every test below was RED by AttributeError. The roster's pre-fix
# column for S13/S14 -- what the pre-B fire surface, kind 2's
# ``correct_watch_fire_label``, answers on the same worlds -- is
# "eligibility (a)" (measured; executing ledger U3).
# ---------------------------------------------------------------------------
KIND2 = "watch_fire_relabel"
KIND3 = "watch_fire_fill_unset"
SHAPE_31 = "trade 31: origin manual_off_pipeline, label unset, candidate unset"
LINE_31 = f"detected kind: {KIND3} ({SHAPE_31})"
PREFIX_31 = f"detected kind {KIND3} ({SHAPE_31}): "
SHAPE_SG = (f"trade {SG_TRADE_ID}: origin pipeline_watch_manual, label set, "
            "candidate set")
# The refusal of a shape neither kind admits, after its shape prefix.
NEITHER = (
    "--cite-fire-candidate admits two shapes only -- origin "
    "pipeline_watch_manual (the watch_fire_relabel kind) and origin "
    "manual_off_pipeline with hypothesis_label and candidate_id both unset "
    "(the watch_fire_fill_unset kind) -- and this trade is neither. "
    "Nothing was written.")


def _detect_apply(conn, cited: object = MGNI_FIRE_ID, reason: object = REASON,
                  trade_id: object = TRADE_31, **kw):
    return cpc.correct_fire_provenance(
        conn, trade_id=trade_id, fire_candidate_id=cited, reason=reason, **kw)


def _detect_preview(conn, cited: object = MGNI_FIRE_ID,
                    reason: object = REASON, trade_id: object = TRADE_31, **kw):
    return cpc.preview_fire_correction(
        conn, trade_id=trade_id, fire_candidate_id=cited, reason=reason, **kw)


def _w0_31(tmp_path, name: str = "w") -> sqlite3.Connection:
    conn = fresh_db(tmp_path, name)
    build_w0(conn)
    add_unset_trade(conn)
    conn.commit()
    return conn


def _sg_world(tmp_path, name: str = "sg", **case) -> sqlite3.Connection:
    root = tmp_path / name
    root.mkdir()
    conn = ensure_schema(root / "swing.db", backup_dir=root / "bak")
    build_sg_case(conn, **case)
    conn.commit()
    return conn


def _all_rows(conn: sqlite3.Connection) -> list:
    return conn.execute(
        "SELECT * FROM provenance_corrections "
        "ORDER BY provenance_correction_id").fetchall()


def _detect_refused(conn, shape: str, **kw) -> str:
    """Both detecting entry points refuse with ONE message that starts with
    the shape found; the counterfactual: nothing written, keys unchanged."""
    before = _trade_keys(conn)
    messages = []
    for entry in (_detect_apply, _detect_preview):
        with pytest.raises(CohortProvenanceCorrectionError) as exc:
            entry(conn, **kw)
        messages.append(str(exc.value))
        assert _row_count(conn) == 0 and _trade_keys(conn) == before
        assert not conn.in_transaction
    assert messages[0] == messages[1]
    assert messages[0].startswith(f"detected kind none ({shape}): ")
    return messages[0]


# --- S1's deferred column: line 1 at the service ------------------------------
def test_s1_through_detection_line_1_names_kind_3_and_the_rest_is_kind_3s(
        tmp_path, monkeypatch) -> None:
    """S1 through the detecting entry points (U2 deferred it): the dry run's
    and the apply's first line is the detected kind and the shape it was
    read from (plan B2/B4; U5's CLI prints it). Everything else is kind 3's
    OWN answer: the preview, the result and every stored column equal the
    direct kind-3 functions' on a twin world, so detection adds the line and
    changes nothing else."""
    monkeypatch.setattr(cpc, "_APPLIED_AT_CLOCK", lambda: S12_APPLIED_AT)
    direct, detect = _w0_31(tmp_path, "direct"), _w0_31(tmp_path, "detect")
    preview = _detect_preview(detect)
    assert preview.detection.first_line == LINE_31
    assert preview.detection.correction_kind == KIND3
    assert preview.detection.already_applied is False
    assert replace(preview, detection=None) == _preview(direct)
    assert _row_count(detect) == 0 and _trade_keys(detect) == UNSET_KEYS
    assert not detect.in_transaction

    result = _detect_apply(detect)
    assert result.detection == preview.detection
    assert replace(result, detection=None) == _apply(direct)
    assert _all_rows(detect) == _all_rows(direct)
    assert len(_all_rows(detect)) == 1
    assert _trade_keys(detect) == _trade_keys(direct) == (
        AS_OF_LABEL, MGNI_FIRE_ID, "pipeline_watch_manual",
        "hypothesis_test_by_design")
    assert not detect.in_transaction
    direct.close()
    detect.close()


# --- S11's deferred column: a replay reads the STORED kind ---------------------
def test_s11_through_detection_a_replay_reads_the_stored_kind_not_the_shape(
        tmp_path) -> None:
    """After a kind-3 apply the trade has kind 2's SHAPE; the replay is
    answered from the STORED row (kind 3), never re-detected as kind 2 --
    which would refuse, kind 2's SELECT-first naming the kind-3 row."""
    conn = _w0_31(tmp_path)
    first = _detect_apply(conn)
    assert first.detection.first_line == LINE_31
    label, cid, origin, _intent = _trade_keys(conn)
    assert (origin, label is not None, cid is not None) == (
        "pipeline_watch_manual", True, True)          # kind 2's shape now
    stored = f"correction kind: {KIND3} (already applied)"
    again = _detect_apply(conn, reason=None)
    assert again.already_applied is True
    assert again.correction_id == first.correction_id
    assert again.correction_kind == KIND3
    assert again.detection.first_line == stored
    assert again.detection.stored_correction_id == first.correction_id
    preview = _detect_preview(conn, reason=None)
    assert preview.already_applied_correction_id == first.correction_id
    assert preview.correction_kind == KIND3
    assert preview.detection.first_line == stored
    # Another fire: kind 3's OWN refusal, behind the stored kind's prefix.
    with pytest.raises(CohortProvenanceCorrectionError) as exc:
        _detect_apply(conn, cited=MGNI_SKIP_ID)
    message = str(exc.value)
    assert message.startswith(
        f"correction kind {KIND3} (already applied): trade 31 already has "
        f"provenance correction {first.correction_id} (correction_kind "
        f"{KIND3}, ")
    assert message.endswith("Nothing was written.")
    assert _row_count(conn) == 1
    assert not conn.in_transaction
    conn.close()


# --- S12's deferred column: kind 2 through the detecting entry point ----------
def test_s12_through_detection_kind_2_is_unchanged_but_for_the_version(
        tmp_path, monkeypatch) -> None:
    """S12 through ``correct_fire_provenance``: correction 3's world is
    DETECTED as kind 2 and written byte-equal to the pre-arc row but for the
    stamped version, exactly as through kind 2's own apply."""
    result = _s12(tmp_path, monkeypatch, cpc.correct_fire_provenance)
    assert result.detection.first_line == f"detected kind: {KIND2} ({SHAPE_SG})"
    assert result.detection.already_applied is False


# --- S13: neither shape --------------------------------------------------------
@pytest.mark.parametrize("keys,shape", [
    (("pipeline_aplus", "A+ baseline (aplus)", MGNI_FIRE_ID),
     "trade 31: origin pipeline_aplus, label set, candidate set"),
    (("manual_off_pipeline", AS_OF_LABEL, None),
     "trade 31: origin manual_off_pipeline, label set, candidate unset"),
    (("manual_off_pipeline", None, MGNI_FIRE_ID),
     "trade 31: origin manual_off_pipeline, label unset, candidate set"),
], ids=["pipeline_aplus", "unset_origin_with_a_label",
        "unset_origin_with_a_candidate"])
def test_s13_neither_shape_is_refused_naming_the_shape_and_both_admitted(
        tmp_path, keys, shape) -> None:
    """``pipeline_aplus``, and ``manual_off_pipeline`` with a label (plus its
    twin, with a candidate): neither kind's shape. The two near neighbours of
    kind 3's shape are what a detection reading the origin alone, or one key
    alone, would route to kind 3."""
    conn = _w0_31(tmp_path)
    conn.execute(
        "UPDATE trades SET trade_origin = ?, hypothesis_label = ?, "
        "candidate_id = ? WHERE id = ?", (*keys, TRADE_31))
    conn.commit()
    message = _detect_refused(conn, shape)
    assert message == f"detected kind none ({shape}): {NEITHER}"
    conn.close()


# --- S14: the D106 shape -------------------------------------------------------
def test_s14_the_d106_shape_is_refused_not_kind_3s_and_not_kind_2s_origin(
        tmp_path) -> None:
    """A hyp-recs entry with a label and a candidate AFTER the fill (D106's
    later night attached; plan limitation 6 -- OUT of B): not kind 3's
    pre-state (its keys are set) and not kind 2's origin; the refusal names
    both admitted shapes."""
    conn = _w0_31(tmp_path)
    conn.execute(
        "UPDATE trades SET trade_origin = 'pipeline_watch_hyp_recs', "
        "hypothesis_label = ?, candidate_id = ? WHERE id = ?",
        (AS_OF_LABEL, MGNI_SKIP_ID, TRADE_31))
    conn.commit()
    session = conn.execute(
        "SELECT er.action_session_date FROM candidates c JOIN evaluation_runs "
        "er ON er.id = c.evaluation_run_id WHERE c.id = ?",
        (MGNI_SKIP_ID,)).fetchone()[0]
    assert session > D                    # the premise: after the fill
    message = _detect_refused(
        conn, "trade 31: origin pipeline_watch_hyp_recs, label set, "
        "candidate set")
    assert ("origin pipeline_watch_manual (the watch_fire_relabel kind)"
            in message)
    assert ("origin manual_off_pipeline with hypothesis_label and "
            "candidate_id both unset (the watch_fire_fill_unset kind)"
            in message)
    conn.close()


# --- the detection contract -----------------------------------------------------
@pytest.mark.parametrize("entry", ["apply", "preview"])
def test_a_refusal_after_detection_is_the_kinds_own_text_behind_the_prefix(
        tmp_path, entry) -> None:
    """Kind 3 (S5's world: a standard-intent trade) and kind 2 (correction
    3's world with a standard intent: eligibility (b)): through detection the
    message is the detected-kind prefix followed by the kind's OWN refusal,
    byte for byte."""
    kind3 = {"apply": (_apply, _detect_apply),
             "preview": (_preview, _detect_preview)}[entry]
    kind2 = {"apply": (cpc.correct_watch_fire_label, cpc.correct_fire_provenance),
             "preview": (cpc.preview_watch_fire_label,
                         cpc.preview_fire_correction)}[entry]
    messages = []
    for name, call in (("direct", kind3[0]), ("detect", kind3[1])):
        conn = fresh_db(tmp_path, f"k3-{name}")
        build_w0(conn)
        add_unset_trade(conn, entry_intent="standard")
        conn.commit()
        with pytest.raises(CohortProvenanceCorrectionError) as exc:
            call(conn)
        messages.append(str(exc.value))
        assert _row_count(conn) == 0
        conn.close()
    shape = "trade 31: origin manual_off_pipeline, label unset, candidate unset"
    assert messages[1] == f"detected kind {KIND3} ({shape}): {messages[0]}"
    assert "entry_intent is 'standard'" in messages[0]

    messages = []
    for name, call in (("direct", kind2[0]), ("detect", kind2[1])):
        conn = _sg_world(tmp_path, f"k2-{name}", entry_intent="standard")
        with pytest.raises(CohortProvenanceCorrectionError) as exc:
            call(conn, trade_id=SG_TRADE_ID,
                 fire_candidate_id=SG_FIRE_CANDIDATE_ID, reason=REASON)
        messages.append(str(exc.value))
        assert _row_count(conn) == 0
        conn.close()
    assert messages[1] == f"detected kind {KIND2} ({SHAPE_SG}): {messages[0]}"
    assert messages[0].startswith("eligibility (b): ")


def test_detection_reads_inside_the_ladders_own_transaction(
        tmp_path, monkeypatch) -> None:
    """The shape is read under the SAME transaction the kind's ladder runs in
    (the dry run's savepoint, the apply's BEGIN IMMEDIATE), so the kind
    detected is the kind the ladder sees: no window between them."""
    conn = _w0_31(tmp_path)
    seen = []
    real = cpc._detect_fire_correction

    def spy(c, **kw):
        seen.append(c.in_transaction)
        return real(c, **kw)

    monkeypatch.setattr(cpc, "_detect_fire_correction", spy)
    _detect_preview(conn)
    _detect_apply(conn)
    assert seen == [True, True]
    assert not conn.in_transaction
    conn.close()


def test_the_detecting_apply_rejects_a_caller_held_transaction(
        tmp_path) -> None:
    conn = _w0_31(tmp_path)
    conn.execute("BEGIN")
    with pytest.raises(CallerHeldTransactionError) as exc:
        _detect_apply(conn)
    assert "detected kind" not in str(exc.value)
    assert str(exc.value).endswith("Nothing was written.")
    conn.rollback()
    assert _row_count(conn) == 0 and _trade_keys(conn) == UNSET_KEYS
    conn.close()


def test_a_missing_trade_is_refused_before_anything_is_detected(
        tmp_path) -> None:
    conn = _w0_31(tmp_path)
    for entry in (_detect_apply, _detect_preview):
        with pytest.raises(CohortProvenanceCorrectionError) as exc:
            entry(conn, trade_id=999)
        assert str(exc.value) == "trade 999 not found. Nothing was written."
    assert not conn.in_transaction
    conn.close()


def test_a_stored_kind_1_row_is_refused_once_per_trade_not_as_neither_shape(
        tmp_path) -> None:
    """The existing-correction read comes first for EVERY kind
    (`L-CHARC-U3` item 4, E3 overturned). A trade already carrying a kind-1
    correction is NOT refused as "neither shape" -- true and useless: V1
    admits ONE correction per trade (``ux_provenance_corrections_trade``), so
    it is refused with the once-per-trade text, the stored row named, behind
    the stored kind's prefix. Before the ruling this read "detected kind
    none (<shape>): ..." (kind 1's applied shape is neither admitted
    shape). The request cites the SAME candidate the stored row cites, so
    the tail says so (E21, `L-CHARC-U6`); before E21 it read "-- not the
    watch fire candidate <the same id>", false on its face."""
    root = tmp_path / "cadl"
    root.mkdir()
    conn = ensure_schema(root / "swing.db", backup_dir=root / "bak")
    ids = build_cadl_case(conn)
    conn.commit()
    applied = cpc.correct_cohort_provenance(
        conn, trade_id=ids["trade_id"], cited_candidate_id=ids["candidate_id"],
        cited_recommendation_id=ids["daily_recommendation_id"], reason=REASON)
    stored = get_correction_for_trade(conn, ids["trade_id"])
    expected = (
        "correction kind fill_unset_provenance (already applied): "
        f"trade {ids['trade_id']} already has provenance correction "
        f"{applied.correction_id} (correction_kind fill_unset_provenance, "
        f"admission tier {stored.admission_tier}), which cites candidate "
        f"{ids['candidate_id']} and daily_recommendations row "
        f"{ids['daily_recommendation_id']} -- the same candidate this "
        "request cites. V1 records provenance ONCE per trade and "
        "there is no supersession path: re-deciding provenance is a "
        "different authority question. Nothing was written.")
    for entry in (cpc.correct_fire_provenance, cpc.preview_fire_correction):
        with pytest.raises(CohortProvenanceCorrectionError) as exc:
            entry(conn, trade_id=ids["trade_id"],
                  fire_candidate_id=ids["candidate_id"], reason=REASON)
        assert str(exc.value) == expected
        assert "detected kind none" not in str(exc.value)
        assert not conn.in_transaction
    assert _row_count(conn) == 1
    conn.close()


def test_e4_an_empty_string_label_is_set_and_refused_as_neither_shape(
        tmp_path) -> None:
    """E4 (`L-CHARC-U3` item 5), a DECISION, not an accident: "label set"
    means ``hypothesis_label IS NOT NULL`` -- the predicate the schema's
    unset pre-state arm uses -- so an EMPTY-STRING label is SET. A
    ``manual_off_pipeline`` trade carrying ``''`` is therefore not kind 3's
    unset shape and is refused as neither shape, naming "label set"."""
    conn = _w0_31(tmp_path)
    conn.execute("UPDATE trades SET hypothesis_label = '' WHERE id = ?",
                 (TRADE_31,))
    conn.commit()
    shape = "trade 31: origin manual_off_pipeline, label set, candidate unset"
    message = _detect_refused(conn, shape)
    assert message == f"detected kind none ({shape}): {NEITHER}"
    conn.close()


def test_the_prefix_keeps_the_refusal_class_and_passes_other_errors() -> None:
    """Kind 2's walk raises ``NoFireInWindowError`` (a subclass its callers
    may test for); through detection it stays that class, with the original
    chained. A non-refusal error is not a refusal and passes unprefixed."""
    detection = cpc.FireCorrectionDetection(
        trade_id=29, correction_kind=KIND2,
        trade_origin="pipeline_watch_manual", label_set=True,
        candidate_set=True)

    def no_fire():
        raise cpc.NoFireInWindowError("no fire. Nothing was written.")

    with pytest.raises(cpc.NoFireInWindowError) as exc:
        cpc._with_detected_kind(detection, no_fire)
    assert str(exc.value) == (
        f"detected kind {KIND2} (trade 29: origin pipeline_watch_manual, "
        "label set, candidate set): no fire. Nothing was written.")
    assert isinstance(exc.value.__cause__, cpc.NoFireInWindowError)

    def boom():
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError) as other:
        cpc._with_detected_kind(detection, boom)
    assert str(other.value) == "boom"


# ---------------------------------------------------------------------------
# D108 B3 -- the READER on a kind-3 row (R-D1..R-D3, C-10, C-15, C-16, C-18)
# ---------------------------------------------------------------------------
# Kind 3's ranking claim is the entry-night resolver's: the cited row IS the
# bounded watch fire ``resolve_entry_night(..., with_fire=True)`` reads at
# the FROZEN fill session (the row's ``entry_fill_session_date``, written from
# the authorization's fill session). The reader re-runs that ONE call; it
# never re-spells the bound (`L-B2`, `L-FOLLOW-6`).
def _read_31(conn: sqlite3.Connection):
    (report,) = cpc.read_provenance_corrections(conn, trade_id=TRADE_31)
    assert report.correction.correction_kind == KIND3
    return report


def _spy_resolver(monkeypatch) -> list:
    import swing.trades.origin as origin

    calls: list = []
    real = origin.resolve_entry_night

    def spy(*args, **kwargs):
        calls.append((args[1:], kwargs))
        return real(*args, **kwargs)

    monkeypatch.setattr(origin, "resolve_entry_night", spy)
    return calls


def test_r_d1_a_kind_3_row_reads_clean_and_the_resolver_was_re_run(
        tmp_path, monkeypatch) -> None:
    """R-D1: S1, then read -- no drift lines, AND the reader re-ran the
    resolver ONCE, at the frozen fill session, with the fire asked for (the
    caller-side obligation; a reader that skipped kind 3's ranking would also
    read clean)."""
    conn = _w0_31(tmp_path)
    _apply(conn)
    calls = _spy_resolver(monkeypatch)
    report = _read_31(conn)
    assert report.drift_lines == ()
    assert calls == [((), {"ticker": MGNI, "entry_date": D, "with_fire": True})]
    conn.close()


def test_r_d1_the_reader_reads_the_frozen_fill_session_not_todays_fill(
        tmp_path, monkeypatch) -> None:
    """The session is the one the correction FROZE: the fill moved to D+1
    after the apply is the anchor check's finding (CITATION ANCHOR DRIFT),
    and the fire re-derivation still reads D."""
    conn = _w0_31(tmp_path)
    _apply(conn)
    conn.execute("UPDATE fills SET fill_datetime = ? WHERE fill_id = 62",
                 (f"{D_PLUS_1}T16:00:00",))
    conn.commit()
    calls = _spy_resolver(monkeypatch)
    report = _read_31(conn)
    assert calls == [((), {"ticker": MGNI, "entry_date": D, "with_fire": True})]
    assert any(line.startswith(cpc.CITATION_ANCHOR_DRIFT)
               for line in report.drift_lines), report.drift_lines
    assert not any("entry-night resolver" in line
                   for line in report.drift_lines), report.drift_lines
    conn.close()


def test_r_d2_a_newer_narrow_fire_inside_the_bound_is_citation_drift(
        tmp_path) -> None:
    """R-D2: S1, then a NEWER narrow fire planted inside the bound (a second
    session-D run, created the evening before like every nightly run, its
    MGNI row the H2 fire's criteria). The resolver now names THAT row, so the
    citation is no longer the fire -- reported naming the new one."""
    conn = _w0_31(tmp_path)
    _apply(conn)
    add_run(conn, 220, D, run_ts="2026-12-09T19:00:00",
            finished="2026-12-09T19:05:00", pipeline_id=240)
    new_fire = add_row(conn, 220, "watch")
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D, with_fire=True)
    assert (night.arm, night.fire.row.candidate_id) == ("watch", new_fire)
    report = _read_31(conn)
    assert report.drift_lines == (
        f"{cpc.CITATION_DRIFT}: correction "
        f"{report.correction.provenance_correction_id} cited candidate "
        f"{MGNI_FIRE_ID} as the bounded watch fire the entry-night resolver "
        f"reads at the fill session {D}, and the resolver re-run today names "
        f"candidate {new_fire} (evaluation run 220, action session {D}, "
        f"{night.fire.keys.hypothesis_name}) as that fire.",)
    conn.close()


def test_r_d3_the_fires_pipeline_row_made_non_complete_is_unverifiable(
        tmp_path) -> None:
    """R-D3: S1, then the fire's pipeline row (run 232) made non-complete.
    No complete run is at or before D any more, so the resolver reads no
    fire (arm ``off``, no note): the claim cannot be decided, which is
    UNVERIFIABLE -- never clean, never drift."""
    conn = _w0_31(tmp_path)
    _apply(conn)
    conn.execute("UPDATE pipeline_runs SET state = 'failed' WHERE id = 232")
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D, with_fire=True)
    assert (night.arm, night.fire, night.degrade_note) == ("off", None, None)
    report = _read_31(conn)
    cid = report.correction.provenance_correction_id
    assert (
        f"{cpc.CITATION_ANCHOR_UNVERIFIABLE}: the entry-night resolver re-run "
        f"today for correction {cid} at its fill session {D} reads arm off "
        f"and no bounded watch fire, so whether candidate {MGNI_FIRE_ID} is "
        "still that fire cannot be decided."
    ) in report.drift_lines, report.drift_lines
    assert not any(line.startswith(f"{cpc.CITATION_DRIFT}: correction ")
                   for line in report.drift_lines)
    conn.close()


def test_r_d3_a_degrade_note_is_unverifiable_and_quotes_it(tmp_path) -> None:
    """R-D3's other branch: a NEWER session-D run with no complete pipeline
    row (R11's shape, on D) makes the walk refuse; the resolver turns that
    into its degrade note, and the reader quotes it."""
    conn = _w0_31(tmp_path)
    _apply(conn)
    add_run(conn, 220, D, run_ts="2026-12-09T19:00:00", complete=False)
    add_row(conn, 220, "skip")
    conn.commit()
    night = resolve_entry_night(conn, ticker=MGNI, entry_date=D, with_fire=True)
    assert night.fire is None and night.degrade_note
    report = _read_31(conn)
    cid = report.correction.provenance_correction_id
    assert report.drift_lines == (
        f"{cpc.CITATION_ANCHOR_UNVERIFIABLE}: the entry-night resolver re-run "
        f"today for correction {cid} at its fill session {D} reads arm "
        f"{night.arm} and no bounded watch fire ({night.degrade_note}), so "
        f"whether candidate {MGNI_FIRE_ID} is still that fire cannot be "
        "decided.",)
    conn.close()


def test_the_readers_bucket_and_origin_expectation_is_the_by_kind_maps(
        tmp_path, monkeypatch) -> None:
    """C-15: the expectation is read off ``PROVENANCE_CITED_BUCKET_BY_KIND``
    and ``PROVENANCE_APPLIED_ORIGIN_BY_KIND``, never a kind-1-vs-else
    branch kind 3 fell into by luck. Pinned by substitution: kind 3's
    entries swapped for kind 1's turn the SAME row into bucket and origin
    drift; the real maps read clean (R-D1). The pin SUBSTITUTES the
    bindings because kind 3's output was already right by luck before the
    change, so no behavioural test on the real maps can be red before it
    (E8, `L-CHARC-U4` E)."""
    conn = _w0_31(tmp_path)
    _apply(conn)
    monkeypatch.setattr(cpc, "PROVENANCE_CITED_BUCKET_BY_KIND", {
        **cpc.PROVENANCE_CITED_BUCKET_BY_KIND, KIND3: "aplus"})
    monkeypatch.setattr(cpc, "PROVENANCE_APPLIED_ORIGIN_BY_KIND", {
        **cpc.PROVENANCE_APPLIED_ORIGIN_BY_KIND, KIND3: "pipeline_aplus"})
    report = _read_31(conn)
    assert report.drift_lines == (
        f"{cpc.CITATION_DRIFT}: the origin RE-DERIVED from candidate "
        f"{MGNI_FIRE_ID} today is None, but this correction wrote "
        "'pipeline_watch_manual'.",
        f"{cpc.CITATION_DRIFT}: candidates.bucket was 'aplus' at correction "
        "time and is 'watch' now.")
    conn.close()


def test_the_readers_recommendation_dispatch_is_the_no_recommendation_set(
        tmp_path, monkeypatch) -> None:
    """C-18: whether a row's recommendation snapshot is compared is read off
    ``PROVENANCE_KINDS_CITING_NO_RECOMMENDATION``. Pinned by substitution:
    with kind 3 removed from the set the reader reaches for kind 3's NULL
    snapshot (and fails on it); with the real set it never does. The pin
    SUBSTITUTES the binding because kind 3's output was already right by
    luck before the change, so no behavioural test on the real set can be
    red before it (E8, `L-CHARC-U4` E)."""
    conn = _w0_31(tmp_path)
    _apply(conn)
    monkeypatch.setattr(cpc, "PROVENANCE_KINDS_CITING_NO_RECOMMENDATION",
                        frozenset({KIND2}))
    with pytest.raises(TypeError):
        cpc.read_provenance_corrections(conn, trade_id=TRADE_31)
    assert not conn.in_transaction
    conn.close()


def test_c10_the_once_per_trade_refusal_names_kind_3s_citation(
        tmp_path) -> None:
    """C-10: ``_existing_correction_refusal`` names kind 3's citation in its
    OWN words (three-way), not kind 2's by luck. Kind 3's own apply, and the
    detecting entry point with U3's E1 prefix composed in front. The tail
    names the candidate THIS REQUEST cites, without a kind beside it
    (`L-CHARC-U4` A: the kind is already the prefix's and the stored row's
    clause's; a third mention read as if the asked candidate had a kind)."""
    conn = _w0_31(tmp_path)
    first = _apply(conn)
    cid = first.correction_id
    body = (
        f"trade 31 already has provenance correction {cid} (correction_kind "
        f"{KIND3}, admission tier last_fire), which cites the bounded watch "
        f"fire candidate {MGNI_FIRE_ID} (read by the entry-night resolver at "
        f"the fill session {D}) and no daily_recommendations row -- not "
        f"candidate {MGNI_SKIP_ID}, which this request cites. V1 records "
        "provenance ONCE per trade and there is no supersession path: "
        "re-deciding provenance is a different authority question. "
        "Nothing was written.")
    with pytest.raises(CohortProvenanceCorrectionError) as own:
        _apply(conn, cited=MGNI_SKIP_ID)
    assert str(own.value) == body
    with pytest.raises(CohortProvenanceCorrectionError) as detected:
        _detect_apply(conn, cited=MGNI_SKIP_ID)
    assert str(detected.value) == (
        f"correction kind {KIND3} (already applied): {body}")
    assert _row_count(conn) == 1
    conn.close()
