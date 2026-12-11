"""D108 Reviewer A round 2, R2-1 -- BRANCH V (CHARC 20261211T121655Z; RD
20261211T121738Z, no dissent): the CLI's implicit prefill passes ONE bound
night.

With neither ``--hypothesis`` nor ``--decision-candidate``, the CLI used to
take the LABEL from its own read and leave the CANDIDATE to the service's
fallback (``entry.py`` the ``default_night`` attach), so a same-session run
landing between the two reads wrote two nights' keys. Under V the CLI, when
it prefills the label itself AND its read has a ``default_night`` (the aplus
and watch arms), passes the ``DecisionNightVerdict`` built by the SAME builder
``--decision-candidate <default>`` uses (``swing.cli._decision_night_verdict``:
one builder, two callers).

NOT in scope, each pinned here: the resting and off arms (no default night:
no verdict, unset keys); ``--hypothesis`` without ``--decision-candidate`` (no
verdict, the typed label, the candidate from the service's default as
before); a raced prefill read (no label was prefilled: no verdict, the degrade
as before).

THE LATCHED PATH is pinned at the SERVICE: the CLI's ``EntryRequest`` carries
no Schwab envelope (``swing/cli.py``'s ``trade_entry_cmd`` has no option for
one and sets neither ``schwab_source_value_json`` nor ``fill_origin``), so
``record_entry`` never reserves and never latches a CLI entry. The verdict
the CLI builds is handed to a latched request instead.
"""
from __future__ import annotations

import ast
import logging
from datetime import date
from pathlib import Path

from swing.data.db import connect
from tests.cli.test_d108_trade_entry_night import OFF, _db, _enter, _keys, _setup
from tests.trades._d108_worlds import (
    APLUS_H1,
    D,
    D_PLUS_1,
    MGNI_FIRE_ID,
    MGNI_SKIP_ID,
    WATCH_NO_MATCH,
    add_row,
    add_run,
    build_w0,
)

# The H2 suggestion for 21926 (eval 218) against the live registry, and the
# baseline suggestion for a WATCH_NO_MATCH row (non-pass {adr,
# proximity_20ma, tightness}); both measured through `list_decision_nights`
# on W0 at D (2026-12-11).
H2_LABEL = "Near-A+ defensible: extension test (watch); failed: proximity_20ma"
BASELINE_LABEL = (
    "Broad-watch baseline (watch); failed: adr, proximity_20ma, tightness")


def _spy(monkeypatch) -> list:
    """Every ``EntryRequest`` the CLI hands ``record_entry`` (imported at the
    call, so patched on its module); the real service still runs."""
    import swing.trades.entry as entry_mod

    real = entry_mod.record_entry
    seen: list = []

    def _record(conn, req, **kw):
        seen.append(req)
        return real(conn, req, **kw)

    monkeypatch.setattr(entry_mod, "record_entry", _record)
    return seen


def _plant_same_arm_last_word(monkeypatch, db_path) -> list[int]:
    """A same-session D complete run (limitation 4's shape: session D, started
    on D at 06:30 HST, after eval 218's 17:30 run on D-1) carrying MGNI as
    ``watch`` with a DIFFERENT label (WATCH_NO_MATCH -> the baseline), committed
    on a second connection the first time ``record_entry`` reads its night.
    The CLI carries no envelope, so that read is the service's preliminary
    ``resolve_trade_origin`` and the CLI's own read never sees the run."""
    import swing.trades.entry as entry_mod

    real = entry_mod.resolve_trade_origin
    planted: list[int] = []

    def _racing(conn, ticker, entry_path, **kw):
        if not planted:
            other = connect(db_path)
            try:
                add_run(other, 240, D, asof="2026-12-09",
                        run_ts="2026-12-10T06:30:00",
                        finished="2026-12-10T06:35:00", pipeline_id=250)
                planted.append(add_row(other, 240, "watch",
                                       criteria=WATCH_NO_MATCH))
                other.commit()
            finally:
                other.close()
        return real(conn, ticker, entry_path, **kw)

    monkeypatch.setattr(entry_mod, "resolve_trade_origin", _racing)
    return planted


