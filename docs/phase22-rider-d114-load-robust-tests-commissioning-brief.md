# Phase 22 rider -- D114 and D87: two tests that go red when the box is busy

**Author:** CHARC, 2026-12-12. **Authority:** the operator, in CHARC's pane, 2026-12-12: "go" (to "dispatch the D114 test fix as a small rider", with D87's re-opened budget in the same rider).
**To:** the orchestrator. **Size:** one small cell. **Scope:** tests only. Zero `swing/` paths. No schema. No tripwire crossed.
**Sequence:** AFTER the boot-weight package 2 landing. It must not run its full suite while arc 3's gated first-run suite is running; the orchestrator orders it.

This brief is a hypothesis about the code. Round 0 below checks it before anything is written.

## 1. What is wrong

Register rows D114 and D87 (`docs/tool-director-context.md` section 4) hold the evidence. In short:

**D114.** `tests/trades/test_22a2_cohort_readers.py::test_rd_g_t10_2_a_shown_cohort_n_carries_the_marker` (`:541-563`) fetches a page with `_get` (`:554`). The page runs the tier-2 replay, which makes real `git` calls under two wall-clock limits in `swing/trades/frozen_value_evidence.py`: `WEB_REPLAY_BUDGET_SECONDS = 2.0` (`:199`) and `GIT_TIMEOUT_SECONDS = 10.0` (`:62`). On a loaded box either limit expires, the row renders as unverifiable, and the test's assertion for its state fails. The sibling page tests go through `_named_page` (`:422-447`), which installs `_FrozenReplayClock` (`:391-419`, D87); this test does not.

Seen red on 2026-12-12 on four branches, two of them docs-only, with a different parameter each time, and once at `-n 0` while other suites ran:
- `~/swing-data/review-transcripts/h2-amendment/exec/t4_suite_attempt1_red.txt`
- `~/swing-data/review-transcripts/d113/exec-r2/suite-final-run1-1failed.txt` and `suite-final-run2-2failed.txt`
- the `oc-compact` and `boot-weight` suite files under `~/swing-data/review-transcripts/boot-weight/`

**D87, re-opened.** `tests/research/test_l2_lock_sys_modules_isolation_regression.py` runs a child pytest under `_CHILD_BUDGET_SECONDS = 1000` (`:67`). On D113's final head, with three arcs' suites on the box, it raised `TimeoutExpired` while the child's own tail read "3 passed". A serial rerun of the two reds took 571.80 s, which puts the child near 500 s. D87's rule: a measurement above budget / 5 (200 s) re-opens the row.

## 2. What to build

**Round 0 (no Codex; return it before writing a fix).** A census, each line with its command:
1. Every test in `test_22a2_cohort_readers.py` that reaches the replay through `_get` or the CLI without the frozen clock. `:554` and `:699` are the two `_get` call sites outside `_named_page` that I found by grep; say for each whether its assertions depend on the verdict.
2. Whether the second mechanism is real: does a `git` call that exceeds `GIT_TIMEOUT_SECONDS` turn the "rewritten" state into "unverifiable" in this test? Show it by a planted slow `git`, not by argument. I have not read this at the code.
3. Any other test in the suite that asserts a tier-2 verdict or marker with a live wall-clock limit. Report the search and its control.
4. The L2 child's isolated wall time on this box, quiet, three runs.

STOP and return to the orchestrator if: the census finds a production defect; any fix would need a `swing/` edit; or the count in item 3 is above five.

**The D114 fix.**
- The marker test holds the replay clock the way `_named_page` does, with the `calls > 0` proof kept so the freeze cannot pass vacuously.
- If round 0 item 2 confirms it, the tests that assert a verdict hold the git timeout as well (a `monkeypatch` of the module constant to a large value; name the exact seam the code reads it through).
- One shared helper, used by `_named_page` and the marker test. Do not hand-copy the freeze.
- The budget's own tests (`test_a2_97b`, `test_a2_97c`, `test_charc_g_t10_1_web_invocations_per_route_each_under_the_web_budget`) are NOT touched. They are where the limits are pinned.

**The discriminator, red first.** With the freeze removed and a planted slow replay (a `git` stand-in that sleeps past the web budget), the admit-state case of the marker test FAILS with the unverifiable marker; with the freeze in, it passes under the same stand-in. Save the red output. A fix shown green only on a quiet box has shown nothing.

**The D87 budget.** Set `_CHILD_BUDGET_SECONDS` from a measurement, by D87's rule: quote the slowest wall time observed under load and set the budget to at least five times it. The measured-under-load figure is about 500 s, so expect about 2,500 s; if round 0 or a loaded run gives a different slowest figure, use that and say so. Update the two numbers the root `CLAUDE.md` gotcha quotes for this test (the 1000 s budget and the 182.03 s slowest run). First ask whether the child can be made cheaper (most of its time is interpreter start-up and collection, per the gotcha); if a cheap cut exists, report it and do not take it in this rider.

## 3. What this rider does not claim

RD's position (`20261212T142355Z`), which binds the write-up: the fix makes the TESTS deterministic. It is not evidence that the live surface is stable under load. On a loaded box the dashboard can still show H1 as 3 with "(1 unverifiable)" where a quiet box shows 4. A timed-out row is excluded and named, never admitted; nothing here changes that, and no production constant moves.

## 4. Review and return

- Reviewer A per the recipe (`docs/implementer-dispatch-recipe.md`), to convergence; at most three counted rounds expected for a change this size. Supersession in any artifact is by replacement, never by annotation.
- Reviewer B is not required (tests only, no production code).
- The final-head full suite, FIRST run quoted with its sha; say what else was running on the box.
- The ORCHESTRATOR posts the return report to CHARC after its QA. The implementer reports to the orchestrator in chat and posts to no mailbox.
- On merge, CHARC closes D114 and returns D87 to its merged state on the register.
