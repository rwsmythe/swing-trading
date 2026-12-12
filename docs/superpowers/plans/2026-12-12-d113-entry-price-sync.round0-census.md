# D113 round 0 -- premise + fork census (no plan, no code, no Codex)

**Arc:** D113, `trades.entry_price` follows the entry fills, with an exit for the operator.
**Brief:** `docs/phase22-d113-entry-price-sync-commissioning-brief.md` (CHARC). Rules read from MAIN at `8eeed659`; worktree `.worktrees/d113`, branch `d113-entry-price`, base `8eeed659`.
**Live reads:** plain `sqlite3`, `file:~/swing-data/swing.db?mode=ro`, never swing's `connect`. Live schema version: `schema_version` = 43.
**Code reads:** every file:line below was read at `8eeed659` in this worktree.
**Schema:** no item below needs a schema change under any RECOMMENDED branch. One NON-recommended branch would (RD-2 (b)); it is marked STOP.

---

## 0. The brief's premises, each re-read at its source

| # | Premise (brief) | Verdict | Evidence |
|---|---|---|---|
| P1 | Trade 30 SN: `entry_price` 240.47, `current_avg_cost` 240.70; correction 46 = `(fills, row 61, price, pre 240.47, auto)` and nothing else | **CONFIRMED** | live: trade 30 `(SN, managing, 2026-12-02, 240.47, 240.7, 2 sh, stop 202.5)`; fill 61 `(entry, 2.0 @ 240.7, reconciled_discrepancy_resolved, operator_typed)`; correction 46 `(auto_applied, fills/61, price, {"price": 240.47} -> {"price": 240.7}, auto, run 165, not superseded)`; no other correction touches trade 30 or fill 61 |
| P2 | Every other trade from 19 on has the two equal | **CONFIRMED, and stronger** | all 30 other trades (ids 1-31, not only 19+) have `abs(VWAP - entry_price) <= 0.005`. Four are not BIT-equal: trades 8, 17, 24, 26 differ by 1 ULP (see C-2) |
| P3 | A-5 emitter `_emit_fills_trades_consistency` raises a material divergence row every night | **CONFIRMED** | `swing/trades/schwab_reconciliation.py:699-778`; `material_to_review = 1` on all seven live rows; it is called at `:2173`, BEFORE the tier-1 pivot at `:2802` (so the night tier-1 fires, A-5 cannot yet see it: correction 46 at run 165, first divergence row at run 166) |
| P4 | Those rows are classify-skipped by design | **CONFIRMED** | predicate `_is_internal_consistency_diagnostic` `schwab_reconciliation.py:660-684`, keyed on the discriminator, consumed at `:1189` (pivot), `reconciliation_backfill.py:1577-1579`, `entry_date_correction.py:558-560` |
| P5 | `swing journal discrepancy resolve` closes a row and writes nothing | **CONFIRMED** | `swing/trades/reconciliation.py:647` `resolve_discrepancy`: its only UPDATE is the discrepancy row |
| P6 | RD counts seven unresolved rows for trade 30 | **CONFIRMED** | ids 133, 134, 135, 137, 139, 142, 144 (runs 166-172) -- see section 4 |
| P7 | `reconciliation_auto_correct.py` builds `UPDATE trades SET {field}` against a PRAGMA allowlist | **CONFIRMED** | `_update_journal_field` `:2283-2363` (SQL at `:2350`); allowlist `_assert_real_column_name` `:433-477` |
| P8 | `(trades, entry_price)` is not in `_RESERVED_JOURNAL_FIELDS` | **CONFIRMED** | the dict is `reconciliation_auto_correct.py:228-252`, 9 members, none is `entry_price` |
| P9 | "A writer exists but no operator path reaches it" | **WRONG in part** | No path reaches it FROM a divergence row: those rows are never `pending_ambiguity_resolution`, and tier-2 refuses anything else (`:1759-1764`). But the generic path IS operator-reachable by BORROWING any other trade-scoped pending discrepancy (one with `trade_id` and no `fill_id`): `_resolve_affected_target` `:2213-2236` maps it to `trades`; the `operator_truth` multi-field handler `:2911-3048` writes any key; `validate_trade_correction` (`reconciliation_validators.py:171-211`) checks only `current_stop` and `state`. That write would carry a free-typed value, cite an unrelated discrepancy and resolve no divergence row. Live: 0 of 50 correction rows have ever written `trades.entry_price`; trade 30 has no pending trade-scoped discrepancy today. See C-5 |
| P10 | `_entry_fill_vwap` and `_FILLS_TRADES_DISPLAY_TOLERANCE` are the single source | **CONFIRMED (location)**, with two notes | `_entry_fill_vwap` `schwab_reconciliation.py:687-696` (`sum(p*q)/sum(q)` over `action == 'entry'`, `(None, [])` on none or zero qty); `_FILLS_TRADES_DISPLAY_TOLERANCE = 0.005` at `:657`. Note 1: a second identical VWAP exists at `swing/metrics/process.py:161-170` (`_compute_vwap_entry`); same math, a different module. Note 2: `schwab_reconciliation.py:66` imports `_apply_tier1_correction_inner` from `reconciliation_auto_correct` at module top, so the reverse import must be function-local (precedent: `entry_date_correction.py:982` imports `_PRICE_TOLERANCE_DEFAULT` locally) |
| P11 | The tier-1 path runs inside its own savepoint | **CONFIRMED, two callers** | pivot: `SAVEPOINT` `schwab_reconciliation.py:1193`, then `_apply_tier1_correction_inner` `:1221`; backfill Pass 1: the PUBLIC outer `apply_tier1_correction` (own `BEGIN IMMEDIATE`) `reconciliation_backfill.py:1299`. Both reach the inner, so a seam inside the inner covers both |
| P12 | Sandbox: tier-1 inherits a short-circuit | **CONFIRMED** | `_apply_tier1_correction_inner` returns before any write under `environment == 'sandbox'` (`:1431-1445`) |
| P13 | Transaction discipline "as the file already has it" | **CONFIRMED** | outer rejects a caller-held tx and owns `BEGIN IMMEDIATE` (`:777-798`); the S-D39 helper is `_rollback_or_raise_discard` `:61-82`; the operator-surface precedent is `correct_entry_date` `entry_date_correction.py:1348-1396` |
| P14 | The 31-file grep | **NOT REPRODUCED** (lower bound anyway) | `grep -rln "\.entry_price\b" swing` returns **41** at `8eeed659` (32 of them `.py`); the token appears in **64** files under `swing/` (incl. migrations). The family is re-derived by READ in section 1 |
| P15 | The typed value stays recoverable from the correction pre-image and the entry `trade_events` payload | **CONFIRMED for trade 30** | `trade_events` 241 `event_type='entry'` payload `"entry_price": 240.47` (written by `insert_trade_with_event` `swing/data/repos/trades.py:615-629`); correction 46 pre-image 240.47 is the FILL's, equal to the typed value by construction (P16) |
| P16 | (kept fact) `record_entry` writes the trade row and the first fill from ONE value | **CONFIRMED** | `swing/trades/entry.py:2439-2440` `Trade(entry_price=req.entry_price)` and `:2527-2536` `Fill(price=req.entry_price)` in the same transaction |

