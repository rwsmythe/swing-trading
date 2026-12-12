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
