# Shadow arms - summary

Mechanical-ruleset SHADOW evidence: the SAME entries priced under three exit arms (arc 1). Not live hand-traded counts.

## Read this first
- B minus A is the candidate stop with everything it moves (breakeven and MA-staging prices), not a pure stop swap.
- Arm C closed_only is a resolution-speed number; never read it alone.
- Decision-grade for C: mtm_at_horizon and the paired C-B mtm on >= 60 forward sessions, open share beside each.
- The log stops observing 90 sessions after detection; the demand's 126-session horizon does not exist on this log.
- UNDETERMINED is the read's call under the v2.2 gate; this file prints its inputs.
- No arm-B or arm-C number is quoted before RD's golden gate.

## Funnel per arm
### arm A
  unattributed=0
  A+ baseline: closed=7 open_at_horizon=0 never_triggered=6 excluded=degenerate_risk:1
  Broad-watch baseline: closed=1484 open_at_horizon=89 never_triggered=846 excluded=degenerate_risk:47,insufficient_forward_depth:14,invalid_ohlc:71,missing_observations:78
  Near-A+ defensible: extension test: closed=17 open_at_horizon=2 never_triggered=7 excluded=-
### arm B
  unattributed=0
  A+ baseline: closed=8 open_at_horizon=0 never_triggered=6 excluded=-
  Broad-watch baseline: closed=1157 open_at_horizon=463 never_triggered=846 excluded=insufficient_forward_depth:14,invalid_ohlc:71,missing_observations:78
  Near-A+ defensible: extension test: closed=15 open_at_horizon=4 never_triggered=7 excluded=-
### arm C
  unattributed=0
  A+ baseline: closed=7 open_at_horizon=1 never_triggered=6 excluded=-
  Broad-watch baseline: closed=835 open_at_horizon=785 never_triggered=846 excluded=insufficient_forward_depth:14,invalid_ohlc:71,missing_observations:78
  Near-A+ defensible: extension test: closed=14 open_at_horizon=5 never_triggered=7 excluded=-

## Primaries (realistic headline; favorable beside; ruling-8 -1R sensitivity beside each mean)
### arm A / A+ baseline
  closed_only [all] n=7 mean=-0.5905 ci95=[-1.0275, -0.1534] favorable=-0.5803 ruling8_minus1r_mean=-0.5905 open_share=0.0000
  closed_only [>=30] n=7 mean=-0.5905 ci95=[-1.0275, -0.1534] favorable=-0.5803 ruling8_minus1r_mean=-0.5905 open_share=0.0000
  closed_only [>=60] n=6 mean=-0.5222 ci95=[-1.0145, -0.0299] favorable=-0.5103 ruling8_minus1r_mean=-0.5222 open_share=0.0000
  mtm_at_horizon [all] n=7 mean=-0.5905 ci95=[-1.0275, -0.1534] favorable=-0.5803 ruling8_minus1r_mean=-0.5905 open_share=0.0000
  mtm_at_horizon [>=30] n=7 mean=-0.5905 ci95=[-1.0275, -0.1534] favorable=-0.5803 ruling8_minus1r_mean=-0.5905 open_share=0.0000
  mtm_at_horizon [>=60] n=6 mean=-0.5222 ci95=[-1.0145, -0.0299] favorable=-0.5103 ruling8_minus1r_mean=-0.5222 open_share=0.0000
### arm A / Broad-watch baseline
  closed_only [all] n=1484 mean=-0.3223 ci95=[-0.4074, -0.2372] favorable=-0.2233 ruling8_minus1r_mean=-0.3223 open_share=0.0000
  closed_only [>=30] n=1033 mean=-0.2066 ci95=[-0.3101, -0.1032] favorable=-0.1068 ruling8_minus1r_mean=-0.2066 open_share=0.0000
  closed_only [>=60] n=629 mean=-0.3235 ci95=[-0.4547, -0.1923] favorable=-0.2369 ruling8_minus1r_mean=-0.3235 open_share=0.0000
  mtm_at_horizon [all] n=1573 mean=-0.2600 ci95=[-0.3434, -0.1765] favorable=-0.1666 ruling8_minus1r_mean=-0.2600 open_share=0.0566
  mtm_at_horizon [>=30] n=1033 mean=-0.2066 ci95=[-0.3101, -0.1032] favorable=-0.1068 ruling8_minus1r_mean=-0.2066 open_share=0.0000
  mtm_at_horizon [>=60] n=629 mean=-0.3235 ci95=[-0.4547, -0.1923] favorable=-0.2369 ruling8_minus1r_mean=-0.3235 open_share=0.0000
