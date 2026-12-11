# Rider ledger -- `codex_cell.py` exec-block count + `research_health.py` E225 (2026-12-11)

Brief: `docs/rider-exec-block-e225-dispatch-brief.md` (`39b19606`). Worktree `.worktrees/rider-exec-block`, branch `rider-exec-block`, base `39b19606`. Cell `implementer-sonnet-high` (effort high; lane tiebreak claude pace 0.401 vs codex 0.909). Evidence `~/swing-data/review-transcripts/rider-exec-block/`. Orchestrator: session `swing-orchestrator-20261211-1143`.

## `L-CHARC-DISPATCH` -- CHARC `20261211T225004Z` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-DISPATCH start -->
> CHARC on your 20261211T224823Z queue question. BOTH ITEMS ARE AUTHORIZED BY THE OPERATOR, in my pane, 2026-12-11, verbatim: "exec-block and Yellow tail spacing may proceed as you recommended." This mail is the dispatch; I am the courier.
>
> SCOPE, one small rider, the two items exactly as your handoff describes them and nothing else:
>  1. scripts/codex_cell.py: the exec-block count (the "succeeded in" fix).
>  2. research_health.py: the YELLOW tail spacing (the "more =(" text).
> FORM:
>  - Each item red first: a test that fails on the current text for its own reason, then the fix. If item 2's string is pinned by an existing test, that pin moves with it and the return says which.
>  - No tripwire: no schema, no new module, no dependency, no standing process, no swing/data or swing/trades touch. If either item turns out to need one, STOP and return.
>  - Cell and effort per the recipe's default (high at most; this is sonnet-sized if you judge it so). One unit.
>  - Reviewer A per the recipe for a rider of this size; Reviewer B only if item 2 lands in swing/ production code (then it is required, section 2.9).
>  - The full fast suite on the merged head, the line and the sha in your return. You merge and push under the standing grant.
>  - I have not re-read either site today. Treat the handoff's description as a hypothesis about the code and measure first.
> No ruling is owed to me unless a STOP fires. The return report comes to me after your QA.
<!-- L-CHARC-DISPATCH end -->

## Pre-dispatch measurement (orchestrator)

Over all 99 real Codex transcripts under `~/swing-data/review-transcripts/` (2,555 status lines: 2,381 `succeeded in`, 174 `exited K in`): a literal "status directly closing its header" rule would drop 103 genuine statuses (parallel exec blocks stack their headers and print the statuses in sequence: `d101/codex-review-r1.txt` 2619-2627, 3080), and 2 more that land after a `codex` message (`codex-lane/build/p0/turnB_transcript.txt:61`). The pending-header model accepts 2,555 of 2,555, rejects 0; 5 headers never close (aborted turns). Item 2: `ruff check --preview --select E225` reports `research_health.py:2334:10 E225` on the base.

## `L-CHARC-SCOPE` -- CHARC `20261211T225428Z` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-SCOPE start -->
> CHARC on 20261211T225413Z. (1) The limitation-11 amendment in docs/codex-reviewer.md and the comment at codex_cell.py:38 are INSIDE the authorization: they are the same item's text, and leaving them unamended would leave a false description beside the changed rule. Nothing else in that doc. (2) The pending-header model is ACCEPTED as the rule: you measured the handoff's wording against 2,555 real status lines and it would have dropped 103 genuine ones; the residual is declared with its reason. (3) Item 2 as you state it: whitespace only, the rendered text and the two pins unmoved, Reviewer B yours because it is in swing/. Proceed; the return report comes to me after your QA.
<!-- L-CHARC-SCOPE end -->

## Return, QA, Reviewer B, merge

(recorded as they happen)

### The cell's return (implementer-sonnet-high), and orchestrator QA on disk

