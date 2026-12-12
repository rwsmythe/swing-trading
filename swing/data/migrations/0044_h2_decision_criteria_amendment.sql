-- 0044_h2_decision_criteria_amendment.sql
-- The H2 ("Near-A+ defensible: extension test", hypothesis_registry id 2)
-- decision-criteria amendment. A V2.1 section VII.F source-of-truth amendment
-- to a PRE-REGISTERED decision rule, in the shape of 0034 (the H1
-- amendment). Bumps schema_version 43 -> 44 and carries nothing else, so the
-- amendment is independently auditable in migration history.
--
-- Governance record: docs/rd-demand-h2-criteria-amendment.md at d97d514b
-- (RD's demand, the ONLY source of the text, approved word for word by the
-- operator 2026-12-11); CHARC's brief
-- docs/phase22-h2-criteria-amendment-commissioning-brief.md; and the plan
-- ledger
-- docs/superpowers/plans/2026-12-12-h2-criteria-amendment.plan-ledger.md
-- (rulings L-RD-R0, L-CHARC-R0, L-RD-PLAN, L-CHARC-PLAN).
--
-- WHY. The pre-registered criterion compares H2's mean R against the A+
-- baseline mean, and that baseline is four trades with a mean near zero:
-- "within 25%" of it is not a usable band, so the decision read returns
-- UNDETERMINED by construction. The amended criterion is self-contained.
--
-- ================= THE STORED VALUE ===================================
-- CANONICAL STORED VALUE: length 886 (pure ASCII, so characters = bytes),
-- sha256 48c9e4b7baefef99021bfed315cb916e2b9e0459385ab656294b8e70d23a2241.
-- The digest is the referent, asserted over the stored value read back as
-- BYTES in tests/data/test_migration_0044_h2_criteria_amendment.py. Stored as
-- a single line; the || fragments each end in one space inside the quote.
-- The two doubled quotes are the apostrophes of hypothesis's and cohort's.
--
-- ================= THE PRESERVATION MECHANISM =========================
-- The original is preserved in `preregistered_decision_criteria`, the column
-- 0034 added. Its NULL semantics are 0034's header, unchanged: NULL means this
-- row has never been amended (it is NULL on id 2 until this migration). The
-- preservation UPDATE writes a hard-coded LITERAL, never a copy of the
-- column, because a column copy on any second pass would preserve the AMENDED
-- text and destroy the original; the literal form is idempotent by
-- construction. Preserve first, then amend; both target the row by `name`.
--
-- ============================================================================
-- REVERSIBILITY HEADER
-- ============================================================================
-- trg_hr_immutable (migration 0041) refuses any UPDATE of decision_criteria
-- or preregistered_decision_criteria, and its own body names this procedure:
-- an amendment is a MIGRATION that DROPs and re-CREATEs it around its UPDATE.
-- So this migration DROPs trg_hr_immutable and re-CREATEs it byte-identical
-- to 0041_replace_exposure_sweep.sql:632-650 (its embedded AMENDMENT
-- PRECEDENT comment included), inside the one transaction, with nothing
-- between the DROP and the re-CREATE but the two UPDATEs. The stored trigger
-- text (sqlite_master.sql) is unchanged by construction; the test module
-- asserts it byte-equal at v43 and v44 for every trigger on
-- hypothesis_registry. trg_hr_no_delete and trg_hr_no_replace are never
-- dropped.
--
-- To restore the v43 row: the pre-migration backup image
-- swing-pre-h2-amendment-migration-<UTC>Z.db, written by the gate row
--   BackupGateSpec(43, "h2-amendment", H2_AMENDMENT_PRE_MIGRATION_EXPECTED_TABLES,
--                  "_h2_amendment_backup_gate", "pre-h2-amendment")
-- in swing/data/db.py; or, by hand: DROP the trigger, write the two columns
-- back (decision_criteria to the original, preregistered_decision_criteria to
-- NULL), and re-CREATE it from 0041_replace_exposure_sweep.sql:632-650.
--
-- ================= WHY THIS MIGRATION REFUSES TO FAIL OPEN =============
-- 0034's argument, by reference: UNIQUE on `name` guarantees AT MOST one
-- match, not EXACTLY one, and a zero-row UPDATE commits silently; a drifted
-- criterion would be overwritten while this file's copy is written in as the
-- "original", manufacturing a pre-registration record. So two guards, each a
-- single-row insert into a temp table with a named CHECK; a violation raises
-- IntegrityError and _apply_migration rolls the whole script back (the DROP
-- included) and re-raises, leaving the DB at v43.
--
--   PRE  -- h2_amendment_refuses_unless_exactly_one_unamended_near_aplus_row:
--           EXACTLY ONE row with H2's name, its decision_criteria still the
--           0008 original byte for byte, its preservation column NULL.
--   POST -- h2_amendment_refuses_a_wrong_length_a_lost_preservation_or_a_
--           missing_barrier: the criterion 886 characters, the preservation
--           column the original, the two different, still one row, AND the
--           barrier trg_hr_immutable present again on hypothesis_registry. A
--           length + preservation + trigger-existence check, NOT a byte
--           proof: a balanced corruption (one space dropped, one doubled)
--           would pass it. SQLite has no sha256; the byte proof is the test
--           suite's, which hashes the stored value.

