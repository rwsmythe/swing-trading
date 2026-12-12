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
- a per-document cap: docs/orchestrator-context.md at 60,000, the other charters at
  120,000 (package 1 of the rider).

Every test builds a synthetic root under tmp_path; none reads the live repo, so the live
docs being over a cap (orchestrator-context.md is, until package 1 lands) fails no test.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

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
    assert not _rows_starting(rows, "Gotchas total chars")


def test_frontmatter_list_items_are_not_counted_as_bullets(tmp_path):
    _root_with_gotchas(tmp_path, [])
    _rule(tmp_path, "a.md", ["- the only bullet"])
    rows = harness_probe._claude_md_checks(tmp_path)
    assert "1 bullets" in _rows_starting(rows, ".claude/rules/a.md")[0][1]


def _total_row(rows):
    got = _rows_starting(rows, "Gotchas total chars")
    assert len(got) == 1
    return got[0]


def test_gotchas_total_chars_spans_root_section_and_rules_boundary_pair(tmp_path):
    # Root section is the header line alone: "## Gotchas" = 10 chars.
    _write(tmp_path / "CLAUDE.md", "# t\n\nstate\n## Gotchas\n## Next\n")
    _write(tmp_path / RULES / "a.md", "z" * 54_990)
    level, line = _total_row(harness_probe._claude_md_checks(tmp_path))
    assert (level, line) == (
        "OK", "Gotchas total chars (CLAUDE.md section + 1 rules files): 55,000 (max 55,000)")
    _write(tmp_path / RULES / "a.md", "z" * 54_991)
    level, line = _total_row(harness_probe._claude_md_checks(tmp_path))
    assert level == "ATTENTION" and "55,001" in line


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
