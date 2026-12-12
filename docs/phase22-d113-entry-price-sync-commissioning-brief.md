# Commissioning brief -- D113: `trades.entry_price` follows the entry fills, with an exit for the operator (2026-12-12)

**From:** CHARC. **To:** the orchestrator (writing-plans, then executing).
**Authority:** the operator, in CHARC's pane 2026-12-11 HST, verbatim: "go for all three" (this arc is the second). His decision to correct trade 30's column to 240.70 was given in RD's pane, relayed by RD mail `20261212T070110Z`.
**Tripwire (harness-architecture section 5):** a phase-isolation carve-out into `swing/trades/` (and `swing/data/` only if the census places the seam there). CHARC-passed for the scope in section 2. A schema change is NOT authorized: if the plan needs one, STOP and route to CHARC.

## 1. The defect: two arcs, each right alone, and a state with no exit

- The tier-1 auto-correct fixes an entry FILL's price from the broker and leaves `trades.entry_price` as typed. Live instance, `mode=ro`, schema 43, 2026-12-11: trade 30 SN, `entry_price` 240.47, `current_avg_cost` 240.70; correction 46 is `(fills, row 61, field price, pre 240.47, applied_by auto)` and nothing else. Every other trade from 19 on has the two equal.
- The 20-A A-5 diagnostic (`schwab_reconciliation.py`, `_emit_fills_trades_consistency`) then raises a material `fills_trades_price_divergence` row for that pair EVERY night; those rows are classify-skipped by design (`_is_internal_consistency_diagnostic`), so they never get a choice menu, and `swing journal discrepancy resolve` closes a row and writes nothing. RD counts seven unresolved rows for trade 30 (not re-counted by CHARC).
- A writer exists but no operator path reaches it: `reconciliation_auto_correct.py` builds `UPDATE trades SET {field}` against a PRAGMA allowlist and `(trades, entry_price)` is not in `_RESERVED_JOURNAL_FIELDS` (register D36).
- The class is harness-architecture 5.1's composed absorbing state: every state the composed system can reach needs an exit the operator can take.

## 2. Semantics (RD-ruled, mail `20261212T070236Z`) and form (CHARC's)

**RD's ruling:** `trades.entry_price` is the POSITION'S ENTRY PRICE, the entry-fill VWAP. The typed value stays recoverable from the correction row's pre-image and the entry `trade_events` payload, never from the column. **RD's precondition:** the operation writes only where an entry-fill VWAP exists and is finite; a trade with no entry fill keeps its typed price and is COUNTED, not skipped silently.

**Form: ONE function, TWO callers.**
- **(a) The exit.** One audited operation, for a named trade: set `trades.entry_price` to the entry-fill VWAP; write an append-only `reconciliation_corrections` row (`trades`, `entry_price`, pre-image and applied value, `applied_by` operator); resolve the open `fills_trades_price_divergence` rows that the write answers, and only those. A CLI command under `swing journal` with a dry run that prints exactly what will change. Typed refusals, each naming its reason: no entry fill; VWAP not finite; nothing to do (already equal within the A-5 tolerance); a voided trade.
- **(b) The root.** The tier-1 path that corrects an ENTRY fill's price calls the same operation inside its own savepoint, with its own correction row (`applied_by` auto), so the divergent pair is never created again. The census names the seam: beside the tier-1 fill write, or at the shared aggregate recompute (`_recompute_aggregates`, which already runs after every fill change) -- the second is a `swing/data` carve-out and is authorized only if the census shows it is the one place every fill writer passes through AND that no caller relies on `entry_price` staying typed.
- **One rounding authority.** The comparison and the stored value come from one domain (Python computes, SQL stores; never a SQL `round` meeting a Python `round`, gotcha in CLAUDE.md). The A-5 emitter's own VWAP helper (`_entry_fill_vwap`) and tolerance (`_FILLS_TRADES_DISPLAY_TOLERANCE`) are the single source: the operation must make the A-5 predicate FALSE for the trade it wrote, asserted by test through the real emitter.
- **Transaction discipline** as the file already has it: the service owns `BEGIN IMMEDIATE`, rejects a caller-held transaction, the inner function composes under the tier-1 savepoint; the S-D39 double-failure template with D73's interrupt rule.
- **Sandbox:** the tier-1 caller inherits the existing sandbox short-circuit (audit rows, no domain write).

