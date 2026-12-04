# Revision run under evaluator v3: results summary

Quality compared on blocks where both methods are feasible; variable part = objective - 7.85 K; positive savings favour ARC-MEO v5.

## Instances (Part 1)

| stage | status_class | instances |
|---|---|---|
| S1 | included  | 9 |
| S2 | excluded proven infeasible | 24 |
| S2 | included  | 117 |
| S2 | not instantiated  | 3 |
| S6 | included  | 9 |

Cost-library construction time per instance (s, cold in-memory cache):

| ('stage', '') | ('viewpoint_s', 'median') | ('viewpoint_s', 'max') | ('terrain_library_s', 'median') | ('terrain_library_s', 'max') | ('radio_library_s', 'median') | ('radio_library_s', 'max') | ('total_library_s', 'median') | ('total_library_s', 'max') | ('certificate_s', 'median') | ('certificate_s', 'max') |
|---|---|---|---|---|---|---|---|---|---|---|
| S1 | 0.281 | 0.397 | 1.887 | 2.138 | 0.192 | 0.372 | 2.821 | 4.731 | 0.829 | 4.414 |
| S2 | 0.279 | 0.658 | 3.976 | 6.819 | 0.081 | 0.453 | 4.684 | 9.47 | 0.083 | 11.43 |
| S6 | 0.32 | 0.436 | 1.997 | 2.225 | 0.335 | 0.566 | 3.94 | 4.994 | 3.613 | 13.58 |

## S1 (90 blocks; blocks infeasible for every method: 0)

| method | blocks | feasible_rate | runtime_s | runtime_median_s | var_part_feasible | energy_kJ | makespan_min | balance_cv | upload_s | max_battery_util | mean_rank_equal_FE | strict_best_equal_FE |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ARC-MEO v5 | 90 | 1 | 40.52 | 34.84 | 7.543 | 6824 | 19.86 | 0.1174 | 209.4 | 0.7132 | 1.244 | 65 |
| Standard ALNS (equal FE) | 90 | 1 | 64.4 | 52.73 | 7.637 | 6839 | 22.03 | 0.1766 | 209.4 | 0.8084 | 1.756 | 19 |
| Grounded Memetic GA-VND | 90 | 0.8556 | 26.99 | 22.79 | 7.846 | 7060 | 23.13 | 0.1641 | 191.3 | 0.8476 | 3.989 | 0 |
| ANS (native operators) | 90 | 1 | 16.94 | 15.18 | 8.543 | 7718 | 23.59 | 0.1693 | 212.3 | 0.865 | 4.178 | 0 |
| Memetic GA-VND | 90 | 0.7556 | 26.81 | 22.72 | 8.082 | 7274 | 23.76 | 0.1672 | 197.5 | 0.8744 | 4.533 | 0 |
| DGA | 90 | 0.7222 | 27.66 | 23.36 | 7.918 | 7120 | 23.8 | 0.1636 | 191.1 | 0.8757 | 5.3 | 0 |
| ARC-MEO v5 @10% | 90 | 1 | 5.749 | 4.705 | 7.952 | 7185 | 21.4 | 0.1444 | 210.3 | 0.7756 | nan | nan |
| OR-Tools two-stage (equal time) | 90 | 1 | 40.67 | 35.02 | 8.331 | 7484 | 24.01 | 0.2005 | 207 | 0.8921 | nan | nan |
| Standard ALNS (equal time) | 90 | 1 | 40.54 | 34.85 | 7.766 | 6974 | 21.88 | 0.1671 | 212.5 | 0.7996 | nan | nan |
| v5 without current | 90 | 1 | 51.53 | 41.87 | 7.567 | 6838 | 20.2 | 0.1221 | 209.6 | 0.7277 | nan | nan |
| v5 without current @10% | 90 | 1 | 6.867 | 5.363 | 8.006 | 7222 | 21.93 | 0.1548 | 211.3 | 0.7977 | nan | nan |

Friedman (equal evaluations, all blocks): chi2 = 338.45, p = 5.37e-71

### ARC-MEO v5 vs baselines

| family | comparator | blocks | both_feasible | feasible_only_v5 | feasible_only_other | p_feasibility | v5_better | other_better | ties | p | rank_biserial | var_part_impr_median_pct | var_part_impr_mean_pct | energy_saving_kJ | makespan_saving_min | upload_saving_s | balance_cv_reduction | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary: v5 vs baselines | Standard ALNS (equal time) | 90 | 90 | 0 | 0 | 1 | 90 | 0 | 0 | 0 | 1 | 2.841 | 2.428 | 149.8 | 2.015 | 3.096 | 0.04972 | 0 |
| primary: v5 vs baselines | OR-Tools two-stage (equal time) | 90 | 90 | 0 | 0 | 1 | 90 | 0 | 0 | 0 | 1 | 8.741 | 8.666 | 660.7 | 4.146 | -2.376 | 0.08317 | 0 |
| primary: v5 vs baselines | Standard ALNS (equal FE) | 90 | 90 | 0 | 0 | 1 | 65 | 19 | 6 | 0 | 0.809 | 0.4525 | 1.063 | 15.69 | 2.165 | 0.02294 | 0.05921 | 0 |
| primary: v5 vs baselines | ANS (native operators) | 90 | 90 | 0 | 0 | 1 | 90 | 0 | 0 | 0 | 1 | 11.46 | 11.57 | 893.8 | 3.725 | 2.931 | 0.05189 | 0 |
| primary: v5 vs baselines | Grounded Memetic GA-VND | 90 | 77 | 13 | 0 | 0.00024 | 77 | 0 | 0 | 0 | 1 | 10.13 | 10.67 | 809.7 | 3.501 | 3.12 | 0.05584 | 0 |
| primary: v5 vs baselines | Memetic GA-VND | 90 | 68 | 22 | 0 | 0 | 68 | 0 | 0 | 0 | 1 | 12.16 | 12.43 | 936.2 | 4.051 | 6.274 | 0.05916 | 0 |
| primary: v5 vs baselines | DGA | 90 | 65 | 25 | 0 | 0 | 65 | 0 | 0 | 0 | 1 | 13.13 | 13.06 | 962.5 | 4.134 | 6.585 | 0.05782 | 0 |

### Current ablation

| family | comparator | blocks | both_feasible | feasible_only_v5 | feasible_only_other | p_feasibility | v5_better | other_better | ties | p | rank_biserial | var_part_impr_median_pct | var_part_impr_mean_pct | energy_saving_kJ | makespan_saving_min | upload_saving_s | balance_cv_reduction | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| current 100% | v5 without current | 90 | 90 | 0 | 0 | 1 | 54 | 34 | 2 | 0.01269 | 0.3059 | 0.01866 | 0.3881 | 14.58 | 0.3347 | 0.2264 | 0.0047 | 0.0167 |
| current 10% | v5 without current @10% | 90 | 90 | 0 | 0 | 1 | 54 | 36 | 0 | 0.00835 | 0.3201 | 0.743 | 0.9408 | 36.64 | 0.5295 | 1.017 | 0.01047 | 0.0167 |

### By task_count (descriptive, uncorrected)

