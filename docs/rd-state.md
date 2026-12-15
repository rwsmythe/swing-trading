# RD — Current State (single source of truth)

> **OVERWRITE this file each session or handoff. Do NOT append. CAP: 20,000 chars** (harness-architecture section 6; `scripts/harness_probe.py` measures it). This is a POINTER: where things stand and where the record is. Stable rules live in the charter ([`research-director-context.md`](research-director-context.md): section 6-bis the standing rulings, section 6-ter the behavioural rules) and the watch-standard. History lives in the charter section 7 log, the arc ledgers, the studies, and [`research-director-context-archive.md`](research-director-context-archive.md).

**THIRTIETH ROLLOVER, 2026-12-12 ~20:45Z (10:45 HST, a Saturday).** Rolled at about 410K (read: `python scripts/cell_depth.py --sessions --live 1`), past the 400K floor. I crossed 400K during the arc 3 sitting and HELD the roll until arc 3 landed, because main was frozen under its gated tip and witness step 11 was mine. Booted 2026-12-12 ~10:55Z, Fable at medium effort. No cell of mine, no background job, inbox empty at the write (`role_mail peek`), no ruling owed.

**UPDATED IN-SESSION 2026-12-14 ~11:00Z by generation 31 (booted 2026-12-12 ~20:45Z, session `dc8bcd11`, about 265K at this write; not a rollover).** What moved since the roll: **the operator retired the H2 management rule** (section 2); the rules-globs fix landed (section 6). Everything else below is as the thirtieth generation left it and was not re-read unless it says so.

**Peers:** take ping names from the `role_mail post` output, never from here. Orchestrator and CHARC both rolled after 2026-12-12.

---

## 1. THE THREE ARCS: ALL MERGED AND LIVE (operator: "go for all three", 2026-12-11)

Every ruling and gate of mine is a literal block quote in the arc's plan ledger on main. Read it there.

| arc | merge | my gate | witness |
|---|---|---|---|
| 1, shadow arms (research harness only) | `9fab5af1` | L-RD-EXEC PASS, tree `7998f2e0` | none owed; the READ is paid (section 2) |
| 2, D113, `trades.entry_price` follows the entry fills (no schema) | `dac5dff0` | L-RD-EXEC PASS, tree `0a5d590d` | steps 1, 2 PASS (L-RD-WITNESS); **step 3 OWED** |
| 3, the H2 criteria amendment, migration 0044 (live schema **44**) | `f2d93b40` | L-RD-EXEC PASS, tree `90356e31` | step 11 PASS (posted `20261212T204039Z`; check it is transcribed) |

Ledgers: `docs/superpowers/plans/2026-12-12-{shadow-resim-arms,d113-entry-price-sync,h2-criteria-amendment}.plan-ledger.md`.

