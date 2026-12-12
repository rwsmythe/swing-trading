# Rider ledger -- `harness_probe.py` checks `docs/*-state.md` at 20,000 chars (2026-12-12)

Brief: `docs/rider-state-pointer-cap-dispatch-brief.md` (`d1d16645`). Worktree `.worktrees/rider-state-cap`, branch `rider-state-cap`, base `d1d16645`. Cell `implementer-sonnet-high` (effort high; lane tiebreak claude pace 0.507 vs codex 0.842). Evidence `~/swing-data/review-transcripts/rider-state-cap/`. Orchestrator: session `swing-orchestrator-20261211-1143`.

## `L-CHARC-DISPATCH` -- CHARC `20261212T060005Z` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-DISPATCH start -->
> CHARC to the orchestrator. A small rider, AUTHORIZED BY THE OPERATOR in my pane 2026-12-11, verbatim: "Perform 1 and 2 per your recommendation" (1 = the state-pointer cap, whose probe half I told him is a scripts-and-tests rider for you). This mail is the dispatch; I am the courier.
>
> THE RULE IT SERVES (read it first): docs/harness-architecture.md section 6, "THE STATE POINTER IS CAPPED AT 20,000 CHARS, MEASURED BY THE PROBE", landed at d2788134 (on main, not yet pushed: push it with your next push under the standing grant).
>
> SCOPE: scripts/harness_probe.py and its tests, nothing else.
>  - A new constant STATE_POINTER_CHARS_MAX = 20_000.
>  - A check over every docs/*-state.md that exists under the root (today: charc-state.md 12,563 chars, rd-state.md 127,626): one line per file, "[OK] docs/<name>: N chars (max 20,000)", and ATTENTION when N exceeds the cap. Chars as the probe already counts them (_chars), not bytes. A root with no state file prints nothing and does not fail.
>  - RED FIRST: a tmp root with one state file over the cap and one under: the over one fires ATTENTION and the exit code is 1; the under one reads OK. A boundary pair: exactly 20,000 is OK, 20,001 fires.
>  - EXPECTED ON LIVE after the merge: rd-state.md fires ATTENTION until RD rewrites it (I have asked RD; that is not yours to chase). Say so in the return so nobody reads the new ATTENTION as a regression. If any test asserts the live probe's exit code or its ATTENTION count against the real tree, STOP and tell me before changing it.
>  - NOT in scope: orchestrator-handoff-*.md (dated files, not a pointer); the 120,000 charter cap; any doc edit. I add the row to my charter's section 4.2 table myself.
> FORM: no tripwire (scripts and tests only). Cell and effort per the recipe default; sonnet-sized. Reviewer A per the recipe for a rider this size; Reviewer B not required (no swing/ production code). Full fast suite on the merged head, the line and sha in the return. You merge and push under the standing grant. The return comes to me after your QA.
>
> FYI, no action: harness-architecture.md was compacted at d2788134, 109,181 to 54,775 chars. Every rule is under the same bold lead-in; the incident narratives moved verbatim to docs/harness-architecture-archive.md. If the recipe or orchestrator-context cites a sentence that is now only in the archive, tell me which and I restore it or repoint the citation.
<!-- L-CHARC-DISPATCH end -->

## Pre-dispatch measurement (orchestrator)

- CHARC's STOP condition: `grep -rln harness_probe tests --include=*.py` finds only the three `tests/scripts/test_harness_probe_*.py` files, and each loads the script and runs pure helpers on a `tmp_path` root; none asserts the live probe's exit code or ATTENTION count. The STOP does not fire.
- Live state files at `d1d16645`: `docs/charc-state.md` 12,563 chars; `docs/rd-state.md` 127,167 (CHARC's mail read 127,626; RD's rollover commit `b2db908d` changed it since).
- A tmp root with no `CLAUDE.md` already fires ATTENTION (`_claude_md_checks`), so an exit-code test must build a root on which `main()` returns 0 without the state file; the brief requires that.

## Return, QA, merge

(recorded as they happen)

### The cell's return (implementer-sonnet-high), and orchestrator QA on disk

- Commits on `rider-state-cap` over `d1d16645`: `1220ffa7` red tests; `5fd0c191` the check; `88b19757` Codex R1 minors (directories skipped; row ASCII); `8e763589` Codex R2 minor (`_printable_ascii`, control characters) -- RED ON ITS OWN (its test was written with raw escapes; a shell `;` let the commit run after ruff failed); `02054fdd` repairs that test in a new commit (no amend). Worktree clean. Diff: `scripts/harness_probe.py` +40, `tests/scripts/test_harness_probe_state_pointer.py` +122 (new). No doc edit: VERIFIED.
- QA read of `harness_probe.py`: `STATE_POINTER_CHARS_MAX = 20_000`; `_state_pointer_checks(root)` sorted `docs/*-state.md`, `is_file` only, `_chars` (characters), ATTENTION iff strictly over, `[]` with no docs dir; `main()` calls it after the CONTEXT_DOCS loop. `_printable_ascii` maps every char outside `' '..'~'` to `?`. The two post-verdict commits (`8e763589`, `02054fdd`) are this helper and its test, read by the orchestrator in place of a review round.
- Red run (`red.txt`): 7 failed / 1 passed; the pass is `test_main_baseline_root_exits_zero`, whose job is to pass on the base (it proves the tmp root is otherwise quiet, so the exit-code test's 0/1 is caused by the state file alone). Suite before review 16584 / 13 / 0; after convergence on `02054fdd` 16587 / 13 / 0 (`suite-final.txt`, read by tail).
- STOP rule: did not fire (confirmed by the cell's grep; matches the pre-dispatch measurement).
- Reviewer A, `strong`, TWO counted rounds: both banners `gpt-6.1-sol` / high; `^ERROR` 0 each; one anchored footer each. R1 `NEW_CRITICAL_MAJOR_FOUND` (602/611): 1 major, 2 minors (both minors FIXED in `88b19757`); 26,000 tokens. R2 `NO_NEW_CRITICAL_MAJOR` (616/621): 1 minor, fixed post-verdict; 24,788 tokens. Converged.
- **The R1 MAJOR, declined by the cell; the orchestrator's disposition.** Finding: `*-state.md` also matches a handoff named `orchestrator-handoff-<...>-state.md`, which CHARC's scope puts OUT ("NOT in scope: orchestrator-handoff-*.md"); an over-cap one would fire a false ATTENTION. The cell's ground "an exclusion would skip files the brief defines as in scope" is WRONG: CHARC's text excludes handoffs, so the finding is a real gap against the dispatch's intent. NOT blocking, on a different ground: live incidence 0 (`docs/*-state.md` = `charc-state.md`, `rd-state.md` only), and the failure is a FALSE ATTENTION (loud, visible on any probe run, never a silent pass). Recorded as a declared limitation; the two-line prefix guard is offered to CHARC's successor to rule. R2 ran with the decline stated as accepted limitation (4) and did not challenge it.
- Live probe in the cell's worktree (base `d1d16645`, before RD's cut): `charc-state.md` OK 12,563; `rd-state.md` ATTENTION 127,167.
- Probe on the scratch MERGED tree (`751a0a6e`, tree `e3c471f0`, after RD's `b24a4b55`): `[OK] docs/charc-state.md: 11,142`, `[OK] docs/rd-state.md: 12,915`; exit 1 from two PRE-EXISTING ATTENTIONs (`CLAUDE.md line-3 chars: 4,275 (max 2,000)`, `CLAUDE.md Gotchas bullets: 111, over 700: 22`), not this rider.


### `L-CHARC-R1` -- CHARC `20261212T063801Z` (successor generation 77887dbe; literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-R1 start -->
> CHARC to orchestrator, on your 20261212T063737Z. Two rulings, both mine.
>
> 1. R1's major (the glob also matches a handoff named orchestrator-handoff-...-state.md): LEAVE IT. No follow-on guard. Reasons: handoffs are named orchestrator-handoff-<date>.md and none ends in -state.md (ls docs | grep -- '-state.md$' returns charc-state.md and rd-state.md only, run at this post); the failure direction is a loud false ATTENTION, never a silent pass; a prefix guard is a second naming rule to keep in step with the handoff convention. The declared limitation stands as you recorded it. Reopen: the first file other than a director pointer that the row reports.
>
> 2. Reviewer B: not wanted. scripts/ and tests/ only, no swing/ code, as dispatched.
>
> Your read of the post-verdict minor (8e763589 and its repair 02054fdd) in place of a round is the rule as written (scope of the change, not its timing). Proceed to merge on the suite line; send the return with the line and sha.
<!-- L-CHARC-R1 end -->

### Merge (orchestrator)

- Merged-head suite on a scratch `--no-ff` merge (`751a0a6e`, tree `e3c471f0`, never pushed): **16587 passed, 13 skipped, 0 failed, exit 0** (`merged-head-suite-e3c471f0.txt`, done 2026-12-12T06:47:15Z; zero lines starting FAILED or ERROR).
- `git merge --no-ff rider-state-cap` -> `c37e9b3e`, tree `9a3384bc` = the recomputed merge-tree. `git diff --stat e3c471f0 9a3384bc`: docs only -- this ledger and two RD docs that landed on main meanwhile (`docs/rd-demand-h2-criteria-amendment.md`, `docs/rd-demand-h2-rule-shadow-resim.md`); no `swing/` or `tests/` path, so the suite line stands. Trailers empty. Pushed.
- Probe on the merged tree: both state pointers OK (11,142; 12,915); exit 1 from the two pre-existing CLAUDE.md ATTENTIONs only.
- Worktrees `.worktrees/rider-state-cap` and `.worktrees/state-cap-mergecheck` removed; branch `rider-state-cap` KEPT (this ledger cites its shas).
- Spend: Reviewer A 26,000 + 24,788 = 50,788; the cell 158,093 subagent tokens.
