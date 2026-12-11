"""Demand C -- the audited cohort-key provenance-correction surface.

Writes the three cohort keys -- ``trades.hypothesis_label``,
``trades.candidate_id``, ``trades.trade_origin`` -- on ONE trade, deriving
every written value from a STRUCTURALLY CITED pair of contemporaneous pipeline
records, and recording the correction in ``provenance_corrections``, whose
schema refuses a correction without its citation.

**RD's evidence rule is the binding constraint.** A cohort key may be written
only from the framework's OWN contemporaneous record. Two consequences shape
every line below: the operator supplies no VALUE (only two row ids and a
reason, so free-typing is unrepresentable rather than refused), and no value
may be COMPOSED from sibling rows -- reading trades 17/18's clean
``'A+ baseline (aplus)'`` off the cohort would be a cohort VOTE, which is why
this surface writes the label the FRAMEWORK's own builder produces for the
CITED candidate, suffix and all.

THE PLAN-WIDE SELECTION RULE (found at three separate sites over three review
rounds, so it is stated once and applied everywhere): **no SQL predicate here
may filter, order or limit on an unconstrained TEXT timestamp.** Every
timestamp this module reads -- ``evaluation_runs.run_ts`` /
``action_session_date``, ``daily_recommendations.action_session_date``,
``fills.fill_datetime``, ``pipeline_runs.finished_ts``,
``hypothesis_status_history.effective_from`` / ``effective_to`` /
``recorded_at`` -- is bare ``TEXT``. A lexical comparison over one of those
does not order them by time, and worse, a malformed row that a
``WHERE``/``ORDER BY``/``LIMIT`` excludes NEVER REACHES THE VALIDATOR. Verified
on the production shapes: ``'2026-08-12T16:00:00' < '20260811T160000'`` is
True, so ``get_authoritative_entry_fill``'s ``ORDER BY fill_datetime ASC LIMIT
1`` returns the LATER row as "earliest" when a schema-legal basic-form row
exists -- handing the gate a day-later, MORE PERMISSIVE anchor. So: LOAD all
candidate rows unfiltered, VALIDATE every timestamp on every loaded row,
REFUSE the whole operation on any malformed one, THEN filter, order and select
in Python on PARSED values.

Transaction contract (CLAUDE.md): the outer function ALWAYS owns
``BEGIN IMMEDIATE`` / COMMIT / ROLLBACK and REJECTS a caller-held transaction
-- never auto-detects, because an auto-detect guard re-introduces the race the
explicit lock closed. The inner never commits, so a future flow can compose it
under a SAVEPOINT.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import sqlite3
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from datetime import date as _date
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from zoneinfo import ZoneInfo

from swing.data.models import (
    PROVENANCE_ADMISSION_TIER_LAST_FIRE,
    PROVENANCE_ADMISSION_TIER_LAST_WORD,
    PROVENANCE_ADMISSION_TIER_LATCH,
    PROVENANCE_ADMISSION_TIER_LATCH_TIER2,
    PROVENANCE_APPLIED_ORIGIN_BY_KIND,
    PROVENANCE_CITED_BUCKET_BY_KIND,
    PROVENANCE_CORRECTED_FIELDS,
    PROVENANCE_CORRECTED_FIELDS_BY_KIND,
    PROVENANCE_CORRECTION_APPLIED_BY,
    PROVENANCE_CORRECTION_KIND_FILL_UNSET,
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE,
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET,
    PROVENANCE_KINDS_CITING_NO_RECOMMENDATION,
    PROVENANCE_WATCH_FIRE_CORRECTED_FIELDS,
    PROVENANCE_WATCH_FIRE_ENTRY_INTENT,
    PROVENANCE_WATCH_FIRE_ORIGIN,
    ProvenanceCorrection,
)
from swing.data.repos.candidates import (
    fetch_candidate_by_id,
    get_evaluation_run_by_id,
)
from swing.data.repos.recommendations import get_daily_recommendation_by_id
from swing.data.repos.trades import get_trade
from swing.evaluation.dates import PIPELINE_LOCAL_TIMEZONE, is_trading_session

# `resolve_latched_provenance` is imported MODULE-LEVEL, deliberately.
# `latched_origin` imports THIS module only from inside a function body, so
# there is no cycle; and a module-level binding is what lets a test SUBSTITUTE
# the resolver to pin the arguments this surface passes it (case 17's exclusion
# set) and the transaction it holds while calling it (AL-2). A function-local
# import would make both unpinnable.
from swing.trades.entry import log_contained_note
from swing.trades.frozen_value_evidence import (
    REMOTE_REF,
    PreflightResult,
    Tier2Request,
    run_preflight,
)
from swing.trades.latched_origin import resolve_latched_provenance

log = logging.getLogger(__name__)

__all__ = [
    "APLUS_BUCKET",
    "COHORT_CORRECTED_FIELDS",
    "DERIVATION_RULE_DEPENDENCIES",
    "DERIVATION_RULE_HISTORY",
    "DERIVATION_RULE_SOURCE_SHA256",
    "DERIVATION_RULE_VERSION",
    "REQUIRED_RECOMMENDATION",
    "UNSET_TRADE_ORIGIN",
    "CallerHeldTransactionError",
    "CohortProvenanceCorrectionError",
    "CohortProvenanceCorrectionPreview",
    "CohortProvenanceCorrectionResult",
    "FireCorrectionDetection",
    "ProvenanceCorrectionReport",
    "WATCH_FIRE_BUCKET",
    "correct_cohort_provenance",
    "correct_fire_provenance",
    "correct_watch_fire_fill_unset",
    "correct_watch_fire_label",
    "preview_cohort_provenance_correction",
    "preview_fire_correction",
    "preview_watch_fire_fill_unset",
    "preview_watch_fire_label",
    "read_provenance_corrections",
]

# The manifest of what ONE correction touches -- imported from `models.py`
# rather than re-spelled, so there is exactly one copy (#11).
COHORT_CORRECTED_FIELDS: tuple[str, ...] = PROVENANCE_CORRECTED_FIELDS

# `bucket='aplus'` is the BOUNDARY OF WHAT IS DERIVABLE, not a convenience
# restriction. `origin.py:69-72` maps `watch` to `pipeline_watch_hyp_recs` OR
# `pipeline_watch_manual` according to `entry_path`, and `entry_path` is an
# in-process enum persisted NOWHERE -- so for a watch candidate the framework's
# own record cannot say which origin is true and a correction would have to
# COMPOSE the value. Only `aplus` is a total function of the persisted row.
APLUS_BUCKET = "aplus"

# A `near_trigger` row says "watching, approaching"; it is not the framework
# recording a DECISION for that session, and 58 of the 182 live DR rows (every
# one a `near_trigger`) have no candidate row in their own run at all.
REQUIRED_RECOMMENDATION = "today_decision"

# The state all three cohort keys must currently be in. This surface FILLS
# empty provenance; it does not re-decide provenance the framework recorded.
UNSET_TRADE_ORIGIN = "manual_off_pipeline"

# The ±24h band around either window bound inside which a wrong-by-hours zone
# conversion could flip the verdict. A naive stamp carries no zone and nothing
# records where the box was when it was written, so inside the band the honest
# answer is to decline rather than to guess.
CLOCK_MARGIN = timedelta(hours=24)


def _applied_at_now() -> str:
    """The audit stamp, taken by THIS surface and by nobody else."""
    from swing.trades.reconciliation_auto_correct import _utc_now_iso_ms

    return _utc_now_iso_ms()


# The seam a test patches for determinism. It is a module attribute rather
# than a parameter precisely so it is not part of the PUBLIC surface: an audit
# time a caller can supply is an audit time a caller can falsify.
_APPLIED_AT_CLOCK = _applied_at_now


# 22-A2 (E-18): an ALREADY-APPLIED re-run that supplied tier-2 evidence returns
# the existing id (SELECT-first) and says where the evidence IS judged -- the
# read-time replay -- so the input is never silently ignored.
TIER2_ALREADY_APPLIED_NOTE = (
    "already applied; evidence not re-evaluated here -- the read-time verdict "
    "is on journal provenance-corrections")

# 22-A2 (R0.10 encoding 3): supplied evidence with NO latch order to escape.
TIER2_NO_LATCH_REFUSAL = (
    "no accepted latch order: tier-2 evidence is admissible only as rung 9's "
    "escape on a pre-barrier linked mandate")


def _preflight_now_utc() -> datetime:
    """The tier-2 preflight's reflog-age reference (recorded-only), read off
    THIS surface's own audit clock -- never supplied by a caller."""
    return datetime.fromisoformat(_APPLIED_AT_CLOCK()).replace(tzinfo=UTC)


# The EXACT naive-ISO grammar every timestamp this module reads must satisfy:
# `YYYY-MM-DDTHH:MM:SS` with an optional fractional part, a LITERAL `T`, no
# offset, no `Z`, and no surrounding whitespace. Anchored at both ends.
_NAIVE_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?$")

# An offset or `Z` suffix, detected SEPARATELY so it earns its own
# unsupported-representation message rather than a generic grammar one.
_OFFSET_SUFFIX_RE = re.compile(r"([Zz]|[+-]\d{2}:?\d{2})$")

# THE DERIVATION RULE, PINNED RATHER THAN PROMISED.
#
# `_descriptive_label`'s format and `_non_pass_criterion_names`'s
# `na`-counts-as-non-pass semantics are CODE, not data, so no FK can anchor
# them. A version constant that "is bumped by hand when either changes" would
# be gotcha #31 -- an unenforceable promise about future discipline, and
# `_descriptive_label`'s own docstring even invites the drift ("the descriptive
# suffix may evolve"). Two corrections would then claim the same derivation
# version while using different rules.
#
# So the version is paired with a sha256 of both functions' SOURCE, asserted by
# a test. Changing either function fails that test until the hash AND the
# version move in the same commit. This is the project's own idiom -- the H1
# amendment text is pinned by sha256 for exactly this reason.
# A CHECKED-IN (version, digest) HISTORY, not a bare pair (Codex R2 Minor 6).
# A lone constant plus a lone digest lets a maintainer change the builder and
# update ONLY the digest -- the test goes green while two different rules share
# one audit version, which is the exact failure the pin was added to prevent.
# The history is append-only and both columns are asserted UNIQUE, so a new
# digest can only be recorded alongside a NEW version.
#
# AND IT COVERS EVERY FUNCTION THAT DECIDES THE STORED VALUE (Codex R4 Major
# 4). The first digest covered only `_descriptive_label` and
# `_non_pass_criterion_names` -- but the written label ALSO passes through
# `canonicalize_hypothesis_label`, and WHICH hypothesis is selected comes from
# `match_candidate_to_hypotheses` and the `_aplus_baseline_match` predicate.
# Changing the canonicalizer could therefore change every stored label while
# the pin stayed green and new corrections kept claiming the same version.
# That is REACHABLE AFTER A ROUTINE CODE UPGRADE, which is the one class a pin
# like this exists for.
# AND ITS SHAPE IS A DEPENDENCY MANIFEST, NOT A FUNCTION LIST (Codex R5 Major
# 4). This pin has now been widened three times -- functions, then selection
# and canonicalization, then the CONSTANTS those functions read -- and a
# fourth widening would be the wrong move: hashing function SOURCE cannot see
# a value the source merely NAMES, so `H_APLUS_BASELINE` could be re-spelled,
# selecting a different registry row, without moving the digest by one bit.
# The manifest makes the dependency set an EXPLICIT, EDITABLE ROSTER.
#
# AND THAT WAS NOT ENOUGH ON ITS OWN. Its first outing shipped with TWO HOLES:
# `_derive` -- the function that SELECTS the match and CONSTRUCTS the stored
# label -- was absent, and so were three of the sibling matcher predicates. A
# routine upgrade to `_derive`'s label transformation, or to an omitted
# predicate such that a different hypothesis becomes the sole match, would
# change the written label while the digest stayed put, and the audit row
# would claim a rule version it no longer implements. No raw write required.
#
# THE LESSON IS NOT A LONGER LIST. A hand-enumerated roster is the same
# instrument as the count it replaced and it fails the same way: the feeling of
# having swept is identical to having swept. So this roster is paired with a
# CLOSURE CHECK (`tests/trades/test_cohort_provenance_derivation.py`) that
# walks what `_derive` actually depends on and fails unless every swing-local
# function and constant it reaches is EITHER here OR on an exclusion list with
# a stated reason. A fifth omission fails loudly instead of shipping.
#
# `_derive` IS HASHED WHOLESALE, AND THE NOISE IS ACCEPTED DELIBERATELY
# (coordinator-ruled). Its source contains refusal messages, so a cosmetic
# wording edit moves the digest and forces a version bump that nothing
# semantic required. That is a FALSE ALARM and it is the correct trade:
# fail-closed matches RD's governing asymmetry on this arc -- a wrong refusal
# costs a legible message and a human escalation, a wrong acceptance
# contaminates H1 invisibly and permanently. DO NOT "fix" the noise by
# narrowing the hash to part of the function; that reintroduces exactly the
# hole this widening closed.
DERIVATION_RULE_DEPENDENCIES: tuple[tuple[str, str], ...] = (
    # THE ROOT: selection + label construction happen here.
    ("function", "swing.trades.cohort_provenance_correction:_derive"),
    # AND SINCE 22-A TASK 7 THE ROOT IS SPLIT IN TWO. The extraction moved
    # rungs 16-18 -- the persistence bound, the AS-OF registry, the matcher
    # and the canonicalizer -- into `derive_cohort_keys_for_fire`, which the
    # LATCH LADDER also calls. Hashing only `_derive` after that split would
    # leave the entire selection-and-label rule OUTSIDE the pin while the
    # digest stayed green, which is the exact hole the manifest was widened
    # three times to close -- arriving through a refactor rather than an
    # edit. `_FireKeys` rides with it: it is the shape the derivation
    # returns, so a field added or renamed changes what the caller writes.
    ("function",
     "swing.trades.cohort_provenance_correction:derive_cohort_keys_for_fire"),
    ("function", "swing.trades.cohort_provenance_correction:_FireKeys"),
    # sg-label T1.6 (F9 = A): the as-of matcher step was factored out of
    # `derive_cohort_keys_for_fire` so the watch-fire walk reads the same
    # function, and rung 14a's gate out of `_derive` so both kinds pass one
    # spelling of it. Both are reached from `_derive`, so the closure check
    # demands them.
    ("function",
     "swing.trades.cohort_provenance_correction:_as_of_narrow_matches"),
    ("function",
     "swing.trades.cohort_provenance_correction"
     ":_same_session_creation_order_gate"),
    # KIND 2's own decision (sg-label T1.6 steps 7-8): which row is the LAST
    # fire decides what a `watch_fire_relabel` row cites, and both kinds
    # write the head version -- so the walk, its window and its readers are
    # in the pin, checked by a SECOND closure root
    # (`tests/trades/test_cohort_provenance_watch_fire.py`).
    ("function",
     "swing.trades.cohort_provenance_correction:_derive_watch_fire"),
    ("function",
     "swing.trades.cohort_provenance_correction:_derive_last_fire"),
    ("constant",
     "swing.recommendations.hypothesis_prefill:WATCH_FIRE_WINDOW_ROWS"),
    ("function", "swing.data.repos.candidates:list_candidates_for_ticker"),
    ("function", "swing.data.repos.candidates:fetch_candidate_by_id"),
    ("function", "swing.data.repos.candidates:get_evaluation_run_by_id"),
    ("function",
     "swing.trades.cohort_provenance_correction:_require_session_date"),
    ("function", "swing.evaluation.dates:is_trading_session"),
    # Label construction.
    ("function", "swing.recommendations.hypothesis:_descriptive_label"),
    ("function", "swing.recommendations.hypothesis:_non_pass_criterion_names"),
    ("function", "swing.trades.entry:canonicalize_hypothesis_label"),
    # SELECTION -- the matcher and EVERY predicate it consults. Any one of
    # them becoming true or false for a candidate changes which hypothesis is
    # the sole match, and therefore the label's name component.
    ("function",
     "swing.recommendations.hypothesis:match_candidate_to_hypotheses"),
    ("function", "swing.recommendations.hypothesis:_aplus_baseline_match"),
    ("function",
     "swing.recommendations.hypothesis:_near_aplus_extension_match"),
    ("function",
     "swing.recommendations.hypothesis:_sub_aplus_vcp_not_formed_match"),
    ("function", "swing.recommendations.hypothesis:_capital_blocked_match"),
    ("function",
     "swing.recommendations.hypothesis:_broad_watch_baseline_match"),
    # D84 (S1): H1 and H4 now read the RISK LAYER, through the matcher adapter
    # and the scoring predicates it reaches by function-local import. The
    # manifest hashes source and cannot see a callee it merely names, so every
    # one is entered here. `RiskInputs` is a class; `getsource` reads it, so a
    # field or validator change moves the digest (the `_FireKeys` precedent).
    ("function",
     "swing.recommendations.hypothesis:_risk_inputs_from_candidate"),
    ("function", "swing.evaluation.scoring:risk_inputs_from_criteria"),
    ("function", "swing.evaluation.scoring:risk_layer_passes"),
    ("function", "swing.evaluation.scoring:risk_layer_flagged"),
    ("function", "swing.evaluation.scoring:RiskInputs"),
    # THE AS-OF REGISTRY. These decide which hypotheses are ACTIVE as of the
    # cited record, and the matcher filters on exactly that -- so they decide
    # the selection as surely as the predicates do.
    ("function",
     "swing.trades.cohort_provenance_correction:_load_validated_intervals"),
    ("function", "swing.trades.cohort_provenance_correction:_as_of_status"),
    ("function",
     "swing.trades.cohort_provenance_correction"
     ":_assert_contemporaneous_interval"),
    ("function",
     "swing.trades.cohort_provenance_correction"
     ":_assert_outside_the_clock_margin"),
    ("function", "swing.trades.cohort_provenance_correction:_to_utc_naive"),
    ("function",
     "swing.trades.cohort_provenance_correction:_require_naive_datetime"),
    # The readers that supply the registry rows, the intervals and the window
    # bound. Their column rosters and row mappers decide what the matcher
    # sees.
    ("function", "swing.data.repos.hypothesis:list_hypotheses"),
    ("function", "swing.data.repos.hypothesis:_row_to_entry"),
    ("function",
     "swing.data.repos.hypothesis_status_history:list_history_for_hypothesis"),
    ("function", "swing.data.repos.hypothesis_status_history:_row_to_model"),
    ("function", "swing.data.repos.pipeline:evaluation_run_persistence_bound"),
    # The hypothesis NAMES decide WHICH registry row the matcher selects and
    # which name the label carries.
    ("constant", "swing.recommendations.hypothesis:H_APLUS_BASELINE"),
    ("constant", "swing.recommendations.hypothesis:H_NEAR_APLUS_EXTENSION"),
    ("constant", "swing.recommendations.hypothesis:H_SUB_APLUS_VCP"),
    ("constant", "swing.recommendations.hypothesis:H_CAPITAL_BLOCKED"),
    ("constant", "swing.recommendations.hypothesis:H_BROAD_WATCH_BASELINE"),
    # The defensible-miss set is a matcher input with a default.
    ("constant",
     "swing.recommendations.hypothesis:DOCTRINE_DEFENSIBLE_MISS_SET"),
    # The SELECT column rosters the row mappers index positionally.
    ("constant", "swing.data.repos.hypothesis:_SELECT_COLUMNS"),
    ("constant",
     "swing.data.repos.hypothesis_status_history:_SELECT_COLUMNS"),
    # The clock inputs to the as-of window.
    ("constant", "swing.trades.cohort_provenance_correction:CLOCK_MARGIN"),
    ("constant",
     "swing.trades.cohort_provenance_correction:PIPELINE_LOCAL_TIMEZONE"),
    # And the two values this surface itself writes.
    ("constant", "swing.metrics.funnel:APLUS_TRADE_ORIGIN"),
    ("constant", "swing.trades.cohort_provenance_correction:APLUS_BUCKET"),
    # D108 B (`L-CHARC-B0F1`, branch (i)) -- THE THIRD ROOT. Kind 3
    # (`watch_fire_fill_unset`) cites the fire the ENTRY-NIGHT RESOLVER
    # selects at the fill session, and is admitted or refused by the ARM the
    # resolver reads (aplus and off refuse; watch and resting_fire admit);
    # kind 3 writes the head version. So the resolver and the members of its
    # closure that decide the night, the arm, the fire and its bound are in
    # the pin, checked by a THIRD closure root
    # (`tests/trades/test_cohort_provenance_watch_fire_fill_unset.py`).
    # The entry-date parser is a member because the date it returns IS the
    # key the night is read on (`_require_session_date`'s precedent: a
    # parser that decides the key the selection reads is in the pin).
    ("function", "swing.trades.origin:resolve_entry_night"),
    ("function", "swing.trades.origin:_bounded_watch_fire"),
    ("function", "swing.trades.origin:_complete_runs_at_or_before"),
    ("function", "swing.trades.origin:_ticker_rows_in"),
    ("constant", "swing.trades.origin:_PIPELINE_BUCKETS"),
    ("function", "swing.trades.entry:_entry_date_to_iso"),
    ("function", "swing.trades.exit:_normalize_trade_event_date_to_iso"),
)


def derivation_rule_digest() -> str:
    """sha256 over the ENUMERATED dependency manifest.

    Functions contribute their SOURCE; constants contribute a CANONICAL
    rendering. Both are keyed by their fully-qualified spec, so re-pointing a
    name is a change even when the value is unchanged.

    THE CANONICAL RENDERING IS NOT `repr`, AND THE PIN TEST I WROTE FOR THIS
    FIX CAUGHT IT ON ITS FIRST RUN. `repr(frozenset)` follows SET ITERATION
    ORDER, which for `str` elements depends on PYTHONHASHSEED and therefore
    VARIES BETWEEN PROCESSES -- `DOCTRINE_DEFENSIBLE_MISS_SET` printed two
    different orders across three subprocesses, and the digest came out
    different on three of four runs. A digest built on `repr` would have been a
    FLAKY pin: green locally, red intermittently in CI, and the fix a
    maintainer reaches for under that pressure is to WEAKEN the assertion --
    which would have quietly retired the guard. Sets and dicts are sorted
    before rendering, so the digest is a function of the VALUE and not of the
    run.
    """
    import hashlib
    import importlib
    import inspect

    def _canonical(obj: Any) -> str:
        if isinstance(obj, (set, frozenset)):
            return f"{type(obj).__name__}({sorted(map(repr, obj))!r})"
        if isinstance(obj, dict):
            return repr(sorted((repr(k), repr(v)) for k, v in obj.items()))
        return repr(obj)

    parts: list[str] = []
    for kind, spec in DERIVATION_RULE_DEPENDENCIES:
        module_name, attr = spec.split(":")
        obj = getattr(importlib.import_module(module_name), attr)
        body = inspect.getsource(obj) if kind == "function" else _canonical(obj)
        parts.append(f"{kind}\x1f{spec}\x1f{body}")
    return hashlib.sha256("\x1e".join(parts).encode("utf-8")).hexdigest()


DERIVATION_RULE_HISTORY: tuple[tuple[str, str], ...] = (
    # 2026-08-12.1 pinned only the two label functions; superseded rather than
    # edited, so the append-only property the history exists for is kept.
    ("2026-08-12.1",
     "5d00449acd1f16cc2b6626e843044f76118710a736790a8a506806500df9d878"),
    ("2026-08-13.1",
     "9bdb95d1877a02777dac1284e766db932299e1e44ed934c6b5b7a2d3eca18099"),
    ("2026-08-13.2",
     "29f5748aa00db73c13304152aae85f7c027b77307cb90f326b1e033c58a43692"),
    # 2026-08-13.3 closes the two holes the manifest shipped with -- `_derive`
    # itself and the sibling matcher predicates -- and adds the as-of registry
    # machinery and the readers that feed it. Appended, never edited.
    ("2026-08-13.3",
     "8b994668acfdccf758bb1e050f1728cfddc7beed330406edb3a071b2819a14a4"),
    # 2026-08-25.1 -- 22-A task 7. The derivation was EXTRACTED into
    # `derive_cohort_keys_for_fire` so the latch ladder and the last-word guard
    # share ONE rule rather than two spellings that agree today. The code that
    # decides the stored triple is UNCHANGED line for line; what moved is where
    # it lives, and the digest moved with it because `_derive` is hashed
    # wholesale. Appended, never edited. Correction row 1 keeps '2026-08-13.3':
    # the drift reader compares against the value STORED on the row, so a row
    # written under the old rule must keep saying so.
    ("2026-08-25.1",
     "7a2b15f5994c2402e7795076d1992cd5380ce4cd99ccf9db76116f254c198f36"),
    # 2026-08-26.1 -- Codex 22A-R3-07. The INVERTED-WINDOW check moved out of
    # the fill-specific `gate` and into the shared derivation's unconditional
    # half. It is a statement about the RECORD -- a pipeline run that finished
    # before its own evaluation run started bounds nothing, whoever is asking
    # -- and the LATCH path passes no gate, so it was deriving labels from an
    # inverted window in silence. This is a REAL rule change, not hash noise:
    # the derivation now refuses a state it previously accepted on one of its
    # two callers. Appended, never edited; correction row 1 keeps
    # '2026-08-13.3' and the drift reader compares against the STORED value.
    ("2026-08-26.1",
     "324b514c45aa68c51f1b04714736c3e85082254353fe06c8490fde538ac65e53"),
    # 2026-08-26.2 -- Codex 22A-R6-07. `_derive` gained `run_fill_gate`, so a
    # `latch_ladder` correction no longer arms rung 14a's same-session
    # creation-order gate: under that tier the citation is FORCED to the
    # accepted order's fire, so there is nothing to rank and the gate produced
    # an authorize-then-refuse divergence. A REAL rule change on one caller,
    # not hash noise. Appended, never edited.
    ("2026-08-26.2",
     "5e0f5ec83eb5e8906047c2cf0b71ca3174605ba7fbc099dc79a54e6f565b2af5"),
    # D84 -- the risk pre-filter left `bucket_for`. H1 became `aplus` AND the
    # risk layer passes, H4 `aplus` AND the risk layer is flagged; an empty
    # risk layer matches neither, and the old H4 form was dropped. A REAL rule
    # change. Appended, never edited; every stored correction row keeps its
    # own version.
    ("2026-10-26.1",
     "30ac90635973ac5ea1eb5e61bcc9e60fa665e0b967e6d0407193a1e1f1a3db4b"),
    # sg-label T3 (D103, `063235a1`): a DOCSTRING-only edit inside
    # `match_candidate_to_hypotheses` (a manifest member) moved the digest.
    # No derivation behaviour changed; the version moves because the guard
    # hashes SOURCE, which is the guard working as designed.
    ("2026-11-11.1",
     "fee2b4bd3abcca3f9ae8f0bd7fc15f2cba68c3eee2f9ebddc24ee5b30bb5d3bc"),
    # sg-label T1.2 (D104, F9 = A): the watch-fire relabel. The as-of matcher
    # step and rung 14a's gate were FACTORED (behaviour-preserving for kind
    # 1: the Demand-C and 22-A suites pass unchanged), and kind 2's last-fire
    # walk, its window and its readers joined the manifest. Both kinds write
    # this head; the two live rows keep their own versions.
    ("2026-11-11.2",
     "8b75cbd0124150fbade4088fb527afb0962f5202c03d3083ae720f7001e89e8a"),
    # sg-label exec R1-8 (CHARC, ruled inside the amendment): a DOCSTRING-only
    # edit in `_derive_last_fire` (a manifest member) -- rows older than the
    # stop are never passed to the MATCHER, and every row's dates are parsed
    # first because an unparsed row cannot be ranked. No behaviour changed;
    # the guard hashes SOURCE. Appended, never edited.
    ("2026-11-12.1",
     "b8a4e795a1c0ff643dfccde8e8b8cf7ab02d684c7d7f15590d2bad38b6187a5d"),
    # D108 A1 (plan 1.5 step 5): `_derive_last_fire`'s FINAL refusal raises
    # `NoFireInWindowError`, a subclass of the surface's refusal, with its
    # text unchanged, so the entry path can tell "no fire" from an unreadable
    # row. Kind 2 is byte-identical in behaviour (its callers catch the base
    # class; the message is the same); the guard hashes SOURCE. Appended,
    # never edited; the three live rows keep their own versions.
    ("2026-12-11.1",
     "07eb54188c23fd92ad8986a09374cbf82dfa87e1a9309ffddcb5cefdaf5e3f61"),
    # D108 B (`L-CHARC-B0F1`, branch (i)): the THIRD closure root. Kind 3
    # (`watch_fire_fill_unset`) cites the fire the entry-night resolver
    # selects at the fill session and is admitted or refused by the arm it
    # reads, so `swing.trades.origin:resolve_entry_night` and the members of
    # its closure that decide the night, the arm, the fire and its bound
    # (`_bounded_watch_fire`, `_complete_runs_at_or_before`,
    # `_ticker_rows_in`, `_PIPELINE_BUCKETS`) and the date it is read on
    # (`entry._entry_date_to_iso`, `exit._normalize_trade_event_date_to_iso`)
    # joined the manifest. WHY: kind 3 writes the head version, and a
    # version that did not hash the resolver would stamp a rule over the
    # wrong code. No code changed: kinds 1 and 2 are behaviour-identical
    # (their two closures are unchanged, measured). Appended, never edited;
    # correction rows 1-3 keep their own versions.
    ("2026-12-11.2",
     "b493cd7d30855417c03598787e1d426d64819298ea41527a56974cd79593130a"),
)
DERIVATION_RULE_VERSION: str = DERIVATION_RULE_HISTORY[-1][0]
DERIVATION_RULE_SOURCE_SHA256: str = DERIVATION_RULE_HISTORY[-1][1]


class CohortProvenanceCorrectionError(ValueError):
    """Any refusal from this surface.

    A ``ValueError`` so the CLI boundary's existing
    ``except ValueError -> ClickException`` discipline applies. Every message
    ends with "Nothing was written."
    """


class CallerHeldTransactionError(CohortProvenanceCorrectionError):
    """The outer function was called with a transaction already open."""


class NoFireInWindowError(CohortProvenanceCorrectionError):
    """D108 (plan 1.5 step 5): the last-fire walk's FINAL refusal -- no window
    row has exactly one narrow match (including a ticker with no candidates
    rows at all). Raised with the walk's text unchanged; kind 2's callers
    catch the base class, so kind 2 is byte-identical in behaviour. The entry
    path's resolver reads THIS class as "no fire" (arm ``off``, no note), and
    every other refusal of the walk as a degrade."""


def _refuse(message: str) -> CohortProvenanceCorrectionError:
    return CohortProvenanceCorrectionError(f"{message} Nothing was written.")


# ---------------------------------------------------------------------------
# Canonical validation. EVERY value the DECISION reads passes through here --
# not merely every value the OPERATOR cited. Scoping validation to the cited
# rows was two-thirds of a guard: a hidden malformed COMPETITOR is exactly how
# the last-word guard gets fooled.
# ---------------------------------------------------------------------------


