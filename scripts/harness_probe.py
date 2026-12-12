"""Harness-hygiene probe (CHARC charter section 4.2, v1).

Read-only measurement of the team-harness artifacts: CLAUDE.md weight,
live charter/context-doc weight, docs/ brief-corpus size, root session
artifacts, exports/ dated dirs, the auto-memory dir, and the research-output
size ceilings (exports/research/ + research/harness/). Prints an ASCII
report; exits 1 if any ATTENTION threshold fires, else 0.

This probe REPORTS form (weight, age, count, size). It never deletes and it
makes no content judgments -- disposal/compaction are phase-boundary
proposals routed to the owning role per the charter's custodian-of-form
boundary. Thresholds are calibrated in docs/tool-director-context.md
section 4.2; amend them there (dated) before changing them here.

Usage: python scripts/harness_probe.py [--root PATH] [--memory-dir PATH]
"""

from __future__ import annotations

import argparse
import math
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

# v1 thresholds -- keep in sync with tool-director-context.md section 4.2.
# 100,000 -> 40,000 (2026-12-12, the boot-weight rider: the code gotchas moved to
# path-scoped .claude/rules/*.md files and the root keeps only the index).
CLAUDE_MD_TOTAL_CHARS_MAX = 40_000
# Reconciled 2026-09-14 to the size-check trigger table, now in
# docs/retention-discipline.md (was 9,000;
# the probe read OK on 09-08 while the operative trigger was OVER).
CLAUDE_MD_LINE3_CHARS_MAX = 2_000
# The Gotchas section (## Gotchas -> next top-level "## " header or EOF) and
# its per-bullet cap -- added 2026-09-14, the size-check trigger table's caps
# (docs/retention-discipline.md), now
# MEASURED (previously invisible to the probe entirely).
CLAUDE_MD_GOTCHAS_CHARS_MAX = 55_000
CLAUDE_MD_GOTCHA_BULLET_CHARS_MAX = 700
CONTEXT_DOC_CHARS_MAX = 120_000
# Per-document caps that override CONTEXT_DOC_CHARS_MAX (the boot-weight rider
# package 1, 2026-12-12: orchestrator-context.md cost one seat ~48K tokens a boot).
# orchestrator-context.md 60,000 -> 65,000 (L-CHARC-P1A: the cap moved to the
# measurement, 63,324, so it now protects growth). The two use-time docs package 1
# created are measured so neither becomes the next unmeasured place that grows:
# review-disciplines.md (L-CHARC-P1 cond 4) and retention-discipline.md
# (L-CHARC-P1D cond 3).
CONTEXT_DOC_CHARS_MAX_BY_DOC = {
    "docs/orchestrator-context.md": 65_000,
    "docs/review-disciplines.md": 30_000,
    "docs/retention-discipline.md": 15_000,
}
# The path-scoped rules files (the boot-weight rider, 2026-12-12), relative to root.
CLAUDE_RULES_DIR = ".claude/rules"
# A rules file loads WHOLE when a matching path is read, so its row reports
# whole-file chars, frontmatter included, ATTENTION over this (L-CHARC-P2: the
# load meter; the CLAUDE_MD_GOTCHAS_CHARS_MAX bullet-sum row is the growth meter).
RULES_FILE_CHARS_MAX = 15_000
# Seconds allowed for each git call of the rules-tracking check (L-CHARC-R0).
GIT_TIMEOUT_SECONDS = 30
# The state pointer cap (docs/harness-architecture.md section 6, operator-directed
# 2026-12-11): every docs/*-state.md, measured in CHARACTERS, ATTENTION over it.
STATE_POINTER_CHARS_MAX = 20_000
DOCS_MD_COUNT_MAX = 600
SESSION_ARTIFACT_AGE_DAYS_MAX = 14
MEMORY_FILE_COUNT_MAX = 80
# Comms mailbox (Stage 1): unread older than this many days -> ATTENTION.
COMMS_UNREAD_AGE_DAYS_MAX = 7
# Every singular-inbox role (21-D: the orchestrator became one, and its inbox
# now SURVIVES a generation rollover -- precisely when an undrained message can
# sit unnoticed, so the probe must cover it).
COMMS_ROLES = ("charc", "rd", "operator", "orchestrator")
# Research-output size ceilings (D18/H2, v1 -- a forward regrowth guard; both
# dirs sit at ~MB-scale at calibration time so this is quiet at baseline).
RESEARCH_SIZE_TARGETS_MB_MAX = (
    ("exports/research", 500),
    ("research/harness", 200),
)

