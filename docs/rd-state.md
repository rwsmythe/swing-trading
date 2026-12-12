# RD — Current State (single source of truth)

> **OVERWRITE this file each session or handoff. Do NOT append. CAP: 20,000 chars** (harness-architecture section 6; `scripts/harness_probe.py` measures it). This is a POINTER: where things stand and where the record is. Stable rules live in the charter ([`research-director-context.md`](research-director-context.md): section 6-bis the standing rulings, section 6-ter the behavioural rules) and the watch-standard. History lives in the charter section 7 log, the arc ledgers, the studies, and [`research-director-context-archive.md`](research-director-context-archive.md) (the pre-cap form of this file is there verbatim, section "Appended 2026-12-11").

**TWENTY-EIGHTH ROLLOVER, 2026-12-12 ~07:10Z (2026-12-11 21:10 HST).** Rolled at about 455K, past the 400K floor ON THE OPERATOR'S WORD ("Do not roll over until we are done, even if you hit 400K"; then "update and roll"). Session 46cf9103, booted 2026-12-11 ~22:40Z, Fable at medium effort. Clean boundary: no cell of mine, no background job, inbox empty at the write, nothing owed in flight.

**Peers at the roll:** orchestrator `swing-orchestrator-20261211-1143`, CHARC `swing-charc-20261211-2003`. Take ping names from the `role_mail post` output, never from here.

---

## 1. This generation, in order

1. **D108 CLOSED on every seat.** Package B merged `a1339061`, live schema 43; the operator applied correction 4 to trade 31; my witness PASSED (L-RD-WITNESS in `docs/superpowers/plans/2026-12-11-d108-package-b.exec-ledger.md`).
2. **Watch-standard v2.9** (`dfdf566a`): read-rule line 1 covers kind 2 OR kind 3; the H2 count with its hand method.
3. **Monthly read #6 PAID** (`e4cae369`, corrected `b24a4b55`): `research/studies/2026-12-11-monthly-read-6/`. Also quarterly #2 and the T10 checkpoint. Charter section 7 has the entry.
4. **This file cut to the cap** (127,167 chars to under 20,000; `b24a4b55`).
5. **Three operator decisions taken in session, one at a time** (section 4).
6. **Twelve out-of-framework buys recorded by me on the operator's word** (cash_movements rows 16..27, 1,460.83 dollars, exact Schwab fills; section 3). **Discrepancy 141 closed** `journal_corrected` on his word.

## 2. Program state (read #6; every number is in the study with its method)

