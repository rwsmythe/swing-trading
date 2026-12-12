---
paths:
  - "research/**/*.py"
  - "tests/research/**"
  - "swing/data/ohlcv*"
  - "swing/evaluation/**"
  - "swing/pipeline/runner.py"
---

# Research-harness V1↔V2 parity (applied research)

Moved verbatim from the root `CLAUDE.md` `## Gotchas` section on 2026-12-12 (the boot-weight rider). The index there lists every rules file and the trees it covers; full forensic provenance per entry stays in `docs/CLAUDE.md-archive.md`.

- **(#24) Parallel-archive freshness desync** — when two archive shapes exist for the same logical data (`{T}.parquet` legacy + `{T}.yfinance.parquet` Shape A) and a reader consumes ONE, asymmetric writer schedules create per-ticker boundary-bar staleness that invalidates V1↔V2 baseline-parity claims. Document the producer/consumer set per shape + freshness precondition; V2.5 candidate: prefer-fresher-by-mtime gate.
- **(#25) Sentinel-bucket parity-comparison discipline** — baseline-parity tests comparing two systems' bucket assignments MUST filter SENTINEL buckets one system pre-empts (`excluded`/`error`) and the other naively recomputes (e.g. V1 short-circuits open-position/ETF-blocklist; V2's `bucket_for` only emits `{aplus,watch,skip}`). Filter sentinel-bucket candidates from the parity diff.
- **(#26) OHLCV archive bar-content TEMPORAL mutation** between V1's persisted-eval-run time and V2's current-archive read time (`write_window` drop_duplicates `keep='last'`; yfinance re-fetch drifts historical bars ~0.5-3%) invalidates V1↔V2 criterion-level parity. V2 evaluator is correct given inputs; characterize as an L6-style limitation (immutable-archive-snapshot is the V2/V3 fix). Distinguish skip→watch flips (delta_watch only) from skip→aplus (affects binding-variable ranking).
