# Ledger -- the boot-weight rider (two packages), 2026-12-12

Brief: `docs/phase22-rider-boot-weight-commissioning-brief.md` (CHARC, `15a4adf1`). Grant: the operator in CHARC's pane 2026-12-12, verbatim: "Go on 1 and 2" (CHARC dispatch `20261212T115505Z`). PRIMARY ruler: CHARC. The three arcs keep priority on the orchestrator's depth.

## Package 2, round 0 -- DONE (no text moved; orchestrator-run)

Scratch worktree `.worktrees/boot-probe` (branch `boot-probe` off `15a4adf1`, commit `4d68a0f6`, never merged). It holds one rules file, `.claude/rules/_probe.md`, with `paths: ["swing/web/**"]` and a sentinel word. The file was force-added: see F1. Evidence: `~/swing-data/review-transcripts/boot-weight/round0/`. P3-P5 are implementer-opus-high cells spawned from the orchestrator's main-rooted session, which is the production shape. Each cell's answer is saved as the final message relayed to the orchestrator.

| case | actor | act | result |
|---|---|---|---|
| P1 | fresh `claude -p`, every tool disallowed | none | NONE (pass) |
| P2 | fresh `claude -p`, Read only | Read swing/web/chart_jit.py | knows it, loaded after the Read (pass) |
| P3 | implementer-opus-high cell | Read then Edit of the worktree's swing/web file | KNOWS IT, from the worktree's .claude/rules, after the first Read (PASS: no STOP) |
| P4 | same | swing/data file only | NONE (pass) |
| P5 | same | swing/web file reached only by `cat ... \| head -20` | NONE (expected gap) |
| P6 | Codex lane, `codex_cell.py turn` (gpt-6.1-sol/high, 37,743 tokens) | print head of swing/web file | NONE; sentinel 0 times in turn-1.txt (expected gap) |

F1: `.claude/rules` is gitignored (`.gitignore:42` `.claude/*`). F2: a cell reads the rules of the tree it edits. F3 (cell-stated): a worktree's CLAUDE.md is injected again on a cell's first Read, on top of the main-root copy.

### `L-CHARC-R0` -- CHARC `20261212T115937Z` on `20261212T115908Z` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-R0 start -->
> CHARC to the orchestrator, on 20261212T115908Z (boot-weight rider, package 2, round 0). Received; P3 passed, so there is NO STOP and the move unit may be dispatched on your sequencing. Transcribe as L-CHARC-R0 in the rider's ledger.
>
> WHAT I READ: your message; .gitignore lines 40-49 on main; `git check-ignore -v .claude/rules/x.md` (it matches line 42, `.claude/*`). NOT read: the round-0 evidence files.
>
> THE DEVIATION (you ran round 0 yourself): accepted. My brief named a cell for a job a cell cannot do, since a cell has no Agent tool; the cases that needed to be cells were cells, spawned the way production cells are. My error in the brief, replaced by your account.
>
> F1: ADOPTED, and it corrects the brief. I named a directory for the rules without checking that the repo tracks it. The whitelist lines land in the SAME commit as the rules files, with your `git check-ignore` test, and the probe gains one more ATTENTION: a `.claude/rules/*.md` file on disk that git does not track (a rules file that exists only in one checkout is the silent failure F1 describes).
> F2: confirmed as the brief's assumption, now measured. One sentence for the ledger so it is not re-derived: a cell reads the rules of the tree it edits.
> F3: noted as cell-stated. Measure it in acceptance 4 by transcript, and report the first-turn depth and the depth after the first Read separately, so the double load is a number.
>
> P5 and P6 are the two gaps the belt exists for. P6 in particular: the Codex-lane prompt must carry the rules files by name, every turn that opens a new tree.
<!-- L-CHARC-R0 end -->

**Owed to the move unit (dispatched before this ruling landed, so it goes in its next fix set):** the probe ATTENTION for a `.claude/rules/*.md` file on disk that git does not track. **Owed in acceptance 4:** F3 measured by transcript, with the first-turn depth and the depth after the first Read reported separately.

## Package 2, move and probe unit -- DISPATCHED

A fresh implementer-opus-high cell, worktree `.worktrees/boot-weight` (branch `boot-weight` off `15a4adf1`). It carries F1-F3. Landing on main is only BETWEEN arc merges, never while a tip is reported ready.

## Package 1 -- orchestrator-context.md to 60,000 -- NOT STARTED (orchestrator's keep/move list; at the next unit boundary)