def _require_session_date(raw: Any, *, what: str) -> _date:
    """An EXTENDED-form ISO date that is an NYSE TRADING SESSION.

    Parsing is not enough. `action_session_for_run` always derives an NYSE
    session, so a non-session anchor CANNOT come from the real emitter and its
    presence is corruption rather than an edge case -- yet
    `action_session_date='2026-08-09'` is a Sunday that parses cleanly,
    round-trips, and satisfies `<= F` against a Monday fill. Manufacturing a
    contemporaneity verdict from it violates the binding rule as squarely as a
    mis-parsed date does.
    """
    if not isinstance(raw, str) or not raw.strip():
        raise _refuse(f"{what} is missing or not a string ({raw!r}).")
    # NOT STRIPPED (Codex R1 Major 2). Stripping would make the anchor COLUMN
    # hold a canonicalized value while the frozen SNAPSHOT holds the raw one,
    # and the 0036 CHECK compares the two -- preview says GO, apply dies at the
    # INSERT. A surrounding-whitespace value is refused, not repaired.
    value = raw
    if value != value.strip():
        raise _refuse(
            f"{what} {value!r} carries surrounding whitespace. It is REFUSED "
            "rather than canonicalized: the anchor column would hold the "
            "trimmed value while the frozen snapshot holds the raw one, and "
            "the audit CHECK compares them."
        )
    try:
        parsed = _date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise _refuse(
            f"{what} {value!r} is not a parseable ISO date. The column is a "
            "bare TEXT column, so a malformed value is schema-legal; this "
            "surface refuses to compute a contemporaneity verdict from one."
        ) from exc
    if parsed.isoformat() != value:
        raise _refuse(
            f"{what} {value!r} is not EXTENDED-format YYYY-MM-DD (it parses "
            f"to {parsed.isoformat()}). A basic or week-date form is refused "
            "rather than silently canonicalized, because every downstream "
            "[:10] prefix and lexical comparison reads the stored string."
        )
    if value[:4] < "1900":
        raise _refuse(
            f"{what} {value} is before 1900; the audit schema refuses it.")
    if not is_trading_session(parsed):
        raise _refuse(
            f"{what} {value} is not an NYSE trading session. "
            "`action_session_for_run` always derives one, so a non-session "
            "anchor cannot have come from the real emitter -- its presence is "
            "corruption, not an edge case."
        )
    return parsed


def _require_naive_datetime(raw: Any, *, what: str) -> datetime:
    """A whole, parseable, EXTENDED-form, OFFSET-FREE ISO datetime.

    Offset-bearing and `Z`-suffixed values are REFUSED, not converted. A
    `[:10]` prefix is a UTC-or-naive calendar prefix, not an exchange session:
    a `2026-08-13T00:30:00Z` fill is the 2026-08-12 ET session, and taking the
    prefix would set the anchor one day LATE -- i.e. MORE PERMISSIVE, accepting
    a citation the correct anchor refuses. Converting would import a whole
    correctness surface into an arc with no other need of it, so the shape is
    named UNSUPPORTED and routed out. Item 5 takes the same posture for its own
    after-hours UTC-residue case.
    """
    if not isinstance(raw, str) or not raw.strip():
        raise _refuse(f"{what} is missing or not a string ({raw!r}).")
    value = raw
    # THE EXACT EMITTER GRAMMAR, NOT MERELY "PARSEABLE" (Codex R1 Major 2).
    # `datetime.fromisoformat` accepts `2026-08-10`, `2026-08-10T17`, and
    # `2026-08-10 17:30:26`, and EVERY ONE of those passes a date-prefix check:
    # a date-only `run_ts` becomes MIDNIGHT and widens the hypothesis-status
    # window by hours, producing an authorization verdict from a timestamp
    # whose actual time is unknown. A space separator additionally breaks the
    # audit row's own lexical ordering CHECK, because ' ' (0x20) sorts before
    # 'T' (0x54). And stripping would split the anchor column from the frozen
    # snapshot the CHECK compares it to. So the grammar is asserted directly.
    #
    # The four live production shapes all satisfy it: fills / evaluation_runs /
    # pipeline_runs use `...T16:00:00` (19 chars) and
    # `hypothesis_status_history` uses the millisecond form
    # `2026-04-25T00:00:00.000` (23). A round-TRIP would wrongly refuse the
    # last -- `datetime.fromisoformat('...T00:00:00.000').isoformat()` drops
    # the `.000` -- which is why this is a grammar assertion, not a round-trip.
    # The OFFSET / `Z` case gets its own message FIRST, because it is a NAMED
    # unsupported REPRESENTATION rather than corruption: an offset-bearing
    # Schwab execution stamp is a real production shape elsewhere in this
    # codebase, and the operator needs to be told it is out of scope and
    # routable, not that his data is malformed.
    if _OFFSET_SUFFIX_RE.search(value):
        raise _refuse(
            f"{what} {value!r} carries a UTC offset or a Z suffix. That "
            "representation is UNSUPPORTED by this surface rather than "
            "silently mis-dated: its [:10] prefix is a calendar prefix, not an "
            "exchange session, and anchoring on it would land one session LATE "
            "-- i.e. more permissive. Route it to CHARC."
        )
    if not _NAIVE_ISO_RE.match(value):
        raise _refuse(
            f"{what} {value!r} is not a canonical naive ISO datetime "
            "(YYYY-MM-DDTHH:MM:SS with optional fractional seconds, a LITERAL "
            "'T', no offset, no 'Z', no surrounding whitespace). The column is "
            "a bare TEXT column, so a truncated, space-separated or "
            "offset-bearing value is schema-legal -- and a date-only value "
            "would silently be read as MIDNIGHT."
        )
    # THE 1900 FLOOR (Codex R4 Major 1). The audit schema refuses a pre-1900
    # timestamp, so accepting one HERE would let a dry run approve an apply
    # that necessarily dies at the INSERT -- the preview/apply divergence this
    # whole validator exists to prevent, arriving through a bound the two
    # layers did not share.
    if value[:4] < "1900":
        raise _refuse(
            f"{what} {value!r} is before 1900. The audit schema refuses it, so "
            "authorizing on it would approve a correction that cannot be "
            "recorded."
        )
    # Hour 24: `fromisoformat` ACCEPTS it and NORMALISES to the next day, so a
    # stamp would silently move by a calendar day.
    if value[11:13] > "23":
        raise _refuse(
            f"{what} {value!r} carries hour {value[11:13]}; no clock produced "
            "that time and parsing it would silently roll the stamp to the "
            "next day."
        )
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise _refuse(
            f"{what} {value!r} matches the ISO shape but is not a real "
            "datetime (an impossible day, month or time)."
        ) from exc
    if parsed.tzinfo is not None:  # pragma: no cover -- the regex forbids it
        raise _refuse(
            f"{what} {value!r} carries a UTC offset or a Z suffix. That "
            "representation is UNSUPPORTED by this surface rather than "
            "silently mis-dated: its [:10] prefix is a calendar prefix, not an "
            "exchange session, and anchoring on it would land one session LATE "
            "-- i.e. more permissive. Route it to CHARC."
        )
    if value[:10] != parsed.date().isoformat():  # pragma: no cover
        raise _refuse(
            f"{what} {value!r} is not in EXTENDED YYYY-MM-DD... form; its date "
            "prefix does not equal its own parsed date."
        )
    return parsed


def _to_utc_naive(local_naive: datetime) -> datetime:
    """A naive LOCAL pipeline stamp -> the SAME instant as naive UTC.

    The window and the status intervals are written by different clocks:
    `evaluation_runs.run_ts` and `pipeline_runs.finished_ts` come from bare
    `datetime.now()` (naive LOCAL), while `hypothesis_status_history` comes
    from `datetime_helpers.now_ms()` (naive UTC, and the module docstring says
    so). On this box that is TEN HOURS. Comparing them as text -- which is what
    a straightforward implementation does -- compares instants ten hours apart,
    so a status change physically inside a 17:30-17:44 HST window is stored as
    ~03:35 UTC the NEXT DAY, the old interval appears to cover the whole
    textual window, and the correction is authorized on a status that had
    already changed. Canonical parsing does not fix this: the strings are
    well-formed and mean different things.
    """
    localized = local_naive.replace(tzinfo=ZoneInfo(PIPELINE_LOCAL_TIMEZONE))
    return localized.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# `F` -- the authoritative entry fill's session.
# ---------------------------------------------------------------------------


# THE AUTHORIZATION'S FILL-SIDE OPERANDS, NAMED ONCE (Codex 22A-R14-02).
# `_resolve_latch_citation` builds the ladder's request shim out of exactly
# these four columns plus the session, and every rung that admits or declines
# reads them.  The snapshot freezes them, the drift reader compares them, and
# the roster is spelled here so the two halves cannot drift apart (#11).
ENTRY_FILL_OPERAND_COLUMNS: tuple[str, ...] = (
    "quantity", "price", "fill_origin", "schwab_source_value_json",
)
# The snapshot's own key for each column.  `schwab_source_value_json` is
# frozen under the shorter `envelope`, which is what every message and every
# piece of prose in this module calls it.
ENTRY_FILL_OPERAND_KEYS: tuple[str, ...] = (
    "quantity", "price", "fill_origin", "envelope",
)


def _json_safe_operand(value: Any) -> Any:
    """One operand, JSON-safe and EXACT, or a tagged digest when it cannot be.

    `fills.quantity` / `price` are REAL and `fill_origin` /
    `schwab_source_value_json` are TEXT, and SQLite does not enforce column
    affinity, so any of the four can come back as a type `json.dumps` cannot
    write -- `bytes` most obviously (22A-R13-01 measured that exact shape
    reaching the canonicaliser).  A non-finite float is worse than an error:
    `json.dumps(inf)` writes the token `Infinity`, which `json_valid()` reads
    as FALSE, so the audit row's own CHECK would reject a truthful freeze.

    Both cases are frozen as a TYPE-TAGGED digest rather than refused, because
    this function runs on the write path of a money-bearing correction and a
    freeze that cannot represent a legal value must not be the thing that
    blocks it.  A digest still compares exactly, which is all the drift reader
    needs; the value itself is still on the fill.
    """
    if isinstance(value, float) and not math.isfinite(value):
        return {"type": "float", "repr": repr(value)}
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (bytes, bytearray, memoryview)):
        return {"type": type(value).__name__,
                "sha256": hashlib.sha256(bytes(value)).hexdigest()}
    return {"type": type(value).__name__, "repr": repr(value)}


@dataclass(frozen=True)
class _EntryFill:
    """The anchor's identity AND the operands the authorization consults.

    THE OPERANDS ARE LOADED HERE, BY THE ONE RESOLVER, and that is the whole
    point of putting them on this object (Codex 22A-R14-02).  They used to be
    re-SELECTed inside `_resolve_latch_citation`, so "the values that were
    frozen" and "the values the ladder ran on" were two reads that happened to
    agree; now they are one read, and the agreement is structural.
    """

    fill_id: int
    trade_id: int
    fill_datetime: str
    parsed: datetime
    quantity: Any = None
    price: Any = None
    fill_origin: Any = None
    envelope: Any = None

    @property
    def session_date(self) -> str:
        return self.fill_datetime[:10]

    def snapshot(self) -> dict[str, Any]:
        """What this correction anchored on AND what authorized it.

        THE FOUR OPERANDS ARE NOT DECORATION (Codex 22A-R14-02). This froze
        the anchor's IDENTITY alone -- id, owner, role, datetime -- while the
        latch ladder's every rung reads the fill's QUANTITY, PRICE, ORIGIN and
        ENVELOPE. Tier-1 reconciliation writes `fills.price` through a dynamic
        single-column UPDATE, so a LEGITIMATE later correction could move a
        value outside the bound the citation was authorized against while the
        drift reader reported CLEAN, the stored probe kept the obsolete value,
        and V1's existing-correction shortcut returned without re-authorizing.
        **A stored proof whose operands are not frozen.**

        Adjacent to gotcha #30 and distinct from it: there a run-level stamp
        stood in for a per-row value; here the per-row values are read
        correctly and were simply never frozen.
        """
        frozen = {
            "fill_id": self.fill_id,
            "trade_id": self.trade_id,
            "action": "entry",
            "fill_datetime": self.fill_datetime,
        }
        for key, value in zip(
            ENTRY_FILL_OPERAND_KEYS,
            (self.quantity, self.price, self.fill_origin, self.envelope),
            strict=True,
        ):
            frozen[key] = _json_safe_operand(value)
        return frozen


def resolve_authoritative_entry_fill(
    conn: sqlite3.Connection, trade_id: int,
) -> _EntryFill:
    """The trade's authoritative entry fill, by the project's DEFINITION.

    The DEFINITION is reused -- "first entry fill by (fill_datetime ASC,
    fill_id ASC)", `repos/fills.py:216` -- and the SQL IMPLEMENTATION is NOT.
    `get_authoritative_entry_fill` performs that ordering as a LEXICAL
    `ORDER BY ... LIMIT 1` over an unconstrained TEXT column, which mis-ranks a
    schema-legal basic-form timestamp AND hides it from validation. This loads
    EVERY `action='entry'` fill, validates each, refuses on any malformed one,
    and selects the minimum on `(parsed_datetime, fill_id)`. On well-formed
    data it returns exactly what the repo helper returns -- pinned by an
    equivalence test -- so the divergence is scoped to the malformed case and
    cannot become a second definition.

    THE SAME RESOLVER SERVES BOTH AUTHORIZATION AND THE DRIFT READER, or the
    two would disagree about which fill is authoritative.

    IT LOADS THE AUTHORIZATION'S OPERANDS TOO (Codex 22A-R14-02), so the
    values frozen into the audit row and the values the latch ladder actually
    ran on come from ONE read of ONE row rather than from two reads that
    happen to agree.
    """
    rows = conn.execute(
        "SELECT fill_id, trade_id, fill_datetime, "
        f"       {', '.join(ENTRY_FILL_OPERAND_COLUMNS)} "
        "  FROM fills WHERE trade_id = ? AND action = 'entry'",
        (trade_id,),
    ).fetchall()
    if not rows:
        raise _refuse(
            f"trade {trade_id} has no action='entry' fill, so it has no "
            "session to be contemporaneous WITH."
        )
    fills: list[_EntryFill] = []
    for fill_id, owner, raw, quantity, price, origin, envelope in rows:
        parsed = _require_naive_datetime(
            raw, what=f"fill {int(fill_id)}'s fill_datetime")
        fills.append(_EntryFill(
            fill_id=int(fill_id), trade_id=int(owner),
            fill_datetime=str(raw).strip(), parsed=parsed,
            quantity=quantity, price=price, fill_origin=origin,
            envelope=envelope,
        ))
    fills.sort(key=lambda f: (f.parsed, f.fill_id))
    return fills[0]


# ---------------------------------------------------------------------------
# Authorization -- the read-only half, shared by preview and apply.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _Anchored:
    """What the contemporaneity half of `_authorize` establishes."""
    trade: Any
    entry_fill: _EntryFill
    fill_session: str
    cited: Any                 # CitedCandidate
    run: Any                   # EvaluationRun
    recommendation: Any        # DailyRecommendation
    candidate_anchor: str
    recommendation_anchor: str
    run_ts_raw: str
    run_ts_utc: str
    run_ts_parsed: datetime


@dataclass(frozen=True)
class _AsOfInterval:
    """One validated `hypothesis_status_history` interval."""
    history_id: int
    hypothesis_id: int
    status: str
    start: datetime
    end: datetime | None
    recorded_at: datetime
    recorded_at_raw: str
    effective_from_raw: str
    effective_to_raw: str | None


def candidate_provenance_snapshot(cited: Any) -> dict[str, Any]:
    """The cited candidate's DERIVATION-BEARING content, canonically.

    Frozen because re-derivation ALONE is not enough (Codex R4 Major 3):
    `_non_pass_criterion_names` observes only the SET OF NAMES whose result is
    not `pass`, so flipping the live CADL case's `TT8_rs_rank` from `na` to
    `fail` leaves the set and therefore the LABEL unchanged -- while the
    correction's stored reason specifically records the `na` evidence.
    Criterion `value`, `rule` and `layer` changes, and the deletion of a
    PASSING criterion, are invisible the same way. So the label is still
    re-derived (it catches what a snapshot comparison would miss about
    MEANING) and the snapshot is compared as well (it catches what
    re-derivation cannot see). Neither subsumes the other.

    Sorted by criterion name so the comparison is order-independent.
    """
    return {
        "id": int(cited.candidate_id),
        "evaluation_run_id": int(cited.evaluation_run_id),
        "ticker": str(cited.candidate.ticker),
        "bucket": str(cited.candidate.bucket),
        "rs_method": str(cited.candidate.rs_method),
        "criteria": [
            {
                "criterion_name": c.criterion_name,
                "layer": c.layer,
                "result": c.result,
                "value": c.value,
                "rule": c.rule,
            }
            for c in sorted(
                cited.candidate.criteria, key=lambda c: c.criterion_name)
        ],
    }


@dataclass(frozen=True)
class _Derived:
    """The three written values, plus the provenance that justifies each."""
    hypothesis_label: str
    candidate_id: int
    trade_origin: str
    hypothesis_id: int
    hypothesis_name: str
    status_interval: _AsOfInterval
    pipeline_run_id: int
    pipeline_finished_ts_raw: str
    pipeline_snapshot: dict[str, Any]
    status_window_upper_utc: str


def _load_trade_or_refuse(conn: sqlite3.Connection, trade_id: int) -> Any:
    # Codex exec R2-3: SQLite's INTEGER is signed 64-bit; an id outside it
    # raises an unbound OverflowError when bound. Both kinds load here.
    if (isinstance(trade_id, int) and not isinstance(trade_id, bool)
            and not (-(2 ** 63) <= trade_id < 2 ** 63)):
        raise _refuse(
            f"trade id {trade_id} is outside SQLite's signed 64-bit INTEGER "
            "range, so it names no trade.")
    trade = get_trade(conn, trade_id)
    if trade is None:
        raise _refuse(f"trade {trade_id} not found.")
    return trade


def _gate_on_unset_state(trade: Any) -> None:
    """All three cohort keys must currently be UNSET. A VERDICT, and terminal.

    This surface FILLS empty provenance; it does not re-decide provenance the
    framework already recorded. A trade whose keys are set is refused with the
    reason named, so the operator is not left guessing whether he can force it.
    """
    set_fields = []
    if getattr(trade, "hypothesis_label", None) is not None:
        set_fields.append(
            f"hypothesis_label={trade.hypothesis_label!r}")
    if getattr(trade, "candidate_id", None) is not None:
        set_fields.append(f"candidate_id={trade.candidate_id!r}")
    if str(getattr(trade, "trade_origin", "")) != UNSET_TRADE_ORIGIN:
        set_fields.append(f"trade_origin={trade.trade_origin!r}")
    if set_fields:
        raise _refuse(
            f"trade {trade.id} already carries cohort provenance "
            f"({'; '.join(set_fields)}). This surface FILLS empty provenance; "
            "it does not re-decide provenance the framework already recorded."
        )


def _bind_the_recommendation(
    conn: sqlite3.Connection,
    *,
    evaluation_run_id: int,
    ticker: str,
    supplied_recommendation_id: int,
) -> None:
    """The DR row is LOOKED UP, not picked -- and CONFIRMED, never selected.

    Cardinality is established by a COUNT, not by ``fetchone()``. The unique
    index on ``daily_recommendations`` is
    ``(action_session_date, ticker, recommendation)`` -- NOT
    ``(evaluation_run_id, ticker, recommendation)`` -- and
    ``upsert_recommendation`` REWRITES ``evaluation_run_id`` in place on
    conflict, so two ``today_decision`` rows with different action sessions can
    legitimately carry the same run id. A bare ``fetchone()`` would let
    SQLite's row order -- or the operator's supplied id -- pick the citation,
    reopening the citation-shopping channel the last-word guard exists to
    close.

    THE CARDINALITY REFUSAL PRECEDES THE CONFIRMATION COMPARE, so a supplied
    id can never break a tie.

    Then ``--cited-recommendation`` is a CONFIRMATION of the row derived from
    the candidate's own run, never the source of it -- item 5's ``--to`` idiom
    applied to a citation.
    """
    from swing.data.repos.recommendations import (
        list_today_decisions_for_run_ticker,
    )

    rows = list_today_decisions_for_run_ticker(
        conn, evaluation_run_id=evaluation_run_id, ticker=ticker)
    if len(rows) != 1:
        raise _refuse(
            f"evaluation run {evaluation_run_id} carries {len(rows)} "
            f"'{REQUIRED_RECOMMENDATION}' daily_recommendations rows for "
            f"{ticker} (ids {[r.id for r in rows]}); exactly one is required. "
            "The unique index is keyed on (action_session_date, ticker, "
            "recommendation), NOT on evaluation_run_id, so more than one is "
            "schema-legal -- and picking among them is the citation-shopping "
            "this surface refuses."
        )
    derived_id = int(rows[0].id)
    if derived_id != supplied_recommendation_id:
        raise _refuse(
            f"--cited-recommendation {supplied_recommendation_id} is not the "
            f"row derived from the cited candidate's run ({derived_id}). The "
            "recommendation is LOOKED UP from the candidate's own "
            "evaluation_run_id; the supplied id is a CONFIRMATION, never the "
            "source."
        )


def _assert_last_word_before_the_fill(
    conn: sqlite3.Connection,
    *,
    ticker: str,
    fill_session: str,
    cited_candidate_id: int,
) -> None:
    """The cited candidate must be THE FRAMEWORK'S LAST WORD BEFORE THE FILL.

    Contemporaneity alone does not close citation-shopping. CADL has 33
    `candidates` rows, four of them in the fill's vicinity -- `watch` on 08-06,
    `watch` on 08-07, `watch` on 08-10 and `aplus` on 08-11 -- and ALL FOUR
    pre-date the 08-12 fill, so all four are contemporaneous. An operator free
    to pick among them picks the bucket he likes, which is the curation the
    evidence rule exists to prevent, re-entering through the choice of WHICH
    true record to cite.

    So: the maximum under `(action_session_date, run_ts, candidate_id)` among
    all rows for the ticker whose run's `action_session_date <= F`.

    EVERY COMPETITOR ROW IS VALIDATED, not just the cited one. The filter and
    the ordering are comparisons over unconstrained TEXT, so a competitor
    carrying a basic-ISO date is SILENTLY DROPPED from the competitor set --
    verified, `'20260811' <= '2026-08-12'` is False because `'0'` sorts after
    `'-'` -- and the guard would then bless an OLDER operator-selected
    citation: precisely the citation-shopping it exists to prevent, arriving
    through its own comparison. Validation scope is every row the DECISION
    READS, not every row the OPERATOR CITED.
    """
    from swing.data.repos.candidates import list_candidates_for_ticker

    rows = list_candidates_for_ticker(conn, ticker)
    ranked: list[tuple[_date, datetime, int, int]] = []
    for candidate_id, run_id, _bucket in rows:
        run = get_evaluation_run_by_id(conn, run_id)
        if run is None:
            raise _refuse(
                f"candidate {candidate_id} ({ticker}) names evaluation run "
                f"{run_id}, which does not exist, so the last-word guard "
                "cannot rank it."
            )
        anchor = _require_session_date(
            run.action_session_date,
            what=(f"competitor candidate {candidate_id}'s evaluation run "
                  f"{run_id} action_session_date"),
        )
        run_ts = _require_naive_datetime(
            run.run_ts,
            what=(f"competitor candidate {candidate_id}'s evaluation run "
                  f"{run_id} run_ts"),
        )
        if anchor.isoformat() <= fill_session:
            ranked.append((anchor, run_ts, candidate_id, run_id))
    if not ranked:
        raise _refuse(
            f"no {ticker} candidates row pre-dates the entry fill's session "
            f"({fill_session}), so there is no framework record to cite."
        )
    last_word = max(ranked)
    if last_word[2] != cited_candidate_id:
        raise _refuse(
            f"candidate {cited_candidate_id} is NOT the framework's last word "
            f"before the fill: candidate {last_word[2]} (evaluation run "
            f"{last_word[3]}, action session {last_word[0].isoformat()}) is "
            "later and also pre-dates the fill. Citing an earlier record when "
            "a later one exists is the citation-shopping this guard refuses -- "
            "including when the later record is a `skip` or `watch` row, in "
            "which case no `aplus` citation can pass it. The "
            "watch_fire_fill_unset kind (--cite-fire-candidate) admits an "
            "UNSET, hypothesis_test_by_design trade whose bounded fire is a "
            "`watch` row, and nothing wider; any other such case belongs to "
            "RD."
        )


def _anchor_half(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    cited_candidate_id: int,
    cited_recommendation_id: int,
    entry_fill: _EntryFill | None = None,
    run_last_word_guard: bool = True,
) -> _Anchored:
    """Refusal-ladder rungs 1 and 4-14: eligibility and CONTEMPORANEITY.

    > A citation is CONTEMPORANEOUS iff the cited record's OWN action-session
    > anchor does not POST-DATE the session of the trade's authoritative entry
    > fill.

    `action_session_date`, never `data_asof_date`. `data_asof_date` is the
    cohort-max of the per-ticker bar dates the run consumed -- a BATCH
    aggregate, and gotcha #30 names that exact column as an instance. Beyond
    the doctrine it is strictly WEAKER: across all 138 live runs the two differ
    on every single row and `data_asof_date` is UNIFORMLY EARLIER, so the wrong
    anchor is not differently wrong, it is MONOTONICALLY MORE PERMISSIVE.

    `<=`, not strict `<`. The anchor compares SESSION LABELS while
    admissibility is about CREATION time: a session-N record is produced by the
    run on the EVENING of session N-1, so its creation strictly precedes any
    session-N fill by construction even when the labels are equal. Strict `<`
    refuses 10 of the 11 live candidate-bearing trades INCLUDING trades 17 and
    18 -- the very cohort rows the rule was derived from. A rule that refuses
    its own derivation base is mis-encoded, not strict. (RD-ruled.)

    The two cited rows are gated INDEPENDENTLY on their own columns. Their
    anchors agree on all 182 live rows, but that equality is NOT
    schema-enforced, so it is a regularity rather than a guarantee and
    inferring one row's anchor from the other's is premise-by-neighbour.

    ``entry_fill`` is the caller's ALREADY-RESOLVED fill and defaults to
    resolving one. `_authorize` resolves it first because the 22-A tier
    dispatch needs the SAME fill, and passing it through is what makes "the
    same fill" a fact rather than a coincidence of two identical reads.

    ``run_last_word_guard`` is the 22-A dispatch (S2.7): under the
    ``latch_ladder`` tier the citation is FORCED to an append-only broker
    acceptance's fire, so there is nothing to rank and rung 15 is not
    consulted. The parameter DEFAULTS to True, so every pre-22-A caller keeps
    the guard.
    """
    trade = _load_trade_or_refuse(conn, trade_id)
    _gate_on_unset_state(trade)

    if entry_fill is None:
        entry_fill = resolve_authoritative_entry_fill(conn, trade_id)
    fill_session_date = _require_session_date(
        entry_fill.session_date,
        what=f"the authoritative entry fill (fill {entry_fill.fill_id})'s "
             "session date",
    )
    fill_session = fill_session_date.isoformat()

    cited = fetch_candidate_by_id(conn, cited_candidate_id)
    if cited is None:
        raise _refuse(f"candidate {cited_candidate_id} not found.")
    recommendation = get_daily_recommendation_by_id(
        conn, cited_recommendation_id)
    if recommendation is None:
        raise _refuse(
            f"daily_recommendations row {cited_recommendation_id} not found.")

    trade_ticker = str(trade.ticker)
    if str(cited.candidate.ticker) != trade_ticker:
        raise _refuse(
            f"candidate {cited_candidate_id} is "
            f"{cited.candidate.ticker!r} but trade {trade_id} is "
            f"{trade_ticker!r}.")
    if str(recommendation.ticker) != trade_ticker:
        raise _refuse(
            f"daily_recommendations row {cited_recommendation_id} is "
            f"{recommendation.ticker!r} but trade {trade_id} is "
            f"{trade_ticker!r}.")

    # Rung 8, HERE rather than below the cardinality lookup: a `near_trigger`
    # row can never share an id with the selected `today_decision`, so below
    # the lookup this rung is UNREACHABLE and the operator gets a confusing
    # confirmation-id error instead of the eligibility verdict.
    if str(recommendation.recommendation) != REQUIRED_RECOMMENDATION:
        raise _refuse(
            f"daily_recommendations row {cited_recommendation_id} is a "
            f"{recommendation.recommendation!r} row, not "
            f"{REQUIRED_RECOMMENDATION!r}. A near_trigger row says 'watching, "
            "approaching'; it is not the framework recording a DECISION for "
            "that session."
        )

    if str(cited.candidate.bucket) != APLUS_BUCKET:
        raise _refuse(
            f"candidate {cited_candidate_id} is bucket "
            f"{cited.candidate.bucket!r}, not {APLUS_BUCKET!r}. That is the "
            "boundary of what is DERIVABLE, not a convenience restriction: "
            "derive_trade_origin maps a `watch` bucket to one of two origins "
            "according to `entry_path`, which is persisted NOWHERE, so a watch "
            "correction would have to COMPOSE trade_origin rather than read "
            "it."
        )

    run = get_evaluation_run_by_id(conn, cited.evaluation_run_id)
    if run is None:
        raise _refuse(
            f"candidate {cited_candidate_id} names evaluation run "
            f"{cited.evaluation_run_id}, which does not exist.")

    # Rung 10 -- canonical validation BEFORE any comparison uses these values.
    # They live in `_authorize` and NOT only in the model / DDL, because
    # `--dry-run` constructs no model and inserts no row: with the checks one
    # layer down, a schema-legal '2026-02-30' passes a LEXICAL `<=` in preview
    # and the apply path then dies at model construction -- preview says GO,
    # apply says NO.
    candidate_anchor = _require_session_date(
        run.action_session_date,
        what=f"evaluation run {run.id}'s action_session_date",
    ).isoformat()
    recommendation_anchor = _require_session_date(
        recommendation.action_session_date,
        what=(f"daily_recommendations row {cited_recommendation_id}'s "
              "action_session_date"),
    ).isoformat()
    run_ts_parsed = _require_naive_datetime(
        run.run_ts, what=f"evaluation run {run.id}'s run_ts")
    run_ts_raw = str(run.run_ts).strip()

    # Rungs 11 and 12 -- CARDINALITY first, then the confirmation compare.
    _bind_the_recommendation(
        conn,
        evaluation_run_id=int(cited.evaluation_run_id),
        ticker=trade_ticker,
        supplied_recommendation_id=cited_recommendation_id,
    )

    # Rungs 13 and 14 -- the contemporaneity comparisons, on PARSED dates.
    if candidate_anchor > fill_session:
        raise _refuse(
            f"the cited candidate's evaluation_runs.action_session_date "
            f"({candidate_anchor}) POST-DATES the authoritative entry fill's "
            f"session ({fill_session}), so the framework wrote that record "
            "AFTER the trade was already filled. It cannot be the record this "
            "trade came from."
        )
    if recommendation_anchor > fill_session:
        raise _refuse(
            f"the cited daily_recommendations.action_session_date "
            f"({recommendation_anchor}) POST-DATES the authoritative entry "
            f"fill's session ({fill_session}), so the framework wrote that "
            "record AFTER the trade was already filled."
        )

    # Rung 15 -- the LAST-WORD guard, unless the 22-A latch ladder is the
    # authority. NOT skipped silently: `_authorize` decides, and the ONE thing
    # that can turn it off is an admitted accepted-order mandate whose fire
    # this citation must already equal.
    if run_last_word_guard:
        _assert_last_word_before_the_fill(
            conn,
            ticker=trade_ticker,
            fill_session=fill_session,
            cited_candidate_id=cited_candidate_id,
        )

    return _Anchored(
        trade=trade,
        entry_fill=entry_fill,
        fill_session=fill_session,
        cited=cited,
        run=run,
        recommendation=recommendation,
        candidate_anchor=candidate_anchor,
        recommendation_anchor=recommendation_anchor,
        run_ts_raw=run_ts_raw,
        run_ts_utc=_to_utc_naive(run_ts_parsed).isoformat(),
        run_ts_parsed=run_ts_parsed,
    )


