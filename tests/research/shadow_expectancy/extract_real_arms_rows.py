"""One-shot extractor of the shadow-arms real-row fixtures (plan section 4). NOT a test module.

Opens the live DB read-only (plain sqlite3, URI `mode=ro`, via the harness's own `io.open_ro`;
never `swing`'s connect, so nothing reaches `ensure_schema`) and, for each named (ticker, run)
signal, emits a literal record: the detection's dates and pattern class, the candidate's bucket /
pivot / initial_stop / adr_pct / close and ALL its `candidate_criteria` rows (so the REAL matcher
attributes it), and the CANONICAL chain's bars with their status columns.

Before writing anything it re-checks every record against the plan's section-4 outcome through the
harness's PRODUCTION functions (collapse, join, attribute, clamp, validate, entry recompute,
`simulate` for arm A). Any mismatch raises: a STOP-and-report, never a re-pick.

Run from the worktree root:
    python -m tests.research.shadow_expectancy.extract_real_arms_rows <live-db>
It (re)writes `real_arms_rows.py` (the 11 signals) and `real_arms_rows_both_open.py` (SSL run 100,
L-RD-Q1b) beside this file.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from research.harness.shadow_expectancy import constants as c
from research.harness.shadow_expectancy import io
from research.harness.shadow_expectancy.attribution import attribute_hypotheses
from research.harness.shadow_expectancy.collapse import collapse_detections
from research.harness.shadow_expectancy.run import _DetView, _series_key
from research.harness.shadow_expectancy.simulator import SimParams, _entry_fill, simulate
from research.harness.shadow_expectancy.validate import clamp_ragged_bars, validate_signal
from swing.data.repos.hypothesis import list_hypotheses

HERE = Path(__file__).resolve().parent

# (ticker, live pipeline_runs.id), in run_harness's group order (run id, then ticker).
SIGNALS = (
    ("GTX", 89), ("WULF", 89), ("TNA", 90), ("UNIT", 96), ("DINO", 97), ("TVTX", 100),
    ("LTH", 104), ("TLYS", 105), ("ARMK", 111), ("CXW", 137), ("GTLB", 204),
)
BOTH_OPEN = (("SSL", 100),)

# Arm A (base code) per signal: (exit_reason, holding_sessions). Source: plan section 4 and
# armsproto.out (prototype A column); GTLB and TLYS carry no prototype holding, so for those two the
# reference is the live nightly results.csv's exit_reason (initial_stop) and realistic_r (-1.0),
# checked below for every signal that has a results.csv row.
EXPECTED_A = {
    ("UNIT", 96): ("initial_stop", 4), ("GTX", 89): ("initial_stop", 5),
    ("WULF", 89): ("initial_stop", 1), ("LTH", 104): ("ma_close_below", 25),
    ("TNA", 90): ("initial_stop", 3), ("CXW", 137): ("ma_close_below", 32),
    ("DINO", 97): ("initial_stop", 1), ("ARMK", 111): ("degenerate_risk", 0),
    ("TVTX", 100): ("ma_close_below", 12), ("GTLB", 204): ("initial_stop", None),
    ("TLYS", 105): ("initial_stop", None),
}
# The live nightly results.csv (exports/research/shadow-expectancy-20261212T033411Z): realistic_r.
NIGHTLY_REALISTIC_R = {
    ("GTX", 89): "-1.0000", ("WULF", 89): "-1.0000", ("TNA", 90): "-1.0000",
    ("UNIT", 96): "-1.0000", ("DINO", 97): "-1.0000", ("TVTX", 100): "7.8397",
    ("LTH", 104): "5.2849", ("TLYS", 105): "-1.0000", ("CXW", 137): "0.1411",
    ("GTLB", 204): "-1.0000",
}
TERMINAL = {"invalidated", "expired", "triggered_closed_at_target", "triggered_closed_at_stop"}


def _params():
    return SimParams(
        initial_shares=c.INITIAL_SHARES, partial_session_n=c.PARTIAL_SESSION_N,
        partial_pct=c.PARTIAL_PCT, breakeven_r_trigger=c.BREAKEVEN_R_TRIGGER,
        maturity_fast_ma_r=c.MATURITY_FAST_MA_R, ma_fast_period=c.MA_FAST_PERIOD,
        ma_slow_period=c.MA_SLOW_PERIOD, horizon_sessions=c.HORIZON_SESSIONS,
        risk_floor_adr_ratio=c.RISK_FLOOR_ADR_RATIO)


def _check(cond, msg):
    if not cond:
        raise SystemExit(f"STOP: fixture re-check failed: {msg}")


def _extract_one(conn, registry, groups, ticker, run_id):
    dets = groups[(run_id, ticker)]
    _check(dets, f"{ticker} run {run_id}: no detections")
    chains, views = {}, []
    for d in dets:
        ch = io.read_observation_chain(conn, d.detection_id)
        chains[d.detection_id] = ch
        views.append(_DetView(d.detection_id, _series_key(ch)))
    res = collapse_detections(views)
    _check(res.exclusion_reason is None, f"{ticker} run {run_id}: {res.exclusion_reason}")
    det = next(d for d in dets if d.detection_id == res.canonical.detection_id)
    cand = io.resolve_candidate(conn, pipeline_run_id=run_id, ticker=ticker)
    _check(cand is not None, f"{ticker} run {run_id}: no candidate join")
    hyps = attribute_hypotheses(cand, registry=registry)
    _check(hyps == ["Broad-watch baseline"], f"{ticker} run {run_id}: hyps {hyps}")
    chain = chains[det.detection_id]
    crit = conn.execute(
        "SELECT cc.criterion_name, cc.layer, cc.result FROM candidate_criteria cc"
        " JOIN candidates ca ON ca.id = cc.candidate_id"
        " JOIN pipeline_runs pr ON pr.evaluation_run_id = ca.evaluation_run_id"
        " WHERE pr.id = ? AND ca.ticker = ? ORDER BY cc.criterion_name",
        (run_id, ticker)).fetchall()
    _check(len(crit) == len(cand.criteria), f"{ticker}: criteria count")
    anchors = json.loads(conn.execute(
        "SELECT structural_anchors_json FROM pattern_detection_events WHERE detection_id = ?",
        (det.detection_id,)).fetchone()[0])
    geo_pivot = (anchors.get("evidence") or {}).get("pivot_price") or 0.0
    bars = []
    for o in chain:
        d = json.loads(o.ohlc_today_json)
        bars.append((o.observation_date, d["open"], d["high"], d["low"], d["close"],
                     d["volume"], d["provider"], o.status, o.status_change_event,
                     o.sessions_since_detection))
    rec = {
        "ticker": ticker, "run_id": run_id, "detection_date": det.detection_date,
        "data_asof_date": det.data_asof_date, "pattern_class": det.pattern_class,
        "geometric_pivot": geo_pivot,
        "bucket": cand.bucket, "pivot": cand.pivot, "initial_stop": cand.initial_stop,
        "adr_pct": cand.adr_pct, "close": cand.close,
        "criteria": tuple(tuple(r) for r in crit),
        "bars": tuple(bars),
    }
    # production entry path (run.py order: parse, clamp, validate, recompute).
    parsed = [io.parse_bar(o.ohlc_today_json, session=o.observation_date) for o in chain]
    parsed, _ = clamp_ragged_bars(parsed, max_pct=c.OHLC_CLAMP_MAX_PCT)
    _check(validate_signal(pivot=cand.pivot, bars=parsed) is None, f"{ticker}: invalid")
    idx = next((i for i, b in enumerate(parsed) if b.high >= cand.pivot), None)
    _check(idx is not None and idx < len(parsed) - 1, f"{ticker}: no priceable entry")
    eb, fwd = parsed[idx], parsed[idx + 1:]
    sim = simulate(pivot=cand.pivot, entry_bar=eb, forward_bars=fwd, params=_params(),
                   adr_pct=cand.adr_pct)
    facts = {"eb": eb, "fwd": fwd, "fill": _entry_fill(cand.pivot, eb), "sim": sim,
             "last_status": chain[-1].status, "cand": cand}
    return rec, facts


def _check_named(key, f):
    ticker, run_id = key
    sim, eb, fwd, fill, cand = f["sim"], f["eb"], f["fwd"], f["fill"], f["cand"]
    exp_exit, exp_hold = EXPECTED_A[key]
    _check(sim.exit_reason == exp_exit, f"{key}: A exit {sim.exit_reason} != {exp_exit}")
    if exp_hold is not None:
        _check(sim.holding_sessions == exp_hold,
               f"{key}: A holding {sim.holding_sessions} != {exp_hold}")
    if key in NIGHTLY_REALISTIC_R:
        _check(f"{sim.realized_r['realistic']:.4f}" == NIGHTLY_REALISTIC_R[key],
               f"{key}: A realistic_r != nightly")
    stop = cand.initial_stop
    if key == ("GTLB", 204):
        _check(eb.open >= cand.pivot and eb.low <= stop, "GTLB: not an open-fill stop-out")
    if key == ("CXW", 137):
        _check(eb.open < cand.pivot and eb.low <= stop, "CXW: not flagged")
        _check(len(fwd) == 70, f"CXW fwd {len(fwd)}")
    if key == ("TLYS", 105):
        _check(eb.low == stop and eb.open < cand.pivot, "TLYS: not the equality row")
    if key in {("TVTX", 100), ("LTH", 104)}:
        _check(fwd[2].close > fill, f"{key}: no session-3 partial")
    if key == ("TNA", 90):
        _check(len(fwd) == 76 and f["last_status"] == "expired", "TNA: not 76 bars / expired")
    if key == ("GTX", 89):
        _check(len(fwd) == 76, f"GTX fwd {len(fwd)}")
    for k in (("GTX", 89), ("TNA", 90), ("UNIT", 96), ("WULF", 89), ("LTH", 104),
              ("DINO", 97), ("ARMK", 111), ("TVTX", 100)):
        if key == k:
            _check(eb.low > stop, f"{key}: unexpected ruling-8 touch")


def _check_both_open(f):
    # L-RD-Q1b: the Task-1 half of the production re-check (B/C open is re-checked at Task 7b).
    eb, fwd, fill = f["eb"], f["fwd"], f["fill"]
    _check(f["last_status"] == "expired", f"SSL chain {f['last_status']}")
    _check(len(fwd) == 20, f"SSL fwd {len(fwd)} != 20")
    _check(fwd[-1].session == "2026-10-16", f"SSL last bar {fwd[-1].session}")
    _check(fwd[2].close > fill, "SSL: no session-3 partial on B")
    _check(eb.low > f["cand"].initial_stop, "SSL: unexpected ruling-8 touch")


def _render(name, records, *, schema, iso, extra_doc, registry_status):
    lines = [
        f'"""{name}: literal fixtures extracted from the LIVE temporal log (mode=ro).',
        "",
        "GENERATED by extract_real_arms_rows.py -- do not edit by hand; re-run the extractor.",
        f"Extracted {iso} from swing.db at schema_version {schema}.",
        extra_doc,
        "Bar tuple: (observation_date, open, high, low, close, volume, provider, status,",
        "status_change_event, sessions_since_detection) -- the CANONICAL chain only.",
        '"""',
        "from __future__ import annotations",
        "",
        "# The LIVE hypothesis_registry status per name. The fixture DB's migrations seed every",
        "# row 'active'; live, 'Sub-A+ VCP-not-formed' is closed. seed() applies these so the REAL",
        "# matcher attributes each record exactly as it does on the live log.",
        f"REGISTRY_STATUS = {registry_status!r}",
        "",
        "RECORDS = (",
    ]
    for r in records:
        lines.append("    {")
        for k, v in r.items():
            if k == "bars":
                lines.append('        "bars": (')
                for b in v:
                    lines.append(f"            {b!r},")
                lines.append("        ),")
            else:
                lines.append(f"        {k!r}: {v!r},")
        lines.append("    },")
    lines.append(")")
    return "\n".join(lines) + "\n"


