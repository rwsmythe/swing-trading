"""Shadow arms (arc 1): the same shadow entries priced under three exit regimes.

Arm A is the nightly engine's own path (simulate's default policy); B and C are the ruled arms
(L-RD-R0). Signal resolution is run.resolve_signal, the ONE path shared with run_harness (CHARC
15); this module only prices and aggregates. Read-only, on demand, never nightly.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from research.harness.shadow_expectancy import constants as c
from research.harness.shadow_expectancy import io, output
from research.harness.shadow_expectancy.exceptions import ShadowExpectancyError
from research.harness.shadow_expectancy.funnel import (
    DetectionLevel,
    SignalOutcome,
    build_funnel,
)
from research.harness.shadow_expectancy.run import (
    _results_row,
    _signal_groups,
    _sim_params,
    resolve_signal,
)
from research.harness.shadow_expectancy.scorecard import (
    ShadowTrade,
    build_hypothesis_scorecard,
)
from research.harness.shadow_expectancy.simulator import (
    ARM_A,
    ARM_B,
    ARM_C,
    ARM_C_NO_ENTRY_BAR,
    SimResult,
    _entry_fill,
    simulate,
)
from swing.data.repos.hypothesis import list_hypotheses

ARMS = ("A", "B", "C")
POLICIES = {"A": ARM_A, "B": ARM_B, "C": ARM_C}
ARMS_EXCLUDED_REASONS = c.ATTRIBUTED_EXCLUDED_REASONS + c.ARM_EXCLUDED_REASONS


@dataclass(frozen=True)
class ArmOutcome:
    terminal: str            # 'closed' | 'open_at_horizon' | 'excluded'
    reason: str | None       # the per-arm exclusion reason; None when priced
    sim: SimResult | None    # None when excluded


def price_policy(rs, policy, *, params) -> ArmOutcome:
    """One priceable signal on one exit policy (lock 4: classified ON THIS ARM)."""
    if rs.terminal != "priceable":
        raise ValueError(f"price_policy needs a priceable signal; got {rs.terminal!r}")
    cand = rs.candidate
    kw = {}
    if policy.stop_source == "candidate":
        stop = cand.initial_stop
        if stop is None:
            return ArmOutcome("excluded", "no_candidate_stop", None)
        if stop >= _entry_fill(cand.pivot, rs.entry_bar):
            return ArmOutcome("excluded", "candidate_stop_at_or_above_entry", None)
        kw["candidate_stop"] = stop
    sim = simulate(pivot=cand.pivot, entry_bar=rs.entry_bar, forward_bars=list(rs.forward_bars),
                   params=params, adr_pct=cand.adr_pct, policy=policy, **kw)
    if sim.degenerate:
        return ArmOutcome("excluded", "degenerate_risk", None)
    return ArmOutcome("open_at_horizon" if sim.open_at_horizon else "closed", None, sim)


def price_signal(rs, *, params) -> dict[str, ArmOutcome]:
    """A priceable signal on each arm, independently."""
    return {arm: price_policy(rs, POLICIES[arm], params=params) for arm in ARMS}


def signal_outcomes_for_arm(rs, arm_outcome: ArmOutcome | None) -> list[SignalOutcome]:
    """The funnel outcomes one signal contributes to ONE arm. The shared terminals (unattributed,
    excluded before entry, never_triggered) are identical on every arm, as run_harness emits
    them; a priceable signal takes that arm's own terminal."""
    if rs.terminal == "unattributed":
        return [SignalOutcome(None, "unattributed", rs.reason)]
    if rs.terminal in ("excluded", "never_triggered"):
        return [SignalOutcome(h, rs.terminal, rs.reason) for h in rs.hyps]
    if arm_outcome is None:
        raise ValueError("a priceable signal needs its arm outcome")
    reason = arm_outcome.reason if arm_outcome.terminal == "excluded" else None
    return [SignalOutcome(h, arm_outcome.terminal, reason) for h in rs.hyps]


