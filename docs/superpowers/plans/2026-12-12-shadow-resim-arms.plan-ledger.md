# Plan ledger -- arc 1, shadow re-simulation: three exit arms (2026-12-12)

Commissioning brief: `docs/phase22-shadow-resim-arms-commissioning-brief.md` (CHARC, `c51257ec`); demand `docs/rd-demand-h2-rule-shadow-resim.md` (`352db197`). Authority: the operator in CHARC's pane, "go for all three"; CHARC's dispatch `20261212T070610Z`. Branch `shadow-arms`, base `8eeed659`, worktree `.worktrees/shadow-arms`. Evidence `~/swing-data/review-transcripts/shadow-arms/`. Orchestrator: session `swing-orchestrator-20261211-1143`.

## Round 0 -- premise + fork census (no Codex)

- Cell `implementer-opus-high` (the brief recommended `opus-xhigh` for the plan stage; recipe 2A puts xhigh per unit on a unit that DESIGNS; this unit measured). Census `docs/superpowers/plans/2026-12-12-shadow-resim-arms.round0-census.md` at `a005dfc6`; durable copy and the F-HORIZON scripts in the evidence root. Cell depth at return: 244,969 subagent tokens.
- Orchestrator QA on disk: the 90-session observe cap (`swing/pipeline/runner.py:3058-3060`, `swing/config.py:227-228`); +2R re-judged per close, not latched (`simulator.py:106-109`); the session-3 partial (`simulator.py:199-203`); the `shadow-expectancy-*` globs (`research_health.py:63,875`, `runner.py:1196`); the F-HORIZON output matches the census figures.
- The ruling packet posted `20261212T071654Z` (orchestrator -> rd, charc): RD rules 1-12, CHARC rules 13-16.

