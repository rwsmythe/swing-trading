"""`python -m research.harness.shadow_expectancy.run --arms` (brief 1.1, CHARC 13).

Off by default. With the flag OFF, main() writes the four nightly files and nothing else, exactly as
run_harness does. With the flag ON, --output-dir is required (D43: no default exports/research
write from an arms run) and only the five arms files are written. Both modes are asserted
(recipe section 2): each test checks the counterfactual side as well as the side that fired."""
from __future__ import annotations

from pathlib import Path

import pytest

from research.harness.shadow_expectancy import constants as c
from research.harness.shadow_expectancy import run as run_mod
from tests.research.shadow_expectancy import real_arms_rows
from tests.research.shadow_expectancy.test_lock1_golden import _drop_started_iso_utc_line
from tests.research.shadow_expectancy.testkit import make_db

NIGHTLY = ("results.csv", "per_session.csv", "summary.md", "manifest.json")
ARMS = ("arms_results.csv", "arms_per_session.csv", "arms_paired.csv", "arms_summary.md",
        "arms_manifest.json")


@pytest.fixture(scope="module")
def fixture_db(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("cli_arms_db")
    conn = make_db(tmp)
    real_arms_rows.seed(conn)
    conn.close()
    return tmp / "t.db"


def _all_files(root: Path):
    return sorted(str(p.relative_to(root)).replace("\\", "/") for p in root.rglob("*")
                  if p.is_file())


def test_flag_off_writes_only_the_four_files_and_no_arms_dir(fixture_db, tmp_path):
    out = tmp_path / "out"
    assert run_mod.main(["--db", str(fixture_db), "--output-dir", str(out)]) == 0
    (run_dir,) = list(out.iterdir())
    assert run_dir.name.startswith("shadow-expectancy-")
    assert sorted(p.name for p in run_dir.iterdir()) == sorted(NIGHTLY)
    assert not list(out.glob(f"{c.ARMS_DIR_PREFIX}*"))
    assert not any(f.startswith("arms_") or "/arms_" in f for f in _all_files(out))


def test_flag_on_requires_output_dir(fixture_db, monkeypatch, capsys):
    called = []
    monkeypatch.setattr(run_mod, "run_harness", lambda **kw: called.append(("harness", kw)))
    import research.harness.shadow_expectancy.arms as arms_mod
    monkeypatch.setattr(arms_mod, "run_arms", lambda **kw: called.append(("arms", kw)))
    with pytest.raises(SystemExit) as exc:
        run_mod.main(["--db", str(fixture_db), "--arms"])
    assert exc.value.code == 2
    assert "--arms requires --output-dir" in capsys.readouterr().err
    assert called == []          # nothing ran, so nothing was written anywhere


def test_flag_on_writes_five_files_and_not_the_four(fixture_db, tmp_path, capsys):
    out = tmp_path / "out"
    assert run_mod.main(["--db", str(fixture_db), "--output-dir", str(out), "--arms"]) == 0
    (run_dir,) = list(out.iterdir())
    assert run_dir.name.startswith(c.ARMS_DIR_PREFIX)
    assert sorted(p.name for p in run_dir.iterdir()) == sorted(ARMS)
    assert not list(out.glob("shadow-expectancy-*"))
    assert not any(Path(f).name in NIGHTLY for f in _all_files(out))
    printed = capsys.readouterr().out
    printed.encode("ascii")
    for name in ARMS:
        assert name in printed


def test_flag_off_main_output_unchanged(fixture_db, tmp_path, monkeypatch):
    # (1) main() flag off == run_harness direct, as BYTES after the one named step.
    assert run_mod.main(["--db", str(fixture_db), "--output-dir", str(tmp_path / "m")]) == 0
    direct = run_mod.run_harness(db_path=fixture_db, output_dir=tmp_path / "d")
    (mdir,) = list((tmp_path / "m").iterdir())
    for name, dpath in zip(NIGHTLY, direct, strict=True):
        got, want = (mdir / name).read_bytes(), Path(dpath).read_bytes()
        if name == "manifest.json":
            got, want = _drop_started_iso_utc_line(got), _drop_started_iso_utc_line(want)
        assert got == want, name
    # (2) the --output-dir default moved to None: on the flag-OFF path it still resolves to
    # exports/research (the nightly default is unchanged); captured, not written.
    seen = {}

    def fake(**kw):
        seen.update(kw)
        return ("r", "p", "s", "m")
    monkeypatch.setattr(run_mod, "run_harness", fake)
    assert run_mod.main(["--db", str(fixture_db)]) == 0
    assert seen["output_dir"] == Path("exports/research")
