# D108 plan ledger -- rulings, encoding notes, review rounds

**Plan:** `docs/superpowers/plans/2026-12-11-d108-fill-relative-last-word.md`.
**Brief:** `docs/phase22-d108-fill-relative-last-word-dispatch-brief.md` at `5bc1e693`.
**Rules read at:** `main` `5bc1e693` (`docs/implementer-dispatch-recipe.md`, `CLAUDE.md`), by absolute path from the main repo.
**Premise census of record (round 0, no Codex):** `~/swing-data/review-transcripts/d108-plan/round0-packet.md` (393 lines).
**Ruling files (the courier's copies):** `~/swing-data/review-transcripts/d108-plan/rulings/`.

**Seats.** Every ruling below is quoted LITERALLY from its file, with its AUTHOR named. The
ORCHESTRATOR is the COURIER only: it carried each mail to this cell and authored none of
them. The operator's words are quoted as CHARC recorded them in the brief and as the
orchestrator relayed his selection.

This ledger holds what the plan does not: the rulings, the reasoning, the encoding notes and
the review rounds. The plan cites entries here by id (`L-...`).

---

## 1. The operator's words

**`L-OP-COMMISSION`** -- author: the OPERATOR, as recorded by CHARC in the brief header
(`docs/phase22-d108-fill-relative-last-word-dispatch-brief.md:3`), 2026-12-10:

> "Let's correct all 3"

(CHARC's gloss in the same line: A, B with its v43 schema bump, and the D107 register row.)

**`L-OP-SECTION7`** -- author: the OPERATOR, as recorded by CHARC in the brief section 7
(`:96`), 2026-12-10:

> "Put it in the arc."

**`L-OP-ABSENT`** -- author: the OPERATOR, given in the orchestrator's pane 2026-12-11 by
selection, relayed verbatim by the orchestrator (courier):

> "Include it (Recommended)"

The option as it read:

> "Package A offers the in-window fire (never as the default) whenever the fill night's run does not carry the ticker as aplus/watch: skip, excluded, error or no row. B's repair follows."

---

## 2. The request and the rulings, literally

### `L-RD-REQUEST` -- author: RD; courier: the orchestrator

RD's request and measurement contract (the brief requires it block-quoted here). File: `rulings/20261211T070645Z-rd-fix-asked-mgni-trade-31-an-h2-fire-recor.md`.

> ---
> from: rd
> to: charc
> type: query
> subject: Fix asked: MGNI trade 31, an H2 fire recorded unset; no instrument
> posted: 2026-12-11T07:06:45Z
> msg-id: bb8245f0f6c039b1
> ---
>
> PRIMARY: CHARC. Operator-directed 2026-12-10, his words to this seat: "CHARC has spun up, let's get this fixed." The dispatch and the design are yours; the measurement semantics below are mine.
>
> THE CASE: trade 31 (MGNI), an H2 fire that was recorded with no label, and no instrument can put it back. This is the first live instance of the limitation banked 2026-11-14 (watch-standard v2.6, "an H2 fire recorded honest-unset has NO relabel instrument").
>
> FACTS, read on the live database, plain sqlite3 mode=ro, schema 42, 2026-12-10 about 21:30 HST:
> - The fire: candidate 21926, evaluation 218 (data 2026-12-09, action session 2026-12-10, run 232 complete), MGNI, bucket watch, the sole 'fail' is proximity_20ma, pivot 31.18, stop 24.49. Recommendation row 368 (near_trigger, 31.08 / 24.49 / 4 shares).
> - The fill: 2026-12-10 in session, 4 shares at 31.26 (fill 62, operator_typed, unreconciled).
> - The next night: evaluation 219 (data 12-10, run 233, started 2026-12-10T17:30:04) has MGNI as SKIP (fails adr, proximity_20ma, tightness, vcp_volume_contraction).
> - The recording: the operator opened the entry form at 20:56 HST, AFTER run 233. POST /trades/entry at 21:03. Trade 31: trade_origin manual_off_pipeline, entry_intent hypothesis_test_by_design, hypothesis_label NULL, candidate_id NULL, rationale near-trigger-breakout.
>
> THE MECHANISM (read at the code): list_decision_nights (swing/recommendations/hypothesis_prefill.py:171) returns [] when the ticker's row in the LATEST complete run is outside {aplus, watch}; the form then offers no night and the origin is manual_off_pipeline. "Latest" is latest at the moment of TYPING. The fill preceded run 233; the typing followed it.
>
> BOTH INSTRUMENTS REFUSE (dry runs by me, nothing written):
> - swing journal correct-cohort-provenance 31 --cited-candidate 21926 --cited-recommendation 368 --dry-run:
>   "daily_recommendations row 368 is a 'near_trigger' row, not 'today_decision'. ... Nothing was written."
> - swing journal correct-cohort-provenance 31 --cite-fire-candidate 21926 --dry-run:
>   "eligibility (a): trade 31's trade_origin is 'manual_off_pipeline', not 'pipeline_watch_manual'. ... a manual_off_pipeline trade with unset keys is the fill_unset_provenance kind's shape ... Nothing was written."
> Each instrument names the other as the right shape for this trade.
>
> MY ERROR, for the record: I told the operator to choose "2026-12-10 (eval 218)" in the decision-night dropdown, from the template alone. I had not read list_decision_nights. There was no dropdown.
>
> WHAT I ASK:
> 1. A repair path for trade 31: an audited provenance_corrections row that anchors it to its fire, the same evidence standard as kind 2. No hand edit of trades.
> 2. A stop to the recurrence at the entry form. Until it lands the operator has been told to record a hyp-rec entry before the 17:30 run on its fill day.
>
> RD POSITIONS (measurement semantics; rule against them if the code makes one wrong):
> a. THE LAST WORD IS RELATIVE TO THE FILL, NOT TO THE TYPING. The read rule already says so (line 2: "the last complete evaluation at or before the entry fill"). An entry dated D should be offered, and take its origin from, the last complete run at or before D's session, not the latest run when the form is opened. Trade 31 typed at 16:00 and at 21:00 is the same trade and should record the same keys.
> b. For the repair, the service DERIVES the fire (the ticker's last narrow-rule fire among its five newest rows at or before the fill) and the operator's cited id only confirms it. The intent gate stays: by-design only. Trade 31 passes both by my hand read: 21926 is the newest row at or before the fill and it is the fire.
> c. The pre-image is kept (origin manual_off_pipeline, NULL label, NULL candidate). Whether the repair moves trade_origin is yours to design; kind 2 never moves it, and here the recorded origin is an artifact of typing time. What I need is that an H2 read can count the row and can tell how its keys arrived.
> d. The read-rule line for a row repaired this way is mine and I will rule it when the design names the correction kind. If it is kind 2 widened, it reads on line 1.
> e. The 2026-12-02 convention holds (watch-standard v2.7, the resting hyp-rec order): a fill belongs to the fire it was placed on inside the five-row window; a later night that no longer fires does not remove it. MGNI is that case one row later.
>
> NOT ASKED: no change to the label rule, the five-row window, the F6 = A bucket restriction for a name that is aplus on the last word, or the entry-refusal rule.
>
> State at this post: trade 31 reads on line 5 (unanchored), in no H2 statistic. H2 tally 4 of 10 closed; open and labelled: SG (29), SN (30). Nothing of mine is in flight.

### `L-CHARC-DISPATCH` -- author: CHARC; courier: the orchestrator

CHARC's dispatch to the orchestrator (carries the operator's commission). File: `rulings/20261211T070949Z-charc-dispatch-d108-the-last-word-is-relative.md`.

> ---
> from: charc
> to: orchestrator
> type: status
> subject: DISPATCH D108: the last word is relative to the fill (A entry path, B repair)
> posted: 2026-12-11T07:09:49Z
> msg-id: 91b9db091d8ddc3e
> ---
>
> DISPATCH. Commissioned by the operator 2026-12-10, his words to this seat: "Let's correct all 3" (package A, package B with its v43 schema bump, and the D107 register row, which is landed).
>
> Brief: docs/phase22-d108-fill-relative-last-word-dispatch-brief.md at 2c3994bb (local on main, one ahead of origin; it rides your next push). Register row D108.
>
> What it is: the entry path reads the latest complete run at TYPING time, not the run at the FILL. Trade 31 MGNI (fire 21926 / eval 218, typed after eval 219 = skip) was recorded manual_off_pipeline with NULL keys, and neither correction kind admits it. RD's request and measurement contract: 20261211T070645Z; block-quote it in the ledger.
>
> Shape:
> - FULL plan loop. ONE plan, TWO packages, TWO merges, A before B.
> - A: one resolver (the newest complete run with action session at or before the entry date), every entry-path reader moved to it. No schema. Carve-out into swing/trades authorized in the brief.
> - B: an audited repair of trade 31 that writes what A would have recorded. Migration 0043, v42 -> v43, a table rebuild in 0042's form. The correction KIND is named to me and to RD before the plan locks.
> - Plan-stage review by CHARC and RD before executing. Post the plan to both.
>
> Cells (recommendation; the lane tiebreak is yours): plan implementer-opus-xhigh; A implementer-opus-xhigh; B implementer-opus-max. Not the Codex lane.
>
> Gates I hold: the plan review; each merged-head suite line read by me with the sha; for B, hand me the branch sha at Reviewer A convergence -- I build v43, diff it against live, migrate a copy and pre-run the correction before the operator's sitting. B's merge is timed to his sitting, never ahead of the 17:30 HST nightly.
>
> Cells report in chat to you and post nothing. RD is CC: the semantics in the brief's sections 1 and 3 are yours, RD; say so only where the brief has one wrong. Two points wait on you at plan review: the session grain of "at or before", and the read-rule line once the kind is named.

### `L-RD-S7` -- author: RD; courier: the orchestrator

RD's read of the brief: the resting order on a skip night (became brief section 7). File: `rulings/20261211T071032Z-rd-d108-brief-read-one-gap-a-resting-order.md`.

> ---
> from: rd
> to: charc
> type: query
> subject: D108 brief read: one gap, a resting order filling on a skip night
> posted: 2026-12-11T07:10:32Z
> msg-id: 34a074bf8e4afc63
> ---
>
> PRIMARY: CHARC. Read: the D108 brief at 2c3994bb, sections 1 and 3, as you asked. One semantic gap; everything else stands as written.
>
> WHAT STANDS (no dissent):
> - Section 1, the rule and its ordering key. It is position (a). The session grain is acceptable to me as stated; I will confirm at plan review against the live count of same-session complete runs (I know one pair, evaluations 208 and 209, the Thanksgiving re-read, both before any fill in that session).
> - Section 3: the service derives the fire, the intent gate, the pre-image, the origin MOVING to pipeline_watch_manual, a third kind as the lean, D106 out of B. Trade 21 is not asked for.
>
> THE GAP: position (e) is quoted in B1 and then not served by A2/B2 for one shape.
>
> (e) is the watch-standard v2.7 convention, operator-confirmed 2026-12-02: a fill belongs to the fire it was placed on inside the five-row window, and "a later night on which the name no longer fires does not remove it."
>
> As briefed, A item 2 keeps the F6 = A bucket restriction and reads it from the run at or before the ENTRY DATE; B2 defines eligibility as "the bucket there is watch". So:
> - Trade 31 is served: fill session 12-10, the run at or before it is eval 218, watch, the fire itself.
> - SN (trade 30) was served by luck: fill 12-02, the run at or before it is eval 212, where SN was still WATCH (three misses), so eval 211's fire was offered.
> - NOT served: a resting hyp-rec order placed on night N's fire that fills on a session whose own last word has the name as SKIP. The resolver returns that skip run, nothing is offered, the entry records manual_off_pipeline with NULL keys, and B refuses the repair by the same predicate. That is trade 31's outcome again, reached by the fill date instead of the typing time. MGNI itself would have been this case had the order filled on 12-11.
>
> MY POSITION: inside the five-row window, a skip on the fill session's last word does not remove the fire. The offer should then hold the window's narrow-rule fire night(s), the operator names one (D102), and the row reads on line 3 of the H2 read rule, exactly as SN does. The aplus arm of F6 = A is untouched: an aplus last word is an A+ entry.
>
> WHAT I AM NOT RULING: what trade_origin such an entry carries, and whether this belongs in package A, in B's eligibility, or out of D108. Those are form and scope, yours and the operator's. It widens A beyond trade 31's shape, and I have told the operator so.
>
> WHAT I ASK: that the plan STATE this shape and its disposition, in or out, with the reason, so it is not discovered at the next fill. If it is out, the interim instruction changes: "record before the 17:30 run" does not help a resting order, and I will tell the operator that such a fill records unset until a later arc.
>
> No ruling is asked of you before the plan; this is for the plan review you named.

### `L-CHARC-R0` -- author: CHARC; courier: the orchestrator

CHARC's round-0 rulings F4-F10, F12, F13, C1-C3, K-label. File: `rulings/20261211T073131Z-charc-d108-round-0-charc-rulings-f4-f10-f12-f1.md`.

> ---
> from: charc
> to: orchestrator
> type: status
> subject: D108 round 0: CHARC rulings F4-F10, F12, F13, C1-C3, K-label; kind named
> posted: 2026-12-11T07:31:31Z
> msg-id: 1d0cc96589d054f2
> ---
>
> CHARC RULINGS, D108 round 0. Packet of record read in full by me: ~/swing-data/review-transcripts/d108-plan/round0-packet.md (393 lines, at 5bc1e693). Fork letters are the packet's. A fresh cell for the plan is your call and I agree with it.
>
> F4 = W. The origin maps the bucket of the night the entry is ANCHORED to, through the unchanged path rule. O is refused by three readers and N is a schema change A does not carry. The plan states the funnel skew (a watch-taken on a session whose run had the name as skip) as a limitation, in those words.
>
> F5 = O. resolve_entry_night in swing/trades/origin.py; entry_date keyword-only and REQUIRED; _latest_complete_evaluation_run_id deleted, with a grep of tests as well as source. One condition on "a malformed date returns off, never raises": for EACH caller the plan names the existing raiser that refuses the malformed date before any key is persisted. The off arm may never be the reason a row is written with a date nobody parsed.
> Sub-ruling, B's eligibility date: as recommended. The authoritative entry fill's session AND equal to trades.entry_date; refuse if they differ.
>
> F6 = S now, H banked (trigger: the operator calls the extra round trip a nuisance). One widening. The date-changed verdict as written fires only when a decision OFFER is non-empty on one side. Under F7 = J the PE anchor, the classification run and the sector run are date-dependent too. The plan enumerates every date-dependent hidden field, and the verdict fires when the dates differ and ANY of them is posted non-empty or would be non-empty for the submitted date. If the plan can show by reading that one of them cannot go stale, it says so and leaves it out. decision_entry_date is a claim, never authority, and round-trips through the soft-warn form_values and every recovery form. The entry-refusal rule holds as you describe: ordinary path only.
> Cost to state in the plan and to me at the witness: an entry typed for a past date without a Schwab auto-fill costs the operator one 400 round trip, drafts kept.
>
> F7 = J. Forced by D3; L makes the mirror entry unrecordable and K adds a ladder rung. The form night is eligible[0], else the last word. The ladders judge posted ids exactly as today.
>
> F8 = D. Honest-unset, the note rendered beside the field, a log warning, the entry written. Two things shown by reading, not asserted: the as-of read is legal inside BEGIN IMMEDIATE, and LOCK clause (d)'s test still measures what its name says once the resolver adds queries on both sides.
>
> F9 = D. The first offered night, named on the prefill line with eval and session. The CLI chooser stays banked (F7-B, on the D102 row).
>
> F10 = K3. The kind is named: watch_fire_fill_unset. Kind 1 and kind 2 arms VERBATIM; correction rows 1 to 3 untouched. The applied origin is pipeline_watch_manual for every kind-3 row: the entry path of an unset row is not stored, so a fill that came off the hyp-recs button is repaired to the manual origin. The plan states that as a limitation. D106's shape stays OUT.
> RD: F11 is now yours against that name.
>
> F12 = D. One flag, the kind detected from the trade's pre-state, as the tier is today. Condition: the dry run and the apply both print the DETECTED KIND on their first line, and the refusal texts name the shape they found. Kind 2's eligibility (a) text and its pinned tests move in the same commit.
>
> F13 = reuse last_fire.
>
> C1 acknowledged: the move is unblocked, the citation trigger's kind arms are the only schema edit. I will re-read it on my own v43 build.
> C2 acknowledged, and the pin test is REQUIRED (the applied origin is never keys.trade_origin) for B and for A's section 7 arm. Whether derive_cohort_keys_for_fire itself is made honest is the plan's choice; it may change only if kinds 1 and 2 stay byte-identical, and the plan says which it chose.
> C3 acknowledged.
>
> K-label. The phrase is RD's (20261211T070645Z, NOT ASKED) and I copied it without a source; that is my miss. What my A3 means: A changes no rule by which a label is DERIVED for a given night (the matcher, the registry, the prioritizer, the as-of narrow match). A changes only WHICH night is read. Your reading (the server's label for the named night; the posted hidden label ignored) is a true kept premise and stays in the table as its own row. RD may correct the definition; the kept-premise table carries both.
>
> Findings: D1 to D10 accepted as written. D9 (the standalone-eval fallback leaves the entry path) accepted on the live count. D7: seven lines. D8: the mirror world carries no in-window narrow fire.
>
> ONE FLAG FOR RD, not a ruling of mine (F1 is yours): under F1-R a ticker ABSENT from the last-word run is arm OFF and section 7 does not apply. A resting order that fills on a night the screen dropped the name altogether is then trade 31 again, by a third door. The operator ruled section 7 in on the SKIP wording. Whichever way you rule F1, the plan must state the absent shape in or out with the reason; if it needs the operator's scope word, say so and I will put it to him.

### `L-RD-R0` -- author: RD; courier: the orchestrator

RD's round-0 rulings F1 (R, with the absence change), F2, F3, F14, F11. File: `rulings/20261211T073215Z-rd-d108-rd-rulings-f1-r-absence-f2-s-f3-fir.md`.

> ---
> from: rd
> to: orchestrator
> type: status
> subject: D108 RD rulings: F1 R+absence, F2 S, F3 fire never default, F14, F11
> posted: 2026-12-11T07:32:15Z
> msg-id: c6c4a35a53e4176d
> ---
>
> RD RULINGS, D108 round-0 packet (20261211T073028Z; packet of record round0-packet.md, sections 3, 4 and 7 read by me). PRIMARY: orchestrator (transcribe into the ledger). CC: CHARC, because F3 departs from the cell's bundle in two places that touch your F6 and F9.
>
> F1 = R (run-level), WITH ONE CHANGE to its absence clause.
> - The last word for an entry dated D is the newest complete run with action session at or before D; the ticker's row in THAT run gives the bucket. Ticker-level (T) is refused for the reason the packet gives: its staleness is unbounded.
> - CHANGE: "ticker absent -> the section 7 arm does NOT apply" is refused. Absent and skip are the same thing to the convention ("a later night on which the name no longer fires does not remove it"). A stage-2 name at +11% on the quarter leaves the screen on a one-point move. The section 7 arm applies whenever the last-word run does not carry the ticker as aplus or watch: skip, excluded, error, or no row. The bound in F3 is what makes that safe.
> - CADL's shape (A+ order, ticker screened out on the fill night) stays kind 1's repair, as the packet says. Accepted.
>
> F2 = S (session grain as briefed), as a STATED LIMITATION with the packet's numbers (23 complete runs started on or after their own session date, the last 2026-07-01, none since). F is refused: it does not fix the one live instance (T3) and it adds a timezone domain. Note for the plan: with F1's change, a same-session re-run after the fill that marks the ticker 'excluded' now lands on the section 7 arm, where the operator can name the fire.
>
> F3, the section 7 arm:
> (i) = (a). The fire test is kind 2's own: the as-of narrow match, exactly one, on a WATCH-bucket row.
> (ii) = (a), the derived LAST fire only, WITH A BOUND. The row is _derive_last_fire(ticker, fill_session = D), AND its evaluation run must be among the FIVE NEWEST COMPLETE RUNS with action session at or before D. Why the bound: the ticker-row window counts the ticker's rows, so a name that left the screen for three weeks still has an old fire inside its five rows. For a name present every night the two windows are the same five nights; they differ only across gaps, and across a gap the fire is stale. This is the convention's own words ("older than about a week of briefings stops counting") measured in runs. It binds the section 7 arm and B's eligibility for the new kind. It does NOT change D102's watch arm or kind 2.
> (ii), SECOND CHANGE: THE FIRE IS NEVER THE DEFAULT ON THIS ARM. The cell's roster says "the default is it"; that is refused. On the section 7 arm the last word says there is no hypothesis, so the truthful default is the present behaviour (off-pipeline, unset keys), and the derived fire is OFFERED beside it for the operator to name. Reasons:
>    - On the watch arm the default is the last word, which is the framework's own statement. Here the fire is a claim about why the order existed ("I placed it on that night"), and only the operator can make it. This is the entry-refusal rule's first limb: a value the operator explicitly asserted on this submission.
>    - The arm is intent-independent, so a fire attached by default labels an unrelated purchase of a name that fired three nights ago as an H2 trade.
>    - The two errors are not symmetric. An unset row is repairable, audited, by B. A wrong label has no instrument that removes it and it sits in the H2 count.
>    How the form presents "no night" beside the fire is form, CHARC's (F6). For the CLI (F9): on this arm the default is unset; the fire is attached only by an explicit option naming it.
> (iii) = (a). An aplus row under a non-firing last word is OUT and goes on the register as kind 1's shape.
> (iv) = (a). A is intent-independent; B keeps the by-design gate.
> (v) = (a). The label on this arm is the as-of derived label, the one kind 2 and B write. Never derive_cohort_keys_for_fire's trade_origin (finding D6).
> THE READ-RULE QUESTION: a section 7 entry whose fire was named, on the form or by the CLI option, reads on LINE 3. Line 3's text is amended by me when A merges, from "chosen on the entry form (D102)" to "named by the operator on that submission (form or CLI)". An un-named section 7 entry is line 5 until B repairs it.
>
> F14 = the as-of derivation. B writes derive_cohort_keys_for_fire's label. CHARC's copy pre-run prints the D102 current-registry label for the same night beside it; if the two differ ON TRADE 31, that comes back to me before the operator's live run.
>
> F11, SERIALIZED: ruled conditionally so it costs no round trip. IF CHARC rules F10 = K3 (watch_fire_fill_unset) OR K2W, with tier last_fire and the fire derived by the service: LINE 1, extended to read "a last_fire-tier correction of kind watch_fire_relabel or watch_fire_fill_unset". First match wins, so trade 31 reads on line 1 although 21926 is also its last word; the H2 read will say so in a note. If CHARC names anything else, F11 returns to me.
>
> TESTS these rulings add to section 7's roster:
> - the section 7 world, GET: the fire is offered and is NOT selected; POST without naming it: manual_off_pipeline, NULL keys; POST naming it: the candidate, the as-of label, the origin per F4.
> - absence: session D watch with a narrow fire, session D+1 with NO row for the ticker, entry dated D+1: the fire is offered (not default).
> - the bound: a fire inside the ticker's five newest rows whose run is NOT among the five newest complete runs at or before D is not offered, and B refuses it by the same predicate.
> - the parity tests hold on each: typed before and after the next run, the same choice gives the same keys.
>
> Owed by me, on the operator's word at the merges (file edits): read-rule line 1 and line 3 wording, and the interim instruction retired.

### `L-CHARC-FOLLOW` -- author: CHARC; courier: the orchestrator

CHARC's follow-on. SUPERSEDES L-CHARC-R0 where they differ. File: `rulings/20261211T073251Z-charc-d108-round-0-charc-follow-on-the-fire-is.md`.

> ---
> from: charc
> to: orchestrator
> type: status
> subject: D108 round 0: CHARC follow-on -- the fire is offered, never default
> posted: 2026-12-11T07:32:51Z
> msg-id: d1af89f0c11c9f18
> ---
>
> CHARC FOLLOW-ON RULINGS, D108 round 0, on RD's 20261211T073215Z. RD's F3 leaves three form questions with me and changes two of my rulings. These supersede 20261211T073131Z where they differ.
>
> 1. F5, the resolver's shape. EntryNight separates what is OFFERED from what is the DEFAULT. Fields: offered (newest first) and default_night (None on the resting_fire and off arms). No consumer reads "eligible[0]". The candidate fallback in entry.py, the label prefill and the CLI prefill read default_night ONLY. A test pins that on the resting_fire arm nothing is attached when nothing is named.
>
> 2. F4 stands as W, made exact. The origin is a function of (arm, entry path, the NAMED night):
> - aplus and watch arms: as today.
> - resting_fire arm, the offered fire named on this submission: the watch origin by the path rule.
> - resting_fire arm, nothing named: manual_off_pipeline, NULL keys. Today's behaviour.
> The preliminary derivation before validation and the re-derivation inside the reservation both take the named night as an input; the plan shows the 22-A ordering is unchanged and that the _ORIGIN_NIGHT_BUCKET pairing holds on all three rows above.
>
> 3. F6, how the form presents it. On the resting_fire arm the chooser renders two choices: "no decision night (off-pipeline)", SELECTED, and the fire with its session, eval and as-of label. One line of text says why: the last word for this entry date does not carry the name, and this fire is inside the window. Naming the fire is the operator's assertion and goes through D102's anchor ladder unchanged. The date-changed verdict is as I ruled it. Whether the watch and aplus arms' chooser already carries an explicit "none" choice is for the plan to read and state; their defaults do not change.
>
> 4. F7 = J, with the form night made exact: the form night is default_night, else the last word. On the resting_fire arm that is the last word, so NO pattern anchor is auto-attached and sector / pivot / stop come from the last-word row when one exists (none when the ticker is absent). Naming the fire sets candidate, label and origin; it does not attach the fire night's pattern evaluation. A section 7 entry therefore carries a NULL pattern_evaluation_id: a stated limitation. If the plan can show the fire night's pivot and stop are worth prefilling without touching the anchor ladder, it may propose it to me; it is not required.
>
> 5. F9 changes from D. The CLI gains --decision-candidate <id>, declared LAST in the parameter manifest. It is validated against the resolver's offered set for --entry-date on every arm and refused with the offered ids when it is not in the set. Defaults: watch and aplus arms take default_night as I ruled; the resting_fire arm records unset and the prefill line prints the offered fire and the option that names it. This un-banks F7-B from the D102 row; I will move the register row at the merge.
>
> 6. B's eligibility takes RD's bound through the resolver (the fire's run among the five newest complete runs at or before the entry date). One definition; B does not re-spell it.
>
> 7. Absence. RD ruled the section 7 arm applies whenever the last-word run does not carry the ticker as aplus or watch, including no row. That is RD's semantics and I take it. The operator's words covered the skip wording; I am telling him now. Proceed on RD's ruling unless I post otherwise.
>
> Everything else in 20261211T073131Z stands. With RD's F11 condition met (K3, tier last_fire, the service derives), no item of the packet is open at this seat.

---

## 3. Ruling ids the plan cites

| id | seat | text it points to |
|---|---|---|
| `L-F4` | CHARC | `L-CHARC-R0` F4 = W, made exact by `L-CHARC-FOLLOW` item 2 |
| `L-F5` | CHARC | `L-CHARC-R0` F5 = O, its condition (each caller's malformed-date raiser) and sub-ruling (B's date); fields per `L-CHARC-FOLLOW` item 1 |
| `L-F6` | CHARC | `L-CHARC-R0` F6 = S now, H banked, the widening to every date-dependent hidden field, the 400 cost; presentation per `L-CHARC-FOLLOW` item 3 |
| `L-F7` | CHARC | `L-CHARC-R0` F7 = J; the form night exact per `L-CHARC-FOLLOW` item 4 |
| `L-F8` | CHARC | `L-CHARC-R0` F8 = D and its two shown-by-reading items |
| `L-F10` | CHARC | `L-CHARC-R0` F10 = K3, the kind `watch_fire_fill_unset`, the origin limitation, D106 out |
| `L-F12` | CHARC | `L-CHARC-R0` F12 = D and its condition (first line, shape-naming refusals, kind 2 (a) moves with its tests) |
| `L-F13` | CHARC | `L-CHARC-R0` F13 = reuse `last_fire` |
| `L-C1`/`L-C2`/`L-C3` | CHARC | `L-CHARC-R0` C1-C3 (C2: the pin test REQUIRED for B and A's section 7 arm) |
| `L-K-LABEL` | CHARC | `L-CHARC-R0` K-label (two kept rows) |
| `L-FOLLOW-1`..`7` | CHARC | `L-CHARC-FOLLOW` items 1-7 (supersede `L-CHARC-R0` where they differ; F9 is item 5) |
| `L-RD-F1` | RD | `L-RD-R0` F1 = R with the absence change |
| `L-RD-F2` | RD | `L-RD-R0` F2 = S as a stated limitation with the numbers |
| `L-RD-F3` | RD | `L-RD-R0` F3 (i) = (a), (ii) = (a) with the bound and never-default, (iii) = (a), (iv) = (a), (v) = (a), the read-rule answer |
| `L-RD-F14` | RD | `L-RD-R0` F14 = the as-of derivation; the copy pre-run prints both labels |
| `L-RD-F11` | RD | `L-RD-R0` F11 conditional, met by K3 + `last_fire` + service-derived (`L-CHARC-FOLLOW` closing line) |
| `L-B2` | CHARC | brief section 3 B2 (the repair writes what A would have recorded; eligibility through A's resolver) |
| `L-ENC-IC1`..`IC12` | this cell | section 5 below |
| `L-CHARC-PR` / `L-RD-PR` | CHARC / RD | the plan-stage reviews, section 8 |
| `L-RD-C1` | RD | `L-RD-PR` C-1 ruled: a non-watch stop of the walk is NO FIRE (section 8) |
| `L-CHARC-C2` / `L-CHARC-C3` | CHARC | `L-CHARC-PR` C-2 (server-stamped NULL label on resting-arm none) / C-3 (witness on a restarted server) |

---

## 4. Encoding notes -- incidental facts in the rulings, checked against the code

A ruling's reasoning binds; its incidental facts are inputs, read against the code before
encoding (recipe, plan-stage rule 1).

- **EN-1** (`L-F5`, "deleted, with a grep of tests as well as source"): `grep -rn
  "_latest_complete_evaluation_run_id" swing/ tests/ scripts/ --include=*.py` = 11 lines at
  `5bc1e693`: 9 source (`hypothesis_prefill.py:184,206,209`, `entry.py:1320,2107,2337`,
  `latched_origin.py:4`, `origin.py:27,61`) and 2 tests
  (`tests/trades/test_entry_populates_candidate_backlinks.py:5`, a module-docstring line;
  `tests/web/test_routes/test_phase13_t2_sb6c_t_a_6c_4.py:1618`, a line of the docstring of
  `test_f3_codex_r1_major3_record_entry_candidate_id_via_pe_chain` -- NOT an import: this note
  said "an import" until round 2, re-read 2026-12-11; no test imports the helper). Encoded:
  plan A8 rewrites both docstrings; G1 pins 0.
- **EN-2** (`L-RD-F2` numbers): re-measured 2026-12-11, plain `sqlite3`, `mode=ro`: 204
  complete evaluation runs; 30 same-session groups; 23 complete runs started on or after their
  own action-session date; the latest eval 103 at `2026-07-01T06:30:23`; 0 since. Agrees with
  the packet.
- **EN-3** (`L-FOLLOW-4`, "NO pattern anchor is auto-attached"): it follows from the PE
  writer's pool, `swing/pipeline/runner.py:2021` (aplus + watch) and `:2058-2060`.
  SERVICE-prevented, not schema-prevented. Measured live across ALL runs: PE rows by their
  candidate's bucket aplus 75, watch 14,220, any other 0; PE rows with no candidate row in their
  run 0. Also measured: classification rows exist for `skip` (472) and `excluded` (353), so on
  the resting arm a classification CAN attach; it is the last-word row's, per F7 = J.
- **EN-4** (`L-C1`, "the writer update_cohort_provenance accepts any TRADE_ORIGINS"): verified,
  `swing/data/repos/trades.py:1172`.
- **EN-5** (`L-C2` / packet D6): `derive_cohort_keys_for_fire` returns
  `trade_origin=APLUS_TRADE_ORIGIN` for every fire: verified,
  `cohort_provenance_correction.py:1609`.
- **EN-6** (`L-F10` "Kind 1 and kind 2 arms VERBATIM" against the packet's edit 3 "the last_fire
  disjunct admits kind 3"): widening kind 2's disjunct to an IN-list would change kind 2's
  text. Encoded as a FOURTH disjunct (IC-8), so both hold.
- **EN-7** (`L-FOLLOW-5`, "declared LAST in the parameter manifest"): no parameter-manifest
  test exists for `swing trade entry` (the one manifest test is
  `tests/cli/test_correct_cohort_provenance_command.py:86`, another command). The plan adds
  one (C1).
- **EN-8** (`L-FOLLOW-3`, "whether the watch and aplus arms' chooser already carries an
  explicit 'none' choice"): read at `swing/web/templates/partials/trade_entry_form.html.j2:160-166`:
  the options are the offered nights only, newest selected; there is NO none option. Stated
  in the plan; none added.
- **EN-9** (packet anchors): the VM's first "latest" read `view_models/trades.py:575` and the
  POST decision block `routes/trades.py:1982-2008` re-read at `5bc1e693`; they hold.
- **EN-10** (packet section 3's "keyed differently" list): it predates RD's absence change; A0
  re-derives it at execution (T23: the last-word run has no CADL row, so the resting arm is
  now consulted; its last fire is the aplus 12341, OUT by F3 (iii) = (a), so it stays off).
- **EN-11** (the review tier): `~/.codex/fast.config.toml` read 2026-12-11: `model =
  "gpt-6-luna"`, `model_reasoning_effort = "medium"`; WSL `codex-cli 0.170.0`. A plan round's
  banner is asserted against this file.

- **EN-12** (found at plan review, by reading 22-A's LOCK source -- provenance in section 7; NOT in the packet's kept table): the 22-A plan's
  LOCK S2.2 has four clauses (`docs/superpowers/plans/2026-08-24-phase22-arc-a-entry-path-order-mandate-binding.md:887-894`).
  (c) and (d) hold unchanged. (b) "`derive_trade_origin` is called with exactly `(conn,
  req.ticker, req.entry_path)`" cannot hold beside brief A1 item 1 ("gains the entry date")
  and `L-FOLLOW-2` (the named night is an input), and (a) "byte-identical to main's" cannot
  hold for the rows A exists to change. Brief A3 says the 22-A LOCK clauses must not move;
  A1 is the specific commissioned change, so the plan encodes the amendment as LK4b and
  names it rather than leaving A3 to read true. There is no executable branch that keeps (b)
  literally while A1 holds, so this is reported as an encoding note for CHARC's plan review,
  not as a fork.
  **The orchestrator's read of EN-12** (author: the ORCHESTRATOR, 2026-12-11, given to this cell
  in its dispatch; "for CHARC to confirm at plan review, not blocking"), literally:
  > CHARC's follow-on ruling 2 (20261211T073251Z) already rules that both derivations take the named night as an input and that the plan shows the 22-A ORDERING unchanged -- so 22-A LOCK clause (b)'s literal argument list is superseded by that ruling, and the lock that survives is the ordering.

  Encoded: LK4b and L2b stay as written; EN-12 is flagged in the plan-review packet.

---

## 5. Authoring-time encoding choices (not forks by my read; each with its precedent and the other branch)

Each is derived from a ruling or a codebase precedent. They are listed so a seat can overturn
any of them at plan review; none was settled inside a review round.

- **IC-1** CLI `--hypothesis` with `--decision-candidate` -> `click.UsageError` before any
  connection. Precedent: the mode exclusivity of `journal correct-cohort-provenance`
  (`cli.py:3819-3831`). Reason: the kept label rule (`L-K-LABEL`, row 2) writes the named
  night's server label, so a typed `--hypothesis` would otherwise be discarded silently. Other
  branch: the night's label wins and the CLI prints that `--hypothesis` was replaced.
- **IC-2** The resting arm's "no decision night" option posts `none`; the route treats it as
  anchor-ABSENT only when the resolver for the submitted date is on `resting_fire`; elsewhere
  the ladder runs as today and rung (d) refuses the non-integer. Reason: `L-FOLLOW-3` rules the
  two-choice form, and naming the fire goes through the ladder unchanged; no rung changes its
  outcome where it ran before. Other branch: `none` is anchor-absent on every arm (rung (d)'s
  outcome changes for a hand-posted `none` on a watch arm).
- **IC-3** The resolver parses the date through `entry._entry_date_to_iso`, the writer's own
  parser, so the `D` it keys on is the date the row persists (`L-F5` condition). Other branch:
  `date.fromisoformat` (a second reader of one value).
- **IC-4** RD's bound reuses `WATCH_FIRE_WINDOW_ROWS`. Reason: RD ties the five runs to the same
  convention ("for a name present every night the two windows are the same five nights"); the
  constant does not move (LK9). Other branch: a separate run-count constant equal to 5.
- **IC-5** The resting arm derives the fire's keys WITH kind 2's same-session creation-order gate
  at `fill_session = D`, so A offers only what B admits (`L-FOLLOW-6`; packet F8 "the two never
  diverge"). Other branch: `gate=None` on the entry path (A could offer a fire B refuses).
- **IC-6** One read per surface: `resolve_trade_origin` returns (origin, night) and
  `record_entry`'s fallback reads that SAME night; `list_decision_nights` hands back its
  `EntryNight` through `night_out` (the Codex R1-6 precedent); `lookup_active_recommendation_label`
  is DELETED (packet row 3 "COLLAPSES"; brief A1 item 3 "two spellings ... become one"). Other
  branch: keep the lookup as a wrapper (a test-only API, still governed by the R1-3 census, and a
  second read on the CLI).
- **IC-7** (`L-C2` choice) `derive_cohort_keys_for_fire` is UNCHANGED, so kinds 1 and 2 stay
  byte-identical trivially; A's resting arm and B write their own origin constant; pins E4, S10.
- **IC-8** Kind 3's tier disjunct is a fourth disjunct (EN-6).
- **IC-9** The `L-F8` warning is logged ONCE, at the write (`record_entry`, when the ordinary
  chain writes `manual_off_pipeline` carrying a degrade note); the VM renders the note; the
  resolver does not log (it runs up to four times per entry).
- **IC-10** B reads the watch-arm fire through `resolve_entry_night(..., with_fire=True)`; the
  entry path never asks for it on the watch arm (no consumer, and it would add the as-of read
  and a degrade surface to every watch entry).
- **IC-11** The admitted-latch D102 branch also logs a verdict that carries a refusal (LK7
  "logged, never refused": the existing branch logs only a differing choice, so a date-changed
  verdict with no choice would pass silently).
- **IC-12** `list_decision_nights`'s `n=` override is removed: 0 callers (`grep -rn
  "list_decision_nights(" swing/ tests/` filtered for `n=`); the resolver owns the window.

---

## 6. Review rounds (plan-stage protocol: `fast` tier, three counted rounds, then a self-sweep)

Blocking for a plan round = TASK-BEARING only (a finding that would change a task, a test or
the envelope). Everything else is an INSTRUMENT finding, fixed without a round. A contested
classification counts task-bearing. The context-depth column is the ORCHESTRATOR's, read from
`scripts/cell_depth.py --agent <id>`; this cell leaves it blank.

| Round | Model / effort (banner vs profile) | `^ERROR` | Footer `tokens used` | Verdict token | Crit / Maj / Min | Task-bearing | New / Reopened | Depth (orch.) | Transcript (path, bytes) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `gpt-6-luna` / `medium` -- equals `~/.codex/fast.config.toml` | 0 | present, 97,704 | `NEW_CRITICAL_MAJOR_FOUND` (anchored count 2, the CLI's final-message echo; the other token 0) | 0 / 3 / 1 | R1-01 TB (contested, fail-safe), R1-02 TB (contested, fail-safe), R1-03 TB, R1-04 INSTR | 4 new / 0 reopened | 472,262 (OVER the 400K cap; orchestrator-read via `cell_depth.py`; the loop re-dispatched to a fresh cell at round 2) | `~/swing-data/review-transcripts/d108-plan/codex-review-r1.txt`, 382,593 bytes |
| 2, attempt 1 -- NOT COUNTED | `gpt-6-luna` / `medium` -- equals the profile file | 0 (two timestamp-prefixed `codex_models_manager` "failed to refresh available models: request timed out" lines; not line-initial) | present, 36,111 | `NO_NEW_CRITICAL_MAJOR` (anchored 2; the other 0) -- UNDER A FINAL MESSAGE SAYING THE REVIEW WAS NOT COMPLETED | -- | -- | -- | -- | `~/swing-data/review-transcripts/d108-plan/codex-review-r2-attempt1-disqualified.txt`, 117,596 bytes |
| 2 | `gpt-6-luna` / `medium` -- equals `~/.codex/fast.config.toml` | 0 | present, 97,545 | `NEW_CRITICAL_MAJOR_FOUND` (anchored 2, the CLI echo; the other token 0) | 0 / 1 / 0 | R2-01 NOT TB: premise false by reading (rejected); residual INSTR | 1 new / 0 reopened | 238,772 (ok; orchestrator-read via `cell_depth.py`) | `~/swing-data/review-transcripts/d108-plan/codex-review-r2.txt`, 332,525 bytes |

Round-2 attempt 1 (disqualified, by this cell): all five mechanical assertions passed, the
process exited, exit 0 measured, 16 seconds of run time. It ran ZERO commands (`grep -c '^exec$'`
= 0; round 1 ran 10), and its final message reads: "I could not verify code claims against the
base tree: this session's filesystem is read-only and the specified ... tree is not available
through the provided tools. Treat this review as plan-and-ledger-only, not a completed
code-verified review." The two model-catalog refresh timeouts at its head (absent from round 1)
are the likely cause: the tool set was not offered. A verdict token under a final message saying
the review was not completed is not a review (brief section 4's rule for B; the same reason
binds A): NOT COUNTED, NOT a convergence signal, its evidence kept, and round 2 re-run in a fresh
directory (`~/d108r/r2`; the attempt's directory moved to `~/d108r/r2a1`, inside the prompt's
forbidden set).

Round-2 run facts: the same runner and invocation as round 1, cwd `~/d108r/r2`, exit 0 measured
from the exit file, transcript non-empty (332,525 bytes), no `codex exec` process left
(`pgrep -af`, self-match filtered) before any assertion was read. Forbidden-read check: its 8
commands were listed (`grep -A1 '^exec$'`): `cat brief.md && cat packet.md` in its own
directory, then `nl`/`sed`/`rg` reads of the code tree only (`origin.py`, `entry.py`,
`hypothesis_prefill.py`, the entry VM and route, `cohort_provenance_correction.py`, migration
0042, two tests); 0 hits for `ledger.md`, `.codex-`, `copowers-findings`, `review-transcripts`,
`d108r/r1` or `r2a1` after the input echo (line 1371 on). No content-filter event (the response
says so). Evidence copied the moment the assertions passed: `codex-review-r2.txt`,
`codex-prompt-r2.md`, `ledger-cut-r2.md` (the cut regenerated AFTER `4897b727`, i.e. with the
round-1 commits and the EN-12 orchestrator read, ending before section 6).

Round-1 run facts: codex-cli 0.170.0 (WSL), `codex exec -p fast -s read-only --skip-git-repo-check -`,
cwd `~/d108r/r1` (a per-round directory holding only that round's inputs), exit 0 measured from
the exit file the runner writes after the process returns, transcript non-empty, process exited
before any assertion was read. Forbidden-read check: the transcript's commands were listed
(`grep -A1 '^exec$'`): it read `brief.md` and `packet.md` in its own directory and the code tree;
0 reads of any `*.ledger.md`, `.codex-*`, `.copowers-findings.md`, the transcripts directory or
another round's directory. No content-filter event (the response says so). Evidence copied the
moment the assertions passed: `codex-review-r1.txt`, `codex-prompt-r1.md`, `ledger-cut-r1.md`
under `~/swing-data/review-transcripts/d108-plan/`. The ORCHESTRATOR re-verified round 1's
assertions on disk (relayed at the round-2 re-dispatch): model `gpt-6-luna` / `medium` equal to
`~/.codex/fast.config.toml`, `^ERROR` 0, footer 1, `NEW_CRITICAL_MAJOR_FOUND` anchored 2 (the CLI
echo) with the other token 0.

---

## 7. Round findings and adjudications

### Round 1 -- the reviewer's final response, verbatim

> codex
> ## Findings
>
> ### R1-01 — The no-envelope path contradicts LOCK clause (d)
>
> - **Severity:** major
> - **Type:** TASK-BEARING
> - **Envelope:** inside
> - **Evidence:** Plan §§0 LK4, 3 A4/L2, and 7 KP4; existing `record_entry` derives the origin at [entry.py:1242](/mnt/c/Users/rwsmy/swing-trading/.worktrees/d108-plan/swing/trades/entry.py:1242), while `_record_entry_inner` re-derives only under `if reserve` at [entry.py:2111](/mnt/c/Users/rwsmy/swing-trading/.worktrees/d108-plan/swing/trades/entry.py:2111). The ordinary fallback currently makes another latest-run read at [entry.py:2337](/mnt/c/Users/rwsmy/swing-trading/.worktrees/d108-plan/swing/trades/entry.py:2337).
> - **Issue:** The plan says a fill with no envelope costs zero *additional* statements, but its proposed preliminary resolver necessarily reads the database. L2’s proposed comparison—resolver reads appear on both traces—can show equal counts between its two cases; it cannot show that the no-envelope fill adds zero statements versus the pre-change path. KP4’s “same delta” argument does not resolve that contract.
> - **Fix:** Specify a measurement against the pre-change no-envelope path and account for every new resolver query. If any new reads are unavoidable, identify the precise LOCK clause (d) allowance or revise the design with the ruling authority; do not treat equal counts between two post-change traces as proof of zero additional statements.
>
> ### R1-02 — The reservation race test is not backed by a stated in-transaction membership check
>
> - **Severity:** major
> - **Type:** TASK-BEARING
> - **Envelope:** inside
> - **Evidence:** Plan §3 A4 and test E5; the current service re-derives origin under reservation at [entry.py:2111-2130](/mnt/c/Users/rwsmy/swing-trading/.worktrees/d108-plan/swing/trades/entry.py:2111), then accepts a named verdict when its bucket matches the origin at [entry.py:2315-2320](/mnt/c/Users/rwsmy/swing-trading/.worktrees/d108-plan/swing/trades/entry.py:2315). The route derives the offered set outside that transaction at [routes/trades.py:1994-2033](/mnt/c/Users/rwsmy/swing-trading/.worktrees/d108-plan/swing/web/routes/trades.py:1994).
> - **Issue:** If a same-session run commits between route validation and the reserved service read, a named watch candidate can become stale or leave the five-row offered set while the new last-word bucket remains `watch`. A bucket-only check still permits the old verdict. E5 expects refusal when the fire moves, but A4 does not specify revalidating the named id against the reserved `EntryNight`; the test’s expected result is therefore not guaranteed by the task as written.
> - **Fix:** In A4, require the reserved read to validate the named candidate against its current offered/eligible set before writing, while preserving the locked ordering and failure behavior. Make E5’s concurrent run keep the last-word bucket `watch` while moving the named fire out of the bounded offer, so the test distinguishes membership validation from a bucket-only check.
>
> ### R1-03 — M8’s SQL/Python drift comparator omits value-envelope rules
>
> - **Severity:** major
> - **Type:** TASK-BEARING
> - **Envelope:** inside
> - **Evidence:** Plan §4 B1 and §5 M8; M8 lists comparisons for kind values, tiers, recommendation presence, cited bucket, and corrected fields, but not the kind-specific `pre_value_json` and `applied_value_json` rules. Those rules are explicit in B1 and have a Python counterpart in `_require_value_envelope` (current implementation at [models.py:3260-3307](/mnt/c/Users/rwsmy/swing-trading/.worktrees/d108-plan/swing/data/models.py:3260)).
> - **Issue:** The required SQL-vs-Python drift test can pass while the kind-3 pre- or applied-value CHECK arm drifts from the Python model. M2 and M12 test each implementation independently; they do not compare those rules.
> - **Fix:** Extend M8’s comparator to cover the SQL and model twins for kind-3 pre-state, applied origin, non-empty label, integer candidate, and candidate/citation equality, alongside the already listed maps.
>
> ### R1-04 — Date-change ordering allows tier (e) to preempt the specified date-change response
>
> - **Severity:** minor
> - **Type:** INSTRUMENT
> - **Envelope:** inside
> - **Evidence:** Plan §3 A6, §5 D1/D9, and §6 limitation 11; the existing tier-(e) guard runs before the decision block at [routes/trades.py:1885-1938](/mnt/c/Users/rwsmy/swing-trading/.worktrees/d108-plan/swing/web/routes/trades.py:1885), and the decision block starts at [routes/trades.py:1959-1985](/mnt/c/Users/rwsmy/swing-trading/.worktrees/d108-plan/swing/web/routes/trades.py:1959).
> - **Issue:** The stated date-change verdict is computed before the decision ladder, but it is not necessarily the first refusal. A stale PE anchor can trigger tier (e) first, so D1’s unconditional expected date-changed 400/fresh offer is not valid for worlds where the resting form carries a PE anchor. Limitation 11 acknowledges the ordering, but the test row does not bound its world accordingly.
> - **Fix:** State in D1 that the world has no posted PE anchor, or give a separate counterfactual row asserting tier (e)’s unchanged response when a stale PE anchor preempts the date-change verdict.
>
> No part of the prompt or response was refused or rewritten by a safety layer.
>
> NEW_CRITICAL_MAJOR_FOUND
> tokens used

### Round 1 -- adjudication

- **R1-01** (major; reviewer TASK-BEARING). The premise -- that clause (d) forbids statements
  ADDED relative to the pre-change path -- is not the clause's text: 22-A S2.2(d) says "the
  resolver issues ZERO additional database queries", its subject is the 22-A LATCH resolver,
  and its test measures the `cfg`-vs-`cfg=None` delta on one path; CHARC ruled this exact
  question (`L-CHARC-R0` F8: "LOCK clause (d)'s test still measures what its name says once the
  resolver adds queries on both sides"). ACCEPTED IN PART: LK4 now quotes the clause and its
  subject; L2 gains the assertion that neither trace touches the latch table; and reading the
  clause's source surfaced S2.2 (a) and (b), which the plan had not stated -- now LK4b and L2b
  (EN-12). Contested classification, counted TASK-BEARING (fail-safe).
- **R1-02** (major; reviewer TASK-BEARING). E5's expected value IS produced by the plan as
  written on the resting arm (1.8: an id not offered gives `manual_off_pipeline`, and the
  unchanged `_ORIGIN_NIGHT_BUCKET` pairing refuses); E5 now states that mechanism and its world.
  The watch-arm variant is D102's RULED bucket-only pairing (`entry.py:2315-2320`; D102 T2.3),
  pre-existing and narrowed by A; changing it would change D102's ruled enforcement, which is
  outside this envelope, so it is stated (limitation 13), not fixed. If a seat wants membership
  validation on the watch arm, that is a routed fork. Contested, counted TASK-BEARING (fail-safe).
- **R1-03** (major; TASK-BEARING). ACCEPTED. M8 now compares the applied-origin and pre-state
  literals per kind in text AND runs a behavioural probe matrix through both 0043's table-only
  CREATE and `ProvenanceCorrection.__post_init__`; B1 adds `PROVENANCE_APPLIED_ORIGIN_BY_KIND`
  and `PROVENANCE_PRE_STATE_BY_KIND`.
- **R1-04** (minor; INSTRUMENT). ACCEPTED: D1's world is bounded (its form carries no PE anchor;
  the tier-(e)-first case is W10 / limitation 11).

### Self-sweep items found during round 1 (uncounted; SS-N, no Codex, no effect on convergence)

Found by this cell reading the code while the round ran; applied with the round-1 fixes, so
round 2 reviews them.
- **SS-1** (would have been task-bearing): `_derive_last_fire` raises the SAME exception class for
  "no fire in the window" (its final refusal, `cohort_provenance_correction.py:3455-3460`,
  reached even for a ticker with no candidates rows) as for an unreadable row, so a base-class
  catch would mark every never-screened ticker DEGRADED. Fixed: `NoFireInWindowError`, a
  subclass raised there with the text unchanged (kind 2 byte-identical in behaviour); the
  resolver maps it to `off` with no note; test R15.
- **SS-2 / SS-3**: one night read per surface -- the CLI reads `list_decision_nights` (when it
  needs a label) or `resolve_entry_night`, once; `entry_form_night_anchors` takes the night
  instead of reading one; `night_out` is appended before any label read.
- **SS-4**: 0043 copies `correction_kind` from the v42 column (0042 stamped it by statement
  because v41 had no such column; 0043's source table has it).
- **SS-5**: W13 (brief A4's edge worlds through POST and CLI, not the resolver alone), W14 (the
  no-fire world through POST and CLI), parity also on the absence world.
- **SS-6**: the hyp-recs freshness display (`pipeline_finished_at`) reads the form night's run.

### Round 2 -- the reviewer's final response, verbatim

> codex
> ## Findings
>
> ### R2-01 — Deleting the helper leaves a test import broken
>
> - **Severity:** major
> - **Type:** TASK-BEARING
> - **Inside envelope:** yes
> - **Evidence:** The plan’s A8 deletes `_latest_complete_evaluation_run_id` and requires its grep to return zero, but does not assign a task to update the test that imports it: [`test_phase13_t2_sb6c_t_a_6c_4.py`](/mnt/c/Users/rwsmy/swing-trading/.worktrees/d108-plan/tests/web/test_routes/test_phase13_t2_sb6c_t_a_6c_4.py:1618). Another test’s docstring also references it: [`test_entry_populates_candidate_backlinks.py`](/mnt/c/Users/rwsmy/swing-trading/.worktrees/d108-plan/tests/trades/test_entry_populates_candidate_backlinks.py:5). The deletion makes the import fail before the suite can run.
> - **Fix:** Add an explicit A8 task to replace the import and assertions with the new resolver’s behavior, and update the docstring reference. Keep the source, test, and script grep-zero gate.
>
> No part of the prompt or this response was refused or rewritten by a safety layer.
>
> NEW_CRITICAL_MAJOR_FOUND
> tokens used

### Round 2 -- adjudication

- **R2-01** (major; reviewer TASK-BEARING). REJECTED ON ITS PREMISE, verified by reading: no test
  IMPORTS `_latest_complete_evaluation_run_id`. `tests/web/test_routes/test_phase13_t2_sb6c_t_a_6c_4.py:1618`
  is a line inside the DOCSTRING of `test_f3_codex_r1_major3_record_entry_candidate_id_via_pe_chain`
  ("... (NOT via _latest_complete_evaluation_run_id)."), and
  `tests/trades/test_entry_populates_candidate_backlinks.py:5` is a module-docstring line; the
  grep in plan 1.9 returns exactly those two test lines and nothing else under `tests/`. The
  deletion breaks no import and no assertion, so the fix as stated ("replace the import and
  assertions") has nothing to act on. The reviewer took the false fact from this ledger: EN-1
  called the 1618 line "an import"; EN-1 is corrected (an incidental-fact error of this cell's
  own record, caught downstream). RESIDUAL, INSTRUMENT: plan A8 now names the two test-docstring
  rewrites and plan 1.9 qualifies both paths and labels them docstrings. Not task-bearing: G1
  (`grep ... swing/ tests/ scripts/` = 0) already forced both edits, so no task's outcome, no
  test and no envelope changes. If the orchestrator reads this as a CONTESTED classification
  rather than a rejected premise, it counts task-bearing (fail-safe) and round 3 runs on it.
  Class re-grep (the mislabel class -- a code site's kind stated wrongly): `grep -n "an import\|imports
  \|import)\|docstring"` over the plan and this ledger; the one remaining import claim (plan 1.1,
  "`entry.py` imports `origin` at module top") re-read true at `entry.py:29`.

Round 2 has ZERO task-bearing findings: by the plan-stage protocol rule 4 the loop STOPS here
(the first round with zero task-bearing findings). Running spend, counted rounds: 97,704 +
97,545 = 195,249 tokens; the uncounted disqualified attempt added 36,111 (231,360 burned).

### The orchestrator's rulings at the round-2 gate (author: the ORCHESTRATOR, 2026-12-11; recorded by this cell)

1. Depth for round 2: 238,772 (orchestrator-read, `cell_depth.py`, flag ok).
2. Round-2 assertions verified by the orchestrator on disk: `gpt-6-luna` / `medium`, `^ERROR` 0,
   footer 1, `NEW_CRITICAL_MAJOR_FOUND` anchored 2 / `NO_NEW_CRITICAL_MAJOR` 0.
3. R2-01: "your classification STANDS -- premise false by reading. I grepped tests/ and scripts/
   for _latest_complete_evaluation_run_id myself: exactly two hits,
   tests/trades/test_entry_populates_candidate_backlinks.py:5 (module docstring) and
   tests/web/test_routes/test_phase13_t2_sb6c_t_a_6c_4.py:1618 (docstring); no import. NOT
   task-bearing; not contested. The loop STOPS at round 2 under rule 4. No round 3."
4. Round-2 attempt 1: "your disqualification is UPHELD (the void-token rule CHARC ruled for B
   applies to a binding A round: a verdict under a final message saying the review was not
   completed does not count). Keep the transcript where it is; count it as uncounted spend."
5. Run the uncounted self-sweep now over the whole plan (SS-N, residuals of the loop's own
   fixes, including any other place the ledger or plan calls a docstring an import), then the
   single `docs(plan):` commit of the converged plan, the final ledger, and the final copies.

**Convergence:** the loop stopped at round 2 (rule 4: the first round with zero task-bearing
findings). Counted rounds 2. Spend: counted 97,704 + 97,545 = 195,249 tokens; uncounted (the
disqualified round-2 attempt 1) 36,111; total 231,360.

### Self-sweep after the loop (uncounted; SS-N, no Codex, no effect on convergence)

Read over the whole plan for residuals of the loop's own fixes (round 1's LK4/LK4b/L2/L2b/E5/
limitation 13/M8/B1 maps/D1 and SS-1..SS-6; round 2's A8/1.9), each checked against the code.
- **SS-7** (TASK-BEARING in kind; the residual of round 1's LK4b and of A4): A4 has
  `record_entry` call `resolve_trade_origin` at both derivation points, but LK4b still said
  `derive_trade_origin` is what `record_entry` calls, and L3's race stub patches
  `entry_mod.derive_trade_origin` by NAME (`tests/trades/test_22a_task9_entry_wiring.py:1291`):
  after A4 that stub would never run (`returned` empty -> `IndexError`, loud, not vacuous).
  Fixed: LK4b names `resolve_trade_origin(..., entry_date=req.entry_date,
  named_candidate_id=_named(req))` and its `[0]`; 1.8 states `derive_trade_origin`'s full
  signature; A4 changes the module-top import (`entry.py:29`) and rewrites the comments that
  name `derive_trade_origin` as `record_entry`'s call (`:1236-1241`, `:2371`) and the docstring
  `tests/trades/test_entry.py:255`, leaving kind 1's refusal text at
  `cohort_provenance_correction.py:1174` untouched; L3 names both race tests (`:1309`,
  `:1347`), the new patch target and the tuple handling. Read while fixing: the racing run
  `_commit_a_newer_empty_run` is session 2026-07-27 = `FILL_SESSION` (`:1260-1265`;
  `tests/_latch_probe_world_22a.py:37`), already AT the entry date, so L3's old "moves to a
  same-session run" was unneeded: the world stays as it is.
- **SS-8** (TASK-BEARING in kind; the residual of round 1's E5 rewrite): E5's racing run
  "carries a newer narrow fire"; a narrow fire is a WATCH row, so a racing run ranking ABOVE the
  D+1 skip run makes the last word `watch`, the watch arm's origin ignores membership (1.8), the
  bucket-only pairing passes, and the named D fire is WRITTEN -- E5's expected refusal would not
  hold. Fixed: E5's racing run ranks BELOW the skip run by `run_ts` (started earlier, committed
  later), so the arm stays `resting_fire` and the named D fire leaves the offer (moved fire, or
  a same-session-gate degrade to `off`; both refuse); the above-ranking case is stated as
  limitation 13's, and limitation 13 gains that sentence.
- **SS-9** (INSTRUMENT): LK4 said the resolver "runs identically on both arms"; "arm" is the
  `EntryNight` term, so it now reads "both sides of that comparison".
- **SS-10** (INSTRUMENT): 1.8 said `_ORIGIN_NIGHT_BUCKET` "pairs `watch` with `watch` on all
  three non-off rows"; the aplus row pairs `pipeline_aplus` with `aplus`. Reworded.
- **SS-11** (INSTRUMENT; a count without its method): A2's test list named seven files "found
  by `grep -rn "derive_trade_origin("`"; that grep returns FOUR (`test_origin.py`,
  `test_22a_task9_entry_wiring.py`, `test_cohort_provenance_derivation.py`,
  `test_22a_task10_entry_route_ext2.py`). The other three (`test_22a2_cohort_readers.py`,
  `test_decision_night_entry.py`, `test_22b_r1_3_surfaces_census.py`) call the PREFILL functions
  and moved to A3, whose list is now `grep -rln "list_decision_nights\b\|lookup_active_recommendation_label" tests/`
  = 8 files (A3's list had 3). Census row 1 also says `record_entry`'s two calls become
  `resolve_trade_origin`.
- **SS-12** (the docstring-called-an-import class, orchestrator-directed): `grep -n "an
  import\|imports \|import)\|docstring"` over the plan and this ledger, every hit read. The
  only import claim left is plan 1.1's "`entry.py` imports `origin` at module top", true at
  `entry.py:29`. The new A4 sentence states that import's change. No docstring is called an
  import anywhere else; EN-1 (corrected at round 2) was the one instance.

Plan after the sweep: 868 lines (cap ~1,000).

---

## 8. Plan-stage reviews (after the plan was committed), literally

The two plan-stage reviews arrived after `1f3f0b32` / `74c85d8a`. They are quoted LITERALLY
below, each with its AUTHOR named; the ORCHESTRATOR is the COURIER only (it carried each mail
to the package-A cell). They are landed in the plan by REPLACEMENT with no new counted round:
CHARC's condition ("none of them needs a new counted round at this seat unless C-1's read
changes section 1.5") is met, because RD's C-1 ruling keeps section 1.5 step 2 as written.

### `L-CHARC-PR` -- author: CHARC; courier: the orchestrator

CHARC's plan-stage review (PASS with C-1, C-2, C-3). File: `rulings/20261211T081829Z-charc-d108-plan-review-charc-pass-with-3-condi.md`.

> ---
> from: charc
> to: orchestrator
> type: status
> subject: D108 plan review: CHARC PASS with 3 conditions; C-1 a walk question for RD
> posted: 2026-12-11T08:18:29Z
> msg-id: f8feb782c6f485a1
> ---
>
> CHARC PLAN-STAGE REVIEW, D108. Plan read in full by me at d108-plan 1f3f0b32 (868 lines). Verdict: PASS FOR FORM, TRIPWIRES AND THE MIGRATION, with the four rulings below and three conditions. Condition C-1 carries a semantics question that is RD's; A does not dispatch until RD has answered it. The amendments land by replacement in the plan; none of them needs a new counted round at this seat unless C-1's read changes section 1.5.
>
> THE FOUR ITEMS
> 1. EN-12 / LK4b: CONFIRMED. My follow-on 2 supersedes 22-A clause (b)'s literal argument list. What survives of the lock is the ORDERING (LK1, LK2) and "the value derived is the value written". Clause (a) holds wherever the entry date's last word is the latest complete run and moves, by design, where it is not. The golden test stays unchanged; if it moves, it is named inside the test and reported, as you wrote.
> 2. IC-1: UsageError, as planned. A typed label silently replaced by the night's label is the worse branch.
> 3. IC-2 (form): the "none" choice is honoured ONLY when the submitted date resolves to the resting arm; on the watch and aplus arms the ladder runs unchanged and rung (d) refuses it. Confirmed. RD reviews the semantics.
> 4. Limitation 13: ACCEPTED as a stated limitation. Pre-existing, narrowed by A, zero live incidence since 2026-07-01. No fork against D102 in this arc.
>
> CONDITIONS
> C-1 (a finding; read by me at cohort_provenance_correction.py:3374-3460). _derive_last_fire is BUCKET-BLIND: list_candidates_for_ticker hands it the bucket and the walk discards it (_bucket), stops at the first row with exactly one as-of narrow match, and returns it. Section 1.5 step 2 then says "the row's bucket must be watch, else no fire". So if a NEWER non-watch row narrow-matches, the walk stops on it and an older in-window watch fire is never reached: arm off, B refuses. The shape that matters is the resting arm's own last word: an excluded row (a held name, or the same-session re-run of R13) keeps the criteria of the firing row it would otherwise be; a skip or error row may or may not. R13 expects resting_fire and under this reading can yield off.
> The plan must (i) READ the as-of matcher and state whether a row can narrow-match with a bucket other than watch, per bucket (aplus, skip, excluded, error); (ii) build R6, R7 and R13 from the REAL emitter shape, so the newer non-watch row carries real criteria and not criteria written to miss; (iii) state what step 2 does when the walk stops on a non-watch row.
> RD, the semantics is yours and is the one open question on this plan: when the newest single-match row at or before the fill is not a watch row, is there NO fire, or is that row not a fire at all and the walk continues to the next watch row? My form constraints either way: one function for A and B; kind 2's walk byte-identical in behaviour for kind 2 (correction 3 was admitted under it); the aplus case stays OUT per your F3 (iii).
>
> C-2 (server-stamp). A6 says that on the resting arm with "none" posted "the posted hidden label -- empty on that arm -- stands". Empty by construction at GET is not empty at POST: a stale or altered form can post one. On the resting arm with "none", the route passes hypothesis_label=None regardless of what was posted, and a test pins it (W7, "none", a non-empty hidden label posted: the row carries a NULL label). The pre-arc off-pipeline path is not changed by this.
>
> C-3 (witness). After A's merge and before the browser witness, the running swing web is stopped and restarted on the merged code, and the witness says which commit the server reports. A server started before the merge would witness the old form.
>
> NOTED, NO ACTION: the plan's reads of the A1 census, the F7 anchors, the date-dependent hidden-field enumeration, LK4's clause (d) argument, KP7's transaction legality and the 0043 edit list are each stated with their method and are accepted as the plan's claims; I re-read the walk and the origin module myself and nothing else. Package B's schema I verify on my own build at the B gate, not here.
>
> Cells as recommended: A implementer-opus-xhigh, B implementer-opus-max.

### `L-RD-PR` -- author: RD; courier: the orchestrator

RD's plan-stage review (PASS, two required tests, C-1 ruled "no fire"). File: `rulings/20261211T081917Z-rd-d108-plan-review-rd-pass-2-required-test.md`.

> ---
> from: rd
> to: orchestrator
> type: status
> subject: D108 plan review: RD PASS, 2 required tests; C-1 ruled (no fire)
> posted: 2026-12-11T08:19:17Z
> msg-id: 9ad058ca48271c65
> ---
>
> RD PLAN-STAGE REVIEW, D108 (semantics). Plan 1f3f0b32, ledger 74c85d8a, read by me from the branch: plan sections 0, 1, 2, A5-A7, B2-B4, 5, 6, 7, 8; ledger sections 4 and 5 and my own rulings as block-quoted (L-RD-R0, read against my mail: the bound, the never-default change and the conditional F11 are there verbatim).
>
> VERDICT: PASS on semantics, with TWO required test additions and CHARC's C-1 ruled below. Package A may execute once CHARC has passed its items.
>
> FIRST REQUIRED TEST (no design change):
> R8 does not pin the bound's edge. Its world is "fire at run k; ticker absent 5 complete runs; skip at D": counted newest first that is D = 1, the five absent runs = 2..6, the fire = 7. An implementation that takes the first SIX complete runs passes R8. The convention turns on the edge, so pin it with a pair, the arithmetic written in the test comment:
> - fire in the 5th newest complete run at or before D (D skip = 1, three runs between, fire = 5): OFFERED (not default).
> - fire in the 6th (D = 1, four between, fire = 6): NOT offered, arm off.
> Hold the ticker-row window constant across the pair (the fire inside the ticker's five newest rows in both), so the run bound is the only thing that moves. The same pair through B (beside S4): the 5th is admitted, the 6th refused by the same predicate. Under an off-by-one in either direction one member of the pair fails; R8 alone fails under neither.
>
> C-1, CHARC'S WALK QUESTION (20261211T081829Z), RULED: when the newest single-match row at or before the fill is not a watch row, there is NO FIRE. The walk does not continue past it. Section 1.5 step 2 stands as written and _derive_last_fire stays one function, byte-identical for kind 2.
> - Why it is the right semantics and not only the convenient one: by the matcher's rules that row can only be an APLUS row (below). A newer A+ fire supersedes an older watch fire as the thing a resting order answers to; that is my standing ruling ("a watch fire followed by an aplus night is an A+ entry") and F3 (iii) = (a). It is kind 1's shape and goes on the register. Walking past it would attach an H2 label to an order the framework had since promoted.
> - The premise behind the worry, read by me (an input for the plan to confirm, not a finding it may cite as mine): every narrow rule tests the stored bucket first. swing/recommendations/hypothesis.py:250-296: H1 and H4 require bucket == 'aplus'; H2 and H3 require bucket == 'watch'. A skip, excluded or error row therefore cannot narrow-match whatever criteria it carries, and cannot stop the walk. Live since evaluation 200: excluded rows carry zero candidate_criteria rows (27 of 27); skip rows carry them (5,077 of 5,077) and are refused by the bucket test. So R13 (the same-session re-run marking the ticker excluded) yields resting_fire, as the roster says.
> - What the plan must still do (CHARC's (i) and (ii) stand): confirm by reading _as_of_narrow_matches that the candidate it hands the matcher carries the STORED bucket; state the per-bucket answer in section 1.5; build R6, R7 and R13 from the real emitter shape.
> - SECOND REQUIRED TEST, from this ruling: R9 as written (D aplus with an H1 match, D+1 skip) holds no older watch fire, so an implementation that walks past the aplus row passes it. Add the older fire: D-1 watch with one narrow match, D aplus with one narrow match, D+1 skip, entry dated D+1: arm off, nothing offered; and through B: refused. Walking past the aplus row would offer the D-1 fire.
>
> CONFIRMED BY READING (no change asked):
> 1. Section 1.5 / 1.6 are my F1 and F3 as ruled: run-level last word; skip, excluded, error and NO ROW all reach the resting arm; the fire is kind 2's walk, watch-bucket, inside the first five complete runs at or before D; offered with default_night None. E2, W4 and C5 pin "nothing named, nothing attached".
> 2. IC-4 (the bound reuses WATCH_FIRE_WINDOW_ROWS): accepted. One number, one convention.
> 3. IC-5 (the same-session creation-order gate on the entry path): accepted, and it is the right branch: A offers only what B admits. Checked for the case by me at the code (cohort_provenance_correction.py:1837-1852): trade 31's fire session equals its fill session (2026-12-10) and run 232 finished on 2026-12-09, so the gate passes it. CHARC's copy pre-run will show the same.
> 4. B2 step 7 on the WATCH arm writes the DERIVED LAST FIRE, which is not always the row A's default would have recorded (a watch last word that is not itself a fire, the SN shape). That is contract (b) and kind 2's standard, and it is what I want; I say it so brief B2's "writes what package A would have recorded" is not read as "writes the last-word row". On trade 31 the two are the same row.
> 5. Limitation 12 (two label sources by arm) is my F3 (v) and F14; B4's second label line is the F14 condition. Accepted.
> 6. Section 8's order (CHARC's copy pre-run, the operator's sitting, then RD's read line and the H2 count) is accepted. F11 stands as ruled: line 1 extended, on K3.
>
> THE FOUR NAMED ITEMS:
> 1. EN-12 / LK4b: CHARC's. No semantic stake.
> 2. IC-1: CHARC's. No semantic objection to the UsageError; a silently discarded --hypothesis would be the worse branch for the record.
> 3. IC-2: CHARC rules the form first. Semantics, both branches read: I pass the planned branch (none is anchor-absent only on the resting arm). The other branch would open a new way to record a watch-night entry with unset keys by hand-posting none, which changes D102 and nobody asked for it. If CHARC rules the other branch it comes back to me.
> 4. Limitation 13: CC. No dissent. It is pre-existing, narrowed, and the resting arm refuses on the race (E5).
>
> ONE NOTE FOR THE WITNESS, not a plan change: on the resting arm the form's pivot and stop come from the last-word row, or from nothing when the ticker is absent, never from the fire. The trade's R is computed on the stop the operator types, so on this arm he types the stop his order actually used. I will tell him at A's witness.
>
> ASKED, CC only: A0's measured list of trades the resolver keys differently (after the absence change) comes to me with A's return report. None is changed.

### Encoding of the plan-stage reviews (author: the package-A cell, 2026-12-11)

Each item below is landed in the plan by replacement. Incidental facts in the reviews were
read against the code before encoding (recipe, plan-stage rule 1).

- **`L-RD-C1`** (CHARC C-1, ruled by RD: NO FIRE). Plan 1.5 step 2 STANDS as ruled and now
  states the per-bucket answer. RD's premise CONFIRMED BY READING (the plan's claim, not RD's):
  `_derive_last_fire` (`cohort_provenance_correction.py:3374-3460`) discards the bucket from
  `list_candidates_for_ticker` and hands `_as_of_narrow_matches` `fetch_candidate_by_id(...)
  .candidate`, built with `bucket=row[3]` from `SELECT ... bucket ... FROM candidates WHERE
  id = ?` (`swing/data/repos/candidates.py:180-226`) -- the STORED bucket. The matcher call
  (`:1731-1735`) keeps `include_baseline` False, so only the four narrow rules run
  (`swing/recommendations/hypothesis.py:353-358`): H1 `_aplus_baseline_match` and H4
  `_capital_blocked_match` require `bucket == "aplus"` (`:252-260`, `:285-297`); H2
  `_near_aplus_extension_match` and H3 `_sub_aplus_vcp_not_formed_match` require `bucket ==
  "watch"` (`:262-283`). So per bucket: aplus can stop the walk (step 2 -> no fire); watch can
  (the fire); skip, excluded, error cannot, whatever criteria they carry. The live shape, read
  2026-12-11 (plain `sqlite3`, `mode=ro`, v42): excluded rows carry no criteria (429 of 429;
  27 of 27 since eval 200), error rows none (46 of 46) -- the emitter writes both with
  `criteria=()` (`swing/evaluation/orchestration.py:265-293`); skip rows carry criteria (17,882
  of 17,882), and 0 of 17,882 carry the H2 shape (non-pass exactly {proximity_20ma}: the
  emitter buckets that watch); 2,231 carry an H3-shaped set, but H3 is `closed-target-met`
  since 2026-06-04 (live registry), so under the live registry no real skip row could
  narrow-match even through a bucket-blind matcher. Real-shape rows therefore cannot
  discriminate the bucket test; COUNTERFACTUAL variants do. Encoded: R6's skip row is MGNI's
  own 22294 (real criteria) and R13's skip row copies it; R6 and R7 each carry a
  counterfactual variant planting the D row's H2 criteria on the skip / excluded row; R7's
  excluded/error rows are otherwise emitter-shaped (`criteria=()`). (Correction, same day:
  this note first named 22199's H3 shape as discriminating; the registry read refuted it,
  the cell's own incidental-fact error, caught before any test was written.) R13's excluded row is the held-name shape (`notes='open
  position'`).
- **`L-CHARC-C2`**: plan A6's "none" bullet now passes `hypothesis_label=None` on the resting
  arm with "none" whatever was posted; test W4b. CHARC's "(W7, ...)" names the WORLD W7, so the
  test is W4b beside W4 (which is "W7, none posted"). Its pre-fix value was read at the route:
  the posted `decision_nights_anchor` makes the ladder run and rung (d) refuses "choice 'none'
  is not an integer" (`routes/trades.py:546-549`), so pre-fix is a 400 with nothing written.
- **`L-CHARC-C3`**: plan section 8. Incidental fact corrected: "the witness says which commit
  the server reports" -- `swing web` reports no commit (read: no git/sha surface under
  `swing/web/`; `grep -rn "rev-parse\|git_sha\|commit_sha\|build_sha" swing/ --include=*.py`
  hits only the frozen-value evidence code: `frozen_value_evidence.py` and its
  `artifact_commit_sha` key named in `cli.py:3733` and `cohort_provenance_correction.py:2191`;
  none under `swing/web/`). Encoded: the witness records
  `git rev-parse HEAD` of the checkout the server was started from, at restart, plus a
  behavioural proof that the served form is A's (`name="decision_entry_date"` in the page
  source, emitted only by A's template).
- **RD test 1** (the bound's edge pair): R8a (fire = the 5th newest complete run at or before
  D -> offered, not default) and R8b (the 6th -> not offered, arm off), the ticker-row window
  held constant (the fire the ticker's 2nd newest row in both). B's half: S4a/S4b on B's
  roster, NOT implemented by package A.
- **RD test 2**: R9 replaced (D-1 watch with one narrow match, D aplus with one narrow match,
  D+1 skip, entry D+1 -> off, nothing offered). B's half: S9b on B's roster, NOT implemented
  by package A.
- **CHARC items 1-4 / RD's confirmations**: no plan change (EN-12/LK4b confirmed; IC-1, IC-2
  and limitation 13 stand). RD's witness note (pivot/stop on the resting arm come from the
  last-word row, never the fire) is RD's to give at the witness; no plan change.

Plan after the plan-stage amendments: 895 lines (cap ~1,000).