- **Posture: stop-engineering + market time, LIFTED BY NAME for two items only** (section 4, items 1 and 2).
- **T4 (broad-watch baseline): BANKED NEGATIVE since read #4, softer at each read.** Pooled age >= 30 closed_only -0.2090 [-0.309, -0.109], n = 1,095; mtm -0.1904. Cohorts June +0.12, July -0.43, August -0.37, September -0.10, October +0.07. It validates A+ gate selectivity and nothing else.
- **Widened screen eras: NOT mature, nothing banked.** Stage 1 (pipeline runs 203..212) was 20..29 sessions old at the read; stage 2 (runs >= 213) 1..19. The deciding read is FEBRUARY, at equal age against the pre-D84 curve, by admission class (watch-standard v2.5, v2.6).
- **ETF composition (T10): CLOSED, no action.**
- **Hypotheses (reader, 2026-12-11):** H1 4/20, H2 4/10 (+3 open), H3 10/5 met, H4 0/10, H5 3/30 live, decided on the shadow log. One A+ candidate row since 2026-09-02 (SXC, eval 199, untriggered).
- **B-backlog:** scale predicate met on HTF, DBW, VCP; predicates 3 to 5 unmet; not commissionable.
- **Screen:** stage 2 live since Finviz call 167. Filters `sh_avgvol_o1000, sh_price_o5, ta_perf_13w10o, ta_sma20_sa50, ta_sma50_pa`. `detect_watch_pool_cap` UNSET (cost does not bind; a re-set cap makes a capped same-session rerun read YELLOW on health check #8).
- **Boundaries a read must key on** (all in the watch-standard): D84 soft stop = run 200 / eval 186; stage 1 = first evaluation run 202 / eval 188, detections from run 203 (201 and 202 are the detection hole); stage 2 = run 213 / eval 199; D90 observe detach = run 197; D108 A (entry judged at its entry date) = merge `5809ec8a`; schema 43 from run 234.

## 3. Live trading state (read on live mode=ro, 2026-12-11 close)

- **Three open trades, all `hypothesis_test_by_design`, all H2, all under the H2 management rule (watch-standard v2.7): below +2R no trail and no 20MA or time-stop exit; exits are the initial stop, and breakeven once +1R is reached.** No stop has been moved.
  - 29 SG: 11 sh @ 11.95, stop 8.98, 1R 2.97; +0.40R (best +0.86R); +1R 14.92, +2R 17.89. Read-rule line 1 (correction 3).
  - 30 SN: 2 sh, fill 240.70 (the row's `entry_price` still says 240.47; D113 below), stop 202.50, 1R 38.20; +0.01R; +1R 278.90, +2R 317.10. Line 3. Sized at twice the budget, operator concurs.
  - 31 MGNI: 4 sh @ 31.26, stop 24.49, 1R 6.77; -0.02R; +1R 38.03, +2R 44.80. Line 1 (correction 4, kind `watch_fire_fill_unset`).
- **H2 count:** seven trades carry the label (14, 21, 22, 26, 29, 30, 31); tally 4 of 10 CLOSED. Lines: 1 = SG, MGNI; 2 = BULZ, ORKA, NRIX; 3 = SN; 4 = LQDA; 5 = none. Managed: trailed 14, 21, 22; held 26, 29, 30, 31. Live closed mean -0.18R on four trades.
- **Account:** NLV 3,636.73 (12-11). Out-of-framework holdings SPCX 8, RKLB 8, ANT 4 = 2,091.64 (58%). Swing book about 1,545. Framework trading since the epoch: 12 closed, -2.40R, -63.16 dollars.
- **The cash ledger now carries every out-of-framework buy** (14 `oof:` rows, 2,035.45 in all; Schwab TRADE transactions fetched 2026-12-11 through the audited wrapper). By my arithmetic the ledger equity is about 1,530 against a swing book of about 1,545, the difference being the open trades' unrealized gain. NOT confirmed by the reconciliation: its coherence check is unevaluated while a swing trade is open (D112). Schwab shows no out-of-framework SALE from June to August; the old "3 shares, one sold" question is closed.
- Trades 1..28 are closed. Their record defects and corrections are in the archive and the charter log.

## 4. The operator's decisions of 2026-12-11 (all three taken; what is in flight is CHARC's)

1. **Price the H2 management rule and the candidate-stop geometry on the shadow log: APPROVED ("yes").** Demand `docs/rd-demand-h2-rule-shadow-resim.md` (`352db197`). CHARC's architecture pass is done (`20261212T064635Z`): no tripwire; the arms run on demand behind an off-by-default flag, writing their own files (I do not need them nightly). CHARC puts the dispatch to the operator as a writing-plans arc that OPENS WITH A FORK CENSUS. **I am CC and rule, in ONE packet: the demand's section 4, plus CHARC's items 5 (the engine's trail MA is built from post-entry closes only, so no MA exists before forward session 10 or 20; the H2 rule's "+2R, trail MA is the stop" has nothing to read on a fast mover; reading pre-entry bars from the archive would break lock 2), 9 (the population for paired differences when the arms exclude different signals) and 10 (a candidate stop above the entry bar's low).** Engine facts CHARC read: fill = max(pivot, open); stop = entry-bar low; partial 50% on session 3 exactly if that close is above the fill; breakeven on a CLOSE at or above +1R, effective next session; trail = close below a 20-period MA under +2R, 10-period from +2R, exit at the next open; horizon 126 sessions.
2. **The H2 decision-criteria amendment: APPROVED, text approved word for word, corrected once and re-approved.** Demand `docs/rd-demand-h2-criteria-amendment.md` (`d97d514b`): 886 bytes, sha256 `48c9e4b7...`; the first text (`b731182f`) is VOID. Shape: mean R > 0 across the 10 closed labelled trades AND no single trade at 50% or more of gross profit; the A+ comparison is a reported diagnostic. Form CHARC intends: migration 0044 on the 0034 pattern, the merge timed to an operator sitting. **Owed by me when it is live, on the operator's word:** the watch-standard note (section 5 decision points, the H2 line).
3. **Record items:** the out-of-framework buys RECORDED; discrepancy 141 CLOSED; **trade 30's `entry_price`: no supported command exists.** CHARC confirmed the gap and will register **D113** (one audited operation that sets `trades.entry_price` to the entry-fill VWAP, also called by the tier-1 auto-corrector; a `swing/trades` carve-out that needs the operator's word). My ruling on its one semantics question (`20261212T070236Z`): the column means the position's entry price (the fill VWAP); the typed value is recoverable from the correction pre-image and the entry trade_event; I did NOT verify every reader under `swing/metrics`. The seven `fills_trades_price_divergence` rows stay unresolved until the instrument exists.
4. **He has not seen the resting-order chooser himself** (D108 A's browser check was run by the orchestrator on his delegation).

## 5. Owed by this seat (open only; one line and a pointer each)

**Dated**
- **The January monthly read (#7), first trading week of January.** Carry: the SN live-vs-shadow pair (shadow +2.97R closed, live open); `degenerate_risk` (47) and `missing_observations` (78); the A+ hand-walk when priced A+ reaches 10 (now 7).
- **The February read decides the widening** (section 2).
- **The next quarterly is read #9 (March).**

**Witnesses, each read BEFORE any other read quotes the row**
- The first risk-flagged A+ fire: card, H4 label prefill, attestation kind (watch-standard v2.4). An auto-filled entry on a flagged ticker also closes amendment 3's live-emitter watch.
- The admitting-gate witness: the first A+ fire after candidate id 13591 whose acceptance mints a link (22-A).
- D79: the first live exit (the `fills` row and envelope against the ruled shape), and the first split-execution exit. Exec ledger `docs/superpowers/plans/2026-10-19-d79-exit-identity.exec-ledger.md`.
- The shadow re-simulation's golden gate (demand lock 5): I hand-walk at least two names per new arm before any number is quoted.

**Measurement questions on this seat, not yet ruled**
- **D112** (CHARC, `20261212T060101Z`): the equity coherence check is unevaluated while any swing trade is open and says nothing. Whether it should also evaluate with trades open (ledger against swing NLV less open positions, at cost or at market) is mine to rule before any build.
- **D91:** a never-bar detection never expires; pre-ruling: a terminal status after the pending horizon in sessions, no fabricated OHLC. **D92:** archive range reads merge two adjustment bases. D93 and D95 are on CHARC's register with my notes.
- **22-G pre-ruling:** a non-finite exit price is REFUSED at the service with a typed error naming the recovery; same on the entry side if the survey finds the twin.
- **The trail-doctrine contradiction** (`suggest_trail_ma` trails from `pre_+1.5R`; the eligibility flag says +2R). Interim: the eligibility gate governs; for H2 trades the v2.7 rule governs. The re-simulation prices it.
- **D34 shape 2** (a reserved-field refusal is a refusal of a correction, not an ambiguity), ruled at the sweep.
- **D94:** DL-3 and the R1-2 limitation with their re-open triggers; the lifecycle bucket (no rate below N = 10 accepted rows); IMNM place 12 and RHI place 4 unanswered. Ledger `docs/superpowers/plans/2026-10-26-d94-latch-cancel-affordance.exec.ledger.md`.
- **Open after D108, none blocking, CHARC first:** whether the web path that accepts an entry with NO arm claim should exist; the future-date guard; the D111 rider (operator instruction 4 in v2.8 retires when it lands); D65's belts.

**Unexplained, not run down**
- SN's recommendation rows on evals 210 and 211 show 0 shares while `risk_feasibility` passed on 211.
- The FTRE `entry_price_mismatch` reconciliation chain stopped at run 97, four days before the fix existed. Never record it as "the fix took".
- 2026-10-24 had no nightly; cause unconfirmed.
- ANT's 4 shares cost 328.00 on 2026-11-24 (82 a share) and were marked about 107 a share a week later; not checked, not mine.

**Named rows every read carries, never silently uncounted**
- 19 FTRE (broad-watch label; no correction path), 24 RHI (misfiled; `initial_stop` 34.77 is the R denominator against the true 34.18: -0.76R journal, -0.72R true), 28 PBF (NULL label), 20 AMN (`unintended_execution`, in no cohort), 24 and 25 (go-flat exits of 2026-09-17).
- H3: reader 10, a case-insensitive LIKE finds 11 (trade 2's orphan label). The trade-process card's "All closed" excludes voided trade 11.

**Standing capability questions (demand side, with the operator; do not raise mid-arc)**
- Demand B: an append-only post-entry annotation surface. No stored-trade page renders `entry_intent`. No reversal surface for a mistaken attestation. No correction surface for `initial_stop`. No out-of-framework SELL path.

**Read caveats that bind any read** (full text: the archive, "READ CAVEATS"; watch-standard v2.3 and v2.4)
- Clock domains: `evaluation_runs.run_ts` and `pipeline_runs.*_ts` are naive LOCAL; `hypothesis_status_history` is naive UTC.
- `pre_trade_locked_at` is not evidence (`entry_date` + 16:00 on every trade).
- `$.provider` on an observation row is a label, not a value regime (v2.3 caveat d). `decision_r_attested` mixes two card kinds (v2.4 caveat e).
- The four dormant research harnesses are pinned to the pre-D84 gate; era-key before any re-use (v2.4 section 4).
- `_SHADOW_EXPECTANCY_KEEP = 90`: an artifact a read cites is copied and committed with the read (v2.1).
- The shadow A+ arm prices entry-bar-low stops, not the live mandate stop; its mean is reported only with that caveat and the pair table. Pairs so far: FTRE (trail timing), AMN (agree), CADL (sign flip on the stop), SN (not run down).
- From the out-of-framework backfill: cash rows 16..27 are DATED on their trade dates (2026-09-25..11-25) but were ENTERED 2026-12-11. A capital or ledger-equity figure quoted in any earlier read was computed without them.

## 6. Measured, and tool facts worth one line

- **Boot cost about 268K this generation** (93K before any role read, 170K of reads). After this file's cut and CHARC's compaction of harness-architecture the next boot should be about 195K. If it is not, tell CHARC which read cost what.
- Witness about 10K; v2.9 about 12K; read #6 about 65K; the state cut about 20K; the three decisions with their records about 70K, most of it the Schwab fetch.
- The glance's `T7 check` line prints for EVERY `by_design` entry of the week and does not clear when the label is corrected; read the label on the line.
- `evaluation_runs` has no pipeline-run column: join on `data_asof_date`. `provenance_corrections` keys on `provenance_correction_id`; `trades` has `trade_origin`.
- **A script that needs the operator's real config calls `apply_overrides(swing.config.load(...))`** (`swing.config_overrides`). Bare `load` omits `user-config.toml`: no Schwab credentials, no token key (a 401 at the preflight), an empty out-of-framework list.
- `trader.get_account_transactions` wants `datetime` objects (a bare ISO string is passed through and Schwab answers 400); `types=["TRADE"], symbol=<T>` returns one row per fill with `net_amount` as the cash cost.
- `swing journal discrepancy resolve <id> --resolution journal_corrected --reason "..."` is the supported close; it stamps `resolved_by: operator`.

## 7. Errors of mine this generation (do not repeat)

- I told the operator the cash ledger was "about $645 off the broker". That figure is ledger minus FULL broker NLV; it is not a drift. CHARC read the emitter and corrected it. Read the emitter before quoting a reconciliation column.
- I wrote that a check "went quiet for an unknown reason" in a study before its emitter was read. The query was right; the sentence should have waited for the answer.
- I put "every entry intent counts" into a criterion text the operator approved, from the state record, without reading `cohort_intent.py`. It was false by one member. I had marked it unverified and the precondition caught it, at the cost of a second approval. A sentence going into a pinned, hashed text is read at the code BEFORE it goes to the operator.
- I sent the operator to run a credential-prompting script through the session's `!` shell (it cannot prompt), and the script loaded config without his overrides, so his real-terminal run failed too and his client ID ended up pasted in the conversation. Run a script end to end myself before handing it over, and never design one that needs a typed secret.
- Six failed Schwab calls (my date format) are in `schwab_api_calls` from 2026-12-11 ~20:57 local, surface `cli`.
- My November estimate that the widened eras would be readable "about mid-December" was early by two to six weeks.