### arm A / Near-A+ defensible: extension test
  closed_only [all] n=17 mean=0.0981 ci95=[-0.5536, 0.7497] favorable=0.1084 ruling8_minus1r_mean=0.0981 open_share=0.0000
  closed_only [>=30] n=15 mean=-0.1215 ci95=[-0.7400, 0.4969] favorable=-0.1098 ruling8_minus1r_mean=-0.1215 open_share=0.0000
  closed_only [>=60] n=12 mean=-0.4498 ci95=[-0.9152, 0.0157] favorable=-0.4498 ruling8_minus1r_mean=-0.4498 open_share=0.0000
  mtm_at_horizon [all] n=19 mean=0.0622 ci95=[-0.5217, 0.6461] favorable=0.0714 ruling8_minus1r_mean=0.0622 open_share=0.1053
  mtm_at_horizon [>=30] n=15 mean=-0.1215 ci95=[-0.7400, 0.4969] favorable=-0.1098 ruling8_minus1r_mean=-0.1215 open_share=0.0000
  mtm_at_horizon [>=60] n=12 mean=-0.4498 ci95=[-0.9152, 0.0157] favorable=-0.4498 ruling8_minus1r_mean=-0.4498 open_share=0.0000
### arm B / A+ baseline
  closed_only [all] n=8 mean=-0.1659 ci95=[-0.5821, 0.2504] favorable=-0.1462 ruling8_minus1r_mean=-0.1659 open_share=0.0000
  closed_only [>=30] n=8 mean=-0.1659 ci95=[-0.5821, 0.2504] favorable=-0.1462 ruling8_minus1r_mean=-0.1659 open_share=0.0000
  closed_only [>=60] n=7 mean=-0.0467 ci95=[-0.4446, 0.3512] favorable=-0.0242 ruling8_minus1r_mean=-0.0467 open_share=0.0000
  mtm_at_horizon [all] n=8 mean=-0.1659 ci95=[-0.5821, 0.2504] favorable=-0.1462 ruling8_minus1r_mean=-0.1659 open_share=0.0000
  mtm_at_horizon [>=30] n=8 mean=-0.1659 ci95=[-0.5821, 0.2504] favorable=-0.1462 ruling8_minus1r_mean=-0.1659 open_share=0.0000
  mtm_at_horizon [>=60] n=7 mean=-0.0467 ci95=[-0.4446, 0.3512] favorable=-0.0242 ruling8_minus1r_mean=-0.0467 open_share=0.0000
### arm B / Broad-watch baseline
  closed_only [all] n=1157 mean=-0.2502 ci95=[-0.2837, -0.2166] favorable=-0.2198 ruling8_minus1r_mean=-0.2571 open_share=0.0000
  closed_only [>=30] n=1054 mean=-0.2093 ci95=[-0.2439, -0.1746] favorable=-0.1783 ruling8_minus1r_mean=-0.2169 open_share=0.0000
  closed_only [>=60] n=646 mean=-0.2088 ci95=[-0.2506, -0.1669] favorable=-0.1778 ruling8_minus1r_mean=-0.2212 open_share=0.0000
  mtm_at_horizon [all] n=1620 mean=-0.2001 ci95=[-0.2268, -0.1734] favorable=-0.1784 ruling8_minus1r_mean=-0.2050 open_share=0.2858
  mtm_at_horizon [>=30] n=1062 mean=-0.1996 ci95=[-0.2346, -0.1645] favorable=-0.1689 ruling8_minus1r_mean=-0.2071 open_share=0.0075
  mtm_at_horizon [>=60] n=646 mean=-0.2088 ci95=[-0.2506, -0.1669] favorable=-0.1778 ruling8_minus1r_mean=-0.2212 open_share=0.0000
### arm B / Near-A+ defensible: extension test
  closed_only [all] n=15 mean=-0.3153 ci95=[-0.5434, -0.0873] favorable=-0.2915 ruling8_minus1r_mean=-0.3153 open_share=0.0000
  closed_only [>=30] n=15 mean=-0.3153 ci95=[-0.5434, -0.0873] favorable=-0.2915 ruling8_minus1r_mean=-0.3153 open_share=0.0000
  closed_only [>=60] n=12 mean=-0.3120 ci95=[-0.5620, -0.0620] favorable=-0.2837 ruling8_minus1r_mean=-0.3120 open_share=0.0000
  mtm_at_horizon [all] n=19 mean=-0.2242 ci95=[-0.4278, -0.0206] favorable=-0.2054 ruling8_minus1r_mean=-0.2242 open_share=0.2105
  mtm_at_horizon [>=30] n=15 mean=-0.3153 ci95=[-0.5434, -0.0873] favorable=-0.2915 ruling8_minus1r_mean=-0.3153 open_share=0.0000
  mtm_at_horizon [>=60] n=12 mean=-0.3120 ci95=[-0.5620, -0.0620] favorable=-0.2837 ruling8_minus1r_mean=-0.3120 open_share=0.0000
