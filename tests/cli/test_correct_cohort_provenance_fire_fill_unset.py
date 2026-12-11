"""D108 B4 -- `swing journal correct-cohort-provenance --cite-fire-candidate`
through the DETECTING entry points (plan section 4 B4, roster K1-K5).

One flag, two kinds, the kind DETECTED from the trade and never chosen
(`L-F12` = D): the dry run's and the apply's FIRST line is the detection's
line; a kind-3 row prints "(none: watch-fire fill)" where a recommendation
would be and shares kind 2's `last_fire` line; beside the as-of label a
kind-3 dry run and apply print the CURRENT-registry label the entry form
would offer for the same night (`L-RD-F14`), read outside the savepoint and
the write transaction; and no string literal in `cli.py` spells a kind or a
tier (K5, the seven banked lines). Every printed line is ASCII (cp1252).

Worlds: trade 31's live MGNI shape (`tests/trades/_d108_worlds.py`, W0) and
correction 3's (`build_sg_case`, trade 29), seeded into the CLI's own
migrated database.
"""
from __future__ import annotations

import ast
import sqlite3
from pathlib import Path

import pytest

from swing.cli import main
from tests.cli.test_correct_cohort_provenance_command import _setup
from tests.trades._cohort_provenance_fixtures import (
    SG_FIRE_CANDIDATE_ID,
    SG_TRADE_ID,
    build_sg_case,
    seed_sg_registry_as_live,
)
from tests.trades._d108_worlds import (
    MGNI,
    MGNI_FIRE_ID,
    TRADE_31,
    D,
    add_unset_trade,
    build_w0,
)

KIND2 = "watch_fire_relabel"
KIND3 = "watch_fire_fill_unset"
REASON = "D108: trade 31 filled on the MGNI watch fire (eval 218)"
AS_OF_LABEL = (
    "Near-A+ defensible: extension test (watch); failed: proximity_20ma")
LINE_31 = (f"detected kind: {KIND3} (trade 31: origin manual_off_pipeline, "
           "label unset, candidate unset)")
STORED_3 = f"correction kind: {KIND3} (already applied)"
NONE_FILL = "(none: watch-fire fill)"
REGISTRY_LINE = ("  current-registry label for this night (the entry form's; "
                 "not written): ")


def _seed_31(db: Path, *, origin: str | None = None) -> None:
    conn = sqlite3.connect(db)
    try:
        seed_sg_registry_as_live(conn)
        build_w0(conn)
        add_unset_trade(conn)
        if origin is not None:
            conn.execute(
                "UPDATE trades SET trade_origin = ?, hypothesis_label = ?, "
                "candidate_id = ? WHERE id = ?",
                (origin, "A+ baseline (aplus)", MGNI_FIRE_ID, TRADE_31))
        conn.commit()
    finally:
        conn.close()


def _fire(cfg, *extra, trade=TRADE_31, candidate=MGNI_FIRE_ID):
    return ["--config", str(cfg), "journal", "correct-cohort-provenance",
            str(trade), "--cite-fire-candidate", str(candidate), *extra]


def _rows(db: Path) -> list:
    conn = sqlite3.connect(db)
    try:
        return conn.execute(
            "SELECT correction_kind, admission_tier, cited_candidate_id "
            "FROM provenance_corrections").fetchall()
    finally:
        conn.close()


def _keys(db: Path) -> tuple:
    conn = sqlite3.connect(db)
    try:
        return conn.execute(
            "SELECT hypothesis_label, candidate_id, trade_origin FROM trades "
            "WHERE id = ?", (TRADE_31,)).fetchone()
    finally:
        conn.close()


def _ascii(text: str) -> None:
    text.encode("ascii")
    text.encode("cp1252")


