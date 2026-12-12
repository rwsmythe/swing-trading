from __future__ import annotations

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from research.harness.shadow_expectancy import constants as c
from research.harness.shadow_expectancy import io, output
from research.harness.shadow_expectancy.attribution import attribute_hypotheses
from research.harness.shadow_expectancy.collapse import collapse_detections
from research.harness.shadow_expectancy.exceptions import ShadowExpectancyError
from research.harness.shadow_expectancy.funnel import (
    DetectionLevel,
    SignalOutcome,
    build_funnel,
)
from research.harness.shadow_expectancy.scorecard import (
    ShadowTrade,
    build_hypothesis_scorecard,
)
from research.harness.shadow_expectancy.simulator import SimParams, simulate
from research.harness.shadow_expectancy.validate import (
    clamp_ragged_bars,
    validate_signal,
)
from swing.data.repos.hypothesis import list_hypotheses


@dataclass
class _DetView:
    detection_id: int
    bars: tuple   # date-ascending ((observation_date, open, high, low, close), ...)


def _ohlc_tuple(j):
    d = json.loads(j)
    return (d["open"], d["high"], d["low"], d["close"])


def _series_key(chain):
    return tuple((o.observation_date,) + _ohlc_tuple(o.ohlc_today_json) for o in chain)


@dataclass(frozen=True)
class ResolvedSignal:
    """One (pipeline_run, ticker) signal resolved up to pricing (CHARC 15)."""
    pipeline_run_id: int | None
    ticker: str
    n_dets: int
    terminal: str                 # 'unattributed' | 'excluded' | 'never_triggered' | 'priceable'
    reason: str | None            # the funnel reason for the first three; None when priceable
    hyps: tuple = ()
    candidate: object = None
    clamp_events: tuple = ()      # non-empty only for signals that reached the clamp step
    canonical_detection_id: int | None = None
    detection_date: str | None = None
    chain_last_status: str | None = None   # the CANONICAL chain's last status
    # L-RD-E1 (R1-1): True iff EVERY chain in the (run, ticker) group has a last status in
    # LOG_TERMINAL_STATUSES (an empty chain is not terminal: it can still be observed). A sibling
    # that is still observed can outgrow the canonical, so only the whole group is permanent.
    # Read by the arms log_state only; run_harness never reads it (lock 1).
    group_all_chains_terminal: bool | None = None
    entry_bar: object = None
    forward_bars: tuple = ()
    entry_bar_weak_close: bool = False


