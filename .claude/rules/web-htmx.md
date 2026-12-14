---
paths:
  - "swing/web/**"
  - "swing/rendering/**"
  - "swing/monitoring/**"
  - "swing/metrics/**"
  - "swing/latches/**"
  - "swing/weather/**"
  - "swing/pipeline/**"
  - "swing/trades/**"
  - "swing/data/repos/**"
  - "swing/evaluation/dates.py"
  - "swing/patterns/active_learning.py"
  - "swing/cli.py"
  - "research/harness/**/*.py"
  - "tests/web/**"
  - "tests/monitoring/**"
  - "tests/rendering/**"
  - "tests/metrics/**"
  - "tests/latches/**"
---

# Web / HTMX / templates / forms

Moved verbatim from the root `CLAUDE.md` `## Gotchas` section on 2026-12-12 (the boot-weight rider). The index there lists every rules file and the trees it covers; full forensic provenance per entry stays in `docs/CLAUDE.md-archive.md`.

- **HTMX 4xx fragments need an explicit config override.** HTMX 2.x default (`{code:"[45]..",swap:false}`) fires the error event but doesn't swap. `base.html.j2` has an `htmx.config.responseHandling` override enabling 4xx swapping — preserve it. TestClient won't catch a regression (it asserts body, not DOM).
- **Starlette middleware is LIFO.** `add_middleware` order is the REVERSE of request execution — later calls become more-outer. Security-critical middleware (OriginGuard strict-mode, request-id) must be added LAST so it wraps everything.
- **`base.html.j2` is shared — a new `vm.foo` field requires adding it (with a safe default) to EVERY base-layout VM** (`DashboardVM`, `PipelineVM`, `JournalVM`, `WatchlistVM`, `PageErrorVM`) or Jinja 500s unrelated routes with `UndefinedError`.
- **Cache + executor race: workers must not write shared state when the request thread cancels on deadline miss.** `Future.cancel()` is a no-op on a running worker. Worker returns a pure value; the request thread writes to `_store` ONLY for futures done in-deadline (`wait(timeout=deadline)`, iterate `done` not `pending`).
- **HTMX OOB-swap partials that hand-duplicate full-page markup drift silently.** OOB partials and full-page render must go through the SAME `{% include %}` target, never hand-duplicated fragments.
- **HTMX response leading with `<tr>` triggers `makeFragment` synthetic-table-wrap that DROPS `<table>` content inside OOB `<section>` chunks** (HTML5 nested-table parse rules; only in a real browser, not TestClient). Keep any new HTMX endpoint's primary content table-row-free at fragment root (use `<div>`/`<section>`); deliver new rows via OOB swap into the destination tbody.
- **HTMX `hx-target` INHERITS from ancestors — a lazy child element MUST set `hx-target="this"` when an ancestor already sets `hx-target`.** A `<td>` with `hx-get`+`hx-trigger="revealed"`+`hx-swap="innerHTML"` but NO explicit `hx-target`, inside a `<tr hx-target="closest tr">` (click-to-expand), inherits the row's target → the revealed lazy-load swaps its response into the WHOLE ROW's innerHTML, wiping every other cell (and breaking expand). Set `hx-target="this"` on the child so it swaps into itself. Browser-only (the initial render looks correct; only the live trigger fires it; caught at the Phase-14 close-out P14.N1 operator gate). A TestClient regression asserts the rendered child carries `hx-target="this"` (the exact attribute order, so it won't false-match the ancestor's target).
- **HTMX form endpoints have two browser-only failure surfaces TestClient cannot detect:** (1) embedded forms inside HTMX fragments need `hx-headers='{"HX-Request": "true"}'` or OriginGuard strict-mode 403s the submit; (2) success path must be `204` + `HX-Redirect: <url>`, NOT `303`→swap-target (htmx.js swallows 303). Operator-witnessed browser verification is BINDING for HTMX work.
- **HX-Redirect target route must be verified to exist** — TestClient verifies the header but doesn't follow. Assert the target is in `app.routes` OR follow the redirect with a second call asserting 200.
- **Matplotlib mathtext fires on `$` `^` `_` and unbalanced `\`** — silently italicizes text, eats the metacharacters, collapses whitespace in the RENDERED PNG. String-equality tests check the format string, not the render. Fix: omit the metacharacter from any `title=`/`xlabel=`/`ylabel=`/annotation entirely (escaping `\$` still triggers math mode). Manual visual verification of rendered text is non-optional.
- **Weather lookup in read-only UIs must NOT query by `action_session`.** Weather is keyed by `data_asof_date` (last completed session); `action_session` is forward-looking → silent `None` on weekends/evenings. Use `swing.data.repos.weather.get_latest(conn, ticker=...)` (most recent by `run_ts`).
- **Repo readers with a default-arg filter ≠ production config → silent false-negative.** `weather.get_latest(conn, *, ticker="QQQ")` DEFAULTS to QQQ, but production records weather under `cfg.rs.benchmark_ticker` (live = SPY) — a bare `get_latest(conn)` returns `None` on the live DB → false "no weather" on a current system. ALWAYS pass `ticker=cfg.rs.benchmark_ticker` (every production caller does: dashboard/open_positions/trades). Generalizes to ANY repo reader whose default-arg filter can diverge from the configured value. The 18-E tool-health monitor shipped this exact bug; 8326 byte-tests + 4 Codex rounds MISSED it (the seeded fixtures used the QQQ default) — only the operator live-DB witness caught it. **Verify read-path correctness against the LIVE DB shape, not just seeded fixtures.**
- **Session-anchor read/write mismatch** (forward-looking `action_session_for_run` vs backward-looking `last_completed_session`) silently invisibles UI display. Recurring family (weather, daily-mgmt badge, in-progress-bar). Read the WRITER's anchor function before locking a read predicate; add a write-then-read round-trip test. Inequality directionality: use `>=` for forward-looking anchors, strict `>` for backward-looking (the boundary bar is inclusive backward).
- **V1 single-operator forms with hidden audit fields (timestamps, session anchors, precision tiers): SERVER-STAMP, don't trust hidden inputs.** And "server-stamped" means the POST handler RE-COMPUTES from canonical state at POST time — NOT that a GET-rendered value is trusted on resubmit. Remove the hidden input; expose computed values as display-only `<span>`.
- **Form-render hidden anchors that drive POST-time validation MUST round-trip through the soft-warn confirm `form_values` dict** or a `force=true` resubmit drops the anchor → validation silently bypassed.
- **POST-time recompute of "latest-of-something" creates a GET/POST TOCTOU window.** If the operator saw the value at form-render time, emit it as a hidden anchor and validate the POST against that exact anchor's row — don't recompute "latest" at POST time.
- **Hidden-anchor 4-tier rejection ladder** for web forms with audit anchors: (a) malformed JSON → 400 + clear; (b) non-dict → 400 + clear; (c) missing required keys → 400 + clear; (d) invalid value shapes → 400 + clear. Plus a `claimed_auto_fill` consistency gate. On rejection the recovery form MUST clear the bad anchor (pass `submitted_*=None`), else the operator is trapped replaying it.
- **`selected_X_audit_id` is an AUDIT TRAIL, not a DEDUPE KEY.** Dedupe off the field reflecting the row's value-source (what was persisted), not what the operator picked.
- **Price-precision parity between template render and POST float comparison.** If the template renders `%.2f` and the POST compares with a tight epsilon, execution-grain prices falsely flip to "operator edited". Compare with `round(anchor,N) != round(submitted,N)` where N matches display precision.
- **`extended.pop(key, None)` for envelope keys that may not apply** — don't leave a stale form-render default; pop it so downstream dedupe falls through to the fallback match.
- **Audit-envelope empty state must be uniform `None` (not `"[]"`, not `""`) across BOTH the VM emit path and the persist write path** — `"[]"` is truthy and defeats the `... or None` SQL-nullability defense.