CONTEXT_DOCS = (
    "docs/orchestrator-context.md",
    "docs/research-director-context.md",
    "docs/tool-director-context.md",
    "docs/research-director-watch-standard.md",
    "docs/harness-architecture.md",
    "docs/review-disciplines.md",
    "docs/retention-discipline.md",
)
SESSION_ARTIFACT_GLOBS = (".copowers*", ".codex-review*")


def _chars(path: Path) -> int:
    return len(path.read_text(encoding="utf-8", errors="replace"))


def _msg_posted(path: Path) -> datetime | None:
    """Posted time from the leading UTC stamp in a role_mail filename.

    Filenames are '<yyyymmddTHHMMSSZ>-<from>-<slug>.md'. Falls back to mtime
    if the stamp cannot be parsed. Returns None only when both fail.
    """
    stamp = path.name.split("-", 1)[0]
    try:
        return datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
    except ValueError:
        try:
            return datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
        except OSError:
            return None


def _scan_comms(comms_dir: Path, now: datetime) -> list[tuple[str, str]]:
    """Report rows (level, line) for the comms mailbox; pure + testable.

    Per-role unread counts are INFO; any unread older than
    COMMS_UNREAD_AGE_DAYS_MAX days fires ATTENTION; a nonzero operator inbox
    always gets its own awaiting-operator line. Missing comms/ -> single INFO.
    """
    if not comms_dir.is_dir():
        return [("INFO", "comms/: missing (skipped)")]
    rows: list[tuple[str, str]] = []
    for role in COMMS_ROLES:
        inbox = comms_dir / role / "inbox"
        msgs = sorted(inbox.glob("*.md")) if inbox.is_dir() else []
        read_dir = comms_dir / role / "read"
        read_n = len(sorted(read_dir.glob("*.md"))) if read_dir.is_dir() else 0
        rows.append(
            ("INFO", f"comms {role}: {len(msgs)} unread, {read_n} read"))
        posts = [p for p in (_msg_posted(m) for m in msgs) if p is not None]
        threshold = timedelta(days=COMMS_UNREAD_AGE_DAYS_MAX)
        if posts:
            oldest_td = now - min(posts)
            if oldest_td > threshold:  # strictly older than 7 days
                # ceil-days display so 7d12h reads as "8d", never "7d (>7d)";
                # ceil on the float so 7d+0.5s also rounds up.
                disp = math.ceil(oldest_td.total_seconds() / 86_400)
                rows.append((
                    "ATTENTION",
                    f"comms {role}: oldest unread is {disp}d old "
                    f"(>{COMMS_UNREAD_AGE_DAYS_MAX}d) -- drain or relay it",
                ))
        if role == "operator" and msgs:
            rows.append((
                "INFO",
                f"comms operator inbox: {len(msgs)} message(s) awaiting the "
                "operator's decision",
            ))
    return rows


