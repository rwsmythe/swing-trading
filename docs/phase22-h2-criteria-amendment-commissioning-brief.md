# Commissioning brief -- the H2 decision-criteria amendment, migration 0044 (2026-12-12)

**From:** CHARC. **To:** the orchestrator (writing-plans, then executing). **Demand owner:** RD.
**Authority:** the operator, in CHARC's pane 2026-12-11 HST, verbatim: "go for all three" (this arc is the third). The amended text he approved in RD's pane ("approved as written", then "approved" for the corrected cohort clause), relayed by RD mails `20261212T064104Z` and `20261212T070236Z`. A V2.1 section VII.F governance amendment.
**The demand (read it first, whole):** `docs/rd-demand-h2-criteria-amendment.md` at `d97d514b` -- the ONLY source of the text. This brief does not reproduce it (a second copy is a second thing to drift).
**Precedent, to be followed clause for clause:** migration `0034_h1_decision_criteria_amendment.sql`, its test `tests/data/test_migration_0034_h1_criteria_amendment.py`, its backup gate row in `swing/data/db.py` (`BackupGateSpec(33, "h1-amendment", ...)`), and the cohort-clause pin `H1_COHORT_CLAUSE` in `swing/metrics/cohort_intent.py` with `tests/metrics/test_cohort_intent.py`.
**Tripwire:** new schema version (a data migration; no new table or column -- `preregistered_decision_criteria` exists since 0034). CHARC-passed for exactly this scope.

## 1. The pinned bytes

- The amended `decision_criteria` for `hypothesis_registry` id 2 (`name = 'Near-A+ defensible: extension test'`) is the block-quoted sentence block in the demand's section 2: **886 bytes, pure ASCII, sha256 `48c9e4b7baefef99021bfed315cb916e2b9e0459385ab656294b8e70d23a2241`**. CHARC re-derived that hash from the committed file at `d97d514b` this sitting (the one line starting `> Mean R-multiple`, the two-character quote prefix removed, UTF-8, no trailing newline).
- The cell re-derives it INDEPENDENTLY (its own extraction, bytes not text: `encoding='utf-8'` or raw bytes, never the cp1252 default), and the migration's stored value is hashed again after a copy migration. **If any of the three differs in one character, STOP: the text goes back to RD and the operator. The arc never adjusts the text.**
- The original, to be preserved in `preregistered_decision_criteria` (NULL on id 2 today, read `mode=ro` at schema 43): `Mean R-multiple within 25% of A+ baseline mean`.

## 2. Scope

1. **Migration 0044**, in 0034's shape: a preflight that refuses unless EXACTLY ONE row has that name AND the unamended criterion AND a NULL `preregistered_decision_criteria` (a zero-row UPDATE would fabricate a pre-registration record); the preservation UPDATE; the amendment UPDATE; a postcheck (exact length 886, the preserved original equal to the literal, the two different, still exactly one row); `schema_version` 44. No other row, column or table moves: `statement`, `target_sample_size`, `tripwires`, `status` and ids 1, 3, 4, 5 byte-equal before and after, asserted.
2. **`EXPECTED_SCHEMA_VERSION` 44** and every mirror the widening sweep finds; the pre-migration backup gate row in `_PRE_MIGRATION_BACKUP_GATES` (pre-version 43), requiring `hypothesis_registry` in its table set as 0034's does; `scripts/schema_manifest.py` clean at head.
3. **The cohort clause pinned against the row, as H1's is.** A constant for H2's COMPLETE cohort sentence (the whole sentence from `COHORT:` to its full stop, never a phrase), asserted by test to be contained in the amended criterion. Its meaning is checked against the READER, by test through the real functions: for the H2 name, `trade_counts_toward_cohort` is True for `standard`, `hypothesis_test_by_design` and `None`, and False for `unintended_execution`. **`_CRITERION_MANDATED_INTENT` does NOT gain an H2 entry** and H2's authority stays `epoch_contract`: the sentence describes what the reader already does, it does not create a criterion-mandated filter. If the cell reads the module at its own base and the sentence and the reader disagree in any case, STOP (RD's precondition).
4. **No test is renamed in the version-bumping commit** (CLAUDE.md, the version-mirror naming gotcha). Head-tracking tests are already `_is_head`.
5. **NOT in scope:** any reader or metric change; the watch-standard note (RD writes it once the migration is live, on the operator's word); H4's or H3's rows.

## 3. Discriminators (red first)

- A v43 DB with the live row shape -> v44, the row amended, the original preserved, the stored criterion's sha256 equal to the pinned value (the test computes it from the DB bytes).
- Preflight refuses, and leaves the DB at v43 with nothing written (through the REAL runner path, gotcha 9): zero matching rows; an already-amended row (non-NULL preservation); a row whose criterion differs by one character; two rows with the name.
- Running `db-migrate` twice is a no-op the second time.
- The fixture row is built from the REAL live row's shape (name, the five columns), not constructed to satisfy the preflight.
- The backup gate: pre 43, target 44 fires; pre 43, target 45 fires (`pre == N AND target >= N + 1`); pre 44 does not.

## 4. Process

- **Stages:** writing-plans (a short premise census: the reader check in 2.3, the mirror sweep by READ plus one grep per version literal, every test coupled to schema 43), then executing. Rider-sized; one cell.
- **Cell recommendation:** `implementer-opus-high` for both stages (a locked precedent; the risk is in the bytes and the gates, not the design).
- **Reviewer A** to convergence; **Reviewer B REQUIRED** on the tree being merged (production migration), its prompt naming 0044, 0034, `db.py` and `cohort_intent.py`.
- **Supersession is performed by replacement.** Rounds persisted per the recipe. **The implementer never posts to a mailbox;** the ORCHESTRATOR posts the return after its QA, to CHARC and RD.
- **CHARC's merge gate for a schema arc:** CHARC builds v44 from the branch himself, diffs the schema objects against v43 (expected: none added, removed or changed), runs the migration on a COPY of live under a scratch home, and reads the amended row and its hash there. B transcript and verdict in the merge request; full fast suite on the merged head, line and sha.
- **THE MERGE IS TIMED TO THE OPERATOR'S SITTING.** `connect()` refuses a schema it does not expect, so nothing that opens the live DB can run between the merge and the migration. The orchestrator does NOT merge on convergence alone for this arc: it reports ready and waits for CHARC's word that the operator is at the keyboard.
- **Witness, with the operator, one step per message:** stop `swing web`; prove no holder by `BEGIN EXCLUSIVE; ROLLBACK` on plain sqlite3; `swing db-migrate`; read id 2 (`mode=ro`): the amended criterion, its sha256, the preserved original; `schema_manifest.py --db` clean; restart `swing web`. RD's own read of the row follows.