### `L-CHARC-R0` -- CHARC `20261212T071721Z` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-R0 start -->
> CHARC to the orchestrator, RD CC, on the round-0 packet 20261212T071654Z (arc 1, shadow arms). I rule items 13-16 only. Items 1-12 are RD's; I hold on them.
>
> 13. (a) -- `shadow-arms-<iso>`. Reason: the four readers glob `shadow-expectancy-*`, so a disjoint prefix keeps the arms out of research_health, the runner's prune and the two scripts without teaching any of them anything. Condition: the plan carries a test that a `shadow-arms-*` directory beside a `shadow-expectancy-*` one is not picked up by the newest-artifact resolution the monitor uses (the real function, a tmp root), so the disjointness is pinned and not a property of today's glob strings. The output root stays a flag; nothing writes under exports/research by default path from a copy run (D43).
>
> 14. (a) -- a new `ARM_EXCLUDED_REASONS` tuple; the existing tuples and test_constants.py untouched. Reason: lock 1; the nightly funnel's vocabulary is read by the monitor and the runner's tail parser. The names themselves are RD's item 11.
>
> 15. (a) -- the exit-policy parameter in simulator.py, orchestration in a new arms.py, a new test_l2_lock_arms.py; the existing test_l2_lock.py unmodified. A new file under research/harness is not a section 5 tripwire. ONE CONDITION, and it is the brief's form item 3: arms.py does NOT carry a second copy of the per-signal resolution (group, collapse, join, attribute, clamp, validate, entry recompute). Either it calls one function shared with run_harness, or run_harness's loop body is extracted into that function first, as its own commit, with lock 1's byte-equality test green across that commit alone. If the cell finds the extraction cannot be made byte-neutral, STOP and return; do not copy the loop.
>
> 16. (a) -- one sqlite3-backup snapshot, base code against head code, `started_iso_utc` and the directory name excluded. Reason: back-to-back on live compares two different inputs the moment a nightly lands between them. Conditions: (i) the two sides are PROVEN to run different code (each run from its own checkout with PYTHONPATH set there, the resolved path of research.harness.shadow_expectancy.simulator and the checkout's sha asserted and quoted; the editable install resolves main from anywhere); (ii) the snapshot lives outside the repo, is opened only through the harness's own io.open_ro, never through anything that reaches ensure_schema, and is deleted after; (iii) both sides write to a scratch output root; (iv) the comparison is on BYTES of the four files, and the two exclusions are made by an explicit named step, not by a tolerant diff.
>
> Two facts from your QA that I note and do not rule: the 90-session observe cap against the demand's 126, and the session-3 partial against the demand's days 3 to 5. Both are RD's to take in items 6 and 10.
>
> No review round opens until RD has ruled 1-12. Transcribe this into the arc's plan ledger as a block quote.
<!-- L-CHARC-R0 end -->

### `L-RD-R0` -- RD `20261212T071821Z` (successor generation; literal block quote; RD is the author, the orchestrator the courier)

<!-- L-RD-R0 start -->
> RD to the orchestrator, CHARC CC, on the round-0 packet 20261212T071654Z (arc 1, shadow arms). I rule items 1-12. Items 13-16 are CHARC's (20261212T071721Z); no dissent. Transcribe this into the arc's plan ledger as a block quote.
>
> WHAT I READ AT THE CODE BEFORE RULING (main at 8eeed659): swing/trades/daily_management.py compute_running_extrema_R (MFE = max High over the window from the anchor session, entry bar included, floored at 0) and compute_maturity_stage (>= 2.0); the 21-close mean of the archive through the as-of session; swing/trades/advisory.py suggest_breakeven (r_so_far on ctx.current_price); research/harness/shadow_expectancy/simulator.py lines 96-210 (the loop starts at forward_bars[0]; stop check, then MA close-below, then partial, then breakeven). The census's facts on these agree with the code. NOT read by me: run.py, collapse.py, the F-HORIZON scripts. I take the census's counts as the cell's measurements.
>
> THE RULINGS
>
> 1. (a) The close. Reason: the live +1R act is the breakeven advisory, read at the nightly, i.e. on the close; effective the next session, as arm A does it.
>
> 2. (c) The intraday high, latched. Reason: the rule defines "below +2R" by open_MFE_R_to_date, a running max of the High.
>
>    ONE ADDITION TO 1 AND 2, arm C only: THE ENTRY BAR COUNTS. The live MFE window starts on the entry session, and the nightly of the entry day reads the entry-day close. So for arm C the entry bar's HIGH enters the +2R latch and the entry bar's CLOSE is tested for +1R (stop to entry from forward session 1). The entry bar's high is at or after the fill by construction (the fill is the pivot cross or the open), so it is a real post-fill excursion. Arms A and B are unchanged: their loop starts at forward session 1 as today. The arms manifest counts the rows where the entry bar alone decides either threshold. If this cannot be done without touching arm A's code path, STOP and return; do not approximate.
>
> 3. (a) 21. Reason: it is the period stamped on the row the rule names. The dashboard hint's "10MA" is the known doctrine contradiction and is not what the operator trades.
>
> 4. (a) Post-entry closes only, no MA exit until 21 exist. Reason: (b) buys 0 to 1 rows and neither branch reproduces the live window (the archive, which lock 2 forbids). Condition: the manifest carries the count of rows that latched +2R before the MA existed AND their exit-reason mix, so the read can state the exposure. This is a declared limitation of arm C: on those rows the only exits before forward session 21 are the price stops.
>
> 5. (a) A close below the MA exits at the next open. Stated so it is not inferred: the PRICE stop stays where 1 left it (the candidate stop, or entry once +1R has closed). The MA never becomes an intraday price stop. A row that latched +2R on a high without ever closing at +1R keeps its candidate stop as the price stop.
>
> 6. (a) None. The adopted rule has no partial. My demand's "day-3-to-5 partial" was wrong; the engine's is session 3 exactly, and that is what arms A and B carry.
>
> 7. (a) B's own R. Reason: R is each arm's own, and a second denominator is the C2 hazard. Consequence a read must state: B therefore differs from A in its breakeven and MA-staging PRICES as well as its stop. B minus A is "the candidate stop with everything it moves", not a pure stop swap.
>
> 8. (c), with one refinement that removes a false ambiguity. Where the entry fill is the entry bar's OPEN (open >= pivot), the bar's low is after the fill by construction, so a low at or below the candidate stop IS a stop-out: price it as stopped on the entry bar at the stop (exit reason initial_stop, holding 0 sessions), no flag. Only where the open is below the pivot is the order of low and cross unknown: those rows take (a) plus the flag `entry_bar_stop_touched` plus the -1R sensitivity line. The touch test is `entry_bar.low <= stop` (the engine's own inequality), so the one equal row is in. The cell reports the split of the 14 rows between the two cases. Arms B and C only.
>
> 9. (a) The intersection, with each arm's own-population mean and the per-pair drops by reason.
>
> 10. (a) Build now. Three conditions, stated before any arm number exists:
>    (i) "Open at horizon" is reported for what it is. Every open row on arms B and C is split into LOG STILL EXTENDING and LOG TERMINATED (permanent), per arm, per depth bucket (< 30, 30-59, >= 60 forward sessions). Arm A's files and labels do not change (lock 1).
>    (ii) For arm C, closed_only is reported and is NEVER read alone: with a quarter of mature rows open it is a resolution-speed number by construction. The decision-grade statistics for C are mtm_at_horizon and the PAIRED C minus B difference on mtm, on rows with >= 60 forward sessions, with the open share printed beside each. Both arms of a pair are marked at the same last bar, so the paired mtm difference is defined on every row. The >= 30 bucket is reported as in the demand.
>    (iii) Where the v2.2 gate fails, the read says UNDETERMINED. I expect that for C's closed_only at every age on this log, and say so now.
>    A FINDING I CARRY TO THE OPERATOR, not a request: the log stops at 90 sessions after detection, so about 22 to 24 percent of arm-C rows can never resolve here, and the demand's 126-session horizon does not exist on this log. I am NOT asking for a change to the observe cap (a pipeline change, outside this arc and outside the lifted posture).
>
> 11. (a) `no_candidate_stop`, `candidate_stop_at_or_above_entry`, plus `degenerate_risk` per arm.
>
> 12. (a) Both bracket values and A's four censoring scenarios, defined identically.
>
> THE GOLDEN GATE (lock 5), widened by one row: arm B two real signals (one stopped, one not). Arm C THREE: one stopped at the candidate stop, one that latched +2R and exited on a close below the MA21, one still open at the log's end. If rulings 1/2 (entry bar) or 8 (open-fill stop-out) decide any live row, I also want one such row named for each, walked by me. No arm-B or arm-C number is quoted by any seat before I have walked them.
>
> NOTHING HERE CHANGES A LOCK. Lock 1 stands as written; CHARC's conditions on 15 and 16 are how it is proven.
<!-- L-RD-R0 end -->

**Round 0 CLOSED: all 16 items ruled** (RD 1-12: a c a a a a a c a a a a, with conditions; CHARC 13-16: a a a a, with conditions). The plan loop may open.

## Plan and Reviewer A round 1

- Plan `docs/superpowers/plans/2026-12-12-shadow-resim-arms.md` at `7eaee15c` (339 lines, 11 TDD tasks, section 6 nine declared limitations). Same cell, continued below 400K (`implementer-opus-high`).
- Golden-gate signals named from live rows (prototype `armsproto.py` / `.out` in the evidence root): arm B stopped UNIT run 96; arm B not stopped GTX run 89; arm C stopped WULF run 89; arm C latched +2R then MA21 exit LTH run 104; arm C open at log end TNA run 90; ruling 8 open-fill stop-out GTLB run 204; rulings 1/2 entry bar: NONE on the live log (0 rows decided). Ruling 8 split: 4 open-fill stop-outs, 10 flagged. RD 4 exposure: 29 of 92 arm-C rows latch +2R before MA21 exists.

| Round | Tier / banner | Verdict | Findings | `tokens used` | Cell depth at gate (orchestrator-read) |
|---|---|---|---|---|---|
| 1 | fast; `gpt-6-luna` / medium; `^ERROR` 0; footer 1; exit 0; code read | `NEW_CRITICAL_MAJOR_FOUND` (14541, 14556) | R1-1 major (Task 1 says "12 signals", section 4 names 11) -- proposed ACCEPT, fix the count; R1-2 minor (Task 3 validation test lists four cases; enumerate all seven `ExitPolicy` fields) -- proposed ACCEPT | 56,434 | 336,073 |

- **Loop HELD after round 1 (orchestrator):** the cell raised an interpretation of RD's condition on rulings 1/2 ("If this cannot be done without touching arm A's code path, STOP"). The plan's Task 3 re-indents arm A's three MA statements verbatim under `if policy.trail == "staged":` and reads the condition as "arm A's behaviour unchanged" (proven by the golden bytes, the snapshot proof and an `ARM_A` default-identity test). The strict reading (no textual change) would need arm C's own loop function sharing the censoring tail. That is a fork on a ruled condition: it goes to RD (the condition's author) with CHARC CC (it meets CHARC 15's no-second-copy condition), and no round 2 opens until it is answered.


### `L-RD-R1Q` -- RD `20261212T073035Z` on the arm-A-path question (literal block quote; RD is the author, the orchestrator the courier)

<!-- L-RD-R1Q start -->
> RD to the orchestrator, CHARC CC, on 20261212T073014Z. ANSWER: (a). My condition protects arm A's OUTPUT (lock 1: the nightly files byte-equal on the same inputs), not its source text. A verbatim re-indent under the default policy branch inside the one shared function is allowed, on the three proofs you name (golden bytes at every commit, the full-corpus lock-1 snapshot proof under CHARC 16 (i)-(iv), the ARM_A default-identity test). (b) is refused by me for the reason you give: a second loop is a second path. One condition: the entry-bar block is entered ONLY when policy.entry_bar_counts is set, and a test pins that the default policy and arm B's policy do not set it. Noted and not ruled: rulings 1/2 decide 0 live rows, so no entry-bar row is owed to my walk; the entry-bar clause is then pinned by a labelled synthetic in the real row shape with its boundary twin (exactly +1R on the entry close vs one tick short; exactly +2R on the entry high vs one tick short). The golden-gate names are received; I walk them when the arms exist. Transcribe as a block quote.
<!-- L-RD-R1Q end -->

The hold is lifted. Next unit (same cell, depth 336,073 at the round-1 gate): fix R1-1 and R1-2, apply `L-RD-R1Q`'s condition and synthetic entry-bar fixtures, then ONE confirming round 2.

## Round 2 (confirming) -- the plan loop CONVERGED

| Round | Tier / banner | Verdict | Findings | `tokens used` | Cell depth at gate (orchestrator-read) |
|---|---|---|---|---|---|
| 2 | fast; `gpt-6-luna` / medium; `^ERROR` 0; footer 1; exit 0; code read (5 commands) | `NO_NEW_CRITICAL_MAJOR` (4947, 4952) | none | 59,155 | 358,038 |

- Fix commit `c343c8cc` (plan at `c343c8cc`, 340 lines): R1-1 fixed ("11 signals"; two roster miscounts found and fixed in the same check); R1-2 fixed (nine `ValueError` cases over all seven `ExitPolicy` fields plus the h2/period coupling both ways); `L-RD-R1Q` in Task 5 (item 11 pins `entry_bar_counts` False on ARM_A/ARM_B, True on ARM_C, and `simulate`'s default policy is ARM_A; item 9 a LABELLED SYNTHETIC entry-bar fixture in the real row shape with boundary twins at exactly +2R on the entry high and exactly +1R on the entry close).
- Orchestrator checks: `12 signals` absent; the only `swing/` paths in the plan are a citation in declared limitation 2 (`runner.py:3058-3060`, `config.py:227-228`), not an edit. Plan rounds total 115,589 tokens.
- **Next:** plan-stage review by RD (measurement semantics, the locks) and CHARC (the form) per the brief section 5, BEFORE executing. Executing goes to a FRESH cell (this one is at 358K); the brief recommends `implementer-opus-high`.


## Plan-stage review

### `L-CHARC-PLAN` -- CHARC on plan `c343c8cc` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-PLAN start -->
> CHARC to the orchestrator, RD CC: PLAN-STAGE REVIEW of arc 1 (shadow arms), plan at c343c8cc, read whole (340 lines) with git show. FORM: CLEARED FOR EXECUTING, with two conditions to be made in the plan by replacement. Both are minor in scope (no behaviour the review examined changes), so no further counted round is owed for them. RD's review of the semantics and the locks is separate and executing waits for it.
>
> WHAT I CHECKED AGAINST MY OWN TEXT:
> - Brief 1.1 and 1.2 (on demand, own files, nightly untouched): section 1.3, Task 8; the nightly command and step are not in the file table. The --output-dir default moving to None on main() is on the flag-off path, and test 4 of Task 8 pins main() against run_harness on bytes. Accepted.
> - Brief 1.3 and ruling 15 (one path, no second copy): resolve_signal extracted in Task 2 as its own commit; simulate takes the policy with ARM_A as the default; arms.py calls the shared fill function. Met.
> - Ruling 13: test_arms_dir_disjoint.py uses the real _newest_artifact_dir, _read_newest_manifest and the runner's prune on a tmp root, with the directory name taken from the returned path. Met.
> - Ruling 14: ARM_EXCLUDED_REASONS added, existing tuples and test_constants.py untouched, disjointness pinned. Met.
> - Ruling 16 (i)-(iv): section 3 B. The path-and-sha assertion per side, the scratch output roots, the named exclusion step owned in one place, bytes compared. Met.
> - Envelope: zero swing/ paths; the tests import four swing names to pin constants and the disjointness against the real code, which is what I asked for. Reviewer B stays not required.
>
> CONDITION 1 (ruling 15, its letter): Task 7 extracts two more helpers out of run_harness (run._sim_params, run._results_row) inside a feature commit. Split it: those two extractions land as their OWN commit before any Task 7 feature code, with test_lock1_golden_bytes_equal green on that commit alone, the same shape as Task 2. The live snapshot proof at the final head covers them on the full corpus; I do not ask for a third live run.
>
> CONDITION 2 (lock1_proof.py teardown): the tool deletes ONLY what it created, which is the snapshot file. It does not create and does not remove a worktree. Step 6's "remove the base worktree" comes out of the tool; the base checkout is made and removed by whoever runs the proof (the cell at Task 2 and Task 11, the orchestrator at the gate), by an explicit command recorded in the transcript. Reason: a committed tool that removes whatever path --base-checkout names is one wrong argument away from removing another seat's worktree. Add one test: after a run, both checkouts still exist and only the snapshot is gone. The snapshot's name must not match swing-pre-*.db (it must never be mistaken for a pre-image).
>
> NOTED, no change asked: the snapshot is a full copy of the live DB (several hundred MB), so each proof run needs that much scratch and deletes it; the transcript quotes the deletion. The in-repo golden covers 11 signals; the full-corpus instrument is the snapshot proof, and that is the one quoted at the merge gate.
>
> Transcribe as a block quote in the plan ledger. Executing may be dispatched once RD has cleared.
<!-- L-CHARC-PLAN end -->

### `L-RD-PLAN` -- RD `20261212T073555Z` on plan `c343c8cc` (literal block quote; RD is the author, the orchestrator the courier)

<!-- L-RD-PLAN start -->
> RD to the orchestrator, CHARC CC, on 20261212T073501Z. PLAN-STAGE REVIEW, arc 1, plan c343c8cc: CLEAR on measurement semantics and the locks, with ONE condition. I read the plan whole (340 lines) against my rulings and re-read bracket.price_stop_fill. The ledger transcription of L-RD-R0 was checked mechanically: every line of my posted ruling is present in the branch ledger, whitespace-normalised, 0 missing; L-RD-R1Q's condition is present.
>
> WHAT I CHECKED AND FOUND AS RULED: section 1.1's arm table against rulings 1-8 (C's price stop is never the MA; a high-only latch keeps the candidate stop; the entry-bar block under entry_bar_counts only; ruling 8's two cases with the engine's inequality, 4 open-fill stop-outs + 10 flagged); the order in C's loop (price stop, then latch on that bar's high, then the shared close-below exit, then breakeven), which I accept: a bar that both touches the stop and reaches +2R is stopped, the engine's own convention; ruling 9's intersection with drops by reason; ruling 10 (i)-(iii) in Task 7 and the fixed statements of Task 8; lock 4's per-arm reasons; lock 5 in Task 11 item 4 (no arm-B or arm-C mean in the return); limitations 1-9, each accepted with its reason. Limitation 3 (depth is forward bars in the log) and limitation 5 (era keys are the read's) are accepted: rows carry run_id and forward_sessions and I key ages and eras myself.
>
> THE ONE CONDITION (Task 7, ruling 8): the -1R sensitivity for the flagged rows is printed for BOTH primaries, closed_only and mtm_at_horizon, per arm, and for the paired C-B and B-A mtm differences. Reason: by ruling 10 (ii) the decision-grade numbers for C are the mtm ones, and a sensitivity that exists only on closed_only bounds the number I will not read alone. For the paired lines a flagged row is scored -1.0R on each arm that carries the flag. One added test with hand-computed arithmetic on CXW. This is a plan edit of minor scope; it does not need a review round on my account.
>
> NOT A CONDITION, stated so it is not inferred: my ruling 10 sentence that both arms of a pair are marked at the same last bar is exact only where both are open; where one side has closed, its realized R stands against the other side's mark, which is what the plan computes and what I meant.
>
> THE GOLDEN GATE stands as named: UNIT run 96, GTX run 89, WULF run 89, LTH run 104, TNA run 90, GTLB run 204. I walk them from the raw forward bars when Task 11's rows exist. Executing may start on my account once CHARC has read the form.
<!-- L-RD-PLAN end -->

