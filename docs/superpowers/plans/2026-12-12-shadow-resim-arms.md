# Plan -- arc 1, shadow re-simulation: three exit arms on identical entries

**Branch** `shadow-arms`, **base** `8eeed659`, worktree `.worktrees/shadow-arms`.
**Inputs, binding:** the brief `docs/phase22-shadow-resim-arms-commissioning-brief.md` (CHARC) and the demand `docs/rd-demand-h2-rule-shadow-resim.md` (RD; its section 3 locks). The rulings are in `docs/superpowers/plans/2026-12-12-shadow-resim-arms.plan-ledger.md`: `L-RD-R0` items 1-12 and `L-CHARC-R0` items 13-16, with their conditions, `L-RD-R1Q`, the plan-stage conditions `L-CHARC-PLAN` (Task 7a; section 3 B and Task 9) and `L-RD-PLAN` (Task 7b), and `L-RD-Q1` items 1 and 3 with its item 2 superseded by `L-RD-Q1b` (Task 7b items 5 and 5b; section 4). The census is `docs/superpowers/plans/2026-12-12-shadow-resim-arms.round0-census.md`.
**Envelope:** these paths ONLY: `research/harness/shadow_expectancy/` and `tests/research/shadow_expectancy/`.
- Zero `swing/` paths, no schema, no pipeline step, no new dependency.
- `tests/research/shadow_expectancy/test_l2_lock.py` and `test_constants.py` are unmodified.
- The nightly `_step_shadow_expectancy` and `swing diagnose shadow-expectancy` are untouched.

This plan is a task ladder and a test roster. The reasoning for each choice lives in the ledger and the census.

---

## 1. What ships

1. **A shared per-signal resolver.** `run.resolve_signal(...)` is extracted from `run_harness`'s loop body, byte-neutral (CHARC 15). `run_harness` and the new `arms.run_arms` both call it. There is no second copy of group, collapse, join, attribute, clamp, validate and entry recompute. The `SimParams` construction and the `results.csv` row are extracted the same way, as `run._sim_params` and `run._results_row`, in their own byte-neutral commit (Task 7a).
2. **An exit-policy parameter on `simulator.simulate`.** `policy=ARM_A` is the default and IS today's behaviour (brief section 1.3). `ARM_B` and `ARM_C` are two more frozen instances.
3. **`arms.run_arms(...)`, reached only through `python -m research.harness.shadow_expectancy.run --arms --output-dir <dir>`.** It is off by default. It writes `shadow-arms-<iso>/` holding `arms_results.csv`, `arms_per_session.csv`, `arms_paired.csv`, `arms_summary.md` and `arms_manifest.json`, and never the four nightly files.
4. **`lock1_proof.py`**, the CHARC 16 snapshot procedure as a committed, re-runnable tool. Its output is quoted at the merge gate. It deletes only files it created: the snapshot at teardown, and on a failed snapshot that file and its `-journal`/`-wal`/`-shm` sidecars, all four proven absent before the run (R1-3, R2-1). It writes child output only into the three output roots under `<scratch>`, which must be absent and are created fresh (R3-1). It never creates or removes a checkout.

### 1.1 The three arms (as ruled)

| | stop at entry | partial | +1R -> stop to entry | MA trail | entry bar |
|---|---|---|---|---|---|
| **A** (`ARM_A`, the default) | `entry_bar.low` | session 3, 50%, close > fill | close >= +1R in A's R, effective next session | SMA20 of post-entry closes; SMA10 while the CURRENT close is >= +2R (A's R); close below -> next open | no stop check, no thresholds |
| **B** (`ARM_B`) | `candidate.initial_stop` | same as A | same rule, **B's R** (RD 7) | same as A, staging in **B's R** | ruling 8 (below) |
| **C** (`ARM_C`) | `candidate.initial_stop` | **none** (RD 6) | close >= +1R in C's R (RD 1) | **from the +2R latch only**: the latch is set by a HIGH >= +2R (RD 2) and never unset; then SMA**21** of post-entry closes (RD 3, 4); close strictly below -> next open (RD 5) | its HIGH can set the latch, and its CLOSE is tested for +1R (stop to entry from forward session 1) (RD 1/2 addition) |

- **Price stops, all arms:** `bar.low <= current_stop` at the prior session's stop, filled per bracket by `bracket.price_stop_fill` (unchanged).
- **RD 5:** in C the MA is NEVER a price stop. The price stop is the candidate stop, or entry once a CLOSE has reached +1R. A row that latches +2R on a high without ever closing at +1R keeps its candidate stop.
- **Ruling 8 (B and C only).** The touch test is `entry_bar.low <= initial_stop`, the engine's inequality.
  - If `entry_bar.open >= pivot` (the fill is the open): **stopped on the entry bar at the stop.** `exit_reason="initial_stop"`, `holding_sessions=0`, fill `price_stop_fill(arm, stop, bar_open=entry_bar.open)`, which equals the stop on both brackets. No flag.
  - Otherwise: no entry-bar stop check, `entry_bar_stop_touched=True`, and the row enters the -1R sensitivity of Task 7b.
- **Thresholds compare in one form**, `_running_r(entry_fill, rps, price) >= T`. That is the existing `simulator.py:96-97` form and the live `compute_running_extrema_R` / `compute_maturity_stage` form (`(High - entry) / rps`, then `>= 2.0`).

### 1.2 Unpriceable per arm (lock 4, RD 11, CHARC 14)

The resolver's terminals are shared by all arms: unattributed, excluded before entry, never_triggered, insufficient depth. After that, each priceable signal is priced on each arm independently:
- **A:** `degenerate_risk` (unchanged).
- **B, C:** `no_candidate_stop` when `candidate.initial_stop is None`; `candidate_stop_at_or_above_entry` when `stop >= entry_fill`; otherwise `degenerate_risk` when `simulate(...).degenerate`.

A signal unpriceable on one arm is counted by reason ON THAT ARM and still priced on the others.

---

## 2. Files

| path | change |
|---|---|
| `research/harness/shadow_expectancy/run.py` | Extract `ResolvedSignal` + `resolve_signal` (Task 2) and `_sim_params` + `_results_row` (Task 7a), and route `run_harness` through them (byte-neutral). `main()` gains `--arms`; `--output-dir` becomes required when `--arms` is set. |
| `research/harness/shadow_expectancy/simulator.py` | `ExitPolicy` + `ARM_A`/`ARM_B`/`ARM_C` (+ `ARM_C_NO_ENTRY_BAR`, used for counting only). `simulate(..., policy=ARM_A, candidate_stop=None)`. New defaulted `SimResult` fields. |
| `research/harness/shadow_expectancy/constants.py` | ADD only: `ARM_EXCLUDED_REASONS`, `H2_TRAIL_MA_PERIOD = 21`, `H2_TRAIL_LATCH_R = 2.0`, `LOG_TERMINAL_STATUSES`, `ARMS_DIR_PREFIX = "shadow-arms-"`, `DEPTH_BUCKETS`, `AGE_BRACKETS`, `CI_Z = 1.96`. Existing names untouched. |
| `research/harness/shadow_expectancy/funnel.py` | `build_funnel(..., excluded_reasons=ATTRIBUTED_EXCLUDED_REASONS)`: a keyword with today's tuple as default (byte-neutral). |
| `research/harness/shadow_expectancy/output.py` | ADD the `ARMS_*_HEADER` tuples and `write_arms_*` writers. Existing writers untouched. |
| `research/harness/shadow_expectancy/arms.py` | NEW: the orchestration, the per-arm funnel and scorecard, the arms-only statistics. |
| `research/harness/shadow_expectancy/lock1_proof.py` | NEW: the snapshot byte-equality procedure (CHARC 16). |
| `tests/research/shadow_expectancy/real_arms_rows.py` | NEW: literal fixtures extracted from the live log (section 4; the 11 signals; the lock-1 golden is built from this module only). |
| `tests/research/shadow_expectancy/real_arms_rows_both_open.py` | NEW: ONE literal fixture, SSL run 100, the both-open signal (`L-RD-Q1b`). Used ONLY by Task 7b item 5b; never by the golden or any other test. |
| `tests/research/shadow_expectancy/extract_real_arms_rows.py` | NEW: the one-shot extractor (`mode=ro`), kept for reproducibility; not collected by pytest. It emits both fixture modules. |
| `tests/research/shadow_expectancy/golden/lock1/{results.csv,per_session.csv,summary.md,manifest.json}` | NEW: the lock-1 golden bytes, generated at base code. |
| `tests/research/shadow_expectancy/test_lock1_golden.py` | NEW |
| `tests/research/shadow_expectancy/test_resolve_signal.py` | NEW |
| `tests/research/shadow_expectancy/test_simulator_arms.py` | NEW |
| `tests/research/shadow_expectancy/test_arms.py` | NEW |
| `tests/research/shadow_expectancy/test_arms_output.py` | NEW |
| `tests/research/shadow_expectancy/test_arms_dir_disjoint.py` | NEW (CHARC 13) |
| `tests/research/shadow_expectancy/test_constants_arms.py` | NEW (anti-drift; `test_constants.py` untouched) |
| `tests/research/shadow_expectancy/test_l2_lock_arms.py` | NEW (CHARC 15) |
| `tests/research/shadow_expectancy/test_lock1_proof.py` | NEW |
| `tests/research/shadow_expectancy/test_cli_arms.py` | NEW |

