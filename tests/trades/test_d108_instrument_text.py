"""D108 A8 -- the deletion and the instrument text (plan 5.6 G1, G2).

G1: origin's latest-complete-run helper is DELETED, and no line under
`swing/`, `tests/` or `scripts/` names it (11 lines at `5bc1e693`). The name
is assembled from parts here so this file does not match its own scan.

G2 (#31): the latch module's text says what the ordinary chain does TODAY --
it reads the entry date's night -- and no longer claims it reads "the latest
run". PRE-FIX: the module docstring named the helper and two log texts said
"the latest run's candidate".
"""
from __future__ import annotations

import inspect
from pathlib import Path

import swing.trades.latched_origin as latched_origin
import swing.trades.origin as origin

_HELPER = "_latest_complete_" + "evaluation_run_id"
_REPO = Path(__file__).resolve().parents[2]


def test_g1_the_helper_is_deleted_and_named_nowhere():
    assert not hasattr(origin, _HELPER)
    hits = []
    for top in ("swing", "tests", "scripts"):
        for path in (_REPO / top).rglob("*.py"):
            text = path.read_text(encoding="utf-8", errors="replace")
            hits.extend(f"{path.relative_to(_REPO)}:{n}"
                        for n, line in enumerate(text.splitlines(), 1)
                        if _HELPER in line)
    assert hits == []


def test_g2_the_latch_module_says_what_the_ordinary_chain_reads_today():
    doc = latched_origin.__doc__ or ""
    assert "ENTRY\nDATE's night" in doc or "ENTRY DATE's night" in doc
    assert _HELPER not in doc
    source = inspect.getsource(latched_origin)
    assert "latest run's" not in source
    # The two log texts (the undecodable envelope; the absent envelope) now
    # name the ordinary chain's night; each phrase sits inside one literal.
    assert source.count("candidate (the entry date's night)") == 2