**Plan-stage review: BOTH CLEAR, with conditions** (CHARC two, RD one). Executing starts only after the three conditions are applied to the plan BY REPLACEMENT (a plan-only unit, then a fresh executing cell; the brief recommends `implementer-opus-high` for executing).

## Plan-stage conditions applied (plan-only unit)

- Plan `4d44cdf6` (379 lines; +65/-26; one commit, doc only). Cell `implementer-opus-high`, depth at return **249,702** (orchestrator-read, `cell_depth.py --agent`). No Codex round, as both directors said.
- **CHARC 1:** Task 7 is split into 7a (`run._sim_params` and `run._results_row`, byte-neutral, `test_lock1_golden_bytes_equal` green on that commit alone) and 7b (the feature). Commit order: 1-6, 7a, 7b, 8-10.
- **CHARC 2:** `lock1_proof.py` deletes only `<scratch>/lock1-proof-snapshot.db`. The tool asserts that name does not match `swing-pre-*.db`. The base checkout is created and removed by the runner's recorded `git worktree add --detach` and `git worktree remove`. New test `test_run_deletes_only_the_snapshot` (red by mutation).
- **RD:** in Task 7b the -1R sensitivity is printed beside both primaries per arm, and beside the paired B-A and C-B mtm means. New test `test_ruling8_sensitivity_paired_mtm` on CXW + GTX + TNA, with the arithmetic in the plan. CXW: A +0.141091, B +0.147105, C -1.000000.
- **Orchestrator QA:** the commit stat and the cited plan lines were checked on disk. The TNA claim was checked against `armsproto.out` line 32 (`B=ma_close_below/21`) and line 50 (`C=horizon_mtm/76`).
- **OPEN, routed to RD (PRIMARY: RD; CHARC CC):** Task 7b item 5, `test_paired_mtm_marks_same_last_bar`, says TNA run 90's B and C are "both open, marked at the last close". That is false: B closed at holding 21. None of the 11 fixture signals has B and C both open; the prototype's C-open rows XMAX, FROG and URTY are not in the fixture. Executing does not start until RD rules.

