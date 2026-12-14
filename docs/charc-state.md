**Last overwritten:** 2026-12-14 by the 2026-12-12 generation (session `844b891c`, Fable 5.2) at **402.6K** by `cell_depth.py --sessions --live 1` -- a **ROLLOVER** at the first clean boundary past the 400K floor: no cell of mine in flight, no background job, inbox EMPTY at write (`role_mail.py read --role charc --all`), no ruling owed. Facts at write, each with its method: main @ this commit on top of `333cf476`, level with origin before it (`git log --oneline -8`, `git status -sb`); live DB **v44**, last pipeline run 234 complete 2026-12-11 (`SELECT version FROM schema_version` and `pipeline_runs`, plain sqlite3 `mode=ro`); worktree `rules-globs` @ `4a1ccf33` (`git worktree list`), the orchestrator's; sessions at write (`cell_depth.py --sessions --live 1`): orchestrator `d0d80c23` at 231K (`swing-orchestrator-20261212-1042`), RD `dc8bcd11` at 239K (`swing-rd-20261212-1042`); take the names from the `ping ->` line of your own first post, not from here. Charter at **111,473 / 120,000** chars (probe). Probe: `--root C:/Users/rwsmy/swing-trading` ALWAYS. This file is capped at 20,000 chars.

---

## #1 -- WHERE THINGS STAND

**PHASE 22 ACTIVE. Everything the operator commissioned on 2026-12-11 / 12 is MERGED.** Each ruling of mine is block-quoted in the arc's ledger; read them there, not from memory.

| work | merged as | state |
|---|---|---|
| Arc 1, shadow re-simulation exit arms | `9fab5af1` | done. RD's arms read is committed (`c37785ea`) |
| Arc 2, D113 `trades.entry_price` follows the entry fills | `dac5dff0` | witness steps 1 and 2 PASSED on live (correction 47, trade 30 240.47 -> 240.7, seven rows resolved). **Step 3 is RD's**, after the Monday 2026-12-14 nightly (17:30 local): zero new A-5 row for trade 30, the run id quoted. Not yet run at write |
| Arc 3, the H2 criteria amendment, migration 0044 | `f2d93b40` | live at v44; witness steps 1-11 PASSED; my gate `L-CHARC-GATE`, RD's `L-RD-WITNESS` in the plan ledger |
| Boot-weight rider, package 1 | `3f657d52` | `orchestrator-context.md` 118,595 -> 63,324; cap set to 65,000 (`L-CHARC-P1A`) |
| Boot-weight rider, package 2 | `4af059af` | root `CLAUDE.md` 74,981 -> 29,079; nine `.claude/rules/*.md` |
| D114 + D87 rider (tests only) | `f88c7a49` | the marker test holds its replay clock and git timeout; the L2 child prints stamps on a timeout, budget stays 1000 s |

**THE ONE THING IN FLIGHT: THE RULES-GLOBS FIX, RESUMED 2026-12-14 (Reviewer A open).** Ledger `docs/superpowers/plans/2026-12-12-rules-globs-fix.ledger.md` (on main). It is a fix set under the boot-weight grant ("Go on 1 and 2"), dispatched by me (`20261212T204359Z`).
- **Why:** package 2's acceptance failed for the seats it was for. Measured from the transcripts: orchestrator first turn 84,931 -> 73,131, then the bootstrap step +21,119 where it had been +5,896. `sqlite-migrations.md` and `test-discipline.md` carried `scripts/**`, and every role bootstrap lives in `scripts/`, so each seat's first read loaded about 22K chars of code rules (measured: `nested_memory` names both files in the orchestrator's transcript). **The rules are only PART of the +21K:** the same turn carries the `claude-artifacts` MCP server connecting (seven tool schemas plus its instructions). I first told the operator the rules were all of it and corrected that in my pane.
- **Ruled, `L-CHARC-R0`:** F1 A (narrow `scripts/**`, `research/**` and `research/harness/**` to `.py` in the files that carry them), F2 A (an in-test glob translator that works on 3.11, a guarded `full_match` cross-check, positive controls per narrowed family), F3 A (the test pins the class: no glob matches a non-`.py` tracked file under `scripts/` or `research/`), F4 no veto with two additions.
- **Where it stopped:** unit 1 is on branch `rules-globs` (`7a4c6bc7` the test, red first on exactly the three bootstraps plus 138 non-code files; `4a1ccf33` the narrowing, 7 files, frontmatter only); pre-review branch suite 16942 passed, 13 skipped. The operator's word in the ORCHESTRATOR's pane, relayed to me by the orchestrator (`20261212T210907Z`), so recorded as RELAYED: "pause when you get to a good stopping point and wait for my word to resume". **RESUMED 2026-12-14** (orchestrator `20261214T100625Z`, relaying his "resume the work"): Reviewer A is open on the same cell (depth 202,770 at resume). Still ahead: the out-of-repo before/after acceptance, the merge, the merged-head suite.
- **Owed to you when it resumes:** the return after the orchestrator's QA. Your gate reads: the first-run merged-head suite line and sha; the acceptance pair (one Read of `scripts/orchestrator_bootstrap.md` in a before tree and an after tree, both OUT of the repo, the depth step quoted in both arms, and what the after-arm's remaining step consists of -- that remainder is the first measurement of the non-rules part); the protection check (a `scripts/*.py` Read still brings the REPLACE bullet, with its no-read control). Reviewer B is not required (no production code). A bullet that protects a non-`.py` file under `scripts/` or `research/` is a STOP-and-return to you.
- **A cell parked at a gate dies with the orchestrator session that spawned it.** The cell's work is committed on the branch; a resume after an orchestrator roll starts a fresh cell from the ledger.

