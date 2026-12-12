"""The boot-weight rider, package 2 (2026-12-12): the root CLAUDE.md's code gotchas moved
verbatim into path-scoped rules files under .claude/rules/.

Two facts this module pins, both found at round 0 of the rider:
- F1: `.claude/*` is gitignored with whitelists for agents/ and settings.json only, so a
  rules file was IGNORED and no worktree cut from main would ever carry one. The
  whitelist must cover .claude/rules/*.md, and must not open the rest of .claude/
  (settings.local.json can hold secrets).
- The root index is a hand-maintained list of the rules files, so it gets a closure
  check: every rules file on disk is named in the root's `## Gotchas` index.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
RULES_DIR = REPO_ROOT / ".claude" / "rules"


def _rules_files() -> list[Path]:
    return sorted(RULES_DIR.glob("*.md"))


def _check_ignore(rel: str) -> int:
    """`git check-ignore --no-index` exit code: 0 ignored, 1 not ignored.

    --no-index so a TRACKED rules file is still judged by the patterns (a tracked file is
    otherwise reported not-ignored whatever .gitignore says, which would make the test
    vacuous the moment the files are committed)."""
    return subprocess.run(
        ["git", "check-ignore", "-q", "--no-index", rel],
        cwd=REPO_ROOT, capture_output=True,
    ).returncode


def test_rules_files_exist():
    assert _rules_files(), "no .claude/rules/*.md files"


def test_rules_files_are_not_gitignored():
    names = [f".claude/rules/{p.name}" for p in _rules_files()]
    names.append(".claude/rules/a-future-rules-file.md")  # an untracked, unborn name
    for rel in names:
        assert _check_ignore(rel) == 1, f"{rel} is gitignored"


def test_the_whitelist_does_not_open_the_rest_of_claude_dir():
    # settings.local.json is per-user and can hold secrets; it must stay ignored.
    assert _check_ignore(".claude/settings.local.json") == 0
    assert _check_ignore(".claude/rules/scratch.txt") == 0


def test_root_gotchas_index_names_every_rules_file():
    text = (REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    section = text[text.index("\n## Gotchas\n"):]
    for p in _rules_files():
        assert f"`.claude/rules/{p.name}`" in section, p.name


# ----------------------------------------------------------------- the belt (3.3 item 4) --
# Round 0 measured that a piped Bash read (P5) and a Codex cell (P6) do NOT receive a
# path-scoped rule, so the protection is an instruction every reader carries: the same
# sentence in the root index, in every implementer cell definition, and (with the files
# NAMED, since Codex reads nothing implicitly) in the Codex lane's staged preamble.
BELT = (
    "Before editing or reviewing a file, Read the rules file that the `## Gotchas` index "
    "in `CLAUDE.md` lists for its tree; a cell does this for every path in its envelope "
    "before its first edit."
)
AGENTS_DIR = REPO_ROOT / ".claude" / "agents"
CODEX_PREAMBLE = AGENTS_DIR / "implementer-codex-sol-high.md"
RECIPE = REPO_ROOT / "docs" / "implementer-dispatch-recipe.md"


def _one_line(text: str) -> str:
    """Agent files wrap prose; compare with runs of whitespace collapsed."""
    return " ".join(text.split())


def test_root_carries_the_belt():
    assert BELT in (REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")


def test_every_implementer_cell_definition_carries_the_belt():
    cells = sorted(AGENTS_DIR.glob("implementer-*.md"))
    assert len(cells) >= 6
    for p in cells:
        assert BELT in _one_line(p.read_text(encoding="utf-8")), p.name


def test_codex_preamble_names_every_rules_file():
    text = CODEX_PREAMBLE.read_text(encoding="utf-8")
    for p in _rules_files():
        assert f"`.claude/rules/{p.name}`" in text, p.name


def test_recipe_dispatch_section_and_review_prompt_list_name_the_rules_files():
    text = RECIPE.read_text(encoding="utf-8")
    sec0 = text[text.index("## 0. The shape of a dispatch"):text.index("## 1. Worktree")]
    assert "lists the rules files" in sec0 and ".claude/rules/" in sec0
    carry = text[text.index("**What the review PROMPT must carry"):
                 text.index("**THE PLAN-STAGE PROTOCOL")]
    assert ".claude/rules/" in carry and "Reviewer B" in carry
