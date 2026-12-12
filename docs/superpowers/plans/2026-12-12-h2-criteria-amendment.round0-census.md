# H2 decision-criteria amendment (migration 0044) -- round 0: premise + fork census

**Arc:** the H2 criteria amendment, V2.1 section VII.F. **Unit:** writing-plans round 0 (no Codex, no plan).
**Base:** `5235a7d5` (main HEAD at dispatch). **Worktree:** `.worktrees/h2-amendment`, branch `h2-amendment`.
**Inputs read in full:** `docs/implementer-dispatch-recipe.md` (main), `CLAUDE.md`, `docs/phase22-h2-criteria-amendment-commissioning-brief.md`, the demand `docs/rd-demand-h2-criteria-amendment.md` at `d97d514b` (the `b731182f` version is void and was not used), migration 0034 and its test, the `BackupGateSpec(33, ...)` row and the gate machinery in `swing/data/db.py`, `swing/metrics/cohort_intent.py`, `tests/metrics/test_cohort_intent.py`. Also read because the census led there: migration 0041 section 8 (the `hypothesis_registry` barriers), `scripts/schema_manifest.py`, `tests/data/_migration_text.py`, `tests/data/test_backup_gate_table.py`, the three metrics templates.

---

## 1. Pinned bytes -- MATCH

**Extraction rule (mine, bytes throughout):** `git show d97d514b:docs/rd-demand-h2-criteria-amendment.md` captured as raw bytes (also re-run through `git cat-file -p` piped to Python `sys.stdin.buffer`); split on `b'\n'`; select the lines starting `b'> '` (exactly ONE such line in the file, and it starts `b'> Mean R-multiple'`); drop the two-byte `b'> '` prefix; no CR present (file CR count 0), no trailing newline included. Nothing decoded with the cp1252 default at any step.

| measure | value |
|---|---|
| length | **886 bytes** |
| pure ASCII | yes (and the whole demand file is ASCII: 5106 bytes, 0 bytes > 127) |
| double spaces | 0 |
| sha256 | **`48c9e4b7baefef99021bfed315cb916e2b9e0459385ab656294b8e70d23a2241`** |

Equal to the brief's and the demand's value. No STOP.

**Bytes the migration's SQL literal must handle (0034's text had neither):**
- **Two apostrophes** -- `hypothesis's` (offset 224) and `cohort's` (offset 547). Inside a SQL string literal each must be written `''`; the stored value carries one `'`. A missed doubling is a parse error, a wrong doubling is a stored `''` -- the sha256 test catches the second, the runner the first.
- One `;` inside the literal (0034's literal also had one; the runner and 0034's statement splitter already handle that shape).
- No double quote, no backtick, one `%`.

**The COHORT sentence by rule** (from `COHORT:` to the first `.` after it; `COHORT` occurs once in the text): 262 bytes, sha256 `a62d3cd24ff044f9bedc77b65767e53abbd0b3b7aa4360872433dcac276b3b84`:

> COHORT: the 10 are the closed trades carrying this hypothesis's label, counted as the registry reader counts them on the amendment date; every entry intent counts except unintended_execution, which counts toward no cohort, and the pre-epoch trade 14 is included.

## 2. The live row -- brief claims CONFIRMED

Read with plain `sqlite3.connect('file:C:/Users/rwsmy/swing-data/swing.db?mode=ro', uri=True)`; never `swing`'s `connect`.

- **Schema version:** `schema_version` table = **43** (one row). `PRAGMA user_version` = 0 (the repo does not use it).
- **Row count by name** `'Near-A+ defensible: extension test'`: **1**.

**id 2 (H2), every column:**

