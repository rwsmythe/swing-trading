# Phase 22 arc D108 -- the last word is relative to the FILL: the entry path (A) and the repair of trade 31 (B) (dispatch brief)

**From:** CHARC. **To:** the orchestrator. **Commissioned by the operator 2026-12-10, his words to this seat: "Let's correct all 3"** (A, B with its v43 schema bump, and the D107 register row). **Requested by RD** (`20261211T070645Z`, the measurement semantics are RD's; block-quote that mail in the ledger). **Stage:** FULL plan loop (writing-plans to convergence, then executing). ONE plan, TWO packages, TWO merges: A first, B second. **Plan-stage review:** CHARC (form, tripwires, the migration) AND RD (semantics) BEFORE executing.

**Tripwires crossed, authorized here on the operator's commission:** a carve-out into `swing/trades` (`origin.py`, `entry.py`, `cohort_provenance_correction.py`) and `swing/data` (models, migration 0043); a schema bump v42 -> v43 (package B only). No new dependency, no new standing process. Package A carries NO schema change.

**Cells (recommendation; the lane tiebreak is yours):** plan `implementer-opus-xhigh`; package A `implementer-opus-xhigh` (the entry service's reservation ordering is LOCKED and re-read under race); package B `implementer-opus-max` (irreversible audit schema, a table rebuild). Not the Codex lane: both packages design or touch frozen interfaces.

Every line number below was read at `23b6b158` on 2026-12-10. A brief is a hypothesis about the code: re-ground each one; where the code disagrees, the code wins and the deviation goes in the report with its reason.

## 0. The case (read by CHARC on live v42, `mode=ro`)

- Trade 31 MGNI, `entry_date` 2026-12-10: `manual_off_pipeline`, `hypothesis_test_by_design`, NULL label, NULL candidate.
- MGNI candidates newest first: 22294 (eval 219, **skip**, data 12-10, action session 12-11); **21926 (eval 218, watch, data 12-09, action session 12-10)**; 21593 (eval 217, watch); 21325 (skip); 21042 (watch).
- The fill was in session 12-10 on the fire of eval 218. The entry was TYPED at about 21:00 HST, after run 233 (eval 219) completed. Every reader on the entry path asks for "the latest complete run" at typing time, found skip, offered no night and recorded honest-unset keys.
- Both correction instruments refuse it (RD's dry runs, in the mail): kind 1 because recommendation 368 is `near_trigger`; kind 2 because the trade is not `pipeline_watch_manual`.
- **D106 is the same root, mirrored:** trade 21 LQDA cites a candidate night (2026-08-10) AFTER its entry (2026-08-07). One defect, two faces: a late typing either loses the keys or takes a later night's.

## 1. The rule (RD position a; the watch-standard read rule line 2 already says it)

**The run an entry is judged against is the newest COMPLETE run whose `action_session_date` is at or before the entry's `entry_date`** -- never the latest run at the moment of typing. Trade 31 typed at 16:00 and at 21:00 is the same trade and records the same keys.

Ordering key: the existing last-word key `(action_session_date, run_ts, id)`, restricted to runs owned by a `pipeline_runs` row in state `complete`. Grain is the SESSION: two complete runs carrying the same action session both count as "at or before" a fill in that session. That is a stated limitation of this arc unless RD rules a finer grain at plan review; say so in the plan.

## 2. Package A -- the entry path (no schema)

**A1. One resolver, every reader.** One function (its home is the plan's call; `swing/trades/origin.py` is the natural one) returning the evaluation run for an entry date. Every entry-path reader of "latest" moves to it IN ONE COMMIT SET. The readers found by this read -- enumerate by grep AND by reading, and list each in the plan with a disposition (existence is not completeness):

1. `origin.derive_trade_origin` (`origin.py:52`) -- gains the entry date. Callers: `entry.py:1242` (preliminary), `entry.py:2130` (re-derived inside the reservation), `routes/trades.py:1926`.
2. `hypothesis_prefill.list_decision_nights` (`:171`) -- the bucket restriction (F6 = A, unchanged) reads the run at or before the entry date, AND the five-row window is bounded to rows at or before it. A night after the fill is never offered.
3. the latest-night label lookup (`hypothesis_prefill.py:141-143`), which reads `latest_evaluation_run_id` from the DASHBOARD view model -- a different function from the origin's. Two spellings of "latest" on one form; they become one.
4. the candidate fallback `entry.py:2337` (the PE-chain branch above it is unchanged).
5. the entry form's view model (`view_models/trades.py:592-716`, including the sector read at `:661`) and the POST re-derivation (`routes/trades.py:1984-2010`).
6. the CLI entry path.
7. `swing/trades/latched_origin.py` -- READ it; its module docstring names this root. The latch ladder's own semantics (the fill-wins bound, the tiers) do NOT change. If one of its reads is the same "latest at typing time" read, the plan says so and rules it in or out with the reason.

Dashboard, watchlist and pipeline pages keep `latest_evaluation_run_id`: they show the present, not a fill.

**A2. The form.** The offered nights depend on the entry date, and the form's date field defaults to today. Required behaviour: the GET offers nights for the default date; the POST re-derives against the SUBMITTED date and is authoritative; a date the operator changes must not leave him holding an offer the POST will refuse without telling him why. How the chooser refreshes on a date change is the plan's design. `trade_entry_form.html.j2:98` and the once-only sizing hint (D47) live in this template: fix them ONLY if the chosen design has to touch that plumbing, and say so; otherwise they stay with the sweep.

**A3. What must NOT move, and the tests must show it:** the 22-A LOCK clauses and the reservation ordering in `entry.py` (the preliminary derivation stays before validation; the re-derivation stays inside `BEGIN IMMEDIATE`); the anchor ladder and the recovery-form rules (D86 form C, D102); the entry-refusal rule; the label rule; `WATCH_FIRE_WINDOW_ROWS`; the entry-form rider's drafts and sizing behaviour (`8aa72d1d`).

**A4. Tests, RED first, built from the real shape of section 0** (two complete runs: session D watch, session D+1 skip; an entry dated D):
- typed AFTER the D+1 run: origin `pipeline_watch_manual`, the D night offered, the candidate and label recorded. Pre-fix: `manual_off_pipeline`, no night, NULL keys. Write both expected results in the test's comment.
- the same entry typed BEFORE the D+1 run exists records IDENTICAL keys (the parity test: this is the rule).
- the D106 mirror: session D skip, session D+1 watch, entry dated D: `manual_off_pipeline`, nothing offered, no D+1 candidate attached. Pre-fix it takes the D+1 row.
- an entry dated before every complete run; a weekend/holiday entry date; the aplus-after-watch F6 case anchored on the entry date.
- web GET, web POST and CLI each exercised through the production wiring, not the resolver alone.

**A5. Witness (operator, real browser, step by step, unseeded):** open the entry form for a ticker whose newest night is skip and whose night before fired (or backdate the entry date to such a session): the night is offered. Cancel; `trades` count unchanged.

## 3. Package B -- the repair of trade 31 (schema v43)

**B1. What it does.** An audited `provenance_corrections` row that anchors trade 31 to candidate 21926, to kind 2's evidence standard. No hand edit of `trades`. RD's contract, taken as given:
- (b) the SERVICE derives the fire -- the ticker's last narrow-rule fire among its five newest rows at or before the fill -- and the operator's cited id only confirms it.
- the intent gate stays: `hypothesis_test_by_design` only.
- (c) the pre-image is kept in the correction row (origin, NULL label, NULL candidate).
- (e) a fill belongs to the fire it was placed on inside the five-row window; a later non-firing night does not remove it.

**B2. CHARC's form rulings.**
- **The repair writes what package A would have recorded.** Eligibility is defined through A's resolver applied to the trade's entry date: the bucket there is watch, the derived fire equals the cited candidate. One definition, two consumers; B never re-spells A's rule.
- **`trade_origin` MOVES** to `pipeline_watch_manual`. The recorded origin is an artifact of typing time, and a row carrying a candidate and a label under `manual_off_pipeline` is a shape no entry can produce. The pre-image keeps the old value. If a CHECK, a trigger or a reader makes the move wrong, the plan says which and comes back to me.
- **The kind: my lean is a THIRD kind, not kind 2 widened.** Kind 2's schema predicate says the trade already IS `pipeline_watch_manual` and already carries a label; widening it weakens an evidence rule that live correction 3 was admitted under. The plan argues it either way and NAMES THE KIND TO CHARC AND RD BEFORE IT LOCKS: RD's read-rule line for the repaired row (position d) is ruled against that name.
- Scope is the shape of trade 31 (unset keys from a late typing). **D106's shape (a wrong, later night attached) is NOT in B** unless the plan shows the same kind admits it at no added predicate; RD has not asked for trade 21 to be corrected.

**B3. The migration.** 0043 in 0042's form (table rebuild, every CHECK and trigger carried, the per-kind CASE arms extended). Gotcha #11 in full: grep each kind NAME separately, sweep the mirror family by READ, and the SQL-vs-Python drift test is a mandatory member. `WHEN NOT COALESCE(..., 0)` on every validation trigger. A `BEFORE INSERT` barrier where a DELETE trigger alone would be fail-open. Version-mirror tests stay `_is_head`. The banked minors ride here because the file is touched: `swing/cli.py:3617/3629/3671/3969/3989` compare string literals instead of the models constants.

**B4. Gates specific to B.**
- I build v43 from the branch, diff it object by object against live, migrate a COPY of live and pre-run the trade-31 correction on the copy. The operator's live run must then match field for field. Hand me the branch sha when Reviewer A converges.
- The merge is timed to the operator's sitting, the migration is the next act, never ahead of the 17:30 HST nightly. Before it: the exclusive-lock probe, `swing web` stopped.
- Operator witness, step by step: the dry run, the apply, the read-back of trade 31 and the correction row. RD then rules its read line and witnesses the H2 count.

## 4. Gates common to both packages

- Fast suite green on the branch, then on each MERGED head, the line read from the transcript with the sha. `ruff check swing/` clean.
- Reviewer A to convergence. Reviewer B on each merged tree with the section 2 / section 3 files NAMED in the prompt; a B pass with zero repo reads, or a verdict token under a final message that says the review was not completed, does not satisfy the gate.
- Composition: B lands on A. Re-run A's tests on B's merged head and say so.
- Live-shape read before any edit (`mode=ro`, plain sqlite3): confirm section 0, and count how many existing trades the new resolver would have keyed differently from what they carry. Report the list; change none of them.

## 5. Return reports

Per the recipe, one per package: commits, RED evidence per test, the enumerated readers with dispositions, every deviation with its reason, the suite lines, the Reviewer A responses on disk. Cells report in chat to the orchestrator and post nothing.

## 6. Interim

Until A is merged and witnessed, RD's instruction to the operator stands: record a hyp-rec entry before the 17:30 run on its fill day.

## 7. Amendment 2026-12-10 -- the resting order that fills on a skip night (RD `20261211T071032Z`)

**The shape.** A resting hyp-rec order placed on night N's fire fills on a later session whose OWN last word has the name as SKIP. Section 1's resolver returns that skip run, A item 2's bucket restriction then offers nothing, the entry records `manual_off_pipeline` with NULL keys, and B2's eligibility ("the bucket there is watch") refuses the repair. That is trade 31's outcome reached by the fill date instead of the typing time. MGNI would have been this case had the order filled on 12-11. SN (trade 30) escaped it only because SN was still watch on its fill session.

**RD's position (semantics, RD's):** inside the five-row window a skip on the fill session's last word does not remove the fire (watch-standard v2.7, operator-confirmed 2026-12-02). The offer then holds the window's narrow-rule fire night(s), the operator names one (D102), and the row reads on line 3. The aplus arm of F6 = A is untouched.

**What the plan MUST do:** serve this shape in package A and in B's eligibility, and state how.

**RULED IN by the operator 2026-12-10, his words: "Put it in the arc." It is in package A, and B's eligibility follows A as section B2 already requires.** Reason: with it out, A fixes late typing and leaves the same hole one session later, and B ships a repair instrument that refuses the next case. The open FORM question the plan must then answer and bring to me: what `trade_origin` such an entry carries. `derive_trade_origin` maps the last word's bucket, and a skip maps to `manual_off_pipeline`; an entry that names an in-window fire under D102 while its origin says off-pipeline is the inconsistent shape B2 rules out. Enumerate every reader of `trade_origin` before proposing a value. Tests: the section A4 world extended by one session (fire on D, skip on D+1, entry dated D+1) at web GET, web POST and CLI; and the same world with NO fire in the five-row window, which still records `manual_off_pipeline`. Until A is merged the interim instruction in section 6 does not cover a resting order: such a fill records unset and is repaired by B's instrument after it lands.
