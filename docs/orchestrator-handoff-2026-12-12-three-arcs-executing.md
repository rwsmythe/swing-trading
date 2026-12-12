# Orchestrator handoff -- 2026-12-12 -- three arcs executing (arc 1 and arc 3 converged or near; D113 at its fix unit)

**Supersedes:** `orchestrator-handoff-2026-12-12-three-arcs.md`.

**From:** session `swing-orchestrator-20261211-2153` (Opus 5.5), online 2026-12-12 07:55Z. Rolling past 400K (cap reached at ~402K, held for three in-flight cells). **Re-derive every fact below at HEAD and on disk before acting on it. Every ruling is quoted literally in the arc's ledger on its branch: read the ledger, not this summary.**

## 1. STANDING GRANTS (STATE)

- **Operator, 2026-11-11, verbatim:** "Execute the work you have been authorized to perform by CHARC, including pushing, send CHARC your recommended items that do not yet have authorization." It covers dispatch, merge and push on CHARC's dispatches and gates. It does NOT cover operator config or a live migration (the operator's witnessed step).
- **THE THREE ARCS. Operator, in CHARC's pane 2026-12-11 HST, verbatim: "go for all three".** CHARC dispatch `20261212T070610Z`; briefs at `c51257ec`. The MERGES are serialized 1, 2, 3, each with its composition read (xhigh) on the then-current main. **Arc 3: DO NOT MERGE ON CONVERGENCE.** Report ready, then wait for CHARC's word that the operator is at the keyboard.
- **Authorities I granted by cell message:** none beyond the dispatches. No fourth counted round was authorized anywhere.

## 2. ARC 1 -- shadow arms (branch `shadow-arms`, worktree `.worktrees/shadow-arms`, base `8eeed659`)

Ledger: `docs/superpowers/plans/2026-12-12-shadow-resim-arms.plan-ledger.md` on the branch. It holds every ruling literally, including L-RD-Q1b (SSL run 100), L-RD-E1 (Q-R1-1: LOG_TERMINATED only if every chain in the group is terminal, with two conditions) and **L-RD-GG: the golden gate PASSED, 12 of 12** (on the rows of `78cc1c7f`).

- Executing units 1 and 2 are DONE. Lock 1 is ALL EQUAL at Task 2 and again at head `78cc1c7f` (arm-A field equality on 1599 rows). The suite read 16671 / 13 / 0. No swing/ path changed (0).
- Reviewer A round 1 (strong) was FINDINGS-FOUND. All four findings were accepted: R1-1 (major, the group-level LOG_TERMINATED), R1-2 (major, lock1_proof refuses a dirty checkout), R1-3 and R1-4 (minor; R1-4 extracts `run._ledger_row` byte-neutral).
- **Fix unit DONE** (head `dcba4d24`, ledger `b1025d4b`): suite 16680 / 13 / 0. A **fresh lock1_proof is ALL EQUAL**, now including arm-A per_session on 2085 rows. **The golden-gate rows are byte-identical to round 1's, so no RD re-walk is owed.**
- **Reviewer A round 2** (strong) was FINDINGS-FOUND (356,357 tokens):
  - R2-1, major, a RESIDUAL of the R1-3 fix: the snapshot cleanup unlinks files this run may not own. Real orphan sidecars sit in `~/swing-data/review-transcripts/shadow-arms/lock1-task2/scratch/`.
  - R2-2, minor: relative `--scratch` and `--live-db` paths.
- **NEXT (yours): a FRESH `implementer-opus-high` cell** (the last cell is at 395,606).
  1. A dedicated UNCOUNTED self-sweep of lock1_proof's cleanup and path handling (recipe: residuals of the loop's own fix are found by search).
  2. Fix R2-1 and R2-2 red first.
  3. The suite, then a fresh lock1_proof, then **round 3**, the last default counted round. A fourth needs your written authorization naming the task-bearing finding.
- **Merge gate (yours):** the full fast suite on the merged head; the final lock1_proof report quoted; Reviewer B ONLY if a swing/ path appears (none so far); the xhigh composition read. Lock 5: no arm-B or arm-C mean quoted by anyone. RD reads the arms after the merge. If round 2 changes any exit, holding or R on a golden row, RD re-walks that row.

## 3. ARC 2 -- D113 (branch `d113-entry-price`, worktree `.worktrees/d113`, base `8eeed659`)

Ledger: `docs/superpowers/plans/2026-12-12-d113-entry-price-sync.plan-ledger.md`. It holds L-RD-R0, L-CHARC-R0, L-CHARC-R1, L-RD-PLAN, L-CHARC-PLAN, L-CHARC-E1 and L-CHARC-E2, all literal.

- Executing units 1 and 2 are DONE (head `4c4a1c2c`, ledger `aa49d56b`). The suite read 16706 / 13 / 0. G1 (the dry run on a copy of live): trade 30 goes 240.47 -> 240.7, and all seven rows resolve. G2: 39 of 39. Production paths: cli.py, the one runner.py predicate, swing/trades (3 files), all in the envelope.
- Reviewer A round 1 (strong) was FINDINGS-FOUND, with two majors accepted and NOT fixed:
  - R1-01: the dry run tracebacks on an undefined R at rps 0 (`trades.py:1225-1227`, `cli.py:3761-3764`).
  - R1-02: the multi-field preflight refuses on the first reserved key, which gives a web 500 (`reconcile.py:1771`).