# --- (1) THE RACE: one night's keys -----------------------------------------
def test_v_a_same_arm_race_writes_one_nights_candidate_and_label(
        tmp_path, monkeypatch):
    """W0, ``--entry-date`` D, no flag. The CLI reads D's night (last word
    eval 218, MGNI ``watch`` 21926) and prefills 21926's H2 label. A
    same-session D run (eval 240) then lands carrying MGNI ``watch`` with the
    BASELINE label; the arm stays ``watch``, so the arm check passes.

    PRE-FIX (measured at ``6e0138a6``): exit 0 and
    ``[('pipeline_watch_manual', 22295, H2_LABEL)]`` -- the NEW night's
    candidate (22295, eval 240, attached by the service's fallback from ITS
    read) beside the OLD night's label (21926's, from the CLI's read): two
    nights in one row.

    POST-FIX: ``[('pipeline_watch_manual', 21926, H2_LABEL)]`` -- candidate
    and label of ONE night, 21926 (eval 218), the night the CLI's read saw.
    Why that night: the verdict carries it, it is still inside the window
    (the watch arm offers the ticker's newest watch rows at or before D:
    22295 and 21926), and its bucket (``watch``) pairs with the origin the
    service derives (``pipeline_watch_manual``), so the D102 block writes it
    -- limitation 13's same-arm case, now with a consistent pair, and no
    refusal (RD relies on that). By the H2 read rule the row reads on LINE 3:
    21926's eval (218) is strictly earlier than the last complete evaluation
    at or before the fill (eval 240), although nothing was named."""
    seen = _spy(monkeypatch)
    runner, cfg = _setup(tmp_path, build_w0)
    planted = _plant_same_arm_last_word(monkeypatch, _db(cfg))
    result = _enter(runner, cfg, D)
    assert planted == [MGNI_SKIP_ID + 1], "the race plant never ran"
    assert result.exit_code == 0, result.output
    assert f"Pre-filled --hypothesis: {H2_LABEL} (eval 218, session {D})" in (
        result.output)
    assert _keys(cfg) == [("pipeline_watch_manual", MGNI_FIRE_ID, H2_LABEL)]
    (req,) = seen
    assert req.decision_night is not None
    assert req.decision_night.candidate_id == MGNI_FIRE_ID
    # The night the plant brought really is a different label (else the
    # race could not show two nights).
    assert H2_LABEL != BASELINE_LABEL


def test_v_the_implicit_default_is_the_decision_candidate_verdict(
        tmp_path, monkeypatch):
    """One builder, two callers: with no flag on the watch arm the CLI passes
    EXACTLY the verdict ``--decision-candidate <default>`` passes, and the
    row is the same (C2's). PRE-FIX: ``decision_night`` None on the implicit
    run (the label alone was passed)."""
    from swing.trades.entry import DecisionNightVerdict

    verdicts = []
    rows = []
    for name, extra in (("implicit", ()),
                        ("named", ("--decision-candidate",
                                   str(MGNI_FIRE_ID)))):
        seen = _spy(monkeypatch)
        runner, cfg = _setup(tmp_path, build_w0, name)
        result = _enter(runner, cfg, D, *extra)
        assert result.exit_code == 0, result.output
        (req,) = seen
        verdicts.append(req.decision_night)
        rows.append(_keys(cfg))
        monkeypatch.undo()
    assert verdicts[0] == verdicts[1] == DecisionNightVerdict(
        refusal=None, chosen_id=MGNI_FIRE_ID, candidate_id=MGNI_FIRE_ID,
        label=H2_LABEL, bucket="watch")
    assert rows[0] == rows[1] == [
        ("pipeline_watch_manual", MGNI_FIRE_ID, H2_LABEL)]


