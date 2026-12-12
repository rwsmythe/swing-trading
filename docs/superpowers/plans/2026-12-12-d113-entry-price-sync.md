# D113 implementation plan -- `trades.entry_price` follows the entry fills, with an exit for the operator

**Arc:** D113 (arc 2 of the 2026-12-12 commission). **Brief:** `docs/phase22-d113-entry-price-sync-commissioning-brief.md` (CHARC, `c51257ec`).
**Census:** `docs/superpowers/plans/2026-12-12-d113-entry-price-sync.round0-census.md` (`8507ac5b`). **Rulings:** the plan ledger at `abbe6d6e`, block quotes `L-RD-R0` (RD-1..4: a a a a) and `L-CHARC-R0` (C-1..9: B B B B A A A A A). Every condition in both binds; section 2 maps each to a task and a test.
**Branch / base:** `d113-entry-price`, base `8eeed659`, worktree `.worktrees/d113`. Code anchors below were read at `abbe6d6e` (no `swing/` change since `8eeed659`); the executing cell re-grounds every line number before editing.

This file is the task ladder and the test roster. The argument for each design choice lives in the census and the two rulings; it is not repeated here.

---

## 0. Envelope

**In scope (the `swing/trades` carve-out of brief section 2, narrowed by C-1 (B) and C-6 (A)):**

| File | Change |
|---|---|
| `swing/trades/entry_price_sync.py` | NEW. The one operation: refusal classes, the read-only view (dry run), the caller-tx inner writer, the own-tx outer, a D73-shape rollback helper. |
| `swing/trades/reconciliation_auto_correct.py` | EDIT. (1) reserve `(trades, entry_price)` with a truthful, typed refusal (C-5); (2) the five root call sites (C-1 (B)); (3) the idempotent-head selector (C-7). |
| `swing/trades/schwab_reconciliation.py` | EDIT, minimal. Extract the A-5 predicate into one named function the emitter and the sync both call (brief section 2, "one rounding authority"). No behaviour change to the emitter. |
| `swing/cli.py` | EDIT. New command `swing journal sync-entry-price` (the exit). |
| `tests/...` | NEW test modules (section 4) plus re-baselined pre-existing tests (T10). |

**Out of scope, each stated so a reviewer can tag a finding that needs it:**
- **NO `swing/data` edit** (C-1 (B), C-6 (A), C-8 (A)). `swing/data` is IMPORTED read-only (`repos.fills.list_fills_for_trade`, `repos.trades.get_trade`, `repos.trades._share_weighted_realized_r`, `repos.reconciliation_corrections.insert_correction` / `list_corrections_by_discrepancy`). `_recompute_aggregates` and `current_avg_cost` are NOT touched.
- **NO schema change, NO migration.** The census measured the live DDL (section 0 "schema shape"): the correction row, the discrepancy resolution and the `trade_events` row are all admitted as they stand. **If any task turns out to need a schema change or a `swing/data` edit, the executing cell STOPS and returns; it does not work around it.**
- NO web code change. The web tier-2 route reaches the new refusal through its existing `except ValueError` branch (T6 proves it by test).
- NO change to `_rollback_or_raise_discard` (the D73 sweep is a register item; see L7).
- NO edit to the research scripts RD named (`research/studies/2026-12-11-monthly-read-6/{live6,read6}.py`, `research/parity/fetcher.py`).

---

## 1. The design in one page

