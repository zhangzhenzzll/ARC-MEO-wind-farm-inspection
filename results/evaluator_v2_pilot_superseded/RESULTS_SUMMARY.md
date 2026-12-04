# Revision run: results summary

## S1 Locust Ridge cross-site (90 complete blocks)

| method | mean_objective | feasible_rate | runtime_s | energy_kJ | makespan_min | mean_rank_equal_FE | strict_best_equal_FE |
|---|---|---|---|---|---|---|---|
| ARC-MEO v5 | 70.59 | 1 | 27.37 | 7057 | 20.69 | 1.344 | 55 |
| Standard ALNS (equal FE) | 70.68 | 1 | 45.28 | 7073 | 22.56 | 1.656 | 27 |
| Grounded Memetic GA-VND | 81.47 | 0.7667 | 18.29 | 7992 | 24.61 | 3.778 | 0 |
| ANS (native operators) | 71.58 | 1 | 11.04 | 7951 | 24.15 | 4.122 | 0 |
| Memetic GA-VND | 84.4 | 0.6889 | 18.31 | 8314 | 25.35 | 4.789 | 0 |
| DGA | 111.4 | 0.6667 | 18.79 | 8448 | 25.69 | 5.311 | 0 |
| ARC-MEO v5 @10% | 70.98 | 1 | 3.968 | 7391 | 22.38 | nan | nan |
| OR-Tools two-stage (equal time) | 71.3 | 1 | 27.47 | 7637 | 24.85 | nan | nan |
| Standard ALNS (equal time) | 70.8 | 1 | 27.38 | 7197 | 22.64 | nan | nan |
| v5 without current | 70.62 | 1 | 35.56 | 7078 | 20.94 | nan | nan |
| v5 without current @10% | 71.08 | 1 | 4.763 | 7480 | 22.79 | nan | nan |

Friedman (equal evaluations): chi2 = 347.06, p = 7.5e-73

ARC-MEO v5 versus baselines (positive mean diff = v5 better):

| family | comparator | blocks | ref_wins | ref_losses | ties | mean_diff_comparator_minus_ref | variable_part_improvement_pct | energy_saving_kJ | rank_biserial | p | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| baselines | Standard ALNS (equal time) | 90 | 85 | 5 | 0 | 0.2109 | 4.416 | 140.3 | 0.9873 | 0 | 0 |
| baselines | OR-Tools two-stage (equal time) | 90 | 90 | 0 | 0 | 0.7084 | 15.17 | 580.4 | 1 | 0 | 0 |
| baselines | Standard ALNS (equal FE) | 90 | 55 | 27 | 8 | 0.08986 | 1.999 | 15.98 | 0.7267 | 0 | 0 |
| baselines | ANS (native operators) | 90 | 90 | 0 | 0 | 0.9959 | 19.93 | 894.6 | 1 | 0 | 0 |
| baselines | Grounded Memetic GA-VND | 90 | 90 | 0 | 0 | 10.88 | 31.63 | 935.2 | 1 | 0 | 0 |
| baselines | Memetic GA-VND | 90 | 90 | 0 | 0 | 13.81 | 40.48 | 1258 | 1 | 0 | 0 |
| baselines | DGA | 90 | 90 | 0 | 0 | 40.78 | 43.98 | 1392 | 1 | 0 | 0 |

Current ablation:

| family | comparator | blocks | ref_wins | ref_losses | ties | mean_diff_comparator_minus_ref | variable_part_improvement_pct | energy_saving_kJ | rank_biserial | p | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| current ablation (100% budget) | v5 without current | 90 | 60 | 29 | 1 | 0.0291 | 0.6996 | 21.48 | 0.4632 | 0.00015 | 0.0003 |
| current ablation (10% budget) | v5 without current @10% | 90 | 57 | 32 | 1 | 0.1029 | 2.051 | 89.47 | 0.4367 | 0.00035 | 0.00035 |

By task_count:

| family | comparator | blocks | ref_wins | ref_losses | ties | mean_diff_comparator_minus_ref | variable_part_improvement_pct | energy_saving_kJ | rank_biserial | p | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| task_count=52 | Standard ALNS (equal time) | 30 | 25 | 5 | 0 | 0.0101 | 0.4402 | 6.679 | 0.8882 | 0 | 0 |
| task_count=52 | v5 without current | 30 | 25 | 4 | 1 | 0.02364 | 0.9995 | 15.02 | 0.9356 | 1e-05 | 1e-05 |
| task_count=104 | Standard ALNS (equal time) | 30 | 30 | 0 | 0 | 0.2581 | 6.55 | 165 | 1 | 0 | 0 |
| task_count=104 | v5 without current | 30 | 14 | 16 | 0 | -0.00356 | -0.09999 | 0.6113 | -0.1097 | 0.612 | 0.612 |
| task_count=156 | Standard ALNS (equal time) | 30 | 30 | 0 | 0 | 0.3645 | 6.257 | 249.4 | 1 | 0 | 0 |
| task_count=156 | v5 without current | 30 | 21 | 9 | 0 | 0.06723 | 1.199 | 48.82 | 0.6387 | 0.00158 | 0.00158 |

## S2 new sites (zones) (405 complete blocks)

| method | mean_objective | feasible_rate | runtime_s | energy_kJ | makespan_min | mean_rank_equal_FE | strict_best_equal_FE |
|---|---|---|---|---|---|---|---|
| Standard ALNS (equal FE) | 286.9 | 0.8247 | 15.5 | 3612 | 20.83 | 1.572 | 176 |
| ARC-MEO v5 | 319.6 | 0.8247 | 9.951 | 3609 | 21.08 | 1.643 | 140 |
| Grounded Memetic GA-VND | 942.4 | 0.7259 | 6.683 | 4000 | 22.68 | 3.533 | 4 |
| ANS (native operators) | 851.1 | 0.7457 | 4.679 | 4190 | 23.43 | 4.416 | 0 |
| Memetic GA-VND | 1229 | 0.6568 | 6.666 | 4297 | 24.28 | 4.716 | 0 |
| DGA | 1364 | 0.6346 | 6.827 | 4318 | 24.46 | 5.12 | 0 |
| ARC-MEO v5 @10% | 636.1 | 0.8074 | 1.409 | 3765 | 21.94 | nan | nan |
| OR-Tools two-stage (equal time) | 1135 | 0.7901 | 10.04 | 3759 | 22.43 | nan | nan |
| Standard ALNS (equal time) | 279.6 | 0.8198 | 9.955 | 3637 | 20.92 | nan | nan |
| v5 without current | 307.1 | 0.8296 | 11.38 | 3631 | 21.09 | nan | nan |
| v5 without current @10% | 680.4 | 0.7877 | 1.537 | 3819 | 22.39 | nan | nan |

Friedman (equal evaluations): chi2 = 1436.43, p = 1.76e-308

ARC-MEO v5 versus baselines (positive mean diff = v5 better):

| family | comparator | blocks | ref_wins | ref_losses | ties | mean_diff_comparator_minus_ref | variable_part_improvement_pct | energy_saving_kJ | rank_biserial | p | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| baselines | Standard ALNS (equal time) | 405 | 210 | 134 | 61 | -40 | -87.27 | 27.48 | 0.3134 | 0 | 0 |
| baselines | OR-Tools two-stage (equal time) | 405 | 292 | 69 | 44 | 815.4 | 11.5 | 149.6 | 0.7565 | 0 | 0 |
| baselines | Standard ALNS (equal FE) | 405 | 145 | 179 | 81 | -32.73 | -94.56 | 2.322 | 0.04513 | 0.4895 | 0.4895 |
| baselines | ANS (native operators) | 405 | 393 | 6 | 6 | 531.4 | 19.61 | 580.3 | 0.9508 | 0 | 0 |
| baselines | Grounded Memetic GA-VND | 405 | 375 | 14 | 16 | 622.7 | 21.91 | 391 | 0.9707 | 0 | 0 |
| baselines | Memetic GA-VND | 405 | 394 | 2 | 9 | 909.5 | 32.17 | 687.5 | 0.982 | 0 | 0 |
| baselines | DGA | 405 | 399 | 1 | 5 | 1044 | 34.47 | 709.2 | 0.9908 | 0 | 0 |

Current ablation:

| family | comparator | blocks | ref_wins | ref_losses | ties | mean_diff_comparator_minus_ref | variable_part_improvement_pct | energy_saving_kJ | rank_biserial | p | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| current ablation (100% budget) | v5 without current | 405 | 174 | 143 | 88 | -12.49 | -93.19 | 21.83 | 0.2102 | 0.00118 | 0.00118 |
| current ablation (10% budget) | v5 without current @10% | 405 | 208 | 83 | 114 | 44.28 | -251.7 | 54.23 | 0.5139 | 0 | 0 |