def test_v_the_aplus_arm_passes_its_default_verdict(tmp_path, monkeypatch):
    """The aplus arm (W13 R4's world: D-1 watch, D aplus, D+1 watch, entry
    D): the verdict names the D aplus row with bucket ``aplus``; the row is
    W13 R4's. PRE-FIX: ``decision_night`` None."""
    holder = {}

    def world(conn):
        add_run(conn, 217, "2026-12-09")
        add_row(conn, 217, "watch")
        add_run(conn, 218, D)
        holder["aplus"] = add_row(conn, 218, "aplus", criteria=APLUS_H1)
        add_run(conn, 219, D_PLUS_1)
        add_row(conn, 219, "watch")
    seen = _spy(monkeypatch)
    runner, cfg = _setup(tmp_path, world)
    result = _enter(runner, cfg, D)
    assert result.exit_code == 0, result.output
    (req,) = seen
    night = req.decision_night
    assert (night.refusal, night.chosen_id, night.candidate_id, night.bucket) == (
        None, holder["aplus"], holder["aplus"], "aplus")
    ((origin, cand, label),) = _keys(cfg)
    assert (origin, cand, label) == ("pipeline_aplus", holder["aplus"],
                                     night.label)
    assert label is not None


def test_v_a_default_night_whose_label_is_none_still_travels_bound(
        tmp_path, monkeypatch):
    """The ENCODING'S READING of the scope, pinned: "prefills the label
    itself" is the ruling's own parenthesis (neither flag given), so a default
    night whose suggestion is None (nothing matched) still travels as the
    bound verdict with ``label=None`` -- what ``--decision-candidate
    <default>`` builds for that night. No prefill line is printed and
    ``--hypothesis`` stays None. The world: D aplus with NO criteria rows (an
    aplus row with no risk layer matches neither H1 nor H4, so the suggestion
    is None; a synthetic shape -- every evaluated production row carries the
    risk layer). The row is the same on both sides: ``('pipeline_aplus',
    <the D row>, None)``. PRE-FIX: ``decision_night`` None."""
    from tests.trades._d108_worlds import EMITTER_NO_CRITERIA

    holder = {}

    def world(conn):
        add_run(conn, 218, D)
        holder["aplus"] = add_row(conn, 218, "aplus",
                                  criteria=EMITTER_NO_CRITERIA)
    seen = _spy(monkeypatch)
    runner, cfg = _setup(tmp_path, world)
    result = _enter(runner, cfg, D)
    assert result.exit_code == 0, result.output
    assert "Pre-filled" not in result.output
    (req,) = seen
    assert req.hypothesis_label is None
    night = req.decision_night
    assert night is not None
    assert (night.refusal, night.chosen_id, night.candidate_id, night.label,
            night.bucket) == (None, holder["aplus"], holder["aplus"], None,
                              "aplus")
    assert _keys(cfg) == [("pipeline_aplus", holder["aplus"], None)]


# --- (2)(a) NOT in scope: the resting and off arms ---------------------------
def test_v_not_the_resting_arm(tmp_path, monkeypatch):
    """W0, ``--entry-date`` D+1: the resting arm has no default night (the
    fire is never the default). No verdict, unset keys, the resting line (C5).
    Green on both sides BY DESIGN; an implementation verdicting the fire
    writes ``('pipeline_watch_manual', 21926, <as-of label>)`` here."""
    seen = _spy(monkeypatch)
    runner, cfg = _setup(tmp_path, build_w0)
    result = _enter(runner, cfg, D_PLUS_1)
    assert result.exit_code == 0, result.output
    (req,) = seen
    assert req.decision_night is None
    assert req.hypothesis_label is None
    assert req.entry_night_arm == "resting_fire"
    assert _keys(cfg) == [OFF]
    assert "No --hypothesis pre-filled" in result.output


