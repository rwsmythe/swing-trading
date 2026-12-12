"""17-D.4 regression: research L2-LOCK sys.modules deletion must not leak.

Root cause (17-D.4): several research L2-LOCK tests prove the research module
graph never imports Schwab/yfinance by RAW-deleting modules from ``sys.modules``
(``del sys.modules[...]`` / ``sys.modules.pop(...)``) and re-importing. A raw
delete that is NOT restored re-creates ``swing.integrations.schwab.client`` (and
siblings) as a NEW module object on the next import elsewhere in the process,
giving its exception classes NEW identities. Any module that bound the OLD class
earlier -- e.g. ``swing.web.routes.schwab`` doing
``from swing.integrations.schwab.client import SchwabPipelineActiveError`` at
import time and later ``except SchwabPipelineActiveError`` -- then fails to catch
the freshly-raised exception (different class object), returning HTTP 500 instead
of the intended 409/400. Under ``pytest -n auto`` xdist places a research L2-LOCK
test before a web-route test on the same worker (without the collection-order
"resetter" that masks it in a single ``-n 0`` run), so the web-route tests fail
NON-DETERMINISTICALLY.

This guard runs the EXACT deterministic ordering that reproduces the bug, in a
child ``-n 0`` process:

  1. a web test that builds the app  -> imports ``swing.web.routes.schwab``,
     binding ``SchwabPipelineActiveError`` (the OLD class object);
  2. a research L2-LOCK test         -> deletes ``swing.integrations.schwab.client``
     from ``sys.modules``;
  3. the schwab-setup web victim     -> raises a freshly-imported
     ``SchwabPipelineActiveError``; the route's ``except`` must still catch it.

PRE-FIX this child run reds (the victim gets 500, not 409). POST-FIX the
``tests/research`` ``_restore_swing_sys_modules_identity`` autouse fixture restores the
deleted module's identity at the L2-LOCK test's teardown, so step 3 passes.
"""
from __future__ import annotations

import importlib
import os
import subprocess
import sys
import time
import types
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tests.research._l2_child_stamps import STAMP_LABELS, STAMPS_ENV, read_stamps
from tests.research._sys_modules_isolation import (
    _restore_swing_modules,
    _swing_module_snapshot,
)

# Repo root = three levels up from this file (tests/research/<this file>).
_REPO_ROOT = Path(__file__).resolve().parents[2]

# The child run's wall-clock budget (D87). CHARC's rule: at least five times
# the child's slowest measured wall. As measured:
#   quiet box, 3 runs each: 5.5-6.4 s (2026-10-19); 5.31-5.50 s (2026-12-12:
#     about 1.6 s start-up, 2.0 s collection, 0.5 s tests, 0.9 s exit);
#   the load harness (the full fast suite at -n 16 plus a 16-process CPU
#     saturator, 2026-10-19): 157.65 s, 182.03 s and 79.86 s;
#   three arcs' suites on the box (D113's final head, 2026-12-12): the child's
#     own tail read "3 passed in 72.51s" and the parent still reached this
#     budget. That time was spent OUTSIDE the child's session; the cause is
#     unknown and it was seen once.
# Budget 1000 s: five times the slowest child wall measured, 182.03 s, rounded
# up. The stamps (``_l2_child_stamps``) make the next timeout say where the
# time went: on TimeoutExpired the parent prints its own start, the child's
# interpreter start, its first collection hook and its sessionfinish, and
# names every stamp the child never wrote. Re-open condition: a measured child
# wall above budget/5 (200 s). A TimeoutExpired is still a failure, never a
# skip.
_CHILD_BUDGET_SECONDS = 1000

# The minimal deterministic 17-D.4 ordering (app-bind -> polluter -> victim).
_REPRO_NODES = (
    "tests/web/test_app_smoke.py::test_create_app_returns_fastapi",
    "tests/research/double_bottom_w_backtest/test_l2_lock.py"
    "::test_no_forbidden_imports_reach_d1_module_graph",
    "tests/web/test_routes/test_schwab_setup_route.py"
    "::test_post_with_pipeline_active_returns_409",
)

