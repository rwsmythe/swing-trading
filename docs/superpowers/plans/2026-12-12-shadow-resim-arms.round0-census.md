# Shadow re-simulation, three exit arms -- ROUND 0: premise + fork census

Arc 1 of 3 (shadow re-simulation arms). Worktree `.worktrees/shadow-arms`, branch `shadow-arms`, base `8eeed659`.
Rules read at `main` = `8eeed6594616ada5cf14d3d2204eae5cd58344d7` (recipe sections 0-5 and the plan-stage protocol, main-repo copy).
Inputs: `docs/phase22-shadow-resim-arms-commissioning-brief.md` (CHARC), `docs/rd-demand-h2-rule-shadow-resim.md` (RD, `352db197`).
No plan, no code and no Codex in this unit. All file:line anchors are at `8eeed659`.

Live DB reads: plain `sqlite3`, URI `file:C:/Users/rwsmy/swing-data/swing.db?mode=ro`, never `swing`'s connect. Schema version 43 (`schema_version`), 2026-12-11.
Measurement scripts and their raw output are kept beside this file: `fhorizon.py` / `fhorizon.out`, `fhorizon2.py` / `fhorizon2.out` (all in `~/swing-data/review-transcripts/shadow-arms/`).

---

## (c) F-HORIZON first, as the dispatch requires

**Plainly: NOT "most", but close to half, and about a quarter never resolves.** On the log as it stands, an arm-C-like rule leaves **46.6% to 50.0% of the 1,647 triggered signals open when the log's bars run out**. The range spans 13 branch combinations of the open forks: +1R/+2R on the close or on the high, MA 21/20/10, the MA window, and whether +2R latches. The exact even half is 824/1647 = 50.0%, on the variant judging +2R on the close without a latch. The worst latched variant is 793/1647 = 48.1%. **Arm A on the same rows: 91/1599 = 5.7%.** So the demand's UNDETERMINED condition ("most open") is NOT met on the whole log. It is met on the young rows, and a structural floor sits under the mature ones:

| forward depth after entry | arm-C open (close basis, MA21) | arm-C open (high basis, MA21) |
|---|---|---|
| < 30 sessions (n=562) | 490 (87.2%) | 490 (87.2%) |
| 30-59 (n=420) | 145 (34.5%) | 135 (32.1%) |
| >= 60 (n=665) | 158 (23.8%) | 147 (22.1%) |
| **>= 30 (n=1085)** | **303 (27.9%)** | **282 (26.0%)** |

**THE 126-SESSION HORIZON IS UNREACHABLE BY CONSTRUCTION.** The log stops observing a triggered detection at 90 sessions after detection (`swing/pipeline/runner.py:3058-3060` `sessions_since_detection >= max_pending + max_post_trigger` -> `expired / observation_horizon_reached`; `swing/config.py:227-228` 30 + 60; no override in `swing.config.toml` or `user-config.toml`). Measured maximum forward depth after entry: **80 bars. Rows with >= 126: zero.** So in this engine "open_at_horizon" always means "the log ran out". Of the open arm-C rows, 596 to 625 sit on chains the log is still extending (immature). **173 to 199 sit on chains the log has already terminated, so those rows are PERMANENTLY open.** No amount of waiting resolves them. Only 88 (close basis) to 104 (high basis) of 1,647 rows ever reach +2R, about 5-6%, so the trail clause decides very few rows. Arm C is overwhelmingly "initial stop, breakeven stop, or still open".

The demand routes this to RD before any build ("If it is not [long enough], that is a finding to bring back before any build"). It is put to RD as packet question 10. The census recommends building, on the measured split: about 26-28% of mature rows open, a permanent floor of about 22-24% at >= 60 sessions, and C's primaries reported with their open share. The ruling is RD's.

