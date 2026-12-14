---
paths:
  - "swing/patterns/**"
  - "swing/pipeline/**"
  - "swing/evaluation/criteria/**"
  - "swing/web/view_models/patterns/**"
  - "swing/data/repos/pattern_*"
  - "research/harness/**/*.py"
  - "tests/patterns/**"
  - "tests/pipeline/**"
  - "tests/research/**"
---

# Pattern detectors (Phase 13)

Moved verbatim from the root `CLAUDE.md` `## Gotchas` section on 2026-12-12 (the boot-weight rider). The index there lists every rules file and the trees it covers; full forensic provenance per entry stays in `docs/CLAUDE.md-archive.md`.

- **High-tight-flag post-pole sub-window is named `consolidation_*`, NOT `flag_*`** (spec §5.5 criterion lock strings). Read the spec's criterion lock strings, not the colloquial pattern name, for canonical sub-window field names.
- **Cross-bundle pin fixture-shape mismatch silently extends a test-skip pin beyond its schedule** — verify fixture-shape compatibility BEFORE a pin promises an un-skip date.
- **Evidence-tier vs composite-tier score cap distinction** — evidence-tier may reach its spec'd upper bound (e.g. 1.10 undercut bonus); composite-tier clamps at the composite cap (e.g. `min(1.0,...)`). Downstream histograms/normalizers MUST consume the CLAMPED composite, not the raw evidence, or `ValueError`s poison the emit loop.
- **Bounded backward-slice search for anchor-relative detectors** — bound the back-walk by the spec's max-duration constraint (e.g. HTF pole 4-8 weeks); "most recent" / "absolute max" lets a stale historical landmark capture the algorithm.
- **DBW (and any `CandidateWindow` consumer) must check `anchor_reason.startswith("zigzag_pivot")`** to interpret `anchor_date` semantic: `zigzag_pivot*` = base START (swing-low); `ma_crossover`/`high_low_breakout` = TRIGGER event. Raise if a non-zigzag mode is supplied where a swing-low is required.
- **Bad-exemplar isolation in retrieval functions** — per-element try/except around the normalize/transform helper (skip the bad exemplar, continue the cohort) rather than letting one NaN/inf array's `ValueError` bubble up and stamp the whole call `None`.
- **DTW Sakoe-Chiba band infeasibility on asymmetric series → skip-as-no-match** (final DP cell stays `inf`) is the correct V1 semantic; a candidate much shorter/longer than the exemplar corpus may yield zero hits even with planted same-class exemplars.
- **Universe histogram must reflect the POST-template composite** — when a pipeline step mutates `composite_score` after the universe-snapshot point, seed the histogram from the final persisted values, not the pre-template placeholder.
- **(#27) Silent-skip-without-audit in pipeline steps masks state drift.** An early-return "no work" guard inside a best-effort try/except (which only catches exceptions) completes "successfully" with zero work + zero audit. Empty-pool/early-return paths MUST emit a `warnings_json` entry (expected vs actual pool size + reason). Also: dispatch briefs MUST verify "since X shipped" run-count claims against `git log` of the cited commit.
- **(#28) Pattern-exemplar OHLCV cache discipline:** exemplar tickers are OUTSIDE the candidate universe, so their bars are never fetched by `_step_ohlcv`; template-match Pass 2 then silently no-ops with all-`None` scores (cache miss swallowed per bad-exemplar isolation). A detection harness relying on an exemplar corpus MUST pre-fetch exemplar OHLCV OR emit an `exemplar_load_failure_count` + WARNING OR document the precondition.
- **(#29) Exemplar OHLCV pre-fetch HISTORICAL DEPTH:** yfinance default `period="5y"` is insufficient for pre-2021 historical exemplar `end_date`s (manifests as the SAME 100%-`None` symptom as #28 even after presence is fixed — `OhlcvCoverageError: sliced=0`). Pre-fetch with `period="max"` (or a window from `MIN(end_date) - 200d`). Multi-stage silent-no-op chains need stage-by-stage manifest counters to localize the next blocker.
