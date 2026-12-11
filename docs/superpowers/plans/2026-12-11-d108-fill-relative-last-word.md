# D108 -- the last word is relative to the FILL: implementation plan

**Brief:** `docs/phase22-d108-fill-relative-last-word-dispatch-brief.md` (sections 0-7; section 7 RULED IN).
**Base:** `5bc1e693` (the rules were read on `main` at that SHA). Code anchors below were re-read at `5bc1e693`.
**Ledger (rulings verbatim, reasoning, encoding notes, review rounds):** `docs/superpowers/plans/2026-12-11-d108-fill-relative-last-word.ledger.md`.
**Plan-stage reviews (after the plan's commit; ledger section 8):** CHARC PASS with C-1..C-3,
RD PASS with two required tests and C-1 ruled "no fire"; landed here by replacement
(`L-RD-C1`, `L-CHARC-C2`, `L-CHARC-C3`, R8a/R8b, R9, S4a/S4b, S9b), no new counted round.
**Premise census of record:** `~/swing-data/review-transcripts/d108-plan/round0-packet.md` (round 0, no Codex).

This plan is a task ladder and a test roster. Every design question in it is ruled; the
rulings, their seats and their reasons live in the ledger, and this plan cites them by
ledger id (`L-F4`, `L-RD-F3`, ...). Supersession is by replacement.

**Shape.** ONE plan, TWO packages, TWO merges, A before B.
- **Package A -- the entry path.** No schema. Every entry-path reader of "latest" moves to
  one resolver in one commit set.
- **Package B -- the trade-31 repair.** Migration 0043, schema v42 -> v43, a third
  correction kind `watch_fire_fill_unset`, a table rebuild in 0042's form. B is cut from
  A's merged head and lands on it.

---

## 0. Envelope

**Authorized carve-outs (brief header):** `swing/trades/origin.py`, `swing/trades/entry.py`,
`swing/trades/cohort_provenance_correction.py`; `swing/data/models.py`,
`swing/data/migrations/0043_*.sql`, `swing/data/db.py` (B only).
**Also touched, no tripwire (packet D2):** `swing/recommendations/hypothesis_prefill.py`,
`swing/web/routes/trades.py`, `swing/web/view_models/trades.py`,
`swing/web/templates/partials/trade_entry_form.html.j2`, `swing/cli.py`, and
`swing/trades/latched_origin.py` (instrument text only).
**Not touched:** the latch ladder's semantics, `WATCH_FIRE_WINDOW_ROWS`, kinds 1 and 2,
correction rows 1-3, the dashboard / watchlist / pipeline pages' `latest_evaluation_run_id`,
the template's sizing hint (`trade_entry_form.html.j2:98`) and D47.
**No new dependency, no new standing process.**

**LOCKS (brief A3) -- each has a test in section 5 or an unchanged existing test named there:**
- LK1 the preliminary origin derivation stays BEFORE validation (`entry.py:1242` before
  `_entry_date_to_iso` `:1267` and `validate_for_operation` `:1268`);
- LK2 the re-derivation stays INSIDE `BEGIN IMMEDIATE` (`_record_entry_inner`, `:2130`,
  under `if reserve:`);
- LK3 22-A LOCK clause (c): every pre-existing failure branch raises the same exception, with
  the same message, at the same point; no `try` is added to `record_entry`'s body;
- LK4 22-A LOCK clause (d) (22-A plan S2.2(d)): "when the envelope carries no usable broker
  order id, the resolver issues ZERO additional database queries" -- its subject is the 22-A
  LATCH resolver, measured as the `cfg`-vs-`cfg=None` delta on one path. D108's entry-night
  resolver runs identically on both sides of that comparison (CHARC, `L-F8`: "once the
  resolver adds queries on both sides"), so the delta the clause names stays zero;
- LK4b 22-A LOCK clauses (a) and (b) (S2.2) are AMENDED, as the brief's A1 and `L-FOLLOW-2`
  require, and nowhere else: (b) "`derive_trade_origin` is called with exactly `(conn,
  req.ticker, req.entry_path)` and its return value is what lands on the row" becomes:
  `record_entry` calls `resolve_trade_origin(conn, req.ticker, req.entry_path,
  entry_date=req.entry_date, named_candidate_id=_named(req))` at BOTH derivation points (A4),
  and its origin `[0]` is what lands on the row on the ordinary chain, as before;
  `derive_trade_origin` (= that call's `[0]`) keeps the route's tier (e) and the tests; (a) "for any fill with no recognised accepted
  link, the persisted rows are byte-identical to main's" holds wherever the entry date's last
  word IS the latest complete run (typing on the fill day before the next run) and changes,
  by design, where it is not. Its golden test `test_the_lock_a_an_unlatched_fill_is_byte_
  identical_with_cfg_passed` (`test_22a_task9_entry_wiring.py:1018`, world FTRE: fire session
  2026-07-20, fill 2026-07-27, no later run) is expected UNCHANGED; if it moves, the
  amendment is NAMED inside the test in 22-A4's form (the comparison never softened) and
  reported;
- LK5 the anchor ladders (PE 5-tier, decision 4-tier, sector anchor) judge posted ids exactly
  as today; no rung changes, and no rung message changes but ONE, ruled (CHARC
  2026-12-11T10:01:26Z, wording only): tier (e)'s sentence names the entry date's night
  instead of "the latest pipeline run" (a read the code no longer makes, #31 in a
  user-facing string), at both copies of the text (`routes/trades.py` tier (e) and
  `entry._PE_ANCHOR_MESSAGE`); the rung, its condition, its order and its status code
  unchanged; ASCII; W10 pins the new text;
- LK6 the recovery-form rules (D86 form C, D102 re-select-if-fresh);
- LK7 the entry-refusal rule: a guard refuses the ENTRY only where the operator explicitly
  asserted the value AND the write would use it (ordinary path only);
- LK8 the label rule (two kept rows, `L-K-LABEL`): A changes no rule by which a label is
  DERIVED for a given night, only WHICH night is read; and on the anchored path the label is
  the server's for the named night, the posted hidden label ignored;
- LK9 `WATCH_FIRE_WINDOW_ROWS = 5`, one constant;
- LK10 the entry-form rider's drafts and sizing (`8aa72d1d`).

---

## 1. The definitions (one resolver; A's origin, offer and fallback, and B's eligibility)

Home: `swing/trades/origin.py` (`L-F5` = O). All names below are new unless marked.

**1.1 The entry date `D`.** Parsed through `entry._entry_date_to_iso` (the writer's own
parser; lazy import -- `entry.py` imports `origin` at module top) and cut to its first ten
characters. An `EntryInputDomainError` there makes the resolver return arm `off` with a
`degrade_note`; the resolver NEVER raises on the date (`L-F5` condition; per-caller raisers in
section 1.7).

**1.2 Complete runs at or before `D`.** Evaluation runs owned by a `pipeline_runs` row in
state `complete` with a non-NULL `evaluation_run_id`, whose `action_session_date` and `run_ts`
parse (`date.fromisoformat` / `datetime.fromisoformat`, D102's parse; an unparseable run is
LEFT OUT, as D102 leaves it out today -- live: 0 of 219), with session `<= D`; ranked newest
first by `(action_session_date, run_ts, evaluation_run_id)` on parsed values (`L-RD-F1` = R;
packet F1-R). The owning pipeline row is carried with each run (live: 0 evaluation runs with
more than one complete pipeline row; if more than one, the newest by `(finished_ts, id)`).

**1.3 The last word.** The first complete run at or before `D`, or None. The ticker's row in
it (`ticker_row`) gives the bucket.

**1.4 The window.** The ticker's `WATCH_FIRE_WINDOW_ROWS` newest candidates rows in complete
runs at or before `D`, ranked by `(action_session_date, run_ts, candidate_id)` (D102's window,
now bounded by `D`).

**1.5 The bounded fire** (`_bounded_watch_fire`, one function; `L-RD-F3`, `L-F5`,
`L-FOLLOW-6`). For `(ticker, D)`:
1. `last = cohort_provenance_correction._derive_last_fire(conn, ticker=, fill_session=D)`
   (kind 2's walk, unchanged and BUCKET-BLIND: it discards `list_candidates_for_ticker`'s
   bucket and stops at the first window row with exactly one as-of narrow match);
2. the row's bucket must be `watch`, else NO FIRE: the walk does not continue past a
   non-watch stop (`L-RD-C1`). Read (CHARC C-1 (i); RD's premise confirmed):
   `_as_of_narrow_matches` hands the matcher `fetch_candidate_by_id(...).candidate`, whose
   `bucket` is the STORED `candidates.bucket` (`candidates.py:180-226`), with
   `include_baseline` False (`cohort_provenance_correction.py:1731-1735`), so only the four
   narrow rules run, each testing the bucket first (`hypothesis.py:252-298`, `:353-358`).
   Per bucket: `aplus` CAN stop the walk (H1/H4) -> no fire (OUT, `L-RD-F3` (iii) = (a));
   `watch` CAN (H2/H3) -> the fire; `skip`, `excluded`, `error` CANNOT, whatever criteria
   they carry, so the walk passes them. The one non-watch stop is an aplus row. (A non-watch
   row whose rungs 16-17 cannot be read still REFUSES the walk: step 5's degrade, not a
   stop.);
3. its evaluation run must be among the FIRST `WATCH_FIRE_WINDOW_ROWS` complete runs of
   1.2, else no fire (RD's bound; `L-ENC-IC4`);
4. keys = `derive_cohort_keys_for_fire(..., gate=_same_session_creation_order_gate(((fire
   session, "the fire's evaluation run"),), fill_session=D))` (`L-ENC-IC5`), and
   `keys.hypothesis_id == last.hypothesis_id`, else a refusal;
5. any other `CohortProvenanceCorrectionError` raised inside 1-4 is CAUGHT and becomes a
   `degrade_note` (`L-F8` = D). "No fire in the window" is NOT a degrade: the walk's final
   refusal (`cohort_provenance_correction.py:3455-3460`, raised when no window row has exactly
   one narrow match -- including a ticker with no candidates rows at all) is re-typed as
   `NoFireInWindowError(CohortProvenanceCorrectionError)` with its text UNCHANGED, and the
   resolver maps it to arm `off` with NO note. Kind 2 is byte-identical in behaviour (same
   class hierarchy, same message; `_last_fire_drift` and kind 2's callers catch the base
   class). The as-of read is DB-only (section 7, row KP7).

**1.6 `resolve_entry_night(conn, *, ticker, entry_date, with_fire=False) -> EntryNight`**
(frozen dataclass; `arm` validated in `__post_init__` against
`ENTRY_NIGHT_ARMS = frozenset({"aplus","watch","resting_fire","off"})`).
Fields: `entry_date` (the parsed `D`, or None), `last_word`, `ticker_row`, `arm`,
`offered` (tuple, newest first), `default_night` (None on `resting_fire` and `off`), `fire`,
`degrade_note`. Plus a read-only property `form_night` = `default_night` if set, else the
last word's row/run (`L-F7` = J, made exact in `L-FOLLOW-4`).
- last word None, or `D` unparseable -> `off`, nothing offered.
- `ticker_row.bucket` in {`aplus`,`watch`} -> arm = that bucket; `offered` = window rows of
  that bucket (F6 = A, unchanged predicate); `default_night` = the last-word row itself (the
  framework's own statement; it is in `offered`, normally first -- only an exact
  `(session, run_ts)` tie between two complete runs could rank another row above it); with
  `with_fire=True` on the `watch` arm, `fire` = 1.5's result (B only; the entry path never
  asks).
- otherwise (bucket `skip`, `excluded`, `error`, or NO ROW -- `L-RD-F1` absence change,
  operator's selection `L-OP-ABSENT`) -> 1.5; a fire -> arm `resting_fire`,
  `offered = (fire row,)`, `default_night = None`; no fire -> `off`.
- No consumer reads `offered[0]` as a default (`L-FOLLOW-1`).

**1.7 The malformed-date raiser, per caller (`L-F5` condition).** The `off` arm is never the
reason a row is written with a date nobody parsed:
| Caller | The existing raiser before any key is persisted |
|---|---|
| `record_entry` preliminary (`entry.py:1242`) | `_entry_date_to_iso` `:1267` raises `EntryInputDomainError` before validation and before any write |
| `_record_entry_inner` re-derivation (`:2130`) | unreachable with an unparsed date: only `record_entry` calls it, after `:1267` |
| route tier (e) (`routes/trades.py:1926`) and the route's decision / date-changed reads | `record_entry` `:1267`, mapped by the route to its existing 400; a tier (e) early 400 writes nothing |
| VM GET and every recovery re-render | writes nothing |
| CLI prefill and `--decision-candidate` check | `record_entry` `:1267`, through the CLI's existing `ValueError` mapping; a `--decision-candidate` refusal writes nothing |
| B's eligibility | the fill session is parsed by `_require_session_date` (refusal) and must equal `trades.entry_date` (refusal) before the resolver runs |

**1.8 The origin, exact (`L-F4` = W, made exact in `L-FOLLOW-2`).**
`resolve_trade_origin(conn, ticker, entry_path, *, entry_date, named_candidate_id=None)
-> tuple[str, EntryNight]`; `derive_trade_origin(conn, ticker, entry_path, *, entry_date,
named_candidate_id=None) -> str` returns its `[0]`, with the SAME REQUIRED keyword-only
`entry_date` (no default: a default would keep "latest" silently).
| arm | named night | origin |
|---|---|---|
| `aplus` | any | `pipeline_aplus` |
| `watch` | any | path rule: `HYP_RECS_BUTTON` -> `pipeline_watch_hyp_recs`, else `pipeline_watch_manual` |
| `resting_fire` | the offered fire | path rule (as `watch`) |
| `resting_fire` | none, or an id not offered | `manual_off_pipeline` |
| `off` | any | `manual_off_pipeline` |
`_ORIGIN_NIGHT_BUCKET` (unchanged) pairs each non-off row's origin with its night's bucket:
`pipeline_aplus` with `aplus`; both watch origins, on the `watch` row and the named-fire row,
with `watch`.

**1.9 Deletions.** `origin._latest_complete_evaluation_run_id` is deleted; afterwards
`grep -rn "_latest_complete_evaluation_run_id" swing/ tests/ scripts/ --include=*.py` returns 0 lines (11 today)
(today: source `origin.py:27,61`, `hypothesis_prefill.py:184,206,209`, `entry.py:1320,2107,2337`,
`latched_origin.py:4`; tests -- both DOCSTRING lines, no import --
`tests/trades/test_entry_populates_candidate_backlinks.py:5` (module docstring) and
`tests/web/test_routes/test_phase13_t2_sb6c_t_a_6c_4.py:1618` (the docstring of
`test_f3_codex_r1_major3_record_entry_candidate_id_via_pe_chain`)). `hypothesis_prefill.lookup_active_recommendation_label`
is deleted (`L-ENC-IC6`): its job collapses into the default night of `list_decision_nights`.

---

## 2. Reader census and dispositions (brief A1, packet section 2 as ruled)

**Method:** packet section 2(a)-(d) (grep of the named readers over `swing/` and `scripts/`;
grep of every "latest" spelling over the entry files; `record_entry(` has exactly two
production callers, `cli.py:1059` and `routes/trades.py:2171`; end-to-end READS of
`record_entry`, `_record_entry_inner`, `build_entry_form_vm`, the entry POST route,
`trade_entry_cmd`, and every run read in `latched_origin.py`). A grep bounds this list from
below; the reads are what close it for the two callers and the two form builders.

| # | Reader | Disposition (task) |
|---|---|---|
| 1 | `derive_trade_origin` (`origin.py:52`); callers `entry.py:1242`, `:2130`, `routes/trades.py:1926` | MOVES: required `entry_date`, arm mapping 1.8; `record_entry`'s two calls become `resolve_trade_origin` (A2, A4, A6) |
| 2 | `list_decision_nights` (`hypothesis_prefill.py:171`) | MOVES: required `entry_date`; labels `EntryNight.offered`; `night_out` hands back the night read (A3) |
| 3 | `lookup_active_recommendation_label` (`:116`) via `dashboard.latest_evaluation_run_id` | COLLAPSES and is DELETED: the label is `default_night`'s; the standalone-eval fallback leaves the entry path (packet D9) (A3) |
| 4 | candidate fallback `entry.py:2337` | MOVES to `default_night.candidate_id` ONLY; the PE-chain branch `:2327-2335` unchanged (A4) |
| 5a | VM `:575` `latest_completed_pipeline_run` -> chart-pattern classification `:578-585` | MOVES to the form night's pipeline run (A5) |
| 5b | VM PE anchor `:862-921` (fallback + explicit hyp-recs validation) | MOVES to the form night's pipeline run (A5) |
| 5c | VM sector/industry/pivot/stop `:587-679` | MOVES to the form night's row (A5) |
| 5d | VM decision nights `:705-722` | MOVES; computed AFTER the auto-fill resolves the default date (A5) |
| 5e | POST tier (e) `routes:1926` | MOVES with #1, the SUBMITTED date, no named night (A6) |
| 5f | POST decision re-derivation `routes:2002` | MOVES with #2, the SUBMITTED date (A6) |
| 5g | recovery re-renders `_rerender_entry_form_with_error` (`:719`), missing-field 400 (`:2195`), duplicate 400 (`:2469`) | MOVE: they pass the submitted date into the VM builder (A6) |
| 6a | CLI chart-pattern classification + parity gate (`cli.py:917-951`) | MOVES to the form night's run; message wording follows (A7) |
| 6b | CLI label prefill (`cli.py:972`) | MOVES: `default_night`'s label, named with eval and session (A7) |
| 6c | CLI sector (`cli.py:992-1007`) | MOVES to the form night's row (A7) |
| 6d | CLI -> `record_entry` | MOVES with #1/#4 (A7) |
| 7 | `latched_origin.py` | OUT -- already fill-relative (its 3 run reads are keyed to the linked order's own candidate/run; the fill session is `req.entry_date`; the ordinary chain is not consulted when admitted or recognised, `entry.py:2322-2324`). Instrument edits only (#31): docstring `:3-10`, log texts `:848` and `:2730` (A8) |
| -- | `dashboard.py:589/:1246`, `watchlist.py:205/:313`, `routes/pipeline.py:352` | UNCHANGED (they show the present) |
| -- | `_decision_anchor_refusal` (`routes:507-564`), `entry_auto_fill.py` | UNCHANGED (not "latest" reads) |

---

## 3. Package A -- task ladder

Every task is TDD: the section-5 tests named for it are written first and seen RED, with the
pre-fix value the roster states. Commits are conventional and carry the task id. The whole of
A is one commit set (one merge); `_latest_complete_evaluation_run_id` is deleted only in A8,
after every caller has moved.

### A0 -- live-shape read (no code; brief section 4)
Done (package A merged). The task text: the A exec ledger, section "Plan detail moved out of the plan at B's U8", item 1.

### A1 -- the resolver (`swing/trades/origin.py`)
- Add `ENTRY_NIGHT_ARMS`, `LastWord`, `NightRow` (candidate_id, evaluation_run_id,
  pipeline_run_id, bucket, action_session_date, data_asof_date), `EntryFire` (row, keys),
  `EntryNight`, `_complete_runs_at_or_before`, `_bounded_watch_fire`, `resolve_entry_night`,
  per section 1.
- `NoFireInWindowError` and the lazy imports: the A exec ledger, section "Plan detail moved out of the plan at B's U8", item 8.
- Tests: R1-R15 (with R8a, R8b).

### A2 -- the origin (`swing/trades/origin.py`)
- `resolve_trade_origin` and `derive_trade_origin` per 1.8; module docstring rewritten to
  say what the code does now.
- The test updates (`derive_trade_origin` callers): the A exec ledger, section "Plan detail moved out of the plan at B's U8", item 2.
- Tests: O1-O4.

### A3 -- the offer (`swing/recommendations/hypothesis_prefill.py`)
- `list_decision_nights(conn, *, ticker, entry_date, starting_equity, budget_seconds=None,
  night_out=None)`: calls `resolve_entry_night` once; appends the `EntryNight` to `night_out`
  when given (the Codex R1-6 precedent: a caller naming the night names THIS read's night).
  The dead `n=` override is removed (0 callers).
- Labels: on `aplus`/`watch` arms, `label_for_candidate` per offered row, unchanged (current
  registry, one memoized progress read); on `resting_fire`, the fire's as-of label
  `fire.keys.hypothesis_label` and NO progress read (`L-RD-F3` (v) = (a)).
- The deletion of `lookup_active_recommendation_label`, its tests and the census: the A exec ledger, section "Plan detail moved out of the plan at B's U8", item 3.
- Module and function docstrings rewritten (#31: say what the code does today).
- Tests: P1-P4.

### A4 -- the service (`swing/trades/entry.py`)
- `record_entry` `:1242`: `derived_origin, entry_night = resolve_trade_origin(conn,
  req.ticker, req.entry_path, entry_date=req.entry_date, named_candidate_id=_named(req))`
  where `_named(req)` is the verdict's `candidate_id` when `req.decision_night` is set and its
  `refusal` is None, else None. Statement ORDER unchanged (LK1); no `try` added (LK3). The
  module-top import (`entry.py:29`, today `EntryPath, derive_trade_origin`) becomes
  `EntryPath, resolve_trade_origin`: after A4 no `entry.py` line calls `derive_trade_origin`,
  so a test that patches `entry_mod.derive_trade_origin` would patch nothing (L3).
- `_record_entry_inner` gains `entry_night`; the reserve-path re-derivation (`:2130`) replaces
  BOTH values from one read (LK2). The fallback (`:2325-2345`): PE chain unchanged; otherwise
  `resolved_candidate_id = entry_night.default_night.candidate_id` when `default_night` is
  set, else stays None (`L-FOLLOW-1`). No run-keyed row read remains.
- When `entry_night.degrade_note` is set and the ordinary chain writes `manual_off_pipeline`,
  log ONE warning naming the ticker, `D` and the note (`L-F8`).
- The comment and docstring rewrites (#31): the A exec ledger, section "Plan detail moved out of the plan at B's U8", item 4.
- **The arm change (Reviewer A round 1; RD Branch R, CHARC's encoding):** `EntryRequest` gains
  `entry_night_arm: str | None = None`, checked against `ENTRY_NIGHT_ARMS`: the arm of the night
  the CALLER read, a claim; None = no claim, and such a caller is unchanged. In
  `_record_entry_inner`, after the D102 block and beside its pairing check, a claimed arm that
  differs from `entry_night.arm` (the derivation authoritative for the write) raises
  `DecisionNightRefusedError(None)` on the ordinary path, nothing written, and is LOGGED on a
  latched or refused-anchor entry (LK7). The arm is NOT on `DecisionNightVerdict`, and the
  resting arm's "none" stays anchor-absent (`L-ENC-IC2`, `L-CHARC-C2`). Tests: AS1-AS6.
- The D102 latch-logging bullet (LK7): the A exec ledger, section "Plan detail moved out of the plan at B's U8", item 5.
- Tests: E1-E6, L1-L4.

### A5 -- the form view model and template
- `build_entry_form_vm(..., entry_date: str | None = None)`. REORDER: `resolve_entry_auto_fill`
  runs first (the connection holds no transaction at function entry, its precondition), then
  `D` = the given `entry_date`, else the auto-fill's `entry_date` when `populated`, else
  `date.today().isoformat()` (today's default, unchanged). The `with conn:` reads follow,
  keyed to `D` (`L-F6` S step 1; packet D5).
- New shared helper `entry_form_night_anchors(conn, *, ticker, entry_date, origin,
  explicit_pattern_evaluation_id=None, explicit_pipeline_run_id_at_form_render=None)` in
  `swing/web/view_models/trades.py`, returning the date-dependent anchors EXCEPT labels: the
  `EntryNight`, the classification row of the form night's pipeline run, the form night's
  candidate row (sector, industry, pivot, initial_stop, and its eval id as
  `sector_industry_evaluation_run_id`), and the PE anchor (`L-F7` = J). It TAKES the
  `EntryNight` (`night=`) rather than reading one, so each surface reads the night ONCE
  (`L-ENC-IC6`): the VM passes the night `list_decision_nights` handed back through
  `night_out`, which is appended right after the resolver read and BEFORE any label read, so
  a raced label read still hands the night back:
  - PE: an explicit hyp-recs PE is accepted only if its `pipeline_run_id` equals the form
    night's pipeline run (and equals the posted run anchor when one is given); otherwise --
    and when none is given -- the highest-composite PE of that run for the ticker, or None.
  - The VM calls it once; the route calls it on a date change (A6).
- The `resting_fire` arm's anchors (`L-FOLLOW-4`): the A exec ledger, section "Plan detail moved out of the plan at B's U8", item 6.
- Label and selection (`L-FOLLOW-1`): the A exec ledger, section "Plan detail moved out of the plan at B's U8", item 7.
- `pipeline_finished_at` (the hyp-recs freshness display) reads the form night's pipeline row,
  not the latest one.
- New VM fields (the form is a partial, not a base-layout VM): `decision_entry_date: str`
  (= `D` as built), `decision_arm: str`, `decision_why_text: str | None`,
  `decision_night_note: str | None` (the degrade note). `selected_decision_candidate_id` is
  None on the `resting_fire` arm.
- Template (`partials/trade_entry_form.html.j2`), and nothing at `:98`:
  - `<input type="hidden" name="decision_entry_date" value="{{ vm.decision_entry_date }}">`
    and, Branch G (CHARC 2026-12-11T11:19:20Z), `<input type="hidden"
    name="decision_entry_arm" value="{{ vm.decision_arm }}">` (the arm of the read the form
    was built on), both on the date input's own line (`:90`), so `:98` stays `:98`;
  - on `resting_fire` the chooser renders TWO choices: `<option value="none" selected>no
    decision night (off-pipeline)</option>` and the fire (`session (eval N, watch): label`),
    plus one ASCII why-line: "The last word for {D} (eval {N}, session {S}) does not carry
    {T} as aplus or watch; this fire is inside the window." (`L-FOLLOW-3`);
  - the `watch`/`aplus` chooser is unchanged. **Read and stated:** it carries NO explicit
    "none" choice today (options are the offered nights only, newest selected) and none is
    added; its default does not change;
  - `decision_night_note`, when set, renders beside the field (`L-F8`).
- Tests: V1-V8, J1-J5.

### A6 -- the POST route (`swing/web/routes/trades.py`)
- New `decision_entry_date: str = Form("")`. It is a CLAIM, never authority; it round-trips
  through the soft-warn `form_values` dict and every recovery form (recovery forms are built
  for the SUBMITTED date, so they carry it as the fresh value).
- 5g: `_rerender_entry_form_with_error` and the two direct builders (`:2195`, `:2469`) pass
  `entry_date=entry_date` into `build_entry_form_vm`.
- Tier (e) (`:1926`): `derive_trade_origin(..., entry_date=entry_date)` with no named night (it
  runs before the decision ladder validates any choice). Rung unchanged; message amended in
  wording only, naming the entry date's night (LK5's one amendment).
- **The date-changed verdict** (`L-F6` S, widened by CHARC), computed BEFORE the decision
  ladder. When `decision_entry_date.strip()` is non-empty and differs from
  `entry_date.strip()`, AND any date-dependent hidden field is posted non-empty OR would be
  non-empty for the submitted date, `decision_verdict = DecisionNightVerdict(refusal=
  _DECISION_DATE_CHANGED_TEXT.format(...), chosen_id=<parsed choice or None>)` and the ladder
  is skipped. Text (ASCII, `L-F6`): "The entry date changed from {X} to {Y} after this form
  was built. The decision nights are recomputed for {Y} below; review the night and submit
  again." ENFORCED in `record_entry` on the ordinary path only (LK7); the 400 is the existing
  `_reject_decision_anchor`, built for the submitted date (drafts kept by the rider helper,
  auto-fill anchors kept).
  - **The date-dependent hidden fields (enumerated by `grep 'type="hidden"'` over the form and
    the chart-pattern partial, then read):** `decision_nights_anchor` (+ the select
    `decision_candidate_id`); `pattern_evaluation_id`, `claimed_pattern_evaluation_anchor`,
    `pipeline_run_id_at_form_render`; `chart_pattern_algo`, `chart_pattern_algo_confidence`,
    `chart_pattern_classification_pipeline_run_id`; `sector`, `industry`,
    `sector_industry_evaluation_run_id`; `hypothesis_label`. "Posted non-empty" is checked on
    the five carriers (`decision_nights_anchor`, `pattern_evaluation_id`,
    `chart_pattern_classification_pipeline_run_id`, `sector_industry_evaluation_run_id`,
    `hypothesis_label`) plus `sector`/`industry`/`chart_pattern_algo`; the companions are
    emitted only with their carrier.
  - **Shown by reading not to go stale with the date, left out:** `ticker`, `origin`,
    `watchlist_target`, `watchlist_stop` (the watchlist row), and the auto-fill anchors
    `schwab_source_value_json`, `auto_fill_audit_at`, `fill_origin_at_form_render` (read from
    Schwab by ticker; they DETERMINE the default date and never depend on it).
  - "Would be non-empty for the submitted date" = `entry_form_night_anchors(...,
    entry_date=<submitted>)` yields a non-empty offer, a PE anchor, a classification anchor or
    a sector row (a label is non-empty only with a default night, so the offer covers it).
- The resting-arm "none" choice (`L-ENC-IC2`): when `decision_candidate_id.strip() == "none"`
  and `resolve_entry_night` for the submitted date is on `resting_fire`, the decision anchor is
  treated as ABSENT (no verdict) AND the route passes `hypothesis_label=None` to
  `record_entry` whatever `hypothesis_label` was posted (`L-CHARC-C2`: empty by construction
  at GET is not empty at POST; a stale or altered form can post one). On any other arm the
  ladder runs as today (rung (d) refuses the non-integer choice). Naming the fire goes
  through the ladder unchanged. The pre-arc anchor-absent (off-pipeline) path is unchanged.
- The decision re-derivation (`:2002`) passes `entry_date=entry_date`.
- **The arm claim (round 1; Branch G, CHARC 2026-12-11T11:19:20Z):** new
  `decision_entry_arm: str = Form("")`, beside `decision_entry_date` with the same lifecycle
  (a claim, never authority; round-trips through the soft-warn `form_values`; every recovery
  form carries the arm of the read IT was built on). After the date-changed verdict (computed
  first, unchanged):
  - CONDITION 2: a stripped claim outside `ENTRY_NIGHT_ARMS` is the `_reject_decision_anchor`
    400 at the route (`_DECISION_ENTRY_ARM_INVALID_TEXT`, ASCII, the posted value not echoed),
    nothing written, never handed to `EntryRequest`;
  - CONDITION 1: the request carries `entry_night_arm` = the posted claim ONLY when
    `decision_entry_date` is present and equals the submitted `entry_date`; otherwise the arm
    of THIS request's read, on EVERY arm (`off` included): the ladder's `night_out` when the
    ladder ran, else the date check's `entry_form_night_anchors(...).night`, else ONE
    `resolve_entry_night` read for the submitted date ON THE WRITE CONNECTION, inside 22-A3's
    guard, immediately before `record_entry` (the path opens no connection of its own: 22-A3's
    one-connection premise);
  - the service's arm stays authoritative: a claim that differs from it refuses, it never
    writes. Its refusal is the existing `_reject_decision_anchor` 400 ("no longer offered"),
    the recovery form built for the submitted date (LK6).
- **No write precedes the reservation on the write connection:** the fallback read is
  SELECT-only under default isolation, so no transaction is open when `record_entry` takes
  `BEGIN IMMEDIATE` (CHARC's condition on deviation 18).
- Tests: W1-W14 (with W4b), D1-D9, AR1-AR7, G1-G9.

### A7 -- the CLI (`swing/cli.py`, `trade_entry_cmd`)
- Exactly ONE night read per invocation: `list_decision_nights(conn, ticker=,
  entry_date=entry_date, starting_equity=, night_out=_night)` when a label is needed
  (`--hypothesis` omitted, or `--decision-candidate` given), else `resolve_entry_night`; the
  classification and the sector below read the form night of THAT `EntryNight`.
  `CohortReadRacedError` on the prefill path prints `PREFILL_UNAVAILABLE_TEXT` (degrade, as
  today) and the night from `night_out` still keys the classification and sector.
- Classification and parity gate (`:917-951`): `get_classification(pipeline_run_id=<form
  night's pipeline run>)`; the refusal text says "for the pipeline run of the entry date's
  night" instead of "the latest pipeline run" (no test pins the old text: `grep -rn
  "out-of-scope for the latest" tests/` = 0).
- Sector (`:992-1007`): the form night's candidate row.
- Prefill when neither `--hypothesis` nor `--decision-candidate` is given (R2-1, Branch V,
  CHARC 2026-12-11T12:16:55Z; RD 2026-12-11T12:17:38Z, no dissent): `watch`/`aplus` arms ->
  `default_night`'s offered night travels as ONE bound night,
  `decision_night=_decision_night_verdict(<that night>)`, the SAME builder `--decision-candidate
  <default>` uses (one builder, two callers; no second construction), so `record_entry`'s D102
  block writes its candidate and its label together, bucket-paired, and a same-arm race
  writes the night the CLI read (limitation 13); its label, when not None, is `--hypothesis`
  and the line "Pre-filled --hypothesis: <label> (eval N, session S)" names THAT night
  (unchanged format); a None label still travels bound (no line). Not a night the operator
  named (RD). No verdict on: `resting_fire` (nothing pre-filled; the fire is never the
  default), and one ASCII line: "No --hypothesis pre-filled: the last word for {D} (eval N)
  does not carry {T} as aplus or watch. The fire {cid} (eval M, session S): {label} is inside
  the window; pass --decision-candidate {cid} to name it." (`L-FOLLOW-5`); `off` (nothing
  offered); a raced prefill read (`PREFILL_UNAVAILABLE_TEXT`; no label was read); `--hypothesis`
  typed (the typed label; the candidate from `record_entry`'s default night, as before V).
- `--decision-candidate <int>`, declared LAST (after `--force`; a new manifest-tail test pins
  it). Validated against `nights` for `--entry-date` on EVERY arm; not in the set ->
  `click.ClickException` "--decision-candidate {id} is not offered for {T} on {D}; offered:
  {ids or none}. Nothing was recorded." On success the CLI passes
  `decision_night=_decision_night_verdict(<that night>)` =
  `DecisionNightVerdict(refusal=None, chosen_id=id, candidate_id=id, label=<that night's
  label>, bucket=<its bucket>)`; a raced read with the flag given passes
  `DecisionNightVerdict(refusal=<the route's unavailable text>, chosen_id=id)` (enforced in
  `record_entry`, ordinary path).
- `--hypothesis` together with `--decision-candidate` -> `click.UsageError` before any
  connection (`L-ENC-IC1`).
- `DecisionNightRefusedError` from `record_entry` -> `click.ClickException(ascii_safe(...))`
  (it is not a `ValueError`; no CLI path raised it before A). With no `--decision-candidate`
  (round 1's arm change) the text says the night changed between the check and the write and
  nothing was recorded. The request carries `entry_night_arm` from the command's ONE night read
  (RD condition c).
- Tests: C1-C10, AC1-AC2, BV1-BV10.

### A8 -- instrument text and the deletion
- `latched_origin.py` module docstring `:3-10` and log texts `:848`, `:2730`: rewritten to say
  what the code does today (the ordinary chain reads the entry date's night).
- Delete `_latest_complete_evaluation_run_id`; rewrite the two TEST docstrings 1.9 names so
  they describe the path as it is today (the entry date's night; f3's "NOT via" sentence names
  `default_night`), no assertion changing; the 1.9 grep returns 0.
- Tests: G1-G2.

### A9 -- gates (A)
Full fast suite green on the branch BEFORE Reviewer A; `ruff check swing/` clean; Reviewer A
(`strong`) to convergence; return report per the recipe (commits, RED evidence per test, the
reader census with dispositions, deviations, suite line, A transcripts). Then the
orchestrator's QA, Reviewer B on the merged tree, the merged-head suite line read with the
sha, and the A witness (section 8).

---

## 4. Package B -- task ladder

B starts from A's MERGED head. Same TDD and commit rules. The migration and every Python
mirror land in ONE task (gotcha #11).

### B0 -- mirror census by READ (no code)
Grep EACH kind and tier member separately over `swing/`, `scripts/`, `tests/`
(`fill_unset_provenance`, `watch_fire_relabel`, `last_fire`, `last_word`,
`PROVENANCE_CORRECTION_KIND_FILL_UNSET`, `PROVENANCE_CORRECTION_KIND_WATCH_FIRE`,
`PROVENANCE_CORRECTION_KINDS`, `PROVENANCE_ADMISSION_TIERS_BY_KIND`,
`PROVENANCE_WATCH_FIRE_CORRECTED_FIELDS`, `PROVENANCE_WATCH_FIRE_ORIGIN`, `correction_kind`),
then grep the DISPATCH comparisons (`correction_kind ==`, `kind ==`, `if watch_fire`), and READ
every hit. Known dispatch sites at `5bc1e693` (a lower bound): `models.py:3280, 3494-3504,
3692, 3706-3708, 3755`; `cohort_provenance_correction.py:2285, 2353, 3602, 4183, 4201, 4500`;
`cli.py:3616, 3617, 3620, 3629, 3671, 3969, 3989`. Each gets a disposition in the return report
(three-way by kind; or unchanged because kind-specific to 1 or 2, with the reason).

### B1 -- migration 0043 and every mirror (ONE task, ONE commit)
`swing/data/migrations/0043_provenance_corrections_watch_fire_fill_unset.sql`, in 0042's form
(`L-F10` = K3): `BEGIN;` ... `COMMIT;`, a rebuild into `provenance_corrections__0043`, rows
copied by EXPLICIT column list INCLUDING `correction_kind` (rows 1-3 carry kinds 1, 1, 2 from
the v42 column; nothing is stamped by statement or by DEFAULT), `DROP`, RENAME
bracketed by `PRAGMA legacy_alter_table=ON/OFF` (0042's idiom; `trg_eia_audit_trail` reads the
table and is not dropped), the `sqlite_sequence` carry, and the seven objects re-created.
A reversibility header in 0042's shape listing EVERY edit:
1. `correction_kind ... CHECK (correction_kind IN ('fill_unset_provenance',
   'watch_fire_relabel', 'watch_fire_fill_unset'))`.
2. The four kind-CASE CHECKs each gain a `WHEN 'watch_fire_fill_unset'` arm; the kind-1 and
   kind-2 arms are VERBATIM; `ELSE 0` stays (unknown kind fails closed):
   - `corrected_fields_json`: kind 1's arm (exactly the three fields in order);
   - `applied_value_json`: `trades.candidate_id` an integer equal to `cited_candidate_id`,
     label non-empty text (kind 2's Python-whitespace `trim` set), origin
     `'pipeline_watch_manual'`;
   - `pre_value_json`: kind 1's unset arm (`manual_off_pipeline`, null label, null candidate);
   - `cited_candidate_snapshot_json`: kind 2's arm (bucket `'watch'`).
3. The recommendation-presence CHECK: kind 3 cites none (all three NULL).
4. The coupling CHECK gains `OR (correction_kind = 'watch_fire_fill_unset' AND
   admission_tier = 'last_fire')` (`L-F13`: reuse `last_fire`).
5. `trg_provenance_corrections_citation_graph` = 0042's text with: edit 1, the bucket CASE
   gains `WHEN 'watch_fire_fill_unset' THEN 'watch'`; edit 2, the recommendation CASE gains a
   kind-3 arm (no recommendation; the trade is `pipeline_watch_manual` with entry_intent
   `hypothesis_test_by_design` and carries the applied candidate and label; NO moved-anchor
   clause, kind 3 moves none), JSON reads `json_valid`-guarded; edit 3, a FOURTH tier disjunct
   for kind 3 = kind 2's `last_fire` disjunct with its kind literal changed, so kind 2's
   disjunct stays byte-identical (`L-ENC-IC8`); the RAISE text gains one ASCII sentence naming
   kind 3's graph. `WHEN NOT COALESCE((...), 0)` kept, and every new clause sits inside it.
6. Re-created VERBATIM from 0042: `ux_provenance_corrections_trade`,
   `ix_provenance_corrections_cited_candidate`,
   `trg_provenance_corrections_append_only_delete`, `trg_pc_no_replace` (the `BEFORE INSERT`
   barrier; a DELETE trigger alone is fail-open to `REPLACE`), and
   `trg_provenance_corrections_append_only_update` (it already carries
   `correction_kind IS OLD.correction_kind`).

In the same commit:
- `swing/data/db.py`: `EXPECTED_SCHEMA_VERSION = 43`; `BackupGateSpec(42, "d108",
  PHASE22_D108_PRE_MIGRATION_EXPECTED_TABLES, "_d108_backup_gate", "pre-d108")` in the
  Phase-9 clause shape (`pre_version == 42 AND target_version >= 43`).
- `swing/data/models.py`: `PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET`; it joins
  `PROVENANCE_CORRECTION_KINDS`; `PROVENANCE_ADMISSION_TIERS_BY_KIND[kind 3] =
  {last_fire}`; NEW by-kind maps replacing the `watch_fire` boolean:
  `PROVENANCE_CORRECTED_FIELDS_BY_KIND`, `PROVENANCE_CITED_BUCKET_BY_KIND`,
  `PROVENANCE_KINDS_CITING_NO_RECOMMENDATION`, `PROVENANCE_APPLIED_ORIGIN_BY_KIND` (kind 1
  `pipeline_aplus`; kinds 2 and 3 `pipeline_watch_manual`), `PROVENANCE_PRE_STATE_BY_KIND`
  (kinds 1 and 3 `unset`; kind 2 `watch_manual_labelled`); `_require_value_envelope` gains the kind-3
  arms (pre: unset; applied: watch-manual origin, non-empty label, integer candidate == cited);
  `ProvenanceCorrection.__post_init__` and `_validate_remaining_snapshots` dispatch through
  the maps (a kind not in a map raises).
- `python scripts/schema_manifest.py --write`; the diff to
  `tests/data/schema_manifest_head.tsv` reads EXACTLY three changed line pairs
  (`# schema_version`, `table provenance_corrections`, `trigger
  trg_provenance_corrections_citation_graph`) and ZERO deletions.
- Version-mirror tests stay `test_..._is_head` (no rename sweep in this commit). The head-twin
  pins that name 0042 as the head of the citation/update triggers move to 0043
  (`tests/data/test_22a_task3_epoch_reader.py:301`, `tests/data/test_entry_intent_drift.py:83`,
  `test_migration_0042_watch_fire_relabel.py::test_1m_the_head_citation_and_update_triggers_live_in_0042`,
  and whatever the full suite finds -- 0042's own commit moved 30+ such pins; each moved test
  is listed in the return report).
- Tests: M1-M12.

### B2 -- the kind-3 service (`swing/trades/cohort_provenance_correction.py`)
- `_authorize_watch_fire_fill_unset(conn, *, trade_id, fire_candidate_id, reason, cfg)`, in
  this step order (SELECT-first precedes payload validation):
  1. load the trade; `fire_candidate_id` an int in SQLite's range (kind 2's checks);
  2. SELECT-first: an existing kind-3 row citing this id -> already applied; any other
     existing row -> `_existing_correction_refusal`;
  3. eligibility: pre-state UNSET (`_gate_on_unset_state`, kind 1's gate); entry_intent
     `hypothesis_test_by_design` (RD's gate); the authoritative entry fill's session parsed
     and EQUAL to `trades.entry_date`, else refuse (`L-F5` sub-ruling);
  4. `--reason` (`_reason_or_refuse`);
  5. the latch rung: a fill whose order resolves to a latch link is refused (kind 2's step 5;
     the trigger's tier disjunct refuses it too);
  6. anchor the cited row: exists, same ticker, bucket `watch`, run exists, session `<=` the
     fill session (kind 2's step-6 texts);
  7. `resolve_entry_night(conn, ticker=, entry_date=<fill session>, with_fire=True)`: arm
     `aplus` -> refuse (kind 1's shape); arm `off` -> refuse with the `degrade_note` when set,
     else "no bounded watch fire at or before the fill session"; arm `watch` or
     `resting_fire` with `fire` None -> refuse (the note when set); `fire.row.candidate_id !=`
     cited -> refuse naming the derived fire. B never re-spells A's rule (`L-B2`,
     `L-FOLLOW-6`).
- Values: pre = (`manual_off_pipeline`, None, None); applied = (`fire.keys.hypothesis_label`,
  cited, `PROVENANCE_WATCH_FIRE_ORIGIN`) -- the origin constant, NEVER `keys.trade_origin`
  (`L-C2`); corrected fields = all three; tier `last_fire`; no recommendation; latch columns
  NULL. Write order: `update_cohort_provenance` (all three keys; the writer accepts any
  `TRADE_ORIGINS`, `repos/trades.py:1172`) THEN `insert_provenance_correction` (the trigger
  reads the post-state). Reason clause composed server-side in kind 2's shape, naming the
  resolver arm, the bound and "trade_origin moved from manual_off_pipeline".
- `preview_watch_fire_fill_unset` (SAVEPOINT, `_within_preview_savepoint`) and
  `correct_watch_fire_fill_unset` (rejects a caller-held tx; `_within_write_transaction`).
- **Kind detection (`L-F12` = D):** `preview_fire_correction` / `correct_fire_provenance` load
  the trade and read the existing correction FIRST (an existing kind-2 or kind-3 row is
  answered by its own kind's idempotency or refusal, so a replay after a kind-3 apply returns
  the stored row even though the trade now looks like kind 2's shape); otherwise detect: all
  three keys unset -> kind 3; `trade_origin == pipeline_watch_manual` -> kind 2 (its existing
  functions, unchanged); anything else -> refuse naming the shape found (origin, label
  set/unset, candidate set/unset) and the two shapes this flag admits. Every refusal raised
  after detection is prefixed "detected kind <k> (trade N: origin X, label set|unset,
  candidate set|unset): ".
- Kind 2's eligibility (a) text (an unset trade is now `watch_fire_fill_unset`'s shape, and
  `fill_unset_provenance`'s for an aplus record) and kind 1's last-word sentence (FLAG-2: kind 3's
  one shape, nothing wider; kind 2's (e) quotes it) change in ONE commit with their pinned tests.
  No other kind-1/kind-2 code changes; `derive_cohort_keys_for_fire` is UNCHANGED (`L-C2` choice).
- The derivation-rule pin (`L-CHARC-B0F1`, branch (i)): `swing.trades.origin:resolve_entry_night`
  is its THIRD closure root, beside `_derive` and `_derive_watch_fire`. The members of its
  closure that decide the night, the arm, the fire and its bound (`_bounded_watch_fire`,
  `_complete_runs_at_or_before`, `_ticker_rows_in`, `_PIPELINE_BUCKETS`) and the date it is
  read on (`entry._entry_date_to_iso`, `exit._normalize_trade_event_date_to_iso`) are
  manifested, every other member is excluded with its reason, and ONE rule version is appended
  in the commit that adds the root (`2026-12-11.2`). A consequence, not a limitation: from B on,
  an edit to the entry path's resolver or to any of those members, including a docstring,
  moves the derivation-rule digest and needs a version appended.
- Tests: S1-S17 (with S4a, S4b, S9b).

### B3 -- the reader (`read_provenance_corrections` and its helpers)
- `:4183` origin/bucket expectation and `:4500` recommendation-snapshot dispatch move to the
  by-kind maps / `PROVENANCE_KINDS_CITING_NO_RECOMMENDATION`.
- `:4201`: kind 3 gets `_bounded_fire_drift`: re-run `resolve_entry_night(...,
  entry_date=<frozen fill session>, with_fire=True)`; a different fire -> `CITATION DRIFT`; no
  fire / a note -> `CITATION ANCHOR UNVERIFIABLE`; same fire -> clean.
- `_existing_correction_refusal` (`:2353`) names kind 3's citation explicitly.
- Tests: R-D1-R-D3.

### B4 -- the CLI (`journal correct-cohort-provenance`)
- `--cite-fire-candidate` calls the detecting entry points; the dry run's and the apply's
  FIRST line is "detected kind: <kind> (trade N: origin X, label ..., candidate ...)" (an
  already-applied row prints its stored kind: "correction kind: <kind> (already applied)").
- Kind-3 output: `_recommendation_citation` prints "(none: watch-fire fill)"; the
  `last_fire` explanation line is shared with kind 2.
- Beside the as-of label on a kind-3 dry run AND apply, one line: "current-registry label for
  this night (the entry form's; not written): <label>" -- read by `list_decision_nights(...,
  entry_date=<fill session>)` OUTSIDE the savepoint / write transaction (the progress read
  refuses a caller-held transaction); a raced read prints `PREFILL_UNAVAILABLE_TEXT` there
  (`L-RD-F14`: CHARC's copy pre-run compares the two on trade 31).
- The banked minors (packet D7, seven lines): `cli.py:3616, 3617, 3620, 3629, 3671, 3969,
  3989` compare the models constants / `PROVENANCE_KINDS_CITING_NO_RECOMMENDATION` instead of
  string literals.
- Tests: K1-K6.

### B5 -- gates (B)
Full fast suite green BEFORE Reviewer A; `ruff check swing/` clean; Reviewer A (`strong`) to
convergence; hand CHARC the branch sha at A-convergence (section 8). COMPOSITION: re-run A's
section-5 tests on B's merged head and say so.

---

## 5. Test roster

Each row: id -- file -- world -- PRE-FIX value -- POST-FIX value. "Pre-fix" is the value on
`5bc1e693` code (or "no such symbol" where the test reaches a new name, which is its RED).
**The real shape (brief section 0 / A4):** world W0 = two complete runs, session D (the
ticker `watch`, one narrow H2 match as of its run) and session D+1 (the ticker `skip`); entry
dated D. Candidate rows copy the criteria shape of live candidate 21926 (read `mode=ro` at
execution and frozen into the fixture); the registry and status history come from the kind-2
suite's world builder (`tests/trades/test_cohort_provenance_watch_fire.py`), which admitted
correction 3's shape. **W7** = section 7: session D `watch` with the narrow fire, session D+1
`skip`, entry dated D+1. Files: `R`/`O`/`E`/`L` in `tests/trades/test_d108_*.py`; `P` in
`tests/recommendations/test_decision_nights.py`; `V`/`J`/`W`/`D` in
`tests/web/test_routes/test_d108_*.py` and `tests/web/test_view_models/test_d108_*.py`; `C` in
`tests/cli/test_d108_trade_entry_night.py`; B's in `tests/data/test_migration_0043_*.py`,
`tests/trades/test_cohort_provenance_watch_fire_fill_unset.py`,
`tests/cli/test_correct_cohort_provenance_command.py`.

### 5.1 The resolver (A1)
| id | world | pre-fix | post-fix |
|---|---|---|---|
| R1 last word is the run at or before D | W0 | old reader (`_latest_complete_evaluation_run_id`) returns the D+1 run | `last_word` = D run; arm `watch`; offered/default = the D row |
| R2 entry date before every complete run | W0, D-5 | n/a (new symbol) | arm `off`, nothing offered |
| R3 weekend / holiday entry date | Fri run, Sat entry | n/a | last word = Friday-session run |
| R4 aplus-after-watch on the entry date (F6 = A) | D-1 watch, D aplus, D+1 watch | old offer reads D+1 (watch nights) for every D | entry D: arm `aplus`, offered aplus only; entry D+1: `watch`, aplus row excluded |
| R5 absence is the resting arm (RD) | D watch+fire, D+1 complete with NO row | n/a | arm `resting_fire`, offered = (fire,), default None |
| R6 skip is the resting arm | W7; the D+1 skip row is MGNI's own live row 22294 (eval 219, real criteria: non-pass {adr, proximity_20ma, tightness, vcp_volume_contraction}); a counterfactual variant plants the D row's H2 criteria (non-pass {proximity_20ma}) on the skip row, a shape the emitter never writes (0 of 17,882 live skip rows), so the BUCKET test is what passes it over | n/a | `resting_fire`, fire = D row, label = as-of label, in both variants |
| R7 excluded and error buckets | W7 with D+1 `excluded` / `error` as the emitter writes them (`orchestration.py:265-293`: `criteria=()`, pivot/stop None; live 429 of 429 excluded and 46 of 46 error rows carry no criteria); a counterfactual variant plants the D row's H2 criteria on the excluded row | n/a | `resting_fire`, fire = the D row, in every variant |
| R8 THE BOUND | fire at run k; ticker absent 5 complete runs; skip at D; fire still in the ticker's 5 newest rows | n/a | arm `off`, offered () -- an unbounded (ticker-row) window would offer it |
| R8a THE BOUND'S EDGE, inside (RD test 1) | newest first: D skip = run 1, runs 2-4 complete without the ticker, the fire (watch, one narrow match) = run 5; the fire is the ticker's 2nd newest row; arithmetic in the test comment | n/a | `resting_fire`, offered = (fire,), default None -- a bound of FOUR runs fails |
| R8b THE BOUND'S EDGE, outside (RD test 1) | as R8a with FOUR ticker-less runs between (fire = run 6); the ticker-row window identical (the fire still the 2nd newest row), so only the run bound moves | n/a | `off`, offered () -- a bound of SIX runs fails |
| R9 aplus last fire under skip, an older watch fire behind it (RD test 2) | D-1 watch (one narrow match, H2), D aplus (one narrow match, H1), D+1 skip (real criteria); entry D+1 | n/a | `off`, nothing offered -- a walk continuing past the aplus row would offer the D-1 fire (F3 (iii) = (a), `L-RD-C1`) |
| R10 no narrow fire in window | D watch rows with zero narrow matches, D+1 skip | n/a | `off` -- a fire test of "any watch row" would offer them |
| R11 degrade (F8 = D) | W7 + a newer window row in an eval run with NO complete pipeline row (packet D4 shape) | n/a | `off`, `degrade_note` = the walk's refusal text, no raise |
| R12 malformed date never raises | `entry_date="2026-13-40"` and `"2026-12-10T16:00"` | n/a | `off`, `entry_date` None, note set |
| R13 same-session re-run after the fill (F2 note) | two complete runs session D: the earlier carries the ticker `skip` (22294's real criteria), the later `excluded` as the emitter writes a held name (`notes='open position'`, `criteria=()`); fire on D-1 | n/a | last word = the later run; `resting_fire`, fire = the D-1 row |
| R14 `with_fire` on the watch arm (B) | W0 | n/a | `fire` = the D row only when `with_fire=True`; None otherwise |
| R15 no fire is not a degrade | a ticker with NO candidates rows; a ticker whose rows have zero narrow matches | n/a | arm `off`, `degrade_note` None (a base-class catch would set a note); kind 2's walk still raises the identical text, `isinstance(..., CohortProvenanceCorrectionError)` |

### 5.2 The origin (A2)
| id | world | pre-fix | post-fix |
|---|---|---|---|
| O1 `entry_date` is required | -- | call without it returns an origin | `TypeError` |
| O2 W0 typed after D+1 | W0 | `manual_off_pipeline` | `pipeline_watch_manual` |
| O3 F4 exact, three resting rows | W7 | `manual_off_pipeline` (all three) | fire named + manual path -> `pipeline_watch_manual`; + hyp-recs path -> `pipeline_watch_hyp_recs`; nothing named / an unoffered id -> `manual_off_pipeline` |
| O4 `_ORIGIN_NIGHT_BUCKET` pairs on all three non-off rows | R4/W0/W7 | n/a | `_ORIGIN_NIGHT_BUCKET[origin] == night.bucket` for aplus, watch and named-fire |

### 5.3 The offer (A3)
| id | world | pre-fix | post-fix |
|---|---|---|---|
| P1 offered for D after D+1 exists | W0 | `[]` | `[D night]`, label = `label_for_candidate` (current registry) |
| P2 a night after the fill is never offered (D106 mirror, packet D8: no in-window narrow fire at or before D) | D skip, D+1 watch, entry D | `[D+1 night]` | `[]` |
| P3 resting arm label is the as-of label, no progress read | W7 (progress reader patched to raise) | `[]`, no raise | `[fire]`, label = `derive_cohort_keys_for_fire(...).hypothesis_label`, reader never called |
| P4 `night_out` hands back the night read | W0 | n/a | `night_out[0]` is the `EntryNight` whose rows were labelled |

### 5.4 The service (A4)
| id | world | pre-fix | post-fix |
|---|---|---|---|
| E1 fallback reads default_night only | W0 via `record_entry` (no verdict) | candidate NULL, origin off | candidate = D row, origin watch-manual |
| E2 resting arm, nothing named -> nothing attached (`L-FOLLOW-1` pin) | W7, no verdict | NULL keys, off | NULL keys, off -- an `offered[0]`-reading fallback would attach the fire |
| E3 resting arm, fire named | W7, verdict = fire | `DecisionNightRefusedError(None)` | origin watch-manual, candidate = fire, label = as-of label |
| E4 applied origin is never `keys.trade_origin` (`L-C2` pin, A's arm) | W7 named | n/a | `trades.trade_origin == 'pipeline_watch_manual'` and `!= derive_cohort_keys_for_fire(...).trade_origin` (`pipeline_aplus`) |
| E5 a race inside the reservation (resting arm) | W7, fire named and validated by the route; a complete run for session D+1 whose `run_ts` ranks BELOW the existing D+1 skip run (started earlier, committed after the route's read, before `BEGIN IMMEDIATE`) carries the ticker as `watch` with one narrow match. The skip run stays the last word (the arm stays `resting_fire`); the derived fire moves to the racing row (or, if its same-session gate refuses, the arm degrades to `off`); either way the named D fire is no longer offered. A racing run ranking ABOVE the skip run makes the last word `watch`: an ARM CHANGE, refused by round 1's check (AR3, limitation 13), not this test's | n/a | the reserved `resolve_trade_origin` returns `manual_off_pipeline` (1.8: an id not offered), the `_ORIGIN_NIGHT_BUCKET` pairing refuses: `DecisionNightRefusedError(None)`; nothing written |
| E6 degrade writes honest-unset with ONE warning | R11 world via `record_entry` | entry written unset, no warning | entry written unset; exactly one WARNING naming the note; no raise |
| AS1 `entry_night_arm` defaults to no claim | `mgni_req` | AttributeError | None |
| AS2 an unknown arm is a typed error | `entry_night_arm="resting"` | TypeError (no field) | `ValueError` naming the field |
| AS3 a caller passing no arm is unchanged | W0 on D+1, a same-session `watch` run planted at the service's read, no claim | `('pipeline_watch_manual', <planted>, None)` | identical (no claim, no check) |
| AS4 a differing claimed arm refuses | AS3's race, claim `resting_fire` | the AS3 row | `DecisionNightRefusedError(None)`, `text` None, no trade |
| AS5 the same claimed arm records | W0 on D+1, claim `resting_fire`, no race | TypeError (no field) | `('manual_off_pipeline', None, None)` |
| AS6 latched, differing arm: logged and written | 22-A case-1 latch world, claim `off` (the service reads `aplus`) | TypeError (no field) | the same row as with no claim; exactly one `arm change` WARNING |

### 5.5 The form, the route and the CLI (A5-A7), through the production wiring
| id | surface | world | pre-fix | post-fix |
|---|---|---|---|---|
| V1 GET default date is the auto-fill date | GET, auto-fill stubbed `populated` with entry_date D | W0 | no chooser (nights read for "latest") | chooser offers the D night, `decision_entry_date` = D |
| V2 GET default date is today without auto-fill | GET, today frozen at D | W0 | no chooser | D night offered |
| V3 resting arm renders none + fire, none selected | GET | W7 (today D+1) | no chooser | two options, `value="none" selected`, the fire with session/eval/as-of label, the why-line |
| V4 absence renders the same | GET | R5 world | no chooser | as V3 |
| V5 no fire, nothing offered | GET | R10 world | no chooser | no chooser |
| V6 degrade note beside the field | GET | R11 world | no note | note rendered; no chooser |
| V7 watch/aplus chooser unchanged, no none option | GET | W0 at D | (no chooser at D) | options = offered nights, newest selected, no `value="none"` |
| V8 template `:98` untouched | -- | -- | -- | the sizing-hint markup byte-identical to `5bc1e693` |
| J1 D106 mirror attaches no PE and records | GET+POST | D skip, D+1 watch with a PE row, entry D | GET attaches D+1's PE; POST records `pipeline_watch_manual`, candidate D+1, PE D+1 | GET attaches none; POST records `manual_off_pipeline`, NULL candidate, NULL PE |
| J2 sector/pivot/stop from the form night | GET | D watch (sector A), D+1 watch (sector B), entry D | sector B | sector A, `sector_industry_evaluation_run_id` = D's eval |
| J3 classification from the form night's run | GET | classification rows differ D vs D+1 | D+1's | D's, anchor = D's pipeline run |
| J4 resting arm: no PE, last-word row's sector | GET | W7 (skip row has a sector) | (latest = D+1 skip row's sector, no PE) | same sector source (the last word IS D+1 here), PE None; absent ticker -> sector "" |
| J5 explicit hyp-recs PE validated against the form night | GET with `?pattern_evaluation_id=` from D+1, entry D | D, D+1 watch | D+1 PE accepted | rejected, falls back to D's highest composite |
| W1 A4 typed after the D+1 run | POST | W0 | `manual_off_pipeline`, candidate NULL, label NULL | `pipeline_watch_manual`, candidate D, label = D's D102 label |
| W2 parity (THE RULE) | POST before D+1 exists vs after | W0 | before: watch keys; after: NULL keys | identical (origin, candidate, label) |
| W3 D106 mirror | POST | P2 world | candidate D+1, origin watch | `manual_off_pipeline`, NULL keys |
| W4 W7, "none" posted | POST | W7 | NULL keys (no chooser) | NULL keys, `manual_off_pipeline` -- an implementation defaulting to the fire would attach it |
| W4b W7, "none" with a non-empty hidden `hypothesis_label` posted (`L-CHARC-C2`) | POST | W7 | rung (d) 400 ("choice 'none' is not an integer"), nothing written | recorded, `manual_off_pipeline`, label NULL, candidate NULL -- an implementation letting the posted label stand writes it |
| W5 W7, fire named | POST | W7 | 400 "no longer offered", nothing written | origin `pipeline_watch_manual` (hyp-recs: `_hyp_recs`), candidate = fire, label = as-of, PE NULL |
| W6 absence, fire named | POST | R5 world | 400, nothing written | keys as W5 |
| W7 bound refusal at POST | POST naming the stale fire | R8 world | 400 | 400 "no longer offered"; nothing written |
| W8 parity on W7 and on the absence world | POST before vs after the D+2 run, fire named | W7; R5 world | n/a | identical keys on each |
| W13 A4 edge worlds through the wiring | POST and CLI | R2 (before every run), R3 (weekend), R4 (aplus-after-watch, entry D) | each keyed by the newest run at typing time | R2: off, NULL keys; R3: Friday's night's keys; R4: `pipeline_aplus`, the D aplus night |
| W14 no fire in the window, POST and CLI | POST, CLI | R10 world, entry D+1 | NULL keys, off | NULL keys, off, nothing offered -- a fire test of "any watch row" would attach one |
| W9 "none" on a watch arm runs the ladder | POST `decision_candidate_id=none` | W0 | rung (d) 400 | rung (d) 400 (unchanged) |
| W10 tier (e) uses the submitted date | POST with a D+1 PE anchor, entry D, no envelope | J1 world | records (latest = watch) | tier (e) 400, text = LK5's one amendment (names the entry date's night; equal to `entry._PE_ANCHOR_MESSAGE`; ASCII); recovery form built for D carries no PE |
| W11 malformed date, same raiser | POST `entry_date="2026-12-10T16:00"` | W0 | `EntryInputDomainError` 400 text T | the identical 400 text T; nothing written |
| W12 recovery re-render is built for the submitted date (5g) | POST that fails rationale validation, entry D | W0 (today D+1) | recovery offer computed for today (none) beside date D | offer for D (the D night) |
| D1 date changed, decision anchor posted | POST of the form built for D+1 (resting arm, fire offered; that form carries NO PE anchor -- the tier-(e)-first case is W10 and limitation 11), entry_date edited to D | W0 | no date-changed verdict (the field does not exist) | 400 with the date-changed text; fresh offer for D (watch arm, D night default); drafts kept; `decision_entry_date`=D |
| D2 date changed, nothing posted, offer for the submitted date | POST of the form built for D-5 (before every run: nothing posted), entry_date edited to D | W0 | records NULL keys | 400; fresh offer for D |
| D3 date changed, sector anchor only | POST, sector posted, no offer either side | ticker with a skip row both dates | records | 400 (the sector anchor is date-dependent) |
| D4 date changed, nothing on either side | POST | ticker absent from every run | records off | records off (no verdict) |
| D5 dates equal | POST, `decision_entry_date`=entry_date | W0 | records | records (no verdict) |
| D6 latched entry, date changed: logged, not refused (LK7) | POST with a latched envelope and a posted sector anchor, date edited | 22-A latch world | records, no log line | records the latch's keys; exactly one warning names the refused verdict |
| D7 `decision_entry_date` round-trips the soft-warn confirm | POST over the soft-warn cap, then the confirm resubmit | W0 | n/a (no field) | the confirm form carries it; the resubmit records with no date-changed verdict |
| D8 round-trips every recovery form | missing-field 400, duplicate 400, rerender-with-error | W0 | n/a | each recovery form carries `decision_entry_date` = the submitted date |
| D9 the stated 400 cost | POST, past date typed over today's default, no auto-fill | W0 (today D+1, entry D) | records NULL keys (late-typing defect) | one 400, drafts kept, D's night offered; the resubmit records D's keys |
| C1 manifest tail | -- | -- | no such option | `trade_entry_cmd.params[-1].name == "decision_candidate_id"` |
| C2 A4 typed after the D+1 run | CLI | W0 | `manual_off_pipeline`, NULL keys | `pipeline_watch_manual`, candidate D, label D's; line "Pre-filled --hypothesis: ... (eval N, session D)" |
| C3 parity | CLI before vs after D+1 | W0 | differ | identical |
| C4 D106 mirror | CLI | P2 world | candidate D+1 | NULL keys, off |
| C5 W7, no flag | CLI | W7 | NULL keys, no fire line | NULL keys; the resting line names the fire and `--decision-candidate <id>` |
| C6 W7, `--decision-candidate <fire>` | CLI | W7 | exit 2 (no such option) | keys as W5 |
| C7 not offered | CLI `--decision-candidate <other id>` | W7 | exit 2 | ClickException listing offered ids; trades count unchanged |
| C8 watch arm, an older watch night named | CLI | D-1 watch, D watch | exit 2 | candidate D-1, label D-1's |
| C9 `--hypothesis` with `--decision-candidate` | CLI | W7 | exit 2 (no such option) | UsageError; no connection opened |
| C10 classification parity gate | CLI `--chart-pattern-operator` | J3 world, entry D | reads D+1's classification | reads D's; refusal text names the entry date's night |
| AR1 R1-1: resting "none" untouched, then a same-session `watch` run | POST | W0 on D+1, run planted at the service's read | `('pipeline_watch_manual', 22295, None, None)` | 400 "no longer offered", nothing written |
| AR2 R1-2: an older watch night named, then a same-session `excluded` run | POST | D watch fire, D+1 watch zero-match, entry D+1 | `('pipeline_watch_manual', 21926, <the watch-arm label>, None)` | 400, nothing written |
| AR3 the mirror: the resting fire named, then a same-session `watch` run | POST | W0 on D+1 | `('pipeline_watch_manual', 21926, <the as-of label>, None)` | 400, nothing written |
| AR4 off to watch (CHARC's third door, CONFIRMED) | POST | D skip only, entry D, a same-session `watch` run | `('pipeline_watch_manual', <planted>, None, None)` | 400, nothing written |
| AR5 RD (d): the SAME arm, resting "none" untouched | POST | W0 on D+1, no race | the same row (W4) | claim `resting_fire`; `('manual_off_pipeline', None, None, None)`, not refused |
| AR6 / AR7 the route claims the arm it read, `off` included | POST | W0 on D (watch); D skip only (off) | no claim | claims `watch` / `off`; records as today, no arm log |
| AC1 the CLI refuses an arm change | CLI | W0, `--entry-date` D+1, a same-session `watch` run planted | exit 0, `[('pipeline_watch_manual', 22295, None)]` | exit 1, ASCII "Nothing was recorded", no trade |
| AC2 the CLI, same arm | CLI | W0, D+1, no race | (C5's row) | `[('manual_off_pipeline', None, None)]` |
| G1 an off form open across a same-session `watch` run (Branch G) | GET, run lands, POST | D skip only, entry D | 200, `('pipeline_watch_manual', 2, None, None)` (2 = the planted row) | 400, nothing written; recovery form built for D carries `decision_entry_arm` = `watch` |
| G2 the same window, arm unchanged | GET, `skip` run lands, POST | D skip only, entry D | the same row, claim `off` | `('manual_off_pipeline', None, None, None)`, claim `off`, not refused |
| G3 a tampered (valid, wrong) claim only refuses | POST | W0 at D (`off`, `resting_fire`); D skip only (`watch`, `aplus`) | records the service's row | 400, nothing written |
| G4 condition 1: a claim not bound to the submitted date is not used | POST, claim `watch` | D4's world; built for D+1, entry D; and no `decision_entry_date` | records off | records off, the route's own arm `off` passed (a G honouring the claim whatever the date refuses) |
| G5 condition 2: a claim outside `ENTRY_NIGHT_ARMS` | POST `bogus`, `WATCH` | D skip only | 200, records off | 400 at the route, nothing written, `record_entry` never called; recovery form carries `off` |
| G6 a FUTURE-dated form across the nightly (CHARC 2026-12-11T11:26:52Z) | refused POST for D+1 typed on D, nightly for D+1 lands (`watch`), POST of the recovery form | D skip only, today D | 200, `('pipeline_watch_manual', 2, None, None)`, entry date D+1 | 400, nothing written; recovery form built for D+1 carries `watch` |
| G7 every GET form carries its arm | GET | W0 at D, D+1, 12-05 | no field | `watch`, `resting_fire`, `off` |
| G8 every recovery form carries its own read's arm | missing-field 400, rerender-with-error | W0, built for D+1, entry D | no field | `watch` (D's), not the posted claim |
| G9 the claim round-trips the soft-warn confirm | POST over the cap, the confirm resubmit | W0 at D | no field | the confirm form carries `watch`; the resubmit records D's keys |
| BV1 the CLI's implicit default on a same-arm race (Branch V) | CLI, no flag | W0, entry D, a same-session D `watch` run (baseline label) planted at the service's read | `[('pipeline_watch_manual', 22295, <21926's H2 label>)]` (new night's candidate, old night's label) | `[('pipeline_watch_manual', 21926, <21926's H2 label>)]`, not refused; line 3 by the H2 read rule |
| BV2 one builder: the implicit default IS the `--decision-candidate <default>` verdict | CLI, no flag vs `--decision-candidate 21926` | W0, entry D | implicit: `decision_night` None | equal verdicts; equal rows (C2's) |
| BV3 the aplus arm | CLI, no flag | W13 R4's world | `decision_night` None | the D aplus row's verdict, bucket `aplus`; W13 R4's row |
| BV4 the resting arm: no verdict | CLI, no flag | W0, entry D+1 | no verdict, OFF | the same (green both sides by design) |
| BV5 the off arm: no verdict | CLI, no flag | D skip only | no verdict, OFF | the same |
| BV6 `--hypothesis` typed: no verdict | CLI | W0, entry D | `('pipeline_watch_manual', 21926, 'my label')`, no verdict | the same |
| BV7 a raced prefill read: no verdict | CLI, label read raises after the night is handed back | W0, entry D | degrade line, `('pipeline_watch_manual', 21926, None)`, no verdict | the same |
| BV8 no second construction | AST over `swing/cli.py` | -- | the one `refusal=None` verdict inline in `trade_entry_cmd` | exactly one, inside `_decision_night_verdict` |
| BV9 the latched path (service; the CLI carries no envelope) | `record_entry` with the CLI builder's verdict for the default night | 22-A latch world; a later aplus run (differs) or none (same) | `AttributeError` (no builder) | one D102 latch-wins warning where the default differs, none where equal; the latch's keys either way |
| BV10 a default night with a None label still travels bound | CLI, no flag | D aplus with no criteria rows (synthetic) | `decision_night` None | verdict with `label` None; no prefill line; `('pipeline_aplus', <row>, None)` both sides |

### 5.6 Locks and instrument (A)
| id | pin | pre-fix | post-fix |
|---|---|---|---|
| L1 LK1/LK3: the malformed date raises the same exception, text and point | `record_entry` with a malformed date, AST of `record_entry` body unchanged in its `try` count | `EntryInputDomainError` text T at `:1267` | identical; `test_k3a_...` (`test_22a4_clause2_settlement.py:279`) unchanged and green |
| L2 LK4: clause (d) still measures the seam | `test_the_lock_d_...` (`test_22a_task9_entry_wiring.py:1095`) plus a sibling asserting BOTH traces contain the entry-night resolver's `pipeline_runs` read and NEITHER contains a `latch_order_mandate_links` read | equal counts | equal counts; the resolver read present on both sides (not vacuous); no latch-table statement on either (the seam's delta is zero) |
| L2b LK4b: LOCK (a)'s golden | `test_the_lock_a_an_unlatched_fill_is_byte_identical_with_cfg_passed` | green | green unchanged (the FTRE world's last word at 2026-07-27 is the latest run) |
| L3 LK2: the 22A-R4-01 race tests (`:1309`, `:1347`, through `_race_derive_trade_origin`) | the stub at `test_22a_task9_entry_wiring.py:1291` patches `entry_mod.resolve_trade_origin` (A4 removes every `entry.py` call of `derive_trade_origin`), takes the new keywords, returns the tuple and records its origin `[0]`, so `returned[0] == "pipeline_aplus"` and `len(returned) == 2` read what they say; its racing run (`_commit_a_newer_empty_run`, session 2026-07-27 = `FILL_SESSION`, `:1245-1265`) already lies AT the entry date, so it still moves D's night and the world is unchanged | the stub left on `derive_trade_origin` would never run (`returned` empty, `IndexError`) | the reserved read sees the racing run as the last word with no FTRE row; the resting arm finds no watch fire (the one fire is aplus, `off`), so `manual_off_pipeline` lands and the PE-anchor guard still bites |
| L4 validator never keys on the origin value | `test_the_validator_never_keys_a_rule_on_the_trade_origin_VALUE` (`:1209`) | green | green, unchanged |
| G1 the deletion | `grep -rn "_latest_complete_evaluation_run_id" swing/ tests/ scripts/ --include=*.py` | 11 lines | 0 |
| G2 #31 texts | `latched_origin.py:3-10`, `:848`, `:2730`, `entry.py:2160` contain no "latest run" claim about the ordinary chain | contain it | rewritten |
Existing suites that MUST stay green unchanged (LK5, LK6, LK9, LK10): the PE/decision/sector
ladder tests (`tests/web/test_routes/test_trades_route.py`, the D102/D86 suites
`test_entry_refusal_rule_decision_night.py`, `test_fx2_claimed_undecodable_round_trip.py`),
the 22-A latch suites, the kind-2 and D102 suites, and
`tests/web/test_routes/test_entry_form_rider_{drafts,floor_parity,three_paths}.py`.

### 5.7 Package B
| id | pin | pre-fix | post-fix |
|---|---|---|---|
| M1 a kind-3 row of the right shape is admitted | raw INSERT on a v43 db | CHECK refuses the kind | admitted |
| M2 each kind-3 arm refuses its violation (pre not unset; applied origin not watch-manual; candidate != cited; bucket not watch; a recommendation present; tier not last_fire; two corrected fields) | raw INSERTs | n/a | each refused by its CHECK |
| M3 the citation trigger's kind-3 graph | trade not watch-manual / not by-design / keys not applied; a latched fill | n/a | each refused by the trigger |
| M4 `WHEN NOT COALESCE` | a kind-3 probe missing a required JSON key | n/a | refused (fail-open would accept) |
| M5 `BEFORE INSERT` barrier | `INSERT OR REPLACE` over row 3 | refused (v42) | refused (v43) |
| M6 kinds 1 and 2 verbatim | the kind-1/kind-2 CASE arms and the kind-2 tier disjunct extracted from 0042 and 0043 | n/a | byte-equal |
| M7 rows 1-3 carried | migrate a v42 copy holding rows 1-3 | n/a | every column byte-equal; kinds 1,1,2 |
| M8 the drift test (THE comparator; test 1m extended) | TEXT: SQL kind IN-list, coupling, presence, bucket CASE, corrected-fields arms, and the applied-origin and pre-state literals per kind vs `PROVENANCE_CORRECTION_KINDS`, `_TIERS_BY_KIND`, `_KINDS_CITING_NO_RECOMMENDATION`, `_CITED_BUCKET_BY_KIND`, `_CORRECTED_FIELDS_BY_KIND`, `_APPLIED_ORIGIN_BY_KIND`, `_PRE_STATE_BY_KIND`. BEHAVIOUR: a probe matrix, per kind, of pre/applied envelopes (unset vs set pre-state; each origin; empty and whitespace-only label; integer vs text candidate; candidate == / != cited) run through BOTH 0043's table-only CREATE (no triggers, 0042 test 1j's `_table_only` form) and `ProvenanceCorrection.__post_init__`, asserting the same accept/refuse verdict row by row except kind 1's two pinned cells, each held to its direction and reason (`L-CHARC-U1F1`) | 2 kinds agree (text only) | kinds 2 and 3 agree in text and behaviour; kind 1 agrees in text and in behaviour except the two pinned cells; each member grepped separately |
| M9 manifest | `schema_manifest_head.tsv` diff | n/a | 3 changed line pairs, 0 deletions |
| M10 backup gate | migrate v42 -> 43 | no gate | `swing-pre-d108-migration-<UTC>Z.db` written first; not written for v41 -> 42 alone |
| M11 head version | `test_expected_schema_version_is_head` | 42 | 43 |
| M12 model twins | `ProvenanceCorrection(...)` for each kind-3 violation in M2 | n/a | `ValueError` naming it |
| S1 THE CASE (trade 31's shape, watch arm) | dry run then apply | refused: "eligibility (a): ... is 'manual_off_pipeline'" | first line "detected kind: watch_fire_fill_unset ..."; trade -> `pipeline_watch_manual`, candidate = the D fire, label = as-of; row pre = (`manual_off_pipeline`, null, null), tier `last_fire`, no recommendation |
| S2 resting arm (W7 filled D+1) | apply | refused (a) | admitted, fire = D row |
| S3 absence (R5 world filled D+1) | apply | refused | admitted |
| S4 bound (R8 world) | apply | refused | refused by the SAME predicate as R8/W7 ("no bounded watch fire ...") |
| S4a bound edge, inside (R8a world, filled on D; RD test 1, B's half) | apply | refused | admitted, fire = the run-5 row |
| S4b bound edge, outside (R8b world, filled on D; RD test 1, B's half) | apply | refused | refused by the same predicate as R8b |
| S5 intent | standard-intent unset trade | refused (a) | refused (intent) |
| S6 fill session != `trades.entry_date` | planted divergence | refused (a) | refused (the date) |
| S7 cited != derived fire | cite D-1 | refused (a) | refused naming the derived fire |
| S8 latched fill | 22-A latch world, unset trade | refused (a) | refused (latch rung) |
| S9 aplus arm | last word aplus at the fill | refused (a) | refused (kind 1's shape) |
| S9b aplus stop with an older watch fire (R9 world, filled D+1; RD test 2, B's half) | apply citing the D-1 fire | refused (a) | refused (no fire: the walk stops on the aplus row) |
| S10 applied origin is never `keys.trade_origin` (`L-C2` pin, B) | S1 | n/a | applied origin `pipeline_watch_manual` != `pipeline_aplus` |
| S11 SELECT-first after apply | replay S1 with the same id, `reason=None` | n/a | the existing id; detected kind printed from the stored row (kind 3), not re-detected as kind 2 |
| S12 kind 2 unchanged | correction 3's world | admitted as kind 2 | admitted as kind 2; `derivation_rule_version` is the ONE expected difference, its value B's head `2026-12-11.2` (`L-CHARC-B0F1` item 4); the reason's server clause carries that value as text and is compared with the token restored; every other column byte-equal to the pre-arc result (frozen by executing `5bc1e693`) |
| S13 neither shape | `pipeline_aplus`; `manual_off_pipeline` with a label | refused (a) | refused naming the shape found and both admitted shapes |
| S14 D106 shape | `pipeline_watch_hyp_recs` + label + after-fill candidate | refused (a) | refused (not kind 3's pre-state; kind 2 refuses the origin) |
| S15 kind-2 (a) text moved | the pinned kind-2 test | old text | new text names `watch_fire_fill_unset` for the unset shape |
| S16 degrade at B | R11 world filled D+1 | refused (a) | refused with the walk's text (A and B never diverge) |
| S17 the third closure root (`L-CHARC-B0F1`) | the closure walk from `swing.trades.origin:resolve_entry_night` | no root there (the resolver in neither the manifest nor the exclusions) | every member manifested or excluded with its reason; the walk reaches the selection through the resolver's `cpc` alias; row 3 reads clean under B's head |
| R-D1 reader clean | S1 then read | n/a | no drift lines |
| R-D2 reader drift | S1, then a newer narrow fire planted inside the bound | n/a | `CITATION DRIFT` naming the new fire |
| R-D3 reader unverifiable | S1, then the fire's pipeline row made non-complete | n/a | `CITATION ANCHOR UNVERIFIABLE` |
| K1 first line, dry run | CLI S1 | n/a | line 1 = "detected kind: watch_fire_fill_unset (trade N: ...)" |
| K2 first line, apply | CLI S1 | n/a | line 1 = the detected kind |
| K3 refusal names the shape | CLI S13 | old (a) text | "detected kind ..." / the shape found |
| K4 the current-registry label line | CLI S1 dry run and apply | n/a | both labels printed; the written one is the as-of label |
| K5 the seven literal lines | AST: no string constant in `cli.py` equals a kind or tier value | 7 hits | 0 |
| K6 parameter manifest unchanged | existing `tests/cli/test_correct_cohort_provenance_command.py:86` | green | green (no new flag) |

---

## 6. Stated limitations (each ruled; reasons in the ledger)

1. **The funnel skew (`L-F4`):** an entry on the section 7 arm whose fire is named is counted
   by the V1 funnel as "a watch-taken on a session whose run had the name as skip" -- a taken
   without a same-run identified. Rare by construction.
2. **Kind 3's applied origin is always `pipeline_watch_manual` (`L-F10`):** the entry path of an
   unset row is not stored, so a fill that came off the hyp-recs button is repaired to the
   manual origin.
3. **A section 7 entry carries a NULL `pattern_evaluation_id` (`L-FOLLOW-4`):** naming the fire
   sets candidate, label and origin; it does not attach the fire night's pattern evaluation.
4. **Session grain (`L-RD-F2` = S):** every complete run whose action session is at or before
   the entry date counts, ties inside the session broken by `(run_ts, id)`; a same-session
   re-run that STARTS after the fill counts and can carry the traded ticker as `excluded`.
   Measured live 2026-12-11 (`mode=ro`): 204 complete evaluation runs; 30 same-session
   groups; 23 complete runs started on or after their own action-session date, the latest
   eval 103 at `2026-07-01T06:30:23`, NONE since. The one live instance is T3 CC (eval 28, an
   intraday re-run, pre-epoch tuition, never relabelled). With RD's absence change such a
   re-run lands on the section 7 arm, where the operator can name the fire.
5. **The date change costs one 400 (`L-F6`):** an entry typed for a past date without a Schwab
   auto-fill costs the operator one 400 round trip, drafts kept. The HTMX refresh (F6 = H) is
   BANKED; its trigger is the operator calling the extra round trip a nuisance.
6. **D106's shape is OUT of B (`L-F10`, brief B2):** a later night attached (trade 21) is not
   kind 3's pre-state; RD has not asked for trade 21.
7. **The CADL shape stays kind 1's (`L-RD-F1`):** an A+ order whose ticker was screened out on
   the fill night is answered by A as unset and by kind 1 later, as today.
8. **An aplus last fire under a non-firing last word is OUT (`L-RD-F3` (iii) = (a)):** not
   offered; it is kind 1's shape and goes on the register.
9. **The standalone-eval fallback leaves the entry path (packet D9):** the deleted latest-night
   lookup fell back to a standalone `evaluation_runs` row when the newest complete pipeline
   row had a NULL eval id; live 13 such rows (ids 8-20), the last 2026-04-24, 0 since.
10. **A latched entry with a changed date (`L-F6`, LK7):** the date-changed verdict is logged,
    not refused; the posted date-dependent anchors persist as their own ladders validate them.
11. **Tier (e) can answer a date change first:** when a changed date makes the submitted date
    off-pipeline and a PE anchor was posted, tier (e) refuses with its text (LK5) before the
    date-changed verdict is read; it is the same single round trip, and the recovery form is
    built for the submitted date. A malformed (tampered; the input is `type=date`) date with a
    PE anchor can likewise surface tier (e)'s text; no row is written either way.
12. **Two label sources by arm (`L-RD-F3` (v), `L-K-LABEL`):** a `watch`/`aplus` night carries
    the current-registry suggestion (D102, unchanged); the section 7 fire carries the as-of
    label kind 2 and B write. B writes the as-of label on every arm (`L-RD-F14`).
13. Inside the reservation an ARM CHANGE is refused. When the arm the form or the CLI read was
    built on differs from the arm the reserved read derives, the ordinary path raises the
    existing 'no longer offered' refusal and nothing is written, for a named night and for the
    resting arm's 'none' alike (RD, round 1; R1-1 and R1-2). What remains is the SAME-ARM case
    on the watch and aplus arms: D102's bucket-only pairing stands (D102 T2.3;
    entry.py:2315-2320), so a same-session complete run landing between the route's validation
    and BEGIN IMMEDIATE can leave a named night outside the window while its bucket still
    pairs, and the row is written with that night. The same holds for a night nobody named:
    the web's untouched default, and from R2-1 (Branch V) the CLI's, is posted as one bound
    night, so on that race the row carries the candidate and the label of the night the read
    saw; that night is then strictly earlier than the new last word, and the row reads on line
    3 of the H2 read rule although nothing was named. Pre-existing, not introduced here, and
    narrowed by A: a later-session run no longer moves the entry date's night. On the resting
    arm the same-arm case is closed: the origin depends on membership (1.8), so a named fire
    that is no longer the offered fire is refused (E5). Live: 0 complete runs started on or
    after their own action session since 2026-07-01 (item 4).
14. **A future entry date is accepted (CHARC 2026-12-11T11:26:52Z; the guard BANKED, not in
    A):** a future entry date is accepted and resolves against whatever complete run exists at
    or before it at typing time, so a future-dated entry is keyed to a night that may not be
    its last word once that session arrives. Nothing on the entry path refuses a future date
    (`_entry_date_to_iso` / `_normalize_trade_event_date_to_iso` and `validate_for_operation`
    check shape and required fields only; the date input has no `max`; 1.2 has no cap at
    today), and a recovery form is built for the submitted date. A form left open across the
    session's own nightly is refused by Branch G (G6). Whether an auto-fill can date a form
    after the HST day (an ET pre-market fill) is NOT VERIFIED.
15. The form's arm claim (decision_entry_arm) protects an honest form against a night that changed under it. It is not a defence against a hand-edited hidden field. A claim altered to equal the arm the service reads at the write is not refused, and the entry then records exactly what a submission carrying no claim records: the night as the service reads it at the write. The claim is never authority: no altered claim can make the service write a value it would not itself derive.
16. **A duplicated JSON key reads one way in SQL and another in Python (CHARC `L-CHARC-R1`
    item 1; Reviewer A R1-1):** on an envelope carrying a key twice `json_valid` is 1, SQLite's
    `json_extract` reads the FIRST value and Python's `json.loads` the LAST, so a row the
    citation trigger admits can read otherwise in the model and the reader; 0042's kind-1 and
    kind-2 arms read the same way, so the split is every kind's, not kind 3's. Unreachable
    through the service: one repo writer (`repos/provenance_corrections.py:85`, a fixed column
    list) and three callers (`cohort_provenance_correction.py:3345`, `:3982`, `:4421`), each
    serialising every envelope with `json.dumps` of a dict, which cannot emit a duplicate key.
    Reach: a raw INSERT on plain sqlite3 only. Reopens on a second writer of
    `provenance_corrections`, any writer that does not serialise from a dict, or the D65 rider
    (register D65 R2-1: a key-count belt for all kinds). No test pins the split.
17. **The close warning can be stdout's first line (CHARC `L-CHARC-R2`; Reviewer A R2-1):** when
    `conn.close()` fails after a durable fire-mode apply AND stderr writes raise while stdout
    works, the 22-F sink falls back to stdout, so stdout's line 1 is "WARN: the write IS
    recorded; ..." and line 2 the detected kind; exit 0, every line printed, the row durable
    (measured, `u8/r2-1-probe.txt`). Accepted: only ORDER is lost, under two faults at once;
    and the line that takes first place is the one that should -- the 22-F fallback exists so
    the durable fact reaches the operator on whatever stream works. The first-line rule holds
    on stdout whenever the warning has a working stderr or does not fire. Reopens on any
    consumer that parses this command's first line, or a change to the 22-F sink's fallback.
    No fix; pinned by `tests/cli/test_d108_b_lim17_close_warn_first_on_stdout.py`.
18. **Two kind-3 service predicates have no trigger twin (CHARC `L-CHARC-B-B`; Reviewer B
    B-1, B-2):** the citation trigger does not check that the cited candidate is
    `resolve_entry_night`'s fire inside its five-run bound (B-1), nor that the frozen fill
    session equals `trades.entry_date` (B-2; it checks the session only against the fill's
    `fill_datetime`), so a raw INSERT the service would refuse can pass it. Accepted: the
    trigger's predicates are a SUBSET of the service's by rule (the service is the authority;
    the defect the rule prevents is a trigger STRICTER than the service); one repo writer
    (`repos/provenance_corrections.py:85`) and three callers, the kind-3 caller refusing both
    before the write (`cohort_provenance_correction.py:4138`, the resolver from `:4196`); SQL
    cannot call the resolver, and a SQL copy of the bound would be a second definition to
    drift. Reach: a raw INSERT on plain sqlite3 only. Reopens on a second writer of
    `provenance_corrections`, or the D65 rider, which takes B-2's clause. No test pins the gap.

---

## 7. What the plan KEEPS -- mechanic and surface

| # | Kept claim | Mechanic | Surface |
|---|---|---|---|
| KP1 | LK1 ordering | statement order in `record_entry` (`:1242` -> `:1267` -> `:1268`); the resolver never raises, so no new branch precedes `:1267` | L1, L4 |
| KP2 | LK2 | the re-derivation stays under `if reserve:` inside the caller's `BEGIN IMMEDIATE` and replaces origin AND night from one read | L3, E5 |
| KP3 | LK3 | no `try` added to `record_entry`; the resolver's degrade is caught INSIDE `_bounded_watch_fire` | L1, `test_k3a_...` |
| KP4 | LK4 (shown by reading, `L-F8`) | the test compares `cfg=None` against `cfg` on identical worlds through ONE code path; the resolver's statement sequence is a function of (db state, ticker, date) only -- no clock-dependent branch adds statements (`_assert_outside_the_clock_margin` can only REFUSE) -- so it appears identically on both sides and the delta is still the seam's | L2 |
| KP5 | LK5 ladders | rungs judge posted ids against stored rows; the date-changed verdict is a separate verdict computed before the ladder, and the "none" sentinel is honored only where the ladder never ran before (the resting arm has no pre-arc chooser) | W9, W10, existing ladder suites |
| KP6 | LK6 recovery forms | `_with_decision_choice` re-selects only from the FRESH offer, now built for the submitted date; `_restore_fresh_auto_fill` unchanged | D8, W12, `test_fx2_...` |
| KP7 | the as-of read is legal inside `BEGIN IMMEDIATE` (shown by reading, `L-F8`) | `_derive_last_fire` -> `_as_of_narrow_matches` reads `evaluation_run_persistence_bound`, `list_hypotheses`, `_load_validated_intervals` (hypothesis_status_history repo), then the PURE `match_candidate_to_hypotheses`; no `frozen_value_evidence`, no tier-2 replay, no subprocess/git, no `in_transaction` check (read at `cohort_provenance_correction.py:1262-1495, 1633-1741, 3374-3460`) | E5 (named fire inside the reservation) |
| KP8 | LK7 | `DecisionNightRefusedError` raised only on the ordinary path (`entry.py:2296-2320`); the date-changed verdict reuses exactly that path | D6 |
| KP9 | LK8 (both rows) | `label_for_candidate` and the as-of matcher are unchanged; only the night read changes; on the anchored path `routes:2071` passes `hypothesis_label=None` and `record_entry` sets the night's label | P1, W5, existing D102 T2.3 tests |
| KP10 | LK9 | one constant, read by D102, kind 2's walk, and now the bound | existing kind-2/D102 suites, R8 |
| KP11 | F6 = A | the aplus arm offers aplus rows only (same predicate as `hypothesis_prefill.py:236`) | R4 |
| KP12 | LK10 | `_with_entry_submission`, `_entry_drafts`, `entry_form_sizing` run after the VM build, which only gains a date argument | the rider suites, D9 |
| KP13 | dashboard/watchlist/pipeline keep "latest" | `latest_evaluation_run_id` untouched; its non-entry callers listed in section 2 | grep (section 2) |
| KP14 | kinds 1 and 2, rows 1-3 | 0043 carries their arms verbatim and copies rows by explicit column list | M6, M7, M8, S12 |
| KP15 | the latch ladder | reads `req.entry_date` and the linked order's own candidate; not consulted by the ordinary chain | the 22-A latch suites |

---

## 8. Gates

**Both packages:** fast suite green on the branch, then on each MERGED head, the line read
from the transcript with the sha; `ruff check swing/` clean; Reviewer A to convergence;
Reviewer B on each merged tree with the section 3 / section 4 files NAMED in its prompt (a B
pass with zero repo reads, or a verdict under a final message saying the review was not
completed, does not satisfy the gate). Merge form per the recipe (`--no-ff` once the ledger
or a ruling cites branch SHAs).

**Package A witness (operator, real browser, step by step, UNSEEDED; brief A5):** FIRST
(`L-CHARC-C3`) the running `swing web` is STOPPED (port verified free, no straggler
`swing.cli web` process) and RESTARTED from the main checkout on A's merged code; a server
started before the merge would witness the old form. `swing web` has no commit readout (read:
no git/sha surface under `swing/web/`), so the witness records (CHARC 20261211T084532Z item 3)
the checkout's HEAD (`git rev-parse HEAD`) at the restart, that the server process started
after the merge, and that `name="decision_entry_date"` is in the served page source: that
field exists only in A's template, so its presence is the positive proof the merged form is
being served. Then open the
entry form for a ticker whose newest night is skip and whose night before fired, or type a
backdated entry date for such a session and submit once to see the date-changed 400 with the
recomputed offer (the stated cost, section 6 item 5); the night is offered. If a section-7
shape is live, the form shows "no decision night (off-pipeline)" selected beside the fire.
Cancel; the `trades` count is unchanged.

**Package B (brief B4):** hand CHARC the branch sha when Reviewer A converges; CHARC builds
v43 from the branch, diffs it object by object against live, migrates a COPY of live and
pre-runs the trade-31 correction on the copy (it prints both labels, section 4 B4; if they
differ on trade 31 it goes to RD before the live run). The merge is timed to the operator's
sitting and the migration is the NEXT act -- post-merge code refuses a v42 database, so the
nightly cannot open the live DB between the merge and the migration -- never ahead of the
17:30 HST nightly. Before it: the exclusive-lock probe (`BEGIN EXCLUSIVE; ROLLBACK` on plain
`sqlite3`) and `swing web` stopped. Operator witness, step by step: the dry run, the apply,
the read-back of trade 31 and its correction row; the live run matches the copy field for
field. RD then rules the read line (`L-RD-F11`) and witnesses the H2 count.

**Owed by others at the merges (not tasks here):** RD's read-rule wording (line 1 extended;
line 3 "named by the operator on that submission (form or CLI)") and the interim instruction
retired; CHARC moves the F7-B register row (the CLI chooser is now built). Until A merges, the
interim in brief section 6 stands; a resting-order fill before A records unset and is repaired
by B after it lands.
