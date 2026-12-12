"""D108 B1 -- migration 0043: provenance_corrections gains a THIRD kind.

Plan `docs/superpowers/plans/2026-12-11-d108-fill-relative-last-word.md` B1
and roster 5.7, M1-M12 (M8's TEXT half is test 1m of the 0042 module,
extended in place; its BEHAVIOUR half is here). The kind-3 row
(`watch_fire_fill_unset`) has trade 31's shape: an UNSET by-design trade whose
entry was the bounded watch fire. It is built on trade 29's world with the
trade's cohort keys UNSET (``build_sg_case`` with the unset pre-state) by the
PRODUCTION derivation helpers (``watch_fire_payload``), never hand-written to
pass.

New model names are imported INSIDE the tests that read them, so the module
collects on the v42 tree and each test shows its own pre-fix verdict.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import re
import sqlite3
import sys
from pathlib import Path

import pytest

from swing.data.db import (
    EXPECTED_SCHEMA_VERSION,
    _current_version,
    ensure_schema,
    open_connection,
    run_migrations,
)
from tests.data._migration_text import head_create_statement
from tests.trades._cohort_provenance_fixtures import (
    SG_FIRE_CANDIDATE_ID,
    SG_TRADE_ID,
    build_sg_case,
    watch_fire_payload,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
MIG_DIR = REPO_ROOT / "swing" / "data" / "migrations"
M0042 = MIG_DIR / "0042_provenance_corrections_watch_fire_relabel.sql"
M0043 = MIG_DIR / "0043_provenance_corrections_watch_fire_fill_unset.sql"
CITATION = "trg_provenance_corrections_citation_graph"
APPEND_UPDATE = "trg_provenance_corrections_append_only_update"
KIND1 = "fill_unset_provenance"
KIND2 = "watch_fire_relabel"
KIND3 = "watch_fire_fill_unset"
KIND3_SENTENCE = "For correction_kind watch_fire_fill_unset (0043)"
WATCH_ORIGIN = "pipeline_watch_manual"
UNSET_ORIGIN = "manual_off_pipeline"
BY_DESIGN = "hypothesis_test_by_design"
THREE_FIELDS = ["trades.hypothesis_label", "trades.candidate_id",
                "trades.trade_origin"]
TWO_FIELDS = ["trades.hypothesis_label", "trades.candidate_id"]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _world(tmp_path: Path, name: str = "k3", *, version: int | None = None,
           **case) -> sqlite3.Connection:
    """Trade 29's world with the trade's cohort keys UNSET (trade 31's
    shape); ``version`` None is HEAD (``ensure_schema``)."""
    root = tmp_path / name
    root.mkdir(parents=True, exist_ok=True)
    if version is None:
        conn = ensure_schema(root / "swing.db", backup_dir=root / "bak")
    else:
        conn = open_connection(root / "swing.db")
        run_migrations(conn, target_version=version, backup_dir=root / "bak")
    shape = {"trade_origin": UNSET_ORIGIN, "hypothesis_label": None,
             "candidate_id": None}
    shape.update(case)
    build_sg_case(conn, **shape)
    conn.commit()
    return conn


def _kind3_payload(conn: sqlite3.Connection, *,
                   apply_trade_update: bool = True) -> dict:
    """The kind-3 row from the production helpers: the cited fire, its keys
    and snapshots are ``watch_fire_payload``'s; the pre envelope is the
    trade's own (unset); the applied envelope moves the origin to the
    watch-manual origin (never ``keys.trade_origin``, L-C2), and all three
    fields are corrected. With ``apply_trade_update`` the trade is first
    moved to the applied values through the production writer, as the
    service does (the citation trigger reads the trade at INSERT time)."""
    from swing.data.repos.trades import update_cohort_provenance

    payload = watch_fire_payload(conn, apply_trade_update=False,
                                 correction_kind=KIND3)
    label = json.loads(payload["applied_value_json"])["trades.hypothesis_label"]
    applied = {"trades.hypothesis_label": label,
               "trades.candidate_id": payload["cited_candidate_id"],
               "trades.trade_origin": WATCH_ORIGIN}
    payload.update(
        applied_value_json=json.dumps(applied, sort_keys=True),
        corrected_fields_json=json.dumps(THREE_FIELDS),
        correction_reason="D108 fixture: the unset by-design watch fire")
    if apply_trade_update:
        update_cohort_provenance(
            conn, trade_id=payload["trade_id"], hypothesis_label=label,
            candidate_id=payload["cited_candidate_id"],
            trade_origin=WATCH_ORIGIN)
    return payload


def _truthful_kind3(tmp_path: Path) -> dict:
    conn = _world(tmp_path, "payload_world")
    try:
        return _kind3_payload(conn, apply_trade_update=False)
    finally:
        conn.close()


def _truthful_kind2(tmp_path: Path) -> dict:
    root = tmp_path / "kind2_payload_world"
    root.mkdir(parents=True, exist_ok=True)
    conn = ensure_schema(root / "swing.db", backup_dir=root / "bak")
    try:
        build_sg_case(conn)
        conn.commit()
        return watch_fire_payload(conn, apply_trade_update=False)
    finally:
        conn.close()


def _kind1_row(tmp_path: Path) -> dict:
    """The Demand-C row for the CADL shape, from the production service."""
    from swing.trades.cohort_provenance_correction import (
        correct_cohort_provenance,
    )
    from tests.trades._cohort_provenance_fixtures import build_cadl_case

    root = tmp_path / "cadl_head"
    root.mkdir(parents=True, exist_ok=True)
    c = ensure_schema(root / "swing.db", backup_dir=root / "bak")
    try:
        ids = build_cadl_case(c)
        c.commit()
        correct_cohort_provenance(
            c, trade_id=ids["trade_id"], cited_candidate_id=ids["candidate_id"],
            cited_recommendation_id=ids["daily_recommendation_id"],
            reason="0043 fixture")
        cols = [r[1] for r in c.execute(
            "PRAGMA table_info(provenance_corrections)")]
        row = c.execute("SELECT * FROM provenance_corrections").fetchone()
        return dict(zip(cols, row, strict=True))
    finally:
        c.close()


def _apply(conn: sqlite3.Connection, payload: dict) -> None:
    """Move the trade to the payload's applied values (all three keys)."""
    from swing.data.repos.trades import update_cohort_provenance

    applied = json.loads(payload["applied_value_json"])
    update_cohort_provenance(
        conn, trade_id=payload["trade_id"],
        hypothesis_label=applied["trades.hypothesis_label"],
        candidate_id=applied["trades.candidate_id"],
        trade_origin=applied["trades.trade_origin"])