| family | comparator | both_feasible | feasible_only_v5 | feasible_only_other | v5_better | other_better | ties | p | var_part_impr_median_pct | energy_saving_kJ | makespan_saving_min |
|---|---|---|---|---|---|---|---|---|---|---|---|
| task_count=52 | Standard ALNS (equal time) | 30 | 0 | 0 | 30 | 0 | 0 | 0 | 0.2669 | 13.07 | 0.06903 |
| task_count=52 | OR-Tools two-stage (equal time) | 30 | 0 | 0 | 30 | 0 | 0 | 0 | 6.155 | 112.8 | 1.963 |
| task_count=52 | Standard ALNS (equal FE) | 30 | 0 | 0 | 10 | 14 | 6 | 0.3756 | 0 | 2.018 | 0.03162 |
| task_count=52 | ANS (native operators) | 30 | 0 | 0 | 30 | 0 | 0 | 0 | 10.22 | 376.8 | 3.515 |
| task_count=52 | Grounded Memetic GA-VND | 30 | 0 | 0 | 30 | 0 | 0 | 0 | 7.843 | 266.7 | 3.662 |
| task_count=52 | Memetic GA-VND | 28 | 2 | 0 | 28 | 0 | 0 | 0 | 10.47 | 367.4 | 3.86 |
| task_count=52 | DGA | 28 | 2 | 0 | 28 | 0 | 0 | 0 | 10.91 | 399.1 | 4.1 |
| task_count=52 | v5 without current | 30 | 0 | 0 | 21 | 7 | 2 | 0.00064 | 0.01177 | 22.36 | 0.2754 |
| task_count=104 | Standard ALNS (equal time) | 30 | 0 | 0 | 30 | 0 | 0 | 0 | 3.747 | 191.5 | 2.786 |
| task_count=104 | OR-Tools two-stage (equal time) | 30 | 0 | 0 | 30 | 0 | 0 | 0 | 14.21 | 988.1 | 6.2 |
| task_count=104 | Standard ALNS (equal FE) | 30 | 0 | 0 | 29 | 1 | 0 | 0 | 2.321 | 42.91 | 3.2 |
| task_count=104 | ANS (native operators) | 30 | 0 | 0 | 30 | 0 | 0 | 0 | 13.2 | 978.1 | 4.384 |
| task_count=104 | Grounded Memetic GA-VND | 30 | 0 | 0 | 30 | 0 | 0 | 0 | 9.844 | 807.5 | 2.972 |
| task_count=104 | Memetic GA-VND | 22 | 8 | 0 | 22 | 0 | 0 | 0 | 12.85 | 1065 | 3.89 |
| task_count=104 | DGA | 22 | 8 | 0 | 22 | 0 | 0 | 0 | 13.66 | 1127 | 4.041 |
| task_count=104 | v5 without current | 30 | 0 | 0 | 18 | 12 | 0 | 0.1981 | 0.03999 | 13.73 | -0.05824 |
| task_count=156 | Standard ALNS (equal time) | 30 | 0 | 0 | 30 | 0 | 0 | 0 | 3.163 | 244.7 | 3.19 |
| task_count=156 | OR-Tools two-stage (equal time) | 30 | 0 | 0 | 30 | 0 | 0 | 0 | 8.741 | 881.1 | 4.275 |
| task_count=156 | Standard ALNS (equal FE) | 30 | 0 | 0 | 26 | 4 | 0 | 6e-05 | 0.7199 | 2.124 | 3.264 |
| task_count=156 | ANS (native operators) | 30 | 0 | 0 | 30 | 0 | 0 | 0 | 11.26 | 1326 | 3.275 |
| task_count=156 | Grounded Memetic GA-VND | 17 | 13 | 0 | 17 | 0 | 0 | 2e-05 | 13.42 | 1772 | 4.149 |
| task_count=156 | Memetic GA-VND | 18 | 12 | 0 | 18 | 0 | 0 | 1e-05 | 13.04 | 1664 | 4.545 |
| task_count=156 | DGA | 15 | 15 | 0 | 15 | 0 | 0 | 6e-05 | 13.26 | 1774 | 4.335 |
| task_count=156 | v5 without current | 30 | 0 | 0 | 15 | 15 | 0 | 0.4161 | 0.02412 | 7.66 | 0.7871 |

### Equal time and time-to-target (derived from best-so-far traces)

| comparator | blocks | both_feasible_at_v5_time | v5_better_at_equal_time | other_better_at_equal_time | p_equal_time | reaches_v5_value_within_its_budget | median_time_ratio_to_reach_v5 |
|---|---|---|---|---|---|---|---|
| Standard ALNS (equal FE) | 90 | 90 | 69 | 15 | 0 | 25 | 0.72 |
| v5 without current | 90 | 90 | 66 | 22 | 0 | 36 | 0.9198 |

## S2 (351 blocks; blocks infeasible for every method: 3)

| method | blocks | feasible_rate | runtime_s | runtime_median_s | var_part_feasible | energy_kJ | makespan_min | balance_cv | upload_s | max_battery_util | mean_rank_equal_FE | strict_best_equal_FE |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Standard ALNS (equal FE) | 351 | 0.9687 | 24.81 | 19.11 | 3.93 | 3352 | 19.3 | 0.1371 | 101.2 | 0.6813 | 1.558 | 142 |
| ARC-MEO v5 | 351 | 0.9858 | 16.68 | 13.53 | 3.938 | 3352 | 19.45 | 0.1404 | 104.2 | 0.6879 | 1.603 | 116 |
| Grounded Memetic GA-VND | 351 | 0.8661 | 12.01 | 9.655 | 4.042 | 3437 | 20.41 | 0.1508 | 99.21 | 0.7239 | 3.497 | 3 |
| Memetic GA-VND | 351 | 0.7949 | 11.98 | 9.564 | 4.112 | 3501 | 21.09 | 0.1528 | 93.53 | 0.753 | 4.638 | 0 |
| ANS (native operators) | 351 | 0.8832 | 9.227 | 7.486 | 4.262 | 3649 | 21.22 | 0.1485 | 95.65 | 0.7558 | 4.769 | 0 |
| DGA | 351 | 0.7778 | 12.16 | 9.676 | 4.152 | 3538 | 21.11 | 0.1547 | 94.87 | 0.7535 | 4.934 | 1 |
| ARC-MEO v5 @10% | 351 | 0.9516 | 2.31 | 1.537 | 4.05 | 3449 | 19.94 | 0.1444 | 105.9 | 0.7059 | nan | nan |
| OR-Tools two-stage (equal time) | 351 | 0.9316 | 16.82 | 13.65 | 3.964 | 3366 | 19.82 | 0.1472 | 104.2 | 0.7024 | nan | nan |
| Standard ALNS (equal time) | 351 | 0.9658 | 16.69 | 13.54 | 3.946 | 3367 | 19.33 | 0.1361 | 102.4 | 0.6819 | nan | nan |
| v5 without current | 351 | 0.9829 | 18.68 | 14.14 | 3.95 | 3364 | 19.43 | 0.1399 | 104 | 0.687 | nan | nan |
| v5 without current @10% | 351 | 0.9373 | 2.494 | 1.572 | 4.102 | 3495 | 20.11 | 0.1487 | 106.4 | 0.7124 | nan | nan |

Friedman (equal evaluations, all blocks): chi2 = 1252.13, p = 1.5e-268

### ARC-MEO v5 vs baselines