**Queries that produced it:** `fhorizon.py` (the main pass) and `fhorizon2.py` (per-row deltas and depth buckets), run from the worktree root as `PYTHONPATH=. python fhorizon.py <db>`. They reproduce `run_harness`'s signal path using the harness's OWN functions (`io.list_pipeline_detections`, `collapse_detections`, `io.resolve_candidate`, `attribute_hypotheses` with exactly one match, `clamp_ragged_bars`, `validate_signal`, entry = the first bar with `high >= candidate.pivot`, forward depth >= 1). Arm A is priced by the engine's own `simulate()`. Arm C is a 30-line stand-in: candidate stop; no partial; stop to entry for the next session at +1R; from +2R, a close below the SMA exits at the next open; stop checked first on each forward bar; no entry-bar stop check. **Reproduction proven against the nightly artifact:** `exports/research/shadow-expectancy-20261212T033411Z/manifest.json` has closed 1508 + open 91 = 1599 priced and 48 `degenerate_risk`, and the script's arm-A pass gives exactly 1599 / 91 / 48. Depth-bucket SQL facts: latest chain status over all detections is triggered_open 8347, expired 4170, invalidated 252, pending 186. `status_change_event` counts are observation_horizon_reached 4101, shape_break 252, time_exit 69. `sessions_since_detection` runs from 1 to 93.

---

## (a) Brief section 2 engine facts, each re-read at source

1. **Entry fill = max(candidate.pivot, entry_bar.open); entry bar = the first canonical bar with high >= candidate.pivot (`run.py`).** CONFIRMED, with one location correction. The entry-bar search is `run.py:170-171`, and `run.py:193-194` sets `entry_bar` and `forward_bars = all_bars[entry_idx + 1:]`. **The fill itself is in `simulator.py:62-63` (`_entry_fill`), called at `simulator.py:114`, not in `run.py`.** "Canonical bar" means the longest observation chain of the (run, ticker) group (`collapse.py:248-285`), after the reader clamp (`run.py:155`).
2. **Stop = entry_bar.low (`simulator.py`, `simulate`).** CONFIRMED, `simulator.py:115`. The candidate's `initial_stop` is never read by the engine: `validate.py:145-158` validates only the pivot, and `test_run.py:309-323` pins that an inverted candidate stop is NOT excluded.
3. **Partial: forward session 3 exactly, 50%, only when that close is above the entry fill.** CONFIRMED, `simulator.py:199-203` (`PARTIAL_SESSION_N = 3`, `PARTIAL_PCT = 0.5`, `constants.py:5-6`). Two details: it also requires `shares_remaining == initial_shares` (single-shot), and it is evaluated AFTER the MA check on the same bar (`simulator.py:161` before `:199`). **The demand's "day-3-to-5 partial" is WRONG**: it is session 3 exactly. `--partial-session-n` is a CLI knob (`run.py:346`).
4. **Breakeven: stop to entry for the NEXT session once the CLOSE is at or above +1R.** CONFIRMED, `simulator.py:204-207` (`_running_r(..., bar.close) >= breakeven_r_trigger and current_stop < entry_fill`). The stop check at `simulator.py:140` uses the prior session's stop. +1R is judged on the close, in this arm's R.
5. **Trail: exit on a close below an SMA, 20 below +2R and 10 at or above (+2R judged on the close); fill at the next session's open (`bracket.py`).** CONFIRMED (`simulator.py:161-195`, `bracket.py:13-19`, `constants.py:9-11`). Three details the brief omits:
   - **+2R is NOT latched.** `_trail_ma_period` (`simulator.py:106-109`) is re-evaluated on every bar's close, so a close back under +2R returns the period to 20.
   - **The fills differ by bracket arm.** `realistic` fills at the next open; `favorable_reprice` fills at max(signal close, next open). When no next bar exists, the fill is the signal close (`simulator.py:170-178`).
   - **Arm A trails from entry.** The MA20 close-below is active from forward session 20 whatever the R, which is the "trail from entry" geometry the demand contrasts with arm C.