**Schema shape the operation needs, read on live (no change needed):**
- `reconciliation_corrections` (live DDL): `discrepancy_id INTEGER NOT NULL`, `reconciliation_run_id INTEGER NOT NULL`; `affected_table IN ('fills','trades','cash_movements','account_equity_snapshots')`; `correction_action IN ('auto_applied','operator_resolved_ambiguity','operator_overridden')`; `applied_by IN ('auto','operator')`. Barriers: `trg_rc_no_delete`, `trg_rc_no_replace`, `trg_rc_immutable` (only `correction_set_id` and `superseded_by_correction_id` may go NULL to a value). **Consequence: every correction row MUST cite an existing discrepancy and run** (drives C-4).
- `reconciliation_discrepancies`: the UPDATE set that `trg_rd_immutable` permits is `resolution, resolution_reason, resolved_at, resolved_by, ambiguity_kind, mistake_tag_assigned, material_to_review`. `resolution = 'journal_corrected'` is legal with `ambiguity_kind IS NULL` (the table CHECK); `ReconciliationDiscrepancy.__post_init__` requires a non-empty `resolution_reason` for it (`swing/data/models.py:1426-1434`).
- `trade_events.event_type = 'reconciliation_auto_correct'` exists and is what `correct_entry_date` already uses for an operator action (`entry_date_correction.py:1572-1587`, naming debt recorded there).
- Lifecycle pairs, service-enforced (`models.py:1466-1495`): tier-1 = `auto_applied` + `auto` + choice NULL + operator_truth NULL; an operator resolution = `operator_resolved_ambiguity` + a NON-NULL choice. Precedent for an operator surface that is not a menu choice: `CORRECTION_CHOICE = "correct_entry_date"` (`entry_date_correction.py:130-152`).

---

## 1. Census item 1 -- every reader of `trades.entry_price` under `swing/`

