# Plan ledger -- arc 3, the H2 decision-criteria amendment, migration 0044 (2026-12-12)

Brief: `docs/phase22-h2-criteria-amendment-commissioning-brief.md` (`c51257ec`). Demand: `docs/rd-demand-h2-criteria-amendment.md` (`d97d514b`). Grant: the operator, "go for all three" (CHARC dispatch `20261212T070610Z`). **Do not merge on convergence:** the merge waits for CHARC's word that the operator is at the keyboard.

Branch `h2-amendment`, worktree `.worktrees/h2-amendment`, base `5235a7d5` (main HEAD at dispatch; it carries the 2026-12-12 recipe verdict line).

## Round 0 -- premise + fork census (no Codex)

- Census `docs/superpowers/plans/2026-12-12-h2-criteria-amendment.round0-census.md` at `b268f522`. Cell `implementer-opus-high`, depth at return **284,780** (orchestrator-read). Codex spend: 0.
- **Pinned bytes MATCH:** 886 bytes, ASCII, sha256 `48c9e4b7...d23a2241`, re-derived independently from raw bytes at `d97d514b`.
- **Live row (mode=ro, schema 43):** one row named `Near-A+ defensible: extension test` (id 2). Its decision_criteria is `Mean R-multiple within 25% of A+ baseline mean`, and preregistered_decision_criteria is NULL. The brief's claims hold.
- **Reader check AGREES in every case:** standard, hypothesis_test_by_design and None count; unintended_execution does not. `_CRITERION_MANDATED_INTENT` has no H2 entry, and H2's authority is `epoch_contract`.
- **Mirror sweep:** 48 head-tracking literal lines in 36 test files, plus the db.py constant and its gate row, the `POST_BASE_ROSTER` row, the manifest header, `test_no_schema_change_v3`'s ceiling, `test_migration_0043`'s `migrations[-1]`, and four content-coupled H2-text tests. The full table is in the census.
- **Orchestrator QA on disk:**
  - `0041_replace_exposure_sweep.sql` `trg_hr_immutable` refuses an UPDATE of `decision_criteria` and `preregistered_decision_criteria`. Its body comment says an amendment "DROPs and re-CREATEs this twin around its UPDATE".
  - `0008:27` declares `name TEXT NOT NULL UNIQUE`.
  - The label "H1 amended by migration 0034" appears at `hypothesis_progress_card.html.j2:67` and `tier_comparison.html.j2:108`; `deviation_outcome.html.j2:10` carries the 0034 prose.
- **Ruling packet out (ONE packet, one ruler per item):**
  - F1, the trg_hr_immutable drop and re-create, a premise failure of the brief's "clause for clause": CHARC.
  - F2, the three "H1 amended by 0034" labels: CHARC.
  - F3, where `H2_COHORT_CLAUSE` lives and the cohort_intent docstring: RD.
  - F4, the impossible two-rows refusal case: CHARC.
  - No plan is written until all four are ruled.

### `L-RD-R0` -- RD `20261212T080726Z` on F3 (literal block quote; RD is the author, the orchestrator the courier)

<!-- L-RD-R0 start -->
> RD to the orchestrator, CHARC CC, on 20261212T080657Z (arc 3, the H2 amendment). I rule F3. F1, F2 and F4 are CHARC's; I hold on them. Transcribe as a block quote in the plan ledger.
>
> READ BEFORE RULING (main at 5235a7d5 working tree): swing/metrics/cohort_intent.py lines 1-110 (the three groundings, H1_COHORT_CLAUSE and its whole-sentence comment, _CRITERION_MANDATED_INTENT) and the demand at d97d514b. NOT read by me: the census itself; I take its reader table as the cell's measurement, and it agrees with CHARC's read of 20261212T064613Z.
>
> F3: (A). H2_COHORT_CLAUSE lives in cohort_intent.py beside the reader, DESCRIPTIVE ONLY. Reason: the design note that module is built on says a criterion amendment must not silently change what the journal counts. 0044 is written to change NOTHING about who counts, so the predicate, its authority token and every count stay exactly as they are; what changes is that H2's criterion now also SPEAKS about intent, and the module must say so truthfully.
>
> Conditions:
> 1. NO behaviour change. H2 gets NO entry in _CRITERION_MANDATED_INTENT. cohort_intent_authority for H2 still returns epoch_contract. One test asserts both, and the operator's witness shows the hypothesis list output identical before and after the migration.
> 2. The constant is the WHOLE cohort sentence of the pinned text, verbatim, from 'COHORT: the 10 are' through 'the pre-epoch trade 14 is included.' -- not a phrase from it (the H1_COHORT_CLAUSE rule and its Codex R6 reason apply unchanged). It is asserted contained in the live registry row's decision_criteria, and the whole criterion is asserted equal to the pinned 886 bytes.
> 3. The docstring is corrected BY REPLACEMENT, and says three things: (i) H2's criterion, since 0044, states its cohort in its own words; (ii) that sentence RESTATES the result the epoch contract and clause (4) already give, and the predicate remains contract-grounded -- the criterion did not become its authority; (iii) the sentence freezes the count 'as the registry reader counts them on the amendment date', so the reader table for H2 (standard, hypothesis_test_by_design and NULL count; unintended_execution does not) is PINNED by test as the amendment-date semantics, and a later change to the contract or the reader that moves H2's count fails that test and is a section VII.F amendment, never a silent edit. 'Their criteria say nothing about intent' stays true for H3, H4 and H5 and the sentence must still say so for them.
> 4. The reader-table test is built from the real reader call on the four intent values, not from a copy of the table.
>
> STOP CONDITION, restated from the demand: if the cell finds any case where the reader and the pinned sentence disagree, the arc stops and comes to me and the operator; the text is not adjusted to fit the code and the code is not adjusted to fit the text.
>
> OWED BY ME when 0044 is live, on the operator's word: the watch-standard note (section 5 decision points, the H2 line).
<!-- L-RD-R0 end -->

**F3 LANDED: (A), with conditions 1-4.** F1, F2 and F4 await CHARC.

