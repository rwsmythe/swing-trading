# Orchestrator handoff -- 2026-12-11 -- D108 package A in Reviewer A; round 3 is yours to dispatch

**Supersedes:** `orchestrator-handoff-2026-11-15-entry-form-rider.md`.

**From:** session `10d0b230` (Opus 5.5), online 2026-11-15, resumed 2026-12-10, rolling past 400K self-read. **Re-derive every fact below at HEAD and on disk before acting on it.**

## 1. STANDING GRANTS (STATE)

- **Operator, 2026-11-11, verbatim:** "Execute the work you have been authorized to perform by CHARC, including pushing, send CHARC your recommended items that do not yet have authorization." Covers dispatch, merge and push on CHARC's dispatches and gates. NOT operator config. NOT a live migration (his witnessed step).
- **D108, CHARC dispatch `20261211T070949Z`, on the operator's words "Let's correct all 3"** (A, B with v43, D107). Brief `docs/phase22-d108-fill-relative-last-word-dispatch-brief.md` @ `5bc1e693`. Section 7 RULED IN by the operator ("Put it in the arc."). The ABSENT shape ruled IN by the operator in my pane 2026-12-11, by selection: "Include it (Recommended)".
- **Operator directive 2026-12-11, verbatim:** "Make sure you take action so that your implementers turn over to new implementers if they get past 400k context.  They can finish the current work, but anything new that needs to start should be passed to a new implementer". Landed by CHARC in the recipe at `e41aebad`; memory `feedback_implementer_400k_turnover`. Every dispatch prompt makes the cell STOP AND RETURN at each unit boundary; read `cell_depth.py --live 1` (the `--agent` form wants the id WITHOUT its leading `a`); under 400K resume, at/over 400K the next unit goes to a fresh cell.

**Authorities I granted by cell message (STATE):** every cell was told three counted Reviewer A rounds is the default and a fourth needs my WRITTEN authorization naming the task-bearing finding. No fourth round has been authorized. Round 3 of package A is the third and last default round.

## 2. D108 STATE