By site:

| family | comparator | blocks | ref_wins | ref_losses | ties | mean_diff_comparator_minus_ref | variable_part_improvement_pct | energy_saving_kJ | rank_biserial | p | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| site=beech_ridge | Standard ALNS (equal time) | 108 | 47 | 44 | 17 | -195.7 | -12.19 | 23.7 | 0.05303 | 0.6599 | 0.7122 |
| site=beech_ridge | v5 without current | 108 | 44 | 37 | 27 | -37.21 | -11.79 | 21.22 | 0.118 | 0.3561 | 0.7122 |
| site=bingham | Standard ALNS (equal time) | 135 | 74 | 29 | 32 | 0.0309 | 1.096 | 26.01 | 0.54 | 0 | 0 |
| site=bingham | v5 without current | 135 | 48 | 44 | 43 | 0.00856 | 0.3003 | 9.417 | 0.2529 | 0.03515 | 0.03515 |
| site=north_sky_river | Standard ALNS (equal time) | 162 | 89 | 61 | 12 | 30.43 | -211 | 31.24 | 0.375 | 7e-05 | 0.00014 |
| site=north_sky_river | v5 without current | 162 | 82 | 62 | 18 | -6.432 | -225.4 | 32.57 | 0.2504 | 0.00915 | 0.00915 |
| views=4 | Standard ALNS (equal time) | 198 | 72 | 84 | 42 | -61.71 | -14.05 | -19.06 | -0.03626 | 0.6852 | 0.6852 |
| views=4 | v5 without current | 198 | 74 | 75 | 49 | -50.86 | -16.41 | 12.23 | 0.1019 | 0.2805 | 0.5609 |
| views=8 | Standard ALNS (equal time) | 207 | 138 | 50 | 19 | -19.24 | -157.3 | 72.01 | 0.4756 | 0 | 0 |
| views=8 | v5 without current | 207 | 100 | 68 | 39 | 24.21 | -166.6 | 31.01 | 0.2909 | 0.00108 | 0.00108 |

## S6 Bear Creek development replication (27 complete blocks)

| method | mean_objective | feasible_rate | runtime_s | energy_kJ | makespan_min | mean_rank_equal_FE | strict_best_equal_FE |
|---|---|---|---|---|---|---|---|
| ARC-MEO v5 | 100.5 | 1 | 44.48 | 5755 | 13.03 | 1.37 | 16 |
| Standard ALNS (equal FE) | 100.5 | 1 | 84.54 | 5776 | 13.02 | 1.63 | 9 |
| ANS (native operators) | 101.3 | 1 | 18.38 | 6450 | 15.58 | 3.63 | 0 |
| Grounded Memetic GA-VND | 101.4 | 1 | 32.32 | 6508 | 16.42 | 3.833 | 0 |
| Memetic GA-VND | 101.7 | 1 | 32.17 | 6709 | 17.48 | 5.019 | 0 |
| DGA | 101.7 | 1 | 33.05 | 6724 | 17.57 | 5.519 | 0 |
| ARC-MEO v5 @10% | 100.9 | 1 | 7.055 | 6045 | 14.45 | nan | nan |
| OR-Tools two-stage (equal time) | 100.7 | 1 | 44.61 | 5886 | 14.09 | nan | nan |
| Standard ALNS (equal time) | 100.7 | 1 | 44.5 | 5961 | 13.68 | nan | nan |
| v5 without current | 100.7 | 1 | 58.85 | 5934 | 13.45 | nan | nan |
| v5 without current @10% | 101.2 | 1 | 8.562 | 6362 | 15.26 | nan | nan |

Friedman (equal evaluations): chi2 = 112.90, p = 1e-22

ARC-MEO v5 versus baselines (positive mean diff = v5 better):

