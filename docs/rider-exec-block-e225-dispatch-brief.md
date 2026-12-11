# Rider dispatch brief -- `codex_cell.py` exec-block count + `research_health.py` E225 (2026-12-11)

**Audience:** a fresh implementer cell (`implementer-sonnet-high`) with no prior context.
**Authority:** the operator, in CHARC's pane, 2026-12-11, verbatim: "exec-block and Yellow tail spacing may proceed as you recommended." CHARC's dispatch mail `20261211T225004Z` (courier). One unit. The orchestrator merges and pushes.
**Worktree:** `.worktrees/rider-exec-block` on branch `rider-exec-block`, cut from `main` at the commit that adds this brief. Work there only. Never the Agent tool's `isolation: worktree`.
**Evidence root:** `~/swing-data/review-transcripts/rider-exec-block/` (create it).

## 0. Read first

- `docs/implementer-dispatch-recipe.md` sections 2 (TDD + commits), 3 (the WSL-Codex review, the staged invocation, per-round response persistence), 4 (return report). This brief does not restate them.
- `scripts/codex_cell.py`: `parse_banner` (around line 159-184) and the turn check that reads `succeeded_in` (around lines 452 and 467); the module docstring at line 38.
- `tests/scripts/test_codex_cell.py`: `BANNER`, `_turn_transcript`, `class BannerParse`.
- `docs/codex-reviewer.md` declared limitation 11 (around line 477-484): the origin of item 1.
- `swing/monitoring/research_health.py` line 2334.

## 1. Scope

**Item 1 -- `scripts/codex_cell.py`: count only a status line that closes an exec header.**

Today `parse_banner` returns `"succeeded_in": len(re.findall(r"^\s*succeeded in \d", ...))`, so a command's printed output that contains a `succeeded in` line counts, and a turn whose every command failed can still pass `executed_ok` (limitation 11).

**The handoff's wording ("count only a `succeeded in` line that closes an exec block") was MEASURED by the orchestrator before dispatch, and the literal reading is WRONG for the real format.** Over all 99 real Codex transcripts under `~/swing-data/review-transcripts/` (2,555 status lines):
- Codex prints PARALLEL exec blocks as N stacked headers (`exec` line + command line(s)) followed by the N status lines one after another, each followed by its output. 103 genuine status lines therefore sit after another command's output, not directly under their header (example: `d101/codex-review-r1.txt` lines 2619-2627 and 3080).
- A long-running command's status can arrive AFTER a `codex` message (example: `codex-lane/build/p0/turnB_transcript.txt` line 61, ` succeeded in 684335ms:` after "The test process remains active.").
- Status line shapes seen: ` succeeded in <N>ms:` (2,381) and ` exited <K> in <N>ms:` (174). Nothing else.

**The rule to implement (the pending-header model):** walk the lines; a line equal to `exec` (after stripping a trailing `\r`) opens one pending slot; a status line (`^\s*succeeded in \d` or `^\s*exited -?\d+ in \d`) CLOSES one slot if any is open, and only then counts (a `succeeded in` adds 1 to `succeeded_in`; an `exited` adds 0); a status line with no open slot is printed output and does not count; a `codex` (or any other) line does NOT clear open slots. Measured on the same corpus: 2,555 of 2,555 status lines accepted, 0 rejected (5 headers never close: aborted turns). Put it in a small named function (e.g. `count_closing_successes(transcript) -> int`) called from `parse_banner`; the returned key stays `succeeded_in` (no interface change to the JSON).

**Residual to DECLARE, not to fix:** printed output that itself contains a whole exec header (`exec` line) opens a slot and its printed status counts; a printed status inside the output of one block while a parallel header is still pending takes that slot. Both are text-indistinguishable from the real thing. Amend limitation 11 in `docs/codex-reviewer.md` to say what is now closed (a printed status with no pending header) and this narrower residual, and update the docstring sentence at `codex_cell.py:38` to match. Nothing else in that doc.

**Item 2 -- `swing/monitoring/research_health.py:2334`:** `more =(f" (+...` -> `more = (f" (+...`. Whitespace only; the rendered text does not change (the existing pins `(+9 more)` / `(+2 more)` in `tests/monitoring/test_research_health_per_run_detections.py` stay as they are and must stay green).

**Out of scope:** everything else, including the other 10 `ruff --preview --select E2` hits in `swing/`, the role_mail arc minors, any other `codex_cell.py` behaviour. No schema, no new module, no dependency, no standing process, no `swing/data` or `swing/trades` touch. If either item turns out to need one, STOP and return.

## 2. Red first, then green (one commit per red/green pair is fine; pathspec commits, no amend, no `--no-verify`)

**Item 1 tests** (in `tests/scripts/test_codex_cell.py`, `class BannerParse` or a new sibling class). Arithmetic is stated for OLD and NEW code; the first two must be RED on the current code:
1. **Failed command printing a success line:** `exec` / cmd line / ` exited 1 in 9ms:` / output containing a line ` succeeded in 5ms:`. OLD `succeeded_in` = 1, NEW = 0. Also assert the turn check's `executed_ok` is False for such a transcript (drive the real function that sets it, around line 452). RED.
2. **One success plus a printed success after the block closed:** `exec` / cmd / ` succeeded in 3ms:` / output with ` succeeded in 5ms:`. OLD = 2, NEW = 1. RED.
3. **Parallel headers:** three `exec`+cmd headers stacked, then ` succeeded in 1ms:` + output, ` exited 2 in 4ms:` + output, ` succeeded in 7ms:` + output. OLD = 2, NEW = 2. Green on both -- it is the DISCRIMINATOR against the literal "status directly under its header" fix (which gives 1). Say so in its docstring.
4. **Status after a `codex` message with a header pending** (the turnB shape): `exec` / cmd / `codex` / message line / blank / ` succeeded in 684335ms:`. OLD = 1, NEW = 1. Discriminator against clearing slots on `codex`.
5. **CRLF:** test 2 with `\r\n` line endings gives NEW = 1.
Existing tests (`BANNER`, `_turn_transcript`, the footer tests) must stay green unchanged.

**Item 2 red:** `ruff check --preview --select E225 swing/monitoring/research_health.py` reports `2334:10 E225` on the current text (measured by the orchestrator). After the fix it reports nothing. No pytest test is added for a whitespace change; record both ruff outputs in the evidence root and the return.

## 3. Verification

- The FULL fast suite (`python -m pytest -m "not slow" -q`, output to a file in the evidence root) BEFORE the review and AFTER it converges; report both lines.
- `ruff check swing/ scripts/codex_cell.py` adds no new error.
- Optional but welcome: re-run the corpus measurement with the new function (accepted/rejected counts) and record it.

## 4. Reviewer A

The WSL-Codex chain per recipe section 3, on the branch diff against the base sha, run to convergence (`NO_NEW_CRITICAL_MAJOR`); each round's prompt AND response saved in the evidence root; the per-round banner assertion and the anchored verdict token as section 3 says. The diff is small: one round is the expectation, three counted rounds the ceiling without the orchestrator's written authorization. Reviewer B is the orchestrator's (item 2 lands in `swing/`).

## 5. Return (your final chat message; you never post to any mailbox)

Commits (sha + subject), each red test's failing line on the old code and passing line on the new, the two ruff outputs for item 2, both suite lines, the Reviewer A round table (round, verdict token line, findings and disposition, `tokens used`), the limitation-11 old and new text, anything you STOPPED on, and the worktree's final `git status`. Stop after this one unit.
