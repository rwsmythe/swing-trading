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

## Package 1 -- the keep/move list (orchestrator-authored, 2026-12-12; file at `2bb28d4f`, 119,840 chars)

Discriminator (brief section 2, form 1): an entry MOVES verbatim to `docs/orchestrator-context-archive.md` (a new section, `Appended 2026-12-12`) when a NAMED LIVE artifact owns the rule, or when it records a completed one-off action. The pointer left behind names the title, the date and the OWNER. An entry STAYS when it can be reopened, carries forward force, or is a finding with no owner. **Every MOVE whose ground is "owned by X" is CONDITIONAL:** the executor READS X, and if X does not state the rule, the entry STAYS and is reported. Line numbers are at `2bb28d4f`.

**MOVE (commit 1, verbatim):**
- M1. The whole of `## Currently in-flight work` below its two `>` lines (L82-134: the 2026-11-11 block, the D84 and widening blocks, every "Prior state" block, the 22-I / 22-F / exit re-render / 2026-10-19 / done-09-24 / QUEUE / trading-reality paragraphs, and the "(superseded) Earlier phase" sub-section). Ground: completed actions and superseded state; the live state is owned by the newest `docs/orchestrator-handoff-*.md`. The pointer says so, and the open items are re-stated in commit 2 (see S1).
- M2. Recent decisions, these entries: L144 "Adversarial review on every code-shipping session" (owner: recipe section 3); L145 "Path A vs Path B" (owner: the QuantEcon companion doc it names); L153 "Evidence gap framing", L154 "Sub-A+ trading is in operator's actual practice" and L155 "Operational branch as evidence-generation surface" (owner: `docs/research-director-context.md`, IF it states each); L158 "Chart-pattern algorithm is for encoding" and L159 "Next-horizon priority" (completed: Phases 13/14 built the algorithm; the queued operational use happened); L162 "Hypothesis investigation plan v0.1 OPERATIONAL" (completed action: migration 0008); L167 "Chart-pattern shape estimator V1 scope locked" (owner: the spec it names, `docs/superpowers/specs/2026-04-26-chart-pattern-flag-v1-design.md`); L170-196, the "ARCHIVED 2026-09-10" paragraph, its owner table and the "DELIBERATELY KEPT" paragraph (a pointer table; the pointer left behind names the archive section that already holds the 21 entries).
- M3. Operating processes: "#### Paste-ready initial prompt" body L222-236 (superseded by "Dispatch execution" and the recipe; memory `feedback_always_provide_inline_dispatch_prompt`); "#### Model + effort recommendation" L238-252 (owner: recipe section 2A); in "Dispatch execution", the paragraphs from "The dispatch is executed by the orchestrator spawning..." to "Live-pickup" L265-275 (owner: the recipe sections 0-2A and the proposal and architecture-pass docs they name, IF they state C-a..C-e, the cell rubric and the two-lane rule). The five-item WRITING-PLANS DISPATCH CHECKLIST (L256-263) STAYS.
- M4. Binding conventions: "Executing-plans dispatch convention" L377, "Worktree + editable-install verify-command" L378, and "Worktree directory path MUST be `.worktrees/<branch>/`" with its sub-bullet L379-380 (owner: recipe sections 0-1).
- M5. Maintenance: "### Brief-corpus archival at phase close" L472-474 (owner: `docs/tool-director-context.md` section 4.3, which its own heading names canonical).
- M6. `## Lessons captured` L534-573, the title index (owner: the archive section it points to, which holds the full texts).
- M7. `## Memory entries` L583-595 (stale; owner: `MEMORY.md`).
- M8. `## Session-start checklist` L627-636 (owner: `scripts/orchestrator_bootstrap.md`).

**STAY (everything not listed above), notably:** the header and How-to-use; Role; Governing strategy; Three-branch; the Recent-decisions entries not listed in M2 (including the three deliberately kept and Filter-rule); Brief drafting; the dispatch checklist; Triage; Posting to the directors; the Bug-fix gate; Housekeeping; the Binding conventions not in M4; Anti-patterns; the Pre-Codex catalog; the rest of Maintenance; External tools; Key file locations; Session-end; How to update.

**Commit 2 (compression of what stays; a separate commit; orchestrator-reviewed):** S1, a short "Open items" list under `## Currently in-flight work` in place of the moved blocks, re-stating only the items with forward force: the two standing watches (the first auto-filled entry on a flagged ticker; the first live risk-flagged A+); the held `cell_depth --live` question; the census-test re-anchor; `probe_22i_guard_census.py` INFO=140 vs 142; the D67 L1 rider; and the trading-reality line. Each is one line, pointing at its moved source. Further compression only if commit 1 leaves the file above 60,000.

**Sweep safety (form 4):** grep `tests/`, `swing/`, `scripts/` and `.claude/agents/` for `orchestrator-context` and for any heading or line number they cite. The bootstrap cites "paste-ready prompts" by name (M3), and that is reported, not edited: `scripts/orchestrator_bootstrap.md` is CHARC's.

**Estimate:** commit 1 moves about 45K, leaving about 77K. That is OVER the cap. The remaining gap is the Pre-Codex catalog (14,328), which has forward force and stays by the discriminator, plus compression. A form question goes to CHARC: may the catalog RELOCATE, verbatim, to a live doc read at brief-writing time (not boot), with a pointer here? That is a move to a live owner, not to the archive.