def resolve_signal(conn, *, pipeline_run_id, ticker, dets, registry) -> ResolvedSignal:
    """run_harness's per-signal resolution, in its order (collapse, join, attribute, missing
    observations, clamp, validate, entry recompute, forward depth). Pure read of the log."""
    base = {"pipeline_run_id": pipeline_run_id, "ticker": ticker, "n_dets": len(dets)}

    # collapse = pure BAR-SOURCE choice (longest chain, tie low id); strict date-prefix gate.
    views = []
    chains = {}
    for d in dets:
        chain = io.read_observation_chain(conn, d.detection_id)
        chains[d.detection_id] = chain
        views.append(_DetView(d.detection_id, _series_key(chain)))
    res = collapse_detections(views)
    if res.exclusion_reason is not None:
        # inconsistent_detection_series (substrate-integrity) -> unattributed bucket.
        return ResolvedSignal(**base, terminal="unattributed", reason=res.exclusion_reason)
    canonical_id = res.canonical.detection_id
    canonical_chain = chains[canonical_id]
    where = {
        "canonical_detection_id": canonical_id,
        "detection_date": next(d.detection_date for d in dets if d.detection_id == canonical_id),
        "chain_last_status": canonical_chain[-1].status if canonical_chain else None,
        "group_all_chains_terminal": all(
            bool(ch) and ch[-1].status in c.LOG_TERMINAL_STATUSES for ch in chains.values()),
    }

    # join: candidate row absent -> no_candidate_join (decided HERE, not in collapse; 3.3).
    candidate = io.resolve_candidate(conn, pipeline_run_id=pipeline_run_id, ticker=ticker)
    if candidate is None:
        return ResolvedSignal(**base, **where, terminal="unattributed",
                              reason="no_candidate_join")

    # attribute.
    hyps = attribute_hypotheses(candidate, registry=registry)
    if not hyps:
        return ResolvedSignal(**base, **where, terminal="unattributed",
                              reason="matched_no_hypothesis", candidate=candidate)
    if len(hyps) > 1:
        return ResolvedSignal(**base, **where, terminal="unattributed", reason="multi_match",
                              candidate=candidate)
    att = {**base, **where, "hyps": tuple(hyps), "candidate": candidate}

    # canonical bar series (longest chain), date-ascending, parsed.
    all_bars = [io.parse_bar(o.ohlc_today_json, session=o.observation_date)
                for o in canonical_chain]

    # zero frozen observations on the canonical chain -> missing_observations (per-hypothesis;
    # the reason reserved in ATTRIBUTED_EXCLUDED_REASONS for exactly this). Checked BEFORE
    # validate/recompute: with no bars there is nothing to price and nothing that justifies
    # calling the signal `never_triggered` -- routing an attributed zero-observation signal to
    # never_triggered would silently seat a phantom 0R non-trigger in the scorecard
    # denominator (a honesty bug; Codex executing-review R1-major). Precedence note: an empty
    # chain is classified as a data-DEPTH fault here even if the pivot is also null/<=0; with
    # no bars the depth fault is the primary, more-informative classification.
    if not all_bars:
        return ResolvedSignal(**att, terminal="excluded", reason="missing_observations")

    # 19-D reader-side epsilon clamp (brief 2b): widen sub-threshold OHLC shape violations
    # BEFORE validation so a sub-cent ragged bar no longer excludes the whole signal. The
    # immutable log is untouched -- this mutates only the in-memory canonical chain. Applied
    # AFTER collapse (collapse compares verbatim log OHLC via _series_key), so dedup / canonical
    # choice are unaffected.
    all_bars, clamp_events = clamp_ragged_bars(all_bars, max_pct=c.OHLC_CLAMP_MAX_PCT)
    att["clamp_events"] = tuple(clamp_events)

    # validate BEFORE the recompute (Codex M5 order): a null/<=0 pivot is caught as
    # no_candidate_pivot before the recompute dereferences it; bad frozen bars -> invalid_ohlc.
    # Both route PER-HYPOTHESIS (post-attribution), in ATTRIBUTED_EXCLUDED_REASONS.
    reason = validate_signal(pivot=candidate.pivot, bars=all_bars)
    if reason is not None:
        return ResolvedSignal(**att, terminal="excluded", reason=reason)

    # entry RECOMPUTE (spec 2.1): first canonical bar whose high >= candidate.pivot.
    entry_idx = next((i for i, b in enumerate(all_bars)
                      if b.high >= candidate.pivot), None)
    if entry_idx is None:
        return ResolvedSignal(**att, terminal="never_triggered", reason="never_triggered")
    if entry_idx == len(all_bars) - 1:
        # zero-forward-depth (Codex R1-#3): trigger on the last bar -> forward_bars empty.
        # Exclude per-hypothesis; do NOT call simulate (it would fabricate a 0R MTM).
        return ResolvedSignal(**att, terminal="excluded", reason="insufficient_forward_depth")

    entry_bar = all_bars[entry_idx]
    return ResolvedSignal(
        **att, terminal="priceable", reason=None, entry_bar=entry_bar,
        forward_bars=tuple(all_bars[entry_idx + 1:]),
        entry_bar_weak_close=entry_bar.close < candidate.pivot)   # 2.2 annotation only


def _signal_groups(conn, *, source, only):
    """The detections and their (pipeline_run_id, ticker) signal groups, in run_harness's order
    (CHARC 15: the grouping is shared with the arms run, never copied)."""
    detections = io.list_pipeline_detections(conn, source=source)
    # Codex R1-M2: apply the --only ticker filter UP FRONT so total_detections,
    # unique_signals, and collapsed_duplicate all derive from the same filtered set
    # (the detection-level funnel must reconcile under --only too).
    if only:
        detections = [d for d in detections if d.ticker in only]

    # group detections by (pipeline_run_id, ticker).
    groups: dict[tuple, list] = defaultdict(list)
    for d in detections:
        groups[(d.pipeline_run_id, d.ticker)].append(d)
    return detections, sorted(groups.items(), key=lambda kv: (kv[0][0] or -1, kv[0][1]))


