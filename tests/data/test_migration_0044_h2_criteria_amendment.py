"""Migration 0044 - the H2 decision-criteria amendment (V2.1 section VII.F).

Governance amendment to a PRE-REGISTERED decision rule (hypothesis_registry
id 2, ``Near-A+ defensible: extension test``). The governance record is RD's
demand ``docs/rd-demand-h2-criteria-amendment.md`` at ``d97d514b`` (the ONLY
source of the text), CHARC's brief
``docs/phase22-h2-criteria-amendment-commissioning-brief.md`` and the plan
ledger ``docs/superpowers/plans/2026-12-12-h2-criteria-amendment.plan-ledger.md``
(rulings L-RD-R0, L-CHARC-R0, L-RD-PLAN, L-CHARC-PLAN).

THE REFERENT IS THE HASH. The stored criterion is 886 bytes, pure ASCII,
sha256 48c9e4b7...d23a2241, read back from the migrated DB AS BYTES (the only
check that sees a wrong ``''`` escape of the two apostrophes, CHARC F4).

0044 is the first migration to exercise the amendment procedure 0041's
``trg_hr_immutable`` names in its own body: DROP the barrier, the two UPDATEs,
re-CREATE it byte-identical to ``0041_replace_exposure_sweep.sql:632-650``,
all inside one transaction (CHARC F1 (A), conditions (i)-(v)).

THE TWO-ROWS REFUSAL CASE IS NOT BUILT (CHARC F4 (A), roster A23). It cannot
occur: ``hypothesis_registry.name`` is ``TEXT NOT NULL UNIQUE``
(``0008_hypothesis_registry.sql:27``) and ``trg_hr_no_replace`` (0041) refuses
any INSERT whose name already exists, so no second row with H2's name can be
planted on a real v43 DB. The preflight keeps ``COUNT(*) ... = 1`` regardless
(asserted textually in A17): correct either way.

The three refusal states that ARE built (A10-A12) are states the v43 barriers
themselves forbid, so they are planted through ``tests._22i_guard_seam``
(kind 1: historical corruption planted to test its DETECTION), each fixture
otherwise in the live row's shape.
"""
from __future__ import annotations

import hashlib
import re
import shutil
import sqlite3
from pathlib import Path

import pytest

from swing.data.db import (
    EXPECTED_SCHEMA_VERSION,
    H2_AMENDMENT_PRE_MIGRATION_EXPECTED_TABLES,
    PHASE22_D108_PRE_MIGRATION_EXPECTED_TABLES,
    run_migrations,
)
from tests._22i_guard_seam import guards_dropped
from tests.data._migration_text import create_statement_in

# --------------------------------------------------------------------------
# The pinned values (plan section 1). This module OWNS them; other suites
# import them from here so a single edit cannot silently diverge.
# --------------------------------------------------------------------------
AMENDED_H2_DECISION_CRITERIA = (
    "Mean R-multiple > 0 across the 10 closed labeled trades, AND no single "
    "trade contributes 50% or more of gross profit (gross profit = sum of "
    "positive R-multiples). COHORT: the 10 are the closed trades carrying "
    "this hypothesis's label, counted as the registry reader counts them on "
    "the amendment date; every entry intent counts except "
    "unintended_execution, which counts toward no cohort, and the pre-epoch "
    "trade 14 is included. If the cohort has no winners, the mean-R criterion "
    "fails and the decision is negative. The difference between this cohort's "
    "mean R and the A+ baseline mean is REPORTED as a diagnostic alongside "
    "win rate, median R and top-3 concentration, but does not gate the "
    "decision. The anchor-line split, the management split and the "
    "sensitivity excluding operator-named nights (watch-standard, the H2 read "
    "rule) are REPORTED with the decision and do not change the count."
)
AMENDED_H2_SHA256 = (
    "48c9e4b7baefef99021bfed315cb916e2b9e0459385ab656294b8e70d23a2241"
)
_AMENDED_LENGTH = 886

PREREGISTERED_H2_DECISION_CRITERIA = (
    "Mean R-multiple within 25% of A+ baseline mean"
)

H2_NAME = "Near-A+ defensible: extension test"

# 0041's stored text of trg_hr_immutable (= the live stored sqlite_master.sql,
# census F1): 1213 bytes.
TRG_HR_IMMUTABLE_SHA256 = (
    "e1394e1450158ade2a8faab1b304cc4203b48aeeff84529f4027b05f55afb4c2"
)

