# S9 confirmatory test of the task-level current (N >= 100)

Registered blocks: 102; included: 90; excluded: 12

| hypothesis | both_feasible | current_better | without_better | ties | p | p_holm | p_sign | rank_biserial | var_part_impr_median_pct | var_part_impr_mean_pct | var_part_impr_HL_pct | feasible_only_current | feasible_only_without | p_feasibility | confirmed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H1 current @10% | 87 | 66 | 20 | 1 | 2.144e-08 | 4.288e-08 | 6.67e-07 | 0.6953 | 2.282 | 2.632 | 2.532 | 1 | 2 | 1 | True |
| H2 current @100% | 89 | 60 | 20 | 9 | 1.728e-05 | 1.728e-05 | 8.581e-06 | 0.5531 | 0.3274 | 1.055 | 0.7294 | 0 | 1 | 1 | True |

## Secondary (descriptive)

| hypothesis | by | group | both_feasible | current_better | without_better | p | var_part_impr_median_pct | var_part_impr_mean_pct |
|---|---|---|---|---|---|---|---|---|
| H1 current @10% | band | 100-130 | 30 | 16 | 13 | 0.2386 | 0.1786 | 0.5241 |
| H1 current @10% | band | 131-160 | 45 | 38 | 7 | 2.755e-07 | 2.981 | 3.598 |
| H1 current @10% | band | >160 | 12 | 12 | 0 | 0.0004883 | 4.403 | 4.279 |
| H1 current @10% | site | beech_ridge | 18 | 13 | 4 | 0.03125 | 4.328 | 2.201 |
| H1 current @10% | site | bingham | 6 | 6 | 0 | 0.03125 | 4.385 | 3.875 |
| H1 current @10% | site | locust_ridge | 36 | 24 | 12 | 0.01675 | 0.6793 | 0.759 |
| H1 current @10% | site | north_sky_river | 27 | 23 | 4 | 5.528e-06 | 5.59 | 5.14 |
| H2 current @100% | band | 100-130 | 30 | 19 | 4 | 0.006194 | 0.25 | 0.4084 |
| H2 current @100% | band | 131-160 | 47 | 33 | 12 | 0.0009613 | 0.3443 | 1.453 |
| H2 current @100% | band | >160 | 12 | 8 | 4 | 0.1763 | 0.5328 | 1.112 |
| H2 current @100% | site | beech_ridge | 18 | 5 | 6 | 0.8589 | 0 | 0.3002 |
| H2 current @100% | site | bingham | 6 | 6 | 0 | 0.03125 | 1.286 | 1.46 |
| H2 current @100% | site | locust_ridge | 36 | 30 | 6 | 8.995e-06 | 0.3311 | 0.833 |
| H2 current @100% | site | north_sky_river | 29 | 19 | 8 | 0.007128 | 1.366 | 1.716 |

## Runtime and feasibility by method

| method | runtime_s | feasible_rate |
|---|---|---|
| ARC-MEO v5 | 62.6 | 0.9889 |
| ARC-MEO v5 @10% | 9.539 | 0.9778 |
| v5 without current | 83.12 | 1 |
| v5 without current @10% | 11.58 | 0.9889 |
