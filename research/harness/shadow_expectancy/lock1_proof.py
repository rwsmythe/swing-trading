"""Lock 1, instrument (B): the live-snapshot byte-equality proof (CHARC 16 (i)-(iv); plan 3 B).

One sqlite3-backup snapshot of the live DB; the flag-off harness run from a BASE checkout and from
a HEAD checkout, each proven to run its own (committed, clean) code; the four nightly files
compared as BYTES after ONE named step that drops the manifest's `started_iso_utc` line; and, on
the head side, arm A's rows of an `--arms` run projected onto RESULTS_HEADER against `results.csv`
(brief 1.4) and its legs projected onto PER_SESSION_HEADER against `per_session.csv` (R1-4).

Checkouts are the RUNNER's, never the tool's (L-CHARC-PLAN condition 2): both must already exist,
and the tool never creates, moves or removes either one. It deletes only files it created:
`<scratch>/SNAPSHOT_NAME` at teardown, and, when the snapshot itself fails, that file and its
`-journal`/`-wal`/`-shm` sidecars, all four having been proven absent before the run (R2-1).
Every path argument is resolved against the caller's cwd before any child runs (R2-2), and
scratch and the checkouts may not overlap in either direction. The child output roots
`<scratch>/base`, `head` and `head-arms` must be absent (a link or junction counts) and are
created fresh by this run (R3-1). It imports nothing from `swing` (a test pins it): the snapshot
is opened only by the harness's own `io.open_ro`, inside the child runs.

DECLARED LIMITATIONS (L-CHARC-E1 K2; reopen: the next arc that runs lock1_proof as its evidence):
- SS-8: on a successful run the teardown deletes the snapshot file only; a sidecar found beside it
  is named in a NOTE line and left in place. Reason: L-CHARC-PLAN condition 2 names the snapshot
  file as the one path the teardown deletes; the sidecars are proven absent before the run, so a
  leftover makes the next run in that scratch REFUSE, never delete; and the snapshot is switched
  to journal_mode=DELETE, so the children's read-only opens leave none.
- SS-10: an uncaught exception (malformed child probe output, a missing output file, a CSV without
  an `arm` column) exits with Python's default 1, the same code as DIFFER. Reason: the tool is run
  by hand and its transcript is read; such a run ends on a traceback and prints no `RESULT:` line.
  READING RULE: the proof is the line `RESULT: ALL EQUAL`; an exit code without that line proves
  nothing.

usage (from the head checkout):
    python -m research.harness.shadow_expectancy.lock1_proof --live-db <db> \\
        --base-checkout <dir> --base-sha <sha> --head-checkout <dir> --head-sha <sha> \\
        --scratch <dir outside both checkouts>
Exit 0 only when every comparison is EQUAL; 1 when any DIFFERS; 2 when the proof is refused
(and see SS-10: the exit code alone is not the proof).
"""
from __future__ import annotations

import argparse
import csv
import fnmatch
import hashlib
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

from research.harness.shadow_expectancy import constants as c
from research.harness.shadow_expectancy.output import PER_SESSION_HEADER, RESULTS_HEADER

SNAPSHOT_NAME = "lock1-proof-snapshot.db"
PRE_IMAGE_GLOB = "swing-pre-*.db"        # a migration pre-image; the snapshot must never match it
FILES = ("results.csv", "per_session.csv", "summary.md", "manifest.json")
OUTPUT_ROOTS = ("base", "head", "head-arms")   # under <scratch>; each made fresh by this run
NIGHTLY_DIR_PREFIX = "shadow-expectancy-"
_STARTED = re.compile(rb'  "started_iso_utc": "\d{8}T\d{6}Z",?(\r?\n)?')
_PROBE = ("import research.harness.shadow_expectancy.simulator as s, swing; "
          "print(s.__file__); print(swing.__file__)")


class ProofError(Exception):
    """The proof cannot be made as specified; it is refused, never weakened."""


def _drop_started_iso_utc_line(manifest_bytes: bytes) -> bytes:
    """THE named exclusion step (CHARC 16 iv): remove exactly the one `started_iso_utc` line.
    LF or CRLF line endings (the harness writes CRLF on Windows). Raises on 0 or 2+ matches."""
    lines = manifest_bytes.splitlines(keepends=True)
    hits = [ln for ln in lines if _STARTED.fullmatch(ln)]
    if len(hits) != 1:
        raise ValueError(f"expected exactly 1 started_iso_utc line, found {len(hits)}")
    return b"".join(ln for ln in lines if not _STARTED.fullmatch(ln))