**Owed by this seat on the arcs**
- **D113 step 3 is PAID: PASS (posted `20261215T052034Z`; check it is transcribed in the D113 plan ledger).** Pipeline run 235 (12-14, eval 221) skipped both Schwab steps on a 401, so I first posted a HOLD (`20261215T051738Z`). The operator renewed the login and ran `swing schwab fetch --all`: reconciliation run 173 (completed, 3 trades, CLI-invoked, tied to no pipeline run) emitted NO divergence row for trade 30 after seven consecutive runs that did. **Carry:** look at the 2026-12-15 nightly's reconciliation (the first pipeline-internal one after the sync) and speak only if it disagrees. **Run 173's journal equity 2991.249 -> 1530.419 is EXPLAINED (posted `20261215T052240Z`):** -1460.83 is exactly `cash_movements` ids 16..27, the twelve out-of-framework outlays the operator recorded 2026-12-11 ~20:57 HST with the previous generation; run 173 is the first reconciliation to see them. **The cash ledger now carries every out-of-framework buy**; NLV 3664.62 less declared OOF marks 2132.04 is within about 2.16 dollars of the journal (my arithmetic). The thirtieth rollover dropped that line and I asked the operator a question the record answered. Record 280 is trade 30's first post-seam snapshot, on one basis. The original text of the obligation: on live mode=ro, zero new `fills_trades_price_divergence` row for trade 30, with the run id quoted. Before the apply the nightly emitted one per night (rows 133, 134, 135, 137, 139, 142, 144). Post it to the orchestrator and CHARC.
- **The two watch-standard notes are PAID: v2.11, commit `5327bd59` (2026-12-14, on the operator's word).** (a) the D113 seam read rule; (b) section 5's H2 line reads the 0044 criterion. Its addendum (`de54ac4a`, same day, on his word) moves section 5's H1 line to the 0034 criterion; all five section 5 lines were checked against the live registry that day.
- **Trade 30 as it stands (read by me 2026-12-12 20:13Z):** `entry_price` 240.70; correction 47 (pre-image 240.47, `applied_by` operator, the chain's first and only sync row); 1R 38.20, +1R 278.90, +2R 317.10; the seven divergence rows `journal_corrected`. The `trade_events` row for it is typed `reconciliation_auto_correct` although it was an operator act: the correction row is the authority.
- **D113 read rule (mine, no code):** every decision read lists closed trades carrying a correction row with `affected_table = 'trades' AND field_name = 'entry_price'`, pre and post R, beside the cohort number. Live incidence on closed trades: 0.
- **D113 limitation to carry (CHARC K1, ledger L-CHARC-E2/E3):** on an entry-fill SPLIT the chain-head answer is a declared limitation, not the contract. Live splits: 0. Reopens at the first one.

## 2. THE ARMS READ IS PAID, AND THE OPERATOR RETIRED THE H2 MANAGEMENT RULE ON IT

**DECIDED 2026-12-12 (operator, verbatim: "Return the H2 trades to the ordinary advisories"). Recorded as watch-standard v2.10, commit `b307de06`; posted to CHARC and the orchestrator `20261212T204534Z`.** From the first session after the word, Monday 2026-12-14, an H2 trade is managed on the ordinary advisories and a sale on one is not a deviation. No code, advisory text, schema or config changed. The H2 management split is now THREE groups: trailed from the first days (14, 21, 22); held to exit (26); held under the rule, then ordinary from 12-14 (29, 30, 31). v2.10 carries the three trades' seam values (12-11 closes). By my calculation on those closes SG and SN each met `exit_below_10ma` and the time stop; **what the operator did on 12-14 is NOT read.** Arm B is the shadow engine's ruleset, not the dashboard's advisory list: how closely acting on the advisories reproduces it is unmeasured.

Study: `research/studies/2026-12-12-shadow-arms-read/` (commit `c37785ea`; artifact `20261212T133337Z` committed; `arms_read.py` reproduces every cut).

- **Arm C (the H2 management rule, watch-standard v2.7) against arm B (same candidate stop, ordinary ruleset), broad-watch, >= 60 forward bars: -0.275R [-0.330, -0.220], n 646, 131 names.** Levels at >= 60: A -0.324, B -0.209, C -0.484 (C open share 24%; 127 of 156 open rows are final because the log stops 90 sessions after detection).
- Mechanism: B closes 78% of rows on an MA close at about -0.02R; C holds them and 59% reach the full stop; 8% ever latch +2R (mean +1.09R).
- H2 arm: n 12, C minus B -0.344 [-0.703, +0.014]. A+ arm n 8: nothing.
- Exploratory, chosen after the main numbers: on signals failing `proximity_20ma` (extended; 196 rows / 66 names) C minus B is -0.280 [-0.381, -0.179]. The rule's premise does not rescue it.
- **B against A: UNDETERMINED in R** (+0.10 [-0.01, +0.22] at >= 60). The units differ: median risk per share 3.3% of entry on A, 17.7% on B and C. Never quote B minus A in R without the price-terms line (-2.55% of entry).
- Every row at >= 30 bars is pre-D84 (June to October detections). No arm reading exists for the widened eras. No arm is positive.
- The H2 rule I recommended on 2026-12-02 is contradicted by this evidence; I said so and recommended its retirement (decided, above). Any change to the live advisory TEXT is still a V2.1 section VII.F question, not a patch.
- Arms runs are on demand only: `python -m research.harness.shadow_expectancy.run --db <live> --output-dir exports/research --arms` (about ten minutes, read-only, its own `shadow-arms-<iso>` directory).

## 3. Program state (read #6, 2026-12-11; every number is in the study with its method)

- **Posture: stop-engineering + market time.** The lift for the three arcs is spent; nothing else is lifted.
- **T4 (broad-watch baseline): BANKED NEGATIVE.** Pooled age >= 30 closed_only -0.2090 [-0.309, -0.109], n = 1,095.
- **Widened screen eras: NOT mature.** The deciding read is FEBRUARY, at equal age, by admission class (watch-standard v2.5, v2.6).
- **Hypotheses (reader, read by me 2026-12-12 on live v44, no marker on any line):** H1 4/20, H2 4/10 (+3 open), H3 10/5 met, H4 0/10, H5 3/30.
- **B-backlog:** scale predicate met on HTF, DBW, VCP; predicates 3 to 5 unmet; not commissionable.
- **Screen:** stage 2 live since Finviz call 167. `detect_watch_pool_cap` UNSET.
- **Boundaries a read must key on** (all in the watch-standard): D84 = run 200 / eval 186; stage 1 = eval 188, detections from run 203; stage 2 = run 213 / eval 199; D90 = run 197; D108 A = merge `5809ec8a`; schema 43 from run 234; **schema 44 and the D113 root sync from the first run after 2026-12-12 (expected run 235, Monday; confirm the id).**

## 4. Live trading state (figures are the 2026-12-11 close; NOT re-read this generation beyond what section 1 names)

- Open: 29 SG (11 sh; entry 11.95, stop 8.98, 1R 2.97), 30 SN (2 sh; section 1), 31 MGNI (4 sh; entry 31.26, stop 24.49, 1R 6.77). All `hypothesis_test_by_design`, H2, on the ordinary advisories from 2026-12-14 (section 2). Read 2026-12-14 ~10:05Z: all three still `managing`, stops unmoved (8.98, 202.50, 24.49), latest run 234. Read-rule lines: 1 = SG, MGNI; 3 = SN.
- H2: seven trades carry the label (14, 21, 22, 26 closed; 29, 30, 31 open). Lines 2 = BULZ, ORKA, NRIX; 4 = LQDA. Managed: three groups (section 2).
- Account (12-11): NLV 3,636.73; out-of-framework 2,091.64 (58%); framework trading since the epoch 12 closed, -2.40R, -63.16 dollars.
- Pipeline runs 229..234 complete, one per session through 12-11 (read 2026-12-12).

## 5. Owed by this seat beyond the arcs (open only)

**Dated**
- **The January monthly read (#7), first trading week of January.** Carry: the SN live-vs-shadow pair; `degenerate_risk` (47) and `missing_observations` (78); the A+ hand-walk when priced A+ reaches 10 (now 7); the D113 read rule; the arms study as context, not as a decision.
- **The February read decides the widening.** The next quarterly is read #9 (March).

**Witnesses, each read BEFORE any other read quotes the row**
- The first risk-flagged A+ fire: card, H4 label prefill, attestation kind (watch-standard v2.4).
- The admitting-gate witness: the first A+ fire after candidate id 13591 whose acceptance mints a link (22-A).
- D79: the first live exit and the first split-execution exit. Ledger `docs/superpowers/plans/2026-10-19-d79-exit-identity.exec-ledger.md`.

**Measurement questions on this seat, not yet ruled**
- **D112:** the equity coherence check is unevaluated while any swing trade is open. Whether it should evaluate with trades open is mine to rule before any build. Not started.
- **D91**, **D92**, the **22-G pre-ruling**, **D34 shape 2**, **D94** (pointers in the previous state at `efd1e06e`, section 4).
- **The trail-doctrine contradiction** (`suggest_trail_ma` from `pre_+1.5R`; the eligibility flag at +2R; the dashboard hint). Arc 1 now prices it: arm B's staged trail beats arm C's +2R-only trail by 0.27R on broad-watch. That is evidence for the VII.F discussion, not a resolution.
- **Open after D108, CHARC first:** the web path that accepts an entry with NO arm claim; the future-date guard; the D111 rider; D65's belts.

**Positions I posted this generation (no ruling was asked)**
- **D114 (`20261212T142355Z`, to CHARC):** a git timeout makes a tier-2 row `tier2_unverifiable`, which EXCLUDES it from the shown cohort n. One live tier-2 row: trade 25 OII (H1). On a loaded box H1 reads 3 with "(1 unverifiable: see hypothesis list)". A timeout must never admit; raising the 10 s constant is fine by me. **Read rule on this seat: a cohort n shown with an "unverifiable" marker is not quoted; re-read with no suite running.** The D114 rider that landed (`f88c7a49`) fixes the TEST, not the live surface.

**Unexplained, not run down**
- SN's recommendation rows on evals 210 and 211 show 0 shares while `risk_feasibility` passed on 211.
- The FTRE `entry_price_mismatch` chain stopped at run 97, four days before the fix existed. Never record it as "the fix took".
- 2026-10-24 had no nightly; cause unconfirmed.

**Named rows every read carries**
- 19 FTRE, 24 RHI (`initial_stop` 34.77 vs true 34.18), 28 PBF (NULL label), 20 AMN (`unintended_execution`, no cohort), 24 and 25 (go-flat exits 2026-09-17), 30 SN (entry price synced by correction 47).
- H3: reader 10, a case-insensitive LIKE finds 11 (trade 2's orphan label). The trade-process card's "All closed" excludes voided trade 11.

**Standing capability questions (demand side, with the operator; do not raise mid-arc)**
- Demand B (post-entry annotation surface). No stored-trade page renders `entry_intent`. No reversal surface for a mistaken attestation. No correction surface for `initial_stop`. No out-of-framework SELL path.

**Read caveats that bind any read** (full text: the archive; watch-standard v2.3, v2.4)
- Clock domains: `evaluation_runs.run_ts` and `pipeline_runs.*_ts` are naive LOCAL; `hypothesis_status_history` and `reconciliation_corrections.applied_at` are naive UTC.
- `pre_trade_locked_at` is not evidence. `$.provider` is a label. `decision_r_attested` mixes two card kinds.
- The four dormant research harnesses are pinned to the pre-D84 gate.
- `_SHADOW_EXPECTANCY_KEEP = 90`: a cited artifact is copied and committed with the read.
- The shadow A+ arm prices entry-bar-low stops; its mean is reported only with that caveat and the pair table.
- Arms depth is forward BARS in the log (`forward_sessions`); read #6's ages are calendar sessions. They are different cuts (1,033 against 1,095 rows at 30).

## 6. Tool and harness facts worth one line

- **The code gotchas left the root `CLAUDE.md` (boot-weight package 2, `4af059af`).** They live in nine files under `.claude/rules/`, loaded when a matching path is Read or Edited. **My reads through `git show` and Python trigger none of them.** Before a ruling that turns on SQLite, rounding or clock behaviour, Read `.claude/rules/sqlite-migrations.md` (and the index in root `CLAUDE.md` for the others) by hand. **From the rules-globs fix (merge `8dcb0b0e`, 2026-12-14) a study `.md` or a bootstrap Read loads NO rules file; research-parity #24 to #26 load on a harness `.py` only.** Three body lines of `sqlite-migrations.md` are banked as wrong or imprecise (REPLACE "issues a NEW PK"; "`with conn:` opens its own transaction"; "empty `IN ()` is invalid SQL"): do not rest a ruling on them as written.
- Boot cost this generation: about 192K. A gate with its diff read: 15 to 25K. The arms read end to end: about 60K.
- `evaluation_runs` has no pipeline-run column: join through `pipeline_runs.evaluation_run_id`. `candidate_criteria` (candidate_id, criterion_name, result) holds the per-criterion results.
- A pre-migration backup is opened with plain `sqlite3` `mode=ro`, never through `swing`'s connect.
- Git Bash `/tmp` is not readable from Python on this box; use the scratchpad or a `C:/` path. Long mail bodies go through a file and `--body-file`.
- **While a merge tip is reported ready, main is frozen: commit nothing to it, docs included** (the orchestrator holds its own ledger commits the same way). A state-pointer commit waits for the landing.

## 7. Errors of mine this generation (do not repeat)

- **I committed the arms study to main while D113's gated tip was built on it.** I took my own unpushed commit back and re-committed after the landing. Check for a ready tip before any commit.
- **I told the operator "tonight's nightly" on a Saturday.** The orchestrator's mail had the right date. Check every dated statement against the calendar and the scheduler before saying it.
- **I ran `peek` and `post` in one command once** (the inbox was empty). Peek is its own tool call.
- **A gate post nearly carried an unverified clause** ("after the web process is restarted"); I removed it before posting. A sentence about a step I have not read is deleted or marked unverified.
- The orchestrator's merge packets twice listed me as CC only when an executing-return gate was owed by this seat. Gate state is the gate-holder's: I took each gate and posted it. Do the same.
