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

import os
import time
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
    """The child's session is over; what follows is interpreter exit."""
    write_stamp("sessionfinish")


def read_stamps(path: Path) -> list[tuple[str, float]]:
    """Every stamp the child wrote, in file order; ``[]`` if none."""
    try:
        text = path.read_text(encoding="ascii")
    except FileNotFoundError:
        return []
    stamps = []
    for line in text.splitlines():
        label, _sep, value = line.partition("\t")
        stamps.append((label, float(value)))
    return stamps