| column | value |
|---|---|
| name | `Near-A+ defensible: extension test` |
| statement | `Watch-bucket candidates failing ONLY proximity_20ma produce edge within 25% of A+ baseline` |
| target_sample_size | 10 |
| decision_criteria | `Mean R-multiple within 25% of A+ baseline mean` (46 bytes, sha256 `1dba6609eb2e8978719c0fd24c6e58c2f974a4a85818c66155e368d53a21452b`) |
| status | `active` |
| consecutive_loss_tripwire | 4 |
| absolute_loss_tripwire_pct | 5.0 |
| created_at | `2026-04-25` |
| status_changed_at | `2026-05-12T17:22:56.143` |
| status_change_reason | `operator gate S4 revert to baseline` |
| notes | NULL |
| preregistered_decision_criteria | **NULL** |

The original equals the brief's literal and the 0008 seed (`0008_hypothesis_registry.sql:57`) byte for byte. **Fixture note:** a fresh chain seeds id 2 with `status_changed_at`/`status_change_reason` NULL; the live row has both set. Those are the writer's UPDATE set, which `trg_hr_immutable` permits, so a live-shaped fixture sets them by plain UPDATE.

**ids 1, 3, 4, 5 (shape, for the byte-equal-before-and-after assertion):**

| id | name | status | decision_criteria (bytes, sha256 prefix) | preregistered |
|---|---|---|---|---|
| 1 | A+ baseline | active | 577, `6bdd723c` (the 0034 amended text) | non-NULL (`Mean R-multiple > 0; lower-bound Wilson CI on win rate > 30%`) |
| 3 | Sub-A+ VCP-not-formed | closed-target-met | 32, `7f61fc0c` | NULL |
| 4 | Capital-blocked: smaller-position test | active | 68, `f3392dc8` | NULL |
| 5 | Broad-watch baseline | active | 461, `7ad13651` | NULL; `notes` carries a non-ASCII `§` (compare as `str`/bytes, never print through cp1252) |

**Triggers on `hypothesis_registry` at v43 (live):** `trg_hr_no_delete`, `trg_hr_no_replace`, `trg_hr_immutable` -- all from migration 0041. See fork F1: `trg_hr_immutable` refuses the amendment UPDATE.

## 3. Reader check -- sentence and reader AGREE in every case; no STOP