| family | comparator | blocks | ref_wins | ref_losses | ties | mean_diff_comparator_minus_ref | variable_part_improvement_pct | energy_saving_kJ | rank_biserial | p | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| baselines | Standard ALNS (equal time) | 27 | 23 | 4 | 0 | 0.2467 | 602.1 | 205.9 | 0.8201 | 5e-05 | 0.00011 |
| baselines | OR-Tools two-stage (equal time) | 27 | 26 | 1 | 0 | 0.1836 | 19.54 | 130.9 | 0.9788 | 1e-05 | 3e-05 |
| baselines | Standard ALNS (equal FE) | 27 | 16 | 9 | 2 | 0.02864 | 1596 | 21.01 | 0.2308 | 0.313 | 0.313 |
| baselines | ANS (native operators) | 27 | 27 | 0 | 0 | 0.806 | 506.4 | 694.5 | 1 | 1e-05 | 3e-05 |
| baselines | Grounded Memetic GA-VND | 27 | 27 | 0 | 0 | 0.9071 | 124.5 | 753 | 1 | 1e-05 | 3e-05 |
| baselines | Memetic GA-VND | 27 | 27 | 0 | 0 | 1.152 | 128.3 | 953.3 | 1 | 0 | 0 |
| baselines | DGA | 27 | 27 | 0 | 0 | 1.173 | 121.9 | 969 | 1 | 0 | 0 |

Current ablation:

| family | comparator | blocks | ref_wins | ref_losses | ties | mean_diff_comparator_minus_ref | variable_part_improvement_pct | energy_saving_kJ | rank_biserial | p | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| current ablation (100% budget) | v5 without current | 27 | 22 | 4 | 1 | 0.2087 | 726.1 | 178.6 | 0.7151 | 0.00144 | 0.00144 |
| current ablation (10% budget) | v5 without current @10% | 27 | 27 | 0 | 0 | 0.357 | 76.95 | 316.7 | 1 | 0 | 0 |

By task_count:

| family | comparator | blocks | ref_wins | ref_losses | ties | mean_diff_comparator_minus_ref | variable_part_improvement_pct | energy_saving_kJ | rank_biserial | p | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| task_count=96 | Standard ALNS (equal time) | 9 | 5 | 4 | 0 | -0.02435 | -3.423 | -12.28 | -0.2444 | 0.5703 | 1 |
| task_count=96 | v5 without current | 9 | 4 | 4 | 1 | -0.02614 | -3.786 | -9.372 | -0.2778 | 0.5469 | 1 |
| task_count=144 | Standard ALNS (equal time) | 9 | 9 | 0 | 0 | 0.2333 | 1766 | 141.1 | 1 | 0.00391 | 0.00781 |
| task_count=144 | v5 without current | 9 | 9 | 0 | 0 | 0.2342 | 2146 | 183.5 | 1 | 0.00391 | 0.00781 |
| task_count=192 | Standard ALNS (equal time) | 9 | 9 | 0 | 0 | 0.5313 | 44.01 | 488.9 | 1 | 0.00391 | 0.00781 |
| task_count=192 | v5 without current | 9 | 9 | 0 | 0 | 0.4181 | 36.17 | 361.6 | 1 | 0.00391 | 0.00781 |

## S3 exact validation

| method | instances | optimal_hits | mean_gap_pct | max_gap_pct | feasible_rate | runtime_mean_s |
|---|---|---|---|---|---|---|
| ANS (native operators) | 20 | 6 | 0.000547 | 0.003537 | 1 | 1.237 |
| ARC-MEO v5 | 20 | 20 | 0 | 0 | 1 | 2.08 |
| DGA | 20 | 15 | 0.000658 | 0.01296 | 1 | 1.529 |
| Exact enumeration | 20 | 20 | 0 | 0 | 1 | 0.7308 |
| Grounded Memetic GA-VND | 20 | 16 | 0.003883 | 0.04341 | 1 | 1.536 |
| Standard ALNS (equal FE) | 20 | 20 | 0 | 0 | 1 | 2.342 |
| v5 without current | 20 | 20 | 0 | 0 | 1 | 1.977 |

## S4 event-triggered replanning

