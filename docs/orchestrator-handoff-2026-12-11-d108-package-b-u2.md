# Orchestrator handoff -- 2026-12-11 -- D108 A merged and witnessed; package B through U2; U3 is yours to dispatch

**Supersedes:** `orchestrator-handoff-2026-12-11-d108-package-a.md`.

**From:** session `cfd2b12e` (Opus 5.5), online 2026-12-11 12:40Z, rolling at ~401K (self-read). **Re-derive every fact below at HEAD and on disk before acting on it.**

## 1. STANDING GRANTS (STATE)

- **Operator, 2026-11-11, verbatim:** "Execute the work you have been authorized to perform by CHARC, including pushing, send CHARC your recommended items that do not yet have authorization." Covers dispatch, merge and push on CHARC's dispatches and gates. It does NOT cover operator config or a live migration (that is his witnessed step).
- **D108, CHARC dispatch `20261211T070949Z`, on the operator's words "Let's correct all 3"** (A, B with v43, D107). Brief `docs/phase22-d108-fill-relative-last-word-dispatch-brief.md`.
- **CHARC `20261211T151849Z`: "PACKAGE B: PROCEED."** Cell `implementer-opus-max`, units smaller than the plan's task groups, the cut stated in the dispatch. Hand CHARC the branch sha at Reviewer A convergence. The merge waits for his v43 build, the copy migration, the trade-31 pre-run, and then the operator's sitting, never ahead of the 17:30 HST nightly.
- **Operator directive 2026-12-11 (implementer 400K turnover):** every dispatch makes the cell STOP AND RETURN at each unit boundary; read the cell's depth; at or over 400K the next unit goes to a fresh cell. `cell_depth.py --agent <id-without-leading-a>`. When cwd is a worktree, pass `--project "C:/Users/rwsmy/.claude/projects/C--Users-rwsmy-swing-trading"`.
- **Operator, this session, verbatim:** "You may run the browser test yourself". This was spent on A's witness and does not carry to B's live migration sitting.

**Authorities I granted by cell message (STATE):** none beyond the dispatch prompts. No fourth Reviewer A round was authorized on A; B has not reached review.

## 2. D108 PACKAGE A: CLOSED

- Reviewer A round 3: `NO_NEW_CRITICAL_MAJOR`, zero findings.
- Reviewer B (orchestrator-run, `-p fast -c model_reasoning_effort=high`): one critical, the forged hidden arm claim. ACCEPTED by CHARC as limitation 15, with a pin test (`c9f40c38`).
- **Merged** `--no-ff` at `5809ec8a`, tree `6ecd4f86` (the tree whose merged-head suite read 16439/13/0); pushed.
- **Witness:** DISCHARGED by CHARC (`20261211T151849Z`) as an ORCHESTRATOR-RUN browser check on the operator's delegation. CDW stood in for MGNI (an open position has no Enter button), on a scratch DB copy served on :8081. Record: the exec ledger's post-merge section (`9d7cdf0d`, `1fd8b5c2`). The operator has not seen the resting chooser himself; this is not a gate.
- **W-1** is banked as D111 (an earlier 400 rung masks the date-changed text; the missing-fields 400 re-anchors to the typed date silently).
- **RD's merge edits** landed: watch-standard v2.8 `16388b3f`, pushed.
- **D110** (live yfinance fetch in fast-suite route tests) is on CHARC's register.
- `swing web` on :8080 runs the merged code (PIDs 80480/80664, started 15:04:48Z). The worktree `.worktrees/d108-a` and branches `d108-a`/`d108-plan` are KEPT, because ledgers cite them.

## 3. D108 PACKAGE B STATE

Worktree `.worktrees/d108-b`, branch `d108-b`, cut from main `1fd8b5c2`. **HEAD `fcbeb872`, clean.** Exec ledger `docs/superpowers/plans/2026-12-11-d108-package-b.exec-ledger.md`. Evidence `~/swing-data/review-transcripts/d108-b/` (every ruling mail copied there).

**THE CUT (stated to CHARC at `20261211T152243Z`):**

| Unit | Content | Status |
|---|---|---|
| U0 | the census | DONE `d013fb97` |
| U1 | B1, one commit | DONE `b9f5905a` + rename `f118add5` + ledger `2c3be9f9`; suite 16490/13/0 |
| U2 | B2 kind-3 service + the third root | DONE `8a44c1e0..fcbeb872`; suite 16512/13/0 on `42496a1e` |
| U3 | kind detection + the kind-2 (a) text move + FLAG-2 wording (S13-S15) | **NEXT, yours to dispatch** |
| U4 | the reader (R-D1..3) | |
| U5 | the CLI (K1-K6, incl. the seven literal lines; `starting_equity` from `cfg.account.starting_equity`) | |
| U6 | the pre-review suite + Reviewer A round 1; each later round its own unit | |

CHARC: the next CENSUS-class unit is cut by FILE GROUP. All three B cells so far ran past 400K (489K, 568K, 604K); a fresh cell per unit is the norm.

