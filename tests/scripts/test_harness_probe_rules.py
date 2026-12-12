"""Tests for the boot-weight rider's probe changes (scripts/harness_probe.py).

The rider (docs/phase22-rider-boot-weight-commissioning-brief.md section 3.3 item 6,
2026-12-12) moved the root CLAUDE.md's code gotchas into path-scoped rules files under
.claude/rules/. The probe follows the text:
- CLAUDE_MD_TOTAL_CHARS_MAX 100,000 -> 40,000 (the root after the move);
- the Gotchas checks read the root's remaining section PLUS every .claude/rules/*.md,
  a row per file and the over-700 bullet count across all of them, so the standing
  compression list does not vanish with the move;
- ATTENTION for a rules file with no `paths:` frontmatter (it would load at launch for
  every session and silently undo the move);
- a per-document cap: docs/orchestrator-context.md at 65,000 (60,000 until L-CHARC-P1A
  moved it to the measurement), the other charters at 120,000 (package 1 of the rider);
- fix set (b): the two use-time docs package 1 created are measured, with their own caps
  (docs/review-disciplines.md 30,000, L-CHARC-P1 cond 4; docs/retention-discipline.md
  15,000, L-CHARC-P1D cond 3), and each rules file's row reports WHOLE-file chars
  (frontmatter included -- a rules file loads whole) with ATTENTION over 15,000
  (L-CHARC-P2: the load meter; the 55,000 bullet-sum row stays the growth meter).

Every test builds a synthetic root under tmp_path; none reads the live repo, so the live
docs being over a cap (orchestrator-context.md is, until package 1 lands) fails no test.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts" / "harness_probe.py"
_spec = importlib.util.spec_from_file_location("harness_probe", _MODULE_PATH)
harness_probe = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(harness_probe)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _rows_starting(rows, prefix):
    return [r for r in rows if r[1].startswith(prefix)]


# ============================================================================
# (a) the root total cap is 40,000 (boundary pair).
# ============================================================================


def test_total_cap_is_40000():
    assert harness_probe.CLAUDE_MD_TOTAL_CHARS_MAX == 40_000


def test_root_of_40001_chars_fires_attention(tmp_path):
    _write(tmp_path / "CLAUDE.md", "x" * 40_001)
    rows = _rows_starting(harness_probe._claude_md_checks(tmp_path), "CLAUDE.md total chars")
    assert rows == [("ATTENTION", "CLAUDE.md total chars: 40,001 (max 40,000)")]


def test_root_of_40000_chars_is_ok(tmp_path):
    _write(tmp_path / "CLAUDE.md", "x" * 40_000)
    rows = _rows_starting(harness_probe._claude_md_checks(tmp_path), "CLAUDE.md total chars")
    assert rows == [("OK", "CLAUDE.md total chars: 40,000 (max 40,000)")]


# ============================================================================
# (b) the Gotchas checks read the root section PLUS every .claude/rules/*.md.
# ============================================================================

RULES = Path(".claude") / "rules"


def _root_with_gotchas(root: Path, bullets: list[str]) -> None:
    _write(root / "CLAUDE.md", "\n".join(
        ["# t", "", "state", "## Gotchas", *bullets, "## Next", "after"]) + "\n")


def _rule(root: Path, name: str, bullets: list[str], *, paths: bool = True) -> str:
    head = ["---", "paths:", '  - "swing/web/**"', "---", ""] if paths else []
    text = "\n".join([*head, f"# {name}", "", *bullets]) + "\n"
    _write(root / RULES / name, text)
    return text


def test_a_row_per_rules_file_and_the_over_700_count_spans_all_files(tmp_path):
    _root_with_gotchas(tmp_path, ["- a root bullet"])
    _rule(tmp_path, "a.md", ["- short"])
    long_bullet = "- " + "y" * 699  # 701 chars
    _rule(tmp_path, "b.md", ["- short too", long_bullet])
    rows = harness_probe._claude_md_checks(tmp_path)
    a = _rows_starting(rows, ".claude/rules/a.md")
    b = _rows_starting(rows, ".claude/rules/b.md")
    assert len(a) == 1 and "1 bullets, over 700: 0" in a[0][1]
    assert len(b) == 1 and "2 bullets, over 700: 1" in b[0][1]
    bullets = _rows_starting(rows, "CLAUDE.md Gotchas bullets")
    assert bullets == [(
        "ATTENTION",
        "CLAUDE.md Gotchas bullets: 4, over 700: 1 (CLAUDE.md section + 2 rules files)",
    )]
    # The over-cap bullet that lives in a RULES file is still named in the top five.
    assert any(line.startswith("701 ") for level, line in rows if level == "INFO")


def test_without_rules_files_the_bullet_row_is_unchanged(tmp_path):
    _root_with_gotchas(tmp_path, ["- a root bullet"])
    rows = harness_probe._claude_md_checks(tmp_path)
    assert _rows_starting(rows, "CLAUDE.md Gotchas bullets") == [
        ("OK", "CLAUDE.md Gotchas bullets: 1, over 700: 0")]
    assert not _rows_starting(rows, ".claude/rules/")
    assert not _rows_starting(rows, "Gotchas bullet chars")


def test_frontmatter_list_items_are_not_counted_as_bullets(tmp_path):
    _root_with_gotchas(tmp_path, [])
    _rule(tmp_path, "a.md", ["- the only bullet"])
    rows = harness_probe._claude_md_checks(tmp_path)
    assert "1 bullets" in _rows_starting(rows, ".claude/rules/a.md")[0][1]


def _total_row(rows):
    got = _rows_starting(rows, "Gotchas bullet chars")
    assert len(got) == 1
    return got[0]


def test_gotchas_bullet_chars_span_root_and_rules_boundary_pair(tmp_path):
    """The 55,000 cap measures the gotcha TEXT (every bullet line, root + rules), not
    the move's own overhead (frontmatter, headings, the root's index table): moving the
    text verbatim must not by itself fire the cap. Measured on the move's head: the
    base section was 54,752 chars; section + whole rules files read 63,144, bullets alone
    stay under the base."""
    _root_with_gotchas(tmp_path, ["- " + "a" * 8])  # a 10-char root bullet
    _rule(tmp_path, "a.md", ["- " + "b" * 54_988])  # 54,990 chars + frontmatter/heading
    level, line = _total_row(harness_probe._claude_md_checks(tmp_path))
    assert (level, line) == (
        "OK", "Gotchas bullet chars (CLAUDE.md section + 1 rules files): 55,000 (max 55,000)")
    _rule(tmp_path, "a.md", ["- " + "b" * 54_989])
    level, line = _total_row(harness_probe._claude_md_checks(tmp_path))
    assert level == "ATTENTION" and "55,001" in line


def test_rules_overhead_alone_does_not_fire_the_cap(tmp_path):
    _root_with_gotchas(tmp_path, ["- short"])
    _rule(tmp_path, "a.md", ["prose " * 10_000, "- one"])  # 60,000 chars of non-bullet
    level, _line = _total_row(harness_probe._claude_md_checks(tmp_path))
    assert level == "OK"


def test_rules_files_are_read_even_when_the_root_has_no_gotchas_header(tmp_path):
    _write(tmp_path / "CLAUDE.md", "# t\n\nstate\n## Other\n")
    _rule(tmp_path, "a.md", ["- one"])
    rows = harness_probe._claude_md_checks(tmp_path)
    assert any("section not found" in line.lower() for level, line in rows if level == "INFO")
    assert len(_rows_starting(rows, ".claude/rules/a.md")) == 1
    assert _rows_starting(rows, "CLAUDE.md Gotchas bullets")[0][1].startswith(
        "CLAUDE.md Gotchas bullets: 1, over 700: 0")


def test_only_top_level_md_files_are_rules(tmp_path):
    _root_with_gotchas(tmp_path, [])
    _rule(tmp_path, "a.md", ["- one"])
    _write(tmp_path / RULES / "notes.txt", "- not a rules file\n")
    (tmp_path / RULES / "dir.md").mkdir()
    rows = harness_probe._claude_md_checks(tmp_path)
    assert [r[1].split(":")[0] for r in _rows_starting(rows, ".claude/rules/")] == [
        ".claude/rules/a.md"]


def test_rules_rows_are_ascii(tmp_path):
    _root_with_gotchas(tmp_path, [])
    _rule(tmp_path, "\u00e9t\u00e9.md", ["- \u2014 " + "x" * 800])
    for _level, line in harness_probe._claude_md_checks(tmp_path):
        line.encode("ascii")


# ============================================================================
# (c) a rules file with no `paths:` frontmatter fires ATTENTION: without it the
#     file loads at launch for EVERY session, silently undoing the move.
# ============================================================================


def _no_paths_rows(root: Path):
    return [r for r in harness_probe._claude_md_checks(root) if "no paths:" in r[1]]


def test_rules_file_without_frontmatter_fires_attention(tmp_path):
    _root_with_gotchas(tmp_path, [])
    _rule(tmp_path, "bare.md", ["- one"], paths=False)
    assert _no_paths_rows(tmp_path) == [(
        "ATTENTION",
        ".claude/rules/bare.md: no paths: frontmatter -- it loads at launch for every session",
    )]


def test_frontmatter_without_a_paths_key_fires_attention(tmp_path):
    _root_with_gotchas(tmp_path, [])
    _write(tmp_path / RULES / "a.md", "---\ndescription: x\n---\n\n- one\n")
    assert [r[0] for r in _no_paths_rows(tmp_path)] == ["ATTENTION"]


def test_empty_paths_fire_attention(tmp_path):
    _root_with_gotchas(tmp_path, [])
    _write(tmp_path / RULES / "a.md", "---\npaths:\n---\n\n- one\n")
    _write(tmp_path / RULES / "b.md", "---\npaths: []\n---\n\n- one\n")
    assert len(_no_paths_rows(tmp_path)) == 2


def test_paths_only_in_the_body_fires_attention(tmp_path):
    _root_with_gotchas(tmp_path, [])
    _write(tmp_path / RULES / "a.md", "# a\n\npaths:\n  - \"swing/**\"\n")
    assert len(_no_paths_rows(tmp_path)) == 1


def test_list_and_inline_paths_are_ok(tmp_path):
    _root_with_gotchas(tmp_path, [])
    _rule(tmp_path, "list.md", ["- one"])
    _write(tmp_path / RULES / "inline.md", '---\npaths: ["swing/web/**"]\n---\n\n- one\n')
    # Bytes, so the CRLF is exactly what a Windows checkout holds (write_text would
    # translate each "\n" again on Windows).
    (tmp_path / RULES / "crlf.md").write_bytes(
        b'---\r\npaths:\r\n  - "tests/**"\r\n---\r\n\r\n- one\r\n')
    assert _no_paths_rows(tmp_path) == []


def test_every_committed_rules_file_has_paths():
    """The live tree: the rules files this rider committed all carry paths:."""
    repo = Path(__file__).resolve().parents[2]
    assert harness_probe._rules_files(repo)
    assert _no_paths_rows(repo) == []


# ============================================================================
# (d) a per-document cap: docs/orchestrator-context.md at 65,000 (package 1 of the
#     rider set 60,000; L-CHARC-P1A moved it to 65,000, the measurement); the other
#     charters stay at 120,000. Synthetic roots only; no test reads the live doc.
# ============================================================================


def _doc_row(root: Path, rel: str):
    rows = [r for r in harness_probe._context_doc_checks(root) if r[1].startswith(rel + ":")]
    assert len(rows) == 1, rows
    return rows[0]


def test_orchestrator_context_cap_is_65000_boundary_pair(tmp_path):
    rel = "docs/orchestrator-context.md"
    _write(tmp_path / rel, "o" * 65_000)
    assert _doc_row(tmp_path, rel) == ("OK", f"{rel}: 65,000 chars (max 65,000)")
    _write(tmp_path / rel, "o" * 65_001)
    assert _doc_row(tmp_path, rel) == ("ATTENTION", f"{rel}: 65,001 chars (max 65,000)")


def test_other_charters_keep_the_120000_cap(tmp_path):
    others = [rel for rel in harness_probe.CONTEXT_DOCS
              if rel not in harness_probe.CONTEXT_DOC_CHARS_MAX_BY_DOC]
    assert others == [
        "docs/research-director-context.md",
        "docs/tool-director-context.md",
        "docs/research-director-watch-standard.md",
        "docs/harness-architecture.md",
    ]
    for rel in others:
        _write(tmp_path / rel, "c" * 60_001)
        assert _doc_row(tmp_path, rel) == ("OK", f"{rel}: 60,001 chars (max 120,000)")
        _write(tmp_path / rel, "c" * 120_001)
        assert _doc_row(tmp_path, rel)[0] == "ATTENTION"


def test_a_missing_context_doc_is_info_skipped(tmp_path):
    rel = "docs/orchestrator-context.md"
    assert _doc_row(tmp_path, rel) == ("INFO", f"{rel}: missing (skipped)")


def test_main_reports_the_per_document_cap(tmp_path, monkeypatch, capsys):
    import sys
    _write(tmp_path / "CLAUDE.md", "# t\n\nline2\nline3\n")
    _write(tmp_path / "docs" / "orchestrator-context.md", "o" * 65_001)
    monkeypatch.setattr(sys, "argv", [
        "harness_probe.py", "--root", str(tmp_path),
        "--memory-dir", str(tmp_path / "no-such-memory-dir"),
    ])
    code = harness_probe.main()
    out = capsys.readouterr().out
    assert code == 1, out
    assert "[ATTENTION] docs/orchestrator-context.md: 65,001 chars (max 65,000)" in out


# ============================================================================
# Codex R1 (Reviewer A, round 1): YAML comments in the frontmatter.
#   R1-1 Major: a comment as the paths value read as a non-empty value (false OK).
#   R1-2 Minor: a comment line inside the paths list ended the scan (false ATTENTION).
# ============================================================================


def _fm(root: Path, name: str, frontmatter: str) -> None:
    _write(root / RULES / name, f"---\n{frontmatter}\n---\n\n- one\n")


def test_a_comment_alone_is_not_a_paths_value(tmp_path):
    _root_with_gotchas(tmp_path, [])
    _fm(tmp_path, "a.md", "paths: # TODO restore scope")
    _fm(tmp_path, "b.md", "paths: [] # no scopes yet")
    _fm(tmp_path, "c.md", "paths:\n  - # nothing here")
    _fm(tmp_path, "d.md", "paths: ~")
    assert len(_no_paths_rows(tmp_path)) == 4


def test_comments_around_real_paths_are_ok(tmp_path):
    _root_with_gotchas(tmp_path, [])
    _fm(tmp_path, "a.md", 'paths:\n# scope explanation\n  - "tests/**"')
    _fm(tmp_path, "b.md", 'paths: ["swing/**"] # scoped')
    _fm(tmp_path, "c.md", 'paths:\n  - "swing/web/**"  # the web tree')
    _fm(tmp_path, "d.md", 'paths:\n\n  - "tests/**"')
    _fm(tmp_path, "e.md", 'paths:\n  - "swing/#odd/**"')  # a # inside quotes is not a comment
    assert _no_paths_rows(tmp_path) == []


# ============================================================================
# Codex R1-3 Minor: an indentless frontmatter list ("- x" at column 0, valid YAML)
# was counted as gotcha bullets. Bullets are counted in the BODY only.
# ============================================================================


def test_indentless_frontmatter_items_are_not_bullets(tmp_path):
    _root_with_gotchas(tmp_path, [])
    _fm(tmp_path, "a.md", 'paths:\n- "scripts/**"\n- "tests/**"')
    rows = harness_probe._claude_md_checks(tmp_path)
    assert "1 bullets" in _rows_starting(rows, ".claude/rules/a.md")[0][1]
    assert _no_paths_rows(tmp_path) == []
    # The root section has no bullets; the body's one bullet "- one" is 5 chars (the
    # frontmatter items would have added 14 + 12 under the whole-file scan).
    assert _total_row(rows)[1].endswith(": 5 (max 55,000)")


# ============================================================================
# Codex R2 (Reviewer A, round 2).
#   R2-1 Major: `paths:["x"]` (no space after the colon) is a YAML scalar, not a
#   paths key, yet read as scoped (false OK).
#   R2-2 Minor: an unreadable rules file aborted the whole probe.
# ============================================================================


def test_paths_key_needs_a_separator_after_the_colon(tmp_path):
    _root_with_gotchas(tmp_path, [])
    _fm(tmp_path, "a.md", 'paths:["scripts/**"]')
    _fm(tmp_path, "b.md", 'pathsx:\n  - "tests/**"')
    assert len(_no_paths_rows(tmp_path)) == 2
    _fm(tmp_path, "a.md", 'paths:\t["scripts/**"]')
    _fm(tmp_path, "b.md", 'paths: ["tests/**"]')
    assert _no_paths_rows(tmp_path) == []


def test_an_empty_flow_list_with_any_whitespace_is_no_paths(tmp_path):
    """Codex R3-1 Minor: `[\\t]` survived a spaces-only normalisation (false OK)."""
    _root_with_gotchas(tmp_path, [])
    _fm(tmp_path, "a.md", "paths: [\t]")
    _fm(tmp_path, "b.md", "paths: [ ]")
    assert len(_no_paths_rows(tmp_path)) == 2


def test_an_unreadable_rules_file_is_attention_and_the_probe_carries_on(tmp_path, monkeypatch):
    _root_with_gotchas(tmp_path, ["- a root bullet"])
    _rule(tmp_path, "a.md", ["- one"])
    _rule(tmp_path, "b.md", ["- two"])
    real = Path.read_text

    def flaky(self, *args, **kwargs):
        if self.name == "a.md":
            raise PermissionError("denied")
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", flaky)
    rows = harness_probe._claude_md_checks(tmp_path)
    assert ("ATTENTION", ".claude/rules/a.md: unreadable (PermissionError)") in rows
    assert len(_rows_starting(rows, ".claude/rules/b.md")) == 1
    assert _rows_starting(rows, "CLAUDE.md Gotchas bullets")[0][1].startswith(
        "CLAUDE.md Gotchas bullets: 2, over 700: 0")


# ============================================================================
# Fix set (a), L-CHARC-R0 F1: a .claude/rules/*.md file on disk that git does not
# track fires ATTENTION. .claude/rules was gitignored once; an untracked rules file
# exists in ONE checkout only and silently vanishes from every clone and worktree.
# ============================================================================


def _clean_git_env() -> dict[str, str]:
    """The environment minus every GIT_* variable: GIT_DIR, GIT_WORK_TREE and
    GIT_INDEX_FILE (set inside a git hook, or exported by a review runner) would
    otherwise redirect these tests' git writes to a real repository (Codex R1-1)."""
    import os
    return {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}