| event_index | event | method | mean_objective | sd | feasible_rate | runtime_s |
|---|---|---|---|---|---|---|
| 0 | Nominal | ANS (native operators) | 71.36 | 0.1353 | 1 | 5.136 |
| 0 | Nominal | ARC-MEO v5 (cold start) | 70.47 | 0.0554 | 1 | 12.97 |
| 0 | Nominal | ARC-MEO v5 (warm start) | 70.47 | 0.0554 | 1 | 13 |
| 0 | Nominal | Grounded Memetic GA-VND | 71.15 | 0.0712 | 1 | 8.023 |
| 0 | Nominal | Standard ALNS (equal FE) | 70.58 | 0.0696 | 1 | 19.3 |
| 0 | Nominal | Standard ALNS (equal time) | 70.7 | 0.0732 | 1 | 12.98 |
| 1 | RF Shadow | ANS (native operators) | 71.81 | 0.394 | 1 | 5.127 |
| 1 | RF Shadow | ARC-MEO v5 (cold start) | 70.54 | 0.0306 | 1 | 12.73 |
| 1 | RF Shadow | ARC-MEO v5 (warm start) | 70.52 | 0.0111 | 1 | 12.79 |
| 1 | RF Shadow | Grounded Memetic GA-VND | 71.15 | 0.1427 | 1 | 8.004 |
| 1 | RF Shadow | Standard ALNS (equal FE) | 70.68 | 0.0538 | 1 | 19.07 |
| 1 | RF Shadow | Standard ALNS (equal time) | 70.74 | 0.0858 | 1 | 12.74 |
| 2 | Two-Base Outage | ANS (native operators) | 73.81 | 2.989 | 0.8 | 5.143 |
| 2 | Two-Base Outage | ARC-MEO v5 (cold start) | 70.94 | 0.0649 | 1 | 12.85 |
| 2 | Two-Base Outage | ARC-MEO v5 (warm start) | 70.84 | 0.0302 | 1 | 12.77 |
| 2 | Two-Base Outage | Grounded Memetic GA-VND | 141.2 | 17.71 | 0 | 8.008 |
| 2 | Two-Base Outage | Standard ALNS (equal FE) | 70.99 | 0.0753 | 1 | 19.38 |
| 2 | Two-Base Outage | Standard ALNS (equal time) | 71.19 | 0.0943 | 1 | 12.85 |
| 3 | Data Surge | ANS (native operators) | 72.49 | 0.3323 | 1 | 5.133 |
| 3 | Data Surge | ARC-MEO v5 (cold start) | 71.28 | 0.0334 | 1 | 12.73 |
| 3 | Data Surge | ARC-MEO v5 (warm start) | 71.26 | 0.0123 | 1 | 12.71 |
| 3 | Data Surge | Grounded Memetic GA-VND | 71.93 | 0.1147 | 1 | 8.019 |
| 3 | Data Surge | Standard ALNS (equal FE) | 71.37 | 0.0481 | 1 | 19.29 |
| 3 | Data Surge | Standard ALNS (equal time) | 71.55 | 0.0858 | 1 | 12.74 |
| 4 | Combined Disturbance | ANS (native operators) | 80.65 | 19.01 | 0.7 | 5.144 |
| 4 | Combined Disturbance | ARC-MEO v5 (cold start) | 71.74 | 0.0815 | 1 | 12.75 |
| 4 | Combined Disturbance | ARC-MEO v5 (warm start) | 71.66 | 0.0478 | 1 | 12.69 |
| 4 | Combined Disturbance | Grounded Memetic GA-VND | 141.9 | 31.76 | 0.1 | 8.012 |
| 4 | Combined Disturbance | Standard ALNS (equal FE) | 71.84 | 0.0245 | 1 | 19.56 |
| 4 | Combined Disturbance | Standard ALNS (equal time) | 72 | 0.1061 | 1 | 12.76 |
| 5 | Recovery | ANS (native operators) | 71.36 | 0.1353 | 1 | 5.103 |
| 5 | Recovery | ARC-MEO v5 (cold start) | 70.47 | 0.0554 | 1 | 12.78 |
| 5 | Recovery | ARC-MEO v5 (warm start) | 70.44 | 0.0236 | 1 | 12.7 |
| 5 | Recovery | Grounded Memetic GA-VND | 71.15 | 0.0712 | 1 | 7.976 |
| 5 | Recovery | Standard ALNS (equal FE) | 70.58 | 0.0696 | 1 | 19.02 |
| 5 | Recovery | Standard ALNS (equal time) | 70.7 | 0.0732 | 1 | 12.78 |

Warm vs cold start (ARC-MEO v5):

| event | warm_wins | warm_losses | mean_gain | p |
|---|---|---|---|---|
| Combined Disturbance | 9 | 1 | 0.08169 | 0.00391 |
| Data Surge | 6 | 4 | 0.02332 | 0.1055 |
| Nominal | 0 | 0 | 0 | 1 |
| RF Shadow | 8 | 2 | 0.02087 | 0.04883 |
| Recovery | 8 | 2 | 0.03446 | 0.1055 |
| Two-Base Outage | 9 | 1 | 0.101 | 0.00391 |

