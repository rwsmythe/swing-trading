# Research Director — Data-Collection Watch Standard

**Version 1 — adopted 2026-06-10 (operator-commissioned as part of the training-epoch contract).**
**Owner:** the research-director/evaluator role (`docs/research-director-context.md` §1). Any instance of that role
is BOUND by this standard; amendments are deliberate (a new dated version section, operator-acknowledged), never
silent drift.
**Where reads are logged:** the charter §7 session log (append-only), using the §3.2 entry format below — so every
future instance can reconstruct the watch history without re-deriving it.

**What is being watched (the four accruing streams):**
A. The shadow-expectancy nightly drumbeat (funnel + scorecard artifacts under `exports/research/shadow-expectancy-*/`).
B. Temporal-log maturity (forward-observation depth; pattern count toward the B-backlog N≥100 gate).
C. The live trade record, NEW EPOCH ONLY (`standard`-intent cohort + the epoch-integrity tripwires; epoch boundary
   2026-06-10 per the charter §7 epoch entry — the 16 pre-epoch trades are settled tuition, never re-read as practice).
D. Pre-registered hypothesis progress (H1 20 / H2 10 / H4 10 closed-labeled; broad-watch baseline N≥30 PRICED SHADOW
   signals, authoritative in the engine `summary.md`, NOT the DB progress surfaces).

---

## §1 Cadence (the periodicity answer)

