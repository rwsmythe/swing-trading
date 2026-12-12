"""D29 Task 1 — the per-hypothesis intent-facet predicate + its AUTHORITY.

RD's binding design note (ruling ``20260804T053603Z``): the filter's
justification differs by hypothesis. H1's is CRITERION-mandated; every
other cohort's follows from the EPOCH CONTRACT. These tests pin BOTH
groundings separately so a future criterion amendment cannot silently
change what the journal counts.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from swing.data.db import ensure_schema
from swing.data.models import ENTRY_INTENTS
from swing.metrics.cohort_intent import (
    APLUS_BASELINE_COHORT,
    H1_COHORT_CLAUSE,
    H2_COHORT_CLAUSE,
    INTENT_AUTHORITY_CRITERION,
    INTENT_AUTHORITY_EPOCH_CONTRACT,
    INTENT_AUTHORITY_NONE,
    cohort_entry_intent,
    cohort_intent_authority,
    trade_counts_toward_cohort,
)
from tests.data.test_migration_0034_h1_criteria_amendment import (
    AMENDED_H1_DECISION_CRITERIA,
)
from tests.data.test_migration_0044_h2_criteria_amendment import (
    AMENDED_H2_DECISION_CRITERIA,
    AMENDED_H2_SHA256,
    H2_NAME,
)


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    return ensure_schema(tmp_path / "cohort_intent.db")


_NON_H1 = (
    "Near-A+ defensible: extension test",
    "Sub-A+ VCP-not-formed",
    "Capital-blocked: smaller-position test",
    "Broad-watch baseline",
)


# ---------------------------------------------------------------------------
# The CRITERION-mandated half (H1)
# ---------------------------------------------------------------------------

def test_h1_predicate_is_standard_intent_only():
    assert cohort_entry_intent(APLUS_BASELINE_COHORT) == "standard"


def test_h1_predicate_is_grounded_in_the_criterion():
    assert cohort_intent_authority(APLUS_BASELINE_COHORT) == (
        INTENT_AUTHORITY_CRITERION
    )


def test_h1_clause_the_mapping_encodes_is_still_in_the_live_criterion(
    conn: sqlite3.Connection,
):
    """The tripwire against a SILENT re-amendment.

    The H1 predicate is criterion-mandated, so the criterion text must
    keep saying so. If a future amendment drops the COHORT clause, this
    fails and forces a deliberate re-grounding rather than leaving a
    filter whose stated authority no longer says what it claims.

    Codex R7: containment is NOT enough even with the whole clause pinned
    -- a later sentence could contradict it and leave the assertion green.
    So the WHOLE criterion is pinned by equality against the canonical
    amended value, and the clause is separately asserted to be part of it
    (which is what makes the constant the code reads honest).
    """
    (criterion,) = conn.execute(
        "SELECT decision_criteria FROM hypothesis_registry WHERE name = ?",
        (APLUS_BASELINE_COHORT,),
    ).fetchone()
    assert criterion == AMENDED_H1_DECISION_CRITERIA
    assert H1_COHORT_CLAUSE in AMENDED_H1_DECISION_CRITERIA


def test_the_mapping_key_still_names_a_real_registry_row(
    conn: sqlite3.Connection,
):
    """Codex R1 Minor 1 — an unknown name falls through to the epoch-contract
    default, so a RENAME of the H1 row would silently drop its filter.

    The check for that belongs against the LIVE registry, not against a
    second hardcoded list of the five names (which would itself be a mirror
    free to drift). If the row is ever renamed, this fails loudly with the
    mapping still legible, which is the outcome the finding wanted.
    """
    (n,) = conn.execute(
        "SELECT COUNT(*) FROM hypothesis_registry WHERE name = ?",
        (APLUS_BASELINE_COHORT,),
    ).fetchone()
    assert n == 1, (
        f"cohort_intent keys its criterion-mandated predicate on "
        f"{APLUS_BASELINE_COHORT!r}, which matches {n} registry rows"
    )


def test_h1_counts_standard_intent_only():
    assert trade_counts_toward_cohort(
        entry_intent="standard", hypothesis_name=APLUS_BASELINE_COHORT,
    )
    # The live pre-epoch tuition trade (YOU, trade 4) — excluded by the
    # criterion's own COHORT clause.
    assert not trade_counts_toward_cohort(
        entry_intent="hypothesis_test_by_design",
        hypothesis_name=APLUS_BASELINE_COHORT,
    )
    # NULL is a DISTINCT third facet, never coerced to 'standard'
    # (swing/data/models.py ENTRY_INTENTS note) — so an unclassified
    # trade is not a STANDARD-intent trade and does not count.
    assert not trade_counts_toward_cohort(
        entry_intent=None, hypothesis_name=APLUS_BASELINE_COHORT,
    )


# ---------------------------------------------------------------------------
# The EPOCH-CONTRACT half (every other registered hypothesis)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", _NON_H1)
def test_non_h1_cohorts_apply_no_intent_predicate(name: str):
    assert cohort_entry_intent(name) is None


@pytest.mark.parametrize("name", _NON_H1)
def test_non_h1_cohorts_are_grounded_in_the_epoch_contract(name: str):
    assert cohort_intent_authority(name) == INTENT_AUTHORITY_EPOCH_CONTRACT


@pytest.mark.parametrize("name", _NON_H1)
def test_non_h1_cohorts_count_by_design_program_fires(name: str):
    """The forward intent contract names H2/H4 narrow-cohort fires as the
    ONLY legitimate ``by_design`` entries remaining — they are the
    DESIGNED samples of those cohorts, not retired tuition."""
    for intent in ("standard", "hypothesis_test_by_design", None):
        assert trade_counts_toward_cohort(
            entry_intent=intent, hypothesis_name=name,
        )


def test_an_orphan_label_is_narrowed_by_nobody(conn: sqlite3.Connection):
    """Codex R3 Minor 2 -- an ORPHAN label (free text matching no registered
    hypothesis) is governed by NEITHER authority.

    Two separate properties: it is never silently NARROWED (no predicate),
    and it is not falsely attributed to the epoch contract, which is a claim
    about the program's own cohorts. Orphan labels really do occur --
    ``count_per_cohort`` surfaces them by design.
    """
    registered = [
        r[0] for r in conn.execute("SELECT name FROM hypothesis_registry")
    ]
    assert "(unregistered cohort)" not in registered

    assert cohort_entry_intent("(unregistered cohort)") is None
    assert cohort_intent_authority(
        "(unregistered cohort)", registered_names=registered,
    ) == INTENT_AUTHORITY_NONE
    # A REGISTERED non-H1 cohort still answers epoch_contract under the
    # same call shape -- so the orphan answer is about registration, not
    # about passing the argument.
    assert cohort_intent_authority(
        _NON_H1[0], registered_names=registered,
    ) == INTENT_AUTHORITY_EPOCH_CONTRACT


def test_a_stale_h1_key_answers_none_not_criterion():
    """Codex R4 -- registration is checked BEFORE the criterion mapping.

    The mapping is a local constant; the registry is the authority. If H1's
    row were renamed or lost, the stale key would still sit in the mapping,
    and a criterion-first check would answer ``criterion`` for a name that
    no longer HAS a criterion -- the precise case INTENT_AUTHORITY_NONE
    exists to report, defeated exactly when it matters.
    """
    assert cohort_intent_authority(
        APLUS_BASELINE_COHORT, registered_names=[],
    ) == INTENT_AUTHORITY_NONE
    # ... and it is still `criterion` while the row IS registered.
    assert cohort_intent_authority(
        APLUS_BASELINE_COHORT, registered_names=[APLUS_BASELINE_COHORT],
    ) == INTENT_AUTHORITY_CRITERION


# ---------------------------------------------------------------------------
# Shape guards
# ---------------------------------------------------------------------------

def test_every_mandated_value_is_a_real_schema_enum_member():
    """The mapping never emits the ``'__unclassified__'`` SQL sentinel —
    the cohort selector's sentinel is a caller-side convention, not a
    value this policy module produces."""
    for name in (APLUS_BASELINE_COHORT, *_NON_H1):
        value = cohort_entry_intent(name)
        assert value is None or value in ENTRY_INTENTS


# ---------------------------------------------------------------------------
# H2 since migration 0044 (RD ruling L-RD-R0, conditions 1-4): the criterion
# RESTATES its cohort in its own words; the predicate stays epoch-contract-
# grounded and the reader table is PINNED as the amendment-date semantics.
# ---------------------------------------------------------------------------

def _registered_names(conn: sqlite3.Connection) -> list[str]:
    return [r[0] for r in conn.execute(
        "SELECT name FROM hypothesis_registry ORDER BY id")]


def test_h2_has_no_mandated_entry_and_stays_epoch_contract(
    conn: sqlite3.Connection,
):
    """C1 (RD condition 1). NO behaviour change: H2 gets no
    ``_CRITERION_MANDATED_INTENT`` entry and answers ``epoch_contract`` on
    both call shapes (registered_names from the HEAD DB's live five)."""
    from swing.metrics.cohort_intent import _CRITERION_MANDATED_INTENT

    names = _registered_names(conn)
    assert len(names) == 5 and H2_NAME in names
    assert H2_NAME not in _CRITERION_MANDATED_INTENT
    assert cohort_intent_authority(H2_NAME) == INTENT_AUTHORITY_EPOCH_CONTRACT
    assert cohort_intent_authority(H2_NAME, registered_names=names) == (
        INTENT_AUTHORITY_EPOCH_CONTRACT
    )
    assert cohort_entry_intent(H2_NAME) is None
    assert cohort_entry_intent(H2_NAME, registered_names=names) is None


def test_h2_clause_is_the_whole_sentence_of_the_live_criterion(
    conn: sqlite3.Connection,
):
    """C2 (RD condition 2). The WHOLE criterion is equal to the pinned 886
    bytes (H1's Codex-R7 rule: containment alone lets a later sentence
    contradict the clause), and the constant is the WHOLE cohort sentence --
    derived from the row, from ``COHORT:`` to its first full stop, never
    retyped -- not a phrase from it."""
    import hashlib

    (criterion,) = conn.execute(
        "SELECT decision_criteria FROM hypothesis_registry WHERE name = ?",
        (H2_NAME,),
    ).fetchone()
    assert criterion == AMENDED_H2_DECISION_CRITERIA
    assert hashlib.sha256(criterion.encode("utf-8")).hexdigest() == (
        AMENDED_H2_SHA256
    )
    assert H2_COHORT_CLAUSE in criterion
    assert H2_COHORT_CLAUSE.startswith("COHORT: the 10 are")
    assert H2_COHORT_CLAUSE.endswith("the pre-epoch trade 14 is included.")
    start = criterion.index("COHORT:")
    derived = criterion[start:criterion.index(".", start) + 1]
    assert derived == H2_COHORT_CLAUSE


def test_h2_reader_table_is_the_amendment_date_semantics():
    """C3 (RD conditions 3 + 4). The table is PRODUCED by the real reader
    call, never copied. It pins the semantics on the amendment date: H2's
    criterion counts the cohort "as the registry reader counts them on the
    amendment date". A red here is a V2.1 section VII.F matter for RD and
    the operator -- never an edit to this test or to the sentence (RD's STOP
    condition). The enum is asserted first, so a new intent value fails
    here and forces that decision rather than passing unexamined."""
    values = sorted(ENTRY_INTENTS) + [None]
    assert set(values) == {
        "standard", "hypothesis_test_by_design", "unintended_execution", None,
    }
    produced = {
        v: trade_counts_toward_cohort(entry_intent=v, hypothesis_name=H2_NAME)
        for v in values
    }
    assert produced == {
        "standard": True,
        "hypothesis_test_by_design": True,
        None: True,
        "unintended_execution": False,
    }


@pytest.fixture
def h2_cfg(tmp_path: Path):
    from dataclasses import replace as dc_replace

    from swing.config import load as load_config

    db_path = tmp_path / "h2_reader.db"
    ensure_schema(db_path).close()
    base = load_config(Path("swing.config.toml"))
    return dc_replace(base, paths=dc_replace(base.paths, db_path=db_path))


def test_h2_sql_reader_counts_the_same_table(h2_cfg):
    """C4 (RD condition 4, SQL half; R1-02). The GOVERNED call shape of
    ``swing/metrics/tier.py`` (the progress readers) returns exactly the
    three non-unintended trades. The fourth is moved to
    ``unintended_execution`` through its ONE real writer, with its evidence
    row. ``count_per_cohort`` is asserted separately and labelled
    OBSERVATIONAL: it carries no intent facet by design
    (``swing/metrics/cohort.py``, its D29 docstring)."""
    from swing.metrics.cohort import count_per_cohort, list_closed_trades_for_cohort
    from swing.metrics.cohort_intent import cohort_excluded_entry_intents
    from tests.metrics.test_22b_cohort_exclusion import _attest, _seed

    conn = sqlite3.connect(h2_cfg.paths.db_path)
    try:
        _seed(conn, trade_id=1, ticker="AAA", label=H2_NAME,
              entry_intent="standard")
        _seed(conn, trade_id=2, ticker="BBB", label=H2_NAME,
              entry_intent="hypothesis_test_by_design")
        _seed(conn, trade_id=3, ticker="CCC", label=H2_NAME, entry_intent=None)
        _seed(conn, trade_id=4, ticker="DDD", label=H2_NAME, entry_intent=None)
        _attest(h2_cfg, 4)
        assert conn.execute(
            "SELECT entry_intent FROM trades WHERE id = 4").fetchone() == (
                "unintended_execution",)
        names = _registered_names(conn)
        governed = list_closed_trades_for_cohort(
            conn,
            hypothesis_label=H2_NAME,
            entry_intent=cohort_entry_intent(H2_NAME, registered_names=names),
            exclude_entry_intents=cohort_excluded_entry_intents(
                H2_NAME, registered_names=names),
        )
        assert sorted(t.id for t in governed) == [1, 2, 3]
        # OBSERVATIONAL, not governance: every labelled closed trade.
        assert count_per_cohort(conn)[H2_NAME] == 4
    finally:
        conn.close()


def test_grounding_two_docstring_says_what_rd_ruled():
    """C5 (RD condition 3; R1-07). Both docstrings that state the grounding
    say it truthfully at v44: H2's criterion RESTATES its cohort since
    migration 0044 without becoming its authority, and H3/H4/H5's criteria
    still say nothing about intent."""
    import swing.metrics.cohort_intent as mod

    doc = " ".join(mod.__doc__.split())
    assert ("Their criteria say nothing about intent, so their predicate "
            "follows") not in doc
    for needle in ("H3's, H4's and H5's criteria say nothing about intent",
                   "since migration 0044", "RESTATES", "amendment date",
                   "section VII.F"):
        assert needle in doc, needle
    auth = " ".join(mod.cohort_intent_authority.__doc__.split())
    assert "names the cohort clause" not in auth
    assert "_CRITERION_MANDATED_INTENT" in auth
    assert "including H2" in auth