Read `swing/metrics/cohort_intent.py` at base, then called the real functions from the worktree (`PYTHONPATH=.`, module path printed as the worktree's file; throwaway, not committed). `ENTRY_INTENTS` = `{standard, hypothesis_test_by_design, unintended_execution}` (read from `swing.data.models`, so the table covers every member plus NULL).

| entry_intent | by READ (`trade_counts_toward_cohort`, H2) | by CALL (no registry arg / with the 5 registered names) | the demand's COHORT sentence | agree |
|---|---|---|---|---|
| `standard` | clause (4) does not exclude; `cohort_entry_intent(H2)` is None -> True | True / True | "every entry intent counts" -> counts | yes |
| `hypothesis_test_by_design` | same path -> True | True / True | counts | yes |
| `None` | same path -> True | True / True | counts (RD's section 5 reads NULL as included; the brief requires True) | yes |
| `unintended_execution` | excluded first by `CONTRACT_EXCLUDED_ENTRY_INTENTS`, for every cohort -> False | False / False | "except unintended_execution, which counts toward no cohort" | yes |

- `_CRITERION_MANDATED_INTENT` = `{'A+ baseline': 'standard'}`: **no H2 entry**.
- `cohort_intent_authority(H2)` = **`epoch_contract`** (with and without `registered_names`); `cohort_entry_intent(H2)` = None; `cohort_excluded_entry_intents(H2)` = `('unintended_execution',)`.
- The sentence's two factual anchors, checked on live (`mode=ro`) through the real SQL reader `list_trades_for_cohort(hypothesis_label=H2, exclude_entry_intents=...)`: H2-labelled trades are 14 BULZ, 21 LQDA, 22 ORKA, 26 NRIX (reviewed) and 29 SG, 30 SN, 31 MGNI (managing), all `hypothesis_test_by_design`; `count_per_cohort` gives H2 = **4**. **Trade 14 is included** by the reader today. The one `unintended_execution` trade is 20 AMN, `hypothesis_label` NULL. Both match demand sections 5 and 7.

## 4. Mirror sweep

**Method.** (a) One word-grep for the literal `43` (`grep -rnwI "43"` over `swing/ tests/ scripts/`, `*.py *.sql *.toml *.ps1 *.json`): 181 lines in 69 files, every line read and classified; (b) separate greps for forms a word-grep cannot see: `v43`, `_43`, `_is_43`, `schema...43`, `version = 43`, and forward references `0044`/`v44`/`_is_44`/`== 44`; (c) `EXPECTED_SCHEMA_VERSION +/- N` derivations; (d) every test that globs or text-reads the migrations directory (`glob(...sql)`, `head_create_statement`, `create_statement_in`); (e) every test asserting H2's current text or `preregistered_decision_criteria` at head; (f) tests reading docs. **What it proves:** (a)-(c) bound the version-literal family; a token grep bounds from below only, so the classification below is by READ of each hit, and the counts carry their method. (d)-(e) are the content-coupled sites a version grep cannot see.

**Count (mechanical):** lines matching `== 43` / `<= 43` / `43 if` / `= 43` in (a), minus `target_version=43`: **52**. Of these, 4 are unrelated (`db.py:133` is the constant itself; `test_b7_failure_mode_schema.py:183` is a `pattern_evaluation_id`; `test_migration_0043...:777,955` assert 0043's own explicit-target result). **48 test lines in 36 test files are head-tracking literals that must change.**

| site | class | note |
|---|---|---|
| `swing/data/db.py:133` `EXPECTED_SCHEMA_VERSION = 43` | must-change | -> 44, plus a `# v44 (...)` entry in the version comment block above it (house convention) |
| `swing/data/db.py` gate table `_PRE_MIGRATION_BACKUP_GATES` (ends at `BackupGateSpec(42, "d108", ...)`, line 881) | must-change | new row `BackupGateSpec(43, ...)`; a new expected-tables constant; a new `_<stem>_backup_gate = _bind_gate_wrapper(43)` (the closure test requires the wrapper; pattern at `db.py:1072-1081`). `hypothesis_registry` IS already in `PHASE22_D108_PRE_MIGRATION_EXPECTED_TABLES` (measured: True, 44 names) |
| `tests/data/test_backup_gate_table.py` `POST_BASE_ROSTER` (ends at the 42 row, line 124) | must-change | add the 43 row; `test_i_the_ungated_pre_versions_...` iterates to `EXPECTED_SCHEMA_VERSION + 2` against `ALL_ROSTER`, so a missing row is red |
| `tests/data/schema_manifest_head.tsv` header `# schema_version 43` | must-change (regenerated) | `python scripts/schema_manifest.py --write` in the migration commit; expected object diff: ZERO lines (see F1 on why the manifest cannot prove the trigger byte-equal) |
| 48 head-tracking literal lines: `test_22a_task2_migration_0037.py:104,141`; `test_b7_failure_mode_schema.py:45`; `test_db_v8.py:118`; `test_migration_0010_trade_chart_pattern.py:18`; `test_migration_0012.py:38`; `test_migration_0013.py:27`; `test_migration_0015_finviz_api_calls.py:18,59`; `test_migration_0016.py:38`; `test_migration_0017.py:44,49`; `test_migration_0018.py:65,70`; `test_migration_0019_atomic_apply.py:65,70`; `test_migration_0025_phase16.py:29`; `test_migration_0026_broad_watch_baseline.py:26`; `test_migration_0027_entry_intent.py:45`; `test_migration_0028_watchlist_pin.py:25`; `test_migration_0030_yfinance_calls.py:34`; `test_migration_0031_untracked_broker_position.py:56`; `test_migration_0032.py:56`; `test_migration_0033.py:142`; `test_migration_0034_h1_criteria_amendment.py:664`; `test_migration_0035_fills_trades_price_divergence.py:68`; `test_migration_0036_provenance_corrections.py:85,89,207`; `test_migration_0038_attempt_identity.py:91`; `test_migration_0039_provenance_corrections_tier2.py:182`; `test_migration_0041_census.py:217` (+ its comment at 215); `test_migration_0041_fi6_pins.py:169`; `test_migration_0041_header.py:68`; `test_migration_0041_writers.py:179`; `test_migration_0042_watch_fire_relabel.py:596`; `test_migration_0043_watch_fire_fill_unset.py:972`; `test_no_schema_change_v3.py:15`; `test_phase13_t3_sb1_prerequisite.py:55,200`; `test_temporal_log_migration.py:30`; `test_v20_migration.py:233,236,832`; `test_v21_migration_trade_backlinks.py:739,804`; `test_v23_migration.py:115` | must-change (body literal 43 -> 44; NO rename -- names are already `_is_head` or migration-own; the version-mirror gotcha forbids a rename in the bump commit) | d108's bump (`b9f5905a`) moved 46 such lines in its migration commit; 48 today |
| `tests/data/test_no_schema_change_v3.py:53` ceiling `<= 43` (+ the comment list ending "d108 adds 0043") | must-change | the guard's own comment says the bump belongs in the migration's commit |
| `tests/data/test_migration_0043_watch_fire_fill_unset.py:973-974` `migrations[-1] == M0043` | must-change (structural, not a literal) | becomes false the moment 0044 exists. Keep the 0043-own-text assertions (975-984: its `version = 43` ending, its gate-row header, its two trigger head twins -- `head_create_statement` for the two `provenance_corrections` triggers still resolves to 0043 since 0044 does not re-create them); re-scope only the `migrations[-1]` line |
| `tests/metrics/test_tier.py:518-519`; `tests/web/test_view_models/test_hypothesis_progress_card_vm.py:175-176`; `tests/integration/test_phase10_bundle_c_e2e.py:269` (all assert H2's criterion `== "Mean R-multiple within 25% of A+ baseline mean"` on an `ensure_schema` HEAD DB) | must-change (content-coupled; RED at v44) | re-pin to the amended constant (equality, as H1's sites do with `AMENDED_H1_DECISION_CRITERIA`) |
| `tests/web/test_routes/test_metrics_routes.py:247,424` (`"Mean R-multiple within 25% of A+ baseline mean" in body`) | must-change (content-coupled; would stay GREEN VACUOUSLY) | at v44 the original renders inside the H2 `<details class="preregistered-criterion">`, so the substring is still in the body while now meaning "the superseded original". Re-ground: assert an amended-text segment for the live criterion and, separately, the original inside the provenance affordance |
| `tests/metrics/test_cohort_intent.py` `_NON_H1` parametrized tests | unrelated-but-extended | they already assert True for standard/by_design/None on H2 and stay green; the new H2 tests (clause containment + whole-criterion equality + the unintended_execution False case) are additions, not edits |
| `EXPECTED_SCHEMA_VERSION - 1` / `- 16` derivers: `tests/cli/test_22f_b04_db_migrate_post_commit.py`, `tests/cli/test_22f_r2_01_db_migrate_tail_closes.py`, `tests/data/test_22f_d39_apply_migration.py`, `tests/data/test_22f_r2_08b_ensure_schema_close.py`; loops to `EXPECTED_SCHEMA_VERSION + 1/2`: `tests/cli/test_db_migrate_single_backup.py:251,372`, `test_backup_gate_table.py:167,218` | head-tracking (move automatically) | they will EXERCISE 0044 (a v43 world migrated one step, a firing gate at 43, proxied verbs). Behavioural coupling: the suite run is the check, no edit expected |
| `tests/data/test_22a2_barrier_drop_scan.py` | unrelated | keyed on the two `candidates` barrier tables only; does not see `hypothesis_registry` |
| `tests/data/test_entry_intent_drift.py:132-141` (scans `swing/**/*.sql` and `*.py` for a QUOTE-ADJACENT member token) | unrelated, with a constraint | 0044's literal and the new Python constant contain `unintended_execution`, `hypothesis_test_by_design` mid-string; they match only if a `||` fragment or a Python line-split makes the token a whole quoted string. Constraint for the plan: no fragment boundary may isolate a member token |
| `tests/trades/test_22b_preconditions.py:145` (classifies every migration's writes) | unrelated | 0044 writes `hypothesis_registry`, not `trades`; the classifier already parses 0041's trigger DDL and 0034's literal-with-`;` |
| `head_create_statement` consumers (11 files) | unrelated | none targets a `trg_hr_*` name (enumerated every call); after 0044, `head_create_statement('trg_hr_immutable')` resolves to 0044 -- nothing asserts it is 0041 |
| `_LINE_START_COMMENT_RE`-based manifest | n/a | see F1 |
| `test_db_v3.py:139`, `test_db_v6.py:215`, `test_migration_0011/0012` globs | unrelated | apply migrations `<= 3` / `<= 5` / by own number |
| docs read by tests: `tests/docs/_contract_reader.py` (`docs/training-epoch-intent-contract.md`), `tests/integration/test_l2_lock_source_grep.py` (`docs/schwab-v3-endpoint-diff.md`), `test_22a_al3_closure.py`/`test_22a_canonicalizer_version_closure.py` (one named 2026-08-24 plan file each) | unrelated | none carries a schema version; the census file added here is not read by any of them |
| `scripts/` | unrelated | zero literal-43 hits; `schema_manifest.py` reads the version from the DB it builds |
| `swing/` outside db.py | unrelated | literal-43 hits are a column index (`repos/trades.py:844,890`), a measured count (`latches/constants.py:358`), a fill count (`trades/exit_auto_fill.py:1260`), and the `db.py:459` "43 names" table count |

Stale prose noticed in head-tracking tests, NOT in scope (instrument residue, no assertion depends on it): `test_v20_migration.py:237` message says "must equal 41 ... (22-I, migration 0041)"; `test_migration_0013.py:25`, `test_migration_0016.py:36`, `test_migration_0010...:16` comments say "migration 0023 advanced schema_version to 23".

## 5. Kept claims (premises the plan carries forward unchanged)

| kept claim | mechanic that makes it true | surface measured on |
|---|---|---|
| The amendment does not change who is counted (4/10 before and after) | No production code branches on `decision_criteria`: every read is a verbatim pass-through to a render or CLI echo; cohort membership is keyed on the hypothesis LABEL and `entry_intent` | READ of all 40 `decision_criteria` lines in `swing/**/*.py` and all 8 `FROM hypothesis_registry` SELECTs; live count by the real reader = 4 |
| H2 stays `epoch_contract`, no mapping entry | `_CRITERION_MANDATED_INTENT` has one key; the migration does not touch Python | the module at base + live call |
| The amended text is stored single-line, as 0034's was | the demand gives it as one line; the sha256 is computed over that line | section 1 |
| `hypothesis_registry` is in the gate's required table set | the D108 floor was MEASURED from v40 `sqlite_master` and contains it | `'hypothesis_registry' in PHASE22_D108_PRE_MIGRATION_EXPECTED_TABLES` -> True |
| The rendered pre-registered original appears for H2 with no code change | the three templates test `preregistered_decision_criteria is not none` per row | templates read (`hypothesis_progress_card.html.j2:75`, `tier_comparison.html.j2:118`, `deviation_outcome.html.j2:77`) |

## 6. Forks -- four, each with ONE ruling seat

### F1 -- `trg_hr_immutable` must be dropped and re-created around the UPDATE. Seat: **CHARC.** (A premise correction to the brief as well as a fork.)

**Finding.** The brief says follow 0034 "clause for clause". At v43 that FAILS: migration 0041 (`0041_replace_exposure_sweep.sql:632-650`) added `trg_hr_immutable`, a `BEFORE UPDATE` barrier freezing every column outside the writer's set (status, status_changed_at, status_change_reason) -- including `decision_criteria` and `preregistered_decision_criteria`. 0034 predates it. Its own body says how an amendment is done: *"a formal amendment of a pre-registered hypothesis is a MIGRATION that DROPs and re-CREATEs this twin around its UPDATE (0034 is the precedent), never a writer."* So 0044 is the FIRST migration to do this. The brief's scope ("no new table or column"; CHARC's gate "none added, removed or changed") and its tripwire pass do not mention a trigger drop/re-create. `tests/data/test_migration_0041_writers.py:503-519` already pins that both UPDATEs are refused at v41+.

**Measured mechanic:** 0041's source text of `trg_hr_immutable` (`create_statement_in`) equals the live stored `sqlite_master.sql` byte for byte: 1213 bytes, sha256 `e1394e1450158ade2a8faab1b304cc4203b48aeeff84529f4027b05f55afb4c2` (the two sibling `trg_hr_*` also equal). So a verbatim copy reproduces the stored object. **The schema manifest CANNOT prove that:** `scripts/schema_manifest.py:80` drops every indented `--` line and collapses whitespace before hashing, so a re-created trigger with a changed comment or spacing hashes identically.

- **A (recommended):** inside 0044's transaction, after the preflight: `DROP TRIGGER trg_hr_immutable;` -> preserve -> amend -> re-`CREATE` it with text byte-identical to 0041's (comment included) -> postcheck (also asserting the trigger exists). Tests: (i) 0044's `CREATE` text equals `create_statement_in(M0041, 'trg_hr_immutable')`; (ii) `sqlite_master.sql` of all three `trg_hr_*` byte-equal at v43 and v44 (the byte proof the manifest cannot give); (iii) a refused preflight leaves the trigger present (DDL rolls back with the transaction, through the real runner); (iv) at v44 an in-place `UPDATE ... SET decision_criteria` is still refused by `trg_hr_immutable` (barrier re-armed, behavioural). The header names the drop/re-create and its reversibility (re-run 0041:632-650).
- **B:** re-create with the comment updated to cite 0044. Changes the stored `sql` (a schema-object change CHARC's gate expects to be absent) while the manifest stays equal -- the one change the manifest is blind to. Not recommended.
- **C:** keep the trigger and fail. Not viable.

### F2 -- the hard-coded "H1 amended by migration 0034" markers become incomplete. Seat: **CHARC** (arc scope).

Three operator-facing strings name only H1/0034: `hypothesis_progress_card.html.j2:67` (`Decision criteria (registry-frozen; H1 amended by migration 0034)`), `tier_comparison.html.j2:108` (same label, one per table), `deviation_outcome.html.j2:9-10` (intro: "the A+ baseline criterion was amended by migration 0034"). At v44 the H2 column/card shows an amended criterion plus a "Pre-registered criterion (superseded)" expander under a label naming only H1. Brief section 2.5 puts reader and metric changes out of scope; a template string is a render change. `test_metrics_routes.py:443-444` pins `"amended by migration 0034"`.
- **A (recommended):** in scope as a prose-only edit to the three strings (e.g. `H1 amended by migration 0034; H2 by migration 0044`), test extended to assert both. No VM, reader or metric change. It stops the arc shipping a known-incomplete operator-facing claim.
- **B:** out of scope; banked with an owner and trigger. The data-driven expander already shows H2's provenance; only the label under-describes.

### F3 -- where the H2 cohort-clause constant lives, and the docstring sentence it falsifies. Seat: **RD** (the authority model is his binding design note).

`cohort_intent.py:27` says the non-H1 cohorts' "criteria say nothing about intent, so their predicate follows from the training-epoch intent contract". At v44 H2's criterion does speak about intent (descriptively). The brief requires a constant for the complete sentence, "as H1's is", while H1's lives in this module because the mapping encodes it, and H2 gets no mapping entry.
- **A (recommended):** `H2_COHORT_CLAUSE` in `swing/metrics/cohort_intent.py` beside `H1_COHORT_CLAUSE`, with a comment saying it is DESCRIPTIVE: it grounds no `_CRITERION_MANDATED_INTENT` entry and H2's authority stays `epoch_contract`; it is pinned so that a future amendment changing what the sentence says fails a test. The docstring's section 2 sentence is corrected to say H2's amended criterion restates the epoch-contract count in its own words. Production edit is prose plus one constant: no behaviour change.
- **B:** the constant lives only in the 0044 test module (like `AMENDED_H1_DECISION_CRITERIA`), no production edit, and the docstring sentence stays false.

Both options use the same test pair: whole-criterion EQUALITY against the sha-pinned amended constant (the H1 Codex-R7 rule: containment alone lets a later sentence contradict the clause), plus clause containment, plus the reader table of section 3 through the real function.

### F4 -- the brief's "two rows with the name" refusal case is schema-prevented. Seat: **CHARC** (gate/test design).

`hypothesis_registry.name` is `NOT NULL UNIQUE` (0008; the live DDL in section 2), and `trg_hr_no_replace` refuses any INSERT whose name exists. A second same-name row cannot be planted on a real v43 DB.
- **A (recommended):** drop that discriminator and cite the constraint in the plan (the recipe's schema-prevented rule), keeping the preflight's `COUNT(*) ... = 1` form (it is correct either way). The other three refusal cases stay: zero rows, an already-amended row (non-NULL preservation), a one-character drift. Planting each needs the existing `tests/_22i_guard_seam.guards_dropped` seam, because the v43 barriers refuse them by DML (precedent: `test_d29_intent_filter_readers.py:294`, `test_cohort_provenance_write.py:1656`).
- **B:** additionally test the preflight's predicate SQL against a scratch table built without `UNIQUE` (cheap, tests the predicate rather than a world the schema forbids).
- **C:** rebuild `hypothesis_registry` without `UNIQUE` on a test DB and run the real migration. This tests an impossible world at real cost. Not recommended.

## 7. Decisions the precedent settles (stated for the plan, not routed)

- Gate row `BackupGateSpec(43, "h2-amendment", H2_AMENDMENT_PRE_MIGRATION_EXPECTED_TABLES, "_h2_amendment_backup_gate", "pre-h2-amendment")`, `creator_alias=None` (post-D50 rows carry none). The constant `= set(PHASE22_D108_PRE_MIGRATION_EXPECTED_TABLES) | {"hypothesis_registry"}`: the explicit union is a belt, mirroring 0034's "a gate that does not require the one table its migration amends is not a belt", even though the member is already present. Clause `pre == 43 AND target >= 44` lives once in `_run_pre_migration_gate`.
- Preservation by hard-coded LITERAL, never `SET preregistered = decision_criteria` (0034's idempotency argument). Preserve first, then amend. Targeted by name. Temp-table named-CHECK guards. Postcheck: length 886 (ASCII, so characters = bytes), preserved equals the literal, the two differ, still exactly one row; byte proof in the test suite (SQLite has no sha256). Explicit `BEGIN;`/`COMMIT;` (gotcha #9).
- Literal layout: the demand has no wrap points, so 0034's "split at the brief's wrap points" rule has nothing to follow. The plan splits `||` fragments at sentence boundaries, one trailing space each, apostrophes doubled; the sha256 test is the referent. Constraint from section 4: no fragment may be exactly an `ENTRY_INTENTS` member.
- Migration commit carries: the SQL, the version bump, the gate row and wrapper, the 48 literal moves, the ceiling, the 0043 `migrations[-1]` re-scope, the roster row, the regenerated manifest, and the five content-coupled H2 sites. No renames.