def _claude_md_checks(root: Path) -> list[tuple[str, str]]:
    """Report rows (level, line) for CLAUDE.md weight + the Gotchas section.

    Pure + testable (root explicit). Missing CLAUDE.md -> a single ATTENTION
    row, never a crash. Total chars + line-3 chars are always reported; the
    Gotchas section (from the "## Gotchas" line to the next top-level "## "
    header, or EOF) additionally reports its own char total and its
    top-level bullet ("- " line) count, naming the five largest bullets over
    CLAUDE_MD_GOTCHA_BULLET_CHARS_MAX as INFO lines. Every top-level
    .claude/rules/*.md file adds a row of its own (its WHOLE-file chars,
    ATTENTION over RULES_FILE_CHARS_MAX), and then the combined bullet chars
    and the bullet count span the section PLUS the rules files. A missing
    "## Gotchas" header reports INFO "section not found" and skips the
    root-section row (the rules rows still run) -- never a crash.
    """
    claude_md = root / "CLAUDE.md"
    if not claude_md.is_file():
        return [("ATTENTION", "CLAUDE.md missing")]

    text = claude_md.read_text(encoding="utf-8", errors="replace")
    total = len(text)
    lines = text.splitlines()
    line3 = len(lines[2]) if len(lines) >= 3 else 0

    rows: list[tuple[str, str]] = []
    level = "ATTENTION" if total > CLAUDE_MD_TOTAL_CHARS_MAX else "OK"
    rows.append((level, f"CLAUDE.md total chars: {total:,} (max {CLAUDE_MD_TOTAL_CHARS_MAX:,})"))
    level = "ATTENTION" if line3 > CLAUDE_MD_LINE3_CHARS_MAX else "OK"
    rows.append((level, f"CLAUDE.md line-3 chars: {line3:,} (max {CLAUDE_MD_LINE3_CHARS_MAX:,})"))

    gotchas_start: int | None = None
    gotchas_end = len(lines)
    for i, ln in enumerate(lines):
        if gotchas_start is None:
            if ln == "## Gotchas":
                gotchas_start = i
            continue
        if ln.startswith("## "):
            gotchas_end = i
            break

    bullets: list[str] = []
    if gotchas_start is None:
        rows.append(("INFO", "CLAUDE.md Gotchas section not found"))
    else:
        section_lines = lines[gotchas_start:gotchas_end]
        section_chars = len("\n".join(section_lines))
        level = "ATTENTION" if section_chars > CLAUDE_MD_GOTCHAS_CHARS_MAX else "OK"
        rows.append((
            level,
            f"CLAUDE.md Gotchas section chars: {section_chars:,} "
            f"(max {CLAUDE_MD_GOTCHAS_CHARS_MAX:,})",
        ))
        # Top-level bullets only: a line starting with "- " inside the section.
        # "###" subheaders and blockquote ("> ") lines are not bullets.
        bullets = [ln for ln in section_lines if ln.startswith("- ")]

    # The path-scoped rules files hold the gotchas that left the root (the
    # boot-weight rider, 2026-12-12): a row per file, and the over-cap bullet
    # count spans the root section PLUS every rules file, so the standing
    # compression list does not vanish with the move. A rules file's bullets
    # are counted in its BODY only, never in its YAML frontmatter.
    # Across the split the 55,000 cap measures the gotcha TEXT -- the bullet
    # lines, root + rules -- because the move adds its own overhead
    # (frontmatter, headings, the root's index table: 54,752 section chars at
    # the base read 63,144 as section + whole rules files at the move's head),
    # and moving text verbatim must not by itself fire the cap.
    rules = _rules_files(root)
    for path in rules:
        try:
            rtext = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            # Unreadable or gone since the listing: name it and carry on, never
            # abort the probe (Codex R2-2).
            rows.append((
                "ATTENTION",
                f"{CLAUDE_RULES_DIR}/{_printable_ascii(path.name)}: unreadable "
                f"({type(exc).__name__})",
            ))
            continue
        # Body only: an indentless frontmatter list ("- x" at column 0) is valid
        # YAML and is not a gotcha (Codex R1-3).
        rbullets = [ln for ln in _split_frontmatter(rtext)[1] if ln.startswith("- ")]
        rover = sum(len(ln) > CLAUDE_MD_GOTCHA_BULLET_CHARS_MAX for ln in rbullets)
        # The load meter: WHOLE-file chars, frontmatter included (L-CHARC-P2).
        level = "ATTENTION" if len(rtext) > RULES_FILE_CHARS_MAX else "OK"
        rows.append((
            level,
            f"{CLAUDE_RULES_DIR}/{_printable_ascii(path.name)}: {len(rtext):,} chars "
            f"(max {RULES_FILE_CHARS_MAX:,}), "
            f"{len(rbullets)} bullets, over {CLAUDE_MD_GOTCHA_BULLET_CHARS_MAX}: {rover}",
        ))
        bullets.extend(rbullets)
        if not _has_paths_frontmatter(rtext):
            rows.append((
                "ATTENTION",
                f"{CLAUDE_RULES_DIR}/{_printable_ascii(path.name)}: no paths: frontmatter "
                "-- it loads at launch for every session",
            ))
    scope = f" (CLAUDE.md section + {len(rules)} rules files)" if rules else ""
    if rules:
        bullet_chars = sum(len(ln) for ln in bullets)
        level = "ATTENTION" if bullet_chars > CLAUDE_MD_GOTCHAS_CHARS_MAX else "OK"
        rows.append((
            level,
            f"Gotchas bullet chars{scope}: {bullet_chars:,} "
            f"(max {CLAUDE_MD_GOTCHAS_CHARS_MAX:,})",
        ))
    if gotchas_start is None and not rules:
        return rows

    over = [ln for ln in bullets if len(ln) > CLAUDE_MD_GOTCHA_BULLET_CHARS_MAX]
    level = "ATTENTION" if over else "OK"
    rows.append((
        level,
        f"CLAUDE.md Gotchas bullets: {len(bullets)}, "
        f"over {CLAUDE_MD_GOTCHA_BULLET_CHARS_MAX}: {len(over)}{scope}",
    ))
    if over:
        for b in sorted(over, key=len, reverse=True)[:5]:
            # Module contract is ASCII output; the bullet preview is
            # arbitrary CLAUDE.md text, so force it through the same
            # encode-safe boundary the rest of the probe's output relies on.
            preview = b[:60].encode("ascii", errors="replace").decode("ascii")
            rows.append(("INFO", f"{len(b)} {preview}"))

    return rows


