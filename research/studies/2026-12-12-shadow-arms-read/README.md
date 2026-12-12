# The arms read: the H2 management rule and the candidate-stop geometry, priced on the shadow log

**RD, 2026-12-12.** Owed by the demand `docs/rd-demand-h2-rule-shadow-resim.md` (operator-approved 2026-12-11) after arc 1 merged at `9fab5af1`. **Nothing is decided by this read.** No registry criterion references it. It is evidence about a rule the operator chose; changing the rule is his.

- **Artifact:** `artifacts/20261212T133337Z/` (the five arms files, copied and committed per watch-standard v2.1). Produced by `python -m research.harness.shadow_expectancy.run --db ~/swing-data/swing.db --output-dir exports/research --arms` on main at `8a026210`, live DB read-only, schema 43, the log through run 234.
- **Extra cuts:** `arms_read.py`, output `arms_read.out`. Sections 1 to 6 follow the demand's section 2, stated before any arm number existed. Section 7 is exploratory and labelled so.
- **Gates behind the numbers:** lock 1 (arm A byte-equal to the nightly: `RESULT: ALL EQUAL` at `a2b9e266`); the golden gate (12 of 12 arm-B and arm-C rows hand-walked, L-RD-GOLDEN); my executing-return gate (L-RD-EXEC, tree `7998f2e0`). All in `docs/superpowers/plans/2026-12-12-shadow-resim-arms.plan-ledger.md`.

## 1. The three arms

Same signal, same trigger bar, same fill on every arm. Only the exit side differs. R is each arm's own (entry minus that arm's stop).

| arm | stop | management |
|---|---|---|
| A | the entry bar's low | the current ruleset: partial on session 3, stop to entry at +1R, staged 10/20 MA trail, a close below the MA exits |
| B | the signal's own candidate-row stop | as A (the breakeven and MA-staging thresholds are in B's own R, so B is not a pure stop swap) |
| C | the candidate-row stop | the H2 rule (watch-standard v2.7): no partial; below +2R no trail and no MA-close exit; stop to entry at +1R; from +2R the 21MA is the stop and a close below it exits |

**Depth is forward bars in the log after the entry bar**, the artifact's `forward_sessions`, not a calendar age. Read #6 keyed age on the calendar (n = 1,095 at age >= 30); this artifact reads 1,033 arm-A rows at >= 30 forward bars. Arm A here is -0.207 against read #6's -0.209: the same instrument on a slightly different cut.

## 2. The result (broad-watch; the decision bucket is >= 60 forward bars)

| | A | B | C |
|---|---|---|---|
| rows / names, >= 60 | 629 / 131 | 646 / 131 | 646 / 131 |
| mark-to-market mean R, >= 60 | -0.324 [-0.455, -0.192] | -0.209 [-0.251, -0.167] | **-0.484 [-0.548, -0.420]** |
| closed-only mean R, >= 60 | -0.324 (n 629) | -0.209 (n 646) | -0.726 (n 490; resolution speed, not read alone) |
| open share, >= 60 | 0% | 0% | 24.1% (156 rows) |
| mark-to-market mean R, >= 30 | -0.207 (n 1,033) | -0.200 (n 1,062) | -0.423 (n 1,062; open 28.2%) |
| per-name mean of means, >= 60 | -0.217 | -0.228 | -0.468 |
| non-ETF, >= 60 | -0.283 | -0.219 | -0.468 |
| median risk per share, % of entry | 3.3% | 17.7% | 17.7% |
| win rate, closed rows, all depths | 355 / 1,484 | 349 / 1,157 | 61 / 835 |

**Paired on the same signals (left minus right, mark-to-market R):**

| pair | >= 30 | >= 60 |
|---|---|---|
| C minus B (one denominator) | -0.224 [-0.264, -0.184], n 1,062 | **-0.275 [-0.330, -0.220], n 646** |
| B minus A (two R units, see 2.2) | +0.001 [-0.089, +0.091], n 1,033 | +0.104 [-0.011, +0.219], n 629 |