### arm C / A+ baseline
  closed_only [all] n=7 mean=-0.3364 ci95=[-0.9031, 0.2303] favorable=-0.3018 ruling8_minus1r_mean=-0.3364 open_share=0.0000
  closed_only [>=30] n=7 mean=-0.3364 ci95=[-0.9031, 0.2303] favorable=-0.3018 ruling8_minus1r_mean=-0.3364 open_share=0.0000
  closed_only [>=60] n=6 mean=-0.2258 ci95=[-0.8453, 0.3938] favorable=-0.1855 ruling8_minus1r_mean=-0.2258 open_share=0.0000
  mtm_at_horizon [all] n=8 mean=0.0220 ci95=[-0.8349, 0.8790] favorable=0.0523 ruling8_minus1r_mean=0.0220 open_share=0.1250
  mtm_at_horizon [>=30] n=8 mean=0.0220 ci95=[-0.8349, 0.8790] favorable=0.0523 ruling8_minus1r_mean=0.0220 open_share=0.1250
  mtm_at_horizon [>=60] n=7 mean=0.1681 ci95=[-0.7647, 1.1008] favorable=0.2026 ruling8_minus1r_mean=0.1681 open_share=0.1429
### arm C / Broad-watch baseline
  closed_only [all] n=835 mean=-0.7235 ci95=[-0.7735, -0.6735] favorable=-0.6930 ruling8_minus1r_mean=-0.7235 open_share=0.0000
  closed_only [>=30] n=763 mean=-0.6984 ci95=[-0.7526, -0.6442] favorable=-0.6666 ruling8_minus1r_mean=-0.6984 open_share=0.0000
  closed_only [>=60] n=490 mean=-0.7257 ci95=[-0.7864, -0.6649] favorable=-0.6905 ruling8_minus1r_mean=-0.7257 open_share=0.0000
  mtm_at_horizon [all] n=1620 mean=-0.3548 ci95=[-0.3925, -0.3171] favorable=-0.3391 ruling8_minus1r_mean=-0.3548 open_share=0.4846
  mtm_at_horizon [>=30] n=1062 mean=-0.4233 ci95=[-0.4758, -0.3707] favorable=-0.4004 ruling8_minus1r_mean=-0.4233 open_share=0.2815
  mtm_at_horizon [>=60] n=646 mean=-0.4836 ci95=[-0.5477, -0.4195] favorable=-0.4569 ruling8_minus1r_mean=-0.4836 open_share=0.2415
### arm C / Near-A+ defensible: extension test
  closed_only [all] n=14 mean=-0.6340 ci95=[-1.0276, -0.2403] favorable=-0.5875 ruling8_minus1r_mean=-0.6340 open_share=0.0000
  closed_only [>=30] n=14 mean=-0.6340 ci95=[-1.0276, -0.2403] favorable=-0.5875 ruling8_minus1r_mean=-0.6340 open_share=0.0000
  closed_only [>=60] n=12 mean=-0.6563 ci95=[-1.1012, -0.2114] favorable=-0.6021 ruling8_minus1r_mean=-0.6563 open_share=0.0000
  mtm_at_horizon [all] n=19 mean=-0.4212 ci95=[-0.7605, -0.0820] favorable=-0.3870 ruling8_minus1r_mean=-0.4212 open_share=0.2632
  mtm_at_horizon [>=30] n=15 mean=-0.5483 ci95=[-0.9514, -0.1452] favorable=-0.5050 ruling8_minus1r_mean=-0.5483 open_share=0.0667
  mtm_at_horizon [>=60] n=12 mean=-0.6563 ci95=[-1.1012, -0.2114] favorable=-0.6021 ruling8_minus1r_mean=-0.6563 open_share=0.0000