**Method.** `grep -rn entry_price swing --include=*.py --include=*.j2` (325 `.py` lines outside migrations, plus templates), EVERY line read and classified. Dynamic SQL (D36): the trade row reaches Python only through `_trade_select_cols` + `_row_to_trade` (`swing/data/repos/trades.py:715-760`, mapper `:831-855`), so every consumer then reads the `.entry_price` ATTRIBUTE, which the token grep sees at the read site. A search for generic consumers of the whole row (`SELECT * FROM trades`, `t.*`, `asdict(trade|t)`, `vars(trade)`, `getattr(trade, <name>)`) found none. Raw-SQL readers of the column: `latches/reader.py:148`, `metrics/capital.py:374,392`, `metrics/maturity.py:174`, `journal/tos_import.py:1333`. **Bound:** this is the closed set of READ SITES; a value read once and passed on under another name (e.g. `open_price`) is counted at its read site.

**Trade 30 figures used below** (live): typed 240.47, position (entry-fill VWAP) 240.70, initial stop 202.50, 2 shares, latest snapshot close 241.23 (2026-12-11). Risk per share: typed 37.97 -> position 38.20. Planned risk dollars: 75.94 -> 76.40.

### 1a. Readers that want the POSITION's price (36 files)

"Wants position" means the read computes P&L, R against executed cost, a breakeven or zone test on what was actually paid, or displays "Entry".

| Reader (file:line) | What it does | Trade 30 today (typed) -> after sync |
|---|---|---|
| `cli.py:124-131` | realized P&L + R per exit fill (`_ExitShape`) | open trade: no exit fills, nothing shown |
| `cli.py:1739` | `swing trade list` Entry column | $240.47 -> $240.70 |
| `cli.py:1926` (via `journal/analyze.py:308`) | `journal analyze` "Entry: @" line | $240.47 -> $240.70 |
| `data/repos/review_log.py:98,102` | R per fill for cadence reviews | closed trades only; trade 30 not yet |
| `data/repos/trades.py:1212-1232`, `:1497,1507` | r-multiple helper + its callers | closed only |
| `journal/analyze.py:237,241` | realized R per fill | closed only |
| `journal/analyze.py:296` | `pct_above_pivot` (how extended the entry was) | uses typed 240.47 -> executed 240.70 |
| `journal/stats.py:68,72` | realized R | closed only |
| `journal/tos_import.py:977-1000` | TOS OPEN fill vs `trades.entry_price`, tolerance 0.01 (`:786`) -> `entry_price_mismatch` | a TOS statement for SN would show 240.70 vs 240.47 -> a FALSE mismatch; after: match |
| `journal/tos_import.py:1333` | historical closed-trade match | closed only |
| `latches/reader.py:148,184` -> `latches/service.py:256,263-280` | `_price_in_executable_zone`: could a fill at this price have come from the latch mandate | judged at 240.47 -> at 240.70 (the price the broker filled) |
| `metrics/capital.py:374,392`; `metrics/maturity.py:174-187` | `COALESCE(current_avg_cost, entry_price)` | fallback never taken: `current_avg_cost` non-NULL on 31/31 trades. Unaffected |
| `metrics/process.py:249` | risk per share -> realized-R denominator | closed cohort only |
| `metrics/process_grade_trend.py:288,298` | rps + per-fill R | closed only |
| `metrics/tier.py:172` | rps | closed only |
| `pipeline/runner.py:177` | nightly equity realized P&L per exit fill | closed only |
| `pipeline/runner.py:3491` | chart target: `entry_price` as the open position's pivot proxy | 240.47 -> 240.70 |
| `recommendations/hypothesis.py:96,100` | realized R | closed only |
| `rendering/briefing.py:154-161`; `rendering/briefing_md.py:61`; `rendering/templates/briefing.html.j2:79` | Last fallback, R so far, unrealized $, Entry column | at close 241.23: R so far 0.0200 -> 0.0139; unrealized $1.52 -> $1.06; Entry $240.47 -> $240.70 |
| `trades/advisory.py:68,72` | breakeven: fires while `current_stop < entry_price`; message names the price | "Move stop to breakeven ($240.47)" -> ($240.70) |
| `trades/advisory.py:215,249,263` | "close > entry" | compared to 240.47 -> 240.70 |
| `trades/daily_management.py:568,573` | MFE/MAE R anchor; planned risk budget. **PERSISTED** per snapshot (section 5) | 13 persisted rows on the typed basis; the 2026-12-11 `open_R_effective` 0.01396 = (241.23 - 240.70) x 2 / 75.94 MIXES the two bases (P&L on avg cost, budget on typed). After: 0.01387, one basis |
| `trades/daily_management.py:579,591,647` | avg-cost fallback | never taken (avg cost non-NULL) |
| `trades/equity.py:62-70,88,160-163` | R multiple, open risk to stop, realized | open risk 2 x (240.47 - 202.5) = $75.94 -> $76.40 |
| `trades/exit.py:656,661` | R on the exit's RETURN value (not persisted) | at exit time |
| `trades/review_auto_fill.py:105-113,126-207` | MFE/MAE % pre-filled into the review form | at review time |
| `trades/schwab_reconciliation.py:717-776` | the A-5 emitter (the predicate itself) | emits nightly -> stops |
| `web/charts.py:695-698,787` | target line + risk zone from entry | drawn at 240.47 -> 240.70 |
| `web/routes/recommendations.py:119,122` | realized R | closed only |
| `web/view_models/dashboard.py:1542` | unrealized $ | (live - 240.47) x 2 -> (live - 240.70) x 2 |
| `web/view_models/dashboard.py:1694-1697` | live open-R planned budget | $75.94 -> $76.40 |
| `web/view_models/journal.py:127,130,352` | realized R; `open_price` display | Entry shown $240.47 -> $240.70 |
| `web/view_models/metrics/hypothesis_progress_card.py:310,410` | per-trade net P&L / R | closed only |
| `web/view_models/trades.py:112,115` | realized R | closed only |
| `web/view_models/trades.py:1352` | exit form price fallback when no live quote | 240.47 -> 240.70 |
| `web/view_models/trades.py:1464` | total risk dollars at open | $75.94 -> $76.40 |
| templates `trades/detail.html.j2:71`, `partials/open_positions_row.html.j2:42`, `partials/review_form.html.j2:27`, `review.html.j2:5`, `reviews_pending.html.j2:13`, `cadence_complete.html.j2:17` | display "Entry" | $240.47 -> $240.70 |