def arm_funnels(detection_level, outcomes_by_arm) -> dict[str, dict]:
    """The nightly funnel, built per arm, with the arms reason vocabulary accepted."""
    return {arm: build_funnel(detection_level, signal_outcomes=outcomes_by_arm[arm],
                              excluded_reasons=ARMS_EXCLUDED_REASONS)
            for arm in outcomes_by_arm}


# ------------------------------------------------------------------ run_arms (Task 7b)

PAIRS = (("B-A", "B", "A"), ("C-B", "C", "B"))      # (name, left, right); diff = left - right
PRIMARY_DEPTHS = tuple((("all" if lo == 0 else f">={lo}"), lo) for _l, lo, _h in c.DEPTH_BUCKETS)
FLAG_R = -1.0                                         # the ruling-8 sensitivity score (RD 8)


@dataclass
class ArmRow:
    """One priced (arm, signal, hypothesis) row. `results` is run._results_row's dict, so arm A's
    projection onto RESULTS_HEADER is the nightly results.csv row (brief 1.4)."""
    arm: str
    results: dict
    sim: SimResult
    terminal: str
    stop: float
    risk_per_share: float
    holding_sessions: int
    forward_sessions: int
    depth_bucket: str
    log_state: str
    exit_reason: str
    entry_fill: float
    entry_session: str
    mtm_r: float
    mtm_r_favorable: float
    closed_only_r: float | None
    closed_only_r_favorable: float | None
    entry_bar_stop_touched: bool
    stopped_on_entry_bar: bool
    latched_2r_session: int | None
    ma_existed_at_latch: bool | None
    entry_bar_reached_1r: bool
    entry_bar_latched_2r: bool

    @property
    def key(self):
        return (self.results["run_id"], self.results["ticker"], self.results["hypothesis"])


@dataclass
class ArmsArtifacts:
    rows: list
    per_session_rows: list
    paired_rows: list
    stats: dict
    funnel_by_arm: dict
    scorecard_by_arm: dict
    manifest: dict
    started_iso_utc: str
    paths: dict = field(default_factory=dict)


def depth_bucket(forward_sessions: int) -> str:
    for label, lo, hi in c.DEPTH_BUCKETS:
        if forward_sessions >= lo and (hi is None or forward_sessions < hi):
            return label
    raise ValueError(f"no depth bucket for {forward_sessions}")


# L-RD-E1 condition 2: the rule, in ONE line, beside the open split (manifest and summary).
OPEN_SPLIT_RULE = ("log_state: LOG_TERMINATED only when EVERY observation chain in the signal's "
                   "(run, ticker) group has a terminal last status (" + ", ".join(
                       sorted(c.LOG_TERMINAL_STATUSES)) + "); otherwise LOG_EXTENDING.")


def _log_state(rs) -> str:
    """L-RD-E1 (R1-1): group-level, never the canonical chain alone."""
    return "LOG_TERMINATED" if rs.group_all_chains_terminal else "LOG_EXTENDING"


def _mean_ci(values) -> dict:
    """n, mean, sample sd, a normal 95% interval (None when n < 2) and the SAMPLE_FLOOR_MEAN
    suppression flag. Deterministic (declared limitation 8)."""
    vals = list(values)
    n = len(vals)
    mean = sum(vals) / n if n else None
    if n >= 2:
        sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / (n - 1))
        half = c.CI_Z * sd / math.sqrt(n)
        lo, hi = mean - half, mean + half
    else:
        sd = lo = hi = None
    return {"n": n, "mean": mean, "sd": sd, "ci_low": lo, "ci_high": hi,
            "suppressed": n < c.SAMPLE_FLOOR_MEAN}


def _mean(vals):
    vals = list(vals)
    return sum(vals) / len(vals) if vals else None