| Tier | Period | Executor | Effort | Purpose |
|---|---|---|---|---|
| **Weekly glance** | every Friday (or the last trading day of the week) | the OPERATOR (mechanical checklist §2; no research-director session needed) | ~5 min | detect a silently-dead drumbeat or a funnel regression within days, not weeks |
| **Monthly read** | first trading week of each month — **the binding evaluator cadence** | a research-director instance | ~30–60 min | the substantive read (§3): accrual trends, epoch integrity, hypothesis progress, posture re-validation |
| **Quarterly strategic** | every 3rd monthly read (first: early 2026-09) | research-director instance (folded into that month's read) | +30 min | re-validate the standing recommendations top-to-bottom; portfolio-growth framing; B-backlog gate check |
| **Event tripwires** | immediate, schedule-independent | whoever sees it (operator escalates; research director acts) | per §4 | the table in §4 — conditions with prescribed actions |

First monthly read due: **first trading week of July 2026.** A research-director instance spun up between monthly
reads for any other purpose MUST run the §3 checklist first if more than ~2 weeks have passed since the last logged
read (catch-up discipline).

---

## §2 The weekly glance (operator-executable, mechanical)

### §2.1 Execution procedure (added same-day 2026-06-10, operator-requested)

From the repo root:

```
python scripts/weekly_glance.py
```

Read-only (artifacts + `mode=ro` DB); ~5 seconds. It prints the last ~7 nightly runs (detections / signals /
unattributed / trigger rate), the newest-artifact age, this week's live entries with their intent labels, and any
risk/reconciliation or `CHASED`/`NO_SETUP` tags on `standard`-intent trades — then either `WEEKLY GLANCE: all clear`
or `ATTENTION` lines pre-mapped to the §4 tripwire IDs (T1/T2/T3/T6/T7). T2 fires on the NEWEST run only (older
artifacts may legitimately predate a registry amendment — e.g. the pre-0026 runs honestly show 42/42 unattributed
forever; they are history, not a regression). Any `ATTENTION` line → message the research director with the output;
do not wait for the monthly read. `T7 check` lines on `by_design` entries are self-checks (legitimate only for
H2/H4 program fires).

The manual fallback (if the script is unavailable) remains:

1. The newest `exports/research/shadow-expectancy-*/summary.md` is from the last trading session (drumbeat alive).
2. In it: `total_unattributed = 0` (nonzero on the NEWEST run → §4 T2).
3. `unique_signals` is moving across the week (the log is accruing).
4. Trigger rate numerator: still `0/N`, or has the FIRST breakout priced? (nonzero → §4 T3 — good news, but gated.)
5. If any live trade was entered this week: it carries the intent label per the epoch contract (charter §7) and no
   risk/reconciliation tag landed on a `standard` trade (else → §4 T6).

### §2.2 T3 status note (2026-06-10)

The first-priced-trade golden gate is **DONE** — run `20260611T041306Z` priced the first 5 signals (2 unique names);
the research director hand-walked BOTH names against raw forward bars (WULF: entry 27.47 / stop 24.095 / stop-out
−1.0000R `initial_stop`; VECO: entry 65.03 / stop 61.86 / +0.2871R `horizon_mtm`) — exact match on fills, stops,
R-arithmetic, and the `entry_bar_weak_close` diagnostics (charter §7, 2026-06-10). Per §4 T3, the remaining
obligation is spot-checking ~1-in-5 NEW priced trades until N=10, then trust the machinery.

---

## §3 The monthly read (binding checklist)

**Evidence discipline:** every number below is read FRESH from the live DB (`mode=ro`) and the artifact files —
never carried forward from a prior read, a return report, or memory (`feedback_no_false_green_claim`,
`feedback_adversarial_review_verify_data_shapes`).

### §3.1 Checklist

1. **Drumbeat integrity:** artifact dirs exist for ~every trading session since the last read; spot-open the newest
   `summary.md` + `manifest.json`. Gaps → §4 T1.
2. **Funnel:** detections / unique signals / unattributed breakdown vs the last read's logged numbers. Unattributed
   must be 0; the signal count's growth rate is the accrual pulse.
3. **Pricing progress:** trigger rate (n triggered / n attributed-reaching-simulation), priced terminal count per
   censoring scenario, **priced N vs the broad-watch N≥30 decision gate** — tracked at BOTH the signal level (the
   spec's unit) **and the unique-name level** (re-detections of the same name across runs walk identical bars →
   identical R → correlated samples; the first priced batch was 5 signals / 2 names). The T4 decision read must
   report both counts. First priced trade → §4 T3 if not yet done.
4. **Log maturity:** oldest detection date → newest observation date (the longest forward window, in sessions);
   distinct pattern count vs the **N≥100 B-backlog gate**.
5. **Live record, new epoch only:** trades entered since the last read — intent labels vs the epoch contract
   (charter §7: A+→`standard`; H2/H4 fires→the only legit `by_design`; discretionary→`standard` or not at all);
   the trade-process card `standard` facet + the always-on execution-discipline panel (any risk/recon tag on a
   `standard` trade → §4 T6); `CHASED`/`NO_SETUP` on `standard` trades → §4 T7.
6. **Hypothesis progress:** H1/H2/H4 closed-labeled counts (DB) + broad-watch priced N (`summary.md`). Any
   pre-registered decision criterion within reach → schedule the decision read (§5).
7. **Standing-recommendation re-validation:** does anything observed change the charter §6 stack? (Default answer
   after the 2026-06 build-out: NO — the posture is stop-engineering + market time. Deviating from that default
   requires written justification in the log entry.)

### §3.2 Standard log-entry format (append to charter §7)

```
### YYYY-MM-DD — monthly watch read #N (standard vN)
- Drumbeat: <sessions covered>/<expected>; gaps: <none|list>.
- Funnel (newest): <detections> -> <signals> -> <unattributed> unattributed. Delta since read #N-1: <+signals>.
- Pricing: trigger <k>/<n>; priced N=<n> signals / <m> unique names (gate 30); scenarios <closed_only n / mtm n / forced n / adverse n>.
- Log maturity: longest window <S> sessions; pattern count <P> (gate 100).
- Live epoch record: <T> new trades; intent contract: <held|violated (detail)>; discipline panel: <clean|tags>.
- Hypothesis progress: H1 <x>/20, H2 <x>/10, H4 <x>/10, broad-watch priced <x>/30.
- Tripwires fired since last read: <none|T-ids + actions taken>.
- Posture: <unchanged|changed + justification>.
```

---

## §4 Event tripwires (condition → action; immediate, not calendar-bound)

| ID | Condition | Severity | Prescribed action |
|---|---|---|---|
| **T1** | No shadow-expectancy artifact for >2 consecutive trading sessions | HIGH | Operational break — commission a Phase 16 fix (pipeline.log + `pipeline_step_timings` + `warnings_json` are the diagnostic surfaces). Do NOT let it ride to the monthly read. |
| **T2** | `total_unattributed > 0` in any nightly funnel | HIGH | Same-session investigation. `multi_match > 0` = the matcher fallback gate regressed (worst case — narrow-cohort cannibalization); `matched_no_hypothesis > 0` = a registry/status change or a new population leak; `no_candidate_join > 0` = a join regression. Root-cause before any other action. |
| **T3** | The FIRST priced shadow trade appears | POSITIVE-GATED | One-time golden gate: hand-walk that single trade end-to-end (entry bar `high >= candidate.pivot`, fill = `max(pivot, open)`, stop = entry-bar low, partial/trail/exit per ruleset) against the raw forward bars BEFORE trusting any accrual. Log the verification. Subsequent priced trades: spot-check 1-in-5 until N=10, then trust the machinery. |
| **T4** | Broad-watch priced N reaches 30 | DECISION | Run the pre-registered decision read EXACTLY as frozen in the 0026 registry row (realistic arm; closed_only + mtm_at_horizon primary; mean R + Wilson-LB across all four scenarios). Write a study doc under `research/studies/`; recommendation flows from the frozen criteria, not vibes. Negative/zero = bankable validation of A+ selectivity; positive = cohort-refinement research, NOT deployment. |
| **T5** | A live A+ fire occurs | MEDIUM | Confirm the operator took/logged it `standard`-intent per the epoch contract (or documented why not). H1 is the money question and remains sample-starved — each fire is precious. |
| **T6** | Any risk/reconciliation tag on a `standard`-intent trade | MEDIUM | Blunt call-out at once (not deferred to the monthly read). This is the exact slip class the epoch declaration retired; the discipline panel pins it. |
| **T7** | A `by_design` trade that is NOT an H2/H4 program fire, OR `CHASED`/`NO_SETUP` on a `standard` trade | MEDIUM | The epoch declaration is failing — name it plainly, cite the contract, ask the operator for the intent story (verify before labeling a mistake — then be direct). |
| **T8** | Any registered hypothesis's loss tripwire fires on live-labeled trades | HIGH | Recommend an entry pause for that cohort per the registry's own design; evaluate before more samples. |
| **T9** | Temporal-log pattern count reaches 100 | GATE-OPEN | The B-1..B-8 backlog becomes commissionable. Do not auto-commission — evaluate against the then-current yield picture first. |
| **T10** | Calendar: 2026-12 (the standing P2 ~6-month checkpoint) | SCHEDULED | Full strategic review of the temporal-log program even if no other gate fired. |

---

## §5 Pre-registered decision points (do not re-derive; do not adjust mid-stream)

- **Broad-watch baseline:** N≥30 priced shadow signals → the frozen 0026 criteria. (T4)
- **H1 A+ baseline:** 20 closed `standard`-intent labeled trades → the criterion AS AMENDED by migration 0034 (2026-08; the registry row `hypothesis_registry.id = 1` is the text, the original is preserved in `preregistered_decision_criteria`; Version 2.11 addendum below).
- **H2:** 10 closed → the criterion AS AMENDED by migration 0044 (2026-12-12; the registry row `hypothesis_registry.id = 2` is the text, the original is preserved in `preregistered_decision_criteria`; Version 2.11 below).
- **H4:** 10 closed → frozen 0008 criteria.
- **B-backlog gate:** N≥100 temporal-log patterns. (T9)
- Criteria amendments route through V2.1 §VII.F governance (a new migration), exactly as the broad-watch amendment
  did. A watch read NEVER adjusts a criterion.

## §6 Consistency rules for future instances

1. Read this standard at session start alongside the charter (the charter §6 links here).
2. Evidence before assertion — every logged number freshly queried.
3. Log every read in the §3.2 format; the log is append-only.
4. The default posture is STOP-ENGINEERING + market time; deviations need written justification.
5. Amend this standard only by a new dated version section, operator-acknowledged.

---

## Version 2 — 2026-06-16 (research-health monitor integration)

**RD-authored 2026-06-16; operator-acknowledged 2026-06-16 — ADOPTED.** SUPPLEMENTS v1 (the §1 cadence + §4 tripwires + §5 decision points stand unchanged); adds the MECHANIZED data-integrity surface that v1's §2/§3 prescribed in prose. Motivated by + closes the 2026-06-13 RD data-collection audit (the temporal-log NaN defect rode invisible 2+ days because the operator-facing surfaces watched the funnel/intent layer, NOT the data-integrity layer).

**What shipped (Phase 18 audit chain, now fully closed + automated):** `swing/monitoring/research_health.py` (`compute_research_health`) + the operator/RD probe `scripts/research_health.py` + a nightly pipeline step refreshing `exports/research/health/latest.json` every pipeline run + the 18-F GUI research stoplight that reads it. Chain: 18-A writer fix → 18-B consolidation → 18-C yfinance observability → 18-D monitor + FIX-1 baseline + 18-B.1 structural prevention → the nightly half + 2 calibrations.

### §2 supplement (weekly glance)
The operator runs `PYTHONPATH=. python scripts/research_health.py [--json]` **alongside** `weekly_glance.py`. weekly_glance watches the funnel/trigger/intent layer; the monitor watches the **data-integrity** layer (the 7 checks below). The 18-F research stoplight is the passive glance surface (green/yellow/red, refreshed nightly). Any monitor **RED** → message the RD (same as a glance `ATTENTION`). (The `role_mail`-on-ATTENTION auto-push to the RD inbox is **18-H.7-deferred** — until then the stoplight + the operator's glance ARE the surface.)

### §3.1 supplement (monthly read)
The monitor MECHANIZES the data-integrity dimension. **EIGHT checks from 2026-11-11 (D101, merge `dc982744`): #8 `per_run_detections` is added; its semantics are in the calibration block below.** The original 7 checks: **#1** temporal_log_finiteness · **#2** excluded_reason_breakdown · **#3** coverage_gaps · **#4** structural_integrity (orphans/look-ahead) · **#5** drumbeat_liveness · **#6** candidate_completeness · **#7** fetch_transport_health (yfinance_calls TRANSPORT indicator only — best-effort; `success` ≠ data usability; **#1 is the usability authority**, never substitute #7 for it). The monthly read RUNS the monitor + reads its checks — STILL cross-checked against the live DB per the §3 fresh-query evidence discipline (the monitor is a surface, not a substitute for the fresh-query rule).

### >>> CALIBRATION SEMANTICS — a future RD MUST read the monitor through these or misread accepted history as a failure:
- **#1 GREEN ≠ zero non-finite.** It means zero POST-BASELINE non-finite. The **103 obs @ ≤2026-06-13** (the 06-10 cohort) are the ACCEPTED-historical, withdrawn-backfill set (immutable log; FIX-1 cutoff `_FINITENESS_BASELINE_CUTOFF=date(2026,6,13)` = the 18-A writer-fix boundary) — surfaced in the check DETAIL ("accepted historical: 103 …"), NOT a failure. **A #1 RED = a NEW non-finite (observation_date > 2026-06-13) = a write-barrier REGRESSION** (18-A/18-B/18-B.1 make this impossible by construction — the `insert_observation` guard) → **IMMEDIATE T2-class investigation** (the structural-prevention guarantee broke). A CORRUPT/unparseable obs json is ALWAYS red regardless of date.
- **#2 invalid_ohlc is judged as a RATE of unique signals (D82, merged 2026-10-20 `29679b05`; RD F5):** green iff `count * 20 <= unique_signals` (≤ 5.00%), red iff `count * 10 > unique_signals` (> 10.00%), yellow between — INTEGER cross-multiplication (`_INVALID_OHLC_GREEN_DIVISOR` / `_INVALID_OHLC_RED_DIVISOR`), never the rounded display; detail reads `invalid_ohlc=<n> (<x.xx>%, <band>; yellow above 5.00%, red above 10.00%)`. **The count baseline of 23 (CALIBRATION B) is RETIRED** — it had sat at its yellow floor since 2026-09-24 (71 > 23 with no mechanism to escalate: a dead light). At 1,535 signals: green ≤ 76, yellow 77–153, red ≥ 154; live 71/1535 = 4.63% GREEN. The counted set includes OHLC INCONSISTENCY, not only non-finite values (validate.py), which is why 23 grew to 71. `insufficient_forward_depth` + `missing_observations` are **NOT** baselined (different causes — log-maturity / attribution; they self-heal as the log accrues). **As of the 2026-06-16 first nightly run the overall is honest YELLOW driven by `missing_observations` (~16.3%)** — a self-healing maturity signal, NOT the 06-10 cohort; do NOT relabel it a defect.
- **#3 coverage_gaps = CALIBRATION A (trailing-1 grace) + CALIBRATION C (current-vs-historical, shipped 2026-06-25; trailing-delisting widening 19-A, merged 2026-07-03 `fadc193d`).** Tolerates a TRAILING ≤1-session lag (`_COVERAGE_TRAILING_GRACE_SESSIONS=1` — the newest completed session not-yet-observed pre-nightly). **CALIBRATION C accept rule (post-19-A): a session is accepted iff `skip_explained` OR (`clause1` AND `whole_session_miss`)** — the two clauses are now asymmetric by design: **(2b) skip-explained** — a per-(ticker, session) `pattern_observe` skip-warning (`no bar for observation_date` / `non_finite_ohlc`) is DIRECT evidence of a benign no-bar and is accepted whether the hole is interior, leading, **or TRAILING/never-observed** (the 19-A fix: a DELISTED/acquired ticker's holes are trailing — the CNTA 07-02 false-RED class; clause-1 no longer gates 2b); **(2a) whole-session missed run** (no completed `pipeline_runs.data_asof_date` row for that session) stays clause-1-gated — accepted ONLY when the drumbeat provably moved PAST the hole (a later session for that detection IS observed). **Consequence-#2 semantics (RD-blessed 2026-07-03, two bounds):** a NEVER-observed detection whose expected sessions are ALL skip-explained is accepted (immediate-delisting-after-detection — unobservable by construction); the bless attaches to (i) the CURRENT `_observe_skip_index` admission rule (`state='complete'` run + the 2-reason allowlist + `observation_date == data_asof_date`) — any loosening RE-OPENS the review — and (ii) the `N accepted historical` summary/detail surfacing staying intact (mass-acceptance VISIBILITY is the compensating control for trusting skip-warnings; #7 remains the transport alarm). **Still reds (unchanged):** a trailing lag ≥2 with NO skip-warnings (drumbeat behind/dead — a real outage emits none), an UNEXPLAINED interior hole, a zero-observation observe FAILURE (run named the session, wrote nothing, no skip-warning), a globally-observed-but-no-ledger hole, and partial explanation (unexplained sessions stay counted per-session). A degraded/unparseable run-ledger date → clause-2a conservatively DISABLED; an unparseable warning is DROPPED from the skip index (both degrade toward red; never accept-everything). History: the 2026-06-24 missed-06-22 RED reads `842 accepted historical`; the 2026-07-02 CNTA delisting RED (100 gaps) reads accepted post-19-A (live-verified GREEN, 947 accepted).
- **#8 per_run_detections (D101, merged 2026-11-11 `dc982744`; RD-authored at the merge; the check the run 201/202 detection hole asked for, v2.5).** It judges the latest COMPLETE run and **every summary names the run it judged**. YELLOW (the topbar's amber) iff that run had a non-empty `aplus`|`watch` pool in its own evaluation, wrote ZERO `pattern_detection_events` under its own `pipeline_run_id`, AND the pool is not already fully detected for the run's `action_session_date` by other runs. **Rerun-aware by ruling (CHARC `20261111T185325Z`, my keying):** `pattern_detect` skips a detection whose (source, ticker, detection_date, pattern_class) exists, so a healthy same-session rerun writes zero rows of its own; it reads GREEN iff EVERY pool ticker already carries a row for EVERY detector class on that session under another run id, and that GREEN NAMES the covering runs. On replay over live history runs 103 and 120..124 read GREEN (reruns) and **201 and 202 read YELLOW (the hole)**. A YELLOW names each uncovered ticker and the classes it is missing. **Read rules: (a) THE NIGHTLY ARTIFACT IS ONE RUN BEHIND** — the nightly step runs inside the run, before it completes, so `latest.json` written by run N judges run N-1; a dead detect on night N shows on night N+1's artifact, and the script run after a pipeline is the same-night surface. A read of this check quotes the run id in its summary, never "tonight". **(b) GREEN is not "detect is healthy":** a run that writes SOME rows and then raises is non-zero and GREEN; a partial-detect check is a different instrument, not commissioned. **(c) A re-set `detect_watch_pool_cap` makes a capped same-session rerun read YELLOW for the dropped names** (banked on the D101 row); any future cap ruling states it. **(d)** a complete run with no linked evaluation (legacy ids <= 20 only) reads YELLOW by the module's degrade convention; an empty pool reads GREEN with the counts in the detail. A YELLOW here on the newest judged run is a **T2-class same-session investigation** (the detection series has a hole), not a maturity signal. Baseline: run 203 is the first run after the hole; live at the merge: `run 211: 55 detection(s) over a detect pool of 11`, GREEN.

### Cadence + tripwire tie-in
The nightly step refreshes `latest.json` every pipeline run; the 18-F staleness gate greys it if >7d stale (= a drumbeat-dead **T1** signal at the GUI). A **#1 RED** (post-baseline non-finite = a write-barrier regression) is a **T2-class HIGH** (substrate-integrity break) → same-session investigation; the structural prevention means it should never fire, so if it does, a barrier regressed.

---

## Version 2.1 — 2026-07-07 (evidence-artifact tracking: the cite=commit read discipline)

**RD-authored 2026-07-07 at the Phase-19 close (the Option-C convention, thread `shadow-expectancy-track-vs-ignore`); operator-acknowledged in-session.** SUPPLEMENTS v2; nothing else changes.

- **§3 read-discipline addition:** a decision-read / study / golden-gate verification that CITES a shadow-expectancy engine artifact **COPIES the cited ledger files** (`summary.md` / `manifest.json` / `results.csv` / `per_session.csv`) **into the citing study's tracked location** (`research/studies/<study-slug>/artifacts/<artifact-ts>/`) **and commits them with the read.** Rationale: `exports/research/shadow-expectancy-*/` is fully EPHEMERAL (gitignored + keep-90 pruned since `0d560822`) — cited = committed = prune-proof; an uncommitted citation is evidence with a ~2-month fuse.
- **Contract enforcement:** `tests/research/shadow_expectancy/test_study_doc.py::test_cited_artifacts_are_git_tracked` asserts the cited set is git-tracked (the REAL contract; the old allowlist assertion was aspirational — zero artifacts had ever been committed).
- **Location convention:** an artifact cited by a non-study doc (e.g. the §2.2 T3 golden gate, cited by THIS standard) lives in the artifacts dir of the study whose program it evidences (the T4 study dir) rather than a bespoke location — RD location-call 2026-07-07.

## Version 2.2 — 2026-09-02 (the maturity gate + two read disciplines; owed by read #2, paid before read #3; OPERATOR-ACKNOWLEDGED 2026-09-02 per §6.5)

### §3/§5 supplement — THE T4-CLASS MATURITY GATE (binding on every decision read)

A decision read (T4, H1, H2, H4, or any §5 gate) **may not BANK a verdict from a cohort below
maturity.** The August withdrawal is the evidence: a FIXED cohort's closed-only mean moved
−1.00 → +0.21 purely by aging, because losers resolve in days at `initial_stop` while winners
trail out over weeks via `ma_close_below` — a young cohort's closed set measures RESOLUTION
SPEED, not edge, and maturity dominated the estimate by ~1.2R.

Operationalization (the curve/bracket instrument, `research/studies/2026-08-01-t4-maturity-withdrawal/`):

1. The read reports the **age-bracket table** (closed-only mean R by minimum cohort age in NYSE
   sessions) and, where a longitudinal artifact series exists, the **fixed-cohort maturity curve**.
2. The decision number is the bracket at or past the **winner-resolution window** — re-derived
   per ruleset from the exit-mix columns (the age at which `ma_close_below`-class exits reach
   steady share), never inherited as a constant. On the current operational ruleset the evidence
   says ≈30 NYSE sessions.
3. **BANKING requires BOTH:** (i) cohort age past the winner-resolution window, AND (ii) the
   decision bracket's confidence width smaller than its distance to the decision boundary.
   Below either: the verdict is **UNDETERMINED — trajectory reported, nothing banked.**
4. This amends the READ, not the registry: the frozen criteria are untouched (§5 — a watch read
   never adjusts a criterion). What changes is what a read may CLAIM from an immature cohort,
   exactly as the 2026-08-01 withdrawal practiced.

### §3 supplement — THE ARMING-READ DISCIPLINE (item-3 lower bound, generalized)

Any read that decides to **ARM a rule** from a report-only instrument observes this asymmetry:
report-only would-fire counts are a **LOWER BOUND on armed churn** (topology change under-counts,
biasing TOWARD arming). A safe-looking bound is therefore **NOT sufficient to arm** — corroborate
on the topology-stable subset first. A costly-looking bound **IS sufficient not to arm.** The
asymmetry is the rule; citing the bare would-fire count as arming evidence is the violation.

### §3 supplement — LAPSED LIVE-VS-SHADOW DIVERGENCE IS THE RULE'S MEASURED VALUE (OQ-3)

Once `criteria_lapsed` (or any live-only lifecycle rung) arms, live-vs-shadow divergence on the
affected cohort is the EXPECTED product of the rule operating — the shadow does not lapse, the
live does, and **the divergence IS the rule's measured value.** A future read reports it as the
rule's effect, never as a parity anomaly to reconcile away. Standing corollary (ruled 2026-08-25,
binding from read #3 onward): the shadow A+ arm's stop geometry (entry-bar-low) differs from the
live mandate doctrine (frozen candidate stop) BY DESIGN — the arm's mean measures ITS OWN
geometry, and any report of that mean carries the caveat plus the live-vs-shadow pair table.

## Version 2.3 — 2026-10-20 (the D90 observe-ladder detach: a V2.1 §VII.F boundary note + read caveat (d) on `$.provider`)

**RD-authored 2026-10-20 at the D90 merge (`baac5c20`, tree `bb26970b`; both director gates cleared at `c0c92de7`, released after run 196). SUPPLEMENTS v2.2; nothing else changes.** Owed by the D90 F1 ruling (branch A, detach always; RD 20261020T072525Z) and the merge clearance (RD 20261020T092235Z).

### §VII.F BOUNDARY NOTE — D90
- **What changed:** from the merge, `_step_pattern_observe`'s archive populate passes `use_ladder=False` and never reaches the Schwab market-data ladder (`swing/pipeline/runner.py:_bar_for_date`; `swing/web/ohlcv_cache.py:get_or_fetch`). Observe makes no Schwab call and writes no `schwab_api` archive row. Detect's ladder call and the web process's hook are unchanged.
- **Boundary:** the first post-detach nightly is `pipeline_runs.id` **197** (data_asof 2026-10-21; CONFIRMED 2026-10-21 by RD on the live DB mode=ro: run 197 complete 17:30:04–17:33:14 HST; observe 42,758 ms; Schwab price-history calls inside observe's window with `surface='pipeline' AND pipeline_run_id=197` = 0 against 33 outside it; provider mix yfinance 6,835 / schwab_api 0; `resolve_reads` 247). Run **196** (2026-10-20, observe 142,234 ms, 241 Schwab price-history calls inside observe, provider mix yfinance 6,919 / schwab_api 0) is the last pre-detach run and the baseline for the D90 witness; run 195 is NOT (it predates D89).
- **Measurement consequence (RD, neutral by the two-pair N-V, `tests/pipeline/test_observe_ladder_detach_neutrality.py`):** on an ordinary night the observation rows are byte-equal with and without the detach. On a CARRY night (observe running while `observation_date <= Schwab's previous business day`: a hand-launched post-midnight-ET run, or a holiday-evening run such as Thanksgiving evening 2026-11-26) an OBSERVE-ONLY ticker's row now carries `$.provider = yfinance` where it would have carried `schwab_api`; values are equal (newest-bar divergence p99 0.06%, the 12 carry dates p99 0.00%). A DETECT-POOL ticker's row may still carry `schwab_api` on a carry night, because detect's own ladder call wrote that date's row minutes earlier in the same run. **The provider on an observation row is a LABEL, not a value regime.**
- **Pre-boundary rows:** 9,474 of 337,582 observation rows (2.8%) carry `schwab_api`, on 12 carry dates (eleven in June 2026 from the hand-launched post-midnight runs 90–116, plus 2026-09-04 from the Labor-Day-evening run 170). They need nothing and are not rewritten (immutable log).

### §3 read caveat (d) — `$.provider` MIXING
Any read that conditions on, filters by, or groups by `ohlc_today_json.$.provider` states this caveat: the label mixes two mechanisms (the 12 historical carry dates; future carry nights, now detect-pool tickers only) and does NOT partition the rows by value quality. On an ordinary night "all yfinance" is TRUE BEFORE AND AFTER the detach (run 196 read it pre-detach with the ladder on), so it discriminates nothing about D90; the discriminating post-merge reads are W1 (ZERO `schwab_api_calls` with `surface='pipeline' AND pipeline_run_id=<run>` inside observe's step window, against 241 on run 196) and the observe wall against 142,234 ms. A provider-conditioned analysis of the ARCHIVE exists (orchestrator scan 2026-10-20: 4,914 of 276,350 shared rows diverge > 1% on 55 tickers; CRWD's Schwab close is one quarter of yfinance's, LILAK's 47% above; opposite signs, mechanism unread) and is registered as **D92** (range reads merge two adjustment bases; owner RD on semantics, CHARC on form, after D84). Observation rows are unaffected by D92 (observe selects the observation-date row only; the log holds zero zero-priced rows). The uniform-source alternative stays banked (owner RD; trigger: carry-date divergence > 0.5% on > 1% of pairs, or a provider-conditioned analysis of OBSERVATION rows).

## Version 2.4 — 2026-10-27 (the D84 capital soft-stop: a V2.1 §VII.F boundary note + the era-keyed re-use precondition + read caveat (e) on `decision_r_attested`)

**RD-authored 2026-10-27 (2026-10-26 evening HST) at the D84 merge (`42d0365c`, `--no-ff` of `d84-exec` tip `1ab9d871`; the nine research era pins filled docs-only at `54c5a299`; the operator's plan 6.3 witness recorded at `6994d32c`, every step PASS). Both director gates cleared at `5f64a1be` (RD executing-return gate `20261026T201443Z` + addendum `20261026T201519Z`; CHARC merge gate `20261026T201425Z`); CHARC called MAIN GREEN `20261026T222645Z` on 15,624 passed / 13 skipped / 0 failed. SUPPLEMENTS v2.3; nothing else changes.** Owed by the D84 plan-stage read (RD clearance at plan tip `6137a7b6`, item B ruled) and the O-1 ruling (ledger `1d7c2580`).

### §VII.F BOUNDARY NOTE — D84
- **What changed:** from the merge, `risk_feasibility` is a FLAG, not a gate. `bucket_for` no longer pre-skips a risk-fail name; the bucket is structural. The cohort rule moved with it: **H1 = `aplus` AND the risk layer PASSES; H4 = `aplus` AND the risk layer is FLAGGED; an EMPTY risk layer is NEITHER** (`swing/evaluation/scoring.py`: `risk_layer_passes` requires `risk_result_count >= 1`; `risk_layer_flagged` requires `risk_non_pass_count >= 1`). The pre-boundary H4 form (`watch`/`skip` with risk the only miss) was DROPPED from the matcher; it never matched a persisted row (0 exact-`{risk}` rows among 312 risk non-pass rows, runs 1–180, q6), so no history re-attributes. The derivation rule is a REAL change: `DERIVATION_RULE_HISTORY` gained `("2026-10-26.1", 30ac9063…)` (the one-line date fill at `1ab9d871`; the digest hashes the manifest only and did not move). The two live `provenance_corrections` rows keep `2026-08-26.2`; the next row carries `2026-10-26.1`. No migration; schema stays v41.
- **Boundary:** the first post-boundary nightly is `pipeline_runs.id` **200** / `evaluation_runs.id` **186** (data_asof 2026-10-26; CONFIRMED 2026-10-26 by RD on the live DB mode=ro: started 17:30:11, complete 17:33:37 HST, on main at or after `54c5a299`; 39 tickers, risk 39/39 pass, `aplus` 0 / `watch` 12 / `skip` 27). It carries ZERO risk-flagged rows, so **the boundary is quiet by observation: no `RISK FLAG` marker, no H4-eligible card, no step in the persisted counts yet.** The last pre-boundary run is **199 / 185** (2026-10-23; 36/36 risk pass; 0 / 13 / 23 / 1 excluded). Friday 2026-10-24 has no run (the task did not fire; one missed session, cause unconfirmed, not T1). `swing web` on 8080 was restarted on the merged code 17:33 HST (pid start time read). The live DB is untouched by the witness (28 trades, 14 intents, no seeded ticker; the witness ran on backup-API copies).
- **History unchanged (q6 re-run POST-merge, 2026-10-26):** 19 of 19 persisted `aplus` rows (runs 9…153) carry a `risk_feasibility` PASS row; 0 lack a risk row. So every pre-boundary `aplus` row is H1 under the new conjunct, the H1 cohort's history is byte-identical, and H4's delta on history is 0. **No `hypothesis_status_history` row was written** (plan ruling S2 = (a); the table holds its 8 rows, last 2026-06-10): the boundary's homes are the derivation-rule version string above and THIS note. The registry's five rows keep their n and criteria.
- **The marker IS the label.** On every surface (latch card, dashboard near-trigger rows, `/watchlist` and its expansion, the briefing) the risk flag renders as the ASCII marker `RISK FLAG` with no sizing number; a card's lead paragraph is CONDITIONAL on card state (determinable rung = "RISK FLAG - 0 SHARES AT THE BUDGET" with the stated zero; band card = "PREPARED ORDER WITHHELD" + the stated zero + the D84 affordance and NO marker, because its risk layer PASSES; control = `BUY n` with ACCEPT/DECLINE). A fill on a risk-flagged A+ prefills **`Capital-blocked: smaller-position test (aplus); failed: risk_feasibility`** and never the H1 label (R-T4.5 / R-T4.6; witness step 3). The marker renders for ANY bucket whose risk layer is flagged, so a risk-fail WATCH name is not silent.
- **H4 is an OPERATOR-ASSERTED cohort (declared limitation, plan 0.3; register D96).** Every H4 fill is operator-typed text with no `AcceptedLatchOrder`, so tier-2 provenance cannot reach it. A mislabel's remedy is the Demand-C correction surface (reachable from the boundary; R-T4.6). Re-open trigger: F1-B or D94 (c). **Amendment 3 is DISCHARGED** (CHARC `20261027T033628Z`): the stub built the production `EntryAutoFillResult(kind="populated")` and replaced ONLY the Trader call, so every line from the resolver's return to the rendered input was production code (7 shares beside the stated zero, operator paste). What it cannot prove is the resolver's REAL return on a flagged ticker (the synthetic-fixture-vs-production-emitter class); that is a WATCH, closed at the first real auto-filled entry on a flagged ticker, and it is my witness item below.
- **The watch pool widened too.** Removing the pre-skip routes a risk-fail name with a structural near-miss into `watch`, not only passes into `aplus`. Cell 2's F3 simulation over every persisted criteria row (`bucket_for` reproduces 14,787 of 14,789 persisted buckets): **30 rows / 12 tickers, all in runs 1–112, would newly have qualified**; none is rewritten (immutable). H2's exact-set matcher excludes risk-fail by construction; H5 (broad-watch) gains risk-fail near-misses FORWARD only. The per-run persisted `aplus_count` / `watch_count` / `skip_count` STEP at the boundary when a flagged name next appears (CHARC A1; no reader gates on them). The series 183–186 reads 0/8/24, 0/10/28, 0/13/23, 0/12/27: no step yet.
- **"aplus-origin" now means STRUCTURALLY A+** (`swing/evaluation/pe_origin.py` `PROVABLE_APLUS_PE_PREDICATE`, item B1): from the boundary the pattern-outcome cohorts, the active-learning queue and the review-form cohort admit risk-flagged A+ names and no longer imply "sizable at the floor". History unchanged; no test (the risk layer never reaches the predicate). The T9 pattern reads compare across the boundary only with this stated.
- **The Finviz widening is NOT in D84.** It is the operator's config edit the night after (proposal §4, stage 1) and gets its OWN dated note (v2.5: the three filter changes, the first widened `finviz_api_calls.call_id` + `signature_hash`, the first widened run ids). The proposal's two "five `hypothesis_status_history` rows" sentences are SUPERSEDED by S2 = (a) above and were replaced in the proposal the same day.

### §4 precondition — THE ERA-KEYED RE-USE RULE FOR THE DORMANT RESEARCH HARNESSES (binding; adds to the v2.2 "hits 4/5" precondition)
A comparison that crosses the D84 boundary is **era-keyed on the persisted row's evaluation run date, in BOTH directions**, before any number from it is quoted:
1. **Mirror direction (the nine pins):** the research mirrors of `bucket_for` (`aplus_sensitivity/sweep.py` `_bucket_for_substituted`; `aplus_v2_ohlcv_evaluator`; `minervini_exemplar_recall/screen_eval.py`; `earnings_proximity/recompute_binding_prod_gated.py`; `finviz_pool_analysis/aggregator.py`) are pinned to the PRE-D84 gate (risk hard filter retained) and read a post-boundary risk-flagged A+ as a divergence from production. **Re-align before any re-use.**
2. **Reverse direction (O-1):** a PRE-boundary row whose risk failed was persisted `skip` by the pre-skip; CURRENT `evaluate_one` recomputes it to its structural bucket, so the mismatch is an era divergence BY CONSTRUCTION, never a surrogate condition and never a parity failure (`context_builder.py` `classify_candidate_tier`, the O-1 clause). The V2 tier-2 lane fills with era divergence from the boundary; tier 1 is unaffected.
3. **The four harnesses and their mechanism:** (a) `aplus_v2_ohlcv_evaluator` — tier 2 over-assigned post-boundary, era-divergent pre-boundary; (b) `research/parity` (closed H5) — one `evaluation_run_id` per comparison, so a pre-boundary run id now disagrees on its risk-fail rows; (c) `minervini_exemplar_recall` — the H1 bucket follows current `evaluate_one` (structural) while `first_rejecting_gate` follows the pre-D84 mirror, so the two no longer agree on a risk-fail name by design; (d) the `earnings_proximity` diagnostic — its capital-multiplier probe of the operator hypothesis "low capital binds `risk_feasibility`" is UNREACHABLE under post-D84 production (risk never binds the bucket); re-run it against the pre-D84 mirror, or restate the hypothesis as the risk FLAG's incidence against capital (post-boundary rows carry the persisted risk row), never as bucket binding.
4. **The aggregator's drift WARNING fires BY DESIGN** on a post-boundary risk-flagged A+ (`aggregator.py` `consistency_warnings`: "bucket=aplus but pre-D84 mirror blocker=risk_feasibility … expected for a post-D84 risk-flagged A+"). It is the era divergence surfacing, not a defect; a read that counts those warnings as failures is wrong.

### §3 read caveat (e) — `decision_r_attested` MIXES TWO CARD KINDS
From the boundary the parity ledger's `decision_r_attested` (`swing/latches/classification.py`) holds BOTH H4 attestations (risk-FAIL cards: `acted_manually` + broker order id, witness step 2) AND band-card attestations (risk PASSES; limit-basis sizing is zero; CHARC amendment 1, witness step 6). **Partition by the fire candidate's persisted risk layer at read time, never by the bucket** (both are `aplus`). A declaration on a LIVE card now reaches the correction affordance with all three answers (W-1, registered **D99**, a `swing/web` rider, CHARC `20261027T033628Z`): until it lands, a mid-window `was_away` on an armed card is testimony about a window that had not closed and scores at terminal as attested-away, so a read of `attested_away_r` partitions ARMED-at-attest rows from terminal ones.

### RD reads owed on this boundary (standing, until each is paid)
- **The first risk-flagged A+ that fires:** read its card against the ruled marker and lead paragraph for its state, its fill's prefilled H4 label and the limitation text, and the ledger row's attestation kind, BEFORE any other read quotes it. If it is auto-filled, it also closes amendment 3's live-emitter watch (record in the exec ledger; report to CHARC).
- **The November read (#5):** `degenerate_risk` and `invalid_ohlc` on both sides of the boundary; the count series step, if any; every number era-keyed per §4 above.
- **The Finviz widening's own note (v2.5)** the day the operator makes the config edit.

## Version 2.5 — 2026-10-28 (the Finviz screen widening, stage 1: the epoch boundary note + the run 201/202 detection HOLE)

**RD-authored 2026-10-28 evening HST, after the first widened evaluation ran. SUPPLEMENTS v2.4; nothing else changes.** Owed by the widening rider (`docs/rd-proposal-soft-stop-arc-screen-widening-rider.md` §4, "the committed artifact is a NOTE, never the query") and by v2.4's last standing read. Every number below was read at my seat on the live DB mode=ro and `~/swing-data/logs/pipeline.log`.

### The boundary
- **What changed (user-config `screen_query`, operator edit 2026-10-26 evening HST; backup `~/swing-data/user-config.toml.pre-widening-2026-10-26.bak`):** `sh_price_5to100` -> `sh_price_o5` and `ta_highlow52w_b0to10h` -> `ta_highlow52w_b0to25h`. The third filter in the rider, `ta_perf_13w30o` -> `ta_perf_13w10o`, is **stage 2 and NOT applied**: the live query still carries `ta_perf_13w30o` (call 157). `sh_avgvol_o1000`, `ta_sma20_sa50`, `ta_sma50_pa` unchanged. The tracked lever landed the same night: `detect_watch_pool_cap = 15` (`9a8eeb09`, `swing.config.toml` [pipeline]).
- **First widened fetch:** `finviz_api_calls.call_id` **156** (2026-10-27 17:30 HST, 135 rows; the pre-widening call 155 the night before returned 45). **Its `signature_hash` is `ebeb5fc99c79c39108fb800f9a5dc53a8b0c8556f370d2c5f40c4a0453efb463`, IDENTICAL to every call since 46, pre and post.** The rider's citation of "the first widened `signature_hash`" was WRONG about the instrument: `compute_signature_hash` (`swing/integrations/finviz_api.py`) fingerprints the COLUMN SET only, by design, and the column set did not move. **The DB-readable boundary is the `screen_query` TEXT at call 156** (`sh_price_o5` + `ta_highlow52w_b0to25h` first appear there); a reader partitioning fetches by hash will see no boundary at all.
- **First widened EVALUATION is `pipeline_runs.id` 202 / `evaluation_runs.id` 188 (data_asof 2026-10-28), NOT 201/187.** `select_csv` (`swing/pipeline/finviz_select.py`) takes the newest filename-date in the inbox, so evaluation run N consumes the CSV fetched the PREVIOUS nightly: run 201/187 (10-27) evaluated `finviz27Oct2026.csv` (45 rows, call 155, pre-widening: 0 / 12 / 32 / 1 excluded); run 202/188 (10-28, 17:30:05-17:39:08 HST, 9 min against 3 for 201) evaluated `finviz28Oct2026.csv` (call 156) at **134 candidates: `aplus` 0 / `watch` 20 / `skip` 114 / excluded 1.** Stage 1 took the screen from 45 to 135 rows (3.0x, the rider's "about 3x") and the watch pool from 12 to 20; no A+ fire. Call 157 (10-28, 136 rows) feeds run 203/189.
- **Rates against the widened population (artifact `exports/research/health/latest.json`, 2026-10-29T03:39Z, overall GREEN):** `invalid_ohlc` 71 of 1597 signals = 4.45% (green; yellow above 5%, red above 10%); `insufficient_forward_depth` 1.2%; `missing_observations` 0.4%; 0 post-baseline non-finite OHLC of 384,925; 0 coverage gaps; run 188: 0 actionable null-pivot, 0 error-bucket. These are the stage-1 baselines the two-week read compares against before stage 2 (perf 10%) is pulled.

### THE DETECTION HOLE — runs 201 and 202 wrote ZERO `pattern_detection_events` (199: 65, 200: 60)
- **Mechanism (RD finding 2026-10-28, CHARC-confirmed `20261029T020502Z`):** the dormant Lever 1 sorts the watch pool by `candidates.rs_rank` before truncating to the cap (`swing/pipeline/runner.py`, "lowest rs_rank first"). `rs_rank` is NULL on EVERY watch row of every recent run (`rs_method = fallback_spy`; run 188: 20 of 20), so the sort raises `'<' not supported between instances of 'NoneType' and 'NoneType'` (pipeline.log 10476 for run 201, 10595 for run 202; 48 and 52 ms). Both runs are stamped `complete`, `evaluation_status = ok`, with NO `pattern_detect` entry in `warnings_json` (the best-effort step's raise path is log-only: gotcha #27's third face, register **D100**); the research-health monitor carries a cumulative `detection_count` (7985) and no per-run count, so a dead detect reads GREEN (**D101**). A second defect rides the same lines: `rs_rank` is a 0-99 percentile with 99 STRONGEST (`swing/evaluation/rs.py`), so the ascending keep was INVERTED from the day the lever was written (2026-06-04); it never ran before the cap landed. The fixture plants `rs_rank = 85`, which is why `9a8eeb09`'s green suite (15,625 passed) proved nothing about the live shape: the synthetic-fixture-vs-live-shape class, met at a config edit.
- **Consequence for the series:** `pattern_observe` RAN both nights (44.8 s / 130.6 s), so the forward walk of every prior detection continued; what is missing is NEW detections for the two sessions, i.e. **the first widened evaluation has NO pattern-detection read.** The hole is open at the time of writing and grows one night per nightly until the on-disk cap is `None` or the ranked fix merges. The operator was away before the 10-28 run; the orchestrator seat was down from 02:00Z and back at 04:25Z 10-29 with CHARC's ruling as its dispatch. **The hole's CLOSE (the first run with detect alive over the widened pool) is recorded by a v2.5 addendum when the fix merges, not here; no backfill is asked for by my seat.**
- **The ruled fix (CHARC; RD CC, no dissent, `20261029T020601Z`):** safe floor `detect_watch_pool_cap = None` committed FIRST (gate: `tests/pipeline/test_pattern_pool_dormant_levers.py` + `tests/test_config*.py`); then the rank key `(excess is None, -(excess or 0.0), ticker)` on `candidates.rs_return_12w_vs_spy` DESC (non-null on 134 of 134 run-188 rows, 107/107 universe rows and 3080/3086 fallback rows all-time; None LAST; ticker tiebreak), the #27 cap-audit row carrying `rank_key` + `dropped_tickers`, RED discriminators built from the live NULL shape; the operator restores 15 after the merge. **Read rule from the boundary:** the pattern-outcome T9 reads over watch-origin detections are comparable across the widening ONLY from the hole's close, and the kept-15 population after the fix is "strongest 12-week excess vs SPY among watch", which is NOT what the inverted lever would have kept had it ever run.

### RD reads owed on this boundary (standing)
- **The hole's close: PAID 2026-10-29 (addendum below, run 203 / eval 189).** The cap-audit half of this read is RETIRED: the cap stays unset by RD ruling 2026-10-29 (operator-agreed; `be5464a3`), so no #27 cap-audit row exists to read until a cap is ever set from a measured cost.
- **The two-week stage-1 read (from 2026-10-28): PAID 2026-11-11, addendum 2 below.** As pre-stated: observe wall (pattern_observe seconds per night: 44.8 s pre, 130.6 s on the first widened run), the invalid_ohlc / forward-depth / missing rates above, the watch-pool size series (12, 12, 12, 20, 22), the detect wall (59.2 s on 203, the first live reading over a widened pool), the A+ fire count. Stage 2 (perf 10%) is proposed only after this read.
- v2.4's standing reads (first risk-flagged A+ fire; November #5 both sides of the D84 boundary) are unchanged.

### v2.5 ADDENDUM — 2026-10-29: THE HOLE CLOSED AT RUN 203 / EVAL 189 (the first uncapped nightly on the ranked-fix code)

**RD-authored 2026-10-29 evening HST; every number read on the live DB mode=ro the same evening. Supplements v2.5; nothing above changes.**

- **The run:** `pipeline_runs.id` **203** (2026-10-29 17:30:06 to 17:35:38 HST, 5.5 min; `complete`), `evaluation_runs.id` **189** (data_asof 2026-10-29, action session 2026-10-30), evaluating `finviz29Oct2026.csv` from call 157 (136 rows): **136 candidates, `aplus` 0 / `watch` 22 / `skip` 113 / excluded 1 / error 0.** Code: `c84f21cd` (the ranked fix, merged) with `detect_watch_pool_cap` UNSET (safe floor `fbcd4dcf`; the operator did not restore 15, RD ruling 2026-10-29 `be5464a3`). Every one of the 22 watch rows is `rs_method = fallback_spy` with `rs_rank` NULL, the exact shape that killed runs 201 and 202; `rs_return_12w_vs_spy` is non-null on all 22 so the new rank key had no `None` to place last.
- **Detections:** `pattern_detection_events` with `pipeline_run_id = 203`: **110 rows on 22 distinct tickers, 22 per class across all five classes** (`cup_with_handle`, `double_bottom_w`, `flat_base`, `high_tight_flag`, `vcp`), `detection_date` 2026-10-30. **The detected set equals the watch set exactly** (A, ABSI, AMPL, ARX, CRWD, CVI, ESTC, FIVN, FTRE, GO, GTLB, HTFL, ILMN, RBRK, RNG, SG, SHOP, SPT, STLN, TEAM, VEEV, ZETA): uncapped means the whole watch pool, as before the lever. Series by run (rows / tickers): 198: 50/10, 199: 65/13, 200: 60/12, 201: 0/0, 202: 0/0, **203: 110/22.** The hole is exactly two sessions (data_asof 10-27 and 10-28); the first widened evaluation (202/188) has no detection read and none is backfilled.
- **Walls (`pipeline_step_timings`):** `pattern_detect` **59,223 ms** on 22 names (2.7 s per name; 199: 24,812 on 13, 200: 24,105 on 12, 201: 48, 202: 52 — the two dead nights). `pattern_observe` **67,642 ms** (201: 44,839; 202: 130,601; the first widened night's 130.6 s did not repeat). Both are far under the 1,800 s re-open trigger; the two-week read carries both series.
- **Audit shape:** NO `pattern_detect` cap-audit entry in `warnings_json` for run 203, which is the correct emission with the cap unset (the #27 row is written only when a cap truncates the pool). The 15 `pattern_detect` "exemplar bars unavailable" entries (SNAP, AMD x2, TGT x2, NVDA, COST, MSFT, NFLX, BLNK, NIO, PLTR, AAPL, TWLO, CRWD; gotcha #28, pre-existing and identical on run 200) are BACK after being absent on 201 and 202: their absence on the dead nights was a second visible symptom of the raise (detect never reached the template stage), and their return is independent evidence the step ran to completion. The 205 `pattern_observe` "no bar for observation_date" entries (all CNTA) match run 200 exactly; pre-existing, not widening-related.
- **Read rule from the close:** pattern-outcome T9 reads over watch-origin detections are comparable across the widening from run 203 forward, over the whole watch pool, uncapped, with no RS selection applied: the same population rule as before the lever, over the stage-1 screen. D100 (the raise path is log-only) and D101 (no per-run detection count in research_health) stay open on CHARC's register; neither is closed by this run having worked.

### v2.5 ADDENDUM 2 — 2026-11-11: THE STAGE-1 READ IS PAID, AND THE NEAR-HIGH FILTER DOES NOT BIND

**RD-authored 2026-11-11 with monthly read #5 (`research/studies/2026-11-11-monthly-read-5/`, section 2). Supplements v2.5; the boundary facts above stand.**

- **The two-week stage-1 read is PAID** over evals 188..197 (ten widened nightlies). Cost does not bind: observe 51..83 s outside the first night against the 1,800 s trigger; detect about 2.5 s per watch name; no monitor rate stepped (`invalid_ohlc` 71 flat; `degenerate_risk` 30 -> 35, all after run 203). The cap stays unset.
- **The query text in the boundary note is literally what ran, but `ta_highlow52w_b0to25h` does not bind at 25%.** On the widened rows the evaluator's own TT7 distance reads <= 10%: 560, 10..25%: 202, 25..40%: 52, > 40% or `na`: 166; 219 of 980 rows do not pass TT7 against 8 of 446 on evals 176..187. Archive spot-checks show real 252-bar highs (WING 284.66, EPAM 221.40, ZS 331.29, DOCS 63.99). Most likely the token is not a value Finviz honors and the filter is ignored. **CONFIRMED 2026-11-11 by direct read-only calls on the operator's go: the live token returns the unfiltered count (74 = 74); of the within-N% presets only `b0to10h` and `b0to5h` bind; no clean 25% token exists (study section 6).** **So stage 1 as applied was "price cap lifted + no near-high filter".** A reader partitioning the widened population treats the 52-week-high dimension as UNFILTERED at the screen from call 156, with TT7 (not an allowed miss) doing the whole check at the gate; no bucket was wrong.
- **Class yields, for any later read that conditions on admission:** old-screen rows 26.4% watch, price-cap-lifted rows 26.7% watch (41% risk-flagged), more-than-10%-off-high rows 6.7% watch. Risk non-pass rows: 122 on evals 188..197 (108 `skip`, 14 `watch`, 0 `aplus`), zero on 186..187: the D84 flag is populated from the widening, not from the D84 merge night.
- **Stage 2 is RECOMMENDED** (perf 13w 30% -> 10%) with the near-high filter settled in the same edit; it gets its own boundary note (v2.6) on the first run that evaluates the new CSV. Until the operator edits the query nothing changes.

## Version 2.6 — 2026-11-14 (the Finviz screen widening, stage 2: the epoch boundary note; and THE H2 READ RULE, owed at the SG merge)

**RD-authored 2026-11-14 afternoon HST on the operator's go. SUPPLEMENTS v2.5; nothing else changes.** Both halves were owed earlier (the boundary note on the 11-12 nightly, the read rule at the SG merge `ce7a61a7`) and are paid late: this seat sat idle across the 11-11..11-13 nightlies. Every number below was read at my seat on the live DB mode=ro (schema 42), `pipeline_step_timings`, the SXC price archive and `exports/research/health/latest.json` (2026-11-14T03:34Z).

### The stage-2 boundary
- **What changed (user-config `screen_query`, applied 2026-11-11 ~08:30 HST on the operator's word; backup `~/swing-data/user-config.toml.pre-stage2-2026-11-11.bak`):** `ta_perf_13w30o` -> `ta_perf_13w10o`, and the non-binding `ta_highlow52w_b0to25h` REMOVED (v2.5 addendum 2). The live filter set is `sh_avgvol_o1000, sh_price_o5, ta_perf_13w10o, ta_sma20_sa50, ta_sma50_pa`: no near-high filter at the screen, TT7 doing that check at the gate.
- **First stage-2 fetch:** `finviz_api_calls.call_id` **167** (2026-11-11 17:30 HST, **287 rows**; call 166 the night before returned 83 on the old text). Calls 168 and 169: 270 and 311 rows. `signature_hash` is unchanged (`ebeb5fc9...`, the column set), so as in v2.5 **the DB-readable boundary is the `screen_query` TEXT at call 167**.
- **First stage-2 EVALUATION is `pipeline_runs.id` 213 / `evaluation_runs.id` 199** (data_asof 2026-11-12, action session 2026-11-13), evaluating `finviz12Nov2026.csv` from call 167: **287 candidates, `aplus` 1 / `watch` 33 / `skip` 252 / excluded 1 / error 0.** Run 212/198 (11-11) still evaluated the old-screen CSV (83 rows, 0 / 11 / 71 / 1). Run 214/200 (11-13): 270 candidates, 0 / 39 / 230 / 1. The screen went 83 -> 287 rows (3.5x) and the watch pool 11 -> 33 -> 39.
- **A new shape in the watch pool:** `rs_rank` is non-null on 10 of 33 watch rows on eval 199 and 13 of 39 on eval 200. Through stage 1 it was NULL on every watch row (`fallback_spy`). Stage 2 admits RS-universe members; `rs_return_12w_vs_spy` stays non-null on all of them, so the ranked key (unused, cap unset) has no `None` to place.
- **Detections (`pattern_detection_events` rows / tickers by run):** 211: 55/11, 212: 55/11, **213: 170/34, 214: 195/39.** The detect pool equals aplus + watch each night (uncapped). D101's check #8 read GREEN on run 213 (170 over a pool of 34).
- **Walls (`pipeline_step_timings`, ms):**

| run | rows | `evaluate` | `pattern_detect` | `pattern_observe` | all steps |
|---|---|---|---|---|---|
| stage-1 range, 203..212 | 65..136 | 71,106..150,960 | 20,811..66,033 | 50,910..83,441 | 204,672..364,872 |
| 213 | 287 | 127,901 | 46,438 | 66,588 | 308,339 |
| 214 | 270 | 99,531 | 61,445 | 59,830 | 293,722 |

  **Cost does not bind.** Every stage-2 wall sits INSIDE the stage-1 range; the pre-stated 8 to 10 minute estimate was wrong (about 5 minutes end to end). Detect is 1.4 to 1.6 s per name on 34 and 39 names. Nothing is near the 1,800 s re-open trigger. **`detect_watch_pool_cap` stays UNSET.** The `ta_highlow52w_b0to10h` fallback is not needed.
- **Monitor rates on the first stage-2 artifact (overall GREEN):** `invalid_ohlc` 71 of 1838 signals = 3.86% (71 flat since stage 1); `insufficient_forward_depth` 0.3%; `missing_observations` 2.5% (46; it was 0.4% at the stage-1 boundary, so the two-week read looks at it); 0 post-baseline non-finite OHLC of 462,644; 0 coverage gaps; run 200: 0 actionable null-pivot, 0 error-bucket.

### The first A+ fire since 2026-09-02: SXC, eval 199, and it is STAGE-2-ADMITTED
- `candidates.id` **16595** (SXC, Coking Coal), eval 199, action session 2026-11-13: all 18 criteria pass or `na` (TT8 `na`, fallback excess +15.29% vs SPY 12w; TT7 -5.0% from the 52-week high; risk_feasibility PASS, so this is NOT the risk-flagged A+ fire v2.4 still waits for). Recommendation 329: buy-stop 11.60, 15 sh, 35.85 risk.
- **Admission class:** 13-week performance about +14.0% at the 11-12 close (65-bar return on the archive), i.e. between 10 and 30 percent. The old screen (`ta_perf_13w30o`) would not have returned it. It is the first A+ row of the stage-2-only class.
- **It did not trigger and no trade exists.** The 11-13 bar's high was 10.77 against the 11.60 pivot. On eval 200 it is back on `watch` (two misses: `ma_short_rising`, `tightness`). Trades table: no row after 29.
- One fire is one fire. It carries no expectancy reading; it is recorded because any later A+ read must partition by admission class from call 167.

### RD reads owed on this boundary (standing)
- **The two-week stage-2 read, from 2026-11-12, due about 2026-11-26:** one-miss rows per night and their miss criterion; A+ fires; H2 and H4 fires and whether each name is stage-2-admitted (13-week performance between 10 and 30 percent); the cost series above; `missing_observations`. **NOT expectancy:** the widened eras are unreadable before about mid-December.
- v2.4's and v2.5's standing reads are unchanged (the first risk-flagged A+ fire; read #6 in December is the QUARTERLY + T10).

### THE H2 READ RULE (binding on every H2 decision read from the SG merge `ce7a61a7`, schema 42)

**Why:** from this merge an H2 trade's cohort keys can reach `trades` by three different routes (the form's default night, a night the operator named, a kind-2 correction), and they do not carry the same evidence. A read that pools them reports one n for three populations.

**Every H2 decision read splits n into FIVE lines, classified in this order (first match wins), and reports all five:**
1. **KIND-2 OR KIND-3 CORRECTED.** The trade has a `provenance_corrections` row of kind `watch_fire_relabel` OR `watch_fire_fill_unset` (both tier `last_fire`). The fire night was DERIVED by the service, and the operator's cited id only confirms it: for kind 2 the ticker's last narrow-rule fire among its five newest rows at or before the fill; for kind 3 (D108 package B, v2.9 below) the last narrow-rule fire on a watch row among the five newest complete runs at or before the entry date.
2. **LAST-WORD ENTRY.** `trades.candidate_id` belongs to the last complete evaluation at or before the entry fill: the form's default night, nothing named.
3. **NAMED BY THE OPERATOR ON THAT SUBMISSION (form or CLI), STRICTLY EARLIER NIGHT.** `trades.candidate_id` belongs to an evaluation strictly earlier than the last-word one, with no kind-2 row. From D108 package A (merge `5809ec8a`) the entry is judged against the last complete run at or before its ENTRY DATE, never the latest run at typing time, and a strictly earlier night is reached by naming it on that submission: on the entry form's chooser or with `--decision-candidate`, either an older offered night on the watch or aplus arm, or the offered fire on the resting arm (the last word is skip or absent; the fire is never the default). The label is the server's for that night; the choice of night is the operator's. The row is placed by its facts, not by how the night travelled: an untouched default is NOT a named night and reads on line 2, and the one row that lands here with nothing named is the same-arm race of the D108 plan's limitation 13 (v2.8 below).
4. **AFTER-FILL RESIDUAL (the LQDA class).** `trades.candidate_id` belongs to an evaluation after the fill session.
5. **UNANCHORED.** `trades.candidate_id` is NULL. Counted in none of the four above and in no expectancy; reported as a count.

**Sensitivity, mandatory:** every H2 statistic is reported a second time EXCLUDING line 3. Line 3 is the only line where a human chose the evidence night; if a conclusion changes when it is dropped, the conclusion is not made.

**The five-row window:** a fill more than five of the ticker's candidate rows after its fire is NOT an H2 fire and kind 2 refuses it. A resting hyp-rec order older than about a week of briefings stops counting; the operator was told (2026-11-11).

**Reach and gates:** kind 2 reaches H2 only (H4 is aplus-only since D84) and only a trade ALREADY `hypothesis_test_by_design` (my intent gate, enforced in SQL by 0042). Kind 2 does not move the review form's outcome distribution: that cohort is filtered to provable A+ (`review_form.py`), and only an operator-named aplus night does.

**Origin note:** SG (trade 29) is the first H2 row of origin `pipeline_watch_manual`; trades 14, 21, 22, 26 are all `pipeline_watch_hyp_recs`. Kind 2 moves the label and the anchor and NEVER the origin, so an H2 read that conditions on origin sees SG in a class of its own.

**Live state at the rule's landing (2026-11-14):** five trades carry the H2 label (14 BULZ, 21 LQDA, 22 ORKA, 26 NRIX, 29 SG). The programme tally is 4 of 10: it counts CLOSED trades and SG is open. Line 1: SG (correction 3, candidate 15901, eval 193, rule `2026-11-12.1`; the pre-image anchor 15980 / eval 194 is in the row's `pre_value_json`). Line 4: LQDA. Line 5: 0 of 5. The classifier and its test are banked to the first H2 reader change (CHARC, 2026-11-11); until then the split is done by hand at the read.

**What still makes line 5 rows (the entry-refusal rule, RD 2026-11-11/12, block-quoted in `docs/superpowers/plans/2026-11-11-sg-label-correction.ledger.md`):** an entry whose anchor the identity authority refuses is WRITTEN with honest-unset keys (`manual_off_pipeline`, NULL label, NULL candidate). A guard may refuse the ENTRY only over a value the operator explicitly asserted on that submission and the write would use (the fill-origin claim; a named decision night on a non-latched entry). A guard may also refuse the entry when a PREMISE THE FORM WAS BUILT ON (the entry date, the arm) no longer holds at the write, because no posted value then means what the operator saw; it must hand back the form built for the premise that does hold. Ordinary path only: a latched entry is logged, never refused. **The relabel instrument for a line-5 row (from D108 package B, merge `a1339061`, schema 43):** correction kind 3, `watch_fire_fill_unset`, admits an UNSET trade (`manual_off_pipeline`, NULL label, NULL candidate) that is already `hypothesis_test_by_design` and whose bounded fire is a watch row; the corrected row moves to line 1. Nothing wider: an unset trade whose last fire in the bound is an aplus row, or that has no fire among the five newest complete runs at or before its entry date, or whose intent is not by-design, has no instrument and stays line 5.

## Version 2.7 — 2026-12-02 (the two-week stage-2 read, PAID late; SN, trade 30; the resting hyp-rec order convention)

**Paid late.** The read was due about 2026-11-26. This seat sat idle from 2026-11-14 to 2026-12-02 and paid it on the operator's "go" on 12-02. Everything below was read on the live database, plain sqlite3 `mode=ro`, schema 42, on 2026-12-02 before that night's run.

### The two-week stage-2 read (evaluations 199..212, pipeline runs 213..226, data sessions 2026-11-12 .. 2026-12-01)

- **Window:** 14 runs, all complete, over 13 market sessions. Evaluations 208 and 209 both carry `data_asof_date` 2026-11-25: the Thanksgiving-night run re-read the same session. Its detections were 5 over 1 name against a watch count of 15, which is the idempotent re-detection of a session already detected, not a gap (the monitor reads 0 coverage gaps).
- **A+ fires: 1.** SXC, evaluation 199 (version 2.6). None on 200..212.
- **H2 fires (watch, the sole `fail` is `proximity_20ma`): 2 rows, 2 names.** CDW on 199 (candidate 16506) and SN on 211 (candidate 19640). **H4 fires (sole `fail` `risk_feasibility`): 0.**
- **Stage-2 admission of the fires.** 13-week performance measured by me on the price archive, close over the close 63 bars earlier at the row's `data_asof_date`: SXC about +14.0% (65 bars, version 2.6), CDW +23.9%, SN +22.4%. All three sit between 10 and 30 percent. **Every fire in the window is a name stage 1 (perf 30%) would not have shown.** That is a count of three, not a rate.
- **Watch pool by band (same measure, distinct names over the window):** 74 between 10 and 30 percent, 36 at 30 percent or more, 21 under 10 percent, 1 unmeasured. The under-10 names are my 63-bar figure disagreeing with Finviz's quarter figure at the fetch, plus carried names; I did not split them.
- **One-miss rows (watch, exactly one `fail`; `na` is not a fail): 76 over the 14 runs,** per night 4, 3, 11, 12, 10, 6, 5, 4, 4, 0, 0, 2, 7, 8. By criterion: `tightness` 59, `adr` 12, `vcp_volume_contraction` 3, `proximity_20ma` 2.
- **Population:** Finviz rows per fetch 193..330 (calls 167..182; call 178 `skipped_manual_override`, the holiday re-read). Watch per night 33, 39, 44, 50, 29, 29, 19, 12, 14, 16, 15, 20, 30, 31.
- **Cost (`pipeline_step_timings`, ms, runs 213..226):** all steps 94,321..365,910 (stage-1 range 204,672..364,872; the re-open trigger is 1,800 s). `evaluate` 27,584..208,988: runs 217, 218 and 219 read 151,960 / 163,033 / 208,988, above the stage-1 high of 150,960, on only 236 / 267 / 211 candidates, so the population does not explain it and the cause is NOT investigated. `pattern_detect` 7,989..74,678 (stage-1 high 66,033). `pattern_observe` 9,122..73,905 (stage-1 high 83,441). **Cost does not bind. `detect_watch_pool_cap` stays UNSET.**
- **Monitor (artifact 2026-12-02T03:33Z, overall GREEN, 2,133 unique signals):** `invalid_ohlc` 71 = 3.33% (71 flat since stage 1); `missing_observations` 39 = 1.8% (46 = 2.5% at the stage-2 boundary: it receded, so the step was late-arriving observations and no action follows); `insufficient_forward_depth` 22 = 1.0% (0.3% at the boundary; young signals without forward bars, watched at the next read); 0 post-baseline non-finite OHLC of 535,227; 0 coverage gaps.
- **Verdict:** stage 2 stays. **This is NOT an expectancy read:** the widened eras are unreadable before about mid-December, and read #6 (QUARTERLY + T10) carries that.

### SN, trade 30 (the sixth trade carrying the H2 label; open)

- **The row:** entry 2026-12-02 at 240.47, 2 shares, stop 202.50, origin `pipeline_watch_manual`, candidate 19640 (evaluation 211, data 11-30), label 'Near-A+ defensible: extension test (watch); failed: proximity_20ma'. Recorded with intent `standard`; the operator stated on 12-02 that it is an H2 test, and the intent was set to `hypothesis_test_by_design` the same day through `swing trade backfill-intent --trade-id 30` (the product's own writer; read back).
- **The nights:** evaluation 210 fails `proximity_20ma` and `tightness`; **211 fails `proximity_20ma` only (the fire; pivot 238.99)**; 212 (data 12-01, the last complete night at the fill) fails `proximity_20ma`, `risk_feasibility` (0 shares) and `vcp_volume_contraction`.
- **Read-rule line: 3** (operator-named, strictly earlier night). The operator's account, 12-02: the order was placed on 12-01 before that night's run, while 211 was the last word, and filled on 12-02 through 211's pivot. The account is accepted for MEMBERSHIP (the convention below). It does not move the line: the classifier reads the anchored night against the last complete night at the fill, the fill is `operator_typed`, and a hyp-rec order leaves no placement record. SN is in every H2 statistic and out of the mandatory sensitivity read.
- **Sizing deviation (the operator concurs, 12-02):** the budget is 37.50 (0.5% of the 7,500 floor). At the fire's geometry (238.99 to 202.50) the risk is 36.49 a share, one share. At the fill (240.47) it is 37.97 a share, zero shares. Two shares carry 75.94, twice the budget. Unexplained and not run down: the recommendation rows for evaluations 210 and 211 show SN at entry 237.69 with 0 shares while `risk_feasibility` passed on 211.
- **The order, the operator's narrative (12-02):** when he placed it on 12-01 the price was already slightly above 240.00, above the calculated buy-stop of about 238.70, so thinkorswim refused a buy-stop there and the order's trigger sits above the calculated one. His hindsight: the stop had already fired, so a limit buy was the fitting order. This explains an order stop value that differs from the calculated one; it changes no line and no membership.
- **Tally:** 4 of 10 CLOSED, unchanged. Six trades carry the label (14, 21, 22, 26, 29 SG open, 30 SN open).

### The resting hyp-rec order convention (RD, 2026-12-02; confirmed as a rule by the operator the same day: "Yes, I want that as a rule.")

Hyp-recs are not latched, so an order placed on a fire can fill after the fire has lapsed. From 2026-12-02:

1. **Membership.** A fill belongs to the fire it was placed on when the order was placed while that fire's night was the last word, the fill comes through that night's pivot, and the fill is inside the five-row window. A later night on which the name no longer fires does not remove it.
2. **No discretionary cancel.** A resting hyp-rec order is NEVER cancelled because of a later night's evaluation. It ends by price (the stop geometry is invalidated) or by leaving the five-row window. Cancelling on a worse later night and keeping on a better one selects the cohort on information from after the fire.
3. **The line does not change.** Such a trade is anchored to its fire night on the entry form (D102) and reads on line 3 whenever a newer complete night exists at the fill. Placement time is the operator's account, not evidence.
4. **Banked, not built (n = 1):** the broker's order-entered time would prove placement and could split line 3 into proven-placement and chosen-after rows. It is proposed only if line 3 fills up.

### The H2 management rule (RD recommendation, adopted by the operator 2026-12-02: "Lets use it as a rule per your recommendation.")

**Applies to every trade carrying the H2 label, from 2026-12-02 (SG, trade 29, and SN, trade 30, are the first two under it).**

1. **Below +2R** (best open gain so far, the daily-management row's `open_MFE_R_to_date`): the stop is NOT trailed to a moving average. The exits are the initial stop, and the stop moved to entry once the gain reaches +1R (the `breakeven` advisory, `breakeven_r_trigger = 1.0`).
2. **A daily close below the 20MA is NOT an exit below +2R.** It is logged and ignored. The `exit_below_20ma` and `trail_20ma` advisories will still show on the dashboard; for an H2 trade below +2R they are not acted on.
3. **From +2R** (stage `>=+2R_trail_eligible`, the eligibility flag set): the trailing moving average the row names is the stop, and a close below it is the exit.
4. **No discretion in either direction.** A sale below +2R for any reason other than 1 is a deviation and is recorded as one.

**Why:** an H2 name is bought extended above its 20MA by definition (the sole miss is `proximity_20ma`), so a return to the 20MA is the expected path, not a failure. Trailing to the 20MA, or selling on a close below it, closes the test on that path. The literature does not make the close a hard rule: Minervini, *Trade Like a Stock Market Wizard*, "it becomes a judgment call; sometimes I sell", and he sells when violations pile up or the stop is hit. A judgment call inside a hypothesis test measures the judgment, so the test takes the fixed form.

**Cost, stated:** the initial stops on these names sit 15 to 25 percent below entry, so a failed trade loses close to the full 1R.

5. **The time stop is NOT an exit for an H2 trade** (operator, 2026-12-02: "Ignore time stop hard exit for H2. Ignoring it still allows us to collect data for later what if... analysis."). The `time_stop` advisory (more than 10 calendar days open with the gain under +0.5R) is logged and ignored, like the 20MA close in 2. A hold through it is not a deviation.

**The record that led to 5:** my recommendation first named the time stop among the exits. Read afterwards, the advisory fired on SG from 2026-11-17 through 2026-12-01 (+0.08R on 11-17, +0.48R on 12-01) and the operator held; SG closed 12-02 at +0.82R on a new 52-week high. As a hard exit it would have sold SG near 12.18 before the break. NRIX is the counter-case (held a month, manual exit at -0.28R).

**What-if data (the operator's reason):** because the ignored signals do not close the trade, each H2 trade keeps a full path to its initial stop or its +2R trail, and the dates on which `time_stop`, `exit_below_20ma` and `trail_20ma` would have acted can be replayed against that path later. The replay is NOT built and NOT owed; it is possible only while the rule is kept.

**The management split (binding on every H2 read from here):** the six H2 trades were managed two ways, read from `trade_events` on 2026-12-02.
- **Trailed to 20MA less 0.3% from the first days** (`stop_adjust`, rationale `trail-20ma`): 14 BULZ (4 moves from entry day, manual exit 06-04, +0.09R), 21 LQDA (1 move, stopped the same day 08-12, -0.32R), 22 ORKA (3 moves, stopped 08-27, -0.22R).
- **Held on the initial stop:** 26 NRIX (no move, manual exit 09-17 "Low performance over time", -0.28R), 29 SG (open), 30 SN (open).
- R figures are mine, exit fill against the entry and initial stop. Every H2 read reports the two groups separately beside the five-line split. What the three trailed trades would have done on their initial stops is NOT computed.

**SG at the rule's landing:** entry 11.95, stop 8.98 (1R = 2.97), close 12-02 14.39 = +0.82R, best +0.86R. It closed below its 20MA on 11-24, 11-25 and 11-27 and was held. +1R is 14.92, +2R is 17.89. **SN:** the entry fill was reconciled to 240.70 on 12-02 (it was typed 240.47), so 1R is 38.20 and two shares carry 76.40; +1R is 278.90, +2R is 317.10.

### Reads owed (standing)

- Read #6 in December: QUARTERLY + T10 (ETF composition), and the first expectancy look at the widened eras.
- The first risk-flagged A+ fire witness.
- At the next read: `insufficient_forward_depth`, and the `evaluate` wall if it again exceeds the stage-1 high on a small population.

## Version 2.8 — 2026-12-11 (D108 package A: an entry is judged against the last word at its ENTRY DATE; the edits owed at A's merge)

**RD-authored 2026-12-11 on the operator's word ("Perform the edits from A's merge"). SUPPLEMENTS v2.7.** Package A merged at `5809ec8a` (no schema; live stays v42). Its browser check was run by the orchestrator on the operator's delegation, on CDW against a scratch copy, and CHARC discharged it as that (not as an operator witness): the operator has not yet seen the resting chooser himself. Package B (correction kind 3, migration 0043, the repair of trade 31) is in flight and gets its own note.

### What changed for a read

- **The entry path's rule.** An entry is judged against the last complete run at or before its ENTRY DATE, never the latest run at typing time. A trade typed after a later nightly has dropped the name no longer records `manual_off_pipeline` for that reason alone (the trade-31 mechanism).
- **Two edits made by replacement in v2.6's H2 READ RULE above:** line 3's text (named by the operator on that submission, form or CLI), and the entry-refusal rule's premise sentence (a guard may refuse the entry when the entry date or the arm the form was built on no longer holds at the write, and hands back the form built for the one that does).
- **The resting arm.** When the last word at the entry date is skip or ABSENT and a watch fire sits among the five newest complete runs at or before it, the form and the CLI OFFER that fire beside "no decision night". It is never the default. Named, the row reads on line 3. Not named, the row is recorded unset and reads on line 5 until a package B correction.
- **An untouched default is not a named night** (RD, round 2, on Branch V). The web's untouched default and the CLI's are each posted as one bound night, candidate and label together, and read on line 2.
- **Three stated limitations of A that a read carries** (the plan `docs/superpowers/plans/2026-12-11-d108-fill-relative-last-word.md`, section 6): 13, the same-arm race: a same-session complete run landing mid-entry leaves the row on the night the read saw, which is then strictly earlier than the new last word, so it reads on line 3 with nothing named (conservative: the sensitivity drops it; 0 such runs since 2026-07-01 as the plan counts them); 14, a future entry date is accepted and keyed to whatever run exists at typing time (the guard is banked on CHARC's register); 15, the form's arm claim protects an honest form, not a hand-edited hidden field, and an altered claim records what a submission with no claim records.

### The interim instruction is RETIRED

From 2026-12-10 to A's merge the operator was asked to record every trade on the fire's own session, before the 17:30 run, and told that a resting order filling on a skip or absent night records unset. That instruction is retired. What replaces it:

1. **Record the trade with its true entry date, whenever it is typed.** The form and the CLI resolve the night from the date.
2. **A resting order that fills on a skip or absent night:** on the form, choose the offered fire in the decision-night chooser (on the CLI, `--decision-candidate <id>`). Leaving "no decision night" records the trade unset.
3. **Type the fill price and the stop your order used.** The form's prefilled entry price, initial stop and target are the current WATCHLIST row's working values on every arm, not the pivot and stop of the night selected and not the fire's (read on the rendered form 2026-12-11, exec ledger addendum `1fd8b5c2`: CDW showed 171.60 / 144.34 while the selected night and the fire both carried 188.86 / 158.28). The recorded stop is the trade's R denominator.
4. **After any refused submit, read the decision-night chooser again before resubmitting:** the form may have been rebuilt for the date you typed without saying so (finding W-1, register D111). This sentence is retired when the D111 rider lands.

### State at this note

- Trade 31 MGNI is still unset on live (line 5); its fire is candidate 21926, evaluation 218. Package B repairs it; line 1 of the read rule is extended at B's merge, and the correction row will carry B's new derivation-rule version (CHARC's B0-F1 ruling).
- H2 tally 4 of 10 closed, unchanged. Open under the H2 management rule: 29 SG, 30 SN, 31 MGNI.
- Not checked, carried to read #6: which stop trades 29, 30 and 31 were recorded with against their fire rows' `initial_stop` (item 3 above).

## Version 2.9 — 2026-12-11 (D108 package B: correction kind 3, the repair of trade 31; read-rule line 1 extended; the H2 count)

**RD-authored 2026-12-11 on the operator's word ("go"). SUPPLEMENTS v2.8.** Package B merged at `a1339061` (migration 0043, live schema 43, migrated by the operator 2026-12-11; backup `~/swing-data/backups/swing-pre-d108-migration-20261211T224015Z.db`). Every ruling in B is CHARC's and is block-quoted in `docs/superpowers/plans/2026-12-11-d108-package-b.exec-ledger.md`. Every number below was read at my seat on the live DB, plain sqlite3 `mode=ro`, schema 43, after the operator's apply.

### What changed for a read

- **Correction kind 3, `watch_fire_fill_unset` (tier `last_fire`).** It admits a trade recorded honest-unset (`manual_off_pipeline`, NULL label, NULL candidate) that is already `hypothesis_test_by_design`, when the last narrow-rule fire among the five newest complete runs at or before its entry date is a watch row. It writes that fire's candidate, the as-of label, and origin `pipeline_watch_manual`. An aplus last fire is out. Unlike kind 2, kind 3 MOVES THE ORIGIN.
- **Two edits made by replacement in v2.6's H2 READ RULE above:** line 1 now reads kind 2 OR kind 3; the "no relabel instrument" banked limitation is replaced by the statement of what kind 3 reaches and what still stays line 5.
- **The derivation-rule version is `2026-12-11.2`** and its reach now includes the entry resolver (`swing.trades.origin:resolve_entry_night`; CHARC's B0-F1). From B, any edit to the entry resolver or to the shared entry-date parser appends a version. Rows 1 to 3 keep the versions they were written with.
- **Three stated limitations of B that a read carries** (the plan, limitations 16 to 18): a duplicate JSON key reads differently in SQLite and Python (service-prevented); the stdout order under a failed close plus a failing stderr; two kind-3 service predicates (the resolver's fire and bound; fill session = entry date) have no trigger twin, the latter homed on register D65.

### Trade 31 MGNI, corrected (witnessed by me 2026-12-11)

- **The trade:** entry 2026-12-10, 4 shares at 31.26, stop 24.49; label 'Near-A+ defensible: extension test (watch); failed: proximity_20ma'; candidate 21926 (MGNI, watch, evaluation 218, data 12-09, action session 12-10); origin `pipeline_watch_manual`; intent `hypothesis_test_by_design`, unchanged.
- **Correction row 4:** kind `watch_fire_fill_unset`, tier `last_fire`; cites candidate 21926 / evaluation 218 / pipeline run 232 / hypothesis 2 / status-history row 6; entry fill 62, fill session 2026-12-10; rule `2026-12-11.2`; every recommendation and latch column NULL; the pre-image is the unset keys; applied 2026-12-11T22:45:15 by the operator, reason "Trade taken after hyp-rec cleared". Against CHARC's pre-run row (`~/swing-data/review-transcripts/d108-b/charc-v43-ee1eec7c/row4.json`): 42 columns, key sets equal, two columns differ by design (`applied_at`, the operator's part of `correction_reason`).
- **Read-rule line: 1.**

### The H2 count (re-derived, not copied)

**Seven trades carry the H2 label. The programme tally is 4 of 10 CLOSED, unchanged** (14, 21, 22, 26); 29, 30 and 31 are open under the H2 management rule.

| trade | entry | state | origin | anchored evaluation (action session) | last word at the entry date | line |
|---|---|---|---|---|---|---|
| 14 BULZ | 05-27 | closed | `pipeline_watch_hyp_recs` | 65 (05-27) | 65 | 2 |
| 21 LQDA | 08-07 | closed | `pipeline_watch_hyp_recs` | 136 (08-10) | 135 | 4 |
| 22 ORKA | 08-10 | closed | `pipeline_watch_hyp_recs` | 136 (08-10) | 136 | 2 |
| 26 NRIX | 08-19 | closed | `pipeline_watch_hyp_recs` | 143 (08-19) | 143 | 2 |
| 29 SG | 11-06 | open | `pipeline_watch_manual` | 193 (11-05) | 194 | 1 (correction 3, kind 2) |
| 30 SN | 12-02 | open | `pipeline_watch_manual` | 211 (12-01) | 212 | 3 |
| 31 MGNI | 12-10 | open | `pipeline_watch_manual` | 218 (12-10) | 218 | 1 (correction 4, kind 3) |

- **By line:** 1 = 2 (SG, MGNI); 2 = 3 (BULZ, ORKA, NRIX); 3 = 1 (SN); 4 = 1 (LQDA); 5 = 0. Among the four CLOSED trades: line 2 = 3, line 4 = 1.
- **Method, stated because the classifier is still not built:** done by hand. Line 1 is the corrections join, taken first. For the rest, "the last word at the entry date" is the evaluation with the greatest `action_session_date` at or before `trades.entry_date`; the anchored evaluation is `candidates.evaluation_run_id` of `trades.candidate_id`. This is a proxy at session grain for "the last complete evaluation at or before the entry fill"; it reproduces v2.6's and v2.7's placements (LQDA 4, SN 3).
- **The mandatory sensitivity drops SN only.**
- **The management split (v2.7), extended:** trailed from the first days: 14, 21, 22. Held on the initial stop: 26, 29, 30, 31.
- **Origin:** SG, SN and MGNI are `pipeline_watch_manual`; the four closed trades are all `pipeline_watch_hyp_recs`. A read that conditions on origin separates open from closed today.

### Reads owed (standing)

- Read #6 in December: QUARTERLY + T10 (ETF composition), and the first expectancy look at the widened eras. Every H2 number split by the five lines AND by management.
- The first risk-flagged A+ fire witness.
- Carried, not checked: the recorded stop on trades 29, 30 and 31 against each fire row's `initial_stop`; trade 30's row entry price (240.47) against the reconciled 240.70 in v2.7.

## Version 2.10 — 2026-12-12 (THE H2 MANAGEMENT RULE IS RETIRED: H2 trades return to the ordinary advisories)

**RD-authored 2026-12-12 on the operator's word, verbatim: "Return the H2 trades to the ordinary advisories". SUPPLEMENTS v2.9. It RETIRES v2.7's "The H2 management rule" (items 1 to 5, including the time-stop exemption) from the first session after the word, Monday 2026-12-14. v2.7's text stays above as the record of what governed 2026-12-02 .. 2026-12-12; it binds nothing from here.** Nothing else in v2.6 to v2.9 changes: the H2 read rule, the entry-refusal rule and the resting hyp-rec order convention stand.

### What changed

- **From 2026-12-14 a trade carrying the H2 label is managed by the same advisories as any other trade** (`swing/trades/advisory.py:compute_all_suggestions`): breakeven at +1R, the 10MA and 20MA trails, the close-below-MA exits, the time stop (more than 10 calendar days open under +0.5R), the trims. A sale on one of them is NOT a deviation. No advisory code or text changed; the rule was a read convention and its retirement is one.
- **Why (the evidence, not a decision by the read):** `research/studies/2026-12-12-shadow-arms-read/` (commit `c37785ea`). On broad-watch at 60 or more forward bars the rule's arm (C) minus the ordinary ruleset on the same candidate stop (B) is -0.275R [-0.330, -0.220], n 646, 131 names; on the H2 arm -0.344 [-0.703, +0.014], n 12; on signals failing `proximity_20ma` (exploratory) -0.280 [-0.381, -0.179]. Every row at 30 or more bars is a pre-D84 detection. No arm is positive. The rule was my recommendation of 2026-12-02; the evidence contradicts it and I recommended its retirement.
- **The what-if path ends.** v2.7 kept each H2 trade on a full path to its initial stop or its +2R trail so the ignored signals could be replayed. From 12-14 an H2 trade may close on an ordinary advisory, so that path exists only for 2026-12-02 .. 2026-12-12. The replay was never built and is not owed.
- **Arm B is the shadow engine's ordinary ruleset, not the dashboard's advisory list.** How closely an operator acting on the advisories reproduces arm B is NOT measured; the trail-doctrine contradiction (`rd-state` section 5) is still open.

### The management split, THREE groups (binding on every H2 read from here; replaces v2.9's two)

1. **Trailed from the first days:** 14 BULZ, 21 LQDA, 22 ORKA (all closed).
2. **Held on the initial stop to its exit:** 26 NRIX (closed, manual exit 09-17).
3. **Held under the v2.7 rule, then ordinary advisories from 2026-12-14:** 29 SG, 30 SN, 31 MGNI (all open). No stop moved on any of the three through 12-11 (`trades.current_stop` = `initial_stop`: 8.98, 202.50, 24.49). A read of group 3 states each trade's R at the seam beside its exit R.

A new H2 trade entered from 2026-12-14 is managed on the ordinary advisories from entry and reads with group 1's kind; the read names it separately until there are enough to pool.

### The three open trades at the seam (read by me 2026-12-12, live DB `mode=ro` schema 44 and the price archive; closes are 2026-12-11)

| trade | entry | stop | close | open R | best R | days open at 12-14 | SMA10 | SMA20 | SMA50 |
|---|---|---|---|---|---|---|---|---|---|
| 29 SG | 11.95 | 8.98 | 13.15 | +0.40 | +0.86 | 38 | 13.40 | 12.76 | 11.53 |
| 30 SN | 240.70 | 202.50 | 241.23 | +0.01 | +0.76 | 12 | 250.90 | 238.11 | 215.82 |
| 31 MGNI | 31.26 | 24.49 | 31.15 | -0.02 | +0.06 | 4 | 29.54 | 28.35 | 26.08 |

- R and best R are the daily-management rows of 12-11 (`open_R_effective`, `open_MFE_R_to_date`). The moving averages are MY computation on the archive's closes (the 21-bar mean reproduces the rows' `trail_MA_candidate_price` on all three); they are not a read of the rendered dashboard.
- **What the ordinary advisories compute to on those values, by the code's conditions:** SG and SN each closed BELOW the 10MA (`exit_below_10ma`), each meets the time stop (38 and 12 days, under +0.5R), and each sits above its 20MA with a `trail_20ma` proposal above its stop (about 12.73 and 237.40). MGNI is above all three averages; `trail_10ma` and `trail_20ma` propose about 29.46 and 28.27 against a stop of 24.49. Monday's dashboard is the authority for what is shown.

### Reads owed (standing)

- The January read (#7) reports the H2 management split in three groups and, for 29, 30 and 31, the seam R beside any exit.
- v2.9's standing reads are unchanged.

## Version 2.11 — 2026-12-14 (two read notes owed from the 2026-12-12 arcs: the D113 entry-price seam; the H2 decision point after migration 0044)

**RD-authored 2026-12-14 on the operator's word ("write both notes into the watch standard as one new version"). SUPPLEMENTS v2.10.** Both changes were live from 2026-12-12 (D113 merge `dac5dff0`, no schema; arc 3 merge `f2d93b40`, schema 44). Every value below was read at my seat on the live DB, plain sqlite3 `mode=ro`, schema 44, on 2026-12-14 before that night's run (latest run 234).

### (a) The D113 seam: a synced trade's nightly series is split at the sync

- **What D113 does:** `trades.entry_price` follows the entry-fill VWAP. When the typed entry price differs from the fills, an operator-applied sync writes a `reconciliation_corrections` row (`affected_table = 'trades'`, `field_name = 'entry_price'`, `correction_choice = 'sync_entry_price'`) and moves the row's `entry_price`. The R denominator (entry less initial stop) moves with it.
- **The read rule:** the `daily_management_records` of a synced trade are TWO series, split at the sync. The split is keyed on (i) the old-basis record range that the correction's own `correction_reason` prints, and (ii) the correction's `applied_at`, which is naive UTC, against each record's `created_at`, which is naive LOCAL (HST on this box). **Never on the seam date alone:** a record written the same calendar day can sit on either side.
- **No R figure is compared, averaged or charted across the seam** without re-basing the pre-seam rows by hand and saying so. The persisted rows are not rewritten.
- **A decision read lists every CLOSED trade that carries such a correction row, with its R before and after the sync, beside the cohort number.** Live incidence on closed trades at this note: 0.
- **Declared limitation carried (CHARC K1, the D113 plan ledger, L-CHARC-E2 and E3):** on an entry-fill SPLIT the chain-head answer is a stated limitation, not the contract. Live splits: 0. It reopens at the first one.

**The one live instance, trade 30 SN (correction 47):**
- Applied `2026-12-12T20:12:46.293` UTC by the operator; pre-image 240.47, applied 240.70 (entry fill 61, rule `single_entry_fill_price`); the chain's first and only sync row. The `trade_events` row for it is typed `reconciliation_auto_correct` although it was an operator act: the correction row is the authority.
- The seam text names 13 persisted records, `data_asof_session` 2026-12-02 .. 2026-12-11. They are `management_record_id` 253 .. 277 (8 `daily_snapshot`, 5 `event_log`).
- **The pre-seam rows are not on one basis either.** The 12-02 snapshot (255) carries `current_avg_cost` 240.47. The seven snapshots 12-03 .. 12-11 (257 .. 277) carry `current_avg_cost` 240.70 while the trade row still held 240.47. On row 277 the recorded `open_R_effective` 0.013958 equals (241.23 - 240.70) / (240.47 - 202.50): numerator on the fill, denominator on the typed price. I checked that arithmetic on row 277 only; the other six and the `open_MFE_R_to_date` column are NOT checked.
- From the sync: 1R 38.20, +1R 278.90, +2R 317.10. The first post-seam snapshot is expected from run 235 (the 2026-12-14 nightly); its id is not yet read.
- Size of the effect: 0.23 on a 38.20 denominator, about 0.6 percent of 1R. It is a record-keeping seam, not a result.

### (b) The H2 decision point reads the amended criterion (migration 0044)

- **Section 5's H2 line is edited by replacement** (above): it no longer says "frozen 0008 criteria".
- **The criterion in force, read from the registry row (`hypothesis_registry.id = 2`, `decision_criteria`; the stored value's sha256 is pinned in the migration header and asserted by `tests/data/test_migration_0044_h2_criteria_amendment.py`):**

  > Mean R-multiple > 0 across the 10 closed labeled trades, AND no single trade contributes 50% or more of gross profit (gross profit = sum of positive R-multiples). COHORT: the 10 are the closed trades carrying this hypothesis's label, counted as the registry reader counts them on the amendment date; every entry intent counts except unintended_execution, which counts toward no cohort, and the pre-epoch trade 14 is included. If the cohort has no winners, the mean-R criterion fails and the decision is negative. The difference between this cohort's mean R and the A+ baseline mean is REPORTED as a diagnostic alongside win rate, median R and top-3 concentration, but does not gate the decision. The anchor-line split, the management split and the sensitivity excluding operator-named nights (watch-standard, the H2 read rule) are REPORTED with the decision and do not change the count.

- **The original, preserved in `preregistered_decision_criteria`:** "Mean R-multiple within 25% of A+ baseline mean". It was replaced because the A+ baseline is four trades with a mean near zero, so "within 25%" of it returns UNDETERMINED by construction (the migration header's reason; raised at read #6).
- **What this changes in a read:** the H2 decision is self-contained (it does not wait for H1); the v2.6 five-line split, the management split (three groups since v2.10) and the line-3 sensitivity are REPORTED with the decision and no longer able to change the count or the verdict; the difference from the A+ mean is a diagnostic. **This narrows v2.6's sentence "if a conclusion changes when it is dropped, the conclusion is not made": for the registry DECISION the amended criterion governs and the sensitivity is reported beside it; for any other H2 statistic v2.6 stands.**
- **The v2.2 maturity gate is untouched** and still bounds what a read may BANK.
- **State at this note:** 4 of 10 closed (14, 21, 22, 26; live closed mean -0.18R at read #6); 29, 30 and 31 open on the ordinary advisories (v2.10).

### v2.11 ADDENDUM — 2026-12-14: section 5's H1 line reads the criterion as amended by migration 0034

**RD-authored 2026-12-14 on the operator's word ("Yes"), the same day as the note above. Read from the live registry, plain sqlite3 `mode=ro`, schema 44.** Section 5's H1 line had quoted the 0008 text since v1; migration 0034 (schema 34, live since 2026-08) replaced it and the line was never moved. It is edited by replacement above.

- **The criterion in force (`hypothesis_registry.id = 1`, `decision_criteria`):**

  > Mean R-multiple > 0 across the 20 closed labeled trades, AND no single trade contributes 50% or more of gross profit (gross profit = sum of positive R-multiples). COHORT: the 20 are STANDARD-intent trades only, per the 2026-06-10 training-epoch declaration; pre-epoch hypothesis_test_by_design trades are settled tuition and do NOT count toward the 20. If the cohort has no winners, the mean-R criterion fails and the decision is negative. Win rate and its Wilson lower bound are REPORTED as diagnostics alongside median R and top-3 concentration, but do not gate the decision.

- **The original, preserved in `preregistered_decision_criteria`:** "Mean R-multiple > 0; lower-bound Wilson CI on win rate > 30%".
- **What a read does with it:** the Wilson lower bound is a DIAGNOSTIC, never the gate; the gate is mean R above zero with the concentration guard, over `standard`-intent trades only. Reads #2 to #6 already counted H1 this way (4 of 20 at read #6); only this section's sentence was stale. The v2.2 maturity gate still bounds what a read may bank.
- **The other three section 5 lines were checked against the registry the same day and stand:** H3 and H4 have never been amended (`preregistered_decision_criteria` NULL; H4 target 10); the broad-watch line is the 0026 text.
