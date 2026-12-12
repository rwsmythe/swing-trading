"""Lock 1, instrument (A): the four nightly files are BYTE-equal to golden bytes taken at base code.

The goldens under golden/lock1/ were generated ONCE, at base code, before any production line of
the shadow-arms arc changed:
    sha: 6d5ee2b2 (worktree HEAD; research/harness/ identical to base 8eeed659, only docs changed)
    command (worktree root):
        python -m tests.research.shadow_expectancy.test_lock1_golden --write-goldens
which seeds the real_arms_rows fixture DB and runs run_harness, then copies the four files.

The ONE exclusion is the manifest's `started_iso_utc` line, removed by the named step
`_drop_started_iso_utc_line` (exactly one line, else it raises). The run directory name is
excluded by addressing the files by name inside it.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

import pytest

from research.harness.shadow_expectancy.run import run_harness
from tests.research.shadow_expectancy import real_arms_rows
from tests.research.shadow_expectancy.testkit import make_db

GOLDEN = Path(__file__).resolve().parent / "golden" / "lock1"
FILES = ("results.csv", "per_session.csv", "summary.md", "manifest.json")
_STARTED = re.compile(rb'  "started_iso_utc": "\d{8}T\d{6}Z",?(\r?\n)?')


def _drop_started_iso_utc_line(manifest_bytes: bytes) -> bytes:
    lines = manifest_bytes.splitlines(keepends=True)
    hits = [ln for ln in lines if _STARTED.fullmatch(ln)]
    if len(hits) != 1:
        raise ValueError(f"expected exactly 1 started_iso_utc line, found {len(hits)}")
    return b"".join(ln for ln in lines if not _STARTED.fullmatch(ln))


def _run_fixture(tmp_path: Path) -> dict[str, Path]:
    conn = make_db(tmp_path)
    real_arms_rows.seed(conn)
    conn.close()
    paths = run_harness(db_path=tmp_path / "t.db", output_dir=tmp_path / "out")
    return dict(zip(FILES, paths, strict=True))


def _comparable(name: str, data: bytes) -> bytes:
    return _drop_started_iso_utc_line(data) if name == "manifest.json" else data


def test_lock1_golden_bytes_equal(tmp_path):
    produced = _run_fixture(tmp_path)
    for name in FILES:
        got = _comparable(name, produced[name].read_bytes())
        want = _comparable(name, (GOLDEN / name).read_bytes())
        assert got == want, f"lock 1: {name} differs from the base-code golden bytes"


def test_drop_started_iso_utc_line_removes_exactly_one_line():
    one = b'{\n  "source": "pipeline",\n  "started_iso_utc": "20261212T000000Z",\n}\n'
    assert _drop_started_iso_utc_line(one) == b'{\n  "source": "pipeline",\n}\n'
    crlf = one.replace(b"\n", b"\r\n")
    assert _drop_started_iso_utc_line(crlf) == b'{\r\n  "source": "pipeline",\r\n}\r\n'
    with pytest.raises(ValueError):
        _drop_started_iso_utc_line(b'{\n  "source": "pipeline"\n}\n')
    with pytest.raises(ValueError):
        _drop_started_iso_utc_line(one + b'  "started_iso_utc": "20261212T000001Z"\n')


# Arm A per fixture signal: (exit_reason, holding_sessions, realistic_r as results.csv prints it).
# exit/holding: plan section 4's prototype A column; GTLB and TLYS holdings from the extractor's
# production run (the prototype names none). realistic_r: the live nightly results.csv
# (exports/research/shadow-expectancy-20261212T033411Z). ARMK is A-degenerate (no results row).
_ARM_A = {
    "GTX": ("initial_stop", 5, "-1.0000"), "WULF": ("initial_stop", 1, "-1.0000"),
    "TNA": ("initial_stop", 3, "-1.0000"), "UNIT": ("initial_stop", 4, "-1.0000"),
    "DINO": ("initial_stop", 1, "-1.0000"), "TVTX": ("ma_close_below", 12, "7.8397"),
    "LTH": ("ma_close_below", 25, "5.2849"), "TLYS": ("initial_stop", 11, "-1.0000"),
    "CXW": ("ma_close_below", 32, "0.1411"), "GTLB": ("initial_stop", 7, "-1.0000"),
}


def _holding_from_exit_session(rec, exit_session: str) -> int:
    bars = rec["bars"]
    entry_idx = next(i for i, b in enumerate(bars) if b[2] >= rec["pivot"])
    forward_sessions = [b[0] for b in bars[entry_idx + 1:]]
    return forward_sessions.index(exit_session) + 1


def test_real_rows_reproduce_nightly_arm_a(tmp_path):
    produced = _run_fixture(tmp_path)
    with produced["results.csv"].open(encoding="utf-8", newline="") as fh:
        rows = {r["ticker"]: r for r in csv.DictReader(fh)}
    with produced["per_session.csv"].open(encoding="utf-8", newline="") as fh:
        exits = {r["ticker"]: r["session"] for r in csv.DictReader(fh)
                 if r["action"] in ("exit", "mtm")}
    assert set(rows) == set(_ARM_A)
    for ticker, (exit_reason, holding, realistic) in _ARM_A.items():
        row = rows[ticker]
        assert row["hypothesis"] == "Broad-watch baseline"
        assert row["exit_reason"] == exit_reason, ticker
        assert row["realistic_r"] == realistic, ticker
        rec = real_arms_rows.record(ticker)
        assert _holding_from_exit_session(rec, exits[ticker]) == holding, ticker
    manifest = json.loads(produced["manifest.json"].read_text(encoding="utf-8"))
    excluded = manifest["funnel"]["per_hypothesis"]["Broad-watch baseline"]["excluded"]
    assert excluded == {"degenerate_risk": 1}   # ARMK


def _write_goldens() -> None:   # the one-time generator named in the module docstring
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        produced = _run_fixture(Path(td))
        GOLDEN.mkdir(parents=True, exist_ok=True)
        for name in FILES:
            (GOLDEN / name).write_bytes(produced[name].read_bytes())
    print(f"wrote {len(FILES)} golden files to {GOLDEN}")


if __name__ == "__main__" and "--write-goldens" in sys.argv:
    _write_goldens()