def _arm_row(arm, rs, hyp, outcome: ArmOutcome) -> ArmRow:
    sim = outcome.sim
    is_open = sim.open_at_horizon
    if is_open:
        mtm = sim.censoring_scenarios["mtm_at_horizon"]
        mtm_r, mtm_fav = mtm["realistic"], mtm["favorable_reprice"]
        co, co_fav = None, None
    else:
        mtm_r, mtm_fav = sim.realized_r["realistic"], sim.realized_r["favorable_reprice"]
        co, co_fav = mtm_r, mtm_fav
    fwd = len(rs.forward_bars)
    return ArmRow(
        arm=arm,
        results=_results_row(ticker=rs.ticker, detection_date=rs.detection_date,
                             run_id=rs.pipeline_run_id, hypothesis=hyp,
                             bucket=rs.candidate.bucket, sim=sim,
                             entry_bar_weak_close=rs.entry_bar_weak_close),
        sim=sim, terminal=outcome.terminal, stop=sim.initial_stop,
        risk_per_share=sim.risk_per_share, holding_sessions=sim.holding_sessions,
        forward_sessions=fwd, depth_bucket=depth_bucket(fwd),
        log_state=_log_state(rs), exit_reason=sim.exit_reason,
        entry_fill=sim.entry_fill, entry_session=rs.entry_bar.session,
        mtm_r=mtm_r, mtm_r_favorable=mtm_fav, closed_only_r=co, closed_only_r_favorable=co_fav,
        entry_bar_stop_touched=sim.entry_bar_stop_touched,
        stopped_on_entry_bar=sim.stopped_on_entry_bar,
        latched_2r_session=sim.latched_2r_session, ma_existed_at_latch=sim.ma_existed_at_latch,
        entry_bar_reached_1r=sim.entry_bar_reached_1r,
        entry_bar_latched_2r=sim.entry_bar_latched_2r)


def _ledger_rows(arm, ticker, hyp, sim):
    # per_session.csv's expressions (run_harness), with the arm column.
    out = []
    for leg in sim.legs:
        fav = (sim.terminal_fill["favorable_reprice"]
               if (sim.terminal_fill is not None and leg.action == "exit") else leg.price)
        out.append({"arm": arm, "ticker": ticker, "hypothesis": hyp, "action": leg.action,
                    "qty": f"{leg.qty:.4f}", "price": f"{leg.price:.4f}",
                    "price_favorable": f"{fav:.4f}", "session": leg.session})
    return out


def _check_reconciles(funnel, unique_signals, arm):
    unattr = sum(funnel["unattributed"].values())
    per_hyp = sum(card["closed"] + card["open_at_horizon"] + card["never_triggered"]
                  + sum(card["excluded"].values())
                  for card in funnel["per_hypothesis"].values())
    if unattr + per_hyp != unique_signals:
        raise ShadowExpectancyError(
            f"arm {arm}: funnel reconciliation invariant violated: unattributed({unattr}) + "
            f"per_hypothesis_terminals({per_hyp}) != unique_signals({unique_signals})")


def _sens(row: ArmRow, value):
    return FLAG_R if row.entry_bar_stop_touched else value


def _primaries(rows) -> dict:
    out: dict = {}
    for arm in ARMS:
        for hyp in sorted({r.results["hypothesis"] for r in rows if r.arm == arm}):
            hrows = [r for r in rows if r.arm == arm and r.results["hypothesis"] == hyp]
            for scen in ("closed_only", "mtm_at_horizon"):
                for label, lo in PRIMARY_DEPTHS:
                    sel = [r for r in hrows if r.forward_sessions >= lo
                           and (scen == "mtm_at_horizon" or r.terminal == "closed")]
                    real = [r.mtm_r for r in sel]
                    fav = [r.mtm_r_favorable for r in sel]
                    entry = _mean_ci(real)
                    entry["mean_favorable"] = _mean(fav)
                    entry["ruling8_minus1r_mean"] = _mean(_sens(r, r.mtm_r) for r in sel)
                    entry["ruling8_minus1r_mean_favorable"] = _mean(
                        _sens(r, r.mtm_r_favorable) for r in sel)
                    entry["open_share"] = (sum(r.terminal == "open_at_horizon" for r in sel)
                                           / len(sel)) if sel else None
                    out.setdefault(arm, {}).setdefault(hyp, {}).setdefault(scen, {})[label] = entry
    return out