| family | comparator | blocks | both_feasible | feasible_only_v5 | feasible_only_other | p_feasibility | v5_better | other_better | ties | p | rank_biserial | var_part_impr_median_pct | var_part_impr_mean_pct | energy_saving_kJ | makespan_saving_min | upload_saving_s | balance_cv_reduction | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary: v5 vs baselines | Standard ALNS (equal time) | 351 | 339 | 7 | 0 | 0.01562 | 152 | 122 | 65 | 0.02094 | 0.161 | 0 | 0.09974 | 20.41 | -0.00496 | -1.634 | -0.00129 | 0.04189 |
| primary: v5 vs baselines | OR-Tools two-stage (equal time) | 351 | 326 | 20 | 1 | 2e-05 | 214 | 66 | 46 | 0 | 0.7007 | 0.6066 | 2.021 | 68.96 | 0.5385 | 3.667 | 0.00965 | 0 |
| primary: v5 vs baselines | Standard ALNS (equal FE) | 351 | 340 | 6 | 0 | 0.03125 | 110 | 142 | 88 | 0.7993 | -0.01848 | 0 | -0.1015 | 7.177 | -0.04795 | -2.736 | -0.00061 | 0.7993 |
| primary: v5 vs baselines | ANS (native operators) | 351 | 310 | 36 | 0 | 0 | 307 | 3 | 0 | 0 | 0.9837 | 6.746 | 8.726 | 437.1 | 1.989 | -2.08 | 0.01437 | 0 |
| primary: v5 vs baselines | Grounded Memetic GA-VND | 351 | 304 | 42 | 0 | 0 | 285 | 12 | 7 | 0 | 0.9719 | 2.71 | 5.072 | 273.9 | 1.196 | 3.605 | 0.01831 | 0 |
| primary: v5 vs baselines | Memetic GA-VND | 351 | 279 | 67 | 0 | 0 | 275 | 0 | 4 | 0 | 1 | 6.701 | 8.417 | 404.3 | 1.94 | 4.056 | 0.02115 | 0 |
| primary: v5 vs baselines | DGA | 351 | 273 | 73 | 0 | 0 | 271 | 0 | 2 | 0 | 1 | 6.935 | 8.814 | 430.5 | 2.042 | 4.405 | 0.02251 | 0 |

### Current ablation

| family | comparator | blocks | both_feasible | feasible_only_v5 | feasible_only_other | p_feasibility | v5_better | other_better | ties | p | rank_biserial | var_part_impr_median_pct | var_part_impr_mean_pct | energy_saving_kJ | makespan_saving_min | upload_saving_s | balance_cv_reduction | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| current 100% | v5 without current | 351 | 343 | 3 | 2 | 1 | 140 | 131 | 72 | 0.00531 | 0.1962 | 0 | 0.2336 | 18.27 | -0.00065 | -0.01906 | -0.00082 | 0.00531 |
| current 10% | v5 without current @10% | 351 | 322 | 12 | 7 | 0.3593 | 163 | 97 | 62 | 0 | 0.422 | 0.00395 | 0.9374 | 47.44 | 0.2866 | 2.029 | 0.00714 | 0 |

### By site / views (descriptive, uncorrected)

| family | comparator | both_feasible | feasible_only_v5 | feasible_only_other | v5_better | other_better | ties | p | var_part_impr_median_pct | energy_saving_kJ | makespan_saving_min |
|---|---|---|---|---|---|---|---|---|---|---|---|
| site=beech_ridge | Standard ALNS (equal time) | 86 | 1 | 0 | 29 | 43 | 14 | 0.442 | -0.00139 | 25.62 | -0.162 |
| site=beech_ridge | OR-Tools two-stage (equal time) | 81 | 6 | 0 | 31 | 35 | 15 | 0.3052 | 0 | 8.806 | 0.217 |
| site=beech_ridge | Standard ALNS (equal FE) | 87 | 0 | 0 | 26 | 40 | 21 | 0.6944 | 0 | 19.54 | -0.04173 |
| site=beech_ridge | ANS (native operators) | 84 | 3 | 0 | 83 | 1 | 0 | 0 | 4.548 | 561 | 2.096 |
| site=beech_ridge | Grounded Memetic GA-VND | 80 | 7 | 0 | 76 | 4 | 0 | 0 | 1.077 | 325.3 | 0.9974 |
| site=beech_ridge | Memetic GA-VND | 68 | 19 | 0 | 68 | 0 | 0 | 0 | 4.475 | 520.2 | 2.314 |
| site=beech_ridge | DGA | 65 | 22 | 0 | 65 | 0 | 0 | 0 | 5.294 | 547.5 | 2.261 |
| site=beech_ridge | v5 without current | 87 | 0 | 0 | 27 | 40 | 20 | 0.5363 | 0 | 37.56 | 0.04835 |
| site=bingham | Standard ALNS (equal time) | 135 | 0 | 0 | 60 | 32 | 43 | 0.03459 | 0 | 6.479 | 0.03857 |
| site=bingham | OR-Tools two-stage (equal time) | 135 | 0 | 0 | 96 | 13 | 26 | 0 | 0.2747 | 47.35 | 0.4257 |
| site=bingham | Standard ALNS (equal FE) | 135 | 0 | 0 | 34 | 43 | 58 | 0.4524 | 0 | -0.3474 | 0.03642 |
| site=bingham | ANS (native operators) | 135 | 0 | 0 | 135 | 0 | 0 | 0 | 5.02 | 234.6 | 1.651 |
| site=bingham | Grounded Memetic GA-VND | 135 | 0 | 0 | 127 | 2 | 6 | 0 | 2.234 | 134 | 0.9278 |
| site=bingham | Memetic GA-VND | 134 | 1 | 0 | 130 | 0 | 4 | 0 | 5.079 | 224.5 | 1.528 |
| site=bingham | DGA | 134 | 1 | 0 | 132 | 0 | 2 | 0 | 6.133 | 252.2 | 1.617 |
| site=bingham | v5 without current | 135 | 0 | 0 | 58 | 36 | 41 | 0.00659 | 0 | 8.198 | -0.01716 |
| site=north_sky_river | Standard ALNS (equal time) | 118 | 6 | 0 | 63 | 47 | 8 | 0.00406 | 0.04066 | 32.56 | 0.05971 |
| site=north_sky_river | OR-Tools two-stage (equal time) | 110 | 14 | 1 | 87 | 18 | 5 | 0 | 3.506 | 139.8 | 0.9138 |
| site=north_sky_river | Standard ALNS (equal FE) | 118 | 6 | 0 | 50 | 59 | 9 | 0.796 | -0.00098 | 6.67 | -0.1491 |
| site=north_sky_river | ANS (native operators) | 91 | 33 | 0 | 89 | 2 | 0 | 0 | 9.339 | 623.1 | 2.39 |
| site=north_sky_river | Grounded Memetic GA-VND | 89 | 35 | 0 | 82 | 6 | 1 | 0 | 4.537 | 440 | 1.782 |
| site=north_sky_river | Memetic GA-VND | 77 | 47 | 0 | 77 | 0 | 0 | 0 | 9.041 | 614.8 | 2.328 |
| site=north_sky_river | DGA | 74 | 50 | 0 | 74 | 0 | 0 | 0 | 10.1 | 650.8 | 2.619 |
| site=north_sky_river | v5 without current | 121 | 3 | 2 | 55 | 55 | 11 | 0.05095 | 0 | 15.64 | -0.01745 |
| views=4 | Standard ALNS (equal time) | 168 | 7 | 0 | 52 | 78 | 38 | 0.00054 | 0 | -8.126 | -0.06908 |
| views=4 | OR-Tools two-stage (equal time) | 164 | 11 | 1 | 99 | 39 | 26 | 0 | 0.5421 | 80.54 | 0.4027 |
| views=4 | Standard ALNS (equal FE) | 169 | 6 | 0 | 42 | 83 | 44 | 0.00043 | 0 | -3.805 | -0.0443 |
| views=4 | ANS (native operators) | 156 | 19 | 0 | 153 | 3 | 0 | 0 | 3.985 | 282.4 | 1.452 |
| views=4 | Grounded Memetic GA-VND | 153 | 22 | 0 | 140 | 7 | 6 | 0 | 1.36 | 84.91 | 0.4626 |
| views=4 | Memetic GA-VND | 134 | 41 | 0 | 130 | 0 | 4 | 0 | 3.196 | 222.6 | 1.281 |
| views=4 | DGA | 127 | 48 | 0 | 126 | 0 | 1 | 0 | 3.443 | 219.8 | 1.352 |
| views=4 | v5 without current | 172 | 3 | 2 | 60 | 75 | 37 | 0.8657 | 0 | 2.167 | 0.00601 |
| views=8 | Standard ALNS (equal time) | 171 | 0 | 0 | 100 | 44 | 27 | 1e-05 | 0.2934 | 48.45 | 0.05803 |
| views=8 | OR-Tools two-stage (equal time) | 162 | 9 | 0 | 115 | 27 | 20 | 0 | 0.8576 | 57.25 | 0.676 |
| views=8 | Standard ALNS (equal FE) | 171 | 0 | 0 | 68 | 59 | 44 | 0.05439 | 0 | 18.03 | -0.05157 |
| views=8 | ANS (native operators) | 154 | 17 | 0 | 154 | 0 | 0 | 0 | 9.022 | 593.8 | 2.532 |
| views=8 | Grounded Memetic GA-VND | 151 | 20 | 0 | 145 | 5 | 1 | 0 | 5.212 | 465.4 | 1.939 |
| views=8 | Memetic GA-VND | 145 | 26 | 0 | 145 | 0 | 0 | 0 | 9.459 | 572.2 | 2.549 |
| views=8 | DGA | 146 | 25 | 0 | 145 | 0 | 1 | 0 | 10.73 | 613.9 | 2.642 |
| views=8 | v5 without current | 171 | 0 | 0 | 80 | 56 | 35 | 0.00145 | 0 | 34.47 | -0.00734 |