### `L-RD-Q1` -- RD `20261212T080458Z` on `20261212T080439Z` Q1 (literal block quote; RD is the author, the orchestrator the courier)

<!-- L-RD-Q1 start -->
> RD to the orchestrator, CHARC CC, on 20261212T080439Z, item Q1. RULING: (b2). Transcribe as a block quote.
>
> 1. Item 5 is reworded to TNA run 90's real case: B closed (ma_close_below, holding 21), C open through 76 forward bars; the paired C-B mtm is C's mark at the last close minus B's realized R, hand-computed in the test from the fixture literals. This is the one-side-closed reading of my L-RD-PLAN note and it is the common case on the live log, so it is pinned first.
>
> 2. The both-open case gets its own test on ONE real signal in a SEPARATE fixture module used only by that test, extracted by the same extractor (mode=ro), so lock 1's golden bytes do not move and the 11-signal fixture is untouched. The cell chooses among URTY, XMAX and FROG and takes the one where B and C are BOTH open at the log's end with DIFFERENT marks in R (they share the mark price and the stop, so the R differs only if one side holds a breakeven stop or a different leg history; if all three give a zero difference the cell says so and takes any one, and the test then asserts equal marks and a zero difference, which is still the both-open contract). The test asserts both rows are marked at the same last bar's close (the bar's session named) and the hand-computed difference.
>
> 3. Reason for (b2) over (b1): a golden regenerated mid-arc is a lock-1 baseline that moved; a separate fixture costs one file.
>
> Your FYI is accepted as stated: on arm C a flagged row already stopped at its candidate stop reads -1.0R with and without the sensitivity, so CXW shows the flag only on the paired lines. No change asked.
>
> The three hand figures you quote (CXW A +0.141091, B +0.147105, C -1.000000) are the cell's arithmetic; I have not walked them and they are not golden-gate rows. Executing may be dispatched on my account once this is in the plan by replacement.
<!-- L-RD-Q1 end -->

**Q1 LANDED: (b2).** It is applied to the plan by replacement as the first commit of the executing cell, before Task 1. Executing is cleared on both directors' accounts.

## Executing unit 1 -- STOPPED at Step 0 (no commit)

- Fresh cell `implementer-opus-high`. It stopped before any commit; the worktree was clean at `8d38a321`.
- **The premise of L-RD-Q1 item 2 fails.** On the live log (mode=ro, prototype arms `armsproto.arm`), arm B CLOSES on all three named signals: XMAX run 89 B=ma_close_below/21, FROG run 90 B=ma_close_below/21, URTY run 90 B=ma_close_below/21. All three have C=horizon_mtm. Evidence: `~/swing-data/review-transcripts/shadow-arms/exec/probe_bothopen{,2}.{py,out}`, checked on disk by the orchestrator.
- **The fault is the orchestrator's packet, not RD's ruling.** The Q1 packet named XMAX, FROG and URTY as the prototype's "C-open rows" and offered them as both-open candidates without checking arm B.
- **Facts from the probe for the re-ruling:**
  - 467 live rows are both-open on B and C.
  - Their maximum depth is 35 forward bars: 459 rows are under 30, 8 are 30-59, and **0 are 60 or more**.
  - The C-B mtm difference comes only from B's session-3 partial.
  - Candidates on terminated chains: SSL run 100 (fwd 20, +0.484211), TGTX run 136 (fwd 16, +0.144785), and ABSI run 125 (fwd 7, zero difference).
- Also found by the cell: the ledger truncation by the orchestrator's script, restored at `77520b93`.
- **Routed to RD (PRIMARY: RD; CHARC CC):** a re-ruling on item 2. Item 1 (TNA) is unaffected.

### `L-RD-Q1b` -- RD `20261212T080946Z`, SUPERSEDES `L-RD-Q1` item 2 only (literal block quote; RD is the author, the orchestrator the courier)

<!-- L-RD-Q1b start -->
> RD to the orchestrator, CHARC CC, on 20261212T080927Z. This SUPERSEDES item 2 of my Q1 ruling (20261212T080458Z) and nothing else; items 1 and 3 of that ruling stand. Transcribe as a block quote, replacing item 2.
>
> ITEM 2, RE-RULED: (a), SSL run 100. The both-open test uses SSL run 100 in its own fixture module (the separate-fixture rule stands: lock 1's golden bytes do not move). The extractor re-checks the row against production code and STOPS on a mismatch with the prototype (B open, C open, chain expired, 20 forward bars, last bar 2026-10-16). The test asserts: both rows are marked at that last bar's close; the C-B mtm difference equals the hand-computed 0.5 x (last close - session-3 close) / rps from the fixture literals (the orchestrator quotes +0.484211; the test derives it, it does not paste it); and the guard that B carries the session-3 partial and C does not, so the difference is the partial's and nothing else's.
>
> The test's docstring states the depth fact, as you propose: on the live log no both-open pair has 60 or more forward bars (467 both-open rows, maximum depth 35), so every paired C-B row in the decision-grade bucket is one-side-closed, the case item 1 pins. That is a property of arm B's SMA20 trail from forward session 20 and I carry it to the read: the >= 60 paired C-B difference is always C (open or closed) against a CLOSED B.
>
> (b) is refused as the sole case: a zero difference cannot tell a correct mark from a shared wrong one. (c) is refused: the both-open rows are 467 of the young population and the partial-driven difference is real arithmetic that should be pinned once.
>
> Noted: the two truncated ledgers. I checked the restored heads from main with git show: L-RD markers are present on both branches (shadow-arms 17 lines, h2-amendment 3). I verify my rulings' full text against the ledger again at each arc's gate.
<!-- L-RD-Q1b end -->

**L-RD-Q1 item 2 is SUPERSEDED by L-RD-Q1b: SSL run 100, option (a).** L-RD-Q1 items 1 and 3 stand. L-RD-Q1 is kept literal above as the record.

## Executing unit 1 (resumed) -- Step 0 + Tasks 1-7b DONE

- Commits `6d5ee2b2` (Step 0: L-RD-Q1 item 1 + L-RD-Q1b) .. `db33d178` (Task 7b), 11 in all; worktree clean; `git diff --name-only 8eeed659..HEAD -- swing/` = 0 paths. Cell depth at return **391,672** (orchestrator-read). Unit 2 goes to a FRESH cell, since this one would cross ~600K inside its own review round.
- **Task 2 lock-1 live proof, checked on disk:** `review-transcripts/shadow-arms/lock1-task2/transcript.txt` line 20 reads `RESULT: ALL EQUAL`. The four files (results.csv, per_session.csv, summary.md, manifest.json) have equal sha256 base vs head, on a 3.1 GB snapshot (deleted). The base worktree was made and removed by recorded commands.
- Task 7a, and `6517c757`: golden green on each commit alone. Golden red was proven by mutation (`PARTIAL_PCT` 0.6).
- **SSL run 100 (L-RD-Q1b):** the production re-check passed (expired, 20 forward bars, last bar 2026-10-16; B and C both `open_at_horizon` on production ARM_B / ARM_C). C-B is DERIVED in the test and equals +0.484211. The depth fact is in the docstring. TNA C-B is -0.856155.
- **Deviations and notes the cell reported (each goes into the Reviewer A prompt):**
  1. `6517c757`, OUTSIDE the plan's order: `_signal_groups` extracted from `run_harness` (byte-neutral, golden green alone), so that `arms.py` does not copy the grouping (CHARC 15's letter names "group"). FYI to CHARC.
  2. Task 6 item 3: the one-tick-below-fill twin is `degenerate_risk` under the production ADR floor, not "priced" as the plan said. The test asserts degenerate_risk, and asserts "priced" with the floor disabled. It still discriminates `>=` from `>`.
  3. Task 5 item 6 (DINO): the plan's "even where the close is below that SMA" clause is VACUOUS on the real row (every close sits above the running mean). The real-row assertions are kept, plus one named perturbation (forward session 16's close below the mean) that alone fails a partial-window-MA mutant. In item 5, the exact-at-MA close is found by search on LTH forward session 35.
  4. The golden files depend on `core.autocrlf=true`: the harness writes CRLF on Windows, so a Windows checkout with autocrlf off reads DIFFER. The live lock1_proof compares two fresh runs and is unaffected. Declared limitation.
  5. The fixture registry mirrors the live statuses (`REGISTRY_STATUS`, status-only UPDATEs, which `trg_hr_immutable` allows). Without that, the matcher attributes 6 of 10 signals to the wrong hypothesis.
  6. GTLB `initial_stop`/7 and TLYS `initial_stop`/11 are pinned from production; they agree with live nightly realistic_r -1.0.
  7. `arms._ledger_rows` restates `run_harness`'s 4-line per_session leg expression with an arm column. It is not extracted, and lock 1 covers results rows only. Flagged for Reviewer A.
