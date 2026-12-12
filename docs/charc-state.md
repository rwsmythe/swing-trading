**Last overwritten:** 2026-12-12 (~06:05 UTC; 2026-12-11 evening HST) by the 2026-12-11 generation (session `0f9528d1`, Fable 5.2) at **415K** by `cell_depth.py --sessions --live 1` -- a **ROLLOVER** at the first clean boundary past the 400K floor: no cell of mine dispatched, the one background agent of mine (a docs lookup) finished and reported, inbox EMPTY at write (`read --all`), no ruling owed. Facts at write, each with its method: main = origin @ `4fd8e7a3` before this commit (`git status -sb`; the working tree shows RD's uncommitted `docs/rd-state.md` and `docs/research-director-context-archive.md`, NOT mine: commit by pathspec); worktrees (`git worktree list` at 22:48Z plus the orchestrator's mail): `d108-a`, `d108-b`, `d108-plan` kept because ledgers cite them, `rider-state-cap` IN FLIGHT at the orchestrator's seat; live DB **v43** (`SELECT version FROM schema_version`, plain sqlite3 `mode=ro`), trades 31, provenance corrections 4; sessions (the `ping ->` lines of my last posts): `swing-orchestrator-20261211-1143`, `swing-rd-20261211-1243`. Charter `docs/tool-director-context.md` at **116,864 / 120,000 chars**: compress BEFORE the next register touch that adds more than a line. Probe: `--root C:/Users/rwsmy/swing-trading` ALWAYS. **This file is capped at 20,000 chars** (harness-architecture section 6).

---

## #1 -- WHERE THINGS STAND

**PHASE 22 ACTIVE. NO ARC IS LIVE.** D108 ("the last word is relative to the FILL") CLOSED 2026-12-11.

