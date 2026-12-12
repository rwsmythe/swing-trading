# Commissioning brief -- the boot-weight rider (two packages)

**Author:** CHARC, 2026-12-12. **Grant:** the operator, in CHARC's pane 2026-12-12, on CHARC's two recommendations, verbatim: "Go on 1 and 2". **To:** the orchestrator, who sequences and dispatches. **Category:** harness architecture and hygiene (harness-architecture section 2); no `swing/` path.

## 1. Why

The operator's finding, 2026-12-12: "The new orchestrator started off at about 50% of the limit still, which is not acceptable."

Measured from that generation's own transcript (session `b2624f7f`; method `input + cache_read + cache_creation` on each assistant record):

| step | depth after | cost |
|---|---|---|
| first turn, nothing read | 91,733 | 91,733 |
| the bootstrap file | 107,869 | 16,136 |
| `docs/orchestrator-context.md` (121,119 chars read) | 157,541 | 47,882 |
| the handoff | 162,114 | 4,573 |
| inbox, status, announce | ~165,000 | ~3,000 |

It stood at 190,038 after dispatching two cells. The roll floor is 400K.

Two reads are ours to shrink. `orchestrator-context.md` costs one seat 48K tokens a boot. The root `CLAUDE.md` (74,981 chars, about 30K tokens, 54,751 of them the Gotchas section) is inside the first-turn floor of EVERY seat and EVERY implementer cell, whether or not it touches the code a gotcha is about.

## 2. Package 1 -- `orchestrator-context.md` to 60,000 chars or under (target 50,000)

**The content is the orchestrator's; the cap is CHARC's.** The orchestrator decides what stays. CHARC rules only the form.

Form:
1. The archive discriminator of harness-architecture section 2 decides each entry: it moves (VERBATIM, to `docs/orchestrator-context-archive.md`, leaving a pointer that names title, date and OWNER) when a named live artifact owns the rule, or when it records a completed one-off action. It stays when it can be reopened, carries forward force, or is a finding with no owner. The test never asks whether it is old.
2. A move is a move: the moved text is byte-equal in the archive. Compression of what stays is a separate commit from the moves, so each can be read.
3. Section sizes today, as candidates and nothing more (`## ` sections, chars): Operating processes 25,083; Recent decisions and framings 22,056; Pre-Codex review + brief-authoring disciplines 14,328; Currently in-flight work 11,778; Maintenance: retention discipline 11,377; Binding conventions 9,456; Anti-patterns 6,647; Lessons captured 5,602. "Currently in-flight work" holds prior-state blocks from September to November; the live state is the handoff's job. Rules that `docs/implementer-dispatch-recipe.md` or `docs/harness-architecture.md` already own are pointers, not copies.
4. Sweep safety (charter section 4.3): before the commit, grep `tests/`, `swing/`, `scripts/` and `.claude/agents/` for `orchestrator-context` and for any heading or line number a file cites; repath or keep what is cited. The orchestrator bootstrap and the handoff template cite sections by name: re-read both after the cut.
5. The cap is enforced by the probe in package 2's probe unit (a per-document cap, `docs/orchestrator-context.md` at 60,000; the other charters stay at 120,000). Until that lands the number binds by this brief.

Acceptance: the file at or under 60,000 chars; the archive holds every moved entry verbatim; the bootstrap still resolves every section it names; the next orchestrator generation's boot is measured by the method above and reported to CHARC (expected: about 24K to 28K tokens lower).

Who: the orchestrator writes the keep/move list (its content). The mechanical moves may go to an `implementer-sonnet-high` cell or be done inline at a unit boundary; docs-only, no Codex round. This package does not wait for the three arcs.

## 3. Package 2 -- the code gotchas leave the root `CLAUDE.md` and load by path

### 3.1 The mechanism, and what is and is not known

From the Claude Code docs (memory, sub-agents and tools-reference pages, read 2026-12-12 through a docs lookup; CLI 2.1.335 on this box):
- A rules file in `.claude/rules/*.md` with `paths:` frontmatter loads "only ... when Claude works with matching files". A rules file WITHOUT `paths:` loads at launch like `CLAUDE.md`.
- A `CLAUDE.md` in a subdirectory loads when a file in that subdirectory is read, written or edited. A Bash `cat`, `head`, `sed -n 'X,Yp'` or `grep` on ONE file with no pipe or redirect counts as a read. A piped or compound command is NOT documented as a trigger.
- Subagents get "every level of the CLAUDE.md hierarchy the main conversation loads". Whether a path-scoped rule loads ON DEMAND inside an ordinary custom subagent (our implementer cells) is NOT documented: the page states it only for Explore, Plan and `omitClaudeMd` subagents.