_MIG_DIR = Path(__file__).resolve().parents[2] / "swing" / "data" / "migrations"
M0008 = _MIG_DIR / "0008_hypothesis_registry.sql"
M0041 = _MIG_DIR / "0041_replace_exposure_sweep.sql"
M0044 = _MIG_DIR / "0044_h2_decision_criteria_amendment.sql"

_PREFLIGHT = "h2_amendment_refuses_unless_exactly_one_unamended_near_aplus_row"
_POSTCHECK = (
    "h2_amendment_refuses_a_wrong_length_a_lost_preservation_or_a_missing_barrier"
)
_BARRIER_MESSAGE = "22-I barrier trg_hr_immutable"

# The live row's two writer-set columns (census section 2, read mode=ro at
# schema 43). A fresh chain seeds both NULL; trg_hr_immutable permits them.
_LIVE_STATUS_CHANGED_AT = "2026-05-12T17:22:56.143"
_LIVE_STATUS_CHANGE_REASON = "operator gate S4 revert to baseline"


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def _v43(tmp_path: Path, name: str = "v43.db") -> sqlite3.Connection:
    """A RAW sqlite connection walked to v43 (``connect()`` refuses a
    non-current schema by design; 0034's ``_v33`` form)."""
    conn = sqlite3.connect(str(tmp_path / name))
    run_migrations(conn, target_version=43, backup_dir=tmp_path)
    assert _version(conn) == 43
    return conn


def _live_shape(conn: sqlite3.Connection) -> None:
    """Put id 2's two writer-set columns at their LIVE values by plain
    UPDATE (the writer's own set, which trg_hr_immutable permits)."""
    conn.execute(
        "UPDATE hypothesis_registry SET status_changed_at = ?, "
        "status_change_reason = ? WHERE name = ?",
        (_LIVE_STATUS_CHANGED_AT, _LIVE_STATUS_CHANGE_REASON, H2_NAME),
    )
    conn.commit()


def _live_v43(tmp_path: Path, name: str = "v43.db") -> sqlite3.Connection:
    conn = _v43(tmp_path, name)
    _live_shape(conn)
    return conn


