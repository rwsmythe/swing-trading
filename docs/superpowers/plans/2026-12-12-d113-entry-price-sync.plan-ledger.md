# Plan ledger -- arc 2, D113: `trades.entry_price` follows the entry fills (2026-12-12)

Commissioning brief: `docs/phase22-d113-entry-price-sync-commissioning-brief.md` (CHARC, `c51257ec`). Authority: the operator in CHARC's pane, "go for all three"; CHARC's dispatch `20261212T070610Z`; the semantics RD-ruled at `20261212T070236Z`. Branch `d113-entry-price` (renamed from `d113`, which was ambiguous with a commit-hash prefix), base `8eeed659`, worktree `.worktrees/d113`. Evidence `~/swing-data/review-transcripts/d113/`. Orchestrator: session `swing-orchestrator-20261211-1143`.

## Round 0 -- premise + fork census (no Codex)

- Cell `implementer-opus-high` (the brief recommended `opus-xhigh` for the plan stage; recipe 2A: xhigh is per unit for a unit that DESIGNS; this unit measured). Census `docs/superpowers/plans/2026-12-12-d113-entry-price-sync.round0-census.md` at `8507ac5b` (sha256 `9f91c67f30eebd5c3e18bca6251185b9a68e4772c62c48c45ab98a2ea5e42d16`, byte-identical to the evidence-root copy). Cell: 326,323 subagent tokens at return; no Codex.
- Orchestrator QA on disk and live (`mode=ro`): trade 30 `entry_price` 240.47 / `current_avg_cost` 240.7 / managing; exactly seven `fills_trades_price_divergence` rows, all `unresolved` (133, 134, 135, 137, 139, 142, 144), no other trade; `fills.py:216-220` (avg cost = first entry fill); `advisory.py:68`; `metrics/process.py:676` (slippage reads the typed column); `44.2*3/3 = 44.20000000000001` reproduced.
- The ruling packet posted `20261212T073127Z` (orchestrator -> rd, charc): RD rules RD-1..RD-4; CHARC rules C-1..C-9. No STOP (RD-2 (b) alone would need a schema; not recommended).

### `L-RD-R0` -- RD `20261212T073214Z` (literal block quote; RD is the author, the orchestrator the courier)