# The child's first statements: its interpreter-start stamp, then pytest as
# ``python -m pytest`` runs it (``console_main`` reads ``sys.argv[1:]``).
_CHILD_BOOT = (
    "from tests.research._l2_child_stamps import write_stamp\n"
    "write_stamp('interpreter_start')\n"
    "import sys\n"
    "import pytest\n"
    "sys.exit(pytest.console_main())\n"
)


def _stamp_report(parent_start: float, stamps_path: Path) -> str:
    """The parent's start and every child stamp, each with its offset from the
    parent's start; the stamps the child never wrote are named, and so is any
    record it did not finish. Never raises: it is built inside the timeout
    handler, whose message and tails must survive a bad stamps file."""
    def iso(epoch: float) -> str:
        return datetime.fromtimestamp(epoch, UTC).isoformat(timespec="milliseconds")

    lines = ["----- wall-clock stamps (UTC; +seconds from the parent's start) -----",
             f"parent_start       {iso(parent_start)}  +0.00"]
    try:
        read = read_stamps(stamps_path)
        for label, epoch in read.stamps:
            lines.append(f"{label:<18} {iso(epoch)}  +{epoch - parent_start:.2f}")
        for record in read.incomplete:
            lines.append(f"incomplete record: {record!r}")
        written = {label for label, _epoch in read.stamps}
        missing = [label for label in STAMP_LABELS if label not in written]
        lines.append("not written: " + (", ".join(missing) if missing else "(none)"))
    except Exception as exc:  # noqa: BLE001 -- the report must not hide the red
        lines.append(f"stamps unreadable: {type(exc).__name__}: {exc}")
    return "\n".join(lines) + "\n"


