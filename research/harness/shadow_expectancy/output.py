from __future__ import annotations

import csv
import io
import json
from pathlib import Path

RESULTS_HEADER = (
    "ticker", "detection_date", "run_id", "hypothesis", "bucket",
    "realistic_r", "favorable_r", "exit_reason", "open_at_horizon",
    "entry_bar_ambiguous", "entry_bar_weak_close",
)
PER_SESSION_HEADER = ("ticker", "hypothesis", "action", "qty", "price",
                      "price_favorable", "session")  # m3: both arms for terminal legs


def _assert_ascii(text: str) -> str:
    text.encode("ascii")  # spec section 8: ASCII-only (stricter than cp1252)
    return text


def _write_csv(header, rows, path: Path) -> None:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(header), lineterminator="\n",
                            extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    Path(path).write_text(_assert_ascii(buf.getvalue()), encoding="utf-8")


def write_results_csv(rows, path: Path) -> None:
    _write_csv(RESULTS_HEADER, rows, path)


def write_per_session_csv(rows, path: Path) -> None:
    _write_csv(PER_SESSION_HEADER, rows, path)


def write_summary_md(lines: list[str], path: Path) -> None:
    Path(path).write_text(_assert_ascii("\n".join(lines) + "\n"), encoding="utf-8")


def write_manifest_json(manifest: dict, path: Path) -> None:
    payload = dict(manifest)
    payload.setdefault("l2_lock_preserved", True)
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    Path(path).write_text(_assert_ascii(text), encoding="utf-8")


# --- Shadow arms (arc 1; plan section 7). ADDED only: the four nightly writers above are
# unchanged (lock 1). The arms files reuse _write_csv and _assert_ascii.
ARMS_RESULTS_HEADER = ("arm",) + RESULTS_HEADER + (
    "stop", "risk_per_share", "holding_sessions", "forward_sessions", "depth_bucket",
    "log_state", "mtm_r", "mtm_r_favorable", "closed_only_r", "closed_only_r_favorable",
    "entry_bar_stop_touched", "stopped_on_entry_bar", "latched_2r_session",
    "ma_existed_at_latch", "entry_bar_reached_1r", "entry_bar_latched_2r",
)
ARMS_PER_SESSION_HEADER = ("arm",) + PER_SESSION_HEADER
ARMS_PAIRED_HEADER = (
    "pair", "run_id", "ticker", "hypothesis", "forward_sessions", "depth_bucket", "log_state",
    "left_terminal", "right_terminal", "left_mtm_r", "right_mtm_r", "diff_mtm_r",
    "both_closed", "diff_closed_only_r",
)


def write_arms_results_csv(rows, path: Path) -> None:
    _write_csv(ARMS_RESULTS_HEADER, rows, path)


def write_arms_per_session_csv(rows, path: Path) -> None:
    _write_csv(ARMS_PER_SESSION_HEADER, rows, path)


def write_arms_paired_csv(rows, path: Path) -> None:
    _write_csv(ARMS_PAIRED_HEADER, rows, path)


def write_arms_summary_md(lines: list[str], path: Path) -> None:
    write_summary_md(lines, path)


def write_arms_manifest_json(manifest: dict, path: Path) -> None:
    write_manifest_json(manifest, path)