6. **The MA is built from post-entry closes only (`closes_so_far = forward_bars[:i + 1]`); it does not exist before forward session 20 (10 at +2R); the log holds no bar before the detection date.** CONFIRMED, `simulator.py:162` and `:100-103` (`_sma` returns None below `period`). The live `sessions_since_detection` minimum is 1. **One refinement matters for F-MA:** the chain DOES hold bars between detection and entry (`all_bars[:entry_idx]`), but few. Through the entry bar, 412 of 1,647 triggered rows have only the entry bar itself, and only 205 have 21 or more closes.
7. **R divides by risk per share, so a different stop moves +1R, +2R and the degenerate-risk floor (`RISK_FLOOR_ADR_RATIO = 0.15`) per arm.** CONFIRMED. `rps = entry_fill - initial_stop` (`simulator.py:116`). R uses one fixed denominator (`simulator.py:79-93`, `_running_r` `:96-97`). The floor is `simulator.py:66-76` and `:120-121`, with `constants.py:23`. Measured: arm A has 48 degenerate rows. **Arms B and C (candidate stop) have 0 degenerate rows under the same floor** (`fhorizon.out`).
8. **Horizon 126 sessions, bounded by the bars in the log.** CONFIRMED as code (`constants.py:12`, `simulator.py:130`). **As a practical statement it is misleading:** the log bound binds every row (see (c)), maximum forward depth is 80, and the log caps a chain at 90 sessions after detection.
9. **The candidate stop is `Candidate.initial_stop` on the row `io.resolve_candidate` already joins (the detection's own pipeline run). Live: 2,669 joined signals, 0 NULL `initial_stop`, 0 NULL `pivot`, 0 with `initial_stop >= pivot`.** CONFIRMED. The join is `io.py:45-69`: `pipeline_runs.evaluation_run_id` of the detection's own `pipeline_run_id`, then the candidate with that ticker, so it is the signal's own row (lock 3). Measured at schema 43: 2669 distinct (run, ticker) groups, 2669 joined, 0 / 0 / 0, by SQL over `pattern_detection_events` (source='pipeline'), `pipeline_runs` and `candidates`.

Brief section 1 claims, also re-read:
- `run.py` already has `main()`: CONFIRMED, `run.py:341-364`.
- The nightly does NOT call that entry point. It spawns `python -m swing.cli diagnose shadow-expectancy` (`swing/pipeline/runner.py:1244-1247`), which calls `run_harness`. A new keyword argument on `run_harness` with an off default leaves both paths untouched.
- The manifest's only time-varying field is `started_iso_utc` (`run.py:281`), and the directory name carries the same `iso` (`run.py:71-72`). `results.csv`, `per_session.csv` and `summary.md` carry no timestamp. Precedent for the exclusion is `test_run.py:93-106`, which pops `started_iso_utc`.

Demand claims, re-read:
- "The shadow engine stops at the entry bar's low": CONFIRMED (item 2).
- "The engine's own trail may differ" from the row's MA: CONFIRMED. The engine uses SMA20/SMA10 of post-entry closes; the row uses SMA21 over the full archive (see D4-2).
- Population names: the H2 arm is the registry row id 2, "Near-A+ defensible: extension test" (statement: watch-bucket candidates failing ONLY `proximity_20ma`). Live signal counts: broad-watch 2,540, H2 26, A+ 14 (`manifest.json` funnel). Triggered and priceable: broad-watch 1,620, H2 19, A+ 8. There are no multi_match or unattributed signals on the live log.

KEPT claims the plan will carry, each with its mechanic and the surface it was measured on:
- **Entries identical across arms.** Mechanic: one entry computation (`run.py:170-195`) feeds every arm; only the exit policy is parameterised. Measured surface: code. A plan test must pin it.
- **Arm A unchanged.** Mechanic: `simulate`'s exit-policy parameter defaults to today's rules, and arm A calls that default. Measured surface: nothing yet. It becomes lock 1's byte-equality test plus the arm-A-row-equals-`results.csv` test.
- **Read-only.** Mechanic: `io.open_ro` (`io.py:39-42`, `mode=ro`), with L2 enforced by `test_l2_lock.py` over the 12 listed modules ONLY (see F-MODULE).

---

## (b) The forks

Each fork lists its branches, their costs, and my recommendation. "Costs" covers code, tests and the measurement consequence.

### Demand section 4 point 1 -- D4-1: how +1R and +2R are reached

Read at the writers:
- **`open_MFE_R_to_date`** is the running maximum of `(High - entry_price) / (entry_price - initial_stop)` over the window from `pre_trade_locked_at`'s date through the as-of session, floored at 0 (`swing/trades/daily_management.py:407-441`, called at `:564-570`). It is therefore **intraday-high based and LATCHED** (a running max cannot fall). The maturity stage `>=+2R_trail_eligible` is `MFE >= 2.0` (`:326-334`). The rule's +2R clause names this field.
- **The breakeven advisory** the rule's +1R clause names is `r_so_far(trade, ctx.current_price) >= 1.0` (`swing/trades/advisory.py:65-74`, `swing/trades/equity.py:61-70`). It reads the current price: the last close in a nightly or after-hours read, a live quote intraday. It is not a latch, and it is not the high.
- **The engine** judges both thresholds on the close, with +2R un-latched (items 4 and 5 above).

Branches for arm C:
- (a) Both on the close, +2R un-latched. This is the engine's convention and parity with arm A.
- (b) Both on the close, +2R latched once reached.
- (c) **+1R on the close, +2R on the intraday high, latched.** This is the literal mapping of the two live fields.
- (d) Both on the intraday high, +2R latched.

Cost: one policy field per threshold (`basis` in {close, high}, `latch` bool), plus per-clause discriminator twins (exactly +1R vs one tick short, on the close and on the high). Measurement consequence: the close and high bases differ on **57 of 1,647 rows** (MA21, latched). +2R reached: 88 rows on the close, 104 on the high. The open share moves 793 -> 772. Variant (c) was not measured separately; the measured both-close and both-high results bracket it in practice but do not bound it formally.

**Recommend (c).** The rule defines "below/from +2R" by the MFE field (high, latched), and +1R by the breakeven advisory, which a nightly read evaluates on the close. Arm A and arm B keep the engine's convention, (a), unchanged.

### D4-2: which moving average trails from +2R

Read at the writer: `trail_MA_candidate_price` is the **simple mean of the last 21 closes of the full archive through the as-of session, INCLUDING pre-entry bars** (`daily_management.py:596-609`). `trail_MA_period_days` is stamped 21 when 21 rows exist and NULL otherwise.
- The 21 is the function default `trail_MA_period_days_default = 21` (`daily_management.py:491`, `runner.py:4366`). **The runner never passes a value** (`runner.py:905-910`), so the active `risk_policy.trail_MA_period_days` is NOT wired into the writer. That policy value is also 21 live (seeded at `swing/trades/risk_policy.py:482`), with `trail_MA_post_2R_period_days` NULL.
- Live `daily_management_records`: 245 rows stamped 21 and 33 NULL.
- Conflict to note: the dashboard's maturity hint maps `>=+2R_trail_eligible` to **"10MA"** (`swing/trades/advisory.py:352-356`), while the row names a 21-period MA.

Branches:
- (a) SMA21, the MA the row names.
- (b) SMA10, the engine's and the advisory hint's >=+2R period.
- (c) SMA20.

Cost: a period constant. Measurement consequence: open 772 / 772 / 768 (high basis). MA exits number 64 under MA21/20 and 86 under MA10, so the choice is visible but small.

**Recommend (a) 21.** "The trailing moving average the row names" is `trail_MA_candidate_price`, stamped 21 on every non-NULL live row.

### D4-3: the partial

Arm A's partial is session 3 exactly, 50%, on a close above the entry fill (fact 3; the demand's "day 3-5" premise is wrong).