## S5 sensitivity (Locust Ridge N = 104)

| condition | runs | v5 wins vs Standard ALNS (equal time) | p vs Standard ALNS (equal time) | v5 wins vs Grounded Memetic GA-VND | p vs Grounded Memetic GA-VND | v5 task-support agreement with nominal | v5 support-set Jaccard with nominal | v5 mean energy kJ | v5 feasible |
|---|---|---|---|---|---|---|---|---|---|
| NLOS penalty 10 dB | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.8596 | 1 | 6932 | 1 |
| NLOS penalty 18 dB | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.6702 | 0.7778 | 6985 | 1 |
| balance weight x0.5 | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.8077 | 1 | 6923 | 1 |
| balance weight x2 | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.7865 | 1 | 6924 | 1 |
| drag coefficient +20% | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.8452 | 0.9778 | 7017 | 1 |
| drag coefficient -20% | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.8202 | 0.9778 | 6840 | 1 |
| energy weight x0.5 | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.8288 | 1 | 6925 | 1 |
| energy weight x2 | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.8154 | 1 | 6926 | 1 |
| hover power +20% | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.851 | 1 | 7542 | 1 |
| hover power -20% | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.8221 | 0.9778 | 6309 | 1 |
| makespan weight x0.5 | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.826 | 0.9778 | 6928 | 1 |
| makespan weight x2 | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.7923 | 0.9778 | 6931 | 1 |
| nominal | 10 | 10/0 | 0.002 | 10/0 | 0.002 | nan | nan | 6920 | 1 |
| path-loss exponents +10% | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.826 | 0.9333 | 6942 | 0 |
| path-loss exponents -10% | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.824 | 0.9778 | 6917 | 1 |
| payload 200 MB | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.8135 | 0.9778 | 6929 | 1 |
| payload 80 MB | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.8106 | 0.9556 | 6935 | 1 |
| wind 0 m/s | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.8644 | 1 | 6725 | 1 |
| wind 10 m/s | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.8433 | 0.9778 | 7541 | 1 |
| wind from 180 deg | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.2875 | 0.76 | 6909 | 1 |
| wind from 90 deg | 10 | 10/0 | 0.002 | 10/0 | 0.002 | 0.8038 | 1 | 6922 | 1 |

## New-site instances and cost-library build times

