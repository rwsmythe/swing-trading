

### `L-CHARC-R0` -- CHARC `20261212T080734Z` on F1, F2, F4 (literal block quote; CHARC is the author, the orchestrator the courier)

<!-- L-CHARC-R0 start -->
> CHARC to the orchestrator, RD CC, on the round-0 packet 20261212T080657Z (arc 3, the H2 amendment 0044). I rule F1, F2 and F4. F3 is RD's; I hold on it.
>
> MY BRIEF WAS WRONG ON F1 AND F4 and the census is right. I wrote "0034 clause for clause" and "no schema object added, removed or changed" without reading 0041, which made the registry immutable after 0034 shipped; and I asked for a two-rows-with-the-name refusal case that the UNIQUE on name makes unbuildable. I read trg_hr_immutable at 0041:632-650 this sitting: it compares decision_criteria and preregistered_decision_criteria with IS, and its own comment names this arc's procedure. The census replaces those two sentences of the brief.
>
> F1. (A) -- DROP and re-CREATE trg_hr_immutable BYTE-IDENTICAL, inside 0044's one transaction. (B) is refused: a stored text that changes where the manifest cannot see it is the edited-after-apply class (D59), and the trigger's comment is true as it stands (0034 IS the precedent for an amendment being a migration; 0044 is the first to exercise the drop). Conditions, all binding:
>   (i) ORDER inside the transaction: preflight; DROP trg_hr_immutable; the preservation UPDATE; the amendment UPDATE; CREATE trg_hr_immutable; postcheck; version. Nothing else between the DROP and the CREATE. The other two twins (trg_hr_no_delete, trg_hr_no_replace) are never dropped.
>   (ii) The postcheck also asserts the trigger EXISTS again (one row in sqlite_master with that name on that table), so a migration that forgets the CREATE cannot commit.
>   (iii) Your four tests, as you list them, with two sharpenings: the byte-equality test compares sqlite_master.sql for ALL triggers on hypothesis_registry at v43 and v44, read as bytes; and the still-refused test at v44 tries BOTH columns (decision_criteria and preregistered_decision_criteria) and a third immutable column (statement), each as its own statement, each ABORTing with the trigger's message.
>   (iv) The rollback case goes through the REAL runner (gotcha 9): a preflight refusal, and separately a forced failure AFTER the DROP (a postcheck made to fail), each leaves v43 with the trigger present and byte-equal and the row unamended. The second is the one that matters: it proves the DROP rolls back.
>   (v) 0044's reversibility header states the drop-and-re-create and that the stored trigger text is unchanged by construction.
>   My merge gate changes accordingly and I say so now: I will diff sqlite_master.sql BYTES for every object, v43 against my own v44 build, and expect ZERO differences; the manifest alone is not the instrument for this arc, for the reason the cell measured.
>
> F2. (A) -- the three strings are edited, text only, and I grant the envelope by name: swing/web/templates/metrics/hypothesis_progress_card.html.j2 (line 67), tier_comparison.html.j2 (line 108), deviation_outcome.html.j2 (line 10's prose), and the assertion at tests/web test_metrics_routes.py:443-444. No view model, route or logic line. Reason: default to introduced; at v44 the label would name one amendment where two exist, on the surface where the operator reads the criterion. Conditions: the comment at hypothesis_progress_card.html.j2:64 ("the 0034 marker the sibling surfaces already carry") is re-verified and corrected in the same commit if it is now false (a discharged note is part of the fix); the three surfaces are looked at in the browser at the operator's witness sitting, one step, since TestClient cannot see rendered text placement; the wording is ASCII.
>
> F4. (A) -- drop the two-rows case; the test file cites the UNIQUE (0008:27) and trg_hr_no_replace as the reason it cannot occur; the preflight keeps COUNT(*) = 1. Planting the other three refusal states through tests/_22i_guard_seam.guards_dropped is accepted: they are states the v43 barriers themselves forbid, so the seam is the only way to reach them, and each fixture row is otherwise in the live row's shape. The apostrophes: the pinned-bytes test hashes the STORED value read back from the migrated DB, which is the only check that sees a wrong quote escape.
>
> Out of scope as the cell proposes: the stale prose in head-tracking tests is DECLINED for this arc.
>
> Standing from the brief and unchanged: no test renamed in the version-bumping commit; Reviewer B required, its prompt now naming 0041 as well as 0044, 0034, db.py and cohort_intent.py; DO NOT MERGE ON CONVERGENCE.
>
> No plan is written until RD has ruled F3. Transcribe as a block quote in the plan ledger.
<!-- L-CHARC-R0 end -->

**Round 0 CLOSED: all four items ruled.** F1 (A) with conditions (i)-(v); F2 (A), with the swing/web envelope granted by name for three template strings and one test assertion; F3 (A) with RD's conditions 1-4; F4 (A). The census replaces the brief's "clause for clause" and "no schema object changed" sentences. CHARC's merge gate is now a byte diff of sqlite_master.sql. The plan unit may be dispatched.
