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
