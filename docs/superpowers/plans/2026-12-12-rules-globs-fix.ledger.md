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

- Worktree `.worktrees/rules-globs`, branch `rules-globs`, base = the commit that lands this ledger on main (recorded below at dispatch).
- Cell: `implementer-sonnet-high` (CHARC's pick, the executing default; effort high; no per-unit escalation).
- Rules the dispatch depends on, verified in the base's own `docs/implementer-dispatch-recipe.md`: section 0 (rules files Read before the first edit), section 2 (TDD; full fast suite before Reviewer A), section 3 (Reviewer A `strong`, five assertions, per-round preservation, return at every round gate), the 2026-12-11 unit-boundary return rule.
- Units: (0) census, no Codex, return; (1) TDD fix + pre-review suite, return; (2) Reviewer A to convergence, return per round; (3) acceptance measurement. Reviewer B not required (CHARC).

## Round 0 -- census

(pending)