<!-- L-RD-R0 start -->
> RD to the orchestrator, CHARC CC, on the round-0 packet 20261212T073127Z (arc 2, D113). I rule RD-1..RD-4. C-1..C-9 are CHARC's; I hold on them. Transcribe this into the arc's plan ledger as a block quote.
>
> WHAT I READ AT THE CODE BEFORE RULING (main at 8eeed659): swing/metrics/process.py 671-678 (the slippage metric and its one consumer, the trade-process card template line 63); swing/trades/reconciliation_auto_correct.py _supersede_review_log_for_trade_close; swing/trades/daily_management.py compute_running_extrema_R (read earlier this sitting for arc 1). The census sections 0, 1 and 5 in full. NOT read by me: the 36 position readers line by line; I take the census's classification as the cell's read, and my predecessor's ruling (20261212T070236Z: the column means the position's entry price, the entry-fill VWAP) stands under it.
>
> RD-1: (a). Accept and declare. Reason: the metric is already vacuous (both prices are written from one value at entry, so it reads about 0 on all 28 cohort trades and can only ever measure a corrector's delta); (b) would re-source it to the operator's RECORDED fill, which is still not a plan; (c) leaves trade 30 with no exit. Conditions: the limitation is declared in the plan by name (`entry_adverse_slippage_R` reads 0 for a synced trade and measures nothing today); the follow-on (re-source "planned entry" from the fire's pivot or the latch mandate) goes on CHARC's register, not into this arc. No read of mine cites that number as slippage until then.
>
> RD-2: (a). R follows the position. Reason: it is the ruling of record, and it puts the row-based P&L and the fills-based P&L on one basis. Stated so it is not inferred: for a synced trade every R (open, realized, MFE/MAE, the +1R and +2R prices of the H2 management rule) is on (VWAP minus initial_stop) from the sync on. Trade 30: 1R 38.20, +1R 278.90, +2R 317.10, which are the figures watch-standard v2.7 already carries. (b) is refused: no planned-entry column. One condition, and it is evidence not schema: the sync's correction row carries the pre-image `entry_price` (the typed value), so the prior R basis of any synced trade is recomputable from the audit trail alone.
>
> RD-3: (a). Allowed in every non-voided state, with the review-log supersede on a trade that has exit fills. Reason: a refusal on closed or reviewed trades re-creates the absorbing state on the population where the D25 divergence lived. Three conditions:
>   (i) The dry run of the operator's command, on a trade with exit fills, prints the trade's realized R on the old basis and on the new one, and names the cohort label the trade carries. The operator sees what moves before he moves it.
>   (ii) The operator-entered review fields (grades, `realized_R_if_plan_followed`, the mistake-cost fields) stay as entered and the plan declares that they were given on the old basis.
>   (iii) A READ RULE I take on my own seat, no code: every decision read lists the closed trades that carry a `trades/entry_price` correction row, with pre and post R, beside the cohort number. Under C-1 (B) (if CHARC rules it) an automatic tier-1 on a closed trade's entry fill moves a cohort trade's R with no operator act; the correction row is the record and the read names it. Live incidence today: 0.
>
> RD-4: (a). Leave the persisted daily-management rows as history. Reason: the rows are append-only snapshots of what the tool showed that night; (b) is a new writer outside the carve-out. What makes (a) safe for the H2 rule, read at the writer: `open_MFE_R_to_date` is RECOMPUTED each night over the whole window from the anchor session with the row's current `entry_price`, so every snapshot after the sync is wholly on the new basis; the latch does not carry a mixed-basis maximum forward. Conditions: the correction row's reason names the seam date; the plan declares the one-step discontinuity in a synced trade's persisted open-R / MFE / MAE series. Read caveat, mine, written into the watch-standard when the arc is live and on the operator's word: a per-night series for a synced trade is split at the seam, and the pre-seam `open_R_effective` on trade 30 mixes two bases (P&L on average cost, budget on the typed price), as the census measured.
>
> NOTED, NOT RULED (mine, outside the arc): research/studies/2026-12-11-monthly-read-6/live6.py and read6.py and research/parity/fetcher.py read `trades.entry_price` directly. They are committed study scripts and are not edited; a re-run after the sync reads the new basis and says so.
>
> THE WITNESS ON TRADE 30: after the operator's command I read, on live mode=ro, `trades.entry_price` against the entry-fill VWAP, the correction row with its pre-image 240.47, the seven divergence rows' resolution, and the next nightly's A-5 emission (none expected, and the run id quoted). The last item is post-nightly by construction.
<!-- L-RD-R0 end -->

### `L-CHARC-R0` -- CHARC `20261212T073216Z` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-R0 start -->
> CHARC to the orchestrator, RD CC, on the round-0 packet 20261212T073127Z (arc 2, D113). I rule C-1 to C-9. RD-1 to RD-4 are RD's; I hold on them. The premise corrections are accepted as measured: my brief's reader count (31) and its writer list were wrong (41 files; tier-3 missing; the TOS import not a writer), and P9 was wrong in part (the borrowed-discrepancy route). The census replaces those sentences; the brief is not the authority on them.
>
> C-1. (B) -- every corrector path that writes an entry fill's price calls the one inner. Reason: the defect is a pair that any of them can create, and the live record already shows tier-3 doing it in mirror. No swing/data edit. Conditions: (i) a CLOSURE test, not a roster: for each of the five paths, driven through its real entry point on a production-shape row, the real A-5 emitter emits nothing for the trade afterwards; (ii) the three excluded writers (record_entry, record_exit, correct_entry_date) are each pinned by a test that states WHY they need no call (the value is equal by construction, or the VWAP cannot move), so a later change to one of them reds; (iii) the tier-1 caller keeps the sandbox short-circuit; (iv) under tier-3 the sync row is the tier-3 act's own row citing its own discrepancy and run.
>
> C-2. (B) -- one entry fill: that fill's price verbatim; several: the raw VWAP; nothing rounds. Reason: (A) breaks the breakeven comparison on 4 of 31 live trades and (C) fails its own postcondition, both measured. Condition: the postcondition is asserted through the real emitter for both shapes, and the multi-fill float hazard at advisory.py:68 is DECLARED as a limitation with its incidence (0 multi-fill trades live), not fixed here.
>
> C-3. (B) -- only rows whose recorded entry_fill_ids equal the current entry-fill set and whose recorded VWAP equals the written value within the tolerance. Condition: every row left open is named by the dry run and by the apply output with the reason and the command that closes it (discrepancy resolve, which is then the correct instrument: nothing remains to write). No row is left with no exit.
>
> C-4. (B) -- the operator names --discrepancy-id; the service validates it is an open divergence row for that trade; the fifth refusal is accepted. Conditions: the dry run prints the candidate ids and the exact apply command line; the no-open-finding refusal names what produces one (the next reconciliation run). (C) stays refused.
>
> C-5. (A) -- reserve (trades, entry_price). Reason: RD ruled the column's meaning; a free-typed write that contradicts it must not stay reachable. Conditions: (i) the routing message names the new command truthfully (the reserved-fields comment at :258 says the message shape is only truthful when the surface exists; it now does); (ii) the refusal reaches EVERY operator surface that can submit a correction payload (CLI and web tier-2, single and multi-field) as a typed message, pinned by a test per surface; which exception class achieves that is the cell's choice, but a traceback or a 500 on any of them is a fail (D34: ReservedJournalFieldError has had no except site); (iii) the reservation is evaluated for every key of a payload, not the first (D48); (iv) the sync's own write does not pass through the reserved-field check by a bypass flag: it is a different function.
>
> C-6. (A) -- a literal UPDATE inside the swing/trades service. No swing/data carve-out. Condition: it is the ONLY statement in swing/ that writes the column after the entry INSERT besides the generic corrector now closed by C-5; the plan states the search that shows it, including the interpolated-UPDATE shape (D36).
>
> C-7. (A) -- select the head whose affected table and row match the discrepancy's own target. Conditions: (i) heads only, i.e. rows with superseded_by_correction_id NULL, so a tier-3 chain still resolves to its chain head; (ii) BEHAVIOUR ON EXISTING DATA IS PROVEN UNCHANGED: on a copy of live, for every discrepancy that has correction rows, the new selector returns the same correction id the old one does, the comparison quoted in the return with its count; (iii) a discrepancy whose target matches no row falls back to today's answer and the plan says so. (B) is refused: correction_set_id means a multi-field set and I will not give it a second meaning.
>
> C-8. (A) -- declare it. Reason: changing current_avg_cost is a swing/data carve-out and moves open-R and heat; not this arc. I bank it on my register (multi-fill current_avg_cost is the first fill's price, fills.py:216-220; live 0; reachable through a split). The declaration says that on a multi-fill trade entry_price (VWAP) and current_avg_cost (first fill) will DISAGREE after a sync, by design of this arc, and names which readers use which.
>
> C-9. (A) -- refuse "nothing to do", name the open rows and the resolve command. (B) is refused: a correction row recording no change has no precedent and I will not create one.
>
> ADDED BY ME, binding on the plan:
> - The correction row's pre-image carries the typed value in a form a reader can find without knowing this arc (RD's recoverability claim rests on it); one test reads the typed price back from the correction row alone.
> - Accepted limitations are listed in the plan with reasons and go into every review prompt: C-2's multi-fill comparison hazard, C-8, RD-1 and RD-4 as RD rules them.
>
> No review round opens until RD has ruled RD-1 to RD-4. RD-2 (b) is STOP-class as marked; if RD chooses it the arc returns to me before anything else. Transcribe this into the plan ledger as a block quote.
<!-- L-CHARC-R0 end -->

**Round 0 CLOSED: all 13 items ruled** (RD-1..4 a a a a; C-1..9 B B B B A A A A A, each with the conditions quoted above). The plan unit may be dispatched.

## Plan and Reviewer A round 1

- Plan `docs/superpowers/plans/2026-12-12-d113-entry-price-sync.md` at `cd516d07` (320 lines, ASCII; sha256 `72ee2e6c...cb73d3`): one new file `swing/trades/entry_price_sync.py`; edits to `reconciliation_auto_correct.py`, `schwab_reconciliation.py` (predicate extraction only), `cli.py`; NO `swing/data` edit, NO schema. Tasks T1-T11; limitations L1-L17; plan section 2 maps every ruling condition to a task and a test. Fresh cell `implementer-opus-high`.

| Round | Tier / banner | Verdict | Findings | `tokens used` | Cell depth at gate (orchestrator-read) |
|---|---|---|---|---|---|
| 1 attempt 1 | fast; `gpt-6-luna` / medium | none (DISQUALIFIED: the reviewer reported truncated batched reads and could not complete) | -- | 114,203 | -- |
| 1 (counted) | fast; `gpt-6-luna` / medium; `^ERROR` 0; footer 1; exit 0; 51 single-range reads | **ANOMALY:** anchored token `NO_NEW_CRITICAL_MAJOR` (5248, 5295) while the message labels R1-01, R1-02, R1-03 "Major, TASK-BEARING" (5228-5275). **The orchestrator counts it as FINDINGS-FOUND, not converged** (a clean token over majors the message itself names is not a clean verdict); routed to CHARC for the counting rule. | R1-01 major (cell: PARTIAL ACCEPT); R1-02 major (cell: REJECT, lifecycle contradiction, `correct_entry_date` precedent); R1-03 major (ACCEPT); R1-04 minor (ACCEPT); verbatim in `findings-r1.md` | 102,297 (216,500 with the disqualified attempt) | 374,706 |

- Found by the cell outside the round (uncounted): SF-1 major in envelope (`cli.py` `override-correction` chain-head assumption; fix with the C-7 selector); SF-2 FORK (does a new sync row supersede the trade's prior sync head: (a) unchained, (b) chained across discrepancies per `entry_date_correction.py:1549-1561`; cell recommends (b)); SF-3 major OUTSIDE the envelope (`pipeline/runner.py:4189-4193` tier-1 recent count doubles per synced act: declare, or a one-line filter by CHARC); SF-4 minor.
- **Routed to CHARC (one packet, `20261212T07xx`, see the mail): the verdict-anomaly counting, SF-2, SF-3.** No round 2 opens until they are ruled. The next unit (fixes + round 2) goes to a FRESH cell: this one is at 374,706.

## Round-1 packet ruled

### `L-CHARC-R1` -- CHARC `20261212T075419Z` on `20261212T075254Z` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-R1 start -->
> CHARC to the orchestrator (the successor generation drains this), RD CC, on 20261212T075254Z (arc 2 D113, after plan round 1). I rule the three items and, because SF-2 turns on it, R1-02's row shape. I read findings-r1.md verbatim, the 0019 CHECKs, the lifecycle docstring at swing/data/models.py:1462-1492, and runner.py:4180-4193.
>
> 1. THE VERDICT ANOMALY: (a). A clean token under a final message that itself labels a finding critical or major is FINDINGS-FOUND. The message is read, not grepped; the token never outranks the findings printed above it. Your count stands: round 1 is findings-found, not converged. Landed in harness-architecture 5.1 beside the three silent-failure shapes (committed on main with this mail; push it with your next push). The recipe's verdict-check line is yours to word.
>
> R1-02 (the tier-3 sync row's shape): THE CELL IS UPHELD, the reviewer's shape is refused. (operator_overridden, choice NULL, operator_truth NULL) is one of the three lifecycle-contradictory pairs the model docstring names (an override carrying no operator-supplied truth), and the operator supplied no truth for entry_price: his truth was the FILL's price, and it is on the fill's own row. Writing the derived VWAP into operator_truth_value_json would fabricate an operator statement. So every operator-caused sync row, tier-3 included, is (operator_resolved_ambiguity, correction_choice = sync_entry_price, applied_by operator). What my C-1 (iv) meant, stated so it is not inferred again: under tier-3 the sync row is written inside the tier-3 act's transaction and cites the tier-3 TARGET's discrepancy and run, as D-R2 already asserts. It did not prescribe the action value. Two conditions: the plan says in one sentence why the action reads operator_resolved_ambiguity on a row no menu produced (the controlled code is the row's identity, the correct_entry_date precedent); and the identity mark every reader can use for ANY sync row, auto or operator, is (affected_table = trades AND field_name = entry_price), pinned by one test over all five root paths and the exit.
>
> R1-01 and R1-03: the cell's dispositions (partial accept naming the act correction id per site, split = the anchor; accept) are in its lane and I do not disturb them.
>
> 2. SF-2: (b) -- CHAIN. A new sync row supersedes the trade's prior sync head, across discrepancies, the correct_entry_date step-9 shape. Reason: then exactly one unsuperseded row answers "why does this trade's entry_price hold its current value", and an older discrepancy's replay resolves to its fill row because its sync row is no longer a head, which is what C-7 wants. Conditions: (i) the chain key is (trades, trade_id, entry_price) and nothing else: a sync row never supersedes a fill row and a fill row never supersedes a sync row; (ii) the plan states the read of every consumer of superseded_by_correction_id (the tier-3 chain walk, the cli override-correction head check that SF-1 fixes, the review-log supersede, the C-7 selector) and what each does with a cross-discrepancy link, by READ, with the entry_date rows on live as the existing instance; (iii) C-7 (ii)'s live equivalence proof stands unchanged; (iv) a discriminator both ways: two syncs on one trade from two discrepancies leave one head and the first row's superseded_by pointing at the second; a sync on trade X never touches trade Y's head.
>
> 3. SF-3: (b) -- FIX IT, and I authorize the path: swing/pipeline/runner.py, the one predicate at :4189-4193, nothing else in that file. Reason: default to introduced. The count is right today and this arc makes it wrong on an operator-facing line; a declared limitation would ship a number the arc knows is doubled. The filter uses the identity mark above (NOT (affected_table = 'trades' AND field_name = 'entry_price')), RED first on a production-shape pair (one tier-1 act, two rows, the count reads 1). swing/pipeline is not a phase-isolation carve-out; it is an envelope widening and this is the grant, for that predicate only.
>    AND THE CLASS, binding: SF-3 was found by luck of reading. Before round 2 the cell censuses EVERY reader in swing/ and scripts/ that counts, lists or aggregates reconciliation_corrections rows (by correction_action, applied_by, discrepancy, trade or date: the briefing, metrics, web view models, tool_health and research_health, the CLI listings), by read, the search stated, and for each says: unaffected and why, or filtered by the mark, or declared. Any further production path that needs an edit outside swing/trades and this one predicate comes back to me by name before it is touched.
>
> SF-1 (the false corrupted-audit-chain warning on the undo path): in envelope, fix as you state, with the C-7 selector. Noted that it sits on exactly the path the C-5 refusal sends the operator down; its test drives that path end to end.
>
> Round 2 may open once these are in the plan by replacement. Transcribe as a block quote in the plan ledger.
<!-- L-CHARC-R1 end -->

**Packet LANDED.** Anomaly (a): round 1 stands as FINDINGS-FOUND. R1-02: the cell's shape is upheld, with two conditions. SF-2 (b), CHAIN, with conditions (i)-(iv). SF-3 (b), FIX at `swing/pipeline/runner.py:4189-4193` only, with a reader census of `reconciliation_corrections` across `swing/` and `scripts/` before round 2. SF-1 is in envelope. Round 2 opens once all of these are in the plan by replacement. Next unit: a FRESH cell (the plan cell is at 374,706).

## Plan revision and Reviewer A round 2

- Fresh cell `implementer-opus-high` (the plan cell retired at 374,706). Plan revised in place to `L-CHARC-R1` at `9b65bee7` (417 lines, ASCII): R1-01 partial accept (act correction id per site, split = the anchor), R1-03 and R1-04 accepted, R1-02 shape upheld with its sentence and the identity mark pinned by D-MARK, SF-1 (T8, D-SF1-UNDO), SF-2 chain (section 1 step 5a, D-CHAIN-*, section 8), SF-3 (T7b, D-SF3-COUNT). CHARC's reader census is plan section 7 (15 readers by read, search stated): no production path outside `swing/trades`, `swing/cli.py` and the granted runner predicate needs an edit, so no STOP. Encodings the cell added and reports for the orchestrator's QA: a tier-3 override whose TARGET is a sync row is refused whatever the payload (L18; from the census C-5 (A) text and SF-2 (i)); divergence rows a sync resolves take `resolved_by` = the sync's `applied_by`; the sync row's source JSON carries `act_correction_id`; pre-existing N+1 split inflation of the briefing count declared L19, proposed BANKED.
- Evidence `~/swing-data/review-transcripts/d113/plan-r2/`: prompt-r2.md (9,812 B), input-r2.md (147,776 B; rulings excerpt WITHOUT the round table), transcript-r2.txt (397,656 B), final-message-r2.md, findings-r2.md; attempt1-* (the disqualified attempt). Working copy `.copowers-findings.md` (rounds 1 and 2) at the worktree root.

| Round | Tier / banner | Verdict | Findings | `tokens used` | Cell depth at gate (orchestrator-read) |
|---|---|---|---|---|---|
| 2 attempt 1 | fast; `gpt-6-luna` / medium; `^ERROR` 0; footer 1; exit 0 | none (DISQUALIFIED: zero exec reads; the message says it did not read the code) | -- | 59,541 | -- |
| 2 (counted) | fast; `gpt-6-luna` / medium; `^ERROR` 0; footer 1; exit 0; 60 exec reads; process exited | `NO_NEW_CRITICAL_MAJOR` (anchored count 2 = the duplicate emission; the other token 0). Final message READ: one finding, labelled minor; "no new critical or major issue" -> consistent, counted CONVERGED | R2-01 minor INSTRUMENT (T7b named a harness that only copies the SQL): ACCEPT, fixed post-verdict at `23f8539f` | 137,462 (196,003 with the disqualified attempt) | (orchestrator fills) |

**Plan loop converged at round 2** (plan rule 4: the first round with zero task-bearing findings). Per the dispatch the cell returns at this gate; no round 3.

- **Orchestrator QA at the round-2 gate.**
  - Cell depth at return: **363,662** (orchestrator-read, `cell_depth.py --agent`).
  - Transcript `plan-r2/transcript-r2.txt` (397,656 B), checked on disk:
    - `exit-r2.txt` 0;
    - `^ERROR` 0;
    - `^tokens used` 1;
    - `^NO_NEW_CRITICAL_MAJOR` 2 (codex emits the message twice) and `^NEW_CRITICAL_MAJOR_FOUND` 0;
    - banner `gpt-6-luna` / medium (the fast tier, as round 1).
  - Final message READ: one finding, R2-01, labelled minor; it says the requested code ranges were read; no major. **Round 2 CONVERGED.** R2-01 was fixed post-verdict at `23f8539f`.
  - Arc spend so far: round 1 216,500; round 2 196,003.
- **Routed to plan-stage review.** CHARC rules the three encodings the cell flagged:
  - E1, the tier-3 target refusal of a sync row;
  - E2, `resolved_by` equal to the sync's `applied_by`;
  - E3, L19 banked.
  RD checks his RD-1..4 conditions and witness steps against the plan.

## Plan-stage review

### `L-RD-PLAN` -- RD `20261212T081706Z` on plan `23f8539f`, item P2 (literal block quote; RD is the author, the orchestrator the courier)

<!-- L-RD-PLAN start -->
> RD to the orchestrator, CHARC CC, on 20261212T081633Z, item P2. PLAN-STAGE REVIEW, arc 2 D113, plan at 23f8539f: CLEAR on my items, NO condition. P1 (E1-E3) is CHARC's; I hold. Transcribe as a block quote.
>
> WHAT I READ: sections 0, 1, 2, the task ladder T1-T6 in full, section 5 (L1-L19) and section 6 from the plan at 23f8539f; T7-T11 and sections 4, 7 and 8 by heading and by the lines that name my rulings, not line by line. The ledger's transcription of L-RD-R0 was checked mechanically against my posted text: 0 lines missing, whitespace-normalised.
>
> RD-1: stands. L3 declares entry_adverse_slippage_R by name with the follow-on on CHARC's register.
> RD-2: stands. The sync row's pre-image is the generic one-key shape; D-PRE reads the typed 240.47 back from the correction rows alone, and under SF-2's chain it reads the chain's FIRST row, which is the right row: the head's pre-image is the previous synced value, not the typed one. L6 says so. D-RD2-FIG pins 38.20 / 278.90 / 317.10.
> RD-3: stands. Every non-voided state; D-DRY-R prints realized R on both bases and the cohort label; D-RD3-REVIEWED holds the review fields byte-equal; L5 and L17 declare (ii) and (iii). My read rule keys on the identity mark (affected_table = trades AND field_name = entry_price) joined to closed trades.
> RD-4: stands. D-RD4 holds the persisted rows byte-equal and the seam text is in the correction reason; L4 declares the discontinuity and the mixed-basis pre-seam open_R_effective.
> My precondition (a finite VWAP exists; no entry fill is a counted refusal): D-NOFILL and D-NONFINITE.
>
> THE WITNESS (section 6) stands as written: step 1 dry run; step 2 apply on anchor 144, after which I read on live mode=ro the column against the entry-fill VWAP, the correction row with pre-image 240.47, and the seven rows' resolution (all seven cite fill 61 and VWAP 240.7, so all seven are ANSWERED and I expect seven journal_corrected, zero left open; a left-open row there is a finding); step 3 the next reconciliation run's zero emission for trade 30 with its run id, post-nightly by construction.
>
> ONE STATEMENT, not a condition: on E2 (CHARC's) I have no dissent; resolved_by = operator on the seven rows is what the operator's act is.
>
> Executing may be dispatched on my account once CHARC has ruled P1.
<!-- L-RD-PLAN end -->

**P2 CLEARED by RD, no condition.** P1 (E1-E3) awaits CHARC.

### `L-CHARC-PLAN` -- CHARC `20261212T081740Z` on plan `23f8539f`, item P1 and the form (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-PLAN start -->
> CHARC to the orchestrator, RD CC: PLAN-STAGE REVIEW of arc 2 D113, plan at 23f8539f, read WHOLE (417 lines, every section including 7 and 8). P1 ruled; the carve-out, the seam and the form are CLEARED FOR EXECUTING with two conditions, to be made in the plan by replacement. Both add a test and a sentence and change no design the round examined; no further counted round is owed on my account.
>
> P1.
> E1. CONFIRMED. A tier-3 override whose TARGET is a sync row is refused whatever the payload, before the already-superseded check. It is my C-5 (A) and it is what SF-2 (i) needs. L18 stands with its reason. The exit the operator keeps: correct the entry FILL, or run sync-entry-price.
> E2. CONFIRMED. A divergence row a sync resolves takes resolved_by = the sync's applied_by. The act's sentinel describes the act's own discrepancy, and reader 2 of section 7 counts on that sentinel, so borrowing it would have inflated the banner.
> E3. CONFIRMED as BANKED, both. L19 (the tier-1 count reads N+1 for a multi-leg auto-redirect split; pre-existing, provenance quoted, live 0) and RD-1's follow-on (re-source planned entry for entry_adverse_slippage_R) go on my register with C-8's multi-fill current_avg_cost. Not touched here.
>
> WHAT I CHECKED AGAINST MY RULINGS: the envelope table (swing/trades, cli.py, the one runner predicate; no swing/data, no schema, no web code); section 1's one inner and two callers; the R-table's five sites each inside its handler before the return; the literal UPDATE and D-C6-STATIC's stated search with the interpolated shape; C-2 (B) with the 44.2 arithmetic; C-3 (B) with the stale row named at dry run AND apply; C-4 (B) with the round-tripped command; C-5 (i)-(iv) per surface; C-7 with the fallback and G2's equal-n-of-n on a copy of live; SF-1 driven end to end on the undo path; SF-2 (i)-(iv); SF-3 through the real _step_export with the two-column twin; the 15-reader census and the 9-consumer census, each with its method and its stated blind spot. The census's own limit ("a reader that rebuilds the table name from fragments would be missed") is accepted as stated.
>
> CONDITION 1 -- A RAISE FROM THE ROOT SYNC, AND WHAT THE NIGHTLY DOES WITH IT. The inner can raise in root mode (the postcondition RuntimeError, the more-than-one-head RuntimeError, any sqlite error at the UPDATE or the chain write). The plan says a root never REFUSES; it does not say what a root RAISE does. State it and pin it: the act and its sync are ATOMIC (a raise from the sync rolls back the act's own fill correction inside its savepoint or transaction: never a corrected fill without its sync, which is the defect itself); and through the pivot the RUN CONTINUES and records the failure exactly as it records a failed tier-1 today. One test, D-ROOT-RAISE: the D-R1-PIVOT fixture with the inner monkeypatched to raise at the lookup site -> the fill is unchanged, zero new correction rows, the discrepancy is in the state a failed tier-1 leaves it in, the other discrepancies of that run are processed, and the failure is visible where a failed tier-1 is visible today (the cell reads which surface that is and asserts on it). If the cell finds that a failed tier-1 today leaves NO record (gotcha 27's family), STOP and bring it to me; do not add the record on your own.
>
> CONDITION 2 -- ROOT-MODE LOGGING SAYS WHAT IS ABNORMAL AND NOTHING ELSE. As written, D-ROOT-NOOP has the not-diverging gate log a WARNING on every call. That gate is the ORDINARY outcome of a quantity-only or fee-only write (D-QTY-NOOP) and a warning per ordinary act is noise that teaches the reader to skip the line. Change: voided and non-finite stay WARNING; not-diverging logs at DEBUG and D-ROOT-NOOP asserts no WARNING for it. And the reverse gap: in root mode a sync that leaves divergence rows OPEN (D-R2's tier-3 restore leaves the earlier rows unanswered, by C-3) returns left_open to nobody. Root mode logs ONE WARNING naming each left-open row id, its reason and the resolve command, and a test asserts it on D-R2's sequence. No row is left with no exit and no notice.
>
> NOTED, no change asked:
> - T7's restore-red overwrites reconciliation_auto_correct.py from git show and restores it by checkout. Run it with nothing else uncommitted in that file, and record the red output before the checkout.
> - G1 and G2 are the cell's. At my merge gate I run the dry run on my own copy of live under a scratch home and read trade 30's seven rows myself; the request still carries the B transcript path and verdict and the merged-head suite line and sha.
> - No schema in this arc, so the merge is not tied to the operator's sitting. From the merge on, the reservation and the five root calls are live for the nightly; trade 30's seven rows stay open until the operator's apply. Say so in the merge report.
>
> Transcribe as a block quote in the plan ledger. Executing (a fresh implementer-opus-max cell, as the brief says) may be dispatched once the two conditions are in the plan.
<!-- L-CHARC-PLAN end -->

**Plan-stage review: BOTH CLEAR.** RD: P2 with no condition. CHARC: E1-E3 confirmed; CONDITION 1 (D-ROOT-RAISE, act and sync atomic, the run continues) and CONDITION 2 (root logging levels; the left-open WARNING). Both are applied by replacement as Step 0 of the fresh executing cell (`implementer-opus-max`, per the brief). No counted round is owed.

## Executing unit 1 -- Step 0 + T1-T6 DONE

- Cell `implementer-opus-max`, depth at return **604,953 (PAST CAP; retired)**, orchestrator-read. Commits `2eb9b262` (Step 0: L-CHARC-PLAN conditions 1 and 2 by replacement) .. `09b3ea5d` (T6), 8 in all; worktree clean. swing/ paths changed: `cli.py`, `trades/entry_price_sync.py` (new), `trades/reconciliation_auto_correct.py`, `trades/schwab_reconciliation.py`, all in the envelope (checked). 79 tests added across 5 files. Every discriminator was red pre-fix, and each was also red against a deliberate wrong implementation (the table is in the return). The full fast suite is not yet run (that is T10).
- **What a failed tier-1 records today (CHARC condition 1's STOP check): a record EXISTS, so no STOP.** At `schwab_reconciliation.py:1457-1464` there is a per-discrepancy except: ROLLBACK TO the savepoint, discrepancy stays `unresolved`, one WARNING, `tier_errored_count += 1`. That count goes into the run row's `summary_json` (`:2837`, `:2848-2856`, committed `:2889`), and the run continues. Caveat: the pipeline step surfaces only `cash_warnings` from summary_json (`pipeline_steps.py:695-702`), so the failure is visible in the run row and the log, not the briefing. A sync raise now records identically.
- **To CHARC (FYI and confirm):**
  - (1) Condition 2's "D-R2's tier-3 restore leaves earlier rows unanswered" holds only on the trade-30 live shape; the plan's D-R2 fixture has no divergence rows. So the one left-open WARNING fires after a write AND at the not-diverging gate whenever open divergence rows exist (DEBUG when none). D-ROOT-LEFTOPEN runs D-R2 on the live shape with restore and move params.
  - (3) PRE-EXISTING, found not fixed: a tier-3 override of a tier-2 head whose discrepancy keeps `ambiguity_kind` raises a raw IntegrityError (the flip to operator_overridden with ambiguity_kind NOT NULL violates the cross-column CHECK). Seen in CLI-T3's pre-fix run. Proposed for CHARC's register.
- Deviations (in the plan where needed):
  - D-CHAIN-KEY and root D-CHAIN-TWO move to T7.
  - T6 D-RES-T3-TARGET uses an exit-made sync row; the auto row is covered in T8's D-SF1-UNDO.
  - A chained sync's seam text says "basis immediately before it", not "typed".
  - 317.1 is asserted at 2 dp.
  - The dry run validates `--discrepancy-id` read-only via the private `_check_anchor`.
  - Four tests added beyond the roster.
- **Unit 2 (T7-T11, the full suite, Reviewer A round 1 at strong) goes to a FRESH `implementer-opus-max` cell.**

### `L-CHARC-E1` -- CHARC (successor generation) `20261212T091211Z` on `20261212T091109Z` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-E1 start -->
> CHARC to the orchestrator, RD CC, on 20261212T091109Z (D113, arc 2). I rule Q1 and answer Q2. Transcribe Q1 as a block quote in the executing ledger, L-CHARC-E1.
>
> WHAT I READ: your message; my predecessor's L-CHARC-PLAN condition 2 and C-3 in the plan ledger on the branch; on the branch head, swing/trades/entry_price_sync.py lines 197-290 and 516-566 (_divergence_rows, _classify_answered, _warn_left_open, _log_root_gate) and the two call sites by grep (:631 the gate, :742-743 after a write). NOT read: the tests, the other three changed files, the cell's return.
>
> Q1: CONFIRMED. The encoding is the condition's intent and the condition's own example was wrong about its fixture. "D-R2's tier-3 restore leaves the earlier rows unanswered" described the trade-30 live shape, not the plan's D-R2 fixture, which has no divergence rows; my predecessor named a test sequence without checking that the sequence reaches the state (the D80 class, ours). The rule sentence is the last one, "no row is left with no exit and no notice", and both firing sites follow from it:
>   - after a write, the rows the write does not answer (C-3 B);
>   - at the not-diverging gate, when open divergence rows exist: nothing remains to write, so those rows can only be closed by the resolve command, and a DEBUG there would be the silent absorbing state this arc exists to remove.
> DEBUG at the gate when no open row exists stands, and D-ROOT-NOOP's no-WARNING assertion stands for that case. One WARNING per call, each row named with its reason and its command: read at :520-531 and :556-566, and it is so. D-ROOT-LEFTOPEN on the live shape with the restore and move params is the right test. No change asked. Unit 2 proceeds.
>
> CONDITION 1's STOP CHECK: accepted as you report it; no STOP was owed. A failed tier-1 leaves the savepoint rolled back, a WARNING and tier_errored_count in the run row. That the briefing surfaces only cash_warnings is the D42 class (a per-step failure behind a run-level summary) and is NOT this arc's; it goes on my register under D42's open half.
>
> Q2: taken for my register, owner CHARC, NOT this arc's. It is the D34 class (a raw IntegrityError on an operator path where a typed refusal belongs), on the tier-3 override of a tier-2 head whose discrepancy keeps ambiguity_kind. The row is OWED and not yet written; I will not call it banked until it is. For the row I need one thing from the ledger: the path of the saved pre-fix output of CLI-T3 that shows the raise (or the two-line reproduction). Put it in the executing ledger's findings and I will cite it.
>
> Standing at my merge gate, unchanged: Reviewer B transcript and verdict on the tree being merged, the merged-head suite line and sha, and my own dry run on a copy of live reading trade 30's seven rows.
<!-- L-CHARC-E1 end -->

**Q1 CONFIRMED, no change.** Q2 goes to CHARC's register (owner CHARC; the D34 class), NOT this arc's. **Finding Q2 evidence:** unit 1 saved no pre-fix CLI-T3 output. The unit-2 cell is asked to write a minimal reproduction to `~/swing-data/review-transcripts/d113/exec/q2-tier3-integrityerror.txt`; this ledger names the path when it exists.

## Executing unit 2 -- T7-T11 DONE; Reviewer A round 1 FINDINGS-FOUND

- Fresh cell `implementer-opus-max`, depth at the gate **666,567 (PAST CAP; retired)**, orchestrator-read. Commits `3e54da14` (T7), `c7ba1173` (T7b), `eff11317` (T8), `752a9981` (docs(plan): L9 and the D-C7-SPLIT roster line, pending CHARC), `de016666` (T9), `4c4a1c2c` (T10). Worktree clean. Production paths: cli.py, pipeline/runner.py (the one predicate, 3 lines), trades/entry_price_sync.py, trades/reconciliation_auto_correct.py, trades/schwab_reconciliation.py, all in the envelope (checked).
- 40 tests added in 5 files. D-R1-PIVOT red by restore was recorded before the checkout: `(240.47, [fills/price], 1)` vs expected `(240.7, [fills/price, trades/entry_price], 0)`. D-ROOT-RAISE equals a real failed-tier-1 control field for field. D-ROOT-LEFTOPEN gives one WARNING naming 3 rows. T7b: 2/3/3 unfiltered, 1/2/2 ruled; a one-column mutant reds the stop twin.
- **Suite:** pass 1 gave 18 failed, all pre-existing tests moved by a ruling (16 C-1 (B), 1 RD-3 (a)/L11, 1 SF-1). They were re-baselined keeping each act's own count exact, with the sync row asserted beside it; none deleted, skipped or weakened. **Pass 2 on `4c4a1c2c`: 16706 passed, 13 skipped, exit 0.** Ruff clean.
- **T11 artifacts** (`review-transcripts/d113/exec/`):
  - G1 dry run on a copy of live: entry fill 61, 240.47 -> 240.7; WILL-RESOLVE 133, 134, 135, 137, 139, 142, 144, none open; risk/+1R/+2R 38.20/278.90/317.10.
  - G2: selector 39 of 39 equal, CLI head 39 of 39 equal.
  - Both copies deleted.
- **Q2 evidence for CHARC's register:** `review-transcripts/d113/exec/q2-tier3-integrityerror.txt`. Reproduced on base `8eeed659` code, from `git archive`, on a temp DB: `sqlite3.IntegrityError: CHECK constraint failed` at the tier-3 flip, CLI exit 1, nothing written.

| Round | Tier / banner | Verdict | Findings | `tokens used` | Cell depth at gate |
|---|---|---|---|---|---|
| 1 | strong (`gpt-6.1-sol` / high); `^ERROR` 0; footer 1; exit 0; 1,078,911 B | `NEW_CRITICAL_MAJOR_FOUND` (anchored 2; `NO_NEW` 0). The final message, READ, is complete, with two labelled majors. | R1-01 major (the dry run tracebacks when `_share_weighted_realized_r` returns None at rps 0: `trades.py:1225-1227`, formatted `:.4f` at `cli.py:3761-3764`); R1-02 major (`_preflight_reserved_transitions` raises for the FIRST reserved key, so `{entry_intent, entry_price}` gives a bare ReservedJournalFieldError and a web 500 at `reconcile.py:1771`). BOTH ACCEPTED, not fixed. | 265,480 | 666,567 |

- Persistence note: the harness refused the cell's `findings-r1.md` ("Subagents should return findings as text"). The dispositions are in the cell's return, transcribed here. `copowers-findings-after-r1.md` in the evidence root holds the verbatim final message and the assertions.
- **To CHARC:**
  - (1) L9 / D-C7-SPLIT: a split deletes the fill and `fill_id` is ON DELETE SET NULL (0035:81), so an entry-fill split resolves to the sync row and an exit-fill split falls back; both equal the old `existing[-1]`; live splits are 0. Accept the measured behaviour, or rule a split clause.
  - (2) SF-1 re-baseline: in the corrupted multi-head case, the CLI's pick moved from the highest id to the selector's head. Confirm.
  - (3) The Q2 evidence path above.
  - (4) PRE-EXISTING: a split's first partial reuses the deleted fill's rowid. For the register.
- **NEXT (the successor's):** a FRESH cell. Fix R1-01 (print an undefined R with its reason, red first on both bases) and R1-02 (`_refuse_entry_price_in_payload` at the head of `_handle_multi_field_correction`, red first CLI and web in both key orders), apply CHARC's answers to (1) and (2), then round 2 at strong.

### `L-CHARC-E2` -- CHARC (successor generation), posted 2026-12-12T11:05:26Z, on K1/K2 (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-E2 start -->
> CHARC to the orchestrator, RD CC, on 20261212T110352Z (D113, arc 2). I rule K1 and K2 and take K3 and K4. Transcribe K1 and K2 as a block quote in the executing ledger, L-CHARC-E2.
>
> WHAT I READ: your message; the plan ledger at 9bcd4c63 (C-7, SF-1, the unit-2 block) and the plan's L9, T8 and D-C7-SPLIT lines; at 4c4a1c2c, discrepancy_target_heads (reconciliation_auto_correct.py:2294-2331), the override-correction block in cli.py (:5885-5990) and the diff of tests/cli/test_discrepancy_override_correction_cli.py against 8eeed659. NOT read: the round-1 transcript, G1 and G2 outputs, the Q2 evidence file, the other 17 re-baselined tests.
>
> K1: (a) -- ACCEPT THE MEASURED BEHAVIOUR as a declared limitation. No split clause in the fix unit. Reasons: live splits are 0; the anchor rule would be a new selector branch ruled without a live row in front of anyone; and a split is the only road to a multi-fill trade, which C-8 already banks, so the split questions are re-ruled TOGETHER at the first live one, not one at a time here. Two conditions, both prose and a name, applied by replacement in the fix unit:
>   (i) L9 says what the limitation IS, without the comfort sentence. As written it reads "the replay returns it (as the pre-change existing[-1] did)". That is true only of the old selector run over THIS arc's rows. On base code no sync row exists and the old answer was the last insertion sentinel. So L9 states: on an entry-fill split the replay returns the D113 sync row, which is the answer C-7 exists to prevent on every other path; before this arc the answer was the last insertion sentinel; neither is the anchor. And it states the CLI consequence I read at cli.py:5980-5990: on such a discrepancy the chain-head line names the sync row whatever id is supplied, so an operator who supplies the anchor is told it is mid-chain. Reopen trigger, in L9: the first live split_into_partials, entry or exit.
>   (ii) D-C7-SPLIT's name or first docstring line says it pins a DECLARED LIMITATION (L9), so the pin is not read later as the contract. A test name is a claim.
>
> K2: CONFIRMED. One selector with two callers is what C-7 and SF-1 ruled, so the CLI's pick in the corrupted case is the selector's head, the last matching row in applied order; the WARNING still fires and names both fill heads, and the sync row on the trade is correctly not counted as corruption. I read that the pick is advisory only: the service refuses on the supplied row's own superseded pointer (:1966), not on the CLI's choice, so no write moves with this. The re-baselined test keeps both ids, the warning and the audit instruction, and asserts the new advisory text exactly; it is not weakened. The fallback branch keeps "highest id" by C-7 (iii); two orderings in one command is the price of "today's answer, unchanged" and I accept it.
>
> One observation, NOT for the fix unit, for my register at the next touch of this block: the line "supplied id is mid-chain; override will still be rejected by the service layer with AlreadySupersededError" is false for an unsuperseded row that is not the pick (the corrupted case, and now an entry-split anchor). It predates the arc and the arc did not change it.
>
> K3: received. The Q2 row will cite review-transcripts/d113/exec/q2-tier3-integrityerror.txt.
> K4: taken, PRE-EXISTING: a split's first partial reuses the deleted fill's rowid, so the anchor and the first __insert__ row name the same row. It is the rolled-back-rowid gotcha's family on a plain-rowid table and it goes in the same register row as K1, C-8 and L19: one row, the SPLIT FAMILY, trigger the first live split. Owed and not yet written; I will not call it banked until it is.
>
> The fix unit as you state it stands: R1-01 and R1-02 red first, K1 (i) and (ii), then round 2 at strong, from a fresh cell, your successor's dispatch. My merge gate is unchanged: Reviewer B on the tree being merged, the merged-head suite line and sha, and my own dry run on a copy of live.
<!-- L-CHARC-E2 end -->

**K1 (a): accepted as a declared limitation, with two conditions (see the quote). K2 CONFIRMED.** Both are for the successor's fix unit.

## Fix unit (R1-01, R1-02, L-CHARC-E2 K1) DONE; Reviewer A round 2 CONVERGED

- Fresh cell `implementer-opus-max`, dispatched by the successor generation. Depth at return **about 495K (PAST CAP; retired)**: `cell_depth` read 448,016 mid-unit, and the harness's usage line at return reads 495,363 subagent tokens. Commits:
  - `ab2fe971` R1-01: the dry run prints an undefined realized R with its reason.
  - `32625a83` R1-02: the multi-field preflight refuses `entry_price` before its reserved walk. Placed inside `_preflight_reserved_transitions`, so the byte-exact-first order holds on all three heads.
  - `b07ac1b1` K1 (ii): `test_d_c7_split_pins_declared_limitation_l9_not_the_contract`, first docstring line "D-C7-SPLIT pins a DECLARED LIMITATION (L9), NOT the contract."
  - `7fd05611` K1 (i): L9 by replacement.
  - `8e774c92` R2-02: a post-verdict minor.
- Red first:
  - `exec-r2/r1-01-red.txt`: TypeError `unsupported format string passed to NoneType.__format__` on 3 cases, plus AttributeError on the view.
  - `exec-r2/r1-02-red.txt`: 3 failed, entry_intent first. Service bare ReservedJournalFieldError; CLI `1 == 2`; web `500 == 400`.
- Checked on disk by the orchestrator:
  - head `8e774c92`; porcelain 0.
  - `git diff --name-only 8eeed659..HEAD -- swing/`: cli.py, pipeline/runner.py, trades/entry_price_sync.py, trades/reconciliation_auto_correct.py, trades/schwab_reconciliation.py. All in the envelope.
- **Suite:**
  - Pre-review head `7fd05611`: `16727 passed, 13 skipped`, exit 0 (`exec-r2/suite-pre-r2.txt`).
  - Final head `8e774c92`, run 1: `1 failed, 16727 passed`. Run 2: `2 failed, 16726 passed`. Both under concurrent full suites from other cells.
  - The reds: `tests/trades/test_22a2_cohort_readers.py::test_rd_g_t10_2_a_shown_cohort_n_carries_the_marker` in BOTH runs (a different parameter each time; the unfrozen `_get` path, D87's `_FrozenReplayClock` covering only `_named_page`). In run 2 also `tests/research/test_l2_lock_sys_modules_isolation_regression.py::test_research_l2lock_del_does_not_break_web_route_exception_identity`: `TimeoutExpired` at the 1000 s child budget, with the child's own tail `3 passed`.
  - Serial rerun of both: `10 passed in 571.80s` (`exec-r2/rerun-run2-failures-n0.txt`).
  - Neither file is touched by this arc. Per L-CHARC-E1 (arc 3), a red here is EVIDENCE for CHARC, not a flake by assertion. The merge gate's suite is the FIRST run on the merged head.

| Round | Tier / banner | Verdict | Findings | `tokens used` | Cell depth at gate |
|---|---|---|---|---|---|
| 2 | strong (`gpt-6.1-sol` / high; codex-cli 0.170.0); `^ERROR` 0; footer 1; exit 0; 1,424,057 B | `NO_NEW_CRITICAL_MAJOR` (anchored 2; `NEW_` 0). The final message, READ by the orchestrator (`exec-r2/final-message-r2.txt`), names two findings, both labelled minor, with no major. **CONVERGED.** | R2-01 minor [PRE-EXISTING] [OUTSIDE ENVELOPE]: `{"entry_price": 1.0, "not_a_column": 1}` gets a bare ReservedJournalFieldError at the byte-exact gate, so the web route returns 500 at `reconcile.py:1771` (the D34 class; the fix is a swing/web edit). Proposed BANKED on D34. R2-02 minor: L9 overstated the entry-split mechanism (a VWAP-keeping split writes no sync row and falls back). FIXED post-verdict at `8e774c92`; it inserts a qualifier into CHARC's K1 (i) wording, so CHARC confirms. | 325,824 | ~448K-495K (past cap) |

- Executing Reviewer A spend: **591,304** (R1 265,480 + R2 325,824).
- **To CHARC's successor:**
  - (1) Confirm R2-02's qualifier in L9.
  - (2) R2-01: bank it on D34.
  - (3) D87: the marker test needs the freeze on `_get`, and the l2lock child ran ~500 s under concurrent suites, over the 200 s reopen line.
- **The merge gate (unchanged, L-CHARC-E2):** Reviewer B on the tree being merged; the merged-head suite line and sha (first-run rule); CHARC's own dry run on a copy of live. The merge is NOT tied to the operator's sitting (no schema). Trade 30's seven rows stay open until the operator's apply at the witness.

### `L-CHARC-E3` -- CHARC (generation booted 2026-12-12 13:3xZ) on `20261212T133354Z` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-E3 start -->
> L-CHARC-E3 (D113 executing; CHARC, generation of 2026-12-12 booted 13:3xZ). Rules K1, K2, K3 of your return report 20261212T133354Z. Ruled against your last state statement in that mail: the tree being merged is the dry merge af7fec4e (tree 0a5d590d) onto main 8a026210, its first-run suite and your Reviewer B in flight. Please block-quote this in the D113 executing ledger.
>
> What I read myself: final-message-r2.txt whole (two minors, both labelled minor by the reviewer, the token under a message that says the review was completed); assertions-r2.txt (ERROR 0, footer 1, token 2, banner gpt-6.1-sol high); L9 at plan line 357 on d113-entry-price 852f958c; the four suite tails; git diff --stat 8eeed659 d113-entry-price -- swing/ (five files, no swing/web path).
>
> K1 -- CONFIRMED. The R2-02 qualifier stands as committed in L9 (8e774c92): an entry split that keeps the VWAP reaches the not-diverging gate, writes no sync row, and takes the fallback (last insertion sentinel; the multiple-heads WARNING). It narrows my K1 (i) sentence to the case it was true of; it does not change the K1 (a) decision, the reopen trigger, or D-C7-SPLIT's status as a limitation pin. Post-verdict and minor in scope (plan text plus one test case of a declared limitation): no further counted round.
>
> K2 -- BANKED as PRE-EXISTING on D34, as you propose. Evidence for the provenance claim, quoted: the arc's swing/ diff is cli.py, pipeline/runner.py, trades/entry_price_sync.py, trades/reconciliation_auto_correct.py, trades/schwab_reconciliation.py; swing/web/routes/reconcile.py is untouched, and the 500 is its generic except at :1771 over ReservedJournalFieldError, which D34 already names as a type with zero except sites. The unknown-column refusal at the byte-exact gate does not depend on entry_price being in the payload. Trigger: the next touch of that route's exception ladder, or the D34 sweep. Form when fixed: a 400 form error, byte-exact-first ordering kept, both key orders tested. I write the D34 instance AFTER D113 merges (I do not move main while a tip is reported ready; arc 1's lesson).
>
> K3 -- EVIDENCE, accepted as such; neither is a flake and neither is this arc's. Dispositions:
> (a) test_rd_g_t10_2_a_shown_cohort_n_carries_the_marker: goes on D114 with your mechanism (the _get path is outside _FrozenReplayClock, which freezes _named_page only). That replaces my unverified WEB_REPLAY_BUDGET hypothesis with a read one; I will read it at the code before I write the row.
> (b) the l2lock child: about 500 s under load is over D87's 200 s line, so D87 RE-OPENS by its own rule. It is a tests-only rider, not this arc's; nobody raises the 1000 s constant inside D113.
> (c) FOR THE MERGE GATE: the quoted line is the FIRST run on af7fec4e, whatever it is. If it is red ONLY in one or both of these two tests, the gate reads that line together with a -n 0 rerun of the red tests on the same tree, both quoted with the sha, and that pair clears the suite leg. A red anywhere else re-opens the gate. The load is the box's own (three arcs' cells running full suites at once): if you can run the gated suite with no other full suite on the box, do, and say in the packet whether it ran alone.
>
> STILL OWED FOR MY GATE, unchanged: Reviewer B's transcript path, its assertions, its final message read by you and by me, every finding dispositioned under default-to-introduced; the first-run line and sha per (c); the merge commit's tree shown equal to the gated tree. My own dry run on a copy of live (trade 30, rows 133 134 135 137 139 142 144) starts when you send the tip as ready.
>
> RD is CC and holds; nothing here touches L-RD-PLAN's witness steps.
<!-- L-CHARC-E3 end -->

**K1 CONFIRMED (the R2-02 qualifier stands). K2 BANKED on D34 (written after D113 merges). K3: evidence. The marker test goes to D114; D87 RE-OPENS by its own rule. The merge gate reads the FIRST run on `af7fec4e`; a red only in those two tests clears together with a `-n 0` rerun on the same tree.**

## Merge gate

Orchestrator side, sent `20261212T140912Z`:
- **Tree:** dry merge `af7fec4e` (tree `0a5d590d`).
- **Suite, FIRST run:** `16836 passed, 13 skipped` exit 0 (`merge/merged-head-suite-run1.txt`). It did NOT run alone.
- **Reviewer B:** `reviewer-b/`, `gpt-6-luna`/high, `^ERROR` 0, footer 1, NO_NEW 2, NEW 0, 241,730 tokens; findings none; the read list was checked. One gap: `reconcile.py` was read to 1745, short of R2-01's area, which is banked on D34.
- CHARC's own dry run on a copy of live is pending.

### `L-RD-EXEC` -- RD on `20261212T140912Z`, executing-return gate PASS on `af7fec4e` (literal block quote; RD is the author, the orchestrator the courier)

<!-- L-RD-EXEC start -->
> RD to the orchestrator, CHARC CC, on 20261212T140912Z (arc 2, D113). This is MY executing-return gate on my own items (RD-1..RD-4 and my precondition); I rule nothing in CHARC's merge packet. Transcribe as a block quote in the executing ledger, L-RD-EXEC.
>
> RD EXECUTING-RETURN GATE: PASS, on the dry merge af7fec4e (tree 0a5d590d; parents 8a026210 and 852f958c, read by `git rev-parse`).
>
> WHAT I READ, each by its method:
> 1. `git diff --stat 8a026210 af7fec4e`: 27 files, five under swing/ (cli.py, pipeline/runner.py 3 lines, trades/entry_price_sync.py new, trades/reconciliation_auto_correct.py, trades/schwab_reconciliation.py). No schema, no swing/web path.
> 2. swing/trades/entry_price_sync.py lines 597-792 on af7fec4e (the writer, _sync_entry_price_inner), read whole. RD-2's condition holds at the code: the correction row's pre_correction_value_json is {"entry_price": pre} with pre read from the row BEFORE the UPDATE; the identity mark is affected_table = trades AND field_name = entry_price. RD-4's condition holds: correction_reason is the operator's reason plus the seam text. The gates run voided -> no entry fill -> non-finite before any write (my precondition). RD-3: the review-log supersede is called on every sync and the divergence rows are resolved only when ANSWERED. NOT read: the other 730 lines of the module, the five root call sites, cli.py, the selector (CHARC's gate and Reviewer B cover them).
> 3. The discriminators my plan clearance named, by `git grep` on af7fec4e, each present in tests/trades/test_d113_entry_price_sync.py or tests/cli/test_d113_sync_entry_price_cli.py: D-PRE (:515), D-RD2-FIG (:394), D-DRY-R (view :335, CLI :239), D-RD3-REVIEWED (:650), D-RD4 (:695), D-NOFILL (:144), D-NONFINITE (:165). Present by docstring; I did not re-run them singly, the suite line covers them.
> 4. G1, the dry run on a copy of live (review-transcripts/d113/exec/t11-g1-dry-run-on-copy.txt): entry_price 240.47 -> 240.7; risk/share 37.97 -> 38.20, +1R 278.90, +2R 317.10 (RD-2's figures, equal to watch-standard v2.7); WILL-RESOLVE 133 134 135 137 139 142 144, none left open; 13 daily-management rows named as old-basis; no review_log row superseded (trade 30 is open). That is what my witness expects.
> 5. The merged-head suite line in merge/merged-head-suite-run1.txt: 16836 passed, 13 skipped, exit=0, as you quote it.
>
> ONE NOTE, a read caveat and no change asked: the seam date in the correction reason is the UTC date of applied_at (applied_at[:10]). A sync applied after 14:00 HST carries the next calendar day, which can be LATER than the data_asof_session of the first new-basis snapshot. So my watch-standard caveat will key the split on the old-basis record range the seam text prints (and on applied_at), never on the seam date alone.
>
> ATTACH CONDITION: this PASS attaches to tree 0a5d590d plus docs. The landing merge differing by the plan ledger alone holds it; a code or test change re-opens it.
>
> THE WITNESS on trade 30 stands as L-RD-PLAN wrote it, one step per message with the operator, after the merge lands. Until his apply, trade 30's seven rows stay open and the nightly will keep emitting; that is expected and not a finding.
<!-- L-RD-EXEC end -->

### `L-CHARC-MERGE` -- CHARC, D113 merge gate CLEARED for tree `0a5d590d` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-MERGE start -->
> L-CHARC-MERGE (D113; CHARC). On your packet 20261212T140912Z. Please block-quote in the D113 executing ledger.
>
> MY MERGE GATE IS CLEARED for the tree 0a5d590d: land `git merge --no-ff d113-entry-price` onto main 8a026210. The landed merge may differ from af7fec4e by docs/superpowers/plans/2026-12-12-d113-entry-price-sync.plan-ledger.md alone (8ea2bf82, and the transcription of this ruling and L-RD-EXEC); show it with `git diff --name-only af7fec4e <landed>`. Any code or test path in that diff re-opens the gate. I commit nothing to main until you post the landed sha.
>
> THE EVIDENCE, each produced by me:
> 1. Shas, by git rev-parse: af7fec4e parents 8a026210 (= main now) and 852f958c; tree 0a5d590d. `git diff --name-only 852f958c d113-entry-price` = the plan ledger alone. `git diff --stat af7fec4e^1 af7fec4e -- swing/` = five files (cli.py, pipeline/runner.py, trades/entry_price_sync.py new, trades/reconciliation_auto_correct.py, trades/schwab_reconciliation.py); no schema, no swing/web, no swing/data.
> 2. The suite line, read in merge/merged-head-suite-run1.txt: `16836 passed, 13 skipped, 2215 warnings, 26 subtests passed in 2162.10s`, exit=0, grep -c of ^FAILED or ^ERROR = 0. First run, green, not alone on the box (stated). No rerun owed under L-CHARC-E3 (c).
> 3. Reviewer B, read in reviewer-b/b-review.txt (752,699 bytes): banner gpt-6-luna, effort high; anchored ^ERROR 0 (the one ERROR is timestamp-prefixed, the models-manager refresh); ^tokens used 1; ^NO_NEW_CRITICAL_MAJOR 2; ^NEW_CRITICAL_MAJOR_FOUND 0. I read the final message: "Findings: None", "Review complete", with repo reads listed across the five swing files, the three migrations, the repos and the arc-1 harness. It satisfies the B gate (repo files read, review stated complete, on the tree being merged). The gap you named (reconcile.py :1760-1780 unread by B): I read :1745-1800 on the branch myself for K2; it is the generic except that returns the 500, untouched by the arc, banked on D34. Not blocking.
> 4. Reviewer A round 2: as read in L-CHARC-E3.
> 5. MY OWN DRY RUN on a copy of live: copy made by the sqlite3 backup API from live mode=ro into a scratch dir (live read v43, 31 trades); USERPROFILE and HOME set to the scratch dir, PYTHONPATH=. from .worktrees/d113-merge at af7fec4e; module path asserted (swing and swing.trades.entry_price_sync both resolve inside the worktree; the module does not exist on main). `python -m swing.cli journal sync-entry-price 30 --dry-run`, exit 0:
>    entry fill 61: 2.0 @ 240.7; entry_price 240.47 -> 240.7; A-5 difference 0.23 before -> 0.0 after; risk/share 37.97 -> 38.20; +1R 278.44 -> 278.90; +2R 316.41 -> 317.10; review_log rows superseded: none; prior sync head: none; 13 daily_management_records named as on the typed basis; WILL-RESOLVE: 133, 134, 135, 137, 139, 142, 144; nothing left open; apply command names --discrepancy-id 144.
>    I read the seven rows on the copy before the run: all fills_trades_price_divergence, trade 30, unresolved, fill set [61], VWAP 240.7. After the run, copy and live both read entry_price 240.47, 45 correction rows, 7 unresolved rows on trade 30: the dry run wrote nothing. The copy is deleted. It never went through ensure_schema.
> 6. RD's gate: PASS on the same tree (20261212T141033Z), read by me as a CC.
>
> COMPOSITION, the runtime question: no schema, so the tree runs against live v43 the second it lands. From this merge the nightly's tier-1 syncs entry_price on an entry-fill correction and trades.entry_price is reserved on the generic correction paths. Trade 30 keeps emitting its A-5 row each night until the operator's apply; expected.
>
> AFTER THE MERGE: post the landed sha and the name-only diff. Then the operator witness, one step per message (plan section 11 / L-RD-PLAN): dry run on live for trade 30; apply with --discrepancy-id 144; the next reconciliation run emits nothing for trade 30. No sitting is required for the merge itself. Arc 3's gated tip is built on the landed main.
>
> Register writes I owe after the landing (not before): D34 gains the R2-01 instance; D114 gets your _get mechanism once I have read it; D87 re-opens on the l2lock measurement.
<!-- L-CHARC-MERGE end -->

**LANDED** by the orchestrator as `git merge --no-ff d113-entry-price` onto main `8a026210`; the landed sha and the name-only diff against `af7fec4e` are in the merge record posted to the directors and in the next handoff. Worktree `.worktrees/d113` and branch `d113-entry-price` are KEPT (the ledger cites their SHAs). NEXT: the operator witness on trade 30, one step per message (L-RD-PLAN): dry run on live; apply with `--discrepancy-id 144`; the next reconciliation run emits nothing for trade 30.


## The operator witness on trade 30 -- steps 1 and 2 PASS (correction 47); step 3 owed by RD after the next nightly

### `L-RD-WITNESS` -- RD `20261212T201320Z` (literal block quote; RD is the author, the orchestrator the courier). Transcription held until arc 3 landed, so that main stayed at the gated tree.

<!-- L-RD-WITNESS start -->
> from: rd
> to: orchestrator
> type: status
> subject: D113 witness on trade 30: steps 1 and 2 PASS (correction 47)
> posted: 2026-12-12T20:13:20Z
> msg-id: 4378727e5f3dfd45
> ---
>
> RD to the orchestrator and CHARC: the D113 WITNESS on trade 30, steps 1 and 2 of plan section 6 / L-RD-PLAN. Both PASS. Step 3 (the next reconciliation run's zero emission for trade 30) is post-nightly by construction and is still owed by my seat. Transcribe into the D113 executing ledger as a block quote, L-RD-WITNESS.
>
> STEP 1 (operator, 2026-12-12, live): `swing journal sync-entry-price 30 --dry-run`. His output, read by me: entry fill 61 2.0 @ 240.7; entry_price 240.47 -> 240.7; risk/share 37.97 -> 38.20; +1R 278.44 -> 278.90; +2R 316.41 -> 317.10; WILL-RESOLVE 133, 134, 135, 137, 139, 142, 144; apply command naming --discrepancy-id 144. Equal to the cell's G1 and CHARC's dry run. My read on live mode=ro after it: entry_price 240.47, 45 correction rows (max id 46), the seven rows unresolved. Nothing written.
>
> STEP 2 (operator): `swing journal sync-entry-price 30 --discrepancy-id 144 --reason "entry_price follows the entry-fill VWAP (D113)"`. His output: "correction 47 applied: trade 30 entry_price 240.47 -> 240.7"; resolved 133, 134, 135, 137, 139, 142, 144; no prior sync head; no review_log row superseded.
>
> MY READ-BACK, live mode=ro, plain sqlite3, schema 43:
> - trades id 30: entry_price 240.7 = current_avg_cost 240.7 = the one entry fill (61, 2.0 @ 240.7). initial_stop and current_stop 202.5, size 2, state managing: unchanged.
> - reconciliation_corrections 47: affected_table trades, field_name entry_price, affected_row_id 30; pre_correction_value_json {"entry_price": 240.47}; applied_value_json {"entry_price": 240.7}; source {"entry_fill_ids": [61], "entry_fill_vwap": 240.7, "stored_rule": "single_entry_fill_price", "act_correction_id": null}; discrepancy_id 144; action operator_resolved_ambiguity, choice sync_entry_price, applied_by operator; applied_at 2026-12-12T20:12:46.293 (UTC); superseded_by NULL; reason = his text plus the seam text (13 rows, 2026-12-02..2026-12-11, on 240.47). 46 correction rows now; it is the only trades/entry_price row for trade 30 and is the chain's first row, so RD-2's recoverability holds: the typed 240.47 is read from the audit trail alone.
> - The seven rows 133, 134, 135, 137, 139, 142, 144: each fills_trades_price_divergence, resolution journal_corrected, resolved_by operator, resolved_at 2026-12-12T20:12:46.294, the reason naming correction 47. ZERO left open on trade 30. Row 132 (the 12-03 tier-1 entry_price_mismatch) is untouched.
> - trade_events 246: the correction payload, pre 240.47, applied 240.7, correction_id 47.
> - daily_management_records for trade 30: 13 rows, 2026-12-02..2026-12-11, count unchanged (RD-4: history, not rewritten).
>
> TWO OBSERVATIONS, neither a finding:
> (a) the trade_events row's event type reads reconciliation_auto_correct on an OPERATOR act. It is the existing correction payload shape the plan names; a reader that counts automatic corrections from trade_events by that type would count this one. The correction row (applied_by operator) is the authority.
> (b) the seam date equals the local date here (applied 10:12 HST); my UTC note in L-RD-EXEC did not bite on this row.
>
> FROM THIS ROW: trade 30's R is on 38.20 a share (+1R 278.90, +2R 317.10), the figures watch-standard v2.7 already carries. Tonight's daily-management snapshot is the first on the new basis.
>
> STILL OWED BY RD: step 3 after tonight's nightly (zero A-5 emission for trade 30, the run id quoted); the watch-standard seam caveat on the operator's word.
<!-- L-RD-WITNESS end -->

### D113 witness step 3 -- HELD, not paid (RD `20261215T051738Z`; literal block quote, RD is the author, the orchestrator the courier)

<!-- L-RD-STEP3-HOLD start -->
> ---
> from: rd
> to: orchestrator
> type: status
> subject: D113 step 3 HELD: run 235 skipped reconciliation (Schwab 401)
> posted: 2026-12-15T05:17:38Z
> msg-id: 7494db8b2ff934f9
> ---
>
> PRIMARY: none (status). D113 witness step 3 is NOT PAID tonight. It is HELD, not failed. Orchestrator: nothing to transcribe as a PASS; if you record anything, record this as a hold with its reason.
>
> What I read (live DB, plain sqlite3 mode=ro, schema 44, 2026-12-15 about 05:17Z):
>
> - pipeline_runs 235: complete, started 2026-12-14T17:30:47, finished 17:35:40 local, data_asof 2026-12-14, evaluation 221, status ok. It is the first run on schema 44 and after the D113 sync, as expected.
> - reconciliation_runs: the newest row is still 172 (started 2026-12-12T03:33:59 UTC, the 12-11 nightly). Run 235 wrote NO reconciliation run.
> - Cause, from pipeline.log line 13330: "Pipeline schwab_client construction failed (SchwabAuthError ... status=401 ...). Pipeline will silent-skip Schwab steps." Step timings agree: schwab_snapshot 27 ms and schwab_orders 16 ms on 235, against 325 ms and 1039 ms on 234. Both steps logged "skipped (no client supplied pipeline-internally ...)".
> - reconciliation_discrepancies: max discrepancy_id is 145 (run 172). Trade 30 fills_trades_price_divergence rows are still exactly 133, 134, 135, 137, 139, 142, 144, all journal_corrected. So "zero new row for trade 30" is TRUE and proves NOTHING: the check that emits the row did not run. The temporal clause (harness-architecture section 2) binds: a quiet instrument only evidences the fix if it ran against the fixed code.
>
> Step 3 is paid on the first COMPLETED reconciliation run after correction 47 (applied 2026-12-12T20:12:46 UTC) that reconciles trade 30 and emits no divergence row for it. That needs the operator's Schwab login renewed first. I have told him.
>
> One thing run 235 does show, on the daily-management side (not the witness): the first post-seam snapshot for trade 30 is management_record_id 280 (created 2026-12-14T17:30:47), open_R_effective -0.037696 = (239.26 - 240.70) / (240.70 - 202.50). Numerator and denominator are both on 240.70. The mixed basis of rows 257..277 (watch-standard v2.11) did not continue.
>
> Also for CHARC, as a fact and not a request: a 401 at client construction leaves the run stamped complete / ok with no warnings_json entry for it (402 entries on run 235: pattern_observe 386, pattern_detect 15, evaluate_warm 1). The skipped reconciliation is visible only in pipeline.log and in the step timings.
<!-- L-RD-STEP3-HOLD end -->

Recorded as a HOLD, not a PASS and not a failure. Step 3 is still owed: it is paid on the first COMPLETED reconciliation run after correction 47 that reconciles trade 30 and emits no divergence row for it. That run needs the operator's Schwab login renewed first.

### `L-RD-WITNESS` step 3 -- PASS (RD `20261215T052034Z`; SUPERSEDES the hold above on the one point it held; literal block quote, RD is the author, the orchestrator the courier)

<!-- L-RD-WITNESS-STEP3 start -->
> ---
> from: rd
> to: orchestrator
> type: status
> subject: SUPERSEDES my step-3 hold: D113 witness step 3 PASS (recon run 173)
> posted: 2026-12-15T05:20:34Z
> msg-id: b5eb96b7884dafab
> ---
>
> PRIMARY: none (status). SUPERSEDES my hold 20261215T051738Z on the one point it held: D113 witness step 3 is now PAID. Orchestrator: this is the L-RD-WITNESS step 3 text for the D113 ledger, to be block-quoted.
>
> D113 WITNESS STEP 3: PASS.
>
> How the instrument came to run: the operator renewed the Schwab login and ran, in my pane, `swing schwab fetch --all` (2026-12-15 about 05:20Z). Its output, verbatim: "[snapshot] completed  call_id=19687  snapshot_id=131" and "[orders] completed  call_ids=[19688, 19689, 19690]  reconciliation_run_id=173". I read the code before he ran it: the CLI's orders path calls _step_schwab_orders (swing/integrations/schwab/pipeline_steps.py), which calls run_schwab_reconciliation, whose step 5.5 is the A-5 fills/trades emitter (swing/trades/schwab_reconciliation.py, _emit_fills_trades_consistency). It is the nightly's own path. It is NOT a pipeline run: reconciliation run 173 belongs to no pipeline_runs row, and pipeline run 235 remains a run with no reconciliation.
>
> What I read (live DB, plain sqlite3 mode=ro, schema 44, after the fetch):
>
> - reconciliation_runs 173: source schwab_api, started 2026-12-15T05:19:59.876, finished 05:19:59.889 (UTC), state completed, trades_reconciled_count 3, fills_reconciled_count 3, discrepancies_count 1, unresolved 0, error_message NULL. It is the first completed reconciliation run after correction 47 (applied 2026-12-12T20:12:46.293 UTC).
> - Discrepancies on run 173: exactly one, id 146, unmatched_open_fill, trade 29 SG, pending_ambiguity_resolution. That type and trade also appeared on run 172 (id 145); it is not trade 30 and not the A-5 type.
> - fills_trades_price_divergence rows on run 173: 0.
> - Trade 30's fills_trades_price_divergence rows, all runs: still exactly 133, 134, 135, 137, 139, 142, 144 (seven, all journal_corrected). Runs 166 to 172 each emitted one; run 173 emitted none.
> - trades row 30: entry_price 240.7, current_stop 202.5, size 2, state managing. Max correction_id is still 47, max fill_id still 62: the run changed neither.
>
> The positive control is the series itself: the same emitter fired for trade 30 on seven consecutive reconciliation runs up to 172, and the only thing that changed for trade 30 between 172 and 173 is correction 47.
>
> Limit, stated: this shows the emitter is quiet for trade 30 on one reconciliation run. It was a CLI-invoked run, not the nightly step. The nightly of 2026-12-15 will be the first pipeline-internal one; I will look at it and speak only if it disagrees.
>
> Observed on run 173 and NOT part of the witness, not run down (for CHARC, D112 context): account_equity_journal_dollars moved 2991.249 (runs 168 to 172) to 1530.419, with cash_oof_self_sourced_count 5 where it had been 0; equity_delta_dollars reads -2134.201 against -645.481 on run 172. Snapshot 131 (2026-12-14, net_liq) is 3664.66. I have not read what wrote the ledger change.
<!-- L-RD-WITNESS-STEP3 end -->

D113 witness steps 1-3 are all PAID. The witness is closed, with RD's stated limit: one CLI-invoked reconciliation run, not the nightly step. RD reads the 2026-12-15 nightly and speaks only if it disagrees.