def _has_paths_frontmatter(text: str) -> bool:
    """True when text opens with a YAML frontmatter block whose `paths:` key has
    at least one value (an inline non-empty value, or one or more "- " items).

    Stdlib only, no YAML parser: the frontmatter is the lines between a first
    line of exactly "---" and the next line of exactly "---". A `paths:` in the
    body, an empty `paths:`, `paths: []`, `paths: ~` and a value that is only a
    YAML comment all count as NO paths -- each of them leaves the file loading
    at launch for every session (Codex R1-1). Blank and comment-only lines
    inside the list are skipped, never read as the next key (Codex R1-2).
    """
    block, _body = _split_frontmatter(text)
    if block is None:
        return False
    for i, ln in enumerate(block):
        rest = ln[len("paths:"):]
        if not ln.startswith("paths:") or (rest and rest[0] not in " \t"):
            # Not the paths key: YAML needs whitespace or end of line after the
            # colon, so `paths:["x"]` is a scalar (Codex R2-1).
            continue
        inline = _strip_yaml_comment(rest)
        if inline:
            # All whitespace out, so "[ ]" and "[\t]" read as "[]" (Codex R3-1).
            return "".join(inline.split()) not in _YAML_EMPTY
        for item in block[i + 1:]:
            value = _strip_yaml_comment(item)
            if not value:
                continue  # a blank or comment-only line
            if value == "-" or value.startswith("- "):
                if _strip_yaml_comment(value[1:]) not in _YAML_EMPTY:
                    return True
                continue  # an empty item
            if not item.startswith((" ", "\t")):
                break  # the next top-level key: paths: had no items
        return False
    return False


# YAML scalars that mean "no value" for the paths check.
_YAML_EMPTY = ("", "[]", "''", '""', "~", "null", "Null", "NULL")


def _strip_yaml_comment(s: str) -> str:
    """s without a trailing YAML comment, whitespace-stripped. A comment starts
    at a "#" that opens the string or follows whitespace, outside quotes."""
    quote: str | None = None
    for i, ch in enumerate(s):
        if quote:
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
        elif ch == "#" and (i == 0 or s[i - 1] in " \t"):
            return s[:i].strip()
    return s.strip()