Branches for arm C:
- (a) No partial, RD's lean. The adopted rule has none.
- (b) A's session-3 partial.

Cost: one policy flag, plus one discriminator (a session-3 close above entry fills a partial under A and B and not under C). **Recommend (a).** Arm B keeps A's partial, because B differs from A only in its stop (D4-4).

### D4-4: arm B alone, or B with A's trail

**The engine's trail is NOT defined relative to the entry-bar low.** It is a close below an SMA of closes (`simulator.py:161-166`). The stop enters A's rules in only three places, all through `rps`:
- the +1R breakeven threshold;
- the +2R MA-staging threshold (`_trail_ma_period` on `_running_r`);
- the degenerate-risk floor.

The partial's gate (`close > entry_fill`) is R-free. So "B alone" and "B with A's trail" are the same thing. The residual fork is the R the thresholds are measured in:
- (a) **B's own R**, the candidate stop's (wider) rps. The demand says "R is each arm's own".
- (b) A's R, the entry-bar-low rps, used for the thresholds only, with the result still expressed in B's R.

Cost: (a) is free, since it falls out of passing the stop. (b) needs a second rps threaded through `simulate`, which is a two-denominator hazard (the C2 class, `simulator.py:79-93`). **Recommend (a).**

### D4-5: horizon

Measured in (c) above. Packet question 10.

### D4-6: one artifact or a separate run