## Age brackets (minimum forward sessions; v2.2 gate inputs)
### arm A / A+ baseline
  fwd>=0: rows=7 closed_only n=7 mean=-0.5905 ci95=[-1.0275, -0.1534] open_share=0.0000 exit_mix=breakeven_stop:2,initial_stop:4,ma_close_below:1
  fwd>=10: rows=7 closed_only n=7 mean=-0.5905 ci95=[-1.0275, -0.1534] open_share=0.0000 exit_mix=breakeven_stop:2,initial_stop:4,ma_close_below:1
  fwd>=20: rows=7 closed_only n=7 mean=-0.5905 ci95=[-1.0275, -0.1534] open_share=0.0000 exit_mix=breakeven_stop:2,initial_stop:4,ma_close_below:1
  fwd>=30: rows=7 closed_only n=7 mean=-0.5905 ci95=[-1.0275, -0.1534] open_share=0.0000 exit_mix=breakeven_stop:2,initial_stop:4,ma_close_below:1
  fwd>=40: rows=7 closed_only n=7 mean=-0.5905 ci95=[-1.0275, -0.1534] open_share=0.0000 exit_mix=breakeven_stop:2,initial_stop:4,ma_close_below:1
  fwd>=50: rows=7 closed_only n=7 mean=-0.5905 ci95=[-1.0275, -0.1534] open_share=0.0000 exit_mix=breakeven_stop:2,initial_stop:4,ma_close_below:1
  fwd>=60: rows=6 closed_only n=6 mean=-0.5222 ci95=[-1.0145, -0.0299] open_share=0.0000 exit_mix=breakeven_stop:2,initial_stop:3,ma_close_below:1
### arm A / Broad-watch baseline
  fwd>=0: rows=1573 closed_only n=1484 mean=-0.3223 ci95=[-0.4074, -0.2372] open_share=0.0566 exit_mix=breakeven_stop:349,horizon_mtm:89,initial_stop:980,ma_close_below:155
  fwd>=10: rows=1278 closed_only n=1246 mean=-0.2337 ci95=[-0.3326, -0.1348] open_share=0.0250 exit_mix=breakeven_stop:312,horizon_mtm:32,initial_stop:779,ma_close_below:155
  fwd>=20: rows=1142 closed_only n=1139 mean=-0.2382 ci95=[-0.3435, -0.1329] open_share=0.0026 exit_mix=breakeven_stop:273,horizon_mtm:3,initial_stop:715,ma_close_below:151
  fwd>=30: rows=1033 closed_only n=1033 mean=-0.2066 ci95=[-0.3101, -0.1032] open_share=0.0000 exit_mix=breakeven_stop:260,initial_stop:630,ma_close_below:143
  fwd>=40: rows=921 closed_only n=921 mean=-0.2601 ci95=[-0.3704, -0.1497] open_share=0.0000 exit_mix=breakeven_stop:229,initial_stop:577,ma_close_below:115
  fwd>=50: rows=808 closed_only n=808 mean=-0.2967 ci95=[-0.4125, -0.1810] open_share=0.0000 exit_mix=breakeven_stop:197,initial_stop:518,ma_close_below:93
  fwd>=60: rows=629 closed_only n=629 mean=-0.3235 ci95=[-0.4547, -0.1923] open_share=0.0000 exit_mix=breakeven_stop:167,initial_stop:400,ma_close_below:62
### arm A / Near-A+ defensible: extension test
  fwd>=0: rows=19 closed_only n=17 mean=0.0981 ci95=[-0.5536, 0.7497] open_share=0.1053 exit_mix=breakeven_stop:8,horizon_mtm:2,initial_stop:8,ma_close_below:1
  fwd>=10: rows=17 closed_only n=16 mean=-0.0816 ci95=[-0.6653, 0.5022] open_share=0.0588 exit_mix=breakeven_stop:7,horizon_mtm:1,initial_stop:8,ma_close_below:1
  fwd>=20: rows=16 closed_only n=16 mean=-0.0816 ci95=[-0.6653, 0.5022] open_share=0.0000 exit_mix=breakeven_stop:7,initial_stop:8,ma_close_below:1
  fwd>=30: rows=15 closed_only n=15 mean=-0.1215 ci95=[-0.7400, 0.4969] open_share=0.0000 exit_mix=breakeven_stop:6,initial_stop:8,ma_close_below:1
  fwd>=40: rows=15 closed_only n=15 mean=-0.1215 ci95=[-0.7400, 0.4969] open_share=0.0000 exit_mix=breakeven_stop:6,initial_stop:8,ma_close_below:1
  fwd>=50: rows=15 closed_only n=15 mean=-0.1215 ci95=[-0.7400, 0.4969] open_share=0.0000 exit_mix=breakeven_stop:6,initial_stop:8,ma_close_below:1
  fwd>=60: rows=12 closed_only n=12 mean=-0.4498 ci95=[-0.9152, 0.0157] open_share=0.0000 exit_mix=breakeven_stop:4,initial_stop:8