def _insert(conn: sqlite3.Connection, payload: dict) -> int:
    cur = conn.execute(
        f"INSERT INTO provenance_corrections ({', '.join(payload)}) "
        f"VALUES ({', '.join('?' * len(payload))})", tuple(payload.values()))
    return int(cur.lastrowid)


def _refusal(conn: sqlite3.Connection, payload: dict) -> str:
    with pytest.raises(sqlite3.IntegrityError) as exc:
        _insert(conn, payload)
    conn.rollback()
    return str(exc.value)


def _stored(conn: sqlite3.Connection, name: str) -> str:
    return conn.execute(
        "SELECT sql FROM sqlite_master WHERE name = ?", (name,)).fetchone()[0]


def _table_statement(path: Path = M0043) -> str:
    """A rebuild's CREATE TABLE, named ``provenance_corrections`` (it is
    created under the scratch name and RENAMEd, so the HEAD-statement helper,
    which matches the exact name, cannot find it)."""
    scratch = "provenance_corrections__" + path.name[:4]
    text = path.read_text(encoding="utf-8")
    start = text.index(f"CREATE TABLE {scratch} (")
    end = text.index("\n);\n", start) + len("\n)")
    return text[start:end].replace(scratch, "provenance_corrections", 1)


def _bare_table(statement: str | None = None) -> sqlite3.Connection:
    """The 0043 CREATE TABLE alone, in memory, FKs off, no triggers: the
    CHECKs are the only gate, so a CHECK test cannot pass on the trigger."""
    c = sqlite3.connect(":memory:")
    c.execute("PRAGMA foreign_keys = OFF")
    c.execute(statement if statement is not None else _table_statement())
    return c


def _env(raw: str, **changes) -> str:
    env = json.loads(raw)
    for key, value in changes.items():
        env["trades." + key] = value
    return json.dumps(env, sort_keys=True)


def _drop_key(raw: str, key: str) -> str:
    env = json.loads(raw)
    del env[key]
    return json.dumps(env, sort_keys=True)


def _plant_latch_link_on_the_fill(conn: sqlite3.Connection) -> None:
    """A latch link whose broker order is the one the fill's STORED reading
    names: the fill's own order resolves to a latch (the tier disjunct's
    absence-of-authority test). Planted RAW, FKs off -- the state is what
    is under test, not the latch writers (the 18-B.1 technique)."""
    order = conn.execute(
        "SELECT broker_order_id FROM fill_envelope_identity WHERE fill_id = 60"
    ).fetchone()[0]
    conn.commit()  # the pragma is a no-op inside an open transaction
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute(
        "INSERT INTO latch_order_mandate_links (validity_intent_id, "
        "place_intent_id, candidate_id, evaluation_run_id, ticker, "
        "detection_date, broker_order_id, freeze_tier, linked_at) VALUES "
        "(900001, 900002, ?, 193, 'SG', '2026-11-05', ?, "
        "'live_at_acceptance', '2026-11-05T12:00:00Z')",
        (SG_FIRE_CANDIDATE_ID, order))
    conn.commit()


# ---------------------------------------------------------------------------
# M1 -- a kind-3 row of the right shape is admitted (raw INSERT, HEAD)
# ---------------------------------------------------------------------------
def test_m1_a_kind_3_row_of_the_right_shape_is_admitted(tmp_path: Path) -> None:
    from swing.data.repos.provenance_corrections import (
        list_provenance_corrections,
    )

    conn = _world(tmp_path)
    try:
        payload = _kind3_payload(conn)
        new_id = _insert(conn, payload)
        conn.commit()
        row = conn.execute(
            "SELECT correction_kind, admission_tier, cited_candidate_id, "
            "cited_daily_recommendation_id, "
            "cited_recommendation_action_session_date, "
            "cited_recommendation_snapshot_json, pre_value_json, "
            "applied_value_json, corrected_fields_json "
            "FROM provenance_corrections WHERE provenance_correction_id = ?",
            (new_id,)).fetchone()
        trade = conn.execute(
            "SELECT trade_origin, hypothesis_label, candidate_id, entry_intent "
            "FROM trades WHERE id = ?", (SG_TRADE_ID,)).fetchone()
        hydrated = list_provenance_corrections(conn)
    finally:
        conn.close()
    assert row[:6] == (KIND3, "last_fire", SG_FIRE_CANDIDATE_ID, None, None,
                       None)
    assert json.loads(row[6]) == {"trades.hypothesis_label": None,
                                  "trades.candidate_id": None,
                                  "trades.trade_origin": UNSET_ORIGIN}
    applied = json.loads(row[7])
    assert applied["trades.trade_origin"] == WATCH_ORIGIN
    assert applied["trades.candidate_id"] == SG_FIRE_CANDIDATE_ID
    assert json.loads(row[8]) == THREE_FIELDS
    assert trade == (WATCH_ORIGIN, applied["trades.hypothesis_label"],
                     SG_FIRE_CANDIDATE_ID, BY_DESIGN)
    # the model twin hydrates what the table admitted (the persisted path)
    assert [(h.correction_kind, h.admission_tier) for h in hydrated] == [
        (KIND3, "last_fire")]


