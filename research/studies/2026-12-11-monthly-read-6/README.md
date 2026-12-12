# Monthly read #6 — the December read: QUARTERLY #2, the T10 checkpoint, and the first look at the widened eras

**Author:** RD. **Date:** 2026-12-11 (HST), on the operator's word ("start read #6"). **Standard:** watch-standard v2.9.
**Cited artifact:** `shadow-expectancy-20261212T033411Z` (run 234, data as of 2026-12-11, the first run on schema 43), copied to `artifacts/` per v2.1 (cite = commit).
**Extends:** [`2026-11-11-monthly-read-5/`](../2026-11-11-monthly-read-5/) and [`2026-09-09-quarterly-strategic-1/`](../2026-09-09-quarterly-strategic-1/). **Scripts:** `read6.py`, `live6.py` in this directory.
**Every number below was read fresh on 2026-12-11 (HST) from the live DB `mode=ro` (schema 43) and the cited artifact.**

**Bottom line.** Nothing is decided by this read. T4 stays banked negative and keeps softening. The widened eras are NOT yet mature (oldest stage-1 signal is 29 sessions old), so their expectancy is still unreadable; what can be said is that nothing in them looks different from the old population at the same young age. The ETF question closes with no action: the slice loses, but it is 7% of the mature sample, two correlated names carry half of it, and since the widening ETFs have almost stopped reaching the watch pool. Six months in, the programme has one banked negative and no demonstrated edge, and the account is now mostly out-of-framework holdings. One recommendation is put to the operator (section 5); it is not commissioned.

---

## 1. The monthly read (watch-standard §3.1)

**1. Drumbeat.** 22 of 22 NYSE sessions 2026-11-11..12-11 have an evaluation run and a shadow artifact (23 pipeline runs, 212..234, all complete; 2026-11-25 has two, the Thanksgiving-night re-read recorded in v2.7). No gap. T1 untripped.

**2. Funnel (newest).** 13,345 detections → 2,669 unique signals → **0 unattributed**. +915 signals since read #5 (1,754): the stage-2 screen roughly quadrupled the monthly accrual.

**3. Pricing.** Broad-watch trigger 1,573 / 2,419. Priced closed 1,484 signals / 260 names; triggered 1,573 / 267 names. Mature (age ≥ 30 sessions) closed 1,095 / 188 names. Scenarios, realistic: closed_only −0.322 (1,484) · mtm −0.260 (1,573) · forced_exit −0.260 · stop_level_adverse −0.310. Every scenario negative on both arms.