### arm B / A+ baseline
  fwd>=0: rows=8 closed_only n=8 mean=-0.1659 ci95=[-0.5821, 0.2504] open_share=0.0000 exit_mix=initial_stop:1,ma_close_below:7
  fwd>=10: rows=8 closed_only n=8 mean=-0.1659 ci95=[-0.5821, 0.2504] open_share=0.0000 exit_mix=initial_stop:1,ma_close_below:7
  fwd>=20: rows=8 closed_only n=8 mean=-0.1659 ci95=[-0.5821, 0.2504] open_share=0.0000 exit_mix=initial_stop:1,ma_close_below:7
  fwd>=30: rows=8 closed_only n=8 mean=-0.1659 ci95=[-0.5821, 0.2504] open_share=0.0000 exit_mix=initial_stop:1,ma_close_below:7
  fwd>=40: rows=8 closed_only n=8 mean=-0.1659 ci95=[-0.5821, 0.2504] open_share=0.0000 exit_mix=initial_stop:1,ma_close_below:7
  fwd>=50: rows=8 closed_only n=8 mean=-0.1659 ci95=[-0.5821, 0.2504] open_share=0.0000 exit_mix=initial_stop:1,ma_close_below:7
  fwd>=60: rows=7 closed_only n=7 mean=-0.0467 ci95=[-0.4446, 0.3512] open_share=0.0000 exit_mix=ma_close_below:7
### arm B / Broad-watch baseline
  fwd>=0: rows=1620 closed_only n=1157 mean=-0.2502 ci95=[-0.2837, -0.2166] open_share=0.2858 exit_mix=breakeven_stop:29,horizon_mtm:463,initial_stop:315,ma_close_below:813
  fwd>=10: rows=1320 closed_only n=1149 mean=-0.2450 ci95=[-0.2785, -0.2114] open_share=0.1295 exit_mix=breakeven_stop:29,horizon_mtm:171,initial_stop:307,ma_close_below:813
  fwd>=20: rows=1181 closed_only n=1137 mean=-0.2365 ci95=[-0.2701, -0.2029] open_share=0.0373 exit_mix=breakeven_stop:29,horizon_mtm:44,initial_stop:295,ma_close_below:813
  fwd>=30: rows=1062 closed_only n=1054 mean=-0.2093 ci95=[-0.2439, -0.1746] open_share=0.0075 exit_mix=breakeven_stop:27,horizon_mtm:8,initial_stop:246,ma_close_below:781
  fwd>=40: rows=948 closed_only n=948 mean=-0.2196 ci95=[-0.2567, -0.1825] open_share=0.0000 exit_mix=breakeven_stop:20,initial_stop:215,ma_close_below:713
  fwd>=50: rows=828 closed_only n=828 mean=-0.2084 ci95=[-0.2485, -0.1682] open_share=0.0000 exit_mix=breakeven_stop:13,initial_stop:180,ma_close_below:635
  fwd>=60: rows=646 closed_only n=646 mean=-0.2088 ci95=[-0.2506, -0.1669] open_share=0.0000 exit_mix=breakeven_stop:4,initial_stop:137,ma_close_below:505
### arm B / Near-A+ defensible: extension test
  fwd>=0: rows=19 closed_only n=15 mean=-0.3153 ci95=[-0.5434, -0.0873] open_share=0.2105 exit_mix=breakeven_stop:1,horizon_mtm:4,initial_stop:3,ma_close_below:11
  fwd>=10: rows=17 closed_only n=15 mean=-0.3153 ci95=[-0.5434, -0.0873] open_share=0.1176 exit_mix=breakeven_stop:1,horizon_mtm:2,initial_stop:3,ma_close_below:11
  fwd>=20: rows=16 closed_only n=15 mean=-0.3153 ci95=[-0.5434, -0.0873] open_share=0.0625 exit_mix=breakeven_stop:1,horizon_mtm:1,initial_stop:3,ma_close_below:11
  fwd>=30: rows=15 closed_only n=15 mean=-0.3153 ci95=[-0.5434, -0.0873] open_share=0.0000 exit_mix=breakeven_stop:1,initial_stop:3,ma_close_below:11
  fwd>=40: rows=15 closed_only n=15 mean=-0.3153 ci95=[-0.5434, -0.0873] open_share=0.0000 exit_mix=breakeven_stop:1,initial_stop:3,ma_close_below:11
  fwd>=50: rows=15 closed_only n=15 mean=-0.3153 ci95=[-0.5434, -0.0873] open_share=0.0000 exit_mix=breakeven_stop:1,initial_stop:3,ma_close_below:11
  fwd>=60: rows=12 closed_only n=12 mean=-0.3120 ci95=[-0.5620, -0.0620] open_share=0.0000 exit_mix=initial_stop:2,ma_close_below:10
