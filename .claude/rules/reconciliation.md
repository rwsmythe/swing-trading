---
paths:
  - "swing/**"
  - "tests/**"
  - "research/**/*.py"
---

# Reconciliation / classifier (Phase 12)

Moved verbatim from the root `CLAUDE.md` `## Gotchas` section on 2026-12-12 (the boot-weight rider). The index there lists every rules file and the trees it covers; full forensic provenance per entry stays in `docs/CLAUDE.md-archive.md`.

- **Pass-2 tier-1 FORBIDDEN; Pass-1 tier-1 RESOLVED** (mapper execution-grain widening; `_compute_execution_price` single-leg→leg / multi-leg→VWAP). Pass-1 auto-corrects from execution-grain price; Pass-2 backfill stays tier-2-always (needs a Schwab re-fetch; V1 LIFT scope LOCK). `stop_mismatch` UNCHANGED (trigger-vs-trigger is apples-to-apples).
- **Classifier is a PURE function** — no DB writes, no Schwab calls, no transaction management. All I/O in the service/backfill layer; consumes pre-fetched payloads + journal rows (retroactive-vs-prospective-symmetric architecture).
- **Tier-2 CLI `--custom-value` requirement is PER-CHOICE, not suffix-based** — validated via `get_choice_menu(ambiguity_kind)`'s `requires_custom_value` per `ChoiceMenuItem`; the spec §6.2.1 table is the binding contract.
- **Synthetic-fixture-vs-production-emitter shape drift** (recurring family): test fixtures must match the PRODUCTION INSERT shape exactly. Instances: `field_name='fill_match'` (a discrepancy label, not a real column → branch to use the persisted JSON envelope, not a column read); CLI dict→str `structural_evidence_json`; cassette filter-chain never exercised. Derive fixtures from real emitter output; exercise production-shape input through the production filter chain.
- **Brief "preserve column at state transition" may collide with a CHECK constraint** — semantic-equivalent fix is COALESCE-into-related-column (e.g. `proposed_pattern_class = COALESCE(final_pattern_class, proposed_pattern_class)`); cross-check CHECK constraints before prescribing column preservation.
- **`Literal[...]` type hints are NOT runtime-enforced** — add `__post_init__` validation against an explicit frozenset for data-integrity fields fed by external/CLI inputs.
- **Service-layer `ValueError`s must be wrapped at the CLI boundary** (`try: ... except ValueError as exc: raise click.ClickException(...)`) so post-dispatch validation surfaces cleanly, not as a traceback.