### Equal time and time-to-target (derived from best-so-far traces)

| comparator | blocks | both_feasible_at_v5_time | v5_better_at_equal_time | other_better_at_equal_time | p_equal_time | reaches_v5_value_within_its_budget | median_time_ratio_to_reach_v5 |
|---|---|---|---|---|---|---|---|
| Standard ALNS (equal FE) | 351 | 340 | 128 | 135 | 0.5631 | 232 | 0.1043 |
| v5 without current | 351 | 343 | 143 | 127 | 0.00087 | 208 | 0.362 |

## S6 (27 blocks; blocks infeasible for every method: 0)

| method | blocks | feasible_rate | runtime_s | runtime_median_s | var_part_feasible | energy_kJ | makespan_min | balance_cv | upload_s | max_battery_util | mean_rank_equal_FE | strict_best_equal_FE |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ARC-MEO v5 | 27 | 1 | 64.97 | 61.46 | 6.193 | 5621 | 13.21 | 0.1437 | 176.9 | 0.4427 | 1.444 | 15 |
| Standard ALNS (equal FE) | 27 | 1 | 122 | 127.2 | 6.239 | 5636 | 13.87 | 0.1715 | 177.9 | 0.4705 | 1.593 | 12 |
| Grounded Memetic GA-VND | 27 | 1 | 47.53 | 42.53 | 7.194 | 6433 | 17.34 | 0.2753 | 197.9 | 0.6182 | 3.778 | 0 |
| ANS (native operators) | 27 | 1 | 27.53 | 25.68 | 7.13 | 6452 | 15.63 | 0.2058 | 193.3 | 0.5359 | 3.778 | 0 |
| Memetic GA-VND | 27 | 1 | 47.29 | 42.33 | 7.436 | 6677 | 17.35 | 0.2632 | 202.2 | 0.6173 | 4.852 | 0 |
| DGA | 27 | 1 | 48.46 | 43.43 | 7.537 | 6752 | 17.94 | 0.2825 | 204.6 | 0.6423 | 5.556 | 0 |
| ARC-MEO v5 @10% | 27 | 1 | 10.17 | 9.372 | 6.644 | 5983 | 15.05 | 0.2098 | 186.8 | 0.5194 | nan | nan |
| OR-Tools two-stage (equal time) | 27 | 1 | 65.12 | 61.63 | 6.291 | 5678 | 14.04 | 0.1747 | 181.5 | 0.4761 | nan | nan |
| Standard ALNS (equal time) | 27 | 1 | 64.99 | 61.48 | 6.347 | 5732 | 14.03 | 0.1759 | 182.3 | 0.4759 | nan | nan |
| v5 without current | 27 | 1 | 84.55 | 80.96 | 6.385 | 5738 | 14.96 | 0.2065 | 179.4 | 0.5181 | nan | nan |
| v5 without current @10% | 27 | 1 | 12.43 | 11.45 | 6.943 | 6235 | 16.11 | 0.2437 | 190.9 | 0.5634 | nan | nan |

Friedman (equal evaluations, all blocks): chi2 = 108.54, p = 8.32e-22

### ARC-MEO v5 vs baselines

| family | comparator | blocks | both_feasible | feasible_only_v5 | feasible_only_other | p_feasibility | v5_better | other_better | ties | p | rank_biserial | var_part_impr_median_pct | var_part_impr_mean_pct | energy_saving_kJ | makespan_saving_min | upload_saving_s | balance_cv_reduction | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary: v5 vs baselines | Standard ALNS (equal time) | 27 | 27 | 0 | 0 | 1 | 22 | 5 | 0 | 0.00247 | 0.6455 | 2.607 | 1.988 | 110.5 | 0.8196 | 5.451 | 0.03219 | 0.00741 |
| primary: v5 vs baselines | OR-Tools two-stage (equal time) | 27 | 27 | 0 | 0 | 1 | 24 | 3 | 0 | 0.00312 | 0.6508 | 1.53 | 1.077 | 56.19 | 0.8275 | 4.639 | 0.03106 | 0.00741 |
| primary: v5 vs baselines | Standard ALNS (equal FE) | 27 | 27 | 0 | 0 | 1 | 15 | 12 | 0 | 0.2391 | 0.2593 | 0.1588 | 0.5337 | 14.81 | 0.6571 | 0.9831 | 0.02782 | 0.2391 |
| primary: v5 vs baselines | ANS (native operators) | 27 | 27 | 0 | 0 | 1 | 27 | 0 | 0 | 0 | 1 | 13.54 | 13.03 | 830.7 | 2.424 | 16.37 | 0.06217 | 0 |
| primary: v5 vs baselines | Grounded Memetic GA-VND | 27 | 27 | 0 | 0 | 1 | 27 | 0 | 0 | 0 | 1 | 14.05 | 13.78 | 811.8 | 4.126 | 20.98 | 0.1316 | 0 |
| primary: v5 vs baselines | Memetic GA-VND | 27 | 27 | 0 | 0 | 1 | 27 | 0 | 0 | 0 | 1 | 18.09 | 16.34 | 1055 | 4.141 | 25.29 | 0.1195 | 0 |
| primary: v5 vs baselines | DGA | 27 | 27 | 0 | 0 | 1 | 27 | 0 | 0 | 0 | 1 | 18.85 | 17.56 | 1130 | 4.725 | 27.72 | 0.1388 | 0 |

### Current ablation

| family | comparator | blocks | both_feasible | feasible_only_v5 | feasible_only_other | p_feasibility | v5_better | other_better | ties | p | rank_biserial | var_part_impr_median_pct | var_part_impr_mean_pct | energy_saving_kJ | makespan_saving_min | upload_saving_s | balance_cv_reduction | p_holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| current 100% | v5 without current | 27 | 27 | 0 | 0 | 1 | 23 | 4 | 0 | 0.00024 | 0.8095 | 2.614 | 3.111 | 116.2 | 1.751 | 2.525 | 0.06282 | 0.00024 |
| current 10% | v5 without current @10% | 27 | 27 | 0 | 0 | 1 | 26 | 1 | 0 | 0 | 0.963 | 4.217 | 4.291 | 252 | 1.059 | 4.03 | 0.03399 | 0 |

### By task_count (descriptive, uncorrected)