def _sim_params(*, partial_session_n, breakeven_r, horizon_sessions) -> SimParams:
    """The arm-A SimParams run_harness prices with (CHARC 15: shared with the arms run)."""
    return SimParams(
        initial_shares=c.INITIAL_SHARES, partial_session_n=partial_session_n,
        partial_pct=c.PARTIAL_PCT, breakeven_r_trigger=breakeven_r,
        maturity_fast_ma_r=c.MATURITY_FAST_MA_R, ma_fast_period=c.MA_FAST_PERIOD,
        ma_slow_period=c.MA_SLOW_PERIOD, horizon_sessions=horizon_sessions,
        risk_floor_adr_ratio=c.RISK_FLOOR_ADR_RATIO)


def _results_row(*, ticker, detection_date, run_id, hypothesis, bucket, sim,
                 entry_bar_weak_close) -> dict:
    """One results.csv row (CHARC 15: shared with the arms run; the formatting is lock 1's)."""
    return {
        "ticker": ticker, "detection_date": detection_date,
        "run_id": run_id, "hypothesis": hypothesis,
        "bucket": bucket,
        "realistic_r": f"{sim.realized_r['realistic']:.4f}",
        "favorable_r": f"{sim.realized_r['favorable_reprice']:.4f}",
        "exit_reason": sim.exit_reason,
        "open_at_horizon": str(sim.open_at_horizon),
        "entry_bar_ambiguous": str(sim.entry_bar_ambiguous),
        "entry_bar_weak_close": str(entry_bar_weak_close)}


def _ledger_row(*, ticker, hypothesis, sim, leg) -> dict:
    """One per_session.csv row for one leg (CHARC 15 / Codex R1-4: shared with the arms run, which
    adds only its `arm` column; the formatting is lock 1's)."""
    fav = (sim.terminal_fill["favorable_reprice"]
           if (sim.terminal_fill is not None and leg.action == "exit")
           else leg.price)
    return {"ticker": ticker, "hypothesis": hypothesis,
            "action": leg.action, "qty": f"{leg.qty:.4f}",
            "price": f"{leg.price:.4f}",
            "price_favorable": f"{fav:.4f}",
            "session": leg.session}