# ---------------------------------------------------------------------------
# M2 -- each kind-3 arm refuses its violation, by ITS CHECK (bare table)
# M12 -- the model twin refuses the same violation, naming it
# ---------------------------------------------------------------------------
def _violations(p: dict) -> dict[str, tuple[dict, str, str]]:
    """id -> (the broken row, the refusing CHECK's text, the model's
    message). Each changes ONE thing relative to the truthful row."""
    cited = p["cited_candidate_id"]
    cand = json.loads(p["cited_candidate_snapshot_json"])
    return {
        "pre_label_set": (
            dict(p, pre_value_json=_env(p["pre_value_json"],
                                        hypothesis_label="x")),
            "json_valid(pre_value_json)",
            r"pre_value_json\['trades.hypothesis_label'\] is 'x'; the "
            r"pre-state must be unset"),
        "pre_is_kind_2_shape": (
            dict(p, pre_value_json=_env(
                p["pre_value_json"], hypothesis_label="Broad-watch baseline",
                candidate_id=cited - 90, trade_origin=WATCH_ORIGIN)),
            "json_valid(pre_value_json)",
            r"pre_value_json\['trades.trade_origin'\] is "
            r"'pipeline_watch_manual'; the pre-state must be the UNSET"),
        "applied_origin_aplus": (
            dict(p, applied_value_json=_env(p["applied_value_json"],
                                            trade_origin="pipeline_aplus")),
            "json_valid(applied_value_json)",
            r"applied_value_json\['trades.trade_origin'\] is "
            r"'pipeline_aplus'; a watch_fire_fill_unset correction applies "
            r"the 'pipeline_watch_manual' origin"),
        "applied_origin_unchanged": (
            dict(p, applied_value_json=_env(p["applied_value_json"],
                                            trade_origin=UNSET_ORIGIN)),
            "json_valid(applied_value_json)",
            r"applied_value_json\['trades.trade_origin'\] is "
            r"'manual_off_pipeline'; a watch_fire_fill_unset correction"),
        "candidate_not_cited": (
            dict(p, applied_value_json=_env(p["applied_value_json"],
                                            candidate_id=cited + 1)),
            "json_valid(applied_value_json)",
            rf"applied_value_json\['trades.candidate_id'\] is {cited + 1} "
            rf"but this row CITES candidate {cited}"),
        "candidate_text": (
            dict(p, applied_value_json=_env(p["applied_value_json"],
                                            candidate_id=str(cited))),
            "json_valid(applied_value_json)",
            r"applied_value_json\['trades.candidate_id'\] must be an "
            r"integer"),
        "applied_label_blank": (
            dict(p, applied_value_json=_env(p["applied_value_json"],
                                            hypothesis_label="　 ")),
            "json_valid(applied_value_json)",
            r"applied_value_json\['trades.hypothesis_label'\] must be a "
            r"non-empty string"),
        "bucket_not_watch": (
            dict(p, cited_candidate_snapshot_json=json.dumps(
                dict(cand, bucket="aplus"), sort_keys=True)),
            "json_valid(cited_candidate_snapshot_json)",
            r"cited_candidate_snapshot_json\['bucket'\] is 'aplus' but this "
            r"row declares 'watch'"),
        "recommendation_id_present": (
            dict(p, cited_daily_recommendation_id=169),
            "cited_daily_recommendation_id IS NOT NULL",
            r"a watch_fire_fill_unset row cites no recommendation; it carries "
            r"\['cited_daily_recommendation_id'\]"),
        "recommendation_date_present": (
            dict(p, cited_recommendation_action_session_date="2026-11-05"),
            "cited_daily_recommendation_id IS NOT NULL",
            r"a watch_fire_fill_unset row cites no recommendation; it carries "
            r"\['cited_recommendation_action_session_date'\]"),
        "tier_not_last_fire": (
            dict(p, admission_tier="last_word"),
            "(correction_kind = 'fill_unset_provenance'",
            r"admission_tier 'last_word' does not admit a "
            r"'watch_fire_fill_unset' row"),
        "two_corrected_fields": (
            dict(p, corrected_fields_json=json.dumps(TWO_FIELDS)),
            "json_valid(corrected_fields_json)",
            r"corrected_fields_json must be exactly \['trades.hypothesis_label'"
            r", 'trades.candidate_id', 'trades.trade_origin'\] in order"),
    }


_VIOLATION_IDS = [
    "pre_label_set", "pre_is_kind_2_shape", "applied_origin_aplus",
    "applied_origin_unchanged", "candidate_not_cited", "candidate_text",
    "applied_label_blank", "bucket_not_watch", "recommendation_id_present",
    "recommendation_date_present", "tier_not_last_fire",
    "two_corrected_fields",
]


@pytest.fixture(scope="module")
def k3(tmp_path_factory: pytest.TempPathFactory) -> dict:
    """The truthful kind-3 row, derived ONCE for the CHECK and model cases
    (every case copies it; none mutates it)."""
    return _truthful_kind3(tmp_path_factory.mktemp("k3"))