def _split_frontmatter(text: str) -> tuple[list[str] | None, list[str]]:
    """(frontmatter lines, body lines). No opening "---" line, or no closing
    one, means no frontmatter: (None, every line)."""
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return lines[1:i], lines[i + 1:]
    return None, lines


def _context_doc_checks(root: Path) -> list[tuple[str, str]]:
    """Report rows (level, line) for the live charter / context docs.

    Pure + testable (root explicit). Each doc's cap is its entry in
    CONTEXT_DOC_CHARS_MAX_BY_DOC, else CONTEXT_DOC_CHARS_MAX; ATTENTION only
    when the character count STRICTLY exceeds it. A missing doc -> INFO.
    """
    rows: list[tuple[str, str]] = []
    for rel in CONTEXT_DOCS:
        doc = root / rel
        if not doc.is_file():
            rows.append(("INFO", f"{rel}: missing (skipped)"))
            continue
        size = _chars(doc)
        cap = CONTEXT_DOC_CHARS_MAX_BY_DOC.get(rel, CONTEXT_DOC_CHARS_MAX)
        level = "ATTENTION" if size > cap else "OK"
        rows.append((level, f"{rel}: {size:,} chars (max {cap:,})"))
    return rows


def _rules_tracking_checks(root: Path) -> list[tuple[str, str]]:
    """Report rows (level, line): is every .claude/rules/*.md on disk tracked by git?

    L-CHARC-R0 F1 (2026-12-12): .claude/rules was once gitignored, and a rules
    file git does not track exists in ONE checkout only -- every clone and
    worktree silently lacks it. An untracked file -> one ATTENTION row each; all
    tracked -> one OK row. No rules files -> no row. "Tracked" means in git's
    index (`git ls-files`). A root with no `.git` entry is not a git work-tree
    root and gets a single INFO row (the question does not apply); on a root
    that HAS one, any failure to answer it (git missing, a timeout, a non-zero
    exit, a top level that is not root) is a single ATTENTION row, because an
    unknown is not a pass -- never a crash.
    """
    rules = _rules_files(root)
    if not rules:
        return []
    if not (root / ".git").exists():
        return [("INFO", f"{CLAUDE_RULES_DIR}: git tracking not checked "
                         "(root is not a git work-tree root)")]
    unknown = f"{CLAUDE_RULES_DIR}: git tracking unknown"
    # GIT_DIR, GIT_WORK_TREE and GIT_INDEX_FILE override `-C root` (set inside a
    # git hook, or exported by a review runner): without them removed the check
    # can answer about another repository or index -- a false OK (Codex R1-1).
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    try:
        top = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--show-toplevel"],
            capture_output=True, timeout=GIT_TIMEOUT_SECONDS, env=env,
        )
        # Only git's line terminator goes: trailing whitespace can be part of a
        # (POSIX) path (Codex R2-1).
        top_dir = top.stdout.decode("utf-8", errors="replace")
        top_dir = top_dir.removesuffix("\n").removesuffix("\r")
        if top.returncode != 0 or not top_dir:
            return [("ATTENTION", f"{unknown} (git rev-parse exit {top.returncode})")]
        if not os.path.samefile(top_dir, root):
            return [("ATTENTION", f"{unknown} (root is not the top of its git work tree)")]
        listed = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z", "--", CLAUDE_RULES_DIR],
            capture_output=True, timeout=GIT_TIMEOUT_SECONDS, env=env,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return [("ATTENTION", f"{unknown} ({type(exc).__name__})")]
    if listed.returncode != 0:
        return [("ATTENTION", f"{unknown} (git ls-files exit {listed.returncode})")]
    tracked = {
        os.path.normcase(p)
        for p in listed.stdout.decode("utf-8", errors="replace").split("\0") if p
    }
    untracked = [
        p for p in rules
        if os.path.normcase(f"{CLAUDE_RULES_DIR}/{p.name}") not in tracked
    ]
    if not untracked:
        return [("OK", f"{CLAUDE_RULES_DIR}: {len(rules)} of {len(rules)} rules files "
                       "tracked by git")]
    return [(
        "ATTENTION",
        f"{CLAUDE_RULES_DIR}/{_printable_ascii(p.name)}: not tracked by git -- "
        "every other clone and worktree lacks it",
    ) for p in untracked]