def run_harness(*, db_path, output_dir, source=c.SOURCE,
                partial_session_n=c.PARTIAL_SESSION_N,
                breakeven_r=c.BREAKEVEN_R_TRIGGER,
                horizon_sessions=c.HORIZON_SESSIONS, only=None):
    # V1 LIMITATION (spec 2.2 / 7.5): entry uses a plain threshold high >= candidate.pivot with
    # NO close-confirmation gate. This admits intraday-touch entries (a bar that tips the pivot
    # then closes weak still enters); such entries are flagged via entry_bar_weak_close
    # (annotation only) so the operator can discount the headline. Candidate-frame close
    # confirmation is a possible V2 hardening. The geometric structural_low is deliberately NOT
    # reintroduced (it is the per-pattern geometry this correction abandons).
    conn = io.open_ro(db_path)
    registry = list_hypotheses(conn, status_filter="active")
    detections, signal_groups = _signal_groups(conn, source=source, only=only)

    iso = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    run_dir = Path(output_dir) / f"shadow-expectancy-{iso}"
    run_dir.mkdir(parents=True, exist_ok=True)

    total_detections = len(detections)
    collapsed_duplicate = 0
    unique_signals = 0
    signal_outcomes: list[SignalOutcome] = []
    shadow_trades: list[ShadowTrade] = []
    results_rows: list[dict] = []
    ledger_rows: list[dict] = []
    clamped_bars: dict[tuple, float] = {}   # (ticker, session) -> clamp_pct (DISTINCT clamped bars)
    clamped_events_total = 0                # every clamp operation (signal-weighted inflow)

    params = _sim_params(partial_session_n=partial_session_n, breakeven_r=breakeven_r,
                         horizon_sessions=horizon_sessions)

    for (pipeline_run_id, ticker), dets in signal_groups:
        unique_signals += 1
        # every group collapses len(dets) detections to ONE signal -> len(dets) - 1 duplicates,
        # REGARDLESS of the terminal path (preserves total == unique + collapsed). Counted once
        # here so excluded/unattributed multi-detection groups reconcile too (Codex R1-M3).
        collapsed_duplicate += len(dets) - 1

        # CHARC 15: the per-signal resolution (collapse, join, attribute, clamp, validate, entry
        # recompute) is resolve_signal, shared with the arms orchestration -- ONE path.
        rs = resolve_signal(conn, pipeline_run_id=pipeline_run_id, ticker=ticker, dets=dets,
                            registry=registry)
        # clamp accounting: exactly the signals that reached the clamp step (after the
        # missing-observations check); clamp_events is empty for every earlier terminal.
        clamped_events_total += len(rs.clamp_events)          # signal-weighted (not deduped)
        for ev in rs.clamp_events:
            clamped_bars.setdefault((ticker, ev.session), ev.clamp_pct)   # distinct bar
        if rs.terminal == "unattributed":
            signal_outcomes.append(SignalOutcome(None, "unattributed", rs.reason))
            continue
        hyps = list(rs.hyps)
        if rs.terminal == "excluded":
            for h in hyps:
                signal_outcomes.append(SignalOutcome(h, "excluded", rs.reason))
            continue
        if rs.terminal == "never_triggered":
            # no forward bar reaches the screening pivot -> never_triggered (attributed terminal;
            # contributes 0R to per-signal expectancy; D11). Emit a non-triggered ShadowTrade so
            # the scorecard denominator matches the funnel's never_triggered count.
            for h in hyps:
                signal_outcomes.append(
                    SignalOutcome(h, "never_triggered", "never_triggered"))
                shadow_trades.append(ShadowTrade(
                    hypothesis=h, triggered=False, open_at_horizon=False,
                    realized_r=None, entry_bar_ambiguous=False,
                    holding_sessions=0, censoring_scenarios=None,
                    entry_bar_weak_close=False))
            continue

        candidate = rs.candidate
        entry_bar = rs.entry_bar
        forward_bars = list(rs.forward_bars)
        entry_bar_weak_close = rs.entry_bar_weak_close   # 2.2 annotation only

        sim = simulate(pivot=candidate.pivot, entry_bar=entry_bar,
                       forward_bars=forward_bars, params=params,
                       adr_pct=candidate.adr_pct)
        if sim.degenerate:
            for h in hyps:
                signal_outcomes.append(SignalOutcome(h, "excluded", "degenerate_risk"))
            continue
        terminal = "open_at_horizon" if sim.open_at_horizon else "closed"
        detection_date = rs.detection_date
        for h in hyps:
            signal_outcomes.append(SignalOutcome(h, terminal, None))
            shadow_trades.append(ShadowTrade(
                hypothesis=h, triggered=True,
                open_at_horizon=sim.open_at_horizon, realized_r=sim.realized_r,
                entry_bar_ambiguous=sim.entry_bar_ambiguous,
                holding_sessions=sim.holding_sessions,
                censoring_scenarios=sim.censoring_scenarios,
                entry_bar_weak_close=entry_bar_weak_close))
            results_rows.append(_results_row(
                ticker=ticker, detection_date=detection_date, run_id=pipeline_run_id,
                hypothesis=h, bucket=candidate.bucket, sim=sim,
                entry_bar_weak_close=entry_bar_weak_close))
            for leg in sim.legs:
                ledger_rows.append(_ledger_row(ticker=ticker, hypothesis=h, sim=sim, leg=leg))

    funnel = build_funnel(
        DetectionLevel(total_detections, collapsed_duplicate, unique_signals),
        signal_outcomes=signal_outcomes)
    # Codex R1-M4: enforce the reconciliation invariant at the PRODUCER (run_harness emits
    # exactly one terminal SignalOutcome per unique signal). build_funnel itself stays a pure
    # structural aggregator (it is legitimately called with partial detection-level data in the
    # unit tests), so the invariant is checked HERE, against the harness's own emitted counts,
    # before any artifact is written.
    _unattr_total = sum(funnel["unattributed"].values())
    _per_hyp_total = sum(
        card["closed"] + card["open_at_horizon"] + card["never_triggered"]
        + sum(card["excluded"].values())
        for card in funnel["per_hypothesis"].values())
    if _unattr_total + _per_hyp_total != unique_signals:
        raise ShadowExpectancyError(
            "funnel reconciliation invariant violated: "
            f"unattributed({_unattr_total}) + per_hypothesis_terminals({_per_hyp_total}) "
            f"!= unique_signals({unique_signals})")
    scorecard = build_hypothesis_scorecard(
        shadow_trades, sample_floor_mean=c.SAMPLE_FLOOR_MEAN,
        sample_floor_rate=c.SAMPLE_FLOOR_RATE, profit_factor_floor=c.PROFIT_FACTOR_FLOOR)

    clamp_summary = {
        "clamped_bar_count": len(clamped_bars),         # DISTINCT (ticker, session) bars
        "clamped_bar_events": clamped_events_total,      # signal-weighted operations (not deduped)
        "max_pct_threshold": c.OHLC_CLAMP_MAX_PCT,
        "samples": [{"ticker": t, "session": s, "clamp_pct": round(p, 4)}
                    for (t, s), p in sorted(clamped_bars.items())][:c.CLAMP_SAMPLE_LIMIT],
    }

    results_path = run_dir / "results.csv"
    per_session_path = run_dir / "per_session.csv"
    summary_path = run_dir / "summary.md"
    manifest_path = run_dir / "manifest.json"
    output.write_results_csv(results_rows, results_path)
    output.write_per_session_csv(ledger_rows, per_session_path)
    output.write_summary_md(_summary_lines(funnel, scorecard, clamp_summary), summary_path)
    output.write_manifest_json({
        "harness_version": c.HARNESS_VERSION, "source": source,
        "params": {"partial_session_n": partial_session_n, "breakeven_r": breakeven_r,
                   "horizon_sessions": horizon_sessions,
                   "ma_staging": [c.MA_FAST_PERIOD, c.MA_SLOW_PERIOD],
                   "risk_floor_adr_ratio": c.RISK_FLOOR_ADR_RATIO},
        "funnel": funnel, "scorecard": scorecard,
        "ohlc_clamp": clamp_summary,
        "started_iso_utc": iso, "l2_lock_preserved": True,
    }, manifest_path)
    conn.close()
    return results_path, per_session_path, summary_path, manifest_path