def test_m2_the_truthful_kind_3_row_satisfies_every_check(k3: dict) -> None:
    c = _bare_table()
    try:
        _insert(c, k3)
    finally:
        c.close()


@pytest.mark.parametrize("vid", _VIOLATION_IDS)
def test_m2_each_kind_3_arm_refuses_its_violation_by_its_check(
        k3: dict, vid: str) -> None:
    broken, check_text, _ = _violations(k3)[vid]
    c = _bare_table()
    try:
        with pytest.raises(sqlite3.IntegrityError) as exc:
            _insert(c, broken)
    finally:
        c.close()
    msg = str(exc.value)
    assert msg.startswith("CHECK constraint failed"), msg
    assert check_text in msg, (vid, msg[:300])


def test_m12_the_truthful_kind_3_row_constructs(k3: dict) -> None:
    from swing.data.models import ProvenanceCorrection

    row = ProvenanceCorrection(provenance_correction_id=None, **k3)
    assert row.correction_kind == KIND3


@pytest.mark.parametrize("vid", _VIOLATION_IDS)
def test_m12_the_model_twin_refuses_each_violation_naming_it(
        k3: dict, vid: str) -> None:
    from swing.data.models import ProvenanceCorrection

    broken, _, message = _violations(k3)[vid]
    with pytest.raises(ValueError, match=message):
        ProvenanceCorrection(provenance_correction_id=None, **broken)


# ---------------------------------------------------------------------------
# M3 -- the citation trigger's kind-3 graph (full HEAD database)
# ---------------------------------------------------------------------------
def _m3_world(tmp_path: Path, case: str) -> tuple[sqlite3.Connection, dict]:
    if case == "not_by_design":
        conn = _world(tmp_path, case, entry_intent="standard")
        return conn, _kind3_payload(conn)
    if case == "cited_not_watch":
        payload = _truthful_kind3(tmp_path)
        conn = _world(tmp_path, case,
                      buckets={SG_FIRE_CANDIDATE_ID: "aplus"})
        _apply(conn, payload)
        return conn, payload
    conn = _world(tmp_path, case)
    payload = _kind3_payload(conn, apply_trade_update=False)
    applied = json.loads(payload["applied_value_json"])
    label, cid = applied["trades.hypothesis_label"], applied["trades.candidate_id"]
    if case == "origin_not_watch_manual":
        conn.execute("UPDATE trades SET hypothesis_label = ?, candidate_id = ? "
                     "WHERE id = ?", (label, cid, SG_TRADE_ID))
    elif case == "label_not_applied":
        conn.execute("UPDATE trades SET hypothesis_label = 'x', "
                     "candidate_id = ?, trade_origin = ? WHERE id = ?",
                     (cid, WATCH_ORIGIN, SG_TRADE_ID))
    elif case == "candidate_not_applied":
        conn.execute("UPDATE trades SET hypothesis_label = ?, "
                     "candidate_id = NULL, trade_origin = ? WHERE id = ?",
                     (label, WATCH_ORIGIN, SG_TRADE_ID))
    elif case == "keys_not_applied":
        pass
    elif case == "latched_fill":
        _apply(conn, payload)
        _plant_latch_link_on_the_fill(conn)
    elif case == "malformed_applied_json":
        _apply(conn, payload)
        payload = dict(payload, applied_value_json="{not json")
    else:  # pragma: no cover - a typo in the parametrize list
        raise AssertionError(case)
    return conn, payload


@pytest.mark.parametrize("case", [
    "origin_not_watch_manual", "not_by_design", "keys_not_applied",
    "label_not_applied", "candidate_not_applied", "latched_fill",
    "malformed_applied_json", "cited_not_watch",
])
def test_m3_the_citation_trigger_refuses_a_kind_3_row_off_its_graph(
        tmp_path: Path, case: str) -> None:
    conn, payload = _m3_world(tmp_path, case)
    try:
        msg = _refusal(conn, payload)
    finally:
        conn.close()
    assert KIND3_SENTENCE in msg, msg[:200]
    assert "CHECK" not in msg
    assert "malformed JSON" not in msg


# ---------------------------------------------------------------------------
# M4 -- a missing key is refused; the COALESCE wraps are load-bearing
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(("column", "key"), [
    ("applied_value_json", "trades.hypothesis_label"),
    ("pre_value_json", "trades.candidate_id"),
])
def test_m4_a_kind_3_envelope_missing_a_key_is_refused(
        tmp_path: Path, column: str, key: str) -> None:
    payload = _truthful_kind3(tmp_path)
    broken = dict(payload, **{column: _drop_key(payload[column], key)})
    c = _bare_table()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            _insert(c, broken)
    finally:
        c.close()
    conn = _world(tmp_path, f"full_{column}")
    try:
        _apply(conn, payload)
        _refusal(conn, broken)
    finally:
        conn.close()


