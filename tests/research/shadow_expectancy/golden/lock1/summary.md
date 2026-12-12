# Shadow-expectancy engine - summary

Mechanical-ruleset SHADOW evidence (NOT live hand-traded counts; spec 1).

## OHLC epsilon-clamp (reader-side; log untouched; brief 2b)
  clamped_bar_count=25 clamped_bar_events=25 (<= 1.0% shape tolerance)
    ARMK 2026-08-19 clamp=0.1589%
    ARMK 2026-08-31 clamp=0.1421%
    CXW 2026-08-14 clamp=0.0305%
    CXW 2026-08-19 clamp=0.1250%
    DINO 2026-06-10 clamp=0.3392%
    DINO 2026-06-18 clamp=0.4186%
    DINO 2026-07-01 clamp=0.3377%
    DINO 2026-07-08 clamp=0.1908%
    DINO 2026-08-07 clamp=0.1720%
    DINO 2026-08-28 clamp=0.2608%
    LTH 2026-07-28 clamp=0.2739%
    LTH 2026-08-17 clamp=0.0221%
    LTH 2026-08-18 clamp=0.1982%
    LTH 2026-08-24 clamp=0.0569%
    LTH 2026-08-27 clamp=0.2480%
    LTH 2026-09-22 clamp=0.8772%
    LTH 2026-10-14 clamp=0.3133%
    TLYS 2026-06-29 clamp=0.7712%
    TLYS 2026-07-06 clamp=0.4651%
    TLYS 2026-07-09 clamp=0.2416%

## Denominator funnel (detection-level)
total_detections=11 collapsed_duplicate=0 unique_signals=11

## Unattributed signals (pre-/non-attribution; spec 7.1)
  no_candidate_join=0
  matched_no_hypothesis=0
  multi_match=0
  inconsistent_detection_series=0
  total_unattributed=0

## Broad-watch baseline
HEADLINE realistic closed-only mean R=0.627 (n=10)
  closed_only: realistic=0.627 favorable=0.637 (n=10)
  mtm_at_horizon: realistic=0.627 favorable=0.637 (n=10)
  forced_exit_at_horizon_open: realistic=0.627 favorable=0.637 (n=10)
  stop_level_adverse: realistic=0.627 favorable=0.637 (n=10)
win rate (closed-only) 3/10
trigger rate 10/10; per-signal expectancy [realistic]=0.627
entry_bar_weak_close (intraday-touch entries) = 8

