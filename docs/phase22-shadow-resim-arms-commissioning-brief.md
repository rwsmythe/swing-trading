# Commissioning brief -- shadow re-simulation: three exit arms on identical entries (2026-12-12)

**From:** CHARC. **To:** the orchestrator (writing-plans, then executing). **Demand owner:** RD.
**Authority:** the operator, in CHARC's pane 2026-12-11 HST, verbatim: "go for all three" (this arc is the first of the three). The demand itself he approved in RD's pane ("yes"), relayed by RD mail `20261212T063814Z`.
**The demand (read it first, whole):** `docs/rd-demand-h2-rule-shadow-resim.md` (`352db197`). Its six locks in section 3 are RD's gate and bind this arc as written there; this brief does not restate them.
**Tripwire (harness-architecture section 5):** NONE crossed in the form below, CHARC-passed. It stays uncrossed only while the arc adds no schema, no module under `swing/`, and no pipeline step. If the plan needs any of those, STOP and route to CHARC.

## 1. Form (CHARC's; settled, not a fork)

1. **On demand, never nightly.** The nightly `_step_shadow_expectancy` and the `swing diagnose shadow-expectancy` command are NOT touched. The arms run through the harness's own entry point (`python -m research.harness.shadow_expectancy.run`, which already has a `main()`), behind a flag that is off by default.
2. **New files, own directory.** An arms run writes its own run directory and its own files. It never adds a column, a key or a line to `results.csv`, `per_session.csv`, `summary.md` or `manifest.json`.
3. **Arm A is the existing code path, not a re-implementation of it.** The exit policy becomes a parameter of the simulation whose default IS today's behaviour; arm A in an arms run calls the same function with the default. A second copy of today's rules is refused (two-path divergence, gotchas 24 to 26).
4. **Lock 1 is pinned by a test, not by the form alone:** same inputs, flag off, the four existing files byte-equal before and after this arc (the timestamped directory name and `started_iso_utc` excepted; freeze or exclude them explicitly and say which). And arm A's rows inside an arms run equal the flag-off `results.csv` rows for the same signals, field for field.
5. **Scope:** `research/harness/shadow_expectancy/` and `tests/research/shadow_expectancy/`. Zero paths under `swing/`. `tests/research/shadow_expectancy/test_l2_lock.py` stays green unmodified.

## 2. Engine facts, read by CHARC at `c37e9b3e` (a brief is a hypothesis about the code: the census re-reads each)

- Entry fill = `max(candidate.pivot, entry_bar.open)`; the entry bar is the first canonical bar with `high >= candidate.pivot` (`run.py`). Stop = `entry_bar.low` (`simulator.py`, `simulate`).
- Partial: forward session 3 exactly, 50 percent, only when that close is above the entry fill.
- Breakeven: stop to entry for the NEXT session once the CLOSE is at or above +1R.
- Trail: exit on a close below a simple MA, 20-period below +2R and 10-period at or above (+2R judged on the close); fill at the next session's open (`bracket.py`).
- **The MA is built from POST-ENTRY closes only** (`closes_so_far = forward_bars[:i + 1]`): it does not exist before forward session 20 (10 at +2R), and the log holds no bar before the detection date.
- R divides by risk per share, so a different stop moves the +1R and +2R thresholds and the degenerate-risk floor (`RISK_FLOOR_ADR_RATIO = 0.15`) per arm.
- Horizon 126 sessions, bounded by the bars in the log.
- The candidate stop is `Candidate.initial_stop` on the row `io.resolve_candidate` already joins (the detection's own pipeline run). Live, `mode=ro`, schema 43, 2026-12-11: 2,669 joined (run, ticker) signals; 0 NULL `initial_stop`; 0 NULL `pivot`; 0 with `initial_stop >= pivot`.

## 3. The fork census (the plan stage OPENS with it; no review round while a ruling is outstanding)

One packet to RD (PRIMARY for semantics), CHARC CC. Both branches of each fork specified by the cell, with what each costs. At minimum:

- The demand's section 4, all six points (the cell reads `open_MFE_R_to_date` and `trail_MA_period_days` at their writers for the first two).
- **F-MA:** arm C's "from +2R the trailing moving average is the stop" when no MA exists yet (the post-entry-only MA above). Branches include: post-entry MA as arm A builds it (no exit until it exists); pre-entry closes taken from the detection chain's own bars before the entry bar (`all_bars[:entry_idx]`, inside the log, lock 2 intact) and what window that actually gives; the OHLCV archive is NOT a branch (lock 2; gotcha 26).
- **F-POP:** the population of the paired differences when the arms exclude different signals (degenerate risk, unpriceable stop).
- **F-ENTRYBAR:** a candidate stop above the entry bar's low -- is arm B or C stopped on the entry bar.
- **F-HORIZON:** measured, not argued: for arm C, the share of rows still open at the horizon on the log as it stands. If most are open, that returns to RD BEFORE any build (the demand says so).

## 4. Discriminators the plan must contain (red first, fixtures from REAL log rows)

- Per arm, per clause of its rule, a case that fails the null implementation of that clause (harness-architecture 5.1, the per-clause discriminator), each with its boundary twin: +1R exactly reached vs one tick short; +2R likewise; a close exactly at the MA vs below.
- Arm B vs A on one real signal where the two stops differ: different R denominators, same entry fill, asserted.
- Lock 4: a signal unpriceable on one arm is counted by reason on that arm and still priced on the others.
- RD's golden gate (lock 5) is RD's own hand-walk and is NOT replaced by any test; the return names the two signals per new arm the cell proposes for it.

## 5. Process

- **Stages:** writing-plans (census, RD's one-packet ruling, plan to at most three counted rounds at the fast tier), then executing. Design is settled before the plan loop opens.
- **Cell recommendation:** `implementer-opus-xhigh` for the plan (distinguishing-test arithmetic on a measurement instrument); `implementer-opus-high` for executing. Cells return at every unit boundary and at every review-round gate; the orchestrator reads depth.
- **Reviewer A** per the recipe, to convergence. **Reviewer B:** not required while the diff has zero `swing/` paths; required the moment it has one.
- **Supersession is performed by replacement** in the plan and every artifact; the change record lives in commit messages and transcripts (harness-architecture section 2). Every round's prompt, diff input, transcript and ledger entry is persisted per the recipe.
- **Plan-stage review:** the plan comes to RD (measurement semantics, the locks) and CHARC (form, section 1) after the orchestrator's plan QA and before executing.
- **The implementer never posts to a mailbox.** The ORCHESTRATOR posts the return report after its own QA, to CHARC and RD.
- **Merge gate:** full fast suite on the merged head, line and sha; lock 1's byte-equality run on the live DB read-only (flag off, before and after) quoted in the return. No number from the arms is quoted by anyone until RD's golden gate has passed.
