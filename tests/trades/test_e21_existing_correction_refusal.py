"""D108 E21 (`L-CHARC-U6`): the once-per-trade refusal's tail when the
request cites the SAME candidate the stored row cites.

`_existing_correction_refusal` composed " -- not <the request's candidate>"
for every stored kind, so a request citing the very candidate the stored row
cites read "which cites candidate 21926 ... -- not candidate 21926": false
on its face. RULE, for EVERY stored kind: when the request's candidate id
equals the stored row's `cited_candidate_id` (compared as integers; a value
that is not an integer takes the unequal branch) the tail is " -- the same
candidate this request cites" and the sentence after it is unchanged; when
they differ every tail stays exactly as it was at `c4046085`.

(iii) below: one different-id refusal per stored kind, each EXPECTED string
copied byte for byte from the capture plugin's record of the real call on
`8714084c` (`swing/` identical to `c4046085`): kind 3 from
`test_c10_the_once_per_trade_refusal_names_kind_3s_citation`, kind 2 from
`test_1n_replay_is_already_applied_even_with_no_reason`, kind 1 from
`test_a_DIFFERENT_citation_on_a_corrected_trade_is_refused`. The stored rows
are stand-ins carrying exactly the fields the function reads; the real paths
are pinned by those tests and by the equal-id pins (item 1, the E3 pin).
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from swing.data.models import (
    PROVENANCE_CORRECTION_KIND_FILL_UNSET,
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE,
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET,
)
from swing.trades.cohort_provenance_correction import (
    _existing_correction_refusal,
)

V1 = (" V1 records provenance ONCE per trade and there is no supersession "
      "path: re-deciding provenance is a different authority question.")


def _stored(kind: str, *, cand: int, tier: str, rec: int | None = None,
            session: str | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        correction_kind=kind, cited_candidate_id=cand,
        cited_daily_recommendation_id=rec, entry_fill_session_date=session,
        provenance_correction_id=1, admission_tier=tier)


KIND1 = _stored(PROVENANCE_CORRECTION_KIND_FILL_UNSET, cand=1,
                tier="last_word", rec=1)
KIND2 = _stored(PROVENANCE_CORRECTION_KIND_WATCH_FIRE, cand=15901,
                tier="last_fire")
KIND3 = _stored(PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET, cand=21926,
                tier="last_fire", session="2026-12-10")

HEAD1 = ("trade 1 already has provenance correction 1 (correction_kind "
         "fill_unset_provenance, admission tier last_word), which cites "
         "candidate 1 and daily_recommendations row 1")
HEAD2 = ("trade 29 already has provenance correction 1 (correction_kind "
         "watch_fire_relabel, admission tier last_fire), which cites "
         "candidate 15901 and no daily_recommendations row")
HEAD3 = ("trade 31 already has provenance correction 1 (correction_kind "
         "watch_fire_fill_unset, admission tier last_fire), which cites the "
         "bounded watch fire candidate 21926 (read by the entry-night "
         "resolver at the fill session 2026-12-10) and no "
         "daily_recommendations row")


# (iii) one different-id refusal per stored kind, byte-unchanged from c4046085.
@pytest.mark.parametrize(("stored", "trade", "asked", "asked_id", "expected"), [
    (KIND1, 1, "candidate 2 / row 2", 2,
     HEAD1 + " -- not candidate 2 / row 2." + V1),
    (KIND2, 29, "the watch fire candidate 15811", 15811,
     HEAD2 + " -- not the watch fire candidate 15811." + V1),
    (KIND3, 31, "the watch fire candidate 22294 (watch_fire_fill_unset)", 22294,
     HEAD3 + " -- not candidate 22294, which this request cites." + V1),
], ids=["stored-kind-1", "stored-kind-2", "stored-kind-3"])
def test_e21_iii_a_different_id_refusal_is_byte_unchanged(
        stored, trade, asked, asked_id, expected) -> None:
    assert _existing_correction_refusal(
        stored, trade_id=trade, asked=asked,
        asked_candidate_id=asked_id) == expected


# The equal-id branch, every stored kind and every caller's `asked` words.
@pytest.mark.parametrize(("stored", "trade", "head", "asked"), [
    (KIND1, 1, HEAD1, "candidate 1 / row 7"),
    (KIND1, 1, HEAD1, "the watch fire candidate 1"),
    (KIND2, 29, HEAD2, "candidate 15901 / row 1"),
    (KIND2, 29, HEAD2, "the watch fire candidate 15901 (watch_fire_fill_unset)"),
    (KIND3, 31, HEAD3, "candidate 21926 / row 7"),
    (KIND3, 31, HEAD3, "the watch fire candidate 21926"),
], ids=["k1-two-id", "k1-fire", "k2-two-id", "k2-kind3-caller", "k3-two-id",
        "k3-fire"])
def test_e21_an_equal_id_request_is_told_it_cites_the_same_candidate(
        stored, trade, head, asked) -> None:
    text = _existing_correction_refusal(
        stored, trade_id=trade, asked=asked,
        asked_candidate_id=stored.cited_candidate_id)
    assert text == head + " -- the same candidate this request cites." + V1
    assert " -- not " not in text


@pytest.mark.parametrize("asked_id", ["21926", 21926.0, True, None])
def test_e21_a_non_integer_takes_the_unequal_branch(asked_id) -> None:
    """Compared as INTEGERS: a string, a float, a bool or None never
    counts as the same candidate, whatever it would compare equal to."""
    text = _existing_correction_refusal(
        KIND3, trade_id=31, asked="x", asked_candidate_id=asked_id)
    assert text == (HEAD3 + f" -- not candidate {asked_id}, which this "
                    "request cites." + V1)


def test_e21_a_bool_stored_id_takes_the_unequal_branch() -> None:
    stored = _stored(PROVENANCE_CORRECTION_KIND_FILL_UNSET, cand=True,
                     tier="last_word", rec=1)
    text = _existing_correction_refusal(
        stored, trade_id=1, asked="candidate 1 / row 1", asked_candidate_id=1)
    assert text.endswith(" -- not candidate 1 / row 1." + V1)
