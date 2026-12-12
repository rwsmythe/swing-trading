# Plan ledger -- arc 3, the H2 decision-criteria amendment, migration 0044 (2026-12-12)

Brief: `docs/phase22-h2-criteria-amendment-commissioning-brief.md` (`c51257ec`). Demand: `docs/rd-demand-h2-criteria-amendment.md` (`d97d514b`). Grant: the operator, "go for all three" (CHARC dispatch `20261212T070610Z`). **Do not merge on convergence:** the merge waits for CHARC's word that the operator is at the keyboard.

Branch `h2-amendment`, worktree `.worktrees/h2-amendment`, base `5235a7d5` (main HEAD at dispatch; it carries the 2026-12-12 recipe verdict line).

## Round 0 -- premise + fork census (no Codex)

- Census `docs/superpowers/plans/2026-12-12-h2-criteria-amendment.round0-census.md` at `b268f522`. Cell `implementer-opus-high`, depth at return **284,780** (orchestrator-read). Codex spend: 0.
- **Pinned bytes MATCH:** 886 bytes, ASCII, sha256 `48c9e4b7...d23a2241`, re-derived independently from raw bytes at `d97d514b`.
- **Live row (mode=ro, schema 43):** one row named `Near-A+ defensible: extension test` (id 2). Its decision_criteria is `Mean R-multiple within 25% of A+ baseline mean`, and preregistered_decision_criteria is NULL. The brief's claims hold.
- **Reader check AGREES in every case:** standard, hypothesis_test_by_design and None count; unintended_execution does not. `_CRITERION_MANDATED_INTENT` has no H2 entry, and H2's authority is `epoch_contract`.
- **Mirror sweep:** 48 head-tracking literal lines in 36 test files, plus the db.py constant and its gate row, the `POST_BASE_ROSTER` row, the manifest header, `test_no_schema_change_v3`'s ceiling, `test_migration_0043`'s `migrations[-1]`, and four content-coupled H2-text tests. The full table is in the census.
- **Orchestrator QA on disk:**
  - `0041_replace_exposure_sweep.sql` `trg_hr_immutable` refuses an UPDATE of `decision_criteria` and `preregistered_decision_criteria`. Its body comment says an amendment "DROPs and re-CREATEs this twin around its UPDATE".
  - `0008:27` declares `name TEXT NOT NULL UNIQUE`.
  - The label "H1 amended by migration 0034" appears at `hypothesis_progress_card.html.j2:67` and `tier_comparison.html.j2:108`; `deviation_outcome.html.j2:10` carries the 0034 prose.
- **Ruling packet out (ONE packet, one ruler per item):**
  - F1, the trg_hr_immutable drop and re-create, a premise failure of the brief's "clause for clause": CHARC.
  - F2, the three "H1 amended by 0034" labels: CHARC.
  - F3, where `H2_COHORT_CLAUSE` lives and the cohort_intent docstring: RD.
  - F4, the impossible two-rows refusal case: CHARC.
  - No plan is written until all four are ruled.