def _registry_label(db: Path, cfg_starting_equity: float) -> str | None:
    """The entry form's label for the fire's night, read independently of
    the CLI: ``list_decision_nights`` at the fill session, the night whose
    candidate is the fire."""
    from swing.recommendations.hypothesis_prefill import list_decision_nights

    conn = sqlite3.connect(db)
    try:
        nights = list_decision_nights(conn, ticker=MGNI, entry_date=D,
                                      starting_equity=cfg_starting_equity)
    finally:
        conn.close()
    (night,) = [n for n in nights if n.candidate_id == MGNI_FIRE_ID]
    return night.label


def _starting_equity(cfg_path: Path) -> float:
    from swing.config import load

    return float(load(Path(cfg_path)).account.starting_equity)


# --- K1: the dry run's first line ----------------------------------------------
def test_k1_the_dry_runs_first_line_is_the_detected_kind(
        tmp_path, monkeypatch) -> None:
    runner, cfg, db = _setup(tmp_path, monkeypatch)
    _seed_31(db)
    r = runner.invoke(main, _fire(cfg, "--reason", REASON, "--dry-run"))
    assert r.exit_code == 0, r.output
    lines = r.output.splitlines()
    assert lines[0] == LINE_31
    assert lines[1].startswith("DRY RUN -- nothing written. trade 31")
    assert f"  cited daily_recommendations   {NONE_FILL}" in lines
    assert f"  correction kind               {KIND3}" in lines
    assert "  admission tier                last_fire" in lines
    assert any("the ticker's LAST narrow-rule fire before the fill" in ln
               for ln in lines)
    assert "cited latch link" not in r.output
    assert f"{AS_OF_LABEL!r}" in r.output
    _ascii(r.output)
    assert _rows(db) == []
    assert _keys(db) == (None, None, "manual_off_pipeline")


def test_k1_kind_2_through_the_flag_prints_its_own_detected_line(
        tmp_path, monkeypatch) -> None:
    """Kind 2 runs through the SAME detecting entry point: its first line
    names kind 2 and its shape; the rest of its dry run is unchanged."""
    runner, cfg, db = _setup(tmp_path, monkeypatch)
    conn = sqlite3.connect(db)
    build_sg_case(conn)
    conn.commit()
    conn.close()
    r = runner.invoke(main, _fire(cfg, "--reason", "D104", "--dry-run",
                                  trade=SG_TRADE_ID,
                                  candidate=SG_FIRE_CANDIDATE_ID))
    assert r.exit_code == 0, r.output
    assert r.output.splitlines()[0] == (
        f"detected kind: {KIND2} (trade 29: origin pipeline_watch_manual, "
        "label set, candidate set)")
    assert "(none: watch-fire relabel)" in r.output
    assert "current-registry label" not in r.output       # kind 3 only
    _ascii(r.output)


# --- K2: the apply's first line, and the replay's ------------------------------
def test_k2_the_applys_first_line_and_the_replays(tmp_path, monkeypatch) -> None:
    runner, cfg, db = _setup(tmp_path, monkeypatch)
    _seed_31(db)
    r = runner.invoke(main, _fire(cfg, "--reason", REASON))
    assert r.exit_code == 0, r.output
    lines = r.output.splitlines()
    assert lines[0] == LINE_31
    assert lines[1] == "provenance correction 1 applied to trade 31."
    assert lines[2] == (f"  cited candidates {MGNI_FIRE_ID} + "
                        f"daily_recommendations {NONE_FILL}")
    assert f"  correction kind               {KIND3}" in lines
    _ascii(r.output)
    assert _rows(db) == [(KIND3, "last_fire", MGNI_FIRE_ID)]
    assert _keys(db) == (AS_OF_LABEL, MGNI_FIRE_ID, "pipeline_watch_manual")

    again = runner.invoke(main, _fire(cfg))
    assert again.exit_code == 0, again.output
    assert again.output.splitlines()[0] == STORED_3
    assert again.output.splitlines()[1] == (
        f"ALREADY APPLIED -- trade 31 already carries provenance correction 1 "
        f"citing candidate {MGNI_FIRE_ID} and daily_recommendations row "
        f"{NONE_FILL}. Nothing was written.")
    _ascii(again.output)
    dry = runner.invoke(main, _fire(cfg, "--dry-run"))
    assert dry.exit_code == 0, dry.output
    assert dry.output.splitlines()[0] == STORED_3
    _ascii(dry.output)
    assert _rows(db) == [(KIND3, "last_fire", MGNI_FIRE_ID)]

    read = runner.invoke(main, ["--config", str(cfg), "journal",
                                "provenance-corrections", str(TRADE_31)])
    assert read.exit_code == 0, read.output
    assert f"correction_kind {KIND3}" in read.output
    assert NONE_FILL in read.output
    assert "daily_recommendations None" not in read.output
    assert "no citation drift." in read.output
    _ascii(read.output)


