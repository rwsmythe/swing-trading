"""lock1_proof (plan section 3 B; CHARC 16; L-CHARC-PLAN condition 2).

The checkout proof and the child runs are monkeypatched where a test needs them to succeed or
differ; the refusals, the comparison, the arm-A projection and the teardown are the tool's own."""
from __future__ import annotations

import fnmatch
import importlib
import sqlite3
import sys
from pathlib import Path

import pytest

from research.harness.shadow_expectancy import lock1_proof as lp
from research.harness.shadow_expectancy.output import PER_SESSION_HEADER, RESULTS_HEADER

_SAMPLE = b'{\n  "source": "pipeline",\n  "started_iso_utc": "20261212T000000Z",\n}\n'
_ROW = "GTX,2026-06-05,1,Broad-watch baseline,watch,-1.0000,-1.0000,initial_stop,False,True,True"
_LEG = "GTX,Broad-watch baseline,exit,100.0000,33.3600,33.3600,2026-06-23"


def _live_db(path: Path) -> Path:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE t (x INTEGER)")
    conn.execute("INSERT INTO t VALUES (1)")
    conn.commit()
    conn.close()
    return path


def _checkouts(tmp_path):
    cos = []
    for side in ("base", "head"):
        co = tmp_path / f"co-{side}"
        co.mkdir()
        (co / "SENTINEL").write_text(side, encoding="utf-8")
        cos.append(co)
    return cos


def _argv(live, base, head, scratch):
    return ["--live-db", str(live), "--base-checkout", str(base), "--base-sha", "aaa1111",
            "--head-checkout", str(head), "--head-sha", "bbb2222", "--scratch", str(scratch)]


def _patch_checkouts(monkeypatch, *, same_sha=False, outside=None, dirty=None):
    def fake_status(checkout):
        if dirty is not None and Path(checkout).name == dirty:
            return " M research/harness/shadow_expectancy/simulator.py\n"
        return ""

    def fake_rev(checkout, rev):
        if same_sha:
            return "f" * 40
        return ("a" if Path(checkout).name == "co-base" else "b") * 40

    def fake_paths(checkout):
        sim = Path(checkout) / "research" / "harness" / "shadow_expectancy" / "simulator.py"
        if outside is not None and Path(checkout).name == "co-head":
            sim = outside
        return str(sim), str(Path(checkout) / "swing" / "__init__.py")
    monkeypatch.setattr(lp, "_git_rev", fake_rev)
    monkeypatch.setattr(lp, "_child_paths", fake_paths)
    monkeypatch.setattr(lp, "_git_status", fake_status)


def _patch_runs(monkeypatch, *, differ=False, arms_ledger_differ=False):
    """Child runs that write the four files (and, with arms=True, arms_results.csv and
    arms_per_session.csv). `arms_ledger_differ` makes ONLY arm A's per_session leg differ."""
    def fake_run(checkout, snapshot, out_root, *, arms=False):
        assert Path(snapshot).name == lp.SNAPSHOT_NAME and Path(snapshot).exists()
        side = Path(checkout).name
        d = out_root / (("shadow-arms-" if arms else "shadow-expectancy-") + "20261212T000000Z")
        d.mkdir(parents=True)
        header = ",".join(RESULTS_HEADER)
        pheader = ",".join(PER_SESSION_HEADER)
        if arms:
            (d / "arms_results.csv").write_text(
                f"arm,{header}\nA,{_ROW}\nB,{_ROW}\n", encoding="utf-8")
            a_leg = _LEG.replace("33.3600,2026", "33.3700,2026") if arms_ledger_differ else _LEG
            (d / "arms_per_session.csv").write_text(
                f"arm,{pheader}\nA,{a_leg}\nB,{_LEG}\n", encoding="utf-8")
            return d
        leg = _LEG.replace("100.0000", "99.0000") if (differ and side == "co-head") else _LEG
        (d / "results.csv").write_text(f"{header}\n{_ROW}\n", encoding="utf-8")
        (d / "per_session.csv").write_text(f"{pheader}\n{leg}\n", encoding="utf-8")
        (d / "summary.md").write_bytes(b"# s\n")
        (d / "manifest.json").write_bytes(_SAMPLE.replace(b"000000Z", b"00000" + (
            b"1Z" if side == "co-head" else b"0Z")))
        return d
    monkeypatch.setattr(lp, "_run_side", fake_run)


