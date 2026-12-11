"""Dataclass representations of DB rows."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import ClassVar

# Phase 21 Arc 21-B: the migration-0033 enums, IMPORTED under the same rule.
from swing.latches.constants import (
    DERIVATION_FIELD_MANIFEST,
    DERIVATION_NULLABLE_ON_DECISION,
)
from swing.latches.constants import (
    LATCH_ACTUAL_DURATIONS as _LATCH_ACTUAL_DURATIONS,
)
from swing.latches.constants import (
    LATCH_ACTUAL_ORDER_TYPES as _LATCH_ACTUAL_ORDER_TYPES,
)
from swing.latches.constants import (
    LATCH_ATTESTED_DISPOSITIONS as _LATCH_ATTESTED_DISPOSITIONS,
)
from swing.latches.constants import (
    LATCH_BROKER_SNAPSHOT_KEYS as _LATCH_BROKER_SNAPSHOT_KEYS,
)
from swing.latches.constants import (
    LATCH_BROKER_SNAPSHOT_PERSISTED_BRANCHES as _LATCH_SNAPSHOT_BRANCHES,
)
from swing.latches.constants import LATCH_INTENT_KINDS as _LATCH_INTENT_KINDS
from swing.latches.constants import LATCH_SIZING_BASES as _LATCH_SIZING_BASES

# ONE declaration, IMPORTED -- never a re-declared copy. `swing/latches/
# constants.py` is a pure-constants module with ZERO swing imports and is the
# domain owner of the latch state vocabulary, so this cannot cycle and cannot
# drift. (The `_YFINANCE_VALID_SURFACES` shared-frozenset precedent, inverted
# to put the home in the domain package.) A three-way test pins this against
# the migration-0032 CHECK enum as well (the #11 multi-mirror discipline).
from swing.latches.constants import LATCH_STATES as _LATCH_VIEW_STATES
from swing.latches.constants import (
    LATCH_VALIDITY_OUTCOMES as _LATCH_VALIDITY_OUTCOMES,
)
from swing.latches.constants import LATCH_VIEW_SURFACES as _LATCH_VIEW_SURFACES
from swing.latches.constants import (
    MANDATE_ORDER_DURATIONS as _MANDATE_ORDER_DURATIONS,
)
from swing.latches.constants import MANDATE_ORDER_TYPES as _MANDATE_ORDER_TYPES

# ============================================================================
# Phase 13 v20 — schema enum constants (per plan §A.14 constant placement LOCK).
#
# ALL v20 schema CHECK enums live HERE (single source of truth). Later-landing
# modules (`swing/patterns/__init__.py`, `swing/web/charts.py`,
# `swing/trades/watchlist_close_track.py`) IMPORT these constants — they do
# NOT redefine. Mirrors schema CHECK enums in migration
# `swing/data/migrations/0020_phase13_charts_patterns_autofill_usability.sql`.
#
# Schema-CHECK + Python-constant + dataclass-validator paired discipline
# (Phase 12 C.A T-A.2 LOCK): every CHECK enum mirrors here + every NEW
# dataclass `__post_init__` validates against the constant + every cross-
# column CHECK invariant mirrors as a Python-side predicate.
# ============================================================================

# 5 detector pattern classes (spec §3.0 DETECTOR_PATTERN_CLASSES LOCK).
# Referenced by pattern_exemplars.proposed_pattern_class +
# pattern_exemplars.final_pattern_class + pattern_evaluations.pattern_class +
# chart_renders.pattern_class. Re-exported from `swing/patterns/__init__.py`
# for namespace convenience.
DETECTOR_PATTERN_CLASSES: tuple[str, ...] = (
    "vcp",
    "flat_base",
    "cup_with_handle",
    "high_tight_flag",
    "double_bottom_w",
)

# Phase 14 Sub-bundle 2 (migration 0022) schema enum constants. Mirror the
# CHECK enums in `swing/data/migrations/0022_phase14_temporal_log.sql`
# (gotcha #11 paired: CHECK + constant + dataclass validator land together).
# pattern_detection_events.source enum (5 values).
_PATTERN_DETECTION_SOURCE_VALUES: tuple[str, ...] = (
    "pipeline", "v2_cohort", "d2_baseline", "backfill", "synthetic",
)
# pattern_forward_observations.status enum (6 values; V1+ emits the
# ruleset-agnostic subset {pending, triggered_open, invalidated, expired};
# the two triggered_closed_* values are RESERVED for the Phase 15+ replay
# engine and are NOT a wiring gap).
_FORWARD_OBSERVATION_STATUS_VALUES: tuple[str, ...] = (
    "pending", "triggered_open",
    "triggered_closed_at_target", "triggered_closed_at_stop",
    "invalidated", "expired",
)
# pattern_forward_observations.status_change_event enum (6 values; nullable).
_FORWARD_OBSERVATION_STATUS_CHANGE_EVENTS: tuple[str, ...] = (
    "entry_fired", "stop_fired", "target_fired",
    "time_exit", "shape_break", "observation_horizon_reached",
)

# pattern_exemplars.label_source enum (7 values per spec §3.1).
_LABEL_SOURCE_VALUES: tuple[str, ...] = (
    "curated_gold",
    "claude_silver",
    "codex_silver",
    "closed_loop_review",
    "organic_trade_history",
    "synthetic",
    "perturbation",
)

# pattern_exemplars.final_decision enum (5 values; source-neutral per
# Codex R3 M#2 closure).
_FINAL_DECISION_VALUES: tuple[str, ...] = (
    "confirmed",
    "watch",
    "rejected",
    "relabeled",
    "generated",
)

# pattern_exemplars.created_by enum (4 values per spec §3.1).
_PATTERN_EXEMPLAR_CREATED_BY_VALUES: tuple[str, ...] = (
    "operator",
    "claude_dispatch",
    "codex_dispatch",
    "synthetic_generator",
)

# fills.fill_origin enum (5 values per spec §3.4 + OQ-7 V1).
_FILL_ORIGIN_VALUES: tuple[str, ...] = (
    "operator_typed",
    "schwab_auto",
    "schwab_auto_then_operator_corrected",
    "tos_import",
    "imported_legacy",
)

# chart_renders.surface enum (5 values per spec §3.2; v23 renamed the old
# detail surface token to 'ticker_detail' per Phase 14 Sub-bundle 3 T-3.1 --
# the single cached detail-chart row is read by BOTH the hyp-rec-expand caller
# AND the watchlist-expand caller, so the surface name is caller-agnostic).
_CHART_SURFACE_VALUES: tuple[str, ...] = (
    "watchlist_row",
    "ticker_detail",
    "position_detail",
    "market_weather",
    "theme2_annotated",
)

# watchlist_close_track_flags.flagged_by_surface +
# watchlist_close_track_flag_events.surface enum (2 values; reused per
# spec §7.2 D-Q4.7).
_FLAG_SURFACE_VALUES: tuple[str, ...] = ("web", "cli")

# watchlist_close_track_flags.cleared_reason enum (2 values when non-NULL).
_FLAG_CLEARED_REASON_VALUES: tuple[str, ...] = (
    "operator_cleared",
    "auto_cleared_on_position_open",
)

# watchlist_close_track_flag_events.event_type enum (2 values).
_FLAG_EVENT_TYPE_VALUES: tuple[str, ...] = ("set", "clear")

# Timeframe enum used by pattern_exemplars.
_TIMEFRAME_VALUES: tuple[str, ...] = ("daily", "weekly")


@dataclass(frozen=True)
class CriterionResult:
    criterion_name: str
    layer: str  # 'trend_template' | 'vcp' | 'risk'
    result: str  # 'pass' | 'fail' | 'na'
    value: str | None = None
    rule: str | None = None


@dataclass(frozen=True)
class Candidate:
    ticker: str
    bucket: str  # 'aplus' | 'watch' | 'skip' | 'error' | 'excluded'
    close: float | None
    pivot: float | None
    initial_stop: float | None
    adr_pct: float | None
    tight_streak: int | None
    pullback_pct: float | None
    prior_trend_pct: float | None
    rs_rank: int | None
    rs_return_12w_vs_spy: float | None
    rs_method: str  # 'universe' | 'fallback_spy' | 'unavailable'
    pattern_tag: str | None
    notes: str | None
    criteria: tuple[CriterionResult, ...]
    # Migration 0012 — Finviz Sector + Industry passthrough. Defaults to
    # empty string so any caller that constructs Candidate without these
    # fields (older test fixtures, ETF-blocklist / open-position synthesis
    # in _step_evaluate, classifier-error rows) continues to work; the
    # _step_evaluate path uses dataclasses.replace to populate from CSV.
    sector: str = ""
    industry: str = ""


@dataclass(frozen=True)
class EvaluationRun:
    id: int | None
    run_ts: str  # ISO 8601
    data_asof_date: str  # YYYY-MM-DD
    action_session_date: str  # YYYY-MM-DD
    finviz_csv_path: str | None
    tickers_evaluated: int
    aplus_count: int
    watch_count: int
    skip_count: int
    excluded_count: int
    error_count: int
    rs_universe_version: str | None = None
    rs_universe_hash: str | None = None


# B-7 (Phase 15, migration 0024 / v24) — operator failure-mode vocabulary.
# Co-located with the Trade dataclass + the Phase-6 CHECK mirrors per the
# schema-CHECK + Python-constant + dataclass-validator paired discipline. Placed
# HERE (NOT swing/trades/review.py) to avoid the review.py -> models.py import
# cycle: review.py already imports Trade FROM models.py, so the constant must
# live upstream. The migration 0024 CHECK list and this frozenset are asserted
# identical by tests/data/test_b7_failure_mode_schema.py. NULL = "no failure
# attributed" (NOT a token).
FAILURE_MODES: frozenset[str] = frozenset({
    "thesis_invalidated",
    "normal_volatility_stop",
    "market_regime_shift",
    "adverse_event_shock",
    "execution_error",
    "failed_to_advance",
    "other",
})

# Tuition-vs-error instrument (migration 0027 / v27) -- the schema-CHECK enum
# for trades.entry_intent. Co-located with FAILURE_MODES (the schema-enum home)
# so the Trade dataclass __post_init__ can validate without an upward import
# from swing/trades/ (the same import-cycle reason FAILURE_MODES lives here).
# NULL = unclassified (a distinct third facet; never coerced to 'standard').
# Arc 22-B (migration 0040): widened with 'unintended_execution' -- the READ
# path must hydrate an attested row. Only `swing trade assign-intent` WRITES it
# (the seam below); every generic writer validates ENTRY_INTENTS_ASSERTABLE.
# Asserted identical to the stored `trades` CHECK by the drift test
# (tests/data/test_entry_intent_drift.py), the one mirror that defends the set.
ENTRY_INTENTS: frozenset[str] = frozenset(
    {"standard", "hypothesis_test_by_design", "unintended_execution"})

# Arc 22-B (F5, the single-writer seam). `unintended_execution` is the
# evidence-bearing value: it is written ONLY by `swing trade assign-intent`,
# which records its evidence in `entry_intent_attestations`. Every GENERIC
# writer of trades.entry_intent (the eight surfaces of the 22-B census C.4)
# validates against ENTRY_INTENTS_ASSERTABLE -- the entry-time values -- and
# refuses the evidence-bearing value with the typed EntryIntentSeamError.
UNINTENDED_EXECUTION = "unintended_execution"
ENTRY_INTENTS_ASSERTABLE: frozenset[str] = frozenset(
    {"standard", "hypothesis_test_by_design"})
SEAM_MESSAGE = (
    "entry_intent 'unintended_execution' is evidence-bearing: it is written "
    "only by 'swing trade assign-intent', which records its evidence")


class EntryIntentSeamError(ValueError):
    """A generic writer was asked to write the evidence-bearing intent value.

    Subclasses ValueError so every existing `except ValueError` boundary (the
    CLI ClickException wrap, the web 4xx) keeps working.
    """


def attested_message(attestation_id: int | str) -> str:
    """N4's words (CHARC, R0.D), ASCII. It does NOT name `assign-intent` as a
    recovery: `assign-intent` refuses a non-NULL row (F5), and a mistaken
    attestation is a register item, not a channel in 22-B."""
    return (f"entry_intent is attested (entry_intent_attestations row "
            f"{attestation_id}); no reversal surface exists -- a reversal is a "
            "NEW evidence class with its own record")


class AttestedIntentError(ValueError):
    """N4 layer 1: a generic writer was asked to CHANGE an attested
    `unintended_execution` value (the value is TERMINAL for every generic
    writer). A ValueError so the CLI/web boundaries surface it cleanly; the
    SQL twin is `trg_trades_entry_intent_attested_terminal` (0040)."""


@dataclass(frozen=True)
class Trade:
    """Phase 7 Sub-A T3 — Trade dataclass.

    `status` (legacy 'open'|'closed') is dropped in this task; `state` is now
    the required lifecycle field ('entered'|'managing'|'partial_exited'|
    'closed'|'reviewed'). Migration 0014 (Phase 7 T2) drops the corresponding
    SQL column and adds the 24 fields below. Production consumers
    (repos.trades, web view models, journal.* etc.) still reference the dropped
    column and will be rewritten in Sub-A T6.
    """
    id: int | None
    ticker: str
    entry_date: str
    entry_price: float
    initial_shares: int
    initial_stop: float
    current_stop: float
    state: str  # 'entered'|'managing'|'partial_exited'|'closed'|'reviewed'
    watchlist_entry_target: float | None
    watchlist_initial_stop: float | None
    notes: str | None
    # Operator-frozen pre-trade hypothesis (free-text, optional). Captured at
    # entry time and never mutated — same anti-rationalization discipline as
    # research-study pre-registration. Migration 0007.
    hypothesis_label: str | None = None
    # Chart pattern columns (migration 0010). All four NULL unless the
    # pipeline classification step ran for this ticker's pipeline run.
    chart_pattern_algo: str | None = None
    chart_pattern_algo_confidence: float | None = None
    chart_pattern_operator: str | None = None
    chart_pattern_classification_pipeline_run_id: int | None = None
    # Migration 0012 — Finviz Sector + Industry, frozen-at-entry.
    sector: str = ""
    industry: str = ""
    # Phase 6 (migration 0013) — review surface fields.
    reviewed_at: str | None = None
    mistake_tags: str | None = None
    entry_grade: str | None = None
    management_grade: str | None = None
    exit_grade: str | None = None
    process_grade: str | None = None
    disqualifying_process_violation: bool | None = None
    realized_R_if_plan_followed: float | None = None  # noqa: N815
    mistake_cost_confidence: str | None = None
    lesson_learned: str | None = None
    # Phase 7 (migration 0014) — lifecycle fields atomic with `state`.
    # Schema enforces NOT NULL on trade_origin, pre_trade_locked_at,
    # current_size; the entry service in Sub-B will set them atomically.
    # current_avg_cost and last_fill_at are NULLABLE (no fills yet).
    trade_origin: str = "manual_off_pipeline"
    pre_trade_locked_at: str = ""
    current_size: float = 0.0
    current_avg_cost: float | None = None
    last_fill_at: str | None = None
    # Phase 7 (migration 0014) — pre-trade decision fields. All NULLABLE;
    # legacy rows persist NULL. Captured at entry-form lock time; immutable
    # afterward.
    thesis: str | None = None
    why_now: str | None = None
    invalidation_condition: str | None = None
    expected_scenario: str | None = None
    premortem_technical: str | None = None
    premortem_market_sector: str | None = None
    premortem_execution: str | None = None
    premortem_additional: str | None = None
    event_risk_present: int | None = None  # 0|1
    event_handling: str | None = None
    event_type: str | None = None
    event_date: str | None = None
    gap_risk_present: int | None = None  # 0|1
    gap_risk_handling: str | None = None
    emotional_state_pre_trade: str | None = None  # JSON-list TEXT
    market_regime: str | None = None
    catalyst: str | None = None
    catalyst_other_description: str | None = None
    # Phase 8 (migration 0016) — pre-trade-locked R-multiple target. NULL for
    # legacy rows + non-target trades. CHECK constraint enforces > 0 when set.
    planned_target_R: float | None = None  # noqa: N815
    # Phase 13 T2.SB6c (migration 0021) — v21 NULLable FK backlinks per spec
    # §5.10 + plan §B.1 + §B.2. Both NULLable: pre-v21 existing rows backfill
    # to NULL (OQ-1); manual_off_pipeline trades legitimately carry no backlink.
    # candidate_id populated at trade-entry-form lock time when the entry
    # context resolves a candidates row for pipeline-origin trades (OQ-11).
    # pattern_evaluation_id populated when the entry form carries an explicit
    # pattern_evaluation_id hidden anchor (OQ-12; T-A.6c.4 closes the threading).
    candidate_id: int | None = None
    pattern_evaluation_id: int | None = None
    # B-7 (Phase 15, migration 0024 / v24) — operator failure-mode attribution.
    # Review-time field; always NULL at entry. Nullable: a winning trade has no
    # failure mode, and an unclassified loss stays NULL. Validated against
    # FAILURE_MODES in __post_init__ (Literal[...] is NOT runtime-enforced).
    failure_mode: str | None = None
    # Tuition-vs-error instrument (migration 0027 / v27). Operator's stated
    # design intent for the entry, ORTHOGONAL to execution quality. Set at entry,
    # correctable at review, backfillable by CLI. NULL = unclassified. Validated
    # against ENTRY_INTENTS in __post_init__ (Literal[...] is NOT runtime-enforced).
    entry_intent: str | None = None

    def __post_init__(self) -> None:
        # B-7 (#11 paired-atomic-landing validator): the failure_mode value, when
        # set, MUST be a member of FAILURE_MODES. Mirrors the migration 0024 CHECK
        # so the model rejects exactly what the schema rejects.
        if self.failure_mode is not None and self.failure_mode not in FAILURE_MODES:
            raise ValueError(
                f"failure_mode must be one of {sorted(FAILURE_MODES)} or None, "
                f"got {self.failure_mode!r}")
        # entry_intent (#11 paired-atomic-landing validator): when set, MUST be a
        # member of ENTRY_INTENTS. Mirrors the migration 0027 CHECK so the model
        # rejects exactly what the schema rejects.
        if self.entry_intent is not None and self.entry_intent not in ENTRY_INTENTS:
            raise ValueError(
                f"entry_intent must be one of {sorted(ENTRY_INTENTS)} or None, "
                f"got {self.entry_intent!r}")


@dataclass(frozen=True)
class Fill:
    """Phase 7 Sub-A T3 — Fill dataclass mirroring the fills schema.

    Migration 0014 created `fills` and migrated existing `exits` rows into it
    (action='exit'). Future entries/trims/stops also write here. The 4-action
    enum is enforced by SQL CHECK; fee/reason/rule_based/manual_entry_confidence
    are nullable.

    Phase 13 T2.SB1 (migration 0020) widening — Theme 3 auto-fill provenance
    per spec §3.4 + §6.4 + plan §A.14 paired-atomic-landing LOCK. Four new
    NULLABLE-or-DEFAULTED fields:
      - ``fill_origin``: CHECK enum (5 values per ``_FILL_ORIGIN_VALUES``);
        defaults ``'operator_typed'`` (matches schema DEFAULT for backfilled
        existing rows per OQ-7 V1).
      - ``schwab_source_value_json``: original auto-populated values when
        Schwab Trader API was the source; preserved through operator edits.
      - ``operator_corrected_value_json``: operator-edited values when an
        auto-populated field was edited before submit.
      - ``auto_fill_audit_at``: ISO timestamp of auto-fill capture.
    """
    fill_id: int | None
    trade_id: int
    fill_datetime: str  # ISO-8601
    action: str  # 'entry'|'trim'|'exit'|'stop'
    quantity: float
    price: float
    reason: str | None = None
    rule_based: int | None = None  # 0|1
    fees: float | None = None
    manual_entry_confidence: str | None = None  # 'high'|'normal'|'low'
    reconciliation_status: str = "unreconciled"
    tos_match_id: str | None = None
    # Phase 13 T2.SB1 (migration 0020) — Theme 3 auto-fill provenance.
    fill_origin: str = "operator_typed"
    schwab_source_value_json: str | None = None
    operator_corrected_value_json: str | None = None
    auto_fill_audit_at: str | None = None

    def __post_init__(self) -> None:
        # Phase 13 v20 paired-atomic-landing validator (per plan §A.14 LOCK +
        # CLAUDE.md "Schema-CHECK + Python-constant + dataclass-validator
        # MUST land in the same task" gotcha).
        if self.fill_origin not in _FILL_ORIGIN_VALUES:
            raise ValueError(
                "fill_origin must be one of "
                f"{_FILL_ORIGIN_VALUES}, got {self.fill_origin!r}"
            )


# Exit dataclass DELETED in Phase 7 Sub-C C.14. Data lives in Fill (migration
# 0014). All consumers migrated to per-module ``_list_all_exitshape_via_fills``
# adapters that wrap ``swing/trades/derived_metrics.py`` (single source of math
# truth). Importing ``Exit`` from this module now correctly raises ImportError;
# regression test in ``tests/data/test_phase7_shim_removal.py``.


# Mirror of migration 0029's cash_movements.kind CHECK
# IN ('deposit','withdraw','interest','dividend','fee').
_CASH_MOVEMENT_KINDS = ("deposit", "withdraw", "interest", "dividend", "fee")


@dataclass(frozen=True)
class CashMovement:
    id: int | None
    date: str
    kind: str  # 'deposit' | 'withdraw' | 'interest' | 'dividend' | 'fee'
    amount: float
    ref: str | None
    note: str | None

    def __post_init__(self) -> None:
        from datetime import date as _date

        if self.kind not in _CASH_MOVEMENT_KINDS:
            raise ValueError(
                f"kind must be one of {_CASH_MOVEMENT_KINDS}; got {self.kind!r}"
            )
        # Mirror the migration-0029 SQL GLOB '[0-9]{4}-[0-9]{2}-[0-9]{2}' AND
        # calendar validity. date.fromisoformat rejects single-digit months,
        # non-digit chars, and out-of-range month/day -- a strict superset of
        # the GLOB, so it NEVER accepts a value the DB CHECK would reject.
        if (
            len(self.date) != 10
            or self.date[4] != "-"
            or self.date[7] != "-"
        ):
            raise ValueError(f"date must be YYYY-MM-DD; got {self.date!r}")
        try:
            _date.fromisoformat(self.date)
        except ValueError as exc:
            raise ValueError(
                f"date must be a valid YYYY-MM-DD; got {self.date!r}"
            ) from exc


@dataclass(frozen=True)
class TradeEvent:
    id: int | None
    trade_id: int
    ts: str
    event_type: str  # 'entry' | 'stop_adjust' | 'note' | 'exit' | 'flag'
    payload_json: str
    rationale: str | None
    notes: str | None = None


@dataclass(frozen=True)
class WatchlistEntry:
    ticker: str
    added_date: str
    last_qualified_date: str
    status: str  # 'watch' | 'skip' | 'near_trigger'
    qualification_count: int
    not_qualified_streak: int
    last_data_asof_date: str
    entry_target: float | None
    initial_stop_target: float | None
    last_close: float | None
    last_pivot: float | None
    last_stop: float | None
    last_adr_pct: float | None
    missing_criteria: str | None
    notes: str | None
    pinned: bool = False
    pin_note: str | None = None
    pinned_at: str | None = None


@dataclass(frozen=True)
class WatchlistArchiveEntry:
    id: int | None
    ticker: str
    added_date: str
    removed_date: str
    reason: str
    qualification_count: int | None
    last_data_asof_date: str | None
    notes: str | None


@dataclass(frozen=True)
class WeatherRun:
    id: int | None
    run_ts: str
    asof_date: str
    ticker: str
    status: str  # 'Bullish' | 'Caution' | 'Bearish'
    close: float
    sma10: float | None
    sma20: float | None
    sma50: float | None
    slope20_5bar: float | None
    slope10_5bar: float | None
    rationale: str | None


@dataclass(frozen=True)
class DailyRecommendation:
    id: int | None
    evaluation_run_id: int
    data_asof_date: str
    action_session_date: str
    ticker: str
    recommendation: str  # 'today_decision' | 'watchlist_watch' | 'watchlist_skip' | 'near_trigger'
    action_text: str | None
    entry_target: float | None
    stop_target: float | None
    shares: int | None
    risk_dollars: float | None
    risk_pct: float | None
    rationale: str | None


@dataclass(frozen=True)
class PipelineRun:
    id: int | None
    started_ts: str
    finished_ts: str | None
    trigger: str  # 'scheduled' | 'manual'
    data_asof_date: str
    action_session_date: str
    state: str  # 'running' | 'complete' | 'failed' | 'blocked' | 'force_cleared'
    lease_token: str
    lease_heartbeat_ts: str | None
    last_step_progress_ts: str | None
    current_step: str | None
    weather_status: str | None
    evaluation_status: str | None
    watchlist_status: str | None
    recommendations_status: str | None
    charts_status: str | None
    export_status: str | None
    rs_universe_version: str | None
    rs_universe_hash: str | None
    finviz_csv_path: str | None
    error_message: str | None
    warnings_json: str | None
    # Tranche C T1: structural FK to the pipeline's own evaluation_runs row.
    # NULL for legacy rows (pre-migration-0006); chart_scope resolver and
    # today_decisions retain heuristic fallbacks for those.
    evaluation_run_id: int | None = None


@dataclass(frozen=True)
class PipelineChartTarget:
    """One row in `pipeline_chart_targets` — Tranche C T1.

    Persists the per-pipeline-run set of chart-target tickers (A+ ∪ near-by-
    proximity watchlist top-N) and per-ticker chart-step outcome. Replaces the
    chart_scope resolver's prior live-watchlist re-derivation (drift mode B)
    and enables the chart-reason split (T5: fetcher_failed vs too_few_bars).
    """
    id: int | None
    pipeline_run_id: int
    ticker: str
    source: str        # 'aplus' | 'open_position' | 'tag_aware_top_n' | 'near_proximity' (legacy)
    chart_status: str  # 'pending' | 'ok' | 'fetcher_failed' | 'too_few_bars'


@dataclass(frozen=True)
class ConfigRevision:
    id: int | None
    ts: str
    payload_json: str
    source: str  # 'cli' | 'web'


@dataclass(frozen=True)
class HypothesisRegistryEntry:
    """One row of `hypothesis_registry` (migration 0008).

    Pre-registered investigation plan v0.1: the four seeded hypotheses,
    target sample sizes, and tripwire thresholds are FROZEN at the
    migration. CLI may flip `status` and record `status_change_reason`;
    everything else is mutated only via a NEW migration with explicit
    version bump (anti-rationalization discipline; brief §3 + §5).

    `preregistered_decision_criteria` (migration 0034) holds the ORIGINAL
    pre-registered text of a row whose `decision_criteria` has since been
    amended under V2.1 §VII.F. NULL is DEFINED as "this row has never been
    amended; its `decision_criteria` IS the pre-registered text" — NOT
    "unknown". Nothing writes it at runtime, which is the point: it survives
    every status transition, unlike `status_change_reason`.
    """
    id: int | None
    name: str
    statement: str
    target_sample_size: int
    decision_criteria: str
    status: str  # 'active' | 'paused' | 'closed-escaped' | 'closed-target-met'
    consecutive_loss_tripwire: int
    absolute_loss_tripwire_pct: float
    created_at: str
    status_changed_at: str | None = None
    status_change_reason: str | None = None
    notes: str | None = None
    preregistered_decision_criteria: str | None = None


@dataclass(frozen=True)
class PipelinePatternClassification:
    """One row of `pipeline_pattern_classifications` (migration 0009).

    NULL semantics — spec §3.2.1:
      - pattern='flag', confidence=0.0–1.0 → detection.
      - pattern='none', confidence=NULL    → evaluated negative.
      - pattern=NULL,   confidence=NULL    → classifier error
        (components_json carries an "error" key).
    """
    id: int | None
    pipeline_run_id: int
    ticker: str
    pattern: str | None        # 'none' | 'flag' | None
    confidence: float | None
    components_json: str
    pivot: float | None
    pole_high: float | None
    flag_low: float | None
    pole_start_date: date | None
    pole_end_date: date | None
    flag_start_date: date | None
    flag_end_date: date | None
    computed_at: str


@dataclass(frozen=True)
class ReviewLog:
    """One row of the review_log table (migration 0013).
    Slim 14 + 7 persisted aggregates per Phase 6 locked decision §2.5."""
    review_id: int | None
    review_type: str  # daily/weekly/monthly/quarterly/circuit_breaker
    period_start: str
    period_end: str
    scheduled_date: str
    completed_date: str | None
    skipped: bool
    duration_minutes: int | None
    n_trades_reviewed: int
    total_mistake_cost_R: float  # noqa: N815
    total_lucky_violation_R: float  # noqa: N815
    primary_lesson: str | None
    next_period_focus: str | None
    created_at: str
    net_R_effective: float | None = None  # noqa: N815
    expectancy_R_effective: float | None = None  # noqa: N815
    win_rate: float | None = None
    avg_win_R: float | None = None  # noqa: N815
    avg_loss_R: float | None = None  # noqa: N815
    profit_factor: float | None = None
    max_drawdown_R: float | None = None  # noqa: N815
    # Phase 12 Sub-bundle C (T-A.2): FK to reconciliation_corrections audit
    # row that supersedes a previously-published review aggregate value
    # (rare; tier-3 operator override path). NULL when no correction has
    # been applied. Per migration 0019.
    superseded_by_correction_id: int | None = None
    # Phase 13 T2.SB1 (migration 0020) — Theme 3 review auto-fill audit per
    # spec §3.4 + §6.3. JSON array of field keys auto-populated at form-
    # render time (vs operator-typed). NULL for pre-Phase-13 rows.
    auto_populated_field_keys_json: str | None = None


@dataclass(frozen=True)
class DailyManagementRecord:
    """One row of daily_management_records (migration 0016 — Phase 8).

    Single-table-with-discriminator: ``record_type`` is either
    ``'daily_snapshot'`` (pipeline-emitted; UPSERT-keyed on
    ``(trade_id, data_asof_session, mfe_mae_precision_level)``) or
    ``'event_log'`` (operator-discretionary). Position-state fields are
    NULLABLE on the schema; the validator enforces presence per
    ``OPERATION_REQUIRED_FIELDS`` for ``snapshot_emit`` (all required) but
    not for ``event_log_emit`` (all optional).

    The 42 fields below mirror spec §3.1 column order: 10 metadata + 14
    position-state + 2 trail-MA stamp/cache + 16 operator-input.
    """
    # Metadata (10):
    management_record_id: int | None
    trade_id: int
    record_type: str  # 'daily_snapshot' | 'event_log'
    review_date: str
    data_asof_session: str
    created_at: str
    mfe_mae_precision_level: str  # 'daily_approximate' | 'intraday_estimated' | 'intraday_exact'
    pipeline_run_id: int | None
    is_superseded: int  # 0|1
    superseded_by_record_id: int | None
    # Position-state (14):
    current_price: float | None
    current_stop: float | None
    current_size: float | None
    current_avg_cost: float | None
    open_R_effective: float | None  # noqa: N815
    open_MFE_R_to_date: float | None  # noqa: N815
    open_MAE_R_to_date: float | None  # noqa: N815
    intraday_high: float | None
    intraday_low: float | None
    position_capital_utilization_pct: float | None
    position_capital_denominator_dollars: float | None
    position_portfolio_heat_contribution_dollars: float | None
    maturity_stage: str | None
    trail_MA_candidate_price: float | None  # noqa: N815
    # Trail-MA per-row stamp + cached eligibility (2):
    trail_MA_period_days: int | None  # noqa: N815
    trail_MA_eligibility_flag: int | None  # noqa: N815  # 0|1
    # Operator-input (16):
    thesis_status: str | None
    prior_stop: float | None
    new_stop: float | None
    linked_trade_event_id: int | None
    stop_changed: int | None  # 0|1
    stop_change_reason: str | None
    volume_behavior: str | None
    relative_strength_status: str | None
    market_regime_change: int | None  # 0|1
    sector_condition_change: int | None  # 0|1
    news_or_event_update: str | None
    action_taken: str | None
    action_reason: str | None
    emotional_state: str | None  # JSON-list TEXT
    rule_violation_suspected: int | None  # 0|1
    management_notes: str | None


@dataclass(frozen=True)
class FinvizApiCall:
    """Audit row for one Finviz Elite API fetch attempt.

    `signature_hash` is None for skipped/error rows; populated only on status='ok'.
    `rate_limit_remaining` is best-effort — Finviz does not document a
    standardized rate-limit header; absent → None.
    """
    call_id: int | None
    ts: str  # ISO 8601, naive datetime per Phase 7 Sub-B convention
    screen_query: str
    status: str  # 'ok' | 'error' | 'skipped_manual_override'
    row_count: int | None
    response_time_ms: int | None
    rate_limit_remaining: int | None
    signature_hash: str | None
    error_message: str | None


# ============================================================================
# Phase 9 — risk_policy / reconciliation / hypothesis_status_history /
# account_equity_snapshots dataclass models.
# ============================================================================


@dataclass(frozen=True)
class RiskPolicy:
    """Versioned snapshot of operator-tunable risk constants (spec §3.1; 34 fields).

    Per spec §3.1 + plan §A.0.1 reconciliation: 34 columns, NOT 28 — the spec's
    "28 columns" subtotal is a brainstorm-phase miscount; the column LIST is the
    binding artifact (Codex R1 Major #2 fix).

    ``__post_init__`` validates beyond what SQL CHECK can enforce (NaN/inf
    rejection on REAL fields per Bundle 2/3 pattern; cross-field drawdown
    enable invariants per spec §3.1 R1 Major #7; sum-to-1.0 process_grade_weight
    cross-field per spec §3.1 R1 Minor #4). This is defense-in-depth on top of
    the schema-level CHECKs in 0017 — the dataclass is the binding artifact for
    service-layer construction.
    """

    # Metadata (7):
    policy_id: int
    effective_from: str
    effective_to: str | None
    is_active: int
    superseded_by_policy_id: int | None
    created_at: str
    policy_notes: str | None

    # Trading-risk (7):
    max_account_risk_per_trade_pct: float
    max_concurrent_positions: int
    max_portfolio_heat_pct: float
    max_sector_concentration_positions: int
    consecutive_losses_pause_threshold: int
    consecutive_losses_pause_action: str
    consecutive_losses_streak_reset: str

    # Drawdown circuit breaker (5; default opt-in disabled per spec §1.4):
    drawdown_circuit_breaker_enabled: int
    drawdown_pause_threshold_R: float | None  # noqa: N815  -- spec column name
    drawdown_pause_action: str | None
    drawdown_size_reduction_pct: float | None
    drawdown_recovery_threshold_R: float | None  # noqa: N815  -- spec column name

    # Capital + sizing (1):
    capital_floor_constant_dollars: float

    # Statistics-methodology (8):
    scratch_epsilon_R: float  # noqa: N815  -- spec column name
    review_lag_threshold_days: int
    low_sample_size_threshold_class_a_n: int
    low_sample_size_threshold_class_b_n: int
    low_sample_size_threshold_class_c_n: int
    low_sample_size_threshold_class_d_n: int
    global_confidence_floor_n: int
    bootstrap_resample_count: int

    # Process-grade weights (3; sum to 1.0):
    process_grade_weight_entry: float
    process_grade_weight_management: float
    process_grade_weight_exit: float

    # MFE/MAE + trail-MA (3):
    mfe_mae_default_precision_level: str
    trail_MA_period_days: int  # noqa: N815  -- spec column name
    trail_MA_post_2R_period_days: int | None  # noqa: N815  -- spec column name

    _DRAWDOWN_ACTIONS = ("halt_new_entries", "reduce_size")
    _MFE_PRECISION = ("daily_approximate", "intraday_estimated", "intraday_exact")
    _CONSEC_PAUSE = ("review_required",)
    _CONSEC_RESET = ("review_completed",)

    def __post_init__(self) -> None:
        import math

        # NaN / inf rejection on every REAL field that's bound non-None.
        _real_fields = (
            ("max_account_risk_per_trade_pct", self.max_account_risk_per_trade_pct),
            ("max_portfolio_heat_pct", self.max_portfolio_heat_pct),
            ("drawdown_pause_threshold_R", self.drawdown_pause_threshold_R),
            ("drawdown_size_reduction_pct", self.drawdown_size_reduction_pct),
            ("drawdown_recovery_threshold_R", self.drawdown_recovery_threshold_R),
            ("capital_floor_constant_dollars", self.capital_floor_constant_dollars),
            ("scratch_epsilon_R", self.scratch_epsilon_R),
            ("process_grade_weight_entry", self.process_grade_weight_entry),
            ("process_grade_weight_management", self.process_grade_weight_management),
            ("process_grade_weight_exit", self.process_grade_weight_exit),
        )
        for name, value in _real_fields:
            if value is None:
                continue
            if not math.isfinite(value):
                raise ValueError(
                    f"{name} not finite (NaN/inf rejected); got {value!r}"
                )

        # Range checks (mirror SQL CHECKs but with clearer error messages).
        if self.max_account_risk_per_trade_pct <= 0:
            raise ValueError(
                "max_account_risk_per_trade_pct must be > 0; got "
                f"{self.max_account_risk_per_trade_pct}"
            )
        if self.max_concurrent_positions <= 0:
            raise ValueError(
                f"max_concurrent_positions must be > 0; got "
                f"{self.max_concurrent_positions}"
            )
        if self.max_portfolio_heat_pct <= 0:
            raise ValueError(
                f"max_portfolio_heat_pct must be > 0; got "
                f"{self.max_portfolio_heat_pct}"
            )
        if self.max_sector_concentration_positions <= 0:
            raise ValueError(
                "max_sector_concentration_positions must be > 0; got "
                f"{self.max_sector_concentration_positions}"
            )
        if self.consecutive_losses_pause_threshold <= 0:
            raise ValueError(
                "consecutive_losses_pause_threshold must be > 0; got "
                f"{self.consecutive_losses_pause_threshold}"
            )
        if self.capital_floor_constant_dollars <= 0:
            raise ValueError(
                "capital_floor_constant_dollars must be > 0; got "
                f"{self.capital_floor_constant_dollars}"
            )
        if self.scratch_epsilon_R <= 0:
            raise ValueError(
                f"scratch_epsilon_R must be > 0; got {self.scratch_epsilon_R}"
            )
        if self.review_lag_threshold_days <= 0:
            raise ValueError(
                "review_lag_threshold_days must be > 0; got "
                f"{self.review_lag_threshold_days}"
            )
        for fname, fval in (
            ("low_sample_size_threshold_class_a_n", self.low_sample_size_threshold_class_a_n),
            ("low_sample_size_threshold_class_b_n", self.low_sample_size_threshold_class_b_n),
            ("low_sample_size_threshold_class_c_n", self.low_sample_size_threshold_class_c_n),
            ("low_sample_size_threshold_class_d_n", self.low_sample_size_threshold_class_d_n),
            ("global_confidence_floor_n", self.global_confidence_floor_n),
            ("bootstrap_resample_count", self.bootstrap_resample_count),
            ("trail_MA_period_days", self.trail_MA_period_days),
        ):
            if fval <= 0:
                raise ValueError(f"{fname} must be > 0; got {fval}")
        if (
            self.trail_MA_post_2R_period_days is not None
            and self.trail_MA_post_2R_period_days <= 0
        ):
            raise ValueError(
                "trail_MA_post_2R_period_days must be > 0 or None; got "
                f"{self.trail_MA_post_2R_period_days}"
            )

        # Enum validation.
        if self.consecutive_losses_pause_action not in self._CONSEC_PAUSE:
            raise ValueError(
                f"consecutive_losses_pause_action must be in {self._CONSEC_PAUSE}; "
                f"got {self.consecutive_losses_pause_action!r}"
            )
        if self.consecutive_losses_streak_reset not in self._CONSEC_RESET:
            raise ValueError(
                f"consecutive_losses_streak_reset must be in {self._CONSEC_RESET}; "
                f"got {self.consecutive_losses_streak_reset!r}"
            )
        if self.mfe_mae_default_precision_level not in self._MFE_PRECISION:
            raise ValueError(
                "mfe_mae_default_precision_level must be in "
                f"{self._MFE_PRECISION}; got "
                f"{self.mfe_mae_default_precision_level!r}"
            )

        # Process-grade weights: each in (0, 1) AND sum to 1.0 ±1e-9.
        for fname, fval in (
            ("process_grade_weight_entry", self.process_grade_weight_entry),
            ("process_grade_weight_management", self.process_grade_weight_management),
            ("process_grade_weight_exit", self.process_grade_weight_exit),
        ):
            if not (0.0 < fval < 1.0):
                raise ValueError(f"{fname} must be in (0, 1); got {fval}")
        weight_sum = (
            self.process_grade_weight_entry
            + self.process_grade_weight_management
            + self.process_grade_weight_exit
        )
        if abs(weight_sum - 1.0) >= 1e-9:
            raise ValueError(
                "process_grade_weight_{entry,management,exit} must sum to 1.0 "
                f"(±1e-9); got {weight_sum} from "
                f"({self.process_grade_weight_entry}, "
                f"{self.process_grade_weight_management}, "
                f"{self.process_grade_weight_exit})"
            )

        # Drawdown sign convention (Phase 10 §2 + spec §3.1 R1 Major #7).
        if (
            self.drawdown_pause_threshold_R is not None
            and self.drawdown_pause_threshold_R >= 0
        ):
            raise ValueError(
                "drawdown_pause_threshold_R must be < 0 or None (Phase 10 sign "
                f"convention); got {self.drawdown_pause_threshold_R}"
            )
        if (
            self.drawdown_recovery_threshold_R is not None
            and self.drawdown_recovery_threshold_R >= 0
        ):
            raise ValueError(
                "drawdown_recovery_threshold_R must be < 0 or None (Phase 10 sign "
                f"convention); got {self.drawdown_recovery_threshold_R}"
            )
        if self.drawdown_pause_action is not None and (
            self.drawdown_pause_action not in self._DRAWDOWN_ACTIONS
        ):
            raise ValueError(
                f"drawdown_pause_action must be in {self._DRAWDOWN_ACTIONS} or "
                f"None; got {self.drawdown_pause_action!r}"
            )
        if self.drawdown_size_reduction_pct is not None and not (
            0.0 < self.drawdown_size_reduction_pct <= 1.0
        ):
            raise ValueError(
                "drawdown_size_reduction_pct must be in (0, 1] or None; got "
                f"{self.drawdown_size_reduction_pct}"
            )

        # Cross-field: when drawdown_circuit_breaker_enabled, all conditional
        # fields must be set (spec §3.1 enforce-when-enabled validator path).
        if self.drawdown_circuit_breaker_enabled == 1:
            missing = []
            if self.drawdown_pause_threshold_R is None:
                missing.append("drawdown_pause_threshold_R")
            if self.drawdown_pause_action is None:
                missing.append("drawdown_pause_action")
            if self.drawdown_recovery_threshold_R is None:
                missing.append("drawdown_recovery_threshold_R")
            if missing:
                raise ValueError(
                    "drawdown_circuit_breaker_enabled=1 requires non-null "
                    f"fields: {missing}"
                )
            if (
                self.drawdown_pause_action == "reduce_size"
                and self.drawdown_size_reduction_pct is None
            ):
                raise ValueError(
                    "drawdown_size_reduction_pct is required when "
                    "drawdown_pause_action='reduce_size'"
                )

    def field_copy_excluding_pk_and_timeline(self) -> dict:
        """Return a dict of all non-PK / non-timeline fields for a copy-with-overrides
        successor INSERT during supersession.

        Excludes: ``policy_id`` (auto-assigned by INSERT), ``effective_from``
        (set by service to ``now_ms``), ``effective_to`` (NULL on successor),
        ``is_active`` (1 on successor), ``superseded_by_policy_id`` (NULL on
        successor; set in step 5 of the 6-step supersession sequence per
        spec §4.1), ``created_at`` (set by service to ``now_ms``).

        Used by ``swing/trades/risk_policy.py:supersede_active_policy`` to
        copy predecessor field values then apply the operator's
        ``field_updates`` overlay.
        """
        excluded = {
            "policy_id",
            "effective_from",
            "effective_to",
            "is_active",
            "superseded_by_policy_id",
            "created_at",
        }
        return {
            f: getattr(self, f)
            for f in (
                # All 28 non-PK / non-timeline fields preserved on copy.
                "policy_notes",
                "max_account_risk_per_trade_pct",
                "max_concurrent_positions",
                "max_portfolio_heat_pct",
                "max_sector_concentration_positions",
                "consecutive_losses_pause_threshold",
                "consecutive_losses_pause_action",
                "consecutive_losses_streak_reset",
                "drawdown_circuit_breaker_enabled",
                "drawdown_pause_threshold_R",
                "drawdown_pause_action",
                "drawdown_size_reduction_pct",
                "drawdown_recovery_threshold_R",
                "capital_floor_constant_dollars",
                "scratch_epsilon_R",
                "review_lag_threshold_days",
                "low_sample_size_threshold_class_a_n",
                "low_sample_size_threshold_class_b_n",
                "low_sample_size_threshold_class_c_n",
                "low_sample_size_threshold_class_d_n",
                "global_confidence_floor_n",
                "bootstrap_resample_count",
                "process_grade_weight_entry",
                "process_grade_weight_management",
                "process_grade_weight_exit",
                "mfe_mae_default_precision_level",
                "trail_MA_period_days",
                "trail_MA_post_2R_period_days",
            )
            if f not in excluded  # safety: keep the excluded list authoritative
        }


# ============================================================================
# Phase 9 Sub-bundle B — reconciliation_runs + reconciliation_discrepancies
# ============================================================================
#
# Spec §3.2 / §3.3 / §3.3.1 / §3.3.2 / §3.3.3 + plan §B file map (T-B.1).
# Migration 0017 landed both tables (19 cols + 19 cols per LIST; plan-text
# "17 + 18" subtotals are stale brainstorm miscounts — Codex R1 Major #2
# precedent from Sub-bundle A's risk_policy 28-vs-34 reconciliation).
#
# Both dataclasses are frozen and carry ``__post_init__`` validators that
# defend beyond schema-level CHECKs (NaN/inf rejection on REAL fields, enum
# validation on TEXT fields, cross-field invariants like
# ``finished_ts >= started_ts`` and resolution-vs-resolved_at consistency).
# This is defense-in-depth on top of migration 0017's SQL CHECK constraints.


_RECONCILIATION_SOURCES = ("tos_csv", "schwab_api", "manual", "system_audit")
_RECONCILIATION_STATES = ("running", "completed", "failed")

_DISCREPANCY_TYPES = (
    "close_price_mismatch",
    "stop_mismatch",
    "position_qty_mismatch",
    "cash_movement_mismatch",
    "sector_tamper",
    "snapshot_mismatch",
    "unmatched_open_fill",
    "unmatched_close_fill",
    "entry_price_mismatch",
    "equity_delta",
    # Phase 18 Arc 18-H.6 — mirrors migration 0031's discrepancy_type CHECK
    # (a broker holding with no journal trade). The dataclass validator at
    # ReconciliationDiscrepancy.__post_init__ reads this tuple so reads of
    # the new rows never raise.
    "untracked_broker_position",
    # Item-5 A-4 — mirrors migration 0035's discrepancy_type CHECK (the 20-A
    # A-5 fills<->trades entry-VWAP invariant, promoted off its
    # `entry_price_mismatch` + `internal_consistency` discriminator
    # approximation). This tuple is read by
    # ReconciliationDiscrepancy.__post_init__, so omitting it would make every
    # READ of a new-typed row raise -- not just the writes.
    "fills_trades_price_divergence",
)
_RESOLUTION_VALUES = (
    "journal_corrected",
    "source_treated_canonical",
    "manual_override",
    "unresolved",
    "acknowledged_immaterial",
    # Phase 12 Sub-bundle C T-A.5 — widened to match migration 0019 SQL CHECK
    # (4 new resolutions for the tier-1 auto-correct + tier-2 ambiguity +
    # tier-3 operator-override lifecycle; spec §3.3 + plan §B.2 step-3 gap
    # closure surfaced during T-A.5 row-deserializer wiring).
    "auto_corrected_from_schwab",
    "pending_ambiguity_resolution",
    "operator_resolved_ambiguity",
    "operator_overridden",
)


@dataclass(frozen=True)
class ReconciliationRun:
    """One reconciliation pass — TOS CSV or future Schwab API or ad-hoc audit.

    Spec §3.2 (19 fields per migration 0017 LIST; plan-text "17 cols" subtotal
    is a stale brainstorm miscount). Lifecycle ``running`` → ``completed`` |
    ``failed`` (state column). Failure path PRESERVES the row + UPDATEs
    ``state='failed'`` per spec §3.3.3 + plan §A.2.1 (Codex R1 Major #1 in
    writing-plans).
    """

    run_id: int | None  # None pre-INSERT; set by lastrowid after insert_run
    source: str
    source_artifact_path: str | None
    source_artifact_sha256: str | None
    period_start: str | None
    period_end: str | None
    started_ts: str
    finished_ts: str | None
    state: str
    account_equity_journal_dollars: float | None
    account_equity_source_dollars: float | None
    equity_delta_dollars: float | None
    trades_reconciled_count: int | None
    fills_reconciled_count: int | None
    discrepancies_count: int | None
    unresolved_discrepancies_count: int | None
    summary_json: str | None
    error_message: str | None
    notes: str | None
    # Codex R1 Major #5 — schwab_api_call_id ALTER added by migration 0018
    # (FK ON DELETE SET NULL → schwab_api_calls.call_id). Bundle B+
    # `run_tos_reconciliation` writes via the new Schwab transactions
    # endpoint will populate this; tos_csv runs leave NULL. Field ordered
    # LAST (Phase 9 §H.4 positional-instantiation preservation precedent).
    schwab_api_call_id: int | None = None

    def __post_init__(self) -> None:
        import math

        if self.source not in _RECONCILIATION_SOURCES:
            raise ValueError(
                f"source must be one of {_RECONCILIATION_SOURCES}; "
                f"got {self.source!r}"
            )
        if self.state not in _RECONCILIATION_STATES:
            raise ValueError(
                f"state must be one of {_RECONCILIATION_STATES}; "
                f"got {self.state!r}"
            )

        # NaN/inf rejection on REAL fields (Bundle 2/3 pattern; spec
        # §3.2 numeric defense-in-depth on top of SQL).
        for fname, fval in (
            ("account_equity_journal_dollars", self.account_equity_journal_dollars),
            ("account_equity_source_dollars", self.account_equity_source_dollars),
            ("equity_delta_dollars", self.equity_delta_dollars),
        ):
            if fval is not None and (math.isnan(fval) or math.isinf(fval)):
                raise ValueError(f"{fname} must be finite; got {fval}")

        # Counts must be non-negative when present.
        for fname, fval in (
            ("trades_reconciled_count", self.trades_reconciled_count),
            ("fills_reconciled_count", self.fills_reconciled_count),
            ("discrepancies_count", self.discrepancies_count),
            ("unresolved_discrepancies_count", self.unresolved_discrepancies_count),
        ):
            if fval is not None and fval < 0:
                raise ValueError(f"{fname} must be >= 0 or None; got {fval}")

        # Cross-field: when both timestamps present, finished_ts >= started_ts
        # (TEXT lexicographic ordering preserves chronology under naive-UTC
        # millisecond-precision per Phase 9 spec §9.3 + §3.1.3 R3 Major #1).
        if (
            self.finished_ts is not None
            and self.finished_ts < self.started_ts
        ):
            raise ValueError(
                f"finished_ts ({self.finished_ts!r}) must be >= "
                f"started_ts ({self.started_ts!r})"
            )

        # Cross-field: state == 'running' implies finished_ts IS NULL.
        if self.state == "running" and self.finished_ts is not None:
            raise ValueError(
                "state='running' requires finished_ts is NULL; got "
                f"finished_ts={self.finished_ts!r}"
            )
        # Cross-field: state in ('completed','failed') implies finished_ts NOT NULL.
        if (
            self.state in ("completed", "failed")
            and self.finished_ts is None
        ):
            raise ValueError(
                f"state={self.state!r} requires finished_ts set; got NULL"
            )
        # Cross-field: state='failed' should have error_message (defensible UX,
        # not strictly required by spec §3.2 which marks error_message
        # nullable; we enforce at the dataclass for run-row construction
        # symmetry. The service layer always populates error_message on the
        # failure-UPDATE path per plan §A.2 step 9).
        if self.state == "failed" and not self.error_message:
            raise ValueError(
                "state='failed' requires non-empty error_message"
            )

        # Codex R1 Major #5 — schwab_api_call_id validator (None or
        # positive int). FK is enforced at SQL layer; this catches
        # construction-time slip (zero / negative / wrong type).
        if self.schwab_api_call_id is not None and (
            isinstance(self.schwab_api_call_id, bool)
            or not isinstance(self.schwab_api_call_id, int)
            or self.schwab_api_call_id <= 0
        ):
            raise ValueError(
                "schwab_api_call_id must be None or positive int, "
                f"got {self.schwab_api_call_id!r}"
            )


@dataclass(frozen=True)
class ReconciliationDiscrepancy:
    """One reconciliation discrepancy — emitted by reconcile_tos via the seam.

    Spec §3.3 (19 fields per migration 0017 LIST; plan-text "18 cols" subtotal
    is a stale brainstorm miscount). Emitted inside the same transaction as
    the parent ``reconciliation_runs`` row per spec §3.3.3 single-transaction
    contract.

    Resolution lifecycle: starts at ``'unresolved'`` with resolved_at /
    resolved_by NULL; operator dispositions move resolution off
    ``'unresolved'`` and SET resolved_at + resolved_by. ``resolution_reason``
    is required at the app-layer when resolution is one of
    {journal_corrected, source_treated_canonical, manual_override} per
    spec §3.3.
    """

    discrepancy_id: int | None  # None pre-INSERT
    run_id: int
    discrepancy_type: str
    trade_id: int | None
    fill_id: int | None
    cash_movement_id: int | None
    linked_daily_management_record_id: int | None
    ticker: str | None
    field_name: str
    expected_value_json: str | None
    actual_value_json: str | None
    delta_text: str | None
    material_to_review: int
    resolution: str
    resolution_reason: str | None
    resolved_at: str | None
    resolved_by: str | None
    mistake_tag_assigned: str | None
    created_at: str
    # Phase 12 Sub-bundle C (T-A.2): ambiguity classification for tier-2
    # operator-resolution path. NULL when discrepancy is unambiguous (auto-
    # correct path) or when ambiguity_kind has not yet been classified. The
    # SQL layer enforces the 7-value CHECK enum + cross-column resolution-
    # vs-ambiguity_kind pinning (migration 0019 lines 125-148).
    ambiguity_kind: str | None = None

    def __post_init__(self) -> None:
        import json

        if self.discrepancy_type not in _DISCREPANCY_TYPES:
            raise ValueError(
                f"discrepancy_type must be one of {_DISCREPANCY_TYPES}; "
                f"got {self.discrepancy_type!r}"
            )
        if self.resolution not in _RESOLUTION_VALUES:
            raise ValueError(
                f"resolution must be one of {_RESOLUTION_VALUES}; "
                f"got {self.resolution!r}"
            )
        if self.material_to_review not in (0, 1):
            raise ValueError(
                f"material_to_review must be 0 or 1; got {self.material_to_review}"
            )
        if not self.field_name:
            raise ValueError("field_name must be non-empty")

        # JSON well-formedness on the two payload fields. Per-type SHAPE
        # validation is enforced at the emitter call site (writing-plans
        # T-B.6 codifies the MATERIAL_BY_TYPE + shape contracts); the
        # dataclass enforces "must parse as STRICT JSON" so a stored row
        # is never structurally malformed AND no non-standard JSON
        # constants (NaN / Infinity / -Infinity) slip through. Python's
        # default ``json.loads`` accepts these despite RFC 7159 banning
        # them; the parse_constant callback rejects them explicitly
        # (Codex R1 M#3 fix).
        def _reject_non_standard_constant(token: str) -> None:
            raise ValueError(
                f"non-standard JSON constant {token!r} rejected"
            )
        for fname, fval in (
            ("expected_value_json", self.expected_value_json),
            ("actual_value_json", self.actual_value_json),
        ):
            if fval is not None:
                try:
                    json.loads(
                        fval, parse_constant=_reject_non_standard_constant,
                    )
                except (ValueError, TypeError) as e:
                    raise ValueError(
                        f"{fname} must be valid JSON or None; got {fval!r} "
                        f"({e})"
                    ) from None

        # Resolution-lifecycle invariants.
        # Phase 12 Sub-bundle C T-A.5 — `pending_ambiguity_resolution` is the
        # "awaiting operator decision" intermediate state (tier-2 ambiguity
        # surfaced by the classifier; resolved_at + resolved_by stay NULL
        # until the operator dispositions via the CLI). Treat it as
        # unresolved-shaped for the resolved_at/resolved_by symmetry check.
        if self.resolution in ("unresolved", "pending_ambiguity_resolution"):
            # When pending/unresolved, resolved_at + resolved_by typically
            # NULL.  We don't strictly enforce NULL (operator could correct
            # mid-workflow) but we DO reject non-null resolved_at without
            # resolved_by or vice versa (asymmetry is a sign of bug).
            if (self.resolved_at is None) != (self.resolved_by is None):
                raise ValueError(
                    "resolved_at and resolved_by must both be NULL or both "
                    f"set; got resolved_at={self.resolved_at!r}, "
                    f"resolved_by={self.resolved_by!r}"
                )
        else:
            # Resolved-off-unresolved: BOTH resolved_at + resolved_by must
            # be populated.
            if self.resolved_at is None:
                raise ValueError(
                    f"resolution={self.resolution!r} requires resolved_at set"
                )
            if self.resolved_by is None:
                raise ValueError(
                    f"resolution={self.resolution!r} requires resolved_by set"
                )
            # resolution_reason required for these three (spec §3.3
            # nullability rule; acknowledged_immaterial is the explicit
            # opt-out where reason is allowed to be NULL but the operator's
            # acknowledgment IS the reason).
            if (
                self.resolution
                in ("journal_corrected", "source_treated_canonical", "manual_override")
                and not self.resolution_reason
            ):
                raise ValueError(
                    f"resolution={self.resolution!r} requires non-empty "
                    "resolution_reason"
                )


@dataclass(frozen=True)
class ReconciliationCorrection:
    """Phase 12 Sub-bundle C audit row for tier-1/tier-2/tier-3 corrections.

    Mirrors migration 0019 ``reconciliation_corrections`` table verbatim
    (20 columns; spec §3.1 header miscounts as 19 — T-A.1 LOCKED 20, banked
    as V2.1 §VII.F amendment candidate §I.16). Emitted by the auto-correct
    service when reconciliation classifies a discrepancy as tier-1 (auto-
    apply), tier-2 (operator-resolved ambiguity), or tier-3 (operator
    override of a prior tier-1 correction).

    Schema-layer enforcement (migration 0019; what the SQL CHECKs actually
    cover):
      - Per-column CHECK enums: ``correction_action`` (3-value:
        ``auto_applied`` | ``operator_resolved_ambiguity`` |
        ``operator_overridden``); ``affected_table`` (4-value: ``fills`` |
        ``trades`` | ``cash_movements`` | ``account_equity_snapshots``);
        ``applied_by`` (2-value: ``auto`` | ``operator``).
      - FK relationships: ``discrepancy_id`` -> reconciliation_discrepancies;
        ``reconciliation_run_id`` -> reconciliation_runs;
        ``superseded_by_correction_id`` -> reconciliation_corrections (self);
        ``risk_policy_id_at_correction`` -> risk_policy;
        ``schwab_api_call_id`` -> schwab_api_calls.
      - NOT NULL constraints on identity + identification columns
        (``discrepancy_id``, ``correction_action``, ``affected_table``,
        ``affected_row_id``, ``field_name``, ``pre_correction_value_json``,
        ``applied_value_json``, ``applied_at``, ``applied_by``,
        ``reconciliation_run_id``).

    Schema-layer NON-enforcement (Codex R1 Major #4 docstring correction):
      The migration intentionally does NOT add cross-column CHECK
      constraints binding ``correction_action`` to the population of other
      columns. The audit table will accept lifecycle-contradictory rows at
      the SQL layer, including but not limited to:
        - ``correction_action='auto_applied'`` paired with
          ``applied_by='operator'`` (a tier-1 auto-correction not authored
          by the operator);
        - ``correction_action='operator_overridden'`` paired with
          ``operator_truth_value_json IS NULL`` (an override carrying no
          operator-supplied truth payload);
        - ``correction_action='operator_resolved_ambiguity'`` paired with
          ``correction_choice IS NULL`` (an ambiguity resolution recording
          no choice).

      These lifecycle invariants WILL be validated at the auto-correct
      service layer in Sub-sub-bundle C.C (the next sub-bundle in the
      plan §D task sequence after C.A foundation + C.B classifier).
      Schema-layer CHECKs were kept minimal at C.A per dispatch-brief
      §0.6 lesson #3 (plan-author schema additions during the
      executing-plans cycle are escalation territory).

    Forward-binding for C.C dispatch: the auto-correct service MUST
    validate lifecycle invariants at INSERT time BEFORE calling
    ``insert_correction(...)`` in
    ``swing.data.repos.reconciliation_corrections``. Discriminating
    tests at C.C MUST cover each lifecycle invariant explicitly (one
    discriminating regression test per contradictory-pair surfaced
    above, plus any additional invariants C.C identifies during spec
    review).

    Field order matches the migration 0019 CREATE TABLE column ordering so
    that ``cursor.execute("SELECT * FROM reconciliation_corrections")`` rows
    can be wrapped positionally via ``ReconciliationCorrection(*row)`` if
    needed (project convention prefers explicit column lists; this is a
    defense-in-depth alignment).
    """

    correction_id: int
    discrepancy_id: int
    # 'auto_applied' | 'operator_resolved_ambiguity' | 'operator_overridden'
    correction_action: str
    correction_choice: str | None
    # 'fills' | 'trades' | 'cash_movements' | 'account_equity_snapshots'
    affected_table: str
    affected_row_id: int
    field_name: str
    pre_correction_value_json: str
    source_canonical_value_json: str | None
    applied_value_json: str
    operator_truth_value_json: str | None
    applied_at: str  # ISO YYYY-MM-DDTHH:MM:SS.SSS naive-UTC
    applied_by: str  # 'auto' | 'operator'
    correction_set_id: int | None
    superseded_by_correction_id: int | None
    risk_policy_id_at_correction: int | None
    schwab_api_call_id: int | None
    reconciliation_run_id: int
    correction_reason: str | None
    notes: str | None


# ===========================================================================
# Phase 9 Sub-bundle C — hypothesis_status_history + account_equity_snapshots.
# Per plan §B file map (T-C.2 + T-C.3) + spec §3.4 / §3.5.
#
# Both dataclasses are frozen and carry ``__post_init__`` validators that
# defend beyond schema-level CHECKs (per plan §I item #7 + Bundle 2/3 +
# Bundle A/B precedent):
#
#   - enum validation on TEXT fields
#   - NaN/inf rejection on REAL fields
#   - cross-field invariants (effective_to >= effective_from when both set)
#
# Defense-in-depth on top of migration 0017's SQL CHECK constraints.
# ===========================================================================


_AES_SOURCES = ("manual", "tos_csv", "schwab_api")

# Mirror of migration 0029's account_equity_snapshots.basis CHECK.
_AES_BASES = ("net_liq", "cash")

# Mirror of `hypothesis_registry.status` enum + migration 0017 CHECK.
_HYPOTHESIS_STATUSES = (
    "active",
    "paused",
    "closed-escaped",
    "closed-target-met",
)


@dataclass(frozen=True)
class AccountEquitySnapshot:
    """One operator-recorded account net-liquidation snapshot.

    Spec §3.5 (8 columns). UPSERT semantics keyed on ``(snapshot_date,
    source)`` via SELECT-then-UPDATE-or-INSERT in the repo (NOT
    ``INSERT OR REPLACE`` per CLAUDE.md SQLite REPLACE gotcha — PK must be
    preserved across re-record so any future FK referrers stay intact).
    """

    snapshot_id: int | None  # None pre-INSERT
    snapshot_date: str  # ISO date YYYY-MM-DD
    equity_dollars: float
    source: str
    source_artifact_path: str | None
    recorded_at: str  # ISO datetime, naive-UTC, ms-precision
    recorded_by: str
    notes: str | None
    # Phase 16 Arc 4: net_liq/cash discriminator (migration 0029). Default
    # 'net_liq' so positional construction at existing call sites stays valid;
    # new domain writers stamp it explicitly.
    basis: str = "net_liq"

    def __post_init__(self) -> None:
        import math

        if self.basis not in _AES_BASES:
            raise ValueError(
                f"basis must be one of {_AES_BASES}; got {self.basis!r}"
            )
        if self.source not in _AES_SOURCES:
            raise ValueError(
                f"source must be one of {_AES_SOURCES}; got {self.source!r}"
            )
        if math.isnan(self.equity_dollars) or math.isinf(self.equity_dollars):
            raise ValueError(
                f"equity_dollars must be finite; got {self.equity_dollars}"
            )
        if self.equity_dollars <= 0:
            raise ValueError(
                f"equity_dollars must be > 0 (matches SQL CHECK); "
                f"got {self.equity_dollars}"
            )
        if not self.recorded_by or not self.recorded_by.strip():
            raise ValueError("recorded_by must be a non-empty identifier")
        # snapshot_date format: YYYY-MM-DD (loose check; the SQL column is
        # TEXT NOT NULL with no format CHECK, so the dataclass enforces the
        # operator-meaningful shape).
        if (
            len(self.snapshot_date) != 10
            or self.snapshot_date[4] != "-"
            or self.snapshot_date[7] != "-"
        ):
            raise ValueError(
                f"snapshot_date must be YYYY-MM-DD; got {self.snapshot_date!r}"
            )


@dataclass(frozen=True)
class HypothesisStatusHistory:
    """One row of the append-only hypothesis_status_history audit trail.

    Spec §3.4 (7 columns). Append-only via service helper
    ``swing/trades/hypothesis.py:update_hypothesis_status_with_audit`` which
    closes the prior open-interval row (``effective_to = now_ms``) then
    INSERTs the new row in a single transaction.

    Invariants:

      - ``effective_to >= effective_from`` when both non-NULL (chronology).
      - Open intervals have ``effective_to IS NULL`` (partial-unique index
        enforces ONE such row per hypothesis at SQL level; the dataclass
        does NOT re-derive that — it's row-grain validation only).
    """

    history_id: int | None  # None pre-INSERT
    hypothesis_id: int
    status: str
    effective_from: str  # ISO datetime, ms-precision
    effective_to: str | None  # ISO datetime, ms-precision; NULL = open
    change_reason: str | None
    recorded_at: str  # ISO datetime, ms-precision

    def __post_init__(self) -> None:
        if self.status not in _HYPOTHESIS_STATUSES:
            raise ValueError(
                f"status must be one of {_HYPOTHESIS_STATUSES}; "
                f"got {self.status!r}"
            )
        if (
            self.effective_to is not None
            and self.effective_to < self.effective_from
        ):
            raise ValueError(
                f"effective_to ({self.effective_to!r}) must be >= "
                f"effective_from ({self.effective_from!r}) "
                "(TEXT lexicographic ordering preserves chronology under "
                "naive-UTC millisecond-precision per spec §9.3)"
            )


# ============================================================================
# Phase 11 — Schwab API integration audit row (migration 0018).
# ============================================================================


_SCHWAB_VALID_ENDPOINTS = frozenset({
    "oauth.code_exchange", "oauth.refresh", "oauth.revoke",
    "accounts.linked", "accounts.details",
    "accounts.orders.list", "accounts.transactions.list",
    "marketdata.quotes", "marketdata.pricehistory",
})

_SCHWAB_VALID_STATUSES = frozenset({
    "in_flight", "success", "error",
    "auth_failed", "rate_limited", "concurrent_refresh",
})

# Phase 13 hotfix (2026-05-20 post-T3.SB2 merge): mirrors
# ``audit_service._SCHWAB_API_SURFACE_VALUES`` + the v20 schema CHECK on
# ``schwab_api_calls.surface``. Module-level for ruff N806 compliance.
# V2 candidate: hoist into a shared schema-constants module so
# ``audit_service.py`` imports from here (avoids the current duplication
# between models.py and audit_service.py).
_SCHWAB_API_SURFACE_VALUES = (
    "pipeline", "cli", "trade_entry", "trade_exit",
)

_SCHWAB_SIGNATURE_HASH_RE = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class SchwabApiCall:
    """Audit row for one Schwab API call (migration 0018, plan §H.7).

    Captures the per-call observability surface required by spec §3 and the
    operator's dashboard / CLI surfaces. Validators are defense-in-depth on
    top of the SQL CHECK constraints in 0018 — the dataclass is the binding
    artifact for service-layer construction at T-A.9.

    ``signature_hash`` is None for in-flight / error rows; populated on
    completed-payload rows as a 64-char lowercase hex SHA-256 digest of the
    relevant response body slice (drift-detection consumer per Finviz
    precedent).

    ``http_status`` is None for never-reached cases (auth_failed before
    request, concurrent_refresh aborted, etc.); 100-599 inclusive when set
    per RFC 9110 status-code range.

    ``rate_limit_remaining`` is best-effort (None when Schwab does not
    include the header or response is unparseable); no constraint per plan
    §H.7.

    Caller-controlled tx discipline lives in the repo layer
    (``swing/data/repos/schwab_api_calls.py``); the service layer at T-A.9
    will own BEGIN IMMEDIATE / COMMIT / ROLLBACK.
    """

    call_id: int | None  # None pre-INSERT.
    ts: str  # ISO 8601, naive datetime per Finviz / Phase 9 convention.
    endpoint: str
    http_status: int | None
    response_time_ms: int | None
    rate_limit_remaining: int | None
    signature_hash: str | None
    status: str
    error_message: str | None
    linked_snapshot_id: int | None
    linked_reconciliation_run_id: int | None
    pipeline_run_id: int | None
    surface: str
    environment: str
    # Phase 12 Sub-bundle C (T-A.2): nullable FK to reconciliation_corrections
    # audit row when this Schwab API call sourced the canonical value for a
    # tier-1/tier-2/tier-3 correction. NULL for calls that did not produce a
    # correction (most calls). Per migration 0019.
    linked_correction_id: int | None = None

    def __post_init__(self) -> None:
        if self.endpoint not in _SCHWAB_VALID_ENDPOINTS:
            raise ValueError(
                f"endpoint must be in {sorted(_SCHWAB_VALID_ENDPOINTS)}, "
                f"got {self.endpoint!r}"
            )
        if self.status not in _SCHWAB_VALID_STATUSES:
            raise ValueError(
                f"status must be in {sorted(_SCHWAB_VALID_STATUSES)}, "
                f"got {self.status!r}"
            )
        # Phase 13 hotfix (2026-05-20 post-T3.SB2 merge): widened to mirror
        # module-level ``_SCHWAB_API_SURFACE_VALUES`` + the v20 schema CHECK
        # widening at T-A.1.1 ('trade_entry'/'trade_exit' for T3.SB1+T3.SB2
        # auto-fill paths). Defensive — ``SchwabApiCallRecord`` has no callers
        # in ``swing/`` source today, so this validator is dead-code drift
        # defense rather than an active blocker.
        if self.surface not in _SCHWAB_API_SURFACE_VALUES:
            raise ValueError(
                f"surface must be one of {_SCHWAB_API_SURFACE_VALUES}, "
                f"got {self.surface!r}"
            )
        if self.environment not in ("sandbox", "production"):
            raise ValueError(
                "environment must be 'sandbox' or 'production', "
                f"got {self.environment!r}"
            )
        # Codex R3 Minor #1: bool is an int subclass; reject explicitly.
        # Non-int values (e.g. float 200.5) raise controlled ValueError
        # instead of silently passing the range check.
        if self.http_status is not None:
            if isinstance(self.http_status, bool) or not isinstance(
                self.http_status, int
            ):
                raise ValueError(
                    "http_status must be None or int (not bool), "
                    f"got {type(self.http_status).__name__}"
                )
            if not (100 <= self.http_status < 600):
                raise ValueError(
                    "http_status must be None or 100-599 (RFC 9110), "
                    f"got {self.http_status}"
                )
        if self.response_time_ms is not None:
            if isinstance(self.response_time_ms, bool) or not isinstance(
                self.response_time_ms, int
            ):
                raise ValueError(
                    "response_time_ms must be None or int (not bool), "
                    f"got {type(self.response_time_ms).__name__}"
                )
            if self.response_time_ms < 0:
                raise ValueError(
                    "response_time_ms must be None or >= 0, "
                    f"got {self.response_time_ms}"
                )
        if (
            self.signature_hash is not None
            and not _SCHWAB_SIGNATURE_HASH_RE.fullmatch(self.signature_hash)
        ):
            raise ValueError(
                "signature_hash must be None or 64-char lowercase hex, "
                f"got {self.signature_hash!r}"
            )
        # Codex R1 Major #4 — close validator-coverage gap for the 7
        # remaining audit columns. Plan §B.1 + §H.7 specified validators
        # across all 14 audit columns; the prior implementation only
        # covered the 7 enum/range/regex ones. The remaining 7 columns
        # below enforce per-field defense-in-depth on top of the SQL
        # constraints in migration 0018.

        # call_id: None pre-INSERT; positive int post-INSERT.
        if self.call_id is not None and (
            isinstance(self.call_id, bool)
            or not isinstance(self.call_id, int)
            or self.call_id <= 0
        ):
            raise ValueError(
                f"call_id must be None or positive int, got {self.call_id!r}"
            )

        # ts: non-empty string parseable by datetime.fromisoformat
        # (permissive ISO 8601 acceptance; covers `YYYY-MM-DDTHH:MM:SS`
        # naked + microsecond-precision + ±HH:MM offsets per Phase 9
        # spec §9.3 timestamp convention).
        if not isinstance(self.ts, str) or not self.ts:
            raise ValueError(
                f"ts must be non-empty ISO 8601 string, got {self.ts!r}"
            )
        try:
            from datetime import datetime as _dt
            _dt.fromisoformat(self.ts)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"ts must be ISO 8601 parseable, got {self.ts!r}"
            ) from exc

        # rate_limit_remaining: None or non-negative int. No upper bound
        # per plan §H.7 (best-effort header echo).
        # Codex R2 Minor #1: bool is an int subclass in Python; reject
        # explicitly. Non-int values raise controlled ValueError instead of
        # TypeError on the `< 0` comparison.
        if self.rate_limit_remaining is not None:
            if isinstance(self.rate_limit_remaining, bool) or not isinstance(
                self.rate_limit_remaining, int
            ):
                raise ValueError(
                    "rate_limit_remaining must be None or int (not bool), "
                    f"got {type(self.rate_limit_remaining).__name__}"
                )
            if self.rate_limit_remaining < 0:
                raise ValueError(
                    "rate_limit_remaining must be None or >= 0, "
                    f"got {self.rate_limit_remaining}"
                )

        # error_message: None or string. No length cap at this layer
        # (rendering layer truncates per redaction discipline).
        if (
            self.error_message is not None
            and not isinstance(self.error_message, str)
        ):
            raise ValueError(
                f"error_message must be None or str, "
                f"got {type(self.error_message).__name__}"
            )

        # linked_snapshot_id / linked_reconciliation_run_id /
        # pipeline_run_id: each None or positive int. FK satisfaction
        # is enforced at the SQL layer; per-field validator catches
        # construction-time slip (zero / negative / wrong type).
        for fname, fval in (
            ("linked_snapshot_id", self.linked_snapshot_id),
            ("linked_reconciliation_run_id", self.linked_reconciliation_run_id),
            ("pipeline_run_id", self.pipeline_run_id),
            ("linked_correction_id", self.linked_correction_id),
        ):
            if fval is not None and (
                isinstance(fval, bool) or not isinstance(fval, int) or fval <= 0
            ):
                raise ValueError(
                    f"{fname} must be None or positive int, got {fval!r}"
                )


# ============================================================================
# Phase 13 T2.SB1 (migration 0020) — NEW dataclasses (5)
#
# Each dataclass mirrors a v20 table with `__post_init__` validators
# enforcing both column-level CHECKs and cross-column CHECK invariants per
# plan §A.14 + spec §3 LOCK.
#
# Dataclass roster:
#   1. PatternExemplar       (spec §3.1; 19 cols + 5 cross-column invariants)
#   2. PatternEvaluation     (spec §3.3; 15 cols + 1 unique index per run)
#   3. ChartRender           (spec §3.2; 9 cols + cross-column invariant)
#   4. WatchlistCloseTrackFlag         (spec §7.2; 7 cols + cleared coherence)
#   5. WatchlistCloseTrackFlagEvent    (spec §7.2; 6 cols audit trail)
# ============================================================================


@dataclass(frozen=True)
class PatternExemplar:
    """One row of ``pattern_exemplars`` (migration 0020; spec §3.1).

    Theme 2 labeling library. ALL detector-class columns reference the canonical
    ``DETECTOR_PATTERN_CLASSES`` enum (spec §3.0 LOCK). 5 numbered cross-column
    CHECK invariants enforced in BOTH schema and ``__post_init__`` per plan
    §A.14 paired-atomic-landing LOCK.
    """
    id: int | None
    ticker: str
    timeframe: str  # 'daily' | 'weekly'
    start_date: str  # ISO date
    end_date: str  # ISO date
    proposed_pattern_class: str  # one of DETECTOR_PATTERN_CLASSES
    final_decision: str  # one of _FINAL_DECISION_VALUES
    label_source: str  # one of _LABEL_SOURCE_VALUES
    structural_evidence_json: str  # NOT NULL per schema
    created_at: str
    created_by: str  # one of _PATTERN_EXEMPLAR_CREATED_BY_VALUES
    final_pattern_class: str | None = None
    ai_labeler_version: str | None = None
    gold_validated_at: str | None = None
    codex_reviewed: int = 0  # 0 | 1
    codex_agreement: int | None = None  # 0 | 1 | None
    geometric_score_json: str | None = None
    labeler_evidence_json: str | None = None
    quality_grade: int | None = None  # 1..5
    notes: str | None = None
    parent_exemplar_id: int | None = None

    def __post_init__(self) -> None:
        # Per-field CHECK enum validators.
        if self.timeframe not in _TIMEFRAME_VALUES:
            raise ValueError(
                f"timeframe must be one of {_TIMEFRAME_VALUES}, "
                f"got {self.timeframe!r}"
            )
        if self.proposed_pattern_class not in DETECTOR_PATTERN_CLASSES:
            raise ValueError(
                "proposed_pattern_class must be one of "
                f"{DETECTOR_PATTERN_CLASSES}, "
                f"got {self.proposed_pattern_class!r}"
            )
        if (
            self.final_pattern_class is not None
            and self.final_pattern_class not in DETECTOR_PATTERN_CLASSES
        ):
            raise ValueError(
                "final_pattern_class must be None or one of "
                f"{DETECTOR_PATTERN_CLASSES}, "
                f"got {self.final_pattern_class!r}"
            )
        if self.final_decision not in _FINAL_DECISION_VALUES:
            raise ValueError(
                "final_decision must be one of "
                f"{_FINAL_DECISION_VALUES}, got {self.final_decision!r}"
            )
        if self.label_source not in _LABEL_SOURCE_VALUES:
            raise ValueError(
                "label_source must be one of "
                f"{_LABEL_SOURCE_VALUES}, got {self.label_source!r}"
            )
        if self.created_by not in _PATTERN_EXEMPLAR_CREATED_BY_VALUES:
            raise ValueError(
                "created_by must be one of "
                f"{_PATTERN_EXEMPLAR_CREATED_BY_VALUES}, "
                f"got {self.created_by!r}"
            )
        if self.codex_reviewed not in (0, 1):
            raise ValueError(
                f"codex_reviewed must be 0 or 1, got {self.codex_reviewed!r}"
            )
        if self.codex_agreement is not None and self.codex_agreement not in (0, 1):
            raise ValueError(
                "codex_agreement must be None, 0, or 1, "
                f"got {self.codex_agreement!r}"
            )
        if self.quality_grade is not None and (
            not isinstance(self.quality_grade, int)
            or isinstance(self.quality_grade, bool)
            or not (1 <= self.quality_grade <= 5)
        ):
            raise ValueError(
                "quality_grade must be None or int in [1, 5], "
                f"got {self.quality_grade!r}"
            )

        # Cross-column invariant #1: relabel-vs-non-relabel coherence.
        if self.final_decision == "relabeled":
            if (
                self.final_pattern_class is None
                or self.final_pattern_class == self.proposed_pattern_class
            ):
                raise ValueError(
                    "invariant #1 violated: final_decision='relabeled' "
                    "requires final_pattern_class non-NULL AND distinct "
                    "from proposed_pattern_class"
                )
        else:
            if self.final_pattern_class is not None:
                raise ValueError(
                    "invariant #1 violated: final_pattern_class must be "
                    f"NULL when final_decision={self.final_decision!r}"
                )

        # Cross-column invariant #2: source-vs-decision matrix.
        _silver_review_sources = (
            "claude_silver",
            "codex_silver",
            "closed_loop_review",
            "organic_trade_history",
        )
        _generated_sources = ("synthetic", "perturbation")
        _decision_sources_for_review = (
            "confirmed",
            "watch",
            "rejected",
            "relabeled",
        )
        valid_source_decision = (
            (self.label_source == "curated_gold"
                and self.final_decision == "confirmed")
            or (self.label_source in _silver_review_sources
                and self.final_decision in _decision_sources_for_review)
            or (self.label_source in _generated_sources
                and self.final_decision == "generated")
        )
        if not valid_source_decision:
            raise ValueError(
                "invariant #2 violated: (label_source, final_decision) = "
                f"({self.label_source!r}, {self.final_decision!r}) is not "
                "in the allowed source-vs-decision matrix per spec §3.1"
            )

        # Cross-column invariant #3: parent_exemplar_id linkage.
        if self.label_source == "codex_silver":
            if self.parent_exemplar_id is None:
                raise ValueError(
                    "invariant #3 violated: label_source='codex_silver' "
                    "requires parent_exemplar_id non-NULL"
                )
        else:
            if self.parent_exemplar_id is not None:
                raise ValueError(
                    "invariant #3 violated: parent_exemplar_id must be "
                    f"NULL when label_source={self.label_source!r}"
                )

        # Cross-column invariant #4: geometric_score_json nullability.
        gs_null = self.geometric_score_json is None
        labeler_ev_present = self.labeler_evidence_json is not None
        valid_gs = (
            (gs_null
                and (self.label_source in ("claude_silver", "codex_silver")
                     or (self.label_source == "curated_gold"
                         and labeler_ev_present)))
            or (not gs_null
                and self.label_source in (
                    "curated_gold",
                    "closed_loop_review",
                    "organic_trade_history",
                    "synthetic",
                    "perturbation",
                ))
        )
        if not valid_gs:
            raise ValueError(
                "invariant #4 violated: (label_source, "
                "geometric_score_json IS NULL, labeler_evidence_json IS "
                f"NOT NULL) = ({self.label_source!r}, {gs_null!r}, "
                f"{labeler_ev_present!r}) is not in the allowed matrix "
                "per spec §3.1 invariant #4"
            )

        # Cross-column invariant #5: labeler_evidence_json source coherence.
        # Mirrors schema CHECK exactly: labeler_ev NOT NULL <-> label_source in
        # (claude_silver, codex_silver, curated_gold); labeler_ev NULL <->
        # label_source in (closed_loop_review, organic_trade_history,
        # synthetic, perturbation). curated_gold requires labeler_ev NOT NULL
        # per Codex R6 M#1 closure (preserves silver-tier audit trail through
        # gold-promotion at T2.SB1 pre-detector-backfill).
        _labeler_ev_allowed_sources = (
            "claude_silver",
            "codex_silver",
            "curated_gold",
        )
        if labeler_ev_present:
            if self.label_source not in _labeler_ev_allowed_sources:
                raise ValueError(
                    "invariant #5 violated: labeler_evidence_json must be "
                    f"NULL when label_source={self.label_source!r}"
                )
        else:
            if self.label_source in _labeler_ev_allowed_sources:
                raise ValueError(
                    "invariant #5 violated: labeler_evidence_json must be "
                    f"non-NULL when label_source={self.label_source!r}"
                )


@dataclass(frozen=True)
class PatternEvaluation:
    """One row of ``pattern_evaluations`` (migration 0020; spec §3.3).

    Per-(pipeline_run_id, ticker, pattern_class) detector verdict with full
    structural evidence. ``pattern_class`` references DETECTOR_PATTERN_CLASSES
    (spec §3.0). One verdict per pattern per ticker per run (unique index).
    """
    id: int | None
    pipeline_run_id: int
    ticker: str
    pattern_class: str  # one of DETECTOR_PATTERN_CLASSES
    detector_version: str
    geometric_score: float
    geometric_score_json: str
    composite_score: float
    structural_evidence_json: str
    feature_distribution_log_json: str
    window_start_date: str
    window_end_date: str
    created_at: str
    template_match_score: float | None = None
    template_match_nearest_exemplar_ids_json: str | None = None

    def __post_init__(self) -> None:
        if self.pattern_class not in DETECTOR_PATTERN_CLASSES:
            raise ValueError(
                "pattern_class must be one of "
                f"{DETECTOR_PATTERN_CLASSES}, got {self.pattern_class!r}"
            )


@dataclass(frozen=True)
class ChartRender:
    """One row of ``chart_renders`` (migration 0020; spec §3.2).

    Theme 1 chart cache; ``surface`` references _CHART_SURFACE_VALUES.
    Cross-column CHECK: ``surface='theme2_annotated'`` requires both
    ``pattern_class`` AND ``pipeline_run_id`` non-NULL; all other surfaces
    require ``pattern_class`` NULL (mirrors schema CHECK + closes Codex R2
    M#5 SQLite NULL-distinct defense).
    """
    id: int | None
    ticker: str
    surface: str  # one of _CHART_SURFACE_VALUES
    chart_svg_bytes: bytes
    source_data_hash: str
    rendered_at: str
    data_asof_date: str
    pipeline_run_id: int | None = None
    pattern_class: str | None = None

    def __post_init__(self) -> None:
        if self.surface not in _CHART_SURFACE_VALUES:
            raise ValueError(
                "surface must be one of "
                f"{_CHART_SURFACE_VALUES}, got {self.surface!r}"
            )
        if (
            self.pattern_class is not None
            and self.pattern_class not in DETECTOR_PATTERN_CLASSES
        ):
            raise ValueError(
                "pattern_class must be None or one of "
                f"{DETECTOR_PATTERN_CLASSES}, got {self.pattern_class!r}"
            )

        # Cross-column CHECK per spec §3.2.
        if self.surface == "theme2_annotated":
            if self.pattern_class is None or self.pipeline_run_id is None:
                raise ValueError(
                    "chart_renders cross-column CHECK violated: "
                    "surface='theme2_annotated' requires both pattern_class "
                    "AND pipeline_run_id non-NULL"
                )
        else:
            if self.pattern_class is not None:
                raise ValueError(
                    "chart_renders cross-column CHECK violated: "
                    f"pattern_class must be NULL when surface={self.surface!r}"
                )

        # Plan §C.2 cache key shape contract (per Codex R1 CRITICAL #1):
        # run-bound surfaces require non-NULL pipeline_run_id; position_detail
        # requires NULL pipeline_run_id. The schema's cross-column CHECK
        # does NOT enforce this — only the partial unique indexes do, and
        # they only constrain UNIQUENESS, not existence. Rows outside this
        # contract are invisible to the canonical cache reader.
        if self.surface == "position_detail":
            if self.pipeline_run_id is not None:
                raise ValueError(
                    "chart_renders cache key shape violated: "
                    "surface='position_detail' requires pipeline_run_id IS "
                    f"NULL per plan §C.2, got {self.pipeline_run_id!r}"
                )
        elif (
            self.surface != "theme2_annotated"
            and self.pipeline_run_id is None
        ):
            # Run-bound: watchlist_row / ticker_detail / market_weather.
            raise ValueError(
                "chart_renders cache key shape violated: "
                f"surface={self.surface!r} (run-bound) requires "
                "pipeline_run_id non-NULL per plan §C.2"
            )

        # CLAUDE.md F6 lesson (external-API empty-result must be transient
        # when write-through-caching; per Codex R1 MAJOR #2): empty
        # chart_svg_bytes must NOT pass construction — otherwise
        # refresh_chart_render's DELETE-then-INSERT would blank a
        # previously-good cache row when an upstream renderer returns empty
        # for a transient reason (matplotlib hiccup; pre-data-flow init).
        if not self.chart_svg_bytes:
            raise ValueError(
                "chart_renders chart_svg_bytes must be non-empty per "
                "CLAUDE.md F6 lesson (transient empty must not blank cache)"
            )


@dataclass(frozen=True)
class PatternDetectionEvent:
    """One row of ``pattern_detection_events`` (migration 0022; spec section 4.1).

    The FROZEN detection record. APPEND-ONLY: no code path UPDATEs/DELETEs.
    ``detection_date`` = action_session_date (operator-facing label);
    ``data_asof_date`` = detector data cutoff (forward-walk boundary anchor).
    """
    detection_id: int | None
    ticker: str
    detection_date: str
    data_asof_date: str
    pattern_class: str
    structural_anchors_json: str
    composite_score: float
    detector_version: str
    source: str
    per_pattern_metadata_json: str
    created_at: str
    finviz_screen_state: str | None = None
    pipeline_run_id: int | None = None
    chart_render_id: int | None = None

    def __post_init__(self) -> None:
        if self.pattern_class not in DETECTOR_PATTERN_CLASSES:
            raise ValueError(
                "pattern_class must be one of "
                f"{DETECTOR_PATTERN_CLASSES}, got {self.pattern_class!r}"
            )
        if self.source not in _PATTERN_DETECTION_SOURCE_VALUES:
            raise ValueError(
                "source must be one of "
                f"{_PATTERN_DETECTION_SOURCE_VALUES}, got {self.source!r}"
            )


@dataclass(frozen=True)
class PatternForwardObservation:
    """One row of ``pattern_forward_observations`` (migration 0022; spec section 4.2).

    The append-only forward-walk record. ``ohlc_today_json`` is LOCKED at
    observation and NEVER re-fetched (gotcha #26 elimination by construction).
    ``sessions_since_detection`` is measured from the detection's
    ``data_asof_date`` UP TO AND INCLUDING ``observation_date``.
    """
    observation_id: int | None
    detection_id: int
    observation_date: str
    ohlc_today_json: str
    status: str
    sessions_since_detection: int
    created_at: str
    status_change_event: str | None = None

    def __post_init__(self) -> None:
        if self.status not in _FORWARD_OBSERVATION_STATUS_VALUES:
            raise ValueError(
                "status must be one of "
                f"{_FORWARD_OBSERVATION_STATUS_VALUES}, got {self.status!r}"
            )
        if (
            self.status_change_event is not None
            and self.status_change_event
            not in _FORWARD_OBSERVATION_STATUS_CHANGE_EVENTS
        ):
            raise ValueError(
                "status_change_event must be None or one of "
                f"{_FORWARD_OBSERVATION_STATUS_CHANGE_EVENTS}, "
                f"got {self.status_change_event!r}"
            )
        # Defensive data-integrity guard (Codex chain #1 Minor #2): the
        # forward-walk count is never negative. (Mirrors the schema CHECK
        # (sessions_since_detection >= 0); the dataclass barrier rejects a
        # malformed construction.)
        if self.sessions_since_detection < 0:
            raise ValueError(
                "sessions_since_detection must be >= 0, got "
                f"{self.sessions_since_detection!r}"
            )


@dataclass(frozen=True)
class WatchlistCloseTrackFlag:
    """One row of ``watchlist_close_track_flags`` (migration 0020; spec §7.2).

    Theme 4 Q4 close-tracking flag (D-Q4.1 + D-Q4.7). Active-flag uniqueness
    is enforced via partial unique index ``idx_wclf_active_ticker`` on
    ``ticker WHERE cleared_at IS NULL`` (Codex R1 M#9 closure: re-flagging
    a previously-cleared ticker INSERTs a new lifecycle row).

    Cross-column CHECK: cleared_at IS NULL iff cleared_reason IS NULL.
    """
    id: int | None
    ticker: str
    flagged_at: str  # ISO timestamp
    flagged_by_surface: str  # one of _FLAG_SURFACE_VALUES
    reason_text: str | None = None
    cleared_at: str | None = None
    cleared_reason: str | None = None

    def __post_init__(self) -> None:
        if self.flagged_by_surface not in _FLAG_SURFACE_VALUES:
            raise ValueError(
                "flagged_by_surface must be one of "
                f"{_FLAG_SURFACE_VALUES}, got {self.flagged_by_surface!r}"
            )
        if (
            self.cleared_reason is not None
            and self.cleared_reason not in _FLAG_CLEARED_REASON_VALUES
        ):
            raise ValueError(
                "cleared_reason must be None or one of "
                f"{_FLAG_CLEARED_REASON_VALUES}, "
                f"got {self.cleared_reason!r}"
            )

        # Cross-column CHECK: cleared_at IS NULL iff cleared_reason IS NULL.
        if (self.cleared_at is None) != (self.cleared_reason is None):
            raise ValueError(
                "watchlist_close_track_flags cross-column CHECK violated: "
                "cleared_at IS NULL iff cleared_reason IS NULL "
                f"(got cleared_at={self.cleared_at!r}, "
                f"cleared_reason={self.cleared_reason!r})"
            )


@dataclass(frozen=True)
class WatchlistCloseTrackFlagEvent:
    """One row of ``watchlist_close_track_flag_events`` (migration 0020;
    spec §7.2 D-Q4.7).

    Append-only per-event audit. ``event_type`` ∈ {'set', 'clear'};
    ``surface`` ∈ {'web', 'cli'} (reuses _FLAG_SURFACE_VALUES).
    """
    id: int | None
    flag_id: int
    event_type: str  # one of _FLAG_EVENT_TYPE_VALUES
    event_at: str
    surface: str  # one of _FLAG_SURFACE_VALUES
    reason_text: str | None = None

    def __post_init__(self) -> None:
        if self.event_type not in _FLAG_EVENT_TYPE_VALUES:
            raise ValueError(
                "event_type must be one of "
                f"{_FLAG_EVENT_TYPE_VALUES}, got {self.event_type!r}"
            )
        if self.surface not in _FLAG_SURFACE_VALUES:
            raise ValueError(
                "surface must be one of "
                f"{_FLAG_SURFACE_VALUES}, got {self.surface!r}"
            )


# ============================================================================
# Phase 18 Arc 18-C (migration 0030) — yfinance_calls audit row.
#
# Mirrors schwab_api_calls (0018) for yfinance fetch observability. The
# #11-atomic enum-sweep LOCK: the _YFINANCE_VALID_* frozensets/tuple below +
# the __post_init__ validators below + the read-path _row_to_model in
# swing/data/repos/yfinance_calls.py are the ONLY Python mirrors of the SQL
# CHECKs in migration 0030, and they all land in the SAME commit.
#
# Section-9 LOCK (operator/director, 2026-06-14): there is NO dataclass
# run-linkage validator. The FK uses ON DELETE SET NULL, so a pipeline row's
# pipeline_run_id can become NULL on a parent-run delete; _row_to_model MUST
# round-trip that legitimately-NULLed pipeline row, so a pipeline+None-run-id
# YfinanceCall constructs cleanly. The run-linkage invariant lives ONLY at the
# context-install layer (swing/data/yfinance_audit_context.py), which catches a
# context-install bug at the SOURCE and never sees the post-delete state.
# ============================================================================

_YFINANCE_VALID_STATUSES = frozenset({
    "in_flight", "success", "empty", "error",
})
_YFINANCE_VALID_CALL_TYPES = frozenset({
    "download_single", "download_batch", "download_intraday",
})
_YFINANCE_VALID_SURFACES = frozenset({
    "pipeline", "cli", "web",
})


@dataclass(frozen=True)
class YfinanceCall:
    """Audit row for one yfinance fetch (migration 0030, Phase 18 Arc 18-C).

    Defense-in-depth on top of the SQL CHECK constraints in 0030. ``empty`` is
    a FIRST-CLASS status DISTINCT from ``error`` (CLAUDE.md F6). There is NO
    ``environment`` column (yfinance is the always-on, environment-agnostic
    fetcher) and NO run-linkage validator (the FK is ON DELETE SET NULL; the
    guard lives at the context-install layer).

    Shape invariant (mirrors the SQL shape CHECK): ``download_batch`` carries
    ``ticker_count`` (``ticker`` NULL); ``download_single``/``download_intraday``
    carry ``ticker`` (``ticker_count`` NULL).
    """

    call_id: int | None  # None pre-INSERT.
    ts: str  # ISO 8601 naive.
    call_type: str
    ticker: str | None
    ticker_count: int | None
    response_time_ms: int | None
    status: str
    rows_returned: int | None
    error_message: str | None
    pipeline_run_id: int | None
    surface: str

    def __post_init__(self) -> None:
        if self.call_type not in _YFINANCE_VALID_CALL_TYPES:
            raise ValueError(
                f"call_type must be in {sorted(_YFINANCE_VALID_CALL_TYPES)}, "
                f"got {self.call_type!r}"
            )
        if self.status not in _YFINANCE_VALID_STATUSES:
            raise ValueError(
                f"status must be in {sorted(_YFINANCE_VALID_STATUSES)}, "
                f"got {self.status!r}"
            )
        if self.surface not in _YFINANCE_VALID_SURFACES:
            raise ValueError(
                f"surface must be in {sorted(_YFINANCE_VALID_SURFACES)}, "
                f"got {self.surface!r}"
            )
        # bool is an int subclass; reject it explicitly for EVERY integer field
        # (Codex R17 + executing-R2 MAJOR: call_id included). Non-int values raise
        # a controlled ValueError instead of a TypeError on the comparison below.
        for fname, fval in (
            ("call_id", self.call_id),
            ("response_time_ms", self.response_time_ms),
            ("rows_returned", self.rows_returned),
            ("ticker_count", self.ticker_count),
            ("pipeline_run_id", self.pipeline_run_id),
        ):
            if fval is None:
                continue
            if isinstance(fval, bool) or not isinstance(fval, int):
                raise ValueError(
                    f"{fname} must be None or int (not bool), "
                    f"got {type(fval).__name__}"
                )
        # call_id: None pre-INSERT; positive int post-INSERT.
        if self.call_id is not None and self.call_id <= 0:
            raise ValueError(
                f"call_id must be None or positive int, got {self.call_id}"
            )
        if self.response_time_ms is not None and self.response_time_ms < 0:
            raise ValueError(
                f"response_time_ms must be None or >= 0, got {self.response_time_ms}"
            )
        if self.rows_returned is not None and self.rows_returned < 0:
            raise ValueError(
                f"rows_returned must be None or >= 0, got {self.rows_returned}"
            )
        if self.ticker_count is not None and self.ticker_count <= 0:
            raise ValueError(
                f"ticker_count must be None or > 0, got {self.ticker_count}"
            )
        if self.pipeline_run_id is not None and self.pipeline_run_id <= 0:
            raise ValueError(
                f"pipeline_run_id must be None or positive int, "
                f"got {self.pipeline_run_id}"
            )
        # Non-empty / non-whitespace ticker (mirrors length(trim(ticker)) > 0).
        if self.ticker is not None and (
            not isinstance(self.ticker, str) or not self.ticker.strip()
        ):
            raise ValueError(
                f"ticker must be None or non-empty/non-whitespace str, "
                f"got {self.ticker!r}"
            )
        # Shape invariant (mirrors the SQL shape CHECK).
        if self.call_type == "download_batch":
            if self.ticker_count is None or self.ticker is not None:
                raise ValueError(
                    "download_batch requires ticker_count set + ticker NULL, "
                    f"got ticker={self.ticker!r}, ticker_count={self.ticker_count!r}"
                )
        else:  # download_single / download_intraday
            if self.ticker is None or self.ticker_count is not None:
                raise ValueError(
                    f"{self.call_type} requires ticker set + ticker_count NULL, "
                    f"got ticker={self.ticker!r}, ticker_count={self.ticker_count!r}"
                )
        if self.error_message is not None and not isinstance(self.error_message, str):
            raise ValueError(
                f"error_message must be None or str, "
                f"got {type(self.error_message).__name__}"
            )


_ISO_SECONDS_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")


def _require_iso_session_date(name: str, value) -> None:
    """The C.1.1 three-predicate date guard, Python side.

    Mirrors the SQL `length = 10 AND date() IS NOT NULL AND round-trip AND
    year BETWEEN 1 AND 9999`. `date.fromisoformat` already rejects year zero and
    normalising shapes like '2026-02-30', so the mirror is exact.
    """
    if not isinstance(value, str) or len(value) != 10:
        raise ValueError(f"{name} must be an ISO YYYY-MM-DD str; got {value!r}")
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{name} is not a valid ISO date: {value!r}") from exc


def _require_iso_seconds_ts(name: str, value) -> None:
    """LOCAL ISO SECONDS, exactly: YYYY-MM-DDTHH:MM:SS.

    Mirrors the SQL GLOB + range CHECK under #11. A SPACE separator and hour 24
    are the two shapes the naive `datetime(x) = replace(x,'T',' ')` form ACCEPTS
    -- a space-separated stamp sorts differently from a T-separated one in the
    exact ORDER BY the monthly report uses, and hour 24 is a stamp no clock
    produced.
    """
    if not isinstance(value, str) or not _ISO_SECONDS_RE.match(value):
        raise ValueError(
            f"{name} must be local ISO seconds 'YYYY-MM-DDTHH:MM:SS'; "
            f"got {value!r}")
    _require_iso_session_date(name, value[:10])
    hh, mm, ss = int(value[11:13]), int(value[14:16]), int(value[17:19])
    if hh > 23 or mm > 59 or ss > 59:
        raise ValueError(f"{name} carries an out-of-range time: {value!r}")


@dataclass(frozen=True)
class LatchViewEvent:
    """One (latch, action-session) view-telemetry record (migration 0032).

    Defense-in-depth mirroring the SQL CHECKs. `first_viewed_ts` and
    `latch_state_at_first_view` are IMMUTABLE after insert; `last_viewed_ts`,
    `latch_state_at_last_view` and `view_count` advance monotonically.
    """

    view_event_id: int | None
    candidate_id: int          # NOT NULL in SQL: the immutable bridge key
    evaluation_run_id: int
    ticker: str
    detection_date: str
    pipeline_run_id: int | None
    # 21-B: the surface (B4) + the THREE actionability facts. `surface` and the
    # three columns are REQUIRED, not defaulted -- a default would silently
    # hydrate a row as `latch_panel` / not-actionable and reproduce the very
    # omission the R15 finding caught (a model missing the columns leaves
    # `never_actionable`, `covered_sessions` and the beacon split with no
    # hydrated fields to read).
    surface: str
    view_session_date: str
    first_viewed_ts: str
    last_viewed_ts: str
    view_count: int
    latch_state_at_first_view: str
    latch_state_at_last_view: str
    actionable_at_first_view: int
    actionable_at_last_view: int
    actionable_ever_viewed: int

    def __post_init__(self) -> None:
        if self.surface not in _LATCH_VIEW_SURFACES:
            raise ValueError(
                f"surface must be in {sorted(_LATCH_VIEW_SURFACES)}, "
                f"got {self.surface!r}")
        for fname in ("actionable_at_first_view", "actionable_at_last_view",
                      "actionable_ever_viewed"):
            val = getattr(self, fname)
            if isinstance(val, bool) or not isinstance(val, int) or val not in (0, 1):
                raise ValueError(f"{fname} must be 0 or 1 (int); got {val!r}")
        # THE MONOTONE CONTRACT, mirrored from SQL under #11: `ever >= first`
        # and `ever >= last` ONLY. It deliberately does NOT constrain
        # `actionable_at_last_view` against `actionable_at_first_view`: a
        # 1 -> 0 fall between them is the CORRECT record of an offered render
        # followed by a withheld one, and a validator forbidding it would
        # re-impose the very "last means ever" lie the third column exists to
        # end.
        if self.actionable_ever_viewed < self.actionable_at_first_view:
            raise ValueError(
                "actionable_ever_viewed must be >= actionable_at_first_view")
        if self.actionable_ever_viewed < self.actionable_at_last_view:
            raise ValueError(
                "actionable_ever_viewed must be >= actionable_at_last_view")
        for fname in ("first_viewed_ts", "last_viewed_ts"):
            _require_iso_seconds_ts(fname, getattr(self, fname))
        for fname in ("latch_state_at_first_view", "latch_state_at_last_view"):
            val = getattr(self, fname)
            if val not in _LATCH_VIEW_STATES:
                raise ValueError(
                    f"{fname} must be in {sorted(_LATCH_VIEW_STATES)}, got {val!r}")
        for fname, fval in (
            ("view_event_id", self.view_event_id),
            ("candidate_id", self.candidate_id),
            ("evaluation_run_id", self.evaluation_run_id),
            ("pipeline_run_id", self.pipeline_run_id),
            ("view_count", self.view_count),
        ):
            if fval is None:
                continue
            if isinstance(fval, bool) or not isinstance(fval, int):
                raise ValueError(
                    f"{fname} must be None or int (not bool), "
                    f"got {type(fval).__name__}")
        if self.evaluation_run_id <= 0:
            raise ValueError("evaluation_run_id must be positive")
        if self.candidate_id <= 0:
            raise ValueError("candidate_id must be positive (the bridge key)")
        if self.view_count < 1:
            raise ValueError("view_count must be >= 1")
        if not isinstance(self.ticker, str) or not self.ticker.strip():
            raise ValueError("ticker must be non-blank")
        for fname in ("detection_date", "view_session_date"):
            val = getattr(self, fname)
            if not isinstance(val, str) or len(val) != 10:
                raise ValueError(
                    f"{fname} must be an ISO YYYY-MM-DD str; got {val!r}")
            try:
                date.fromisoformat(val)
            except ValueError as exc:
                raise ValueError(
                    f"{fname} is not a valid ISO date: {val!r}") from exc
        if self.last_viewed_ts < self.first_viewed_ts:
            raise ValueError("last_viewed_ts must be >= first_viewed_ts")


@dataclass(frozen=True)
class LatchOrderIntent:
    """One operator DECISION about a prepared order (migration 0033, 21-B).

    APPEND-ONLY and audit-grade. Defense-in-depth mirroring the SQL CHECKs under
    the #11 discipline: every enum comes from `swing/latches/constants.py` (the
    SAME objects, never copies), and every cross-column shape rule the migration
    enforces is mirrored here -- because the dangerous asymmetry direction is the
    DB holding a shape the read path cannot hydrate, and on an append-only
    ledger a bad row is permanent.
    """

    intent_id: int | None
    # ===== LATCH IDENTITY BLOCK (BOTH id spaces, RD finding 4) =====
    candidate_id: int
    evaluation_run_id: int
    ticker: str
    detection_date: str
    pipeline_run_id: int | None
    # ===== THE EVENT =====
    idempotency_key: str
    action_session_date: str
    recorded_ts: str
    surface: str
    intent_kind: str
    decline_reason: str | None = None
    attested_disposition: str | None = None
    validated_place_intent_id: int | None = None
    # ===== THE FRAMEWORK'S COMPUTED ORDER (stored VERBATIM) =====
    framework_order_type: str | None = None
    framework_duration: str | None = None
    framework_stop_price: float | None = None
    framework_limit_price: float | None = None
    framework_quantity: int | None = None
    # ===== THE DERIVATION INPUTS THAT CAN DRIFT =====
    derivation_zone_cap_pct: float | None = None
    derivation_sizing_equity: float | None = None
    derivation_max_risk_pct: float | None = None
    derivation_position_pct_cap: float | None = None
    derivation_risk_policy_id: int | None = None
    derivation_sizing_basis: str | None = None
    derivation_regime_close: float | None = None
    derivation_regime_close_session: str | None = None
    derivation_real_equity: float | None = None
    derivation_equity_floor: float | None = None
    derivation_nightly_recommendation_shares: int | None = None
    # ===== THE OPERATOR'S ACTUAL PARAMS =====
    actual_order_type: str | None = None
    actual_duration: str | None = None
    actual_stop_price: float | None = None
    actual_limit_price: float | None = None
    actual_quantity: int | None = None
    actual_broker_order_id: str | None = None
    # ===== ORDER-VALIDITY OUTCOME =====
    validity_outcome: str | None = None
    validity_detail: str | None = None

    # the shape exclusions, mirrored from the migration's three CHECKs
    _FRAMEWORK_COLS: ClassVar[tuple[str, ...]] = (
        "framework_order_type", "framework_duration", "framework_stop_price",
        "framework_limit_price", "framework_quantity",
    )
    _ACTUAL_ORDER_COLS: ClassVar[tuple[str, ...]] = (
        "actual_order_type", "actual_duration", "actual_stop_price",
        "actual_limit_price", "actual_quantity",
    )
    # EVERY PRICE IS POSITIVE. `derivation_real_equity` is DELIBERATELY ABSENT:
    # it may be ZERO or NEGATIVE and that is not an error -- it IS the account,
    # and it is exactly why the floor exists.
    _POSITIVE_REAL_COLS: ClassVar[tuple[str, ...]] = (
        "framework_stop_price", "framework_limit_price",
        "actual_stop_price", "actual_limit_price",
        "derivation_zone_cap_pct", "derivation_sizing_equity",
        "derivation_max_risk_pct", "derivation_position_pct_cap",
        "derivation_equity_floor",
    )
    _POSITIVE_INT_COLS: ClassVar[tuple[str, ...]] = (
        "intent_id", "candidate_id", "evaluation_run_id", "pipeline_run_id",
        "validated_place_intent_id", "framework_quantity", "actual_quantity",
        "derivation_risk_policy_id",
        "derivation_nightly_recommendation_shares",
    )

    def __post_init__(self) -> None:
        self._validate_enums()
        self._validate_scalars()
        self._validate_dates()
        self._validate_kind_conditionals()
        self._validate_shape_exclusion()
        self._validate_validity_columns()

    def _validate_enums(self) -> None:
        if self.intent_kind not in _LATCH_INTENT_KINDS:
            raise ValueError(
                f"intent_kind must be in {sorted(_LATCH_INTENT_KINDS)}, "
                f"got {self.intent_kind!r}")
        if self.surface not in _LATCH_VIEW_SURFACES:
            raise ValueError(
                f"surface must be in {sorted(_LATCH_VIEW_SURFACES)}, "
                f"got {self.surface!r}")
        for fname, allowed in (
            ("framework_order_type", _MANDATE_ORDER_TYPES),
            ("framework_duration", _MANDATE_ORDER_DURATIONS),
            ("actual_order_type", _LATCH_ACTUAL_ORDER_TYPES),
            ("actual_duration", _LATCH_ACTUAL_DURATIONS),
            ("derivation_sizing_basis", _LATCH_SIZING_BASES),
            ("attested_disposition", _LATCH_ATTESTED_DISPOSITIONS),
            ("validity_outcome", _LATCH_VALIDITY_OUTCOMES),
        ):
            val = getattr(self, fname)
            if val is not None and val not in allowed:
                raise ValueError(
                    f"{fname} must be None or in {sorted(allowed)}, got {val!r}")

    def _validate_scalars(self) -> None:
        for fname in self._POSITIVE_INT_COLS:
            val = getattr(self, fname)
            if val is None:
                continue
            if isinstance(val, bool) or not isinstance(val, int):
                raise ValueError(
                    f"{fname} must be None or int (not bool), "
                    f"got {type(val).__name__}")
            if val <= 0:
                raise ValueError(f"{fname} must be positive; got {val!r}")
        if self.candidate_id is None or self.evaluation_run_id is None:
            raise ValueError("candidate_id and evaluation_run_id are NOT NULL")
        if not isinstance(self.ticker, str) or not self.ticker.strip():
            raise ValueError("ticker must be non-blank")
        if not isinstance(self.idempotency_key, str) or not self.idempotency_key:
            raise ValueError("idempotency_key must be a non-empty str")
        for fname in self._POSITIVE_REAL_COLS:
            val = getattr(self, fname)
            if val is not None and not float(val) > 0:
                raise ValueError(
                    f"{fname} must be > 0 when present; got {val!r}")

    def _validate_dates(self) -> None:
        for fname in ("detection_date", "action_session_date"):
            _require_iso_session_date(fname, getattr(self, fname))
        _require_iso_seconds_ts("recorded_ts", self.recorded_ts)
        if self.derivation_regime_close_session is not None:
            _require_iso_session_date(
                "derivation_regime_close_session",
                self.derivation_regime_close_session)
        # PAIRED NULL: a close without the session it is DATED is a
        # provenance-free number; a session without a close is a claim about a
        # price that is not there.
        if ((self.derivation_regime_close is None)
                != (self.derivation_regime_close_session is None)):
            raise ValueError(
                "derivation_regime_close and derivation_regime_close_session "
                "are a PAIRED NULL -- both or neither")

    def _validate_kind_conditionals(self) -> None:
        kind = self.intent_kind
        # the three-state contract, enforced in BOTH DIRECTIONS: a required
        # field that is merely "required on its own kind" still lets every
        # OTHER kind carry it, so a place row could ship a decline_reason and
        # read as both.
        if kind == "decline":
            if not (self.decline_reason or "").strip():
                raise ValueError(
                    "a decline REQUIRES a non-blank decline_reason")
        elif self.decline_reason is not None:
            raise ValueError(
                "decline_reason is only legal on a decline row; got "
                f"kind={kind!r}")
        if kind == "attest":
            if self.attested_disposition is None:
                raise ValueError("an attest REQUIRES an attested_disposition")
        elif self.attested_disposition is not None:
            raise ValueError(
                "attested_disposition is only legal on an attest row; got "
                f"kind={kind!r}")
        # THE STOP LEG IS CONDITIONED ON THE ORDER TYPE.
        if (self.framework_order_type == "STOP_LIMIT"
                and self.framework_stop_price is None):
            raise ValueError(
                "a STOP_LIMIT framework order REQUIRES framework_stop_price")
        if (self.framework_order_type == "LIMIT"
                and self.framework_stop_price is not None):
            raise ValueError(
                "a LIMIT framework order must carry NO stop leg (the rejected "
                "FTRE shape)")
        # HAZARD (c): a cancel names ONE broker order.
        if (self.actual_broker_order_id is not None
                and not self.actual_broker_order_id.strip()):
            raise ValueError("actual_broker_order_id must never be blank")
        if kind == "cancel" and self.actual_broker_order_id is None:
            raise ValueError(
                "a cancel REQUIRES actual_broker_order_id -- there is no "
                "by-ticker cancel path")
        # A broker order id is an OBSERVATION; place/decline are DECISIONS and
        # have observed nothing.
        if (kind in ("place", "decline")
                and self.actual_broker_order_id is not None):
            raise ValueError(
                "a place/decline row may not carry actual_broker_order_id")
        if (kind == "attest" and self.actual_broker_order_id is not None
                and self.attested_disposition != "acted_manually"):
            # A BROKER ORDER ID IS EVIDENCE OF HAVING ACTED (codex-auto-review
            # MAJOR). A row saying `was_away` or `chose_not_to_act` while
            # carrying an observed broker order asserts two incompatible things:
            # the classifier scores the EXCULPATORY attestation -- which keeps
            # the fire out of the discipline signal -- while the report's origin
            # query simultaneously names the order he says he did not place. An
            # outcome and its evidence must not be able to disagree, the same
            # rule the validity row's observed side already obeys.
            #
            # THE ROUTE GUARD ALONE WAS ONE LAYER. `record_intent` is reachable
            # from anywhere, so the contract belongs on the dataclass too.
            #
            # ALL THREE MIRRORS NOW HOLD (CHARC + RD, 2026-07-30). The SCHEMA
            # half was added to migration `0033` while it was still UNAPPLIED --
            # a text edit then, a new migration plus a full table rebuild after
            # it ships, because SQLite cannot add a CHECK to an existing table.
            # A raw INSERT is therefore constrained too, which is what makes the
            # project's cite-the-constraint adjudication rule SOUND for this
            # column. All three are pinned together in
            # `tests/data/test_attest_broker_order_id_contract.py`.
            raise ValueError(
                "only an `acted_manually` attestation may carry "
                "actual_broker_order_id; an attestation that you did NOT act "
                "cannot also observe the order you placed")

    @property
    def _derivation_cols(self) -> tuple[str, ...]:
        return tuple(f.column for f in DERIVATION_FIELD_MANIFEST)

    def _validate_shape_exclusion(self) -> None:
        kind = self.intent_kind
        # Keyed on the ORDER-BEARING kinds, so a future intent kind is excluded
        # BY DEFAULT rather than by being added to a list of the others.
        if kind not in ("place", "decline", "validity"):
            for fname in (self._FRAMEWORK_COLS + self._derivation_cols
                          + self._ACTUAL_ORDER_COLS):
                if getattr(self, fname) is not None:
                    raise ValueError(
                        f"a {kind} row carries no order block; {fname} must be "
                        "None")
        if kind in ("place", "decline"):
            for fname in self._ACTUAL_ORDER_COLS:
                if getattr(self, fname) is not None:
                    raise ValueError(
                        f"a {kind} row is a DECISION, not an observation; "
                        f"{fname} must be None")
            # A place/decline row must CARRY the whole drift-capable derivation
            # block, not merely be permitted to. The required set is DERIVED,
            # never hand-listed: {every manifest column} - the exemption roster.
            for fname in self._derivation_cols:
                if fname in DERIVATION_NULLABLE_ON_DECISION:
                    continue
                if getattr(self, fname) is None:
                    raise ValueError(
                        f"a {kind} row REQUIRES {fname} -- the 'four bare "
                        "numbers' B1 exists to prevent, one layer down")
            for fname in ("framework_order_type", "framework_limit_price",
                          "framework_quantity", "framework_duration"):
                if getattr(self, fname) is None:
                    raise ValueError(
                        f"a {kind} row REQUIRES {fname}: it records a complete "
                        "order or it is not a record of a decision ABOUT an "
                        "order")
        if kind == "validity":
            for fname in self._FRAMEWORK_COLS + self._derivation_cols:
                if getattr(self, fname) is not None:
                    raise ValueError(
                        "a validity row reports an OBSERVATION, never a "
                        f"prepared order; {fname} must be None")

    def _validate_validity_columns(self) -> None:
        kind = self.intent_kind
        if kind != "validity":
            for fname in ("validity_outcome", "validity_detail",
                          "validated_place_intent_id"):
                if getattr(self, fname) is not None:
                    raise ValueError(
                        f"{fname} is only legal on a validity row; got "
                        f"kind={kind!r}")
            return
        if (self.validity_outcome is None
                or self.validated_place_intent_id is None):
            raise ValueError(
                "a validity row REQUIRES both validity_outcome and "
                "validated_place_intent_id -- the parent-link trigger fires "
                "only WHEN the link IS NOT NULL, so this is the only guard on "
                "the orphan case")
        if self.validity_outcome == "accepted_by_broker":
            # "Complete" means KNOWN and EXACTLY LINKED, not merely non-NULL:
            # the agreement DENOMINATOR requires a known actual side and exact
            # linkage comes from validity rows, so an accepted row carrying a
            # NULL broker order id or an UNKNOWN type/duration would look
            # authoritative while satisfying neither claim.
            for fname in ("actual_order_type", "actual_duration",
                          "actual_limit_price", "actual_quantity",
                          "actual_broker_order_id"):
                if getattr(self, fname) is None:
                    raise ValueError(
                        f"an accepted_by_broker validity row REQUIRES {fname}")
            for fname in ("actual_order_type", "actual_duration"):
                if getattr(self, fname) == "UNKNOWN":
                    raise ValueError(
                        "an accepted_by_broker validity row cannot carry an "
                        f"UNKNOWN {fname}")
            if (self.actual_order_type == "STOP_LIMIT"
                    and self.actual_stop_price is None):
                raise ValueError(
                    "an accepted STOP_LIMIT REQUIRES actual_stop_price")
            if (self.actual_order_type == "LIMIT"
                    and self.actual_stop_price is not None):
                raise ValueError("an accepted LIMIT must carry NO stop leg")
        else:
            # A NON-ACCEPTED VALIDITY ROW CARRIES NO OBSERVED ORDER AT ALL: an
            # outcome and its evidence must not be able to disagree.
            for fname in (self._ACTUAL_ORDER_COLS
                          + ("actual_broker_order_id",)):
                if getattr(self, fname) is not None:
                    raise ValueError(
                        f"a {self.validity_outcome} validity row observed no "
                        f"order; {fname} must be None")
        _require_broker_snapshot_envelope(self.validity_detail)


def _require_broker_snapshot_envelope(raw) -> None:
    """The `validity_detail` envelope, mirroring migration 0033's JSON CHECK.

    EXACTLY the `LATCH_BROKER_SNAPSHOT_KEYS` roster -- not at-least. Both halves
    are required: an exact-set comparison closes EXTRA (extra keys otherwise
    ride into an append-only audit row unaudited, and since `actual_digest`
    covers only `broker_snapshot_digest`, two envelopes differing ONLY by extra
    content share an idempotency key) and closes MISSING (a missing key makes
    SQL's `json_extract` return NULL, and a SQLite CHECK PASSES on NULL).
    """
    if raw is None:
        raise ValueError("a validity row REQUIRES validity_detail")
    if not isinstance(raw, str):
        raise ValueError(
            f"validity_detail must be a JSON str; got {type(raw).__name__}")
    try:
        env = json.loads(raw)
    except ValueError as exc:
        raise ValueError(
            f"validity_detail is not valid JSON: {raw!r}") from exc
    if not isinstance(env, dict):
        raise ValueError("validity_detail must be a JSON OBJECT")
    if set(env) != set(_LATCH_BROKER_SNAPSHOT_KEYS):
        raise ValueError(
            "validity_detail must carry EXACTLY the broker-snapshot roster "
            f"{sorted(_LATCH_BROKER_SNAPSHOT_KEYS)}; got {sorted(env)}")
    _require_iso_seconds_ts("broker_snapshot_ts", env["broker_snapshot_ts"])
    _require_iso_session_date(
        "broker_snapshot_session", env["broker_snapshot_session"])
    digest = env["broker_snapshot_digest"]
    if (not isinstance(digest, str) or len(digest) != 64
            or any(ch not in "0123456789abcdef" for ch in digest)):
        raise ValueError(
            "broker_snapshot_digest must be 64 lowercase hex chars")
    if env["broker_snapshot_branch"] not in _LATCH_SNAPSHOT_BRANCHES:
        raise ValueError(
            "broker_snapshot_branch must be in "
            f"{sorted(_LATCH_SNAPSHOT_BRANCHES)} on a PERSISTED validity row "
            "(an `unavailable` book renders no prompt, so a row asserting an "
            "outcome against one must be unwritable); got "
            f"{env['broker_snapshot_branch']!r}")
    for fname in ("attributable_order_count", "exact_framework_match_count"):
        val = env[fname]
        if isinstance(val, bool) or not isinstance(val, int) or val < 0:
            raise ValueError(
                f"{fname} must be a non-negative int; got {val!r}")
    if not isinstance(env["indeterminate"], bool):
        raise ValueError(
            "indeterminate must be a JSON boolean; got "
            f"{env['indeterminate']!r}")


# ---------------------------------------------------------------------------
# Demand C (migration 0036) -- the cohort-key provenance-correction audit row.
#
# #11 is binding: the SQL CHECKs in `0036_provenance_corrections.sql`, the
# constants here and the `__post_init__` validator below land in ONE commit.
# The two layers are NOT redundant -- the SQL layer catches RAW INSERTs, which
# never construct this dataclass; this layer catches every caller that does,
# three statements EARLIER than the CHECK would.
# ---------------------------------------------------------------------------

# The closed manifest of columns ONE provenance correction may touch. The
# operator supplies two row IDs and a reason -- never a column name and never a
# value -- so this tuple is a documented, pinned ceiling.
PROVENANCE_CORRECTED_FIELDS: tuple[str, ...] = (
    "trades.hypothesis_label",
    "trades.candidate_id",
    "trades.trade_origin",
)

PROVENANCE_CORRECTION_APPLIED_BY: str = "operator"

# ---------------------------------------------------------------------------
# 22-A (migration 0037): the order<->mandate link's FREEZE TIER, and the
# correction surface's ADMISSION TIER.
#
# THEY LIVE HERE, beside the dataclasses whose columns they constrain, because
# a schema enum's Python mirror belongs with the row it maps to -- and because
# the resolver (``swing/trades/latched_origin.py``) can import DOWN into
# ``swing.data`` while the reverse would invert the layering.  Two spellings of
# one enum is exactly the mirror family this arc measured at TWELVE sites; a
# single source is how it stays at one.
#
# The SQL halves live in migration 0037, and a drift test runs BOTH spellings
# and asserts they hold the same values.  That comparator is the only mirror
# that defends the set: it does not depend on anyone choosing the right grep.
# ---------------------------------------------------------------------------
# TWO-VALUED under SINGLE-STATE.  ``gap_era_reconstructed`` and the era model
# it names are CARVED to 22-A2, so a pre-barrier reconstruction can never be
# read as a post-barrier freeze and there is no third state to confuse with
# either.
FREEZE_TIER_LIVE_AT_ACCEPTANCE = "live_at_acceptance"
FREEZE_TIER_PRE_BARRIER = "pre_barrier_reconstructed"
LATCH_FREEZE_TIERS = frozenset(
    {FREEZE_TIER_LIVE_AT_ACCEPTANCE, FREEZE_TIER_PRE_BARRIER}
)

# THREE-VALUED from 22-A2 (migration 0039, a table rebuild -- the column-level
# CHECK could not be widened by ALTER).  ``latch_ladder_tier2`` is rung 9's
# refuse-by-default ESCAPED by the four-part frozen-value conjunction on a
# PRE-barrier link; its evidence is the seventh column below.  The SQL half of
# this enum is the stored CHECK and the citation trigger's tier literals; a
# drift test compares them (#11).
PROVENANCE_ADMISSION_TIER_LAST_WORD = "last_word"
PROVENANCE_ADMISSION_TIER_LATCH = "latch_ladder"
PROVENANCE_ADMISSION_TIER_LATCH_TIER2 = "latch_ladder_tier2"
# FOUR-VALUED from the SG label arc (D104, migration 0042): ``last_fire`` admits
# the second correction KIND, a watch-origin fire relabel whose cited fire is
# DERIVED as the last narrow-rule fire before the fill (CHARC F2 = B). D108
# (migration 0043) reuses it for the third kind (CHARC F13); the tier enum
# does not grow.
PROVENANCE_ADMISSION_TIER_LAST_FIRE = "last_fire"
PROVENANCE_ADMISSION_TIERS = frozenset(
    {PROVENANCE_ADMISSION_TIER_LAST_WORD, PROVENANCE_ADMISSION_TIER_LATCH,
     PROVENANCE_ADMISSION_TIER_LATCH_TIER2, PROVENANCE_ADMISSION_TIER_LAST_FIRE}
)

# D104 (migration 0042): the correction KIND (CHARC F1 = A). Kind 1 is the
# Demand-C fill of UNSET provenance; kind 2 relabels a watch-origin trade to
# the fire it was entered off. D108 (migration 0043, CHARC F10 = K3): kind 3
# fills the UNSET provenance of a by-design trade from its bounded watch fire.
# The SQL halves are the table's `correction_kind IN (...)` CHECK, the
# kind-CASE CHECKs, the coupling CHECK and the citation trigger's kind
# literals; test 1m (0042 module) compares them, and 0043's M8 matrix runs the
# value CHECKs and this module's validator over one probe set (#11).
PROVENANCE_CORRECTION_KIND_FILL_UNSET = "fill_unset_provenance"
PROVENANCE_CORRECTION_KIND_WATCH_FIRE = "watch_fire_relabel"
PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET = "watch_fire_fill_unset"
PROVENANCE_CORRECTION_KINDS = frozenset(
    {PROVENANCE_CORRECTION_KIND_FILL_UNSET,
     PROVENANCE_CORRECTION_KIND_WATCH_FIRE,
     PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET}
)
# The coupling CHECK's Python twin: which tiers admit which kind.
PROVENANCE_ADMISSION_TIERS_BY_KIND: dict[str, frozenset[str]] = {
    PROVENANCE_CORRECTION_KIND_FILL_UNSET: frozenset(
        {PROVENANCE_ADMISSION_TIER_LAST_WORD, PROVENANCE_ADMISSION_TIER_LATCH,
         PROVENANCE_ADMISSION_TIER_LATCH_TIER2}),
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE: frozenset(
        {PROVENANCE_ADMISSION_TIER_LAST_FIRE}),
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET: frozenset(
        {PROVENANCE_ADMISSION_TIER_LAST_FIRE}),
}
# Kind 2 corrects TWO fields: the origin is unchanged by a fire relabel (F4 = A).
PROVENANCE_WATCH_FIRE_CORRECTED_FIELDS: tuple[str, ...] = (
    "trades.hypothesis_label",
    "trades.candidate_id",
)
# The watch-manual origin: kind 2's on both sides of the envelope, kind 3's
# APPLIED origin (never ``derive_cohort_keys_for_fire``'s ``trade_origin``,
# CHARC C2), and the trade's (the trigger's edit-2 literal).
PROVENANCE_WATCH_FIRE_ORIGIN = "pipeline_watch_manual"
# RD's F5 gate (CHARC-ruled): kinds 2 and 3 are admissible only for a trade
# whose entry intent, recorded at the lock pre-outcome, is ALREADY by-design
# (RD F3 (iv) keeps the gate for kind 3). The trigger's edit-2 literal is its
# SQL side; test 1m compares the two.
PROVENANCE_WATCH_FIRE_ENTRY_INTENT = "hypothesis_test_by_design"
if PROVENANCE_WATCH_FIRE_ENTRY_INTENT not in ENTRY_INTENTS_ASSERTABLE:
    raise AssertionError(
        "PROVENANCE_WATCH_FIRE_ENTRY_INTENT must be an assertable entry intent")

# D108 (migration 0043): the per-kind shape, one map per CHECK family, so the
# validator dispatches by KIND rather than by a two-way `watch_fire` boolean
# (a third kind falling into kind 1's arm by default was the census's finding).
# Each map's SQL twin is named beside it; test 1m compares them all.
# The corrected-fields CHECK's twin: kind 1 and kind 3 write all three keys.
PROVENANCE_CORRECTED_FIELDS_BY_KIND: dict[str, tuple[str, ...]] = {
    PROVENANCE_CORRECTION_KIND_FILL_UNSET: PROVENANCE_CORRECTED_FIELDS,
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE: PROVENANCE_WATCH_FIRE_CORRECTED_FIELDS,
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET: PROVENANCE_CORRECTED_FIELDS,
}
# The candidate-snapshot CHECK's (and the trigger's edit-1) bucket by kind.
PROVENANCE_CITED_BUCKET_BY_KIND: dict[str, str] = {
    PROVENANCE_CORRECTION_KIND_FILL_UNSET: "aplus",
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE: "watch",
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET: "watch",
}
# The recommendation-presence CHECK's twin: the kinds whose three
# recommendation columns are all NULL (a watch fire writes no
# daily_recommendations row); every other kind carries all three.
PROVENANCE_KINDS_CITING_NO_RECOMMENDATION: frozenset[str] = frozenset(
    {PROVENANCE_CORRECTION_KIND_WATCH_FIRE,
     PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET})
# The applied-value CHECK's origin literal by kind.
PROVENANCE_APPLIED_ORIGIN_BY_KIND: dict[str, str] = {
    PROVENANCE_CORRECTION_KIND_FILL_UNSET: "pipeline_aplus",
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE: PROVENANCE_WATCH_FIRE_ORIGIN,
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET: PROVENANCE_WATCH_FIRE_ORIGIN,
}
# The pre-value CHECK's shape by kind: UNSET (origin 'manual_off_pipeline',
# label and candidate null) or the labelled watch-manual pre-state (origin
# 'pipeline_watch_manual', a non-empty label, an integer candidate that is
# NOT the cited one).
PROVENANCE_PRE_STATE_UNSET = "unset"
PROVENANCE_PRE_STATE_WATCH_MANUAL_LABELLED = "watch_manual_labelled"
PROVENANCE_PRE_STATE_BY_KIND: dict[str, str] = {
    PROVENANCE_CORRECTION_KIND_FILL_UNSET: PROVENANCE_PRE_STATE_UNSET,
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE:
        PROVENANCE_PRE_STATE_WATCH_MANUAL_LABELLED,
    PROVENANCE_CORRECTION_KIND_WATCH_FIRE_FILL_UNSET: PROVENANCE_PRE_STATE_UNSET,
}
# Every by-kind map covers EXACTLY the kind set: a kind added without its
# entries fails at import, never as a KeyError inside a validator.
for _by_kind in (PROVENANCE_ADMISSION_TIERS_BY_KIND,
                 PROVENANCE_CORRECTED_FIELDS_BY_KIND,
                 PROVENANCE_CITED_BUCKET_BY_KIND,
                 PROVENANCE_APPLIED_ORIGIN_BY_KIND,
                 PROVENANCE_PRE_STATE_BY_KIND):
    if set(_by_kind) != PROVENANCE_CORRECTION_KINDS:
        raise AssertionError(
            "a provenance by-kind map must cover exactly "
            f"{sorted(PROVENANCE_CORRECTION_KINDS)}; got {sorted(_by_kind)}")
if not PROVENANCE_KINDS_CITING_NO_RECOMMENDATION <= PROVENANCE_CORRECTION_KINDS:
    raise AssertionError(
        "PROVENANCE_KINDS_CITING_NO_RECOMMENDATION names an unknown kind")
del _by_kind

# The seventh citation column (0039).  NULL on every ``last_word``,
# ``latch_ladder`` and ``last_fire`` row (kinds 2 and 3, 0042 and 0043);
# present -- a closed, versioned JSON blob the citation trigger binds -- on
# every ``latch_ladder_tier2`` row.
PROVENANCE_TIER2_EVIDENCE_FIELD = "cited_frozen_value_evidence_json"

# The five citation columns 0037 adds to ``provenance_corrections``.  The
# paired-NULL rule is stated ONCE, here, and consumed by the dataclass
# validator and by the tests; the citation trigger is its SQL twin.
PROVENANCE_LATCH_CITATION_FIELDS: tuple[str, ...] = (
    "cited_latch_link_id",
    "cited_latch_validity_intent_id",
    "cited_latch_place_intent_id",
    "cited_latch_broker_order_id",
    "cited_latch_probe_json",
)


# The FULL `daily_recommendations` column roster the frozen snapshot must
# carry (Codex R5 Minor 5). The snapshot is advertised as the WHOLE row and
# only three keys were ever enforced, so a three-key object satisfied both
# layers -- omitting `action_text`, the targets, the risk fields and the
# rationale, which are exactly the columns `upsert_recommendation` can rewrite
# underneath the citation. A checked-in manifest cannot read the live schema,
# so a drift test asserts this set EQUALS `PRAGMA table_info` (#11).
DAILY_RECOMMENDATION_SNAPSHOT_COLUMNS: frozenset[str] = frozenset({
    "id", "evaluation_run_id", "data_asof_date", "action_session_date",
    "ticker", "recommendation", "action_text", "entry_target", "stop_target",
    "shares", "risk_dollars", "risk_pct", "rationale",
})

# The status a cited hypothesis MUST have carried when the framework wrote the
# cited record. Mirrors the 0036 CHECK.
PROVENANCE_REQUIRED_HYPOTHESIS_STATUS: str = "active"


# The canonical audit-timestamp grammar, mirroring the GLOB CHECKs in
# migration 0036: `YYYY-MM-DDTHH:MM:SS` with an OPTIONAL `.` + 1-6 digits, a
# LITERAL `T`, no offset, no `Z`, no surrounding whitespace.
_PROVENANCE_TS_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?$")


def _require_audit_timestamp(name: str, value) -> None:
    """Every audit timestamp is PARSED, not merely ORDERED (Codex R2 M2).

    The 0036 ordering CHECKs are LEXICAL and this validator's comparisons are
    string comparisons, so before this guard a row carrying `aaa` / `bbb` /
    `ccc` / `zzz` as its four clock columns satisfied every ordering rule and
    was accepted at BOTH layers -- an audit row whose window is not a window.
    `applied_at` is the reachable one: it is a public parameter of
    ``correct_cohort_provenance``.
    """
    if not isinstance(value, str) or not _PROVENANCE_TS_RE.match(value):
        raise ValueError(
            f"{name} must be a canonical naive ISO timestamp "
            f"'YYYY-MM-DDTHH:MM:SS[.ffffff]'; got {value!r}")
    # THE 1900 FLOOR, MIRRORED (Codex R4 Major 1). Every 0036 timestamp CHECK
    # requires year >= 1900 and neither Python validator did, so a
    # schema-legal source value such as
    # `hypothesis_status_history.recorded_at='1899-01-01T00:00:00.000'` passed
    # parsing, the retrospective test and the margin -- preview said GO, and
    # the apply then died at the audit INSERT with an untyped IntegrityError
    # after having already updated the trade. Same floor, same layer order.
    if value[:4] < "1900":
        raise ValueError(
            f"{name} is before 1900 ({value!r}); the audit schema refuses it, "
            "so accepting it here would make a dry run approve an apply that "
            "cannot succeed")
    # HOUR 24 IS REFUSED EXPLICITLY. `datetime.fromisoformat` ACCEPTS
    # '2026-08-11T24:00:00' and NORMALISES it to 2026-08-12T00:00:00 -- so a
    # stamp would silently move by a calendar day -- while the 0036 GLOB CHECK
    # refuses it. Without this the two layers accept DIFFERENT sets, which is
    # the asymmetry these guards exist to remove.
    if value[11:13] > "23":
        raise ValueError(
            f"{name} carries hour {value[11:13]}; a clock produced no such "
            f"time and fromisoformat would silently roll it to the next day "
            f"({value!r})")
    from datetime import datetime as _datetime
    try:
        _datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(
            f"{name} matches the ISO shape but is not a real datetime: "
            f"{value!r}") from exc


def _require_utc_conversion(
    raw_name: str, raw: str, utc_name: str, utc: str,
) -> None:
    """The `_utc` value must BE the UTC conversion of its `_raw` sibling.

    Codex R5 Major 1. Both layers validated ordering WITHIN each clock domain
    and never established that the two domains describe the SAME INSTANTS -- so
    a row could shift both UTC values by hours, cite a different status window,
    satisfy every coverage and retrospective CHECK, and be reported CLEAN
    because the drift reader never recomputes the conversion. The audit row's
    entire warrant is that it holds true statements about its own evidence.

    Recomputed from the project's single declared local zone, so this cannot
    drift from the service's own normalization.
    """
    from datetime import datetime as _datetime
    from zoneinfo import ZoneInfo

    from swing.evaluation.dates import PIPELINE_LOCAL_TIMEZONE

    local = _datetime.fromisoformat(raw).replace(
        tzinfo=ZoneInfo(PIPELINE_LOCAL_TIMEZONE))
    expected = local.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
    if utc != expected.isoformat():
        raise ValueError(
            f"{utc_name} is {utc!r}, but {raw_name} {raw!r} converts from "
            f"{PIPELINE_LOCAL_TIMEZONE} to {expected.isoformat()!r}. The two "
            "clock columns must describe the SAME INSTANT; ordering within "
            "each domain does not establish that.")


def _require_extended_iso_date(name: str, value) -> None:
    """EXTENDED-form ``YYYY-MM-DD``, round-trip enforced.

    ``_require_iso_session_date`` checks ``len == 10`` and parseability, which
    is NOT enough here: ``date.fromisoformat('2026-W31-5')`` is a length-10
    WEEK date that parses to 2026-07-31, so it would slip through while every
    downstream ``[:10]`` prefix and lexical comparison reads ``2026-W31-5``.
    The SQL side already refuses it (``date('2026-W31-5')`` is NULL and the
    guard's ``IS NOT NULL`` predicate fires), so the mirror must too or the two
    layers disagree.
    """
    _require_iso_session_date(name, value)
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError(
            f"{name} must be EXTENDED-format YYYY-MM-DD; got {value!r}, which "
            f"parses to {parsed.isoformat()}")


def _require_value_envelope(
    name: str, raw, *, required_candidate_id: int | None = None,
    unset: bool = False, kind: str = PROVENANCE_CORRECTION_KIND_FILL_UNSET,
) -> None:
    """Mirror of the 0036 pre/applied value-envelope CHECKs (Codex R1 M3).

    An audit row whose value envelope does not describe its own correction is
    the failure this arc exists to stop, and these two columns were
    unconstrained TEXT that nothing ever parsed. ``unset`` asserts the PRE
    state the surface requires as its precondition; otherwise the APPLIED
    envelope must name the candidate the row CITES.

    Key PRESENCE is required, not merely a non-None read -- a missing key and
    a JSON null are indistinguishable through ``json_extract``, which is the
    same existence-is-not-completeness trap the snapshot CHECKs were rewritten
    for.
    """
    env = _provenance_snapshot_dict(name, raw)
    missing = set(PROVENANCE_CORRECTED_FIELDS) - set(env)
    if missing:
        raise ValueError(
            f"{name} is missing {sorted(missing)}; it must carry all three "
            "cohort keys, because the correction writes all three together")
    if kind not in PROVENANCE_CORRECTION_KINDS:
        raise ValueError(
            f"correction_kind {kind!r} is not one of "
            f"{sorted(PROVENANCE_CORRECTION_KINDS)}")
    # D108 (0043): the arm is chosen by KIND through the by-kind maps -- the
    # PRE side by the kind's pre-state, the APPLIED side by its origin -- so a
    # new kind takes the arm its CHECKs name, never kind 1's by default.
    if unset:
        watch_arm = (PROVENANCE_PRE_STATE_BY_KIND[kind]
                     == PROVENANCE_PRE_STATE_WATCH_MANUAL_LABELLED)
    else:
        watch_arm = (PROVENANCE_APPLIED_ORIGIN_BY_KIND[kind]
                     == PROVENANCE_WATCH_FIRE_ORIGIN)
    if watch_arm:
        # D104 (0042): the watch-manual envelope rules, the table CHECKs'
        # twin -- kind 2 on both sides, and kind 3's APPLIED side (0043:
        # kind 3's applied arm is kind 2's predicate).
        if env["trades.trade_origin"] != PROVENANCE_WATCH_FIRE_ORIGIN:
            if kind != PROVENANCE_CORRECTION_KIND_WATCH_FIRE:
                raise ValueError(
                    f"{name}['trades.trade_origin'] is "
                    f"{env['trades.trade_origin']!r}; a {kind} correction "
                    f"applies the {PROVENANCE_WATCH_FIRE_ORIGIN!r} origin")
            raise ValueError(
                f"{name}['trades.trade_origin'] is "
                f"{env['trades.trade_origin']!r}; a watch-fire relabel keeps "
                f"the {PROVENANCE_WATCH_FIRE_ORIGIN!r} origin on both sides")
        label = env["trades.hypothesis_label"]
        if not isinstance(label, str) or not label.strip():
            raise ValueError(
                f"{name}['trades.hypothesis_label'] must be a non-empty "
                f"string; got {label!r}")
        cid = env["trades.candidate_id"]
        if not isinstance(cid, int) or isinstance(cid, bool):
            raise ValueError(
                f"{name}['trades.candidate_id'] must be an integer; got "
                f"{cid!r}")
        if unset:
            if cid == required_candidate_id:
                raise ValueError(
                    f"{name}['trades.candidate_id'] is the cited candidate "
                    f"{cid}: a relabel that does not MOVE the anchor is not a "
                    "fire relabel")
        elif cid != required_candidate_id:
            raise ValueError(
                f"{name}['trades.candidate_id'] is {cid!r} but this row CITES "
                f"candidate {required_candidate_id}")
        return
    if unset:
        # The UNSET pre-state: kind 1's arm, and kind 3's (0043).
        if env["trades.trade_origin"] != "manual_off_pipeline":
            raise ValueError(
                f"{name}['trades.trade_origin'] is "
                f"{env['trades.trade_origin']!r}; the pre-state must be the "
                "UNSET 'manual_off_pipeline' this surface requires")
        for key in ("trades.hypothesis_label", "trades.candidate_id"):
            if env[key] is not None:
                raise ValueError(
                    f"{name}[{key!r}] is {env[key]!r}; the pre-state must be "
                    "unset (null) -- this surface FILLS empty provenance")
        return
    if env["trades.trade_origin"] != "pipeline_aplus":
        raise ValueError(
            f"{name}['trades.trade_origin'] is "
            f"{env['trades.trade_origin']!r}; V1 corrects `aplus` candidates "
            "only, so 'pipeline_aplus' is the only truthful applied origin")
    if env["trades.candidate_id"] != required_candidate_id:
        raise ValueError(
            f"{name}['trades.candidate_id'] is "
            f"{env['trades.candidate_id']!r} but this row CITES candidate "
            f"{required_candidate_id}")
    for key in ("trades.hypothesis_label", "trades.trade_origin"):
        if not isinstance(env[key], str) or not env[key]:
            raise ValueError(
                f"{name}[{key!r}] must be a non-empty string; got "
                f"{env[key]!r}")


def _provenance_snapshot_dict(name: str, raw) -> dict:
    if not isinstance(raw, str):
        raise ValueError(
            f"{name} must be a JSON str; got {type(raw).__name__}")
    try:
        env = json.loads(raw)
    except ValueError as exc:
        raise ValueError(f"{name} is not valid JSON: {raw!r}") from exc
    if not isinstance(env, dict):
        raise ValueError(
            f"{name} must be a JSON OBJECT; got {type(env).__name__}")
    return env


def _require_snapshot_fields(name: str, env: dict, expected: dict) -> None:
    """Every key must be PRESENT and equal -- existence != completeness.

    The SQL twin's failure mode is why this loops over the WHOLE roster rather
    than checking the id alone: ``json_extract('{}', '$.id')`` is NULL,
    ``NULL = x`` is NULL, and a SQLite CHECK PASSES on NULL, so a guard on
    ``$.id`` alone accepted the partial object ``{"id": 172}``.
    """
    for key, want in expected.items():
        if key not in env:
            raise ValueError(
                f"{name} is missing required key {key!r}; a snapshot that does "
                "not describe the row it is filed under cannot be constructed")
        got = env[key]
        if got != want:
            raise ValueError(
                f"{name}[{key!r}] is {got!r} but this row declares {want!r}; "
                "the snapshot must BE the record this correction anchored on")


@dataclass(frozen=True)
class LatchOrderMandateLink:
    """One BROKER-ACCEPTED latch order, with the fire's FROZEN values.

    Minted by a TRIGGER at acceptance (migration 0037), never by a service
    hook: a hook in ``record_intent`` or in the route is skippable and
    invisible to a raw INSERT, and a trigger cannot be bypassed by any writer.

    ``frozen_pivot`` / ``frozen_invalidation`` are NULLABLE BY CONSTRUCTION.
    ``candidates.pivot`` and ``candidates.initial_stop`` are unconstrained REAL
    columns, so a junk fire is representable; the minting trigger guards each
    copy with a ``CASE`` and lands NULL rather than ABORTING the operator's
    acceptance record.  Cohort bookkeeping must never block a money-bearing
    operation (0036:26-38); admission later refuses
    ``frozen_value_unavailable``.
    COHORT-GUARD REFUSES: LABEL -- the mint lands NULL frozen values and
    the LEDGER WRITE succeeds; the admission is what refuses later.

    THERE IS NO CAP FIELD.  The buy-zone cap is a pure function of the frozen
    pivot, so storing it would duplicate arithmetic into SQL and carry a false
    "frozen" claim.
    """

    link_id: int | None
    validity_intent_id: int
    place_intent_id: int
    candidate_id: int
    evaluation_run_id: int
    ticker: str
    detection_date: str
    broker_order_id: str
    frozen_pivot: float | None
    frozen_invalidation: float | None
    actual_quantity: int | None
    freeze_tier: str
    linked_at: str

    def __post_init__(self) -> None:
        if self.freeze_tier not in LATCH_FREEZE_TIERS:
            raise ValueError(
                f"freeze_tier {self.freeze_tier!r} is not one of "
                f"{sorted(LATCH_FREEZE_TIERS)}; the enum is TWO-VALUED under "
                "single-state and gap_era_reconstructed travels with the era "
                "model to 22-A2")
        _require_extended_iso_date("detection_date", self.detection_date)
        if not self.ticker.strip():
            raise ValueError("ticker must be non-empty")
        if not self.broker_order_id.strip():
            raise ValueError("broker_order_id must be non-empty")
        for name in ("frozen_pivot", "frozen_invalidation"):
            value = getattr(self, name)
            if value is not None and not value > 0:
                raise ValueError(f"{name} must be > 0 or NULL, got {value!r}")
        if self.actual_quantity is not None and self.actual_quantity <= 0:
            raise ValueError("actual_quantity must be > 0 or NULL")


@dataclass(frozen=True)
class ProvenanceCorrection:
    """One audited cohort-key correction. APPEND-ONLY; one row per trade.

    Every ``cited_*`` column is the evidence rule made structural: the schema
    refuses a correction that does not name the records its values derive from.
    """

    provenance_correction_id: int | None
    trade_id: int
    entry_fill_id: int | None
    entry_fill_id_at_correction: int
    entry_fill_snapshot_json: str
    cited_candidate_id: int
    # NULL on a kind-2 (watch_fire_relabel, 0042, F3 = A) or kind-3
    # (watch_fire_fill_unset, 0043) row ONLY: the kinds citing no
    # recommendation.
    cited_daily_recommendation_id: int | None
    cited_evaluation_run_id: int
    cited_hypothesis_id: int
    cited_hypothesis_status_history_id: int
    cited_hypothesis_status_at_record: str
    cited_pipeline_finished_ts_raw: str
    cited_run_ts_utc: str
    cited_status_window_upper_utc: str
    cited_pipeline_run_id: int
    cited_pipeline_run_snapshot_json: str
    cited_hypothesis_status_recorded_at: str
    cited_hypothesis_status_effective_from: str
    cited_hypothesis_status_effective_to: str | None
    cited_hypothesis_name_at_correction: str
    cited_candidate_action_session_date: str
    cited_recommendation_action_session_date: str | None
    entry_fill_session_date: str
    cited_run_ts_raw: str
    cited_recommendation_snapshot_json: str | None
    cited_candidate_snapshot_json: str
    derivation_rule_version: str
    pre_value_json: str
    applied_value_json: str
    corrected_fields_json: str
    applied_at: str
    applied_by: str
    correction_reason: str
    risk_policy_id_at_correction: int | None = None
    # --- 22-A (migration 0037). SIX columns: ONE non-NULL tier plus FIVE
    # nullable citation fields. Defaults keep every existing construction site
    # -- and the whole Demand-C suite -- unchanged, which is what makes the
    # widening ADDITIVE at the Python layer as well as at the schema.
    admission_tier: str = PROVENANCE_ADMISSION_TIER_LAST_WORD
    cited_latch_link_id: int | None = None
    cited_latch_validity_intent_id: int | None = None
    cited_latch_place_intent_id: int | None = None
    cited_latch_broker_order_id: str | None = None
    cited_latch_probe_json: str | None = None
    # --- 22-A2 (migration 0039): the seventh citation column.
    cited_frozen_value_evidence_json: str | None = None
    # --- D104 (migration 0042): the correction KIND, the LAST column.
    correction_kind: str = PROVENANCE_CORRECTION_KIND_FILL_UNSET

    def __post_init__(self) -> None:
        # D104 (0042): the KIND, its tier coupling and its recommendation
        # citation presence -- the twins of the kind CHECK, the coupling CHECK
        # and the presence CHECK.
        if self.correction_kind not in PROVENANCE_CORRECTION_KINDS:
            raise ValueError(
                f"correction_kind {self.correction_kind!r} is not one of "
                f"{sorted(PROVENANCE_CORRECTION_KINDS)}")
        # D108 (0043): the kind dispatches through the by-kind maps (the
        # CHECK families' twins), never a two-way boolean.
        cites_no_recommendation = (
            self.correction_kind in PROVENANCE_KINDS_CITING_NO_RECOMMENDATION)
        rec_triple = {
            "cited_daily_recommendation_id":
                self.cited_daily_recommendation_id,
            "cited_recommendation_action_session_date":
                self.cited_recommendation_action_session_date,
            "cited_recommendation_snapshot_json":
                self.cited_recommendation_snapshot_json,
        }
        if cites_no_recommendation:
            present = sorted(k for k, v in rec_triple.items() if v is not None)
            if present:
                raise ValueError(
                    f"a {self.correction_kind} row cites no recommendation; "
                    f"it carries {present}")
        else:
            absent = sorted(k for k, v in rec_triple.items() if v is None)
            if absent:
                raise ValueError(
                    f"a fill_unset_provenance row must cite its "
                    f"today_decision recommendation; {absent} missing")
        for fname in (
            "cited_candidate_action_session_date",
            "entry_fill_session_date",
        ):
            _require_extended_iso_date(fname, getattr(self, fname))
        if self.cited_recommendation_action_session_date is not None:
            _require_extended_iso_date(
                "cited_recommendation_action_session_date",
                self.cited_recommendation_action_session_date)
        for fname in (
            "cited_run_ts_raw",
            "cited_pipeline_finished_ts_raw",
            "cited_run_ts_utc",
            "cited_status_window_upper_utc",
            "cited_hypothesis_status_recorded_at",
            "cited_hypothesis_status_effective_from",
            "applied_at",
        ):
            _require_audit_timestamp(fname, getattr(self, fname))
        if self.cited_hypothesis_status_effective_to is not None:
            _require_audit_timestamp(
                "cited_hypothesis_status_effective_to",
                self.cited_hypothesis_status_effective_to)
        # CONTEMPORANEITY, mirrored. The SQL CHECK makes a post-dating row
        # un-INSERTable; this makes it un-CONSTRUCTIBLE.
        if (self.cited_candidate_action_session_date
                > self.entry_fill_session_date):
            raise ValueError(
                "cited_candidate_action_session_date "
                f"{self.cited_candidate_action_session_date} POST-DATES the "
                f"entry fill session {self.entry_fill_session_date}")
        if (self.cited_recommendation_action_session_date is not None
                and self.cited_recommendation_action_session_date
                > self.entry_fill_session_date):
            raise ValueError(
                "cited_recommendation_action_session_date "
                f"{self.cited_recommendation_action_session_date} POST-DATES "
                f"the entry fill session {self.entry_fill_session_date}")
        if self.cited_run_ts_raw > self.cited_pipeline_finished_ts_raw:
            raise ValueError(
                "cited_run_ts_raw must not exceed "
                "cited_pipeline_finished_ts_raw (both naive LOCAL)")
        if self.cited_run_ts_utc > self.cited_status_window_upper_utc:
            raise ValueError(
                "cited_run_ts_utc must not exceed "
                "cited_status_window_upper_utc (both naive UTC)")
        # `recorded_at` is naive UTC, so it is compared against the UTC bound
        # and NEVER against the raw local one -- that comparison is wrong by
        # the local UTC offset (ten hours on this box).
        if self.cited_hypothesis_status_recorded_at > self.cited_run_ts_utc:
            raise ValueError(
                "cited_hypothesis_status_recorded_at "
                f"{self.cited_hypothesis_status_recorded_at} post-dates "
                f"cited_run_ts_utc {self.cited_run_ts_utc}: the status "
                "interval was NOT on record when the framework wrote the "
                "cited record, so it is a retrospective assertion (migration "
                "0017 backdated its seeds this way)")
        # The cited interval must COVER the frozen window it is cited as
        # covering (Codex R1 Major 4). The FK pins WHICH row was cited and
        # does nothing about that row CHANGING, and
        # `update_close_open_interval` rewrites `effective_to` IN PLACE on
        # every supported transition.
        # SECOND GRANULARITY, STRICT AT BOTH ENDS -- the EXACT comparison the
        # 0036 CHECKs make (Codex R3 Major 2). A lexical comparison across
        # differing fractional precisions is wrong:
        # '2026-08-11T03:44:45.0' > '2026-08-11T03:44:45' is True although
        # they are the SAME INSTANT. Truncating removes the precision axis;
        # STRICT is the conservative direction, since an interval starting or
        # ending inside the window's own boundary second has not been shown to
        # cover it.
        if (self.cited_hypothesis_status_effective_from[:19]
                >= self.cited_run_ts_utc[:19]):
            raise ValueError(
                "cited_hypothesis_status_effective_from "
                f"{self.cited_hypothesis_status_effective_from} does not begin "
                f"strictly before the window start {self.cited_run_ts_utc}, so "
                "the cited interval does not cover the window it is cited as "
                "covering")
        if (self.cited_hypothesis_status_effective_to is not None
                and self.cited_hypothesis_status_effective_to[:19]
                <= self.cited_status_window_upper_utc[:19]):
            raise ValueError(
                "cited_hypothesis_status_effective_to "
                f"{self.cited_hypothesis_status_effective_to} ends at or "
                f"before the window end {self.cited_status_window_upper_utc}, "
                "so the cited interval does not cover the whole window")
        _require_utc_conversion(
            "cited_run_ts_raw", self.cited_run_ts_raw,
            "cited_run_ts_utc", self.cited_run_ts_utc)
        _require_utc_conversion(
            "cited_pipeline_finished_ts_raw",
            self.cited_pipeline_finished_ts_raw,
            "cited_status_window_upper_utc",
            self.cited_status_window_upper_utc)
        # THE 22-A TIER AND ITS PAIRED-NULL RULE, mirrored (#11). The schema
        # states it in the citation trigger; a RAW conn.execute never
        # constructs this dataclass, and a caller building one never touches
        # the trigger -- so a row incoherent in one layer must be rejected by
        # the other, or the two layers accept different sets.
        if self.admission_tier not in PROVENANCE_ADMISSION_TIERS:
            raise ValueError(
                f"admission_tier {self.admission_tier!r} is not one of "
                f"{sorted(PROVENANCE_ADMISSION_TIERS)}")
        allowed = PROVENANCE_ADMISSION_TIERS_BY_KIND[self.correction_kind]
        if self.admission_tier not in allowed:
            raise ValueError(
                f"admission_tier {self.admission_tier!r} does not admit a "
                f"{self.correction_kind!r} row; the coupled tiers are "
                f"{sorted(allowed)}")
        cited = {
            name: getattr(self, name)
            for name in PROVENANCE_LATCH_CITATION_FIELDS
        }
        # THE THREE-WAY PAIRED rule (22-A2): last_word -> the five latch
        # citations AND the seventh NULL; latch_ladder -> the five present and
        # the seventh NULL; latch_ladder_tier2 -> all six present.
        seventh = getattr(self, PROVENANCE_TIER2_EVIDENCE_FIELD)
        # last_fire (kinds 2 and 3) carries no latch citation, exactly as
        # last_word.
        if self.admission_tier in (PROVENANCE_ADMISSION_TIER_LAST_WORD,
                                   PROVENANCE_ADMISSION_TIER_LAST_FIRE):
            present = sorted(k for k, v in cited.items() if v is not None)
            if seventh is not None:
                present.append(PROVENANCE_TIER2_EVIDENCE_FIELD)
            if present:
                raise ValueError(
                    f"admission_tier {self.admission_tier!r} carries latch "
                    f"citations {present}: the tier a row claims and the "
                    "evidence it carries may not disagree")
        else:
            if self.admission_tier == PROVENANCE_ADMISSION_TIER_LATCH_TIER2:
                cited[PROVENANCE_TIER2_EVIDENCE_FIELD] = seventh
            elif seventh is not None:
                raise ValueError(
                    f"admission_tier {self.admission_tier!r} carries "
                    f"{PROVENANCE_TIER2_EVIDENCE_FIELD}: frozen-value evidence "
                    "belongs only to a latch_ladder_tier2 row (an escaped rung "
                    "9); the tier a row claims and the evidence it carries may "
                    "not disagree")
            absent = sorted(k for k, v in cited.items() if v is None)
            if absent:
                raise ValueError(
                    f"admission_tier {self.admission_tier!r} is missing "
                    f"{absent}: an admission whose evidence cannot be produced "
                    "is indistinguishable at audit from an unchecked one")
        if self.applied_by != PROVENANCE_CORRECTION_APPLIED_BY:
            raise ValueError(
                "applied_by must be "
                f"{PROVENANCE_CORRECTION_APPLIED_BY!r}; got "
                f"{self.applied_by!r}")
        if (self.cited_hypothesis_status_at_record
                != PROVENANCE_REQUIRED_HYPOTHESIS_STATUS):
            raise ValueError(
                "cited_hypothesis_status_at_record must be "
                f"{PROVENANCE_REQUIRED_HYPOTHESIS_STATUS!r}; got "
                f"{self.cited_hypothesis_status_at_record!r}")
        for fname in ("correction_reason", "derivation_rule_version",
                      "cited_hypothesis_name_at_correction"):
            val = getattr(self, fname)
            if not isinstance(val, str) or not val.strip():
                raise ValueError(f"{fname} must be a non-empty string")
        if (self.entry_fill_id is not None
                and self.entry_fill_id != self.entry_fill_id_at_correction):
            raise ValueError(
                f"entry_fill_id {self.entry_fill_id} must name the same fill "
                f"as entry_fill_id_at_correction "
                f"{self.entry_fill_id_at_correction}")
        try:
            fields = json.loads(self.corrected_fields_json)
        except ValueError as exc:
            raise ValueError(
                "corrected_fields_json is not valid JSON: "
                f"{self.corrected_fields_json!r}") from exc
        # EXACTLY the three coupled fields, IN ORDER (Codex R1 Major 3). A
        # SUBSET rule accepted a row claiming ONE corrected field while the
        # service always writes all three, so the audit row could assert a
        # partial cohort assignment that cannot have happened.
        expected_fields = PROVENANCE_CORRECTED_FIELDS_BY_KIND[
            self.correction_kind]
        if list(fields) != list(expected_fields):
            raise ValueError(
                f"corrected_fields_json must be exactly "
                f"{list(expected_fields)} in order; got {fields!r}")
        _require_value_envelope(
            "applied_value_json", self.applied_value_json,
            required_candidate_id=self.cited_candidate_id,
            kind=self.correction_kind)
        _require_value_envelope(
            "pre_value_json", self.pre_value_json, unset=True,
            required_candidate_id=self.cited_candidate_id,
            kind=self.correction_kind)
        if not cites_no_recommendation:
            self._validate_recommendation_snapshot()
        self._validate_remaining_snapshots()

    def _validate_recommendation_snapshot(self) -> None:
        rec = _provenance_snapshot_dict(
            "cited_recommendation_snapshot_json",
            self.cited_recommendation_snapshot_json)
        # THE WHOLE ROW, not the three keys the ID checks happen to name
        # (Codex R5 Minor 5). The snapshot is advertised as a full-row freeze
        # and a three-key object satisfied both layers, omitting exactly the
        # columns `upsert_recommendation` can rewrite underneath the citation.
        if set(rec) != set(DAILY_RECOMMENDATION_SNAPSHOT_COLUMNS):
            missing = sorted(DAILY_RECOMMENDATION_SNAPSHOT_COLUMNS - set(rec))
            extra = sorted(set(rec) - DAILY_RECOMMENDATION_SNAPSHOT_COLUMNS)
            raise ValueError(
                "cited_recommendation_snapshot_json must carry EXACTLY the "
                f"daily_recommendations column set; missing {missing}, "
                f"unexpected {extra}")
        _require_snapshot_fields(
            "cited_recommendation_snapshot_json", rec, {
                "id": self.cited_daily_recommendation_id,
                "evaluation_run_id": self.cited_evaluation_run_id,
                "action_session_date":
                    self.cited_recommendation_action_session_date,
            })

    def _validate_remaining_snapshots(self) -> None:
        pipe = _provenance_snapshot_dict(
            "cited_pipeline_run_snapshot_json",
            self.cited_pipeline_run_snapshot_json)
        _require_snapshot_fields(
            "cited_pipeline_run_snapshot_json", pipe, {
                "id": self.cited_pipeline_run_id,
                "evaluation_run_id": self.cited_evaluation_run_id,
                "state": "complete",
                # The RAW column, because the snapshot is the pipeline row
                # verbatim and the normalized bound is a different clock
                # domain.
                "finished_ts": self.cited_pipeline_finished_ts_raw,
            })
        cand = _provenance_snapshot_dict(
            "cited_candidate_snapshot_json",
            self.cited_candidate_snapshot_json)
        _require_snapshot_fields(
            "cited_candidate_snapshot_json", cand, {
                "id": self.cited_candidate_id,
                "evaluation_run_id": self.cited_evaluation_run_id,
                # the cited bucket by kind: the snapshot CHECK's twin
                "bucket": PROVENANCE_CITED_BUCKET_BY_KIND[self.correction_kind],
            })
        if not isinstance(cand.get("criteria"), list):
            raise ValueError(
                "cited_candidate_snapshot_json['criteria'] must be a list; "
                "the criteria are what the derived label is a function of")
        fill = _provenance_snapshot_dict(
            "entry_fill_snapshot_json", self.entry_fill_snapshot_json)
        _require_snapshot_fields(
            "entry_fill_snapshot_json", fill, {
                "fill_id": self.entry_fill_id_at_correction,
                "trade_id": self.trade_id,
                "action": "entry",
            })
        fill_dt = fill.get("fill_datetime")
        if (not isinstance(fill_dt, str)
                or fill_dt[:10] != self.entry_fill_session_date):
            raise ValueError(
                "entry_fill_snapshot_json['fill_datetime'] must be a string "
                f"whose date prefix is {self.entry_fill_session_date}; got "
                f"{fill_dt!r}")


# Arc 22-B (migration 0040) -- `entry_intent_attestations`, the Python mirror
# of EVERY table CHECK (#11: CHECK + constant + __post_init__ in one task).
ATTESTATION_ADMISSION_TIERS: frozenset[str] = frozenset(
    {"structural", "contemporaneous_record"})
ATTESTATION_PLACEMENT_SOURCES: frozenset[str] = frozenset(
    {"schwab_envelope", "entry_date_fallback"})
ATTESTATION_ADMITTED_LEGS: frozenset[str] = frozenset({"telemetry", "deployment"})
ATTESTATION_TERMINAL_RUNGS: frozenset[str] = frozenset(
    {"invalidation", "criteria_lapsed", "horizon", "declined"})
# The 21-B instrument's deployment session: the SQL literal of 0040's leg-2
# bind, mirrored (the service's INSTRUMENT_DEPLOYMENT_SESSION carries its
# derivation; a drift test asserts the three agree).
ATTESTATION_DEPLOYMENT_SESSION_BOUND = "2026-08-03"


def _attestation_date_ok(value: object) -> bool:
    """0040's date idiom: length 10, parses, round-trips, year 1..9999."""
    if not isinstance(value, str) or len(value) != 10:
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _attestation_iso_seconds_ok(value: object) -> bool:
    """0040's `outcome_known_at` idiom: `YYYY-MM-DDTHH:MM:SS`, valid."""
    if not isinstance(value, str) or len(value) != 19:
        return False
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return False
    return parsed.strftime("%Y-%m-%dT%H:%M:%S") == value


def _reject_json_constant(name: str) -> object:
    raise ValueError(f"non-standard JSON constant {name}")


def _json_of_type(value: object, kind: type) -> bool:
    """The Python mirror of 0040's `json_valid` CHECKs (plus the column's
    type). Codex R8-1: plain `json.loads` accepts `NaN` / `Infinity` /
    `-Infinity`, which SQLite's `json_valid` REJECTS, so they are refused here
    too (measured: the only divergence over the probed inputs)."""
    if not isinstance(value, str):
        return False
    try:
        return isinstance(
            json.loads(value, parse_constant=_reject_json_constant), kind)
    except ValueError:
        return False


@dataclass(frozen=True)
class EntryIntentAttestation:
    """One row of `entry_intent_attestations` (Arc 22-B, migration 0040).

    Its SCHEMA IS THE EVIDENCE RULE; this __post_init__ mirrors every table
    CHECK so a malformed row is refused in Python before SQL sees it. The row
    carries NO P&L, MFE or MAE (running state is not evidence).
    """

    attestation_id: int | None
    trade_id: int
    assigned_value: str
    admission_tier: str
    trade_entry_date: str
    entry_fill_id: int | None
    entry_fill_id_at_assignment: int
    entry_broker_order_id: str | None
    placement_session: str | None
    placement_session_source: str | None
    admitted_leg: str | None
    leg_evidence_json: str | None
    cited_latch_link_id: int | None
    cited_latch_terminal_rung: str | None
    cited_latch_terminal_session: str | None
    cited_latch_probe_json: str | None
    cited_fields_json: str
    cited_text_snapshot_json: str
    audit_trail_checked_at: str
    corrections_touching_cited_fields: int
    outcome_known_at: str | None
    reason: str
    applied_at: str
    applied_by: str

    def __post_init__(self) -> None:  # noqa: C901 -- one branch per CHECK
        def bad(msg: str) -> None:
            raise ValueError(f"EntryIntentAttestation: {msg}")

        if self.attestation_id is not None and not self.attestation_id > 0:
            bad("attestation_id must be > 0")
        if self.assigned_value != UNINTENDED_EXECUTION:
            bad(f"assigned_value must be {UNINTENDED_EXECUTION!r}")
        if self.admission_tier not in ATTESTATION_ADMISSION_TIERS:
            bad(f"admission_tier must be one of {sorted(ATTESTATION_ADMISSION_TIERS)}")
        if not _attestation_date_ok(self.trade_entry_date):
            bad("trade_entry_date must be a valid YYYY-MM-DD")
        if self.entry_fill_id_at_assignment is None:
            bad("entry_fill_id_at_assignment is required")
        if (self.entry_fill_id is not None
                and self.entry_fill_id != self.entry_fill_id_at_assignment):
            bad("entry_fill_id must be NULL or equal entry_fill_id_at_assignment")
        if (self.placement_session is not None
                and not _attestation_date_ok(self.placement_session)):
            bad("placement_session must be a valid YYYY-MM-DD")
        if (self.placement_session_source is not None
                and self.placement_session_source not in ATTESTATION_PLACEMENT_SOURCES):
            bad("placement_session_source is not a known source")
        if (self.admitted_leg is not None
                and self.admitted_leg not in ATTESTATION_ADMITTED_LEGS):
            bad("admitted_leg must be telemetry or deployment")
        for name in ("leg_evidence_json", "cited_latch_probe_json"):
            v = getattr(self, name)
            if v is not None and not _json_of_type(v, object):
                bad(f"{name} must be valid JSON")
        if (self.cited_latch_terminal_rung is not None
                and self.cited_latch_terminal_rung not in ATTESTATION_TERMINAL_RUNGS):
            bad("cited_latch_terminal_rung must be a death rung")
        if (self.cited_latch_terminal_session is not None
                and not _attestation_date_ok(self.cited_latch_terminal_session)):
            bad("cited_latch_terminal_session must be a valid YYYY-MM-DD")
        if not _json_of_type(self.cited_fields_json, list) or not json.loads(
                self.cited_fields_json):
            bad("cited_fields_json must be a non-empty JSON array")
        if not _json_of_type(self.cited_text_snapshot_json, dict):
            bad("cited_text_snapshot_json must be a JSON object")
        if self.corrections_touching_cited_fields != 0:
            bad("corrections_touching_cited_fields must be 0")
        if (self.outcome_known_at is not None
                and not _attestation_iso_seconds_ok(self.outcome_known_at)):
            bad("outcome_known_at must be YYYY-MM-DDTHH:MM:SS")
        if not isinstance(self.reason, str) or not self.reason.strip():
            bad("reason must be non-blank")
        for name in ("audit_trail_checked_at", "applied_at", "applied_by"):
            if getattr(self, name) is None:
                bad(f"{name} is required")
        structural = (
            self.admission_tier == "structural"
            and self.cited_latch_link_id is not None
            and self.cited_latch_terminal_rung is not None
            and self.cited_latch_terminal_session is not None
            and self.cited_latch_probe_json is not None
            and self.placement_session is None
            and self.placement_session_source is None
            and self.admitted_leg is None
            and self.leg_evidence_json is None)
        tier2 = (
            self.admission_tier == "contemporaneous_record"
            and self.cited_latch_link_id is None
            and self.cited_latch_terminal_rung is None
            and self.cited_latch_terminal_session is None
            and self.cited_latch_probe_json is None
            and self.placement_session is not None
            and self.placement_session_source is not None
            and self.admitted_leg is not None
            and self.leg_evidence_json is not None)
        if not (structural or tier2):
            bad("the tier's columns are not the paired set (structural XOR tier 2)")
        if (self.cited_latch_terminal_session is not None
                and not self.cited_latch_terminal_session < self.trade_entry_date):
            bad("the cited death must be strictly BEFORE the entry session")
        # RULING R6-1: trg_eia_tier2's `placement_session <= trade_entry_date`
        # twin (tier 2 only: placement is NULL on structural by the paired
        # CHECK). Bytewise, sound because both are shape-checked above.
        if (self.placement_session is not None
                and not self.placement_session <= self.trade_entry_date):
            bad("the placement session must not be after the trade's entry "
                "session")
        if (self.admitted_leg == "deployment"
                and not self.placement_session < ATTESTATION_DEPLOYMENT_SESSION_BOUND):
            bad("the deployment leg requires placement before 2026-08-03")
        if (self.outcome_known_at is not None
                and not self.trade_entry_date < self.outcome_known_at[:10]):
            bad("the outcome must be on a session AFTER the entry")
