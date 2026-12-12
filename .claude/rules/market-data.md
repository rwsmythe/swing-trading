---
paths:
  - "swing/data/ohlcv*"
  - "swing/data/yfinance*"
  - "swing/prices.py"
  - "swing/web/price_cache.py"
  - "swing/web/ohlcv_cache.py"
  - "swing/web/app.py"
  - "swing/web/view_models/dashboard.py"
  - "swing/pipeline/**"
  - "swing/patterns/**"
  - "swing/weather/**"
  - "swing/evaluation/dates.py"
  - "swing/integrations/schwab/**"
  - "swing/metrics/**"
  - "swing/trades/advisory.py"
  - "swing/trades/latched_origin.py"
  - "research/**/*.py"
  - "scripts/benchmark_evaluate_warm.py"
  - "scripts/record_schwab_quote_cassette.py"
  - "scripts/probe_22i_guard_census.py"
  - "tests/data/**"
  - "tests/pipeline/**"
  - "tests/weather/**"
  - "tests/prices/**"
  - "tests/integrations/**"
  - "tests/research/**"
  - "tests/**/*ohlcv*"
  - "tests/**/*price_cache*"
  - "tests/**/*yfinance*"
  - "tests/**/*marketdata*"
  - "tests/**/*dashboard*"
---

# yfinance / market-data

Moved verbatim from the root `CLAUDE.md` `## Gotchas` section on 2026-12-12 (the boot-weight rider). The index there lists every rules file and the trees it covers; full forensic provenance per entry stays in `docs/CLAUDE.md-archive.md`.

- **yfinance rate-limits.** Use `threads=False` on `yf.download()` ONLY. `yf.Ticker(t).history()` does NOT accept `threads=` (raises `TypeError` on yfinance >= 1.2). Concurrency for `Ticker.history()` is bounded by the app executor; `PriceCache`/`OhlcvCache` sliding-window breakers are the real backpressure. **ONE authorized exception (operator, 2026-06-10):** the Arc-6 warm's multi-ticker BATCH chunk fetch (`_fetch_chunk`, ohlcv_archive.py) runs `threads=True` — the spec §8 stretch lever; safe because the warm is a pure accelerator with a proven per-ticker serial fallback (worst case = a slower night). The SINGLE-ticker path (`_yf_download_window`) stays `threads=False`.
- **yfinance `history(interval="1d")` includes the in-progress (partial) bar during market hours.** Strip it before computing SMAs / "previous close": `if df.index[-1].date() >= session: df = df.iloc[:-1]` where `session = action_session_for_run(datetime.now())`. Use the exchange-session helper, NOT `date.today()` (HST lags ET 5h).
- **yfinance `group_by='column'` returns a MultiIndex column** (`Price × Ticker`) even for single-ticker calls — `df["Close"]` is a DataFrame, not Series. Squeeze: `close = df["Close"]; if getattr(close,'ndim',1)==2: close = close.iloc[:,0]`.
- **`exchange_calendars.is_open_at_time` requires `pd.Timestamp`**, not `datetime.datetime` (raises `TypeError`). Wrap: `pd.Timestamp(datetime.now(timezone.utc))`. Log dependency-call exceptions instead of silently returning a degraded default.
- **Schwab `price_history` defaults to `(periodType=day, period=10, frequencyType=minute, frequency=1)`** — 10 days of 1-MINUTE bars, not daily. Any consumer wanting DAILY bars MUST pass `(year|month, N, daily, 1)` explicitly. Discriminating test asserts the kwargs via mock/signature.
- **OHLCV fetch scope = open-trade tickers ONLY.** `build_dashboard` computes `ohlcv_tickers = sorted({t.ticker for t in open_trades})` — do NOT union watchlist/active_tickers (burns quota, trips the breaker). Skip the fetch entirely with zero open trades.
- **External-API empty result must be treated as transient in write-through caches/archives** (F6). yfinance/broker/weather APIs return empty for rate-limit/network/weekend reasons — NEVER overwrite cached content with an empty response: retain existing, leave stale metadata so the next call retries, never blank. Applies to `swing/data/ohlcv_archive.py` + any future write-through cache. When the cache helper accepts a **dataclass**, enforce non-empty at the `__post_init__` construction barrier (rejecting in the helper is too late — the row is already built).
- **Shared-infrastructure cache hooks must return the FULL archive; consumers slice.** A fallback that pre-truncates to one consumer's minimum window silently caps every other consumer (e.g. chart needs ~145 business days vs SMA50's 60). Return full history; let each consumer slice.
- **(F6-addendum, Arc 8) Trailing-bar NaN-Close: trim, don't append.** yfinance can return the NEWEST bar with `Close=NaN` while O/H/L/V are present (the adjusted-close derivation artifact — DISTINCT from the all-NaN F6 case). The gap fetch starts at `latest_stored+1` so a stored ragged bar never self-heals until the ≤13-day staggered full refresh → NaN poisons SMAs/weather/charts for days (run #99, 2026-06-10: 134 archives, manual repair). **Fix:** the shared `_trim_trailing_ragged(df)` drops trailing rows where ANY of OHLC is NaN (Volume-only-NaN exempt; INTERIOR ragged rows PRESERVED — the Phase-15 bad-bar-accept posture for HISTORICAL bars is unchanged), applied at TWO sites — the serial `_yf_download_window` return (covers both serial branches) + the warm `_warm_one_window` per-ticker loop (covers both warm cohorts; trim-to-empty skips without fallback). Trim-to-empty composes with the existing empty-fetch guards (no write, meta stale, retry next call). Audit: per-trim `log.warning` (→ `pipeline.log`) + `WarmReport.trailing_nan_trimmed` → the runner #27 warning entry. Build tests from the REAL #99 shape (NaN Close, O/H/L/V present) — the all-NaN F6 case must still pass separately; the interior-NaN-preserved discriminator FAILS an over-eager drop-all-NaN-rows impl.