### arm C / A+ baseline
  fwd>=0: rows=8 closed_only n=7 mean=-0.3364 ci95=[-0.9031, 0.2303] open_share=0.1250 exit_mix=breakeven_stop:3,horizon_mtm:1,initial_stop:3,ma_close_below:1
  fwd>=10: rows=8 closed_only n=7 mean=-0.3364 ci95=[-0.9031, 0.2303] open_share=0.1250 exit_mix=breakeven_stop:3,horizon_mtm:1,initial_stop:3,ma_close_below:1
  fwd>=20: rows=8 closed_only n=7 mean=-0.3364 ci95=[-0.9031, 0.2303] open_share=0.1250 exit_mix=breakeven_stop:3,horizon_mtm:1,initial_stop:3,ma_close_below:1
  fwd>=30: rows=8 closed_only n=7 mean=-0.3364 ci95=[-0.9031, 0.2303] open_share=0.1250 exit_mix=breakeven_stop:3,horizon_mtm:1,initial_stop:3,ma_close_below:1
  fwd>=40: rows=8 closed_only n=7 mean=-0.3364 ci95=[-0.9031, 0.2303] open_share=0.1250 exit_mix=breakeven_stop:3,horizon_mtm:1,initial_stop:3,ma_close_below:1
  fwd>=50: rows=8 closed_only n=7 mean=-0.3364 ci95=[-0.9031, 0.2303] open_share=0.1250 exit_mix=breakeven_stop:3,horizon_mtm:1,initial_stop:3,ma_close_below:1
  fwd>=60: rows=7 closed_only n=6 mean=-0.2258 ci95=[-0.8453, 0.3938] open_share=0.1429 exit_mix=breakeven_stop:3,horizon_mtm:1,initial_stop:2,ma_close_below:1
### arm C / Broad-watch baseline
  fwd>=0: rows=1620 closed_only n=835 mean=-0.7235 ci95=[-0.7735, -0.6735] open_share=0.4846 exit_mix=breakeven_stop:100,horizon_mtm:785,initial_stop:674,ma_close_below:61
  fwd>=10: rows=1320 closed_only n=827 mean=-0.7208 ci95=[-0.7712, -0.6704] open_share=0.3735 exit_mix=breakeven_stop:100,horizon_mtm:493,initial_stop:666,ma_close_below:61
  fwd>=20: rows=1181 closed_only n=815 mean=-0.7161 ci95=[-0.7672, -0.6650] open_share=0.3099 exit_mix=breakeven_stop:100,horizon_mtm:366,initial_stop:654,ma_close_below:61
  fwd>=30: rows=1062 closed_only n=763 mean=-0.6984 ci95=[-0.7526, -0.6442] open_share=0.2815 exit_mix=breakeven_stop:98,horizon_mtm:299,initial_stop:604,ma_close_below:61
  fwd>=40: rows=948 closed_only n=711 mean=-0.6885 ci95=[-0.7460, -0.6309] open_share=0.2500 exit_mix=breakeven_stop:91,horizon_mtm:237,initial_stop:560,ma_close_below:60
  fwd>=50: rows=828 closed_only n=629 mean=-0.6835 ci95=[-0.7451, -0.6219] open_share=0.2403 exit_mix=breakeven_stop:84,horizon_mtm:199,initial_stop:492,ma_close_below:53
  fwd>=60: rows=646 closed_only n=490 mean=-0.7257 ci95=[-0.7864, -0.6649] open_share=0.2415 exit_mix=breakeven_stop:72,horizon_mtm:156,initial_stop:384,ma_close_below:34