def _rules_files(root: Path) -> list[Path]:
    """The top-level .claude/rules/*.md FILES under root, sorted (none -> [])."""
    rules_dir = root / CLAUDE_RULES_DIR
    if not rules_dir.is_dir():
        return []
    return sorted(p for p in rules_dir.glob("*.md") if p.is_file())


def _dir_size_bytes(path: Path) -> int:
    """Total byte size of path, recursing via stdlib os.walk (NO du subprocess
    -- Windows-safe). Returns 0 for a missing/non-directory path (never
    raises). A per-entry stat() failure (permission error, broken symlink,
    a file removed mid-walk) is skipped, not fatal -- the probe stays
    defensive per the report-never-raise contract.
    """
    if not path.is_dir():
        return 0
    total = 0
    for dirpath, _dirnames, filenames in os.walk(path):
        for name in filenames:
            try:
                total += (Path(dirpath) / name).stat().st_size
            except OSError:
                continue
    return total


def _research_size_checks(root: Path) -> list[tuple[str, str]]:
    """Report rows (level, line) for the research-output size ceilings.

    Pure + testable (root explicit). Each target is ALWAYS reported as an
    INFO-or-ATTENTION line naming its measured size; ATTENTION fires only
    when the measured size STRICTLY exceeds its v1 ceiling (a forward
    regrowth guard -- quiet at the current ~MB-scale baseline). A missing
    directory reports 0.0 MB, never raises (bounded to the two named dirs
    only -- never the whole repo / reference/ / .git / .worktrees).
    """
    rows: list[tuple[str, str]] = []
    for rel, max_mb in RESEARCH_SIZE_TARGETS_MB_MAX:
        size_mb = _dir_size_bytes(root / rel) / 1_048_576
        level = "ATTENTION" if size_mb > max_mb else "OK"
        rows.append((level, f"{rel}/: {size_mb:.1f} MB (max {max_mb} MB)"))
    return rows


def _printable_ascii(text: str) -> str:
    """Printable-ASCII form of arbitrary text (a file name): every other
    character, control characters included, becomes "?", so one report row
    stays one ASCII line."""
    return "".join(c if " " <= c <= "~" else "?" for c in text)