def _age_brackets(rows) -> dict:
    out: dict = {}
    for arm in ARMS:
        for hyp in sorted({r.results["hypothesis"] for r in rows if r.arm == arm}):
            hrows = [r for r in rows if r.arm == arm and r.results["hypothesis"] == hyp]
            for age in c.AGE_BRACKETS:
                sel = [r for r in hrows if r.forward_sessions >= age]
                closed = [r.mtm_r for r in sel if r.terminal == "closed"]
                out.setdefault(arm, {}).setdefault(hyp, {})[str(age)] = {
                    "n_rows": len(sel),
                    "closed_only": _mean_ci(closed),
                    "exit_mix": dict(sorted(Counter(r.exit_reason for r in sel).items())),
                    "open_share": (sum(r.terminal == "open_at_horizon" for r in sel) / len(sel)
                                   if sel else None),
                }
    return out


def _open_split(rows) -> dict:
    out: dict = {}
    for arm in ARMS:
        for hyp in sorted({r.results["hypothesis"] for r in rows if r.arm == arm}):
            for label, _lo, _hi in c.DEPTH_BUCKETS:
                sel = [r for r in rows if r.arm == arm and r.results["hypothesis"] == hyp
                       and r.terminal == "open_at_horizon" and r.depth_bucket == label]
                out.setdefault(arm, {}).setdefault(hyp, {})[label] = {
                    "LOG_EXTENDING": sum(r.log_state == "LOG_EXTENDING" for r in sel),
                    "LOG_TERMINATED": sum(r.log_state == "LOG_TERMINATED" for r in sel),
                }
    return out


def _diagnostics(rows) -> dict:
    out: dict = {}
    for arm in ARMS:
        for hyp in sorted({r.results["hypothesis"] for r in rows if r.arm == arm}):
            hrows = [r for r in rows if r.arm == arm and r.results["hypothesis"] == hyp]
            closed = [r.mtm_r for r in hrows if r.terminal == "closed"]
            wins = sorted((v for v in closed if v > 0), reverse=True)
            gross = sum(wins)
            out.setdefault(arm, {})[hyp] = {
                "win_rate": {"k": len(wins), "n": len(closed)},
                "exit_mix": dict(sorted(Counter(r.exit_reason for r in hrows).items())),
                "top3_gross_profit_share": (sum(wins[:3]) / gross) if gross > 0 else None,
            }
    return out


def _paired(rows, priceable, outcomes_by_signal):
    """RD 9: paired differences on the INTERSECTION (same run_id, ticker, hypothesis, priced on
    both arms of the pair). diff = left - right. Each side of a pair is scored -1.0R in the
    ruling-8 sensitivity when THAT arm carries the flag."""
    by_key = {(r.arm,) + r.key: r for r in rows}
    paired_rows = []
    stats: dict = {}
    for name, left, right in PAIRS:
        pair_rows = []
        drops = []      # (hyp, forward_sessions, "arm:reason")
        for rs in priceable:
            outs = outcomes_by_signal[(rs.pipeline_run_id, rs.ticker)]
            for hyp in rs.hyps:
                key = (rs.pipeline_run_id, rs.ticker, hyp)
                lrow, rrow = by_key.get((left,) + key), by_key.get((right,) + key)
                if lrow is None or rrow is None:
                    for arm in (left, right):
                        if outs[arm].terminal == "excluded":
                            drops.append((hyp, len(rs.forward_bars),
                                          f"{arm}:{outs[arm].reason}"))
                    continue
                both_closed = lrow.terminal == "closed" and rrow.terminal == "closed"
                pr = {
                    "pair": name, "run_id": rs.pipeline_run_id, "ticker": rs.ticker,
                    "hypothesis": hyp, "forward_sessions": lrow.forward_sessions,
                    "depth_bucket": lrow.depth_bucket, "log_state": lrow.log_state,
                    "left_terminal": lrow.terminal, "right_terminal": rrow.terminal,
                    "left_mtm_r": lrow.mtm_r, "right_mtm_r": rrow.mtm_r,
                    "diff_mtm_r": lrow.mtm_r - rrow.mtm_r, "both_closed": both_closed,
                    "diff_closed_only_r": (lrow.closed_only_r - rrow.closed_only_r)
                    if both_closed else None,
                    "diff_mtm_r_ruling8_minus1r": (_sens(lrow, lrow.mtm_r)
                                                   - _sens(rrow, rrow.mtm_r)),
                }
                pair_rows.append(pr)
        paired_rows.extend(pair_rows)
        for hyp in sorted({p["hypothesis"] for p in pair_rows} | {d[0] for d in drops}):
            for label, lo in PRIMARY_DEPTHS:
                sel = [p for p in pair_rows
                       if p["hypothesis"] == hyp and p["forward_sessions"] >= lo]
                closed = [p["diff_closed_only_r"] for p in sel if p["both_closed"]]
                ci = _mean_ci(p["diff_mtm_r"] for p in sel)
                stats.setdefault(name, {}).setdefault(hyp, {})[label] = {
                    "n": ci["n"], "mean_diff_mtm_r": ci["mean"], "sd": ci["sd"],
                    "ci_low": ci["ci_low"], "ci_high": ci["ci_high"],
                    "suppressed": ci["suppressed"],
                    "ruling8_minus1r_mean": _mean(p["diff_mtm_r_ruling8_minus1r"] for p in sel),
                    "left_open_share": (sum(p["left_terminal"] == "open_at_horizon"
                                            for p in sel) / len(sel)) if sel else None,
                    "right_open_share": (sum(p["right_terminal"] == "open_at_horizon"
                                             for p in sel) / len(sel)) if sel else None,
                    "closed_both_n": len(closed),
                    "mean_diff_closed_only_r": _mean(closed),
                    "drops": dict(sorted(Counter(
                        d[2] for d in drops if d[0] == hyp and d[1] >= lo).items())),
                }
    return paired_rows, stats


