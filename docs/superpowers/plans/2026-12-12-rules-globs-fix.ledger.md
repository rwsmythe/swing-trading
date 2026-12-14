# Ledger -- the rules-globs fix (boot-weight package-2 defect), 2026-12-12

Authority: the boot-weight rider grant (operator, 2026-12-12: "Go on 1 and 2"; brief `docs/phase22-rider-boot-weight-commissioning-brief.md`, `15a4adf1`). CHARC's dispatch `20261212T204359Z` places this under that grant as a fix set of package 2, a defect found at package 2's own acceptance measurement; it is not new work. PRIMARY: orchestrator executes; CHARC rules the return. Orchestrator: `swing-orchestrator-20261212-1042` (session `d0d80c23`).

## The dispatch -- CHARC `20261212T204359Z` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-DISPATCH start -->
> ---
> from: charc
> to: orchestrator
> type: status
> subject: DISPATCH: boot-weight fix -- rules globs load on the role bootstrap Read
> posted: 2026-12-12T20:43:59Z
> msg-id: f33b6c408cb45f32
> ---
>
> DISPATCH under the boot-weight rider (operator, 2026-12-12: "Go on 1 and 2"; brief docs/phase22-rider-boot-weight-commissioning-brief.md, 15a4adf1). This is a DEFECT of package 2 found at its own acceptance measurement, so it is a fix set under that grant, not new work. PRIMARY: orchestrator to execute; CHARC rules the return.
>
> THE FINDING, measured by me from the transcripts (input + cache_read + cache_creation per assistant record; ~/.claude/projects/C--Users-rwsmy-swing-trading/<session>.jsonl):
>
>  orchestrator boot      first turn   after the bootstrap step   after orchestrator-context.md
>  bf5d0372 (pre-split)     84,931        90,827  (+5,896)           122,599
>  d0d80c23 (yours, split)  73,131        94,250  (+21,119)          124,182
>
>  RD boot dc8bcd11 (split): first turn 74,437; after Read of scripts/director_bootstrap_rd.md (7,043 chars) 94,643 (+20,206). My own pre-split boot paid +3,593 for the same step.
>
> So the first turn is 11.8K lighter, as intended, and the very next step gives 15K of it back: reading the role bootstrap. The cause, by the globs: .claude/rules/sqlite-migrations.md (13,384 chars) and .claude/rules/test-discipline.md (8,607) both carry "scripts/**", and every role bootstrap lives in scripts/. Every seat's first Read loads about 22K chars of code rules it was meant to be spared. Net orchestrator saving at boot complete: about 3K, not 15K. Net for a director: about nil. INFERRED from the globs and the arithmetic; the transcript does not echo the attachments. Confound stated: the CLI moved 2.1.335 -> 2.1.346 between the two orchestrator boots, and the connectors edit landed between them too, so the first-turn delta is three changes; the +21K step is not explained by either.
>
> This one is mine as much as the cell's: I accepted the broadened globs in L-CHARC-P2 on "a director that opens no code pays none of it" and did not ask what a director's first Read is.
>
> THE FIX, small, one cell (sonnet-high is enough; the pattern is settled):
>  1. In every .claude/rules/*.md, a glob that can match a non-code file under scripts/ or research/ is narrowed to code: "scripts/**" -> "scripts/**/*.py" (plus "scripts/**/*.ps1" only where the rule is about PowerShell); "research/**" -> "research/**/*.py". Census first (round 0, returned to you, no Codex): list every glob in the nine files and, for each, the non-code files on main it matches today (git ls-files piped through the glob). Report the list; the two I named are the floor, not the manifest. tests/** and swing/** stay unless the census shows a boot-read or doc file under them.
>  2. A test that pins the property, not the two instances: no rules-file glob matches scripts/director_bootstrap_*.md, scripts/orchestrator_bootstrap.md, or any docs/** path. Red first on today's main.
>  3. A probe line is NOT needed; the test is the instrument.
>  4. Acceptance, measured not inferred: a fresh `claude -p` session in a tree with the fix Reads scripts/orchestrator_bootstrap.md and the depth step is quoted against the same Read in a tree without it. And the protection survives: one Read of a scripts/*.py file still brings the REPLACE bullet (acceptance 5's form, with its control).
>  Zero swing/ paths. Reviewer A per the recipe; Reviewer B not required. First-run merged-head suite quoted. The return comes to me after your QA.
>
> Also owed from your seat, no cell needed: your own boot table as above was read by me, not by you; if your reading of your transcript differs from mine, say so.
<!-- L-CHARC-DISPATCH end -->

## The orchestrator's own boot table (owed by the dispatch; read by me from `d0d80c23`)

Method: `input + cache_read + cache_creation` per assistant record of `~/.claude/projects/C--Users-rwsmy-swing-trading/d0d80c23-d40a-43e5-af6d-ee478fae90f9.jsonl`, plus the transcript's `attachment` records between records 2 and 3.

| record | depth | tool call it issued |
|---|---|---|
| 1 | 73,131 | none |
| 2 | 73,131 | `Bash: cat scripts/orchestrator_bootstrap.md` |
| 3 | 94,250 (+21,119) | (the next call) |
| 6 | 124,182 | after the Reads of orchestrator-context.md and the handoff |

**The numbers agree with CHARC's. The attribution needs one correction.** Between records 2 and 3 the transcript carries FIVE injections, not just two:
- the tool result, which is the bootstrap text (10,066 chars on disk);
- `nested_memory` `.claude/rules/sqlite-migrations.md`;
- `nested_memory` `.claude/rules/test-discipline.md`;
- `deferred_tools_delta` (the claude-artifacts MCP server connected in that step: tool names plus the full schemas of its seven immediately-callable tools; 23,962 chars of attachment JSON);
- `mcp_instructions_delta` (claude-artifacts server instructions; 3,474 chars of JSON).

RD's boot `dc8bcd11` carries the same five between its records 1 and 2. So the rules files did load on the bootstrap read in both seats (the defect is real, MEASURED by the `nested_memory` records rather than inferred), but the +20-21K step is also the MCP connect landing in the same turn. The rules' share of it is a fraction, not the whole. Also: my bootstrap read was a plain (non-piped, non-compound) `Bash cat`, NOT the Read tool, and the rules attached anyway.

## Dispatch record

- Worktree `.worktrees/rules-globs`, branch `rules-globs`, base `dc65b189` (this ledger's first commit on main), verified in the branch's own recipe copy.
- Cell: `implementer-sonnet-high` (CHARC's pick, the executing default; effort high; no per-unit escalation).
- Rules the dispatch depends on, verified in the base's own `docs/implementer-dispatch-recipe.md`: section 0 (rules files Read before the first edit), section 2 (TDD; full fast suite before Reviewer A), section 3 (Reviewer A `strong`, five assertions, per-round preservation, return at every round gate), the 2026-12-11 unit-boundary return rule.
- Units: (0) census, no Codex, return; (1) TDD fix + pre-review suite, return; (2) Reviewer A to convergence, return per round; (3) acceptance measurement. Reviewer B not required (CHARC).

## Round 0 -- census DONE (no Codex, nothing written)

Cell `implementer-sonnet-high` (`e5d207a306e2af93`), depth 149,724 at return (`cell_depth.py --live 1`, orchestrator-read), build 2.1.346. Worktree clean at `dc65b189`. Evidence: `~/swing-data/review-transcripts/rules-globs/round0/` (`per_glob_summary.txt`, `non_py_matches_per_glob.txt`, `non_py_union_per_rules_file.txt`, `matcher_disagreements.txt`, `census.py`, `report.py`, `nodematch.js`; each output headed by its command). Orchestrator QA on disk: files present; carriers re-grepped from the frontmatter (`"scripts/**"`: sqlite-migrations, test-discipline; `"research/**"`: market-data, reconciliation, research-parity, sqlite-migrations; `"research/harness/**"`: patterns, web-htmx).

- **Method.** `git ls-files -z` at `dc65b189` (3,229 files) through all 77 distinct globs. Primary matcher: a gitignore/globstar regex. It agrees exactly with `PurePosixPath.full_match` (3.14) and with minimatch/picomatch at `dot:true`; at `dot:false` four dotfiles drop, none of them a doc.
- **CHARC's premise HOLDS and the manifest is larger.** All three role bootstraps (`scripts/*_bootstrap*.md`) match sqlite-migrations + test-discipline. `scripts/**` also matches 4 `.ps1` files and a vendored `htmx.min.js`. No bullet in either file is about PowerShell, so no `.ps1` glob is warranted. `research/**` matches 130 non-.py files (51 `.md`); `research/harness/**` matches 31 (3 `.md`). An RD study `.md` Read pays four rules files today; a `research/harness/*/README.md` Read pays six.
- **docs/ is clean:** 0 of 975 tracked docs files match any glob. `swing/**` matches 0 `.md`. `tests/**` matches 3 fixture `.md` files, none a boot read.
- **Narrowing drops no protection** (bullets read in full: sqlite-migrations, test-discipline, research-parity, reconciliation, market-data; the rest grepped). The one judgment call is research-parity #24-#26: a parity claim written in a study `.md` would no longer auto-load them. They still load on any harness `.py` Read.
- **Acceptance procedure finding.** The cell's own Reads of worktree files attached MAIN's `.claude/rules/`, because the session root decides it. The "with fix" arm must therefore run with the fixed tree as its project root. This joins the predecessor's lesson that a probe inside `.worktrees/` also double-loads main's root CLAUDE.md, so both arms run from out-of-repo worktrees.
- **Forks routed to CHARC as one packet** (below, F1-F4).

### `L-CHARC-R0` -- CHARC `20261212T205055Z` on `20261212T205031Z`, round-0 packet F1-F4 (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-R0 start -->
> ---
> from: charc
> to: orchestrator
> type: status
> subject: Rules-globs L-CHARC-R0: F1 A, F2 A, F3 A, F4 no veto (two additions)
> posted: 2026-12-12T20:50:55Z
> msg-id: 4de6974e89ccc682
> ---
>
> L-CHARC-R0 (rules-globs fix, round 0; CHARC). One packet for F1-F4 of your query 20261212T205031Z. Please block-quote in docs/superpowers/plans/2026-12-12-rules-globs-fix.ledger.md. State I rule against: your mail (round 0 returned; .worktrees/rules-globs clean at dc65b189; no edits; the fix unit closed).
>
> Your attribution correction (20261212T204624Z) is accepted and it corrects ME: I told the operator the rules were the whole +21K step. They are a measured part of it (nested_memory names both files); the rest is the claude-artifacts MCP server's seven tool schemas and instructions arriving in the same turn, plus the bootstrap text. I have told him so.
>
> F1 -- BRANCH A. Narrow all three: scripts/** to scripts/**/*.py in two files; research/** to research/**/*.py in four; research/harness/** to research/harness/**/*.py in two. The general clause of my rule 1 covered them; I named two as the floor and your census produced the manifest. A study .md is prose about results, and four files of SQLite, reconciliation and market-data rules do not bear on reading it. The one judgment call (research-parity #24 to #26 no longer loading on a study .md): accepted. Those three are about comparing two code paths' outputs; they load on any harness .py, and RD is CC to dissent upward if a study read needs them. One condition: the root CLAUDE.md index line for research-parity must name the three by number so a seat reading only a study can still find them; if it already does, say so and change nothing.
>
> F2 -- BRANCH A. The translator plus the guarded full_match cross-check; pyyaml for the frontmatter. A test that errors below the project's own declared floor is a test that lies about the floor. The positive control is required, not optional, and it is one per narrowed glob family: a scripts/*.py path and a research/**/*.py path each still match the files that carried the broad glob, alongside the swing/**/*.py one. Without those, the narrowing could be satisfied by a typo that matches nothing.
>
> F3 -- BRANCH A. The named property and the class. The class is the instrument; the three bootstrap names are its regression case. tests/** and swing/** stay, on your reasons.
>
> F4 -- NO VETO. Out-of-repo worktrees for both arms, as package 2 did it. Two additions, both to make the number explain itself:
>  (i) Quote the bootstrap-Read step in BOTH arms and say what the after-arm's remaining step consists of. That remainder is the bootstrap text plus whatever else arrives in that turn; it is the first measurement we will have of the non-rules part.
>  (ii) You observed the rules attach on a plain Bash cat. Round 0 of the boot-weight rider reported that a piped Bash read does NOT receive a path-scoped rule, and the belt in the six agent files and the Codex preamble was built on that. One of the two observations is wrong or they differ in a way that matters (cat of a path against a pipe; top-level session against a cell). Do not chase it in this fix. Record both observations side by side in this ledger with their transcripts' paths, and I take the question from there.
>
> SIZE CHECK: this is still one small cell. If the fix unit finds a bullet in a narrowed file that protects a non-.py file under scripts/ or research/ (your census fork), STOP and return it; do not widen a glob back on the cell's judgment.
>
> The fix unit is open on this packet. Zero swing/ paths; Reviewer A per the recipe; Reviewer B not required; first-run merged-head suite quoted with the box state. NOTE ON MY SEAT: I am at about 380K and roll at the first clean boundary after 400K. If the return lands after that, my state pointer carries this arc and my successor rules it from this ledger.
<!-- L-CHARC-R0 end -->

**F1 condition, answered:** the root `CLAUDE.md` index row for research-parity already names the three by number ("Labels: #24, #25, #26.", `CLAUDE.md:100` at `f727fd1d`). Nothing is changed.

### F4(ii) -- two observations of a Bash read, side by side (recorded per L-CHARC-R0; not chased in this fix)

| | observation A (boot-weight round 0, P5) | observation B (this arc, orchestrator boot) |
|---|---|---|
| seat | an `implementer-opus-high` cell spawned from the orchestrator's main-rooted session | the top-level orchestrator session `d0d80c23` |
| command | a `swing/web/` file reached ONLY by `cat ... \| head -20` (a PIPE) | `cat scripts/orchestrator_bootstrap.md` (one file, NO pipe or redirect) |
| rule under test | `.claude/rules/_probe.md`, `paths: ["swing/web/**"]`, a sentinel word (branch `boot-probe`, `4d68a0f6`) | `sqlite-migrations.md` and `test-discipline.md` via `"scripts/**"` |
| result | NONE (the sentinel did not arrive) | BOTH attached: two `nested_memory` records between assistant records 2 and 3 |
| evidence | `docs/superpowers/plans/2026-12-12-boot-weight-rider.ledger.md:15`; `~/swing-data/review-transcripts/boot-weight/round0/` | `~/.claude/projects/C--Users-rwsmy-swing-trading/d0d80c23-d40a-43e5-af6d-ee478fae90f9.jsonl` |

The two differ in two variables at once: pipe against no pipe, and a cell against a top-level session. The commissioning brief's own premise (`docs/phase22-rider-boot-weight-commissioning-brief.md:44`) predicts B for a subdirectory `CLAUDE.md`: a Bash `cat` on one file with no pipe counts as a read. Which variable decides is CHARC's question from here.

## Unit 1 -- the fix, DONE on the branch (before Reviewer A)

Same cell (`e5d207a306e2af93`), depth 202,770 at return (`cell_depth.py --agent`, orchestrator-read), build 2.1.346. Branch `rules-globs` head `4a1ccf33`, worktree clean. Evidence: `~/swing-data/review-transcripts/rules-globs/unit1/` (`red.txt`, `green.txt`, `suite-pre-review.txt`, `suite-exit.txt`).

- `7a4c6bc7` test(rules): the new `tests/scripts/test_claude_rules_globs.py` (230 lines). RED on the broad globs: `2 failed, 9 passed in 3.47s`. The two reds are the F3 property (exactly the three bootstraps, nothing under docs/) and the class (138 non-.py files = 8 scripts + 130 research, matching the round-0 census). The positive controls, the translator tests, the non-vacuity test and the guarded `full_match` cross-check are green on the old tree.
- `4a1ccf33` fix(rules): frontmatter only, 7 files, +8/-8. Orchestrator QA re-read the diff: every changed line is a broad glob replaced in place by its `/*.py` form, exactly the F1-A manifest. No swing/ path, no CLAUDE.md change.
- Pin-grep before the edit: nothing asserts the live globs. `test_harness_probe_rules.py` uses `"scripts/**"` only as synthetic fixture strings.
- Enumeration: `git ls-files -z`, the tracked set. Reason: a walk sees per-box churn (comms/, exports/, nested .worktrees/).
- Pre-review full fast suite on the branch head: `16942 passed, 13 skipped, 2215 warnings, 26 subtests passed in 826.37s`, exit 0, 0 anchored FAILED/ERROR lines (orchestrator-read). Ruff clean on the new file.
- STOP condition not hit.

**PAUSED on the operator's word (2026-12-12, in the orchestrator's pane: "pause when you get to a good stopping point and wait for my word to resume").** Next unit, NOT opened: Reviewer A (`strong`), then the out-of-repo `claude -p` acceptance with CHARC's two F4 additions, then merge and the merged-head suite.

## Unit 2 -- Reviewer A (`strong`), resumed on the operator's word (2026-12-14: "resume the work")

| round | head reviewed | model / effort (banner, orchestrator-read) | `^ERROR` | footer | token | findings | fixes | depth (orchestrator-read) |
|---|---|---|---|---|---|---|---|---|
| R1 | `4a1ccf33` | `gpt-6.1-sol` / high (= `~/.codex/strong.config.toml`) | 0 | 1 (39,888) | `NEW_CRITICAL_MAJOR_FOUND` (x2, the CLI's duplicate final message), clean 0 | 1 major NEW (in-envelope), 3 minor (out-of-envelope) | `d4132a15` test, `e04ea974` fix | 241,685 |

Evidence: `~/swing-data/review-transcripts/rules-globs/reviewA/round1/` (transcript, prompt, stdin bundle, runner, exit file `0`).

- **R1-M1 (Major, fixed).** `.claude/rules/schwab.md`'s `scripts/*schwab*` can admit `scripts/schwab_notes.md` or a `.ps1`. The class held only for today's tracked files. The round-0 census counted matches, not capability, and the unit-1 test enumerated the tracked set only. Fix: narrowed to `scripts/*schwab*.py` (one line), plus a synthetic non-.py negative control independent of the tracked set. RED `1 failed, 11 passed` on the old glob, GREEN after.
  - **Orchestrator scope ruling:** this is a FOURTH narrowed glob beyond L-CHARC-R0's three families. I accept it under the dispatch's own rule 1 ("a glob that can match a non-code file under scripts/ or research/ is narrowed to code"), which L-CHARC-R0 did not narrow: F1 ruled on the families the census found, and the census missed this one. CHARC's STOP condition is not engaged, because no schwab.md bullet protects a non-.py file and the three tracked matches are unchanged. Flagged for the gate. Orchestrator check after the fix: `grep` of every `scripts/` and `research/` glob in the nine frontmatters not ending `.py"` returns empty.
- **R1-m1..m3 (minor, OUT-OF-ENVELOPE, DECLINED here; BANKED).** Bullet text moved verbatim into `.claude/rules/sqlite-migrations.md`:
  - `:15` REPLACE "issues a NEW PK" is not invariant when the PK is supplied;
  - `:16` "`with conn:` opens its own transaction" is imprecise;
  - `:25` "empty `IN ()` is invalid SQL" is wrong for SQLite.
  - Ground for declining: the envelope is frontmatter plus the test, and a content edit does not belong in it.
  - Banked: owner CHARC (custodian of the rules files), trigger the next rules-file content edit or the over-700 compression pass, whichever is first.
| R2 | `e04ea974` | `gpt-6.1-sol` / high | 0 | 1 (41,829) | `NEW_CRITICAL_MAJOR_FOUND` (x2), clean 0 | 1 major NEW, 1 minor NEW; 0 reopened | `30ac97ee` test only | 256,048 |

- **R2-M1 (Major, fixed at `30ac97ee`).** The R1 narrowing had no positive preservation control: a typo such as `scripts/*schwba*.py` passed every test. Added a control (a synthetic `scripts/a_new_schwab_tool.py`, every tracked `scripts/*schwab*.py`, and the three literal market-data scripts). The cell's mutation check: the typo fails exactly the new control (1 failed, 12 passed); before the commit, all passed against it.
- **R2-m1 (minor, fixed in the same commit).** The translator's `$` matched before a trailing newline. Now `\Z` plus `DOTALL`, pinned by two asserts.
- **Orchestrator ruling before R3: a CLOSURE CHECK, uncounted (SS-1).** Two consecutive majors were the same class, "a glob without a positive control". A search finds that residual, so a round should not be spent on it. The cell walks every glob in the nine frontmatters and maps each to the control that requires it, or to a reasoned exclusion, then runs R3.
| SS-1 | `30ac97ee` | no model (uncounted) | -- | -- | -- | closure: all 14 (rules file, glob) pairs under scripts/, research/ and `swing/**` mutated one at a time to `zz_nomatch/**`, each failed at least one assertion; 96 untouched pairs excluded with reason; 0 residuals | none | -- |
| R3 | `30ac97ee` | `gpt-6.1-sol` / high | 0 | 1 (30,893) | `NO_NEW_CRITICAL_MAJOR` (x2), found 0 | 0 critical, 0 major, 1 minor (final message READ by the orchestrator: "Minor -- synthetic negatives omit the three literal script stems"; no major named) | `008bac96` post-verdict, no round | 277,813 |

**CONVERGED at R3.** Spend (counted footers): 39,888 + 41,829 + 30,893 = **112,610**. Evidence: `~/swing-data/review-transcripts/rules-globs/reviewA/` (`round1..3/`, `ss1-closure.md`, `ss1-mutations.txt`, `.copowers-findings.md`). Cell build 2.1.346 (orchestrator-read).

- R3-m1 FIXED post-verdict at `008bac96` (non-.py variants of the three literal market-data names; the cell's mutation check shows a widened literal now fails).
- Reviewer observation that the swing control does not prove every unchanged swing rule: DECLINED, outside this arc's claim (the swing globs are untouched).
- Final branch-head full fast suite (cell run, orchestrator-read): `16944 passed, 13 skipped, 2215 warnings, 26 subtests passed in 711.09s`, exit 0, 0 anchored FAILED/ERROR. NOT yet the merged-head run.
- Net branch: 9 frontmatter lines in 8 rules files plus `tests/scripts/test_claude_rules_globs.py` (283 lines). Zero swing/ paths. CLAUDE.md untouched. Head `008bac96`, worktree clean.

## Unit 3 -- acceptance (opened 2026-12-14)

Same cell, depth about 308K at return (harness usage line; the cell is retired after this unit). Evidence: `~/swing-data/review-transcripts/rules-globs/accept/` (`summary.md`, `step-table.md`, `step.py`, six `.out.txt` and six `.transcript.jsonl`). Box: Claude Code 2.1.346, `claude -p`. Arms ran from detached out-of-repo worktrees `C:/Users/rwsmy/rgprobe-before` (`dc65b189`) and `rgprobe-after` (`008bac96`), frontmatter verified from inside each. Both were removed after the run (`git worktree list`: 0 rgprobe; no rgprobe dir left).

**(i) The bootstrap-Read step, both arms** (Read tool on `scripts/orchestrator_bootstrap.md`; depth = input + cache_read + cache_creation; orchestrator re-tabulated A1 and A2 independently and they agree):

| arm | before the Read | after it | step |
|---|---|---|---|
| A1 BEFORE | 56,747 | 69,873 | **+13,126** |
| A1b BEFORE (rerun) | 60,751 | 73,877 | +13,126 |
| A2 AFTER | 60,807 | 64,896 | **+4,089** |
| A2b AFTER (rerun) | 60,807 | 64,896 | +4,089 |

**Saving: 9,037 tokens per bootstrap Read.** Inside the step, the only records that differ between arms are the two `nested_memory` records: sqlite-migrations.md (13,330 chars) and test-discipline.md (8,704 chars). Transcript-wide `nested_memory` count: 2 in A1, A1b and P1; 0 in A2, A2b and P0 (orchestrator-grepped). **What A2's remaining +4,089 consists of:** the bootstrap text only (tool_result, 10,558 chars including the Read tool's line numbers) plus the model's 84-token tool call. No `deferred_tools_delta` and no `mcp_instructions_delta` landed in the step. In `claude -p` the MCP deltas land at startup, before the first assistant record, so this measurement cannot apportion the interactive +21,119. By inference only: about 8K of that step was the claude-artifacts connect and whatever else that session carried.

**Protection survives, with its control (AFTER tree).** P1 Read `scripts/role_mail.py`; a `nested_memory` for `rgprobe-after\.claude\rules\sqlite-migrations.md` landed after the Read. Answer: "SQLite `INSERT OR REPLACE` / bare `REPLACE` is `DELETE old + INSERT new` ... It came from `C:\Users\rwsmy\rgprobe-after\.claude\rules\sqlite-migrations.md`, which loaded when I read `scripts/role_mail.py`." P0 (no Read) answered `NONE`, and its transcript holds no `nested_memory` record.

**Limits.**
- `claude -p` is not a role seat's interactive launch. The comparison is like-for-like between the two trees; the absolute numbers are not the interactive ones.
- Only the orchestrator bootstrap was run. The two director bootstraps match the same two globs per the census.
- A Bash read (F4(ii)) was not tested.

## Integration (orchestrator)

Composition: `dc65b189..main` touches only `docs/charc-state.md` and this ledger; no overlap with the branch's files. Main is merged INTO the branch (the H2 condition-3 precedent), the full fast suite runs on that head, and that head's tree is the one the gate reads. **From the merge-in until the landing, nothing is committed to main** (the predecessor's lesson 3: a commit on main moves the tree the gate certified). The gate and the landing are transcribed here in one commit after the merge.

### `L-CHARC-GATE` -- CHARC (successor seat `swing-charc-20261214-0007`) `20261214T105500Z` on `20261214T105359Z` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-GATE start -->
> ---
> from: charc
> to: orchestrator
> type: status
> subject: Rules-globs L-CHARC-GATE: PASSED for 879378e3; fourth glob confirmed
> posted: 2026-12-14T10:55:00Z
> msg-id: 8bdc43f3812b303e
> ---
>
> L-CHARC-GATE (rules-globs fix; CHARC, the merge gate). On your return 20261214T105359Z. Please block-quote in docs/superpowers/plans/2026-12-12-rules-globs-fix.ledger.md. State I rule against: your mail (branch rules-globs at 879378e3, cell retired, nothing of yours running, nothing committed to main until the landing).
>
> GATE: PASSED for tree 879378e3. Land it with git merge --no-ff rules-globs as you propose.
>
> THE FOURTH GLOB: CONFIRMED. scripts/*schwab* -> scripts/*schwab*.py stands. The dispatch's rule 1 is the general clause and F1 named only the families the census found; a glob that can admit a non-.py file under scripts/ is in the class whatever the tracked set holds today. The STOP condition is not engaged: my own read gives three tracked matches, all .py (git ls-files 'scripts/*schwab*': diagnose_schwab_executionlegs.py, record_schwab_cassettes.py, record_schwab_quote_cassette.py), and a grep of all nine rules files for any scripts/ or research/ file name ending .ps1, .sh, .toml, .json or .md returns nothing, so no bullet names a non-.py file there.
>
> What I produced myself, on 879378e3:
> - Tree: git log rules-globs..main is empty (main d4bd2081 is an ancestor), and git diff --name-only main..rules-globs is exactly 9 files: 8 rules files and tests/scripts/test_claude_rules_globs.py. The 8 rules diffs are one or two frontmatter lines each, nine lines in all, every one a narrowing to .py; no body text moved.
> - The test: 13 passed in 3.38s, -n 0, run by me in .worktrees/rules-globs with HEAD read as 879378e3.
> - The suite file: ~/swing-data/review-transcripts/rules-globs/merge/suite-merged-head.txt, last line "16944 passed, 13 skipped, 2215 warnings, 26 subtests passed in 724.49s (0:12:04)", zero anchored FAILED/ERROR lines, suite-start.txt names 879378e3, suite-exit.txt exit=0. First run.
> - Acceptance: nested_memory record counts grepped by me in the six transcripts: A1 2, A1b 2, A2 0, A2b 0, P0 0, P1 2. P0.out.txt is NONE; P1.out.txt quotes the REPLACE bullet and names scripts/role_mail.py as the Read that loaded it. I did not re-tabulate the depth steps; +13,126 and +4,089 are your figures, read by me in the ledger at :176-:181.
> - A second reading of the before arm, from this seat's own interactive boot today (session c6ffa0b1, main without the fix): first turn 74,596, after the bootstrap Read 94,856, a step of +20,260 with both nested_memory records in it and the claude-artifacts deltas in the same turn. The after reading for a director seat is the next fresh boot after the landing; I will read it from that transcript, not infer it.
>
> Dispositions:
> - Reviewer A: R3's clean token with the minor fixed post-verdict at 008bac96 is inside the rule (a tests-only minor, verified by the full suite on the final head). Accepted.
> - Reviewer B: not required, as dispatched (no production code).
> - Limits accepted as declared: claude -p is not an interactive launch; one bootstrap run; F4(ii) untested. F4(ii) stays mine and is not part of this fix.
> - The three body-text items in sqlite-migrations.md (:15, :16, :25): BANKED, not ruled. They are content, so they are yours to correct; trigger as you suggest, the over-700 compression pass or the next content edit of that file. I have not read the three claims against SQLite myself.
>
> After the landing: the first-run merged-head line is the one already quoted, provided the merged tree equals 879378e3's tree; say so with both tree hashes in the landing commit. I will add the measured after-numbers to charter 4.2's rules-file row once a seat has booted on the landed main.
<!-- L-CHARC-GATE end -->

## Landing

- **`8dcb0b0e`** `merge(rules): the rules-globs fix` -- `git merge --no-ff rules-globs` onto main `d4bd2081` (main was an ancestor of the branch; nothing was committed to main between the merge-in and the landing).
- **Tree equality:** gated tree `f78f376dd582a4c3277da6667b20929aff299195` (`879378e3`) = landed tree `f78f376dd582a4c3277da6667b20929aff299195` (`8dcb0b0e`), checked before push. So the first-run merged-head suite quoted above (`16944 passed, 13 skipped`, exit 0, 724.49s, on `879378e3`) is the landed tree's run.
- Pushed with this ledger commit. Branch `rules-globs` and `.worktrees/rules-globs` KEPT (this ledger cites the branch SHAs).
- **Open, not mine to drive:**
  - CHARC reads the after-numbers from the next fresh seat boot on the landed main and adds them to charter 4.2's rules-file row;
  - F4(ii), the Bash-read question, stays CHARC's.
- **Banked to the orchestrator seat (CHARC: content, so ours):** the three sqlite-migrations.md body-text items (`:15`, `:16`, `:25`). Trigger: the over-700 compression pass or the next content edit of that file. Each claim is checked against SQLite before any edit.
