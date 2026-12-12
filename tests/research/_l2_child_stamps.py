"""D87: wall-clock stamps for the 17-D.4 regression child run.

``tests/research/test_l2_lock_sys_modules_isolation_regression.py`` runs a
child pytest under a wall-clock budget. On D113's final head (2026-12-12) the
child's own tail read "3 passed in 72.51s" while the parent's ``communicate``
reached the 1000 s budget, so the time went OUTSIDE the child's session and
nothing said where. These stamps make the next timeout say it.

The child writes one ``<label>\\t<epoch seconds>`` line per stamp to the file
named by ``STAMPS_ENV``, appending and closing each time so a killed child
keeps every stamp it reached. Loaded in the child as ``-p`` plus the
interpreter-start call in the parent's boot code; a no-op when the variable is
unset. Wall-clock epoch time, because the parent compares it across processes.
"""
from __future__ import annotations

import math
import os
import time
from dataclasses import dataclass
from pathlib import Path

STAMPS_ENV = "SWING_L2_CHILD_STAMPS"

# In the order the child reaches them.
STAMP_LABELS = ("interpreter_start", "collection_start", "sessionfinish")


def write_stamp(label: str) -> None:
    """Append one stamp to the file ``STAMPS_ENV`` names; no-op if unset."""
    path = os.environ.get(STAMPS_ENV)
    if not path:
        return
    with open(path, "a", encoding="ascii") as fh:
        fh.write(f"{label}\t{time.time():.3f}\n")


def pytest_collection(session) -> None:
    """The child's first collection hook: start-up ends, collection begins."""
    write_stamp("collection_start")


def pytest_sessionfinish(session, exitstatus) -> None:
    """The child's ``pytest_sessionfinish`` hook ran. After it: the rest of
    pytest's shutdown (other sessionfinish hooks, terminal reporting,
    unconfigure), then interpreter exit."""
    write_stamp("sessionfinish")


@dataclass(frozen=True)
class StampRead:
    """``stamps``: every complete stamp, ``(label, epoch)``, in file order.
    ``incomplete``: every record that is not one (a write a killed child did
    not finish, or anything unparseable), raw, so a report can name it."""

    stamps: list[tuple[str, float]]
    incomplete: list[str]


def read_stamps(path: Path) -> StampRead:
    """Parse the stamps file. A stamp counts only as a whole record: a known
    label, a tab, a finite number, and the terminating newline. Never raises
    for content; an absent file reads as empty."""
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return StampRead([], [])
    *records, tail = data.decode("ascii", errors="replace").split("\n")
    stamps: list[tuple[str, float]] = []
    incomplete: list[str] = []
    for record in records:
        label, sep, value = record.partition("\t")
        try:
            epoch = float(value)
        except ValueError:
            epoch = math.nan
        if sep and label in STAMP_LABELS and math.isfinite(epoch):
            stamps.append((label, epoch))
        else:
            incomplete.append(record)
    if tail:                    # no terminating newline: an unfinished write
        incomplete.append(tail)
    return StampRead(stamps, incomplete)
