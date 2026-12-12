"""Tests for the state-pointer size cap in scripts/harness_probe.py.

Rule: docs/harness-architecture.md section 6, "THE STATE POINTER IS CAPPED AT
20,000 CHARS, MEASURED BY THE PROBE". Every docs/*-state.md is reported; ATTENTION
fires strictly over 20,000 CHARACTERS (not bytes). Exercises the pure
_state_pointer_checks() helper and main() over a tmp_path root -- never the
real repo tree.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts" / "harness_probe.py"
_spec = importlib.util.spec_from_file_location("harness_probe", _MODULE_PATH)
harness_probe = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(harness_probe)


def _write_chars(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))  # bytes: no newline translation


def test_cap_constant_is_20000():
    assert harness_probe.STATE_POINTER_CHARS_MAX == 20_000


def test_over_and_under_rows_in_name_order(tmp_path):
    _write_chars(tmp_path / "docs" / "b-state.md", "x" * 100)
    _write_chars(tmp_path / "docs" / "a-state.md", "x" * 20_001)
    rows = harness_probe._state_pointer_checks(tmp_path)
    assert rows == [
        ("ATTENTION", "docs/a-state.md: 20,001 chars (max 20,000)"),
        ("OK", "docs/b-state.md: 100 chars (max 20,000)"),
    ]


def test_boundary_pair(tmp_path):
    _write_chars(tmp_path / "docs" / "at-state.md", "x" * 20_000)
    _write_chars(tmp_path / "docs" / "over-state.md", "x" * 20_001)
    levels = {line.split(":")[0]: lvl
              for lvl, line in harness_probe._state_pointer_checks(tmp_path)}
    assert levels == {"docs/at-state.md": "OK", "docs/over-state.md": "ATTENTION"}


def test_counts_characters_not_bytes(tmp_path):
    text = "\u00e9" * 20_000  # 20,000 chars, 40,000 UTF-8 bytes
    _write_chars(tmp_path / "docs" / "e-state.md", text)
    assert len(text.encode("utf-8")) == 40_000
    rows = harness_probe._state_pointer_checks(tmp_path)
    assert rows == [("OK", "docs/e-state.md: 20,000 chars (max 20,000)")]


def test_no_docs_dir_is_empty(tmp_path):
    assert harness_probe._state_pointer_checks(tmp_path) == []


def test_handoff_and_other_docs_are_not_matched(tmp_path):
    _write_chars(
        tmp_path / "docs" / "orchestrator-handoff-2026-12-11-x.md", "x" * 25_000)
    _write_chars(tmp_path / "docs" / "notes.md", "x" * 25_000)
    assert harness_probe._state_pointer_checks(tmp_path) == []


@pytest.fixture
def quiet_root(tmp_path):
    """A root on which main() returns 0 with NO state file present."""
    (tmp_path / "CLAUDE.md").write_text("# t\n\nline2\nline3\n", encoding="utf-8")
    return tmp_path


def _run_main(root: Path, monkeypatch, capsys) -> tuple[int, str]:
    monkeypatch.setattr(sys, "argv", [
        "harness_probe.py", "--root", str(root),
        "--memory-dir", str(root / "no-such-memory-dir"),
    ])
    code = harness_probe.main()
    return code, capsys.readouterr().out


def test_main_baseline_root_exits_zero(quiet_root, monkeypatch, capsys):
    # Guards the discrimination below: nothing else on this root fires.
    code, out = _run_main(quiet_root, monkeypatch, capsys)
    assert code == 0, out
    assert "[ATTENTION]" not in out


def test_main_exit_code_discriminates_on_state_file(quiet_root, monkeypatch, capsys):
    _write_chars(quiet_root / "docs" / "zz-state.md", "x" * 20_000)
    code, out = _run_main(quiet_root, monkeypatch, capsys)
    assert code == 0, out
    assert "[OK] docs/zz-state.md: 20,000 chars (max 20,000)" in out

    _write_chars(quiet_root / "docs" / "zz-state.md", "x" * 20_001)
    code, out = _run_main(quiet_root, monkeypatch, capsys)
    assert code == 1, out
    assert "[ATTENTION] docs/zz-state.md: 20,001 chars (max 20,000)" in out


def test_directory_named_like_a_state_file_is_skipped(tmp_path):
    (tmp_path / "docs" / "archive-state.md").mkdir(parents=True)
    _write_chars(tmp_path / "docs" / "real-state.md", "x" * 10)
    rows = harness_probe._state_pointer_checks(tmp_path)
    assert rows == [("OK", "docs/real-state.md: 10 chars (max 20,000)")]


def test_non_ascii_filename_row_is_ascii_safe(tmp_path):
    _write_chars(tmp_path / "docs" / "\u00e9-state.md", "x" * 10)
    rows = harness_probe._state_pointer_checks(tmp_path)
    assert len(rows) == 1
    rows[0][1].encode("ascii")  # must not raise


def test_printable_ascii_replaces_control_and_non_ascii_characters():
    raw = "a\nb\tc\x1b\u00e9-state.md"
    assert harness_probe._printable_ascii(raw) == "a?b?c??-state.md"
    assert harness_probe._printable_ascii("rd-state.md") == "rd-state.md"
