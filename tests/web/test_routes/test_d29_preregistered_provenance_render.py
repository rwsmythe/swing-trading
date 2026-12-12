"""D29 rider -- the preserved ORIGINAL criterion reaches the three
criterion-rendering SURFACES as PROVENANCE DETAIL (route half).

The VM half lives at tests/metrics/test_d29_preregistered_provenance_render.py;
these need the web ``seeded_db`` fixture, which is scoped to tests/web/.

RD ruling 2026-08-04: a secondary render (detail row / title attribute /
expandable), NOT inline prose beside the live 577-char amendment.
"""
from __future__ import annotations

import re
import sqlite3

import pytest
from fastapi.testclient import TestClient
from markupsafe import escape

from swing.web.app import create_app
from tests.data.test_migration_0034_h1_criteria_amendment import (
    PREREGISTERED_H1_DECISION_CRITERIA,
)
from tests.data.test_migration_0044_h2_criteria_amendment import (
    PREREGISTERED_H2_DECISION_CRITERIA,
)

_PROVENANCE_CLASS = "preregistered-criterion"

# H1 (0034) and H2 (0044) are the amended rows: one provenance block each.
_AMENDED_ORIGINALS = (
    PREREGISTERED_H1_DECISION_CRITERIA,
    PREREGISTERED_H2_DECISION_CRITERIA,
)

_BLOCK_RE = re.compile(
    r"<details class=\"" + _PROVENANCE_CLASS + r"\"([^>]*)>(.*?)</details>",
    re.DOTALL,
)


# ---------------------------------------------------------------------------
# The three surfaces render it as SECONDARY detail, not inline prose
# ---------------------------------------------------------------------------

_SURFACES = (
    "/metrics/tier-comparison",
    "/metrics/deviation-outcome",
    "/metrics/hypothesis-progress",
)


def _fetch(seeded_db, path: str) -> str:
    cfg, cfg_path = seeded_db
    app = create_app(cfg, cfg_path)
    with TestClient(app) as client:
        r = client.get(path)
    assert r.status_code == 200
    return r.text


@pytest.mark.parametrize("path", _SURFACES)
def test_surface_exposes_the_original_behind_a_collapsed_affordance(
    seeded_db, path: str,
):
    html = _fetch(seeded_db, path)
    assert _PROVENANCE_CLASS in html, (
        f"{path} does not expose the preserved original at all"
    )
    # Every affordance is a <details> (collapsed by default -- no `open`
    # attribute), so each original is REACHABLE without being read at a
    # glance beside its amendment. At v44 there are TWO blocks (H1 and H2),
    # so every block is checked -- never just the first one found.
    blocks = list(_BLOCK_RE.finditer(html))
    assert blocks, f"{path}: provenance block is not a <details>"
    assert len(blocks) == html.count(f'class="{_PROVENANCE_CLASS}"'), (
        f"{path}: a provenance marker is not a <details> block"
    )
    for m in blocks:
        assert "open" not in m.group(1)
    # Compare against the PRODUCTION escaper's output (markupsafe is what
    # Jinja autoescaping uses), not the raw text -- '>' renders as '&gt;'.
    rendered = [str(escape(o)) for o in _AMENDED_ORIGINALS]
    for original in rendered:
        assert any(original in m.group(2) for m in blocks), (
            f"{path}: {original!r} is not inside a provenance block"
        )

    # Codex R2 Minor 1: presence-inside-<details> is only a PROXY for the
    # ruling, which says NOT INLINE PROSE. A duplicate inline render would
    # satisfy the proxy. So excise EVERY affordance and assert neither
    # original appears in what remains.
    without_affordance = html
    for m in blocks:
        without_affordance = without_affordance.replace(m.group(0), "")
    for original in rendered:
        assert original not in without_affordance, (
            f"{path}: the superseded criterion also renders OUTSIDE the "
            "collapsed affordance -- that is the inline prose the ruling forbids"
        )


@pytest.mark.parametrize("path", _SURFACES)
def test_surface_renders_one_provenance_block_per_amended_cohort(seeded_db, path: str):
    """Only the AMENDED cohorts get one, one each. Every OTHER registered
    cohort has never been amended (H1 (0034) and H2 (0044) are the amended
    rows), and a block reading "(none)" would be noise on all of them.

    Codex R3 Minor 1: stated registry-neutrally -- the tier surfaces show
    the 4-cohort taxonomy while the progress card renders all 5 registry
    rows, so "three of four" was wrong for one of the three surfaces."""
    html = _fetch(seeded_db, path)
    assert html.count(f'class="{_PROVENANCE_CLASS}"') == 2
    blocks = [m.group(2) for m in _BLOCK_RE.finditer(html)]
    assert len(blocks) == 2
    # OWNED one by H1 and one by H2.
    h1, h2 = (str(escape(o)) for o in _AMENDED_ORIGINALS)
    assert sorted((h1 in b, h2 in b) for b in blocks) == [
        (False, True), (True, False)]
    # No block carries a never-amended row's criterion (read from the DB the
    # surface rendered, never retyped).
    cfg, _ = seeded_db
    ro = sqlite3.connect(f"file:{cfg.paths.db_path.as_posix()}?mode=ro", uri=True)
    try:
        never_amended = [r[0] for r in ro.execute(
            "SELECT decision_criteria FROM hypothesis_registry "
            "WHERE preregistered_decision_criteria IS NULL")]
    finally:
        ro.close()
    assert len(never_amended) == 3
    for criterion in never_amended:
        for b in blocks:
            assert str(escape(criterion)) not in b


@pytest.mark.parametrize("path", _SURFACES)
def test_surface_marks_the_criterion_as_amended_by_migration_0034(
    seeded_db, path: str,
):
    """codex-auto-review: the progress card rendered the AMENDED criterion
    with no indication it had been amended, while its two sibling surfaces
    both carried the 0034 marker.

    The marker is half of the ruling's presentation story -- the amended
    text renders WITH its provenance marker, the original behind the
    collapsed affordance. A test that checked only the collapsed original
    passed while the other half was missing on one of three surfaces.
    """
    html = _fetch(seeded_db, path)
    assert "migration 0034" in html, (
        f"{path} renders the amended criterion without naming the amendment"
    )