BEGIN;

CREATE TEMP TABLE _h2_amendment_preflight (
  ok INTEGER NOT NULL
    CONSTRAINT h2_amendment_refuses_unless_exactly_one_unamended_near_aplus_row
    CHECK (ok = 1)
);
INSERT INTO _h2_amendment_preflight (ok)
SELECT CASE WHEN (
    SELECT COUNT(*) FROM hypothesis_registry
    WHERE name = 'Near-A+ defensible: extension test'
      AND decision_criteria = 'Mean R-multiple within 25% of A+ baseline mean'
      AND preregistered_decision_criteria IS NULL
  ) = 1 THEN 1 ELSE 0 END;
DROP TABLE _h2_amendment_preflight;

-- The barrier comes down for the two UPDATEs only (condition (i)).
DROP TRIGGER trg_hr_immutable;

-- Preserve the original FIRST. Verbatim from 0008 line 57.
UPDATE hypothesis_registry
SET preregistered_decision_criteria =
  'Mean R-multiple within 25% of A+ baseline mean'
WHERE name = 'Near-A+ defensible: extension test';

-- Then amend.
UPDATE hypothesis_registry
SET decision_criteria =
  'Mean R-multiple > 0 across the 10 closed labeled trades, AND no single '
  || 'trade contributes 50% or more of gross profit (gross profit = sum of '
  || 'positive R-multiples). COHORT: the 10 are the closed trades carrying '
  || 'this hypothesis''s label, counted as the registry reader counts them on '
  || 'the amendment date; every entry intent counts except '
  || 'unintended_execution, which counts toward no cohort, and the pre-epoch '
  || 'trade 14 is included. If the cohort has no winners, the mean-R criterion '
  || 'fails and the decision is negative. The difference between this cohort''s '
  || 'mean R and the A+ baseline mean is REPORTED as a diagnostic alongside '
  || 'win rate, median R and top-3 concentration, but does not gate the '
  || 'decision. The anchor-line split, the management split and the '
  || 'sensitivity excluding operator-named nights (watch-standard, the H2 read '
  || 'rule) are REPORTED with the decision and do not change the count.'
WHERE name = 'Near-A+ defensible: extension test';

-- The barrier goes back up: 0041_replace_exposure_sweep.sql:632-650, copied
-- byte for byte.
CREATE TRIGGER trg_hr_immutable
BEFORE UPDATE ON hypothesis_registry
FOR EACH ROW
WHEN NOT COALESCE(
      -- AMENDMENT PRECEDENT (RD F-I1 row 8; CHARC note (i)): a formal amendment
      -- of a pre-registered hypothesis is a MIGRATION that DROPs and re-CREATEs
      -- this twin around its UPDATE (0034 is the precedent), never a writer.
      NEW.id IS OLD.id
  AND NEW.name IS OLD.name
  AND NEW.statement IS OLD.statement
  AND NEW.target_sample_size IS OLD.target_sample_size
  AND NEW.decision_criteria IS OLD.decision_criteria
  AND NEW.consecutive_loss_tripwire IS OLD.consecutive_loss_tripwire
  AND NEW.absolute_loss_tripwire_pct IS OLD.absolute_loss_tripwire_pct
  AND NEW.created_at IS OLD.created_at
  AND NEW.notes IS OLD.notes
  AND NEW.preregistered_decision_criteria IS OLD.preregistered_decision_criteria
, 0)
BEGIN SELECT RAISE(ABORT, '22-I barrier trg_hr_immutable: hypothesis_registry: this UPDATE changes a column outside the writer''s measured UPDATE set (status, status_changed_at, status_change_reason); hypothesis_registry is the pre-registration record H1 is pinned against (RD F-I1 row 8). To retire the barrier see the reversibility header of 0041_replace_exposure_sweep.sql.'); END;

CREATE TEMP TABLE _h2_amendment_postcheck (
  ok INTEGER NOT NULL
    CONSTRAINT h2_amendment_refuses_a_wrong_length_a_lost_preservation_or_a_missing_barrier
    CHECK (ok = 1)
);
INSERT INTO _h2_amendment_postcheck (ok)
SELECT CASE WHEN (
    SELECT COUNT(*) FROM hypothesis_registry
    WHERE name = 'Near-A+ defensible: extension test'
      AND length(decision_criteria) = 886
      AND preregistered_decision_criteria =
          'Mean R-multiple within 25% of A+ baseline mean'
      AND decision_criteria <> preregistered_decision_criteria
  ) = 1
  AND (
    SELECT COUNT(*) FROM sqlite_master
    WHERE type = 'trigger' AND name = 'trg_hr_immutable'
      AND tbl_name = 'hypothesis_registry'
  ) = 1 THEN 1 ELSE 0 END;
DROP TABLE _h2_amendment_postcheck;

UPDATE schema_version SET version = 44;

COMMIT;