def _state_pointer_checks(root: Path) -> list[tuple[str, str]]:
    """Report rows (level, line) for each docs/*-state.md against the cap.

    Pure + testable (root explicit). One row per state file, in name order;
    ATTENTION only when the character count (as _chars counts, not bytes)
    STRICTLY exceeds STATE_POINTER_CHARS_MAX. No docs/ dir or no state file
    -> an empty list. The dated orchestrator-handoff-*.md files do not end in
    -state.md, so the glob does not match them.
    """
    docs_dir = root / "docs"
    if not docs_dir.is_dir():
        return []
    rows: list[tuple[str, str]] = []
    for path in sorted(docs_dir.glob("*-state.md")):
        if not path.is_file():
            continue
        n = _chars(path)
        name = _printable_ascii(path.name)
        level = "ATTENTION" if n > STATE_POINTER_CHARS_MAX else "OK"
        rows.append((
            level,
            f"docs/{name}: {n:,} chars (max {STATE_POINTER_CHARS_MAX:,})",
        ))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="repo root (default: cwd)")
    parser.add_argument(
        "--memory-dir",
        default=str(
            Path.home()
            / ".claude/projects/c--Users-rwsmy-swing-trading/memory"
        ),
        help="auto-memory dir (skipped with INFO if missing)",
    )
    args = parser.parse_args()
    root = Path(args.root)
    now = datetime.now()
    attention: list[str] = []

    def report(level: str, line: str) -> None:
        print(f"[{level}] {line}")
        if level == "ATTENTION":
            attention.append(line)

    print(f"harness probe v1 -- {now:%Y-%m-%d %H:%M} -- root={root.resolve()}")
    print("-" * 72)

    # CLAUDE.md weight + Gotchas section -- pure helper, root-explicit.
    for level, line in _claude_md_checks(root):
        report(level, line)

    # Every rules file on disk is tracked by git (L-CHARC-R0) -- pure helper.
    for level, line in _rules_tracking_checks(root):
        report(level, line)

    # Live charter / context docs -- pure helper, the per-document caps.
    for level, line in _context_doc_checks(root):
        report(level, line)

    # State pointers (docs/*-state.md) -- pure helper, the 20,000-char cap.
    for level, line in _state_pointer_checks(root):
        report(level, line)

    # docs/ corpus
    docs_dir = root / "docs"
    md_files = sorted(docs_dir.glob("*.md")) if docs_dir.is_dir() else []
    briefs = [p for p in md_files if "brief" in p.name.lower()]
    total_mb = sum(p.stat().st_size for p in md_files) / 1_048_576
    level = "ATTENTION" if len(md_files) > DOCS_MD_COUNT_MAX else "OK"
    report(
        level,
        f"docs/*.md corpus: {len(md_files)} files ({len(briefs)} brief-named, "
        f"{total_mb:.1f} MB; max {DOCS_MD_COUNT_MAX} files)",
    )

    # Root session artifacts
    artifacts = [p for g in SESSION_ARTIFACT_GLOBS for p in root.glob(g)]
    stale_cutoff = now - timedelta(days=SESSION_ARTIFACT_AGE_DAYS_MAX)
    stale = [
        p for p in artifacts
        if datetime.fromtimestamp(p.stat().st_mtime) < stale_cutoff
    ]
    if stale:
        names = ", ".join(p.name for p in stale[:5])
        report(
            "ATTENTION",
            f"root session artifacts: {len(stale)} older than "
            f"{SESSION_ARTIFACT_AGE_DAYS_MAX}d of {len(artifacts)} total ({names})",
        )
    else:
        report("OK", f"root session artifacts: {len(artifacts)}, none stale")

    # exports/ dated dirs (register item D3 -- count only, no threshold)
    exports_dir = root / "exports"
    if exports_dir.is_dir():
        dated = [p for p in exports_dir.iterdir() if p.is_dir() and p.name != "research"]
        research_dir = exports_dir / "research"
        research = (
            [p for p in research_dir.iterdir() if p.is_dir()]
            if research_dir.is_dir()
            else []
        )
        report("INFO", f"exports/ dated dirs: {len(dated)} (+{len(research)} research) -- D3")
    else:
        report("INFO", "exports/: missing (skipped)")

    # Auto-memory dir
    memory_dir = Path(args.memory_dir)
    if memory_dir.is_dir():
        mem_files = [p for p in memory_dir.iterdir() if p.is_file()]
        level = "ATTENTION" if len(mem_files) > MEMORY_FILE_COUNT_MAX else "OK"
        report(level, f"memory dir: {len(mem_files)} files (max {MEMORY_FILE_COUNT_MAX})")
    else:
        report("INFO", f"memory dir not found at {memory_dir} (skipped)")

    # Comms mailbox (Stage 1) -- pure helper, UTC clock for the stamp ages.
    for level, line in _scan_comms(root / "comms", datetime.now(UTC)):
        report(level, line)

    # Research-output size ceilings (D18/H2) -- pure helper, forward regrowth guard.
    for level, line in _research_size_checks(root):
        report(level, line)

    print("-" * 72)
    if attention:
        print(f"ATTENTION items: {len(attention)} -- phase-boundary action required")
        return 1
    print("all checks within thresholds")
    return 0


if __name__ == "__main__":
    sys.exit(main())
