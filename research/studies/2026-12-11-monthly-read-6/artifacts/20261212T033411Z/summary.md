# Shadow-expectancy engine - summary

Mechanical-ruleset SHADOW evidence (NOT live hand-traded counts; spec 1).

## OHLC epsilon-clamp (reader-side; log untouched; brief 2b)
  clamped_bar_count=233 clamped_bar_events=932 (<= 1.0% shape tolerance)
    ADEA 2026-07-13 clamp=0.9754%
    AMBP 2026-08-20 clamp=0.1905%
    AMBP 2026-08-26 clamp=0.3824%
    AMN 2026-07-13 clamp=0.0294%
    AMN 2026-07-16 clamp=0.1900%
    AMN 2026-08-19 clamp=0.4530%
    APLE 2026-07-16 clamp=0.1928%
    ARKG 2026-08-07 clamp=0.2091%
    ARKG 2026-08-20 clamp=0.1364%
    ARMK 2026-08-19 clamp=0.1589%
    ARMK 2026-08-31 clamp=0.1421%
    ARX 2026-11-19 clamp=0.0252%
    ASH 2026-08-06 clamp=0.7935%
    ASH 2026-08-18 clamp=0.0272%
    ASH 2026-08-20 clamp=0.0137%
    ATEN 2026-08-07 clamp=0.2347%
    AVTR 2026-10-14 clamp=0.0637%
    BAX 2026-08-17 clamp=0.1158%
    BAX 2026-09-22 clamp=0.2280%
    BCS 2026-08-19 clamp=0.0037%

## Denominator funnel (detection-level)
total_detections=13345 collapsed_duplicate=10676 unique_signals=2669

## Unattributed signals (pre-/non-attribution; spec 7.1)
  no_candidate_join=0
  matched_no_hypothesis=0
  multi_match=0
  inconsistent_detection_series=0
  total_unattributed=0

## A+ baseline
HEADLINE realistic closed-only mean R=-0.590 (n=7)
  closed_only: realistic=-0.590 favorable=-0.580 (n=7)
  mtm_at_horizon: realistic=-0.590 favorable=-0.580 (n=7)
  forced_exit_at_horizon_open: realistic=-0.590 favorable=-0.580 (n=7)
  stop_level_adverse: realistic=-0.590 favorable=-0.580 (n=7)
win rate (closed-only) 1/7
trigger rate 7/13; per-signal expectancy [realistic]=-0.318
entry_bar_weak_close (intraday-touch entries) = 4

## Broad-watch baseline
HEADLINE realistic closed-only mean R=-0.322 (n=1484)
  closed_only: realistic=-0.322 favorable=-0.223 (n=1484)
  mtm_at_horizon: realistic=-0.260 favorable=-0.167 (n=1573)
  forced_exit_at_horizon_open: realistic=-0.260 favorable=-0.167 (n=1573)
  stop_level_adverse: realistic=-0.310 favorable=-0.217 (n=1573)
win rate (closed-only) 355/1484
trigger rate 1573/2419; per-signal expectancy [realistic]=-0.169
entry_bar_weak_close (intraday-touch entries) = 893

## Near-A+ defensible: extension test
HEADLINE realistic closed-only mean R=0.098 (n=17)
  closed_only: realistic=0.098 favorable=0.108 (n=17)
  mtm_at_horizon: realistic=0.062 favorable=0.071 (n=19)
  forced_exit_at_horizon_open: realistic=0.062 favorable=0.071 (n=19)
  stop_level_adverse: realistic=-0.018 favorable=-0.008 (n=19)
win rate (closed-only) 8/17
trigger rate 19/26; per-signal expectancy [realistic]=0.045
entry_bar_weak_close (intraday-touch entries) = 10