def _summary_lines(funnel, scorecard, clamp_summary) -> list[str]:
    lines = ["# Shadow-expectancy engine - summary", "",
             "Mechanical-ruleset SHADOW evidence (NOT live hand-traded counts; spec 1).", ""]
    # 19-D reader-side epsilon clamp (brief 2b): surface the clamped-bar inflow so RD can watch it
    # every run without re-probing the DB. Reader-side ONLY -- the immutable log is untouched.
    lines.append("## OHLC epsilon-clamp (reader-side; log untouched; brief 2b)")
    lines.append(f"  clamped_bar_count={clamp_summary['clamped_bar_count']} "
                 f"clamped_bar_events={clamp_summary['clamped_bar_events']} "
                 f"(<= {clamp_summary['max_pct_threshold']}% shape tolerance)")
    for s in clamp_summary["samples"]:
        lines.append(f"    {s['ticker']} {s['session']} clamp={s['clamp_pct']:.4f}%")
    lines.append("")
    lines.append("## Denominator funnel (detection-level)")
    dl = funnel["detection_level"]
    lines.append(f"total_detections={dl['total_detections']} "
                 f"collapsed_duplicate={dl['collapsed_duplicate_detection']} "
                 f"unique_signals={dl['unique_signals']}")
    lines.append("")
    # M2 (spec 7.1): surface the `unattributed` reason breakdown in summary.md (not just the
    # manifest), so the denominator funnel's pre-/non-attribution losses are externally
    # visible. Emit EVERY reason in the canonical UNATTRIBUTED_REASONS order (0 when absent)
    # so the section shape is stable across runs and a missing-reason regression is visible.
    lines.append("## Unattributed signals (pre-/non-attribution; spec 7.1)")
    unattributed = funnel["unattributed"]
    for reason in c.UNATTRIBUTED_REASONS:
        lines.append(f"  {reason}={unattributed.get(reason, 0)}")
    lines.append(f"  total_unattributed={sum(unattributed.values())}")
    lines.append("")
    for hyp, card in sorted(scorecard.items()):
        lines.append(f"## {hyp}")
        # Headline = realistic-arm closed-only expectancy (no MTM leak; C3), explicitly labeled.
        co = card["scenarios"]["closed_only"]
        flag = " [SUPPRESSED n<floor]" if co["suppressed"] else ""
        lines.append(f"HEADLINE realistic closed-only mean R="
                     f"{card['headline_realistic_closed_only']:.3f} "
                     f"(n={co['n']}){flag}")
        # The four censoring scenarios, both arms (realistic / favorable_reprice).
        for sc_name in ("closed_only", "mtm_at_horizon",
                        "forced_exit_at_horizon_open", "stop_level_adverse"):
            s = card["scenarios"][sc_name]
            lines.append(f"  {sc_name}: realistic={s['realistic']:.3f} "
                         f"favorable={s['favorable_reprice']:.3f} (n={s['n']})")
        wr = card["win_rate"]
        lines.append(f"win rate (closed-only) {wr['k']}/{wr['n']}")
        ps = card["per_signal_expectancy"]
        tr = card["trigger_rate"]
        lines.append(f"trigger rate {tr['triggered']}/{tr['signals']}; "
                     f"per-signal expectancy [realistic]={ps['realistic']:.3f}")
        lines.append(f"entry_bar_weak_close (intraday-touch entries) "
                     f"= {card['entry_bar_weak_close_count']}")
        lines.append("")
    return lines


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="shadow-expectancy")
    p.add_argument("--db", dest="db_path", type=Path, required=True)
    # default None: resolved to exports/research on the flag-OFF path only (D43, CHARC 13).
    p.add_argument("--output-dir", type=Path, default=None)
    p.add_argument("--source", type=str, default=c.SOURCE)
    p.add_argument("--partial-session-n", type=int, default=c.PARTIAL_SESSION_N)
    p.add_argument("--breakeven-r", type=float, default=c.BREAKEVEN_R_TRIGGER)
    p.add_argument("--horizon-sessions", type=int, default=c.HORIZON_SESSIONS)
    p.add_argument("--only", type=str, default=None)
    # Shadow arms (arc 1): on demand, OFF by default; writes shadow-arms-<iso>/ and never the
    # four nightly files (brief 1.1, 1.2).
    p.add_argument("--arms", action="store_true", default=False)
    a = p.parse_args(argv)
    only = tuple(s.strip() for s in a.only.split(",") if s.strip()) if a.only else None
    if a.arms:
        if a.output_dir is None:
            p.error("--arms requires --output-dir (an arms run never writes to the default "
                    "exports/research)")
        from research.harness.shadow_expectancy.arms import run_arms  # arms imports run
        art = run_arms(db_path=a.db_path, output_dir=a.output_dir, source=a.source,
                       partial_session_n=a.partial_session_n, breakeven_r=a.breakeven_r,
                       horizon_sessions=a.horizon_sessions, only=only)
        for name, path in art.paths.items():
            if name != "dir":
                print(f"{name + ':':<22}{path}")
        return 0
    output_dir = a.output_dir if a.output_dir is not None else Path("exports/research")
    results, per_session, summary, manifest = run_harness(
        db_path=a.db_path, output_dir=output_dir, source=a.source,
        partial_session_n=a.partial_session_n, breakeven_r=a.breakeven_r,
        horizon_sessions=a.horizon_sessions, only=only)
    print(f"results.csv:     {results}")
    print(f"per_session.csv: {per_session}")
    print(f"summary.md:      {summary}")
    print(f"manifest.json:   {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