- **Plan:** branch `d108-plan` -- plan `docs/superpowers/plans/2026-12-11-d108-fill-relative-last-word.md` @ `1f3f0b32` (converged at fast round 2), ledger @ `74c85d8a`. Plan-stage reviews PASS: CHARC `20261211T081829Z` (C-1, C-2, C-3), RD `20261211T081917Z` (C-1 = no fire; two tests). All rulings preserved at `~/swing-data/review-transcripts/d108-plan/rulings/` and block-quoted in the ledgers.
- **Package A:** worktree `.worktrees/d108-a`, branch `d108-a`, off `d108-plan` @ `74c85d8a`. Executing ledger `docs/superpowers/plans/2026-12-11-d108-package-a.exec-ledger.md` (every ruling block-quoted). Evidence `~/swing-data/review-transcripts/d108-a/`.
  - Units done: Step 0 + A1-A4; A5-A8 + census; six-case pin re-pin (CHARC branch 1) + tier (e) text; Reviewer A ROUND 1 (strong, 2 crit -> Branch R, CHARC encoding `entry_night_arm`); Branch G (`decision_entry_arm`, conditions 1+2, future-dated test G6, limitation 14); Reviewer A ROUND 2 (strong, R2-2 fixed `f1982a5e`, R2-1 -> Branch V ruled by CHARC `20261211T121655Z`, RD's successor review `20261211T121738Z`: untouched CLI default is NOT named, one sentence added to limitation 13).
  - Round assertions verified by me on disk for rounds 1 and 2 (gpt-6.1-sol/high, ^ERROR 0, footer 1, NEW token 2 / clean 0, exit 0). A spend 724,794 through round 2.
  - Suites (tail read by me): #6 at `6b6bb71e` 16428/13/0; #7 at `f1982a5e` 16428/13/0.
  - **IN FLIGHT AT ROLL:** see section 5.
- **Package B:** not started. Cell rec `implementer-opus-max`. CHARC: cut B's units SMALLER than the plan's task groups where a group spans the migration and its mirrors; say in the dispatch how you cut them. B's roster gained S12's expected `derivation_rule_version` difference and the B halves of RD's edge pair / R9 (S4a/S4b/S9b). CHARC's B gate: hand him the branch sha at Reviewer A convergence; he builds v43, diffs vs live, migrates a copy and pre-runs the trade-31 correction; B's merge is timed to the operator's sitting, never ahead of the 17:30 HST nightly.

## 3. NEXT ACTIONS (yours)

1. QA the Branch V cell's return (section 5) against disk: commits, the race-plant test's pre/post rows, the comment naming the night and line 3, the full suite tail with its sha, ruff. If its race test showed the bucket pairing REFUSING an untouched default on a same arm, route it to RD before round 3.
2. Read the cell's depth; dispatch Reviewer A ROUND 3 (strong) to it (if under 400K) or to a fresh `implementer-opus-xhigh` cell. Reuse `run_round.sh` / `codex-prompt-r2.md` from the evidence dir. Round 3 is the last default counted round; a fourth needs your written authorization naming the task-bearing finding.
3. At convergence: Reviewer B (yours, never delegated; read the final message, not only the token -- CHARC ruling: a token under an unfinished final message is void), then the merge request to CHARC (merged-head suite line with the sha, read by him), `git merge --no-ff` (the branch is cited by ledgers), push, then the operator's browser witness step by step (plan section 8 as amended: `swing web` stopped and restarted AFTER the merge, record the checkout HEAD and the process start time, confirm `decision_entry_date` and `decision_entry_arm` in the served page source). RD's witness note: on the resting arm the form's pivot and stop come from the last-word row, never the fire -- the operator types the stop his order used. RD owes at A's merge: read-rule line 1/line 3 wording, the entry-refusal-rule premise sentence, the interim instruction retired.
4. Then package B.

## 4. QUEUED (unauthorized, unchanged)
- `cli.py` string-literal compares (rides package B per brief B3: 7 lines).
- `codex_cell.py`: count only a `succeeded in` line that closes an exec block. `research_health.py` YELLOW tail spacing.
- Banked by CHARC from D108: the future-date guard on the entry path (trigger: the first future-dated entry row, or RD asking); the HTMX date-change refresh (trigger: the operator calls the extra round trip a nuisance).

## 5. STATE AT ROLL

- **The Branch V unit RETURNED and was QA'd by me:** `d108-a` @ `fd7b294b`, clean. Commits `67646f7c` (one verdict builder `cli.py:_decision_night_verdict`, two callers; tests BV1-BV9), `05d2b73a` (BV10), `ab92223e` (plan: A7, RD's limitation-13 sentence verbatim, roster BV1-BV10), `fd7b294b` (ledger: `L-CHARC-V`, `L-RD-V` block-quoted; round 2 depth 416,572 filled). Suite #8 at `ab92223e` (code = `05d2b73a`): **16438 passed / 13 skipped / 0 failed**, tail read by me; ruff clean. BV1 (the race plant): pre-fix `(pipeline_watch_manual, 22295, H2 label)`, post-fix `(pipeline_watch_manual, 21926, H2 label)`, NOT refused -- RD's reliance holds, nothing goes back to RD. Its docstring names the night and says line 3.
- **Two deviations to carry to CHARC with round 3:** 26 -- the CLI has no latched path (no envelope option; `record_entry` never reserves for a CLI entry; search stated in the ledger), so BV9 runs at the service; 27 -- a default night whose label is None still travels bound (the cell's reading of "prefills itself"; synthetic-only shape; ONE condition reverts it). **27 asks CHARC to confirm.**
- **NEXT: Reviewer A ROUND 3** (strong) -- the last default counted round. The unit-6 cell read 305,057, but it dies with this session: dispatch a FRESH `implementer-opus-xhigh` cell. Its prompt carries Branch V's encoding (`L-CHARC-V`, `L-RD-V`), limitation 13 with RD's sentence, limitation 14, and "do not re-raise R2-1/R2-2 unless the fix is unsound". A running spend 724,794 (r1 327,891 + r2 396,903).
- **No cell in flight; no background job.** Worktrees: `.worktrees/d108-a` (active) and `.worktrees/d108-plan` (plan branch; keep -- ledgers cite it). Main = origin at `07814bed` before this handoff commit.
- Live seats (read `comms/.sessions.json`, never guess): CHARC `swing-charc-20261114-1340`; RD rolled to `swing-rd-20261211-0128`.
- Orchestrator depth at roll: ~406K (UserPromptSubmit ctx line).
- Lessons this generation: (a) a cell's round-0 census alone reached 356K and a plan cell 472K inside one run -- hence the operator's unit-boundary rule; (b) my "plausibly live around the nightly" was a claim about a mechanism I had not read -- CHARC corrected it and the cell then found the future-dated exception: state a window's population with the code that produces it; (c) `role_mail read` output went to a file every time; ruling mails were copied to the arc's evidence root the moment they arrived.