def test_drop_step_removes_exactly_one_line_lf_and_crlf():
    assert lp._drop_started_iso_utc_line(_SAMPLE) == b'{\n  "source": "pipeline",\n}\n'
    crlf = _SAMPLE.replace(b"\n", b"\r\n")
    assert lp._drop_started_iso_utc_line(crlf) == b'{\r\n  "source": "pipeline",\r\n}\r\n'
    with pytest.raises(ValueError):
        lp._drop_started_iso_utc_line(b'{\n  "source": "pipeline"\n}\n')
    with pytest.raises(ValueError):
        lp._drop_started_iso_utc_line(_SAMPLE + b'  "started_iso_utc": "20261212T000001Z"\n')
    # the golden test imports THIS function (one owner)
    from tests.research.shadow_expectancy import test_lock1_golden
    assert test_lock1_golden._drop_started_iso_utc_line is lp._drop_started_iso_utc_line


def test_same_sha_is_refused(tmp_path, monkeypatch, capsys):
    base, head = _checkouts(tmp_path)
    _patch_checkouts(monkeypatch, same_sha=True)
    _patch_runs(monkeypatch)
    scratch = tmp_path / "scratch"
    assert lp.main(_argv(_live_db(tmp_path / "live.db"), base, head, scratch)) == 2
    assert "same sha" in capsys.readouterr().out
    assert not (scratch / lp.SNAPSHOT_NAME).exists()


def test_simulator_outside_checkout_is_refused(tmp_path, monkeypatch, capsys):
    base, head = _checkouts(tmp_path)
    _patch_checkouts(monkeypatch, outside=tmp_path / "elsewhere" / "simulator.py")
    _patch_runs(monkeypatch)
    assert lp.main(_argv(_live_db(tmp_path / "live.db"), base, head, tmp_path / "s")) == 2
    assert "resolves outside its checkout" in capsys.readouterr().out


def test_scratch_inside_checkout_is_refused(tmp_path, monkeypatch, capsys):
    base, head = _checkouts(tmp_path)
    _patch_checkouts(monkeypatch)
    _patch_runs(monkeypatch)
    scratch = head / "scratch"
    assert lp.main(_argv(_live_db(tmp_path / "live.db"), base, head, scratch)) == 2
    assert "lies inside checkout" in capsys.readouterr().out
    assert not scratch.exists()


def test_differing_bytes_exit_1_and_print_differ(tmp_path, monkeypatch, capsys):
    base, head = _checkouts(tmp_path)
    _patch_checkouts(monkeypatch)
    _patch_runs(monkeypatch, differ=True)
    assert lp.main(_argv(_live_db(tmp_path / "live.db"), base, head, tmp_path / "s")) == 1
    out = capsys.readouterr().out
    assert "per_session.csv:" in out and "-> DIFFER" in out
    assert "manifest.json:" in out and "RESULT: DIFFER" in out
    # counterfactual: the manifest differs ONLY on started_iso_utc and reads EQUAL
    assert [ln for ln in out.splitlines() if ln.startswith("manifest.json:")][0].endswith("EQUAL")


def test_module_imports_no_swing(monkeypatch):
    src = Path(lp.__file__).read_text(encoding="utf-8")
    for line in src.splitlines():
        s = line.strip()
        if s.startswith(("import ", "from ")):
            assert "swing" not in s.replace("shadow_expectancy", ""), s

    class _Sentinel:
        def __getattr__(self, item):
            raise AssertionError("lock1_proof imported swing")
    for name in list(sys.modules):
        if name == "swing" or name.startswith("swing.") or name.startswith(
                "research.harness.shadow_expectancy"):
            monkeypatch.delitem(sys.modules, name, raising=False)
    monkeypatch.setitem(sys.modules, "swing", _Sentinel())
    importlib.import_module("research.harness.shadow_expectancy.lock1_proof")
    assert isinstance(sys.modules["swing"], _Sentinel)
    assert not [n for n in sys.modules if n.startswith("swing.")]


