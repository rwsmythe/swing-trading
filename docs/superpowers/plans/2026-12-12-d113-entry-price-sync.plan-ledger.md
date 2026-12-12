# Plan ledger -- arc 2, D113: `trades.entry_price` follows the entry fills (2026-12-12)

Commissioning brief: `docs/phase22-d113-entry-price-sync-commissioning-brief.md` (CHARC, `c51257ec`). Authority: the operator in CHARC's pane, "go for all three"; CHARC's dispatch `20261212T070610Z`; the semantics RD-ruled at `20261212T070236Z`. Branch `d113-entry-price` (renamed from `d113`, which was ambiguous with a commit-hash prefix), base `8eeed659`, worktree `.worktrees/d113`. Evidence `~/swing-data/review-transcripts/d113/`. Orchestrator: session `swing-orchestrator-20261211-1143`.

## Round 0 -- premise + fork census (no Codex)

- Cell `implementer-opus-high` (the brief recommended `opus-xhigh` for the plan stage; recipe 2A: xhigh is per unit for a unit that DESIGNS; this unit measured). Census `docs/superpowers/plans/2026-12-12-d113-entry-price-sync.round0-census.md` at `8507ac5b` (sha256 `9f91c67f30eebd5c3e18bca6251185b9a68e4772c62c48c45ab98a2ea5e42d16`, byte-identical to the evidence-root copy). Cell: 326,323 subagent tokens at return; no Codex.
- Orchestrator QA on disk and live (`mode=ro`): trade 30 `entry_price` 240.47 / `current_avg_cost` 240.7 / managing; exactly seven `fills_trades_price_divergence` rows, all `unresolved` (133, 134, 135, 137, 139, 142, 144), no other trade; `fills.py:216-220` (avg cost = first entry fill); `advisory.py:68`; `metrics/process.py:676` (slippage reads the typed column); `44.2*3/3 = 44.20000000000001` reproduced.
- The ruling packet posted `20261212T073127Z` (orchestrator -> rd, charc): RD rules RD-1..RD-4; CHARC rules C-1..C-9. No STOP (RD-2 (b) alone would need a schema; not recommended).

### Rulings

(pending)