# --- K3: a refusal names the shape ----------------------------------------------
@pytest.mark.parametrize("extra", [("--dry-run",), ()])
def test_k3_a_neither_shape_refusal_names_the_shape(
        tmp_path, monkeypatch, extra) -> None:
    runner, cfg, db = _setup(tmp_path, monkeypatch)
    _seed_31(db, origin="pipeline_aplus")
    r = runner.invoke(main, _fire(cfg, "--reason", REASON, *extra))
    assert r.exit_code == 1, r.output
    assert "Traceback" not in r.output
    assert r.output.startswith(
        "Error: detected kind none (trade 31: origin pipeline_aplus, label "
        "set, candidate set): --cite-fire-candidate admits two shapes only")
    assert r.exception is None or isinstance(r.exception, SystemExit)
    _ascii(r.output)
    assert _rows(db) == []


# --- K4: both labels, the written one the as-of ----------------------------------
@pytest.mark.parametrize("extra", [("--dry-run",), ()])
def test_k4_the_current_registry_label_is_printed_beside_the_as_of(
        tmp_path, monkeypatch, extra) -> None:
    """`L-RD-F14`: the copy pre-run compares the two on trade 31. The line
    follows the hypothesis_label row; its label is the one the entry form
    offers for the fire's night today (read here independently); the label
    WRITTEN is the as-of one. The read runs with NO transaction open (the
    progress read refuses a caller-held one)."""
    import swing.recommendations.hypothesis_prefill as prefill

    runner, cfg, db = _setup(tmp_path, monkeypatch)
    _seed_31(db)
    expected = _registry_label(db, _starting_equity(cfg))
    states: list = []
    real = prefill.list_decision_nights

    def spy(conn, **kw):
        states.append((conn.in_transaction, kw["entry_date"], kw["ticker"]))
        return real(conn, **kw)

    monkeypatch.setattr(prefill, "list_decision_nights", spy)
    r = runner.invoke(main, _fire(cfg, "--reason", REASON, *extra))
    assert r.exit_code == 0, r.output
    lines = r.output.splitlines()
    (i,) = [n for n, ln in enumerate(lines)
            if ln.startswith("  trades.hypothesis_label")]
    assert repr(AS_OF_LABEL) in lines[i]
    shown = expected if expected is not None else "(no current-registry match)"
    assert lines[i + 1] == REGISTRY_LINE + shown
    assert states == [(False, D, MGNI)]
    _ascii(r.output)
    if extra:
        assert _rows(db) == []
    else:
        assert _keys(db)[0] == AS_OF_LABEL