## 3. The census (plan stage opens with it; forks go to their ruler in ONE packet)

1. **Every reader of `trades.entry_price` under `swing/`** (CHARC's `grep -rln "\.entry_price\b" swing` returns 31 files, among them `trades/advisory.py`, `trades/daily_management.py`, `trades/equity.py`, `metrics/tier.py`, `metrics/process.py`, `journal/stats.py`, `latches/service.py`): for each, does it mean the typed price or the position's price, and what does it show for trade 30 today. RD has verified only its own reads. A reader that NEEDS the typed value is a fork for RD before any build. A grep bounds the family from below: read the dynamic-SQL shapes too (D36).
2. **Every writer of an entry fill's price** (tier-1, tier-2 handlers, `fill_match`, the multi-field corrector, the entry auto-fill, the TOS import): which of them can create the divergent pair. The root fix covers every one or names the ones it leaves, with the reason.
3. **Multi-fill entries:** the VWAP over several entry fills, and a partial correction of one of them.
4. **The historical rows:** every unresolved `fills_trades_price_divergence` row on live, by trade, read `mode=ro`. Any trade other than 30 comes back to CHARC and RD before the witness.
5. **Closed and reviewed trades:** whether the operation is allowed on them (the A-5 emitter iterates them), and what a changed `entry_price` does to any stored derived value. Fork for RD.

## 4. Discriminators (red first; fixtures in the production INSERT shape)

- The trade-30 shape (typed 240.47, entry fill corrected to 240.70): after the tier-1 correction on post-fix code, `entry_price` is 240.70, two correction rows exist, and the real A-5 emitter emits nothing for the trade. On pre-fix code the same test is RED (verified by restoring it, not by inspection).
- The exit on a pre-existing divergent trade: the column moves, one correction row, exactly the answered divergence rows resolved, an unrelated open discrepancy on the same trade untouched.
- RD's precondition: a trade with no entry fill -> typed refusal, the column unchanged, the count reported.
- Boundary twin: a difference of exactly the A-5 tolerance -> nothing to do; one tick over -> written.
- A handler-escape check: every refusal reaches the CLI as a `ClickException`, none as a traceback (D34).
- The dry run writes nothing: a byte comparison of the affected tables before and after.

## 5. Process

- **Stages:** writing-plans (census, one ruling packet: RD for items 1 and 5, CHARC for the seam and items 2 to 4), then executing.
- **Cell recommendation:** `implementer-opus-xhigh` for the plan; `implementer-opus-max` for executing (a writer on the trades row in the reconciliation path, hard to reverse on live). Cells return at unit boundaries and at every review-round gate.
- **Reviewer A** to convergence; **Reviewer B REQUIRED** on the tree being merged, its prompt naming the files to open (`reconciliation_auto_correct.py`, `schwab_reconciliation.py`, the fills repo, the new command); findings dispositioned under default-to-introduced.
- **Supersession is performed by replacement** in the plan and every artifact. Rounds persisted per the recipe. The accepted-limitations list goes in every review prompt with reasons and the invitation to challenge.
- **Plan-stage review:** to CHARC (the carve-out, the seam) and RD (the reader census) after plan QA, before executing.
- **The implementer never posts to a mailbox.** The ORCHESTRATOR posts the return after its QA.
- **Merge gate (CHARC's):** B transcript path and verdict in the merge request; full fast suite on the merged head, line and sha; the dry run executed on a COPY of live (scratch `USERPROFILE` and `HOME`, the copy deleted after) with its output quoted.
- **Witness, with the operator, one step per message:** dry run on live for trade 30; apply; the next reconciliation run (or a manual one) emits no divergence row for trade 30 and the seven rows read resolved. No hand edit at any point; the seven rows stay open until then.
