# S10 single-component test of the two uses of the current (N >= 100)

Registered blocks: 68; included: 64; excluded: 4

| family | hypothesis | both_feasible | current_better | without_better | ties | p | p_holm | p_sign | rank_biserial | var_part_impr_median_pct | var_part_impr_mean_pct | var_part_impr_HL_pct | feasible_only_current | feasible_only_without | p_feasibility | confirmed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary (0.1F) | H1 current-guided removal @0.1F | 62 | 38 | 24 | 0 | 0.03109 | 0.03109 | 0.09795 | 0.3149 | 0.4759 | 1.374 | 0.9178 | 1 | 1 | 1 | 1 |
| primary (0.1F) | H2 current-guided transfer @0.1F | 63 | 42 | 20 | 1 | 0.001127 | 0.002255 | 0.007149 | 0.4757 | 1.268 | 1.548 | 1.444 | 0 | 1 | 1 | 1 |
| reference | both uses removed @10% | 62 | 46 | 15 | 1 | 2.865e-05 | nan | 8.838e-05 | 0.6161 | 2.901 | 2.601 | 2.469 | 1 | 0 | 1 | nan |
| secondary (F) | H3 current-guided removal @F | 64 | 28 | 25 | 11 | 0.574 | 0.574 | 0.7838 | 0.08875 | 0 | -0.2119 | 0.094 | 0 | 0 | 1 | 0 |
| secondary (F) | H4 current-guided transfer @F | 64 | 33 | 23 | 8 | 0.2467 | 0.4935 | 0.2288 | 0.1779 | 0.004503 | -0.3514 | 0.145 | 0 | 0 | 1 | 0 |
| reference | both uses removed @100% | 64 | 39 | 17 | 8 | 0.001595 | nan | 0.004562 | 0.485 | 0.3949 | 0.07678 | 0.8048 | 0 | 0 | 1 | nan |

## Secondary (descriptive)

| hypothesis | by | group | both_feasible | current_better | without_better | p | var_part_impr_median_pct | var_part_impr_mean_pct |
|---|---|---|---|---|---|---|---|---|
| H1 current-guided removal @0.1F | band | 100-130 | 20 | 12 | 8 | 0.5459 | 0.1805 | 0.7869 |
| H1 current-guided removal @0.1F | band | 131-160 | 34 | 20 | 14 | 0.1207 | 0.5412 | 1.592 |
| H1 current-guided removal @0.1F | band | >160 | 8 | 6 | 2 | 0.1094 | 1.804 | 1.914 |
| H1 current-guided removal @0.1F | site | beech_ridge | 12 | 9 | 3 | 0.09229 | 0.9169 | 2.479 |
| H1 current-guided removal @0.1F | site | bingham | 4 | 2 | 2 | 1 | 0.07027 | -0.2385 |
| H1 current-guided removal @0.1F | site | locust_ridge | 24 | 12 | 12 | 0.8774 | 0.006468 | -0.1122 |
| H1 current-guided removal @0.1F | site | north_sky_river | 22 | 15 | 7 | 0.01409 | 2.297 | 2.684 |
| H2 current-guided transfer @0.1F | band | 100-130 | 20 | 11 | 9 | 0.2774 | 0.575 | 1.005 |
| H2 current-guided transfer @0.1F | band | 131-160 | 35 | 26 | 8 | 0.005466 | 1.862 | 2.005 |
| H2 current-guided transfer @0.1F | band | >160 | 8 | 5 | 3 | 0.3828 | 1.468 | 0.9126 |
| H2 current-guided transfer @0.1F | site | beech_ridge | 12 | 6 | 6 | 0.6221 | 0.1987 | 1.187 |
| H2 current-guided transfer @0.1F | site | bingham | 4 | 3 | 1 | 0.625 | 1.468 | 0.8391 |
| H2 current-guided transfer @0.1F | site | locust_ridge | 24 | 15 | 9 | 0.128 | 1.144 | 0.72 |
| H2 current-guided transfer @0.1F | site | north_sky_river | 23 | 18 | 4 | 0.004501 | 1.977 | 2.725 |
| H3 current-guided removal @F | band | 100-130 | 20 | 9 | 6 | 0.04089 | 0 | 1.636 |
| H3 current-guided removal @F | band | 131-160 | 36 | 15 | 15 | 0.8936 | 0 | -0.996 |
| H3 current-guided removal @F | band | >160 | 8 | 4 | 4 | 0.5469 | -0.05499 | -1.302 |
| H3 current-guided removal @F | site | beech_ridge | 12 | 7 | 0 | 0.01562 | 0.3914 | 2.579 |
| H3 current-guided removal @F | site | bingham | 4 | 0 | 4 | 0.125 | -3.498 | -3.299 |
| H3 current-guided removal @F | site | locust_ridge | 24 | 13 | 11 | 0.3596 | 0.1921 | 0.251 |
| H3 current-guided removal @F | site | north_sky_river | 24 | 8 | 10 | 0.7439 | 0 | -1.556 |
| H4 current-guided transfer @F | band | 100-130 | 20 | 7 | 9 | 0.8361 | 0 | 0.7047 |
| H4 current-guided transfer @F | band | 131-160 | 36 | 22 | 10 | 0.2388 | 0.218 | -1.154 |
| H4 current-guided transfer @F | band | >160 | 8 | 4 | 4 | 0.5469 | 0.4609 | 0.6206 |
| H4 current-guided transfer @F | site | beech_ridge | 12 | 5 | 3 | 0.3828 | 0 | 1.652 |
| H4 current-guided transfer @F | site | bingham | 4 | 1 | 3 | 0.875 | -0.4798 | -0.0233 |
| H4 current-guided transfer @F | site | locust_ridge | 24 | 14 | 10 | 0.3449 | 0.03369 | 0.003517 |
| H4 current-guided transfer @F | site | north_sky_river | 24 | 13 | 7 | 0.5016 | 0.1081 | -1.762 |

## Runtime and feasibility by method

| budget_fraction | method | runtime_s | feasible_rate |
|---|---|---|---|
| 10% | no CRR current | 11.21 | 0.9844 |
| 10% | no branch current | 9.147 | 1 |
| 10% | no current (both) | 11.08 | 0.9688 |
| 10% | v5 copy | 9.138 | 0.9844 |
| 100% | no CRR current | 80.89 | 1 |
| 100% | no branch current | 60.52 | 1 |
| 100% | no current (both) | 79.51 | 1 |
| 100% | v5 copy | 59.54 | 1 |