# ---------------------------------------------------------------------------
# THE AS-OF REGISTRY (refusal-ladder rungs 16-18).
# ---------------------------------------------------------------------------


def _load_validated_intervals(
    conn: sqlite3.Connection, hypothesis_id: int,
) -> list[_AsOfInterval]:
    """ALL intervals for one hypothesis, every timestamp validated.

    Loaded through the EXISTING unfiltered ``list_history_for_hypothesis``.
    That reader does carry an ``ORDER BY effective_from ASC`` in SQL, which is
    harmless HERE precisely because it ORDERS without FILTERING -- no row is
    hidden -- and its ordering is discarded and re-derived on parsed values
    anyway. The rule against lexical SQL is about FILTERING and LIMITING,
    which lose rows; a pure ordering that loses none is safe to inherit and
    unsafe to RELY on.

    A lexical ``WHERE`` would drop a malformed interval that genuinely
    OVERLAPS the window (a basic-form ``20260811T033500`` sorts after a
    normalized ``2026-08-11T03:44:45`` bound), leaving a corrupt overlapping
    interval invisible and ONE valid interval looking uniquely authoritative --
    manufacturing exactly the false single-interval result this guard exists
    to prevent.

    ``recorded_at`` is validated too, and it was the one omission that
    mattered: it is the WHOLE retrospective guard, the column is bare
    ``TEXT NOT NULL``, and ``HypothesisStatusHistory.__post_init__`` does not
    validate it -- so ``recorded_at=''`` sorts before EVERY valid ``run_ts``,
    satisfies the guard lexically, and authorizes an interval whose recording
    time is unknowable. A validation manifest is complete only if it covers
    every value the DECISION reads, and this one was decisive precisely
    because it was newest.
    """
    from swing.data.repos.hypothesis_status_history import (
        list_history_for_hypothesis,
    )

    try:
        history = list_history_for_hypothesis(conn, hypothesis_id)
    except ValueError as exc:
        # `HypothesisStatusHistory.__post_init__` compares `effective_to`
        # against `effective_from` LEXICALLY, so a malformed basic-form bound
        # can make the READER itself raise while hydrating. Left bare, that
        # escapes as an untyped ValueError with no "Nothing was written" and
        # no hypothesis named -- a refusal the operator cannot act on. The
        # reader is still the project's existing UNFILTERED one; only the
        # hydration failure is given this surface's own voice.
        raise _refuse(
            f"hypothesis {hypothesis_id}'s status history could not be read: "
            f"{exc}. A malformed interval bound is schema-legal (the columns "
            "are bare TEXT), and this surface refuses rather than deriving a "
            "status from the rows that happen to hydrate."
        ) from exc
    out: list[_AsOfInterval] = []
    for row in history:
        what = f"hypothesis {hypothesis_id} history row {row.history_id}"
        start = _require_naive_datetime(
            row.effective_from, what=f"{what}'s effective_from")
        end = None
        if row.effective_to is not None:
            end = _require_naive_datetime(
                row.effective_to, what=f"{what}'s effective_to")
            if end < start:
                raise _refuse(
                    f"{what} ends ({row.effective_to}) before it begins "
                    f"({row.effective_from}).")
        recorded = _require_naive_datetime(
            row.recorded_at, what=f"{what}'s recorded_at")
        out.append(_AsOfInterval(
            history_id=int(row.history_id),
            hypothesis_id=int(row.hypothesis_id),
            status=str(row.status),
            start=start,
            end=end,
            recorded_at=recorded,
            recorded_at_raw=str(row.recorded_at),
            effective_from_raw=str(row.effective_from),
            effective_to_raw=(
                None if row.effective_to is None else str(row.effective_to)),
        ))
    return out


def _assert_outside_the_clock_margin(
    intervals: list[_AsOfInterval], *, lo: datetime, hi: datetime,
) -> None:
    """REFUSE when any inspected boundary sits within +/-24h of a window bound.

    A naive stamp carries no zone and nothing records where the box was when it
    was written; a laptop that travelled, or an HST assumption applied to a
    machine that later moved, silently shifts every historical comparison.
    Inside the band a wrong-by-hours conversion could flip the verdict; outside
    it the ten-hour question cannot change the answer. So inside, decline.

    **CALLED ONLY AFTER `_as_of_status` HAS ALREADY DECLINED TO REFUSE, and
    that ordering is load-bearing.** The margin exists to protect a verdict a
    wrong-by-hours conversion could FLIP; when the interval ladder has already
    refused, the verdict is the conservative one and no flip is possible. Run
    the other way round, this check PRE-EMPTS every in-window transition -- a
    transition strictly inside a 14-minute window is necessarily within 24
    hours of both bounds -- so the specific "the status CHANGED INSIDE the
    window" refusal becomes UNREACHABLE and its test can only ever assert the
    margin message. The accept/refuse behaviour is identical either way; only
    the message the operator reads differs, and it differs in the direction
    that tells him what actually happened.

    Live cost, measured: none. H1's only interval begins 2026-04-25 and never
    ends, while the CADL window is 107 days away -- which is exactly why the
    margin refusal CANNOT stand in for a positive normalization assertion.
    """
    for interval in intervals:
        for label, boundary in (
            ("effective_from", interval.start), ("effective_to", interval.end),
            # `recorded_at` BELONGS HERE (Codex R2 Major 3). The margin exists
            # to protect a verdict a wrong-by-hours conversion could flip, and
            # `_assert_contemporaneous_interval` DECIDES AUTHORIZATION by
            # comparing `recorded_at` against the zone-converted lower bound --
            # so omitting it left the one comparison the margin was built for
            # unprotected. Concretely: a 17:30 local run is assumed 03:30 UTC
            # under HST, so a 02:00 UTC `recorded_at` reads contemporaneous;
            # had that run actually been written under PDT its real UTC time
            # was 00:30 and the same record is RETROSPECTIVE. With distant
            # interval bounds the margin never fired and the claimed
            # accept/refuse equivalence was false.
            ("recorded_at", interval.recorded_at),
        ):
            if boundary is None:
                continue
            for bound_name, bound in (("lower", lo), ("upper", hi)):
                if abs(boundary - bound) <= CLOCK_MARGIN:
                    raise _refuse(
                        f"hypothesis {interval.hypothesis_id} history row "
                        f"{interval.history_id}'s {label} "
                        f"({boundary.isoformat()}) is within 24 hours of the "
                        f"{bound_name} window bound ({bound.isoformat()} UTC). "
                        "The pipeline's timestamps are naive LOCAL and the "
                        "audit table's are naive UTC, and nothing records "
                        "which zone the box was in when either was written -- "
                        "so inside that band a wrong-by-hours conversion could "
                        "flip this verdict and the honest answer is to decline "
                        "rather than guess."
                    )


def _as_of_status(
    intervals: list[_AsOfInterval],
    *,
    hypothesis_id: int,
    lo: datetime,
    hi: datetime,
) -> _AsOfInterval | None:
    """The covering interval, or None when the hypothesis was NOT YET PRESENT.

    THE QUERY IS ON INTERVALS INTERSECTING THE WINDOW, NOT COVERING IT, AND
    THAT DISTINCTION IS THE WHOLE GUARD. Counting only COVERING intervals and
    expecting "more than one" on a mid-window transition is wrong: the
    production writer CLOSES the predecessor (`UPDATE prior SET effective_to`)
    and THEN INSERTs the successor, both at the same instant `t`, so a
    transition strictly inside the window yields two ADJACENT half-open
    intervals NEITHER of which covers it -- and the rule would fall through to
    its "no covering interval" branch and SILENTLY EXCLUDE the hypothesis
    instead of refusing.

    Half-open `[effective_from, effective_to)`; `effective_to IS NULL` means
    still current.
    """
    if not intervals:
        raise _refuse(
            f"hypothesis {hypothesis_id} has NO status-history rows at all. "
            "The audit table this guard rests on is incomplete for it, so the "
            "status as of the cited record cannot be established."
        )
    intersecting = [
        i for i in intervals
        if i.start <= hi and (i.end is None or i.end > lo)
    ]
    if not intersecting:
        earliest = min(i.start for i in intervals)
        if hi < earliest:
            # NOT YET PRESENT -- exclude, do NOT refuse. Migration 0026 created
            # H5 on 2026-06-09 with its history starting there, so refusing on
            # absence would make EVERY citation older than that uncorrectable
            # because an unrelated FUTURE hypothesis had not yet existed. It is
            # also what the matcher itself does: it omits non-active rows
            # rather than erroring.
            return None
        raise _refuse(
            f"hypothesis {hypothesis_id}'s status history has a GAP over the "
            f"window [{lo.isoformat()}, {hi.isoformat()}] UTC: no interval "
            "intersects it and the window does not precede the hypothesis's "
            "earliest interval."
        )
    if len(intersecting) == 1:
        only = intersecting[0]
        covers = only.start <= lo and (only.end is None or only.end > hi)
        if covers:
            return only
    raise _refuse(
        f"hypothesis {hypothesis_id}'s status CHANGED INSIDE the window "
        f"[{lo.isoformat()}, {hi.isoformat()}] UTC "
        f"({len(intersecting)} intersecting interval(s), none covering it). "
        "run_ts is the run's START and the record is persisted later, so the "
        "status the framework evaluated against is ambiguous here."
    )


def _assert_contemporaneous_interval(
    interval: _AsOfInterval, *, run_ts_utc: datetime,
) -> None:
    """REFUSE a RETROSPECTIVE interval -- one recorded after the window began.

    ``0017_phase9_risk_policy_and_reconciliation.sql`` seeds one interval per
    registry row with ``effective_from`` = a day-start anchor of the registry's
    ``created_at`` but ``recorded_at`` = MIGRATION APPLY TIME -- the migration's
    own comment says so. Those seeds are BACKDATED ASSERTIONS, not
    contemporaneous records, and the binding rule admits only the framework's
    own contemporaneous record. Disclosure is not authorization, and "otherwise
    the correction is unavailable" is an AVAILABILITY argument rather than
    evidence of contemporaneity.

    Compared against the UTC bound and NEVER against the raw local one:
    ``recorded_at`` is naive UTC and that comparison would be wrong by ten
    hours.
    """
    if interval.recorded_at > run_ts_utc:
        raise _refuse(
            f"hypothesis {interval.hypothesis_id}'s status interval "
            f"(history row {interval.history_id}) was recorded at "
            f"{interval.recorded_at_raw} UTC, which POST-DATES the cited "
            f"record's window start ({run_ts_utc.isoformat()} UTC). It is a "
            "RETROSPECTIVE assertion -- migration 0017 backdated its seed "
            "intervals exactly this way -- and a backdated interval is not the "
            "framework's contemporaneous record of its own status."
        )


@dataclass(frozen=True)
class _FireKeys:
    """The three cohort keys a FIRE determines, plus its as-of evidence."""

    hypothesis_label: str
    candidate_id: int
    trade_origin: str
    hypothesis_id: int
    hypothesis_name: str
    status_interval: Any
    pipeline_run_id: int
    pipeline_finished_ts_raw: str
    pipeline_snapshot: dict[str, Any]
    status_window_upper_utc: str


def derive_cohort_keys_for_fire(
    conn: sqlite3.Connection,
    *,
    candidate: Any,
    candidate_id: int,
    evaluation_run_id: int,
    run_ts_parsed: datetime,
    gate: Any = None,
) -> _FireKeys:
    """RUNGS 16-18 AS A FUNCTION OF THE FIRE -- the ONE derivation.

    Extracted at 22-A task 7 (plan S2.6.1) so the LATCH LADDER and the
    LAST-WORD guard derive the same three cohort keys from the same code
    rather than from two spellings that agree today.  ``_derive`` calls it
    and is otherwise unchanged; the extraction is BEHAVIOUR-PRESERVING and
    the whole Demand-C suite staying green unchanged is what pins that.

    ``gate`` IS WHAT MAKES IT ORDER-PRESERVING, and it is a parameter
    rather than a comment because the alternative silently reorders
    refusals.  The correction path has TWO fill-specific checks that must
    run AFTER the persistence bound is validated and BEFORE the as-of
    registry is built -- the inverted-window check and rung 14a's
    same-session creation-order gate.  Moving them after the registry
    would change WHICH refusal a doubly-bad record reports, and the
    Demand-C suite pins those messages.  The latch path passes ``None``:
    it has no fill-vs-record ordering question, because its authority is
    an append-only row the broker's acceptance created rather than a
    ranking over the framework's bucket series.

    ``run_ts_parsed`` is supplied by the caller because the correction
    path has already validated it on its own anchor; parsing it a second
    time here would be a second reader of one value (#11).  So are
    ``candidate_id`` and ``evaluation_run_id``: the ``Candidate``
    dataclass carries NEITHER (measured -- ``'Candidate' object has no
    attribute 'evaluation_run_id'``), and inferring them from a row the
    caller already holds is how a reader starts disagreeing with the row
    the citation names.

    THE MATCHER STEP IS `_as_of_narrow_matches` (sg-label T1.6 step 7),
    factored out so the watch-fire relabel's last-fire walk reads the SAME
    as-of narrow matcher, through ONE function, that this derivation reads.
    The factoring moved code and changed no refusal and no order: the
    exactly-one assertion stays HERE, on top of it.
    """
    from swing.metrics.funnel import APLUS_TRADE_ORIGIN
    from swing.trades.entry import canonicalize_hypothesis_label

    narrow = _as_of_narrow_matches(
        conn, candidate=candidate, evaluation_run_id=evaluation_run_id,
        run_ts_parsed=run_ts_parsed, gate=gate)
    matches = narrow.matches
    bound = narrow.bound
    covering_by_hypothesis = narrow.covering_by_hypothesis
    hi = narrow.hi
    run_id = int(evaluation_run_id)
    if len(matches) != 1:
        raise _refuse(
            f"the matcher returned {len(matches)} hypothesis matches for "
            f"candidate {candidate_id} against the registry AS "
            f"OF the cited record "
            f"({[m.hypothesis_name for m in matches]}); exactly one is "
            "required. An `aplus` candidate matches the A+ baseline and only "
            "it today, but the registry is DATA and this asserts rather than "
            "assumes that."
        )
    match = matches[0]

    interval = covering_by_hypothesis[int(match.hypothesis_id)]
    if interval.status != "active":  # pragma: no cover -- matcher guarantees
        raise _refuse(
            f"hypothesis {match.hypothesis_id} matched while its as-of status "
            f"was {interval.status!r}.")
    # THE CITATION GRAPH IS ASSERTED, NOT MERELY ARRANGED (Codex R2 Major 1).
    # The audit row's FKs prove each cited row EXISTS; nothing in SQLite can
    # express "this interval belongs to that hypothesis" or "this candidate
    # belongs to that run" across tables without composite FKs against UNIQUE
    # indexes on tables this arc does not own. The SERVICE can and now does say
    # so about its own output, so the coherence it arranges is also CHECKED.
    if interval.hypothesis_id != int(match.hypothesis_id):  # pragma: no cover
        raise _refuse(
            f"the covering interval (history row {interval.history_id}) "
            f"belongs to hypothesis {interval.hypothesis_id}, not to the "
            f"matched hypothesis {match.hypothesis_id}.")
    if int(bound.snapshot["evaluation_run_id"]) != run_id:  # pragma: no cover
        raise _refuse(
            f"pipeline run {bound.pipeline_run_id} owns evaluation run "
            f"{bound.snapshot['evaluation_run_id']}, not {run_id}.")

    label = canonicalize_hypothesis_label(match.suggested_label_descriptive)
    if not label:
        raise _refuse(
            "the framework's own label builder produced an empty label for "
            f"candidate {candidate_id}.")

    return _FireKeys(
        hypothesis_label=label,
        candidate_id=int(candidate_id),
        # IMPORTED from `swing.metrics.funnel`, never a third copy of the
        # literal (#11). A drift test pins it against `origin.py`'s mapping.
        trade_origin=APLUS_TRADE_ORIGIN,
        hypothesis_id=int(match.hypothesis_id),
        hypothesis_name=str(match.hypothesis_name),
        status_interval=interval,
        pipeline_run_id=bound.pipeline_run_id,
        pipeline_finished_ts_raw=str(bound.finished_ts),
        pipeline_snapshot=bound.snapshot,
        status_window_upper_utc=hi.isoformat(),
    )


@dataclass(frozen=True)
class _NarrowMatches:
    """The as-of narrow matcher's output for ONE candidate row, plus the
    context the derivation reads after it (the bound, the covering
    intervals, the UTC window)."""

    matches: list
    bound: Any
    covering_by_hypothesis: dict
    lo: datetime
    hi: datetime


def _as_of_narrow_matches(
    conn: sqlite3.Connection,
    *,
    candidate: Any,
    evaluation_run_id: int,
    run_ts_parsed: datetime,
    gate: Any = None,
) -> _NarrowMatches:
    """Rungs 16-17 and the matcher call of rung 18, for ONE candidate row.

    Factored out of ``derive_cohort_keys_for_fire`` VERBATIM (sg-label T1.6
    step 7): the persistence bound, the started_ts validation, the
    inverted-window check, the caller's ``gate``, the AS-OF registry, then
    ``match_candidate_to_hypotheses`` with ``include_baseline`` at its False
    default. It returns the match LIST and makes no cardinality judgment:
    the derivation asserts exactly one, and the watch-fire walk reads zero
    (pass over), one (the fire) or more (ambiguous, refused).
    """
    from dataclasses import replace

    from swing.data.repos.hypothesis import list_hypotheses
    from swing.data.repos.pipeline import evaluation_run_persistence_bound
    from swing.recommendations.hypothesis import match_candidate_to_hypotheses

    run_id = int(evaluation_run_id)

    # Rung 16 -- the window's UPPER BOUND, and the row that supplies it.
    bound = evaluation_run_persistence_bound(conn, evaluation_run_id=run_id)
    if bound is None:
        raise _refuse(
            f"evaluation run {run_id} has no single COMPLETE pipeline_runs row "
            "with a finished_ts, so the instant at which its records were "
            "persisted is UNBOUNDED ABOVE. run_ts is a run-START stamp (14m19s "
            "of uncertainty on the live CADL run), so without an upper bound "
            "the hypothesis-status window cannot be closed."
        )
    finished_parsed = _require_naive_datetime(
        bound.finished_ts,
        what=f"pipeline run {bound.pipeline_run_id}'s finished_ts")
    # `started_ts` rides into the frozen snapshot, so it is validated too
    # (Codex R2 Major 2). It is a bare TEXT column like every other timestamp
    # here, and an unvalidated value would be frozen into an audit row as
    # though the surface had vouched for it.
    if bound.snapshot.get("started_ts") is not None:
        _require_naive_datetime(
            bound.snapshot["started_ts"],
            what=f"pipeline run {bound.pipeline_run_id}'s started_ts")
    # THE INVERTED-WINDOW CHECK IS UNCONDITIONAL (Codex 22A-R3-07). It was
    # classified as fill-specific and put in the `gate`, so the LATCH path --
    # which passes `gate=None`, having no fill-vs-record ordering question --
    # skipped it entirely. But a pipeline run that FINISHED before its own
    # evaluation run STARTED is incoherent about the RECORD, not about the
    # fill: the window it bounds is inverted whoever is asking, and a latch
    # admission would have derived its label from it in silence.
    if finished_parsed < run_ts_parsed:
        raise _refuse(
            f"pipeline run {bound.pipeline_run_id} finished "
            f"({bound.finished_ts}) BEFORE evaluation run {run_id} started "
            f"({run_ts_parsed.isoformat()}); the window is inverted and cannot "
            "bound anything."
        )
    if gate is not None:
        gate(bound, finished_parsed)

    lo = _to_utc_naive(run_ts_parsed)
    hi = _to_utc_naive(finished_parsed)

    # Rung 17 -- the AS-OF registry.
    #
    # `match_candidate_to_hypotheses` filters `h.status == 'active'` on the
    # rows handed to it, so passing TODAY's `list_hypotheses(conn)` would make
    # the derived hypothesis a function of PRESENT-DAY MUTABLE STATE -- exactly
    # what the binding rule forbids, one level up from the values themselves.
    # The failure is two-directional and both directions are wrong: a
    # hypothesis PAUSED when the record was written but active today would be
    # assigned anyway, and one active then and closed now would be refused.
    # Not hypothetical -- H2 has a real active/paused/active cycle and H3 went
    # active -> closed-target-met; only H1's own history is uninterrupted,
    # which is why the CADL case would have come out right BY LUCK.
    as_of_rows = []
    covering_by_hypothesis: dict[int, _AsOfInterval] = {}
    for entry in list_hypotheses(conn):
        intervals = _load_validated_intervals(conn, int(entry.id))
        covering = _as_of_status(
            intervals, hypothesis_id=int(entry.id), lo=lo, hi=hi)
        # The margin guards a verdict that could FLIP, so it runs only where
        # the ladder above did NOT already refuse -- both the "use it" verdict
        # and the NOT-YET-PRESENT exclusion, since either lets the correction
        # proceed. See `_assert_outside_the_clock_margin`.
        _assert_outside_the_clock_margin(intervals, lo=lo, hi=hi)
        if covering is None:
            continue  # NOT YET PRESENT -- excluded, not refused.
        _assert_contemporaneous_interval(covering, run_ts_utc=lo)
        covering_by_hypothesis[int(entry.id)] = covering
        as_of_rows.append(replace(entry, status=covering.status))

    # Rung 18 -- the hypothesis is DERIVED, not chosen.
    #
    # `include_baseline` stays at its False default: the broad-watch fallback
    # is a caller-side opt-in for the recommendation surface, and firing it
    # here would let a FALLBACK rule label a correction.
    matches = match_candidate_to_hypotheses(
        candidate, registry=as_of_rows)
    return _NarrowMatches(
        matches=list(matches), bound=bound,
        covering_by_hypothesis=covering_by_hypothesis, lo=lo, hi=hi)




def _derive(
    conn: sqlite3.Connection, anchored: _Anchored, *,
    run_fill_gate: bool = True,
) -> _Derived:
    """Rungs 16-18, then the three values -- each a function of the record.

    THE DERIVATION ITSELF NOW LIVES IN ``derive_cohort_keys_for_fire``
    (22-A task 7, plan S2.6.1), shared with the latch ladder.  What stays
    HERE is the check that is about the FILL rather than about the fire,
    handed to the shared derivation as its ``gate`` so it runs at exactly the
    point it always did.

    ``run_fill_gate`` is the 22-A dispatch, and it is the SAME dispatch that
    turns off the last-word guard (Codex 22A-R6-07).  Rung 14a asks whether
    the cited record can be shown to PRE-DATE the fill -- a question about
    ranking the framework's bucket series against the fill's session.  Under
    ``latch_ladder`` the citation is FORCED to the fire an append-only broker
    acceptance created, so there is nothing to rank and the question is moot;
    leaving the gate armed produced an AUTHORIZE-THEN-REFUSE divergence in
    which the ladder admitted and the derivation then refused.  The
    INVERTED-WINDOW check is unaffected: it moved into the shared derivation's
    unconditional half precisely because it is about the RECORD.

    THE GATE ITSELF IS `_same_session_creation_order_gate` (sg-label T1.6
    step 8): the watch-fire relabel passes the SAME rung for its one
    candidate anchor, so the rung has one spelling."""
    keys = derive_cohort_keys_for_fire(
        conn, candidate=anchored.cited.candidate,
        candidate_id=int(anchored.cited.candidate_id),
        evaluation_run_id=int(anchored.cited.evaluation_run_id),
        run_ts_parsed=anchored.run_ts_parsed,
        gate=(_same_session_creation_order_gate(
            ((anchored.candidate_anchor,
              "the cited candidate's evaluation run"),
             (anchored.recommendation_anchor,
              "the cited recommendation's run")),
            fill_session=anchored.fill_session)
            if run_fill_gate else None))
    if int(anchored.cited.evaluation_run_id) != int(anchored.run.id):
        raise _refuse(  # pragma: no cover -- the run is fetched BY that id
            f"candidate {anchored.cited.candidate_id} belongs to evaluation "
            f"run {anchored.cited.evaluation_run_id}, but the cited run is "
            f"{anchored.run.id}.")
    return _Derived(
        hypothesis_label=keys.hypothesis_label,
        candidate_id=keys.candidate_id,
        trade_origin=keys.trade_origin,
        hypothesis_id=keys.hypothesis_id,
        hypothesis_name=keys.hypothesis_name,
        status_interval=keys.status_interval,
        pipeline_run_id=keys.pipeline_run_id,
        pipeline_finished_ts_raw=keys.pipeline_finished_ts_raw,
        pipeline_snapshot=keys.pipeline_snapshot,
        status_window_upper_utc=keys.status_window_upper_utc,
    )


def _same_session_creation_order_gate(
    anchors: tuple[tuple[str, str], ...], *, fill_session: str,
) -> Any:
    """Rung 14a as a ``gate`` for ``derive_cohort_keys_for_fire``.

    ``anchors`` is ``((anchor_session, label), ...)``: kind 1 passes its
    candidate AND recommendation anchors, kind 2 its one candidate anchor.
    Extracted from ``_derive`` (sg-label T1.6 step 8) with its refusal text
    unchanged."""
    def _fill_gates(bound, finished_parsed) -> None:
        # THE INVERTED-WINDOW CHECK USED TO LIVE HERE and has MOVED into the
        # shared derivation's unconditional half (Codex 22A-R3-07): it is a
        # statement about the RECORD, so the latch path -- which passes no
        # gate -- must run it too. What remains here is the ONE check that is
        # genuinely about the FILL.
        # RUNG 14a -- THE SAME-SESSION CREATION-ORDER GATE (Codex R1 Major 1).
        #
        # `<=` is the Director's ruling and is NOT relitigated here. His REASON for
        # it is that a session-N record is produced by the run on the EVENING of
        # session N-1, so its creation strictly precedes any session-N fill BY
        # CONSTRUCTION. That reason is true of the nightly schedule and FALSE in
        # general: `action_session_for_run` returns the CURRENT session before the
        # close, so a manual mid-session run on session N produces a session-N
        # record CREATED AFTER a trade that already filled that session. Measured
        # on the live DB: 25 of 139 evaluation runs have
        # `date(run_ts) == action_session_date`, and 3 `aplus` candidates live in
        # them -- so this is reachable, not theoretical.
        #
        # The gate ENFORCES the ruling's own reason instead of weakening its
        # encoding: equality still ACCEPTS wherever the reason holds, and refuses
        # ONLY where the record demonstrably could have been written after the
        # fill. It compares a naive-LOCAL pipeline stamp against a session DATE --
        # never a fill's clock TIME, which is the synthetic `T16:00:00` placeholder
        # on all 46 live fills and carries no information. Inventing a third clock
        # domain to order them is exactly what this arc refuses to do.
        #
        # Direction: a REFUSAL only. It can never accept something `<=` refuses.
        for anchor, label in anchors:
            if anchor != fill_session:
                continue
            if bound.finished_ts[:10] >= fill_session:
                raise _refuse(
                    f"{label} carries action_session_date {anchor}, which EQUALS "
                    f"the authoritative entry fill's session ({fill_session}), and "
                    f"pipeline run {bound.pipeline_run_id} finished at "
                    f"{bound.finished_ts} -- on that same session or later. "
                    "Same-session citations are admissible because a session-N "
                    "record is normally produced by the run on the EVENING of "
                    "session N-1, so its creation precedes any session-N fill; "
                    "this run does not have that shape, so it cannot be shown to "
                    "pre-date the fill. The fill's own clock time is the synthetic "
                    "T16:00:00 placeholder and cannot order them."
                )

    return _fill_gates


@dataclass(frozen=True)
class CohortProvenanceCorrectionPreview:
    """What ``--dry-run`` knows, and what it deliberately does not.

    There is no predicted cohort read: forecasting ``in_flight_sample`` would
    re-implement ``compute_hypothesis_progress_breakdown`` in the preview path,
    and a second implementation of a derivation is the two-path-divergence
    class invited into a preview. A dry run may show what it knows and MUST
    say what it does not.
    """

    trade_id: int
    ticker: str
    state: str
    cited_candidate_id: int
    # NONE on a kind-2 (watch_fire_relabel) or kind-3 (watch_fire_fill_unset)
    # preview: those kinds cite no recommendation (the presence CHECK, 0042
    # for kind 2 and 0043 for kind 3).
    cited_daily_recommendation_id: int | None
    cited_evaluation_run_id: int
    cited_pipeline_run_id: int
    cited_hypothesis_id: int
    cited_hypothesis_name: str
    cited_hypothesis_status_history_id: int
    entry_fill_id: int
    entry_fill_session_date: str
    candidate_action_session_date: str
    recommendation_action_session_date: str | None
    run_ts_raw: str
    run_ts_utc: str
    pipeline_finished_ts_raw: str
    status_window_upper_utc: str
    derivation_rule_version: str
    pre_values: dict[str, Any]
    post_values: dict[str, Any]
    na_criterion_suffix_note: str | None = None
    already_applied_correction_id: int | None = None
    # THE 22-A TIER AND ITS CITATION. Defaulted to the `last_word` shape so an
    # existing constructor site cannot silently produce a row claiming an
    # admission it never made.
    admission_tier: str = PROVENANCE_ADMISSION_TIER_LAST_WORD
    cited_latch_link_id: int | None = None
    cited_latch_validity_intent_id: int | None = None
    cited_latch_place_intent_id: int | None = None
    cited_latch_broker_order_id: str | None = None
    cited_latch_admission_basis: str | None = None
    # 22-A2: a tier-2 admission's four clauses (criterion -> verdict text) and
    # its interval prose; ``tier2_note`` when evidence met an already-applied
    # trade (E-18).
    tier2_clauses: tuple[tuple[str, str], ...] = ()
    tier2_interval_prose: str | None = None
    tier2_note: str | None = None
    # sg-label (migration 0042): which correction KIND this preview is for.
    correction_kind: str = PROVENANCE_CORRECTION_KIND_FILL_UNSET
    # D108 B2 (`L-F12` = D): what ``--cite-fire-candidate`` DETECTED. Set by
    # the detecting entry point (``preview_fire_correction``) only; None from
    # every kind's own function.
    detection: FireCorrectionDetection | None = None


def _reason_or_refuse(reason: Any) -> str:
    if not isinstance(reason, str) or not reason.strip():
        raise _refuse("--reason must be a non-empty string.")
    return reason.strip()