A pattern the census exposes: **two P&L conventions coexist today.** `metrics/process.py:173-200` computes P&L from the FILLS (`entry_cost = sum(fill.price x qty)`), while `cli.py`, `review_log.py`, `analyze.py`, `stats.py`, `equity.py`, `runner.py`, `hypothesis.py` and the web VMs compute `(exit - trades.entry_price) x qty`. On every trade where the two prices agree (30 of 31) the conventions agree; on trade 30 they disagree by $0.23/share. The sync makes them agree again.

### 1b. A reader that NEEDS the typed value -- RD fork

- **`swing/metrics/process.py:671-678`, `entry_adverse_slippage_R = (vwap_entry - trades.entry_price) / risk_per_share`**, commented "planned_entry". After a sync it is 0 BY CONSTRUCTION for the synced trade. Measured on live: it is ALREADY identically ~0 on all 28 reviewed (cohort) trades, because `record_entry` writes both prices from one value (P16). Its only possible non-zero input is a trade whose entry fill a corrector moved, so today it measures CORRECTOR deltas, not slippage against a plan. Trade 30, if closed today: +0.0061R (0.23 / 37.97). -> **RD-1**.
- **The R unit itself.** Every R in 1a divides by `(entry_price - initial_stop)`. A code comment calls this the "Phase 7 pre-trade-locked derivation" (`dashboard.py:1688`). RD's ruling moves it with the position; the consequence is stated for confirmation -> **RD-2**.

### 1c. Not readers of the column (classified, excluded from the 36)

Model field `data/models.py:302`; SELECT/mapper `data/repos/trades.py:160-234,831-855`; the entry payload WRITE `data/repos/trades.py:618`; required-field list `trades/state.py:27`; entry request/form values `trades/entry.py:572-1319,2440,2536`, `web/routes/trades.py` (all 49 hits are form/request), `web/view_models/trades.py:228-993` (entry-form VM), `trades/entry_auto_fill.py` (form pre-fill result), `trades/latched_origin.py:2900-2926` (the REQUEST's price); `latches/models.py:183` (field); `trades/cohort_provenance_correction.py:2054-2128` (builds from the FILL, deliberately not the trade row); `trades/reconciliation_render.py:327-338` and `web/view_models/reconcile.py:557-567` (read the DISCREPANCY's JSON, not the column); `trades/exit_auto_fill.py:1859` (a dict); `trades/derived_metrics.py` (pure function params); `recommendations/sizing.py:5`, `data/repos/fills.py:206`, `data/db.py`, `trades/entry_date_correction.py`, the classifier and `reconciliation.py` (type label `entry_price_mismatch` or comments).