| family | comparator | both_feasible | feasible_only_v5 | feasible_only_other | v5_better | other_better | ties | p | var_part_impr_median_pct | energy_saving_kJ | makespan_saving_min |
|---|---|---|---|---|---|---|---|---|---|---|---|
| task_count=96 | Standard ALNS (equal time) | 9 | 0 | 0 | 4 | 5 | 0 | 0.3594 | -0.8203 | -79.85 | -0.6143 |
| task_count=96 | OR-Tools two-stage (equal time) | 9 | 0 | 0 | 7 | 2 | 0 | 0.5547 | 1.586 | -27.51 | 0.1473 |
| task_count=96 | Standard ALNS (equal FE) | 9 | 0 | 0 | 2 | 7 | 0 | 0.1211 | -2.151 | -98.46 | -1.015 |
| task_count=96 | ANS (native operators) | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 13.99 | 618.5 | 2.912 |
| task_count=96 | Grounded Memetic GA-VND | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 16.14 | 575.5 | 3.362 |
| task_count=96 | Memetic GA-VND | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 18.21 | 800.9 | 3.601 |
| task_count=96 | DGA | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 18.85 | 836 | 3.681 |
| task_count=96 | v5 without current | 9 | 0 | 0 | 6 | 3 | 0 | 0.2031 | 2.023 | 64.1 | 0.5061 |
| task_count=144 | Standard ALNS (equal time) | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 5.248 | 153.2 | 3.648 |
| task_count=144 | OR-Tools two-stage (equal time) | 9 | 0 | 0 | 8 | 1 | 0 | 0.1172 | 0.4962 | -13.91 | 0.4217 |
| task_count=144 | Standard ALNS (equal FE) | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 3.98 | 103.1 | 3.772 |
| task_count=144 | ANS (native operators) | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 12.1 | 634.8 | 2.635 |
| task_count=144 | Grounded Memetic GA-VND | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 13.83 | 608.1 | 5.215 |
| task_count=144 | Memetic GA-VND | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 16.63 | 744.4 | 4.605 |
| task_count=144 | DGA | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 16.23 | 831.3 | 5.908 |
| task_count=144 | v5 without current | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 7.326 | 153.5 | 4.932 |
| task_count=192 | Standard ALNS (equal time) | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 3.157 | 258 | -0.5745 |
| task_count=192 | OR-Tools two-stage (equal time) | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 4.124 | 210 | 1.914 |
| task_count=192 | Standard ALNS (equal FE) | 9 | 0 | 0 | 4 | 5 | 0 | 0.9102 | -0.113 | 39.82 | -0.7858 |
| task_count=192 | ANS (native operators) | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 14.21 | 1239 | 1.723 |
| task_count=192 | Grounded Memetic GA-VND | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 14.65 | 1252 | 3.8 |
| task_count=192 | Memetic GA-VND | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 18.49 | 1621 | 4.218 |
| task_count=192 | DGA | 9 | 0 | 0 | 9 | 0 | 0 | 0.00391 | 19 | 1724 | 4.586 |
| task_count=192 | v5 without current | 9 | 0 | 0 | 8 | 1 | 0 | 0.01172 | 1.626 | 130.9 | -0.1835 |

### Equal time and time-to-target (derived from best-so-far traces)

| comparator | blocks | both_feasible_at_v5_time | v5_better_at_equal_time | other_better_at_equal_time | p_equal_time | reaches_v5_value_within_its_budget | median_time_ratio_to_reach_v5 |
|---|---|---|---|---|---|---|---|
| Standard ALNS (equal FE) | 27 | 27 | 19 | 8 | 0.03249 | 12 | 0.4004 |
| v5 without current | 27 | 27 | 25 | 2 | 2e-05 | 4 | 0.8887 |

## S3 exhaustive optimum (v3)

| method | instances | optimal_hits | mean_gap_pct | max_gap_pct | feasible_rate | runtime_mean_s |
|---|---|---|---|---|---|---|
| ANS (native operators) | 20 | 7 | 0.001238 | 0.007433 | 1 | 1.119 |
| ARC-MEO v5 | 20 | 20 | 0 | 0 | 1 | 1.888 |
| DGA | 20 | 16 | 0.000117 | 0.00152 | 1 | 1.413 |
| Exact enumeration | 20 | 20 | 0 | 0 | 1 | 1.372 |
| Grounded Memetic GA-VND | 20 | 17 | 0.003909 | 0.07779 | 1 | 1.391 |
| Standard ALNS (equal FE) | 20 | 20 | 0 | 0 | 1 | 2.09 |
| v5 without current | 20 | 20 | 0 | 0 | 1 | 1.802 |

## S3b cost of equal route cardinality

| Q | instances | feasible | balanced_optima | mean_var_change_pct | min_var_change_pct | mean_makespan_min | mean_balance_cv |
|---|---|---|---|---|---|---|---|
| 4 | 20 | 1 | 20 | 0 | 0 | 13.95 | 0.1175 |
| 5 | 20 | 1 | 10 | -1.304 | -5.147 | 13.88 | 0.1326 |
| 6 | 20 | 1 | 10 | -1.304 | -5.147 | 13.88 | 0.1326 |
| 7 | 20 | 1 | 10 | -1.304 | -5.147 | 13.88 | 0.1326 |

## S4 event-triggered replanning

