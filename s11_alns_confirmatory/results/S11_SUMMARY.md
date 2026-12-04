# S11 confirmatory test of the advantage over standard ALNS (N >= 100)

Specified blocks: 81; included: 72; excluded: 9

| hypothesis | both_feasible | arcmeo_better | alns_better | ties | p | p_sign | rank_biserial | var_part_impr_median_pct | var_part_impr_mean_pct | var_part_impr_HL_pct | feasible_only_arcmeo | feasible_only_alns | p_feasibility | energy_kJ_saving_mean | energy_saving_pct_mean | energy_kJ_p | makespan_min_saving_mean | makespan_min_p | peak_battery_util_saving_mean | peak_battery_util_p | confirmed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H1 equal time (primary) | 72 | 64 | 8 | 0 | 5.043e-10 | 5.766e-12 | 0.8432 | 3.702 | 2.852 | 3.61 | 0 | 0 | 1 | 215.2 | 2.928 | 4.695e-10 | 0.6149 | 0.000606 | 0.02469 | 0.001784 | True |
| H2 equal FE (secondary) | 72 | 48 | 24 | 0 | 0.002064 | 0.00631 | 0.4178 | 0.9451 | 0.376 | 0.9144 | 0 | 0 | 1 | 26.17 | 0.34 | 0.0005466 | 0.07652 | 0.8934 | 0.003964 | 0.7562 | False |

## Secondary (descriptive)

| hypothesis | by | group | both_feasible | arcmeo_better | alns_better | p | var_part_impr_median_pct | var_part_impr_mean_pct | energy_kJ_saving_mean |
|---|---|---|---|---|---|---|---|---|---|
| H1 equal time (primary) | band | 120 | 36 | 29 | 7 | 0.0002694 | 2.901 | 1.528 | 101.2 |
| H1 equal time (primary) | band | 130 | 18 | 17 | 1 | 1.526e-05 | 4.589 | 4.267 | 298.3 |
| H1 equal time (primary) | band | 140 | 9 | 9 | 0 | 0.003906 | 5.626 | 5.727 | 395.5 |
| H1 equal time (primary) | band | 170 | 9 | 9 | 0 | 0.003906 | 2.866 | 2.445 | 324.6 |
| H1 equal time (primary) | site | beech_ridge | 9 | 9 | 0 | 0.003906 | 2.866 | 2.445 | 324.6 |
| H1 equal time (primary) | site | bingham | 9 | 9 | 0 | 0.003906 | 5.626 | 5.727 | 395.5 |
| H1 equal time (primary) | site | north_sky_river | 54 | 46 | 8 | 5.291e-07 | 3.541 | 2.441 | 166.9 |
| H2 equal FE (secondary) | band | 120 | 36 | 23 | 13 | 0.07434 | 0.7593 | -0.2765 | -10.97 |
| H2 equal FE (secondary) | band | 130 | 18 | 12 | 6 | 0.02685 | 1.675 | 1.363 | 72.57 |
| H2 equal FE (secondary) | band | 140 | 9 | 8 | 1 | 0.05469 | 0.3207 | 1.114 | 63.94 |
| H2 equal FE (secondary) | band | 170 | 9 | 5 | 4 | 0.8203 | 0.9433 | 0.2733 | 44.19 |
| H2 equal FE (secondary) | site | beech_ridge | 9 | 5 | 4 | 0.8203 | 0.9433 | 0.2733 | 44.19 |
| H2 equal FE (secondary) | site | bingham | 9 | 8 | 1 | 0.05469 | 0.3207 | 1.114 | 63.94 |
| H2 equal FE (secondary) | site | north_sky_river | 54 | 35 | 19 | 0.005788 | 1.279 | 0.2701 | 16.88 |

## Runtime and feasibility by method

| method | runtime_s | evaluations | feasible_rate |
|---|---|---|---|
| ARC-MEO v5 | 48.14 | 1.312e+04 | 1 |
| Standard ALNS (equal FE) | 84.91 | 1.312e+04 | 1 |
| Standard ALNS (equal time) | 48.15 | 7409 | 1 |