**Terms.** *VWAP* = `schwab_reconciliation._entry_fill_vwap(list_fills_for_trade(conn, trade_id))[0]` (sum p*q / sum q over `action == 'entry'`). *Stored value* (C-2 (B)): exactly one entry fill -> that fill's `price` verbatim; several -> the raw VWAP; nothing rounds. *Diverges* = the A-5 predicate, extracted verbatim as `schwab_reconciliation._fills_trades_diverge(vwap, entry_price) -> bool` (`abs(vwap - float(entry_price)) > _FILLS_TRADES_DISPLAY_TOLERANCE`, the negation of `:726`'s skip test, same expression, same operands, Python float domain). *Divergence row* = a `reconciliation_discrepancies` row with `discrepancy_type == 'fills_trades_price_divergence'` OR `_is_internal_consistency_diagnostic(row)` (both representations; C-3 (B)'s census note).

**ONE function: `_sync_entry_price_inner(conn, *, trade_id, discrepancy_id, run_id, applied_by, resolved_by, correction_reason, mode)`** -- caller owns the transaction, never commits, no `with conn:`. Steps:
1. Read the trade (`get_trade`), the voided set (`voided_trade_ids`), the fills, the VWAP, the stored value.
2. Gates in this order: voided -> no entry fill -> VWAP not finite -> not diverging. In `mode="exit"` each gate raises its typed refusal (section 1 table). In `mode="root"` each gate returns `None` after one `logger.warning` naming trade, gate and caller (L8); a root never refuses, because refusing would roll back the act's own fill correction.
3. `UPDATE trades SET entry_price = ? WHERE id = ?` -- a LITERAL statement, the only one in `swing/` that writes the column after the entry INSERT (C-6 (A); T9 pins it).
4. Postcondition, in-code: `not _fills_trades_diverge(vwap, stored)`; violation raises `RuntimeError` (unreachable by C-2's 1-ULP bound; it makes the claim executable).
5. INSERT the correction row (section 1 shapes).
6. Resolve the ANSWERED divergence rows (C-3 (B)): `resolution='journal_corrected'`, non-empty `resolution_reason` naming the correction id, `resolved_at=_utc_now_iso_ms()`, `resolved_by`. Rows not answered stay open; their ids, reasons and the closing command are returned.
7. On a trade with exit fills: `_supersede_review_log_for_trade_close(conn, trade_id=..., new_correction_id=<sync row>)` (RD-3 (a)).
8. `_emit_trade_events_correction(...)` with `affected_table='trades'`, `field_name='entry_price'`, `pre`/`applied` the two prices (the existing payload shape).
9. Return `EntryPriceSyncResult` (correction id, pre, stored, vwap, fill ids, stored rule, answered ids, left-open rows with reasons, review_log rows superseded).

**TWO callers.**
- **(a) The exit:** `sync_entry_price(conn, *, trade_id, discrepancy_id, reason)` -- the outer: rejects a caller-held transaction (`CallerHeldTransactionError`), owns `BEGIN IMMEDIATE` / COMMIT, D73-shape rollback (T4); validates the anchor (C-4 (B)); calls the inner with `mode="exit"`, `applied_by="operator"`, `resolved_by="operator"`. CLI `swing journal sync-entry-price` drives it (T5).
- **(b) The root:** the FIVE corrector paths that write an entry fill's price (C-1 (B)) each call the inner, inside their existing transaction or savepoint, after their own correction row exists, citing THEIR OWN discrepancy and run (C-1 (iv)):

| # | Site (anchor at `abbe6d6e`) | discrepancy / run cited | `applied_by` / `resolved_by` | Fires when |
|---|---|---|---|---|
| R1 | `_apply_tier1_correction_inner`, after step 11b (`reconciliation_auto_correct.py:~1638`) | `discrepancy_id` / `disc.run_id` | `auto` / `auto` | `affected_table == 'fills'` and the fill's `action == 'entry'` |
| R2 | `_apply_tier3_override_inner`, after step 10 (`:~2036`) | `target.discrepancy_id` / `target.reconciliation_run_id` | `operator` / `operator` | same |
| R3 | `_handle_single_field_correction`, after the trade_events emit (`:~2898`) | `disc.discrepancy_id` / `disc.run_id` | `effective_applied_by` / `effective_resolved_by` | same |
| R4 | `_handle_multi_field_correction`, after the trade_events emit (`:~3038`) | same as R3 | same as R3 | same |
| R5 | `_handle_split_into_partials`, after step 5 (`:~3390`) | same as R3 | same as R3 (the auto-redirect passes `auto`) | `original_action == 'entry'` |

All five go through one private helper in `reconciliation_auto_correct.py`, `_sync_entry_price_after_entry_fill_write(conn, *, trade_id, discrepancy_id, run_id, applied_by, resolved_by, act_correction_id)`, which function-locally imports the inner (the `schwab_reconciliation` -> `reconciliation_auto_correct` module-top import at `schwab_reconciliation.py:66` forbids the reverse at module top; precedent `entry_date_correction.py:982`). The root `correction_reason` names the act: `"D113 sync after correction <act_correction_id> of an entry fill on trade <id> (discrepancy <d>); " + <seam text>`.

The fire condition "fill is an entry fill" is decided AFTER the write, reading `fills.action`: the generic path cannot change an entry fill's `action` (reserved, `:244`). A quantity-only or fee-only write on an entry fill calls the inner, which returns `None` at the not-diverging gate when the VWAP did not move (single-fill trades) -- so the fire condition is a closure property, not a field roster.

**Sandbox (C-1 (iii)):** R1 is unreachable under `environment == 'sandbox'` because the tier-1 inner returns at `:1431-1445` before any write; R5 under the auto-redirect short-circuits at tier-2's step 2.6. The operator tier-2/3 paths write in sandbox today and the sync follows them (unchanged posture).

**Correction-row shapes** (lifecycle pairs are service-enforced, `models.py` docstring; census section 0):

| Field | Root, `applied_by='auto'` | Root or exit, `applied_by='operator'` |
|---|---|---|
| `correction_action` | `auto_applied` | `operator_resolved_ambiguity` |
| `correction_choice` | NULL | `SYNC_CORRECTION_CHOICE = "sync_entry_price"` (a controlled code owned by this surface, NOT a tier-2 menu member; the `correct_entry_date` precedent) |
| `affected_table` / `affected_row_id` / `field_name` | `trades` / trade id / `entry_price` | same |
| `pre_correction_value_json` | `{"entry_price": <pre>}` -- the GENERIC one-key shape every correction row uses, so a reader finds the typed value without knowing this arc (CHARC's added condition; RD-2's condition) | same |
| `applied_value_json` | `{"entry_price": <stored>}` | same |
| `source_canonical_value_json` | `{"entry_fill_ids": [...], "entry_fill_vwap": <vwap>, "stored_rule": "single_entry_fill_price" \| "raw_vwap"}` | same |
| `operator_truth_value_json` | NULL | NULL (the operator confirmed a SERVER-DERIVED value; the `entry_date_correction.py:1524-1536` reasoning) |
| `correction_reason` | root text + seam text | operator `--reason` + seam text |
| `reconciliation_run_id` / `discrepancy_id` | the act's | the anchor's |

**Seam text (RD-4 condition):** `"seam <YYYY-MM-DD of applied_at, UTC>: <n> persisted daily_management_records for this trade (data_asof_session <first>..<last>) are on the typed entry_price basis <pre>; snapshots written after this correction use <stored>."` with `n = 0` printed as `"no persisted daily_management_records"`.

**Refusals of the exit** (all `ValueError` subclasses of `EntryPriceSyncRefused(ValueError)`, so the CLI wraps them as `ClickException` and nothing escapes as a traceback, D34):

| Class | When | Message must name |
|---|---|---|
| `TradeNotFound` | no trade row | the id |
| `VoidedTrade` | trade id in `voided_trade_ids` | "the void is the disposition" |
| `NoEntryFill` | VWAP is `None` | RD's count: `"entry fills: 0 of <n> fills on this trade"`; the column is unchanged |
| `VwapNotFinite` | VWAP inf/nan | the VWAP repr and the fill ids |
| `NothingToDo` | not diverging | both values, the difference, the tolerance; every OPEN divergence row on the trade with `swing journal discrepancy resolve <id> --resolution journal_corrected --reason "..."` (C-9 (A)) |
| `AnchorRefused` | (apply only) `--discrepancy-id` missing, or not a divergence row, or not this trade, or not `unresolved`, or not ANSWERED by this write (L15) | the candidate ids and the exact apply command line; with no open divergence row at all: `"the next reconciliation run produces one: swing schwab fetch --orders, or the nightly pipeline"` (C-4 (B)) |

The order of checks is: `TradeNotFound` -> `VoidedTrade` -> `NoEntryFill` -> `VwapNotFinite` -> `NothingToDo` -> `AnchorRefused`.

---

## 2. Ruling conditions -> tasks -> tests

| Condition | Task | Test(s) (section 4 id) |
|---|---|---|
| RD-1 (a): declare `entry_adverse_slippage_R` by name; follow-on to CHARC's register | L3; return report BANKED line | -- (declaration) |
| RD-2 (a): R follows the position; the sync row carries the typed pre-image | T3 | D-PRE (typed price read back from the correction row alone) |
| RD-3 (a): every non-voided state; review-log supersede on exit fills | T3 | D-RD3-REVIEWED, D-RD3-SUPERSEDE |
| RD-3 (i): dry run on a trade with exit fills prints realized R old and new, and the cohort label | T2, T5 | D-DRY-R |
| RD-3 (ii): operator review fields stay as entered; declared | T3, L5 | D-RD3-REVIEWED (fields byte-equal) |
| RD-3 (iii): RD's read rule | -- (RD's seat, no code) | -- |
| RD-4 (a): history rows untouched; reason names the seam date; discontinuity declared | T3, L4 | D-RD4 |
| RD's precondition: only where a finite VWAP exists; no entry fill -> counted refusal | T2 | D-NOFILL, D-NONFINITE |
| C-1 (B): every corrector path that writes an entry fill's price calls the one inner | T7 | D-R1-PIVOT (trade-30), D-R1-PUBLIC, D-R2, D-R3, D-R4, D-R5-OP, D-R5-AUTO |
| C-1 (i): a closure test, not a roster -- per path through its real entry point, the real A-5 emitter emits nothing afterwards | T7, T9 | the D-R* set + D-CLOSURE-STATIC |
| C-1 (ii): `record_entry`, `record_exit`, `correct_entry_date` each pinned by a test stating why they need no call | T9 | D-EXCL-ENTRY, D-EXCL-EXIT, D-EXCL-DATE |
| C-1 (iii): tier-1 keeps the sandbox short-circuit | T7 | D-SANDBOX |
| C-1 (iv): under tier-3 the sync row is the tier-3 act's own, citing its discrepancy and run | T7 | D-R2 |
| C-2 (B): one fill verbatim, several raw VWAP; postcondition through the real emitter for both shapes | T2, T3 | D-C2-SINGLE, D-C2-MULTI |
| C-2 condition: advisory.py:68 multi-fill hazard declared with incidence | L2 | D-C2-MULTI pins the declared value |
| C-3 (B): only rows whose `entry_fill_ids` equal the current set and whose VWAP equals the written value within tolerance; every left-open row named with reason and closing command, in the dry run and the apply output | T2, T3, T5 | D-EXIT (stale row left open, named), D-C3-LEGACY |
| C-4 (B): `--discrepancy-id`, validated; the fifth refusal; dry run prints candidates and the exact apply command | T4, T5 | D-ANCHOR (each refusal shape), D-DRY-CMD |
| C-5 (A): reserve `(trades, entry_price)` | T6 | D-RES-* |
| C-5 (i): the routing message names the new command truthfully | T6 | D-RES-MSG |
| C-5 (ii): typed refusal on EVERY operator surface (CLI and web tier-2, single and multi-field; CLI tier-3) | T6 | D-RES-CLI-SINGLE, D-RES-CLI-MULTI, D-RES-WEB-SINGLE, D-RES-WEB-MULTI, D-RES-CLI-T3 |
| C-5 (iii): evaluated for every key, not the first | T6 | D-RES-ORDER (both key orders, single-field, multi-field, tier-3) |
| C-5 (iv): the sync's write does not pass through the reserved-field check by a bypass flag | T3, T9 | D-C6-STATIC (the sync's UPDATE is a literal in a different function; `_update_journal_field` has no new parameter) |
| C-6 (A): a literal UPDATE in `swing/trades`; the plan states the search | T3, T9 | D-C6-STATIC |
| C-7 (A): head whose affected table and row match the discrepancy's own target | T8 | D-C7-REPLAY |
| C-7 (i): heads only (`superseded_by_correction_id IS NULL`), so a tier-3 chain resolves to its head | T8 | D-C7-CHAIN |
| C-7 (ii): on a copy of live, the new selector returns the same id as the old one for every discrepancy with correction rows; comparison quoted with its count | T11 | merge-gate artifact (G2) |
| C-7 (iii): target matches no row -> today's answer, stated | T8 | D-C7-FALLBACK |
| C-8 (A): declare; entry_price (VWAP) and current_avg_cost (first fill) DISAGREE on a multi-fill trade after a sync; name the readers | L1 | D-C2-MULTI pins the disagreement |
| C-9 (A): refuse, name the open rows and the resolve command | T2 | D-NOTHING-OPEN |
| CHARC added: typed value readable from the correction row alone | T3 | D-PRE |
| CHARC added: limitations listed with reasons, in every review prompt | section 5 | -- |
| Brief: one rounding authority, the emitter's helper and tolerance the single source | T1 | D-SRC, D-TWIN-* |
| Brief: S-D39 template with D73's interrupt rule | T4 | D-D73-a, D-D73-b, D-D73-c |
| Brief section 4: the six discriminators | T2-T7 | D-R1-PIVOT, D-EXIT, D-NOFILL, D-TWIN-AT/OVER, D-ESCAPE, D-DRY-BYTES |