@pytest.mark.parametrize("extra", [("--dry-run",), ()])
def test_k4_a_raced_registry_read_prints_the_prefill_text_and_proceeds(
        tmp_path, monkeypatch, extra) -> None:
    import swing.recommendations.hypothesis_prefill as prefill
    from swing.metrics.cohort import CohortReadRacedError

    runner, cfg, db = _setup(tmp_path, monkeypatch)
    _seed_31(db)

    def raced(conn, **kw):
        raise CohortReadRacedError("raced")

    monkeypatch.setattr(prefill, "list_decision_nights", raced)
    r = runner.invoke(main, _fire(cfg, "--reason", REASON, *extra))
    assert r.exit_code == 0, r.output
    assert REGISTRY_LINE + prefill.PREFILL_UNAVAILABLE_TEXT in (
        r.output.splitlines())
    _ascii(r.output)
    assert _rows(db) == ([] if extra else [(KIND3, "last_fire", MGNI_FIRE_ID)])


# --- E17 (`L-CHARC-U5`): the post-commit display read never decides the report ---
# A display-only read that follows the commit never decides whether the report
# prints. `Exception` is contained around the WHOLE block (the stored-row read
# and the registry read) on the apply, and around the registry read on the dry
# run, by ONE helper; the label's place then names the class. An interrupt is
# never contained. Pre-fix, a RuntimeError out of the read reached the operator
# as a traceback over a DURABLE correction with no report (the D68 shape).
# click's standalone mode turns an interrupt into "Aborted!";
# `standalone_mode=False` surfaces it as `Abort` whose `__cause__` is it.
def _unavailable(cls: str) -> str:
    return REGISTRY_LINE + f"(current-registry label unavailable: {cls})"


def _boom(conn, **kw):
    raise RuntimeError("planted: the registry read failed")


def test_e17_a_an_apply_whose_registry_read_raises_still_prints_its_report(
        tmp_path, monkeypatch) -> None:
    import swing.recommendations.hypothesis_prefill as prefill

    runner, cfg, db = _setup(tmp_path, monkeypatch)
    _seed_31(db)
    monkeypatch.setattr(prefill, "list_decision_nights", _boom)
    r = runner.invoke(main, _fire(cfg, "--reason", REASON))
    assert r.exit_code == 0, (r.output, r.exception)
    assert r.exception is None
    lines = r.output.splitlines()
    assert lines[0] == LINE_31
    assert lines[1] == "provenance correction 1 applied to trade 31."
    (i,) = [n for n, ln in enumerate(lines)
            if ln.startswith("  trades.hypothesis_label")]
    assert repr(AS_OF_LABEL) in lines[i]
    assert lines[i + 1] == _unavailable("RuntimeError")
    assert any(ln.startswith("  trades.candidate_id") for ln in lines)
    assert any(ln.startswith("  trades.trade_origin") for ln in lines)
    assert "Read it back with:" in lines
    _ascii(r.output)
    # durable, read on a FRESH connection
    assert _rows(db) == [(KIND3, "last_fire", MGNI_FIRE_ID)]
    assert _keys(db) == (AS_OF_LABEL, MGNI_FIRE_ID, "pipeline_watch_manual")


def test_e17_a_an_apply_whose_stored_row_read_raises_still_prints_its_report(
        tmp_path, monkeypatch) -> None:
    """The stored-row half of the block: `get_correction_for_trade` raising
    AFTER the commit (the service's own reads of it are left alone) is
    contained by the same helper."""
    import swing.data.repos.provenance_corrections as repo
    import swing.trades.cohort_provenance_correction as svc

    runner, cfg, db = _setup(tmp_path, monkeypatch)
    _seed_31(db)
    committed: list = []
    real_correct = svc.correct_fire_provenance
    real_get = repo.get_correction_for_trade

    def correct(*a, **kw):
        out = real_correct(*a, **kw)
        committed.append(out)
        return out

    def get(conn, trade_id):
        if committed:
            raise OSError("planted: the stored-row read failed")
        return real_get(conn, trade_id)

    monkeypatch.setattr(svc, "correct_fire_provenance", correct)
    monkeypatch.setattr(repo, "get_correction_for_trade", get)
    r = runner.invoke(main, _fire(cfg, "--reason", REASON))
    assert r.exit_code == 0, (r.output, r.exception)
    assert len(committed) == 1
    lines = r.output.splitlines()
    assert lines[1] == "provenance correction 1 applied to trade 31."
    (i,) = [n for n, ln in enumerate(lines)
            if ln.startswith("  trades.hypothesis_label")]
    assert lines[i + 1] == _unavailable("OSError")
    _ascii(r.output)
    assert _rows(db) == [(KIND3, "last_fire", MGNI_FIRE_ID)]