@pytest.mark.parametrize(("column", "key", "arm_head", "arm_tail"), [
    ("applied_value_json", "trades.hypothesis_label",
     "WHEN 'watch_fire_fill_unset' THEN\n"
     "           CASE WHEN json_valid(applied_value_json) THEN COALESCE(",
     "= 'pipeline_watch_manual', 0)"),
    ("pre_value_json", "trades.candidate_id",
     "WHEN 'watch_fire_fill_unset' THEN\n"
     "           CASE WHEN json_valid(pre_value_json) THEN COALESCE(",
     "= 'null', 0)"),
])
def test_m4_the_kind_3_check_coalesce_is_load_bearing(
        tmp_path: Path, column: str, key: str, arm_head: str,
        arm_tail: str) -> None:
    """Mutation: the kind-3 arm written BARE accepts the row (a NULL CHECK
    passes); the shipped arm refuses it."""
    payload = _truthful_kind3(tmp_path)
    broken = dict(payload, **{column: _drop_key(payload[column], key)})
    statement = _table_statement()
    assert statement.count(arm_head) == 1
    start = statement.index(arm_head)
    end = statement.index(arm_tail, start) + len(arm_tail)
    arm = statement[start:end]
    bare = arm.replace("THEN COALESCE(", "THEN (", 1)[: -len(", 0)")] + ")"
    mutated = statement.replace(arm, bare, 1)
    assert mutated != statement
    c = _bare_table(mutated)
    try:
        _insert(c, broken)  # ACCEPTED: fail-open
    finally:
        c.close()


def test_m4_every_kind_3_clause_sits_inside_the_when_not_coalesce_wrap(
        tmp_path: Path) -> None:
    c = ensure_schema(tmp_path / "d.db")
    try:
        sql = _stored(c, CITATION)
    finally:
        c.close()
    opener = "FOR EACH ROW WHEN NOT COALESCE(("
    closer = "\n), 0)\nBEGIN"
    assert sql.count(opener) == 1
    assert sql.count(closer) == 1
    lo, hi = sql.index(opener), sql.index(closer)
    for fragment in (f"WHEN '{KIND3}' THEN 'watch'",
                     f"WHEN '{KIND3}' THEN COALESCE((",
                     f"(NEW.correction_kind = '{KIND3}'"):
        assert sql.count(fragment) == 1, fragment
        assert lo < sql.index(fragment) < hi, fragment


# ---------------------------------------------------------------------------
# M5 -- the BEFORE INSERT barrier holds on v42 and on v43
# ---------------------------------------------------------------------------
_CONFLICTS = ("INSERT OR REPLACE", "REPLACE", "INSERT OR IGNORE")


def _assert_unreplaceable(conn: sqlite3.Connection, payload: dict,
                          first: int) -> None:
    for verb in _CONFLICTS:
        with pytest.raises(sqlite3.IntegrityError, match="trg_pc_no_replace"):
            conn.execute(
                f"{verb} INTO provenance_corrections ({', '.join(payload)}) "
                f"VALUES ({', '.join('?' * len(payload))})",
                tuple(payload.values()))
        conn.rollback()
    with pytest.raises(sqlite3.IntegrityError, match="trg_pc_no_replace"):
        conn.execute(
            f"INSERT INTO provenance_corrections ({', '.join(payload)}) "
            f"VALUES ({', '.join('?' * len(payload))}) ON CONFLICT DO NOTHING",
            tuple(payload.values()))
    conn.rollback()
    rows = conn.execute(
        "SELECT provenance_correction_id FROM provenance_corrections").fetchall()
    assert rows == [(first,)]


@pytest.mark.parametrize("version", [42, None], ids=["v42", "head"])
def test_m5_a_conflicting_insert_cannot_replace_row_3_s_shape(
        tmp_path: Path, version: int | None) -> None:
    root = tmp_path / f"m5_{version}"
    root.mkdir()
    if version is None:
        conn = ensure_schema(root / "swing.db", backup_dir=root / "bak")
    else:
        conn = open_connection(root / "swing.db")
        run_migrations(conn, target_version=version, backup_dir=root / "bak")
    try:
        build_sg_case(conn)
        payload = watch_fire_payload(conn)  # row 3's kind-2 shape
        first = _insert(conn, payload)
        conn.commit()
        _assert_unreplaceable(conn, payload, first)
    finally:
        conn.close()


def test_m5_a_conflicting_insert_cannot_replace_a_kind_3_row(
        tmp_path: Path) -> None:
    conn = _world(tmp_path)
    try:
        payload = _kind3_payload(conn)
        first = _insert(conn, payload)
        conn.commit()
        _assert_unreplaceable(conn, payload, first)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# M6 -- kinds 1 and 2 VERBATIM; every other leg unchanged
# ---------------------------------------------------------------------------
_OUTER_WHEN = re.compile(r"\n           (?=WHEN '[a-z_]+' THEN)")
_OUTER_END = "\n           ELSE 0 END)"


def _table_case_arms(statement: str) -> list[dict[str, str]]:
    """Every `CHECK (CASE correction_kind` CHECK of the table, as
    {kind: its arm, byte for byte}, in declaration order."""
    out = []
    pos = 0
    while True:
        start = statement.find("CHECK (CASE correction_kind\n", pos)
        if start < 0:
            return out
        end = statement.index(_OUTER_END, start)
        parts = _OUTER_WHEN.split(statement[start:end])[1:]
        out.append({re.match(r"WHEN '([a-z_]+)'", p).group(1): p for p in parts})
        pos = end


def _rec_case_arms(trigger: str) -> dict[str, str]:
    start = trigger.index("AND COALESCE(CASE NEW.correction_kind\n")
    end = trigger.index("\n        ELSE 0 END, 0)", start)
    parts = re.split(r"\n        (?=WHEN '[a-z_]+' THEN)", trigger[start:end])[1:]
    return {re.match(r"WHEN '([a-z_]+)'", p).group(1): p for p in parts}


def _tier_block(trigger: str) -> str:
    start = trigger.index("-- ===================== 22-A: THE TIER")
    end = trigger.index("\n    ), 0)\n), 0)\nBEGIN", start)
    return trigger[start:end]