def test_run_deletes_only_the_snapshot(tmp_path, monkeypatch, capsys):
    base, head = _checkouts(tmp_path)
    live = _live_db(tmp_path / "live.db")
    scratch = tmp_path / "scratch"
    _patch_checkouts(monkeypatch)
    _patch_runs(monkeypatch)
    assert lp.main(_argv(live, base, head, scratch)) == 0
    out = capsys.readouterr().out
    assert "RESULT: ALL EQUAL" in out and "arm-A rows=1 -> EQUAL" in out
    assert "arm-A per_session equality: per_session.csv rows=1 arm-A rows=1 -> EQUAL" in out
    for co in (base, head):
        assert co.is_dir() and (co / "SENTINEL").is_file()
    assert live.is_file()
    for side in ("base", "head", "head-arms"):
        assert (scratch / side).is_dir() and list((scratch / side).iterdir())
    assert not (scratch / lp.SNAPSHOT_NAME).exists()
    assert f"deleted snapshot: {scratch / lp.SNAPSHOT_NAME}" in out
    assert not fnmatch.fnmatch(lp.SNAPSHOT_NAME, "swing-pre-*.db")
    assert sorted(p.name for p in scratch.iterdir()) == ["base", "head", "head-arms"]


@pytest.mark.parametrize("dirty", ["co-base", "co-head"])
def test_dirty_checkout_is_refused(tmp_path, monkeypatch, capsys, dirty):
    """R1-2: HEAD and the import paths do not bind the EXECUTED source; an uncommitted edit would
    run under the quoted sha. Either checkout with a non-empty `git status --porcelain
    --untracked-files=all` is refused before any snapshot is taken."""
    base, head = _checkouts(tmp_path)
    _patch_checkouts(monkeypatch, dirty=dirty)
    _patch_runs(monkeypatch)
    scratch = tmp_path / "s"
    assert lp.main(_argv(_live_db(tmp_path / "live.db"), base, head, scratch)) == 2
    out = capsys.readouterr().out
    assert "not clean" in out and "simulator.py" in out
    assert not (scratch / lp.SNAPSHOT_NAME).exists()


def test_git_status_argv_and_clean_line_quoted(tmp_path, monkeypatch, capsys):
    """The real _git_status asks git for exactly the porcelain form named in R1-2 (ignored files
    excluded); a clean run quotes the result per side."""
    seen = []

    class _R:
        returncode, stdout, stderr = 0, "", ""

    def fake_run(cmd, **kw):
        seen.append(cmd)
        return _R()
    monkeypatch.setattr(lp.subprocess, "run", fake_run)
    assert lp._git_status(tmp_path) == ""
    assert seen == [["git", "-C", str(tmp_path), "status", "--porcelain",
                     "--untracked-files=all"]]
    monkeypatch.undo()
    base, head = _checkouts(tmp_path)
    _patch_checkouts(monkeypatch)
    _patch_runs(monkeypatch)
    assert lp.main(_argv(_live_db(tmp_path / "live.db"), base, head, tmp_path / "s")) == 0
    out = capsys.readouterr().out
    assert out.count("status=clean (git status --porcelain --untracked-files=all: empty)") == 2


def test_snapshot_failure_removes_its_partial_file(tmp_path, monkeypatch, capsys):
    """R1-3: a failure inside the backup leaves no partial snapshot and returns the refusal code
    (2), not an escaping sqlite3 error."""
    base, head = _checkouts(tmp_path)
    _patch_checkouts(monkeypatch)
    _patch_runs(monkeypatch)

    def failing_backup(src, dst):
        dst.execute("CREATE TABLE partial (x)")      # the destination file now exists
        dst.commit()
        raise sqlite3.OperationalError("injected backup failure")
    monkeypatch.setattr(lp, "_backup_into", failing_backup)
    scratch = tmp_path / "s"
    assert lp.main(_argv(_live_db(tmp_path / "live.db"), base, head, scratch)) == 2
    out = capsys.readouterr().out
    assert "injected backup failure" in out and "REFUSED" in out
    assert not (scratch / lp.SNAPSHOT_NAME).exists()
    assert not [p for p in scratch.iterdir() if p.name.startswith(lp.SNAPSHOT_NAME)]