| event_index | event | method | feasible_rate | mean_objective | max_battery_util | runtime_s |
|---|---|---|---|---|---|---|
| 0 | Nominal | ANS (native operators) | 1 | 71.56 | 0.854 | 6.861 |
| 0 | Nominal | ARC-MEO v5 (cold start) | 1 | 70.3 | 0.696 | 17.29 |
| 0 | Nominal | ARC-MEO v5 (warm start) | 1 | 70.3 | 0.696 | 17.35 |
| 0 | Nominal | Grounded Memetic GA-VND | 1 | 71.19 | 0.8204 | 10.82 |
| 0 | Nominal | Standard ALNS (equal FE) | 1 | 70.38 | 0.8365 | 25.99 |
| 0 | Nominal | Standard ALNS (equal time) | 1 | 70.54 | 0.8069 | 17.3 |
| 0 | Nominal | Standard ALNS (warm start) | 1 | 70.38 | 0.8365 | 25.87 |
| 1 | RF Shadow | ANS (native operators) | 1 | 71.8 | 0.8869 | 6.885 |
| 1 | RF Shadow | ARC-MEO v5 (cold start) | 1 | 70.36 | 0.7119 | 17.83 |
| 1 | RF Shadow | ARC-MEO v5 (warm start) | 1 | 70.31 | 0.6951 | 17.42 |
| 1 | RF Shadow | Grounded Memetic GA-VND | 1 | 71.26 | 0.817 | 10.83 |
| 1 | RF Shadow | Standard ALNS (equal FE) | 1 | 70.47 | 0.8221 | 26.23 |
| 1 | RF Shadow | Standard ALNS (equal time) | 1 | 70.67 | 0.8288 | 17.84 |
| 1 | RF Shadow | Standard ALNS (warm start) | 1 | 70.44 | 0.8217 | 25.86 |
| 2 | Two-Base Outage | ANS (native operators) | 1 | 72.51 | 0.9501 | 6.885 |
| 2 | Two-Base Outage | ARC-MEO v5 (cold start) | 1 | 70.7 | 0.7693 | 17.47 |
| 2 | Two-Base Outage | ARC-MEO v5 (warm start) | 1 | 70.65 | 0.8031 | 17.53 |
| 2 | Two-Base Outage | Grounded Memetic GA-VND | 0.3 | 110.1 | 1.036 | 10.76 |
| 2 | Two-Base Outage | Standard ALNS (equal FE) | 1 | 70.78 | 0.898 | 26.82 |
| 2 | Two-Base Outage | Standard ALNS (equal time) | 1 | 70.97 | 0.8965 | 17.48 |
| 2 | Two-Base Outage | Standard ALNS (warm start) | 1 | 70.72 | 0.8483 | 25.99 |
| 3 | Data Surge | ANS (native operators) | 1 | 72.41 | 0.8624 | 6.889 |
| 3 | Data Surge | ARC-MEO v5 (cold start) | 1 | 71.06 | 0.7018 | 17.45 |
| 3 | Data Surge | ARC-MEO v5 (warm start) | 1 | 71.07 | 0.6965 | 17.45 |
| 3 | Data Surge | Grounded Memetic GA-VND | 1 | 71.98 | 0.8187 | 10.95 |
| 3 | Data Surge | Standard ALNS (equal FE) | 1 | 71.28 | 0.8842 | 25.96 |
| 3 | Data Surge | Standard ALNS (equal time) | 1 | 71.35 | 0.8356 | 17.46 |
| 3 | Data Surge | Standard ALNS (warm start) | 1 | 71.23 | 0.8914 | 25.71 |
| 4 | Combined Disturbance | ANS (native operators) | 0.9 | 73.57 | 0.9453 | 6.917 |
| 4 | Combined Disturbance | ARC-MEO v5 (cold start) | 1 | 71.5 | 0.7549 | 17.32 |
| 4 | Combined Disturbance | ARC-MEO v5 (warm start) | 1 | 71.41 | 0.7785 | 17.59 |
| 4 | Combined Disturbance | Grounded Memetic GA-VND | 0.2 | 207 | 1.017 | 10.84 |
| 4 | Combined Disturbance | Standard ALNS (equal FE) | 1 | 71.62 | 0.9299 | 26.64 |
| 4 | Combined Disturbance | Standard ALNS (equal time) | 1 | 71.77 | 0.8957 | 17.33 |
| 4 | Combined Disturbance | Standard ALNS (warm start) | 1 | 71.53 | 0.8908 | 26.33 |
| 5 | Recovery | ANS (native operators) | 1 | 71.56 | 0.854 | 6.825 |
| 5 | Recovery | ARC-MEO v5 (cold start) | 1 | 70.3 | 0.696 | 17.58 |
| 5 | Recovery | ARC-MEO v5 (warm start) | 1 | 70.22 | 0.6983 | 17.35 |
| 5 | Recovery | Grounded Memetic GA-VND | 1 | 71.19 | 0.8204 | 10.83 |
| 5 | Recovery | Standard ALNS (equal FE) | 1 | 70.38 | 0.8365 | 26.18 |
| 5 | Recovery | Standard ALNS (equal time) | 1 | 70.54 | 0.8069 | 17.59 |
| 5 | Recovery | Standard ALNS (warm start) | 1 | 70.39 | 0.8745 | 25.77 |
| 6 | Three-Base Outage | ANS (native operators) | 0.9 | 72.8 | 0.9532 | 6.885 |
| 6 | Three-Base Outage | ARC-MEO v5 (cold start) | 1 | 70.68 | 0.7552 | 17.46 |
| 6 | Three-Base Outage | ARC-MEO v5 (warm start) | 1 | 70.62 | 0.8073 | 17.43 |
| 6 | Three-Base Outage | Grounded Memetic GA-VND | 0.1 | 105 | 1.027 | 10.79 |
| 6 | Three-Base Outage | Standard ALNS (equal FE) | 1 | 70.79 | 0.9005 | 27.91 |
| 6 | Three-Base Outage | Standard ALNS (equal time) | 1 | 70.93 | 0.9018 | 17.47 |
| 6 | Three-Base Outage | Standard ALNS (warm start) | 1 | 70.71 | 0.8949 | 26.04 |
| 7 | Severe Combined | ANS (native operators) | 0.9 | 74.28 | 0.9603 | 7.175 |
| 7 | Severe Combined | ARC-MEO v5 (cold start) | 1 | 72.45 | 0.7571 | 17.62 |
| 7 | Severe Combined | ARC-MEO v5 (warm start) | 1 | 72.3 | 0.7839 | 17.48 |
| 7 | Severe Combined | Grounded Memetic GA-VND | 0.2 | 103.7 | 1.019 | 10.86 |
| 7 | Severe Combined | Standard ALNS (equal FE) | 1 | 72.44 | 0.8783 | 27.52 |
| 7 | Severe Combined | Standard ALNS (equal time) | 1 | 72.65 | 0.9287 | 17.63 |
| 7 | Severe Combined | Standard ALNS (warm start) | 1 | 72.38 | 0.865 | 26.25 |

Violation types of infeasible runs:

| event | method | viol_type | runs |
|---|---|---|---|
| Combined Disturbance | ANS (native operators) | battery | 1 |
| Combined Disturbance | Grounded Memetic GA-VND | battery | 7 |
| Combined Disturbance | Grounded Memetic GA-VND | uplink | 1 |
| Severe Combined | ANS (native operators) | battery | 1 |
| Severe Combined | Grounded Memetic GA-VND | battery | 8 |
| Three-Base Outage | ANS (native operators) | battery | 1 |
| Three-Base Outage | Grounded Memetic GA-VND | battery | 9 |
| Two-Base Outage | Grounded Memetic GA-VND | battery | 7 |

| event | comparison | wins | losses | mean_gain | p |
|---|---|---|---|---|---|
| Combined Disturbance | ARC-MEO v5 (warm start) vs ARC-MEO v5 (cold start) | 8 | 2 | 0.09196 | 0.01367 |
| Combined Disturbance | Standard ALNS (warm start) vs Standard ALNS (equal FE) | 6 | 1 | 0.09346 | 0.03125 |
| Combined Disturbance | ARC-MEO v5 (warm start) vs Standard ALNS (warm start) | 10 | 0 | 0.1153 | 0.00195 |
| Data Surge | ARC-MEO v5 (warm start) vs ARC-MEO v5 (cold start) | 4 | 6 | -0.00886 | 0.4922 |
| Data Surge | Standard ALNS (warm start) vs Standard ALNS (equal FE) | 8 | 2 | 0.04467 | 0.1055 |
| Data Surge | ARC-MEO v5 (warm start) vs Standard ALNS (warm start) | 10 | 0 | 0.1625 | 0.00195 |
| Nominal | ARC-MEO v5 (warm start) vs ARC-MEO v5 (cold start) | 0 | 0 | 0 | 1 |
| Nominal | Standard ALNS (warm start) vs Standard ALNS (equal FE) | 0 | 0 | 0 | 1 |
| Nominal | ARC-MEO v5 (warm start) vs Standard ALNS (warm start) | 8 | 2 | 0.07684 | 0.04883 |
| RF Shadow | ARC-MEO v5 (warm start) vs ARC-MEO v5 (cold start) | 8 | 2 | 0.05169 | 0.06445 |
| RF Shadow | Standard ALNS (warm start) vs Standard ALNS (equal FE) | 7 | 3 | 0.03156 | 0.3223 |
| RF Shadow | ARC-MEO v5 (warm start) vs Standard ALNS (warm start) | 10 | 0 | 0.1377 | 0.00195 |
| Recovery | ARC-MEO v5 (warm start) vs ARC-MEO v5 (cold start) | 7 | 3 | 0.07938 | 0.04883 |
| Recovery | Standard ALNS (warm start) vs Standard ALNS (equal FE) | 5 | 5 | -0.01263 | 0.9219 |
| Recovery | ARC-MEO v5 (warm start) vs Standard ALNS (warm start) | 10 | 0 | 0.1689 | 0.00195 |
| Severe Combined | ARC-MEO v5 (warm start) vs ARC-MEO v5 (cold start) | 9 | 1 | 0.1472 | 0.00586 |
| Severe Combined | Standard ALNS (warm start) vs Standard ALNS (equal FE) | 7 | 3 | 0.06673 | 0.1934 |
| Severe Combined | ARC-MEO v5 (warm start) vs Standard ALNS (warm start) | 10 | 0 | 0.07693 | 0.00195 |
| Three-Base Outage | ARC-MEO v5 (warm start) vs ARC-MEO v5 (cold start) | 7 | 3 | 0.05834 | 0.06445 |
| Three-Base Outage | Standard ALNS (warm start) vs Standard ALNS (equal FE) | 6 | 1 | 0.07384 | 0.03125 |
| Three-Base Outage | ARC-MEO v5 (warm start) vs Standard ALNS (warm start) | 9 | 1 | 0.08963 | 0.00586 |
| Two-Base Outage | ARC-MEO v5 (warm start) vs ARC-MEO v5 (cold start) | 6 | 4 | 0.05074 | 0.1934 |
| Two-Base Outage | Standard ALNS (warm start) vs Standard ALNS (equal FE) | 6 | 2 | 0.06164 | 0.07812 |
| Two-Base Outage | ARC-MEO v5 (warm start) vs Standard ALNS (warm start) | 8 | 2 | 0.06671 | 0.1055 |