The ruling-8 sensitivity (the ten touched entry-bar rows scored -1R) moves C minus B to -0.262 at >= 60 and B minus A to +0.091. Neither sign changes.

### 2.1 Arm C against arm B: the H2 rule costs about a quarter of an R per trade on this population

- **The interval is clear of zero by five times its half-width**, at both depths, per name, and without ETFs.
- **The mechanism is in the exit mix (>= 60 bars).** Arm B closes 505 of 646 rows (78%) on a close below the moving average, at a mean of -0.02R: scratches. Arm C does not take that exit below +2R. It holds those same rows, and 384 of 646 (59%) go on to the candidate stop at -1.04R. C minus B on the rows where B scratched is -0.32R.
- **What C buys for that:** 53 of 646 rows (8.2%) ever reach +2R and latch the trail; they average +1.09R. 72 rows stop at entry after +1R. That does not pay for a 59% full-loss rate.
- **Arm C's losers are slow:** the median row that hits the initial stop takes 31 sessions to do it.
- **The open rows do not rescue it.** 156 arm-C rows are still open at >= 60 bars, marked at +0.28R on average. 127 of them are `LOG_TERMINATED`: the log stopped (90 sessions after detection), so their mark is final for this instrument. C trails B by 177.5R in total; the 156 open rows would each have to add +1.14R to their marks to close the gap, and the 29 that can still extend would each have to add +6.1R. Six of the 156 are past +2R.
- **Horizon, stated:** the log ends 90 sessions after detection. What an arm-C row does after that is not observed. "Open" here means "the log ran out".

### 2.2 Arm B against arm A: no difference per unit of risk; the two R units are not the same size