def test_arm_a_per_session_mismatch_alone_exits_1(tmp_path, monkeypatch, capsys):
    """Codex R1-4: step 5 also projects arm A's per_session legs onto per_session.csv; a mismatch
    there ALONE (the four files and the results projection all EQUAL) fails the proof."""
    base, head = _checkouts(tmp_path)
    _patch_checkouts(monkeypatch)
    _patch_runs(monkeypatch, arms_ledger_differ=True)
    assert lp.main(_argv(_live_db(tmp_path / "live.db"), base, head, tmp_path / "s")) == 1
    out = capsys.readouterr().out
    assert "arm-A field equality: results.csv rows=1 arm-A rows=1 -> EQUAL" in out
    assert "arm-A per_session equality: per_session.csv rows=1 arm-A rows=1 -> DIFFER" in out
    assert "RESULT: DIFFER" in out
    assert all(ln.endswith("EQUAL") for ln in out.splitlines()
               if ln.split(":")[0] in ("results.csv", "per_session.csv", "summary.md",
                                       "manifest.json"))


_SNAP_SUFFIXES = ("", "-journal", "-wal", "-shm")


def _failing_backup(src, dst):
    dst.execute("CREATE TABLE partial (x)")          # the destination file now exists
    dst.commit()
    raise sqlite3.OperationalError("injected backup failure")


@pytest.mark.parametrize("suffix", _SNAP_SUFFIXES)
def test_preexisting_snapshot_path_is_refused_and_survives_a_failed_run(
        tmp_path, monkeypatch, capsys, suffix):
    """Codex R2-1: a snapshot or sidecar path that exists before the run is not this run's. The
    run is refused before any connect, and the file survives byte for byte even when the backup
    would fail (the old cleanup unlinked all four paths on any sqlite3.Error)."""
    base, head = _checkouts(tmp_path)
    _patch_checkouts(monkeypatch)
    _patch_runs(monkeypatch)
    monkeypatch.setattr(lp, "_backup_into", _failing_backup)
    scratch = tmp_path / "s"
    scratch.mkdir()
    planted = Path(str(scratch / lp.SNAPSHOT_NAME) + suffix)
    planted.write_bytes(b"not this run's")
    assert lp.main(_argv(_live_db(tmp_path / "live.db"), base, head, scratch)) == 2
    out = capsys.readouterr().out
    assert "REFUSED" in out and "already exists" in out and "injected" not in out
    assert planted.read_bytes() == b"not this run's"
    assert sorted(p.name for p in scratch.iterdir()) == [planted.name]


def test_live_db_named_as_a_snapshot_sidecar_is_refused_and_survives(tmp_path, monkeypatch,
                                                                     capsys):
    """Codex R2-1: `--live-db` naming `<scratch>/<snapshot>-wal` must never put the input in the
    cleanup's reach (main's live==snapshot check compares the main file only)."""
    base, head = _checkouts(tmp_path)
    _patch_checkouts(monkeypatch)
    _patch_runs(monkeypatch)
    monkeypatch.setattr(lp, "_backup_into", _failing_backup)
    scratch = tmp_path / "s"
    scratch.mkdir()
    live = _live_db(Path(str(scratch / lp.SNAPSHOT_NAME) + "-wal"))
    before = live.read_bytes()
    assert lp.main(_argv(live, base, head, scratch)) == 2
    assert "already exists" in capsys.readouterr().out
    assert live.read_bytes() == before


