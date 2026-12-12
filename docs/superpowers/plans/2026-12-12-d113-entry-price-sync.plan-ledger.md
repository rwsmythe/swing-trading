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
