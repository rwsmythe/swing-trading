# Retention discipline -- active vs archive boundary, cooldown rules, size-check triggers

**Status:** a LIVE use-time doc. Read it at every housekeeping commit and at every size-trigger check (the orchestrator's housekeeping step; Session-end item 5 of `docs/orchestrator-context.md`). It is NOT a boot read (no bootstrap names it) and it is not archived by the phase-close sweep. Where the text below says "this file" it means `docs/orchestrator-context.md`, which keeps the active/archive companion pair this doc governs. The charter 4.3 keep-list entry and any probe cap for this doc are package 2's.

**Source:** the section below was moved VERBATIM on 2026-12-12 from `docs/orchestrator-context.md` section "Maintenance: retention discipline" as it stood at f3590c8a, applying CHARC's L-CHARC-P1 use-time rule (`docs/superpowers/plans/2026-12-12-boot-weight-rider.ledger.md`) to this block. The section text includes the 2026-12-12 edits that repointed its "Lessons captured" references at the archive.

---

## Maintenance: retention discipline

> Added 2026-05-05 as part of the handoff-document structural separation refactor. This section governs ongoing curation of this file + `docs/phase3e-todo.md` to keep fresh-orchestrator bootstrap consumption bounded over time.

### Active vs archive boundary

Two pairs of handoff docs:

- `docs/orchestrator-context.md` (active; canonical filename) + `docs/orchestrator-context-archive.md`
- `docs/phase3e-todo.md` (active; canonical filename) + `docs/phase3e-todo-archive.md`

Bootstrap discipline: fresh-orchestrator session reads only the active files (this one + `docs/phase3e-todo.md`) + `CLAUDE.md` + `git log -20` + `git status`. Archive companions are searchable on demand via Grep / Read.

**MOVED -- Brief-corpus archival at phase close (CHARC-authored 2026-06-21). Owner: docs/tool-director-context.md section 4.3. Verbatim in docs/orchestrator-context-archive.md, section "Appended 2026-12-12 (boot-weight rider package 1)", block 15.**

### Cooldown rules (when to migrate)

Migration triggers, in order of frequency:

1. **End of phase ship.** When a phase merges to main, migrate that phase's SHIPPED `phase3e-todo.md` entries to the archive. One-phase cooldown (don't archive the same phase that just shipped — give one ship-cycle of "still warm" context). Worked example: Phase 7 shipped 2026-05-05 at `c617777`; Phase 6 SHIPPED entries (Phase 6 sub-bundle of journal v1.2) migrated to archive at this dispatch. Phase 7 SHIPPED entry migrates to archive at end of next phase ship (Phase 8 or Phase 9, whichever lands first).
2. **Lessons-captured cap.** The `Lessons captured` title index (moved to the archive 2026-12-12: §"Appended 2026-12-12 (boot-weight rider package 1)", block 16; full texts in §"Lessons captured — archived at Phase-16 close") maintains last ~30 entries. When a new lesson lands and pushes the count past 30, the oldest lesson migrates to archive (or promotes to CLAUDE.md if it's durable code-failure prevention; see below).
3. **Recent-decisions supersession.** When a "Recent decisions and framings" entry is fully superseded by a later decision, archive the old entry with a cross-ref to the superseding one. When refined (not fully superseded), keep both with cross-ref. Default-conservative: when in doubt, KEEP in active. Re-litigation risk dominates.
4. **Tripwire-fired entries.** When a trigger-gated `phase3e-todo.md` entry resolves (e.g., 2026-05-04 worktree-cleanup-script entry RESOLVED 2026-05-05), migrate to archive with `TRIGGER FIRED + RESOLVED YYYY-MM-DD` footer. Mirror the worktree-cleanup-script + handoff-document-growth precedents.

### Lesson promotion: archive vs CLAUDE.md

For lessons being aged out of the active section:

- **Promote to CLAUDE.md gotchas** if the lesson durably prevents code failure for future sessions (e.g., yfinance API regressions; HTMX failure surfaces; Windows ACL gotchas; SQL/Python idiom collisions; matplotlib mathtext quirks). CLAUDE.md is auto-loaded so the gotcha fires every session, not just when grep'd.
- **Archive (no promotion)** if the lesson is process-only / single-incident-historical / discipline-applied-to-orchestrator-thread (e.g., commit-message convention refinements; subagent-collision diagnosis history; specific phase-handoff items).

Most older lessons (the 96 archived 2026-05-05) fall into "archive only" — their durable code-failure prevention has already landed in CLAUDE.md gotchas. Re-promotion would duplicate.

### Archive-split trigger (hierarchical decomposition deferred)

If an archive file exceeds **~80k tokens** (mirrors the active-file pressure point that motivated the original split), revisit hierarchical decomposition. Likely categorization at that point: SHIPPED-by-phase + lessons-by-domain (HTMX / yfinance / Windows / SQLite / dispatch-discipline / brief-drafting) + decisions-by-quarter. Defer category invention until the trigger fires — data informs categories better than upfront design.

### Size-check trigger at housekeeping-commit time (added 2026-05-18 PM per CLAUDE.md evaluator pass — Option B2 restructure)

At every housekeeping-commit step (when appending a new SHIPPED entry to status-tracking docs), verify the following soft thresholds — if exceeded, the housekeeping commit MUST include a triage step (archive-split, restructure, or compact-summary swap) rather than silently growing the surface:

| Doc | Surface | Soft threshold | Trigger response |
|---|---|---|---|
| `CLAUDE.md` line 3 ("Current state" summary) | Single paragraph; pointer-heavy; not a SHIPPED ledger | **>2,000 chars** | Trim back to ~5-10 sentences; preserve as compact summary; do NOT regress to a ledger paragraph (history goes to `docs/CLAUDE.md-archive.md`). |
| `CLAUDE.md` §"Gotchas" (added 2026-05-28 Option B) | Code/runtime/test failure-prevention; **trigger + fix only** | **>~55K chars total, OR any single gotcha >~700 chars, OR a process/review discipline added here instead of to `docs/review-disciplines.md`** | Compress the new/oversized gotcha to trigger+fix at banking time; relocate any process/review/brief-authoring discipline to `docs/review-disciplines.md` (§"Pre-Codex review + brief-authoring disciplines"); append the full forensic detail (dates/SHAs/Codex-rounds) to `docs/CLAUDE.md-archive.md`. Do NOT bank verbose multi-paragraph forensic gotchas into CLAUDE.md. |
| `docs/orchestrator-context.md` §"Currently in-flight work" | Active + "Prior state" sub-sections | **>10 "Prior state" sub-sections retained** (per L-W2 conservative cap) | Trim oldest "Prior state" sub-sections to `docs/orchestrator-context-archive.md`. |
| `docs/orchestrator-context-archive.md` §"Appended 2026-12-12 (boot-weight rider package 1)", block 16 (the moved `Lessons captured` index) | Most-recent N retained per cap target | **>~40 entries** (cap target ~30; trigger at +10 over) | Migrate oldest 5-10 to archive companion. |
| `docs/phase3e-todo.md` (active SHIPPED entries) | Top-prepended SHIPPED entries | **>~25 SHIPPED entries** retained (or one quarter's worth) | Archive-split old SHIPPED entries to `docs/phase3e-todo-archive.md`. |
| `docs/CLAUDE.md-archive.md` + `docs/orchestrator-context-archive.md` + `docs/phase3e-todo-archive.md` | Append-only history companions | **No size threshold** (append-only by design) | N/A — companion docs grow; grep-on-demand only. Per §"Archive-split trigger" above, hierarchical decomposition reconsidered at ~80k tokens per file. |

**Rationale for the line 3 cap:** the Phase 12.5 #3 evaluator pass (2026-05-18 PM) surfaced that line 3 had grown to ~133K chars (~40K-50K tokens loaded into every fresh Claude Code session). Option B2 restructure replaced it with a compact ~1.3K-char "Current state" summary; this cap discipline prevents regression to the wall-of-text shape. The "current state" line is meant to be a 5-10-sentence orientation for fresh sessions, pointing them at `docs/orchestrator-context.md` + `docs/phase3e-todo.md` for detail.

**Pattern for triage at housekeeping-commit time (operator-driven OR orchestrator-self-checked):**
1. Pre-commit (before drafting the housekeeping commit message): compute size of each surface above (`wc -c`, char counts, sub-section counts).
2. If any threshold exceeded: PAUSE the housekeeping-commit + draft a restructure plan + escalate to operator decision (do NOT defer to next session — defer leads to drift; the wall-of-text shape that motivated this discipline emerged precisely because per-session size pressure was below per-session deferral pressure for months).
3. If thresholds clear: proceed with housekeeping-commit normally.

**Where this discipline applies:** every housekeeping commit landing after an integration merge OR after a meaningful in-flight decision worth recording in handoff docs. The operator-facing daily routine at [`docs/cycle-checklist.md`](docs/cycle-checklist.md) does NOT include this discipline (it's purely operator-trading-cadence; housekeeping is an orchestrator action). A brief cross-reference is added at the bottom of cycle-checklist.md so operators reviewing the routine doc are aware that orchestrator-side housekeeping discipline lives here.

### Invocation cadence

- **At session-end after each ship:** quick check whether SHIPPED items in `phase3e-todo.md` should be migrated; whether the lessons cap has been exceeded; whether any "Recent decisions" have been fully superseded.
- **Operator-explicit:** operator can request retention-discipline pass at any time (e.g., "do a housekeeping pass on the handoff docs").
- **Quarterly or longer:** revisit the active-vs-archive boundary holistically; archive entries that are now firmly historical even if they didn't fire a per-incident trigger.

### What this section does NOT govern

- The structural-separation refactor itself (one-time work; SHIPPED 2026-05-05).
- Removing content from `CLAUDE.md` §"Quick Start" / §"Strategy" / §"Architecture" / §"Invariants" / §"Conventions" / §"Windows + gitbash" sections (these are curated by their own discipline; project-conventions are append-mostly). **Note (2026-05-18 PM Option B2 restructure):** the CLAUDE.md line 3 "Current state" summary IS governed by the size-check trigger above. **Note (2026-05-28 Option B restructure):** the §"Gotchas" section is NOW governed by the size-check trigger above and is NO LONGER exempt — new code gotchas are banked as compressed trigger+fix; process/review/brief-authoring disciplines are banked into this file's §"Pre-Codex review + brief-authoring disciplines" (NOT CLAUDE.md); full forensic detail goes to `docs/CLAUDE.md-archive.md`. The remaining body sections (Quick Start / Strategy / Architecture / Invariants / Conventions / Windows + gitbash) are NOT governed (per this exclusion).
- Memory entries (`MEMORY.md` index + per-memory files at `~/.claude/projects/.../memory/`); those have their own retention semantics.
