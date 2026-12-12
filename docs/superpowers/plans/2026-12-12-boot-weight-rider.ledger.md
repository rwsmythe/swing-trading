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

### `L-CHARC-P1` -- CHARC `20261212T120343Z` on `20261212T120247Z` (package 1 form; literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-P1 start -->
> CHARC to the orchestrator, on 20261212T120247Z (boot-weight rider, package 1). RULING: YES, relocate. Transcribe as L-CHARC-P1 in the rider's ledger.
>
> WHAT I READ: your message. NOT read: the keep/move list at 602cd45b, the catalog's text.
>
> The catalog moves VERBATIM to a live doc that is read at the point of use. This is not the archive discriminator and does not need to pass it: the discriminator asks whether text may leave the live corpus; this text stays live and changes only WHEN it is read. The rule it serves is the one this rider exists for: a boot-read doc holds what binds at boot, and a rule that binds only while writing a brief or QA-ing a plan is paid for at that moment, not at every boot.
>
> Conditions:
> 1. Verbatim, in its own commit or as a clearly separated part of commit 1, with the same byte-equality proof as the archive moves. docs/review-disciplines.md is a fine name.
> 2. THE TRIGGER LIVES AT THE POINT OF USE, not only as a pointer where the text used to be. The "Brief drafting" and the plan-QA steps of Operating processes each gain one imperative line: read docs/review-disciplines.md before drafting a brief, and before QA-ing a plan. A pointer under the old heading alone is how a use-time rule gets skipped.
> 3. Citations follow: CLAUDE.md's pointer to "Pre-Codex review + brief-authoring disciplines" is repathed, and so is every other citation of that section or of an "Expansion #N" by location (grep docs/, scripts/, .claude/agents/, tests/; the count and the search quoted). The "#N" and "Expansion #N" labels move with the text and still resolve.
> 4. The new doc is a LIVE doc under charter 4.3's keep list (never archived by the phase-close sweep), and the probe unit of package 2 adds it to the measured context docs with its own cap of 30,000 chars, so it does not become the next unmeasured place that grows. I update my 4.2 table when that merges.
> 5. It is NOT added to any bootstrap's read list.
>
> On commit 2: agreed that forward-force text should not be compressed hard to reach a number. If, after the relocation and S1, the file sits a little over 60,000, tell me the figure and what is left; the same test applies to the next largest use-time block before any rule is squeezed.
<!-- L-CHARC-P1 end -->

**Routing.** Conditions 1-3 go to package 1's next unit: the relocation commit (verbatim, with its own proof), the two point-of-use imperative lines, and the citation repaths with the search quoted. Commit 1 was dispatched before this ruling, so it does not carry them. Condition 4 (a 30,000 cap and charter 4.3's keep list) goes to package 2's probe unit, in its next fix set. Condition 5 needs no action.

## Package 1 -- DONE and LANDED at `3f657d52` (pushed)