_KIND3_DISJUNCT = re.compile(
    r"\n        OR\n(?:        --[^\n]*\n)*"
    r"        \(NEW\.correction_kind = 'watch_fire_fill_unset'.*\Z", re.S)


def test_m6_the_kind_1_and_kind_2_arms_are_byte_equal_in_0042_and_0043() -> None:
    t42, t43 = _table_statement(M0042), _table_statement(M0043)
    arms42, arms43 = _table_case_arms(t42), _table_case_arms(t43)
    assert len(arms42) == len(arms43) == 5  # four value CASEs + presence
    for a42, a43 in zip(arms42, arms43, strict=True):
        assert set(a42) == {KIND1, KIND2}
        assert set(a43) == {KIND1, KIND2, KIND3}
        assert a43[KIND1] == a42[KIND1]
        assert a43[KIND2] == a42[KIND2]
    from tests.data._migration_text import create_statement_in

    c42 = create_statement_in(M0042, CITATION)
    c43 = create_statement_in(M0043, CITATION)
    r42, r43 = _rec_case_arms(c42), _rec_case_arms(c43)
    assert set(r42) == {KIND1, KIND2} and set(r43) == {KIND1, KIND2, KIND3}
    assert r43[KIND1] == r42[KIND1] and r43[KIND2] == r42[KIND2]
    for line in ("WHEN 'fill_unset_provenance' THEN 'aplus'\n",
                 "WHEN 'watch_fire_relabel'    THEN 'watch'\n"):
        assert c42.count(line) == c43.count(line) == 1
    # the tier block: 0043's minus the FOURTH disjunct IS 0042's, byte for
    # byte -- kind 2's last_fire disjunct included (L-ENC-IC8)
    block42, block43 = _tier_block(c42), _tier_block(c43)
    assert _KIND3_DISJUNCT.search(block43) is not None
    assert _KIND3_DISJUNCT.sub("", block43) == block42


def _norm(sql: str) -> str:
    return " ".join(re.sub(r"--[^\n]*", "", sql).split())


def _without_kind_3_table(t43: str) -> str:
    out = t43.replace(", 'watch_fire_fill_unset'))", "))", 1)
    out = re.sub(r"\n           WHEN 'watch_fire_fill_unset' THEN\n.*?"
                 r"(?=\n           ELSE 0 END\))", "", out, flags=re.S)
    return out.replace(
        "\n        OR (correction_kind = 'watch_fire_fill_unset'\n"
        "            AND admission_tier = 'last_fire')", "", 1)


def _without_kind_3_trigger(c43: str) -> str:
    out = c43.replace(
        "\n                                WHEN 'watch_fire_fill_unset' THEN "
        "'watch'", "", 1)
    out = re.sub(r"\n(?:        --[^\n]*\n)*        WHEN 'watch_fire_fill_unset'"
                 r" THEN COALESCE\(\(.*?(?=\n        ELSE 0 END, 0\))", "", out,
                 count=1, flags=re.S)
    block = _tier_block(out)
    out = out.replace(block, _KIND3_DISJUNCT.sub("", block), 1)
    return re.sub(r" For correction_kind watch_fire_fill_unset \(0043\)[^']*",
                  "", out, count=1)


def test_m6_every_other_leg_is_unchanged() -> None:
    """0043 minus its kind-3 edits is 0042, comments aside: an edit the
    header does not list fails here."""
    from tests.data._migration_text import create_statement_in

    t42, t43 = _table_statement(M0042), _table_statement(M0043)
    assert _norm(_without_kind_3_table(t43)) == _norm(t42)
    c42 = create_statement_in(M0042, CITATION)
    c43 = create_statement_in(M0043, CITATION)
    assert _norm(_without_kind_3_trigger(c43)) == _norm(c42)
    # the update trigger, both indexes and both other triggers: VERBATIM
    for name in (APPEND_UPDATE, "ux_provenance_corrections_trade",
                 "ix_provenance_corrections_cited_candidate",
                 "trg_provenance_corrections_append_only_delete",
                 "trg_pc_no_replace"):
        assert create_statement_in(M0043, name) == create_statement_in(
            M0042, name), name


# ---------------------------------------------------------------------------
# M7 -- rows 1-3 (kinds 1, 1, 2) carried byte-equal across the rebuild
# ---------------------------------------------------------------------------
def _tier2_row(tmp_path: Path, conn: sqlite3.Connection, ids: dict) -> dict:
    from tests._tier2_world_22a2 import (
        T25_ORDER_ID,
        base_last_word_payload,
        load_seventh_blob,
        tier2_probe_blob,
    )

    payload = copy.deepcopy(base_last_word_payload(tmp_path))
    payload.update(
        provenance_correction_id=2,
        admission_tier="latch_ladder_tier2",
        cited_latch_link_id=ids["link_id"],
        cited_latch_validity_intent_id=ids["validity_id"],
        cited_latch_place_intent_id=ids["place_id"],
        cited_latch_broker_order_id=T25_ORDER_ID,
        cited_latch_probe_json=json.dumps(tier2_probe_blob(conn, ids)),
        cited_frozen_value_evidence_json=json.dumps(
            load_seventh_blob(conn, applied_at=payload["applied_at"])))
    return payload