SEEDER = '''

def seed(conn, records=RECORDS):
    """Seed each record under its OWN pipeline run, in the order given, through testkit."""
    from tests.research.shadow_expectancy.testkit import (
        insert_candidate,
        insert_detection,
        insert_observation,
        insert_pipeline_run,
    )
    live = dict(REGISTRY_STATUS)
    have = dict(conn.execute("SELECT name, status FROM hypothesis_registry").fetchall())
    if set(have) != set(live):
        raise AssertionError(f"fixture registry names {sorted(have)} != live {sorted(live)}")
    for name, status in sorted(live.items()):
        if have[name] != status:
            conn.execute("UPDATE hypothesis_registry SET status = ? WHERE name = ?",
                         (status, name))
    ids = {}
    for r in records:
        eval_id = insert_candidate(
            conn, ticker=r["ticker"], bucket=r["bucket"], pivot=r["pivot"],
            initial_stop=r["initial_stop"], close=r["close"], criteria=r["criteria"],
            adr_pct=r["adr_pct"])
        pr_id = insert_pipeline_run(conn, eval_id)
        det_id = insert_detection(
            conn, ticker=r["ticker"], pipeline_run_id=pr_id, pivot=r["geometric_pivot"],
            data_asof_date=r["data_asof_date"], detection_date=r["detection_date"],
            pattern_class=r["pattern_class"])
        for (d, o, h, lo, cl, v, prov, status, event, since) in r["bars"]:
            insert_observation(conn, det_id, d, o=o, h=h, l=lo, c=cl, status=status,
                               event=event, sessions_since=since, v=v, provider=prov)
        ids[r["ticker"]] = pr_id
    conn.commit()
    return ids


def record(ticker, records=RECORDS):
    return next(r for r in records if r["ticker"] == ticker)
'''


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    db = argv[0]
    conn = io.open_ro(db)
    schema = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
    registry = list_hypotheses(conn, status_filter="active")
    groups = defaultdict(list)
    for d in io.list_pipeline_detections(conn, source=c.SOURCE):
        groups[(d.pipeline_run_id, d.ticker)].append(d)
    iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    registry_status = tuple(conn.execute(
        "SELECT name, status FROM hypothesis_registry ORDER BY id").fetchall())
    main_recs = []
    for key in SIGNALS:
        rec, facts = _extract_one(conn, registry, groups, key[0], key[1])
        _check_named(key, facts)
        main_recs.append(rec)
        print(f"OK {key[0]} run {key[1]}: A={facts['sim'].exit_reason}/"
              f"{facts['sim'].holding_sessions} fwd={len(facts['fwd'])} "
              f"chain={facts['last_status']}")
    both_recs = []
    for key in BOTH_OPEN:
        rec, facts = _extract_one(conn, registry, groups, key[0], key[1])
        _check_both_open(facts)
        both_recs.append(rec)
        print(f"OK {key[0]} run {key[1]} (both-open, Task-1 half): fwd={len(facts['fwd'])} "
              f"last={facts['fwd'][-1].session} chain={facts['last_status']} "
              f"A={facts['sim'].exit_reason}")
    conn.close()
    (HERE / "real_arms_rows.py").write_text(
        _render("real_arms_rows", main_recs, schema=schema, iso=iso,
                extra_doc="The 11 signals of plan section 4; the lock-1 golden is built from "
                          "this module only.",
                registry_status=registry_status) + SEEDER, encoding="utf-8")
    (HERE / "real_arms_rows_both_open.py").write_text(
        _render("real_arms_rows_both_open", both_recs, schema=schema, iso=iso,
                extra_doc="SSL run 100 (L-RD-Q1b), used ONLY by test_paired_mtm_both_open.",
                registry_status=registry_status) + SEEDER, encoding="utf-8")
    print("wrote real_arms_rows.py and real_arms_rows_both_open.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