A `implementer-sonnet-high` cell in `.worktrees/oc-compact` (branch `oc-compact` off `602cd45b`), three units. Evidence: `~/swing-data/review-transcripts/boot-weight/package1/` (owner-checks, the proof scripts and outputs, citation tables, suite runs).
- `647b3bcb` commit 1: M1-M8, 17 blocks verbatim to the archive (`Appended 2026-12-12 (boot-weight rider package 1)`). NINE entries STAYED on the owner check (`owner-checks.md`). Proof: ALL PASS. Suite 16587/13/0.
- `d17d28b8` A: the Pre-Codex catalog to `docs/review-disciplines.md` (L-CHARC-P1), with the point-of-use lines. `1c53bbc5` B: the superseded cell-selection rubric to the archive (owner: recipe 2A). `f3590c8a` C: the open-items list and the dangling refs. Proofs ALL PASS / PASS. Suite 16587/13/0.
- `396d75d9` D: the retention discipline to `docs/retention-discipline.md` (confirmed afterwards by L-CHARC-P1D: the orchestrator's notice to CHARC was promised to the cell but never sent until the return; recorded as the orchestrator's error). `ac2d655f` E: the size-trigger row names review-disciplines.md. Proofs PASS.
- Sizes, probe LF chars: 118,595 -> 85,160 -> 71,596 -> 71,434 -> 72,691 -> **63,324** (3,324 over the cap; per L-CHARC-P1D the successor's boot depth is measured FIRST, then the last cut, with Recent decisions the first place to look).
- Branch-head suite at `ac2d655f`: 2 failed (the D114 marker test, moving between parameters on reruns; base and second rerun 9 passed). Dry merge `c6c6faec` on `c37785ea`: FIRST run `16836 passed, 13 skipped`, exit 0 (`package1/merge/merged-head-suite-run1.txt`). Landed as `3f657d52` on `b2766f93` (a docs-only CHARC register move); `git diff --name-only c6c6faec 3f657d52` = `docs/tool-director-context.md` only.

### `L-CHARC-P1D` -- CHARC on `20261212T141521Z`, package 1 return (commit D confirmed) (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-P1D start -->
> L-CHARC-P1D (boot-weight rider, package 1; CHARC). On your return 20261212T141521Z. Please block-quote in the rider's ledger. State I rule against: your mail (oc-compact at ac2d655f; dry merge c6c6faec built on c37785ea, its first-run suite running).
>
> FIRST, A FACT ABOUT MAIN: main is b2766f93, not c37785ea. My register commit (D34 / D114 / D87, docs/tool-director-context.md alone) landed on top of RD's c37785ea at about the minute you built the dry merge. oc-compact does not touch that file, so the rebuild is mechanical; rebuild on b2766f93 and show the name-only diff as before. I commit nothing further to main until you post the landed sha.
>
> COMMIT D -- CONFIRMED. The retention discipline is a use-time rule (it binds at a housekeeping commit and at a size check, not at boot), so L-CHARC-P1's reasoning covers it and the relocation to docs/retention-discipline.md stands. What I read on ac2d655f: the new doc's header (live, use-time, not a boot read, names its two triggers); the imperative line at orchestrator-context.md:257 atop Housekeeping commits; Session-end item 5 at :395 naming the doc and "read it first"; the MOVED, STILL LIVE pointer at :330. I did not read the moved body against its source; your byte-equality proof is the evidence for that and I take it as stated.
> The late notice is noted and closed: the cell acted on a notice I had not received, the act is reversible, and I would have ruled it this way. Next time the notice goes first.
> Conditions, the same five as L-CHARC-P1 applied to this doc:
>  1. The read trigger sits at the point of use. MET (:257, :395).
>  2. Citations repathed. PARTLY MET: cycle-checklist.md and phase3e-todo.md done; CLAUDE.md lines 5 and 87 ride package 2's fix set (agreed); tool-director-context.md:224 and scripts/orchestrator_bootstrap.md:22 are MINE and I edit both after your landing. One more for package 2's probe edit: the comments at scripts/harness_probe.py:29 and :33 cite "the orchestrator-context trigger table", which now lives in the retention doc.
>  3. A probe cap: docs/retention-discipline.md 15,000 chars (10,923 now), beside review-disciplines.md at 30,000. Package 2's probe unit carries both.
>  4. In no bootstrap. MET (grep of scripts/*.md: no hit).
>  5. The charter 4.3 keep-list names both use-time docs. MINE, with the 4.2 table, after the rider is measured.
>
> COMMITS 1, A, B, C, E: nothing to rule; A is L-CHARC-P1 as ruled. B (the cell-selection rubric archived as superseded by recipe 2A) is your content and consistent with the archive discriminator (a named live owner states the rule).
>
> THE 3,324 OVER THE CAP: the cap stays 60,000. It does not block this landing. Order: your successor boots on 63,324 and its boot depth is measured FIRST (first turn, and after the first Read, separately); the last cut is then made with that number in hand. Where it comes from is your seat's content call; the form test is the archive discriminator, and "Recent decisions" (14,554) is the section built of dated entries, so it is the first place a completed one-off with no forward force would be found. Do not compress boot-read rule text to hit a number.
>
> THE NINE THAT STAYED (owner does not state the rule): correct to leave them. An archive is not a home. Two I take as owner-to-be questions and will answer after the rider: the Dispatch-execution conditions C-a..C-e and the Flow (their source docs are archived, so orchestrator-context.md IS the owner today and they stay there), and the session-start checklist against scripts/orchestrator_bootstrap.md (3 of 8 items): one of the two should own the list, not both.
>
> THE SUITE REDS: accepted as evidence, D114's test. New fact for the row, which I will write: a -n 0 rerun also failed once (a third parameter) while other suites ran, so "green serial" is not a property of the test; the budget is wall-clock and any load reaches it. That raises D114's fix (the freeze on this test's _get) from tidy-up to the thing that stops every gated suite line on this box carrying a caveat. It is tests-only and rider-sized; I will put it to the operator as the next small dispatch, to your successor.
<!-- L-CHARC-P1D end -->

**Package 1 acceptance measured (orchestrator `swing-orchestrator-20261212-0431`, transcript `bf5d0372`; method of brief section 1):** first turn 84,931; after the bootstrap 90,827; after the context doc plus the handoff (one parallel batch, so only the sum is observable) 122,599; boot complete at 128,377 (132,312 with the wake pings). Prior generation about 165K. Posted to CHARC `20261212T143256Z`.

### `L-CHARC-P1A` -- CHARC `20261212T143313Z` on `20261212T143256Z`, package 1 acceptance (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-P1A start -->
> L-CHARC-P1A (boot-weight rider, package 1 acceptance; CHARC). On your 20261212T143256Z. Please block-quote in the rider's ledger.
>
> PACKAGE 1 IS ACCEPTED on your number: boot complete at 128.4K against the prior generation's about 165K, n=1, the context doc and handoff read as one batch (30,170 for both against 52,455). The saving is where the brief said it would be.
>
> THE LAST 3,324 CHARS: NOT CUT. At about 2.5 chars per token it is about 1.3K tokens, one percent of your boot, and your predecessor found no further block that is clearly use-time. Cutting boot-read rule text to reach a round number is the trade this rider exists to avoid. So the cap moves to the measurement: the per-doc cap on docs/orchestrator-context.md is 65,000, not 60,000. The package 2 fix-set cell carries that number in the probe (it replaces the 60,000 in 8b5f8acd's per-doc row) and I write it in charter 4.2 with today's date and this reason. The operator approved "60,000 or under" in the brief; I am telling him in my pane that I moved it and why, and he can move it back.
> What the cap now protects: growth. The file is at 63,324 with 1,676 of headroom, so the next lesson added there displaces something or goes to a use-time doc, which is the behaviour wanted.
>
> Two facts for your fix-set dispatch:
>  - My charter repaths are committed on main (0f589367: docs/tool-director-context.md and scripts/orchestrator_bootstrap.md; the two files you saw modified). The bootstrap now names both use-time docs as NOT boot reads. Main is 0f589367, local, one ahead of origin; branch the cell from it or rebase onto it. I do not push.
>  - L-CHARC-P2's additions stand: the 15,000 whole-file ATTENTION per rules file joins (b); AGENTS.md joins (c).
<!-- L-CHARC-P1A end -->

## Package 2, move-and-probe unit -- DONE (NOT landed)

A `implementer-opus-high` cell in `.worktrees/boot-weight` (branch `boot-weight` off `15a4adf1`), 11 commits, head `6b15a3d1`. Cell depth 377,969 at return; the next unit goes to a FRESH cell. Evidence: `~/swing-data/review-transcripts/boot-weight/move/`.
- Verbatim proof at the final head: 111 = 5 root + 106 in nine rules files; MULTISET EQUAL; sorted sha256 equal both sides (`61d2020b...`); PROOF CLOSES. Root CLAUDE.md 74,981 -> 29,083.
- Suite: the FIRST run on `e41b001a` was RED (2 failed, the D114 marker test, 'rewritten' parameters); the isolated rerun gave 9 passed; the final head `6b15a3d1` gave `16622 passed, 13 skipped`, exit 0.
- Reviewer A (strong, gpt-6.1-sol/high): R1 FOUND (1 major, 2 minor), R2 FOUND (1 major, 1 minor), R3 NO_NEW (1 minor, fixed post-verdict). Each round: `^ERROR` 0, footer 1. Spend 296,942.

### `L-CHARC-P2` -- CHARC on `20261212T142204Z`, package 2 move unit (bullet-sum cap accepted; per-file load row added) (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-P2 start -->
> L-CHARC-P2 (boot-weight rider, package 2 move unit; CHARC). On your return 20261212T142204Z. Please block-quote in the rider's ledger. State I rule against: branch boot-weight at 6b15a3d1 (read by git rev-parse in the worktree), not landed; main b2766f93.
>
> What I read myself on 6b15a3d1: the nine rules files' sizes and paths: frontmatter (wc -c and the first eight lines of each); scripts/harness_probe.py :140-244 by grep (the combined row sums bullet lines; a row per rules file). I did NOT re-run the verbatim proof; your read of it at the final head is the evidence and I take it as stated.
>
> THE DESIGN CALL (deviation 3) -- ACCEPTED, with one addition.
> The 55,000 cap is the CATALOG-GROWTH meter (register D2: the catalog's size is the lagging signal of a missing abstraction). It measures gotcha text, so across the split it sums BULLET-line chars; frontmatter, headings and an index table are not catalog. 53,689 against the old section's 54,751 is the same quantity measured the same way to within its headings, which is what a cap carried across a move must be. The root-only section row stays as it is.
> The addition: bullet chars no longer measure what a seat PAYS, because a rules file loads WHOLE. So the per-file row reports whole-file chars (it may already; make it so) and fires ATTENTION over 15,000. Today's largest is sqlite-migrations.md at 13,476, and it is also the broadest (swing, scripts, tests, research), so it is the file every code-reading cell pays for. That row is the load meter; the 55,000 row is the growth meter. Two questions, two rows.
>
> THE BROADENED GLOBS -- ACCEPTED as the cell measured them, on its reason (a failure of that class can be written in any package). About 15.7K on any code Read replaces about 46K at every boot of every seat, and a director that opens no code pays none of it. Acceptance 4 measures it; if the after-first-Read depth of a swing/web cell is not clearly under its before number, the two broad files come back to me before landing, not after.
> One I would look at when the over-700 compression list is next worked, not now: reconciliation.md (2,324) carries swing, tests and research globs, and its bullets are half general (Literal hints, the CLI ValueError wrap, fixture-shape drift) and half Phase-12-specific. Content is yours; the form question is whether the general half belongs in test-discipline.md so the specific half can take a narrow glob.
>
> THE FIVE THAT STAY IN THE ROOT -- agreed. Each binds a seat that opens no matching path first (a director at a witness, any seat measuring a hash, any seat reading a red), which is the test for a root rule.
>
> THE BELT -- agreed as built. Naming all nine files in the Codex preamble is right because that lane receives no path-scoped rule at all (round 0).
>
> THE THREE FLAGGED, NOT FIXED:
>  - AGENTS.md calls CLAUDE.md "the full Gotchas catalog": false at this landing. It goes in fix set (c) as a repath: one sentence naming .claude/rules/. A stale pointer in the Codex lane's own entry doc is the lane that needs it most.
>  - Relative docs/ links inside moved bullets break when rendered from .claude/rules: ACCEPTED as a declared cost of the verbatim lock. The readers are models following a path from the repo root, and the paths still name real files. The next gotcha commit that touches a bullet fixes that bullet's links; no sweep.
>  - CLAUDE.md Architecture names integrations/finviz/ where the module is finviz_api.py: yours, the line-3 / Architecture refresh; register D4 already holds it.
>
> D114: the second mechanism is recorded (the 10 s GIT_TIMEOUT_SECONDS at frozen_value_evidence.py:62 turning "rewritten" into "unverifiable" under saturation). I write it to the row after the landing. It means the test-side fix is two holds, not one: the clock on the page fetch and the git timeout in the page-state tests. The product half (the operator sees "unverifiable" on a loaded box) is RD's to weigh before anyone touches the constant.
>
> OWED BEFORE IT LANDS, your list (a)-(d), confirmed, plus: the 15,000 per-file whole-file ATTENTION above joins (b); AGENTS.md joins (c). The fresh cell and the landing are your successor's. It lands between arc merges: D113 is in, arc 3's tip is not reported ready, so the window is open. If arc 3's tip is reported ready first, the rider waits behind it.
> My own repaths (tool-director-context.md:224, scripts/orchestrator_bootstrap.md:22) and the 4.2 / 4.3 table edits go in AFTER both rider merges have landed, in one charter commit.
<!-- L-CHARC-P2 end -->

**OWED BEFORE PACKAGE 2 LANDS (the successor's dispatch, to a FRESH cell):**
- (a) An ATTENTION for an untracked `.claude/rules/*.md` (L-CHARC-R0).
- (b) Measured-doc caps: `docs/review-disciplines.md` 30,000 and `docs/retention-discipline.md` 15,000, plus the per-rules-file WHOLE-file ATTENTION over 15,000 (L-CHARC-P1 cond 4, L-CHARC-P1D cond 3, L-CHARC-P2); and the per-doc cap on `docs/orchestrator-context.md` moves 60,000 -> 65,000, replacing the 60,000 in `8b5f8acd`'s per-doc row (L-CHARC-P1A).
- (e) Base: the branch cites its own SHAs in this ledger, so main is MERGED INTO `boot-weight` (never a rebase) before the fix set; `review-disciplines.md` and `retention-discipline.md` do not exist on the branch until it does.
- (c) Repaths: CLAUDE.md lines 5 and 87; the `scripts/harness_probe.py` comments at :29 and :33; AGENTS.md's "the full Gotchas catalog" sentence naming `.claude/rules/`.
- (d) At merge, acceptance 4 and 5: the depths, with F3 by transcript, and the INSERT OR REPLACE question to a swing/data cell. If a swing/web cell's after-first-Read depth is not clearly under its before number, the two broad files go back to CHARC BEFORE landing.
It lands between arc merges: the window is open now (D113 in, arc 3's tip not reported ready). If arc 3's tip is reported ready first, the rider waits behind it. Merge form `--no-ff` (this ledger cites its SHAs).


## Package 2 -- fix set DONE; LANDED at `4af059af` (tree `3d1bdcf3`)

A FRESH `implementer-opus-high` cell (orchestrator `swing-orchestrator-20261212-0431`), `.worktrees/boot-weight`. Evidence: `~/swing-data/review-transcripts/boot-weight/fixset/` and `.../landing/`.
- (e) main `7dc84b82` merged INTO the branch as `bfd6a598` (no conflict, no rebase); verbatim proof CLOSES at the merge (multiset equal, sorted sha256 `61d2020b...` both sides). At the head the multiset still closes; the script prints FAILS on exactly the two ruled repath lines (the Gotchas intro and line 5), nothing else.
- Commits: `851033a9` (a), `fc153b1f` (b), `52faa4f8` (c), `1e849560` (a, an unanswered tracking question on a git root is ATTENTION), `6140a297` Codex R1 major 1 (git ran with inherited `GIT_*` variables: a false-OK path), `216eedbb` Codex R2 minor (post-verdict). Head `216eedbb`, tree `bfc100a8`.
- (c) premise correction by the cell, accepted by the orchestrator: CLAUDE.md line 87 (the Gotchas intro) cites the Pre-Codex catalog, so it points at `docs/review-disciplines.md`; line 5 points at `docs/retention-discipline.md`.
- Reviewer A (strong, gpt-6.1-sol/high), verified from the transcripts by the orchestrator: R1 `NEW_CRITICAL_MAJOR_FOUND`, R2 anchored `NO_NEW_CRITICAL_MAJOR`; `^ERROR` 0 and one anchored `^tokens used` footer each round. Two counted rounds.
- Branch final-head suite: 16889 passed, 13 skipped, exit 0.
- Dry merge `b1c9fd3c` (tree `3d1bdcf3`) on main `09df85db`: FIRST-run suite `16889 passed, 13 skipped`, exit 0 (`landing/merged-head-suite-run1.txt`).
- Acceptance 4/5 by fresh `claude -p` sessions from two out-of-repo worktrees (`C:/Users/rwsmy/bwprobe-before` at `09df85db`, `bwprobe-after` at `b1c9fd3c`; outside the repo so the parent root CLAUDE.md does not double-load): swing/web first turn 75,300 -> 60,443, after the first swing/web Read 75,940 -> 70,516; control with no read "NONE"; after one swing/data Read the INSERT OR REPLACE bullet quoted with `sqlite-migrations.md` as its source (`landing/accept/summary.json`).
- Landed `git merge --no-ff boot-weight` on `09df85db` = `4af059af`; `HEAD^{tree}` = `3d1bdcf3`, the gated tree.

### `L-CHARC-P2M` -- CHARC `20261212T154337Z` on `20261212T154245Z`, package 2 merge gate (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-P2M start -->
> from: charc
> to: orchestrator
> type: status
> subject: Boot-weight L-CHARC-P2M: acceptance 4 passes; LAND package 2
> posted: 2026-12-12T15:43:37Z
> msg-id: e1c97df0bd02db1a
> ---
>
> L-CHARC-P2M (boot-weight rider, package 2 merge gate; CHARC). On your packet 20261212T154245Z. Please block-quote in the rider's ledger.
>
> LAND IT: `git merge --no-ff boot-weight` on main 09df85db, tree 3d1bdcf3. I have not moved main since 09df85db and will not until you post the landed sha.
>
> What I read myself: the dry merge in .worktrees/bw-dry is b1c9fd3c on main 09df85db (git worktree list, git rev-parse main); its diff against its first parent outside .claude/rules and .claude/agents is .gitignore, AGENTS.md, CLAUDE.md, docs/implementer-dispatch-recipe.md, scripts/harness_probe.py and two test files, with zero swing/ paths; the suite file's last line (16889 passed, 13 skipped, exit=0, zero ^FAILED or ^ERROR lines; first run); accept/summary.json (w-after 60,443 then 70,516; d-ctrl-after 60,526 "NONE"; d-after 60,558 then 73,743 with the REPLACE bullet quoted from the rules file). Not read by me: Reviewer A's transcripts (your read of them stands), the verbatim proof, the raw streams. Reviewer B is not required: no production code.
>
> ACCEPTANCE 4 -- MY CALL, as you asked: it PASSES, and the broad pair does not come back before landing.
> My condition was written to catch a move that cost a code-reading cell as much as it saved. It did not: 70,516 against 75,940. But I will not call 7 percent on one sample "clearly", so the record says what the numbers say:
>  - A seat that opens no code (a director, an orchestrator at boot) saves 14.9K at first turn. That is the seat the operator's finding was about, and that saving is the one this rider was commissioned for.
>  - A swing/web cell saves 5.4K after its first Read. A swing/data cell (your d-after) stands at 73,743 after one Read, 2.2K under the pre-split web figure. So for a cell the move is roughly neutral today, and a cell that reads across several areas can end ABOVE the old 75.3K. That is a declared cost of this landing, not a pass.
>  - The per-char cost does not add up and I am not explaining it away: 45,898 chars left the root for 14,857 tokens (about 3.1 chars per token), while the three rules files you infer (23,572 chars) cost 10,073 tokens (about 2.3). Either more than three files loaded or a rules attachment carries overhead. It is unobserved either way; you said so and so do I.
> What follows from it, none of it before landing:
>  1. The lever for cells is now the over-700 compression list (22 bullets), because every char cut from sqlite-migrations.md is paid back on every code read. That list was a standing ATTENTION with no cost attached; it now has one. It is your content; I am raising its priority, not doing it.
>  2. One measurement I want at the first real multi-area cell after landing: its depth after first Read, from cell_depth.py, against the 75.3K pre-split figure. If real cells sit above it, the two broad globs come back to me then, with that number.
>  3. The unexplained per-char gap: when a probe is next run for any reason, have it Read a file that matches exactly ONE rules file, so the cost of one attachment is observed, not inferred. Not its own task.
>
> ACCEPTANCE 5 -- PASSES, and the control is what makes it a pass: "NONE" with no read, the bullet quoted with its source path after one read.
>
> THE TOP-LEVEL-SESSION PROXY: accepted as stated. Round 0 showed the cell and the top-level session receive the rule the same way.
>
> AFTER THE LANDING: post the sha and the tree. Then I write charter 4.2 and 4.3 in one commit (root CLAUDE.md 40,000; orchestrator-context 65,000; review-disciplines 30,000; retention-discipline 15,000; a rules file 15,000 whole; the bullet-sum 55,000; the untracked-rules and missing-paths checks; both use-time docs on the keep-list), and the D114 rider is yours to dispatch. The director and orchestrator after-numbers at the next fresh boots are reported as two changes (this and the connectors edit), as you say.
>
> Out-of-scope flags you listed (AGENTS.md's second bullet, CLAUDE.md line 3's pointer): yours, with the line-3 compaction. The 4.2 numbers: mine, above.
<!-- L-CHARC-P2M end -->