def test_m7_rows_1_to_3_are_carried_byte_equal(tmp_path: Path) -> None:
    from tests._22i_guard_seam import guards_dropped
    from tests._tier2_world_22a2 import build_pre_barrier_world

    row1 = dict(_kind1_row(tmp_path), provenance_correction_id=1)
    row3 = dict(_truthful_kind2(tmp_path), provenance_correction_id=3)
    conn, ids = build_pre_barrier_world(tmp_path, "m7", target_version=42)
    try:
        assert _current_version(conn) == 42
        _insert(conn, _tier2_row(tmp_path, conn, ids))  # through the trigger
        conn.commit()
        # rows 1 and 3 belong to other worlds: planted RAW, FKs off and the
        # citation trigger set aside (the CHECKs still apply) -- the
        # migration's COPY is under test, not their citation graphs
        conn.execute("PRAGMA foreign_keys = OFF")
        with guards_dropped(conn, CITATION):
            _insert(conn, row1)
            _insert(conn, row3)
        conn.execute("UPDATE sqlite_sequence SET seq = 7 "
                     "WHERE name = 'provenance_corrections'")
        conn.commit()
        cols = [r[1] for r in conn.execute(
            "PRAGMA table_info(provenance_corrections)")]
        probe = ("SELECT " + ", ".join(f"quote({c}), typeof({c})" for c in cols)
                 + " FROM provenance_corrections ORDER BY provenance_correction_id")
        before = conn.execute(probe).fetchall()
        run_migrations(conn, target_version=43, backup_dir=tmp_path / "m7bak")
        assert _current_version(conn) == 43
        after_cols = [r[1] for r in conn.execute(
            "PRAGMA table_info(provenance_corrections)")]
        after = conn.execute(probe).fetchall()
        kinds = conn.execute(
            "SELECT correction_kind, admission_tier FROM provenance_corrections "
            "ORDER BY provenance_correction_id").fetchall()
        seq = conn.execute("SELECT seq FROM sqlite_sequence "
                           "WHERE name = 'provenance_corrections'").fetchall()
    finally:
        conn.close()
    assert after_cols == cols
    assert after == before
    assert len(after) == 3
    assert kinds == [(KIND1, "last_word"), (KIND1, "latch_ladder_tier2"),
                     (KIND2, "last_fire")]
    assert seq == [(7,)]


# ---------------------------------------------------------------------------
# M8 (BEHAVIOUR) -- the table and the model accept the SAME set, per kind
# ---------------------------------------------------------------------------
# The probe axes (plan M8): unset vs set pre-state, each origin, empty and
# whitespace-only label, integer vs text candidate, candidate == / != cited.
_ORIGINS = ("pipeline_aplus", WATCH_ORIGIN, UNSET_ORIGIN)
_LABELS = {"valid": None, "null": None, "empty": "", "space": " ",
           "tab": "\t", "ideographic": "　", "padded": " x "}
_CANDS = ("cited", "cited_text", "cited_real", "other", "null")

# KIND 1'S TWO PINNED CELLS -- U1-F1, ruled OPTION A by CHARC (executing
# ledger `L-CHARC-U1F1`): the matrix pins exactly these two kind-1
# divergences, production unchanged, and both are BANKED on register row D65.
# Kind 1's applied arm and its model twin have disagreed on them SINCE 0036
# (0036's arm is carried VERBATIM through 0039, 0042 and 0043; the kind-1
# arms are not D108's to change). Each cell is pinned with its probes, its
# DIRECTION -- (table accepts, model accepts) -- and its reason, so a new
# divergence, a fixed one or a flipped one turns M8 red.
_KIND1_PINNED_CELLS: dict[str, tuple[frozenset, tuple[bool, bool], str]] = {
    "a spaces-only applied label": (
        frozenset({("applied_value_json", "pipeline_aplus", "space", c)
                   for c in ("cited", "cited_real")}),
        (False, True),
        "Since 0036 the TABLE REFUSES it: its `length(trim(label)) > 0` "
        "strips the spaces, so the label reads empty. The MODEL ACCEPTS it: "
        "kind 1's twin tests emptiness only (`not env[key]`), and a string "
        "of spaces is not empty. The model admits what no stored row can "
        "carry."),
    "a numeric-text applied candidate equal to the cited id": (
        frozenset({("applied_value_json", "pipeline_aplus", lab, "cited_text")
                   for lab in ("valid", "tab", "ideographic", "padded")}),
        (True, False),
        "Since 0036 the TABLE ACCEPTS it: INTEGER affinity makes "
        "`json_extract(applied, candidate) = cited_candidate_id` true for "
        "the text '15901'. The MODEL REFUSES it: `env[candidate] != "
        "required_candidate_id` compares a str with an int. A row the table "
        "admits and the supported reader cannot hydrate; closing it needs a "
        "kind-1 SQL arm change, a migration, which is not D108's (D65)."),
}


def _probe_envelopes(base_label: str, cited: int):
    cands = {"cited": cited, "cited_text": str(cited),
             "cited_real": float(cited), "other": cited + 1, "null": None}
    for origin in _ORIGINS:
        for lkey, label in _LABELS.items():
            label = base_label if lkey == "valid" else label
            for ckey in _CANDS:
                yield (origin, lkey, ckey), {
                    "trades.hypothesis_label": label,
                    "trades.candidate_id": cands[ckey],
                    "trades.trade_origin": origin}