---

## 3. Task ladder

Every task: write the red test(s) first, run them and SEE them fail for the stated reason, implement the minimum, see green, commit with a pathspec (`git add <paths>`, `git commit -m "..."`; conventional, task id in the subject; no amend; no `--no-verify`; final paragraph plain prose). Fixtures follow section 4's fixture rule.

### T1 -- one predicate, shared (`schwab_reconciliation.py`)
- **Red:** `tests/trades/test_d113_entry_price_sync.py::test_d_src_emitter_routes_through_the_shared_predicate` -- import `_fills_trades_diverge` (pre-fix: `ImportError`, red). Then monkeypatch it to `lambda v, e: True` and run the real emitter (`run_schwab_reconciliation`) over a trade whose fill EQUALS its entry_price: post-fix the emitter emits 1 row (it consulted the patched predicate); a re-implementation inside the emitter would emit 0.
- **Red (twins, the emitter half):** `test_d_twin_emitter_*` over the three pairs of D-TWIN (section 4) asserting the emitter's row count: (240.47, 240.475) -> 0; (240.47, 240.476) -> 1; (10.0, 10.005) -> 1. These pass pre-fix (characterisation) and must stay green post-fix: the refactor changes no emitter behaviour.
- **Green:** add `def _fills_trades_diverge(vwap: float, entry_price: float) -> bool: return abs(vwap - float(entry_price)) > _FILLS_TRADES_DISPLAY_TOLERANCE`; replace `:726` with `if not _fills_trades_diverge(vwap, entry_price): continue`.
- **Commit:** `refactor(trades): T1 -- D113 the A-5 predicate as one named function the sync shares`.