def test_source_open_failure_unlinks_nothing(tmp_path, monkeypatch):
    """Codex R2-1: ownership starts only when the destination connect succeeds. A failure opening
    the source (before the destination exists) unlinks no path at all."""
    unlinked = []
    monkeypatch.setattr(lp.Path, "unlink",
                        lambda self, missing_ok=False: unlinked.append(self))

    def failing_connect(*args, **kwargs):
        raise sqlite3.OperationalError("injected source open failure")
    monkeypatch.setattr(lp.sqlite3, "connect", failing_connect)
    scratch = tmp_path / "s"
    scratch.mkdir()
    with pytest.raises(lp.ProofError, match="injected source open failure"):
        lp._take_snapshot(tmp_path / "live.db", scratch)
    assert unlinked == []


class _Interrupt(BaseException):
    """Stands in for KeyboardInterrupt / SystemExit without touching pytest's own handling."""


@pytest.mark.parametrize("exc_type", [RuntimeError, _Interrupt])
def test_non_sqlite_failure_in_the_backup_removes_the_owned_partial(tmp_path, monkeypatch,
                                                                    exc_type):
    """Self-sweep SS-3: only sqlite3.Error was cleaned up. Any other exception inside the backup
    (an interrupt, a non-sqlite error) left the partial snapshot behind, and main's teardown
    skipped it because `snap` was never assigned. It now removes the owned files and re-raises
    the original exception unchanged."""
    base, head = _checkouts(tmp_path)
    _patch_checkouts(monkeypatch)
    _patch_runs(monkeypatch)

    def failing_backup(src, dst):
        dst.execute("CREATE TABLE partial (x)")
        dst.commit()
        raise exc_type("injected non-sqlite failure")
    monkeypatch.setattr(lp, "_backup_into", failing_backup)
    scratch = tmp_path / "s"
    with pytest.raises(exc_type, match="injected non-sqlite failure"):
        lp.main(_argv(_live_db(tmp_path / "live.db"), base, head, scratch))
    assert not [p for p in scratch.iterdir() if p.name.startswith(lp.SNAPSHOT_NAME)]


def test_dangling_symlink_at_the_snapshot_path_is_refused_and_survives(tmp_path, monkeypatch,
                                                                       capsys):
    """Self-sweep SS-4: `Path.exists()` follows a link, so a DANGLING link at the snapshot path
    read as absent; the run then wrote through it and the teardown unlinked a path it never
    created. The pre-check reads the path itself (lexists)."""
    import os
    base, head = _checkouts(tmp_path)
    _patch_checkouts(monkeypatch)
    _patch_runs(monkeypatch)
    scratch = tmp_path / "s"
    scratch.mkdir()
    link = scratch / lp.SNAPSHOT_NAME
    try:
        os.symlink(tmp_path / "elsewhere.db", link)
    except OSError as exc:                       # no symlink privilege on this box
        pytest.skip(f"cannot create a symlink: {exc}")
    assert lp.main(_argv(_live_db(tmp_path / "live.db"), base, head, scratch)) == 2
    assert "already exists" in capsys.readouterr().out
    assert os.path.lexists(link) and not (tmp_path / "elsewhere.db").exists()


def test_relative_paths_are_resolved_before_any_child_runs(tmp_path, monkeypatch, capsys):
    """Codex R2-2: the children run with cwd = their checkout, so a relative --scratch or
    --live-db would name a different file there. main resolves the path arguments against the
    caller's cwd first; every path a child is handed is absolute and names the same file."""
    base, head = _checkouts(tmp_path)
    _patch_checkouts(monkeypatch)
    _patch_runs(monkeypatch)
    fake_run = lp._run_side
    seen = []

    def recording_run(checkout, snapshot, out_root, *, arms=False):
        seen.append((Path(checkout), Path(snapshot), Path(out_root)))
        return fake_run(checkout, snapshot, out_root, arms=arms)
    monkeypatch.setattr(lp, "_run_side", recording_run)
    _live_db(tmp_path / "live.db")
    monkeypatch.chdir(tmp_path)
    argv = _argv(Path("live.db"), Path("co-base"), Path("co-head"), Path("s"))
    assert lp.main(argv) == 0
    assert "RESULT: ALL EQUAL" in capsys.readouterr().out
    assert len(seen) == 3
    for checkout, snapshot, out_root in seen:
        assert checkout.is_absolute() and snapshot.is_absolute() and out_root.is_absolute()
        assert snapshot == (tmp_path / "s" / lp.SNAPSHOT_NAME).resolve()
        assert out_root.parent == (tmp_path / "s").resolve()
    assert {c for c, _, _ in seen} == {base.resolve(), head.resolve()}