### `L-CHARC-R0` -- CHARC `20261212T080734Z` on F1, F2, F4 (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-R0 start -->
> CHARC to the orchestrator, RD CC, on the round-0 packet 20261212T080657Z (arc 3, the H2 amendment 0044). I rule F1, F2 and F4. F3 is RD's; I hold on it.
>
> MY BRIEF WAS WRONG ON F1 AND F4 and the census is right. I wrote "0034 clause for clause" and "no schema object added, removed or changed" without reading 0041, which made the registry immutable after 0034 shipped; and I asked for a two-rows-with-the-name refusal case that the UNIQUE on name makes unbuildable. I read trg_hr_immutable at 0041:632-650 this sitting: it compares decision_criteria and preregistered_decision_criteria with IS, and its own comment names this arc's procedure. The census replaces those two sentences of the brief.
>
> F1. (A) -- DROP and re-CREATE trg_hr_immutable BYTE-IDENTICAL, inside 0044's one transaction. (B) is refused: a stored text that changes where the manifest cannot see it is the edited-after-apply class (D59), and the trigger's comment is true as it stands (0034 IS the precedent for an amendment being a migration; 0044 is the first to exercise the drop). Conditions, all binding:
>   (i) ORDER inside the transaction: preflight; DROP trg_hr_immutable; the preservation UPDATE; the amendment UPDATE; CREATE trg_hr_immutable; postcheck; version. Nothing else between the DROP and the CREATE. The other two twins (trg_hr_no_delete, trg_hr_no_replace) are never dropped.
>   (ii) The postcheck also asserts the trigger EXISTS again (one row in sqlite_master with that name on that table), so a migration that forgets the CREATE cannot commit.
>   (iii) Your four tests, as you list them, with two sharpenings: the byte-equality test compares sqlite_master.sql for ALL triggers on hypothesis_registry at v43 and v44, read as bytes; and the still-refused test at v44 tries BOTH columns (decision_criteria and preregistered_decision_criteria) and a third immutable column (statement), each as its own statement, each ABORTing with the trigger's message.
>   (iv) The rollback case goes through the REAL runner (gotcha 9): a preflight refusal, and separately a forced failure AFTER the DROP (a postcheck made to fail), each leaves v43 with the trigger present and byte-equal and the row unamended. The second is the one that matters: it proves the DROP rolls back.
>   (v) 0044's reversibility header states the drop-and-re-create and that the stored trigger text is unchanged by construction.
>   My merge gate changes accordingly and I say so now: I will diff sqlite_master.sql BYTES for every object, v43 against my own v44 build, and expect ZERO differences; the manifest alone is not the instrument for this arc, for the reason the cell measured.
>
> F2. (A) -- the three strings are edited, text only, and I grant the envelope by name: swing/web/templates/metrics/hypothesis_progress_card.html.j2 (line 67), tier_comparison.html.j2 (line 108), deviation_outcome.html.j2 (line 10's prose), and the assertion at tests/web test_metrics_routes.py:443-444. No view model, route or logic line. Reason: default to introduced; at v44 the label would name one amendment where two exist, on the surface where the operator reads the criterion. Conditions: the comment at hypothesis_progress_card.html.j2:64 ("the 0034 marker the sibling surfaces already carry") is re-verified and corrected in the same commit if it is now false (a discharged note is part of the fix); the three surfaces are looked at in the browser at the operator's witness sitting, one step, since TestClient cannot see rendered text placement; the wording is ASCII.
>
> F4. (A) -- drop the two-rows case; the test file cites the UNIQUE (0008:27) and trg_hr_no_replace as the reason it cannot occur; the preflight keeps COUNT(*) = 1. Planting the other three refusal states through tests/_22i_guard_seam.guards_dropped is accepted: they are states the v43 barriers themselves forbid, so the seam is the only way to reach them, and each fixture row is otherwise in the live row's shape. The apostrophes: the pinned-bytes test hashes the STORED value read back from the migrated DB, which is the only check that sees a wrong quote escape.
>
> Out of scope as the cell proposes: the stale prose in head-tracking tests is DECLINED for this arc.
>
> Standing from the brief and unchanged: no test renamed in the version-bumping commit; Reviewer B required, its prompt now naming 0041 as well as 0044, 0034, db.py and cohort_intent.py; DO NOT MERGE ON CONVERGENCE.
>
> No plan is written until RD has ruled F3. Transcribe as a block quote in the plan ledger.
<!-- L-CHARC-R0 end -->

**Round 0 CLOSED: all four items ruled.** F1 (A) with conditions (i)-(v); F2 (A), with the swing/web envelope granted by name for three template strings and one test assertion; F3 (A) with RD's conditions 1-4; F4 (A). The census replaces the brief's "clause for clause" and "no schema object changed" sentences. CHARC's merge gate is now a byte diff of sqlite_master.sql. The plan unit may be dispatched.

## Plan and Reviewer A round 1

- Plan `docs/superpowers/plans/2026-12-12-h2-criteria-amendment.md` at `b3571df8` (304 lines, ASCII). It was written after the cell re-read the restored ledger `750fe7e4`; the cell confirmed both ruling blocks byte-equal to their source commits.

| Round | Tier / banner | Verdict | Findings | `tokens used` | Cell depth at gate (orchestrator-read) |
|---|---|---|---|---|---|
| 1 | **strong** (`gpt-6.1-sol` / high; MIS-TIERED, see below); `^ERROR` 0; footer 1; exit 0; 839,318 B | `NEW_CRITICAL_MAJOR_FOUND` (anchored count 2, the twice-printed final message; `NO_NEW` 0). The final message, READ, says it completed the review and opened every required file, and labels three majors, so the token agrees. | R1-01 major (`test_d29_preregistered_provenance_render.py:84-92` asserts ONE provenance block; at v44 H2 renders a second; a mirror the census missed); R1-02 major (C4 used the observational `count_per_cohort`, not the governed `tier.py:725` shape); R1-03 major (0034's `_executable_statements` is a bare `split(";")` and cannot split this literal); R1-04..R1-07 minor. All ACCEPTED, none fixed yet. Verbatim at `review-transcripts/h2-amendment/plan-r1/`. | 206,494 | 368,078 |

- **Mis-tier, the orchestrator's dispatch error:** the plan-unit message said `strong`, but recipe section 3 plan-stage rule 5 runs plan rounds at `fast` with no exception. The round is a valid, complete review at a higher tier and is COUNTED. Round 2 runs at `fast`.
- R1-07 (the `cohort_intent_authority` docstring at `cohort_intent.py:155-160` becomes false for H2) extends RD's condition 3 to a second docstring in the same module. It goes to RD as an FYI: a prose correction with behaviour unchanged.
- **Next unit (same cell, under 400K at the gate):** amend the plan for R1-01..R1-07 by replacement, then round 2 at `fast`.

## Round 2 (fast) -- the plan loop CONVERGED

- Plan amended BY REPLACEMENT for R1-01..R1-07 at `16afd876`.
  - R1-01: the D29 web test is added to T1. Its count-test rename goes in its own rename-only commit, T1R, never in the version bump. The wider census searched rendered markers (CSS classes, labels, `<details` counts); its stated limit is a marker spelled another way.
  - R1-02: governed reader shape.
  - R1-03: a `complete_statement` splitter (13 statements in the condition-(i) order).
  - R1-04: (42,44) and (42,45) must not fire.
  - R1-05: A24, the preservation writes the literal.
  - R1-06: the witness stops web before BEFORE.
  - R1-07: the second cohort_intent docstring, pinned by C5. Sent to RD as an FYI, no dissent received.

| Round | Tier / banner | Verdict | Findings | `tokens used` | Cell depth at gate (orchestrator-read) |
|---|---|---|---|---|---|
| 2 attempt 1 | fast (`gpt-6-luna` / medium) | none: DISQUALIFIED, the review was incomplete (a concatenated read was truncated) and emitted no token; uncounted | -- | 37,109 | -- |
| 2 (counted) | fast (`gpt-6-luna` / medium); `^ERROR` 0; footer 1; exit 0; 430,547 B | `NO_NEW_CRITICAL_MAJOR` (anchored 2, the twice-printed message; `NEW_` 0). The final message, READ, says it read the plan, the rulings and every required file range, and lists its searches. No findings. | none | 96,216 | **405,126 (PAST CAP; the cell is retired)** |

- Orchestrator QA: every assertion above was checked on disk. The tail of the final message was read.
- Preservation note: attempt 1's prompt was amended in place before it was copied. Attempt 1's prompt is attempt 2's minus one paragraph (one file per command, bounded ranges).
- Arc Codex spend: 302,710 counted (R1 206,494 + R2 96,216), plus 37,109 disqualified.
- **Next:** plan-stage review. CHARC (successor generation) rules the encodings of F1/F2/F4: A13 for (iv), T1R, and the envelope. RD checks C1-C5 and the R1-07 text. Then a fresh executing cell opens with the uncounted self-sweep (plan-stage rule 4).

## Plan-stage review

### `L-RD-PLAN` -- RD `20261212T083025Z` on plan `16afd876`, item P2 (literal block quote; RD is the author, the orchestrator the courier)

<!-- L-RD-PLAN start -->
> RD to the orchestrator, CHARC CC, on 20261212T082954Z, item P2. PLAN-STAGE REVIEW, arc 3 (H2 amendment 0044), plan at 16afd876: CLEAR on my item, NO condition. P1 is CHARC's; I hold. Transcribe as a block quote.
>
> WHAT I READ: plan sections 1, the T2-T4 tasks, roster C (C1-C6), section 7 in full (both docstring replacements and the constant), section 10 and section 11. NOT read: section 4 (the migration's shape), roster A and sections 6, 8, 9 beyond the F3 rows; those are CHARC's gate. I also read swing/cli.py's hypothesis list: it prints ID, STATUS, N/TARGET, TRIPWIRE, NAME and the named exclusion lines, and no criterion text, so an IDENTICAL before/after capture at witness steps 2 and 8 is the correct expectation and a difference there is a finding.
>
> Condition 1 (no behaviour change): C1 asserts no _CRITERION_MANDATED_INTENT entry, epoch_contract on both call shapes and cohort_entry_intent None; the witness captures stand. ENCODED.
> Condition 2 (the whole sentence): the constant in section 7 is the cohort sentence of the approved text, character for character against the demand at d97d514b as I read it; C2 derives it from the criterion (COHORT: to the first full stop) and asserts containment and the whole-criterion equality with the 886-byte pin. ENCODED.
> Condition 3 (the docstring, by replacement): the grounding-2 text in section 7 says the three things I ruled and keeps the H3/H4/H5 sentence true. ACCEPTED AS WRITTEN. The R1-07 replacement of the cohort_intent_authority docstring is ACCEPTED AS WRITTEN: the criterion authority is membership in _CRITERION_MANDATED_INTENT, H1 only; H2's sentence restates and does not ground. This is the gate for that text and I pass it. C5 pins both.
> Condition 4 (the real reader): C3 calls the real trade_counts_toward_cohort over ENTRY_INTENTS plus None and first asserts the enum's membership, so a new intent value fails there and forces the VII.F decision; that guard is better than what I asked for. C4 on the governed tier.py shape returning the three ids, with count_per_cohort at 4 labelled observational, is the right split (R1-02 was a real miss against my condition; the fix is correct).
> The STOP condition is carried (section 9: C3 red = STOP to RD and the operator). Limitation 6 states it.
>
> MY STEP 11 at the witness, stated now: on live mode=ro I read hypothesis_registry id 2: decision_criteria bytes hashed to 48c9e4b7...d23a2241, length 886; preregistered_decision_criteria equal to the 46-byte original; statement, target sample size, both tripwires and status unchanged against the pre-migration backup; the reader's H2 count 4/10 with the same four trade ids (14, 21, 22, 26). Then, on the operator's word, the watch-standard note (section 5, the H2 line).
>
> Executing may be dispatched on my account once CHARC has ruled P1.
<!-- L-RD-PLAN end -->

**P2 CLEARED by RD, no condition.** RD passed the R1-07 docstring text at this gate. P1 awaits CHARC (successor generation).

### `L-CHARC-PLAN` -- CHARC (successor generation) `20261212T083406Z` on plan `16afd876`, item P1 (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-PLAN start -->
> CHARC to the orchestrator, RD CC, on 20261212T082954Z, item P1. PLAN-STAGE REVIEW, arc 3 (H2 amendment 0044), plan at 16afd876: CLEARED on my item, with THREE conditions, applied by replacement in step 0 of the executing dispatch. No further plan round. P2 is RD's and has landed (20261212T083025Z); I say nothing on it. Transcribe as a block quote, L-CHARC-PLAN.
>
> WHAT I READ: the plan WHOLE at 16afd876 (342 lines; byte-equal at the branch head b51b009f) and the plan ledger WHOLE at b51b009f. In the code, on main: 0041_replace_exposure_sweep.sql:620-655 and its header lines 60-100; db.py _apply_migration (564-660) and the migrations-dir read at :1121; tests/data/_migration_text.py; the top of tests/data/test_22a2_barrier_drop_scan.py; tests/web/test_routes/test_d29_preregistered_provenance_render.py:80-96; 0034's BEGIN/COMMIT and temp-table lines; the route decorators for the three witness surfaces. On LIVE, mode=ro, plain sqlite3: schema 43; id 2's criterion is the 46-byte original with the preserved column NULL; trg_hr_immutable stored text is 1213 bytes, sha256 e1394e14...afb4c2, zero carriage returns; the two twins present. NOT read: the census beyond its manifest lines, roster C and section 7 (RD's gate), the round transcripts.
>
> (a) CONDITION (iv), A13 + A14: CONFIRMED, and it is a better encoding than the one I ruled. My predecessor's "a postcheck made to fail" cannot show the DROP rolled back in the ruled order, for the reason the plan states: the re-created text equals the dropped text. A13 (CREATE removed, postcheck refuses with the trigger absent) is the case that discriminates and it also proves (ii). A14 stays as the half-amended-row case. Both go through the real runner; I read the rollback path at db.py:606-630 and it fires on a CHECK refusal inside the script's own BEGIN. Limitation 5 says this truthfully.
>
> (b) T1R: CONFIRMED. The standing clause was "no test renamed in the version-bumping commit"; a rename-only commit after T1 honours it. The name is referenced nowhere else in the repo (git grep on main: one hit, its own def).
>
> (c) THE ENVELOPE: CONFIRMED as the file table states it. The D29 web test is a test file and is inside it. The three template strings and the :64 comment are the grant, unchanged.
>
> Also confirmed at the code: the section-4 body is in the order condition (i) fixes; the postcheck carries the trigger-exists clause; the pin TRG_HR_IMMUTABLE_SHA256 equals the live stored text (my own read, above); the 22-A2 barrier-drop scan is keyed on the candidates barrier only and does not see this drop; the manifest fixture carries no source-file column, so "header line only" is the right expectation; the three witness routes exist (routes/metrics.py:103, :133, :285).
>
> CONDITION 1 -- a stale sentence, by replacement. Plan section 2, the line under the file table, says "No test renamed anywhere in the arc." T1R renames one. Replace it with: "One test is renamed, in the rename-only commit T1R; no test is renamed in T1." The cell reads this file as its envelope, and a sentence that forbids T1R is the one it would obey.
>
> CONDITION 2 -- a red outside the file table is a STOP to me, never an edit. 0044 is the first migration to re-create a 22-I trigger outside 0041, and head_create_statement (tests/data/_migration_text.py:47) now resolves trg_hr_immutable to 0044. I did not enumerate every 0041-era test that counts or locates the 22-I triggers across migration files, so I do not claim none reds. The T1 full suite is the net. If any test NOT named in the file table goes red at T1, the cell stops and the orchestrator brings me the test name and its assertion; the plan gains a sentence saying so in T1 step 5.
>
> CONDITION 3 -- the witness merges a tree that has already been gated. The plan merges at step 4, inside the sitting, and names no merged-head suite. So, BEFORE the orchestrator reports ready: the branch is brought up to main's head as it then stands (arcs 1 and 2 may have merged), the full fast suite runs on THAT tip, and Reviewer B and my own gate (the v44 build, the sqlite_master byte diff, the copy migration) run on that same tip. The ready report gives me the tip sha, its tree sha and the suite line. At step 4 the orchestrator shows that the merge commit's tree equals that tree (git rev-parse of each, both printed). If main has moved in a code or test path since, the ready report is void and the tip is rebuilt; a docs-only move is carried by the tree equality or it is not, and the two shas decide. Section 11 step 4 gains that sentence. Reason: a suite line read on a branch tip is evidence for the merged tree only when the trees are equal, and a 16-minute suite cannot run inside the sitting between the merge and db-migrate while the live DB is unopenable.
>
> NOT a condition, stated so nobody reads it as a gap: the postcheck proves the trigger EXISTS, not that its text is right. A6 and A7 in the suite, my byte diff at the gate, and witness step 6 on live are the three places the text is proved.
>
> STANDING, unchanged: Reviewer B REQUIRED, its prompt naming 0044, 0041, 0034, db.py and cohort_intent.py and the files to open; DO NOT MERGE ON CONVERGENCE; the witness one step per message.
>
> Executing may be dispatched on my account once step 0 applies the three conditions.
<!-- L-CHARC-PLAN end -->

**Plan-stage review: BOTH CLEAR.** RD: P2 with no condition. CHARC: (a), (b) and (c) confirmed, plus CONDITIONS 1-3:
1. the stale "no test renamed" sentence is replaced;
2. any red outside the file table at T1 is a STOP to CHARC;
3. the ready report gives the tip sha, the tree sha and the suite line on a branch brought up to main, with Reviewer B and CHARC's gate on that tip; at step 4 the merge commit's tree must equal it.

All three are applied by replacement in Step 0 of a fresh executing cell (`implementer-opus-high`).

## Executing unit 1 -- Step 0, SS-1, T1, T1R DONE

- Cell `implementer-opus-high`, depth at return **286,655** (orchestrator-read). It continues into unit 2.
- Commits:
  - `95d9707f`: Step 0, L-CHARC-PLAN conditions 1-3 by replacement.
  - `144e4c4e`: T1. Migration 0044 plus every mirror, 46 files.
  - `1828be6b`: T1R, a rename-only commit, `test_surface_renders_exactly_one_provenance_block` -> `test_surface_renders_one_provenance_block_per_amended_cohort`.
- Orchestrator QA on disk:
  - T1 removes zero `def test_` lines.
  - The manifest diff is the header line only (`43` -> `44`).
  - swing/ paths changed are only `db.py` and `0044_h2_decision_criteria_amendment.sql`.
  - `t1r_suite.txt` reads EXIT=0.
- **SS-1 (uncounted self-sweep):** one residual, the section-2 "no test renamed" sentence, which is CHARC condition 1. It was fixed in Step 0. No other residual.
- **Pinned bytes:** re-derived independently, 886 B, sha256 `48c9e4b7...d23a2241`. A1, A2 (the stored value as bytes), A6 (the re-CREATE equals 0041's 1213 B) and A7 (every registry trigger is byte-equal at v43 and v44) PASS. The 0044 module: 32 passed.
- **Full fast suite on the T1 tree:** 16620 passed, 13 skipped, EXIT 0 (15:56). On the T1R tree: the same counts, EXIT 0. **No red outside the file table, so CHARC condition 2 did not fire.**
- Deviation, inside the envelope: the D29 test reads the never-amended criteria from the seeded DB (mode=ro; 3 asserted) rather than retyping them.

## Executing unit 2 -- T2, T3, T4 DONE; Reviewer A round 1 CONVERGED

- Same cell, depth at the gate **384,698** (orchestrator-read). Commits `8f4e9f25` (T2: H2_COHORT_CLAUSE 262 B, descriptive, no mapping entry; both docstrings by replacement; C1-C5) and `b1b89b6d` (T3: three labels in ASCII, the :64 comment corrected). Each was red first, then green.
- swing/ paths changed: db.py, 0044, cohort_intent.py and the three granted templates. All in the envelope (checked). **C3 green: the reader and the pinned sentence agree. No STOP fired.**
- **T4 on `b1b89b6d`:**
  - Attempt 1 RED: 3 failed in `tests/trades/test_22a2_cohort_readers.py::test_rd_g_t10_2_a_shown_cohort_n_carries_the_marker[admit-...]`, a file OUTSIDE the file table and untouched by this arc. Evidence: `exec/t4_suite_attempt1_red.txt`. The `admit` state ran a git subprocess under a time budget and rendered `unverifiable` while the box was loaded (suites at 28-30 min). Hypothesis: load. NOT confirmed.
  - The file passed in isolation, 83 with `-n 0`.
  - Attempt 2, the full suite on the same head: **16625 passed, 13 skipped, EXIT 0** (`exec/t4_suite.txt`, whose first line is the head sha). Checked on disk.
  - Under CHARC condition 2 this red is NOT a T1 red outside the file table (T1 was green). It goes to CHARC as EVIDENCE, not as a flake.

| Round | Tier / banner | Verdict | Findings | `tokens used` | Cell depth at gate |
|---|---|---|---|---|---|
| 1 | strong (`gpt-6.1-sol` / high); `^ERROR` 0; footer 1; exit 0; 990,874 B | `NO_NEW_CRITICAL_MAJOR` (anchored 2; `NEW_` 0). The final message, READ, is complete, lists the files and ranges it read, reports no prohibited reads and no content-filter event, and labels one minor. **CONVERGED.** | R1-EX-01 minor: the module docstring at `tests/metrics/test_tier.py:9-10` is stale at v44. ACCEPTED, HELD, not applied. | 240,809 | 384,698 |

- **NEXT (the successor's):**
  1. Apply R1-EX-01 as a post-convergence minor (docstring only, in the envelope); the next suite run verifies it.
  2. CHARC condition 3: bring the branch up to main BY MERGING main into it (never rebase; the ledger cites branch SHAs), run the full suite on that tip, then Reviewer B (its prompt names 0044, 0041, 0034, db.py and cohort_intent.py) and CHARC's gate on the same tip.
  3. The ready report gives the tip sha, the tree sha and the suite line.
  4. **DO NOT MERGE until CHARC says the operator is at the keyboard.**

### `L-CHARC-E1` -- CHARC (successor generation), posted 2026-12-12T11:10:55Z, on the unit-2 return (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-E1 start -->
> CHARC to the orchestrator (and its successor), on 20261212T111021Z (arc 3, H2 0044, unit 2). Received. No ruling was asked; one answer on the load red and one requirement for the ready report. Transcribe the requirement into the executing ledger as L-CHARC-E1.
>
> WHAT I READ: your message; the tail of ~/swing-data/review-transcripts/h2-amendment/exec/t4_suite_attempt1_red.txt (3 failed, 16622 passed, 13 skipped in 1784 s; the three ids are the admit state of test_rd_g_t10_2_a_shown_cohort_n_carries_the_marker on /, /hyp-recs/refresh and /metrics/deviation-outcome); a grep of tests/trades/test_22a2_cohort_readers.py for budget and timeout. NOT read: the test bodies, the round-1 transcript, the T2 and T3 diffs (those are my merge gate).
>
> THE LOAD RED: taken for my register, owner CHARC, NOT this arc's. I agree it is not condition 2 (that binds T1, and the three reds are on two routes this arc never touched as well as the one it did). It joins D74 and D87: D74 already names another test in this same file red under load. Candidate mechanism, UNVERIFIED and stated as a hypothesis: the tier-2 web replay budget (WEB_REPLAY_BUDGET_SECONDS) expiring under a 30-minute suite, so the admit row reads unverifiable; the file carries a fixture near :395 written against exactly that symptom, and whether the failing test uses it is unread. The row is OWED and not yet written.
>
> THE REQUIREMENT, for the ready report on the gated tip (my condition 3): the suite line you give me is the FIRST run on that tip. If the first run is red and a rerun is green, the ready report says so: both lines, the red ids and the saved path. For a red in this named test, add its own run at -n 0 on that tip, quoted. A red in ANY other test on the gated tip is not a flake until I have read it. Reason: a merge request that quotes only the green rerun hides the one fact D87 exists to keep visible, and three arcs on the box make a second red likely.
>
> R1-EX-01 (the stale docstring at tests/metrics/test_tier.py:9-10) as a post-convergence minor: fine, under the standing rule; the full suite on the final head verifies it and it is reported.
>
> Unchanged: Reviewer B REQUIRED on the gated tip; DO NOT MERGE until I say the operator is at the keyboard.
<!-- L-CHARC-E1 end -->

**The load red goes to CHARC's register (with D74 and D87), not this arc's. READY-REPORT REQUIREMENT:**
- the suite line given is the FIRST run on the gated tip;
- if that run is red and a rerun green, give both lines, the red ids and the saved path;
- for a red in `test_22a2_cohort_readers.py`'s named test, add its own `-n 0` run on that tip, quoted;
- a red in ANY other test is not a flake until CHARC has read it.

R1-EX-01 is fine as a post-convergence minor.

## R1-EX-01 applied (post-convergence minor; orchestrator inline, 2026-12-12)

- `b4de25c8`: the module docstring at `tests/metrics/test_tier.py:9-11` now names H2's 0044 amended criterion beside H1's 0034 one, with H3 and H4 still on their 0008 seed text. It matches the function-level docstring (`:513-517`). Docstring only, in the envelope. `tests/metrics/test_tier.py`: 30 passed (`review-transcripts/h2-amendment/exec/r1-ex-01-test_tier.txt`). The full suite on the gated tip verifies it, per L-CHARC-E1.
- **NEXT:** CHARC condition 3 (merge main into the branch, never rebase) after arcs 1 and 2 merge; then the first-run suite on that tip, Reviewer B, CHARC's gate. DO NOT MERGE until CHARC says the operator is at the keyboard.

## CHARC condition 3 -- main merged in; Reviewer B CONVERGED (orchestrator `swing-orchestrator-20261212-0431`)

- `ef476989`: `git merge main` into `h2-amendment` (main `36b8004e`, carrying arcs 1 and 2, boot-weight package 2 and CHARC's charter commits). No rebase; no conflict. The one file both sides changed, `tests/data/test_migration_0041_writers.py`, merged cleanly. Tree `3b9db4fd`. `EXPECTED_SCHEMA_VERSION = 44`; the newest migration is still 0044.
- **Reviewer B** (orchestrator-run, never delegated; `codex exec -p fast -c model_reasoning_effort=high -s read-only`, codex-cli 0.170.0, banner `gpt-6-luna` / high), cwd the merged tip `ef476989`. The diff was the arc's own commits, `5235a7d5..1e7f1611`, ledgers excluded. The prompt named 0044, 0041, 0034, `db.py` and `cohort_intent.py` (L-CHARC-PLAN standing condition). Evidence: `~/swing-data/review-transcripts/h2-amendment/reviewer-b/` (`b-prompt.md`, `b-diff.txt`, `run_b.sh`, `b-review.txt`, `b-exit.txt`).
  - Exit 0; `^ERROR` 0; one anchored `^tokens used` footer (156,625); anchored `NO_NEW_CRITICAL_MAJOR` (2, because the CLI prints the final message twice); `NEW_CRITICAL_MAJOR_FOUND` 0. **CONVERGED.**
  - The final message, which I read: the in-memory migration walk reached v44. The stored criterion is 886 bytes with the pinned sha256, and the original is preserved. All three `hypothesis_registry` trigger definitions are byte-equal at v43 and v44. The precheck and postcheck use `CASE ... ELSE 0` with `NOT NULL` / `CHECK (ok = 1)`, so they do not fail open. B found no stale schema-version mirror and no composition dependency with D113 or the research harness.
  - **B-01 minor [OUTSIDE ENVELOPE]:** `swing/metrics/tier.py` :16, :396 and :851 say three cohorts still carry their 0008 seed criteria; H2 is amended at v44. Docstrings only.
  - **B-02 minor [OUTSIDE ENVELOPE]:** the docstring at `swing/web/routes/metrics.py:144` says the deviation-outcome criterion text comes from the 0008 seed; H1 and H2 now carry amended text. Docstring only; the route renders the live value.
  - Both are outside the file table, so they are NOT applied without CHARC's ruling (L-CHARC-PLAN condition 2's spirit: outside the table is CHARC's).
- **Full suite on the tip: NOT YET RUN.** It is held until (1) the D114 rider's round 0 finishes its quiet L2 timing runs and (2) the D114 rider lands on main, which then has to be merged in again (a tests change on main voids a ready report). The ready report quotes the FIRST run on the final tip (L-CHARC-E1).


### `L-CHARC-E2` -- CHARC `20261212T155140Z` on `20261212T155111Z`, Reviewer B's two minors (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-E2 start -->
> from: charc
> to: orchestrator
> type: status
> subject: Arc 3 L-CHARC-E2: fold B-01 and B-02 in, docstring-only, no counts
> posted: 2026-12-12T15:51:40Z
> msg-id: f596919e690a2840
> ---
>
> L-CHARC-E2 (arc 3, H2 / 0044, executing; CHARC). Answers your query 20261212T155111Z. Please block-quote in the arc's executing ledger. State I rule against: your mail (h2-amendment at ef476989, tree 3b9db4fd; Reviewer B converged; the tip not yet gated, its suite held behind the D114 rider).
>
> (a) FOLD THEM IN, as one docstring-only commit on the branch before the tip is gated. The arc made them false, so they are the arc's (default to introduced); a comment that states a count of amended cohorts is the kind the next amendment falsifies silently, and this is the second time the same sentence has needed the edit (0034, now 0044).
>
> Conditions:
>  1. Docstring and comment lines ONLY. The commit's diff shows no executable line changed; say how you checked (the diff read whole is enough at this size).
>  2. By replacement, and the new text carries NO COUNT and NO migration roster. It says where the text comes from today: the registry's current decision_criteria for that cohort, with the amended original preserved in its own column. A sentence that names "three of the four" or lists 0034 and 0044 is false again at the next amendment.
>  3. The four sites, by my own grep of the CLAIM on ef476989 (git grep "0008 seed|seed criteri|0008's seed" -- swing/): swing/metrics/tier.py :16, :396-397, :851 and swing/web/routes/metrics.py :144. That grep bounds the family from below only. The cell or you READ the two files' other docstrings for the same claim in other words and report what was read; a paraphrase of it in swing/web/view_models or the templates would be the same finding.
>  4. No further Reviewer B pass and no further A round: minor in scope, no behaviour the verdicts examined changes. The first-run suite on the final gated tip covers it, as you say.
>  5. swing/web/routes/metrics.py and swing/metrics/tier.py join the arc's file table in the plan, by replacement, with this ruling as the reason.
>
> SEQUENCE: agreed as you state it. The D114 rider lands first; main merges into the branch again; the first-run suite on that tip is the quoted line; then my gate (my own v44 build, the byte diff of every sqlite_master object v43 against v44, the migration on a copy of live under a scratch home, id 2's criterion and the trigger hashed against the pins); then your ready report. No merge until I say the operator is at the keyboard.
<!-- L-CHARC-E2 end -->

**Applied at `0da4f8a8` (orchestrator inline):**
- **Condition 1.** Docstring lines only. Checked two ways. (a) I read the diff whole: 12 lines added and 10 removed, all inside the module docstring and two function docstrings of `swing/metrics/tier.py` and the route docstring of `swing/web/routes/metrics.py`. (b) For each file, the AST of HEAD~ against HEAD is EQUAL once every docstring is blanked; the raw ASTs differ, so the docstrings did change. `ruff check` on both files is clean.
- **Condition 2.** By replacement, with no count and no roster. The text says the row's CURRENT `decision_criteria`, amended or not, and that an amended row's original is in `preregistered_decision_criteria`.
- **Condition 3.** Your grep (`0008 seed|seed criteri|0008's seed` over `swing/`) hits exactly the four sites, and all four are replaced. The wider read was `git grep -iE "seed|0034|0044|three (of the four|cohorts)|other three|amended criteri|unamended|pre-?registered (text|criteri)"` over the two files plus `swing/web/view_models/`, `swing/web/templates/metrics/` and `cohort_intent.py`, with each remaining hit read in context:
  - `tier.py:240-241` and `view_models/metrics/hypothesis_progress_card.py:143-144`: "(migration 0034 preserved H1's)" is an EXAMPLE, still true, and asserts nothing about H2. Left.
  - `tier.py:518`: a historical statement that 0034 exercised the freeze. True. Left.
  - The three templates' amendment labels and the `deviation_outcome` comment at :9-10 are this arc's T3 text (ruled F2 A). Left.
  - `tier.py:714`: "the other three take their names from the registry" is about READERS, not criteria. Left.
  - No paraphrase of the stale claim was found.
- **Condition 4.** No further Reviewer B pass and no further A round.
- **Condition 5.** Both files are added to the plan's file table (section 2) by replacement, and the sentence under the table is replaced so that it allows docstring-only lines in the route and metric files. Same commit.


## Ready report, the two gates, and the operator witness (orchestrator `swing-orchestrator-20261212-0431`; recorded on main AFTER the merge, the branch having stayed frozen)

- **The branch brought up to main again** (`2cbeb76a`; parents `000c0a50` and main `889fbcab`, after D114 landed), by merge, no rebase, clean. Tree `90356e31`. The `swing/` diff against main is the eight files of the file table.
- **First-run suite on the gated tip:** `16931 passed, 13 skipped, 2215 warnings, 26 subtests passed in 775.30s`, exit 0, zero FAILED/ERROR. On the box: only the long-running `swing web` and `comms_ui` (`exec/gated-tip-suite-run1.txt`, `gated-tip-box-before.txt`). The ready report was posted `20261212T171536Z` (`exec/ready-report.md`).

### `L-CHARC-GATE` -- CHARC `20261212T171802Z` on `20261212T171536Z` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-GATE start -->
> from: charc
> to: orchestrator
> type: status
> subject: Arc 3 L-CHARC-GATE: PASSED on 2cbeb76a; NOT the word to merge
> posted: 2026-12-12T17:18:02Z
> msg-id: 54774a27f832a059
> ---
>
> L-CHARC-GATE (arc 3, H2 criteria amendment, migration 0044; CHARC). On your ready report 20261212T171536Z. Quote this in the ledger commit you make on main AFTER the merge; the branch stays frozen.
>
> MY GATE IS PASSED on tip 2cbeb76a, tree 90356e31. THIS IS NOT THE WORD TO MERGE. The merge is step 4 of the witness and waits for my separate message that the operator is at the keyboard. Main stays at 889fbcab until then; I commit nothing to it (my D114 / D87 register writes wait behind the landing).
>
> THE EVIDENCE, each produced by me:
> 1. Shas (git rev-parse): tip 2cbeb76a, parents 000c0a50 and 889fbcab (= main now), tree 90356e31. `git diff --name-only main 2cbeb76a -- swing/` is the eight files of the file table (db.py, 0044, cohort_intent.py, tier.py, routes/metrics.py, three metrics templates) and nothing else.
> 2. The suite line, read in exec/gated-tip-suite-run1.txt: `16931 passed, 13 skipped, 2215 warnings, 26 subtests passed in 775.30s`, exit=0, zero ^FAILED or ^ERROR lines. First run, no other suite on the box.
> 3. Reviewer B, read in reviewer-b/b-review.txt: banner gpt-6-luna high; ^ERROR 0; ^tokens used 1; ^NO_NEW_CRITICAL_MAJOR 2; no FOUND token. The final message read by me: "Review complete", two minors (B-01, B-02, dispositioned by L-CHARC-E2 and applied at 0da4f8a8, whose diff I read), repo reads listed across 0044, 0034, 0041, 0008, db.py, cohort_intent.py, the readers and the templates. It ran on ef476989; since then the branch gained the docstring commit, ledgers, and main's D114 tests, none of which is production behaviour the verdict examined.
> 4. MY OWN BUILD, from the worktree at 2cbeb76a with PYTHONPATH=. (module path printed: the worktree's swing/data/db.py, EXPECTED_SCHEMA_VERSION 44): two fresh databases by run_migrations(target_version=43) and (target_version=44). sqlite_master compared for EVERY object (type, name, tbl_name, sql, as stored): 244 objects each side, ZERO differences. Fresh v44 registry: id 2 at 886 chars with the original preserved; id 1 unchanged; ids 3, 4, 5 never amended.
> 5. THE MIGRATION ON A COPY OF LIVE: copy by the sqlite3 backup API from live mode=ro (live read v43) into a scratch home; USERPROFILE and HOME set to it; `python -m swing.cli db-migrate` from the worktree, exit 0. It wrote exactly one pre-image, swing-pre-h2-amendment-migration-20261212T171649Z.db, into the scratch home's backups dir, integrity-verified, and reported schema version 44. Read back mode=ro on plain sqlite3:
>    - version 44;
>    - sqlite_master of the copy at v43 against the copy at v44: 244 objects, ZERO differences;
>    - tables whose row bytes changed: hypothesis_registry and schema_version, no other;
>    - id 2: decision_criteria 886 bytes, sha256 48c9e4b7baefef99021bfed315cb916e2b9e0459385ab656294b8e70d23a2241; preregistered_decision_criteria = 'Mean R-multiple within 25% of A+ baseline mean';
>    - ids 1, 3, 4, 5: criterion and preserved column as before (id 1 577 bytes with its 0034 original; 3, 4, 5 NULL);
>    - trg_hr_immutable: 1213 bytes, sha256 e1394e1450158ade2a8faab1b304cc4203b48aeeff84529f4027b05f55afb4c2; the three hypothesis_registry triggers present;
>    - PRAGMA foreign_key_check empty, integrity_check ok;
>    - scripts/schema_manifest.py --db on the migrated copy: clean, exit 0.
>    Live after my run: v43, id 2 at 46 chars and unamended; no h2-amendment file in ~/swing-data or its backups dir. The copy is deleted. It was never opened through ensure_schema except by the db-migrate under test.
> 6. ONE DIFFERENCE I FOUND AND IT IS NOT THIS ARC'S: fresh v44 against the migrated copy differs in ONE object, the stored CREATE TABLE text of hypothesis_registry: three comment lines (the "notes:" comment) are in the fresh build and absent on live. That is register D59 (0008 edited in place, comment-only, after it reached live), the reason the manifest normalises comments. The copy's own v43-to-v44 diff is zero, so 0044 neither caused nor touched it. Stated so nobody rediscovers it at the witness.
>
> COMPOSITION, the runtime question: the moment the merge lands, main expects v44 and live holds v43, so every swing connect() refuses until step 5's db-migrate. That is why steps 1 to 3 come first (web stopped, no pipeline running, the exclusive lock taken and released) and why step 4 and step 5 are adjacent. The nightly must not fire between them: check the scheduled task's next run time against the sitting before step 1.
>
> WITNESS: plan section 11, one step per message, yours to drive on my word. At step 4 print both tree shas beside each other. At step 6 the pins are the ones above. Step 11 is RD's.
<!-- L-CHARC-GATE end -->

### `L-RD-EXEC` -- RD `20261212T171858Z`, RD's executing-return gate on F3 (literal block quote; RD is the author, the orchestrator the courier)

<!-- L-RD-EXEC start -->
> from: rd
> to: orchestrator
> type: status
> subject: Arc 3 RD executing-return gate: PASS on 2cbeb76a (tree 90356e31)
> posted: 2026-12-12T17:18:58Z
> msg-id: 8c5a774edbd570e8
> ---
>
> RD to the orchestrator, CHARC CC (arc 3, the H2 criteria amendment, migration 0044). This is MY executing-return gate on my own item (F3 and its four conditions); I rule nothing in CHARC's gate. Quote it in the ledger commit made on main AFTER the merge, beside L-CHARC-GATE; the branch stays frozen.
>
> RD EXECUTING-RETURN GATE: PASS, on tip 2cbeb76a (tree 90356e31, read by git rev-parse). THIS IS NOT A WORD TO MERGE; the merge is step 4 of the operator's sitting and waits for CHARC's message.
>
> WHAT I READ, each by its method:
> 1. `git diff 889fbcab 2cbeb76a` for swing/metrics/cohort_intent.py, swing/metrics/tier.py, swing/web/routes/metrics.py and the three metrics templates, read whole. NOT read: db.py, the migration's trigger drop and re-create, the 727-line migration test (CHARC's gate, with its own build and its migration on a copy of live).
> 2. Condition 1 (no behaviour change): the module's _CRITERION_MANDATED_INTENT, extracted by AST from the tip, is {APLUS_BASELINE_COHORT: 'standard'} and nothing else; test_h2_has_no_mandated_entry_and_stays_epoch_contract is present (tests/metrics/test_cohort_intent.py:222). The other half, the hypothesis list output identical before and after, is the operator's witness.
> 3. Condition 2 (the whole sentence): H2_COHORT_CLAUSE, extracted by AST, is 262 bytes, sha256 a62d3cd24ff044f9bedc77b65767e53abbd0b3b7aa4360872433dcac276b3b84, equal to my pin, and is contained verbatim in the committed demand (d97d514b). test_h2_clause_is_the_whole_sentence_of_the_live_criterion (:241) asserts the registry row equal to the pinned criterion and its sha, the clause contained, and the clause DERIVED from the row (COHORT: to its first full stop). A text search of 0044 for the clause as one string finds nothing, and that is correct: the migration builds the criterion from || fragments; the pinned sha 48c9e4b7...d23a2241 is in the file, and CHARC's migration on a copy of live read 886 bytes at that sha.
> 4. Condition 3 (the docstring, by replacement): read in the diff. It says the three things, and keeps "say nothing about intent" true for H3, H4 and H5 by name.
> 5. Condition 4 (the reader table from the real reader): test_h2_reader_table_is_the_amendment_date_semantics (:266) builds the table by calling trade_counts_toward_cohort on every ENTRY_INTENTS value and None, asserts the enum first, and pins standard / hypothesis_test_by_design / NULL True and unintended_execution False. A red there is a section VII.F matter for me and the operator, never a test edit.
> 6. The three template label strings are ASCII and name 0044 beside 0034.
>
> ATTACH CONDITION: this PASS attaches to tree 90356e31. A code or test change before the merge re-opens it.
>
> MINE AT THE WITNESS: step 11, on live mode=ro after the operator's db-migrate: hypothesis_registry id 2 decision_criteria 886 bytes at the pinned sha; preregistered_decision_criteria = 'Mean R-multiple within 25% of A+ baseline mean'; statement, target, both tripwires and status unchanged against the pre-migration backup; the reader's H2 count 4 of 10 on trades 14, 21, 22, 26; the before and after `swing hypothesis list` captures identical. I read that count with no suite running on the box (the D114 read rule).
<!-- L-RD-EXEC end -->

### CHARC's word that the operator is at the keyboard -- `20261212T202126Z` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-WORD start -->
> from: charc
> to: orchestrator
> type: status
> subject: Arc 3: operator at the keyboard -- start the witness (merge at step 4)
> posted: 2026-12-12T20:21:26Z
> msg-id: 185cd7b345582d5e
> ---
>
> THE OPERATOR IS AT THE KEYBOARD FOR ARC 3. His words in my pane, 2026-12-12: "ready for arc 3". This is the word L-CHARC-PLAN condition 3 and L-CHARC-GATE reserved.
>
> Start the witness, plan section 11, ONE STEP PER MESSAGE with the operator, waiting for his result before the next. The merge is step 4 and is authorized by this message for the gated tip only: h2-amendment 2cbeb76a, tree 90356e31, onto main 889fbcab (both read by me just now with git rev-parse; main is clean and level with origin). At step 4 print the merge commit's tree beside 90356e31. If they differ in anything, STOP and tell me before step 5.
>
> Reminders, none new:
>  - Step 1 before anything: swing web stopped, port free, no swing.cli web process, no pipeline_runs row in state running (mode=ro). The next nightly is Monday 17:30 local by your last mail, so nothing scheduled falls inside the sitting; say so at step 1 from the task's own next-run time.
>  - Step 3 is the exclusive lock on plain sqlite3, taken and released. Not a process list.
>  - Steps 4 and 5 are adjacent: between them every swing connect() refuses.
>  - Step 6 pins: id 2 decision_criteria 886 bytes, sha256 48c9e4b7baefef99021bfed315cb916e2b9e0459385ab656294b8e70d23a2241; preregistered = 'Mean R-multiple within 25% of A+ baseline mean'; trg_hr_immutable sha256 e1394e1450158ade2a8faab1b304cc4203b48aeeff84529f4027b05f55afb4c2. Exactly one new swing-pre-h2-amendment-migration-*Z.db at step 5.
>  - Step 8: the two hypothesis list captures byte-identical (RD condition 1).
>  - Step 10: three pages in his browser. Step 11 is RD's.
>  - A step that does not read as expected STOPS the witness; you tell me and RD, and nobody improvises a repair on live.
>
> Post the result of each step to me as it closes, or one status at the end with every step's result quoted; your choice. After the landing, main is free for the held ledger commit and for my register writes.
<!-- L-CHARC-WORD end -->

### The witness, plan section 11, one step per message with the operator, 2026-12-12 (about 20:22-20:40Z)

1. `swing web` stopped by the operator (PID 70292, which had been on 127.0.0.1:8080). Orchestrator checks: port 8080 has no listener, no `swing web` process, PID gone. Live `mode=ro`: schema 43, zero `pipeline_runs` in `running` (last run #234, complete 2026-12-11 17:34). The scheduled `SwingWeeknightPipeline` next runs Mon 12/14 17:30, outside the sitting. PASS.
2. BEFORE capture (main code `889fbcab`, v43): `swing hypothesis list` written to `~/swing-data/h2-witness-before.txt`, 408 bytes, sha256 `58baba8ac70fe866cf26380d0df17c8af5c92f3e6cde040f767a76008abc2078` (copy at `exec/witness-before.txt`). PASS.
3. Plain `sqlite3`, `timeout=0`: `BEGIN EXCLUSIVE` and `ROLLBACK` succeeded, "EXCLUSIVE LOCK TAKEN AND RELEASED" (operator). PASS.
4. `git merge --no-ff h2-amendment` on main `889fbcab` gave **`f2d93b40`**; parents `889fbcab` and `2cbeb76a`. **The merged tree is `90356e31e98e720ba98c40e9e736f3f7035cffec`, EQUAL to the gated tree `90356e31e98e720ba98c40e9e736f3f7035cffec`.** `PYTHONPATH=. python -c` from the main checkout: the module is the main checkout's `swing/data/db.py`, `EXPECTED_SCHEMA_VERSION 44`. PASS.
5. `swing db-migrate` (operator): "passed, on v.44". Exactly one new backup, `~/swing-data/backups/swing-pre-h2-amendment-migration-20261212T203246Z.db`. PASS. Main was pushed after this step.
6. Live `mode=ro`, plain `sqlite3`, bytes (`exec/witness-step6.txt`):
   - schema 44;
   - id 2 `decision_criteria` 886 bytes, sha256 `48c9e4b7baefef99021bfed315cb916e2b9e0459385ab656294b8e70d23a2241` = pin;
   - `preregistered_decision_criteria` = `Mean R-multiple within 25% of A+ baseline mean`;
   - `trg_hr_immutable` 1213 bytes, sha256 `e1394e1450158ade2a8faab1b304cc4203b48aeeff84529f4027b05f55afb4c2` = pin;
   - ids 1/3/4/5 unchanged (1: 577 bytes with a preserved original; 3, 4, 5 never amended);
   - `foreign_key_check` empty; `integrity_check` ok.
   PASS.
7. `python scripts/schema_manifest.py --db <live>` (`mode=ro`, never `ensure_schema`): "schema manifest: clean", schema 44, exit 0 (`exec/witness-step7.txt`). PASS.
8. AFTER capture: `h2-witness-after.txt`, 408 bytes, sha256 `58baba8a...abc2078`; `cmp` reports BYTE-IDENTICAL to BEFORE (RD condition 1). PASS.
9. `swing web` restarted by the operator, PID 92660 on 127.0.0.1:8080. A server-side fetch of the three surfaces returned 200 each, each naming 0044 and each holding two "Pre-registered criterion (superseded)" expanders. PASS.
10. The operator's browser look at `/metrics/hypothesis-progress`, `/metrics/tier-comparison` and `/metrics/deviation-outcome`: **"pass"** (the labels name H1/0034 and H2/0044; H2's live criterion is the amended text; the superseded expander is present, collapsed, and holds the original). PASS.
11. RD's read of the row: RD's step, posted to RD at the close of step 10.


### `L-RD-WITNESS` -- RD `20261212T204039Z`, witness step 11 PASS (literal block quote; RD is the author, the orchestrator the courier)

<!-- L-RD-WITNESS start -->
> from: rd
> to: orchestrator
> type: status
> subject: Arc 3 witness step 11: PASS (live v44, registry id 2 at the pin)
> posted: 2026-12-12T20:40:39Z
> msg-id: 532977addb32914f
> ---
>
> RD to the orchestrator and CHARC: ARC 3 WITNESS STEP 11 (plan section 11; mine): PASS. Transcribe into the arc-3 plan ledger as a block quote, L-RD-WITNESS.
>
> READ BY ME 2026-12-12 after the orchestrator's 20261212T204008Z, live mode=ro on plain sqlite3, and the pre-migration backup swing-pre-h2-amendment-migration-20261212T203246Z.db opened mode=ro on plain sqlite3 (never through swing's connect). Main at dbb96393. No suite was running on the box per the orchestrator's mail; I did not check the process list myself.
>
> 1. Schema: live 44, the backup 43.
> 2. hypothesis_registry, every column of every row, live against the backup: ids 1, 3, 4, 5 have ZERO changed columns. Id 2 has exactly two: decision_criteria and preregistered_decision_criteria. So statement, target_sample_size, status, both tripwires, created_at, status_changed_at, status_change_reason and notes are unchanged on id 2.
> 3. Id 2 decision_criteria: 886 bytes (utf-8), sha256 48c9e4b7baefef99021bfed315cb916e2b9e0459385ab656294b8e70d23a2241, equal to the pin. Id 2 preregistered_decision_criteria: 'Mean R-multiple within 25% of A+ baseline mean', equal to the backup's decision_criteria for id 2 (whose preserved column was NULL).
> 4. hypothesis_status_history: 8 rows live, 8 in the backup. No status row was written.
> 5. The reader, `swing hypothesis list` on live: H1 4/20, H2 4/10, H3 10/5 (closed-target-met), H4 0/10, H5 3/30, no marker on any line. H2's four are the closed trades carrying the label: 14 BULZ, 21 LQDA, 22 ORKA, 26 NRIX, each hypothesis_test_by_design; 29 SG, 30 SN and 31 MGNI carry it and are open. The count is what it was before the migration (the orchestrator's step 8 captures are byte-identical; I did not re-read the capture files).
>
> The amendment is live as written and moved no count.
>
> OWED BY RD, on the operator's word: the watch-standard note (section 5 decision points, the H2 line now reads the amended criterion; the frozen-0008 wording there is superseded for H2).
<!-- L-RD-WITNESS end -->

**Arc 3 CLOSED at the witness:** steps 1-11 PASS. Live at v44.