### arm C / Near-A+ defensible: extension test
  fwd>=0: rows=19 closed_only n=14 mean=-0.6340 ci95=[-1.0276, -0.2403] open_share=0.2632 exit_mix=breakeven_stop:2,horizon_mtm:5,initial_stop:10,ma_close_below:2
  fwd>=10: rows=17 closed_only n=14 mean=-0.6340 ci95=[-1.0276, -0.2403] open_share=0.1765 exit_mix=breakeven_stop:2,horizon_mtm:3,initial_stop:10,ma_close_below:2
  fwd>=20: rows=16 closed_only n=14 mean=-0.6340 ci95=[-1.0276, -0.2403] open_share=0.1250 exit_mix=breakeven_stop:2,horizon_mtm:2,initial_stop:10,ma_close_below:2
  fwd>=30: rows=15 closed_only n=14 mean=-0.6340 ci95=[-1.0276, -0.2403] open_share=0.0667 exit_mix=breakeven_stop:2,horizon_mtm:1,initial_stop:10,ma_close_below:2
  fwd>=40: rows=15 closed_only n=14 mean=-0.6340 ci95=[-1.0276, -0.2403] open_share=0.0667 exit_mix=breakeven_stop:2,horizon_mtm:1,initial_stop:10,ma_close_below:2
  fwd>=50: rows=15 closed_only n=14 mean=-0.6340 ci95=[-1.0276, -0.2403] open_share=0.0667 exit_mix=breakeven_stop:2,horizon_mtm:1,initial_stop:10,ma_close_below:2
  fwd>=60: rows=12 closed_only n=12 mean=-0.6563 ci95=[-1.1012, -0.2114] open_share=0.0000 exit_mix=breakeven_stop:1,initial_stop:9,ma_close_below:2

## Open rows: LOG_EXTENDING / LOG_TERMINATED by depth bucket (RD 10 i)
  log_state: LOG_TERMINATED only when EVERY observation chain in the signal's (run, ticker) group has a terminal last status (expired, invalidated, triggered_closed_at_stop, triggered_closed_at_target); otherwise LOG_EXTENDING.
  arm A / A+ baseline: [<30] ext=0 term=0 [30-59] ext=0 term=0 [>=60] ext=0 term=0
  arm A / Broad-watch baseline: [<30] ext=88 term=1 [30-59] ext=0 term=0 [>=60] ext=0 term=0
  arm A / Near-A+ defensible: extension test: [<30] ext=2 term=0 [30-59] ext=0 term=0 [>=60] ext=0 term=0
  arm B / A+ baseline: [<30] ext=0 term=0 [30-59] ext=0 term=0 [>=60] ext=0 term=0
  arm B / Broad-watch baseline: [<30] ext=438 term=17 [30-59] ext=8 term=0 [>=60] ext=0 term=0
  arm B / Near-A+ defensible: extension test: [<30] ext=4 term=0 [30-59] ext=0 term=0 [>=60] ext=0 term=0
  arm C / A+ baseline: [<30] ext=0 term=0 [30-59] ext=0 term=0 [>=60] ext=0 term=1
  arm C / Broad-watch baseline: [<30] ext=463 term=23 [30-59] ext=109 term=34 [>=60] ext=29 term=127
  arm C / Near-A+ defensible: extension test: [<30] ext=4 term=0 [30-59] ext=1 term=0 [>=60] ext=0 term=0

## Paired differences on the intersection (diff = left - right; RD 9)
### B-A / A+ baseline
  [all] n=7 mean_diff_mtm_r=0.3055 ci95=[-0.1464, 0.7575] ruling8_minus1r_mean=0.3055 left_open_share=0.0000 right_open_share=0.0000 closed_both n=7 mean_diff_closed_only_r=0.3055 drops=A:degenerate_risk:1
  [>=30] n=7 mean_diff_mtm_r=0.3055 ci95=[-0.1464, 0.7575] ruling8_minus1r_mean=0.3055 left_open_share=0.0000 right_open_share=0.0000 closed_both n=7 mean_diff_closed_only_r=0.3055 drops=A:degenerate_risk:1
  [>=60] n=6 mean_diff_mtm_r=0.3564 ci95=[-0.1651, 0.8780] ruling8_minus1r_mean=0.3564 left_open_share=0.0000 right_open_share=0.0000 closed_both n=6 mean_diff_closed_only_r=0.3564 drops=A:degenerate_risk:1
### B-A / Broad-watch baseline
  [all] n=1573 mean_diff_mtm_r=0.0558 ci95=[-0.0172, 0.1288] ruling8_minus1r_mean=0.0507 left_open_share=0.2886 right_open_share=0.0566 closed_both n=1119 mean_diff_closed_only_r=0.0059 drops=A:degenerate_risk:47
  [>=30] n=1033 mean_diff_mtm_r=0.0007 ci95=[-0.0893, 0.0906] ruling8_minus1r_mean=-0.0071 left_open_share=0.0077 right_open_share=0.0000 closed_both n=1025 mean_diff_closed_only_r=0.0022 drops=A:degenerate_risk:29
  [>=60] n=629 mean_diff_mtm_r=0.1040 ci95=[-0.0110, 0.2190] ruling8_minus1r_mean=0.0913 left_open_share=0.0000 right_open_share=0.0000 closed_both n=629 mean_diff_closed_only_r=0.1040 drops=A:degenerate_risk:17