So the design is path-scoped rules files, and the one undocumented fact, the one the whole package rests on, is measured before any text moves.

### 3.2 Round 0 -- measure, then STOP or proceed (no Codex, no text moved)

In a scratch worktree, add ONE rules file `.claude/rules/_probe.md` with `paths: ["swing/web/**"]` holding a sentinel sentence (a made-up word, nothing else). Then, each from a FRESH session or cell started in that worktree, record what the session can state about the sentinel WITHOUT being told to look for the file:

| case | actor | act | expected if the mechanism holds |
|---|---|---|---|
| P1 | a fresh `claude -p` session | no file touched | does not know the sentinel |
| P2 | a fresh `claude -p` session | Read tool on one `swing/web/` file | knows it |
| P3 | an `implementer-opus-high` cell (Agent tool) | Read then Edit one `swing/web/` file | knows it |
| P4 | the same kind of cell | touches only `swing/data/` | does not know it |
| P5 | the same kind of cell | reaches a `swing/web/` file ONLY through a piped Bash command | recorded either way |
| P6 | a Codex-lane cell (`scripts/codex_cell.py`) | any | recorded: Codex does not read `.claude/rules` at all unless told |

Report the six results with the prompts and the raw answers saved under `~/swing-data/review-transcripts/boot-weight/round0/`. **P3 failing is a STOP to CHARC:** the cells are the readers these gotchas exist for. P5 and P6 are expected gaps and are closed by the belt in 3.3, which is why the belt is not optional.

### 3.3 The form (CHARC-ruled; the round-0 census may correct a fact in it, and then says so)

1. **One rules file per Gotchas subsection**, in `.claude/rules/`, each with `paths:` globs naming every tree where the failure it prevents can be written. Starting map, to be corrected by the census against where each bullet's code actually lives:

| root subsection (chars today) | file | paths |
|---|---|---|
| SQLite / transactions / migrations / schema (15,579) | `sqlite-migrations.md` | `swing/data/**`, `swing/trades/**`, `swing/web/routes/**`, `swing/cli*.py`, `tests/data/**`, `tests/trades/**`, `scripts/schema_manifest.py` |
| Windows / tooling / test-discipline (10,597) | `test-discipline.md` | `tests/**`, `scripts/**` |
| Schwab / schwabdev (8,713) | `schwab.md` | `swing/integrations/schwab/**`, `swing/cli_schwab.py`, `swing/web/routes/schwab.py`, `tests/integrations/**` |
| Web / HTMX / templates / forms (7,185) | `web-htmx.md` | `swing/web/**`, `tests/web/**` |
| yfinance / market-data (4,214) | `market-data.md` | `swing/data/ohlcv*`, `swing/web/price_cache.py`, `swing/pipeline/**`, `swing/patterns/labeling_bars.py`, `swing/weather/**` |
| Pattern detectors (3,369) | `patterns.md` | `swing/patterns/**`, `tests/patterns/**` |
| Reconciliation / classifier (2,007) | `reconciliation.md` | `swing/trades/**`, `swing/journal/**` |
| Research-harness parity (1,354) | `research-parity.md` | `research/**`, `tests/research/**` |
| Finviz (1,114) | `finviz.md` | `swing/integrations/finviz_api.py`, `swing/pipeline/**` |

   A bullet whose failure is not tied to a tree (the cp1252 encode and decode pair is the clear case; the orchestrator names any others) STAYS in the root file. A glob that is too wide costs tokens; a glob that is too narrow costs the protection, and that is the expensive direction: when in doubt the glob is wider.