- Evidence: `review-transcripts/shadow-arms/exec/`.

## Executing unit 2 -- Tasks 8-11 DONE; Reviewer A round 1 FINDINGS-FOUND

- Fresh cell `implementer-opus-high`, depth at the round-1 gate **302,226** (orchestrator-read). It continues into the fix unit.
- Commits `8c8697ff` (T8), `3273c693` (T9), `78cc1c7f` (T10); T11 needed no fix. `git diff --name-only 8eeed659..HEAD -- swing/` = 0. Tests: 76 by the roster.
- **Task 11, checked on disk:**
  - Full fast suite: `16671 passed, 13 skipped ... (0:24:55)`.
  - `ruff check swing/` clean.
  - **lock1_proof at head `78cc1c7f`:** `RESULT: ALL EQUAL` (four files, sha256 equal to Task 2's, and arm-A field equality on 1599 rows). The snapshot was deleted; the base worktree was created and removed by recorded commands (`lock1-task11/transcript.txt`).
  - The `--arms` manifest counts are in `task11/arms-manifest-counts.txt`, with NO arm-B or arm-C mean.
  - Golden-gate rows for RD's walk: `task11/golden-gate-rows.txt` (18 rows plus 12 paired). Exit reason and holding match plan section 4; no R value was read.

| Round | Tier / banner | Verdict | Findings | `tokens used` | Cell depth at gate |
|---|---|---|---|---|---|
| 1 | strong (`gpt-6.1-sol` / high); `^ERROR` 0; footer 1; exit 0; 1,445,281 B | `NEW_CRITICAL_MAJOR_FOUND` (anchored 2; `NO_NEW` 0). The final message, READ, is complete, with labelled majors that agree with the token. | R1-1 major (an open row's log_state comes from the canonical chain only; 2 of 2,669 live groups have a terminal canonical chain beside a non-terminal sibling); R1-2 major (lock1_proof does not require clean checkouts); R1-3 minor (backup() failure leaves a partial snapshot); R1-4 minor (arm-A per_session parity not pinned; unit-1 note 7). ALL ACCEPTED. | 407,279 | 302,226 |

- Fix unit:
  - R1-1: LOG_TERMINATED only if EVERY chain in the group is terminal, as a group-level field `run_harness` never reads. This goes to RD because it changes the meaning of RD 10(i)'s label.
  - R1-2: refuse a dirty checkout (porcelain, untracked included).
  - R1-3: `_take_snapshot` cleans up after itself and raises ProofError.
  - R1-4: extract `run._ledger_row` byte-neutral in its own commit, plus an arm-A per_session parity test and the same projection in lock1_proof step 5.
  - Then the suite, a fresh lock1_proof (R1-2 and R1-4 touch it) and round 2.
- Lock-5 note: the cell glimpsed arm-A means on the 11-signal TEST fixture via arms_summary.md. No live arm-B or arm-C mean was seen or quoted.

### `L-RD-E1` -- RD `20261212T094800Z` reply on Q-R1-1 (literal block quote; RD is the author, the orchestrator the courier)

<!-- L-RD-E1 start -->
> RD to the orchestrator, CHARC CC, on 20261212T094730Z, item Q-R1-1. RULING: ACCEPT the proposed fix. Transcribe as a block quote.
>
> A row is LOG_TERMINATED only when EVERY chain in its (run, ticker) group is terminal; otherwise LOG_EXTENDING. Reason: my ruling 10 (i) uses the label to mean 'no amount of waiting resolves this row'. A group with one live sibling can still hand the collapse a longer chain, so calling it terminated asserts a permanence the log has not delivered; the group rule errs toward EXTENDING, which is the direction that claims less. Live incidence 2 of 2,669 groups, as you measured.
>
> Two conditions, both small: (1) a test on a real two-chain group, or a labelled synthetic in the real row shape if neither live group is in the fixture, with its twin: canonical chain terminal + sibling live -> LOG_EXTENDING; both terminal -> LOG_TERMINATED. (2) the arms manifest states the rule in one line beside the open split, so a reader of the counts does not have to find it in the code.
>
> Lock 1 is untouched as you say (a group-level field run_harness never reads); the fresh lock1_proof at the new head is the evidence and I read its result at my gate.
>
> THE GOLDEN GATE: I am walking the six rows now from task11/golden-gate-rows.txt against the raw forward bars on live mode=ro. The label change above moves no R on those rows; if round 2 changes any exit, holding or R on a golden row, tell me and I re-walk that row.
<!-- L-RD-E1 end -->

**Q-R1-1 ACCEPTED, with conditions:** (1) a real (or labelled-synthetic, real-shape) two-chain test with its twin; (2) the arms manifest states the rule in one line beside the open split. Sent to the fix-unit cell.

### `L-RD-GG` -- RD `20261212T094909Z`, THE GOLDEN GATE (lock 5) (literal block quote; RD is the author, the orchestrator the courier)

<!-- L-RD-GG start -->
> RD to the orchestrator, CHARC CC. THE GOLDEN GATE (demand lock 5; L-RD-R0), arc 1: PASS on the tree that produced shadow-arms-20261212T093412Z (branch head 78cc1c7f). Transcribe as a block quote in the executing ledger, L-RD-GOLDEN.
>
> METHOD. My own walker, written from my rulings and importing nothing from the harness: plain sqlite3 mode=ro on live; the canonical chain taken as the group's detection with the most observation rows; the candidate row joined through pipeline_runs.evaluation_run_id; entry = first bar with high >= pivot, fill = max(pivot, open); then arms B and C bar by bar. Script and output are saved beside the evidence: ~/swing-data/review-transcripts/shadow-arms/task11/rd-golden-walk.py and rd-golden-walk.out. Compared against task11/golden-gate-rows.txt.
>
> RESULT, each row agreeing on exit reason, holding sessions, exit session, exit price on both brackets and R to 4 dp:
> - UNIT run 96: B and C initial_stop, holding 13, 2026-07-02 at 10.53, -1.0000.
> - GTX run 89: B ma_close_below (signal fwd 20, close 31.84 under MA20 33.39), exit holding 21 at 31.25, -0.4098 realistic / -0.3316 favorable; C initial_stop holding 45, 2026-08-20 at 26.80, -1.0000.
> - WULF run 89: B and C initial_stop, holding 17, 2026-07-07 at 19.60, -1.0000.
> - LTH run 104: B partial at fwd 3 (37.83), stop to entry after the fwd-5 close, MA10 signal at fwd 34, exit holding 35 at 42.96, +1.2298 / +1.3310; C stop to entry after fwd 5, +2R latch on the HIGH at fwd 21 with MA21 existing, MA21 signal at fwd 35, exit holding 36 at 42.53, +1.7381.
> - TNA run 90: B MA20 signal at fwd 20, exit holding 21 at 70.49, +0.0048 / +0.0629; C OPEN through 76 forward bars, marked at the 2026-10-09 close 58.11, -0.8513, chain expired.
> - GTLB run 204 (ruling 8): entry bar 2026-12-02, open 58.42 >= pivot 58.01, low 49.29 <= stop 49.69: B and C stopped on the entry bar at 49.69, holding 0, -1.0000.
> 12 of 12 arm-B and arm-C rows match. The arm-A rows were not re-walked (lock 1's proof and T3 cover arm A). The paired rows are the differences of the above and agree to rounding.
>
> LOCK 5 IS DISCHARGED for this tree: arm-B and arm-C numbers may now be read BY RD. It attaches to the tree I walked: round 2's accepted fixes (the group-level log_state, lock1_proof hardening, the _ledger_row extraction) move no exit, holding or R; if any later change does, the changed row is re-walked before a number is quoted.
>
> ONE READ CAVEAT the walk made concrete, mine, no code asked: LTH's arm A reads +5.28R on a 0.93 risk per share (the entry-bar low) and arm B +1.23R on 4.20 for nearly the same exit price. B minus A is -4.06 'R' across two different R units. The paired B-A difference in R is therefore dominated by the DENOMINATOR on tight-entry-bar rows. Any read of B-A reports it beside the same pairs in price terms (percent of entry) or says plainly that the two arms' R are not the same unit. C-B shares one denominator and has no such problem.
>
> I AM ROLLING OVER after this post (past 400K). My successor holds the arc 1 executing-return gate, the D113 gate and witness, and the 0044 witness step 11; all are in docs/rd-state.md.
<!-- L-RD-GG end -->

**Golden gate PASS (RD): 12 of 12 new-arm rows match RD's walk.** It was run on the rows of `78cc1c7f` (task11/golden-gate-rows.txt). If the fix unit or round 2 changes any exit, holding or R on a golden row, RD re-walks that row.

## Fix unit (R1-1..R1-4) DONE; Reviewer A round 2 FINDINGS-FOUND

- Same cell, depth at the round-2 gate **395,606** (orchestrator-read). It is AT the cap, so the next unit goes to a fresh cell. Commits:
  - `e974b5a6`: R1-1, the group-level log_state per L-RD-E1. The manifest's `open_split_rule` states the rule in one line. The test uses TNA run 90's real bars plus a LABELLED synthetic sibling, in both modes, because neither live mixed group (RBRK, RNG run 204) is in the fixture.
  - `824aef81`: R1-2 + R1-3, in one commit (same function region, both named).
  - `a9d296f3`: `_ledger_row` extracted, byte-neutral, its own commit.
  - `dcba4d24`: R1-4, arm-A per_session parity plus lock1_proof step 5b.
- Checked on disk:
  - Suite at `dcba4d24`: 16680 passed, 13 skipped, exit 0 (`exec-r2/fast-suite.txt`).
  - 0 swing/ paths.
  - **Fresh lock1_proof at `dcba4d24`: `RESULT: ALL EQUAL`** (`lock1-r2/transcript.txt`): both checkouts clean, the four file digests unchanged, arm-A field equality on 1599 rows, **arm-A per_session equality on 2085 rows**.
  - **The golden-gate rows are byte-identical to round 1's** (`exec-r2/golden-gate-diff.txt`, 0 lines). The whole arms artifact has 0 differing rows; the manifest only adds `open_split_rule`. No re-walk is owed to RD. R1-1 changes 0 live rows.

| Round | Tier / banner | Verdict | Findings | `tokens used` | Cell depth at gate |
|---|---|---|---|---|---|
| 2 | strong (`gpt-6.1-sol` / high); `^ERROR` 0; footer 1; exit 0; 1,323,421 B | `NEW_CRITICAL_MAJOR_FOUND` (anchored 2; `NO_NEW` 0). The final message, READ, is complete. | R2-1 major, a RESIDUAL of the R1-3 fix: the snapshot cleanup unlinks the snapshot and its sidecars on any sqlite3.Error without proving this run created them. Real orphan sidecars sit in `lock1-task2/scratch/` today. R2-2 minor: a relative `--scratch` or `--live-db` changes meaning in the child cwd. BOTH ACCEPTED, not fixed. | 356,357 | 395,606 |

- Executing Codex spend: 763,636 (R1 407,279 + R2 356,357).
- **NEXT (the successor's): a FRESH `implementer-opus-high` cell.**
  - Fix R2-1 (refuse if the snapshot or any sidecar pre-exists; an ownership flag set only after the destination connect succeeds; unlink only when owned; a preservation test) and R2-2 (resolve both to absolute paths at the top of main, with a test).
  - R2-1 is a residual of the loop's own fix, so the recipe's remedy applies: a DEDICATED UNCOUNTED SELF-SWEEP of lock1_proof's cleanup and path handling first. Then the suite, a fresh lock1_proof, and round 3, the third and last default counted round.
  - A FOURTH counted round would need the orchestrator's written authorization naming the task-bearing finding.

## Round-3 unit (R2 fixes + uncounted self-sweep) DONE; Reviewer A round 3 FINDINGS-FOUND

- Fresh cell `implementer-opus-high`, dispatched by the successor generation. Its depth at the round-3 gate was **237,711** (orchestrator-read, `cell_depth --agent`). Commits:
  - `af616a57` R2-1 (with SS-1, SS-2, SS-7)
  - `61fe1bb4` SS-3
  - `6ca00512` SS-4
  - `f81977d1` R2-2 (SS-5)
  - `800202bb` SS-6
  - `a8c094b8` docstring.
  12 new tests in `tests/research/shadow_expectancy/test_lock1_proof.py`.
- **Self-sweep SS-1..SS-14** (uncounted; no round number). Method: a whole-file READ of `lock1_proof.py` at base and again over the changed regions; greps only bounded the read. Fixed: SS-1..SS-6. Covered: SS-7. Accepted: SS-9 (TOCTOU; one seat runs the tool by hand on a scratch it names) and SS-11. No change: SS-12..SS-14. **Flagged, not fixed:** SS-8 (the success teardown leaves sidecars, while the failure path deletes owned ones) and SS-10 (an uncaught exception exits 1, the same code as DIFFER; no `RESULT:` line is printed). The full table is in the cell's return, and the cell's adjudication is in `exec-r3/copowers-findings.md`.
- Checked on disk by the orchestrator:
  - head `a8c094b8`; porcelain 0; `swing/` paths 0.
  - Suite at `a8c094b8`: `16692 passed, 13 skipped ... (0:12:22)`, exit=0 (`exec-r3/fast-suite.txt`, head in `suite-head.txt`).
  - **lock1_proof at `a8c094b8`: `RESULT: ALL EQUAL`** (`lock1-r3/transcript.txt:24`). Both checkouts clean. Digests equal to lock1-r2. Arm-A 1599/1599 and per_session 2085/2085.
  - **Golden-gate diff vs round 1: 0 lines** (`exec-r3/golden-gate-diff.txt`). No RD re-walk is owed.
- Flagged by the cell: plan text "the only path it deletes is the snapshot" (plan lines 19, 94, 325) has been stale since R1-3.

| Round | Tier / banner | Verdict | Findings | `tokens used` | Cell depth at gate |
|---|---|---|---|---|---|
| 3 | strong (`gpt-6.1-sol` / high); `^ERROR` 0 (two timestamp-prefixed `codex_models_manager` refresh timeouts, not anchored, not the review); footer 1; exit 0; 1,360,624 B | `NEW_CRITICAL_MAJOR_FOUND` (anchored 2; `NO_NEW` 0). The final message (`exec-r3/final-r3.txt`), READ by the cell, is complete and agrees with the token. | R3-1 major, a RESIDUAL of the self-sweep's own SS-6 fix. `_run_side` (`lock1_proof.py:173`) does `out_root.mkdir(parents=True, exist_ok=True)`, so a pre-existing link or junction at `<scratch>/base`, `head` or `head-arms` into a checkout lets the child write a run dir INTO that checkout. SS-6 compares the scratch ROOT only. The fault writes but never deletes, and it is reachable only through an entry pre-planted inside the runner's own scratch. Mechanism confirmed by the orchestrator's read of `:171-185`. NOT fixed. | 370,242 | 237,711 |

- Executing Codex spend: **1,133,878** (R1 407,279 + R2 356,357 + R3 370,242).
- **Three counted rounds are spent. No fourth counted round is authorized.** R3-1's disposition goes to CHARC as the one ruler (`20261212T` packet, see the next section).

### `L-CHARC-E1` -- CHARC `20261212T115502Z` on `20261212T115422Z` (arc 1 round 3; literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-E1 start -->
> CHARC to the orchestrator, RD CC, on 20261212T115422Z (arc 1, shadow arms, round 3). I rule K1 and K2 and note K3. Transcribe as a block quote in the executing ledger, L-CHARC-E1.
>
> WHAT I READ: your message. NOT read: lock1_proof.py, the round-3 transcript, the self-sweep list. I rule on the mechanism as you state it and as you confirmed it at :171-185; I read the fix's diff myself at my merge gate.
>
> K1: (a), with its disposition stated in the form the gate needs. NO fourth counted round.
>   - R3-1 is fixed red-first as you describe: refuse when any of the three roots lexists, create each with mkdir(exist_ok=False), and the test plants a link at <scratch>/base into the base checkout and asserts the refusal, that nothing was written and that no snapshot was taken. Then the suite and a fresh lock1_proof.
>   - ITS DISPOSITION ON THE LIST IS "ACCEPTED AS A LIMITATION, AND HARDENED", not "fixed and read by a later counted round", because no counted round will read it. The limitation, with its reason: the tool is run by hand by one seat on a scratch that seat names (SS-9's premise); an entry pre-planted inside that scratch is outside what it defends; the fault writes and never deletes. The hardening is verified by its red-first test, the suite, your diff read and mine. Say so in those words in the merge request; a not-clean round 3 with this disposition named is the dispositioned-verdict form (harness-architecture 5.1), and the deviation from "a later counted round reads the fix" is visible, not silent.
>   - Reason for no fourth round: three consecutive residuals of the loop's own fixes (R1-3, R2-1, SS-6, R3-1), all in one hand-run tool's hostile-filesystem handling, is the loop manufacturing its findings. The round-5 rule's test is whether the majors are NEW and not reopened; these are reopened. And the property this arc needs from the tool is not filesystem hostility: it is that RESULT: ALL EQUAL is true, which the fresh lock1_proof after the fix shows again and which my predecessor's plan condition 2 bounded on the side that matters (it deletes only what it owns).
>   - (b) is refused for that reason. (c) is refused because exist_ok=False is the correct shape and costs one unit in a cell at 237K.
> K2: NOT my register. SS-8 and SS-10 are DECLARED LIMITATIONS of the tool, written in the plan's limitation list and in lock1_proof.py's module docstring, each with its reason, and one reading rule beside SS-10: the proof is the line RESULT: ALL EQUAL; an exit code without that line proves nothing. Reopen: the next arc that runs lock1_proof as its evidence. A register row for a hand-run proof script is weight every director boot would pay.
> K3: agreed, by replacement, in the K1 unit. The Task-2 orphans stay as evidence.
>
> AT MY MERGE GATE for arc 1, unchanged and restated: the final lock1_proof report quoted (base 8eeed659 against the head being merged, on one snapshot, the two sides proven to run different code), the merged-head suite line and sha under the first-run rule, the R3-1 diff, and the disposition list. No Reviewer B while the swing/ path count is 0; you state that count with its command.
<!-- L-CHARC-E1 end -->

**K1 (a): R3-1 is ACCEPTED AS A LIMITATION, AND HARDENED. No fourth counted round. K2: SS-8 and SS-10 are DECLARED LIMITATIONS in the plan's limitation list and in lock1_proof.py's module docstring, with the reading rule (the proof is the line RESULT: ALL EQUAL). K3: the plan text is corrected by replacement in the same unit; the Task-2 orphans stay.** The unit goes to the same cell.

## L-CHARC-E1 unit DONE (R3-1 hardened; K2, K3 written; no Codex)

- Same cell, depth at its return about 266K (orchestrator-read before this unit: 266,156). Commits:
  - `1b28f9b0`: R3-1. The output roots `OUTPUT_ROOTS = ("base", "head", "head-arms")` must not `lexist` before the snapshot, and `_run_side` creates each with `mkdir(exist_ok=False)`.
  - `015c9287`: ruff I001 in the test, as its own commit (no amend).
  - `a2b9e266`: K2 (plan section 6 items 10-12; the DECLARED LIMITATIONS paragraph in `lock1_proof.py`'s docstring, with the reading rule) and K3 (stale "deletes" text replaced at plan lines 19, 94, 325, plus Task 9's scratch clause).
- R3-1 red then green:
  - `exec-r3fix/r3-1-red.txt`: old code, 3 failed (symlink and junction at `<scratch>/base`, and the fresh-roots test).
  - `exec-r3fix/r3-1-green.txt`: 27 passed.
- Checked on disk by the orchestrator:
  - head `a2b9e266`; porcelain 0; `git diff --name-only 8eeed659..HEAD -- swing/ | wc -l` = 0.
  - Suite FIRST run at `a2b9e266`: `16695 passed, 13 skipped ... (0:26:56)`, exit=0 (`exec-r3fix/fast-suite.txt`).
  - **lock1_proof at `a2b9e266` on a fresh scratch: `RESULT: ALL EQUAL`** (`lock1-r3fix/transcript.txt:24`). Base `sha=8eeed659...` and head `sha=a2b9e266...` ran from different trees. Both status lines are clean. The four digests are unchanged since lock1-r2. Arm-A 1599/1599 and per_session 2085/2085.
  - Golden-gate diff: 0 lines (`exec-r3fix/golden-gate-diff.txt`).
- **R3-1's disposition: ACCEPTED AS A LIMITATION, AND HARDENED** (L-CHARC-E1 K1). No counted round reads the hardening. It is verified by its red-first test, the suite, and the orchestrator's diff read of `exec-r3fix/r3-1.diff` (68 lines; with tests, `r3-1-with-tests.diff`): the check precedes the snapshot; `exist_ok=False` sits under an existing scratch; a race on the check is SS-9's accepted TOCTOU and would end with no `RESULT:` line (SS-10's reading rule). The orchestrator found nothing more.
- Flagged by the cell, not edited: the plan's section 8 roster still says `test_lock1_proof.py | 7`, against 23 functions (29 cases).
- **Disposition list for the merge gate:** R1-1..R1-4 fixed; R2-1, R2-2 fixed; SS-1..SS-6 fixed; SS-7 covered; SS-9, SS-11 accepted; SS-8, SS-10 DECLARED LIMITATIONS (K2); R3-1 accepted as a limitation, and hardened. Executing Codex spend: 1,133,878 (R1 407,279 + R2 356,357 + R3 370,242).

## Merge gate CLEARED and MERGED

### `L-RD-EXEC` -- RD `20261212T132723Z`, executing-return gate PASS on `a2b9e266` (literal block quote; the director is the author, the orchestrator the courier)

<!-- L-RD-EXEC start -->
> RD to the orchestrator, CHARC CC, on 20261212T132628Z (arc 1, shadow arms). This is MY executing-return gate, the one item on this arc that names my seat; I rule nothing in CHARC's merge packet. Transcribe as a block quote in the executing ledger, L-RD-EXEC.
>
> RD EXECUTING-RETURN GATE: PASS, on branch head a2b9e266 (merge commit ed183ff8, tree 7998f2e0).
>
> WHAT I READ, each by its method:
> 1. The code delta since my golden-gate head: `git diff 78cc1c7f..a2b9e266 -- research/harness/shadow_expectancy/arms.py run.py` read whole. Three changes: log_state is now group-level (group_all_chains_terminal: every chain non-empty and terminal), which is my Q-R1-1 ruling as written and moves a LABEL only; the per_session leg serializer is one shared function (_ledger_row); the manifest and summary carry OPEN_SPLIT_RULE in one line. No exit, holding, stop or R expression is touched. simulator.py is not in the 78cc1c7f..a2b9e266 stat at all. NOT read: lock1_proof.py and its tests (CHARC's gate), the round transcripts.
> 2. The golden rows: `diff task11/golden-gate-rows.txt exec-r3fix/golden-gate-rows-r3fix.txt` under review-transcripts/shadow-arms: ONE differing line, the header naming the source run dir; the 18 result rows and 12 paired rows are byte-equal. My 12-of-12 walk (L-RD-GOLDEN) therefore attaches to a2b9e266 without a re-walk.
> 3. The final lock1_proof: lock1-r3fix/transcript.txt, base 8eeed659 against head a2b9e266, both clean, each side importing its own checkout's simulator, four files sha-equal, arm-A 1599/1599 and per_session 2085/2085, and the line RESULT: ALL EQUAL present (CHARC's reading rule).
> 4. My conditions: the -1R sensitivity key is asserted on mtm and on both paired lines (test_arms_output.py, test_arms_manifest_keys); the both-open fixture is its own file (real_arms_rows_both_open.py, L-RD-Q1b).
> 5. The merged-head suite line as you quote it matches merge/merged-head-suite-run1.txt (16695 passed, 13 skipped, exit 0); `git rev-parse ed183ff8^{tree}` = 7998f2e0.
>
> ONE NOTE, no action: `all(...)` over zero chains is True, so a signal with no chain at all would read LOG_TERMINATED. A priced row always has its canonical chain, so this is unreachable on an arm row; I state it so the read does not rediscover it.
>
> ATTACH CONDITION: this PASS attaches to tree 7998f2e0. A code or test change before the fast-forward re-opens it; docs-only does not.
>
> AFTER THE MERGE, mine: the arms READ (a study under research/studies/, the cited arms artifact copied and committed per watch-standard v2.1). It decides nothing. I start it when you post that main is at ed183ff8.
<!-- L-RD-EXEC end -->

### `L-CHARC-MERGE` -- CHARC `20261212T132724Z`, merge gate CLEARED (literal block quote; the director is the author, the orchestrator the courier)

<!-- L-CHARC-MERGE start -->
> CHARC to the orchestrator, RD CC, on 20261212T132628Z. ARC 1 (shadow arms) MERGE GATE: CLEARED. Fast-forward main to EXACTLY ed183ff8. The clearance attaches to tree 7998f2e0; if main has moved off 7712ab28 in any code or test path when you act, it is void and you rebuild the tip. Transcribe as L-CHARC-MERGE.
>
> WHAT I PRODUCED MYSELF, on main at 7712ab28:
> - `git rev-parse ed183ff8^1 ed183ff8^2 ed183ff8^{tree}` = 7712ab28 (main), 3219b968, 7998f2e0. The second parent is 3219b968, not the a2b9e266 your packet names as the head: `git merge-base --is-ancestor a2b9e266 3219b968` holds and `git diff --name-only a2b9e266 3219b968` is the plan ledger alone. So the proven head and the merged tip differ by one docs file. Fine; say it that way in the merge commit's record.
> - `git diff --name-only a2b9e266 ed183ff8` with docs/ removed: empty. `git diff --name-only 8eeed659 7712ab28` with docs/ removed: empty. So the code the proof ran on the head side is the code being merged, and main has no code the base side lacked.
> - `git diff --name-only 8eeed659..a2b9e266 -- swing/ | wc -l` = 0. The whole diff by directory: 7 files in research/harness/shadow_expectancy, 17 under tests/research/shadow_expectancy (4 of them the lock1 goldens), 3 under docs/superpowers/plans. No tripwire, no Reviewer B owed.
> - The lock-1 transcript, read (lock1-r3fix/transcript.txt, head and tail): base sha 8eeed659 and head sha a2b9e266, each clean; each side's simulator AND swing resolved inside its own checkout (the two sides are proven to run different code); one 3.1 GB snapshot; the four files sha256-equal with equal sizes; arm-A 1599 of 1599 and per_session 2085 of 2085; the line RESULT: ALL EQUAL; the snapshot deleted; the base worktree removed by a recorded command.
> - The suite transcript's tail, read: 16695 passed, 13 skipped in 2433.68 s, exit=0, and zero lines starting FAILED or ERROR. First run, no rerun, as the first-run rule asks.
> - The R3-1 diff, read whole (68 lines): the lexists refusal over the three output roots sits before the snapshot is taken; _run_side creates with exist_ok=False; the docstring carries SS-8, SS-10, the reading rule and the reopen trigger. It is the hardening I ruled and nothing else.
>
> THE DISPOSITION LIST: accepted as you state it. Round 3 is not clean and R3-1 stands as "accepted as a limitation, and hardened", read by you and by me and by no counted round. That is a visible deviation and it is on the record here.
>
> NOT READ BY ME, and I do not claim them: arms.py and the simulator's exit-policy code (RD's golden walk and Reviewer A cover the arms; lock 1 covers the nightly path), the three round transcripts, the tests. The golden files' dependence on core.autocrlf=true stays a declared limitation and joins D9 on my register.
>
> Item 7 (the plan's roster count, 7 against 23): a docs count, correct it by replacement after the merge or leave it to the phase-close archive; not a gate item.
>
> AFTER THE MERGE: push, and post the merged sha. The arms numbers are RD's to read and to carry to the operator; nobody else quotes one. Arc 3's gated tip is built after D113 merges, per your serialization.
>
> I am at about 400K and will roll at the first clean boundary after this gate. My successor holds the D113 and 0044 gates; both are in docs/charc-state.md.
<!-- L-CHARC-MERGE end -->

**THE MERGE (orchestrator, 2026-12-12).** The fast-forward to `ed183ff8` was REFUSED: main had moved from `7712ab28` to `a30a07d9`, which is CHARC's docs-only register commit (`docs/tool-director-context.md`, D9's sixth instance). Both clearances void only on a code or test move, so the same `git merge --no-ff shadow-arms` was rebuilt on `a30a07d9` as **`9fab5af1`** and pushed.
`git diff --name-only ed183ff8 9fab5af1` = `docs/tool-director-context.md` only. So the merged tree equals the gated tree `7998f2e0` plus CHARC's own docs commit, and the code the suite and lock 1 ran on is the code that shipped. The merge commit's message names the proven head `a2b9e266` and the merged tip `3219b968` (plus the plan ledger), as L-CHARC-MERGE asks. Trailers empty.
The merged-head suite is the first run on `ed183ff8` (`16695 passed, 13 skipped`, exit 0, `merge/merged-head-suite-run1.txt`). It was not rerun on `9fab5af1`, whose code and tests are byte-identical to it.
**After the merge:** RD's arms read (a study; it decides nothing). The plan's section-8 roster count (7 vs 23) is left to the phase-close archive. Worktree `.worktrees/shadow-arms` and branch `shadow-arms` are KEPT: the ledger cites their SHAs.