def _counts(rows, decided: int) -> dict:
    c_rows = [r for r in rows if r.arm == "C"]
    pre = [r for r in c_rows if r.latched_2r_session is not None and r.ma_existed_at_latch is False]
    return {
        "pre_ma_latch": {"n": len(pre),
                         "exit_mix": dict(sorted(Counter(r.exit_reason for r in pre).items()))},
        "entry_bar": {"entry_bar_reached_1r": sum(r.entry_bar_reached_1r for r in c_rows),
                      "entry_bar_latched_2r": sum(r.entry_bar_latched_2r for r in c_rows),
                      "entry_bar_decided": decided},
        "ruling8": {arm: {"stopped_on_entry_bar": sum(r.stopped_on_entry_bar for r in rows
                                                      if r.arm == arm),
                          "entry_bar_stop_touched": sum(r.entry_bar_stop_touched for r in rows
                                                        if r.arm == arm)}
                    for arm in ARMS},
    }


def _decided(c_out: ArmOutcome, c0_out: ArmOutcome) -> bool:
    """RD 1/2: does the entry bar alone decide arm C's outcome on this signal?"""
    if c_out.terminal == "excluded" or c0_out.terminal == "excluded":
        return (c_out.terminal, c_out.reason) != (c0_out.terminal, c0_out.reason)
    a, b = c_out.sim, c0_out.sim
    return ((a.exit_reason, a.holding_sessions, a.realized_r)
            != (b.exit_reason, b.holding_sessions, b.realized_r))