- In R, B minus A is zero at >= 30 bars and +0.10 with an interval touching zero at >= 60. **UNDETERMINED on sign.**
- **The units differ by five times.** Arm A risks a median 3.3% of the entry price; arm B risks 17.7%. In price terms, on the same entries, arm B's result is 2.6 points of entry price WORSE per trade than arm A's (-2.55% [-3.17, -1.93] at >= 60): level -1.56% for A, -3.96% for B, -9.16% for C.
- Which unit matters depends on sizing. At a fixed dollar risk per trade (the operator's 0.5% budget) the R column is the account result and B is no worse than A. But the wider stop buys about a fifth of the shares, and at this account size the share count is often one or two.
- **What B clearly does:** it narrows the distribution. Its interval at >= 60 is +/-0.04R against A's +/-0.13R. The entry-bar-low stop is a tight stop that is hit 64% of the time and occasionally pays many R; the candidate stop is a wide stop that is rarely hit under the staged trail and pays little either way.

## 3. The H2 arm and the A+ arm (reported; they carry nothing alone)

- **H2 arm, >= 60 bars, n = 12 rows (9 names; FTRE, LQDA and OII each appear twice):** A -0.450, B -0.312, C -0.656. C minus B -0.344 [-0.703, +0.014]. Same sign as broad-watch; the interval touches zero. At >= 30 bars, n = 15: C minus B -0.233 [-0.553, +0.087].
- **A+ arm, n = 8:** A -0.591 (n 7), B -0.166, C +0.022 mark-to-market with one row open (AMN run 116, +2.53R open). C minus B +0.188 [-0.562, +0.938]. Eight rows; no reading.
- Every row of both arms is printed in `arms_read.out` section 5.

## 4. Eras and maturity

- **Every row at >= 30 forward bars is pre-D84** (run < 200) apart from seven rows from runs 200 to 202. The widened screen eras have at most 29 (stage 1) and 19 (stage 2) forward bars: no arm reading exists for them. The result above is about June-to-October detections, a period in which the broad-watch baseline itself was negative.
- **The v2.2 gate, applied.** For C minus B at >= 60 bars the interval's half-width (0.055) is a fifth of its distance from zero (0.275), and the open rows cannot plausibly close it (2.1). For arm C read alone the winner-resolution window is not reached: `ma_close_below` exits are 34 of 646 and a quarter of rows are open, so **arm C's own level is UNDETERMINED as an expectancy**, as pre-stated. The paired difference is the determinable number, and it is negative.
- Nothing is banked: there is no registry criterion to bank against.

## 5. The live H2 trades and their twins (N = 7, sanity only)

| trade | live management, live R | shadow twin on the fire (H2 arm) A / B / C |
|---|---|---|
| 14 BULZ | trailed, +0.09 | none (entered 05-27, before the log) |
| 21 LQDA | trailed, -0.32 | -1.00 / -1.00 / -1.00 |
| 22 ORKA | trailed, -0.22 | +0.80 / +0.03 / -1.18 |
| 26 NRIX | held, manual exit, -0.28 | -1.00 / -0.42 / -1.00 |
| 29 SG | held, open | +0.52 closed / +0.36 open / +0.40 open (24 bars) |
| 30 SN | held, open | +2.97 closed / +0.36 open / +0.06 open (8 bars) |
| 31 MGNI | held, open | open on every arm (1 bar) |

On the three closed pairs arm C is the worst or tied-worst arm each time, and the live trailed exits on LQDA and ORKA beat arm C by 0.7R and 1.0R. Three rows; nothing is banked from them.

## 6. Exploratory, NOT pre-stated: does the rule's premise rescue it?

The H2 rule's reason is that an H2 name is bought extended above its 20MA, so a return to the 20MA is the expected path. Broad-watch is mostly not extended. Split by the signal's own `proximity_20ma` result (`arms_read.out` section 7):

| broad-watch, >= 60 bars | rows / names | A | B | C | C minus B |
|---|---|---|---|---|---|
| `proximity_20ma` pass (not extended) | 450 / 106 | -0.252 | -0.216 | -0.488 | -0.273 [-0.338, -0.207] |
| `proximity_20ma` FAIL (extended) | 196 / 66 | -0.488 | -0.193 | -0.473 | **-0.280 [-0.381, -0.179]** |

**The cost of the rule is the same on extended names as on the rest.** Being extended does not make holding through the 20MA pay. One thing does differ on extended names: arm A (the entry-bar-low stop) is about 0.3R worse than arm B there, so the candidate stop earns its width on extended entries. This cut was chosen after the main numbers were seen; it is a lead, not a finding.

## 7. What this says, bluntly

1. **The H2 management rule I recommended on 2026-12-02 is contradicted by this evidence.** On 646 signals and 131 names it is a quarter of an R per trade worse than the ordinary ruleset on the same stop, the H2 arm agrees in sign, and the rule's premise does not rescue it on the extended subset. The rule's stated cost ("a failed trade loses close to the full 1R") turned out to be the common case, not the exception: 59% of rows.
2. **It is not proof about H2 itself.** The H2 arm is 12 rows. The decision bucket is one regime (June to October), and the log cannot see past 90 sessions.
3. **The candidate stop is not an improvement per unit of risk.** It is a different shape: wider, calmer, a fifth of the shares.
4. **No arm is positive.** The best level in the table is -0.19R. This read ranks three ways of losing on a population already banked as negative; it says nothing about whether any of them makes money on A+ or H2 names.

**The decision in front of the operator** (his, not mine): keep the H2 rule on trades 29, 30 and 31 as the fixed form of the test, or return H2 trades to the ordinary advisories (arm B's management). A change mid-sample splits the H2 sample a third way (trailed 14, 21, 22; held 26; and whatever comes next), and any change to the live advisory is a V2.1 section VII.F question. My recommendation is in the session record, not here.

## 8. Caveats that bind any quotation of these numbers

- Depth is forward bars; era keys are by `run_id`; read #6's calendar ages are a different cut.
- B minus A in R mixes two R units; quote it with the price-terms line or not at all.
- Arm C's closed-only mean is a resolution-speed number.
- In the decision bucket arm C is always compared against a CLOSED arm B (no both-open pair has >= 60 bars).
- Arm C's MA21 uses post-entry closes only; 29 rows latched +2R before the MA existed (manifest `pre_ma_latch`).
- Ten rows touch the stop on the entry bar; four are open-fill stop-outs (GTLB runs 204 to 207).
- Re-detections of one name across runs walk overlapping bars: rows are correlated, which is why the per-name line is in the table.