**4. Log maturity.** Detections 2026-06-05..2026-12-14 (action session), 419 tickers; 593,749 forward observations through 12-11; longest window 131 sessions. T9, score > 0, distinct names: HTF 282 · DBW 173 · VCP 160 · CWH 54 · FB 47 (read #5: 198 / 55 / 105 / 40 / 33).

**5. Live record.** Two new trades, both H2 fires, both `hypothesis_test_by_design`, both recorded in v2.7 / v2.9: 30 SN (12-02) and 31 MGNI (12-10, corrected by provenance correction 4 on 12-11). No exit since read #5. Intent contract HELD (SN was typed `standard` and corrected the same day on the operator's statement; v2.7). No mistake tag on any open trade. One A+ candidate row since read #5 (SXC, eval 199, 11-13): it did not trigger and no trade exists. **The admitting-gate witness and the first risk-flagged A+ witness both stay open.**

Open trades at the 12-11 close, all under the H2 management rule, none at +1R:

| trade | entry (fill) | stop | 1R | close 12-11 | open R | best R so far | +1R / +2R |
|---|---|---|---|---|---|---|---|
| 29 SG | 11.95 | 8.98 | 2.97 | 13.15 | +0.40 | +0.86 | 14.92 / 17.89 |
| 30 SN | 240.70 | 202.50 | 38.20 | 241.23 | +0.01 | +0.76 | 278.90 / 317.10 |
| 31 MGNI | 31.26 | 24.49 | 6.77 | 31.15 | −0.02 | +0.06 | 38.03 / 44.80 |

No `stop_adjust` event on any of the three: the rule is being kept. SG has given back half its best gain; under the rule that is the expected path, not a deviation.

**Carried items, now checked.** (a) The recorded stops on 29, 30 and 31 EQUAL their fire rows' `initial_stop` (8.98 vs 8.975; 202.50 vs 202.50; 24.49 vs 24.49). The form's watchlist prefill did not corrupt an R denominator on these three. (b) Trade 30's `trades.entry_price` is 240.47 while its entry fill is 240.70 (auto-corrected from Schwab 12-03, correction 46). `current_avg_cost` is 240.70, so R reads off the fill. The row column was never updated and the reconciliation raises `fills_trades_price_divergence` on it every night (7 unresolved rows). It is a record blemish, not a measurement error; closing it is an operator or CHARC question.

**6. Hypothesis progress (reader, `swing hypothesis list`).** H1 4/20 · H2 4/10 · H3 10/5 met · H4 0/10 · H5 3/30 live-standard, DECIDED on the shadow substrate. No decision criterion is within reach.

**7. Posture.** UNCHANGED: stop-engineering + market time. Section 5 puts one proposal to the operator; it lifts nothing until he says so.

### T4 trajectory (banked at read #4; reported, NOT re-decided)

| cohort (detection month; min age in sessions to 12-11) | triggered | closure | closed n / names | closed mean R [95% CI] | non-ETF (n) | mtm (n) |
|---|---|---|---|---|---|---|
| June (115) | 193 | 97.9% | 189 / 58 | +0.1181 [−0.254, +0.491] | +0.3186 (160) | +0.1651 (193) |
| July (93) | 346 | 98.3% | 340 / 84 | −0.4273 [−0.550, −0.305] | −0.3823 (310) | −0.4187 (346) |
| August (72) | 276 | 97.5% | 269 / 76 | −0.3662 [−0.511, −0.222] | −0.3685 (265) | −0.3359 (276) |
| September (51) | 217 | 100% | 217 / 46 | −0.1025 [−0.349, +0.144] | −0.1764 (207) | −0.1025 (217) |
| October (29; one session short) | 89 | 98.9% | 88 / 29 | +0.0696 [−0.263, +0.402] | +0.0385 (85) | +0.0828 (89) |
| November (9; immature) | 297 | 84.5% | 251 / 74 | −0.5352 (resolution speed) | — | −0.3730 (297) |
| December (1; immature) | 155 | 83.9% | 130 / 49 | −0.8182 (resolution speed) | — | −0.5004 (155) |

Pooled, age ≥ 30: **closed_only −0.2090 [−0.309, −0.109], n = 1,095**; **mtm −0.1904 [−0.290, −0.091], n = 1,113**; non-ETF closed −0.1862 [−0.291, −0.081] (1,019). Win rate 303/1,095 = 27.7%, Wilson LB 25.1%. Exit mix: initial_stop 666 · breakeven_stop 275 · ma_close_below 154.

Read: the pooled primary has moved −0.36 (read #4) → −0.29 (read #5) → −0.21. Both primaries still exclude zero by more than their half-width (0.100 against 0.209; 0.099 against 0.190). **The bank stands.** The softening is the autumn cohorts: September matured at −0.10 and October sits at +0.07, both with intervals spanning zero. Six cohorts now read June +0.12, July −0.43, August −0.37, September −0.10, October +0.07: two clearly negative months carry the pooled number, and three of five are indistinguishable from zero. The honest statement of T4 at six months is "the watch complement loses on average, and the average is a regime mix". That is still a validation of A+ gate selectivity and still nothing else.

### Other shadow arms

- **A+ arm:** 7 closed of 13 signals, −0.590 (1 win), unchanged since read #4. Standing caveat: entry-bar-low stop geometry, not the live mandate. The next hand-walk is owed at N = 10.
- **H2 arm:** 19 triggered of 26 signals; 17 closed at **+0.098 [−0.554, +0.750]**, 8 wins; mtm +0.062 (19). It is the only arm that is not negative, and its interval is 1.3R wide. One row (IOVA, +3.35) is a third of the gross profit. Three signals in the window are the three live fires: CDW (open, −0.44), SN (+2.97, closed on the shadow's rules while the live trade is open at +0.01), MGNI (open, −0.05). The SN pair is a fourth live-vs-shadow divergence and I have not run it down.

### Data-quality watches

- `invalid_ohlc`: **71, flat on every manifest since 2026-09-24**; 2.66% of 2,669. The two widenings added none.
- `degenerate_risk`: 35 (11-11) → 42 (11-14) → 47 (12-05), flat since. 1.76% of signals. It stepped with stage 2, as it did with stage 1; same mechanism (the 19-D risk-unit floor). Watch.
- `missing_observations`: 18 → 78 (2.9%), peaking at 95 on 12-10. It rises with the pool (the newest signals have no forward bar yet) and is not baselined. `insufficient_forward_depth` 14 (0.5%), down from 81 on 12-05: the step v2.7 asked about was late-arriving depth and has receded.
- Research health (probe, 2026-12-12T05:53Z): all eight checks GREEN; 0 post-baseline non-finite of 593,749; 0 coverage gaps; #8 `run 234: 350 detection(s) over a detect pool of 70`.

---

## 2. The widened eras: first look (NOT an expectancy read)

Era key = the detection's `run_id` in `results.csv`.

| era | triggered / names | age (sessions) | closure | closed mean R | mtm mean R | exit mix (closed) |
|---|---|---|---|---|---|---|
| pre-D84 (run < 200) | 1,106 / 191 | 33..131 | 98.4% | −0.2144 [−0.315, −0.114] (1,088) | −0.1955 (1,106) | stop 664 · breakeven 273 · MA 151 |
| D84, pre-widening (200..202) | 7 / 7 | 32 | 100% | +0.619 (7) | +0.619 (7) | — |
| stage 1 (203..212) | 107 / 34 | 20..29 | 86.9% | −0.510 [−1.057, +0.037] (93) | −0.339 [−0.827, +0.150] (107) | stop 76 · breakeven 16 · MA 1 |
| stage 2 (≥ 213) | 353 / 86 | 1..19 | 83.9% | −0.682 [−0.796, −0.569] (296) | −0.456 [−0.590, −0.321] (353) | stop 238 · breakeven 58 · MA 0 |

1. **Neither widened era is past the winner-resolution window.** The oldest stage-1 signal is 29 sessions old; stage 2's oldest is 19. Under v2.2 nothing here is bankable and I bank nothing. My November estimate ("readable about mid-December") was one to two weeks early for stage 1 and about five weeks early for stage 2: stage 1 crosses 30 sessions on the next run, stage 2's first signals in the last week of December, and a full stage-2 month not before late January.
2. **The exit mix is the proof of immaturity, not a finding.** One `ma_close_below` exit in 389 widened closes, against 151 in 1,088 before. The winners have not had time to trail out. The closed means are resolution speed.
3. **What can be said:** the widened eras do not look different from the old population at the same young age. Read #5 measured the then-young October and November rows at −0.20 and −1.05 closed; October has since matured to +0.07. A young cohort reading −0.5 to −0.7 closed is the normal starting point of the curve, and the mtm column (which is less biased by resolution order) reads −0.34 and −0.46 with a wide interval on stage 1. Neither is evidence for or against the widening.
4. **By age band (run ≥ 203), closed / mtm:** 0..9 sessions −0.80 / −0.50 (171 triggered) · 10..19 −0.57 / −0.41 (182) · 20..29 −0.51 / −0.34 (107). Monotone in the direction the convergence curve predicts.
5. **The read that decides anything about the widening is the February read** (stage 1 and the first six weeks of stage 2 mature), at equal age against the pre-D84 curve, partitioned by admission class (v2.5, v2.6).

### Pool, fires and cost since stage 2 (runs 213..234)

- **Watch pool:** 33 on the first stage-2 night, 12..31 through 12-02, then **45, 55, 76, 84, 88, 90, 70** on 12-03..12-11. Screen rows over the same nights were 330, 322, 358, 341, 367, 391, 311: the rows barely moved while the watch rate went from about 9% to about 23%. The pool growth the previous generation flagged is the tape, not the screen. Detections follow the pool exactly (5 per name, uncapped).
- **Fires:** A+ 1 (SXC, eval 199; did not trigger). H2 3 (CDW eval 199, SN eval 211, MGNI eval 218), all stage-2-admitted names, two taken. H4 0.
- **Cost:** whole run 94..380 s; `evaluate` 28..209 s (the three high nights 217..219 recorded in v2.7 did not repeat; ≤ 122 s since); `pattern_detect` 8..115 s (about 1.2 s per name at 90 names); `pattern_observe` 9..79 s against the 1,800 s trigger. **Cost does not bind. `detect_watch_pool_cap` stays UNSET.**

---

## 3. T10: the ETF universe-composition question — CLOSED, no action

The question has been carried since read #2: leveraged ETFs in the watch pool stop out almost every time; should the universe exclude them?

- **The slice at maturity:** 76 closed rows / 12 names, mean **−0.5154 [−0.822, −0.209]**, 11 winners; 64 of 76 exits at `initial_stop`. It is 6.9% of the mature closed sample.
- **It is two correlated names.** URTY (20 rows, −1.13) and TNA (19 rows, −1.01) are both 3x Russell 2000 and were detected over the same weeks. With UDOW (8) and SVIX (8) they are 55 of the 76 rows. The 11 winners are 7 BNO rows (one name, +3.30 mean), ARKG, DLLL and CIBR. The effective number of independent episodes is small; 76 overstates it badly.
- **It does not move the decision.** Pooled closed is −0.2090 with ETFs and −0.1862 without. T4 is negative either way.
- **The widening has made it nearly moot.** ETF rows are 8% of stage-2 candidates (521 rows, 55 tickers) but only 7 of 917 watch rows (AAPU 6, GLL 1) and 1 triggered signal. Every ETF row in the mature slice is pre-D84. They die at the gate now, at the cost of some evaluate time.
- **Disposition:** no exclusion is recommended. Nothing live depends on it: no ETF has been an A+ row in any era read here. An exclusion at the screen would save evaluate time and would be an operator config edit; I do not ask for it, because cost does not bind and a screen-side exclusion would be a second population boundary for no measured gain.
- **One thing for the operator, a caution and not a rule:** trade 14 BULZ (a 3x leveraged note, +0.09R) is one of the four closed H2 trades. The shadow evidence on leveraged products in the watch pool is as bad as any slice in the log (66 leveraged rows, near −1.0R). An H2 fire on a leveraged product is still an H2 fire under the registry; if he would rather not take those, that is a cohort amendment under V2.1 §VII.F, not a discretionary skip.
- **The 6-month gate (V2.1 §VII):** met on calendar (first detection 2026-06-05) and on count. It gates a promotion, and nothing is proposed for promotion.

---

## 4. Quarterly strategic review #2

### §6 re-validation, top to bottom

- **P1-NOW / P1 (the shadow engine and the broad-watch baseline): HOLD.** The instrument works: six months, 22/22 sessions this window, zero unattributed on every run, eight green checks. It has produced one banked decision (T4 negative, softening) and that decision changes nothing the operator does.
- **P0 (intent instrument): closed; contract held** on every post-epoch entry (15 trades, with SN corrected the day it was typed).
- **P2 (the B-backlog): NOT commissionable.** The scale predicate is now met on three substrates (HTF 282 names, DBW 173, VCP 160) against one in September. Predicates 3 to 5 (a ruleset with demonstrated edge, multi-substrate consistency, approved framing) are unmet and nothing in the log moves them. The log is not the constraint and has not been since September.
- **The three "do NOT" lines: HOLD.** No threshold was widened; the screen widening changed admission, not the gate. Size and frequency: see the H2 sizing note below.
- **T10 (the standing six-month checkpoint of the temporal-log programme):** the log is sound and is doing the job it was built for. It will not, by itself, answer the money question.

### The money question, bluntly

- **H1 is 4 of 20 after six months, and the fire rate has collapsed.** One A+ candidate row since 2026-09-02 (SXC, untriggered). The last A+ trades were entered in August. At this rate H1 is years from 20. The shadow A+ arm is starved the same way: 13 signals, 7 priced, in six months, and it prices a stop geometry nobody trades.
- **H2 is the only live programme accruing:** 4 closed, 3 open. Live closed mean **−0.18R** (BULZ +0.09, LQDA −0.32, ORKA −0.22, NRIX −0.28; my arithmetic from the fills).
  - By read-rule line: line 2 (14, 22, 26) −0.14; line 4 (21) −0.32. The mandatory sensitivity (excluding line 3) is unchanged: no line-3 trade is closed.
  - By management: trailed from the first days (14, 21, 22) −0.15; held on the initial stop (26) −0.28.
  - Four trades. It is a count, not an estimate.
- **A governance gap to close BEFORE H2 reaches 10, raised here and decided nowhere:** H2's frozen criterion is "Mean R-multiple within 25% of A+ baseline mean". The A+ baseline mean is four trades at +0.01R and will not be established when H2 closes its tenth trade (plausibly mid-2027 at the current pace, sooner if fires continue at December's rate). A criterion that references an undetermined quantity returns UNDETERMINED by construction. "Within 25% of +0.01R" is also not a usable band. The fix, if the operator wants one, is a §VII.F amendment made well before the sample completes (the H1 amendment is the precedent), not a reading invented at the decision.
- **H2 sizing.** SN carries two shares against a one-share budget (v2.7, operator concurs). With initial stops 15 to 25 percent below entry and no trail below +2R, each failed H2 trade costs close to a full 1R; three open H2 trades are about 3R of budgeted risk (about 4R with SN's doubling) held at once, all in one hypothesis whose live mean is negative on four closes. That is within his authority and inside the registry's tripwires (reader: `ok`). It is the largest concurrent exposure the framework has carried.

### Growth framing, fresh

- **Account NLV: $2,027.44 (epoch, 06-09) → $3,636.73 (12-11).** Deposits since the epoch: $1,600 (seven). Dividend $1.77.
- **Most of the account is now out-of-framework.** The 12-11 reconciliation excludes, as operator-declared out-of-framework holdings: SPCX 8 sh ($1,156.80), RKLB 8 sh ($449.60), ANT 4 sh ($485.24): **$2,091.64, 58% of NLV.** The swing book is about $1,545, of which about $751 is the three open trades.
- **The cash ledger does not know this.** Recorded out-of-framework withdrawals total $574.62 (the two June rows). The journal equity on the 12-11 run is $2,991.25 against a broker NLV of $3,636.73. The two unrecorded buys of 09-25 (carried since read #4) were never entered, and more has been bought since (3 + 3 shares then; 8 + 8 + 4 now).
- **The equity coherence check has not been evaluated since 2026-11-06, and leaves no record of that** (CHARC, read at the emitter `swing/trades/schwab_reconciliation.py`, mail `20261212T060101Z`; register D112). By design it fires only when no swing trade is open; SG opened on 11-06 and a trade has been open every night since. The 19 unresolved `equity_delta` rows all predate that and describe a +$618.64 state (ledger minus swing NLV). The run-level column (−$645.48 on 12-11) is a different quantity, ledger minus FULL broker NLV. What the swing-scoped drift is tonight is not established. Whether the check should also evaluate with trades open is a measurement question on this seat, not yet ruled.
- **Framework trading since the epoch:** 12 closed trades, **−2.40R, −$63.16** (A+ standard 4: +0.04R; broad-watch-labelled standard 3: −0.84R; H2 3: −0.82R; AMN `unintended_execution` −1.00R; PBF +0.21R). Open: +$13.82.
- **Read plainly:** the account grew by $1,609 on $1,600 of deposits. The framework has lost $63 realized in six months and holds $14 of open gain. The operator's capital is going into three out-of-framework stocks, not into the framework. That is his call and may well be the better use of the money; it means the $7,500 sizing floor is further from the real swing book ($1.5K) than it has ever been, and it means the cash ledger is missing the out-of-framework outlays since June, by an amount nobody has measured (the check that would measure it is the one above).

---

## 5. One proposal put to the operator (NOT commissioned)

**Price the H2 management rule on the shadow log.** The rule adopted on 12-02 (hold on the initial stop to +2R; no 20MA exit, no time stop below it) is being traded on three positions with no evidence either way; the three trades trailed from day one and the one held are four data points. The shadow log holds 26 H2 signals and 2,419 broad-watch signals with full forward paths. A re-simulation that prices, on the same entries, (a) the current shadow ruleset, (b) the candidate's own `initial_stop` in place of entry-bar-low, and (c) the H2 rule as adopted, would answer three standing questions at once: the stop-axis question (read #4: four of five shadow A+ twins died at a stop the live trades survived), the trail-from-entry versus trail-later contradiction (open since August), and whether the rule now in force is costing or earning. It is the one piece of engineering I would lift the posture for, because it decouples an answer from his trade count.

It crosses no schema, but it is a change to a research instrument, so its brief goes through CHARC. The H2 arm alone (26 signals) will not carry a conclusion; the broad-watch arm will, as a statement about the exit rules on the watch population, which is where H2 names come from.

**Not recommended:** any screen change; an ETF exclusion; a detect cap; anything on H1.

---

## 6. Operator actions this read surfaces (his, none urgent)

1. Record the out-of-framework buys (`swing journal oof-buy`, one per purchase, exact fill cost), or say that he would rather the ledger stop tracking them, which is a question for CHARC.
2. Discrepancy 141 (MGNI "held at broker, not in journal", raised on the 12-10 run before the trade was typed): close `journal_corrected`.
3. Trade 30's `entry_price` (240.47 against the 240.70 fill): the nightly `fills_trades_price_divergence` row will keep coming until the column is corrected or the class is acknowledged.

## 7. §3.2 log entry

See `docs/research-director-context.md`, entry `2026-12-11 — monthly watch read #6`.

## 8. Methods

Ages: NYSE sessions via `exchange_calendars` XNYS, detection_date → 2026-12-11. Closed = `exit_reason` set, not `horizon_mtm`, `open_at_horizon=False`; mtm = all triggered rows. CIs normal approximation, mean ± 1.96·SD/√n; Wilson z = 1.96. ETF set = `candidates.industry='Exchange Traded Fund'` (111 tickers). Era key = the detection's `run_id`. Live R = Σ qty·(exit − entry_price) / (Σ qty · (entry_price − initial_stop)) over non-entry fills; open R on `current_avg_cost` against the newest `candidates.close`. Out-of-framework values are the reconciliation run's own `out_of_framework_excluded` lines (run 172). The H2 line split is v2.9's hand method. Not done: no hand-walk (A+ priced N is 7, next at 10); the SN live-vs-shadow pair is not run down; the size of the ledger's out-of-framework gap is not measured; no equal-age comparison of the widened eras against the longitudinal artifact series (owed at the February read); risk-flag rows were not re-counted this read.