CHARC settled the form (brief section 1: on-demand flag, its own run directory and files). One sub-fork is a **CHARC/form item, not RD's: the run directory prefix.** Four readers glob `shadow-expectancy-*`:
- `swing/monitoring/research_health.py:63,875` (it picks the NEWEST such directory as the nightly artifact);
- `swing/pipeline/runner.py:1196` (the keep-last-N prune, which would count arms runs against N);
- `scripts/weekly_glance.py:49,73`;
- `research/studies/2026-11-11-monthly-read-5/read5.py:15`.

Branches:
- (a) Prefix `shadow-arms-<iso>` under the same `exports/research` root. No glob matches it, and zero `swing/` paths are touched.
- (b) Any `shadow-expectancy-...` name, including `shadow-expectancy-arms-...`, which still matches the glob. That would make an arms run the health monitor's "latest" artifact. Refused.
- (c) Teach the readers to skip arms directories. That touches `swing/monitoring` and `runner.py` and crosses the tripwire. Refused.

**Recommend (a).** Proposed files: `arms_results.csv` (one row per signal per arm, with an `arm` column and arm A's fields byte-identical to the `results.csv` row), `arms_per_session.csv`, `arms_summary.md`, `arms_manifest.json`.

### F-MA: arm C's MA when none exists yet

Branches:
- (a) Post-entry closes only, as arm A builds it. No MA exit is possible until forward session 21; meanwhile the breakeven stop holds.
- (b) The chain's own pre-entry closes plus the entry bar plus post-entry closes (`all_bars[:entry_idx + 1]` prepended). This stays inside the log, so lock 2 holds. Window available: 412 of 1,647 rows have the entry bar only, the median is 4 closes through the entry bar, and 205 reach 21 closes at entry.
- (c) The OHLCV archive. NOT a branch: lock 2, gotcha 26, and the L2 lock forbids `swing.data.ohlcv_archive` (`test_l2_lock.py:10`).

Cost:
- (a) reuses `_sma` over forward closes with no signature change.
- (b) needs the pre-entry bars passed into `simulate` (a new parameter, default empty, so arm A is untouched), plus a discriminator in which +2R is reached at forward session 5 with 16 pre-entry bars.

Measurement consequence, per-row comparison of (a) against (b): **0 rows differ at MA21, 0 at MA10, 1 at MA20.** Only 12 (close basis) to 29 (high basis) rows reach +2R before forward session 21 at all.

**Recommend (a)**, plus an arms-manifest counter of rows that reached +2R while the MA did not yet exist, so the read sees the exposure. (b) is the live writer's geometry (pre-entry closes included). On this log it buys one row for a signature change; if RD wants live-writer fidelity, (b) is cheap and lock-safe.

### F-TRAILFILL (found): the form of arm C's exit at or above +2R

Rule clause 3 says "the trailing moving average the row names is the stop, AND a close below it is the exit". Branches:
- (a) A close below the MA exits at the next open (the engine's `ma_exit_fill`; the realistic bracket is the next open).
- (b) The MA as an intraday price stop, re-set nightly: stop = max(current stop, MA); a bar with `low <=` that stop fills at min(stop, open).
- (c) Both, whichever fires first.

Cost: (a) is a reuse. (b) and (c) add a ratchet and a second price-stop source, each with twins (a low exactly at the MA vs one tick below). **Recommend (a).** The clause's operative half names the close, and (a) keeps arm C's exit mechanics identical to A's, so the comparison isolates the rule rather than the fill model.

### F-POP: the population of the paired differences

Measured: arms B and C price **1,647** triggered rows (0 NULL stops, 0 stops at or above entry, 0 degenerate). Arm A prices **1,599** (48 `degenerate_risk` under the entry-bar-low stop). F-ENTRYBAR branch (d) would remove 13 more from B and C. Branches:
- (a) **Paired differences (B-A, C-B) on the INTERSECTION** of signals priced on both arms of the pair. Each arm's own mean is reported on its own population, with the per-pair drop counts by reason.
- (b) Each arm on its own population; the "difference" is a difference of means (unpaired).
- (c) The union, with a fixed value imputed for the unpriceable arm (e.g. -1R or 0R).

Cost: (a) needs one intersection join keyed by (run_id, ticker, hypothesis) and a drop table; (b) is free but not a paired statistic; (c) invents data. **Recommend (a).** It is the only reading of "the paired difference on the same signals" that is a paired statistic, and lock 4's counted-by-reason covers the drops.

### F-ENTRYBAR: a candidate stop above the entry bar's low

Measured: **13 of 1,647 rows (0.8%)**: CXW (7 rows), GTLB (4), APLE (2). Each is the same ticker and stop over several runs; they are broad-watch only. In 0 of them is the stop at or above the entry bar's open. In 1 further row the stop equals the entry bar's low. Daily bars do not say whether the low came before or after the pivot cross. Arm A cannot meet this case: its stop IS the low, which is why the engine never checks the stop on the entry bar (`simulator.py:135-140` starts at `forward_bars[0]`). Branches for arms B and C:
- (a) No stop check on the entry bar. This is the engine's convention and the optimistic case.
- (b) Stopped out on the entry bar whenever `entry_bar.low <= stop`, filled at the stop. This is the pessimistic case, and it includes the 1 equal row.
- (c) (a), plus a flag `entry_bar_stop_touched`, plus a sensitivity that re-scores flagged rows at -1R. This mirrors the existing D9 same-bar-adverse line (`scorecard.py:131-138`).
- (d) Exclude the row with a counted reason.

Cost: (a) is free. (b) adds a branch before the forward loop and a twin (low exactly at the stop vs one tick above). (c) adds a flag field and one scorecard line. (d) adds a reason. **Recommend (c).** It keeps the row, labels the ambiguity, and bounds it from both sides at a cost of 13 rows.

### F-REASONS (found; lock-4 names are RD's, placement is CHARC's)

Lock 4 needs per-arm unpriceable reasons. The existing tuples are pinned by set-equality in `test_constants.py:53-56`, and `funnel.build_funnel` rejects unknown excluded reasons (`funnel.py:225-231`). Branches:
- (a) A NEW tuple `ARM_EXCLUDED_REASONS` in `constants.py`, used only by the arms funnel. The existing tuples, `test_constants.py` and the A funnel are untouched.
- (b) Widen `ATTRIBUTED_EXCLUDED_REASONS`. That edits a pinned contract test and the A path's validator.

**Recommend (a).** Proposed names: `no_candidate_stop` and `candidate_stop_at_or_above_entry`, plus `degenerate_risk` per arm. Live incidence of the first two is 0 and 0.

### F-MODULE (found; CHARC form)

`test_l2_lock.py` enforces L2 only over its 12 listed modules (`test_l2_lock.py:12-15`) and must stay unmodified. A new module (e.g. `arms.py`) would be outside it. Branches:
- (a) New module `arms.py`, plus a NEW `test_l2_lock_arms.py` asserting the same forbidden set over it. The existing file is untouched.
- (b) Put the arms orchestration inside `run.py`, which is already covered.

Cost: (a) is a 30-line test; (b) grows `run.py` and puts the arms path next to the nightly path. **Recommend (a)**, with the exit-policy parameter itself in `simulator.py`, because form item 3 requires arm A to be the same function.

### F-LOCK1 (found; CHARC form): how lock 1's byte-equality pins "same inputs"

Branches:
- (a) Snapshot the live DB once with the sqlite3 backup API (from a `mode=ro` source into scratch). Run the flag-off engine at base and at head against the snapshot. Compare the four files with `started_iso_utc` excluded and the directory name ignored.
- (b) Back-to-back runs on the live DB. A pipeline run in between grows the log and voids "same inputs".
- (c) Freeze the clock through an injected parameter. That is a new parameter on the A path, which it does not need.

**Recommend (a)**, with the exclusion stated (manifest `started_iso_utc`, directory name). The before side must PROVABLY run base code: a `git worktree` at `8eeed659` with `PYTHONPATH` set to it, asserting `__file__` resolves there. `research/` is not editable-installed, but `swing` resolves to main.

### F-BRACKET (found; small)

Branches: (a) arms B and C carry both bracket values (`realistic`, `favorable_reprice`) and all four censoring scenarios with A's exact definitions; (b) arms B and C carry `realistic` only. **Recommend (a)**: it comes free from the shared function, and the scorecard needs it unchanged.

### Tripwire scan (d)

**No STOP.** Every recommended branch stays inside `research/harness/shadow_expectancy/` and `tests/research/shadow_expectancy/`, with no schema and no pipeline step. Three branches WOULD cross a lock or the tripwire, and each is listed as refused:
- F-MA (c): the archive (lock 2 / L2);
- D4-6 (c): teaching `swing/monitoring` and `runner.py` to skip arms directories (tripwire);
- wiring `risk_policy.trail_MA_period_days` into anything (`swing/`).

The `shadow-arms-` prefix is the mechanism that keeps D4-6 off `swing/`.

### Owed at the plan, not now

RD's golden gate (lock 5) needs two signals per new arm, one stopped and one not. They are chosen from real rows AFTER the rulings, because which rows stop depends on D4-1, F-MA, F-TRAILFILL and F-ENTRYBAR. Lock 6's seven live twins are tabulated by the read, not the plan.

---

## (e) RULING PACKET -- for RD (semantics); CHARC CC on items 13-16 (form)

Answer each with a letter. Recommendations are in brackets.

1. **+1R for arm C is reached on:** (a) the close; (b) the intraday high. [a]
2. **+2R for arm C (the switch to the MA trail) is reached on:** (a) the close, re-evaluated each bar (the engine's convention); (b) the close, latched once reached; (c) the intraday high, latched (the `open_MFE_R_to_date` definition). [c]
3. **Arm C's trailing MA period:** (a) 21, the row's `trail_MA_period_days`; (b) 10, the engine's and the dashboard hint's >=+2R period; (c) 20. [a]
4. **Arm C's MA window before 21 post-entry closes exist:** (a) post-entry closes only, no MA exit until it exists, with a counter of rows exposed; (b) prepend the chain's own pre-entry and entry-bar closes (inside the log). [a; measured 0-1 rows differ]
5. **Arm C's exit at or above +2R:** (a) a close below the MA exits at the next open; (b) the MA as an intraday stop re-set nightly; (c) both, whichever first. [a]
6. **Arm C's partial:** (a) none; (b) arm A's session-3, 50%, close-above-entry partial. [a]
7. **Arm B's +1R and +2R thresholds are measured in:** (a) B's own R (the candidate stop); (b) A's R (the entry-bar low), with results still in B's R. Everything else in B is A's rules unchanged, partial included. [a]
8. **A candidate stop above the entry bar's low (13 of 1,647 rows; arms B and C):** (a) no stop check on the entry bar; (b) stopped on the entry bar at the stop; (c) (a) plus a flag plus a -1R sensitivity line; (d) exclude by a counted reason. [c]
9. **Paired differences B-A and C-B are computed on:** (a) the intersection of signals priced on both arms, with own-population means and the drops by reason; (b) own populations only, as a difference of means. [a]
10. **F-HORIZON** (46.6-50.0% of arm-C rows open overall; 26.0-27.9% at >= 30 forward sessions; 22.1-23.8% at >= 60, a permanent floor because the log stops at 90 sessions; arm A 5.7%; no row reaches 126): (a) build now, report C with its open share, UNDETERMINED wherever the v2.2 gate fails; (b) hold the build until the log matures (state the trigger); (c) build now but suppress C's primaries until a named maturity. [a]
11. **The per-arm unpriceable reason names** (lock 4): (a) `no_candidate_stop`, `candidate_stop_at_or_above_entry`, plus `degenerate_risk` per arm; (b) other names (supply them). [a]
12. **Arms B and C carry:** (a) both bracket values and A's four censoring scenarios, defined identically; (b) the realistic bracket only. [a]
13. *(CHARC)* **Run directory prefix:** (a) `shadow-arms-<iso>` under `exports/research`; (b) another non-`shadow-expectancy-` prefix (supply it). [a]
14. *(CHARC)* **The arms reason vocabulary lives in:** (a) a new `ARM_EXCLUDED_REASONS` tuple, with the existing tuples and `test_constants.py` untouched; (b) the widened `ATTRIBUTED_EXCLUDED_REASONS`. [a]
15. *(CHARC)* **Arms code location:** (a) the exit-policy parameter in `simulator.py`, the orchestration in a new `arms.py`, and a new `test_l2_lock_arms.py`; (b) everything inside `run.py`. [a]
16. *(CHARC)* **Lock-1 "same inputs":** (a) one sqlite3-backup snapshot, base code vs head code, `started_iso_utc` and the directory name excluded; (b) back-to-back on the live DB. [a]