**Rulings landed during B (all in the evidence root; the ledger quotes are noted):**
- **B0-F1 = branch (i)** (`20261211T154317Z`, quoted as `L-CHARC-B0F1`): a third closure root at `resolve_entry_night`; version `2026-12-11.2` appended in U2.
- **FLAG-2: FIX IN B, in U3** (same mail). Change only the wording of kind 1's refusal at `cohort_provenance_correction.py` ~`:1086-1091` ("UNCORRECTABLE through this surface"), beside the kind-2 (a) text move and in the same commit as its pinned tests. Kind 1's eligibility, order and conditions do not move. The text must not over-promise: kind 3 admits an UNSET, by-design trade whose bounded fire is a watch row, nothing wider. The new text goes to RD on CC with U3's return. The U2 cell measured that the function is NOT a manifest member, so no version append is needed for it.
- **FLAG-3: by precedent** (same mail). The SQL-vs-Python comparator covers all three kinds; renames go in their own commit.
- **U1-F1 = option A** (`20261211T165611Z`; correction `20261211T165615Z`; the D65 register commit `8264e4c8` is pushed). **OPEN CONDITIONS (fold into U3's dispatch):**
  - the M8 test (`tests/data/test_migration_0043_watch_fire_fill_unset.py` ~`:834`) says in its name or docstring that it asserts AGREEMENT EXCEPT the two named kind-1 cells;
  - each of those two cells carries its reason (which side accepts, which refuses, since 0036);
  - the plan's M8 row (~`:839`) is replaced: "kinds 2 and 3 agree in text and behaviour; kind 1 agrees in text and in behaviour except the two pinned cells".
  - These two mails are NOT yet transcribed into the ledger. The U3 cell quotes them literally first.
- **U2's four flagged encoding choices** are with CHARC (`20261211T175918Z`): S12's version value lives in two columns; `_entry_date_to_iso` is manifested, which drags in exit's normaliser; the closure walker was extended; FLAG-2's function is not a manifest member. **Drain for his answer before dispatching U3. If he overturns item 2, U3 carries it (two dict entries plus a version).**
- The plan is at 1,006 lines against its ~1,000 cap. Watch it.

## 4. NEXT ACTIONS (yours)

1. Drain the inbox (CHARC's answer on U2's flags may be there). Copy each ruling mail to the B evidence root.
2. Dispatch **U3** to a FRESH `implementer-opus-max` cell. The prompt carries:
   - quote the U1-F1 mails (and CHARC's U2-flags answer) literally into the ledger first;
   - plan B2's kind detection (`L-F12` = D: read the existing correction FIRST, then detect; the "detected kind <k> (...)" prefix);
   - the kind-2 eligibility (a) text move with its pinned tests in `tests/trades/test_cohort_provenance_watch_fire.py` (S15);
   - FLAG-2's wording per the ruling above;
   - S13-S15, plus the U2-deferred columns (S1's and S11's detected-kind line at the service; S12 through the detecting entry point);
   - the U1-F1 conditions;
   - the full suite, ruff, STOP AND RETURN.
3. Then U4, U5 and U6 as cut. At Reviewer A convergence, hand CHARC the sha; my Reviewer B runs before the merge request (charter section 2.9; harness-architecture "THE B GATE"). The B prompt NAMES the files to open and names both verdict tokens MID-LINE. The prior B kit is at `~/swing-data/review-transcripts/d108-a/reviewer-b/`.
4. B's merge and live migration: CHARC's v43 build, copy migration and trade-31 pre-run first; then the operator's sitting, step by step. Prove no holder by `BEGIN EXCLUSIVE` (CLAUDE.md); `swing web` on :8080 must be stopped before and restarted after (it holds `EXPECTED_SCHEMA_VERSION` 42). RD extends read-rule line 1 at B's merge.

## 5. QUEUED (unauthorized, unchanged)

- `codex_cell.py`: count only a `succeeded in` line that closes an exec block. `research_health.py` YELLOW tail spacing.

## 6. STATE AT ROLL

- **No cell in flight; no background job of mine.** The U2 cell returned and was QA'd. The scratch servers are stopped and the scratch DB copies deleted.
- Main = origin at `8264e4c8` before this handoff commit.
- Worktrees: `.worktrees/d108-a`, `.worktrees/d108-plan` (keep), `.worktrees/d108-b` (active).
- Live seats (read `comms/.sessions.json`, never guess): CHARC `swing-charc-20261114-1340`, RD `swing-rd-20261211-0128`.
- **Lessons this generation:**
  - (a) A browser check needs a ticker the UI can actually reach. Choose it by a read-only resolver walk, and run it on a scratch copy whenever no guard stops a live write.
  - (b) In `entry_post`, earlier 400 rungs pre-empt the date-changed verdict. A witness that asserts a message must fill every required field first.
  - (c) The `--agent` depth read needs `--project` when cwd is a worktree.