---

## 3. Lock 1: how it is proven (two instruments)

**(A) In-repo golden bytes**, green at EVERY commit from Task 1 on.
- `test_lock1_golden.py` builds a fixture DB from `real_arms_rows.py` (section 4) and runs `run_harness`.
- It compares the four files as BYTES against `golden/lock1/` after ONE named step, `_drop_started_iso_utc_line(manifest_bytes) -> bytes`. That step removes exactly the single line matching `^  "started_iso_utc": "\d{8}T\d{6}Z",?$` and asserts the count is 1.
- The directory name is excluded by addressing the files by name inside each run directory.
- The goldens are generated ONCE, at base code, in Task 1, before any production line changes. The task records the generator command and the sha it ran at.

**(B) The live snapshot proof (`lock1_proof.py`, CHARC 16 (i)-(iv)).** Run at Task 2 (the extraction commit alone) and again at the final head (Task 11, and by the orchestrator at the merge gate).

**Checkouts are the runner's, never the tool's.** Whoever runs the proof (the cell at Tasks 2 and 11, the orchestrator at the gate) creates the base checkout before the run and removes it after, by explicit commands recorded in the transcript: `git worktree add --detach .worktrees/shadow-arms-lock1-base <BEFORE sha>` before, `git worktree remove .worktrees/shadow-arms-lock1-base` after. The tool receives both checkouts as arguments and never creates, moves or removes either one.

1. **Snapshot.** `sqlite3.connect('file:<live>?mode=ro', uri=True).backup(sqlite3.connect(<scratch>/lock1-proof-snapshot.db))`, where `<scratch>` lies outside the repo. The file name is the module constant `SNAPSHOT_NAME = "lock1-proof-snapshot.db"`, and the tool asserts it does not match `swing-pre-*.db` (`fnmatch`), so it can never be taken for a migration pre-image. Plain sqlite3; the module imports nothing from `swing` (a test asserts this). The snapshot is opened afterwards only by the harness's own `io.open_ro` inside the child runs (ii).
2. **Two checkouts, proven different (i).**
   - Base is the runner's detached worktree `.worktrees/shadow-arms-lock1-base` at the BEFORE sha. Head is the worktree at the AFTER sha.
   - For each side, a child `python -c` (cwd = checkout, `PYTHONPATH=<checkout>`) prints `research.harness.shadow_expectancy.simulator.__file__` and `swing.__file__`.
   - The tool asserts both paths lie under that checkout, and that `git -C <checkout> rev-parse HEAD` equals the expected sha. It asserts the two shas differ and the two simulator paths differ, then QUOTES all four lines.
3. **Run (iii).** Per side: `python -m research.harness.shadow_expectancy.run --db <snap> --output-dir <scratch>/<side>` (cwd and `PYTHONPATH` = the checkout). This is the flag-off path.
4. **Compare (iv).** The BYTES of `results.csv`, `per_session.csv`, `summary.md` and `manifest.json`, after the same named step `_drop_started_iso_utc_line` (imported from one place: `lock1_proof.py` owns it and the golden test imports it). The tool prints sha256 and size per file per side, and exits non-zero on any difference.
5. **Arm-A field equality (brief 1.4).** The head side also runs `--arms` on the same snapshot. The tool asserts that the arm-A rows of `arms_results.csv`, projected onto `RESULTS_HEADER` in order, equal `results.csv`'s data rows exactly (string equality per field, same row order).
6. **Teardown (ii).** Delete the snapshot file and print its path; a sidecar found beside it is named in a NOTE and left in place (section 6, item 11). The tool's only other deletion is on a FAILED snapshot: the snapshot and its `-journal`/`-wal`/`-shm` sidecars, which it proved absent before the run (R1-3, R2-1). Both checkouts and the per-side output directories under `<scratch>` (each created fresh by the run, R3-1) are left in place.

---

## 4. Real-row fixtures and the golden-gate signals

**Extraction (Task 1).** `extract_real_arms_rows.py <live-db>` opens the live DB with plain sqlite3 `mode=ro`. For each named signal it emits a literal record:
- `ticker`, `run_id`, `detection_date`, `data_asof_date`, `pattern_class`;
- the candidate's `bucket`, `pivot`, `initial_stop`, `adr_pct`, `close`, and ALL its `candidate_criteria` rows (so the REAL matcher attributes it);
- the CANONICAL chain's bars `(observation_date, o, h, l, c, volume, provider, status, status_change_event, sessions_since_detection)`.

Every row is seeded through `testkit` (`insert_candidate`, `insert_pipeline_run`, `insert_detection`, `insert_observation`), each signal under its own pipeline run. The executing cell verifies each record against the prototype outcome below before committing. A mismatch is a STOP-and-report, not a re-pick.

**Signals, named from the live log** (prototype of the ruled semantics, `armsproto.py`/`armsproto.out` in the evidence root; read `mode=ro` 2026-12-12). Run = `pipeline_runs.id`.