**Outside `swing/` (not in the brief's scope, named for RD):** `research/studies/2026-12-11-monthly-read-6/live6.py:10` and `read6.py:206-213` select `trades.entry_price` directly; `research/parity/fetcher.py:92,96` reads it for R. RD's own reads.

---

## 2. Census item 2 -- every writer of an entry fill's price

**Method.** Every statement that can change `fills.price` or the SET of entry fills: `INSERT INTO fills` (two statements, both in `insert_fill_with_event` `fills.py:58-93`), `UPDATE fills SET <dynamic>` (only `_update_journal_field` `reconciliation_auto_correct.py:2348`), `DELETE FROM fills` (only `:3257`). Then every caller of each, by grep and read.

| Writer | Entry fill price? | Can it create the divergent pair? | Live incidence | `_recompute_aggregates` after? |
|---|---|---|---|---|
| `record_entry` -> `insert_fill_with_event` (`entry.py:2527`) | yes, first fill | **No**: both columns written from `req.entry_price` (P16) | 31 trades | yes `fills.py:121` |
| entry auto-fill (`entry_auto_fill.py:430`) | n/a | **No**: it pre-fills the FORM; `record_entry` then writes both columns from the one submitted value | -- | -- |
| `record_exit` -> `insert_fill_with_event` (`exit.py:594`) | no (exit/trim/stop) | No: entry VWAP unchanged | -- | yes |
| **tier-1** `_apply_tier1_correction_inner` step 5 (`:1551`) | yes | **Yes** (the D113 instance) | 6 entry-fill price rows on 5 trades: corr 1, 2 (fill 9, trade 7), 5 (fill 15, trade 9), 28 (fill 17, trade 10), 30 (fill 28, trade 16), 46 (fill 61, trade 30) | yes `:1558` |
| **tier-3** `_apply_tier3_override_inner` (`:1816-2049`) | yes | **Yes, and NOT in the brief's list** | 5 entry-fill overrides: corr 3, 4 (fill 9), 6 (fill 15), 35 (fill 17), 36 (fill 28) -- every one RESTORED the typed price over a tier-1 | yes `:2003` |
| tier-2 single-field (`:2764-2908`; `consolidate_using_operator_vwap`, `operator_alternative`) | yes | Yes | 0 | yes `:2838` |
| tier-2 multi-field (`:2911-3048`; `operator_truth`, `pick_schwab_record_N`) | yes | Yes | 0 price writes (the 23 `fill_match` rows are audit-only: `acknowledge` / `mark_unmatched`) | yes `:2976` |
| tier-2 `split_into_partials` (`:3097`; DELETE `:3257`, partial INSERTs `:3325`), incl. the multi-leg auto-redirect (pivot `schwab_reconciliation.py:1350`, backfill `reconciliation_backfill.py:931`) | yes, replaces the fill | Yes: the partials' VWAP need not equal the typed price | 0 splits | yes `:3258` and per insert |
| `correct_entry_date` (`entry_date_correction.py:1464`) | datetime only | No: VWAP is order-independent | 1 | yes `:1482` |
| TOS import (`journal/tos_import.py`) | -- | **Not a writer**: no INSERT/UPDATE in the module (the brief listed it as one); it READS `trades.entry_price` (section 1a) | -- | -- |
| "fill_match" | -- | **Not a writer**: a discrepancy `field_name` label; its handlers are the tier-2 rows above | -- | -- |

**The historical shape that decides the seam:** of the 5 trades whose entry fill a tier-1 moved, **4 were overridden back to the typed price by tier-3** (trades 7, 9, 10, 16; the D25 corrector saga). Only trade 30 stands. A root fix wired into tier-1 alone would, in exactly that 4-of-5 shape, sync `entry_price` to the wrong tier-1 value, and the tier-3 restore of the FILL would then create the mirror divergence (fill typed, column wrong). -> **C-1**.

**`_recompute_aggregates` as the seam -- the brief's two conditions, measured:**
1. "The one place every fill writer passes through": **MET.** Every fill mutation in `swing/` is followed by it (8 sites: `fills.py:121`; `reconciliation_auto_correct.py:1558, 2003, 2838, 2976, 3258`; split inserts via `:121`; `entry_date_correction.py:1482`).
2. "No caller relies on `entry_price` staying typed": **MET, conditional.** None of the 8 callers reads `entry_price` after the call. But `record_entry` calls it the moment the trade row exists, and a single-fill VWAP is not bit-equal to the price on 4 of 31 live trades (C-2), so an UNGATED write would rewrite a fresh trade's typed price to ULP noise. Holds only behind the A-5 tolerance gate.
3. **But it cannot meet the brief's form (b):** `reconciliation_corrections.discrepancy_id` and `reconciliation_run_id` are NOT NULL, and `_recompute_aggregates(conn, trade_id)` has neither, so a write there is SILENT (no correction row). Making it audited means threading discrepancy and run through 8 call sites, including `record_entry`, which has no discrepancy at all.

---

## 3. Census item 3 -- multi-fill entries

- **Live:** 0 trades with more than one entry fill (31 of 31 have exactly one). There is no scale-in path: the only `insert_fill_with_event` callers are `record_entry` (a NEW trade), `record_exit` (non-entry) and the split handler. **A second entry fill arises ONLY from `split_into_partials` of an entry fill.**
- **VWAP:** `_entry_fill_vwap` = `sum(p_i x q_i) / sum(q_i)` over `action == 'entry'`. A partial correction of fill i moves it by `delta_p_i x q_i / sum(q)`. The sync writes the new VWAP; the A-5 predicate is false afterwards whatever i was.
- **A kept claim that breaks:** `_recompute_aggregates` sets `current_avg_cost` to the FIRST entry fill's price, not the VWAP (`fills.py:216-220`, docstring `:206` "V1: current_avg_cost == entry_price (single entry-fill per trade)"). Its mechanic is "one entry fill per trade". On a split entry, after a sync, `entry_price` = VWAP != `current_avg_cost` = first partial, and open-R / heat (which use `current_avg_cost`) disagree with R's denominator. -> **C-8**.
- **Stale evidence:** a divergence row records `entry_fill_vwap` and `entry_fill_ids` as of ITS run. After a split or a second correction, an older row can name a different fill set or VWAP from the one the sync writes. -> **C-3**.

---

## 4. Census item 4 -- the historical rows, live, by trade

Query: `discrepancy_type = 'fills_trades_price_divergence' OR actual_value_json LIKE '%internal_consistency%'`, grouped by type, resolution, trade.

| Trade | Type | Resolution | Rows | ids | runs | Evidence (identical on all 7) |
|---|---|---|---|---|---|---|
| 30 (SN) | `fills_trades_price_divergence` | `unresolved` | **7** | 133, 134, 135, 137, 139, 142, 144 | 166-172 | expected `{"price": 240.47, "trades_entry_price": 240.47}`; actual `{"entry_fill_ids": [61], "entry_fill_vwap": 240.7, "internal_consistency": "fills_vs_trades", "price": 240.7, "trades_entry_price": 240.47}`; `fill_id` NULL, `ambiguity_kind` NULL, all material |

**No trade other than 30. No legacy `entry_price_mismatch` + discriminator rows exist (0)**, and no resolved divergence rows either (every row ever emitted with the discriminator is one of these seven). Totals on live: 133 discrepancy rows, 7 of this kind.

---

## 5. Census item 5 -- closed and reviewed trades; stored derived values

- **Population (live):** 28 `reviewed`, 0 `closed`, 3 `managing` (29, 30, 31). Divergent closed/reviewed trades: **0**. The A-5 emitter iterates open AND closed/reviewed trades (`schwab_reconciliation.py:715`, `list_open_trades + list_closed_trades`) and skips voided ones (`:713-721`; live voided: trade 11).
- **The emitter reaches closed and reviewed trades, so a refusal there leaves those states without an exit:** a divergent reviewed trade would be re-flagged every night with nothing the operator can do (the composed absorbing state again, on the population where the six-week D25 divergence actually lived). -> **RD-3**.
- **Stored values derived from `entry_price`** (method: every table with a persisted R/price field, plus the readers in section 1 that write):
  1. `daily_management_records` -- `open_MFE_R_to_date`, `open_MAE_R_to_date` (anchor `entry_price`, rps from it) and `open_R_effective` (budget from it), persisted per snapshot (`daily_management.py:564-582`). Trade 30: **13 rows** on the typed basis. Snapshots are append-only history with an `is_superseded` mechanism; recomputing needs an OHLCV fetch. -> **RD-4**.
  2. `review_log` frozen cadence aggregates (`net_R_effective`, `expectancy_R_effective`, `win_rate`, ...), 103 completed rows on live. Tier-1 already marks the covering rows superseded when it corrects a closed trade's fill (`_supersede_review_log_for_trade_close` `reconciliation_auto_correct.py:2407-2441`, called at step 9 `:1600-1605`; a no-op for an open trade). The same helper is available to the sync.
  3. `trades` review fields (`realized_R_if_plan_followed`, mistake-cost fields, grades): OPERATOR-ENTERED at review, not re-derived by any code. They stay as entered.
  4. `trade_events` 'entry' payload: the typed snapshot, KEPT (it is RD's recoverability source, P15).
  5. Not affected: latch intents store mandate and operator order prices, not `entry_price` (`0033:302-334`); `provenance_corrections` builds from the fill (`cohort_provenance_correction.py:2053-2058`).

---

## 6. Kept claims (what the plan will carry forward unchanged), each with its mechanic and surface

| Kept claim | Mechanic | Surface measured on |
|---|---|---|
| A new trade's two prices are equal | `record_entry` writes both from `req.entry_price` in one tx (P16) | code read + live (31/31 within tolerance) |
| The A-5 predicate is `abs(VWAP - entry_price) <= 0.005` in Python | `schwab_reconciliation.py:726` | code read |
| The sync needs no schema change | the live DDL in section 0 admits the row shapes | live `sqlite_master` |
| Tier-1's sandbox short-circuit covers the sync | inner returns before any write `:1431-1445` | code read |
| `reconciliation_corrections` is append-only | `trg_rc_no_delete` / `_no_replace` / `_immutable` | live DDL |
| Divergence rows can be resolved without a schema change | `trg_rd_immutable`'s permitted set includes `resolution*`, `resolved_*` | live DDL |
| A refusal reaching the CLI as `ClickException` needs a `ValueError` subclass | the CLI boundary discipline; `ReservedJournalFieldError` is a bare `Exception` and escapes both handlers (`:133-160`) | code read |

---

## RULING PACKET (one packet; each item has ONE ruler; answer with a letter)

**RD-1 (RD) -- `entry_adverse_slippage_R` (`metrics/process.py:671-678`) needs the typed value.**
- (a) Accept: the metric reads 0 for a synced trade; declare it, and register a follow-on to re-source "planned entry" (latch mandate or watchlist target). Cost: none on live today (it already reads ~0 on all 28 cohort trades); the metric stays vacuous until the follow-on.
- (b) Re-source it in this arc from the correction pre-image / entry `trade_events` payload. Cost: a `swing/metrics` change plus a typed-entry accessor; scope growth; and the typed value is the operator's RECORDED fill, not a plan, so the metric would still not measure slippage against a plan.
- (c) Block the sync until the metric is re-sourced. Cost: trade 30 stays in the absorbing state.
- **Recommend (a).**

**RD-2 (RD) -- the R unit moves with the position.** After a sync, every R denominator for that trade becomes `(VWAP - initial_stop)`; trade 30: 37.97 -> 38.20 per share, $75.94 -> $76.40 planned risk.
- (a) Confirm: R follows the position. This also makes P&L and R agree with the fills-based P&L in `metrics/process.py`.
- (b) Keep a typed/planned R basis separately. Cost: a stored planned-entry column, i.e. a **schema change: STOP-class, routes to CHARC.**
- **Recommend (a).**

**RD-3 (RD) -- is the operation allowed on closed and reviewed trades?**
- (a) Allowed in every non-voided state. On a trade with exit fills, call the existing `_supersede_review_log_for_trade_close` with the new correction id (what tier-1 step 9 already does); the operator's review fields stay as entered. Cost: a reviewed trade's R basis moves under grades given on the old basis.
- (b) Open trades only. Cost: A-5 keeps flagging a divergent closed or reviewed trade every night with no exit, which is the defect again, on the D25 population.
- (c) Open and closed, refuse reviewed. Cost: same as (b) for 28 of 31 trades.
- **Recommend (a).** Live incidence today: 0 divergent closed or reviewed trades.

**RD-4 (RD) -- the persisted `daily_management_records` on the typed basis (trade 30: 13 rows).**
- (a) Leave them as history. Future snapshots use the new basis; the correction row's reason names the seam date. Cost: one visible step in the trade's open-R/MFE series.
- (b) Supersede or re-derive them. Cost: an OHLCV re-fetch and a new writer on `daily_management_records`, outside the brief's carve-out.
- **Recommend (a).**

**C-1 (CHARC) -- the root seam: which fill-price writers call the one operation.**
- (A) Tier-1 only (the brief's text). Cost: a tier-3 restore of a wrong tier-1, which happened on 4 of the 5 live tier-1 entry-fill trades, creates the MIRROR divergence. Tier-2 price writes stay uncovered (live 0).
- (B) Every corrector path that writes an entry fill's price: tier-1 (after step 6), tier-3, tier-2 single-field, multi-field and split. Each calls the same inner inside its existing transaction or savepoint and writes its own correction row citing its own discrepancy and run. `record_entry`, `record_exit` and `correct_entry_date` need no call (equal by construction; exit fills and datetime moves leave the VWAP unchanged). Cost: five call sites, one function.
- (C) `_recompute_aggregates`. Both of the brief's conditions are met (section 2), but it has no discrepancy or run to cite, so the write is SILENT and breaks form (b). It is also a `swing/data` carve-out.
- **Recommend (B).** No `swing/data` edit is needed under (B).

**C-2 (CHARC) -- the stored value (one rounding authority).**
- (A) Always the raw `_entry_fill_vwap` output. Cost: for one fill, `p*q/q` != p on 4 of 31 live trades (`44.2*3/3 = 44.20000000000001`). A stop at exactly 44.20 then fails `current_stop >= entry_price` (`advisory.py:68`, measured False), so the breakeven advisory nags forever.
- (B) Exactly one entry fill: store that fill's `price` verbatim. Several: store the raw VWAP. Python computes, SQL stores, nothing rounds. The postcondition holds because `|p - p*q/q| <= 1 ULP`, far below 0.005; assert it through the real emitter.
- (C) Round to cents. Cost: Python `round` at the half can land more than 0.005 from the VWAP, so the A-5 predicate stays TRUE after the write and the operation fails its own postcondition. Measured: VWAP 8.045 rounds to 8.04, a gap of 0.005000000000000782 > 0.005; 992 of the half-cent values from 1.005 to 99.995 do this.
- **Recommend (B).**

**C-3 (CHARC) -- which open divergence rows a write "answers".**
- (A) Every unresolved divergence row on the trade, of either representation (the new type, or legacy `entry_price_mismatch` plus the discriminator).
- (B) Only rows whose recorded `entry_fill_ids` equal the current entry-fill set AND whose `entry_fill_vwap` equals the written value within 0.005. Other rows stay open and the dry run prints why.
- Live: both resolve exactly ids 133-144. Resolution `journal_corrected`, with a non-empty reason; `resolved_by` is `operator` on the exit and `auto` on the root.
- **Recommend (B)** (a row citing other evidence is not answered by this write; the discriminating test is cheap).

**C-4 (CHARC) -- the anchor for the exit's correction row** (`discrepancy_id` and `reconciliation_run_id` are NOT NULL).
- (A) Cite the trade's latest open divergence row and its run. If none is open, give a typed refusal: "no open finding to anchor; run reconciliation". This is a fifth refusal beyond the brief's four.
- (B) The operator names it with `--discrepancy-id` (the `correct-entry-date` precedent). The service validates that it is an open divergence row for THAT trade, with the same fifth refusal when it is not. The dry run lists the candidates.
- (C) Mint a discrepancy row. Refused: it would need a fabricated run.
- **Recommend (B).**

**C-5 (CHARC) -- reserve `(trades, entry_price)` in `_RESERVED_JOURNAL_FIELDS`, routed to the new command.**
- (A) Reserve it. This closes the borrowed-discrepancy free-typed write (P9). The new operation writes through its own literal UPDATE, never `_update_journal_field`. A tier-3 override of a sync row is refused by the same reservation; the undo is to correct the FILL, which re-syncs under C-1 (B).
- (B) Leave it unreserved. Cost: a free-typed `entry_price` that contradicts RD's ruling stays reachable.
- Live generic writes to the column: 0 of 50 correction rows. Write the new refusal as a `ValueError`-derived class, or reuse the existing class with its legibility gap declared.
- **Recommend (A).**

**C-6 (CHARC) -- where the sync's UPDATE lives.**
- (A) A literal `UPDATE trades SET entry_price = ? WHERE id = ?` inside the `swing/trades` service. Precedent: `entry_intent_assignment.py:608`, `state.py:149`. No `swing/data` carve-out.
- (B) A narrow repo writer in `swing/data/repos/trades.py` (precedent `update_entry_date` `:1085`). Cost: a `swing/data` carve-out the brief has not granted for this seam.
- **Recommend (A).**

**C-7 (CHARC) -- the idempotent head on a shared discrepancy.** Under C-1 (B) the sync row shares its discrepancy with the fill correction. `_idempotent_result_for` (`:2178-2210`) returns `existing[-1]`, so a replay would report the `trades/entry_price` row instead of the fill row.
- (A) Pick the head whose `affected_table` and `row` match the discrepancy's own target (`_resolve_affected_target`).
- (B) Link the pair through `correction_set_id` (nullable, write-once per `trg_rc_immutable`) and keep the selector.
- (C) Accept and declare it.
- **Recommend (A).**

**C-8 (CHARC) -- multi-fill `current_avg_cost` = the FIRST fill's price, not the VWAP (`fills.py:216-220`).**
- (A) Declare it as a limitation. Live multi-fill trades: 0, reachable only through a split of an entry fill.
- (B) Also make `current_avg_cost` the VWAP. Cost: a `swing/data` carve-out in `_recompute_aggregates`; it changes open-R and heat on multi-fill trades.
- **Recommend (A).**

**C-9 (CHARC) -- "nothing to do" while answered rows are still open** (the column already agrees within 0.005, but divergence rows remain; reachable after a tier-3 restore under C-1 (B)).
- (A) Refuse "nothing to do", and name the open rows and `swing journal discrepancy resolve`, which writing nothing is now correct for.
- (B) Resolve them with no column write. Cost: a correction row recording no change, or a resolution with no correction row; neither has a precedent.
- Live incidence: 0.
- **Recommend (A).**

**Historical rows (CHARC, information, not a fork):** the only unresolved divergence rows on live are trade 30's seven (section 4). No other trade comes back before the witness.

**STOP status:** no STOP. No recommended branch needs a schema change; RD-2 (b) would, and is marked STOP-class.