@pytest.mark.parametrize("side", ["base", "head"])
def test_checkout_inside_scratch_is_refused(tmp_path, monkeypatch, capsys, side):
    """Self-sweep SS-6: the overlap check ran one way only. A checkout under scratch shares the
    tree the tool writes (a checkout AT `<scratch>/<side>` is that side's output root, and the
    harness would write its run dir into it). Any checkout inside scratch is refused before any
    snapshot, and the checkout is left as it was."""
    scratch = tmp_path / "s"
    cos = {}
    for s in ("base", "head"):
        co = (scratch if s == side else tmp_path) / s / f"co-{s}"
        co.mkdir(parents=True)
        (co / "SENTINEL").write_text(s, encoding="utf-8")
        cos[s] = co
    _patch_checkouts(monkeypatch)
    _patch_runs(monkeypatch)
    assert lp.main(_argv(_live_db(tmp_path / "live.db"), cos["base"], cos["head"], scratch)) == 2
    assert "lies inside scratch" in capsys.readouterr().out
    assert sorted(p.name for p in cos[side].iterdir()) == ["SENTINEL"]
    assert not (scratch / lp.SNAPSHOT_NAME).exists()


def _make_link(kind, link: Path, target: Path) -> None:
    import os
    if kind == "symlink":
        os.symlink(target, link, target_is_directory=True)
    else:
        import _winapi                           # Windows only; skipped elsewhere
        _winapi.CreateJunction(str(target), str(link))


@pytest.mark.parametrize("kind", ["symlink", "junction"])
def test_output_root_linked_into_a_checkout_is_refused(tmp_path, monkeypatch, capsys, kind):
    """Codex R3-1 (L-CHARC-E1 K1: accepted as a limitation, and hardened): the overlap check
    compares the scratch ROOT only, and `_run_side` followed an existing `<scratch>/<side>` link,
    so a link at `<scratch>/base` into the base checkout routed the child's run dir into that
    checkout. Every output root must be absent before the snapshot; a link or junction counts.
    Refused, nothing written into the checkout, no snapshot taken."""
    base, head = _checkouts(tmp_path)
    _patch_checkouts(monkeypatch)
    _patch_runs(monkeypatch)
    scratch = tmp_path / "s"
    scratch.mkdir()
    try:
        _make_link(kind, scratch / "base", base)
    except (OSError, ImportError, AttributeError) as exc:
        pytest.skip(f"cannot create a {kind}: {exc}")
    assert lp.main(_argv(_live_db(tmp_path / "live.db"), base, head, scratch)) == 2
    out = capsys.readouterr().out
    assert "REFUSED" in out and "already exists" in out and "base" in out
    assert sorted(p.name for p in base.iterdir()) == ["SENTINEL"]
    assert not [p for p in scratch.iterdir() if p.name.startswith(lp.SNAPSHOT_NAME)]
    assert "snapshot:" not in out


def test_output_roots_are_created_fresh(tmp_path, monkeypatch):
    """Codex R3-1: the real `_run_side` creates its output root exclusively (exist_ok=False), so a
    root that appeared after main's pre-check is never written through; no child is launched."""
    def no_child(*args, **kwargs):
        raise AssertionError("a child was launched into a pre-existing output root")
    monkeypatch.setattr(lp.subprocess, "run", no_child)
    (tmp_path / "base").mkdir()
    with pytest.raises(FileExistsError):
        lp._run_side(tmp_path, tmp_path / lp.SNAPSHOT_NAME, tmp_path / "base")