@dataclass(frozen=True)
class _LatchCitation:
    """The `latch_ladder` tier's five citation columns, resolved.

    ``None`` in place of this object means the tier is ``last_word``: the
    correction is authorized by the framework's bucket series, the last-word
    guard runs, and all five columns stay NULL. The paired-NULL rule is the
    schema's (0037's citation trigger); this dataclass is what makes the two
    states unrepresentable-in-between on the service side.
    """

    link_id: int
    validity_intent_id: int
    place_intent_id: int
    broker_order_id: str
    fire_candidate_id: int
    probe_json: str
    # THE PROBE'S VERDICT, carried to the operator surface (S2.7). `armed`
    # means the mandate was alive with no terminal at all;
    # `subject_fill_wins_same_session_tie` means a terminal landed ON the fill
    # session and the fill won the tie. Those are DIFFERENT admissions and an
    # operator reading only "latch_ladder" cannot tell them apart.
    admission_basis: str | None = None
    # 22-A2: the seventh-column blob (``json.dumps(..., sort_keys=True)``),
    # present ONLY when rung 9 was escaped by the four-part conjunction. Its
    # presence is what the tier is DETECTED from.
    frozen_value_evidence_json: str | None = None


def _resolve_latch_citation(
    conn: sqlite3.Connection,
    cfg: Any,
    *,
    trade: Any,
    trade_id: int,
    entry_fill: _EntryFill,
    tier2: Tier2Request | None = None,
) -> _LatchCitation | None:
    """The 22-A ladder, run over the trade's AUTHORITATIVE ENTRY FILL (S2.7).

    Returns a citation (tier ``latch_ladder``) or ``None`` (tier
    ``last_word``). A RECOGNISED-BUT-REFUSED mandate returns NEITHER: it
    RAISES.

    THE THREE OUTCOMES, AND WHY THE MIDDLE ONE CANNOT FALL BACK.
    ``resolve_latched_provenance`` is three-valued, and the correction path
    maps the three onto DIFFERENT authorities:

      * admitted                   -> ``latch_ladder``; the citation is FORCED
        to the fire an append-only broker acceptance created, so there is
        nothing for an operator to rank and the last-word guard is not run.
      * recognised_but_underivable -> REFUSE the whole correction, naming the
        decline reason. Falling through to ``last_word`` would let an operator
        correct a trade whose mandate the ladder REFUSED -- citation shopping
        through the back door, on the one surface that exists to close it.
      * neither flag               -> ``last_word``, the pre-22-A ladder
        byte-for-byte.

    THE SUBJECT IS EXCLUDED, AND WITHOUT THAT THE SURFACE CANNOT WORK AT ALL.
    The subject trade's own entry fill already exists here, and the fold's
    windowed fill rung admits any NULL-candidate, same-ticker, in-zone entry --
    so an unexcluded probe returns ``clear_reason='fill'`` for the very
    mandate it is being asked about (measured; case 17 asserts both
    directions). ``exclude_trade_ids`` is passed EXPLICITLY rather than left to
    the resolver's ``trade_id``-derived default, because the parameter is the
    clause case 17 exists for and a default is how it comes back silently.

    THE REQUEST SHIM IS BUILT FROM THE FILL, NEVER FROM THE TRADE ROW.
    ``trades.entry_date`` and ``trades.entry_price`` are OPERATOR-EDITABLE and,
    on this surface, are among the values a correction may be repairing. The
    fill is the broker's own record: its session, its price, its quantity, its
    origin and its envelope. Reading the trade row instead would probe a
    DIFFERENT world from the one the fill happened in.

    ``cfg is None`` -> the resolver's ``no_config`` outcome. THAT IS ONLY
    ``last_word`` WHERE THE FILL'S ORDER RESOLVES TO NO LINK (Codex 22A-R9-07,
    correcting a sentence the 22A-R7-01 fix made false while it still read
    true). A LINKED fill with no config is RECOGNISED and refused, so this
    function RAISES rather than quietly selecting the other authority -- and
    the citation trigger's ``last_word`` branch refuses such a row anyway, so
    the guarantee does not depend on this path having been reached. What
    ``cfg=None`` still keeps byte-identical is the UNLINKED case, which is
    every pre-22-A caller's world.
    """
    # THE OPERANDS COME OFF THE RESOLVED FILL, NOT OFF A SECOND SELECT (Codex
    # 22A-R14-02).  They used to be re-read here, so "the values frozen into
    # the audit row" and "the values the ladder ran on" were two reads that
    # agreed by circumstance; the snapshot's whole claim is that they are the
    # SAME values, and one read is what makes that structural rather than
    # coincidental.
    quantity = entry_fill.quantity
    price = entry_fill.price
    fill_origin = entry_fill.fill_origin
    envelope = entry_fill.envelope

    # THE AUTHORITY READS THE SUBJECT FILL'S ENVELOPE HERE, AND THE READING IS
    # PERSISTED BEFORE ANY ROW CITES IT (PERSIST-CANONICAL, CHARC + RD
    # 2026-08-26).
    #
    # Migration 0037's citation trigger no longer PARSES the envelope -- it
    # compares the authority's STORED reading of the exact document on the
    # fill.  Every fill written since 0037 carries its reading from birth
    # (`insert_fill_with_event`), but every fill that EXISTED at 0037 does not:
    # the migration ships the table empty precisely so that no judgment is ever
    # made in SQL.  So the service canonicalises the subject on demand, inside
    # its own BEGIN IMMEDIATE, before it builds a citation that will be
    # compared against the result.
    #
    # IT RUNS FOR BOTH TIERS, and that is the discriminating part.  The
    # `last_word` branch ALSO consults the stored reading -- to prove the fill's
    # order resolves to no link -- so an envelope-bearing fill whose reading is
    # missing aborts on the LAST_WORD path too, which is the path most
    # corrections take.
    #
    # AND THE FAILURE IS THIS SURFACE'S OWN REFUSAL, NEVER A TRACEBACK (Codex
    # 22A-R11-04).  `record_identity` RAISES `EnvelopeIdentityDriftError` on a
    # stored reading that disagrees with today's authority -- the exact state
    # the new repository exists to DETECT -- and the CLI maps only
    # `CohortProvenanceCorrectionError`, so a legitimate detection reached the
    # operator as an unhandled traceback: a broken refusal on the one condition
    # the instrument was built for.  The underlying message is CARRIED, not
    # summarised, because it names the fill, both readings and the version.
    if envelope is not None:
        from swing.data.repos.fill_envelope_identity import (
            record_identity,
            table_exists,
        )
        try:
            if table_exists(conn):
                record_identity(
                    conn, fill_id=int(entry_fill.fill_id),
                    envelope_raw=envelope)
        except Exception as exc:  # noqa: BLE001 -- the TYPE ROSTER is the failure
            raise _refuse(
                f"trade {trade_id}'s entry fill {entry_fill.fill_id} carries a "
                f"Schwab envelope whose authoritative reading could not be "
                f"established: {exc}"
            ) from exc

    req = SimpleNamespace(
        ticker=str(trade.ticker),
        entry_date=entry_fill.session_date,
        entry_price=price,
        shares=quantity,
        fill_origin=fill_origin,
        schwab_source_value_json=envelope,
        hypothesis_label=None,
    )
    latched = resolve_latched_provenance(
        conn, cfg, req,
        trade_id=trade_id,
        exclude_trade_ids=frozenset({trade_id}),
        tier2=tier2,
    )
    if latched.decline_reason == "origin_envelope_inconsistent":
        # RD'S 22A-R3-13 RULING IS SCOPED TO THE ENTRY PATH, AND THIS IS THE
        # BOUNDARY (self-sweep, 2026-08-26).
        #
        # The ruling is about a fill whose ORIGIN says a broker filled it and
        # whose ENVELOPE names nothing: the entry proceeds, the keys land
        # honest-unset, and a WARNING names the inconsistency "so the operator
        # adjudicates a legible anomaly". THIS SURFACE IS THAT ADJUDICATION.
        # Letting the refusal below fire here would hand the operator a legible
        # anomaly and simultaneously remove the only instrument for acting on
        # it -- and it would do so on a SHIPPED, operator-witnessed path (the
        # live CADL correction of 2026-08-13), which measured 278 test failures
        # the first time it was written the other way.
        #
        # AND THE GUARD'S OWN SUBJECT DOES NOT REACH HERE. It exists to stop
        # CITATION SHOPPING -- falling back to the last-word authority after a
        # REAL mandate was refused. This reason names NO mandate; the message
        # below would literally print "broker order ?" because there is no
        # order to print. There is nothing to shop away from, so the last-word
        # ladder proceeds exactly as it did before this arc.
        #
        # The warning is NOT lost: `resolve_latched_provenance` logs it before
        # returning, so the anomaly is on the record either way.
        latched = replace(
            latched, recognised_but_underivable=False)
    if latched.recognised_but_underivable:
        order = latched.order
        detail = ""
        if latched.clear_reason is not None:
            detail = (
                f" The probe reports clear_reason={latched.clear_reason!r} on "
                f"session {latched.clear_session}.")
        # 22-A2 (R0.10 encoding 3): supplied evidence is never silently
        # ignored. A tier-2 refusal PRINTS its criterion/field; a refusal at a
        # LATER rung after rung 9's escape passed says it PASSED (CHARC ruling
        # R2-05); any other ladder refusal says the evidence was never reached.
        named = str(latched.decline_reason)
        if latched.decline_reason == "tier2_evidence_refused":
            named = f"{named}: {latched.tier2_refusal}"
        elif latched.tier2_consulted:
            detail += (" (the supplied --frozen-value-evidence PASSED rung 9; "
                       f"the ladder refused at {latched.decline_reason})")
        elif tier2 is not None:
            detail += (" (the supplied --frozen-value-evidence was not "
                       f"consulted: {latched.decline_reason})")
        raise _refuse(
            f"trade {trade_id}'s entry fill names broker order "
            f"{order.broker_order_id if order else '?'}, whose accepted latch "
            f"mandate the 22-A ladder REFUSED ({named})."
            f"{detail} A refused mandate does not fall back to the last-word "
            "ladder: correcting through the other authority would be citation "
            "shopping, which is what this surface exists to prevent."
        )
    if not latched.admitted:
        if tier2 is not None:
            raise _refuse(
                f"trade {trade_id}: {TIER2_NO_LATCH_REFUSAL}. Its entry fill "
                f"{entry_fill.fill_id} resolves to no accepted latch order, so "
                "the correction's tier would be last_word and the supplied "
                "--frozen-value-evidence has nothing to escape. Nothing was "
                "written.")
        return None

    order = latched.order
    if order is None:  # pragma: no cover -- an admission always carries one
        raise _refuse(
            f"trade {trade_id}'s latch admission carries no order; the "
            "citation cannot be recorded.")
    evidence = latched.probe_evidence or {}
    return _LatchCitation(
        link_id=int(order.link_id),
        validity_intent_id=int(order.validity_intent_id),
        place_intent_id=int(order.place_intent_id),
        broker_order_id=str(order.broker_order_id),
        fire_candidate_id=int(order.candidate_id),
        probe_json=json.dumps(evidence, sort_keys=True),
        admission_basis=evidence.get("admission_basis"),
        frozen_value_evidence_json=(
            None if latched.frozen_value_evidence is None
            else json.dumps(latched.frozen_value_evidence, sort_keys=True)),
    )