def test_m8_the_table_and_the_model_agree_except_two_pinned_kind_1_cells(
        tmp_path: Path) -> None:
    """M8's BEHAVIOUR half, and what it asserts is AGREEMENT EXCEPT THE TWO
    PINNED KIND-1 CELLS (``_KIND1_PINNED_CELLS``; U1-F1, `L-CHARC-U1F1`).
    Every probe envelope runs, per kind, through the bare 0043 table and
    ``ProvenanceCorrection.__post_init__``: kinds 2 and 3 agree on every
    probe; kind 1 agrees on every probe except those two cells, each held to
    its measured direction (which side accepts, which refuses, since 0036).
    It is NOT a claim that kind 1 agrees."""
    from swing.data.models import ProvenanceCorrection

    bases = {
        KIND1: dict(_kind1_row(tmp_path), provenance_correction_id=None),
        KIND2: dict(_truthful_kind2(tmp_path), provenance_correction_id=None),
        KIND3: dict(_truthful_kind3(tmp_path), provenance_correction_id=None),
    }
    divergences: dict[str, dict] = {k: {} for k in bases}
    probed = 0
    for kind, base in bases.items():
        assert base["correction_kind"] == kind
        cited = base["cited_candidate_id"]
        base_label = json.loads(
            base["applied_value_json"])["trades.hypothesis_label"]
        c = _bare_table()
        try:
            for column in ("applied_value_json", "pre_value_json"):
                for key, env in _probe_envelopes(base_label, cited):
                    row = dict(base, **{column: json.dumps(env, sort_keys=True)})
                    try:
                        _insert(c, row)
                        sql_ok = True
                    except sqlite3.IntegrityError:
                        sql_ok = False
                    c.rollback()
                    try:
                        ProvenanceCorrection(**row)
                        model_ok = True
                    except ValueError:
                        model_ok = False
                    probed += 1
                    if sql_ok != model_ok:
                        divergences[kind][(column, *key)] = (sql_ok, model_ok)
        finally:
            c.close()
    assert probed == 3 * 2 * len(_ORIGINS) * len(_LABELS) * len(_CANDS)
    assert divergences[KIND2] == {}
    assert divergences[KIND3] == {}
    assert len(_KIND1_PINNED_CELLS) == 2
    pinned = {probe: direction
              for probes, direction, reason in _KIND1_PINNED_CELLS.values()
              for probe in probes}
    assert sum(len(p) for p, _d, _r in _KIND1_PINNED_CELLS.values()) == len(
        pinned)                                  # the two cells are disjoint
    assert all(reason.startswith("Since 0036 the TABLE ")
               for _p, _d, reason in _KIND1_PINNED_CELLS.values())
    assert divergences[KIND1] == pinned


# ---------------------------------------------------------------------------
# M9 -- the v42 -> v43 manifest diff: two changed objects, nothing missing
# ---------------------------------------------------------------------------
def _manifest_module():
    path = REPO_ROOT / "scripts" / "schema_manifest.py"
    spec = importlib.util.spec_from_file_location("_d108_schema_manifest", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("_d108_schema_manifest", mod)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def test_m9_the_v42_to_v43_manifest_diff_is_the_two_rebuilt_objects(
        tmp_path: Path) -> None:
    sm = _manifest_module()
    manifests = {}
    for version in (42, 43):
        root = tmp_path / f"v{version}"
        root.mkdir()
        c = open_connection(root / "swing.db")
        try:
            run_migrations(c, target_version=version, backup_dir=root / "bak")
            manifests[version] = sm.read_manifest(c)
        finally:
            c.close()
    diff = sm.compare(manifests[42], manifests[43])
    assert diff.missing == frozenset()
    assert diff.unexpected == frozenset()
    assert diff.changed == frozenset({
        ("table", "provenance_corrections"),
        ("trigger", CITATION),
    })


# ---------------------------------------------------------------------------
# M10 -- the backup gate: v42 -> 43 writes the pre-d108 image FIRST
# ---------------------------------------------------------------------------
def test_m10_the_pre_d108_image_is_written_for_v42_and_not_for_v41(
        tmp_path: Path) -> None:
    db = tmp_path / "swing.db"
    c = open_connection(db)
    try:
        run_migrations(c, target_version=41, backup_dir=tmp_path / "b41")
        run_migrations(c, target_version=42, backup_dir=tmp_path / "b42")
        assert not list((tmp_path / "b42").glob("swing-pre-d108-migration-*Z.db"))
        run_migrations(c, target_version=43, backup_dir=tmp_path / "b43")
        assert _current_version(c) == 43
    finally:
        c.close()
    images = list((tmp_path / "b43").glob("swing-pre-d108-migration-*Z.db"))
    assert len(images) == 1
    # the image is the PRE state, read with plain sqlite3 (never ensure_schema)
    img = sqlite3.connect(f"file:{images[0].as_posix()}?mode=ro", uri=True)
    try:
        assert img.execute("SELECT version FROM schema_version").fetchone() == (42,)
    finally:
        img.close()


# ---------------------------------------------------------------------------
# M11 -- the head version
# ---------------------------------------------------------------------------
def test_expected_schema_version_is_head() -> None:
    assert EXPECTED_SCHEMA_VERSION == 44
    migrations = sorted(MIG_DIR.glob("[0-9][0-9][0-9][0-9]_*.sql"))
    # the HEAD claim moved to 0044's module (A22) when the H2 amendment
    # landed; 0043's own-text assertions below are unchanged
    assert M0043 in migrations
    text = M0043.read_text(encoding="utf-8")
    assert text.rstrip().endswith(
        "UPDATE schema_version SET version = 43;\n\nCOMMIT;")
    flat = " ".join(text.replace("--", " ").split())
    assert ('BackupGateSpec(42, "d108", '
            'PHASE22_D108_PRE_MIGRATION_EXPECTED_TABLES, '
            '"_d108_backup_gate", "pre-d108")') in flat
    # the two rebuilt triggers' HEAD definitions are this migration's
    for name in (CITATION, APPEND_UPDATE):
        assert head_create_statement(name)[0] == M0043, name