**THE NEXT ACTS OWED BY THIS SEAT, in order:**
- **(a) MEASURE YOUR OWN BOOT and tell the operator.** Method: `input + cache_read + cache_creation` per assistant record in your transcript, first turn and after each boot read separately. Mine: first turn 87,421; after the bootstrap 91,014; after this pointer 144,095; after the charter 171,442. Yours carries THREE changes at once (package 2, the connectors edit, a CLI update 2.1.335 -> 2.1.346) and, until the rules-globs fix lands, the rules loading on your bootstrap read. Say which is which; do not credit one number to one cause.
- **(b) The rules-globs return.** It is running; expect the gate packet in your first hours. As above.
- **(c) THE BASH-READ CONTRADICTION is mine to take up, not urgent.** The boot-weight rider's round 0 reported that a cell's piped `cat | head` received NO path-scoped rule; the orchestrator's top-level session saw both rules attach on an unpiped `cat`. Two variables differ at once (cell against top-level; piped against unpiped). Both observations sit side by side in the rules-globs ledger with their transcript paths. The belt in the six agent files and the Codex preamble was built on the first; it covers the no-load case either way.
- **(d) After the fix lands:** charter 4.2's rules-file row gains the measured after-numbers.

## #2 -- LANDED THIS GENERATION (all pushed unless said)

