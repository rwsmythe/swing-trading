"""The arms artifact (plan section 7): exact CSV headers, ASCII-only files, the manifest keys.

The arms run writes its OWN directory and files and never the four nightly files (brief 1.2).
Real rows from real_arms_rows.py."""
from __future__ import annotations

import csv
import json

import pytest

from research.harness.shadow_expectancy import constants as c
from research.harness.shadow_expectancy.arms import run_arms
from research.harness.shadow_expectancy.output import RESULTS_HEADER
from research.harness.shadow_expectancy.run import run_harness
from tests.research.shadow_expectancy import real_arms_rows
from tests.research.shadow_expectancy.testkit import make_db

ARMS_FILES = ("arms_results.csv", "arms_per_session.csv", "arms_paired.csv", "arms_summary.md",
              "arms_manifest.json")

# Plan section 7, in order (literal here, so a header drift in output.py is a red test).
WANT_RESULTS = ("arm",) + RESULTS_HEADER + (
    "stop", "risk_per_share", "holding_sessions", "forward_sessions", "depth_bucket",
    "log_state", "mtm_r", "mtm_r_favorable", "closed_only_r", "closed_only_r_favorable",
    "entry_bar_stop_touched", "stopped_on_entry_bar", "latched_2r_session",
    "ma_existed_at_latch", "entry_bar_reached_1r", "entry_bar_latched_2r")
WANT_PER_SESSION = ("arm", "ticker", "hypothesis", "action", "qty", "price", "price_favorable",
                    "session")
WANT_PAIRED = ("pair", "run_id", "ticker", "hypothesis", "forward_sessions", "depth_bucket",
               "log_state", "left_terminal", "right_terminal", "left_mtm_r", "right_mtm_r",
               "diff_mtm_r", "both_closed", "diff_closed_only_r")


@pytest.fixture(scope="module")
def fixture_db(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("arms_out_db")
    conn = make_db(tmp)
    real_arms_rows.seed(conn)
    conn.close()
    return tmp / "t.db"


@pytest.fixture(scope="module")
def written(fixture_db, tmp_path_factory):
    art = run_arms(db_path=fixture_db, output_dir=tmp_path_factory.mktemp("arms_written"))
    return art


def _header(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return tuple(next(csv.reader(fh)))


def test_arms_headers_exact(written, fixture_db, tmp_path):
    """The three CSV headers equal section 7 in order, as tuples AND as the written files' first
    lines. Also: the WRITTEN arm-A rows, projected onto RESULTS_HEADER, equal results.csv's rows
    for the same DB (brief 1.4 on the files, the check lock1_proof step 5 makes live)."""
    from research.harness.shadow_expectancy import output
    assert output.ARMS_RESULTS_HEADER == WANT_RESULTS
    assert output.ARMS_PER_SESSION_HEADER == WANT_PER_SESSION
    assert output.ARMS_PAIRED_HEADER == WANT_PAIRED
    d = written.paths["dir"]
    assert d.name.startswith(c.ARMS_DIR_PREFIX)
    assert _header(d / "arms_results.csv") == WANT_RESULTS
    assert _header(d / "arms_per_session.csv") == WANT_PER_SESSION
    assert _header(d / "arms_paired.csv") == WANT_PAIRED

    results, *_ = run_harness(db_path=fixture_db, output_dir=tmp_path)
    with open(results, encoding="utf-8", newline="") as fh:
        nightly = list(csv.DictReader(fh))
    with open(d / "arms_results.csv", encoding="utf-8", newline="") as fh:
        arm_a = [{k: r[k] for k in RESULTS_HEADER} for r in csv.DictReader(fh) if r["arm"] == "A"]
    assert arm_a == nightly and len(nightly) == 10


def test_arms_files_ascii(written):
    d = written.paths["dir"]
    assert sorted(p.name for p in d.iterdir()) == sorted(ARMS_FILES)
    for name in ARMS_FILES:
        (d / name).read_bytes().decode("ascii")      # raises on any non-ASCII byte
    summary = (d / "arms_summary.md").read_text(encoding="ascii")
    for line in (
        "B minus A is the candidate stop with everything it moves (breakeven and MA-staging "
        "prices), not a pure stop swap.",
        "Arm C closed_only is a resolution-speed number; never read it alone.",
        "Decision-grade for C: mtm_at_horizon and the paired C-B mtm on >= 60 forward sessions, "
        "open share beside each.",
        "The log stops observing 90 sessions after detection; the demand's 126-session horizon "
        "does not exist on this log.",
        "UNDETERMINED is the read's call under the v2.2 gate; this file prints its inputs.",
        "No arm-B or arm-C number is quoted before RD's golden gate.",
    ):
        assert line in summary, line


def test_arms_manifest_keys(written):
    m = json.loads((written.paths["dir"] / "arms_manifest.json").read_text(encoding="ascii"))
    for key in ("harness_version", "arms_contract_version", "source", "started_iso_utc",
                "params", "funnel_by_arm", "scorecard_by_arm", "primaries", "age_brackets",
                "open_split", "paired", "counts", "l2_lock_preserved"):
        assert key in m, key
    assert m["l2_lock_preserved"] is True
    assert m["arms_contract_version"] == 1
    assert set(m["params"]["arm_policies"]) == {"A", "B", "C"}
    assert set(m["counts"]) == {"pre_ma_latch", "entry_bar", "ruling8"}
    prim = m["primaries"]["B"]["Broad-watch baseline"]
    for scen in ("closed_only", "mtm_at_horizon"):
        assert "ruling8_minus1r_mean" in prim[scen]["all"]
    for pair in ("B-A", "C-B"):
        assert "ruling8_minus1r_mean" in m["paired"][pair]["Broad-watch baseline"]["all"]
    # L-RD-E1 condition 2: the log-state rule in ONE line beside the open split (manifest + summary)
    from research.harness.shadow_expectancy.arms import OPEN_SPLIT_RULE
    assert m["open_split_rule"] == OPEN_SPLIT_RULE and len(OPEN_SPLIT_RULE.splitlines()) == 1
    assert "EVERY" in OPEN_SPLIT_RULE and "LOG_EXTENDING" in OPEN_SPLIT_RULE
    summary = (written.paths["dir"] / "arms_summary.md").read_text(encoding="ascii")
    assert OPEN_SPLIT_RULE in summary
    # sorted keys, as the nightly manifest is written
    text = (written.paths["dir"] / "arms_manifest.json").read_text(encoding="ascii")
    assert text == json.dumps(m, indent=2, sort_keys=True) + "\n"