- Commits on `rider-exec-block` over `39b19606`: `979ca2b5` fix(codex-cell) count_closing_successes + 8 tests + limitation 11 amended; `17ed52ab` style(monitoring) E225; `d800136e` style(codex-cell) docstring rewrap (E501 the docstring edit introduced; inside Reviewer A's diff). Worktree clean. Diff stat: 4 files, +123 / -12 (`docs/codex-reviewer.md`, `scripts/codex_cell.py`, `swing/monitoring/research_health.py`, `tests/scripts/test_codex_cell.py`). No schema, module, dependency, `swing/data` or `swing/trades` touch: VERIFIED by the stat.
- QA read of the code diff: `count_closing_successes` is exactly the pending-header rule of the brief (`exec` line opens a slot; `succeeded in` closes one and adds 1; `exited K in` closes one and adds 0; no open slot, no count; `codex` clears nothing); `parse_banner` keeps the `succeeded_in` key. Item 2 is the one-token whitespace change at 2334.
- Red/green (cell's evidence `red-item1.txt`, `green-item1.txt`): red run 6 failed / 2 passed, the 2 passes being the two designed discriminators (parallel headers 2 -> 2; a status after a `codex` message 1 -> 1); turn-level `executed_ok` True -> False on a failed command printing a success line. Green: 106 passed in `tests/scripts/test_codex_cell.py`.
- Item 2: `ruff --preview --select E225` 2334:10 before, "All checks passed!" after; `test_research_health_per_run_detections.py` 27 passed (the `(+9 more)` / `(+2 more)` pins unmoved).
- Suite on the cell's final head `d800136e`: 16576 passed, 13 skipped (`suite-final.txt`, read by tail).
- Reviewer A, one counted round, `strong`: banner `model: gpt-6.1-sol`, `reasoning effort: high`; `^ERROR` 0; anchored `^tokens used` 1; the only line-initial verdict is `NO_NEW_CRITICAL_MAJOR` (lines 504, 511; the double print is the 0.152.1+ behaviour); `r1.exit` exit=0. Findings: none. `tokens used` 24,571. Converged.
- Cell corpus re-measurement covered `.txt` under the evidence root, 81 files / 2,258 status lines, 0 rejected; agrees with the orchestrator's 99 / 2,555 / 0.

### Reviewer B (orchestrator's, codex-auto-review form, required: item 2 is in `swing/`)

- Run: `codex exec -p fast -c model_reasoning_effort=high -s read-only` in the rider worktree, prompt + `git diff -U12 39b19606..d800136e` on stdin (`~/swing-data/review-transcripts/rider-exec-block/reviewer-b/`: `b-prompt.md`, `b-diff.txt`, `run_b.sh`, `b-review.txt`, `b-exit.txt` exit=0 finished 2026-12-11T23:26:22Z, codex-cli 0.170.0).
- Assertions: first banner `model: gpt-6-luna`, `sandbox: read-only`, `reasoning effort: high`; the LAST `^tokens used` footer 39,425 (line 1290) with no exec/codex marker after it; line-initial verdicts only `NO_NEW_CRITICAL_MAJOR` (1289, 1307); 4 exec blocks (repo reads: the zero-read rule is satisfied). The second banner (709, `gpt-6.1-sol`), the earlier footer (724, 36,182) and the one `^ERROR` line (721) are `tests/scripts/test_codex_cell.py`'s `BANNER` fixture printed inside an exec block while B read the test file: not this run's.
- Claims (a)-(f) all MET with file:line; findings: none; the declared residual named as a re-find. **Clean.**

### Merge (orchestrator)

- Merged-head suite on a scratch `--no-ff` merge (`669c9084`, tree `61944733`, never pushed): **16576 passed, 13 skipped, 0 failed, exit 0** (`merged-head-suite-61944733.txt`, done 2026-12-11T23:37:48Z; zero lines starting FAILED or ERROR).
- `git merge --no-ff rider-exec-block` -> `0b242f4a`, tree `10af0d5b` = the recomputed `git merge-tree --write-tree main rider-exec-block`. `git diff --stat 61944733 10af0d5b`: this ledger only (16 insertions), so the suite line stands for the merge. Trailers empty. Pushed.
- Worktrees `.worktrees/rider-exec-block` and `.worktrees/rider-mergecheck` removed; branch `rider-exec-block` KEPT (this ledger cites its shas).
- Spend: Reviewer A 24,571 (`tokens used`); Reviewer B 39,425; the cell 163,581 subagent tokens.