def test_v_not_the_off_arm(tmp_path, monkeypatch):
    """D skip only, entry D: the off arm offers nothing and has no default
    night. No verdict, unset keys. Green on both sides BY DESIGN."""
    def world(conn):
        add_run(conn, 218, D)
        add_row(conn, 218, "skip", cid=MGNI_SKIP_ID)
    seen = _spy(monkeypatch)
    runner, cfg = _setup(tmp_path, world)
    result = _enter(runner, cfg, D)
    assert result.exit_code == 0, result.output
    (req,) = seen
    assert req.decision_night is None
    assert req.hypothesis_label is None
    assert req.entry_night_arm == "off"
    assert _keys(cfg) == [OFF]
    assert "Pre-filled" not in result.output


# --- (2)(b) NOT in scope: --hypothesis typed, no --decision-candidate --------
def test_v_not_a_typed_hypothesis(tmp_path, monkeypatch):
    """W0, entry D, ``--hypothesis "my label"``: the operator's label beside
    the framework's night by his own act. No verdict; the typed label; the
    candidate from the service's default night (21926), as before V. Green on
    both sides BY DESIGN; an implementation verdicting the default here
    writes H2_LABEL over the typed one."""
    seen = _spy(monkeypatch)
    runner, cfg = _setup(tmp_path, build_w0)
    result = _enter(runner, cfg, D, "--hypothesis", "my label")
    assert result.exit_code == 0, result.output
    (req,) = seen
    assert req.decision_night is None
    assert req.hypothesis_label == "my label"
    assert _keys(cfg) == [("pipeline_watch_manual", MGNI_FIRE_ID, "my label")]
    assert "Pre-filled" not in result.output


# --- (3) NOT in scope: a raced prefill read ----------------------------------
def test_v_not_a_raced_prefill_read(tmp_path, monkeypatch):
    """W0, entry D, no flag, the label read races (``CohortReadRacedError``
    AFTER the night is handed back, the function's contract): no label was
    prefilled, so no verdict; the degrade line; the entry proceeds with the
    service's default night and a NULL label, as before V. Green on both
    sides BY DESIGN; an implementation verdicting ``entry_night``'s default
    here would pass a label nobody read."""
    import swing.recommendations.hypothesis_prefill as prefill_mod
    from swing.metrics.cohort import CohortReadRacedError
    from swing.recommendations.hypothesis_prefill import (
        PREFILL_UNAVAILABLE_TEXT,
    )

    def _raced_after_the_night_read(conn, *, ticker, entry_date,
                                    night_out=None, **_kw):
        from swing.trades.origin import resolve_entry_night
        night = resolve_entry_night(conn, ticker=ticker, entry_date=entry_date)
        if night_out is not None:
            night_out.append(night)
        raise CohortReadRacedError((999,))

    seen = _spy(monkeypatch)
    runner, cfg = _setup(tmp_path, build_w0)
    monkeypatch.setattr(prefill_mod, "list_decision_nights",
                        _raced_after_the_night_read)
    result = _enter(runner, cfg, D)
    assert result.exit_code == 0, result.output
    assert PREFILL_UNAVAILABLE_TEXT in result.output
    (req,) = seen
    assert req.decision_night is None
    assert req.hypothesis_label is None
    assert _keys(cfg) == [("pipeline_watch_manual", MGNI_FIRE_ID, None)]


# --- one builder: no second construction -------------------------------------
def test_v_one_builder_constructs_the_validated_verdict():
    """CHARC: "built by the SAME code path --decision-candidate <default>
    uses. One builder, two callers; no second construction." In
    ``swing/cli.py`` exactly ONE ``DecisionNightVerdict(...)`` call passes
    ``refusal=None``, and it sits in ``_decision_night_verdict``. PRE-FIX: the
    one such call sat inline in ``trade_entry_cmd``."""
    import swing.cli as cli_mod

    tree = ast.parse(Path(cli_mod.__file__).read_text(encoding="utf-8"))
    hits = []
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef):
            continue
        for node in ast.walk(fn):
            if (isinstance(node, ast.Call)
                    and getattr(node.func, "id", None) == "DecisionNightVerdict"
                    and any(k.arg == "refusal"
                            and isinstance(k.value, ast.Constant)
                            and k.value.value is None
                            for k in node.keywords)):
                hits.append((fn.name, node.lineno))
    # A nested function is walked from its parent too; keep the innermost.
    innermost = {line: name for name, line in hits}
    assert sorted(set(innermost.values())) == ["_decision_night_verdict"], hits
    assert len(innermost) == 1, hits


