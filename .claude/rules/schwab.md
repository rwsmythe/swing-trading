---
paths:
  - "swing/integrations/schwab/**"
  - "swing/cli_schwab.py"
  - "swing/cli.py"
  - "swing/web/routes/schwab.py"
  - "swing/web/view_models/schwab.py"
  - "swing/web/templates/schwab*"
  - "swing/web/app.py"
  - "swing/trades/**"
  - "swing/journal/**"
  - "swing/config*.py"
  - "swing/pipeline/**"
  - "swing/data/repos/schwab_api_calls.py"
  - "swing/data/repos/reconciliation*.py"
  - "swing/data/yfinance_audit.py"
  - "swing/logging*.py"
  - "scripts/*schwab*.py"
  - "tests/integrations/**"
  - "tests/**/*schwab*"
  - "tests/journal/**"
  - "tests/trades/**"
  - "pyproject.toml"
  - ".gitignore"
---

# Schwab / schwabdev

Moved verbatim from the root `CLAUDE.md` `## Gotchas` section on 2026-12-12 (the boot-weight rider). The index there lists every rules file and the trees it covers; full forensic provenance per entry stays in `docs/CLAUDE.md-archive.md`.

- **schwabdev uses camelCase kwargs** (`maxResults`, `periodType`, `frequencyType`, `startDate`, `fields='positions'`, `types=[...]`) — pin exact signatures via `inspect.signature` discriminating tests BEFORE wrapper code (cassettes won't catch it — they stub the whole call).
- **Schwab `/quotes` `regularMarket*` fields live in the `regular` sub-block (sibling of `quote`), returned ONLY under `fields="all"`; the set is `regularMarketLastPrice/LastSize/NetChange/PercentChange/TradeTime` — there is NO `regularMarketBidPrice`/`AskPrice`/`Mark`** (bid/ask/mark are bare fields in the `quote`/`extended` blocks; per the captured spec `reference/schwab-api/market-data-specification.md:102-104`). A B2-mapper that reads `regularMarketBid/AskPrice` from the `quote` body drops every quote to yfinance (the OQ-3 A-lite bug, dead since `b237412b`: wrong sub-block + phantom bid/ask fields → gate never satisfied). The mapper (`map_quotes_to_price_cache_entries`) sources `last_price`/`quote_time` from `payload.get("regular")`, gates on `regularMarketLastPrice` ONLY, and leaves `bid`/`ask`/`mark` = `None` (unused downstream — only `last_price` feeds the price-cache via the ladder; never the ext-hours-tainted bare `quote` fields — L1). `get_quotes_batch`'s `fields` default is `"all"` (the `regular` block ships only under `all`). Synthetic quote fixtures MUST mirror the real nested shape (`regular` block as a SIBLING of `quote`); a fixture that nests `regularMarket*` inside `quote` masks both the wrong-sub-block read and the phantom-field bug (only the live recorder caught it — synthetic-fixture-vs-real-emitter drift).
- **Typed `SchwabApiError` audit-row close discipline:** every wrapper closes its `schwab_api_calls` row via `record_call_finish(status=..., error_message=<redacted>)` BEFORE re-raising; classify via `_classify_schwab_error`.
- **`swing schwab setup` requires a clean tokens DB** — schwabdev's `Client.__init__` auto-refreshes any existing tokens DB and hard-fails before paste-back. Recovery: `swing schwab logout` (renames the v3 SQLite `.db` aside; on a pre-v3 2.x JSON file the v3 reader/preflight raises an actionable "run logout then setup" message) → `swing schwab setup`. **v3 construction-at-init hazard:** schwabdev 3.0.5's `Client.__init__` calls `update_tokens()` and, on a missing/undecryptable/stale-refresh row, enters an INTERACTIVE `input()`/browser auth flow — a headless-process hang. The NON-setup paths (`construct_authenticated_client`, `force_refresh`) are protected by `_assert_v3_tokens_db_loadable_or_raise` (the PRIMARY defense: reads the DB directly + rejects old-format/stale/key-loss BEFORE construction) + a `call_on_auth=_raise_on_auth` + `open_browser_for_auth=False` belt with deterministic `del`+`gc.collect()` lock release (schwabdev's `_update_refresh_token` holds a `BEGIN EXCLUSIVE` with no try/finally around the callback).
- **7-day Schwab refresh-token TTL** is fixed from initial OAuth; no programmatic extension. Recovery is the same `logout → setup`. `swing schwab status` surfaces days-remaining with severity escalation.
- **schwabdev logger name is `"Schwabdev"` (capital S)** — unchanged on 3.0.5 (re-validated G1); the Layer-2 `setLogRecordFactory` prefix-check MUST use capital S or records slip past redaction.
- **(Phase 15, v3) The P14.N7 daemon-checker + F-1 topbar badge are DELETED.** schwabdev v3 refreshes synchronously per-request (no daemon thread to babysit), so `checker_resilience.py` + `schwab_checker_badge.py` + the `schwab_checker_badge` field across every base-layout VM + the topbar block + the web install + the CLI liveness section are gone. `swing schwab status` (CLI) + the `/schwab/status` PAGE (preserved, re-sourced off the v3 presence-only reader) are the single token-health surfaces. `schwabdev.__version__` reads `'3.0.4'` inside the 3.0.5 dist (Note A) — pin via `importlib.metadata.version("schwabdev")`, NOT the dunder. The W-A token writer owns a verbatim pinned copy of schwabdev's private 8-column `schwabdev` DDL; the T1b DDL-drift guard introspects the live table vs that copy and makes the `>=3.0.5,<4.0.0` floored pin merge-safe. **v3 pulls `aiohttp` (unused ClientAsync); aiohttp >= 3.12 breaks vcrpy 8.1.1's cassette stub → pinned `aiohttp<3.12` in the `[dev]` extra.**
- **(Phase 15) L2 LOCK was RE-ANCHORED once** — the FIRST baseline move, from `bf7e071` to the schwabdev-v3 post-migration HEAD. Reason: the migration rewrites docstrings/comments embedding `schwabdev.Client(` (the `tokens_file=` signature, the `account_linked` reference) → new PROSE (path, line_text) keys in the source grep, NOT new call sites. `docs/schwab-v3-endpoint-diff.md` proves ZERO new Schwab REST endpoints; operator-signed at the executing-plans GATE A. Spirit preserved.
- **schwabdev `update_tokens()` does NOT raise on auth failure** (prints + returns silently); `Client.__init__` too. Wrappers must verify post-call state (`client.tokens.access_token` populated + rotated) and raise `SchwabAuthError`. `force_access_token=True` = silent rotation; `force_refresh_token=True` = full OAuth `input()` dance.
- **Schwab tokens DB at `~/swing-data/schwab-tokens.{env}.db` is Fernet-ENCRYPTED at rest (Phase-15 v3, OQ-1).** `swing schwab setup` generates a Fernet key when none is configured + persists it (merge-write, NOT clobbering `client_id`/`client_secret`) to `~/swing-data/user-config.toml` `[integrations.schwab] encryption_key` (masked by `swing config show`). The v3 SQLite columns `access_token`/`refresh_token` carry an `enc:` prefix; the writer/preflight/revoke drive encryption off that COLUMN prefix, NOT the config flag (the key-loss gap). V1.5 posture: defeats casual disk/backup inspection, NOT a full-dir attacker (the key sits in a sibling file). Key-loss recovery is `logout → setup`. `.gitignore` covers `schwab-tokens.*.db` + `-journal/-shm/-wal`.
- **Schwab CLI subcommands writing `account_equity_snapshots`/`reconciliation_runs` REFUSE while pipeline `state='running'`** (`SchwabPipelineActiveError`). Safe: `status`, `refresh`, `fetch --verify-marketdata`.
- **Schwab API writes domain rows ONLY when `cfg.integrations.schwab.environment == 'production'`.** Under sandbox: audit rows written, domain rows (`record_snapshot`/`run_*_reconciliation`) short-circuited, market-data ladder falls through to yfinance. Prevents synthetic sandbox data contaminating production metrics.
- **schwabdev's own loggers must be covered by a content-redacting `logging.setLogRecordFactory` wrapper** (NOT level-suppression, NOT a logger-attached `Filter` — child-emitted records skip ancestor filters). Factory exact-replaces 5 known-secret slots + heuristic 32+hex/24+b64 regex, with a thread-local recursion guard; `ensure_schwab_log_redaction_factory_installed()` re-checks before each call. Sentinel-leak audit test plants non-token sentinels + greps all surfaces.
- **Schwab cassette runbook is V2 PLANNED** — V1 ships mock-based tests only; no Schwab cassettes recorded yet.
- **Schwab source-artifact reference shape locked:** `source='schwab_api'` rows carry `source_artifact_path="schwab_api:call/{call_id}"` (+ FK `schwab_api_call_id` on reconciliation rows); reverse pointers `linked_snapshot_id`/`linked_reconciliation_run_id` (`ON DELETE SET NULL`). Never use the raw URL (contains `account_hash`).
- **Schwab OAuth web setup** at `GET/POST /schwab/setup`: embedded form needs `hx-headers HX-Request`; success = `204` + `HX-Redirect`; target route must be registered; audit row `surface='cli'` (shared helper). Outcome B = manual token exchange mirroring schwabdev `_post_oauth_token`; atomic `os.replace` from same-volume `.tmp`.
- **Schwab CLIENT_ID/SECRET storage** in `user-config.toml` `[integrations.schwab]`; resolution cascade env > cfg > prompt; partial ENV-tier RAISES (`SchwabConfigMissingError`), partial cfg-tier falls through to prompt. `swing config show` masks both. refresh_token is a separate concern (weekly rotation).
- **Schwab/TOS Account Order History uses multi-line order groups, NOT single-row entries** — a header row (`Type=MKT GTC WORKING/WAIT TRG`, `PRICE=~`) + N continuation rows supply the STP trigger + `STP STD`. Variants: simple absolute, no-RE#, `TRG BY` chain, `BASE-X.XX` conditional (ignore `BASE-`; next NUMERIC STP wins). Status filter: include `WORKING` + `WAIT TRG`; exclude `CANCELED`/`FILLED`. Sample 4+ real exports; keep single-row synthetic fixtures green; sanitize account numbers.
- **Tier-1 auto-correct service inherits sandbox short-circuit gating** (same as `_step_schwab_*`): under sandbox, audit rows written, domain rows not; short-circuit in the INNER function; `CorrectionResult.correction_id is None`.