@pytest.fixture(autouse=True)
def _no_inherited_git_env(monkeypatch):
    """The probe's own git calls in every test here start from a clean env too."""
    import os
    for key in [k for k in os.environ if k.upper().startswith("GIT_")]:
        monkeypatch.delenv(key)


def _git(root: Path, *args: str) -> None:
    import subprocess
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
                   env=_clean_git_env())


def _git_root(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    _git(root, "init", "-q")
    return root


def test_an_untracked_rules_file_fires_attention(tmp_path):
    root = _git_root(tmp_path)
    _rule(root, "a.md", ["- one"])
    _rule(root, "b.md", ["- two"])
    _git(root, "add", "-f", ".claude/rules/a.md")
    rows = harness_probe._rules_tracking_checks(root)
    assert rows == [(
        "ATTENTION",
        ".claude/rules/b.md: not tracked by git -- every other clone and worktree lacks it",
    )]


def test_all_rules_files_tracked_is_one_ok_row(tmp_path):
    root = _git_root(tmp_path)
    _rule(root, "a.md", ["- one"])
    _rule(root, "b.md", ["- two"])
    _git(root, "add", "-f", ".claude/rules/a.md", ".claude/rules/b.md")
    assert harness_probe._rules_tracking_checks(root) == [
        ("OK", ".claude/rules: 2 of 2 rules files tracked by git")]


def test_no_rules_files_no_tracking_row(tmp_path):
    root = _git_root(tmp_path)
    assert harness_probe._rules_tracking_checks(root) == []


def test_a_root_that_is_not_a_git_work_tree_root_is_info(tmp_path):
    # Nested one level down so the root is never a work-tree top, whether or not
    # tmp_path itself happens to sit inside some repository.
    root = tmp_path / "not-a-repo"
    _rule(root, "a.md", ["- one"])
    assert harness_probe._rules_tracking_checks(root) == [(
        "INFO",
        ".claude/rules: git tracking not checked (root is not a git work-tree root)",
    )]


def test_a_subdirectory_of_a_repo_is_not_a_work_tree_root(tmp_path):
    _git_root(tmp_path)
    root = tmp_path / "sub"
    _rule(root, "a.md", ["- one"])
    _git(tmp_path, "add", "-f", "sub/.claude/rules/a.md")
    assert harness_probe._rules_tracking_checks(root)[0][0] == "INFO"


def test_git_unavailable_on_a_git_root_is_attention_never_a_crash(tmp_path, monkeypatch):
    """An unknown is not a pass: on a root that HAS .git, a git that cannot run
    fires ATTENTION (the counterfactual: without .git the same root is INFO)."""
    root = _git_root(tmp_path)
    _rule(root, "a.md", ["- one"])

    def no_git(*args, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(harness_probe.subprocess, "run", no_git)
    assert harness_probe._rules_tracking_checks(root) == [(
        "ATTENTION", ".claude/rules: git tracking unknown (FileNotFoundError)")]


def test_a_failing_git_on_a_git_root_is_attention(tmp_path):
    root = _git_root(tmp_path)
    _rule(root, "a.md", ["- one"])
    _write(root / ".git" / "HEAD", "not a ref\n")  # corrupt the repository
    rows = harness_probe._rules_tracking_checks(root)
    assert len(rows) == 1 and rows[0][0] == "ATTENTION", rows
    assert rows[0][1].startswith(".claude/rules: git tracking unknown (")


def test_every_live_rules_file_is_tracked():
    """The live tree: every rules file on disk is in git's index."""
    repo = Path(__file__).resolve().parents[2]
    rows = harness_probe._rules_tracking_checks(repo)
    n = len(harness_probe._rules_files(repo))
    assert rows == [("OK", f".claude/rules: {n} of {n} rules files tracked by git")]


def test_main_reports_an_untracked_rules_file(tmp_path, monkeypatch, capsys):
    import sys
    root = _git_root(tmp_path)
    _write(root / "CLAUDE.md", "# t\n\nline2\nline3\n")
    _rule(root, "a.md", ["- one"])
    monkeypatch.setattr(sys, "argv", [
        "harness_probe.py", "--root", str(root),
        "--memory-dir", str(root / "no-such-memory-dir"),
    ])
    code = harness_probe.main()
    out = capsys.readouterr().out
    assert code == 1, out
    assert ("[ATTENTION] .claude/rules/a.md: not tracked by git -- every other clone "
            "and worktree lacks it") in out
    _git(root, "add", "-f", ".claude/rules/a.md")
    code = harness_probe.main()
    out = capsys.readouterr().out
    assert code == 0, out
    assert "[OK] .claude/rules: 1 of 1 rules files tracked by git" in out


# ============================================================================
# Fix set (b): the two use-time docs package 1 created are measured context docs
# with their own caps, and a rules file's row is the LOAD meter (whole-file chars,
# ATTENTION over 15,000). The 55,000 bullet-sum row is unchanged (the growth meter).
# ============================================================================


def test_the_two_use_time_docs_are_measured_context_docs():
    assert "docs/review-disciplines.md" in harness_probe.CONTEXT_DOCS
    assert "docs/retention-discipline.md" in harness_probe.CONTEXT_DOCS
    assert harness_probe.CONTEXT_DOC_CHARS_MAX_BY_DOC == {
        "docs/orchestrator-context.md": 65_000,
        "docs/review-disciplines.md": 30_000,
        "docs/retention-discipline.md": 15_000,
    }


def test_review_disciplines_cap_is_30000_boundary_pair(tmp_path):
    rel = "docs/review-disciplines.md"
    _write(tmp_path / rel, "r" * 30_000)
    assert _doc_row(tmp_path, rel) == ("OK", f"{rel}: 30,000 chars (max 30,000)")
    _write(tmp_path / rel, "r" * 30_001)
    assert _doc_row(tmp_path, rel) == ("ATTENTION", f"{rel}: 30,001 chars (max 30,000)")


def test_retention_discipline_cap_is_15000_boundary_pair(tmp_path):
    rel = "docs/retention-discipline.md"
    _write(tmp_path / rel, "t" * 15_000)
    assert _doc_row(tmp_path, rel) == ("OK", f"{rel}: 15,000 chars (max 15,000)")
    _write(tmp_path / rel, "t" * 15_001)
    assert _doc_row(tmp_path, rel) == ("ATTENTION", f"{rel}: 15,001 chars (max 15,000)")


_FM = '---\npaths:\n  - "swing/web/**"\n---\n\n'


def _rule_of_chars(root: Path, name: str, total: int) -> None:
    """A rules file of exactly `total` chars, frontmatter included: the
    frontmatter, then one bullet padded to fill, then a newline."""
    pad = total - len(_FM) - len("- \n")
    _write(root / RULES / name, _FM + "- " + "z" * pad + "\n")


def _rules_row(root: Path, name: str):
    rows = _rows_starting(harness_probe._claude_md_checks(root), f".claude/rules/{name}:")
    assert len(rows) == 1, rows
    return rows[0]


def test_rules_file_whole_file_cap_is_15000_boundary_pair(tmp_path):
    _root_with_gotchas(tmp_path, [])
    _rule_of_chars(tmp_path, "a.md", 15_000)
    assert _rules_row(tmp_path, "a.md") == (
        "OK", ".claude/rules/a.md: 15,000 chars (max 15,000), 1 bullets, over 700: 1")
    _rule_of_chars(tmp_path, "a.md", 15_001)
    assert _rules_row(tmp_path, "a.md") == (
        "ATTENTION", ".claude/rules/a.md: 15,001 chars (max 15,000), 1 bullets, over 700: 1")


def test_rules_file_cap_counts_the_frontmatter(tmp_path):
    """The BODY alone is under 15,000; the whole file (a rules file loads whole) is
    over it, so the row fires."""
    _root_with_gotchas(tmp_path, [])
    _rule_of_chars(tmp_path, "a.md", 15_001)
    body = "".join(harness_probe._split_frontmatter(
        (tmp_path / RULES / "a.md").read_text(encoding="utf-8"))[1])
    assert len(body) < 15_000
    assert _rules_row(tmp_path, "a.md")[0] == "ATTENTION"


def test_the_bullet_sum_row_is_unchanged_by_the_load_meter(tmp_path):
    """Two questions, two rows: a rules file over 15,000 whole fires its own row; the
    55,000 bullet-sum row still measures bullet text and stays OK."""
    _root_with_gotchas(tmp_path, [])
    _rule_of_chars(tmp_path, "a.md", 15_001)
    level, line = _total_row(harness_probe._claude_md_checks(tmp_path))
    assert level == "OK" and line.endswith(f": {15_001 - len(_FM) - 1:,} (max 55,000)")


# ============================================================================
# Codex R1-1 Major: git's repository-selection variables (GIT_DIR, GIT_WORK_TREE,
# GIT_INDEX_FILE) override `git -C root`, so a probe run inside a git hook or under
# an exported GIT_DIR answered about ANOTHER repository or index (a false OK). The
# probe now runs git with every GIT_* variable removed.
# ============================================================================


def _decoy_with_a_md_staged(tmp_path: Path) -> Path:
    decoy = _git_root(tmp_path / "decoy")
    _rule(decoy, "a.md", ["- one"])
    _git(decoy, "add", "-f", ".claude/rules/a.md")
    return decoy


def test_an_inherited_git_dir_does_not_redirect_the_check(tmp_path, monkeypatch):
    root = _git_root(tmp_path / "root")
    _rule(root, "a.md", ["- one"])  # NOT tracked in root
    decoy = _decoy_with_a_md_staged(tmp_path)
    monkeypatch.setenv("GIT_DIR", str(decoy / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(decoy))
    assert harness_probe._rules_tracking_checks(root) == [(
        "ATTENTION",
        ".claude/rules/a.md: not tracked by git -- every other clone and worktree lacks it",
    )]


def test_an_inherited_git_index_file_does_not_give_a_false_ok(tmp_path, monkeypatch):
    root = _git_root(tmp_path / "root")
    _rule(root, "a.md", ["- one"])  # NOT tracked in root
    decoy = _decoy_with_a_md_staged(tmp_path)
    monkeypatch.setenv("GIT_INDEX_FILE", str(decoy / ".git" / "index"))
    assert harness_probe._rules_tracking_checks(root)[0][0] == "ATTENTION"


def test_a_top_level_path_with_trailing_whitespace_is_kept(tmp_path, monkeypatch):
    """Codex R2-1 Minor: only git's line terminator is removed from its answer, never
    trailing whitespace that is part of a (POSIX) path. Windows cannot create such a
    directory, so git and samefile are faked."""
    import subprocess
    _rule(tmp_path, "a.md", ["- one"])
    (tmp_path / ".git").mkdir()
    top = str(tmp_path) + " "

    def fake_run(cmd, **kwargs):
        out = (top + "\n").encode() if "rev-parse" in cmd else b".claude/rules/a.md\0"
        return subprocess.CompletedProcess(cmd, 0, out, b"")

    monkeypatch.setattr(harness_probe.subprocess, "run", fake_run)
    monkeypatch.setattr(harness_probe.os.path, "samefile", lambda a, b: a == top)
    assert harness_probe._rules_tracking_checks(tmp_path) == [
        ("OK", ".claude/rules: 1 of 1 rules files tracked by git")]