| role | signal | prototype outcome |
|---|---|---|
| **Golden, arm B, stopped** | **UNIT run 96** (det 2026-06-09) | B `initial_stop` at forward session 13 (A `initial_stop` at 4) |
| **Golden, arm B, not stopped** | **GTX run 89** (det 2026-06-05) | B `ma_close_below`, holding 21 (A `initial_stop` at 5) |
| **Golden, arm C, stopped at the candidate stop** | **WULF run 89** (det 2026-06-05) | C `initial_stop` at 17 (A `initial_stop` at 1) |
| **Golden, arm C, latched +2R then MA21 exit** | **LTH run 104** (det 2026-06-16) | latch at forward session 21 (MA21 exists at that bar), C `ma_close_below`, holding 36 |
| **Golden, arm C, open at the log's end** | **TNA run 90** (det 2026-06-08) | C open through all 76 forward bars; chain `expired` (LOG TERMINATED, permanent) |
| **Golden, ruling 8 (open-fill stop-out)** | **GTLB run 204** (det 2026-11-02) | open 58.42 >= pivot 58.01, low 49.29 <= stop 49.69 -> B and C stopped on the entry bar at 49.69, holding 0 |
| Golden, rulings 1/2 (entry bar) | **none on the live log** | the entry bar's close reaches +1R on 0 rows and its high latches +2R on 0 rows; the counterfactual differs on 0 rows |
| fixture: ruling 8 flagged | CXW run 137 (det 2026-07-22) | open 28.82 < pivot 32.69, low 28.53 <= stop 28.70 -> flagged |
| fixture: ruling 8 equality boundary | TLYS run 105 (det 2026-06-17) | low 4.0 == stop 4.0 -> touched (`<=`), open < pivot -> flagged |
| fixture: pre-MA latch exposure | DINO run 97 (det 2026-06-09) | latch at forward session 11 (no MA21 yet), C `ma_close_below` at 23 |
| fixture: lock 4 (A unpriceable, B and C priced) | ARMK run 111 (det 2026-06-24) | A `degenerate_risk`; C `ma_close_below` at 44 |
| fixture: A's MA exit before any C latch; session-3 partial | TVTX run 100 (det 2026-06-12) | A `ma_close_below` at 12; C latches at 48, `ma_close_below` at 63; session-3 close 54.14 > fill 49.68 |
| SEPARATE module `real_arms_rows_both_open.py`: B and C both open (`L-RD-Q1b`) | SSL run 100 | B open, C open, chain `expired`, 20 forward bars, last bar 2026-10-16; session-3 close > fill (B's partial) |

**The both-open row's re-check against production (`L-RD-Q1b`).** The prototype outcome above is checked against production code at the earliest point the code exists, and ANY mismatch is a STOP-and-return, never a re-pick.
- **At Task 1:** the extractor asserts, through the harness's production functions, that the canonical chain's last status is `expired`, that there are 20 forward bars after the production entry recompute, that the last forward bar is 2026-10-16, and that the session-3 close is above the entry fill.
- **At Task 7b item 5b:** B open and C open are asserted against `run_arms` on production `ARM_B` / `ARM_C`. Neither policy exists before Task 4 and Task 5.

**Ruling 8 split, reported as RD asked: 14 rows touch; 4 are open-fill stop-outs (GTLB runs 204-207), 10 are flagged (CXW runs 137-143 x7, APLE runs 138-139 x2, TLYS run 105 x1, the equality row).**

Live clauses with ZERO incidence are tested as follows. `no_candidate_stop` (0 live) and `candidate_stop_at_or_above_entry` (0 live) use a real row with ONE field perturbed, and the perturbation is named in the test docstring. The entry-bar +1R / +2R addition (0 live) uses a LABELLED SYNTHETIC in the real row shape (Task 5 item 9, L-RD-R1Q). Boundary twins are a real row with one bar value set exactly at the threshold, plus its one-tick-short twin. Each twin carries a guard assertion that its computed ratio is on the intended side (`>= T` vs `< T`), so a float-rounding twin cannot pass vacuously.

---

## 5. Task ladder (red first; one commit per task, Task 7 being two tasks 7a and 7b; pathspec commits, conventional, no amend)

Commits in order: 1, 2, 3, 4, 5, 6, 7a, 7b, 8, 9, 10 (Task 11 commits only if a fix is needed).

> Each task: write the red test(s), run them and see them fail for the stated reason, implement, see them pass, run `python -m pytest tests/research/shadow_expectancy -q -p no:randomly`, commit. `test_lock1_golden.py` must be green at every commit from Task 1 on.

### Task 1 -- `test(shadow-arms): real-row fixtures + lock-1 golden bytes at base`
- Add `extract_real_arms_rows.py`, run it against the live DB (`mode=ro`), and commit the emitted `real_arms_rows.py` (the 11 signals in section 4; the CANONICAL chain only, one detection per signal, so the fixture's collapse counts are its own and not the live group's).
- The same extractor run also emits `real_arms_rows_both_open.py` (SSL run 100, same record shape) and makes the Task-1 production re-check of section 4. The golden and every Task 1-7a test import `real_arms_rows.py` only.
- Add `test_lock1_golden.py` with `_drop_started_iso_utc_line` defined in the test for now (Task 9 moves it into `lock1_proof.py` and the test imports it from there; the bytes it produces are identical).
- Generate `golden/lock1/*` by running `run_harness` at base code on the seeded fixture DB, and record the command and sha in the test's module docstring.
- Tests:
  - `test_lock1_golden_bytes_equal`: GREEN at base by construction. Its red is proven by a mutation: run once with `PARTIAL_PCT` monkeypatched to 0.6 and see it fail, then remove the mutation.
  - `test_drop_started_iso_utc_line_removes_exactly_one_line`: also raises on 0 or 2 matching lines.
  - `test_real_rows_reproduce_nightly_arm_a`: per fixture signal, `run_harness`'s `exit_reason` and `holding` equal the prototype A column of section 4.

### Task 2 -- `refactor(shadow-arms): extract resolve_signal from run_harness (byte-neutral)` (CHARC 15)
- `ResolvedSignal` (frozen):
  - `pipeline_run_id`, `ticker`, `n_dets`;
  - `terminal` in {`unattributed`, `excluded`, `never_triggered`, `priceable`}, plus `reason`;
  - `hyps`, `candidate`, `clamp_events`;
  - `canonical_detection_id`, `detection_date`, `chain_last_status`;
  - `entry_bar`, `forward_bars`, `entry_bar_weak_close`.
- `resolve_signal(conn, *, pipeline_run_id, ticker, dets, registry)` reproduces `run.py:100-195` in order. `run_harness` keeps its accumulators and emits the same `SignalOutcome`s, `ShadowTrade`s, rows and clamp accounting from the `ResolvedSignal`. The clamp is accounted exactly where it is today: for every signal that reached the clamp step, which is after the missing-observations check.
- Red: `test_resolve_signal.py`, one test per terminal on the real rows plus testkit minimal shapes: unattributed (`no_candidate_join`, `matched_no_hypothesis`), `missing_observations`, `invalid_ohlc`, `no_candidate_pivot`, `never_triggered`, `insufficient_forward_depth`, priceable. These fail on import (no `resolve_signal`).
- Green: the new tests, ALL existing `tests/research/shadow_expectancy/` tests unmodified, and `test_lock1_golden_bytes_equal`.
- **Then run `lock1_proof.py`'s procedure (section 3 B) by hand with base = Task 1's sha and head = Task 2's sha** (the tool itself lands in Task 9; at Task 2 the cell runs the same six steps as commands, creates and removes the base worktree by the two explicit `git worktree` commands of section 3 B, and saves the transcript to `~/swing-data/review-transcripts/shadow-arms/lock1-task2/`). **If the bytes are not equal and cannot be made equal without changing behaviour, STOP and return (CHARC 15); do not copy the loop.**

### Task 3 -- `feat(shadow-arms): ExitPolicy on simulate; ARM_A default is today`
- `ExitPolicy(frozen)`: `name`, `stop_source` in {`entry_bar_low`, `candidate`}, `entry_bar_stop: bool`, `partial: bool`, `trail` in {`staged`, `h2`}, `trail_ma_period: int | None`, `entry_bar_counts: bool`. `__post_init__` validates each field against an explicit frozenset (Literal hints are not runtime-enforced) and requires `trail_ma_period` to be set iff `trail == "h2"`.
- `ARM_A = ExitPolicy("A", "entry_bar_low", False, True, "staged", None, False)`.
- `simulate(*, pivot, entry_bar, forward_bars, params, adr_pct=None, policy=ARM_A, candidate_stop=None)`:
  - `initial_stop = entry_bar.low if policy.stop_source == "entry_bar_low" else candidate_stop`.
  - A `candidate` policy with `candidate_stop is None` raises `ValueError` (arms.py pre-classifies; the raise is a belt).
  - The partial line gains `policy.partial and`.
  - The MA block becomes `if policy.trail == "staged":` followed by today's three statements, verbatim and re-indented. The `h2` branch is added in Task 5; until then it raises `NotImplementedError`.
- New `SimResult` fields, all defaulted so A's constructions are unchanged: `entry_bar_stop_touched: bool = False`, `stopped_on_entry_bar: bool = False`, `latched_2r_session: int | None = None` (0 = the entry bar), `ma_existed_at_latch: bool | None = None`, `entry_bar_reached_1r: bool = False`, `entry_bar_latched_2r: bool = False`. (`log_state` belongs to the signal, not the simulation; it is computed in arms.py.)
- Red:
  - `test_arm_a_policy_default_is_identity`: for every fixture signal, `simulate(...)` vs `simulate(..., policy=ARM_A)` give `SimResult` equality over all fields, and the prototype A column. It fails on the unknown `policy` keyword.
  - `test_exit_policy_rejects_unknown_values`, parametrized over ALL SEVEN fields (R1-2), one case each, plus the coupling both ways: `name` not a non-empty str; `stop_source` not in {`entry_bar_low`, `candidate`}; `trail` not in {`staged`, `h2`}; `entry_bar_stop`, `partial`, `entry_bar_counts` each a non-bool (e.g. `1`); `trail_ma_period` not a positive int (e.g. `0`); `trail="h2"` with `trail_ma_period=None`; `trail="staged"` with `trail_ma_period=21`. Nine cases; each raises `ValueError`.
  - `test_candidate_policy_without_stop_raises`.
- Green also: `test_lock1_golden_bytes_equal` and the whole existing suite unmodified.

### Task 4 -- `feat(shadow-arms): arm B -- candidate stop and ruling-8 entry-bar stop`
- `ARM_B = ExitPolicy("B", "candidate", True, True, "staged", None, False)`.
- Ruling-8 block, placed after the degenerate check and before the loop, entered only when `policy.entry_bar_stop`:
  - if `entry_bar.low <= initial_stop` and `entry_bar.open >= pivot`: return the stopped-on-entry-bar `SimResult` (section 1.1);
  - elif `entry_bar.low <= initial_stop`: set `entry_bar_stop_touched = True`.
- Red, per clause, each with its boundary twin:
  1. `test_arm_b_r_denominator_is_candidate_stop` (UNIT run 96): B `risk_per_share == entry_fill - candidate.initial_stop`; A `== entry_fill - entry_bar.low`; the same `entry_fill`; the two rps differ (asserted, so the test is not vacuous).
  2. `test_arm_b_breakeven_in_b_r` (GTX run 89, one forward close set to exactly `entry_fill + rps_B`): the stop rises to entry for the next session. Twin one tick short (`-0.01`): not raised. A third assertion: the same close is >= +1R in A's R, which shows the two arms' thresholds differ.
  3. `test_arm_b_ma_staging_in_b_r`: a close at exactly +2R in B's R selects SMA10 for that bar (an exit by SMA10 but not SMA20 on the same bar). Twin one tick short: SMA20, no exit.
  4. `test_arm_b_keeps_partial` (LTH run 104, session-3 close 37.83 > fill 35.23): a partial leg is present. Twin: session-3 close set to exactly the fill -> no partial (strict `>`).
  5. `test_ruling8_open_fill_stopout` (GTLB run 204): B `exit_reason == "initial_stop"`, `holding_sessions == 0`, `stopped_on_entry_bar`, realistic == favorable == -1.0R. Twin: entry-bar low set one tick ABOVE the stop -> not stopped, `entry_bar_stop_touched` False.
  6. `test_ruling8_flagged` (CXW run 137): `entry_bar_stop_touched` True, not stopped on the entry bar. Twin: low one tick above the stop -> False.
  7. `test_ruling8_equality_is_a_touch` (TLYS run 105): `low == stop` -> touched (`<=`). Twin: the stop one tick lower -> not touched.
  8. `test_ruling8_never_applies_to_arm_a` (GTLB run 204 under `ARM_A`): today's result, `stopped_on_entry_bar` False.

### Task 5 -- `feat(shadow-arms): arm C -- the H2 rule (latch on high, SMA21, no partial)`
- `ARM_C = ExitPolicy("C", "candidate", True, False, "h2", H2_TRAIL_MA_PERIOD, True)` and `ARM_C_NO_ENTRY_BAR = replace(ARM_C, name="C_no_entry_bar", entry_bar_counts=False)` (counting only, never reported as an arm).
- Pre-loop, after the ruling-8 block, entered only when `policy.entry_bar_counts`:
  - `if _running_r(entry_fill, rps, entry_bar.high) >= H2_TRAIL_LATCH_R:` latch, with `latched_2r_session = 0`, `ma_existed_at_latch = False`, `entry_bar_latched_2r = True`.
  - `if _running_r(entry_fill, rps, entry_bar.close) >= params.breakeven_r_trigger and current_stop < entry_fill:` set `current_stop = entry_fill` and `entry_bar_reached_1r = True`.
- `h2` branch in the loop, after the price-stop check:
  - if not latched and `_running_r(entry_fill, rps, bar.high) >= H2_TRAIL_LATCH_R`: latch, with `latched_2r_session = i + 1` and `ma_existed_at_latch = (i + 1 >= policy.trail_ma_period)`;
  - `sma = _sma(closes_so_far, policy.trail_ma_period) if latched else None`.
  - Then the SHARED exit block (`if sma is not None and bar.close < sma:`, unchanged text) runs, followed by the shared breakeven line.
- Red, per clause, each with its twin (real rows, guards on ratios):
  1. `test_arm_c_no_partial` (LTH run 104): there is no `partial` leg where A and B have one.
  2. `test_arm_c_no_ma_exit_below_2r` (TVTX run 100): A exits `ma_close_below` at holding 12; C has not exited by that session, and C's `latched_2r_session` is 48 (> 12), so no C latch existed when A's MA fired. The test truncates the forward bars at A's exit session and asserts C is open there (the counterfactual field).
  3. `test_arm_c_latch_on_high_exact` (LTH run 104, the latch bar's high set to exactly `entry_fill + 2*rps_C`): latched at that session. Twin one tick short: not latched at that session.
  4. `test_arm_c_latch_persists_after_pullback`: after the latch, a close below +2R still trails SMA21. An un-latched control (A's per-close staging logic, computed in the test) would not, so the outcomes differ (asserted).
  5. `test_arm_c_ma21_close_exactly_at_ma_does_not_exit`: the close equals SMA21 exactly (set via a dyadic-rational twin bar) -> no exit (strict `<`). Twin one tick below -> exit at the next open.
  6. `test_arm_c_ma21_not_before_21_closes` (DINO run 97): latch at forward session 11, `ma_existed_at_latch` False, and no MA exit before forward session 21, even where the close is below the SMA of the closes available so far (the test computes that SMA itself).
  7. `test_arm_c_breakeven_on_close_in_c_r`: exact +1R close -> stop to entry next session; twin one tick short -> not.
  8. `test_arm_c_price_stop_is_candidate_until_close_1r` (RD 5): a twin of LTH where a HIGH latches +2R but no close reaches +1R; a later low between the candidate stop and the entry -> NOT stopped. The control twin, with a close >= +1R earlier, IS stopped at entry (`breakeven_stop`).
  9. **The entry-bar clause on a LABELLED SYNTHETIC (L-RD-R1Q; rulings 1/2 decide 0 live rows, so no real row exists).** The fixture is named `SYNTHETIC_ENTRY_BAR_*` and its docstring says SYNTHETIC. It takes the real row shape: a testkit candidate (`bucket="watch"`, the real broad-watch criteria rows copied from UNIT run 96), a pipeline run, a detection, and an observation chain whose JSON carries `open/high/low/close/volume/provider`, with the live emitter's `status="triggered_open"` / `status_change_event="entry_fired"` on the entry bar. Dyadic-exact prices: pivot 10.0, entry open 9.5 (so fill = pivot = 10.0), candidate stop 8.0, rps_C = 2.0, entry-bar low 9.25 (above the stop, so ruling 8 is not touched). Each twin carries a guard asserting `(price - 10.0) / 2.0` is on its intended side before the behaviour assertion.
     - 9a. `test_arm_c_entry_bar_high_exactly_2r_latches`: entry high 14.0 (ratio exactly 2.0) -> under `ARM_C`, `latched_2r_session == 0` and `entry_bar_latched_2r`; under `ARM_C_NO_ENTRY_BAR`, `latched_2r_session` is not 0 (asserted on the field). Twin: entry high 13.99 (ratio 1.995) -> not latched at session 0 under either policy.
     - 9b. `test_arm_c_entry_bar_close_exactly_1r_moves_stop`: entry close 12.0 (ratio exactly 1.0), entry high 12.5; the first forward bar has low 9.0 (between the stop 8.0 and the entry 10.0). Under `ARM_C`: `entry_bar_reached_1r`, `exit_reason == "breakeven_stop"`, `holding_sessions == 1`. Under `ARM_C_NO_ENTRY_BAR`: not stopped at forward session 1 (the counterfactual field asserted). Twin: entry close 11.99 (ratio 0.995) -> not stopped at forward session 1 under `ARM_C`.
     - Both modes are asserted on the counterfactual fields, not only "it fired" (recipe section 2).
  10. `test_arm_c_entry_bar_addition_never_reaches_arm_a_or_b`: the 9a and 9b synthetic rows (exact-threshold members) under `ARM_A` and `ARM_B` give results equal, field for field, to the same rows' results captured at the END OF TASK 4 (before any Task-5 code exists). They are captured as literals in the test, with the capture sha in the docstring.
  11. `test_entry_bar_counts_set_only_on_arm_c` (L-RD-R1Q condition): `ARM_A.entry_bar_counts is False`, `ARM_B.entry_bar_counts is False`, `ARM_C.entry_bar_counts is True`; and the default policy of `simulate` (read from `inspect.signature(simulate).parameters["policy"].default`) IS `ARM_A`. Red: `ARM_C` does not exist before this task. In the code, the entry-bar block is entered ONLY under `if policy.entry_bar_counts:`, and 9a/9b plus this test pin that from both sides.
  - `test_lock1_golden_bytes_equal` stays green (no A change; an existing test, not counted as new).

### Task 6 -- `feat(shadow-arms): per-arm pricing + funnel + reason vocabulary`
- `constants.py`: `ARM_EXCLUDED_REASONS = ("no_candidate_stop", "candidate_stop_at_or_above_entry")`.
- `funnel.build_funnel(detection, *, signal_outcomes, excluded_reasons=ATTRIBUTED_EXCLUDED_REASONS)`.
- `arms.price_signal(rs: ResolvedSignal, *, params) -> dict[str, ArmOutcome]` for A, B and C:
  - `ArmOutcome(terminal in {closed, open_at_horizon, excluded}, reason, sim: SimResult | None)`;
  - pre-classification for B and C in this order: `no_candidate_stop` -> `candidate_stop_at_or_above_entry` (using `simulator._entry_fill`, the one shared fill function, not a copy) -> `simulate(..., policy=...)` -> `degenerate_risk`.
- Red:
  1. `test_lock4_a_unpriceable_bc_priced` (ARMK run 111): A excluded `degenerate_risk`; B and C priced; the per-arm funnel counts each.
  2. `test_lock4_no_candidate_stop` (perturbed UNIT, stop -> None): B and C excluded `no_candidate_stop`; A priced.
  3. `test_lock4_stop_at_or_above_entry` (perturbed UNIT, stop = `entry_fill`): `candidate_stop_at_or_above_entry`. Twin: the stop one tick below the fill -> priced.
  4. `test_build_funnel_default_rejects_arm_reasons` (today's contract held) and `test_build_funnel_accepts_arm_reasons_when_passed`.
  5. `test_shared_terminals_identical_across_arms`: unattributed, never_triggered and pre-entry exclusions are counted once per arm with the same counts.
  6. `test_constants_arms.py`:
     - `ARM_EXCLUDED_REASONS` is disjoint from `UNATTRIBUTED_REASONS` and from `ATTRIBUTED_EXCLUDED_REASONS`;
     - `H2_TRAIL_MA_PERIOD` equals `inspect.signature(swing.trades.daily_management.compute_daily_approximate_snapshot).parameters["trail_MA_period_days_default"].default`;
     - `H2_TRAIL_LATCH_R`: `compute_maturity_stage(2.0) == ">=+2R_trail_eligible"` and `compute_maturity_stage(1.9999)` is not;
     - `LOG_TERMINAL_STATUSES == swing.pipeline.runner._OBS_TERMINAL_STATUSES`.

### Task 7a -- `refactor(shadow-arms): extract _sim_params and _results_row from run_harness (byte-neutral)` (CHARC 15)
- `run._sim_params(*, partial_session_n, breakeven_r, horizon_sessions) -> SimParams` reproduces `run.py:85-90` (same constants, same field order).
- `run._results_row(*, ticker, detection_date, run_id, hypothesis, bucket, sim, entry_bar_weak_close) -> dict` reproduces `run.py:216-225` (same expressions, same 4-dp and `str(bool)` formatting).
- `run_harness` calls both in place of the inline code; nothing else in `run.py` changes. No arms code lands in this commit.
- Red (`test_resolve_signal.py`; both fail on import):
  1. `test_sim_params_helper_equals_inline_construction`: `_sim_params(partial_session_n=c.PARTIAL_SESSION_N, breakeven_r=c.BREAKEVEN_R_TRIGGER, horizon_sessions=c.HORIZON_SESSIONS)` equals a `SimParams` built field by field from the constants as `run.py:85-90` builds it; a non-default `partial_session_n=4` is carried through.
  2. `test_results_row_keys_and_format` (CXW run 137, default policy): keys equal `RESULTS_HEADER` in order; `realistic_r == "0.1411"`, `exit_reason == "ma_close_below"`, `open_at_horizon == "False"`, `entry_bar_ambiguous == "True"` (low 28.53 < fill 32.6883), `entry_bar_weak_close == "True"` (close 32.24 < pivot 32.6883).
- Green: the two new tests, ALL existing `tests/research/shadow_expectancy/` tests unmodified, and `test_lock1_golden_bytes_equal` on this commit alone. No live snapshot run at this task: the final-head proof (Task 11) covers these extractions on the full corpus.
- **If the bytes are not equal and cannot be made equal without changing behaviour, STOP and return (CHARC 15).**

### Task 7b -- `feat(shadow-arms): run_arms orchestration + arms statistics`
- `arms.run_arms(*, db_path, output_dir, source=c.SOURCE, partial_session_n, breakeven_r, horizon_sessions, only=None) -> ArmsArtifacts`.
  - Same grouping and order as `run_harness`; it calls `resolve_signal` once per group and `price_signal` per priceable signal.
  - The arm-A `SimParams` are built by `run._sim_params(...)` (Task 7a), the helper `run_harness` calls.
- Per row (arm x signal) it keeps: the `RESULTS_HEADER` fields from `run._results_row(...)` (Task 7a), plus `arm`, `stop`, `risk_per_share`, `forward_sessions = len(forward_bars)`, `depth_bucket`, `log_state` (`LOG_TERMINATED` iff `chain_last_status in LOG_TERMINAL_STATUSES`, else `LOG_EXTENDING`), `holding_sessions`, the `mtm_r` and `closed_only_r` scenario values (realistic and favorable), and the flags `entry_bar_stop_touched`, `stopped_on_entry_bar`, `latched_2r_session`, `ma_existed_at_latch`, `entry_bar_reached_1r`, `entry_bar_latched_2r`.
- Statistics, per arm x hypothesis (realistic bracket headline; favorable beside it):
  - **Primaries:** `closed_only` and `mtm_at_horizon` means, with `n`, a 95% normal interval (`mean +- CI_Z * sd / sqrt(n)`, sample sd, `None` when `n < 2`) and suppression below `SAMPLE_FLOOR_MEAN`, for ALL rows and for the depth buckets `>= 30` and `>= 60`.
  - **Age-bracket table (v2.2 inputs):** minimum forward sessions 0/10/20/30/40/50/60 against the closed-only mean, n, the interval, the exit-reason mix and the open share.
  - **RD 10(i):** open rows split `LOG_EXTENDING` / `LOG_TERMINATED`, per arm, per depth bucket (`< 30`, `30-59`, `>= 60`).
  - **Diagnostics:** win rate (closed-only), exit mix, and the share of gross profit in the top three rows.
  - **Paired (RD 9):** pairs `B-A` and `C-B` on the INTERSECTION (same `run_id`, `ticker`, `hypothesis`, priced on both arms). Per hypothesis and depth bucket (all, `>= 30`, `>= 60`): `n`; the mean paired difference of `mtm_r`, with interval; each side's open share; the closed-only paired difference on rows closed on BOTH sides (n stated); and the per-pair drops by arm and reason.
  - **Counts (manifest):**
    - RD 4: rows that latched +2R before the MA21 existed, and their exit-reason mix.
    - RD 1/2: `entry_bar_reached_1r`, `entry_bar_latched_2r`, and `entry_bar_decided` (rows whose `(exit_reason, holding_sessions, realized_r)` differ from `ARM_C_NO_ENTRY_BAR` on the same signal).
    - RD 8 per arm: the `stopped_on_entry_bar` and `entry_bar_stop_touched` counts.
  - **Ruling-8 -1R sensitivity (RD 8, `L-RD-PLAN`).** A flagged row (`entry_bar_stop_touched`; arms B and C only) is scored -1.0R in both brackets, closed or open. The sensitivity mean is printed beside the unadjusted mean:
    - per arm x hypothesis x depth bucket, for BOTH primaries, `closed_only` and `mtm_at_horizon`;
    - for the paired `B-A` and `C-B` mean `mtm_r` differences, per hypothesis x depth bucket. Each side of a pair is scored -1.0R when THAT arm carries the flag, so a pair flagged on both sides contributes -1.0 - (-1.0) = 0.
    - Arm A never carries the flag, so its sensitivity equals its unadjusted mean (printed, not omitted).
- Red (real rows; arithmetic hand-computed in the test from the fixture literals, with no recomputation through the code under test):
  1. `test_arm_a_rows_equal_results_csv_field_for_field`: same DB, `run_harness` and `run_arms`; arm-A rows projected onto `RESULTS_HEADER` == `results.csv` rows, same order (brief 1.4).
  2. `test_entries_identical_across_arms`: per signal, `entry_fill`, `entry_bar.session` and `entry_bar_weak_close` are equal on A, B and C.
  3. `test_log_state_split` (TNA run 90, chain `expired`, -> `LOG_TERMINATED`; a twin whose last status is `triggered_open` -> `LOG_EXTENDING`).
  4. `test_paired_intersection_drops_by_reason` (ARMK run 111 dropped from B-A as `A:degenerate_risk`, kept in C-B).
  5. `test_paired_mtm_one_side_closed` (TNA run 90, `L-RD-Q1` item 1). B is closed `ma_close_below`, holding 21. C is open through all 76 forward bars. The paired C-B `mtm_r` is C's mark at the last close (2026-10-09) minus B's realized R. Both are hand-computed in the test from the fixture literals: C (58.11 - 70.42) / 14.46, B (70.49 - 70.42) / 14.46, difference -0.856155. In pair `C-B` the left side is C and `diff_mtm_r` is left minus right, so the row's `left_terminal` is `open_at_horizon` (C) and its `right_terminal` is `closed` (B).
  5b. `test_paired_mtm_both_open` (SSL run 100, `L-RD-Q1b`; fixture `real_arms_rows_both_open.py` in its own tmp DB).
     - **First, the production re-check (section 4).** B and C are both `open_at_horizon` with 20 forward bars. If not, STOP and return.
     - **The mark.** Both rows are marked at the close of the last forward bar, 2026-10-16 (that bar's session is asserted).
     - **The partial guard.** B carries a session-3 `partial` leg and C carries none, so the difference is the partial's and nothing else's.
     - **The difference.** C-B `mtm_r` equals 0.5 x (last close - session-3 close) / rps. The test derives it from the fixture literals; the prototype's +0.484211 is not pasted.
     - **The docstring** states the depth fact: of the 467 live both-open rows, the maximum depth is 35, so no both-open pair has 60 or more forward bars. Every decision-grade `>= 60` paired C-B row is therefore one-side-closed, the case item 5 pins.
  6. `test_pre_ma_latch_count_and_mix` (DINO run 97 counted; LTH run 104 not, latched at session 21 with the MA existing).
  7. `test_entry_bar_decided_count_zero_on_real_rows_and_one_on_synthetic` (both modes; the Task 5 item 9b synthetic is counted as decided, and every real fixture row is not).
  8. `test_ci_and_suppression` (n=1 -> None; n below the floor -> suppressed flag; a hand-computed 3-row interval).
  - **Items 9 and 10 share one population: the ruling-8 sensitivity on CXW (RD 8).** It is the fixture DB, `run_arms(..., only=("CXW", "GTX", "TNA"))`, hypothesis `Broad-watch baseline` (all three), realistic bracket, depth bucket all (forward bars 70, 76, 76, so the `>= 30` and `>= 60` buckets are asserted equal to it). The expected values are computed in the test from the named fixture prices by the expressions below; the 6-dp figures are the plan's check values (`abs=1e-6`). The reader clamp widens only CXW's 2026-08-14 low and 2026-08-19 high and TNA's 2026-07-06 low; none enters this arithmetic or crosses a threshold.
     - **CXW run 137** (flagged on B and C). Entry bar 2026-08-06: O 28.82, H 34.00, L 28.53, C 32.24; pivot 32.68830, so fill = pivot (open < pivot); candidate stop 28.70000; L 28.53 <= 28.70 with open < pivot -> flagged, no entry-bar stop.
       - A: rps = 32.68830 - 28.53000 = 4.15830. Session-3 close 33.92 > fill -> 50 @ 33.92. No close reaches +1R (36.8466), so SMA20 throughout; first close below it is forward session 31 (2026-09-21, 32.41 < SMA20 34.0985) -> 50 @ next open 32.63, holding 32. P&L = 50 x 1.231697 + 50 x (-0.058300) = 58.66985; R = 58.66985 / 415.830 = **+0.141091**.
       - B: rps = 32.68830 - 28.70000 = 3.98830. +1R (36.6766) and +2R (40.6649) are never closed at, and the stop 28.70 is untouched before session 32, so B's legs are A's: R = 58.66985 / 398.830 = **+0.147105**.
       - C: rps 3.98830. Entry high ratio (34.00 - 32.6883) / 3.98830 = 0.329 < 2; entry close below the fill. No forward high reaches 40.6649 (max 36.55), so no latch and no MA exit; no close reaches 36.6766; no partial. First low <= 28.70 is forward session 47 (2026-10-22, low 28.43; session 44's low 28.709999 is a non-touch by 0.0099983) -> fill min(28.70, open 29.37) = 28.70, R = **-1.000000** exactly.
     - **GTX run 89** (unflagged: entry low 33.36 > stop 26.80; fill 34.34). A: `initial_stop` at forward session 5, **-1.0**. B: rps 7.54000; session-3 close 33.76 < fill, no partial; first SMA20 close-below at forward session 20 (2026-07-15, 31.84 < 33.3935) -> next open 31.25; R = (31.25 - 34.34) / 7.54 = **-0.409814**. C: no latch; `initial_stop` at forward session 45, fill = stop 26.80, **-1.0**.
     - **TNA run 90** (unflagged: entry low 67.87 > stop 55.96; fill 70.42). A: `initial_stop` at 3, **-1.0**. B: rps 14.46000; session-3 close 67.83 < fill; first SMA20 close-below at forward session 20 (2026-07-15, 71.33 < 71.9555) -> next open 70.49; R = (70.49 - 70.42) / 14.46 = **+0.004841**. C: open through all 76 forward bars, mtm at the last close 58.11 (2026-10-09): (58.11 - 70.42) / 14.46 = **-0.851314**; excluded from `closed_only`.
  9. `test_ruling8_sensitivity_both_primaries_per_arm`:

     | arm | `closed_only` n / unadjusted / sensitivity | `mtm_at_horizon` n / unadjusted / sensitivity |
     |---|---|---|
     | A | 3 / -0.619636 / -0.619636 | 3 / -0.619636 / -0.619636 |
     | B | 3 / -0.085956 / -0.468324 | 3 / -0.085956 / -0.468324 |
     | C | 2 / -1.000000 / -1.000000 | 3 / -0.950438 / -0.950438 |

     A = (0.141091 - 1 - 1) / 3. B = (0.147105 - 0.409814 + 0.004841) / 3, sensitivity (-1 - 0.409814 + 0.004841) / 3. C mtm = (-1 - 1 - 0.851314) / 3. What it separates: a flag that is ignored (B sensitivity -0.085956); a flag applied to A (A -1.0); a flag applied to every row of a flagged arm (B -1.0); an mtm line copied from `closed_only` (C mtm -1.0, n 2). On C the sensitivity equals the unadjusted value because CXW's C row already ends at -1.0R; the docstring says so.
  10. `test_ruling8_sensitivity_paired_mtm`:
     - `B-A` rows: CXW 0.147105 - 0.141091 = +0.006014; GTX -0.409814 + 1 = +0.590186; TNA 0.004841 + 1 = +1.004841. Unadjusted mean **+0.533680**. Sensitivity (B flagged on CXW, A never): CXW -1 - 0.141091 = -1.141091, mean **+0.151312**.
     - `C-B` rows: CXW -1 - 0.147105 = -1.147105; GTX -1 + 0.409814 = -0.590186; TNA (C open, B closed) -0.851314 - 0.004841 = -0.856155. Unadjusted mean **-0.864482**. Sensitivity (both sides flagged on CXW): CXW -1 - (-1) = 0, mean **-0.482113**.
     - What it separates: scoring only the left side of `C-B` (-0.864482); scoring A as well as B in `B-A` (+0.531676); scoring only the right side of `B-A` (+0.533680).

### Task 8 -- `feat(shadow-arms): arms artifact + --arms flag (off by default)`
- `output.py`: `ARMS_RESULTS_HEADER = ("arm",) + RESULTS_HEADER + (...)` (section 7), `ARMS_PER_SESSION_HEADER = ("arm",) + PER_SESSION_HEADER`, and `ARMS_PAIRED_HEADER`; writers reuse `_write_csv` and `_assert_ascii`.
- `run_arms` writes `<output_dir>/shadow-arms-<iso>/` with the five files.
- `run.main`: `--arms` (`store_true`, default off). When set, `--output-dir` is REQUIRED (argparse error otherwise; D43, CHARC 13: no default `exports/research` write from an arms run). `--output-dir`'s default becomes `None` and resolves to `Path("exports/research")` ONLY on the flag-off path.
- `arms_summary.md` carries these fixed, ASCII-only statements:
  - "B minus A is the candidate stop with everything it moves (breakeven and MA-staging prices), not a pure stop swap." (RD 7)
  - "Arm C closed_only is a resolution-speed number; never read it alone." (RD 10 ii)
  - "Decision-grade for C: mtm_at_horizon and the paired C-B mtm on >= 60 forward sessions, open share beside each." (RD 10 ii)
  - "The log stops observing 90 sessions after detection; the demand's 126-session horizon does not exist on this log." (RD 10 finding)
  - "UNDETERMINED is the read's call under the v2.2 gate; this file prints its inputs." (section 6)
  - "No arm-B or arm-C number is quoted before RD's golden gate." (lock 5)
- Red:
  1. `test_cli_arms.py::test_flag_off_writes_only_the_four_files_and_no_arms_dir`.
  2. `test_flag_on_requires_output_dir`.
  3. `test_flag_on_writes_five_files_and_not_the_four`.
  4. `test_flag_off_main_output_unchanged`: a main() run vs `run_harness` direct, the bytes equal after the named step (both-modes per recipe 2).
  5. `test_arms_output.py`: `test_arms_headers_exact` (the three CSV headers equal section 7 in order); `test_arms_files_ascii` (all five files encode as ASCII); `test_arms_manifest_keys` (section 7's keys present and `l2_lock_preserved` true).
  6. `test_arms_dir_disjoint.py` (CHARC 13; the REAL functions, a tmp root):
     - a real `run_arms` output dir (its name taken from the returned path, not a literal) beside a `shadow-expectancy-20261201T000000Z/` holding a valid manifest -> `swing.monitoring.research_health._newest_artifact_dir(root)` returns the expectancy dir and `_read_newest_manifest(root)` returns `("ok", ...)` for it;
     - an arms dir ALONE -> `_newest_artifact_dir` is `None`;
     - `swing.pipeline.runner._prune_shadow_expectancy_artifacts(root, keep=0)` leaves the arms dir in place.

### Task 9 -- `feat(shadow-arms): lock1_proof tool`
- `lock1_proof.main(argv)`: `--live-db`, `--base-checkout`, `--base-sha`, `--head-checkout`, `--head-sha`, `--scratch` (scratch and either checkout may not lie inside one another; asserted; every path argument is resolved against the caller's cwd first, R2-2). Both checkouts must already exist (asserted); the tool never creates, moves or removes either one. It runs section 3 B steps 1-6, prints a fixed ASCII report (shas, resolved paths, per-file sha256 and size per side, EQUAL/DIFFER per file, arm-A field-equality row count, the deleted snapshot path) and exits 0 only if everything is equal. It deletes only files it created: `<scratch>/SNAPSHOT_NAME` at teardown, and on a failed snapshot that file and its `-journal`/`-wal`/`-shm` sidecars, all four proven absent before the run (R1-3, R2-1). The output roots `<scratch>/base`, `head` and `head-arms` must be absent (a link or junction counts) and are created fresh (R3-1).
- `_drop_started_iso_utc_line` moves here; `test_lock1_golden.py` imports it (its bytes are unchanged; the golden test is green).
- Red (`test_lock1_proof.py`):
  1. The step removes exactly one line, and raises on 0 or 2.
  2. Two fake checkouts with the same sha -> refuse.
  3. A resolved simulator path outside its checkout -> refuse.
  4. Scratch inside a checkout -> refuse.
  5. Differing bytes -> exit 1 and DIFFER printed.
  6. The module imports no `swing` (a source scan of import lines, plus a `sys.modules` sentinel, as in `test_l2_lock.py`).
  7. `test_run_deletes_only_the_snapshot` (CHARC, `L-CHARC-PLAN` condition 2): a tmp live DB (plain sqlite3, one table), two tmp checkout dirs each holding a sentinel file, and the checkout-proof and child-run steps monkeypatched to succeed with equal bytes. After `main` returns 0: both checkout dirs and their sentinels still exist, the live DB and the per-side output dirs under scratch still exist, and `<scratch>/SNAPSHOT_NAME` no longer exists; `fnmatch(SNAPSHOT_NAME, "swing-pre-*.db")` is False. Red: the tool does not exist before this task; the mutation that adds a `shutil.rmtree(base_checkout)` to teardown makes it fail (recorded in the commit message body).

### Task 10 -- `test(shadow-arms): L2 lock over the new modules`
- `test_l2_lock_arms.py`: the `test_l2_lock.py` pattern applied to (`arms`, `lock1_proof`). It covers the forbidden set (`yfinance`, `schwabdev`, `swing.integrations.schwab`, `swing.data.ohlcv_archive`), the source scan, and also that `lock1_proof` imports no `swing.*`. `test_l2_lock.py` is unmodified.
- Red is proven by a mutation: temporarily add `import yfinance` to `arms.py`, see the test fail, then remove it (recorded in the commit message body).

### Task 11 -- verification (no commit unless a fix is needed)
1. Full fast suite: `python -m pytest -m "not slow" -q` -> green; quote the tail line.
2. `ruff check swing/` -> unchanged (zero `swing/` paths in `git diff --stat 8eeed659..HEAD`, quoted).
3. `lock1_proof.py` with base = `8eeed659` and head = HEAD on a fresh live snapshot; quote the full report. The cell creates the base worktree before (`git worktree add --detach .worktrees/shadow-arms-lock1-base 8eeed659`) and removes it after (`git worktree remove .worktrees/shadow-arms-lock1-base`), both commands and their output in the transcript (section 3 B).
4. One `--arms` run on the same snapshot into scratch; quote the manifest counts (RD 4, RD 1/2, RD 8, the open splits). **No arm-B or arm-C mean is quoted in the return** (lock 5). The golden-gate signals' per-arm rows are extracted for RD's walk.

---

## 6. Declared limitations (each WITH its reason; a reviewer may challenge any)

1. **Arm C's pre-MA exposure.** MA21 is built from post-entry closes only (RD 4), so a row that latches +2R before forward session 21 has no MA exit until then; its only exits before forward session 21 are price stops. Live (prototype): 29 of 92 latched rows, exits `ma_close_below` 23, `breakeven_stop` 4, open 2. Reason: the live window needs the archive, which lock 2 forbids; the chain's own pre-entry closes change 0-1 rows (census). The manifest carries the count and the mix.
2. **The 90-session log end.** The observe step expires a chain at `sessions_since_detection >= 30 + 60` (`swing/pipeline/runner.py:3058-3060`, `swing/config.py:227-228`). So no row has 126 forward bars (max 80), "open at horizon" means "the log ran out", and about 22-24% of mature arm-C rows can never resolve here. Reason: changing the cap is a pipeline change, outside the arc and the lifted posture (RD 10).
3. **Depth is forward bars in the log**, not calendar NYSE sessions. A permanent one-session hole (the non-finite skip, `runner.py` observe step) reduces it by one. Reason: the log is the only bar source (lock 2).
4. **The v2.2 verdict is the read's.** The artifact prints the gate's inputs (age brackets, exit mix, intervals, open shares) and never prints UNDETERMINED or a banked verdict itself. Reason: v2.2 binds the READ (watch standard section 3/5 supplement, item 4), and the winner-resolution window is re-derived per ruleset by the reader.
5. **Era keys** (pre-D84, stage 1, stage 2) are not computed by the tool. Every row carries `run_id` and the read keys eras, as read #6 does. Reason: the era boundaries are RD's, live in the watch standard, and would otherwise be a second copy.
6. **Ruling-8 flagged rows** (10 live) are priced optimistically, with a -1R sensitivity beside both primaries (`closed_only`, `mtm_at_horizon`) per arm and beside the paired `B-A` and `C-B` mtm differences (RD 8, `L-RD-PLAN`). Reason: daily bars do not order the low and the cross.
7. **Zero-incidence clauses.** `no_candidate_stop` and `candidate_stop_at_or_above_entry` are tested on real rows with one named perturbed field. The entry-bar +1R / +2R addition is tested on a labelled synthetic in the real row shape (L-RD-R1Q). Reason: 0 live rows exist; a constructed row is the only discriminator.
8. **Intervals are normal-approximation 95%** (deterministic, no RNG). Reason: they are reproducible across runs; small-n rows are suppressed by the existing floor.
9. **Arm A inside the arms artifact keeps A's semantics** (per-close +2R staging, trail from entry). The arms artifact adds `log_state` and depth to A's rows, but A's nightly files and labels are unchanged (lock 1).
10. **R3-1 (`lock1_proof`, a link or junction planted at an output root): accepted as a limitation, and hardened** (L-CHARC-E1 K1 (a)). Reason: the tool is run by hand by one seat on a scratch that seat names (SS-9's premise); an entry pre-planted inside that scratch is outside what it defends; the fault writes and never deletes. The hardening (the three output roots must be absent, a link or junction counting, and are created with `mkdir(exist_ok=False)`) is verified by its red-first test, the suite and the diff reads at the gates; no counted review round read it, by ruling.
11. **SS-8 (`lock1_proof`): the teardown deletes the snapshot file only.** A sidecar found beside it on a successful run is named in a NOTE line and left in place. Reason: L-CHARC-PLAN condition 2 names the snapshot file as the one path the teardown deletes; the sidecars are proven absent before the run, so a leftover makes the next run in that scratch refuse, never delete; and the snapshot is switched to `journal_mode=DELETE`, so the children's read-only opens leave none. Reopen: the next arc that runs `lock1_proof` as its evidence.
12. **SS-10 (`lock1_proof`): an uncaught exception exits 1, the same code as DIFFER** (malformed child probe output, a missing output file, a CSV without an `arm` column). Reason: the tool is run by hand and its transcript is read; such a run ends on a traceback and prints no `RESULT:` line. **Reading rule: the proof is the line `RESULT: ALL EQUAL`; an exit code without that line proves nothing.** Reopen: the next arc that runs `lock1_proof` as its evidence.

---

## 7. Artifact contract (`shadow-arms-<iso>/`)

- **`arms_results.csv`**: `arm` + the 11 `RESULTS_HEADER` fields + `stop`, `risk_per_share`, `holding_sessions`, `forward_sessions`, `depth_bucket`, `log_state`, `mtm_r`, `mtm_r_favorable`, `closed_only_r`, `closed_only_r_favorable`, `entry_bar_stop_touched`, `stopped_on_entry_bar`, `latched_2r_session`, `ma_existed_at_latch`, `entry_bar_reached_1r`, `entry_bar_latched_2r`. One row per priced (arm, signal); 4-dp formatting as `results.csv`.
- **`arms_per_session.csv`**: `arm` + `PER_SESSION_HEADER`.
- **`arms_paired.csv`**: `pair`, `run_id`, `ticker`, `hypothesis`, `forward_sessions`, `depth_bucket`, `log_state`, `left_terminal`, `right_terminal`, `left_mtm_r`, `right_mtm_r`, `diff_mtm_r`, `both_closed`, `diff_closed_only_r`. One row per intersection signal per pair.
- **`arms_manifest.json`** (sorted keys, ASCII):
  - `harness_version`, `arms_contract_version: 1`, `source`, `started_iso_utc`;
  - `params` (A's params + `arm_policies`: each `ExitPolicy` as a dict);
  - `funnel_by_arm`, `scorecard_by_arm` (the unchanged `build_hypothesis_scorecard` per arm);
  - `primaries` (each `closed_only` and `mtm_at_horizon` mean carries `ruling8_minus1r_mean` beside it), `age_brackets`, `open_split`, `paired` (each mean `mtm_r` difference carries `ruling8_minus1r_mean` beside it);
  - `counts`: `pre_ma_latch`, `entry_bar`, `ruling8` (per arm: `stopped_on_entry_bar`, `entry_bar_stop_touched`);
  - `l2_lock_preserved: true`.
- **`arms_summary.md`**: Task 8's fixed statements, then per arm x hypothesis the primaries with the ruling-8 -1R sensitivity beside each, the age brackets, the open split, the paired tables with the sensitivity beside each mtm difference, and the counts.

---

## 8. Test roster (count by file)

| file | tests |
|---|---|
| test_lock1_golden.py | 3 |
| test_resolve_signal.py | 8 (Task 2) + 2 (Task 7a) = 10 |
| test_simulator_arms.py | 3 (Task 3; the validation test has 9 cases) + 8 (Task 4) + 12 (Task 5: items 1-8, 9a, 9b, 10, 11) = 23 |
| test_arms.py | 6 (Task 6) + 11 (Task 7b: items 1-4, 5, 5b, 6-10) = 17 |
| test_constants_arms.py | 4 |
| test_cli_arms.py | 4 |
| test_arms_output.py | 3 |
| test_arms_dir_disjoint.py | 3 |
| test_lock1_proof.py | 7 |
| test_l2_lock_arms.py | 2 |
| **total new** | **76** |