def _version(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT version FROM schema_version").fetchone()[0]


def _as_bytes(conn: sqlite3.Connection, sql: str, params=()) -> list[tuple]:
    prior = conn.text_factory
    conn.text_factory = bytes
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.text_factory = prior


def _hr_triggers(conn: sqlite3.Connection) -> dict[bytes, bytes]:
    """``{name: sql}`` for EVERY trigger on hypothesis_registry, as BYTES."""
    return dict(_as_bytes(
        conn,
        "SELECT name, sql FROM sqlite_master "
        "WHERE type = 'trigger' AND tbl_name = 'hypothesis_registry'"))


def _registry(conn: sqlite3.Connection) -> list[tuple]:
    """Every column of every row, ORDER BY id, as bytes."""
    return _as_bytes(conn, "SELECT * FROM hypothesis_registry ORDER BY id")


def _status_history(conn: sqlite3.Connection) -> list[tuple]:
    return _as_bytes(
        conn, "SELECT * FROM hypothesis_status_history ORDER BY rowid")


def _h2_criteria(conn: sqlite3.Connection) -> tuple[str, str | None]:
    return conn.execute(
        "SELECT decision_criteria, preregistered_decision_criteria "
        "FROM hypothesis_registry WHERE name = ?", (H2_NAME,)).fetchone()


def _temp_tables(conn: sqlite3.Connection) -> set[str]:
    return {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_temp_master WHERE type = 'table'")}


def _assert_refused_and_untouched(
    conn: sqlite3.Connection,
    exc: pytest.ExceptionInfo,
    *,
    constraint: str,
    triggers_before: dict[bytes, bytes],
    registry_before: list[tuple],
) -> None:
    assert constraint in str(exc.value), exc.value
    assert not conn.in_transaction
    assert _version(conn) == 43
    assert _hr_triggers(conn) == triggers_before
    assert _registry(conn) == registry_before
    assert not {t for t in _temp_tables(conn) if t.startswith("_h2_amendment")}


def _executable_statements(src: str) -> list[str]:
    """A TEST-LOCAL SQLite-aware splitter (R1-03). Full-line ``--`` comments
    are dropped, then lines are accumulated until
    ``sqlite3.complete_statement`` is true. 0034's ``_executable_statements``
    is a plain ``split(";")`` and is NOT used: it cuts the criterion literal
    (``date; every``) and the trigger body."""
    stmts: list[str] = []
    buf = ""
    for line in src.splitlines():
        if line.strip().startswith("--"):
            continue
        buf += line + "\n"
        if sqlite3.complete_statement(buf):
            stmts.append(buf.strip())
            buf = ""
    assert not buf.strip(), f"trailing incomplete statement: {buf!r}"
    return stmts


def _norm(s: str) -> str:
    return " ".join(s.split())


def _header_prose(src: str) -> str:
    """The comment header (everything before the first ``BEGIN;``) as one
    whitespace-normalised line, leading ``--`` stripped (0034's normaliser)."""
    head = src.split("BEGIN;", 1)[0]
    lines = [re.sub(r"^\s*--\s?", "", ln) for ln in head.splitlines()]
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


# --------------------------------------------------------------------------
# A1 -- the pinned constants
# --------------------------------------------------------------------------
def test_the_module_constant_hashes_to_the_pinned_digest():
    """A1. Every other suite imports this constant; a retyped-wrong literal
    would propagate to all of them, each agreeing with the typo."""
    raw = AMENDED_H2_DECISION_CRITERIA.encode("utf-8")
    assert len(raw) == _AMENDED_LENGTH
    assert raw.isascii()
    assert hashlib.sha256(raw).hexdigest() == AMENDED_H2_SHA256


def test_the_pinned_name_and_original_are_the_code_and_0008_values():
    """H2_NAME is the production constant; the preserved original is 0008's
    own seed literal on disk (``0008_hypothesis_registry.sql:57``), never a
    retyped copy of it."""
    from swing.recommendations.hypothesis import H_NEAR_APLUS_EXTENSION

    assert H2_NAME == H_NEAR_APLUS_EXTENSION
    assert len(PREREGISTERED_H2_DECISION_CRITERIA.encode("utf-8")) == 46
    src = M0008.read_text(encoding="utf-8")
    assert f"'{PREREGISTERED_H2_DECISION_CRITERIA}'" in src


# --------------------------------------------------------------------------
# A2-A5 -- the amendment, and nothing else moved
# --------------------------------------------------------------------------
def test_a_live_shaped_v43_db_migrates_to_the_pinned_bytes(tmp_path):
    """A2. Through the real runner. The stored value is read back as BYTES
    and hashed: the only check that sees a wrong apostrophe escape."""
    conn = _live_v43(tmp_path)
    try:
        assert _h2_criteria(conn) == (PREREGISTERED_H2_DECISION_CRITERIA, None)
        run_migrations(conn, target_version=44, backup_dir=tmp_path)
        assert _version(conn) == 44
        stored = _as_bytes(
            conn,
            "SELECT decision_criteria FROM hypothesis_registry WHERE name = ?",
            (H2_NAME,))
        assert len(stored) == 1
        raw = stored[0][0]
        assert len(raw) == _AMENDED_LENGTH
        assert hashlib.sha256(raw).hexdigest() == AMENDED_H2_SHA256
        criteria, preserved = _h2_criteria(conn)
        assert criteria == AMENDED_H2_DECISION_CRITERIA
        assert preserved == PREREGISTERED_H2_DECISION_CRITERIA
        assert criteria != preserved
    finally:
        conn.close()


def test_nothing_else_on_the_h2_row_moved(tmp_path):
    """A3. Every other column of id 2, byte-equal before and after."""
    cols = ("id, name, statement, target_sample_size, status, "
            "consecutive_loss_tripwire, absolute_loss_tripwire_pct, "
            "created_at, status_changed_at, status_change_reason, notes")
    conn = _live_v43(tmp_path)
    try:
        sql = f"SELECT {cols} FROM hypothesis_registry WHERE name = ?"
        before = _as_bytes(conn, sql, (H2_NAME,))
        assert len(before) == 1
        run_migrations(conn, target_version=44, backup_dir=tmp_path)
        assert _as_bytes(conn, sql, (H2_NAME,)) == before
        # the live writer-set values survived (the fixture is live-shaped)
        assert conn.execute(
            "SELECT status_changed_at, status_change_reason, status, "
            "target_sample_size FROM hypothesis_registry WHERE name = ?",
            (H2_NAME,)).fetchone() == (
                _LIVE_STATUS_CHANGED_AT, _LIVE_STATUS_CHANGE_REASON,
                "active", 10)
    finally:
        conn.close()


def test_every_other_registry_row_is_byte_equal_across_the_migration(tmp_path):
    """A4. ids 1, 3, 4, 5: every column, as bytes (a missing WHERE fails)."""
    conn = _live_v43(tmp_path)
    try:
        sql = "SELECT * FROM hypothesis_registry WHERE name != ? ORDER BY id"
        before = _as_bytes(conn, sql, (H2_NAME,))
        assert [r[0] for r in before] == [1, 3, 4, 5]
        run_migrations(conn, target_version=44, backup_dir=tmp_path)
        assert _as_bytes(conn, sql, (H2_NAME,)) == before
    finally:
        conn.close()


def test_the_status_history_gains_no_row_and_no_row_changes(tmp_path):
    """A5. The amendment is NOT a status change."""
    conn = _live_v43(tmp_path)
    try:
        before = _status_history(conn)
        run_migrations(conn, target_version=44, backup_dir=tmp_path)
        assert _status_history(conn) == before
    finally:
        conn.close()


# --------------------------------------------------------------------------
# A6-A9 -- trg_hr_immutable: dropped and re-created byte-identical (F1 iii)
# --------------------------------------------------------------------------
def test_the_recreated_trigger_source_is_0041s_byte_for_byte():
    """A6 (iii-a). The copy in 0044's source equals 0041's statement, and
    both hash to the pin (= the live stored text, census F1)."""
    mine = create_statement_in(M0044, "trg_hr_immutable")
    assert mine == create_statement_in(M0041, "trg_hr_immutable")
    raw = mine.encode("utf-8")
    assert len(raw) == 1213
    assert hashlib.sha256(raw).hexdigest() == TRG_HR_IMMUTABLE_SHA256


def test_every_registry_trigger_is_byte_equal_at_v43_and_v44(tmp_path):
    """A7 (iii-b). ALL triggers on hypothesis_registry, names and stored
    sqlite_master.sql BYTES. The schema manifest cannot see a re-created
    trigger's comment or whitespace (scripts/schema_manifest.py drops
    indented ``--`` lines and collapses whitespace); this test can."""
    conn = _live_v43(tmp_path)
    try:
        before = _hr_triggers(conn)
        assert set(before) == {
            b"trg_hr_no_delete", b"trg_hr_no_replace", b"trg_hr_immutable"}
        assert hashlib.sha256(
            before[b"trg_hr_immutable"]).hexdigest() == TRG_HR_IMMUTABLE_SHA256
        run_migrations(conn, target_version=44, backup_dir=tmp_path)
        assert _hr_triggers(conn) == before
    finally:
        conn.close()


@pytest.mark.parametrize("column", [
    "decision_criteria", "preregistered_decision_criteria", "statement",
])
def test_the_barrier_is_re_armed_at_v44(tmp_path, column):
    """A8 (iii-c). Each of the three immutable columns, each its own
    statement, ABORTs with the trigger's own message; the row is unchanged."""
    conn = _live_v43(tmp_path)
    try:
        run_migrations(conn, target_version=44, backup_dir=tmp_path)
        before = _registry(conn)
        with pytest.raises(sqlite3.IntegrityError) as exc:
            conn.execute(
                f"UPDATE hypothesis_registry SET {column} = 'x' WHERE id = 2")
        assert _BARRIER_MESSAGE in str(exc.value)
        conn.rollback()
        assert _registry(conn) == before
    finally:
        conn.close()


def test_the_twins_are_never_dropped(tmp_path):
    """A9 (iii-d). Three triggers on hypothesis_registry at v44, the two
    twins among them."""
    conn = _live_v43(tmp_path)
    try:
        run_migrations(conn, target_version=44, backup_dir=tmp_path)
        names = set(_hr_triggers(conn))
        assert len(names) == 3
        assert {b"trg_hr_no_delete", b"trg_hr_no_replace"} <= names
    finally:
        conn.close()


# --------------------------------------------------------------------------
# A10-A12 -- the preflight refuses, through the REAL runner (gotcha #9)
# --------------------------------------------------------------------------
def test_preflight_refuses_a_one_character_drift(tmp_path):
    """A10 (iv-a). A criterion drifted by one character would otherwise be
    overwritten while this file's copy is written in as the 'original' -- a
    fabricated pre-registration record."""
    conn = _live_v43(tmp_path)
    try:
        triggers_before = _hr_triggers(conn)
        with guards_dropped(conn, "trg_hr_immutable"):
            conn.execute(
                "UPDATE hypothesis_registry SET decision_criteria = "
                "decision_criteria || '.' WHERE name = ?", (H2_NAME,))
        conn.commit()
        assert _hr_triggers(conn) == triggers_before
        planted = _registry(conn)
        with pytest.raises(sqlite3.IntegrityError) as exc:
            run_migrations(conn, target_version=44, backup_dir=tmp_path)
        _assert_refused_and_untouched(
            conn, exc, constraint=_PREFLIGHT,
            triggers_before=triggers_before, registry_before=planted)
        assert _h2_criteria(conn) == (
            PREREGISTERED_H2_DECISION_CRITERIA + ".", None)
    finally:
        conn.close()


def test_preflight_refuses_zero_matching_rows(tmp_path):
    """A11. A zero-row UPDATE is not a SQL error: without the guard the
    migration would commit having amended nothing, and the version would say
    it had."""
    conn = _live_v43(tmp_path)
    try:
        triggers_before = _hr_triggers(conn)
        with guards_dropped(conn, "trg_hr_no_delete", "trg_hsh_no_delete"):
            conn.execute(
                "DELETE FROM hypothesis_status_history WHERE hypothesis_id IN "
                "(SELECT id FROM hypothesis_registry WHERE name = ?)",
                (H2_NAME,))
            conn.execute(
                "DELETE FROM hypothesis_registry WHERE name = ?", (H2_NAME,))
        conn.commit()
        assert _hr_triggers(conn) == triggers_before
        planted = _registry(conn)
        assert [r[0] for r in planted] == [1, 3, 4, 5]
        with pytest.raises(sqlite3.IntegrityError) as exc:
            run_migrations(conn, target_version=44, backup_dir=tmp_path)
        _assert_refused_and_untouched(
            conn, exc, constraint=_PREFLIGHT,
            triggers_before=triggers_before, registry_before=planted)
    finally:
        conn.close()


def test_preflight_refuses_an_already_amended_row(tmp_path):
    """A12. A non-NULL preservation column means the row has been amended
    already; a second amendment over a preserved original is refused."""
    conn = _live_v43(tmp_path)
    try:
        triggers_before = _hr_triggers(conn)
        with guards_dropped(conn, "trg_hr_immutable"):
            conn.execute(
                "UPDATE hypothesis_registry SET "
                "preregistered_decision_criteria = ? WHERE name = ?",
                (PREREGISTERED_H2_DECISION_CRITERIA, H2_NAME))
        conn.commit()
        assert _hr_triggers(conn) == triggers_before
        planted = _registry(conn)
        with pytest.raises(sqlite3.IntegrityError) as exc:
            run_migrations(conn, target_version=44, backup_dir=tmp_path)
        _assert_refused_and_untouched(
            conn, exc, constraint=_PREFLIGHT,
            triggers_before=triggers_before, registry_before=planted)
        assert _h2_criteria(conn) == (
            PREREGISTERED_H2_DECISION_CRITERIA,
            PREREGISTERED_H2_DECISION_CRITERIA)
    finally:
        conn.close()


# --------------------------------------------------------------------------
# A13-A14 -- a forced failure AFTER the DROP rolls the DROP back (F1 iv)
# --------------------------------------------------------------------------
def _mutant_dir(tmp_path: Path, mutant_0044: str) -> Path:
    """Copies of 0001-0043 plus a MUTANT 0044, for the real runner."""
    d = tmp_path / "mutant_migrations"
    d.mkdir()
    for p in sorted(_MIG_DIR.glob("[0-9][0-9][0-9][0-9]_*.sql")):
        if int(p.name[:4]) <= 43:
            shutil.copyfile(p, d / p.name)
    (d / M0044.name).write_text(mutant_0044, encoding="utf-8")
    return d


def _run_mutant(tmp_path, monkeypatch, mutant_src: str) -> None:
    conn = _live_v43(tmp_path)
    try:
        triggers_before = _hr_triggers(conn)
        registry_before = _registry(conn)
        from swing.data import db as db_mod
        monkeypatch.setattr(
            db_mod, "_MIGRATIONS_DIR", _mutant_dir(tmp_path, mutant_src))
        with pytest.raises(sqlite3.IntegrityError) as exc:
            run_migrations(conn, target_version=44, backup_dir=tmp_path)
        _assert_refused_and_untouched(
            conn, exc, constraint=_POSTCHECK,
            triggers_before=triggers_before, registry_before=registry_before)
        assert _h2_criteria(conn) == (PREREGISTERED_H2_DECISION_CRITERIA, None)
    finally:
        conn.close()


def test_a_forgotten_create_cannot_commit_and_the_drop_rolls_back(
        tmp_path, monkeypatch):
    """A13 (iv-b, proves (ii)). A MUTANT 0044 with the whole CREATE TRIGGER
    statement removed. It fails at the postcheck WHILE the trigger is absent,
    so the trigger being present and byte-equal afterwards can only mean the
    DROP rolled back. (In the shipped order an ordinary postcheck failure
    cannot tell a rolled-back DROP from a surviving CREATE: the texts are
    identical -- limitation 5.)"""
    src = M0044.read_text(encoding="utf-8")
    create = create_statement_in(M0044, "trg_hr_immutable") + ";"
    assert src.count(create) == 1
    _run_mutant(tmp_path, monkeypatch, src.replace(create, ""))


def test_a_postcheck_failure_after_the_create_leaves_no_half_amended_row(
        tmp_path, monkeypatch):
    """A14 (iv-b'). The CREATE kept, the postcheck's length made wrong."""
    src = M0044.read_text(encoding="utf-8")
    anchor = "AND length(decision_criteria) = 886"
    assert src.count(anchor) == 1
    _run_mutant(
        tmp_path, monkeypatch,
        src.replace(anchor, "AND length(decision_criteria) = 887"))


# --------------------------------------------------------------------------
# A15-A16 -- re-runnability
# --------------------------------------------------------------------------
def test_running_the_migrations_twice_is_a_no_op(tmp_path):
    """A15. The RUNNER property only (a second walk applies no SQL); the DML
    replay is A16."""
    conn = _live_v43(tmp_path)
    try:
        run_migrations(conn, target_version=44, backup_dir=tmp_path)
        registry, triggers = _registry(conn), _hr_triggers(conn)
        run_migrations(conn, target_version=44, backup_dir=tmp_path)
        assert _version(conn) == 44
        assert _registry(conn) == registry
        assert _hr_triggers(conn) == triggers
    finally:
        conn.close()


def test_replaying_0044_on_v44_refuses_at_the_preflight(tmp_path):
    """A16. A replay through the production apply path must not preserve the
    AMENDED text as the 'original': the preflight refuses first."""
    from swing.data.db import _apply_migration

    conn = _live_v43(tmp_path)
    try:
        run_migrations(conn, target_version=44, backup_dir=tmp_path)
        registry, triggers = _registry(conn), _hr_triggers(conn)
        with pytest.raises(sqlite3.IntegrityError) as exc:
            _apply_migration(conn, M0044)
        assert _PREFLIGHT in str(exc.value)
        assert not conn.in_transaction
        assert _version(conn) == 44
        assert _registry(conn) == registry
        assert _hr_triggers(conn) == triggers
        assert _h2_criteria(conn) == (
            AMENDED_H2_DECISION_CRITERIA, PREREGISTERED_H2_DECISION_CRITERIA)
    finally:
        conn.close()


# --------------------------------------------------------------------------
# A17, A24 -- the statement order (F1 i) and the preservation shape (R1-05)
# --------------------------------------------------------------------------
def test_the_statement_order_is_condition_i():
    """A17 (R1-03). Thirteen statements in exactly the ruled order, so
    exactly the two UPDATEs sit between DROP TRIGGER and CREATE TRIGGER."""
    stmts = _executable_statements(M0044.read_text(encoding="utf-8"))
    assert len(stmts) == 13, stmts
    first = [s.split()[0].rstrip(";").upper() for s in stmts]
    assert first == [
        "BEGIN", "CREATE", "INSERT", "DROP", "DROP", "UPDATE", "UPDATE",
        "CREATE", "CREATE", "INSERT", "DROP", "UPDATE", "COMMIT"]
    n = [_norm(s) for s in stmts]
    assert n[1].startswith("CREATE TEMP TABLE _h2_amendment_preflight ")
    assert n[2].startswith("INSERT INTO _h2_amendment_preflight ")
    assert n[3] == "DROP TABLE _h2_amendment_preflight;"
    assert n[4] == "DROP TRIGGER trg_hr_immutable;"
    assert n[5].startswith(
        "UPDATE hypothesis_registry SET preregistered_decision_criteria =")
    assert n[6].startswith("UPDATE hypothesis_registry SET decision_criteria =")
    assert n[7].startswith("CREATE TRIGGER trg_hr_immutable ")
    assert n[8].startswith("CREATE TEMP TABLE _h2_amendment_postcheck ")
    assert n[9].startswith("INSERT INTO _h2_amendment_postcheck ")
    assert n[10] == "DROP TABLE _h2_amendment_postcheck;"
    assert n[11] == "UPDATE schema_version SET version = 44;"
    # DROP TRIGGER occurs once and names only trg_hr_immutable
    drops = [s for s in n if s.upper().startswith("DROP TRIGGER")]
    assert drops == ["DROP TRIGGER trg_hr_immutable;"]
    # both registry UPDATEs target by name, never by id
    where = f"WHERE name = '{H2_NAME}';"
    assert n[5].endswith(where) and n[6].endswith(where)
    assert not any("WHERE id" in s for s in n)
    # the preflight keeps COUNT(*) ... = 1 (A23: correct either way)
    assert re.search(
        r"SELECT COUNT\(\*\) FROM hypothesis_registry .* \) = 1 THEN 1", n[2])
    assert "preregistered_decision_criteria IS NULL" in n[2]
    assert f"name = '{H2_NAME}'" in n[2]
    # the postcheck asserts the barrier exists again (F1 ii)
    assert ("WHERE type = 'trigger' AND name = 'trg_hr_immutable' "
            "AND tbl_name = 'hypothesis_registry' ) = 1") in n[9]


def test_the_preservation_update_writes_the_literal_never_the_column():
    """A24 (R1-05). A column-copy preservation (``SET
    preregistered_decision_criteria = decision_criteria``) passes A2 and A16
    on first apply; only the statement's shape tells it apart."""
    stmts = _executable_statements(M0044.read_text(encoding="utf-8"))
    drop_at = next(i for i, s in enumerate(stmts)
                   if _norm(s) == "DROP TRIGGER trg_hr_immutable;")
    preservation = _norm(stmts[drop_at + 1])
    assert preservation == _norm(
        "UPDATE hypothesis_registry SET preregistered_decision_criteria = "
        f"'{PREREGISTERED_H2_DECISION_CRITERIA}' WHERE name = '{H2_NAME}';")
    set_clause = preservation.split(" SET ", 1)[1].split(" WHERE ", 1)[0]
    assert "decision_criteria" not in set_clause.replace(
        "preregistered_decision_criteria", "", 1)


# --------------------------------------------------------------------------
# A18 -- the reversibility header (F1 v)
# --------------------------------------------------------------------------
def test_the_header_states_the_drop_and_re_create():
    """A18."""
    prose = _header_prose(M0044.read_text(encoding="utf-8"))
    for needle in ("DROP", "re-CREATE", "trg_hr_immutable",
                   "0041_replace_exposure_sweep.sql:632-650",
                   "unchanged by construction"):
        assert needle in prose, needle
    assert ('BackupGateSpec(43, "h2-amendment", '
            'H2_AMENDMENT_PRE_MIGRATION_EXPECTED_TABLES, '
            '"_h2_amendment_backup_gate", "pre-h2-amendment")') in prose


# --------------------------------------------------------------------------
# A19-A21 -- the backup gate
# --------------------------------------------------------------------------
@pytest.mark.parametrize("current,target,should_fire", [
    (43, 44, True),    # THE intended crossing
    (43, 45, True),    # kills the `pre == target - 1` shorthand
    (42, 44, False),   # R1-04: kills `pre <= 43`, the original bug
    (42, 45, False),   # R1-04
    (44, 45, False),   # already past
    (42, 43, False),   # below the gate
    (43, 43, False),   # target not past the gate
])
def test_backup_gate_fire_matrix(
        tmp_path, monkeypatch, current, target, should_fire):
    """A19. ``pre == 43 AND target >= 44``, never ``<=``, never the
    shorthand (CLAUDE.md, the backup-gate gotcha)."""
    from swing.data import db as db_mod
    fired = []
    monkeypatch.setattr(
        db_mod, "_create_gate_backup",
        lambda src, *, dest_dir, filename_stem: (
            fired.append(filename_stem), tmp_path / "b.db")[1])
    monkeypatch.setattr(db_mod, "_verify_backup_integrity",
                        lambda path, *, expected_tables: None)
    monkeypatch.setattr(db_mod, "_resolve_main_db_path",
                        lambda conn: tmp_path / "src.db")
    db_mod._h2_amendment_backup_gate(
        sqlite3.connect(":memory:"), current_version=current,
        target_version=target, backup_dir=tmp_path)
    assert fired == (["h2-amendment"] if should_fire else [])


def test_backup_gate_verifies_against_the_declared_table_set(
        tmp_path, monkeypatch):
    """A20. The belt requires the one table this migration amends."""
    from swing.data import db as db_mod
    assert H2_AMENDMENT_PRE_MIGRATION_EXPECTED_TABLES == (
        set(PHASE22_D108_PRE_MIGRATION_EXPECTED_TABLES) | {"hypothesis_registry"})
    assert "hypothesis_registry" in H2_AMENDMENT_PRE_MIGRATION_EXPECTED_TABLES
    seen = {}
    monkeypatch.setattr(
        db_mod, "_create_gate_backup",
        lambda src, *, dest_dir, filename_stem: tmp_path / "b.db")
    monkeypatch.setattr(
        db_mod, "_verify_backup_integrity",
        lambda path, *, expected_tables: seen.update(t=expected_tables))
    monkeypatch.setattr(db_mod, "_resolve_main_db_path",
                        lambda conn: tmp_path / "src.db")
    db_mod._h2_amendment_backup_gate(
        sqlite3.connect(":memory:"), current_version=43,
        target_version=44, backup_dir=tmp_path)
    assert seen["t"] is H2_AMENDMENT_PRE_MIGRATION_EXPECTED_TABLES


def test_backup_image_is_written_on_the_real_v43_to_v44_walk(tmp_path):
    """A21. The gate is wired, not merely defined. The image is read with
    plain sqlite3 ``mode=ro`` -- never through ``ensure_schema``, which
    would migrate the recovery artifact away."""
    backups = tmp_path / "snaps"
    backups.mkdir()
    conn = sqlite3.connect(str(tmp_path / "live.db"))
    try:
        run_migrations(conn, target_version=43, backup_dir=backups)
        _live_shape(conn)
        assert not list(backups.glob("swing-pre-h2-amendment-migration-*.db"))
        run_migrations(conn, target_version=44, backup_dir=backups)
        snaps = list(backups.glob("swing-pre-h2-amendment-migration-*Z.db"))
        assert len(snaps) == 1, snaps
        img = sqlite3.connect(f"file:{snaps[0].as_posix()}?mode=ro", uri=True)
        try:
            assert img.execute(
                "SELECT version FROM schema_version").fetchone()[0] == 43
            assert img.execute(
                "SELECT decision_criteria, preregistered_decision_criteria "
                "FROM hypothesis_registry WHERE name = ?",
                (H2_NAME,)).fetchone() == (
                    PREREGISTERED_H2_DECISION_CRITERIA, None)
        finally:
            img.close()
    finally:
        conn.close()


# --------------------------------------------------------------------------
# A22 -- the head version
# --------------------------------------------------------------------------
def test_expected_schema_version_is_head():
    """A22. HEAD is 44 and 0044 is the last migration file."""
    assert EXPECTED_SCHEMA_VERSION == 44
    migrations = sorted(_MIG_DIR.glob("[0-9][0-9][0-9][0-9]_*.sql"))
    assert migrations[-1] == M0044
    assert M0044.read_text(encoding="utf-8").rstrip().endswith(
        "UPDATE schema_version SET version = 44;\n\nCOMMIT;")