def run_arms(*, db_path, output_dir, source=c.SOURCE,
             partial_session_n=c.PARTIAL_SESSION_N, breakeven_r=c.BREAKEVEN_R_TRIGGER,
             horizon_sessions=c.HORIZON_SESSIONS, only=None) -> ArmsArtifacts:
    """The same shadow entries priced under arms A, B and C. Grouping, order and the per-signal
    resolution are run_harness's own (run._signal_groups, run.resolve_signal); arm A is
    simulate's default policy with run._sim_params, so arm A's rows ARE results.csv's rows."""
    params = _sim_params(partial_session_n=partial_session_n, breakeven_r=breakeven_r,
                         horizon_sessions=horizon_sessions)
    conn = io.open_ro(db_path)
    try:
        registry = list_hypotheses(conn, status_filter="active")
        detections, signal_groups = _signal_groups(conn, source=source, only=only)
        resolved = [resolve_signal(conn, pipeline_run_id=run_id, ticker=ticker, dets=dets,
                                   registry=registry)
                    for (run_id, ticker), dets in signal_groups]
    finally:
        conn.close()
    iso = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")

    collapsed = sum(rs.n_dets - 1 for rs in resolved)
    outcomes_by_arm = {arm: [] for arm in ARMS}
    trades_by_arm = {arm: [] for arm in ARMS}
    rows: list[ArmRow] = []
    ledger: list[dict] = []
    priceable = []
    outcomes_by_signal = {}
    decided = 0
    for rs in resolved:
        if rs.terminal != "priceable":
            for arm in ARMS:
                outcomes_by_arm[arm].extend(signal_outcomes_for_arm(rs, None))
                if rs.terminal == "never_triggered":
                    trades_by_arm[arm].extend(ShadowTrade(
                        hypothesis=h, triggered=False, open_at_horizon=False, realized_r=None,
                        entry_bar_ambiguous=False, holding_sessions=0,
                        censoring_scenarios=None, entry_bar_weak_close=False)
                        for h in rs.hyps)
            continue
        priceable.append(rs)
        outs = price_signal(rs, params=params)
        outcomes_by_signal[(rs.pipeline_run_id, rs.ticker)] = outs
        decided += _decided(outs["C"], price_policy(rs, ARM_C_NO_ENTRY_BAR, params=params))
        for arm in ARMS:
            out = outs[arm]
            outcomes_by_arm[arm].extend(signal_outcomes_for_arm(rs, out))
            if out.terminal == "excluded":
                continue
            for h in rs.hyps:
                rows.append(_arm_row(arm, rs, h, out))
                ledger.extend(_ledger_rows(arm, rs.ticker, h, out.sim))
                trades_by_arm[arm].append(ShadowTrade(
                    hypothesis=h, triggered=True, open_at_horizon=out.sim.open_at_horizon,
                    realized_r=out.sim.realized_r,
                    entry_bar_ambiguous=out.sim.entry_bar_ambiguous,
                    holding_sessions=out.sim.holding_sessions,
                    censoring_scenarios=out.sim.censoring_scenarios,
                    entry_bar_weak_close=rs.entry_bar_weak_close))

    detection_level = DetectionLevel(len(detections), collapsed, len(resolved))
    funnels = arm_funnels(detection_level, outcomes_by_arm)
    for arm in ARMS:
        _check_reconciles(funnels[arm], len(resolved), arm)
    scorecards = {arm: build_hypothesis_scorecard(
        trades_by_arm[arm], sample_floor_mean=c.SAMPLE_FLOOR_MEAN,
        sample_floor_rate=c.SAMPLE_FLOOR_RATE, profit_factor_floor=c.PROFIT_FACTOR_FLOOR)
        for arm in ARMS}
    paired_rows, paired_stats = _paired(rows, priceable, outcomes_by_signal)
    stats = {
        "primaries": _primaries(rows), "age_brackets": _age_brackets(rows),
        "open_split": _open_split(rows), "paired": paired_stats,
        "diagnostics": _diagnostics(rows), "counts": _counts(rows, decided),
    }
    manifest = {
        "harness_version": c.HARNESS_VERSION, "arms_contract_version": 1, "source": source,
        "started_iso_utc": iso,
        "params": {"partial_session_n": partial_session_n, "breakeven_r": breakeven_r,
                   "horizon_sessions": horizon_sessions,
                   "ma_staging": [c.MA_FAST_PERIOD, c.MA_SLOW_PERIOD],
                   "risk_floor_adr_ratio": c.RISK_FLOOR_ADR_RATIO,
                   "arm_policies": {arm: asdict(POLICIES[arm]) for arm in ARMS}},
        "funnel_by_arm": funnels, "scorecard_by_arm": scorecards,
        **stats,
        "open_split_rule": OPEN_SPLIT_RULE,
        "l2_lock_preserved": True,
    }
    paths = _write_artifact(output_dir, iso, rows=rows, ledger=ledger, paired_rows=paired_rows,
                            manifest=manifest)
    return ArmsArtifacts(rows=rows, per_session_rows=ledger, paired_rows=paired_rows,
                         stats=stats, funnel_by_arm=funnels, scorecard_by_arm=scorecards,
                         manifest=manifest, started_iso_utc=iso, paths=paths)