2. **The text moves VERBATIM.** No bullet is reworded, merged, split or dropped in the move. The proof is mechanical and is quoted in the return: the multiset of bullet lines under `## Gotchas` at the base equals the multiset of bullet lines across the root's remaining Gotchas and the rules files at the head (bytes, `encoding="utf-8"`). The 22 bullets over 700 chars stay over 700 in this arc; compressing them is the orchestrator's next gotcha commit, not this one.
3. **The root keeps `## Gotchas` as an INDEX**: the intro line, then one line per rules file (name, the trees it covers, one phrase on what it holds), then the bullets that stayed. Every `#N` label and every "CLAUDE.md Gotchas" citation in the repo still resolves through the index. The archive pointer line stays.
4. **THE BELT, which does not depend on the harness:** the index opens with one instruction, in the root file every seat loads: before editing or reviewing a file, Read the rules file the index lists for its tree; a cell does this for every path in its envelope before its first edit. The same sentence goes into each `.claude/agents/implementer-*.md` definition and into the Codex-lane cell prompt template (`scripts/codex_cell.py` or the recipe section that builds it), which must NAME the rules files for the envelope since Codex reads nothing implicitly. The recipe's dispatch section gains the line that a dispatch prompt lists the rules files for the arc's envelope. The Reviewer A and B prompt templates name them too: a reviewer that cannot see the gotcha cannot find its violation.
5. **Root `CLAUDE.md` after the move: 40,000 chars or under.** Line 3 at or under its 2,000 cap is the orchestrator's compaction and may ride here or follow; the "Current baseline" bullet under Invariants (Phase 17 and 18 history, about 5K) is named as a candidate, the orchestrator's call.
6. **The probe follows the text** (`scripts/harness_probe.py`, with tests, TDD): `CLAUDE_MD_TOTAL_CHARS_MAX` 100,000 -> 40,000; the Gotchas section and per-bullet checks read the root's remaining Gotchas PLUS every `.claude/rules/*.md` (a row per file, and the over-700 count across all of them, so the standing compression list does not vanish with the move); a new ATTENTION when a rules file has no `paths:` frontmatter (it would load at launch for everyone, silently undoing the package); the per-document cap of package 1. Charter section 4.2's table is CHARC's and CHARC updates it when this merges.
7. **Sweep safety** (charter section 4.3): `CLAUDE.md` is tracked config in this repo's sense. `git grep -l "CLAUDE.md"` on main today: 122 files under `tests/` and 113 under `swing/`, `scripts/` and `.claude/agents/`. Nearly all are comment citations of a gotcha, which the index keeps resolvable and which are NOT edited. The census finds the files that OPEN `CLAUDE.md` or assert its content (`tests/scripts/test_harness_probe_claude_md.py` does; search the path being built or read, not the bare name) and reads each of those; the count and the search are quoted. Full fast suite after the move commit and again on the merged head.

### 3.4 Order, lane, review

- Round 0 first, at any time; it changes nothing.
- The move lands on `main` BETWEEN arc merges, never while a tip has been reported ready for a merge gate (arc 3's condition 3: a code or test change on main voids the ready report; this rider touches `scripts/` and `tests/`).
- In-flight worktrees keep their own copy of the root file until they merge main in, so no live cell loses a gotcha mid-unit. A cell dispatched AFTER the merge into a worktree based BELOW it still has the old root file, which is whole; that is safe. The base-carries-the-rules check (harness-architecture 5.1) applies to the first dispatch onto a base that has the split.
- Lane: `implementer-opus-high` for round 0, the move and the probe unit. Reviewer A per the recipe on the probe unit (scripts and tests); the verbatim proof and the round-0 table are the review of the move. Reviewer B is NOT required: no production code. Supersession by replacement binds every fix in the loop (harness-architecture section 2).
- STOP conditions: P3 fails; the verbatim proof does not close; a test outside `tests/scripts/` goes red on the move.

### 3.5 Acceptance, measured

1. The round-0 table, six rows, with saved evidence.
2. The verbatim proof, quoted.
3. Probe output on the merged head: root `CLAUDE.md` at or under 40,000; every rules file with `paths:`.
4. Three first-turn depths read from transcripts by the method of section 1, before and after: a director boot, an orchestrator boot, and one implementer cell working only in `swing/web/`. Expected: about 15K to 18K tokens lower on the first turn for each; the cell's depth after its first `swing/web/` edit shows which rules files arrived.
5. One cell working in `swing/data/` is asked, at return, to name the gotcha that governs `INSERT OR REPLACE`; it answers from its own context. (The protection survived the move.)

## 4. Not in this rider

The claude.ai connectors setting (`disableClaudeAiConnectors`, documented for "any settings scope") is OPERATOR CONFIG and is his own edit. The memory index (19,205 chars, loaded by every seat) and the plugin skill listings are measured candidates for a later pass and are not touched here. No gotcha is reworded.

## 5. Return

The orchestrator posts the return report to CHARC after its own QA, per unit: package 1 (the sizes, the bootstrap re-read, the next boot's measured depth), round 0 (the table), the move and probe unit (the proof, the suite line and sha, the probe output, the depths).
