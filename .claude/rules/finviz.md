---
paths:
  - "swing/integrations/finviz_api.py"
  - "swing/pipeline/**"
  - "swing/cli.py"
  - "swing/config*.py"
  - "swing.config.toml"
  - "swing/data/repos/finviz_api_calls.py"
  - "tests/integrations/**"
  - "tests/pipeline/**"
  - "tests/cli/**"
  - "tests/conftest.py"
---

# Finviz

Moved verbatim from the root `CLAUDE.md` `## Gotchas` section on 2026-12-12 (the boot-weight rider). The index there lists every rules file and the trees it covers; full forensic provenance per entry stays in `docs/CLAUDE.md-archive.md`.

- **Finviz Elite API token storage:** token + screen-query in `%USERPROFILE%/swing-data/user-config.toml` `[integrations.finviz]`; tracked `swing.config.toml` MUST NOT contain the token. Cassettes redact `auth=` via `filter_query_parameters`.
- **Finviz API cassette staleness:** re-record per the finviz-api plan §G runbook if the slow live test fails on shape diff; saved screen must include all 13 canonical columns.
- **File-collision precedence at `_step_finviz_fetch`:** a manual CSV present for today's session → API fetch skipped (`status='skipped_manual_override'`). Only canonical `finvizDDMmmYYYY.csv` triggers the skip.
- **Windows `%#d` vs POSIX `%-d` filename anchor:** API CSV filename uses `action_session.strftime('%#d%b%Y')` (Win) / `'%-d%b%Y'` (POSIX) → `5May2026` not `05May2026`. Hard-coding `%d` breaks roundtrip parsing for days 1-9.
- **CLI vs pipeline concurrency exclusion:** `_perform_finviz_fetch_no_lease` (CLI) refuses if a `state='running'` pipeline row exists (`FinvizPipelineActiveError`); pipeline-internal `_step_finviz_fetch` does not check (runs under the lease).