# ------------------------------------------------------------------ the artifact (Task 8)

ARMS_FILES = ("arms_results.csv", "arms_per_session.csv", "arms_paired.csv", "arms_summary.md",
              "arms_manifest.json")
_ROW_EXTRAS = output.ARMS_RESULTS_HEADER[1 + len(output.RESULTS_HEADER):]

# Fixed statements, ASCII only (plan Task 8): RD 7, RD 10 (ii) x2, the RD 10 finding, section 6
# limitation 4, lock 5.
SUMMARY_STATEMENTS = (
    "B minus A is the candidate stop with everything it moves (breakeven and MA-staging "
    "prices), not a pure stop swap.",
    "Arm C closed_only is a resolution-speed number; never read it alone.",
    "Decision-grade for C: mtm_at_horizon and the paired C-B mtm on >= 60 forward sessions, "
    "open share beside each.",
    "The log stops observing 90 sessions after detection; the demand's 126-session horizon "
    "does not exist on this log.",
    "UNDETERMINED is the read's call under the v2.2 gate; this file prints its inputs.",
    "No arm-B or arm-C number is quoted before RD's golden gate.",
)


def _fmt(v) -> str:
    """results.csv's conventions: 4-dp floats, str(bool), str(int); None is empty."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, float):
        return f"{v:.4f}"
    return str(v)


def _results_csv_row(r: ArmRow) -> dict:
    # the RESULTS_HEADER fields are run._results_row's own strings (arm A's ARE results.csv's)
    row = {"arm": r.arm, **r.results}
    for key in _ROW_EXTRAS:
        row[key] = _fmt(getattr(r, key))
    return row


def _paired_csv_row(p: dict) -> dict:
    return {k: _fmt(v) for k, v in p.items()}


def _num(v) -> str:
    return "n/a" if v is None else f"{v:.4f}"


def _mix(d: dict) -> str:
    return ",".join(f"{k}:{v}" for k, v in sorted(d.items())) or "-"


def _summary_lines(m: dict) -> list[str]:
    lines = ["# Shadow arms - summary", "",
             "Mechanical-ruleset SHADOW evidence: the SAME entries priced under three exit arms "
             "(arc 1). Not live hand-traded counts.", "",
             "## Read this first"]
    lines += [f"- {s}" for s in SUMMARY_STATEMENTS]
    lines.append("")
    lines.append("## Funnel per arm")
    for arm in ARMS:
        f = m["funnel_by_arm"][arm]
        lines.append(f"### arm {arm}")
        lines.append(f"  unattributed={sum(f['unattributed'].values())}")
        for hyp, card in sorted(f["per_hypothesis"].items()):
            lines.append(f"  {hyp}: closed={card['closed']} "
                         f"open_at_horizon={card['open_at_horizon']} "
                         f"never_triggered={card['never_triggered']} "
                         f"excluded={_mix(card['excluded'])}")
    lines.append("")
    lines.append("## Primaries (realistic headline; favorable beside; ruling-8 -1R sensitivity "
                 "beside each mean)")
    for arm, by_hyp in sorted(m["primaries"].items()):
        for hyp, by_scen in sorted(by_hyp.items()):
            lines.append(f"### arm {arm} / {hyp}")
            for scen in ("closed_only", "mtm_at_horizon"):
                for label, e in by_scen[scen].items():
                    flag = " [SUPPRESSED n<floor]" if e["suppressed"] else ""
                    lines.append(
                        f"  {scen} [{label}] n={e['n']} mean={_num(e['mean'])} "
                        f"ci95=[{_num(e['ci_low'])}, {_num(e['ci_high'])}] "
                        f"favorable={_num(e['mean_favorable'])} "
                        f"ruling8_minus1r_mean={_num(e['ruling8_minus1r_mean'])} "
                        f"open_share={_num(e['open_share'])}{flag}")
    lines.append("")
    lines.append("## Age brackets (minimum forward sessions; v2.2 gate inputs)")
    for arm, by_hyp in sorted(m["age_brackets"].items()):
        for hyp, by_age in sorted(by_hyp.items()):
            lines.append(f"### arm {arm} / {hyp}")
            for age, e in by_age.items():
                co = e["closed_only"]
                lines.append(
                    f"  fwd>={age}: rows={e['n_rows']} closed_only n={co['n']} "
                    f"mean={_num(co['mean'])} ci95=[{_num(co['ci_low'])}, {_num(co['ci_high'])}] "
                    f"open_share={_num(e['open_share'])} exit_mix={_mix(e['exit_mix'])}")
    lines.append("")
    lines.append("## Open rows: LOG_EXTENDING / LOG_TERMINATED by depth bucket (RD 10 i)")
    lines.append(f"  {OPEN_SPLIT_RULE}")
    for arm, by_hyp in sorted(m["open_split"].items()):
        for hyp, by_bucket in sorted(by_hyp.items()):
            cells = " ".join(f"[{b}] ext={v['LOG_EXTENDING']} term={v['LOG_TERMINATED']}"
                             for b, v in by_bucket.items())
            lines.append(f"  arm {arm} / {hyp}: {cells}")
    lines.append("")
    lines.append("## Paired differences on the intersection (diff = left - right; RD 9)")
    for pair, by_hyp in sorted(m["paired"].items()):
        for hyp, by_depth in sorted(by_hyp.items()):
            lines.append(f"### {pair} / {hyp}")
            for label, e in by_depth.items():
                flag = " [SUPPRESSED n<floor]" if e["suppressed"] else ""
                lines.append(
                    f"  [{label}] n={e['n']} mean_diff_mtm_r={_num(e['mean_diff_mtm_r'])} "
                    f"ci95=[{_num(e['ci_low'])}, {_num(e['ci_high'])}] "
                    f"ruling8_minus1r_mean={_num(e['ruling8_minus1r_mean'])} "
                    f"left_open_share={_num(e['left_open_share'])} "
                    f"right_open_share={_num(e['right_open_share'])} "
                    f"closed_both n={e['closed_both_n']} "
                    f"mean_diff_closed_only_r={_num(e['mean_diff_closed_only_r'])} "
                    f"drops={_mix(e['drops'])}{flag}")
    lines.append("")
    cnt = m["counts"]
    lines.append("## Counts")
    lines.append(f"  pre_ma_latch (arm C, RD 4): n={cnt['pre_ma_latch']['n']} "
                 f"exit_mix={_mix(cnt['pre_ma_latch']['exit_mix'])}")
    eb = cnt["entry_bar"]
    lines.append(f"  entry_bar (arm C, RD 1/2): reached_1r={eb['entry_bar_reached_1r']} "
                 f"latched_2r={eb['entry_bar_latched_2r']} decided={eb['entry_bar_decided']}")
    for arm in ARMS:
        r8 = cnt["ruling8"][arm]
        lines.append(f"  ruling8 arm {arm}: stopped_on_entry_bar={r8['stopped_on_entry_bar']} "
                     f"entry_bar_stop_touched={r8['entry_bar_stop_touched']}")
    lines.append("")
    return lines


def _write_artifact(output_dir, iso, *, rows, ledger, paired_rows, manifest) -> dict:
    """<output_dir>/shadow-arms-<iso>/ and its five files; never the four nightly files (brief
    1.2). exist_ok=False: an arms run never overwrites an earlier run's directory."""
    run_dir = Path(output_dir) / f"{c.ARMS_DIR_PREFIX}{iso}"
    run_dir.mkdir(parents=True, exist_ok=False)
    paths = {"dir": run_dir, **{name: run_dir / name for name in ARMS_FILES}}
    output.write_arms_results_csv([_results_csv_row(r) for r in rows],
                                  paths["arms_results.csv"])
    output.write_arms_per_session_csv(ledger, paths["arms_per_session.csv"])
    output.write_arms_paired_csv([_paired_csv_row(p) for p in paired_rows],
                                 paths["arms_paired.csv"])
    output.write_arms_summary_md(_summary_lines(manifest), paths["arms_summary.md"])
    output.write_arms_manifest_json(manifest, paths["arms_manifest.json"])
    return paths