### B-A / Near-A+ defensible: extension test
  [all] n=19 mean_diff_mtm_r=-0.2864 ci95=[-0.7691, 0.1964] ruling8_minus1r_mean=-0.2864 left_open_share=0.2105 right_open_share=0.1053 closed_both n=15 mean_diff_closed_only_r=-0.1938 drops=-
  [>=30] n=15 mean_diff_mtm_r=-0.1938 ci95=[-0.7146, 0.3270] ruling8_minus1r_mean=-0.1938 left_open_share=0.0000 right_open_share=0.0000 closed_both n=15 mean_diff_closed_only_r=-0.1938 drops=-
  [>=60] n=12 mean_diff_mtm_r=0.1378 ci95=[-0.1829, 0.4585] ruling8_minus1r_mean=0.1378 left_open_share=0.0000 right_open_share=0.0000 closed_both n=12 mean_diff_closed_only_r=0.1378 drops=-
### C-B / A+ baseline
  [all] n=8 mean_diff_mtm_r=0.1879 ci95=[-0.5622, 0.9380] ruling8_minus1r_mean=0.1879 left_open_share=0.1250 right_open_share=0.0000 closed_both n=7 mean_diff_closed_only_r=-0.1432 drops=-
  [>=30] n=8 mean_diff_mtm_r=0.1879 ci95=[-0.5622, 0.9380] ruling8_minus1r_mean=0.1879 left_open_share=0.1250 right_open_share=0.0000 closed_both n=7 mean_diff_closed_only_r=-0.1432 drops=-
  [>=60] n=7 mean_diff_mtm_r=0.2147 ci95=[-0.6492, 1.0787] ruling8_minus1r_mean=0.2147 left_open_share=0.1429 right_open_share=0.0000 closed_both n=6 mean_diff_closed_only_r=-0.1670 drops=-
### C-B / Broad-watch baseline
  [all] n=1620 mean_diff_mtm_r=-0.1547 ci95=[-0.1817, -0.1278] ruling8_minus1r_mean=-0.1498 left_open_share=0.4846 right_open_share=0.2858 closed_both n=835 mean_diff_closed_only_r=-0.3899 drops=-
  [>=30] n=1062 mean_diff_mtm_r=-0.2237 ci95=[-0.2636, -0.1838] ruling8_minus1r_mean=-0.2161 left_open_share=0.2815 right_open_share=0.0075 closed_both n=763 mean_diff_closed_only_r=-0.4180 drops=-
  [>=60] n=646 mean_diff_mtm_r=-0.2748 ci95=[-0.3299, -0.2197] ruling8_minus1r_mean=-0.2624 left_open_share=0.2415 right_open_share=0.0000 closed_both n=490 mean_diff_closed_only_r=-0.4656 drops=-
### C-B / Near-A+ defensible: extension test
  [all] n=19 mean_diff_mtm_r=-0.1971 ci95=[-0.4511, 0.0570] ruling8_minus1r_mean=-0.1971 left_open_share=0.2632 right_open_share=0.2105 closed_both n=14 mean_diff_closed_only_r=-0.3025 drops=-
  [>=30] n=15 mean_diff_mtm_r=-0.2330 ci95=[-0.5525, 0.0865] ruling8_minus1r_mean=-0.2330 left_open_share=0.0667 right_open_share=0.0000 closed_both n=14 mean_diff_closed_only_r=-0.3025 drops=-
  [>=60] n=12 mean_diff_mtm_r=-0.3443 ci95=[-0.7027, 0.0140] ruling8_minus1r_mean=-0.3443 left_open_share=0.0000 right_open_share=0.0000 closed_both n=12 mean_diff_closed_only_r=-0.3443 drops=-

## Counts
  pre_ma_latch (arm C, RD 4): n=29 exit_mix=breakeven_stop:4,horizon_mtm:2,ma_close_below:23
  entry_bar (arm C, RD 1/2): reached_1r=0 latched_2r=0 decided=0
  ruling8 arm A: stopped_on_entry_bar=0 entry_bar_stop_touched=0
  ruling8 arm B: stopped_on_entry_bar=4 entry_bar_stop_touched=10
  ruling8 arm C: stopped_on_entry_bar=4 entry_bar_stop_touched=10