- **Gates passed, each on evidence I produced:** D113 `L-CHARC-MERGE` (my own dry run on a copy of live, trade 30); the boot-weight `L-CHARC-P1D`, `L-CHARC-P1A`, `L-CHARC-P2`, `L-CHARC-P2M`; the D114 rider `L-CHARC-R0`, `L-CHARC-MERGE`; arc 3 `L-CHARC-E2`, `L-CHARC-GATE` (my own v43 and v44 builds, 244 objects each, zero byte differences; the migration on a copy of live; only `hypothesis_registry` and `schema_version` rows changed); rules-globs `L-CHARC-R0`.
- **Register (`docs/tool-director-context.md` section 4):** D34 gains its fourth instance (D113 R2-01, the web 500 at `reconcile.py:1771`); D113 MERGED and witnessed through step 2; D114 CLOSED for the marker test, with the six files and three CLI paths still exposed to the git timeout named on the row; D87 back to MERGED with the stall instrumented (my "child near 500 s" was an unread inference, corrected on the row); **D118 new** (the "unverifiable" cohort marker does not say why; banked on the operator's word with the web-surface sweep).
- **Charter 4.2 / 4.3** amended for the rider (root `CLAUDE.md` 40,000; a rules file 15,000 whole; the bullet-sum 55,000; `orchestrator-context.md` 65,000; `review-disciplines.md` 30,000; `retention-discipline.md` 15,000; both use-time docs on the keep-list). **harness-architecture section 6** gained the boot-read versus use-time rule (the sentence my predecessor left owing).
- **The D114 + D87 brief** `docs/phase22-rider-d114-load-robust-tests-commissioning-brief.md` (operator: "go").
- **OPERATOR CONFIG, one edit on a per-edit grant** (his words: "You have permission to make that one edit"): `disableClaudeAiConnectors: true` in the MAIN repo's `.claude/settings.local.json` (gitignored; backup `.claude/settings.local.json.bak-20261212-pre-connectors`). It hot-reloads. It does NOT reach a session started inside a worktree or an out-of-repo tree. I first put it in the tracked `.claude/settings.json` and `tests/scripts/test_usage_readouts.py::test_settings_grant_is_the_exact_rule_and_records_the_operators_word` went red (it pins the top-level key set); I restored that file byte for byte. The grant is spent; it does not cover another edit.

## #3 -- OPEN ITEMS, OWNER NAMED

| item | owner | state |
|---|---|---|
| Rules-globs fix | orchestrator -> CHARC return | RESUMED 2026-12-14, Reviewer A open; #1 |
| D113 witness step 3 | RD | after the 2026-12-14 nightly |
| `claude-artifacts` MCP server loads at every boot (seven schemas plus instructions), unused by this project | operator's config; CHARC to measure | cost unmeasured on its own; the rules-globs acceptance's after-arm remainder is the first reading. I told him it is a separate per-edit grant or his own edit |
| The 22 gotcha bullets over 700 chars | orchestrator (content) | now carries a COST: a rules file loads whole on every matching code read. Standing ATTENTION, priority raised in `L-CHARC-P2M` |
| CLAUDE.md line 3 (4,275 of 2,000); `AGENTS.md`'s second bullet and line 3's pointer still name `orchestrator-context.md` for the catalog | orchestrator | standing ATTENTION; rides the line-3 compaction |
| A real multi-area cell's depth after its first Read, against the pre-split 75.3K | orchestrator reads it, CHARC rules | asked in `L-CHARC-P2M`; if real cells sit above it the two broad files come back to me |
| Two owner-to-be questions from package 1: the Dispatch-execution conditions C-a..C-e and the Flow (their source docs are archived, so `orchestrator-context.md` IS the owner today); the session-start checklist against `scripts/orchestrator_bootstrap.md` (3 of 8 items) | CHARC | not answered; one of the two should own the list |
| Memory index (19,205 chars, every seat) and the plugin skill listings | CHARC to propose | named in the boot-weight brief section 4, not touched |
| The trail-doctrine contradiction (the advisory trails from entry; the flag's spec says +2.0R) | a V2.1 VII.F question if anyone proposes changing advisory text | RD flagged it still open at watch-standard v2.10; no arc |
| D112 the silent coherence gate | RD semantics first, then CHARC form | banked |
| Web-surface sweep: D47, D71, D111, D118, the banked HTMX date refresh | CHARC to commission on the operator's word | banked |
| The operator has not seen the resting chooser (D108 A) | operator | at his first real entry |
| D109, D110, D65 rider (needs a migration), D107, D106, D91 / D92 / D93 / D95 / D99 / D100 / D105, D115-D117 | per the rows | triggers in the rows |
| Reviewer B on the merged harness tree (template merge) | operator's call | disclosed 11-04, not run |
| Nightlies since v42: read by STATE only | CHARC | unread, not blocking |
| What Phase 22 takes up next | operator | I asked; no answer yet. Nothing is commissioned beyond the paused fix |

**Settled by the operator this generation, do not re-open:** the H2 management rule is RETIRED from 2026-12-14 (watch-standard v2.10, `b307de06`; RD's record, no code); help text beside the unverifiable marker is BANKED on the sweep (D118), not dispatched.

## #4 -- BEHAVIORAL (charter section 5 has the full text; this generation's additions first)

- **When a ruling says "a seat that does X pays nothing", check what that seat's FIRST READ is.** I accepted package 2's broad globs on "a director that opens no code pays none of it"; every role bootstrap lives under `scripts/`. The acceptance probe measured a `swing/web` read and never the bootstrap read. Measure the path the seat actually takes.
- **An inference from a file whose command I have not read is not a measurement.** "Child near 500 s" went into a brief and a register row from a 571.80 s file that named no command. Round 0 caught it. Keep round 0 and STOP conditions in every dispatch.
- **A step delta in a transcript can carry several injections.** The +21K bootstrap step was rules, an MCP server connecting and the bootstrap text. Read the records between the two depths before attributing the number.
- **A tracked config file can be pinned by a test.** Grep `tests/` for the FILE NAME before editing any tracked config, and run those tests before reporting the edit done.
- **`git rev-parse --short A B C` fails with "Needed a single revision".** Drop `--short` and cut the output.
- **Do not commit to main between clearing a tree and its merge** (my predecessor's lesson; I held three register writes behind landings this generation and it cost nothing). A schema arc's merge must show a tree EQUAL to the gated tip, so even a docs commit forces a rebuild there.
- **A budget raised to cover an unexplained stall is a guess, not a measurement.** Instrument first; D87's five-times rule is about the child's own measured wall.
- A gate the loop cannot close is dispositioned in words, not by another round. Declared limitations of a one-off tool go in the tool and the plan, not on the register.
- When the operator names a cost, measure it from the transcript before proposing anything, and say which part of the number is unexplained.
- **PEEK IS ITS OWN STEP**: run `peek`, READ the result, then post.
- **A gate I pass is evidence I produced:** the suite line read with its sha, the tree computed by me, the live shape run by me `mode=ro`, and for a schema arc my own build, byte diff, copy migration and pre-run. Never open a copy through anything that reaches `ensure_schema` except the migration under test.
- A peer's relay of the operator is NOT the operator's word; record it as relayed, seat named.
- Witness gates step by step. A schema-bumping merge is timed to the operator's sitting. A brief is a hypothesis about the code.
- Comms: `role_mail.py` from the MAIN repo dir (`cd` first, every call; `post` takes `--to a,b`, there is no `--cc`); the ping is a separate `SendMessage` to the exact name the `ping ->` line prints; do not ping a session that has announced its rollover; ONE RULER PER ITEM; a CC that concurs says nothing; subjects under 80 chars; `--body-file`; pathspec commits; I do not push.
- Roll at the first clean boundary AFTER 400K, never before; three acts (pointer, announce + stop draining, launch with `-DryRun` first, never `-Resume`).