def _admission_basis_of(raw: Any) -> str | None:
    """The stored blob's `$.admission_basis`, or ``None`` on any unreadable
    shape. A READ surface must degrade rather than raise: the row is already
    written and the trigger already vouched for it, so a parse failure here is
    a display question, not an integrity one."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        blob = json.loads(raw)
    except (TypeError, ValueError):
        return None
    if not isinstance(blob, dict):
        return None
    basis = blob.get("admission_basis")
    return basis if isinstance(basis, str) else None


def _tier2_surface(
    latch: _LatchCitation | None,
) -> tuple[tuple[tuple[str, str], ...], str | None]:
    """A tier-2 admission's operator surface: the four clauses (criterion ->
    verdict text) and the interval prose, both read off the ONE blob the row
    will carry -- never re-derived, so the preview, the result and the row
    cannot disagree. ``((), None)`` for any other tier.

    Every clause's verdict is ``PASS``: an admission is the conjunction of all
    four (a refusal raises and never reaches here). The shape is Task 8's
    output line, ``f"{criterion}: {verdict}"``. ASCII only.
    """
    if latch is None or latch.frozen_value_evidence_json is None:
        return (), None
    blob = json.loads(latch.frozen_value_evidence_json)
    endpoints = blob["interval"]["endpoints"]
    clauses = (
        (f"criterion 1 ancestor of {REMOTE_REF} at "
         f"{blob['resolved_remote_ref_sha']} (commit "
         f"{blob['artifact_commit_sha']})", "PASS"),
        (f"criterion 2 authored {blob['author_date_et']} (America/New_York) "
         f"before the fill session {blob['fill_session_date']}", "PASS"),
        (f"criterion 3 quoted text carries ticker "
         f"{blob['quoted_ticker_text']}, action session "
         f"{blob['quoted_action_session_text']}, pivot "
         f"{blob['quoted_pivot_text']}, invalidation "
         f"{blob['quoted_invalidation_text']}", "PASS"),
        (f"criterion 4 recorded {endpoints['record_at']['utc']} after the "
         f"fire's upper bound {endpoints['fire_hi']['utc']}", "PASS"),
    )
    return clauses, str(blob["uncovered_window_prose"])


@dataclass(frozen=True)
class _Authorized:
    trade: Any
    already_applied: Any = None       # ProvenanceCorrection | None
    anchored: _Anchored | None = None
    derived: _Derived | None = None
    latch: _LatchCitation | None = None

    @property
    def admission_tier(self) -> str:
        """The tier is DETECTED from the record and never chosen (S2.7):
        no latch -> ``last_word``; a latch admitted by rung 9's tier-2 escape
        (the seventh-column blob present) -> ``latch_ladder_tier2``; any other
        latch admission -> ``latch_ladder``."""
        if self.latch is None:
            return PROVENANCE_ADMISSION_TIER_LAST_WORD
        if self.latch.frozen_value_evidence_json is not None:
            return PROVENANCE_ADMISSION_TIER_LATCH_TIER2
        return PROVENANCE_ADMISSION_TIER_LATCH


def _authorize(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    cited_candidate_id: int,
    cited_recommendation_id: int,
    reason: Any,
    cfg: Any = None,
    tier2: Tier2Request | None = None,
) -> _Authorized:
    """Every authorization check, in refusal-ladder order.

    IT WRITES, AND THIS SENTENCE USED TO SAY IT DID NOT (self-sweep SS-10, the
    same class as Codex 22A-R11-05 one caller up). PERSIST-CANONICAL made the
    ladder persist the AUTHORITY'S reading of the subject fill's envelope, and
    rung 6 populate the whole entry-fill reading population, so this is a
    WRITING function that both entry points -- apply and dry-run -- share. The
    apply owns ``BEGIN IMMEDIATE``; the dry run unwinds through a SAVEPOINT.

    SELECT-FIRST IDEMPOTENCY LEADS THE LADDER, and it sits ABOVE ``--reason``
    validation, not merely above the unset-state gate. CLAUDE.md states the
    rule directly: a terminal-state row must return its existing audit-row id
    even with a stale or None payload. With ``--reason`` checked first, an
    already-applied re-run carrying an empty reason REFUSES instead of
    returning its correction id -- and a happy-path test using a valid reason
    cannot catch that.
    """
    trade = _load_trade_or_refuse(conn, trade_id)

    # THE CITATION IDS ARE THE IDEMPOTENCY KEY, NOT PAYLOAD (Codex R1 Minor 5,
    # partially adopted). CLAUDE.md's SELECT-first rule is about a stale or
    # None PAYLOAD; the citation is what makes a request the SAME request, so
    # it cannot be optional without weakening the contract to "any re-run on
    # this trade_id succeeds" -- under which a typo'd replay would silently
    # report success against a citation it never named. `--reason` is the
    # payload and IS optional on the replay path; the citations stay required.
    #
    # What IS adopted: a non-int citation must produce this surface's typed
    # refusal rather than a bare `TypeError` from `int(...)` inside the
    # comparison below, which is reachable from a direct service call.
    for name, value in (
        ("cited_candidate_id", cited_candidate_id),
        ("cited_recommendation_id", cited_recommendation_id),
    ):
        if isinstance(value, bool) or not isinstance(value, int):
            raise _refuse(
                f"{name} must be an int row id; got {value!r}. The citation "
                "is the idempotency KEY, so it is required even on a replay."
            )

    from swing.data.repos.provenance_corrections import get_correction_for_trade

    existing = get_correction_for_trade(conn, trade_id)
    if existing is not None:
        # THE KIND IS COMPARED FIRST (sg-label T1.6 step 2, a mirror-closure
        # site). A kind-2 row cites NO recommendation, so its id is NULL and
        # the `int(...)` below raised a bare TypeError on it -- a crash where
        # the operator is owed a refusal naming the row he already has.
        same = (
            existing.correction_kind == PROVENANCE_CORRECTION_KIND_FILL_UNSET
            and int(existing.cited_candidate_id) == int(cited_candidate_id)
            and int(existing.cited_daily_recommendation_id)
            == int(cited_recommendation_id)
        )
        if same:
            return _Authorized(trade=trade, already_applied=existing)
        raise _refuse(_existing_correction_refusal(
            existing, trade_id=trade_id,
            asked=(f"candidate {cited_candidate_id} / row "
                   f"{cited_recommendation_id}"),
            asked_candidate_id=cited_candidate_id))

    # THE UNSET-STATE VERDICT PRECEDES THE REASON INSTRUCTION (Codex R3 Minor
    # 7). It is TERMINAL and true whatever payload arrives, while "supply a
    # reason" is an INSTRUCTION that implies the rest of the request is sound.
    # With the reason first, a trade whose cohort keys are already populated
    # sent the operator away to compose a justification for an operation that
    # can never be authorized. This is the plan's own ordering principle --
    # every VERDICT before any INSTRUCTION -- applied to its own ladder.
    _gate_on_unset_state(trade)
    _reason_or_refuse(reason)

    # THE TIER IS RESOLVED BEFORE THE LAST-WORD GUARD, AND THE GUARD IS WHAT
    # THE DISPATCH TURNS OFF (plan S2.7). The last-word guard ranks the
    # framework's BUCKET SERIES; the latch ladder is a DIFFERENT AUTHORITY the
    # guard structurally cannot see -- an append-only row the broker's
    # acceptance created. Under that authority the guard's refusal of an
    # `aplus` citation superseded by a later `watch` row is CORRECT for what
    # the guard is and WRONG for the question being asked, so the two are
    # dispatched between rather than composed.
    entry_fill = resolve_authoritative_entry_fill(conn, trade_id)
    latch = _resolve_latch_citation(
        conn, cfg, trade=trade, trade_id=trade_id, entry_fill=entry_fill,
        tier2=tier2)
    anchored = _anchor_half(
        conn,
        trade_id=trade_id,
        cited_candidate_id=cited_candidate_id,
        cited_recommendation_id=cited_recommendation_id,
        entry_fill=entry_fill,
        run_last_word_guard=latch is None,
    )
    if latch is not None and latch.fire_candidate_id != cited_candidate_id:
        # THE CITATION IS FORCED, NOT CHOSEN. Silently substituting the fire
        # would write a correction the operator never asked for; refusing and
        # NAMING it leaves the decision where it belongs.
        raise _refuse(
            f"candidate {cited_candidate_id} is not the fire this trade's "
            f"accepted latch order was placed against: broker order "
            f"{latch.broker_order_id} (link {latch.link_id}) names candidate "
            f"{latch.fire_candidate_id}. Under the latch ladder the citation "
            "is FORCED to the fire an append-only broker acceptance created; "
            "there is nothing to choose among."
        )
    return _Authorized(
        trade=trade, anchored=anchored,
        derived=_derive(conn, anchored, run_fill_gate=latch is None),
        latch=latch)


def _same_candidate_id(asked: Any, stored: Any) -> bool:
    """E21: the request's candidate equals the stored row's, compared as
    INTEGERS. A value that is not an int (a ``bool`` included, though it
    subclasses ``int``) takes the unequal branch, whatever it would compare
    equal to."""
    return (isinstance(asked, int) and not isinstance(asked, bool)
            and isinstance(stored, int) and not isinstance(stored, bool)
            and asked == stored)


def _existing_correction_refusal(
    existing: Any, *, trade_id: int, asked: str, asked_candidate_id: Any,
) -> str:
    """The once-per-trade refusal, naming the existing row by KIND.

    All three kinds share ``ux_provenance_corrections_trade`` (one index on
    ``trade_id``), so a trade carries at most one correction of any kind,
    and the operator is told which one he already has and what it cites --
    each kind's citation in its own words (D108 B3). Against a stored kind-3
    row the tail names the candidate the request cites and no kind beside it
    (`L-CHARC-U4` A); kinds 1 and 2 keep the caller's ``asked`` words. When
    the request cites the SAME candidate the stored row cites, for every
    stored kind, the tail says so instead (E21, `L-CHARC-U6`)."""
    kind = existing.correction_kind
    tail = f"not {asked}"
    if kind == PROVENANCE_CORRECTION_KIND_FILL_UNSET:
        cites = (f"candidate {existing.cited_candidate_id} and "
                 "daily_recommendations row "
                 f"{existing.cited_daily_recommendation_id}")
    elif kind == PROVENANCE_CORRECTION_KIND_WATCH_FIRE:
        cites = (f"candidate {existing.cited_candidate_id} and no "
                 "daily_recommendations row")
    elif kind == PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET:
        cites = (f"the bounded watch fire candidate "
                 f"{existing.cited_candidate_id} (read by the entry-night "
                 "resolver at the fill session "
                 f"{existing.entry_fill_session_date}) and no "
                 "daily_recommendations row")
        tail = (f"not candidate {asked_candidate_id}, which this request "
                "cites")
    else:  # pragma: no cover -- the model's kind validator and the CHECK
        cites = f"candidate {existing.cited_candidate_id}"
    if _same_candidate_id(asked_candidate_id, existing.cited_candidate_id):
        # E21 (`L-CHARC-U6`), every stored kind: a request citing the very
        # candidate the stored row cites is not told "not <that candidate>".
        tail = "the same candidate this request cites"
    return (
        f"trade {trade_id} already has provenance correction "
        f"{existing.provenance_correction_id} (correction_kind "
        f"{existing.correction_kind}, admission tier "
        f"{existing.admission_tier}), which cites {cites} -- {tail}. "
        "V1 records provenance ONCE per trade and there is no supersession "
        "path: re-deciding provenance is a different authority question."
    )


def _na_suffix_note(anchored: _Anchored, derived: _Derived) -> str | None:
    """Explain a ``; failed: X`` suffix earned by an ``na`` result.

    A NAMED WART, not a hidden one. ``_non_pass_criterion_names`` counts `na`
    as non-pass -- matching `bucket_for`'s VCP gating -- so a criterion whose
    result is `na` renders under a `failed:` heading. That inaccuracy is
    PRE-EXISTING in the framework's own builder and fixing it would change
    every future recommendation label, so this surface reuses the builder
    rather than minting a second implementation, and SAYS SO wherever the
    string is shown.
    """
    return _na_note_for(anchored.cited.candidate, derived.hypothesis_label)


def _na_note_for(candidate: Any, hypothesis_label: str) -> str | None:
    """``_na_suffix_note``'s body, over the candidate and label alone, so
    the watch-fire relabel (which has no ``_Anchored``) names the same
    wart in the same words."""
    na_names = sorted(
        c.criterion_name for c in candidate.criteria
        if c.result == "na"
    )
    if not na_names or "; failed:" not in hypothesis_label:
        return None
    return (
        "the derived label's `failed:` suffix includes "
        f"{', '.join(na_names)}, whose result is `na` rather than `fail`. "
        "The framework's own label builder counts `na` as non-pass, so the "
        "wording is a pre-existing inaccuracy in that builder and not "
        "something this correction introduced."
    )


# The dry run's unwind point. Named rather than inlined so the ROLLBACK TO and
# the RELEASE cannot drift apart, which is how a savepoint leaks.
#
# **THE NAME IS PER-INVOCATION, NOT FIXED (Codex 22A-FIX-R4-01, verified by
# execution against real SQLite savepoint behaviour).**  A fixed name is a NAME
# COLLISION waiting for a caller: when this call runs inside a caller-held
# transaction and its own `SAVEPOINT` fails BEFORE taking effect, the
# acquisition recovery's `ROLLBACK TO` / `RELEASE` target whatever savepoint of
# that name already exists -- **the CALLER'S** -- discarding unrelated caller
# work and releasing a nesting level it owns.  Measured: with the authorizer
# denying only the new savepoint, an uncommitted caller row was rolled back and
# the caller's savepoint released.  A fixed name also STACKS across repeated
# previews inside one caller transaction, which is the other half of it.
#
# The PREFIX stays stable so a leaked savepoint is still identifiable by name
# in a log or an inspection; only the suffix moves.
_PREVIEW_SAVEPOINT_PREFIX = "cohort_provenance_preview_sp"


def _is_no_such_savepoint(exc: BaseException) -> bool:
    """SQLite explicitly saying the savepoint name does not exist.

    The ONE failure this path may treat as silence (Codex 22A-FIX-R7-02).
    Matched on the engine's own message rather than on the exception TYPE,
    because `sqlite3.OperationalError` covers a busy database and a dozen
    other conditions that are NOT proof the savepoint is gone -- and the
    difference between "it never existed" and "I could not check" is exactly
    what the caller needs.
    """
    return (isinstance(exc, sqlite3.OperationalError)
            and "no such savepoint" in str(exc).lower())


def _try(conn, sql: str) -> BaseException | None:
    """Run a cleanup statement; return its failure rather than raising it.

    SELF-SWEEP SS-22A-FIX-2.  Every cleanup verb on this path must be
    ATTEMPTED even when an earlier one failed, and `BaseException` is the
    class rather than `sqlite3.Error` -- an interrupt is exactly the failure a
    cleanup path has to survive, and enumerating the raisable types is the
    hand-maintained-roster failure this module has now met four times.
    """
    try:
        conn.execute(sql)
    except BaseException as exc:  # noqa: BLE001 -- the CLASS, not a roster
        return exc
    return None


def _new_preview_savepoint() -> str:
    """A savepoint name no caller can already hold.

    ``uuid4().hex`` rather than a counter: a counter is per-PROCESS, and two
    processes sharing a database file (the CLI and the web app) can hold the
    same caller transaction chain in sequence.
    """
    import uuid

    return f"{_PREVIEW_SAVEPOINT_PREFIX}_{uuid.uuid4().hex}"


def _within_preview_savepoint(conn: sqlite3.Connection, work: Any) -> Any:
    """Run ``work()`` under a SAVEPOINT that is rolled back UNCONDITIONALLY.

    The dry-run unwind of both correction kinds, moved here VERBATIM from
    ``preview_cohort_provenance_correction`` (sg-label T1.6): one copy of
    the acquisition guard, the caller-held-transaction posture and the
    loud cleanup, whichever kind's ladder ``work`` runs. Every comment
    below is the original's.
    """
    # A DRY RUN MUST AT LEAST BE COHERENT WITH ITSELF (Codex R2 Major 4). The
    # authorization ladder runs a dozen separate SELECTs, and under sqlite3's
    # default isolation each one sees whatever is committed at that instant --
    # so a pipeline run, a status transition or a reconciliation landing
    # MID-LADDER could make the preview report a mix of two worlds. A DEFERRED
    # read transaction pins ONE snapshot for the whole ladder and is rolled
    # back unconditionally.
    #
    # AND THE UNWIND IS A SAVEPOINT, NOT THE `owns_read_tx` ROLLBACK (Codex
    # 22A-R11-05). That rollback fires only when this function OWNS the
    # transaction; called inside a caller-held one it fired not at all, so the
    # dry run's writes survived and the CALLER'S OWN COMMIT made them durable
    # -- a `--dry-run` that persists. MEASURED: one `fill_envelope_identity`
    # row remained after the caller committed. The savepoint unwinds the same
    # way in both postures, and the caller's transaction is LEFT OPEN, because
    # closing someone else's transaction would be a second defect wearing this
    # one's clothes.
    #
    # WHAT THIS DOES NOT BUY, stated rather than implied: it does not bind the
    # preview to a LATER apply. The apply re-runs the ENTIRE ladder, so it can
    # never write on stale inputs -- it either derives afresh or refuses -- but
    # the operator may be shown one reading and get another outcome. Closing
    # that needs a digest threaded preview -> apply, and the CLI parameter
    # manifest is pinned at EXACTLY five by a test that exists to keep a VALUE
    # out of the operator's hands. Recorded as a V2 dependency; the apply
    # prints the anchors it actually used so a divergence is visible at the
    # moment of the write.
    # THE ACQUISITION IS INSIDE THE PROTECTED REGION (Codex 22A-FIX-R2-03).
    # `BEGIN DEFERRED` used to sit OUTSIDE this `try`, so a `KeyboardInterrupt`
    # landing between the statement OPENING the transaction and the `try` being
    # entered -- or a signal arriving immediately after the call returns --
    # skipped the handler entirely and left the owned transaction open.  The
    # window is one bytecode wide and the recovery is the same recovery, so
    # there is no reason to leave it outside.
    #
    # THE RECOVERY ASKS THE CONNECTION, NEVER A REMEMBERED FLAG: `owns_read_tx`
    # was computed BEFORE the `BEGIN`, so on the interrupted-acquisition path
    # it cannot say whether the transaction actually opened.  `in_transaction`
    # is the fact.
    owns_read_tx = not conn.in_transaction
    # THE SAVEPOINT'S CREATION IS INSIDE THE OWNERSHIP GUARD (Codex
    # 22A-R14-07).  Both verbs used to execute BEFORE any `try`, so a failure
    # creating the savepoint returned with the transaction this call had just
    # opened still OPEN.  No dry-run write has happened yet, so what leaks is
    # transaction OWNERSHIP rather than data -- and on a reused connection the
    # next caller inherits a transaction it did not open.  A CALLER-HELD
    # transaction is still left alone, for R11-05's reason: closing someone
    # else's transaction would be a second defect wearing this one's clothes.
    savepoint = _new_preview_savepoint()
    try:
        if owns_read_tx:
            conn.execute("BEGIN DEFERRED")
        conn.execute(f"SAVEPOINT {savepoint}")
    except BaseException as savepoint_error:
        # `conn.in_transaction`, NOT `owns_read_tx` (Codex 22A-FIX-R2-03): the
        # flag says whether this call SET OUT to own the transaction, and on an
        # interrupted acquisition only the connection knows whether it actually
        # opened one.  A caller-held transaction still leaves both False-and-
        # untouched, because `owns_read_tx` is False and this branch is
        # additionally gated on it.
        if owns_read_tx and conn.in_transaction:
            # A FAILED RECOVERY ROLLBACK IS NOT SUPPRESSED (Codex 22A-R15-03),
            # AND THIS RECONCILES THE GUARD WITH `AL-15`.
            #
            # This was `with contextlib.suppress(sqlite3.Error): conn.rollback()`,
            # on the ground that "the savepoint error is the informative one".
            # It is not, when the rollback ALSO fails: then the transaction
            # this call opened is STILL OPEN on a connection the caller goes on
            # reusing, and the caller hears only about a savepoint it never
            # cared about.  `AL-15` -- declared four commits earlier in this
            # same leg, and followed by the `finally` block below -- says a
            # CLEANUP failure is the MORE DANGEROUS of two simultaneous
            # conditions and must surface loudly.  A declaration and a guard
            # written in one leg cannot contradict each other.
            #
            # NEITHER ERROR IS LOST: the cleanup error is what propagates, with
            # the savepoint error CHAINED as its `__cause__`, so the reason the
            # recovery ran at all travels with it.
            try:
                conn.rollback()
            # SELF-SWEEP SS-22A-FIX-2: `BaseException`, not the roster.
            except BaseException as cleanup_error:  # noqa: BLE001
                # R11-03 CONTAINMENT (22-A3 Task 3). See the idiom at
                # `swing/trades/entry.py`.
                # 22-F T-F9 (S8 item 8, A-2): MESSAGE TRUTH.  The message
                # used to say "STILL OPEN" unconditionally; a rollback that
                # TOOK EFFECT and then raised leaves the transaction CLOSED.
                # It now reports what the connection says AFTER the failure.
                still_open = conn.in_transaction
                log_contained_note(
                    log, cleanup_error,
                    "22-A: the cohort-provenance PREVIEW could not create its "
                    "savepoint (%s) AND could not roll back the transaction it "
                    "had just opened (%s); in_transaction reads %s after the "
                    "failed rollback; this connection MUST BE DISCARDED "
                    "either way -- if the transaction is still open, the next "
                    "caller would inherit a transaction it did not open.",
                    savepoint_error, cleanup_error, still_open)
                raise cleanup_error from savepoint_error
        else:
            # A CALLER-HELD TRANSACTION IS LEFT OPEN -- BUT THIS FUNCTION'S OWN
            # SAVEPOINT IS NOT (Codex 22A-FIX-R3-06).  The "leave someone
            # else's transaction alone" justification covers the TRANSACTION;
            # it never covered a savepoint THIS call created.  If `SAVEPOINT`
            # took effect and the interrupt arrived as the statement returned,
            # the caller kept an unowned nested savepoint -- and because the
            # name is fixed, repeated previews stack it and a caller using the
            # same name has its own rollback target shadowed.
            #
            # THE NAME IS THIS INVOCATION'S OWN, so neither verb can reach a
            # caller's savepoint even when the caller uses this prefix (Codex
            # 22A-FIX-R4-01).
            #
            # `ROLLBACK TO` IS WHAT ESTABLISHES WHETHER THE SAVEPOINT EXISTS,
            # and the two failures are therefore treated DIFFERENTLY.  On the
            # ordinary path the savepoint does not exist -- its creation is
            # what failed -- so `ROLLBACK TO` raising is EXPECTED, and the
            # savepoint error is the one the caller needs.  Once `ROLLBACK TO`
            # SUCCEEDS the savepoint is real, and a failing `RELEASE` after
            # that leaves a live nested savepoint on someone else's
            # transaction: that one is LOUD.
            #
            # `BaseException` HERE TOO (Codex 22A-FIX-R5-01): an interrupt
            # during the recovery `ROLLBACK TO` used to skip the `RELEASE`
            # that follows it, leaving the very savepoint this branch exists
            # to clean up alive on someone else's transaction.
            # **BOTH VERBS ARE ATTEMPTED UNCONDITIONALLY (Codex
            # 22A-FIX-R6-04, verified by execution).**  The predecessor set
            # `rolled_back` only AFTER `execute()` RETURNED, so an interrupt
            # landing as the call returned left the flag False and SKIPPED the
            # `RELEASE` -- leaving live, on the caller's transaction, the very
            # savepoint the branch exists to remove.  Measured: the caller
            # could still `RELEASE` it afterwards, which is the proof it
            # leaked.  No preview write has happened at this point, so
            # releasing a savepoint that does exist is safe.
            #
            # THE TWO OUTCOMES ARE DISTINGUISHED, AND THE QUIET ONE IS
            # *VERIFIED*, NOT INFERRED (Codex 22A-FIX-R7-02).
            #
            # The predecessor treated "both verbs failed" as proof that the
            # savepoint never existed.  That inference is INVALID for an
            # AFTER-EFFECT exception: SQLite can perform the statement and the
            # interrupt land as it returns, so `SAVEPOINT` and `ROLLBACK TO`
            # can BOTH take effect and BOTH raise, while `RELEASE` raises
            # before taking effect -- two non-null errors, a LIVE savepoint,
            # and a caller told nothing.  Measured: a subsequent
            # `RELEASE <generated name>` SUCCEEDED, which is the proof it
            # leaked.
            #
            # So the ONLY silence is SQLite explicitly saying the name does not
            # exist.  Anything else -- an interrupt, a busy database, a failure
            # this code has never seen -- is a cleanup anomaly and is LOUD,
            # because the honest thing to say about a savepoint we could not
            # verify is that the connection must be discarded.
            rollback_error = _try(conn, f"ROLLBACK TO {savepoint}")
            release_error = _try(conn, f"RELEASE {savepoint}")
            anomaly = next(
                (e for e in (rollback_error, release_error)
                 if e is not None and not _is_no_such_savepoint(e)), None)
            if anomaly is not None:
                # R11-03 CONTAINMENT (22-A3 Task 3). The escaping object is
                # `anomaly` -- the one the `raise` statement names -- NOT
                # `savepoint_error`.
                log_contained_note(
                    log, anomaly,
                    "22-A: the cohort-provenance PREVIEW could not create "
                    "its savepoint (%s) and could not VERIFY that the one it "
                    "had opened is gone (%s) inside a CALLER-HELD "
                    "transaction. The nested savepoint %s may still be live; "
                    "this connection MUST BE DISCARDED.",
                    savepoint_error, anomaly, savepoint)
                raise anomaly from savepoint_error
        raise
    try:
        return work()
    finally:
        # A FAILED UNWIND IS NOT SUPPRESSED (Codex 22A-R13-06).  Both verbs
        # used to sit inside ONE `contextlib.suppress(sqlite3.Error)`, so a
        # failing `ROLLBACK TO` swallowed the error AND skipped the `RELEASE`
        # -- and this function then RETURNED, with its identity writes still
        # pending on the CALLER'S transaction for the caller to commit.  That
        # is the `--dry-run` that persists, which R11-05 shipped a savepoint to
        # close, surviving in the one path R11-05's tests did not exercise:
        # cleanup that FAILS.  A guarantee stated unconditionally in the
        # docstring above cannot rest on tests that only ever see it succeed.
        #
        # THE VERBS ARE SEPARATE because their failures are different: a failed
        # ROLLBACK TO means the writes are still live, and a failed RELEASE
        # after a successful rollback means the savepoint is still open.  Both
        # are reported; the first is attempted even if it is the one that
        # fails, so the second is never skipped by an early exit.
        #
        # THE CALLER'S TRANSACTION IS STILL LEFT OPEN -- closing someone else's
        # transaction would be a second defect wearing this one's clothes --
        # which is exactly why the failure must be LOUD instead.  When this
        # call OWNS the transaction it can and does roll the whole thing back
        # before re-raising.
        #
        # Raising from `finally` does not lose an in-flight authorization
        # error: Python chains it as `__context__`, so the operator sees both
        # the refusal and the fact that the dry run could not be unwound.
        #
        # AND THE COMPOSITION IS DECLARED, NOT ASSUMED (Codex 22A-R14-08).
        # Raising here REPLACES an in-flight typed
        # `CohortProvenanceCorrectionError` with a raw `sqlite3.Error`, and the
        # CLI (`cli.py:2495`) catches only the typed one -- so a refusal that
        # would print a legible `ClickException` prints a TRACEBACK instead.
        # That is DELIBERATE: a preview whose savepoint will not unwind has
        # PENDING WRITES on a connection the caller may commit, which is a
        # should-never-happen condition where the loud surface is the correct
        # one; downgrading it would make the more dangerous of the two look
        # like the ordinary one.  The R13-06 cases only ever exercised
        # SUCCESSFUL authorization plus cleanup failure, so the other
        # direction went unmeasured -- it is measured now, in both directions,
        # at `test_R14M8_*` (including the control that the typed refusal is
        # still what surfaces when the unwind WORKS).
        #
        # **EVERY CLEANUP ACTION CATCHES `BaseException`, NOT `sqlite3.Error`
        # (Codex 22A-FIX-R5-01, verified by execution).**  A `KeyboardInterrupt`
        # arriving during `ROLLBACK TO` left this `finally` IMMEDIATELY --
        # skipping the `RELEASE` and, when this call owns the transaction, the
        # outer `conn.rollback()` -- so the function's UNCONDITIONAL unwind
        # guarantee failed on the one path nobody was catching.  MEASURED:
        # after a real `ROLLBACK TO` followed by an interrupt,
        # `conn.in_transaction` stayed True and the next `BEGIN IMMEDIATE`
        # raised "cannot start a transaction within a transaction".
        #
        # The narrow `sqlite3.Error` was the same mistake `BaseException` was
        # already ruled against twice in this module -- an exception ROSTER
        # standing in for the class.
        cleanup_error: BaseException | None = None
        try:
            conn.execute(f"ROLLBACK TO {savepoint}")
        except BaseException as exc:  # noqa: BLE001 -- the CLASS, not a roster
            cleanup_error = exc
        try:
            conn.execute(f"RELEASE {savepoint}")
        except BaseException as exc:  # noqa: BLE001
            cleanup_error = cleanup_error or exc
        if owns_read_tx:
            try:
                conn.rollback()
            except BaseException as exc:  # noqa: BLE001
                cleanup_error = cleanup_error or exc
        if cleanup_error is not None:
            # R11-03 CONTAINMENT (22-A3 Task 4). **THIS SITE WAS NOT IN THE
            # 22-A3 BRIEF'S ROSTER OF FIVE.** It is the same class by
            # construction -- an ERROR log immediately followed by
            # `raise <a specific object>` -- and it is reachable on this
            # function's SUCCESS path as well as its failure path, because
            # this is a `finally`. Found by reading every logging call in the
            # module rather than by matching the brief's line anchors; a
            # hand-enumerated roster is the same instrument as the count it
            # replaced. Ratified 2026-09-02: the roster was a FLOOR.
            log_contained_note(
                log, cleanup_error,
                "22-A: the cohort-provenance PREVIEW could not unwind its own "
                "savepoint (%s). Its writes may still be pending on this "
                "connection; the caller MUST NOT commit. Nothing about the "
                "preview's answer is trustworthy.", cleanup_error)
            raise cleanup_error


def preview_cohort_provenance_correction(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    cited_candidate_id: int,
    cited_recommendation_id: int,
    reason: str | None = None,
    cfg: Any = None,
    frozen_value_evidence: Path | None = None,
    evidence_repo: Path | None = None,
) -> CohortProvenanceCorrectionPreview:
    """``--dry-run``: NET-ZERO, and that is a weaker claim than write-free.

    Raises the SAME refusals the write path raises, because both call the same
    authorization function -- one authorization function, two entry points, so
    ``--dry-run`` cannot diverge from apply.

    IT IS NO LONGER A READ-ONLY LADDER, AND THE TEXT SAYS SO (Codex
    22A-R11-05).  PERSIST-CANONICAL made the SHARED authorization WRITE: it
    canonicalises the subject fill's envelope and persists that reading, and
    behind it the latch rungs can populate the whole entry-fill reading
    population.  So this docstring's predecessor -- *"every read-only check,
    writing nothing"*, beside a comment claiming *"still takes no write
    lock"* -- was FALSE while it still read TRUE, which is gotcha #31 inside
    the very function the reshape moved.

    WHAT IS GUARANTEED NOW, precisely: every write this call makes is unwound
    before it returns, in EVERY transaction posture, by a SAVEPOINT rolled
    back unconditionally.  What is NOT guaranteed, and is stated rather than
    implied: for the duration of the call the connection takes a WRITE LOCK.

    22-A2: ``frozen_value_evidence`` is the tier-2 SELECTION, handled exactly
    as the apply handles it -- the git preflight runs HERE, before this call
    opens its transaction or its SAVEPOINT (S12.1 #9), and its result is
    consulted only at rung 9's escape, after SELECT-first (E-6).

    CHARC G-T7 Q1: with evidence supplied, a CALLER-HELD transaction is
    REFUSED before the preflight, so no git process ever starts under it (S12.1
    #9 -- a git subprocess under the caller's SAVEPOINT is a network call
    inside a transaction). The refusal is scoped to supplied evidence; the
    no-evidence preview still runs inside a caller's transaction, as before.
    """
    if frozen_value_evidence is not None and conn.in_transaction:
        raise CallerHeldTransactionError(
            "tier-2 evidence needs a preflight outside any transaction; call "
            "the preview on a connection that holds none. Nothing was written."
        )
    preflight = (None if frozen_value_evidence is None
                 else run_preflight(frozen_value_evidence, repo_dir=evidence_repo,
                                    now_utc=_preflight_now_utc()))
    def _work() -> Any:
        # ONE stamp is the blob's `evaluated_at` and the interval's `read_at`
        # (E-7). Taken only when evidence was supplied: a preview writes no
        # row, so without evidence it has nothing to stamp.
        tier2 = (None if preflight is None
                 else Tier2Request(preflight=preflight,
                                   applied_at=_APPLIED_AT_CLOCK()))
        auth = _authorize(
            conn,
            trade_id=trade_id,
            cited_candidate_id=cited_candidate_id,
            cited_recommendation_id=cited_recommendation_id,
            reason=reason,
            cfg=cfg,
            tier2=tier2,
        )
        if auth.already_applied is not None:
            return _preview_from_existing(
                auth.trade, auth.already_applied,
                tier2_note=(None if preflight is None
                            else TIER2_ALREADY_APPLIED_NOTE))
        return auth

    # THE SAVEPOINT MACHINERY IS `_within_preview_savepoint` (sg-label T1.6),
    # moved there verbatim so the watch-fire relabel's dry run runs under the
    # SAME unwind rather than a copy of it.
    outcome = _within_preview_savepoint(conn, _work)
    if isinstance(outcome, CohortProvenanceCorrectionPreview):
        return outcome
    anchored, derived, latch = outcome.anchored, outcome.derived, outcome.latch
    tier = outcome.admission_tier
    trade = anchored.trade
    tier2_clauses, tier2_prose = _tier2_surface(latch)
    return CohortProvenanceCorrectionPreview(
        trade_id=trade_id,
        ticker=str(trade.ticker),
        state=str(trade.state),
        cited_candidate_id=cited_candidate_id,
        cited_daily_recommendation_id=cited_recommendation_id,
        cited_evaluation_run_id=int(anchored.cited.evaluation_run_id),
        cited_pipeline_run_id=derived.pipeline_run_id,
        cited_hypothesis_id=derived.hypothesis_id,
        cited_hypothesis_name=derived.hypothesis_name,
        cited_hypothesis_status_history_id=derived.status_interval.history_id,
        entry_fill_id=anchored.entry_fill.fill_id,
        entry_fill_session_date=anchored.fill_session,
        candidate_action_session_date=anchored.candidate_anchor,
        recommendation_action_session_date=anchored.recommendation_anchor,
        run_ts_raw=anchored.run_ts_raw,
        run_ts_utc=anchored.run_ts_utc,
        pipeline_finished_ts_raw=derived.pipeline_finished_ts_raw,
        status_window_upper_utc=derived.status_window_upper_utc,
        derivation_rule_version=DERIVATION_RULE_VERSION,
        pre_values={
            "trades.hypothesis_label": trade.hypothesis_label,
            "trades.candidate_id": trade.candidate_id,
            "trades.trade_origin": trade.trade_origin,
        },
        post_values={
            "trades.hypothesis_label": derived.hypothesis_label,
            "trades.candidate_id": derived.candidate_id,
            "trades.trade_origin": derived.trade_origin,
        },
        na_criterion_suffix_note=_na_suffix_note(anchored, derived),
        admission_tier=tier,
        cited_latch_link_id=None if latch is None else latch.link_id,
        cited_latch_validity_intent_id=(
            None if latch is None else latch.validity_intent_id),
        cited_latch_place_intent_id=(
            None if latch is None else latch.place_intent_id),
        cited_latch_broker_order_id=(
            None if latch is None else latch.broker_order_id),
        cited_latch_admission_basis=(
            None if latch is None else latch.admission_basis),
        tier2_clauses=tier2_clauses,
        tier2_interval_prose=tier2_prose,
    )


def _preview_from_existing(
    trade: Any, existing: Any, *, tier2_note: str | None = None,
) -> CohortProvenanceCorrectionPreview:
    """The preview for an ALREADY-APPLIED trade, read off the audit row.

    Every value comes from the FROZEN columns rather than being re-derived, so
    the dry run reports what is RECORDED rather than what a fresh derivation
    would produce today. Those can differ -- a registry rename, a
    `_descriptive_label` change -- and reporting the re-derivation here would
    quietly show the operator a value his ledger does not contain.
    """
    applied = json.loads(existing.applied_value_json)
    pre = json.loads(existing.pre_value_json)
    return CohortProvenanceCorrectionPreview(
        trade_id=int(existing.trade_id),
        ticker=str(trade.ticker),
        state=str(trade.state),
        cited_candidate_id=int(existing.cited_candidate_id),
        # NULL on a kind-2 or kind-3 row (the presence CHECK, 0042 and
        # 0043), read as NULL rather than coerced: `str(None)` would print a
        # recommendation date the ledger does not contain.
        cited_daily_recommendation_id=(
            None if existing.cited_daily_recommendation_id is None
            else int(existing.cited_daily_recommendation_id)),
        cited_evaluation_run_id=int(existing.cited_evaluation_run_id),
        cited_pipeline_run_id=int(existing.cited_pipeline_run_id),
        cited_hypothesis_id=int(existing.cited_hypothesis_id),
        cited_hypothesis_name=str(existing.cited_hypothesis_name_at_correction),
        cited_hypothesis_status_history_id=int(
            existing.cited_hypothesis_status_history_id),
        entry_fill_id=int(existing.entry_fill_id_at_correction),
        entry_fill_session_date=str(existing.entry_fill_session_date),
        candidate_action_session_date=str(
            existing.cited_candidate_action_session_date),
        recommendation_action_session_date=(
            None if existing.cited_recommendation_action_session_date is None
            else str(existing.cited_recommendation_action_session_date)),
        correction_kind=str(existing.correction_kind),
        run_ts_raw=str(existing.cited_run_ts_raw),
        run_ts_utc=str(existing.cited_run_ts_utc),
        pipeline_finished_ts_raw=str(existing.cited_pipeline_finished_ts_raw),
        status_window_upper_utc=str(existing.cited_status_window_upper_utc),
        derivation_rule_version=str(existing.derivation_rule_version),
        pre_values=pre,
        post_values=applied,
        already_applied_correction_id=int(existing.provenance_correction_id),
        # READ OFF THE FROZEN ROW, never re-derived. A replay's dry run must
        # report the authority the LEDGER records, not the one a fresh probe
        # would reach today -- the barrier could have been retired, or the
        # order consumed, since.
        admission_tier=str(existing.admission_tier),
        cited_latch_link_id=existing.cited_latch_link_id,
        cited_latch_validity_intent_id=existing.cited_latch_validity_intent_id,
        cited_latch_place_intent_id=existing.cited_latch_place_intent_id,
        cited_latch_broker_order_id=existing.cited_latch_broker_order_id,
        cited_latch_admission_basis=_admission_basis_of(
            existing.cited_latch_probe_json),
        tier2_note=tier2_note,
    )


@dataclass(frozen=True)
class CohortProvenanceCorrectionResult:
    correction_id: int
    trade_id: int
    already_applied: bool
    cited_candidate_id: int
    # NONE on a kind-2 (watch_fire_relabel) or kind-3 (watch_fire_fill_unset)
    # result -- those kinds cite no recommendation.
    cited_daily_recommendation_id: int | None
    pre_values: dict[str, Any]
    applied_values: dict[str, Any]
    correction_reason: str
    follow_up_command: str
    admission_tier: str = PROVENANCE_ADMISSION_TIER_LAST_WORD
    cited_latch_link_id: int | None = None
    cited_latch_validity_intent_id: int | None = None
    cited_latch_place_intent_id: int | None = None
    cited_latch_broker_order_id: str | None = None
    cited_latch_admission_basis: str | None = None
    tier2_clauses: tuple[tuple[str, str], ...] = ()
    tier2_interval_prose: str | None = None
    tier2_note: str | None = None
    correction_kind: str = PROVENANCE_CORRECTION_KIND_FILL_UNSET
    # D108 B2 (`L-F12` = D): set by ``correct_fire_provenance`` only; None
    # from every kind's own function.
    detection: FireCorrectionDetection | None = None


def _compose_reason(
    operator_reason: str, anchored: _Anchored, derived: _Derived,
) -> str:
    """The operator's reason plus the clause only the server can write.

    The audit trail explains its OWN string: which two rows were cited, what
    their anchors were, which fill supplied `F`, which hypothesis and interval
    authorized the label, and -- when it applies -- why the label carries a
    `failed:` heading over a criterion whose result was `na`.
    """
    parts = [
        operator_reason.strip(),
        "[server-derived: cohort keys taken from candidates row "
        f"{anchored.cited.candidate_id} (evaluation run "
        f"{anchored.cited.evaluation_run_id}, action session "
        f"{anchored.candidate_anchor}) confirmed by daily_recommendations row "
        f"{anchored.recommendation.id} (action session "
        # "NEITHER POST-DATES", NOT "BOTH PRE-DATE" (Codex 22A-R7-05). The
        # admission predicate is `<=`: an anchor EQUAL to the fill session is
        # admissible, because a session-N record is normally produced on the
        # EVENING of session N-1. So a valid same-session correction stored
        # prose claiming STRICT precedence beside frozen anchor columns showing
        # equality -- a permanently false sentence in the audit narrative,
        # which is the one thing this table exists to not contain.
        f"{anchored.recommendation_anchor}); NEITHER post-dates the "
        f"entry fill {anchored.entry_fill.fill_id}'s session "
        f"{anchored.fill_session}. Hypothesis {derived.hypothesis_id} "
        f"({derived.hypothesis_name}) was 'active' over "
        f"[{anchored.run_ts_utc}, {derived.status_window_upper_utc}] UTC per "
        f"status-history row {derived.status_interval.history_id}. Label "
        f"written verbatim from the framework's own builder "
        f"(derivation rule {DERIVATION_RULE_VERSION}): "
        f"{derived.hypothesis_label!r}.]",
    ]
    note = _na_suffix_note(anchored, derived)
    if note:
        parts.append(f"[{note}]")
    return " ".join(parts)


def correct_cohort_provenance(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    cited_candidate_id: int,
    cited_recommendation_id: int,
    reason: str | None = None,
    cfg: Any = None,
    frozen_value_evidence: Path | None = None,
    evidence_repo: Path | None = None,
) -> CohortProvenanceCorrectionResult:
    """Outer: owns ``BEGIN IMMEDIATE`` / COMMIT / ROLLBACK, and REJECTS a
    caller-held transaction -- never auto-detects, because an auto-detect
    guard re-introduces the race the explicit lock closed.

    THERE IS NO ``applied_at`` PARAMETER (Codex R3 Major 1). A caller could
    previously pass ``applied_at='1900-01-01T00:00:00'`` and the audit row
    would durably record that the correction happened then -- reachable
    through a direct service call, and grammar validation established only
    that the value LOOKED like a timestamp, never that this surface OBSERVED
    it. In a table whose entire purpose is to hold claims that are true, the
    one field nobody may supply is when it happened. The clock is stamped
    INSIDE the transaction; tests that need determinism patch
    ``_APPLIED_AT_CLOCK``.

    ``cfg`` IS WHAT MAKES ``BEGIN IMMEDIATE`` LOAD-BEARING FOR THE 22-A LADDER
    (AL-2 / review 22A-R2-03). The latch resolution issues its own ledger
    SELECTs and the derivation issues more; they are ONE world only because
    THIS function holds a write reservation across all of them. The resolver
    cannot own a transaction itself -- the single-transaction contract makes it
    the CALLER's, and auto-detecting an outer one re-introduces the race the
    explicit lock closed -- so the obligation lands here, and a test pins it
    rather than a comment promising it.

    22-A2: ``frozen_value_evidence`` is the tier-2 SELECTION (F9) and
    ``evidence_repo`` the git repo it names (default: this package's repo).
    THE GIT PREFLIGHT RUNS HERE, after the caller-held-transaction rejection
    and BEFORE ``BEGIN IMMEDIATE`` -- git never runs inside the write
    reservation (S12.1 #9). It parses and reads but never refuses; its result
    is consulted only at rung 9's escape, which the authorization reaches
    after its SELECT-first already-applied return (E-6). The tier is DETECTED
    from what the ladder admits, never chosen by supplying evidence.
    """
    if conn.in_transaction:
        raise CallerHeldTransactionError(
            "correct_cohort_provenance must be called with no open "
            "transaction; compose via _correct_cohort_provenance_inner inside "
            "an existing tx. Nothing was written."
        )
    # THE ACQUISITION IS INSIDE THE PROTECTED REGION (Codex 22A-FIX-R2-03).
    # ``BEGIN IMMEDIATE`` sat OUTSIDE this ``try``, so a ``KeyboardInterrupt``
    # landing between the statement TAKING the write reservation and the
    # ``try`` being entered skipped the handler and left the reservation held
    # on a connection the CLI goes on using.  Same one-bytecode window as the
    # preview path, same recovery, and the two now agree.
    preflight = (None if frozen_value_evidence is None
                 else run_preflight(frozen_value_evidence, repo_dir=evidence_repo,
                                    now_utc=_preflight_now_utc()))
    # THE TRANSACTION MACHINERY IS `_within_write_transaction` (sg-label
    # T1.6), moved there verbatim so the watch-fire relabel's apply owns its
    # write reservation through the SAME code.
    return _within_write_transaction(
        conn, lambda: _correct_cohort_provenance_inner(
            conn,
            trade_id=trade_id,
            cited_candidate_id=cited_candidate_id,
            cited_recommendation_id=cited_recommendation_id,
            reason=reason,
            cfg=cfg,
            tier2_preflight=preflight,
        ))


def _within_write_transaction(conn: sqlite3.Connection, work: Any) -> Any:
    """``BEGIN IMMEDIATE``; ``work()``; COMMIT -- or ROLLBACK on ANY
    ``BaseException``, a failed rollback surfacing loudly.

    Moved VERBATIM out of ``correct_cohort_provenance`` (sg-label T1.6) so
    both correction kinds hold one write discipline. The caller rejects a
    caller-held transaction BEFORE calling this; every comment below is the
    original's.
    """
    try:
        conn.execute("BEGIN IMMEDIATE")
        result = work()
        conn.commit()
        return result
    except BaseException as write_error:
        # ``BaseException``, NOT ``Exception`` (reviewer B, P3).
        # ``KeyboardInterrupt`` / ``SystemExit`` / ``GeneratorExit`` derive
        # from ``BaseException`` alone, so a Ctrl-C landing between
        # ``BEGIN IMMEDIATE`` and ``COMMIT`` skipped this rollback and left an
        # open WRITE transaction -- holding the reservation -- on a connection
        # the CLI goes on using.
        #
        # AND THE ROLLBACK'S OWN FAILURE IS NOT SUPPRESSED EITHER (Codex
        # 22A-FIX-R2-04).  This was `contextlib.suppress(sqlite3.Error)`, which
        # is the EXACT composition the preview path one function up declares
        # MORE DANGEROUS and surfaces with a chained error -- `AL-15`'s
        # standard, applied to the preview four commits earlier and not to the
        # path that actually WRITES.  A leg cannot hold one standard for its
        # dry run and another for its apply.
        #
        # `conn.in_transaction` rather than a remembered flag, for R2-03's
        # reason: on the interrupted-acquisition path only the connection knows
        # whether the transaction opened.
        if conn.in_transaction:
            try:
                conn.rollback()
            # SELF-SWEEP SS-22A-FIX-2: `BaseException`, not the roster.
            except BaseException as cleanup_error:  # noqa: BLE001
                # RE-DERIVED FROM THE CONNECTION (Codex 22A-FIX-R9-05, which
                # named this site as the entry path's exact mirror).  An
                # after-effect exception leaves the transaction CLOSED, and
                # announcing "STILL OPEN" then teaches an operator to
                # distrust the accurate warnings too.
                # R11-03 CONTAINMENT (22-A3 Task 4), BOTH BRANCHES.
                if conn.in_transaction:
                    log_contained_note(
                        log, cleanup_error,
                        "22-A: the cohort-provenance correction failed (%s) "
                        "AND could not roll back (%s). The WRITE transaction "
                        "is STILL OPEN, its reservation still held, and this "
                        "connection MUST BE DISCARDED rather than reused.",
                        write_error, cleanup_error)
                else:
                    log_contained_note(
                        log, cleanup_error,
                        "22-A: the cohort-provenance correction failed (%s) "
                        "and the rollback TOOK EFFECT but then raised (%s). "
                        "The transaction is CLOSED and nothing partial is "
                        "visible; the failure is reported because a "
                        "connection whose rollback raises is of unknown "
                        "health.", write_error, cleanup_error)
                raise cleanup_error from write_error
        raise


def _correct_cohort_provenance_inner(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    cited_candidate_id: int,
    cited_recommendation_id: int,
    reason: str | None = None,
    cfg: Any = None,
    tier2_preflight: PreflightResult | None = None,
) -> CohortProvenanceCorrectionResult:
    """Never commits. Every callee is repo-level, so no inner ``with conn:``
    can close the caller's transaction out from under it.

    THERE IS NO STEP AFTER THE AUDIT INSERT. V1 writes exactly one correction
    row per trade and never supersedes; ``ux_provenance_corrections_trade``
    makes a second row impossible even if this function were wrong.

    NO ``trade_events`` ROW IS EMITTED, DELIBERATELY. ``trade_events
    .event_type`` is a CHECK enum of exactly seven values -- read off the live
    DDL: entry, stop_adjust, note, exit, flag, pre_trade_edit,
    reconciliation_auto_correct -- and none of them truthfully names an
    operator cohort-provenance correction. Item 5 already carries
    ``reconciliation_auto_correct`` as recorded naming debt; repeating it here
    would be worse, because there is no reconciliation anywhere in this arc.
    Writing a MISLABELLED audit record beside a purpose-built correct one is
    the precise failure this arc exists to stop. CONSEQUENCE, NAMED: a
    ``trade_events``-backed timeline will not show this correction;
    ``swing journal provenance-corrections`` is the read surface.
    """
    from swing.data.repos.provenance_corrections import (
        insert_provenance_correction,
    )
    from swing.data.repos.recommendations import snapshot_recommendation_row
    from swing.data.repos.trades import update_cohort_provenance
    from swing.trades.reconciliation_auto_correct import (
        _maybe_get_active_risk_policy_id,
    )

    # ONE STAMP, TAKEN ONCE, BEFORE THE AUTHORIZATION (22-A2 E-7): it is the
    # row's `applied_at`, the tier-2 blob's `evaluated_at` and the interval's
    # `read_at` -- three readers of one string, so they cannot disagree by
    # the gap between two clock reads. `tier2_preflight` ran BEFORE this
    # transaction (the outer's obligation; S12.1 #9).
    applied_at = _APPLIED_AT_CLOCK()
    tier2 = (None if tier2_preflight is None
             else Tier2Request(preflight=tier2_preflight, applied_at=applied_at))
    auth = _authorize(
        conn,
        trade_id=trade_id,
        cited_candidate_id=cited_candidate_id,
        cited_recommendation_id=cited_recommendation_id,
        reason=reason,
        cfg=cfg,
        tier2=tier2,
    )
    if auth.already_applied is not None:
        existing = auth.already_applied
        return CohortProvenanceCorrectionResult(
            correction_id=int(existing.provenance_correction_id),
            trade_id=trade_id,
            already_applied=True,
            cited_candidate_id=int(existing.cited_candidate_id),
            cited_daily_recommendation_id=int(
                existing.cited_daily_recommendation_id),
            pre_values=json.loads(existing.pre_value_json),
            applied_values=json.loads(existing.applied_value_json),
            correction_reason=str(existing.correction_reason),
            follow_up_command=(
                f"swing journal provenance-corrections {trade_id}"),
            admission_tier=str(existing.admission_tier),
            cited_latch_link_id=existing.cited_latch_link_id,
            cited_latch_validity_intent_id=(
                existing.cited_latch_validity_intent_id),
            cited_latch_place_intent_id=existing.cited_latch_place_intent_id,
            cited_latch_broker_order_id=existing.cited_latch_broker_order_id,
            cited_latch_admission_basis=_admission_basis_of(
                existing.cited_latch_probe_json),
            # E-18: the evidence was PARSED, never consulted -- and said so.
            tier2_note=(None if tier2_preflight is None
                        else TIER2_ALREADY_APPLIED_NOTE),
        )

    anchored = auth.anchored
    derived = auth.derived
    trade = auth.trade
    latch = auth.latch

    pre_values: dict[str, Any] = {
        "trades.hypothesis_label": trade.hypothesis_label,
        "trades.candidate_id": trade.candidate_id,
        "trades.trade_origin": trade.trade_origin,
    }
    applied_values: dict[str, Any] = {
        "trades.hypothesis_label": derived.hypothesis_label,
        "trades.candidate_id": derived.candidate_id,
        "trades.trade_origin": derived.trade_origin,
    }

    update_cohort_provenance(
        conn,
        trade_id=trade_id,
        hypothesis_label=derived.hypothesis_label,
        candidate_id=derived.candidate_id,
        trade_origin=derived.trade_origin,
    )

    snapshot = snapshot_recommendation_row(conn, cited_recommendation_id)
    if snapshot is None:  # pragma: no cover -- rung 6 already found the row
        raise _refuse(
            f"daily_recommendations row {cited_recommendation_id} vanished "
            "between authorization and the snapshot.")

    stored_reason = _compose_reason(str(reason), anchored, derived)
    correction_id = insert_provenance_correction(
        conn,
        ProvenanceCorrection(
            provenance_correction_id=None,
            trade_id=trade_id,
            entry_fill_id=anchored.entry_fill.fill_id,
            entry_fill_id_at_correction=anchored.entry_fill.fill_id,
            entry_fill_snapshot_json=json.dumps(
                anchored.entry_fill.snapshot(), sort_keys=True),
            cited_candidate_id=int(anchored.cited.candidate_id),
            cited_daily_recommendation_id=cited_recommendation_id,
            cited_evaluation_run_id=int(anchored.cited.evaluation_run_id),
            cited_hypothesis_id=derived.hypothesis_id,
            cited_hypothesis_status_history_id=(
                derived.status_interval.history_id),
            cited_hypothesis_status_at_record=derived.status_interval.status,
            cited_pipeline_finished_ts_raw=derived.pipeline_finished_ts_raw,
            cited_run_ts_utc=anchored.run_ts_utc,
            cited_status_window_upper_utc=derived.status_window_upper_utc,
            cited_pipeline_run_id=derived.pipeline_run_id,
            cited_pipeline_run_snapshot_json=json.dumps(
                derived.pipeline_snapshot, sort_keys=True),
            cited_hypothesis_status_recorded_at=(
                derived.status_interval.recorded_at_raw),
            cited_hypothesis_status_effective_from=(
                derived.status_interval.effective_from_raw),
            cited_hypothesis_status_effective_to=(
                derived.status_interval.effective_to_raw),
            cited_candidate_snapshot_json=json.dumps(
                candidate_provenance_snapshot(anchored.cited), sort_keys=True),
            cited_hypothesis_name_at_correction=derived.hypothesis_name,
            cited_candidate_action_session_date=anchored.candidate_anchor,
            cited_recommendation_action_session_date=(
                anchored.recommendation_anchor),
            entry_fill_session_date=anchored.fill_session,
            cited_run_ts_raw=anchored.run_ts_raw,
            cited_recommendation_snapshot_json=json.dumps(
                snapshot, sort_keys=True),
            derivation_rule_version=DERIVATION_RULE_VERSION,
            pre_value_json=json.dumps(pre_values, sort_keys=True),
            applied_value_json=json.dumps(applied_values, sort_keys=True),
            corrected_fields_json=json.dumps(list(COHORT_CORRECTED_FIELDS)),
            applied_at=applied_at,
            applied_by=PROVENANCE_CORRECTION_APPLIED_BY,
            correction_reason=stored_reason,
            risk_policy_id_at_correction=_maybe_get_active_risk_policy_id(conn),
            # THE TIER AND ITS CITATION MOVE TOGETHER OR NOT AT ALL. The
            # paired-NULL rule is enforced three times over -- here by
            # construction, in `ProvenanceCorrection.__post_init__`, and in
            # 0037's citation trigger -- because a row claiming an admission
            # whose evidence it cannot produce is exactly the contamination
            # this arc exists to stop.
            admission_tier=auth.admission_tier,
            cited_latch_link_id=None if latch is None else latch.link_id,
            cited_latch_validity_intent_id=(
                None if latch is None else latch.validity_intent_id),
            cited_latch_place_intent_id=(
                None if latch is None else latch.place_intent_id),
            cited_latch_broker_order_id=(
                None if latch is None else latch.broker_order_id),
            cited_latch_probe_json=None if latch is None else latch.probe_json,
            cited_frozen_value_evidence_json=(
                None if latch is None else latch.frozen_value_evidence_json),
        ),
    )
    tier2_clauses, tier2_prose = _tier2_surface(latch)

    return CohortProvenanceCorrectionResult(
        correction_id=correction_id,
        trade_id=trade_id,
        already_applied=False,
        cited_candidate_id=int(anchored.cited.candidate_id),
        cited_daily_recommendation_id=cited_recommendation_id,
        pre_values=pre_values,
        applied_values=applied_values,
        correction_reason=stored_reason,
        follow_up_command=f"swing journal provenance-corrections {trade_id}",
        admission_tier=auth.admission_tier,
        cited_latch_link_id=None if latch is None else latch.link_id,
        cited_latch_validity_intent_id=(
            None if latch is None else latch.validity_intent_id),
        cited_latch_place_intent_id=(
            None if latch is None else latch.place_intent_id),
        cited_latch_broker_order_id=(
            None if latch is None else latch.broker_order_id),
        cited_latch_admission_basis=(
            None if latch is None else latch.admission_basis),
        tier2_clauses=tier2_clauses,
        tier2_interval_prose=tier2_prose,
    )


# ---------------------------------------------------------------------------
# KIND 2 -- the watch-fire relabel (D104, migration 0042).
#
# A `pipeline_watch_manual`, by-design entry whose label and anchor the
# entry-form prefill stamped from the FILL night (the batch night) is moved
# to the ticker's LAST narrow-rule fire before the fill. Everything below is
# the kind-1 surface's own machinery reused, never re-spelled: the fill
# resolver, the latch ladder, the session/datetime validators, the shared
# derivation (through `_as_of_narrow_matches`), rung 14a's gate, the
# SAVEPOINT dry run and the write transaction. What is kind-2's own is the
# eligibility gate and the last-fire walk.
#
# THE LAST FIRE IS DERIVED, AND THE OPERATOR'S ID ONLY CONFIRMS IT (F2 = B,
# ruled). A choice made after the outcome is post-outcome testimony, so the
# operator can name the row and cannot pick it: a mismatch refuses naming
# both ids, and closest-wins never applies.
# ---------------------------------------------------------------------------

# The cited fire's bucket. The SQL side is 0042's citation trigger (edit 1's
# kind CASE) and the snapshot CHECK; test 1m compares them.
WATCH_FIRE_BUCKET = "watch"


@dataclass(frozen=True)
class _LastFire:
    """The derived last fire: the newest window row with exactly ONE narrow
    match."""

    candidate_id: int
    evaluation_run_id: int
    action_session_date: str
    hypothesis_id: int
    hypothesis_name: str


def _without_terminal(exc: BaseException) -> str:
    """A refusal's text without its terminal "Nothing was written.", for
    quoting it inside another refusal that will append its own."""
    return str(exc).removesuffix(" Nothing was written.")


def _derive_last_fire(
    conn: sqlite3.Connection, *, ticker: str, fill_session: str,
) -> _LastFire:
    """The ticker's LAST narrow-rule fire at or before the fill session.

    THE WINDOW: the ticker's ``WATCH_FIRE_WINDOW_ROWS`` newest candidates
    rows whose run's ``action_session_date <= fill_session``, ranked by the
    last-word key ``(action_session_date, run_ts, candidate_id)`` on PARSED
    values -- the ranking ``_assert_last_word_before_the_fill`` uses. That
    helper is NOT called or changed: it answers "which row is last", this
    walk answers "which row last FIRED", and the kind-1 call stays
    byte-for-byte (the plan's bounded-sibling clause). Every row's dates are
    validated before any is ranked, for the same reason the last-word guard
    validates every competitor: a malformed row a comparison drops is a row
    the decision never sees.

    THE WALK (CHARC's plan-stage amendment): newest first, each row through
    the AS-OF narrow matcher (``_as_of_narrow_matches``, the SAME function
    the derivation reads), and it STOPS at the first row with exactly one
    match. A row NEWER than that stop which cannot be read (no pipeline
    bound, a clock-margin decline, a missing status interval) REFUSES: it
    could have been the last fire. A row with two or more matches REFUSES
    (E3): it is AMBIGUOUS, and a newer ambiguous row is never passed over to
    reach an older fire. Rows OLDER than the stop are never passed to the
    matcher (an older row cannot be the LAST fire once a newer single-match
    row exists, so its matcher read cannot change the correction); every
    row's dates are parsed first, because a row whose dates do not parse
    cannot be ranked (CHARC, R1-8).
    """
    from swing.data.repos.candidates import list_candidates_for_ticker
    from swing.recommendations.hypothesis_prefill import WATCH_FIRE_WINDOW_ROWS

    ranked: list[tuple[_date, datetime, int, int]] = []
    for candidate_id, run_id, _bucket in list_candidates_for_ticker(
            conn, ticker):
        run = get_evaluation_run_by_id(conn, run_id)
        if run is None:  # pragma: no cover -- candidates FK RESTRICT
            raise _refuse(
                f"candidate {candidate_id} ({ticker}) names evaluation run "
                f"{run_id}, which does not exist, so the last-fire walk "
                "cannot rank it.")
        anchor = _require_session_date(
            run.action_session_date,
            what=(f"window candidate {candidate_id}'s evaluation run "
                  f"{run_id} action_session_date"))
        run_ts = _require_naive_datetime(
            run.run_ts,
            what=f"window candidate {candidate_id}'s evaluation run "
                 f"{run_id} run_ts")
        if anchor.isoformat() <= fill_session:
            ranked.append((anchor, run_ts, int(candidate_id), int(run_id)))
    window = sorted(ranked, reverse=True)[:WATCH_FIRE_WINDOW_ROWS]
    for anchor, run_ts, candidate_id, run_id in window:
        row = fetch_candidate_by_id(conn, candidate_id)
        if row is None:  # pragma: no cover -- listed one statement ago
            raise _refuse(f"candidate {candidate_id} vanished mid-walk.")
        where = (f"window row candidate {candidate_id} (evaluation run "
                 f"{run_id}, action session {anchor.isoformat()})")
        try:
            narrow = _as_of_narrow_matches(
                conn, candidate=row.candidate, evaluation_run_id=run_id,
                run_ts_parsed=run_ts)
        except CohortProvenanceCorrectionError as exc:
            raise _refuse(
                f"the last-fire walk cannot read {where}, and that row is "
                "NEWER than any fire the walk has derived, so it cannot be "
                f"passed over: {_without_terminal(exc)}") from exc
        if not narrow.matches:
            continue
        if len(narrow.matches) > 1:
            raise _refuse(
                f"{where} matches {len(narrow.matches)} narrow hypotheses "
                f"({[m.hypothesis_name for m in narrow.matches]}) against the "
                "registry as of its run. The row is AMBIGUOUS, and a newer "
                "ambiguous row is never passed over to reach an older fire.")
        match = narrow.matches[0]
        return _LastFire(
            candidate_id=candidate_id, evaluation_run_id=run_id,
            action_session_date=anchor.isoformat(),
            hypothesis_id=int(match.hypothesis_id),
            hypothesis_name=str(match.hypothesis_name))
    raise NoFireInWindowError(
        f"no row among the {len(window)} newest {ticker} candidates rows at "
        f"or before the entry fill's session ({fill_session}; window "
        f"{WATCH_FIRE_WINDOW_ROWS}) has exactly one narrow hypothesis match "
        "against the registry as of its run, so there is no fire to relabel "
        "this trade to. Nothing was written.")


def _derive_watch_fire(
    conn: sqlite3.Connection,
    *,
    ticker: str,
    fill_session: str,
    fire: Any,
    fire_candidate_id: int,
    candidate_anchor: str,
    run_ts_parsed: datetime,
) -> tuple[_LastFire, _FireKeys]:
    """Steps 7-8: derive the last fire, require it to BE the cited row, then
    derive the cited row's keys through the ONE derivation.

    Both reads go through ``_as_of_narrow_matches`` for the SAME row inside
    the caller's ``BEGIN IMMEDIATE``, so the registry cannot change between
    them; step 8 still ASSERTS that the derivation's hypothesis equals the
    walk's single match (Codex R1-02) -- an inequality is a refusal, never a
    pass. Rung 14a's same-session gate is passed for the candidate anchor,
    the only anchor kind 2 has.
    """
    last = _derive_last_fire(conn, ticker=ticker, fill_session=fill_session)
    if last.candidate_id != fire_candidate_id:
        raise _refuse(
            f"cited {fire_candidate_id}; the derived last fire is "
            f"{last.candidate_id} (evaluation run {last.evaluation_run_id}, "
            f"action session {last.action_session_date}, "
            f"{last.hypothesis_name}). The last fire is DERIVED from the "
            "framework's record and the cited id only CONFIRMS it; "
            "closest-wins never applies.")
    keys = derive_cohort_keys_for_fire(
        conn, candidate=fire.candidate, candidate_id=fire_candidate_id,
        evaluation_run_id=int(fire.evaluation_run_id),
        run_ts_parsed=run_ts_parsed,
        gate=_same_session_creation_order_gate(
            ((candidate_anchor, "the cited candidate's evaluation run"),),
            fill_session=fill_session))
    if keys.hypothesis_id != last.hypothesis_id:
        raise _refuse(
            f"the derivation for candidate {fire_candidate_id} selected "
            f"hypothesis {keys.hypothesis_id}, but the last-fire walk matched "
            f"hypothesis {last.hypothesis_id} on the same row. Two reads of "
            "one record disagree, so neither is evidence.")
    return last, keys


@dataclass(frozen=True)
class _WatchFireAuthorized:
    trade: Any
    already_applied: Any = None       # ProvenanceCorrection | None
    entry_fill: _EntryFill | None = None
    fill_session: str | None = None
    fire: Any = None                  # CitedCandidate
    candidate_anchor: str | None = None
    run_ts_raw: str | None = None
    run_ts_utc: str | None = None
    last_fire: _LastFire | None = None
    keys: _FireKeys | None = None


def _gate_watch_fire_eligibility(trade: Any) -> None:
    """Eligibility (a)-(d), terminal, each refusal naming its condition.

    (e) -- the current anchor is the batch night -- needs the fill session
    and runs in ``_authorize_watch_fire`` right after this."""
    tid = trade.id
    if str(getattr(trade, "trade_origin", "")) != PROVENANCE_WATCH_FIRE_ORIGIN:
        raise _refuse(
            f"eligibility (a): trade {tid}'s trade_origin is "
            f"{trade.trade_origin!r}, not {PROVENANCE_WATCH_FIRE_ORIGIN!r}. "
            "The watch-fire relabel corrects the batch-night stamp of a "
            "watch-manual entry; a manual_off_pipeline trade with unset keys "
            "is the watch_fire_fill_unset kind's shape (and the "
            "fill_unset_provenance kind's for an aplus record), and a "
            "pipeline_watch_hyp_recs trade took its label from the night's "
            "own recommendation.")
    if getattr(trade, "entry_intent", None) != PROVENANCE_WATCH_FIRE_ENTRY_INTENT:
        raise _refuse(
            f"eligibility (b): trade {tid}'s entry_intent is "
            f"{trade.entry_intent!r}, not "
            f"{PROVENANCE_WATCH_FIRE_ENTRY_INTENT!r}. This correction fixes "
            "the LABEL, never the INTENT: a standard-intent watch trade stays "
            "H5 practice even with a hypothesis fire in the window (RD's F5 "
            "gate).")
    label = getattr(trade, "hypothesis_label", None)
    if not isinstance(label, str) or not label.strip():
        raise _refuse(
            f"eligibility (c): trade {tid} carries no hypothesis_label "
            f"({label!r}); there is no batch-night label to correct.")
    if "\x00" in label:
        # Codex exec R2-2 (CHARC-ruled 2026-11-12, service side only): SQLite
        # cannot read a NUL-bearing label out of the kind-2 envelope, so the
        # 0042 CHECK would refuse what this ladder had authorized. The
        # trigger's predicates must be a subset of the service's admission
        # predicates -- refuse here, first, typed.
        raise _refuse(
            f"eligibility (c): trade {tid}'s stored trades.hypothesis_label "
            f"contains a NUL character ({label!r}); the correction envelope "
            "cannot carry it. Repair the stored label before relabelling.")
    if getattr(trade, "candidate_id", None) is None:
        raise _refuse(
            f"eligibility (d): trade {tid} carries no candidate_id; there is "
            "no batch-night anchor to move.")


def _authorize_watch_fire(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    fire_candidate_id: Any,
    reason: Any,
    cfg: Any = None,
) -> _WatchFireAuthorized:
    """Every kind-2 check, in the plan's step order (T1.6 steps 1-8).

    SELECT-first idempotency precedes eligibility and ``--reason``, as on
    the kind-1 surface: a replay with ``reason=None`` returns the existing
    id. It WRITES, as ``_authorize`` does: the latch rung persists the
    subject fill's envelope reading (PERSIST-CANONICAL). The apply owns
    ``BEGIN IMMEDIATE``; the dry run unwinds through a SAVEPOINT.
    """
    from swing.data.repos.provenance_corrections import get_correction_for_trade

    # Step 1.
    trade = _load_trade_or_refuse(conn, trade_id)
    if isinstance(fire_candidate_id, bool) or not isinstance(
            fire_candidate_id, int):
        raise _refuse(
            f"fire_candidate_id must be an int row id; got "
            f"{fire_candidate_id!r}. The cited fire is the idempotency KEY, "
            "so it is required even on a replay.")
    # Codex R1-4: SQLite's INTEGER is signed 64-bit; a Python int outside it
    # raises an unbound OverflowError when the walk binds it.
    if not (-(2 ** 63) <= fire_candidate_id < 2 ** 63):
        raise _refuse(
            f"fire_candidate_id {fire_candidate_id} is outside SQLite's "
            "signed 64-bit INTEGER range, so it names no candidates row.")

    # Step 2 -- SELECT-first.
    existing = get_correction_for_trade(conn, trade_id)
    if existing is not None:
        if (existing.correction_kind == PROVENANCE_CORRECTION_KIND_WATCH_FIRE
                and int(existing.cited_candidate_id) == fire_candidate_id):
            return _WatchFireAuthorized(trade=trade, already_applied=existing)
        raise _refuse(_existing_correction_refusal(
            existing, trade_id=trade_id,
            asked=f"the watch fire candidate {fire_candidate_id}",
            asked_candidate_id=fire_candidate_id))

    # Step 3 -- eligibility, (a)-(d) then (e).
    _gate_watch_fire_eligibility(trade)
    entry_fill = resolve_authoritative_entry_fill(conn, trade_id)
    fill_session = _require_session_date(
        entry_fill.session_date,
        what=f"the authoritative entry fill (fill {entry_fill.fill_id})'s "
             "session date").isoformat()
    ticker = str(trade.ticker)
    try:
        _assert_last_word_before_the_fill(
            conn, ticker=ticker, fill_session=fill_session,
            cited_candidate_id=int(trade.candidate_id))
    except CohortProvenanceCorrectionError as exc:
        raise _refuse(
            f"eligibility (e): trade {trade_id}'s current candidate_id "
            f"{trade.candidate_id} must be the ticker's last-word row before "
            "the fill -- the batch-night signature this instrument corrects, "
            f"and nothing else. {_without_terminal(exc)}") from exc

    # Step 4.
    _reason_or_refuse(reason)

    # Step 5 -- a latched fill's label is the fire's by construction.
    latch = _resolve_latch_citation(
        conn, cfg, trade=trade, trade_id=trade_id, entry_fill=entry_fill,
        tier2=None)
    if latch is not None:
        raise _refuse(
            f"trade {trade_id}'s entry fill resolves to the accepted latch "
            f"order {latch.broker_order_id} (link {latch.link_id}, fire "
            f"candidate {latch.fire_candidate_id}). The latch path is "
            "untouched by the watch-fire relabel: a latched fill's label is "
            "the fire's by construction.")

    # Step 6 -- anchor the cited fire.
    fire = fetch_candidate_by_id(conn, fire_candidate_id)
    if fire is None:
        raise _refuse(f"candidate {fire_candidate_id} not found.")
    if str(fire.candidate.ticker) != ticker:
        raise _refuse(
            f"candidate {fire_candidate_id} is {fire.candidate.ticker!r} but "
            f"trade {trade_id} is {ticker!r}.")
    if str(fire.candidate.bucket) != WATCH_FIRE_BUCKET:
        raise _refuse(
            f"candidate {fire_candidate_id} is bucket "
            f"{fire.candidate.bucket!r}, not {WATCH_FIRE_BUCKET!r}. The "
            "watch-fire relabel cites a WATCH fire; an aplus record is the "
            "fill_unset_provenance kind's citation.")
    run = get_evaluation_run_by_id(conn, fire.evaluation_run_id)
    if run is None:  # pragma: no cover -- candidates FK RESTRICT
        raise _refuse(
            f"candidate {fire_candidate_id} names evaluation run "
            f"{fire.evaluation_run_id}, which does not exist.")
    candidate_anchor = _require_session_date(
        run.action_session_date,
        what=f"evaluation run {run.id}'s action_session_date").isoformat()
    run_ts_parsed = _require_naive_datetime(
        run.run_ts, what=f"evaluation run {run.id}'s run_ts")
    if candidate_anchor > fill_session:
        raise _refuse(
            f"the cited fire's evaluation_runs.action_session_date "
            f"({candidate_anchor}) POST-DATES the authoritative entry fill's "
            f"session ({fill_session}), so the framework wrote that record "
            "AFTER the trade was already filled.")

    # Steps 7-8.
    last, keys = _derive_watch_fire(
        conn, ticker=ticker, fill_session=fill_session, fire=fire,
        fire_candidate_id=fire_candidate_id,
        candidate_anchor=candidate_anchor, run_ts_parsed=run_ts_parsed)
    if int(trade.candidate_id) == fire_candidate_id:
        raise _refuse(
            f"trade {trade_id}'s candidate_id already IS the derived last "
            f"fire ({fire_candidate_id}). A watch-fire relabel MOVES the "
            "anchor off the batch night; there is nothing to move.")
    return _WatchFireAuthorized(
        trade=trade, entry_fill=entry_fill, fill_session=fill_session,
        fire=fire, candidate_anchor=candidate_anchor,
        run_ts_raw=str(run.run_ts).strip(),
        run_ts_utc=_to_utc_naive(run_ts_parsed).isoformat(),
        last_fire=last, keys=keys)


def _watch_fire_values(auth: _WatchFireAuthorized) -> tuple[dict, dict]:
    """The pre and applied envelopes: all three keys on both sides, the
    origin unchanged (it is the trade's own, eligibility (a))."""
    trade = auth.trade
    pre = {
        "trades.hypothesis_label": trade.hypothesis_label,
        "trades.candidate_id": trade.candidate_id,
        "trades.trade_origin": trade.trade_origin,
    }
    applied = {
        "trades.hypothesis_label": auth.keys.hypothesis_label,
        "trades.candidate_id": int(auth.keys.candidate_id),
        "trades.trade_origin": PROVENANCE_WATCH_FIRE_ORIGIN,
    }
    return pre, applied


def _compose_watch_fire_reason(
    operator_reason: str, auth: _WatchFireAuthorized,
) -> str:
    """The operator's reason plus the clause only the server can write."""
    from swing.recommendations.hypothesis_prefill import WATCH_FIRE_WINDOW_ROWS

    keys = auth.keys
    parts = [
        operator_reason.strip(),
        "[server-derived: watch-fire relabel. Cohort keys taken from "
        f"candidates row {auth.fire.candidate_id} (evaluation run "
        f"{auth.fire.evaluation_run_id}, action session "
        f"{auth.candidate_anchor}, bucket {WATCH_FIRE_BUCKET}), DERIVED as "
        f"the ticker's last narrow-rule fire among its "
        f"{WATCH_FIRE_WINDOW_ROWS} newest rows at or before the entry fill "
        f"{auth.entry_fill.fill_id}'s session {auth.fill_session}; the "
        f"anchor moved from candidates row {auth.trade.candidate_id}. No "
        "daily_recommendations row is cited. Hypothesis "
        f"{keys.hypothesis_id} ({keys.hypothesis_name}) was 'active' over "
        f"[{auth.run_ts_utc}, {keys.status_window_upper_utc}] UTC per "
        f"status-history row {keys.status_interval.history_id}. Label "
        "written verbatim from the framework's own builder (derivation rule "
        f"{DERIVATION_RULE_VERSION}): {keys.hypothesis_label!r}; "
        f"trade_origin unchanged ({PROVENANCE_WATCH_FIRE_ORIGIN}).]",
    ]
    note = _na_note_for(auth.fire.candidate, keys.hypothesis_label)
    if note:
        parts.append(f"[{note}]")
    return " ".join(parts)


def _watch_fire_preview(auth: _WatchFireAuthorized) -> (
        CohortProvenanceCorrectionPreview):
    keys = auth.keys
    pre, applied = _watch_fire_values(auth)
    return CohortProvenanceCorrectionPreview(
        trade_id=int(auth.trade.id),
        ticker=str(auth.trade.ticker),
        state=str(auth.trade.state),
        cited_candidate_id=int(auth.fire.candidate_id),
        cited_daily_recommendation_id=None,
        cited_evaluation_run_id=int(auth.fire.evaluation_run_id),
        cited_pipeline_run_id=keys.pipeline_run_id,
        cited_hypothesis_id=keys.hypothesis_id,
        cited_hypothesis_name=keys.hypothesis_name,
        cited_hypothesis_status_history_id=keys.status_interval.history_id,
        entry_fill_id=auth.entry_fill.fill_id,
        entry_fill_session_date=auth.fill_session,
        candidate_action_session_date=auth.candidate_anchor,
        recommendation_action_session_date=None,
        run_ts_raw=auth.run_ts_raw,
        run_ts_utc=auth.run_ts_utc,
        pipeline_finished_ts_raw=keys.pipeline_finished_ts_raw,
        status_window_upper_utc=keys.status_window_upper_utc,
        derivation_rule_version=DERIVATION_RULE_VERSION,
        pre_values=pre,
        post_values=applied,
        na_criterion_suffix_note=_na_note_for(
            auth.fire.candidate, keys.hypothesis_label),
        admission_tier=PROVENANCE_ADMISSION_TIER_LAST_FIRE,
        correction_kind=PROVENANCE_CORRECTION_KIND_WATCH_FIRE,
    )


def preview_watch_fire_label(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    fire_candidate_id: int,
    reason: str | None = None,
    cfg: Any = None,
) -> CohortProvenanceCorrectionPreview:
    """``--dry-run`` for the watch-fire relabel: the SAME authorization the
    apply runs, under the SAME unconditionally-unwound SAVEPOINT the kind-1
    dry run uses (``_within_preview_savepoint``). Net-zero, not write-free:
    the latch rung persists an envelope reading, and the savepoint unwinds
    it."""
    def _work() -> Any:
        auth = _authorize_watch_fire(
            conn, trade_id=trade_id, fire_candidate_id=fire_candidate_id,
            reason=reason, cfg=cfg)
        if auth.already_applied is not None:
            return _preview_from_existing(auth.trade, auth.already_applied)
        return _watch_fire_preview(auth)

    return _within_preview_savepoint(conn, _work)


def correct_watch_fire_label(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    fire_candidate_id: int,
    reason: str | None = None,
    cfg: Any = None,
) -> CohortProvenanceCorrectionResult:
    """Outer: REJECTS a caller-held transaction, then owns ``BEGIN
    IMMEDIATE`` / COMMIT / ROLLBACK through ``_within_write_transaction``,
    the kind-1 apply's own machinery. No sandbox short-circuit (F8 = A,
    ruled): nothing here writes a Schwab-derived domain row, mirroring kind
    1. No ``applied_at`` parameter, for kind 1's reason."""
    if conn.in_transaction:
        raise CallerHeldTransactionError(
            "correct_watch_fire_label must be called with no open "
            "transaction; compose via _correct_watch_fire_label_inner inside "
            "an existing tx. Nothing was written."
        )
    return _within_write_transaction(
        conn, lambda: _correct_watch_fire_label_inner(
            conn, trade_id=trade_id, fire_candidate_id=fire_candidate_id,
            reason=reason, cfg=cfg))


def _correct_watch_fire_label_inner(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    fire_candidate_id: int,
    reason: str | None = None,
    cfg: Any = None,
) -> CohortProvenanceCorrectionResult:
    """Never commits; every callee is repo-level (steps 9-10 after the
    authorization). The trade is UPDATEd BEFORE the audit row is INSERTed:
    0042's citation trigger reads the trade's applied values at INSERT time,
    so the row DESCRIBES the write of its own transaction."""
    from swing.data.repos.provenance_corrections import (
        insert_provenance_correction,
    )
    from swing.data.repos.trades import update_cohort_provenance
    from swing.trades.reconciliation_auto_correct import (
        _maybe_get_active_risk_policy_id,
    )

    applied_at = _APPLIED_AT_CLOCK()
    auth = _authorize_watch_fire(
        conn, trade_id=trade_id, fire_candidate_id=fire_candidate_id,
        reason=reason, cfg=cfg)
    follow_up = f"swing journal provenance-corrections {trade_id}"
    if auth.already_applied is not None:
        existing = auth.already_applied
        return CohortProvenanceCorrectionResult(
            correction_id=int(existing.provenance_correction_id),
            trade_id=trade_id,
            already_applied=True,
            cited_candidate_id=int(existing.cited_candidate_id),
            cited_daily_recommendation_id=None,
            pre_values=json.loads(existing.pre_value_json),
            applied_values=json.loads(existing.applied_value_json),
            correction_reason=str(existing.correction_reason),
            follow_up_command=follow_up,
            admission_tier=str(existing.admission_tier),
            correction_kind=str(existing.correction_kind),
        )

    keys = auth.keys
    pre_values, applied_values = _watch_fire_values(auth)
    # Step 9 -- the existing repo writer, unchanged; the origin is re-written
    # to its own value.
    update_cohort_provenance(
        conn,
        trade_id=trade_id,
        hypothesis_label=keys.hypothesis_label,
        candidate_id=int(keys.candidate_id),
        trade_origin=PROVENANCE_WATCH_FIRE_ORIGIN,
    )
    stored_reason = _compose_watch_fire_reason(str(reason), auth)
    # Step 10.
    correction_id = insert_provenance_correction(
        conn,
        ProvenanceCorrection(
            provenance_correction_id=None,
            trade_id=trade_id,
            entry_fill_id=auth.entry_fill.fill_id,
            entry_fill_id_at_correction=auth.entry_fill.fill_id,
            entry_fill_snapshot_json=json.dumps(
                auth.entry_fill.snapshot(), sort_keys=True),
            cited_candidate_id=int(auth.fire.candidate_id),
            cited_daily_recommendation_id=None,
            cited_evaluation_run_id=int(auth.fire.evaluation_run_id),
            cited_hypothesis_id=keys.hypothesis_id,
            cited_hypothesis_status_history_id=(
                keys.status_interval.history_id),
            cited_hypothesis_status_at_record=keys.status_interval.status,
            cited_pipeline_finished_ts_raw=keys.pipeline_finished_ts_raw,
            cited_run_ts_utc=auth.run_ts_utc,
            cited_status_window_upper_utc=keys.status_window_upper_utc,
            cited_pipeline_run_id=keys.pipeline_run_id,
            cited_pipeline_run_snapshot_json=json.dumps(
                keys.pipeline_snapshot, sort_keys=True),
            cited_hypothesis_status_recorded_at=(
                keys.status_interval.recorded_at_raw),
            cited_hypothesis_status_effective_from=(
                keys.status_interval.effective_from_raw),
            cited_hypothesis_status_effective_to=(
                keys.status_interval.effective_to_raw),
            cited_candidate_snapshot_json=json.dumps(
                candidate_provenance_snapshot(auth.fire), sort_keys=True),
            cited_hypothesis_name_at_correction=keys.hypothesis_name,
            cited_candidate_action_session_date=auth.candidate_anchor,
            cited_recommendation_action_session_date=None,
            entry_fill_session_date=auth.fill_session,
            cited_run_ts_raw=auth.run_ts_raw,
            cited_recommendation_snapshot_json=None,
            derivation_rule_version=DERIVATION_RULE_VERSION,
            pre_value_json=json.dumps(pre_values, sort_keys=True),
            applied_value_json=json.dumps(applied_values, sort_keys=True),
            corrected_fields_json=json.dumps(
                list(PROVENANCE_WATCH_FIRE_CORRECTED_FIELDS)),
            applied_at=applied_at,
            applied_by=PROVENANCE_CORRECTION_APPLIED_BY,
            correction_reason=stored_reason,
            risk_policy_id_at_correction=_maybe_get_active_risk_policy_id(conn),
            admission_tier=PROVENANCE_ADMISSION_TIER_LAST_FIRE,
            correction_kind=PROVENANCE_CORRECTION_KIND_WATCH_FIRE,
        ),
    )
    return CohortProvenanceCorrectionResult(
        correction_id=correction_id,
        trade_id=trade_id,
        already_applied=False,
        cited_candidate_id=int(auth.fire.candidate_id),
        cited_daily_recommendation_id=None,
        pre_values=pre_values,
        applied_values=applied_values,
        correction_reason=stored_reason,
        follow_up_command=follow_up,
        admission_tier=PROVENANCE_ADMISSION_TIER_LAST_FIRE,
        correction_kind=PROVENANCE_CORRECTION_KIND_WATCH_FIRE,
    )


# ---------------------------------------------------------------------------
# D108 B2 -- KIND 3, ``watch_fire_fill_unset`` (`L-F10` = K3; tier
# ``last_fire``, `L-F13`).
#
# An UNSET, by-design trade whose fill's entry night carries a bounded watch
# fire is repaired to what package A's entry path records for a fill whose
# fire the operator named: the fire's AS-OF label, the fire's candidate and
# the watch-manual origin (`L-B2`). WHICH fire, and whether the arm admits
# one at all, is A's ONE definition -- ``resolve_entry_night`` with
# ``with_fire=True`` at the fill session -- and is never re-spelled here
# (`L-FOLLOW-6`). The resolver is the derivation pin's THIRD closure root
# (`L-CHARC-B0F1`), so the version this kind stamps hashes the code that
# selects its citation. Kinds 1 and 2 are untouched by this block.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _WatchFireFillUnsetAuthorized:
    trade: Any
    already_applied: Any = None       # ProvenanceCorrection | None
    entry_fill: _EntryFill | None = None
    fill_session: str | None = None
    fire: Any = None                  # CitedCandidate
    candidate_anchor: str | None = None
    run_ts_raw: str | None = None
    run_ts_utc: str | None = None
    arm: str | None = None
    keys: _FireKeys | None = None


def _authorize_watch_fire_fill_unset(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    fire_candidate_id: Any,
    reason: Any,
    cfg: Any = None,
) -> _WatchFireFillUnsetAuthorized:
    """Every kind-3 check, in plan B2's step order.

    SELECT-first idempotency precedes eligibility and ``--reason``, as on
    kinds 1 and 2: a replay with ``reason=None`` returns the existing id,
    although the applied trade then looks like kind 2's shape. It WRITES,
    as ``_authorize`` does: the latch rung persists the subject fill's
    envelope reading (PERSIST-CANONICAL). The apply owns ``BEGIN
    IMMEDIATE``; the dry run unwinds through a SAVEPOINT.
    """
    from swing.data.repos.provenance_corrections import get_correction_for_trade
    from swing.recommendations.hypothesis_prefill import WATCH_FIRE_WINDOW_ROWS
    from swing.trades.origin import resolve_entry_night

    kind = PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET
    # Step 1 -- the trade, and the cited id (kind 2's checks).
    trade = _load_trade_or_refuse(conn, trade_id)
    if isinstance(fire_candidate_id, bool) or not isinstance(
            fire_candidate_id, int):
        raise _refuse(
            f"fire_candidate_id must be an int row id; got "
            f"{fire_candidate_id!r}. The cited fire is the idempotency KEY, "
            "so it is required even on a replay.")
    if not (-(2 ** 63) <= fire_candidate_id < 2 ** 63):
        raise _refuse(
            f"fire_candidate_id {fire_candidate_id} is outside SQLite's "
            "signed 64-bit INTEGER range, so it names no candidates row.")

    # Step 2 -- SELECT-first.
    existing = get_correction_for_trade(conn, trade_id)
    if existing is not None:
        if (existing.correction_kind == kind
                and int(existing.cited_candidate_id) == fire_candidate_id):
            return _WatchFireFillUnsetAuthorized(
                trade=trade, already_applied=existing)
        raise _refuse(_existing_correction_refusal(
            existing, trade_id=trade_id,
            asked=f"the watch fire candidate {fire_candidate_id} ({kind})",
            asked_candidate_id=fire_candidate_id))

    # Step 3 -- eligibility: the unset pre-state (kind 1's gate), RD's
    # by-design gate (`L-RD-F3` (iv)), and the fill session EQUAL to
    # `trades.entry_date` (`L-F5` sub-ruling).
    _gate_on_unset_state(trade)
    if getattr(trade, "entry_intent", None) != PROVENANCE_WATCH_FIRE_ENTRY_INTENT:
        raise _refuse(
            f"trade {trade_id}'s entry_intent is {trade.entry_intent!r}, not "
            f"{PROVENANCE_WATCH_FIRE_ENTRY_INTENT!r}. {kind} repairs a "
            "by-design trade only: a standard-intent trade stays H5 practice "
            "even with a hypothesis fire on its entry night (RD's gate).")
    entry_fill = resolve_authoritative_entry_fill(conn, trade_id)
    fill_session = _require_session_date(
        entry_fill.session_date,
        what=f"the authoritative entry fill (fill {entry_fill.fill_id})'s "
             "session date").isoformat()
    if fill_session != str(trade.entry_date):
        raise _refuse(
            f"trade {trade_id}'s authoritative entry fill (fill "
            f"{entry_fill.fill_id}) is in session {fill_session}, but "
            f"trades.entry_date is {trade.entry_date!r}. {kind} reads the "
            "entry night at the fill's session, and the two must agree "
            "before that night can be the one the entry path keys on.")

    # Step 4.
    _reason_or_refuse(reason)

    # Step 5 -- a latched fill's keys are the latch ladder's.
    latch = _resolve_latch_citation(
        conn, cfg, trade=trade, trade_id=trade_id, entry_fill=entry_fill,
        tier2=None)
    if latch is not None:
        raise _refuse(
            f"trade {trade_id}'s entry fill resolves to the accepted latch "
            f"order {latch.broker_order_id} (link {latch.link_id}, fire "
            f"candidate {latch.fire_candidate_id}). {kind} never repairs a "
            "latched fill: its keys are the latch ladder's, through the "
            "fill_unset_provenance kind's latch tier.")

    # Step 6 -- anchor the cited row (kind 2's texts, naming THIS kind).
    ticker = str(trade.ticker)
    bucket = PROVENANCE_CITED_BUCKET_BY_KIND[kind]
    fire = fetch_candidate_by_id(conn, fire_candidate_id)
    if fire is None:
        raise _refuse(f"candidate {fire_candidate_id} not found.")
    if str(fire.candidate.ticker) != ticker:
        raise _refuse(
            f"candidate {fire_candidate_id} is {fire.candidate.ticker!r} but "
            f"trade {trade_id} is {ticker!r}.")
    if str(fire.candidate.bucket) != bucket:
        raise _refuse(
            f"candidate {fire_candidate_id} is bucket "
            f"{fire.candidate.bucket!r}, not {bucket!r}. {kind} cites a WATCH "
            "fire; an aplus record is the fill_unset_provenance kind's "
            "citation.")
    run = get_evaluation_run_by_id(conn, fire.evaluation_run_id)
    if run is None:  # pragma: no cover -- candidates FK RESTRICT
        raise _refuse(
            f"candidate {fire_candidate_id} names evaluation run "
            f"{fire.evaluation_run_id}, which does not exist.")
    candidate_anchor = _require_session_date(
        run.action_session_date,
        what=f"evaluation run {run.id}'s action_session_date").isoformat()
    run_ts_parsed = _require_naive_datetime(
        run.run_ts, what=f"evaluation run {run.id}'s run_ts")
    if candidate_anchor > fill_session:
        raise _refuse(
            f"the cited fire's evaluation_runs.action_session_date "
            f"({candidate_anchor}) POST-DATES the authoritative entry fill's "
            f"session ({fill_session}), so the framework wrote that record "
            "AFTER the trade was already filled.")

    # Step 7 -- the entry night at the fill session, through A's resolver.
    night = resolve_entry_night(
        conn, ticker=ticker, entry_date=fill_session, with_fire=True)
    if night.arm == "aplus":
        raise _refuse(
            f"the entry night at the fill session {fill_session} (evaluation "
            f"run {night.last_word.evaluation_run_id}) carries {ticker} as "
            f"aplus (candidate {night.ticker_row.candidate_id}): an A+ "
            "record is the fill_unset_provenance kind's shape, not a watch "
            "fire's.")
    if night.fire is None:
        if night.degrade_note:
            raise _refuse(
                f"the entry-night resolver could not read {ticker}'s bounded "
                f"watch fire at the fill session {fill_session} (arm "
                f"{night.arm}): {night.degrade_note}")
        raise _refuse(
            f"no bounded watch fire at or before the fill session "
            f"{fill_session} (arm {night.arm}): the entry-night resolver "
            f"finds no {ticker} window row with exactly one narrow match on "
            f"a watch row whose run is among the {WATCH_FIRE_WINDOW_ROWS} "
            "newest complete runs at or before that session.")
    derived = night.fire.row
    if derived.candidate_id != fire_candidate_id:
        raise _refuse(
            f"cited {fire_candidate_id}; the derived fire is "
            f"{derived.candidate_id} (evaluation run "
            f"{derived.evaluation_run_id}, action session "
            f"{derived.action_session_date}, "
            f"{night.fire.keys.hypothesis_name}). The fire is DERIVED by the "
            "entry-night resolver and the cited id only CONFIRMS it; "
            "closest-wins never applies.")
    return _WatchFireFillUnsetAuthorized(
        trade=trade, entry_fill=entry_fill, fill_session=fill_session,
        fire=fire, candidate_anchor=candidate_anchor,
        run_ts_raw=str(run.run_ts).strip(),
        run_ts_utc=_to_utc_naive(run_ts_parsed).isoformat(),
        arm=night.arm, keys=night.fire.keys)


def _watch_fire_fill_unset_values(
    auth: _WatchFireFillUnsetAuthorized,
) -> tuple[dict, dict]:
    """The pre and applied envelopes: all three keys on both sides. The
    applied origin is the watch-manual CONSTANT, never ``keys.trade_origin``
    (`L-C2`): the derivation returns ``pipeline_aplus`` for every fire."""
    trade = auth.trade
    pre = {
        "trades.hypothesis_label": trade.hypothesis_label,
        "trades.candidate_id": trade.candidate_id,
        "trades.trade_origin": trade.trade_origin,
    }
    applied = {
        "trades.hypothesis_label": auth.keys.hypothesis_label,
        "trades.candidate_id": int(auth.fire.candidate_id),
        "trades.trade_origin": PROVENANCE_WATCH_FIRE_ORIGIN,
    }
    return pre, applied


def _compose_watch_fire_fill_unset_reason(
    operator_reason: str, auth: _WatchFireFillUnsetAuthorized,
) -> str:
    """The operator's reason plus the clause only the server can write."""
    from swing.recommendations.hypothesis_prefill import WATCH_FIRE_WINDOW_ROWS

    keys = auth.keys
    parts = [
        operator_reason.strip(),
        f"[server-derived: watch-fire fill "
        f"({PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET}). Cohort keys "
        f"taken from candidates row {auth.fire.candidate_id} (evaluation run "
        f"{auth.fire.evaluation_run_id}, action session "
        f"{auth.candidate_anchor}, bucket {auth.fire.candidate.bucket}), "
        "DERIVED by the entry-night resolver at the entry fill "
        f"{auth.entry_fill.fill_id}'s session {auth.fill_session}: arm "
        f"{auth.arm}, the ticker's last narrow-rule fire among its "
        f"{WATCH_FIRE_WINDOW_ROWS} newest rows, its run among the "
        f"{WATCH_FIRE_WINDOW_ROWS} newest complete runs at or before that "
        "session. No daily_recommendations row is cited. Hypothesis "
        f"{keys.hypothesis_id} ({keys.hypothesis_name}) was 'active' over "
        f"[{auth.run_ts_utc}, {keys.status_window_upper_utc}] UTC per "
        f"status-history row {keys.status_interval.history_id}. Label "
        "written verbatim from the framework's own builder (derivation rule "
        f"{DERIVATION_RULE_VERSION}): {keys.hypothesis_label!r}; "
        f"trade_origin moved from {auth.trade.trade_origin} to "
        f"{PROVENANCE_WATCH_FIRE_ORIGIN}.]",
    ]
    note = _na_note_for(auth.fire.candidate, keys.hypothesis_label)
    if note:
        parts.append(f"[{note}]")
    return " ".join(parts)


def _watch_fire_fill_unset_preview(auth: _WatchFireFillUnsetAuthorized) -> (
        CohortProvenanceCorrectionPreview):
    keys = auth.keys
    pre, applied = _watch_fire_fill_unset_values(auth)
    return CohortProvenanceCorrectionPreview(
        trade_id=int(auth.trade.id),
        ticker=str(auth.trade.ticker),
        state=str(auth.trade.state),
        cited_candidate_id=int(auth.fire.candidate_id),
        cited_daily_recommendation_id=None,
        cited_evaluation_run_id=int(auth.fire.evaluation_run_id),
        cited_pipeline_run_id=keys.pipeline_run_id,
        cited_hypothesis_id=keys.hypothesis_id,
        cited_hypothesis_name=keys.hypothesis_name,
        cited_hypothesis_status_history_id=keys.status_interval.history_id,
        entry_fill_id=auth.entry_fill.fill_id,
        entry_fill_session_date=auth.fill_session,
        candidate_action_session_date=auth.candidate_anchor,
        recommendation_action_session_date=None,
        run_ts_raw=auth.run_ts_raw,
        run_ts_utc=auth.run_ts_utc,
        pipeline_finished_ts_raw=keys.pipeline_finished_ts_raw,
        status_window_upper_utc=keys.status_window_upper_utc,
        derivation_rule_version=DERIVATION_RULE_VERSION,
        pre_values=pre,
        post_values=applied,
        na_criterion_suffix_note=_na_note_for(
            auth.fire.candidate, keys.hypothesis_label),
        admission_tier=PROVENANCE_ADMISSION_TIER_LAST_FIRE,
        correction_kind=PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET,
    )


def preview_watch_fire_fill_unset(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    fire_candidate_id: int,
    reason: str | None = None,
    cfg: Any = None,
) -> CohortProvenanceCorrectionPreview:
    """``--dry-run`` for kind 3: the SAME authorization the apply runs, under
    the SAME unconditionally-unwound SAVEPOINT kinds 1 and 2 use
    (``_within_preview_savepoint``). Net-zero, not write-free: the latch
    rung persists an envelope reading, and the savepoint unwinds it."""
    def _work() -> Any:
        auth = _authorize_watch_fire_fill_unset(
            conn, trade_id=trade_id, fire_candidate_id=fire_candidate_id,
            reason=reason, cfg=cfg)
        if auth.already_applied is not None:
            return _preview_from_existing(auth.trade, auth.already_applied)
        return _watch_fire_fill_unset_preview(auth)

    return _within_preview_savepoint(conn, _work)


def correct_watch_fire_fill_unset(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    fire_candidate_id: int,
    reason: str | None = None,
    cfg: Any = None,
) -> CohortProvenanceCorrectionResult:
    """Outer: REJECTS a caller-held transaction, then owns ``BEGIN
    IMMEDIATE`` / COMMIT / ROLLBACK through ``_within_write_transaction``,
    the kind-1 and kind-2 machinery. No sandbox short-circuit and no
    ``applied_at`` parameter, for kind 1's reasons."""
    if conn.in_transaction:
        raise CallerHeldTransactionError(
            "correct_watch_fire_fill_unset must be called with no open "
            "transaction; compose via _correct_watch_fire_fill_unset_inner "
            "inside an existing tx. Nothing was written."
        )
    return _within_write_transaction(
        conn, lambda: _correct_watch_fire_fill_unset_inner(
            conn, trade_id=trade_id, fire_candidate_id=fire_candidate_id,
            reason=reason, cfg=cfg))


def _correct_watch_fire_fill_unset_inner(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    fire_candidate_id: int,
    reason: str | None = None,
    cfg: Any = None,
) -> CohortProvenanceCorrectionResult:
    """Never commits; every callee is repo-level. The trade is UPDATEd
    BEFORE the audit row is INSERTed: 0043's citation trigger reads the
    trade's applied values (label, candidate AND origin) at INSERT time, so
    the row DESCRIBES the write of its own transaction."""
    from swing.data.repos.provenance_corrections import (
        insert_provenance_correction,
    )
    from swing.data.repos.trades import update_cohort_provenance
    from swing.trades.reconciliation_auto_correct import (
        _maybe_get_active_risk_policy_id,
    )

    kind = PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET
    applied_at = _APPLIED_AT_CLOCK()
    auth = _authorize_watch_fire_fill_unset(
        conn, trade_id=trade_id, fire_candidate_id=fire_candidate_id,
        reason=reason, cfg=cfg)
    follow_up = f"swing journal provenance-corrections {trade_id}"
    if auth.already_applied is not None:
        existing = auth.already_applied
        return CohortProvenanceCorrectionResult(
            correction_id=int(existing.provenance_correction_id),
            trade_id=trade_id,
            already_applied=True,
            cited_candidate_id=int(existing.cited_candidate_id),
            cited_daily_recommendation_id=None,
            pre_values=json.loads(existing.pre_value_json),
            applied_values=json.loads(existing.applied_value_json),
            correction_reason=str(existing.correction_reason),
            follow_up_command=follow_up,
            admission_tier=str(existing.admission_tier),
            correction_kind=str(existing.correction_kind),
        )

    keys = auth.keys
    pre_values, applied_values = _watch_fire_fill_unset_values(auth)
    # The existing repo writer, unchanged; it accepts any TRADE_ORIGINS.
    update_cohort_provenance(
        conn,
        trade_id=trade_id,
        hypothesis_label=keys.hypothesis_label,
        candidate_id=int(auth.fire.candidate_id),
        trade_origin=PROVENANCE_WATCH_FIRE_ORIGIN,
    )
    stored_reason = _compose_watch_fire_fill_unset_reason(str(reason), auth)
    correction_id = insert_provenance_correction(
        conn,
        ProvenanceCorrection(
            provenance_correction_id=None,
            trade_id=trade_id,
            entry_fill_id=auth.entry_fill.fill_id,
            entry_fill_id_at_correction=auth.entry_fill.fill_id,
            entry_fill_snapshot_json=json.dumps(
                auth.entry_fill.snapshot(), sort_keys=True),
            cited_candidate_id=int(auth.fire.candidate_id),
            cited_daily_recommendation_id=None,
            cited_evaluation_run_id=int(auth.fire.evaluation_run_id),
            cited_hypothesis_id=keys.hypothesis_id,
            cited_hypothesis_status_history_id=(
                keys.status_interval.history_id),
            cited_hypothesis_status_at_record=keys.status_interval.status,
            cited_pipeline_finished_ts_raw=keys.pipeline_finished_ts_raw,
            cited_run_ts_utc=auth.run_ts_utc,
            cited_status_window_upper_utc=keys.status_window_upper_utc,
            cited_pipeline_run_id=keys.pipeline_run_id,
            cited_pipeline_run_snapshot_json=json.dumps(
                keys.pipeline_snapshot, sort_keys=True),
            cited_hypothesis_status_recorded_at=(
                keys.status_interval.recorded_at_raw),
            cited_hypothesis_status_effective_from=(
                keys.status_interval.effective_from_raw),
            cited_hypothesis_status_effective_to=(
                keys.status_interval.effective_to_raw),
            cited_candidate_snapshot_json=json.dumps(
                candidate_provenance_snapshot(auth.fire), sort_keys=True),
            cited_hypothesis_name_at_correction=keys.hypothesis_name,
            cited_candidate_action_session_date=auth.candidate_anchor,
            cited_recommendation_action_session_date=None,
            entry_fill_session_date=auth.fill_session,
            cited_run_ts_raw=auth.run_ts_raw,
            cited_recommendation_snapshot_json=None,
            derivation_rule_version=DERIVATION_RULE_VERSION,
            pre_value_json=json.dumps(pre_values, sort_keys=True),
            applied_value_json=json.dumps(applied_values, sort_keys=True),
            corrected_fields_json=json.dumps(
                list(PROVENANCE_CORRECTED_FIELDS_BY_KIND[kind])),
            applied_at=applied_at,
            applied_by=PROVENANCE_CORRECTION_APPLIED_BY,
            correction_reason=stored_reason,
            risk_policy_id_at_correction=_maybe_get_active_risk_policy_id(conn),
            admission_tier=PROVENANCE_ADMISSION_TIER_LAST_FIRE,
            correction_kind=kind,
        ),
    )
    return CohortProvenanceCorrectionResult(
        correction_id=correction_id,
        trade_id=trade_id,
        already_applied=False,
        cited_candidate_id=int(auth.fire.candidate_id),
        cited_daily_recommendation_id=None,
        pre_values=pre_values,
        applied_values=applied_values,
        correction_reason=stored_reason,
        follow_up_command=follow_up,
        admission_tier=PROVENANCE_ADMISSION_TIER_LAST_FIRE,
        correction_kind=kind,
    )


# ---------------------------------------------------------------------------
# D108 B2 -- KIND DETECTION (`L-F12` = D). ONE flag, ``--cite-fire-candidate``,
# for TWO kinds, and the kind is DETECTED from the trade, never chosen. The
# existing correction is read FIRST: a stored kind-2 or kind-3 row is
# answered by ITS kind's own idempotency or refusal, so a replay after a
# kind-3 apply returns the stored row although the applied trade now has
# kind 2's shape. Otherwise the shape decides: all three cohort keys unset ->
# kind 3; origin ``pipeline_watch_manual`` -> kind 2; anything else is
# refused naming the shape found and the two shapes the flag admits. Behind
# the detection each kind's OWN entry point runs unchanged; detection adds
# the line the CLI prints first and the prefix every later refusal carries.
# ---------------------------------------------------------------------------

_FIRE_CORRECTION_KINDS = frozenset({
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE,
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET,
})


def _fire_shape(
    trade_id: int, trade_origin: str, *, label_set: bool, candidate_set: bool,
) -> str:
    """The shape detection reads, as the operator is shown it."""
    return (f"trade {trade_id}: origin {trade_origin}, "
            f"label {'set' if label_set else 'unset'}, "
            f"candidate {'set' if candidate_set else 'unset'}")


@dataclass(frozen=True)
class FireCorrectionDetection:
    """What ``--cite-fire-candidate`` detected, read INSIDE the transaction
    the kind's ladder then runs in (the dry run's savepoint, the apply's
    ``BEGIN IMMEDIATE``), so the kind detected is the kind the ladder sees.

    ``stored_correction_id`` is set when a stored row answered the request:
    then the STORED kind is the kind, whatever the trade's shape.
    ``first_line`` is the line the CLI prints first; ``refusal_prefix``
    heads every refusal raised after detection."""

    trade_id: int
    correction_kind: str
    trade_origin: str
    label_set: bool
    candidate_set: bool
    stored_correction_id: int | None = None

    @property
    def already_applied(self) -> bool:
        return self.stored_correction_id is not None

    @property
    def shape(self) -> str:
        return _fire_shape(self.trade_id, self.trade_origin,
                           label_set=self.label_set,
                           candidate_set=self.candidate_set)

    @property
    def first_line(self) -> str:
        if self.already_applied:
            return f"correction kind: {self.correction_kind} (already applied)"
        return f"detected kind: {self.correction_kind} ({self.shape})"

    @property
    def refusal_prefix(self) -> str:
        if self.already_applied:
            return f"correction kind {self.correction_kind} (already applied): "
        return f"detected kind {self.correction_kind} ({self.shape}): "


def _detect_fire_correction(
    conn: sqlite3.Connection, *, trade_id: int, fire_candidate_id: Any,
) -> FireCorrectionDetection:
    """Plan B2's detection: the trade, then its existing correction, then
    the shape. A missing trade is refused before anything is detected (no
    prefix); a shape neither kind admits is refused HERE, naming it.

    The existing-correction read comes first for EVERY kind (`L-CHARC-U3`
    item 4): a stored kind-2 or kind-3 row is answered by its own kind's
    idempotency or refusal; a stored KIND-1 row is refused HERE with the
    once-per-trade text, naming it, behind the stored kind's prefix -- the
    reason nothing can be applied is that V1 admits ONE correction per
    trade, not that the trade's shape is neither kind's."""
    from swing.data.repos.provenance_corrections import get_correction_for_trade

    trade = _load_trade_or_refuse(conn, trade_id)
    tid = int(trade.id)
    origin = str(trade.trade_origin)
    label_set = trade.hypothesis_label is not None
    candidate_set = trade.candidate_id is not None
    existing = get_correction_for_trade(conn, trade_id)
    if existing is not None:
        stored = FireCorrectionDetection(
            trade_id=tid, correction_kind=str(existing.correction_kind),
            trade_origin=origin, label_set=label_set,
            candidate_set=candidate_set,
            stored_correction_id=int(existing.provenance_correction_id))
        if existing.correction_kind in _FIRE_CORRECTION_KINDS:
            return stored
        raise _refuse(stored.refusal_prefix + _existing_correction_refusal(
            existing, trade_id=tid,
            asked=f"the watch fire candidate {fire_candidate_id}",
            asked_candidate_id=fire_candidate_id))
    if origin == UNSET_TRADE_ORIGIN and not label_set and not candidate_set:
        kind = PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET
    elif origin == PROVENANCE_WATCH_FIRE_ORIGIN:
        kind = PROVENANCE_CORRECTION_KIND_WATCH_FIRE
    else:
        shape = _fire_shape(tid, origin, label_set=label_set,
                            candidate_set=candidate_set)
        raise _refuse(
            f"detected kind none ({shape}): --cite-fire-candidate admits two "
            f"shapes only -- origin {PROVENANCE_WATCH_FIRE_ORIGIN} (the "
            f"{PROVENANCE_CORRECTION_KIND_WATCH_FIRE} kind) and origin "
            f"{UNSET_TRADE_ORIGIN} with hypothesis_label and candidate_id "
            "both unset (the "
            f"{PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET} kind) -- and "
            "this trade is neither.")
    return FireCorrectionDetection(
        trade_id=tid, correction_kind=kind, trade_origin=origin,
        label_set=label_set, candidate_set=candidate_set)


def _with_detected_kind(detection: FireCorrectionDetection, call: Any) -> Any:
    """Run one kind's own entry point. A refusal it raises is re-raised with
    the detected kind as its prefix, its class kept (``NoFireInWindowError``
    stays that class) and the original chained; anything that is not a
    refusal passes untouched."""
    try:
        return call()
    except CohortProvenanceCorrectionError as exc:
        raise type(exc)(f"{detection.refusal_prefix}{exc}") from exc


def preview_fire_correction(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    fire_candidate_id: int,
    reason: str | None = None,
    cfg: Any = None,
) -> CohortProvenanceCorrectionPreview:
    """``--dry-run`` for ``--cite-fire-candidate``: detection and the detected
    kind's OWN dry run (``preview_watch_fire_label`` /
    ``preview_watch_fire_fill_unset``, whose savepoint nests inside this one)
    under ONE unconditionally-unwound savepoint, so both read one snapshot."""
    def _work() -> Any:
        detection = _detect_fire_correction(
            conn, trade_id=trade_id, fire_candidate_id=fire_candidate_id)
        if detection.correction_kind == PROVENANCE_CORRECTION_KIND_WATCH_FIRE:
            kind_preview = preview_watch_fire_label
        else:
            kind_preview = preview_watch_fire_fill_unset
        outcome = _with_detected_kind(detection, lambda: kind_preview(
            conn, trade_id=trade_id, fire_candidate_id=fire_candidate_id,
            reason=reason, cfg=cfg))
        return replace(outcome, detection=detection)

    return _within_preview_savepoint(conn, _work)


def correct_fire_provenance(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    fire_candidate_id: int,
    reason: str | None = None,
    cfg: Any = None,
) -> CohortProvenanceCorrectionResult:
    """Outer: REJECTS a caller-held transaction, then owns ``BEGIN
    IMMEDIATE`` / COMMIT / ROLLBACK through ``_within_write_transaction``, so
    the detection and the detected kind's apply run in ONE write
    transaction."""
    if conn.in_transaction:
        raise CallerHeldTransactionError(
            "correct_fire_provenance must be called with no open "
            "transaction; compose via _correct_fire_provenance_inner inside "
            "an existing tx. Nothing was written."
        )
    return _within_write_transaction(
        conn, lambda: _correct_fire_provenance_inner(
            conn, trade_id=trade_id, fire_candidate_id=fire_candidate_id,
            reason=reason, cfg=cfg))


def _correct_fire_provenance_inner(
    conn: sqlite3.Connection,
    *,
    trade_id: int,
    fire_candidate_id: int,
    reason: str | None = None,
    cfg: Any = None,
) -> CohortProvenanceCorrectionResult:
    """Never commits: the detection, then the detected kind's own inner
    apply (``_correct_watch_fire_label_inner`` /
    ``_correct_watch_fire_fill_unset_inner``), unchanged."""
    detection = _detect_fire_correction(
        conn, trade_id=trade_id, fire_candidate_id=fire_candidate_id)
    if detection.correction_kind == PROVENANCE_CORRECTION_KIND_WATCH_FIRE:
        kind_inner = _correct_watch_fire_label_inner
    else:
        kind_inner = _correct_watch_fire_fill_unset_inner
    outcome = _with_detected_kind(detection, lambda: kind_inner(
        conn, trade_id=trade_id, fire_candidate_id=fire_candidate_id,
        reason=reason, cfg=cfg))
    return replace(outcome, detection=detection)


# ---------------------------------------------------------------------------
# The READ surface -- and its drift reporting.
#
# Without it the audit table has no supported reader, and "verify against the
# audit trail" would need raw SQL. More importantly, a FROZEN SNAPSHOT NOBODY
# COMPARES IS DECORATION: a silent contradiction between the audit row and the
# row it cites is the failure mode, and a LOUD one is a finding the operator
# can act on.
# ---------------------------------------------------------------------------

CITATION_DRIFT = "CITATION DRIFT"
CITATION_SCHEMA_DRIFT = "CITATION SCHEMA DRIFT"
CITATION_ANCHOR_DRIFT = "CITATION ANCHOR DRIFT"
CITATION_ANCHOR_UNVERIFIABLE = "CITATION ANCHOR UNVERIFIABLE"
CITATION_INVALIDATED = "CITATION INVALIDATED"


@dataclass(frozen=True)
class ProvenanceCorrectionReport:
    correction: Any                 # ProvenanceCorrection
    drift_lines: tuple[str, ...]
    # 22-A2 Task 9: a ``latch_ladder_tier2`` row's READ-TIME verdict
    # (``frozen_value_evidence.ReplayVerdict``); None for every other tier.
    replay: Any = None

    @property
    def has_drift(self) -> bool:
        return bool(self.drift_lines)


def _snapshot_drift(
    label: str, frozen: dict[str, Any], live: dict[str, Any] | None,
) -> list[str]:
    """Field-by-field over the SAME derived column set, plus schema drift."""
    if live is None:
        return [
            f"{CITATION_DRIFT}: the cited {label} row no longer exists."]
    lines: list[str] = []
    for missing in sorted(set(frozen) - set(live)):
        lines.append(
            f"{CITATION_SCHEMA_DRIFT}: {label}.{missing} was frozen but is "
            "absent from the live row.")
    for added in sorted(set(live) - set(frozen)):
        lines.append(
            f"{CITATION_SCHEMA_DRIFT}: {label}.{added} exists live but was "
            "not frozen at correction time.")
    for field in sorted(set(frozen) & set(live)):
        if frozen[field] != live[field]:
            lines.append(
                f"{CITATION_DRIFT}: {label}.{field} was {frozen[field]!r} now "
                f"{live[field]!r}")
    return lines


def _status_interval_drift(
    conn: sqlite3.Connection, correction: Any,
) -> list[str]:
    """RE-READ the cited status-history row (Codex R1 Major 4).

    The FK pins WHICH interval was cited; it does nothing about that interval
    CHANGING. ``update_close_open_interval`` rewrites ``effective_to`` IN PLACE
    on EVERY supported status transition
    (``repos/hypothesis_status_history.py:66``), so the row whose coverage the
    whole correction's authority rests on is mutable through a shipped
    service — and with nothing frozen to compare, the reader printed "no
    citation drift" after a real, supported mutation.

    Two questions, and they are DIFFERENT:
      - has the row MOVED at all (drift, reported whatever the consequence);
      - does it still COVER the frozen window (invalidation, escalated).
    A later closure is legitimate evolution and may leave the coverage claim
    true; it must still not be reported as no drift.

    The candidate row and its `candidate_criteria` are deliberately NOT tracked
    here, and the reason is a schema guard, not a grep: the candidate row is
    held by migration 0037's candidates barrier triple (`trg_candidates_*`,
    named in full only at its reader -- the epoch single-source test), and its
    criteria by migration 0041's `trg_cc_no_update` / `_no_delete` /
    `_no_replace`, so there is no path for either to drift through.
    """
    frozen = {
        "hypothesis_id": int(correction.cited_hypothesis_id),
        "status": str(correction.cited_hypothesis_status_at_record),
        "effective_from": str(
            correction.cited_hypothesis_status_effective_from),
        "effective_to": correction.cited_hypothesis_status_effective_to,
        "recorded_at": str(correction.cited_hypothesis_status_recorded_at),
    }
    row = conn.execute(
        "SELECT hypothesis_id, status, effective_from, effective_to, "
        "recorded_at FROM hypothesis_status_history WHERE history_id = ?",
        (int(correction.cited_hypothesis_status_history_id),),
    ).fetchone()
    if row is None:
        return [
            f"{CITATION_DRIFT}: the cited hypothesis_status_history row "
            f"{correction.cited_hypothesis_status_history_id} no longer "
            "exists."
        ]
    live = {
        "hypothesis_id": int(row[0]), "status": str(row[1]),
        "effective_from": str(row[2]),
        "effective_to": None if row[3] is None else str(row[3]),
        "recorded_at": str(row[4]),
    }
    lines = _snapshot_drift("hypothesis_status_history", frozen, live)
    if not lines:
        return lines
    # THE LIVE BOUNDS ARE VALIDATED BEFORE ANY VERDICT IS COMPUTED FROM THEM
    # (Codex R3 Major 4). These are unconstrained TEXT columns, and the
    # coverage test below is a string comparison -- so closing the interval
    # with a basic-form `20260811T033500` produced an ordinary drift line and
    # NO invalidation, because the malformed value sorts AFTER the bound. A
    # reader must not manufacture a coverage verdict out of data it cannot
    # parse; it says so instead.
    for field in ("effective_from", "effective_to", "recorded_at"):
        value = live[field]
        if value is None:
            continue
        try:
            _require_naive_datetime(value, what=field)
        except CohortProvenanceCorrectionError:
            lines.append(
                f"{CITATION_ANCHOR_UNVERIFIABLE}: hypothesis_status_history "
                f"row {correction.cited_hypothesis_status_history_id}'s "
                f"{field} is {value!r}, which this surface cannot parse, so "
                "whether the interval still covers the cited window cannot be "
                "decided.")
            return lines
    # Does the interval STILL cover the window this correction proved it over?
    # Second-granular and strict, the SAME comparison the audit CHECKs make.
    upper = str(correction.cited_status_window_upper_utc)
    covers = (
        live["effective_from"][:19] < str(correction.cited_run_ts_utc)[:19]
        and (live["effective_to"] is None
             or live["effective_to"][:19] > upper[:19])
        and live["status"] == "active"
    )
    if not covers:
        lines.append(
            f"{CITATION_INVALIDATED}: the cohort assignment recorded by "
            f"correction {correction.provenance_correction_id} rests on "
            f"hypothesis_status_history row "
            f"{correction.cited_hypothesis_status_history_id} being 'active' "
            f"across [{correction.cited_run_ts_utc}, {upper}] UTC, and that "
            "interval no longer covers it."
        )
    return lines


def _derivation_input_drift(
    conn: sqlite3.Connection, correction: Any,
) -> list[str]:
    """RE-DERIVE the label and RE-READ the trade (Codex R2 Major 5).

    "No current UPDATE site" is not immutability, and a migration or an
    operator repair is exactly where an audit reader earns its keep. But
    freezing a field-by-field copy of the candidate and its criteria would need
    new columns for values that are already RECOVERABLE: the label this
    correction wrote is a total function of the candidate row, its criteria and
    the registry name, so RE-DERIVING it and comparing against
    ``applied_value_json`` catches a bucket change, a criterion change AND a
    registry rename in ONE comparison -- and catches them by the property that
    actually matters rather than by string equality on a snapshot.

    The evaluation run's two anchors are already frozen, so they are compared
    directly.

    And the TRADE ITSELF is re-read: the audit row asserts three values were
    written and nothing until now ever checked that the trade still carries
    them. That is the most direct honesty check in this file.
    """
    from swing.data.repos.candidates import (
        fetch_candidate_by_id,
        get_evaluation_run_by_id,
    )
    from swing.recommendations.hypothesis import _descriptive_label
    from swing.trades.entry import canonicalize_hypothesis_label

    lines: list[str] = []

    run = get_evaluation_run_by_id(
        conn, int(correction.cited_evaluation_run_id))
    if run is None:  # pragma: no cover -- ON DELETE RESTRICT
        lines.append(
            f"{CITATION_DRIFT}: the cited evaluation run "
            f"{correction.cited_evaluation_run_id} no longer exists.")
    else:
        for frozen, live, field in (
            (str(correction.cited_candidate_action_session_date),
             str(run.action_session_date), "action_session_date"),
            (str(correction.cited_run_ts_raw), str(run.run_ts), "run_ts"),
        ):
            if frozen != live:
                lines.append(
                    f"{CITATION_DRIFT}: evaluation_runs.{field} was "
                    f"{frozen!r} now {live!r}")

    applied = json.loads(correction.applied_value_json)
    cited = fetch_candidate_by_id(conn, int(correction.cited_candidate_id))
    name_row = conn.execute(
        "SELECT name FROM hypothesis_registry WHERE id = ?",
        (int(correction.cited_hypothesis_id),),
    ).fetchone()
    if cited is None or name_row is None:  # pragma: no cover -- RESTRICT
        lines.append(
            f"{CITATION_DRIFT}: the cited candidate or hypothesis registry row "
            "no longer exists.")
    else:
        if str(name_row[0]) != str(
                correction.cited_hypothesis_name_at_correction):
            lines.append(
                f"{CITATION_DRIFT}: hypothesis_registry.name was "
                f"{correction.cited_hypothesis_name_at_correction!r} now "
                f"{name_row[0]!r}")
        rederived = canonicalize_hypothesis_label(
            _descriptive_label(cited.candidate, str(name_row[0])))
        if rederived != applied.get("trades.hypothesis_label"):
            lines.append(
                f"{CITATION_DRIFT}: the label RE-DERIVED from candidate "
                f"{correction.cited_candidate_id} today is {rederived!r}, but "
                f"this correction wrote "
                f"{applied.get('trades.hypothesis_label')!r} -- the cited "
                "record's bucket, criteria or hypothesis name has moved.")
        frozen_candidate = json.loads(correction.cited_candidate_snapshot_json)
        live_candidate = candidate_provenance_snapshot(cited)
        if frozen_candidate != live_candidate:
            for key in sorted(set(frozen_candidate) | set(live_candidate)):
                if frozen_candidate.get(key) != live_candidate.get(key):
                    lines.append(
                        f"{CITATION_DRIFT}: candidates.{key} was "
                        f"{frozen_candidate.get(key)!r} now "
                        f"{live_candidate.get(key)!r}")
        # THE ORIGIN IS RE-DERIVED TOO (Codex R4 Major 2). The reader
        # re-derived the LABEL and checked the bucket, but never the origin --
        # so an audit row citing an A+ candidate with the correct label and
        # `trade_origin='pipeline_watch_manual'` reported CLEAN.
        #
        # KIND-DISPATCHED (sg-label T1.7; D108 B3 by the by-kind maps, the
        # CHECKs' Python twins): a kind-1 row cites an `aplus` record and
        # writes `pipeline_aplus`; kinds 2 and 3 cite a `watch` fire and
        # carry `pipeline_watch_manual` (kind 2 leaves the trade's own in
        # place, kind 3 writes it). Each kind is held to ITS expectation,
        # read off its map entry -- never another kind's arm by default.
        expected_bucket = PROVENANCE_CITED_BUCKET_BY_KIND[
            correction.correction_kind]
        bucket_origin = PROVENANCE_APPLIED_ORIGIN_BY_KIND[
            correction.correction_kind]
        expected_origin = (
            bucket_origin if str(cited.candidate.bucket) == expected_bucket
            else None)
        if applied.get("trades.trade_origin") != expected_origin:
            lines.append(
                f"{CITATION_DRIFT}: the origin RE-DERIVED from candidate "
                f"{correction.cited_candidate_id} today is "
                f"{expected_origin!r}, but this correction wrote "
                f"{applied.get('trades.trade_origin')!r}.")
        if str(cited.candidate.bucket) != expected_bucket:
            lines.append(
                f"{CITATION_DRIFT}: candidates.bucket was {expected_bucket!r} "
                f"at correction time and is {cited.candidate.bucket!r} now.")
        if correction.correction_kind == PROVENANCE_CORRECTION_KIND_WATCH_FIRE:
            lines.extend(_last_fire_drift(conn, correction, cited))
        elif (correction.correction_kind
              == PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET):
            lines.extend(_bounded_fire_drift(conn, correction, cited))
        # CANDIDATE OWNERSHIP (Codex R3 Major 3). The audit's candidate and
        # evaluation-run FKs are INDEPENDENT, so moving the cited candidate to
        # a different run left its label and bucket unchanged and the reader
        # reported CLEAN -- while the correction's whole claim is that THIS
        # candidate came from THAT run. The run id is already frozen, so the
        # comparison costs nothing.
        if int(cited.evaluation_run_id) != int(
                correction.cited_evaluation_run_id):
            lines.append(
                f"{CITATION_DRIFT}: candidates.evaluation_run_id was "
                f"{correction.cited_evaluation_run_id} at correction time and "
                f"is {cited.evaluation_run_id} now -- the cited candidate no "
                "longer belongs to the cited run.")
        trade_ticker = conn.execute(
            "SELECT ticker FROM trades WHERE id = ?",
            (int(correction.trade_id),),
        ).fetchone()
        if trade_ticker is not None and str(
                cited.candidate.ticker) != str(trade_ticker[0]):
            lines.append(
                f"{CITATION_DRIFT}: the cited candidate is now ticker "
                f"{cited.candidate.ticker!r} while trade "
                f"{correction.trade_id} is {trade_ticker[0]!r}.")

    trade_row = conn.execute(
        "SELECT hypothesis_label, candidate_id, trade_origin FROM trades "
        "WHERE id = ?", (int(correction.trade_id),),
    ).fetchone()
    if trade_row is None:  # pragma: no cover -- ON DELETE RESTRICT
        lines.append(
            f"{CITATION_DRIFT}: trade {correction.trade_id} no longer exists.")
    else:
        live_triple = {
            "trades.hypothesis_label": trade_row[0],
            "trades.candidate_id": trade_row[1],
            "trades.trade_origin": trade_row[2],
        }
        for key in COHORT_CORRECTED_FIELDS:
            if applied.get(key) != live_triple[key]:
                lines.append(
                    f"{CITATION_DRIFT}: {key} was written as "
                    f"{applied.get(key)!r} but the trade now carries "
                    f"{live_triple[key]!r}")
    return lines


def _last_fire_drift(
    conn: sqlite3.Connection, correction: Any, cited: Any,
) -> list[str]:
    """Kind 2's re-derivation includes the last-fire RANKING (T1.7).

    The label and the snapshot are compared above, exactly as for kind 1;
    what a kind-2 row additionally claims is that the cited row WAS the
    ticker's last narrow-rule fire before the fill. That claim is a Python
    ranking -- SQL verifies facts and never re-derives it -- so the reader
    re-runs the SAME walk against the frozen fill session and reports a
    citation that is no longer the last fire. A walk that cannot run is
    UNVERIFIABLE, never clean.
    """
    try:
        last = _derive_last_fire(
            conn, ticker=str(cited.candidate.ticker),
            fill_session=str(correction.entry_fill_session_date))
    except CohortProvenanceCorrectionError as exc:
        return [
            f"{CITATION_ANCHOR_UNVERIFIABLE}: the last-fire walk for "
            f"correction {correction.provenance_correction_id} cannot be "
            f"re-run today ({_without_terminal(exc)}), so whether candidate "
            f"{correction.cited_candidate_id} is still the last fire cannot "
            "be decided."]
    if last.candidate_id != int(correction.cited_candidate_id):
        return [
            f"{CITATION_DRIFT}: this correction cited candidate "
            f"{correction.cited_candidate_id} as the ticker's last fire "
            f"before the fill, and the walk re-derived today names candidate "
            f"{last.candidate_id} (evaluation run {last.evaluation_run_id}, "
            f"{last.hypothesis_name}) as the last fire."]
    return []


def _bounded_fire_drift(
    conn: sqlite3.Connection, correction: Any, cited: Any,
) -> list[str]:
    """Kind 3's ranking claim, re-derived through A's ONE definition (D108
    B3).

    A kind-3 row claims the cited row IS the bounded watch fire the
    entry-night resolver reads at the fill session. The reader re-runs THAT
    call -- ``resolve_entry_night(..., with_fire=True)`` at the session the
    row FROZE (``entry_fill_session_date``, the authorization's fill
    session), never today's fills -- and never re-spells the bound
    (`L-B2`, `L-FOLLOW-6`). A different fire is drift naming it; no fire,
    or a degrade note, is UNVERIFIABLE, never clean.
    """
    from swing.trades.origin import resolve_entry_night

    session = str(correction.entry_fill_session_date)
    night = resolve_entry_night(
        conn, ticker=str(cited.candidate.ticker), entry_date=session,
        with_fire=True)
    if night.fire is None:
        note = f" ({night.degrade_note})" if night.degrade_note else ""
        return [
            f"{CITATION_ANCHOR_UNVERIFIABLE}: the entry-night resolver re-run "
            f"today for correction {correction.provenance_correction_id} at "
            f"its fill session {session} reads arm {night.arm} and no "
            f"bounded watch fire{note}, so whether candidate "
            f"{correction.cited_candidate_id} is still that fire cannot be "
            "decided."]
    row = night.fire.row
    if row.candidate_id != int(correction.cited_candidate_id):
        return [
            f"{CITATION_DRIFT}: correction "
            f"{correction.provenance_correction_id} cited candidate "
            f"{correction.cited_candidate_id} as the bounded watch fire the "
            f"entry-night resolver reads at the fill session {session}, and "
            f"the resolver re-run today names candidate {row.candidate_id} "
            f"(evaluation run {row.evaluation_run_id}, action session "
            f"{row.action_session_date}, {night.fire.keys.hypothesis_name}) "
            "as that fire."]
    return []


def _fill_anchor_drift(
    conn: sqlite3.Connection, correction: Any,
) -> list[str]:
    """Recompute the anchor; never merely re-read the frozen value.

    Ordering is load-bearing. **`entry_fill_id IS NULL` is CONCLUSIVE deletion
    drift and is checked FIRST, before any recomputation.** `fills.fill_id` is
    `INTEGER PRIMARY KEY` WITHOUT `AUTOINCREMENT` -- a bare rowid -- so SQLite
    REUSES the number when the deleted row held the maximum, and the
    production split handler deletes the consolidated fill and reinserts
    partials with no explicit id. Demonstrated: a date-PRESERVING split of the
    max fill reinserts a partial that comes back wearing the SAME fill_id with
    the SAME fill_datetime, so a check on `(fill_id, date)` alone reports NO
    DRIFT on a row that was deleted and replaced -- a false clean in the audit
    command. The FK's `ON DELETE SET NULL` fires at the DELETE and a later
    INSERT reusing the number does NOT restore it, which is what makes the
    NULL a reuse-proof marker.

    The recomputation goes through THE SAME LOCAL VALIDATED RESOLVER the
    authorization path uses, never `get_authoritative_entry_fill`; otherwise
    the reader would compute its verdict through the very lexical ordering
    this module forbids, hiding a malformed earlier fill and reporting NO
    drift, on a path no authorization test exercises.
    """
    lines: list[str] = []
    if correction.entry_fill_id is None:
        lines.append(
            f"{CITATION_ANCHOR_DRIFT}: the cited entry fill "
            f"{correction.entry_fill_id_at_correction} has been DELETED (the "
            "FK went NULL). The frozen snapshot still names what this "
            "correction anchored on; the row it named is gone.")
        return lines

    try:
        current = resolve_authoritative_entry_fill(
            conn, int(correction.trade_id))
    except CohortProvenanceCorrectionError as exc:
        # A reader must NOT manufacture a clean answer out of data its own
        # validator rejected.
        return [
            f"{CITATION_ANCHOR_UNVERIFIABLE}: trade {correction.trade_id} has "
            f"a malformed fill_datetime, so the anchor cannot be recomputed "
            f"({exc})."
        ]

    frozen = json.loads(correction.entry_fill_snapshot_json)
    live = current.snapshot()
    # The WHOLE frozen snapshot, not an id-and-date pair.
    identity_moved = False
    for field in ("fill_id", "trade_id", "action", "fill_datetime"):
        if frozen.get(field) != live.get(field):
            lines.append(
                f"{CITATION_ANCHOR_DRIFT}: entry_fill.{field} was "
                f"{frozen.get(field)!r} at correction time and the trade's "
                f"authoritative entry fill now reports {live.get(field)!r} "
                f"(fill {current.fill_id}).")
            identity_moved = True
    # THE AUTHORIZATION'S OPERANDS (Codex 22A-R14-02), and the THIRD ANSWER a
    # pre-operand row forces.  A correction written before the operands were
    # frozen carries only the four identity keys.  Comparing the absent keys
    # would report FALSE DRIFT on it forever; SKIPPING them would report CLEAN
    # about operands nobody froze -- the "reader manufactures a clean answer"
    # failure this module already refuses on a malformed fill.  So the gap is
    # NAMED.  It is not a mixed verdict: the identity half above still runs,
    # because the identity WAS frozen on those rows.
    missing = [k for k in ENTRY_FILL_OPERAND_KEYS if k not in frozen]
    if missing:
        lines.append(
            f"{CITATION_ANCHOR_UNVERIFIABLE}: correction "
            f"{correction.provenance_correction_id} predates the freezing of "
            f"the authorization's fill-side operands, so {', '.join(missing)} "
            "cannot be re-checked. The anchor's IDENTITY is still compared; "
            "the values the latch ladder ran on were never recorded.")
    else:
        for field in ENTRY_FILL_OPERAND_KEYS:
            if frozen.get(field) != live.get(field):
                lines.append(
                    f"{CITATION_ANCHOR_DRIFT}: entry_fill.{field} was "
                    f"{frozen.get(field)!r} when this correction was "
                    f"authorized and fill {current.fill_id} now carries "
                    f"{live.get(field)!r}. The latch ladder read that value; "
                    "the authorization was never re-run against the new one.")
    # THE CONTEMPORANEITY ESCALATION IS SCOPED TO IDENTITY DRIFT, and stays
    # scoped now that the operand comparison can also produce lines: it asks
    # whether the CURRENT authoritative fill's SESSION still covers the cited
    # anchors, which only an identity move can change.  Firing it off an
    # operand line would attach a verdict about the session to a finding that
    # is not about the session.
    if identity_moved:
        new_session = current.session_date
        for column, name in (
            (correction.cited_candidate_action_session_date,
             "the cited candidate's action session"),
            (correction.cited_recommendation_action_session_date,
             "the cited recommendation's action session"),
        ):
            # A kind-2 or kind-3 row has NO recommendation anchor (NULL).
            # `str(None)` is 'None', which sorts AFTER every ISO date, so
            # comparing it would report a false INVALIDATION on every such
            # identity move.
            if column is None:
                continue
            if str(column) > new_session:
                lines.append(
                    f"{CITATION_INVALIDATED}: the cohort assignment recorded "
                    f"by correction {correction.provenance_correction_id} no "
                    f"longer satisfies contemporaneity -- {name} ({column}) "
                    f"post-dates the CURRENT authoritative entry fill's "
                    f"session ({new_session}).")
    return lines


def read_provenance_corrections(
    conn: sqlite3.Connection, *, trade_id: int | None = None,
    now: datetime | None = None,
) -> list[ProvenanceCorrectionReport]:
    """Every correction with its citations, its frozen anchors and any DRIFT.

    A ``latch_ladder_tier2`` row also carries its READ-TIME verdict (22-A2
    Task 9, RD's F10): ``replay_verdict`` runs AFTER the read transaction below
    is released -- the rows are collected, the snapshot is let go, THEN git
    runs (S12.1 #9: no git inside a transaction).  ``now`` is the verdict's
    ``evaluated_at`` (default: the wall clock).  A caller that holds its own
    transaction gets ``tier2_unverifiable`` / ``caller_holds_transaction`` for
    each tier-2 row -- never a verdict computed under that transaction.
    """
    # ONE READ SNAPSHOT FOR THE WHOLE REPORT (Codex R5 Major 3). This is the
    # EXACT defect already fixed for the preview, on the surface next door: the
    # reader runs many independent SELECTs, so a production
    # `upsert_recommendation` or a status transition committing mid-report
    # could leave it comparing half its checks against one world and half
    # against another -- and then print "no citation drift" about a citation
    # that had already moved. A drift reader that reports a MIXED image is
    # worse than one that reports a stale one, because the mixed image is not
    # a picture of any moment that ever existed.
    #
    # WAL gives a read transaction a consistent snapshot without blocking the
    # writer, so this costs concurrency nothing. Rolled back unconditionally:
    # the reader still writes nothing and still takes no write lock.
    #
    # THE ACQUISITION IS INSIDE THE PROTECTED REGION, AND A FAILED UNWIND IS
    # NOT SUPPRESSED (Codex 22A-FIX-R3-04 / 22A-FIX-R3-05).  This reader
    # carried BOTH residuals the preview and apply paths were repaired for --
    # `BEGIN DEFERRED` outside the `try`, and a rollback failure swallowed --
    # and it is a THIRD site of the same class, not the settled
    # `_entry_transaction` one.  A library caller reusing the connection would
    # inherit a read transaction it did not open (a stale WAL snapshot, and a
    # later transaction-owning call refusing), told nothing.  The CLI happens
    # to close its connection; the function's connection-taking API promises
    # nothing of the sort.
    #
    # `conn.in_transaction` rather than the remembered flag alone, for R2-03's
    # reason: on the interrupted-acquisition path only the connection knows
    # whether the transaction opened.
    owns_read_tx = not conn.in_transaction
    try:
        if owns_read_tx:
            conn.execute("BEGIN DEFERRED")
        reports = _read_provenance_corrections_inner(conn, trade_id=trade_id)
    finally:
        if owns_read_tx and conn.in_transaction:
            try:
                conn.rollback()
            # SELF-SWEEP SS-22A-FIX-2: `BaseException`, not the roster.
            except BaseException as cleanup_error:  # noqa: BLE001
                # R11-03 CONTAINMENT (22-A3 Task 4). This one runs on the
                # reader's SUCCESS path too -- the read completed and only the
                # unwind failed.
                # 22-F T-F9 (S8 item 8, A-2): MESSAGE TRUTH -- the state is
                # RE-READ after the failure, never assumed "STILL OPEN".
                still_open = conn.in_transaction
                log_contained_note(
                    log, cleanup_error,
                    "22-A: the cohort-provenance READER could not roll back "
                    "the read transaction it opened (%s); in_transaction "
                    "reads %s after the failed rollback; this connection "
                    "MUST BE DISCARDED either way -- if the transaction is "
                    "still open, the next caller inherits a transaction it "
                    "did not open, on a snapshot that no longer moves.",
                    cleanup_error, still_open)
                raise
    # The read transaction is released; only now does any git run.
    if not any(r.correction.admission_tier == PROVENANCE_ADMISSION_TIER_LATCH_TIER2
               for r in reports):
        return reports
    from swing.trades import frozen_value_evidence as fve

    at = datetime.now(UTC) if now is None else now
    # ONE resolution of the remote ref for the whole read (CHARC G-T9 item 2),
    # passed into every tier-2 row's replay; none under a caller-held
    # transaction, where each row refuses before any git (S12.1 #9).
    resolution = (None if conn.in_transaction
                  else fve.resolve_remote_ref(fve.EVIDENCE_REPO_DIR))
    return [
        replace(r, replay=fve.replay_verdict(conn, r.correction, now=at,
                                             resolution=resolution))
        if r.correction.admission_tier == PROVENANCE_ADMISSION_TIER_LATCH_TIER2
        else r
        for r in reports
    ]


def _read_provenance_corrections_inner(
    conn: sqlite3.Connection, *, trade_id: int | None = None,
) -> list[ProvenanceCorrectionReport]:
    """Never opens a transaction; the caller owns the read snapshot."""
    from swing.data.repos.pipeline import evaluation_run_persistence_bound
    from swing.data.repos.provenance_corrections import (
        list_provenance_corrections,
    )
    from swing.data.repos.recommendations import snapshot_recommendation_row

    reports: list[ProvenanceCorrectionReport] = []
    for correction in list_provenance_corrections(conn, trade_id=trade_id):
        lines: list[str] = []
        # KINDS 2 AND 3 CITE NO RECOMMENDATION (the presence CHECK, 0042 and
        # 0043; its Python twin is the set below), so there is nothing to
        # compare; reading the NULL snapshot would crash the reader on every
        # such row.
        if (correction.correction_kind
                not in PROVENANCE_KINDS_CITING_NO_RECOMMENDATION):
            lines.extend(_snapshot_drift(
                "daily_recommendations",
                json.loads(correction.cited_recommendation_snapshot_json),
                snapshot_recommendation_row(
                    conn, int(correction.cited_daily_recommendation_id)),
            ))
        bound = evaluation_run_persistence_bound(
            conn, evaluation_run_id=int(correction.cited_evaluation_run_id))
        # THE CLAIM IS NARROWED, NOT THE SNAPSHOT WIDENED (Codex R5 Minor 6).
        # `pipeline_runs` has 23 columns and only the five PERSISTENCE-BOUND
        # ones are frozen. That projection is deliberate -- `lease_heartbeat_ts`,
        # `current_step`, `last_step_progress_ts` and the per-step status
        # columns churn legitimately, and freezing them would manufacture
        # constant false drift -- but the label said `pipeline_runs`, which
        # reads as a claim about the whole row. It now says what it checks.
        lines.extend(_snapshot_drift(
            "pipeline_runs[persistence-bound evidence]",
            json.loads(correction.cited_pipeline_run_snapshot_json),
            None if bound is None else bound.snapshot,
        ))
        lines.extend(_status_interval_drift(conn, correction))
        lines.extend(_derivation_input_drift(conn, correction))
        lines.extend(_fill_anchor_drift(conn, correction))
        reports.append(ProvenanceCorrectionReport(
            correction=correction, drift_lines=tuple(lines)))
    return reports