| zone | views | physical_turbines | task_count | fleet_size | support_candidates | terrain_library_s | terrain_library_from_cache | build_s | status |
|---|---|---|---|---|---|---|---|---|---|
| beech_ridge__z1 | 4 | 8 | 32 | 2 | 10 | 0.007 | True | 0.13 | included |
| beech_ridge__z1 | 8 | 8 | 64 | 4 | 10 | 0.001 | True | 0.26 | included |
| beech_ridge__z2 | 4 | 8 | 32 | 2 | 10 | 0.001 | True | 0.21 | excluded: structurally infeasible (task without admissible support) |
| beech_ridge__z2 | 8 | 8 | 64 | 4 | 10 | 0.001 | True | 0.34 | excluded: structurally infeasible (task without admissible support) |
| beech_ridge__z3 | 4 | 9 | 36 | 3 | 10 | 0.001 | True | 0.41 | included |
| beech_ridge__z3 | 8 | 9 | 72 | 6 | 10 | 0.001 | True | 0.55 | included |
| beech_ridge__z4 | 4 | 8 | 32 | 2 | 10 | 0.004 | True | 0.22 | included |
| beech_ridge__z4 | 8 | 8 | 64 | 4 | 10 | 0.001 | True | 0.28 | included |
| beech_ridge__z5 | 4 | 16 | 64 | 4 | 10 | 0.002 | True | 0.37 | included |
| beech_ridge__z5 | 8 | 17 | 136 | 17 | 21 | 0.002 | True | 0.85 | included |
| beech_ridge__z6 | 4 | 8 | 32 | 2 | 10 | 0.001 | True | 0.41 | included |
| beech_ridge__z6 | 8 | 8 | 64 | 4 | 10 | 0.002 | True | 0.46 | included |
| beech_ridge__z7 | 4 | 9 | 36 | 3 | 10 | 0.001 | True | 0.27 | included |
| beech_ridge__z7 | 8 | 9 | 72 | 6 | 10 | 0.002 | True | 0.5 | included |
| bingham__z1 | 4 | 7 | 28 | 2 | 10 | 0.001 | True | 0.11 | included |
| bingham__z1 | 8 | 7 | 56 | 4 | 10 | 0.001 | True | 0.18 | included |
| bingham__z2 | 4 | 7 | 28 | 2 | 10 | 0.001 | True | 0.18 | included |
| bingham__z2 | 8 | 7 | 56 | 4 | 10 | 0.001 | True | 0.28 | included |
| bingham__z3 | 4 | nan | nan | nan | nan | nan | nan | nan | not instantiated: too few tasks for >= 2 UAVs at 8-16 tasks each; use more views per turbine |
| bingham__z3 | 8 | 3 | 24 | 2 | 10 | 0.001 | True | 0.1 | included |
| bingham__z4 | 4 | 4 | 16 | 2 | 10 | 0.001 | True | 0.12 | included |
| bingham__z4 | 8 | 4 | 32 | 2 | 10 | 0.003 | True | 0.18 | included |
| bingham__z5 | 4 | 7 | 28 | 2 | 10 | 0.001 | True | 0.17 | included |
| bingham__z5 | 8 | 7 | 56 | 4 | 10 | 0.001 | True | 0.22 | included |
| bingham__z6 | 4 | 7 | 28 | 2 | 10 | 0.001 | True | 0.16 | included |
| bingham__z6 | 8 | 7 | 56 | 4 | 10 | 0.001 | True | 0.21 | included |
| bingham__z7 | 4 | 7 | 28 | 2 | 10 | 0.001 | True | 0.14 | included |
| bingham__z7 | 8 | 7 | 56 | 4 | 10 | 0.001 | True | 0.23 | included |
| bingham__z8 | 4 | 14 | 56 | 4 | 10 | 0.002 | True | 0.22 | included |
| bingham__z8 | 8 | 14 | 112 | 8 | 12 | 0.002 | True | 0.42 | included |
| north_sky_river__z1 | 4 | 6 | 24 | 2 | 10 | 0.001 | True | 0.13 | included |
| north_sky_river__z1 | 8 | 6 | 48 | 4 | 10 | 0.001 | True | 0.23 | included |
| north_sky_river__z2 | 4 | 12 | 48 | 4 | 10 | 0.002 | True | 0.24 | included |
| north_sky_river__z2 | 8 | 12 | 96 | 8 | 12 | 0.002 | True | 0.43 | included |
| north_sky_river__z3 | 4 | 7 | 28 | 2 | 10 | 0.001 | True | 0.19 | included |
| north_sky_river__z3 | 8 | 7 | 56 | 4 | 10 | 0.001 | True | 0.26 | included |
| north_sky_river__z4 | 4 | 12 | 48 | 4 | 10 | 0.001 | True | 0.22 | included |
| north_sky_river__z4 | 8 | 12 | 96 | 8 | 12 | 0.004 | True | 0.44 | included |
| north_sky_river__z5 | 4 | 13 | 52 | 4 | 10 | 0.002 | True | 0.3 | included |
| north_sky_river__z5 | 8 | 13 | 104 | 8 | 12 | 0.002 | True | 0.55 | included |
| north_sky_river__z6 | 4 | 12 | 48 | 4 | 10 | 0.002 | True | 0.3 | included |
| north_sky_river__z6 | 8 | 12 | 96 | 8 | 12 | 0.002 | True | 0.48 | included |
| north_sky_river__z7 | 4 | 13 | 52 | 4 | 10 | 0.004 | True | 0.3 | included |
| north_sky_river__z7 | 8 | 13 | 104 | 8 | 12 | 0.002 | True | 0.48 | included |
| north_sky_river__z8 | 4 | 13 | 52 | 4 | 10 | 0.002 | True | 0.3 | included |
| north_sky_river__z8 | 8 | 13 | 104 | 8 | 12 | 0.002 | True | 0.47 | included |
| north_sky_river__z9 | 4 | 12 | 48 | 4 | 10 | 0.001 | True | 0.22 | included |
| north_sky_river__z9 | 8 | 12 | 96 | 8 | 12 | 0.002 | True | 0.39 | included |