def test_e17_b_a_dry_run_whose_registry_read_raises_prints_its_preview(
        tmp_path, monkeypatch) -> None:
    import swing.recommendations.hypothesis_prefill as prefill

    runner, cfg, db = _setup(tmp_path, monkeypatch)
    _seed_31(db)
    monkeypatch.setattr(prefill, "list_decision_nights", _boom)
    r = runner.invoke(main, _fire(cfg, "--reason", REASON, "--dry-run"))
    assert r.exit_code == 0, (r.output, r.exception)
    assert r.exception is None
    lines = r.output.splitlines()
    assert lines[0] == LINE_31
    assert lines[1].startswith("DRY RUN -- nothing written. trade 31")
    (i,) = [n for n, ln in enumerate(lines)
            if ln.startswith("  trades.hypothesis_label")]
    assert repr(AS_OF_LABEL) in lines[i]
    assert lines[i + 1] == _unavailable("RuntimeError")
    assert any("THIS reading is the decision point" in ln for ln in lines)
    _ascii(r.output)
    assert _rows(db) == []
    assert _keys(db) == (None, None, "manual_off_pipeline")


def test_e17_c_an_interrupt_from_the_registry_read_propagates_over_a_durable_row(
        tmp_path, monkeypatch) -> None:
    import click

    import swing.recommendations.hypothesis_prefill as prefill

    runner, cfg, db = _setup(tmp_path, monkeypatch)
    _seed_31(db)

    def interrupted(conn, **kw):
        raise KeyboardInterrupt("planted interrupt in the registry read")

    monkeypatch.setattr(prefill, "list_decision_nights", interrupted)
    r = runner.invoke(main, _fire(cfg, "--reason", REASON),
                      standalone_mode=False)
    assert isinstance(r.exception, click.exceptions.Abort), repr(r.exception)
    assert isinstance(r.exception.__cause__, KeyboardInterrupt)
    assert "planted interrupt" in str(r.exception.__cause__)
    assert "applied to trade 31" not in r.output
    assert "current-registry label unavailable" not in r.output
    assert _rows(db) == [(KIND3, "last_fire", MGNI_FIRE_ID)]
    assert _keys(db) == (AS_OF_LABEL, MGNI_FIRE_ID, "pipeline_watch_manual")


# (d) the raced read keeps PREFILL_UNAVAILABLE_TEXT: K4's
# `test_k4_a_raced_registry_read_prints_the_prefill_text_and_proceeds`, both
# modes, unchanged -- the raced read is answered INSIDE
# `_kind3_current_registry_label`, before the containment sees anything.


