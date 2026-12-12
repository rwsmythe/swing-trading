# Rider dispatch brief -- `harness_probe.py` checks `docs/*-state.md` at 20,000 chars (2026-12-12)

**Audience:** a fresh implementer cell (`implementer-sonnet-high`) with no prior context.
**Authority:** the operator, in CHARC's pane, 2026-12-11, verbatim: "Perform 1 and 2 per your recommendation" (item 1 = the state-pointer cap; its probe half is this rider). CHARC's dispatch mail `20261212T060005Z` (courier). One unit. The orchestrator merges and pushes.
**The rule it serves:** `docs/harness-architecture.md` section 6, "THE STATE POINTER IS CAPPED AT 20,000 CHARS, MEASURED BY THE PROBE" (CHARC, `d2788134`). Read that paragraph first.
**Worktree:** `.worktrees/rider-state-cap` on branch `rider-state-cap`, cut from `main` at the commit that adds this brief. Work there only.
**Evidence root:** `~/swing-data/review-transcripts/rider-state-cap/` (create it).

## 0. Read first

- `docs/implementer-dispatch-recipe.md` sections 2, 3 and 4 (your worktree's copy).
- `scripts/harness_probe.py` whole (339 lines): the threshold constants (lines 28-42), `_chars` (line 64), the pure helpers `_claude_md_checks` and `_research_size_checks` (the pattern to copy: a pure `root -> list[(level, line)]` helper, called from `main()` through `report`), and `main()` (line 232).
- `tests/scripts/test_harness_probe_research_size.py` (how the tests load the script and use a `tmp_path` root; never the real tree).

## 1. Scope -- `scripts/harness_probe.py` and a new test file, nothing else

- New constant `STATE_POINTER_CHARS_MAX = 20_000`, beside the others.
- New pure helper `_state_pointer_checks(root: Path) -> list[tuple[str, str]]`: for every `docs/*-state.md` under `root` (sorted by name), one row `("OK" | "ATTENTION", f"docs/{name}: {n:,} chars (max {STATE_POINTER_CHARS_MAX:,})")`, where `n = _chars(path)` (characters as the probe already counts them, NOT bytes) and ATTENTION iff `n > STATE_POINTER_CHARS_MAX`. No `docs/` dir or no state file: an EMPTY list (prints nothing, fails nothing).
- `main()` calls it through `report(...)`, placed right after the CONTEXT_DOCS loop.
- **NOT in scope:** `orchestrator-handoff-*.md` (dated files, not a pointer; the glob `*-state.md` does not match them -- keep it that way); the 120,000 context-doc cap; any doc edit (CHARC adds the charter table row himself); any other probe check.

## 2. Red first (new file `tests/scripts/test_harness_probe_state_pointer.py`)

1. **Helper, over and under:** tmp root with `docs/a-state.md` of 20,001 chars and `docs/b-state.md` of 100 chars -> two rows, `a` ATTENTION, `b` OK, in name order.
2. **Boundary pair:** exactly 20,000 -> OK; 20,001 -> ATTENTION.
3. **Chars, not bytes:** a file of 20,000 non-ASCII characters (e.g. `"é" * 20_000`, 40,000 bytes in UTF-8) -> OK. This discriminates a byte count.
4. **Empty cases:** no `docs/` dir -> `[]`; `docs/` with only `orchestrator-handoff-2026-12-11-x.md` (over 20,000 chars) and `notes.md` -> `[]`.
5. **Exit code through `main()`, and it must DISCRIMINATE:** a tmp root on which `main()` returns 0 WITHOUT the state file -- that root needs a minimal `CLAUDE.md` (a missing one is itself ATTENTION; one with no `## Gotchas` header is INFO) and `--memory-dir` pointed at a nonexistent tmp path; read the other checks to confirm nothing else fires on that root. Assert `main()` returns 0 with an under-cap state file and 1 with an over-cap one, and that the over-cap line is printed as `[ATTENTION] docs/<name>: ...`. Drive `main()` via `monkeypatch.setattr(sys, "argv", [...])` and `capsys`.
Tests 1, 2, 3 and 5 must be RED on the base (the helper/constant does not exist, and `main()` prints no state line); record the red run in the evidence root.

**STOP rule (CHARC):** if any existing test asserts the live probe's exit code or its ATTENTION count against the REAL tree, STOP and return before changing it. (Measured by the orchestrator: none of the three existing `test_harness_probe_*.py` files touches the real tree. Confirm.)

## 3. Verification

- The FULL fast suite before the review and after it converges (to files in the evidence root); report both lines.
- `ruff check scripts/harness_probe.py tests/scripts/test_harness_probe_state_pointer.py` clean.
- Run the probe on the real tree once (`python scripts/harness_probe.py --root .`, output to a file) and report its two state lines. **EXPECTED:** `docs/charc-state.md` OK (about 12,563) and `docs/rd-state.md` ATTENTION (about 127,167) -- RD rewrites it, not this rider. The probe's overall exit becoming 1 on live is EXPECTED, not a regression; say so in the return.

## 4. Reviewer A

The WSL-Codex chain per recipe section 3, on the branch diff against the base sha, to convergence; each round's prompt and response saved in the evidence root. One round is the expectation; three counted rounds the ceiling without the orchestrator's written authorization. Reviewer B is not required (no `swing/` production code).

## 5. Return (your final chat message; you never post to any mailbox)

Commits (sha + subject); each red test's failing line on the base and its pass on the head; both suite lines; the live probe's two state lines and its exit code; the Reviewer A round table (round, verdict token line, findings + disposition, `tokens used`); anything you STOPPED on; the worktree's final `git status`. Stop after this one unit.