def _say(text: str = "") -> None:
    print(text.encode("ascii", "backslashreplace").decode("ascii"), flush=True)


def _inside(path, root) -> bool:
    return Path(path).resolve().is_relative_to(Path(root).resolve())


def _child_env(checkout) -> dict:
    return dict(os.environ, PYTHONPATH=str(Path(checkout).resolve()))


def _child_paths(checkout) -> tuple[str, str]:
    """The simulator and swing package files a child resolves from this checkout (CHARC 16 i)."""
    r = subprocess.run([sys.executable, "-c", _PROBE], cwd=checkout, env=_child_env(checkout),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise ProofError(f"path probe failed in {checkout}: {r.stderr[-1000:]}")
    out = r.stdout.split("\n")
    return out[0].strip(), out[1].strip()


def _git_rev(checkout, rev: str) -> str:
    r = subprocess.run(["git", "-C", str(checkout), "rev-parse", "--verify", f"{rev}^{{commit}}"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise ProofError(f"git rev-parse {rev} failed in {checkout}: {r.stderr.strip()}")
    return r.stdout.strip()


def _git_status(checkout) -> str:
    """`git status --porcelain --untracked-files=all` (ignored files excluded): the empty string
    iff the working tree is exactly the committed tree (Codex R1-2)."""
    r = subprocess.run(["git", "-C", str(checkout), "status", "--porcelain",
                        "--untracked-files=all"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise ProofError(f"git status failed in {checkout}: {r.stderr.strip()}")
    return r.stdout


def _prove_checkout(side: str, checkout, expected_sha: str) -> dict:
    head = _git_rev(checkout, "HEAD")
    want = _git_rev(checkout, expected_sha)
    if head != want:
        raise ProofError(f"{side}: checkout HEAD {head} is not the expected sha {want}")
    # HEAD names a commit, not the files that run: an uncommitted edit would run under the quoted
    # sha. The executed source is bound to the commit only when the working tree is clean.
    dirty = _git_status(checkout)
    if dirty.strip():
        raise ProofError(f"{side}: checkout {checkout} is not clean "
                         f"(git status --porcelain --untracked-files=all): "
                         f"{dirty.rstrip()!r}")
    simulator, swing_pkg = _child_paths(checkout)
    for p in (simulator, swing_pkg):
        if not _inside(p, checkout):
            raise ProofError(f"{side}: {p} resolves outside its checkout {checkout}")
    return {"sha": head, "simulator": simulator, "swing": swing_pkg,
            "status": "clean (git status --porcelain --untracked-files=all: empty)"}


def _take_snapshot(live_db, scratch: Path) -> Path:
    """Plain sqlite3: a mode=ro source backed up into <scratch>/SNAPSHOT_NAME. The snapshot is
    switched to a rollback journal so the child runs' read-only opens leave no -wal/-shm."""
    snap = scratch / SNAPSHOT_NAME
    # Codex R2-1: the snapshot AND its sidecars must all be absent before the run, so that every
    # one of them that exists after a failure was made by this run. A pre-existing path (an
    # earlier run's orphan, or a --live-db naming one of them) is refused, never deleted.
    paths = _snapshot_paths(snap)
    for p in paths:
        if os.path.lexists(p):    # the path itself, so a dangling link counts (self-sweep SS-4)
            raise ProofError(f"{p} already exists (not created by this run; remove it first)")
    owned = False
    try:
        src = sqlite3.connect(Path(live_db).resolve().as_uri() + "?mode=ro", uri=True)
        try:
            dst = sqlite3.connect(snap)
            owned = True              # only now can a path above be this run's (R1-3, R2-1)
            try:
                _backup_into(src, dst)
                dst.execute("PRAGMA journal_mode=DELETE")
            finally:
                dst.close()
        finally:
            src.close()
    except BaseException as exc:
        # Any exception, not only sqlite3.Error: an interrupt mid-backup must not leave a partial
        # snapshot behind, since main's teardown never learns its name (self-sweep SS-3).
        if owned:
            for p in paths:
                p.unlink(missing_ok=True)   # absent at the start, so this run's own files
        if not isinstance(exc, sqlite3.Error):
            raise
        if not owned:
            raise ProofError(f"snapshot failed ({exc}); nothing was created") from exc
        raise ProofError(f"snapshot failed ({exc}); the partial {snap} was removed") from exc
    return snap


def _snapshot_paths(snap: Path) -> tuple[Path, ...]:
    """The snapshot and the three sidecars sqlite can make beside it."""
    return tuple(Path(str(snap) + suffix) for suffix in ("", "-journal", "-wal", "-shm"))


def _backup_into(src: sqlite3.Connection, dst: sqlite3.Connection) -> None:
    src.backup(dst)


def _run_side(checkout, snapshot: Path, out_root: Path, *, arms: bool = False) -> Path:
    """One harness run from `checkout` (cwd and PYTHONPATH there); returns its NEW run dir."""
    out_root.mkdir(exist_ok=False)   # this run's own, fresh root; never an existing one (R3-1)
    before = {p.name for p in out_root.iterdir()}
    cmd = [sys.executable, "-m", "research.harness.shadow_expectancy.run",
           "--db", str(snapshot), "--output-dir", str(out_root)] + (["--arms"] if arms else [])
    r = subprocess.run(cmd, cwd=checkout, env=_child_env(checkout), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise ProofError(f"run failed in {checkout} (exit {r.returncode}): {r.stderr[-2000:]}")
    prefix = c.ARMS_DIR_PREFIX if arms else NIGHTLY_DIR_PREFIX
    new = [p for p in out_root.iterdir() if p.name not in before and p.name.startswith(prefix)]
    if len(new) != 1:
        raise ProofError(f"expected one new {prefix}* dir under {out_root}, found {len(new)}")
    return new[0]


def _comparable(name: str, data: bytes) -> bytes:
    return _drop_started_iso_utc_line(data) if name == "manifest.json" else data


def compare_files(base_dir: Path, head_dir: Path) -> list[tuple]:
    out = []
    for name in FILES:
        a = _comparable(name, (base_dir / name).read_bytes())
        b = _comparable(name, (head_dir / name).read_bytes())
        out.append((name, hashlib.sha256(a).hexdigest(), len(a),
                    hashlib.sha256(b).hexdigest(), len(b), a == b))
    return out


def arm_a_projection(nightly_csv: Path, arms_csv: Path, *,
                     header=RESULTS_HEADER) -> tuple[bool, int, int]:
    """Brief 1.4: arm A's rows of an arms file, projected onto `header` in order, equal the
    nightly file's data rows (string equality per field, same row order). RESULTS_HEADER for
    results.csv; PER_SESSION_HEADER for per_session.csv (Codex R1-4). Returns (equal, nightly n,
    arm-A n)."""
    with open(nightly_csv, encoding="utf-8", newline="") as fh:
        reader = csv.reader(fh)
        if tuple(next(reader)) != tuple(header):
            raise ProofError(f"{nightly_csv} header is not the expected header")
        nightly = [tuple(r) for r in reader]
    with open(arms_csv, encoding="utf-8", newline="") as fh:
        arm_a = [tuple(r[k] for k in header) for r in csv.DictReader(fh) if r["arm"] == "A"]
    return nightly == arm_a, len(nightly), len(arm_a)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="lock1-proof")
    for flag in ("--live-db", "--base-checkout", "--base-sha", "--head-checkout", "--head-sha",
                 "--scratch"):
        p.add_argument(flag, required=True)
    a = p.parse_args(argv)
    # Resolved against the CALLER's cwd, here and once: the children run with cwd = their
    # checkout, where a relative path would name a different file (Codex R2-2).
    live, scratch = Path(a.live_db).resolve(), Path(a.scratch).resolve()
    base_co, head_co = Path(a.base_checkout).resolve(), Path(a.head_checkout).resolve()
    snap = None
    try:
        if fnmatch.fnmatch(SNAPSHOT_NAME, PRE_IMAGE_GLOB):
            raise ProofError(f"{SNAPSHOT_NAME} matches {PRE_IMAGE_GLOB}")
        for co in (base_co, head_co):
            if not co.is_dir():
                raise ProofError(f"checkout {co} does not exist (the runner creates it)")
            if _inside(scratch, co):
                raise ProofError(f"scratch {scratch} lies inside checkout {co}")
            if _inside(co, scratch):     # both directions: the tool writes under scratch (SS-6)
                raise ProofError(f"checkout {co} lies inside scratch {scratch}")
        if not live.is_file():
            raise ProofError(f"live DB {live} does not exist")
        if live.resolve() == (scratch / SNAPSHOT_NAME).resolve():
            raise ProofError("the live DB path is the snapshot path")

        # (i) two checkouts, proven to run different code
        proofs = {"base": _prove_checkout("base", base_co, a.base_sha),
                  "head": _prove_checkout("head", head_co, a.head_sha)}
        for side in ("base", "head"):
            pr = proofs[side]
            _say(f"{side}: sha={pr['sha']}")
            _say(f"  simulator={pr['simulator']}")
            _say(f"  swing={pr['swing']}")
            _say(f"  status={pr['status']}")
        if proofs["base"]["sha"] == proofs["head"]["sha"]:
            raise ProofError("base and head are the same sha")
        if Path(proofs["base"]["simulator"]).resolve() == Path(
                proofs["head"]["simulator"]).resolve():
            raise ProofError("base and head resolve the same simulator file")

        # (ii) the snapshot, outside both checkouts
        scratch.mkdir(parents=True, exist_ok=True)
        # Codex R3-1: every output root must be absent, so no child writes through a link or
        # junction planted at `<scratch>/<side>` (into a checkout or anywhere else).
        for root in OUTPUT_ROOTS:
            if os.path.lexists(scratch / root):
                raise ProofError(f"{scratch / root} already exists (not created by this run; "
                                 f"use a fresh scratch)")
        snap = _take_snapshot(live, scratch)
        _say(f"snapshot: {snap} ({snap.stat().st_size} bytes)")

        # (iii) the flag-off run per side, into scratch
        dirs = {side: _run_side(co, snap, scratch / side)
                for side, co in (("base", base_co), ("head", head_co))}
        for side in ("base", "head"):
            _say(f"{side} run dir: {dirs[side]}")

        # (iv) bytes, after the one named step
        ok = True
        for name, sa, na, sb, nb, eq in compare_files(dirs["base"], dirs["head"]):
            ok &= eq
            _say(f"{name}: base sha256={sa} size={na} | head sha256={sb} size={nb} -> "
                 f"{'EQUAL' if eq else 'DIFFER'}")

        # (5) arm A inside an arms run == results.csv, field for field (head side)
        arms_dir = _run_side(head_co, snap, scratch / "head-arms", arms=True)
        eq, n_nightly, n_arm_a = arm_a_projection(dirs["head"] / "results.csv",
                                                  arms_dir / "arms_results.csv")
        ok &= eq
        _say(f"arm-A field equality: results.csv rows={n_nightly} arm-A rows={n_arm_a} -> "
             f"{'EQUAL' if eq else 'DIFFER'} ({arms_dir})")
        # (5b) arm A's per_session legs == per_session.csv, field for field (Codex R1-4)
        eq, n_nightly, n_arm_a = arm_a_projection(
            dirs["head"] / "per_session.csv", arms_dir / "arms_per_session.csv",
            header=PER_SESSION_HEADER)
        ok &= eq
        _say(f"arm-A per_session equality: per_session.csv rows={n_nightly} "
             f"arm-A rows={n_arm_a} -> {'EQUAL' if eq else 'DIFFER'}")
        _say("RESULT: " + ("ALL EQUAL" if ok else "DIFFER"))
        return 0 if ok else 1
    except ProofError as exc:
        _say(f"REFUSED: {exc}")
        return 2
    finally:
        # (6) teardown: the snapshot this run created (`snap` is set only once it exists).
        if snap is not None and snap.exists():
            snap.unlink()
            _say(f"deleted snapshot: {snap}")
            left = [s for s in ("-wal", "-shm", "-journal")
                    if Path(str(snap) + s).exists()]
            if left:
                _say(f"NOTE: snapshot sidecars left in place: {left}")


if __name__ == "__main__":
    raise SystemExit(main())