# --- the latched path (at the service: the CLI carries no envelope) ---------
def test_v_a_latched_entry_logs_a_differing_default_and_writes_the_latch(
        tmp_path, caplog):
    """22-A's latch world (FTRE fire, eval 121, session 2026-07-20, accepted
    and linked; fill 2026-07-27). The verdict is the one the CLI builds for
    the entry date's DEFAULT night (``list_decision_nights`` -> the default
    -> ``_decision_night_verdict``), with the CLI's arm claim.

    - ``differs``: a later complete run (eval 122, session 2026-07-24) carries
      FTRE ``aplus`` again, so the default night is that NEW row, not the
      latched fire: exactly ONE D102 warning ("differs from the latched
      fire"), and the row is the latch's keys.
    - ``same``: no later run; the default night IS the latched fire: no
      warning, the latch's keys.

    Each row equals the same entry with NO verdict (the latch wins). PRE-FIX:
    ``AttributeError`` (no builder); the CLI passed no verdict on an implicit
    prefill, so no line was logged (unreachable on the CLI, see the module
    docstring)."""
    import swing.cli as cli_mod
    from swing.recommendations.hypothesis_prefill import list_decision_nights
    from swing.trades.origin import resolve_entry_night
    from tests._latch_probe_world_22a import (
        FILL_SESSION,
        TICKER,
        accept_and_link,
        seed_fire,
    )
    from tests.trades._cohort_provenance_fixtures import seed_pipeline_run
    from tests.trades.test_22a_task9_entry_wiring import (
        ACCEPT_SESSION,
        build_world,
        written,
    )
    from tests.trades.test_22a_task9_entry_wiring import enter as enter_22a
    from tests.trades.test_22a_task9_entry_wiring import req as req_22a

    for case in ("differs", "same"):
        rows = []
        for with_verdict in (False, True):
            conn, cfg, fire_id = build_world(
                tmp_path, f"{case}-{int(with_verdict)}")
            accept_and_link(conn, fire_id, session=ACCEPT_SESSION)
            if case == "differs":
                seed_fire(conn, run_id=122, action_session=date(2026, 7, 24))
                seed_pipeline_run(
                    conn, evaluation_run_id=122, data_asof_date="2026-07-23",
                    action_session_date="2026-07-24",
                    started_ts="2026-07-23T17:30:26",
                    finished_ts="2026-07-23T17:44:45")
            conn.commit()
            night = resolve_entry_night(conn, ticker=TICKER,
                                        entry_date=FILL_SESSION.isoformat())
            assert night.arm == "aplus"
            assert (night.default_night.candidate_id != fire_id) is (
                case == "differs")
            over = {}
            if with_verdict:
                nights = list_decision_nights(
                    conn, ticker=TICKER, entry_date=FILL_SESSION.isoformat(),
                    starting_equity=7500.0)
                (default,) = [n for n in nights if n.candidate_id
                              == night.default_night.candidate_id]
                over = {"decision_night": cli_mod._decision_night_verdict(
                    default), "entry_night_arm": night.arm}
            caplog.clear()
            with caplog.at_level(logging.WARNING):
                result = enter_22a(conn, cfg, req_22a(**over))
            rows.append(written(conn, result.trade_id))
            d102 = [r for r in caplog.records
                    if "differs from the latched fire" in r.getMessage()]
            expected = 1 if (with_verdict and case == "differs") else 0
            assert len(d102) == expected, (case, with_verdict, d102)
            assert not [r for r in caplog.records
                        if "arm change" in r.getMessage()]
            conn.close()
        assert rows[0] == rows[1], case
        assert rows[1][1] == fire_id, "the latch's candidate was written"
