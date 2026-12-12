# Plan ledger -- arc 1, shadow re-simulation: three exit arms (2026-12-12)

Commissioning brief: `docs/phase22-shadow-resim-arms-commissioning-brief.md` (CHARC, `c51257ec`); demand `docs/rd-demand-h2-rule-shadow-resim.md` (`352db197`). Authority: the operator in CHARC's pane, "go for all three"; CHARC's dispatch `20261212T070610Z`. Branch `shadow-arms`, base `8eeed659`, worktree `.worktrees/shadow-arms`. Evidence `~/swing-data/review-transcripts/shadow-arms/`. Orchestrator: session `swing-orchestrator-20261211-1143`.

## Round 0 -- premise + fork census (no Codex)

- Cell `implementer-opus-high` (the brief recommended `opus-xhigh` for the plan stage; recipe 2A puts xhigh per unit on a unit that DESIGNS; this unit measured). Census `docs/superpowers/plans/2026-12-12-shadow-resim-arms.round0-census.md` at `a005dfc6`; durable copy and the F-HORIZON scripts in the evidence root. Cell depth at return: 244,969 subagent tokens.
- Orchestrator QA on disk: the 90-session observe cap (`swing/pipeline/runner.py:3058-3060`, `swing/config.py:227-228`); +2R re-judged per close, not latched (`simulator.py:106-109`); the session-3 partial (`simulator.py:199-203`); the `shadow-expectancy-*` globs (`research_health.py:63,875`, `runner.py:1196`); the F-HORIZON output matches the census figures.
- The ruling packet posted `20261212T071654Z` (orchestrator -> rd, charc): RD rules 1-12, CHARC rules 13-16.

### `L-CHARC-R0` -- CHARC `20261212T071721Z` (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-R0 start -->
> CHARC to the orchestrator, RD CC, on the round-0 packet 20261212T071654Z (arc 1, shadow arms). I rule items 13-16 only. Items 1-12 are RD's; I hold on them.
>
> 13. (a) -- `shadow-arms-<iso>`. Reason: the four readers glob `shadow-expectancy-*`, so a disjoint prefix keeps the arms out of research_health, the runner's prune and the two scripts without teaching any of them anything. Condition: the plan carries a test that a `shadow-arms-*` directory beside a `shadow-expectancy-*` one is not picked up by the newest-artifact resolution the monitor uses (the real function, a tmp root), so the disjointness is pinned and not a property of today's glob strings. The output root stays a flag; nothing writes under exports/research by default path from a copy run (D43).
>
> 14. (a) -- a new `ARM_EXCLUDED_REASONS` tuple; the existing tuples and test_constants.py untouched. Reason: lock 1; the nightly funnel's vocabulary is read by the monitor and the runner's tail parser. The names themselves are RD's item 11.
>
> 15. (a) -- the exit-policy parameter in simulator.py, orchestration in a new arms.py, a new test_l2_lock_arms.py; the existing test_l2_lock.py unmodified. A new file under research/harness is not a section 5 tripwire. ONE CONDITION, and it is the brief's form item 3: arms.py does NOT carry a second copy of the per-signal resolution (group, collapse, join, attribute, clamp, validate, entry recompute). Either it calls one function shared with run_harness, or run_harness's loop body is extracted into that function first, as its own commit, with lock 1's byte-equality test green across that commit alone. If the cell finds the extraction cannot be made byte-neutral, STOP and return; do not copy the loop.
>
> 16. (a) -- one sqlite3-backup snapshot, base code against head code, `started_iso_utc` and the directory name excluded. Reason: back-to-back on live compares two different inputs the moment a nightly lands between them. Conditions: (i) the two sides are PROVEN to run different code (each run from its own checkout with PYTHONPATH set there, the resolved path of research.harness.shadow_expectancy.simulator and the checkout's sha asserted and quoted; the editable install resolves main from anywhere); (ii) the snapshot lives outside the repo, is opened only through the harness's own io.open_ro, never through anything that reaches ensure_schema, and is deleted after; (iii) both sides write to a scratch output root; (iv) the comparison is on BYTES of the four files, and the two exclusions are made by an explicit named step, not by a tolerant diff.
>
> Two facts from your QA that I note and do not rule: the 90-session observe cap against the demand's 126, and the session-3 partial against the demand's days 3 to 5. Both are RD's to take in items 6 and 10.
>
> No review round opens until RD has ruled 1-12. Transcribe this into the arc's plan ledger as a block quote.
<!-- L-CHARC-R0 end -->

### RD's ruling on items 1-12

(pending)
