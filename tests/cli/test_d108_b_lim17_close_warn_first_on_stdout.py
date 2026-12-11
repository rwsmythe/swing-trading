"""D108 Reviewer A R2-1 -- the 22-F close warning first on stdout.

THE LIMITATION (CHARC 20261211T210606Z, accepted; plan section 6, item 17):
when ``conn.close()`` fails after a durable fire-mode apply AND stderr writes
raise while stdout still works, the 22-F sink (``_echo_either_sink``,
``prefer_err=True``) falls back to stdout, so stdout's FIRST line is
"WARN: the write IS recorded; ..." and the detected-kind line is SECOND. Every
line still prints, the exit is 0 and the row is durable; only order is lost,
under two faults at once, and the line that takes first place is the one the
22-F fallback exists to deliver. The first-line rule (``L-F12`` = D, K1/K2)
holds on stdout whenever the warning has a working stderr or does not fire --
that case is the R1-2 pin in
``test_correct_cohort_provenance_fire_fill_unset.py``, untouched.

THE PIN. GREEN ON ARRIVAL, BY DESIGN: it pins ACCEPTED behaviour, so the
measurement it records (``u8/r2-1-probe.txt``, Reviewer A round 2) is the
contract until the limitation reopens: a consumer that parses this command's
first line, or a change to the 22-F sink's fallback. A red here means one of
those happened; it is a question for CHARC, not a test to re-baseline.
"""
from __future__ import annotations

import sqlite3

from swing.cli import main
from tests.cli.test_correct_cohort_provenance_fire_fill_unset import (
    KIND3,
    LINE_31,
    MGNI_FIRE_ID,
    REASON,
    _fire,
    _rows,
    _seed_31,
    _setup,
)

WARN = "WARN: the write IS recorded; the connection close failed: "


def test_lim17_a_failed_close_and_a_raising_stderr_put_the_22f_warn_first_on_stdout(
        tmp_path, monkeypatch) -> None:
    import click

    from tests._22f_proxies import FailingVerbsConn, patch_conn_opener

    runner, cfg, db = _setup(tmp_path, monkeypatch)
    _seed_31(db)
    built = patch_conn_opener(
        monkeypatch, "swing.data.db.connect",
        lambda real: FailingVerbsConn(real, fail_close=True))
    real_echo = click.echo

    def echo(message=None, file=None, nl=True, err=False, color=None):
        # every stderr WRITE raises (a pipe whose reader has gone); stdout works
        if err:
            raise BrokenPipeError("stderr gone")
        return real_echo(message, file=file, nl=nl, err=err, color=color)

    monkeypatch.setattr(click, "echo", echo)
    r = runner.invoke(main, _fire(cfg, "--reason", REASON))
    assert sum(p.calls["close"] for p in built) >= 1
    assert r.exit_code == 0, (r.output, repr(r.exception))
    out = r.stdout.splitlines()
    # the accepted order: the 22-F warning, THEN the detected kind, THEN the report
    assert out[0].startswith(WARN), out[:3]
    assert out[1] == LINE_31
    assert out[2] == "provenance correction 1 applied to trade 31."
    assert r.stderr == ""
    # durable, read on a fresh connection
    assert _rows(db) == [(KIND3, "last_fire", MGNI_FIRE_ID)]
    with sqlite3.connect(db) as fresh:
        assert fresh.execute(
            "SELECT COUNT(*) FROM provenance_corrections WHERE trade_id = 31"
        ).fetchone() == (1,)