# --- Codex R1-2 (declined, pinned): a contained close failure after a durable apply
def test_r1_2_a_close_failure_after_a_durable_apply_keeps_the_report_first_on_stdout(
        tmp_path, monkeypatch) -> None:
    """Reviewer A R1-2 read the COMBINED stream: on a durable apply whose
    connection close then fails, `_close_after_writes` prints its 22-F
    "WARN: the write IS recorded; ..." line BEFORE the report. That line is
    written with `prefer_err=True` (stderr), as on every durable root, so
    the REPORT's first line -- stdout's -- is still the detected kind
    (`L-F12` = D). Measured here on the two streams separately."""
    from tests._22f_proxies import FailingVerbsConn, patch_conn_opener

    runner, cfg, db = _setup(tmp_path, monkeypatch)
    _seed_31(db)
    built = patch_conn_opener(
        monkeypatch, "swing.data.db.connect",
        lambda real: FailingVerbsConn(real, fail_close=True))
    r = runner.invoke(main, _fire(cfg, "--reason", REASON))
    assert sum(p.calls["close"] for p in built) >= 1
    assert r.exit_code == 0, (r.output, repr(r.exception))
    out = r.stdout.splitlines()
    assert out[0] == LINE_31
    assert out[1] == "provenance correction 1 applied to trade 31."
    assert "WARN: the write IS recorded" not in r.stdout
    assert r.stderr.startswith("WARN: the write IS recorded")
    # what R1-2 saw: the COMBINED stream interleaves stderr's WARN first
    assert r.output.startswith("WARN: the write IS recorded")
    _ascii(r.output)
    assert _rows(db) == [(KIND3, "last_fire", MGNI_FIRE_ID)]


# --- L-CHARC-U5 item 1: the two-id mode against a stored kind-3 row -------------
def test_item1_the_two_id_mode_against_a_stored_kind_3_row_refuses_whole(
        tmp_path, monkeypatch) -> None:
    """Kind 1's caller (`--cited-candidate` + `--cited-recommendation`) on
    trade 31 AFTER its kind-3 correction: the whole refusal, measured. The
    request cites the SAME candidate the stored row cites, so the tail says
    so (E21, `L-CHARC-U6`, superseding the "/ row R" acceptance of
    `L-CHARC-U5` item 1); before E21 it read "-- not candidate 21926, which
    this request cites", false on its face."""
    runner, cfg, db = _setup(tmp_path, monkeypatch)
    _seed_31(db)
    applied = runner.invoke(main, _fire(cfg, "--reason", REASON))
    assert applied.exit_code == 0, applied.output
    r = runner.invoke(main, [
        "--config", str(cfg), "journal", "correct-cohort-provenance",
        str(TRADE_31), "--cited-candidate", str(MGNI_FIRE_ID),
        "--cited-recommendation", "7", "--reason", REASON])
    assert r.exit_code == 1, r.output
    assert "Traceback" not in r.output
    assert r.output == (
        "Error: trade 31 already has provenance correction 1 (correction_kind "
        f"{KIND3}, admission tier last_fire), which cites the bounded watch "
        f"fire candidate {MGNI_FIRE_ID} (read by the entry-night resolver at "
        f"the fill session {D}) and no daily_recommendations row -- the "
        "same candidate this request cites. V1 records "
        "provenance ONCE per trade and there is no supersession path: "
        "re-deciding provenance is a different authority question. Nothing "
        "was written.\n")
    assert "/ row 7" not in r.output
    assert " -- not " not in r.output
    _ascii(r.output)
    assert _rows(db) == [(KIND3, "last_fire", MGNI_FIRE_ID)]


# --- K5: no string literal spells a kind or a tier -------------------------------
def _kind_and_tier_literals() -> list[tuple[int, str]]:
    from swing.data.models import (
        PROVENANCE_ADMISSION_TIERS,
        PROVENANCE_CORRECTION_KINDS,
    )

    values = set(PROVENANCE_CORRECTION_KINDS) | set(PROVENANCE_ADMISSION_TIERS)
    assert len(values) == 7
    import swing.cli as cli_module

    tree = ast.parse(Path(cli_module.__file__).read_text(encoding="utf-8"))
    return sorted(
        (node.lineno, node.value) for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
        and node.value in values)


def test_k5_no_string_constant_in_cli_spells_a_kind_or_a_tier() -> None:
    """The seven banked lines (`L-CHARC-R0` D7): a kind or tier compared or
    defaulted by a LITERAL drifts silently from the models constants the
    schema's CHECKs are twinned with. An AST walk, not a grep: docstrings
    and help text that merely mention a value as prose inside a longer
    string are not constants EQUAL to it."""
    assert _kind_and_tier_literals() == []