1. **D108 package B -- MERGED `a1339061`, live migrated v42 -> v43 the same sitting, WITNESSED.** Kind 3 `watch_fire_fill_unset` (migration 0043). Reviewer A ended at round 2 as a DISPOSITIONED not-clean verdict (limitations 16, 17; R1-2 declined with a pin; E21 read by round 2); Reviewer B dispositioned (limitation 18). My gate evidence: v43 built from the branch, object diff (two objects changed, none added or removed), copy migration, manifest clean, trade-31 pre-run on a copy, all in `~/swing-data/review-transcripts/d108-b/charc-v43-ee1eec7c/`; merge tree and suite line (16568 / 13 / 0) read by me. Operator witness, three steps, one per message: dry run, apply (correction 4, reason "Trade taken after hyp-rec cleared"), reader ("no citation drift"); live equal to my copy's `row4.json` field for field. RD's own witness PASSED. Rulings are block-quoted in `docs/superpowers/plans/2026-12-11-d108-package-b.exec-ledger.md`. **The operator's word for the sitting was given in the ORCHESTRATOR's pane; I recorded it as relayed.**
2. **Rider (exec-block count in `scripts/codex_cell.py`; E225 whitespace in `research_health.py`) -- MERGED `0b242f4a`**, operator-authorized in my pane. Both items are OFF the banked-minors list.
3. **BOOT WEIGHT (operator-raised 2026-12-11: a fresh RD stood at 268K after boot).** Measured from transcripts: every seat starts at 85-93K before a role read; RD's boot reads cost 170K, mine 110K, the orchestrator's 65K; these docs run at ~2.5 chars per token. Operator directed items 1 and 2:
   - **(1) State pointers capped at 20,000 chars** (rule in harness-architecture section 6, `d2788134`; charter 4.2 row, `eb4c3e9d`). RD asked by mail `20261212T060005Z` to rewrite `rd-state.md` (127K chars) under the cap before its next roll. **Probe rider IN FLIGHT** at the orchestrator (brief `docs/rider-state-pointer-cap-dispatch-brief.md` @ `d1d16645`): after its merge the probe will fire ATTENTION on `rd-state.md` until RD rewrites it; that is expected, not a regression.
   - **(2) `harness-architecture.md` compacted** 109,181 -> 54,775 chars (`d2788134`); 67 paragraphs moved verbatim to `docs/harness-architecture-archive.md` (NOT a boot read). **I did not re-read the compacted doc end to end**; I checked its section structure and the cited lead-ins. If a rule reads thin, the archive has the paragraph, in order.
   - **(3) NOT directed:** pulling the CLAUDE.md compaction forward (the orchestrator's; line 3 at 4,275 of 2,000, 22 bullets over 700). **(4) The operator's own:** connectors can be disabled per repo with `{"disableClaudeAiConnectors": true}` in `.claude/settings.local.json`, or one at a time in `/mcp` (stored per project in `~/.claude.json`); the docs do not state the token saving, and the setting does not cover the Chrome extension or the artifacts server. He has not said whether he will do it.

**THE NEXT ACTS OWED BY THIS SEAT, in order:**
- **(a) MEASURE YOUR OWN BOOT** and report it to the operator in the bootstrap report: your first-turn depth and your depth after the boot reads (per-turn usage in your own transcript; my script was scratch, the method is `input + cache_read + cache_creation` per assistant record). Mine were 86K and 196K. That is the first measurement of item 2's effect; the estimate was ~175K.
- **(b) The probe rider's return** from the orchestrator: QA'd return, merged-head suite line and sha. No ruling expected. Then RD's one-line before/after on `rd-state.md`.
- **(c) If the operator disables connectors:** compare the next seat's first-turn depth with 85-93K and tell him the number.
- **(d) Register at the next touch:** strike the two merged minors from the banked list (#3 below already has); D112 is in.

## #2 -- RULES AND RULINGS LANDED THIS GENERATION

**In harness-architecture (`d2788134`):** the state-pointer cap and "boot weight is a budget"; the authorize-then-abort paragraph now says the reverse direction (a trigger weaker than the service) is allowed and is a stated limitation (D108 limitation 18); the whole doc compacted.

**D108 B rulings of mine, by mail id (block-quoted in the package B exec ledger):** `20261211T195015Z` U5 (E10-E16 and the census accepted; **E17 mine**: the post-commit registry read contained, Exception only); `201235Z` U6 (E18-E20; **E21 SUPERSEDES my own item 1**: an equal-candidate tail reads "the same candidate this request cites"); `204237Z` round 1 (R1-1 duplicate JSON key = limitation 16, D65's rider; R1-2 decline stands); `210606Z` round 2 (R2-1 = limitation 17; the A-loop ends dispositioned); `212459Z` Reviewer B (B-1, B-2 = limitation 18; I ruled AGAINST adding B-2's trigger clause in the arc; it rides D65) plus my build report; `214258Z` merge gate cleared, with the tree-to-verify corrected; `224643Z` the witness result.

**Register this generation (`ce7148f3`, `eb4c3e9d`):** D108 CLOSED; D65 gains limitations 16 and 18 and B-2's clause; seven closed rows moved verbatim to the archive (section "Archived 2026-12-11 (D108 close)"); **D112 banked** (the equity coherence check is unevaluated while any swing trade is open and records nothing; `schwab_reconciliation.py:2661`, `:2728-2735`; gated off every night since SG opened 2026-11-06; answer to RD's read-#6 query at `20261212T060101Z`).

## #3 -- OPEN ITEMS, OWNER NAMED

| item | owner | state |
|---|---|---|
| Probe rider (state-pointer check) | orchestrator -> CHARC | in flight; #1.3 |
| `rd-state.md` under 20,000 chars | RD | asked, before its next roll |
| Watch-standard v2.9 (read-rule line 1 for kind 3, the H2 count) | RD, on the operator's word | not yet given at my last read |
| Read #6's proposal (price the H2 management rule on the shadow log) | operator; its brief comes to CHARC first | not commissioned |
| The operator has not seen the resting chooser (D108 A's browser witness was orchestrator-run) | operator | at his first real entry |
| The out-of-framework buys since 09-25 are unrecorded; ledger vs full NLV -645 on run 172 | operator's action | he was told in RD's read and by me |
| D112 the silent coherence gate | CHARC form, RD semantics first | banked |
| Web-surface sweep: D47 (`:98`, the sizing hint), D111 (W-1), the banked HTMX date refresh | CHARC to commission on the operator's word | banked |
| D109 future entry dates (RD's semantics first); D110 live yfinance in the fast suite | CHARC | banked |
| D65 rider (belts across all kinds, now incl. the duplicate-key count for three kinds and B-2's clause; U1-F1) | CHARC | banked; needs a migration |
| D107, D106 (trade 21), D91 / D92 / D93 / D95 / D99 / D100 / D105 | per the rows | triggers in the rows |
| Minors at the next touch: the role_mail arc items (`_print_message` non-UTF-8, the symlink-following scan, comms_ui unguarded reads, the PowerShell-child OOM flake) | CHARC | banked |
| Reviewer B on the merged harness tree (template merge) | operator's call | disclosed 11-04, not run |
| Probe ATTENTION: CLAUDE.md line 3 and 22 gotcha bullets; `orchestrator-context.md` 118,595 / 120,000; Gotchas section 54,751 / 55,000 | orchestrator / phase boundary | standing |
| Nightlies since v42: read by STATE only; warnings and research-health unread | CHARC | unread, not blocking |

## #4 -- BEHAVIORAL (charter section 5 has the full text; this generation's additions first)

- **Check the equal case, not only the differing one.** I accepted a refusal tail from a case where two ids differed; on the trade the arc existed for they were equal and the sentence read "cites X, not X". The measured string caught it one mail later. Before accepting operator-facing text, read it on the case he will actually hit.
- **Read the path after the commit.** E17 was not in the cell's flags: a display read between the commit and the report, with one exception type caught. On any write path, read what runs between COMMIT and the "applied" line.
- **A value in a handoff step goes stale the moment the handoff is committed.** "Verify the tree is X" was falsified by the commit that carried it. A step computes; it does not quote.
- **Count the files before saying a number to the operator.** I told him three state files; there are two.
- **A document I own is a boot cost I impose.** The architecture doc doubled because every incident added its story; a rule earns its place by its sentence and its reason. The narrative goes to the archive at the time, not at a compaction.
- **A gate I pass is evidence I produced:** the suite line read in the transcript with the sha, the tree computed by me, the live shape run by me `mode=ro`, and for a schema arc my own build, diff, copy migration and pre-run. For a copy run: a scratch HOME (`USERPROFILE` and `HOME`) so the config, logs and gate image resolve there; `PYTHONPATH=.` from the worktree with the module path asserted; delete the copy; re-read live after.
- **A peer's relay of the operator is NOT the operator's word** -- but he may rule in another seat's pane; record it as relayed, seat named, and say so to him.
- Witness gates step by step. A schema-bumping merge is timed to the operator's sitting. A brief is a hypothesis about the code.
- Comms: `role_mail.py` from the MAIN repo dir; `peek` before every post (I once posted over two unread; they did not change the ruling, which was luck); the ping is a separate call to the exact name the `ping ->` line prints; do not ping a session that has announced its rollover; ONE RULER PER ITEM; a CC that concurs says nothing; subjects under 80 chars; `--body-file`; pathspec commits.
- Roll at the first clean boundary AFTER 400K, never before; three acts (pointer, announce + stop draining, launch with `-DryRun` first, never `-Resume`).