## S5 sensitivity (Locust Ridge N = 104)

| condition | runs | all_methods_infeasible_runs | v5 wins/losses vs Standard ALNS (equal time) | v5 wins/losses vs Standard ALNS (equal FE) | v5 wins/losses vs Grounded Memetic GA-VND | support_set_jaccard_vs_nominal | task_support_agreement_vs_nominal | v5_feasible | v5_energy_kJ | v5_max_battery_util |
|---|---|---|---|---|---|---|---|---|---|---|
| NLOS penalty 10 dB | 10 | 0 | 10/0 of 10 | 10/0 of 10 | 10/0 of 10 | 0.9111 | 0.7827 | 1 | 6662 | 0.6872 |
| NLOS penalty 18 dB | 10 | 0 | 10/0 of 10 | 9/1 of 10 | 10/0 of 10 | 0.7778 | 0.6538 | 1 | 6728 | 0.6875 |
| balance weight x0.5 | 10 | 0 | 10/0 of 10 | 9/1 of 10 | 10/0 of 10 | 0.8889 | 0.8067 | 1 | 6691 | 0.6831 |
| balance weight x2 | 10 | 0 | 10/0 of 10 | 10/0 of 10 | 10/0 of 10 | 0.9111 | 0.8125 | 1 | 6668 | 0.6831 |
| drag coefficient +20% | 10 | 0 | 10/0 of 10 | 10/0 of 10 | 10/0 of 10 | 0.9111 | 0.7567 | 1 | 6769 | 0.702 |
| drag coefficient -20% | 10 | 0 | 10/0 of 10 | 10/0 of 10 | 10/0 of 10 | 0.8889 | 0.7 | 1 | 6584 | 0.694 |
| energy weight x0.5 | 10 | 0 | 9/1 of 10 | 8/2 of 10 | 10/0 of 10 | 0.9556 | 0.8683 | 1 | 6685 | 0.6829 |
| energy weight x2 | 10 | 0 | 10/0 of 10 | 10/0 of 10 | 10/0 of 10 | 0.9111 | 0.7923 | 1 | 6679 | 0.6843 |
| hover power +20% | 10 | 0 | 10/0 of 10 | 9/1 of 10 | 10/0 of 10 | 0.9333 | 0.7394 | 1 | 7313 | 0.7598 |
| hover power -20% | 10 | 0 | 10/0 of 10 | 10/0 of 10 | 10/0 of 10 | 0.9333 | 0.7875 | 1 | 6060 | 0.6161 |
| makespan weight x0.5 | 10 | 0 | 9/1 of 10 | 9/1 of 10 | 10/0 of 10 | 0.8889 | 0.7202 | 1 | 6713 | 0.6904 |
| makespan weight x2 | 10 | 0 | 10/0 of 10 | 10/0 of 10 | 10/0 of 10 | 0.9556 | 0.825 | 1 | 6678 | 0.6831 |
| nominal | 10 | 0 | 10/0 of 10 | 10/0 of 10 | 10/0 of 10 | nan | nan | 1 | 6684 | 0.6852 |
| path-loss exponents +10% | 10 | 10 | 0/0 of 0 | 0/0 of 0 | 0/0 of 0 | 0.8889 | 0.7413 | 0 | 6682 | 0.6843 |
| path-loss exponents +5% | 10 | 0 | 10/0 of 10 | 9/1 of 10 | 10/0 of 10 | 0.76 | 0.6538 | 1 | 6734 | 0.6883 |
| path-loss exponents -10% | 10 | 0 | 10/0 of 10 | 10/0 of 10 | 10/0 of 10 | 0.9333 | 0.7788 | 1 | 6666 | 0.6883 |
| payload 200 MB | 10 | 0 | 10/0 of 10 | 9/1 of 10 | 10/0 of 10 | 0.9111 | 0.7808 | 1 | 6697 | 0.6831 |
| payload 400 MB | 10 | 0 | 10/0 of 10 | 9/1 of 10 | 10/0 of 10 | 0.8889 | 0.7692 | 1 | 7351 | 0.7896 |
| payload 80 MB | 10 | 0 | 10/0 of 10 | 10/0 of 10 | 10/0 of 10 | 0.9111 | 0.7731 | 1 | 6684 | 0.6852 |
| wind 0 m/s | 10 | 0 | 10/0 of 10 | 10/0 of 10 | 10/0 of 10 | 0.8444 | 0.6904 | 1 | 6502 | 0.6597 |
| wind 10 m/s | 10 | 0 | 10/0 of 10 | 9/1 of 10 | 10/0 of 10 | 0.9333 | 0.8317 | 1 | 7297 | 0.761 |
| wind 12 m/s | 10 | 0 | 9/1 of 10 | 9/1 of 10 | 10/0 of 10 | 0.8889 | 0.7596 | 1 | 7676 | 0.8132 |
| wind from 180 deg | 10 | 0 | 10/0 of 10 | 9/1 of 10 | 3/0 of 3 | 0.7422 | 0.1654 | 1 | 6706 | 0.9215 |
| wind from 90 deg | 10 | 0 | 10/0 of 10 | 10/0 of 10 | 8/0 of 8 | 0.8889 | 0.7115 | 1 | 6678 | 0.6874 |

## S8 constraint-tightness ladder (Locust Ridge, layout 0; best known = best feasible plan of any method incl. 10x-budget runs of the same seed)

| task_count | tightness | certificate |
|---|---|---|
| 104 | L0 nominal | not proven |
| 104 | L1 x0.80 | not proven |
| 104 | L2 x0.70 | not proven |
| 104 | L3 x0.65 | not proven |
| 156 | L0 nominal | not proven |
| 156 | L1 x0.80 | not proven |
| 156 | L2 x0.70 | not proven |
| 156 | L3 x0.65 | not proven |

