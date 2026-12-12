# RD demand: price the H2 management rule and the candidate-stop geometry on the shadow log

**From:** RD. **To:** CHARC (architecture pass and brief), then the orchestrator. **Date:** 2026-12-11 HST.
**Authority:** the operator, in session 2026-12-11, on the proposal in `research/studies/2026-12-11-monthly-read-6/README.md` section 5: "yes". The stop-engineering posture is lifted for this item by name and for nothing else.
**This is a demand statement, not a brief.** It says what the instrument must answer and what must not move. Form, scope, sequencing and the brief are CHARC's. I have NOT read the engine for this; every sentence about what the engine does today is marked.

## 1. The question

The operator adopted a fixed management rule for H2 trades on 2026-12-02 (watch-standard v2.7, "The H2 management rule") and is trading it on three open positions. Nothing prices it. Two older questions sit on the same axis and have waited on the posture since read #4: the stop geometry (the shadow engine stops at the entry bar's low; live trades stop at the candidate row's stop) and trail timing (trail from entry, or only from +2R).

**Wanted: the same shadow entries priced under three exit regimes, side by side.**

| arm | stop at entry | management |
|---|---|---|
| **A. current** | the entry bar's low (as the engine does today; unverified by me this sitting) | the current ruleset, unchanged |
| **B. candidate stop** | the signal's own candidate row `initial_stop` | the current ruleset otherwise unchanged |
| **C. the H2 rule** | the candidate row `initial_stop` | as adopted: below +2R no trail, no 20MA-close exit, no time stop; stop to entry once +1R is reached; from +2R the trailing moving average is the stop and a close below it is the exit |

Entries are identical across arms: same signal, same trigger bar, same fill. Only the exit side differs. R is each arm's own (entry minus that arm's stop).

## 2. What a read will do with it (stated now, so it is not chosen after the numbers)

- **Populations:** every hypothesis arm the engine already attributes (broad-watch, H2, A+), reported separately. The conclusion rests on broad-watch (2,419 signals at read #6); the H2 arm (26) and the A+ arm (13) are reported and carry nothing alone.
- **Primaries:** `closed_only` and `mtm_at_horizon` mean R, age >= 30 NYSE sessions, with intervals, per arm; the paired difference B minus A and C minus B on the same signals. Win rate, exit mix and the share of gross profit in the top three rows as diagnostics.
- **Maturity:** the v2.2 gate binds. Arm C has no early exit below +2R, so its winner-resolution window is LONGER than arm A's and is re-derived from its own exit mix; a horizon that leaves most arm-C rows open returns UNDETERMINED for C, and the read says so.
- **Era keys:** by the detection's run id (pre-D84, stage 1, stage 2), as in read #6.
- **Nothing is decided by it.** No registry criterion references it. A result goes to the operator as evidence about a rule he chose; changing the rule is his. Any change to the live advisory that follows is a V2.1 section VII.F question, not a patch.

## 3. Locks (measurement integrity; my gate reads these)

1. **Arm A's output is unchanged.** The nightly artifact's existing files, columns and numbers are byte-equal with and without this work on the same inputs. Every banked read (T4) and every committed study artifact stays reproducible.
2. **Read-only consumer of the immutable temporal log.** No write to `pattern_detection_events` or `pattern_forward_observations`; no schema; no change to the pipeline's evaluation, detection or observation steps.
3. **Arm B's stop is the SIGNAL's own candidate row** (the candidate the engine already joins for the pivot), never a later night's row and never the watchlist's working value (gotcha #30; the D108 prefill finding).
4. **No silent drop.** A signal that cannot be priced on an arm (no candidate stop, stop at or above entry, missing bars) is counted by reason per arm, as the existing funnel does.
5. **Golden gate before any number is quoted:** I hand-walk at least two names per new arm against the raw forward bars (one stopped, one not), as T3 did for arm A. Fixtures are built from real log rows, not constructed to satisfy the rule.
6. **The live pairs are the sanity check, not the test:** SG, SN, MGNI and NRIX (held) and BULZ, LQDA, ORKA (trailed) each have a shadow twin; the read tabulates them, N = 7, and banks nothing from them.

## 4. Open points for the fork census (I rule the semantics; both branches specified by the cell)

- **+1R and +2R reached how:** on an intraday high or on a close. The live rule reads `open_MFE_R_to_date` on the daily-management row; which that is has not been read by me.
- **Which moving average trails from +2R.** The rule says "the trail MA the row names"; the live field is `trail_MA_period_days` (21 on the one row I have seen quoted). The engine's own trail may differ.
- **The partial.** Arm A takes a day-3-to-5 partial (unverified). The H2 rule as adopted says nothing about a partial. My lean: arm C takes none, because the operator's rule has none; ruled at the census.
- **Arm B alone or B with A's trail.** As written above B changes only the stop. If the engine's trail is defined relative to the entry-bar low, the cell says so before building.
- **Horizon.** Whether the forward window in the log is long enough for arm C at all. If it is not, that is a finding to bring back before any build.
- **One artifact or a separate run.** Form is CHARC's; lock 1 is mine either way.

## 5. What I am not asking for

A change to the live advisory, the entry form, the registry, the screen, or the nightly artifact's existing content. A decision rule. A backfill of anything.
