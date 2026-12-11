"""D108 B2 -- kind 3, ``watch_fire_fill_unset`` (plan section 4 B2, roster 5.7).

An UNSET, by-design trade whose fill's entry night carries a bounded watch
fire is repaired to what package A's entry path records for a fill whose fire
the operator named: the fire's AS-OF label, the fire's candidate, and the
watch-manual origin (`L-B2`). WHICH fire, and whether the arm admits one, is
A's one definition, ``resolve_entry_night(..., with_fire=True)`` at the fill
session (`L-FOLLOW-6`); this module also holds the derivation pin's THIRD
closure root (`L-CHARC-B0F1`) and S12, kind 2 unchanged by B.

Every world is the live MGNI shape (``tests/trades/_d108_worlds.py``) or, for
S12, correction 3's (``build_sg_case``, trade 29's live shape).
"""
from __future__ import annotations

import hashlib

from swing.data.db import ensure_schema
from swing.trades import cohort_provenance_correction as cpc
from tests.trades._cohort_provenance_fixtures import (
    SG_FIRE_CANDIDATE_ID,
    SG_FIRE_LABEL,
    SG_TRADE_ID,
    build_sg_case,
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
    assert cpc.DERIVATION_RULE_VERSION == B_HEAD
    root = tmp_path / "sg"
    root.mkdir()
    conn = ensure_schema(root / "swing.db", backup_dir=root / "bak")
    build_sg_case(conn)
    conn.commit()
    monkeypatch.setattr(cpc, "_APPLIED_AT_CLOCK", lambda: S12_APPLIED_AT)
    result = cpc.correct_watch_fire_label(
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