def _run_stamped_child(boot: str, args: tuple[str, ...], tmp_path: Path):
    """Run ``python -c boot *args`` from the repo root under
    ``_CHILD_BUDGET_SECONDS``, its stamps file in ``tmp_path``. Returns
    ``(proc, parent_start, stamps_path)``. A timeout is a ``pytest.fail``
    carrying the stamp report and the child's captured tails (still a red)."""
    stamps_path = tmp_path / "child-stamps.tsv"
    env = {**os.environ, STAMPS_ENV: str(stamps_path)}
    parent_start = time.time()
    try:
        proc = subprocess.run(
            [sys.executable, "-c", boot, *args],
            cwd=str(_REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=_CHILD_BUDGET_SECONDS,
            env=env,
        )
    except subprocess.TimeoutExpired as exc:
        out = (exc.stdout or b"")
        err = (exc.stderr or b"")
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        pytest.fail(
            f"17-D.4 regression child run timed out after {_CHILD_BUDGET_SECONDS}s "
            "(deadlock?).\n"
            + _stamp_report(parent_start, stamps_path)
            + "----- child stdout (tail) -----\n" + out[-3000:]
            + "\n----- child stderr (tail) -----\n" + err[-2000:]
        )
    return proc, parent_start, stamps_path


def test_research_l2lock_del_does_not_break_web_route_exception_identity(tmp_path):
    """The deterministic 17-D.4 polluter->victim ordering must pass.

    Non-vacuous: pre-fix (no sys.modules restoration around the L2-LOCK test)
    the child run reds with the victim returning 500 instead of 409; post-fix
    it passes. The child runs ``-n 0`` so the ordering is fixed and the bug is
    reproduced deterministically rather than chased under ``-n auto``.

    D87: the child writes wall-clock stamps (``_l2_child_stamps``); a timeout
    prints them, and a passing run asserts every one was written, so the
    instrument cannot rot unnoticed between timeouts.
    """
    proc, parent_start, stamps_path = _run_stamped_child(
        _CHILD_BOOT,
        (*_REPRO_NODES, "-n", "0", "-p", "no:cacheprovider",
         "-p", "tests.research._l2_child_stamps", "-q"),
        tmp_path,
    )
    assert proc.returncode == 0, (
        "17-D.4 regression: a research L2-LOCK sys.modules deletion leaked into "
        "the web schwab route's exception-class identity (victim returned 500 "
        "instead of 409). The tests/research sys.modules-restoration fixture is "
        "missing or ineffective.\n"
        "----- child stdout (tail) -----\n"
        + proc.stdout[-3000:]
        + "\n----- child stderr (tail) -----\n"
        + proc.stderr[-2000:]
    )
    read = read_stamps(stamps_path)
    assert ([label for label, _epoch in read.stamps], read.incomplete) == (
        list(STAMP_LABELS), []), (
        "D87: the child did not write its wall-clock stamps in order\n"
        + _stamp_report(parent_start, stamps_path)
    )


# A child that cannot finish: it writes its interpreter-start stamp, then
# sleeps. ``collection_start`` and ``sessionfinish`` can never be written,
# however the parent and the child are scheduled.
_HANGING_BOOT = (
    "import time\n"
    "from tests.research._l2_child_stamps import write_stamp\n"
    "write_stamp('interpreter_start')\n"
    "time.sleep(3600)\n"
)


def test_d87_a_timed_out_child_prints_its_stamps_and_stays_red(tmp_path, monkeypatch):
    """D87: the timeout branch, driven for real on a child that never
    finishes, under a 2.0 s budget. The red stays a red, and its message
    carries the parent's start, every stamp the child wrote, the stamps it
    never wrote and the child's tail sections (their CONTENT is not asserted
    here: on POSIX a timed-out ``run`` does not drain the pipes; the next
    test pins the forwarding). PRE (no stamps): the message held only the two
    tails."""
    monkeypatch.setattr(sys.modules[__name__], "_CHILD_BUDGET_SECONDS", 2.0)
    with pytest.raises(pytest.fail.Exception) as excinfo:
        _run_stamped_child(_HANGING_BOOT, (), tmp_path)
    msg = str(excinfo.value)
    assert "timed out after 2.0s" in msg
    assert "----- wall-clock stamps (UTC; +seconds from the parent's start) -----" in msg
    assert "parent_start " in msg
    read = read_stamps(tmp_path / "child-stamps.tsv")
    for label, _epoch in read.stamps:
        assert f"{label} " in msg, label
    (not_written,) = [line for line in msg.splitlines() if line.startswith("not written: ")]
    assert "collection_start" in not_written and "sessionfinish" in not_written, not_written
    assert "----- child stdout (tail) -----" in msg
    assert "----- child stderr (tail) -----" in msg


def test_d87_a_timeout_forwards_the_childs_captured_tails_and_its_stamps(
    tmp_path, monkeypatch,
):
    """The timeout message carries what ``TimeoutExpired`` captured, bytes or
    text, beside the stamps already on disk. Deterministic: ``subprocess.run``
    raises a planted ``TimeoutExpired``; no child runs."""
    (tmp_path / "child-stamps.tsv").write_bytes(
        b"interpreter_start\t1765555200.25\ncollection_start\t1765555201.5\n")

    def timed_out(argv, **kw):
        raise subprocess.TimeoutExpired(argv, kw["timeout"], output=b"STDOUT-TAIL 3 passed",
                                        stderr="STDERR-TAIL")

    monkeypatch.setattr(subprocess, "run", timed_out)
    with pytest.raises(pytest.fail.Exception) as excinfo:
        _run_stamped_child(_HANGING_BOOT, (), tmp_path)
    msg = str(excinfo.value)
    assert f"timed out after {_CHILD_BUDGET_SECONDS}s" in msg
    assert "interpreter_start  2025-12-12T16:00:00.250+00:00" in msg
    assert "collection_start   2025-12-12T16:00:01.500+00:00" in msg
    assert "not written: sessionfinish" in msg
    assert "----- child stdout (tail) -----\nSTDOUT-TAIL 3 passed" in msg
    assert "----- child stderr (tail) -----\nSTDERR-TAIL" in msg


def test_d87_a_partial_or_unreadable_stamps_file_is_reported_never_raised(tmp_path):
    """A killed child can leave a record half-written. The report names it
    and never raises (it runs inside the timeout handler); a truncated
    number is never read as a stamp; an unreadable file is reported."""
    path = tmp_path / "child-stamps.tsv"
    path.write_bytes(b"interpreter_start\t1765555200.25\n"
                     b"collection_start\tnot-a-number\n"
                     b"sessionfinish\t17655")
    read = read_stamps(path)
    assert read.stamps == [("interpreter_start", 1765555200.25)]
    assert read.incomplete == ["collection_start\tnot-a-number", "sessionfinish\t17655"]
    report = _stamp_report(1765555200.0, path)
    assert "interpreter_start  2025-12-12T16:00:00.250+00:00  +0.25" in report
    assert "incomplete record: 'sessionfinish\\t17655'" in report
    assert "not written: collection_start, sessionfinish" in report

    unreadable = _stamp_report(1765555200.0, tmp_path)      # a directory
    assert "parent_start " in unreadable
    assert "stamps unreadable: " in unreadable


def test_restore_swing_modules_repairs_sys_modules_and_parent_attr():
    """Unit test of the restore semantics (closes Codex R1 Major #2).

    Directly exercises the ``tests/research`` fixture's restore helper against
    the exact polluter shape -- a RAW delete + re-import of a ``swing.*`` module
    -- and asserts BOTH halves of the repair: the ``sys.modules`` entry AND the
    parent-package attribute are returned to the ORIGINAL object.

    Non-vacuous: it first proves the re-import genuinely produced a NEW object and
    repointed the parent attribute (the pollution), then proves the helper undoes
    both. A restore that only fixed ``sys.modules`` (the pre-Major-#1 version)
    fails the parent-attribute assertion.
    """
    target = "swing.data.ohlcv_archive"
    importlib.import_module(target)  # ensure cached
    parent_name, _, child = target.rpartition(".")

    snapshot = _swing_module_snapshot()
    original = sys.modules[target]
    parent = sys.modules[parent_name]
    assert getattr(parent, child) is original

    # Simulate the polluter: RAW delete + re-import -> NEW object, and the import
    # machinery repoints the parent attribute at the NEW submodule.
    del sys.modules[target]
    new_mod = importlib.import_module(target)
    assert new_mod is not original, "re-import did not produce a new object"
    assert sys.modules[target] is new_mod
    assert getattr(parent, child) is new_mod, (
        "precondition: re-import must repoint the parent attribute"
    )

    # Repair.
    _restore_swing_modules(snapshot)

    assert sys.modules[target] is original, (
        "restore must return the sys.modules entry to the original object"
    )
    assert getattr(parent, child) is original, (
        "restore must also return the parent-package attribute to the original "
        "object (Codex R1 Major #1)"
    )


def test_restore_repairs_parent_attr_even_when_sys_modules_already_original():
    """Parent-attribute repair must not depend on this helper restoring
    sys.modules (closes Codex R2 Major #1).

    Models the ``monkeypatch.delitem`` teardown ordering: another teardown has
    already put ``sys.modules[target]`` back to the original, but a re-import
    earlier in the test left the parent-package attribute pointing at the
    now-discarded new module. The restore helper must still repair that stale
    attribute.

    Non-vacuous: a pass-2 that only iterated entries IT restored in pass 1 (the
    pre-R2 implementation) would skip ``target`` here -- ``sys.modules[target]``
    already equals the original -- and leave the parent attribute stale, failing
    the final assertion.
    """
    target = "swing.data.ohlcv_archive"
    importlib.import_module(target)  # ensure cached
    parent_name, _, child = target.rpartition(".")

    snapshot = _swing_module_snapshot()
    original = sys.modules[target]
    parent = sys.modules[parent_name]

    # Re-import repoints the parent attribute at a NEW module...
    del sys.modules[target]
    new_mod = importlib.import_module(target)
    assert new_mod is not original
    assert getattr(parent, child) is new_mod
    # ...but sys.modules[target] is independently restored first (the ordering
    # this test exists to cover). Now ONLY the parent attribute is stale.
    sys.modules[target] = original
    assert getattr(parent, child) is new_mod, (
        "precondition: parent attribute must still be stale while sys.modules "
        "is already original"
    )

    _restore_swing_modules(snapshot)

    assert sys.modules[target] is original
    assert getattr(parent, child) is original, (
        "restore must repair a stale parent attribute even when sys.modules was "
        "already restored to the original by another teardown (Codex R2 Major #1)"
    )


def test_restore_skips_non_module_parent_slot_without_raising():
    """pass-2 parent-attribute repair must tolerate a non-module parent slot.

    Models an L2-LOCK test that plants a ``_NoImportSentinel`` (``__getattr__``
    raises on ANY access) at a ``swing.*`` parent slot. ``getattr(parent, child,
    None)`` does NOT swallow that ``AssertionError``, so pass 2 would crash the
    research test's teardown. The fixture must skip non-module parents.

    Non-vacuous: without the ``isinstance(parent, ModuleType)`` guard, the
    sentinel's ``__getattr__`` raises and this test errors; with it, restore is a
    no-op for that entry and the child is still restored in pass 1.
    """
    class _Raiser:
        def __getattr__(self, attr):  # noqa: D401 - sentinel
            raise AssertionError(f"banned access: {attr!r}")

    child_name = "swing.fake_pkg_17d4.child"
    parent_name = "swing.fake_pkg_17d4"
    original_child = types.ModuleType(child_name)
    sys.modules[child_name] = object()      # != original -> pass 1 restores it
    sys.modules[parent_name] = _Raiser()    # non-module parent -> pass 2 must skip
    try:
        # parent_name intentionally absent from the snapshot, so pass 1 does not
        # replace the sentinel before pass 2 reads it.
        _restore_swing_modules({child_name: original_child})
        assert sys.modules[child_name] is original_child
    finally:
        sys.modules.pop(child_name, None)
        sys.modules.pop(parent_name, None)


def test_restore_does_not_trigger_module_getattr_hook():
    """pass-2 must not execute a module-level ``__getattr__`` (PEP 562) hook.

    A real lazy module -- or a module-shaped test sentinel -- can define
    ``__getattr__`` that raises for absent attributes. Reading the current
    attribute with ``getattr`` would fire that hook and crash teardown; the
    fixture reads via ``__dict__`` instead.

    Non-vacuous: with the prior ``getattr(parent, child, None)`` the hook fires
    (``child`` is absent from the parent's ``__dict__``) and raises; with the
    ``__dict__`` read it does not, and the child is still restored.
    """
    parent_name = "swing.fake_pep562_17d4"
    child_name = parent_name + ".child"

    parent_mod = types.ModuleType(parent_name)

    def _raising_getattr(attr):  # PEP 562 module __getattr__
        raise AssertionError(
            f"module __getattr__ must not be triggered during restore: {attr!r}"
        )

    parent_mod.__getattr__ = _raising_getattr  # type: ignore[attr-defined]
    original_child = types.ModuleType(child_name)

    sys.modules[parent_name] = parent_mod
    sys.modules[child_name] = object()  # != original -> pass 1 restores it
    try:
        _restore_swing_modules({child_name: original_child})  # must NOT raise
        assert sys.modules[child_name] is original_child
        # pass 2 set the parent attribute without firing __getattr__.
        assert vars(parent_mod).get("child") is original_child
    finally:
        sys.modules.pop(child_name, None)
        sys.modules.pop(parent_name, None)