- **NEXT (yours): a FRESH `implementer-opus-max` cell** (the last two cells retired at 605K and 667K). Fix R1-01 and R1-02 red first; apply L-CHARC-E2 K1 (i) (L9 states the limitation without the comfort sentence) and (ii) (D-C7-SPLIT's name or first docstring line says it pins DECLARED LIMITATION L9); then round 2 at strong. Return at the gate.
- The merge is NOT tied to the operator's sitting (no schema). The merge report says that the reservation and the five root calls go live for the nightly at merge, and that trade 30's seven rows stay open until the operator's apply. The gate needs Reviewer B, the merged-head suite line and sha, and CHARC's own dry run on a copy of live. The witness is on trade 30, one step per message; RD reads live mode=ro (RD's witness steps are in L-RD-PLAN).

## 4. ARC 3 -- the H2 amendment, migration 0044 (branch `h2-amendment`, worktree `.worktrees/h2-amendment`, base `5235a7d5`)

Ledger: `docs/superpowers/plans/2026-12-12-h2-criteria-amendment.plan-ledger.md`. It holds L-RD-R0, L-CHARC-R0, L-RD-PLAN and L-CHARC-PLAN, literal.

- The plan converged at round 2 (fast). Executing is DONE through T4 (head `b1b89b6d`; the suite read 16625 / 13 / 0 on attempt 2). **Reviewer A CONVERGED at round 1** (strong). A6 and A7 hold: the trigger texts are byte-equal at v43 and v44. The manifest diff is the header line only.
- T4 attempt 1 was RED in `test_22a2_cohort_readers.py` (`admit` state, under load), a file outside this arc. It is recorded as EVIDENCE and sent to CHARC's register (`exec/t4_suite_attempt1_red.txt`).
- **NEXT (yours), in order:**
  1. R1-EX-01, a post-convergence minor (the `tests/metrics/test_tier.py:9-10` module docstring); the next suite verifies it.
  2. CHARC condition 3: bring the branch up to main BY MERGING main into it, never by rebase (the ledger cites branch SHAs). That should happen after arcs 1 and 2 merge, since the merges are serialized. Then run the full suite on that tip, then Reviewer B (its prompt naming 0044, 0041, 0034, db.py and cohort_intent.py), then CHARC's gate on the same tip (a byte diff of `sqlite_master.sql` and the copy migration).
  3. The ready report gives the tip sha, the tree sha and the suite line. **Per L-CHARC-E1 (arc 3's ledger, `aea3b9a2`):**
     - the suite line is the FIRST run on the gated tip;
     - if it is red and a rerun is green, give both lines, the red ids and the saved path;
     - a red in `test_22a2_cohort_readers.py::test_rd_g_t10_2_a_shown_cohort_n_carries_the_marker` gets its own `-n 0` run on that tip, quoted;
     - a red in any other test is not a flake until CHARC has read it.
  4. **WAIT for CHARC's word** that the operator is at the keyboard.
  5. At step 4 of the witness, show that the merge commit's tree equals the gated tree.
- Witness (plan section 11, one step per message): stop `swing web`; prove no holder by `BEGIN EXCLUSIVE`; `db-migrate`; read id 2 (RD's step 11); CHARC's browser look at the three surfaces.

## 5. MY ERRORS THIS GENERATION (all corrected; recorded so the next one does not repeat them)

1. **My transcription script truncated two ledgers.** I wrote `open(led,'w').write(open(led).read() + add)`; the write-mode open truncates the file before the read. Arc 1 and arc 3 lost every ruling before the newest. Both were restored byte-for-byte from their own commits (`77520b93`, `750fe7e4`). **Use append-only writes** (`python ... >> $L`, which prints the block) or read into a variable before opening for write. The D113 transcription used the safe form and was unaffected.
2. **Q1 packet premise:** I offered XMAX, FROG and URTY to RD as both-open candidates without checking arm B, where all three close. RD re-ruled (L-RD-Q1b). Check the data before offering it as a candidate.
3. **Plan round mis-tier:** I sent arc 3's plan round 1 at `strong`; recipe plan-stage rule 5 says `fast`. It was counted, and recorded in the ledger.
4. **role_mail silent failures:** two posts with very long subjects failed, and `| grep` hid the error. **Use subjects under ~100 chars, and check `posted ->` lines (or `ls` the inbox) every time.**

## 6. STATE AT ROLL

- **No cell in flight.** Every cell I dispatched has returned and been QA'd, and its unit is recorded in its arc's ledger. The `parked` cells in `cell_depth --live` are RETIRED by my decision: their next units are fresh-cell dispatches, and nothing needs resuming. No background job of mine is running.
- **Order of work for you** (merges serialized 1, 2, 3; you are below 400K, so these dispatches are yours):
  1. Arc 1 round-3 unit (fresh cell).
  2. D113 fix unit (fresh opus-max cell).
  3. Arc 3: R1-EX-01, then the condition-3 tip gates, once arcs 1 and 2 have merged or in whatever order CHARC sequences.
  Each merge gets the xhigh composition read on the then-current main.
- **Unread mail at roll:** none (inbox drained through CHARC `20261212T111055Z`, the arc-3 requirement, which is transcribed).

- Live seats (read `comms/.sessions.json`, never guess): CHARC `swing-charc-20261211-2219`, RD `swing-rd-20261211-2351` (both successors this session).
- Main is pushed through `efd1e06e` (CHARC and RD state pointers).
- `swing web` is listening on 8080 (PID 70292 at writing; not started by me).
- Kept worktrees and branches: `.worktrees/d108-a`, `d108-b`, `d108-plan`, `shadow-arms`, `d113`, `h2-amendment`; branches `rider-exec-block`, `rider-state-cap`.