| task_count | tightness | method | runs | feasible_rate | median_gap_pct | max_gap_pct | max_battery_util | runtime_s |
|---|---|---|---|---|---|---|---|---|
| 104 | L0 nominal | ANS (native operators) | 5 | 1 | 16.39 | 18.59 | 0.9257 | 13.71 |
| 104 | L0 nominal | ARC-MEO v5 | 5 | 1 | 0 | 0.2144 | 0.6854 | 33.43 |
| 104 | L0 nominal | ARC-MEO v5 (10x budget) | 3 | 1 | 0 | 0.9253 | 0.6831 | 318 |
| 104 | L0 nominal | Grounded Memetic GA-VND | 5 | 1 | 18.95 | 22.21 | 0.8294 | 21.54 |
| 104 | L0 nominal | OR-Tools two-stage (equal time) | 5 | 1 | 11.88 | 11.88 | nan | 33.57 |
| 104 | L0 nominal | Standard ALNS (10x budget) | 3 | 1 | 0.9096 | 2.603 | 0.7579 | 513.8 |
| 104 | L0 nominal | Standard ALNS (equal FE) | 5 | 1 | 1.923 | 3.012 | 0.7865 | 51.03 |
| 104 | L0 nominal | Standard ALNS (equal time) | 5 | 1 | 3.793 | 5.9 | 0.7668 | 33.45 |
| 104 | L1 x0.80 | ANS (native operators) | 5 | 0.8 | 17.24 | 20.71 | 0.993 | 13.72 |
| 104 | L1 x0.80 | ARC-MEO v5 | 5 | 1 | 0.0265 | 0.9265 | 0.8539 | 33.45 |
| 104 | L1 x0.80 | ARC-MEO v5 (10x budget) | 3 | 1 | 0 | 0 | 0.8539 | 315 |
| 104 | L1 x0.80 | Grounded Memetic GA-VND | 5 | 0.2 | 20.71 | 20.71 | 1.024 | 21.29 |
| 104 | L1 x0.80 | OR-Tools two-stage (equal time) | 5 | 1 | 11.1 | 11.1 | nan | 33.61 |
| 104 | L1 x0.80 | Standard ALNS (10x budget) | 3 | 1 | 0.6892 | 0.83 | 0.8758 | 528.8 |
| 104 | L1 x0.80 | Standard ALNS (equal FE) | 5 | 1 | 1.872 | 3.208 | 0.9015 | 52.34 |
| 104 | L1 x0.80 | Standard ALNS (equal time) | 5 | 1 | 3.674 | 4.742 | 0.9651 | 33.47 |
| 104 | L2 x0.70 | ANS (native operators) | 5 | 0 | nan | nan | 1.155 | 13.7 |
| 104 | L2 x0.70 | ARC-MEO v5 | 5 | 1 | 0 | 0.9298 | 0.9759 | 32.87 |
| 104 | L2 x0.70 | ARC-MEO v5 (10x budget) | 3 | 1 | 0 | 0.8298 | 0.9759 | 314.8 |
| 104 | L2 x0.70 | Grounded Memetic GA-VND | 5 | 0 | nan | nan | 1.199 | 21.27 |
| 104 | L2 x0.70 | OR-Tools two-stage (equal time) | 5 | 0 | nan | nan | nan | 33.01 |
| 104 | L2 x0.70 | Standard ALNS (10x budget) | 3 | 1 | 0.4286 | 0.5516 | 0.9814 | 519.9 |
| 104 | L2 x0.70 | Standard ALNS (equal FE) | 5 | 0.8 | 0.9139 | 1.267 | 0.9946 | 49.97 |
| 104 | L2 x0.70 | Standard ALNS (equal time) | 5 | 1 | 3.291 | 7.117 | 0.9914 | 32.88 |
| 104 | L3 x0.65 | ANS (native operators) | 5 | 0 | nan | nan | 1.243 | 13.66 |
| 104 | L3 x0.65 | ARC-MEO v5 | 5 | 0 | nan | nan | 1.048 | 32.9 |
| 104 | L3 x0.65 | ARC-MEO v5 (10x budget) | 3 | 0 | nan | nan | 1.047 | 319.4 |
| 104 | L3 x0.65 | Grounded Memetic GA-VND | 5 | 0 | nan | nan | 1.338 | 21.39 |
| 104 | L3 x0.65 | OR-Tools two-stage (equal time) | 5 | 0 | nan | nan | nan | 33.04 |
| 104 | L3 x0.65 | Standard ALNS (10x budget) | 3 | 0 | nan | nan | 1.047 | 497.7 |
| 104 | L3 x0.65 | Standard ALNS (equal FE) | 5 | 0 | nan | nan | 1.079 | 49.31 |
| 104 | L3 x0.65 | Standard ALNS (equal time) | 5 | 0 | nan | nan | 1.062 | 32.92 |
| 156 | L0 nominal | ANS (native operators) | 5 | 1 | 12.2 | 16.89 | 0.9458 | 26.68 |
| 156 | L0 nominal | ARC-MEO v5 | 5 | 1 | 0.6759 | 1.983 | 0.7916 | 72.9 |
| 156 | L0 nominal | ARC-MEO v5 (10x budget) | 3 | 1 | 0 | 0.2677 | 0.7799 | 666.9 |
| 156 | L0 nominal | Grounded Memetic GA-VND | 5 | 0.6 | 23.79 | 24.34 | 1.009 | 47.15 |
| 156 | L0 nominal | OR-Tools two-stage (equal time) | 5 | 1 | 8.651 | 9.71 | nan | 73.11 |
| 156 | L0 nominal | Standard ALNS (10x budget) | 3 | 1 | 0.78 | 2.445 | 0.92 | 1197 |
| 156 | L0 nominal | Standard ALNS (equal FE) | 5 | 1 | 1.849 | 3.627 | 0.9161 | 128.1 |
| 156 | L0 nominal | Standard ALNS (equal time) | 5 | 1 | 3.685 | 4.326 | 0.935 | 72.93 |
| 156 | L1 x0.80 | ANS (native operators) | 5 | 0.2 | 9.433 | 9.433 | 1.045 | 26.59 |
| 156 | L1 x0.80 | ARC-MEO v5 | 5 | 1 | 0.1275 | 1.012 | 0.9466 | 72.16 |
| 156 | L1 x0.80 | ARC-MEO v5 (10x budget) | 3 | 1 | 0 | 0 | 0.9225 | 664.4 |
| 156 | L1 x0.80 | Grounded Memetic GA-VND | 5 | 0 | nan | nan | 1.229 | 47.53 |
| 156 | L1 x0.80 | OR-Tools two-stage (equal time) | 5 | 0 | nan | nan | nan | 72.32 |
| 156 | L1 x0.80 | Standard ALNS (10x budget) | 3 | 0.6667 | 1.509 | 1.682 | 0.9939 | 1188 |
| 156 | L1 x0.80 | Standard ALNS (equal FE) | 5 | 0.6 | 8.325 | 9.643 | 1.011 | 115.5 |
| 156 | L1 x0.80 | Standard ALNS (equal time) | 5 | 0.4 | 2.945 | 3.635 | 1.037 | 72.19 |
| 156 | L2 x0.70 | ANS (native operators) | 5 | 0 | nan | nan | 1.228 | 26.48 |
| 156 | L2 x0.70 | ARC-MEO v5 | 5 | 0 | nan | nan | 1.135 | 70.74 |
| 156 | L2 x0.70 | ARC-MEO v5 (10x budget) | 3 | 0 | nan | nan | 1.061 | 662 |
| 156 | L2 x0.70 | Grounded Memetic GA-VND | 5 | 0 | nan | nan | 1.491 | 47.41 |
| 156 | L2 x0.70 | OR-Tools two-stage (equal time) | 5 | 0 | nan | nan | nan | 70.91 |
| 156 | L2 x0.70 | Standard ALNS (10x budget) | 3 | 0 | nan | nan | 1.192 | 1151 |
| 156 | L2 x0.70 | Standard ALNS (equal FE) | 5 | 0 | nan | nan | 1.238 | 117.2 |
| 156 | L2 x0.70 | Standard ALNS (equal time) | 5 | 0 | nan | nan | 1.191 | 70.76 |
| 156 | L3 x0.65 | ANS (native operators) | 5 | 0 | nan | nan | 1.32 | 26.58 |
| 156 | L3 x0.65 | ARC-MEO v5 | 5 | 0 | nan | nan | 1.191 | 71.15 |
| 156 | L3 x0.65 | ARC-MEO v5 (10x budget) | 3 | 0 | nan | nan | 1.2 | 662.4 |
| 156 | L3 x0.65 | Grounded Memetic GA-VND | 5 | 0 | nan | nan | 1.577 | 47.4 |
| 156 | L3 x0.65 | OR-Tools two-stage (equal time) | 5 | 0 | nan | nan | nan | 71.3 |
| 156 | L3 x0.65 | Standard ALNS (10x budget) | 3 | 0 | nan | nan | 1.321 | 1117 |
| 156 | L3 x0.65 | Standard ALNS (equal FE) | 5 | 0 | nan | nan | 1.308 | 113.9 |
| 156 | L3 x0.65 | Standard ALNS (equal time) | 5 | 0 | nan | nan | 1.383 | 71.17 |