### T2 -- the read-only view and the refusals (`entry_price_sync.py`, new)
- **Red tests** (each names old/new: pre-fix the module does not exist -> `ImportError`; the assertions below are the post-fix values):
  - D-NOFILL: a trade with zero fills (raw INSERT trades shape) -> `NoEntryFill`, message contains `"entry fills: 0 of 0 fills"`; a second trade carrying only an EXIT fill -> `"entry fills: 0 of 1 fills"`; `entry_price` unchanged on both (read back).
  - D-NONFINITE: entry fill planted by raw INSERT with `price = float('inf')` (`CHECK (price > 0)` admits `+inf`; NaN binds as NULL and is refused by NOT NULL, so `inf` is the reachable shape) -> `VwapNotFinite`; column unchanged.
  - D-VOID: trade carrying a `trade_events` row with `payload_json` `{"voided": true}` (the shape `voided_trade_ids` reads; use the production void writer if one exists -- the executing cell greps -- else that INSERT shape) -> `VoidedTrade`.
  - D-NOTHING / D-NOTHING-OPEN: (240.47, 240.475) -> `NothingToDo`; with two open divergence rows on the trade (emitted at an earlier divergent state, see D-EXIT's fixture) the message lists both ids and the resolve command line for each (C-9 (A)).
  - D-C2-SINGLE (view half): single entry fill 3 @ 44.2, typed 44.0 -> `view.stored == 44.2` and `view.stored == fill.price` (bit-equal); `view.vwap == 44.20000000000001`; `view.stored_rule == "single_entry_fill_price"`. Under rule C-2 (A) the stored value would be `44.20000000000001` (the discriminating arithmetic).
  - D-C2-MULTI (view half): entry fills 100 @ 10.00 and 50 @ 10.30, typed 10.00 -> `view.vwap == 10.1`, `view.stored == 10.1`, `stored_rule == "raw_vwap"`.
  - D-C3 classification: answered = rows whose `set(entry_fill_ids) == set(current entry fill ids)` and `not _fills_trades_diverge(recorded_vwap, stored)`; a row missing either key is unanswered with reason `"evidence lacks entry_fill_ids/entry_fill_vwap"`; each unanswered row carries the resolve command line.
  - D-C3-LEGACY: a legacy-representation row (`entry_price_mismatch` + the `internal_consistency` discriminator, planted by the raw `_emit` call shape the pre-0035 emitter used) is classified exactly as the new type.
  - D-DRY-R (view half, RD-3 (i)): the PTEN geometry (typed 13.00, entry fill 15 @ 12.305, stop 12.00, exit 15 @ 15.00, `initial_shares` 15) -> `realized_R_old == 2.0`, `realized_R_new == 8.836065573770501`, computed by `swing.data.repos.trades._share_weighted_realized_r` on both bases (one formula, imported, not re-implemented); `cohort_label` = `trades.hypothesis_label` and `entry_intent` as stored.
  - D-RD2-FIG (view half): trade-30 geometry -> risk/share `37.97 -> 38.19999999999999` (printed `38.20`), +1R `278.44 -> 278.9`, +2R `316.40999999999997 -> 317.1` (printed 2 dp; RD-2's figures 38.20 / 278.90 / 317.10).
  - Candidates (C-4): `view.candidate_anchor_ids` = the ANSWERED open divergence rows, newest first; `view.apply_command` = `swing journal sync-entry-price <trade> --discrepancy-id <newest candidate> --reason "entry_price follows the entry-fill VWAP (D113)"`.
- **Green:** `entry_price_sync.py` with `SYNC_CORRECTION_CHOICE`, `SYNC_COMMAND = "swing journal sync-entry-price"`, the refusal classes, `EntryPriceSyncView` (frozen dataclass), `compute_entry_price_sync_view(conn, *, trade_id) -> EntryPriceSyncView` (pure read; raises the gate refusals in exit order), helpers `_divergence_rows(conn, trade_id)` and `_classify_answered(rows, fill_ids, stored)`. Function-local imports of `_entry_fill_vwap`, `_fills_trades_diverge`, `_is_internal_consistency_diagnostic`, `_FILLS_TRADES_DISPLAY_TOLERANCE`.
- **Commit:** `feat(trades): T2 -- D113 entry-price sync view and its typed refusals`.

### T3 -- the inner writer (`entry_price_sync.py`)
- **Red tests:**
  - D-PRE (CHARC added + RD-2): after an exit on the trade-30 shape, `SELECT pre_correction_value_json FROM reconciliation_corrections WHERE affected_table='trades' AND field_name='entry_price' AND affected_row_id=? ORDER BY correction_id LIMIT 1` -> `json.loads(...)["entry_price"] == 240.47`. The test reads NOTHING else (no `trade_events`, no module constant): the correction row alone.
  - D-EXIT (brief section 4, bullet 2): trade-30 live shape with three divergence rows emitted by the REAL emitter in three runs at the current state (fill 240.70, typed 240.47) plus one STALE row emitted while the fill read 240.60 (see the fixture rule for how the historical state is planted), plus an unrelated open discrepancy on the same trade (a `stop_mismatch` row through the production `_emit` path or the emitter). Apply with the newest row as anchor -> `trades.entry_price == 240.7`; exactly ONE new correction row (pre 240.47, applied 240.7, `operator_resolved_ambiguity`, `sync_entry_price`, `operator`, anchor's run); the three current rows `journal_corrected`, `resolved_by='operator'`, reason contains the correction id; the stale row `unresolved` and reported in `result.left_open` with reason `"recorded VWAP 240.6 != written 240.7"` and its resolve command; the `stop_mismatch` row byte-equal before/after. Pre-fix: `ImportError` (red); a C-3 (A) implementation would resolve the stale row too (red on the stale-row assertion).
  - D-C2-SINGLE (write half): the 44.2 trade -> stored `44.2`; `advisory` breakeven predicate `current_stop >= entry_price` with `current_stop = 44.2` -> True (under C-2 (A) it is False: `44.2 >= 44.20000000000001`); the real emitter then emits 0 rows for the trade.
  - D-C2-MULTI (write half + C-8/L1/L2 pin): the 100 @ 10.00 + 50 @ 10.30 trade -> `entry_price == 10.1`, `current_avg_cost == 10.0` (the declared disagreement, asserted so a later change reds and the declaration is revisited), real emitter 0 rows.
  - D-RD3-REVIEWED (RD-3 (a), (ii)): the PTEN reviewed trade -> the exit writes (`entry_price == 12.305`); `reviewed_at`, the four grades, `realized_R_if_plan_followed`, `mistake_cost_confidence`, `lesson_learned`, `mistake_tags`, `failure_mode` byte-equal before/after.
  - D-RD3-SUPERSEDE: the same reviewed trade with a completed `review_log` row whose period covers the exit date -> `review_log.superseded_by_correction_id == <sync correction id>`; an open trade -> zero `review_log` rows touched.
  - D-RD4: trade-30 shape with three `daily_management_records` rows (production writer or its INSERT shape, sessions 2026-12-09..11) -> all three rows byte-equal before/after; the correction reason contains `"seam 20"` + the applied date, `"3 persisted daily_management_records"` and `"2026-12-09..2026-12-11"`.
  - D-ROOT-NOOP: `mode="root"` on a voided trade, a zero-entry-fill trade, a non-diverging trade -> returns `None`, writes nothing (table dumps equal), and emits exactly one WARNING record per call naming the gate (caplog).
- **Green:** `_sync_entry_price_inner(...)` per section 1 steps 1-9; the literal UPDATE; the postcondition `RuntimeError`; the resolution UPDATE as one parameterised statement per answered id (`WHERE discrepancy_id = ? AND resolution = 'unresolved'`, rowcount asserted 1); imports `_utc_now_iso_ms`, `_maybe_get_active_risk_policy_id`, `_supersede_review_log_for_trade_close`, `_emit_trade_events_correction` function-locally from `reconciliation_auto_correct`.
- **Commit:** `feat(trades): T3 -- D113 the one entry_price writer (caller-tx inner)`.

### T4 -- the outer: transaction discipline, the anchor, D73
- **Red tests:**
  - D-TX: a caller-held transaction -> `CallerHeldTransactionError`, nothing written.
  - D-ANCHOR (C-4 (B)), each -> `AnchorRefused`, nothing written, message content as section 1: no `--discrepancy-id` (lists candidates + exact command); an id of another trade's divergence row; a non-divergence row of this trade (the `stop_mismatch` row); a resolved divergence row; the STALE (unanswered) row of D-EXIT; with zero open divergence rows on a diverging trade -> the "next reconciliation run produces one: swing schwab fetch --orders, or the nightly pipeline" text.
  - D-D73-a: `conn` wrapper whose inner raises `KeyboardInterrupt` and whose `rollback()` raises `sqlite3.OperationalError` -> the raised object IS the `KeyboardInterrupt`, `__cause__` is the `OperationalError`, exactly one ERROR record names both and the discard (the `exit.py:386-415` shape).
  - D-D73-b (boundary twin): same with `ValueError` in flight -> the `OperationalError` propagates, `__cause__` the `ValueError` (unchanged S-D39 branch).
  - D-D73-c: case (a) called under an outer `try: ... except Exception:` -> NOT caught (pytest asserts `KeyboardInterrupt` escapes the `except Exception`).
- **Green:** `sync_entry_price(conn, *, trade_id, discrepancy_id, reason)`: caller-held rejection; `BEGIN IMMEDIATE`; `compute_entry_price_sync_view` re-run INSIDE the transaction (TOCTOU: the dry run's view is never trusted at apply); anchor validation against that view; inner with `mode="exit"`; COMMIT; on `BaseException` -> `_rollback_or_raise_d73(conn, original, "sync_entry_price")` (a module-local copy of the `exit.py:386-415` shape, labelled D113) then re-raise. `reason` stripped and required non-empty (`EntryPriceSyncRefused` subclass `ReasonRequired`).
- **Commit:** `feat(trades): T4 -- D113 sync_entry_price outer (BEGIN IMMEDIATE, anchor, D73)`.

### T5 -- the CLI exit (`swing/cli.py`)
- **Command:** `@journal_group.command("sync-entry-price")`, argument `TRADE_ID`, options `--discrepancy-id` (int, optional on `--dry-run`), `--reason` (required on apply), `--dry-run`. Body follows `journal_correct_entry_date_cmd` (`cli.py:3578-3715`): `apply_overrides(ctx.obj["config"])`, `connect`, `durable`/`pending_refusal`, `_close_after_writes` in `finally`, `ascii_safe` on every echoed string, every `EntryPriceSyncRefused` and `CallerHeldTransactionError` -> `click.ClickException`.
- **Dry run prints** (ASCII only): trade id, ticker, state, voided flag; each entry fill (id, qty, price); VWAP (repr); stored rule and stored value (repr); `entry_price <pre> -> <stored>`; the A-5 difference before and after with the tolerance; risk/share, +1R, +2R on both bases (2 dp); on a trade with exit fills: realized R old basis and new basis (4 dp) and the cohort label (`hypothesis_label`, `entry_intent`) (RD-3 (i)); the `review_log` rows that WOULD be superseded (ids); the seam text (RD-4); the open divergence rows split into WILL-RESOLVE (ids) and STAYS-OPEN (id, reason, resolve command) (C-3); the candidate anchor ids and the exact apply command line (C-4). Refusals print as `Error: <message>` and exit 1.
- **Apply prints:** correction id; `entry_price <pre> -> <stored>`; resolved row ids; left-open rows with reason and command; review_log rows superseded; the seam text.
- **Red tests (CliRunner, a migrated tmp DB with `USERPROFILE` and `HOME` both monkeypatched):**
  - D-ESCAPE (brief section 4, bullet 5): parametrised over `TradeNotFound`, `VoidedTrade`, `NoEntryFill`, `VwapNotFinite`, `NothingToDo`, `AnchorRefused` (no id; wrong id), `ReasonRequired`, `CallerHeldTransactionError` (monkeypatched) -> `result.exit_code == 1`, `result.exception` is `SystemExit`, the output contains the refusal text, and `"Traceback"` is not in the output. Pre-fix: no such command, exit 2 `No such command` (red).
  - D-DRY-BYTES (brief section 4, bullet 6): on the D-EXIT fixture, `--dry-run --discrepancy-id <newest>` -> for each of `trades`, `fills`, `reconciliation_corrections`, `reconciliation_discrepancies`, `trade_events`, `review_log`, `daily_management_records`: `"\n".join(repr(r) for r in conn.execute(f"SELECT * FROM {t} ORDER BY rowid"))` encoded UTF-8 is byte-equal before and after; plus the DB file's `PRAGMA data_version` read on a second connection is unchanged.
  - D-DRY-CMD: the printed apply command, re-parsed with `shlex.split` and fed back to the CLI, applies successfully (round trip, C-4).
  - D-DRY-R (CLI half): the PTEN reviewed trade's dry run contains `"realized R (typed basis 13.00): 2.0000"`, `"realized R (position basis 12.305): 8.8361"` and the cohort label line.
  - D-ASCII: every dry-run and apply output line encodes under `cp1252` (`.encode("cp1252")` raises nothing) and contains no byte > 0x7F.
- **Commit:** `feat(cli): T5 -- D113 swing journal sync-entry-price (dry run + apply)`.

### T6 -- reserve `(trades, entry_price)` (C-5 (A), (i)-(iv))
- **Green design:** add `("trades", "entry_price"): SYNC_COMMAND` to `_RESERVED_JOURNAL_FIELDS`. New class `EntryPriceDerivedFieldError(ValueError)` in `reconciliation_auto_correct.py` (the `ImmutableJournalFieldError` precedent: a `ValueError` reaches the CLI tier-2 handler as `click.UsageError` and the web route's `except ValueError` as a 400 form band, with NO caller edit). One helper `_reserved_field_refusal(table, field) -> Exception` returns `EntryPriceDerivedFieldError(<message>)` for this key and today's `ReservedJournalFieldError(<today's text>)` for every other key; the three existing raise sites (`_preflight_reserved_transitions:547`, `_update_journal_field:2341`, and the `becomes_entry` site keeps its own text) raise through it, so no other member's behaviour changes. Message (C-5 (i), truthful -- the generic "updates all of them in one transaction" sentence would be false here): `"trades.entry_price is DERIVED: it follows the trade's entry fills (their VWAP; RD 2026-12-12) and cannot be written through the generic correction path. To change it, correct the entry FILL (the sync follows automatically), or run 'swing journal sync-entry-price <trade_id>' to bring it back to the entry-fill VWAP. Nothing was written."`
- **Whole payload (C-5 (iii)):** at the head of `_handle_single_field_correction` (beside the immutable check at `:2816`, BEFORE the `next(iter(...))` selection) and at the head of `_apply_tier3_override_inner` (beside `:1877`), call a new `_refuse_entry_price_in_payload(affected_table, keys)` scoped to THIS member only (L14). The multi-field handler is already whole-payload via `_preflight_reserved_transitions`.
- **C-5 (iv):** the sync's write is the literal UPDATE inside `_sync_entry_price_inner`; `_update_journal_field` gains NO parameter. Pinned by D-C6-STATIC (T9).
- **Red tests** (each asserts nothing written: `trades.entry_price`, correction count, discrepancy resolution unchanged; and the message contains `"sync-entry-price"`):
  - D-RES-MSG: the refusal text names `swing journal sync-entry-price` and does NOT contain `"updates all of them in one transaction"`.
  - D-RES-CLI-MULTI: `swing journal discrepancy resolve-ambiguity <id> --choice operator_truth --custom-value '{"entry_price": 1.0}'` on a pending TRADE-scoped discrepancy (`trade_id` set, `fill_id` NULL; the borrowed-discrepancy route of census P9; emitted by the production emitter/`_emit` and stamped by the production `stamp_pending_ambiguity`) -> exit code 2 (`UsageError`), message present, no traceback. Pre-fix: exit 0 and `trades.entry_price == 1.0` (red).
  - D-RES-CLI-SINGLE: the same through `operator_alternative` (a `validator_rejected` pending row) -> same.
  - D-RES-WEB-MULTI / D-RES-WEB-SINGLE: `POST /reconcile/discrepancy/{id}/resolve` with the same payloads (request shape copied from `tests/web/test_22f_r2_04_tier2_wrote_web.py`) -> status 400, the message in the body, NOT 500. Pre-fix: 200/redirect and the column written (red).
  - D-RES-CLI-T3: a tier-2 `operator_truth` correction head on a trade-scoped discrepancy (`{"current_stop": X}`), then `swing journal discrepancy override-correction <head> --truth-value '{"current_stop": Y, "entry_price": 1.0}'` -> typed refusal, exit != 0 and != a traceback; the head's `superseded_by_correction_id` still NULL; no new correction row.
  - D-RES-ORDER: the multi-field payload in BOTH key orders (`{"current_stop":..,"entry_price":..}` and reversed), the single-field payload with `entry_price` SECOND (pre-fix the single-field path selects the first key and silently drops `entry_price`; post-fix refused), and the tier-3 payload in both orders -> refused identically, nothing written.
  - Existing pins: `tests/trades/test_cohort_provenance_reservation.py` and `tests/trades/test_22b_preconditions.py` filter by surface/member and stay green unchanged; any other manifest pin found by the suite is re-baselined under T10.
- **Commit:** `feat(trades): T6 -- D113 reserve trades.entry_price, typed and routed to sync-entry-price`.

### T7 -- the five root call sites (C-1 (B))
- **Green:** `_sync_entry_price_after_entry_fill_write(...)` (section 1) and the five calls R1-R5 at the end of each act (after its own correction row, its discrepancy flip and its trade_events row), passing the act's correction id.
- **Red tests** (each: production-shape trade + fill, the act driven through its real entry point, then a FRESH `run_schwab_reconciliation` whose A-5 rows for the trade are counted):
  - **D-R1-PIVOT -- the trade-30 shape (brief section 4, bullet 1).** Trade typed 240.47 with its entry fill 2 @ 240.47 (both from one value, as `record_entry` writes them), stop 202.50, managing. Run 1: `run_schwab_reconciliation` with one FILLED BUY order, `executions=[leg(price=240.70, quantity=2.0)]` (the `test_run_schwab_reconciliation_pivot.py:121-168` shape) -> the tier-1 corrects the fill. Post-fix: `trades.entry_price == 240.7`; the discrepancy carries TWO correction rows (fills/price auto; trades/entry_price auto, `auto_applied`, choice NULL); run 2 emits 0 A-5 rows for the trade. Pre-fix: `entry_price == 240.47`, ONE correction row, run 2 emits 1 row (`entry_fill_vwap 240.7`, `trades_entry_price 240.47`). **Verified red by RESTORING the pre-fix code, not by inspection:** after T7 is green, `git show 8eeed659:swing/trades/reconciliation_auto_correct.py > swing/trades/reconciliation_auto_correct.py`, run this one test, record the failure output (assertion + values) in the ledger, then `git checkout -- swing/trades/reconciliation_auto_correct.py` and re-run green. (`entry_price_sync.py` may stay; the restored file never calls it.)
  - D-R1-PUBLIC: the same act through the public `apply_tier1_correction` (the backfill Pass-1 entry point, `reconciliation_backfill.py:1299`) -> same three post-fix assertions.
  - D-R2 (C-1 (iv) + the D25 restore shape): after D-R1-PUBLIC, `apply_tier3_override(correction_id=<fill row>, operator_truth_value={"price": 240.47}, ...)` -> fill 240.47, `entry_price == 240.47`; a new sync row with `applied_by='operator'`, `operator_resolved_ambiguity`, `sync_entry_price`, `discrepancy_id == target.discrepancy_id`, `reconciliation_run_id == target.reconciliation_run_id`, pre 240.7 applied 240.47; fresh run emits 0. Pre-fix: entry_price stays 240.47 throughout (the mirror divergence appears at D-R1's step instead) -- red at the D-R1 step.
  - D-R3: `apply_tier2_resolution(choice_code="consolidate_using_operator_vwap", operator_custom_payload={"price": 240.70})` on a pending `multi_partial_vs_consolidated` discrepancy on the entry fill (emitted by the real pivot from a two-leg order, or stamped by `stamp_pending_ambiguity`) -> entry_price follows; fresh run 0 rows.
  - D-R4: `apply_tier2_resolution(choice_code="operator_truth", operator_custom_payload={"price": 240.70})` on a pending `unknown_schwab_subtype` discrepancy on the entry fill -> same.
  - D-R5-OP: `split_into_partials` (operator) of the typed entry fill (2 @ 240.47, entry_price 240.47) into 1 @ 240.60 + 1 @ 240.80 (same session as the entry date, so the entry-date coupling guard admits it) -> two entry fills, `(240.6 + 240.8) / 2 == 240.7` in float; `entry_price == 240.7`, `stored_rule == "raw_vwap"`; fresh run 0 rows; `current_avg_cost == 240.6` (L1 pinned). Pre-fix: entry_price 240.47 and the fresh run emits 1 row.
  - D-R5-AUTO: the multi-leg auto-redirect through the pivot (`test_pivot_loop_auto_redirect_dispatch.py` shape) on an ENTRY fill -> sync row `applied_by='auto'`, `auto_applied`; fresh run 0 rows.
  - D-EXITFILL-NOOP: a tier-1 on an EXIT fill's price -> no sync call reaches the writer (no `trades/entry_price` correction row; `entry_price` unchanged).
  - D-QTY-NOOP: a tier-2 `operator_truth` `{"quantity": 3.0}` on a SINGLE entry fill -> VWAP equals the price -> no sync row (the closure property, not a field roster).
  - D-SANDBOX (C-1 (iii)): `run_schwab_reconciliation(..., environment="sandbox")` on the trade-30 shape -> fill, `entry_price`, correction rows and A-5 rows all unchanged (zero correction rows).
  - D-C7-REPLAY: replay `apply_tier1_correction` for D-R1's discrepancy (terminal) -> `result.correction_id` is the FILL row (pre-C-7: the sync row, `existing[-1]`) -- this test is RED until T8 lands; T7 commits it marked `xfail(strict=True, reason="T8")`, T8 removes the mark.
- **Commit:** `feat(trades): T7 -- D113 the five entry-fill corrector paths call the one sync`.

### T8 -- the idempotent head (C-7 (A), (i), (iii))
- **Green:** `_idempotent_result_for(conn, discrepancy_id)`: read the discrepancy (`_select_discrepancy`), `target = _resolve_affected_target(disc)` (a `ValueError` there -> fallback); `heads = [c for c in existing if c.superseded_by_correction_id is None and (c.affected_table, c.affected_row_id) == target]`; return the last of `heads` in the existing order; if `heads` is empty -> `existing[-1]` (today's answer, C-7 (iii)). Docstring states the fallback and L9.
- **Red tests:** D-C7-REPLAY (un-xfail); D-C7-CHAIN: a tier-1 fill row superseded by a tier-3 row on the same discrepancy (plus their two sync rows) -> the tier-3 row; D-C7-FALLBACK: a `correct_entry_date` discrepancy (its row targets `trades`, the discrepancy targets the fill) -> `existing[-1]`, equal to the pre-change answer; D-C7-SPLIT (L9): a split discrepancy -> the anchor row (pre-change: the last insertion sentinel; this is the declared behaviour change, live incidence 0 splits).
- **Commit:** `fix(trades): T8 -- D113 idempotent replay returns the head that matches the discrepancy's own target`.

### T9 -- closure and exclusion pins (C-1 (i), (ii); C-6)
- **D-CLOSURE-STATIC:** an AST walk over every `swing/**/*.py`: collect every function that (a) calls `_recompute_aggregates`, `insert_fill_with_event` or `update_fill_datetime`, or (b) contains a string literal matching `(?i)\b(UPDATE\s+fills\b|DELETE\s+FROM\s+fills\b|INSERT\s+INTO\s+fills\b)`. Assert the set equals `SYNCED + EXCLUDED + PRIMITIVES (a disjoint union)` exactly, where SYNCED = the five R1-R5 functions; EXCLUDED = {`record_entry`, `record_exit`, `_correct_entry_date_inner`} each with its reason string; PRIMITIVES = {`insert_fill_with_event`, `_recompute_aggregates`, `update_fill_datetime`, `_update_journal_field`} (the repo/helper primitives the callers above wrap). A new fill writer anywhere reds this test until it is classified. (The census measured 8 recompute sites; the walk, not that number, is the instrument.)
- **D-EXCL-ENTRY (C-1 (ii)):** `record_entry` (production service, a minimal valid request) -> `trades.entry_price == fills.price` bit-equal, and the real emitter emits 0 rows -- "equal by construction (`entry.py:2439-2440`, `:2527-2536`)".
- **D-EXCL-EXIT:** `record_exit` on an open trade -> `_entry_fill_vwap` and `entry_price` identical before/after -- "an exit fill cannot move the entry VWAP".
- **D-EXCL-DATE:** `correct_entry_date` -> `_entry_fill_vwap` and `entry_price` identical before/after -- "a datetime move leaves the VWAP unchanged".
- **D-C6-STATIC (C-6 condition; C-5 (iv)):** the search, stated: (1) every string literal in `swing/**/*.py` matching `(?i)UPDATE\s+trades\b` (17 lines at `abbe6d6e` by `grep -rnE "UPDATE\s+trades\b" swing --include=*.py`, of which 2 are prose); (2) every f-string/`.format` whose text contains `UPDATE trades` and an interpolation (the interpolated-UPDATE shape, D36). Assert: (1) the only literal whose SET list contains `entry_price` is in `_sync_entry_price_inner`; (2) the interpolated sites are exactly {`_update_journal_field` (closed for `entry_price` by C-5), `update_trade_review_fields` (its clause list is literal and has no `entry_price`, asserted by reading the list)}; a new interpolated site reds. Also: `_update_journal_field`'s signature is unchanged from base (no bypass flag).
- **Commit:** `test(trades): T9 -- D113 closure, exclusion and single-writer pins`.

### T10 -- the full fast suite, re-baseline
- Run `python -m pytest -m "not slow" -q` (whole suite) BEFORE Reviewer A (recipe section 2). Every pre-existing test that fails because a tier-1/2/3 act on an entry fill now also moves `entry_price` and writes a second correction row is re-baselined: the ledger lists each (test id, old assertion, new assertion, the ruling that moves it -- C-1 (B), C-5 or C-7). **None is deleted, skipped, or weakened** to pass; a failure that is NOT explained by one of those three rulings is a defect and is fixed or STOPPED on. `ruff check swing/` clean.
- **Commit:** `test(trades): T10 -- D113 re-baseline pre-existing tests to the ruled behaviour`.

### T11 -- merge-gate artifacts (no commit of live data)
- **G1 (dry run on a COPY of live):** scratch dir `S` under the session scratchpad; `S/swing-data/swing.db` made by the sqlite3 backup API from `file:~/swing-data/swing.db?mode=ro` (plain `sqlite3`, never swing's `connect`; copy first, open the copy); `USERPROFILE=S HOME=S PYTHONPATH=. python -m swing.cli journal sync-entry-price 30 --dry-run` from the worktree (the editable install resolves MAIN; `PYTHONPATH=.` runs the worktree). Assert the run is the worktree's code (`python -c "import swing.trades.entry_price_sync"` under the same env succeeds; the module does not exist on main). Quote the full output in the ledger. Expected: entry fill 61 2 @ 240.7; `entry_price 240.47 -> 240.7`; seven rows WILL-RESOLVE (133, 134, 135, 137, 139, 142, 144), none STAYS-OPEN; apply command with `--discrepancy-id 144`. Delete `S` after.
- **G2 (C-7 (ii)):** on a second copy, a scratch script (not committed; its text and output quoted in the ledger) calls, for every `discrepancy_id` with at least one correction row, the base selector (the `8eeed659` body, copied verbatim into the script) and the new `_idempotent_result_for`, on the same read-only connection, and prints `equal <n> of <n>`. Any inequality STOPS the arc.

---

## 4. Discriminator roster and fixture rule

**Fixture rule (production INSERT shape).** Trades and fills: the raw INSERT column shape of `tests/trades/test_run_schwab_reconciliation_pivot.py::_seed_open_trade` / `test_fills_trades_consistency_20a.py::_seed_reviewed_trade` (they mirror the production columns), followed by `_recompute_aggregates`, with the trade-30 values read on live at round 0 (240.47 / 240.70 / 2 sh / stop 202.50 / managing / entry 2026-12-02); `record_entry` / `record_exit` / `correct_entry_date` where the test pins those writers. Discrepancies: ONLY through the real emitters (`run_schwab_reconciliation`, the pivot) and the production stamper (`stamp_pending_ambiguity`); never a hand-built discrepancy row, EXCEPT the legacy-representation row (D-C3-LEGACY), which is planted through the same `_emit` call the pre-0035 emitter made. A historical state that only the PRE-fix corrector could produce (a fill moved while `entry_price` stayed) is planted by a raw `UPDATE fills SET price` with a comment naming correction 46 as the live instance; that is the documented technique for a state the post-fix writers refuse to create. Non-finite fills: raw INSERT (`price > 0` admits `+inf`).

| Id | What it discriminates | Old (pre-fix / wrong branch) -> new |
|---|---|---|
| D-R1-PIVOT | brief 4.1, the trade-30 shape, restored-red | entry 240.47, 1 row, run-2 emits 1 -> entry 240.7, 2 rows, emits 0 |
| D-EXIT | brief 4.2, exactly the answered rows, unrelated untouched | no command -> 1 row, 3 resolved, stale + stop_mismatch open |
| D-NOFILL | brief 4.3, RD's precondition with its count | (no surface) -> `NoEntryFill`, "0 of 0", column unchanged |
| D-TWIN-AT | brief 4.4, at tolerance | (240.47, 240.475): diff 0.0049999999999954525 -> `NothingToDo`, emitter 0 |
| D-TWIN-OVER | brief 4.4, one tick (0.001) over | (240.47, 240.476): diff 0.006000000000000227 -> written 240.476, emitter 1 before / 0 after |
| D-TWIN-SRC | the single rounding authority | (10.0, 10.005): diff 0.005000000000000782 > 0.005 -> the emitter flags AND the sync writes; a `round()`/`Decimal` gate would refuse "nothing to do" while A-5 flags nightly (the absorbing state again) |
| D-ESCAPE | brief 4.5, every refusal a `ClickException` | no command -> exit 1, refusal text, no traceback, per refusal |
| D-DRY-BYTES | brief 4.6, dry run writes nothing | seven table dumps byte-equal; `data_version` unchanged |
| D-PRE | RD-2 / CHARC added | correction row alone -> 240.47 |
| D-C2-SINGLE | C-2 (B) vs (A) | stored 44.20000000000001 (A) -> 44.2; breakeven predicate False -> True |
| D-C2-MULTI | C-2 multi + C-8 pin | entry_price 10.1, current_avg_cost 10.0 |
| D-C3-LEGACY | C-3 both representations | legacy row classified as the new type |
| D-ANCHOR / D-DRY-CMD | C-4 | each refusal shape; printed command round-trips |
| D-NOTHING-OPEN | C-9 | refusal names open rows + resolve commands |
| D-RES-* | C-5 (i)-(iii) per surface | written (or 500) -> typed refusal, nothing written |
| D-R2 .. D-R5-AUTO, D-R1-PUBLIC | C-1 (B), (i), (iv) | divergence left -> emitter 0 per path |
| D-EXITFILL-NOOP, D-QTY-NOOP | the fire condition is a closure property | no sync row |
| D-SANDBOX | C-1 (iii) | zero writes under sandbox |
| D-C7-REPLAY / CHAIN / FALLBACK / SPLIT | C-7 | sync row -> fill row; chain head; fallback; anchor |
| D-CLOSURE-STATIC, D-EXCL-* | C-1 (i), (ii) | a new fill writer or an excluded writer that starts moving the VWAP reds |
| D-C6-STATIC | C-6, C-5 (iv) | a second `entry_price` writer or a bypass flag reds |
| D-RD3-REVIEWED / SUPERSEDE, D-DRY-R | RD-3 (a), (i), (ii) | realized R 2.0 -> 8.836065573770501 printed; review fields byte-equal; review_log pointer = sync id |
| D-RD4 | RD-4 | history rows byte-equal; seam text in the reason |
| D-RD2-FIG | RD-2 figures | 37.97 / 278.44 / 316.41 -> 38.20 / 278.90 / 317.10 printed |
| D-ROOT-NOOP | L8 | root gates return None, one WARNING each, nothing written |
| D-D73-a/b/c | brief: D73's interrupt rule | interrupt wins (a), unchanged (b), not caught by `except Exception` (c) |
| D-TX | caller-held tx | rejected, nothing written |
| D-ASCII | cp1252 stdout | every line encodes |
| D-SRC | single predicate | emitter routes through `_fills_trades_diverge` |

---

## 5. Declared limitations (each with its reason; listed in every review prompt; challenge invited)

- **L1 (C-8, CHARC-banked).** On a multi-fill trade, after a sync, `trades.entry_price` (the VWAP) and `trades.current_avg_cost` (the FIRST entry fill's price, `fills.py:216-220`) DISAGREE, by design of this arc. Readers of `entry_price`: the 36 files of census section 1a (R denominators, realized R, breakeven/advisory, charts, every "Entry" display, the TOS match). Readers of `current_avg_cost`: `metrics/capital.py` (heat, utilization), `metrics/maturity.py`, `trades/daily_management.py` (open-R P&L), `data/repos/daily_management.py`, `web/view_models/dashboard.py`, `trades/entry.py`, `trades/entry_date_correction.py`. Reason: changing `current_avg_cost` is a `swing/data` carve-out that moves open-R and heat. Live incidence: 0 multi-fill trades of 31; reachable only through `split_into_partials` of an entry fill. D-C2-MULTI and D-R5-OP pin the disagreement.
- **L2 (C-2 condition).** On a multi-fill trade the stored raw VWAP can sit 1 ULP off a round stop, so `advisory.py:68` (`current_stop < entry_price`) can fire a breakeven advisory forever on a stop set at the VWAP's printed value. Not fixed here; live incidence 0 multi-fill trades.
- **L3 (RD-1).** `entry_adverse_slippage_R` (`metrics/process.py:671-678`) reads 0 for a synced trade and measures nothing today (it already reads ~0 on all 28 cohort trades). The follow-on -- re-source "planned entry" from the fire's pivot or the latch mandate -- goes on CHARC's register, not into this arc. No read cites the number as slippage until then.
- **L4 (RD-4).** Persisted `daily_management_records` are left as history. A synced trade's persisted open-R / MFE / MAE series shows a one-step discontinuity at the seam; the pre-seam `open_R_effective` on trade 30 mixes two bases (P&L on average cost, budget on the typed price). The correction reason names the seam date and the typed-basis row count. Every snapshot after the sync is wholly on the new basis because `open_MFE_R_to_date` is recomputed over the whole window from the row's current `entry_price` (RD's read at the writer).
- **L5 (RD-3 (ii)).** Operator-entered review fields (grades, `realized_R_if_plan_followed`, the mistake-cost fields) stay as entered; they were given on the old basis. A synced reviewed trade's realized R moves under grades given on the typed basis.
- **L6 (RD-2).** From the sync on, every R of a synced trade (open, realized, MFE/MAE, the +1R/+2R prices) is on `(VWAP - initial_stop)`. The prior basis is recoverable only from the correction row's pre-image and the entry `trade_events` payload; there is no planned-entry column (RD-2 (b) refused, it would be schema).
- **L7 (D73 scope).** The new outer carries the D73 shape. The shared `_rollback_or_raise_discard` (the tier-1/2/3 outers) keeps its pre-D73 shape: an interrupt plus a failing rollback in the ROOT path surfaces as the cleanup error. Reason: the D73 sweep is a register item across 13 helper copies; editing the shared helper here would change three shipped outers outside the arc.
- **L8 (root gates).** In root mode the voided / no-entry-fill / non-finite gates are a logged WARNING no-op, not a refusal: a refusal would roll back the act's own fill correction. Reachability after an entry-fill write: no-entry-fill is unreachable (the act just wrote one); non-finite is schema-admitted for `+inf` (`CHECK (price > 0)`) and service-prevented at the fill writers (D86's refusal set); a fill correction on a voided trade is reachable and leaves `entry_price` as it was (the void is the disposition; A-5 skips voided trades). Live incidence: 0 of each.
- **L9 (C-7 on splits).** On a `split_into_partials` discrepancy the idempotent replay now returns the ANCHOR row (the row the original call returned) instead of the last insertion sentinel. Live incidence: 0 splits. On a `correct_entry_date` discrepancy the target matches no row, so the answer is unchanged (the fallback).
- **L10.** A hand-written SQL edit of `trades.entry_price` is not closed; nothing can close it.
- **L11.** On a closed trade, R1/R2 already point `review_log.superseded_by_correction_id` at the fill correction (step 9); the sync then points the same rows at the sync row. Both rows cite the same discrepancy; the pointer names the row that moved the R basis.
- **L12.** A synced act leaves two correction rows on its discrepancy and in its run (the fill row and the sync row). Consumers that list corrections by discrepancy or by run show both; `tier1_applied_count` is unchanged (it counts acts).
- **L13.** The exit's `trade_events` row uses `event_type='reconciliation_auto_correct'` for an operator act: the only member of the live CHECK enum that fits; naming debt, the `correct_entry_date` precedent (`entry_date_correction.py:1572-1577`). Widening the enum is schema.
- **L14 (D48 scope).** The early whole-payload refusal at the single-field and tier-3 heads covers the NEW member only. The seven pre-existing reserved members keep their current position (on the single-field path a non-first reserved key is silently dropped today, not written). Reason: moving them is a behaviour change to shipped paths outside this arc; D48 is the register's.
- **L15 (encoding of C-4 within C-3, challenge invited).** The anchor named by `--discrepancy-id` must be a divergence row that THIS write ANSWERS. A stale row (other fill set or other VWAP) cannot anchor, because a correction row citing a finding it does not answer would leave its own cited finding open. The stale row's exit is `discrepancy resolve`, named in the output.
- **L16 (RD noted).** The research scripts `research/studies/2026-12-11-monthly-read-6/live6.py`, `read6.py` and `research/parity/fetcher.py` read `trades.entry_price` directly and read the new basis after a sync; they are not edited.
- **L17 (RD-3 (iii)).** Under C-1 (B) an automatic tier-1 on a closed or reviewed trade's entry fill moves that cohort trade's R with no operator act; the correction row is the record and RD's read rule names it. Live incidence today: 0.

---

## 6. Process, merge gate, witness

**Executing.** Cells yield after every two or three tasks and at each review-round gate (recipe 5A, the 400K rule). Full fast suite before Reviewer A (T10) and again on the final head. Reviewer A runs the `strong` tier on the executing diff to convergence, with repo read access (the stdin bundle carries the diff plus `reconciliation_auto_correct.py`, `schwab_reconciliation.py:640-780`, `swing/data/repos/fills.py`, `entry_price_sync.py`, the new CLI command; the prompt carries section 5 verbatim and the envelope). Rounds persisted under `~/swing-data/review-transcripts/d113/exec-r<N>/`. Reviewer B is the orchestrator's (brief section 5: REQUIRED, its prompt naming `reconciliation_auto_correct.py`, `schwab_reconciliation.py`, the fills repo, the new command).

**Merge gate (CHARC's, brief section 5):** (1) the B transcript path and verdict in the merge request; (2) the full fast suite on the MERGED head, its summary line and the head sha; (3) G1 -- the dry run executed on a COPY of live (scratch `USERPROFILE` and `HOME`, the copy deleted after) with its output quoted; plus G2 (C-7 (ii)) quoted with its count. The branch's SHAs are cited by the ledger, so it merges `--no-ff` (recipe section 1).

**Witness, with the operator, one step per message (brief section 5; no hand edit at any point; the seven rows stay open until step 3):**
1. Dry run on live for trade 30: `swing journal sync-entry-price 30 --dry-run`. Expected as G1.
2. Apply: `swing journal sync-entry-price 30 --discrepancy-id 144 --reason "<operator's words>"`. RD reads, live `mode=ro`: `trades.entry_price` against the entry-fill VWAP; the correction row with pre-image 240.47; the seven rows' resolution.
3. The next reconciliation run (nightly, or manual `swing schwab fetch --orders`) emits no divergence row for trade 30; its run id quoted. Post-nightly by construction.
