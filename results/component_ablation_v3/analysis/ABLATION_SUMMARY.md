# Component ablation of ARC-MEO v5 (equal evaluations)

Integrity: 'v5 copy' reproduces the authoritative ARC-MEO v5 result in 234/234 block-budget pairs.

## S1, 100% budget (PRIMARY; Holm over 7)

| removed component | blocks | v5_better | ties | ablation_better | p | rank_biserial | var_part_change_median_pct | energy_change_kJ_mean | p_holm | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| no CRR current | 90 | 53 | 4 | 33 | 0.091 | 0.21 | 0.02 | 2.3 | 0.467 | no detectable effect |
| no branch current | 90 | 39 | 10 | 41 | 0.701 | 0.049 | 0 | 10.5 | 1 | no detectable effect |
| no CRR operator | 90 | 52 | 8 | 30 | 0.0778 | 0.224 | 0.005 | 12.2 | 0.467 | no detectable effect |
| no operator credit | 90 | 34 | 9 | 47 | 0.145 | -0.186 | -0.002 | -9.2 | 0.58 | no detectable effect |
| no structural coupling | 90 | 40 | 12 | 38 | 0.842 | 0.026 | 0 | 9.6 | 1 | no detectable effect |
| no diversity survivor rule | 90 | 41 | 11 | 38 | 0.0596 | 0.244 | 0 | 20 | 0.417 | no detectable effect |
| no elite VND | 90 | 39 | 8 | 43 | 0.842 | -0.025 | 0 | -1 | 1 | no detectable effect |

### S1, 100% budget, by N (descriptive, uncorrected)

| N | removed component | blocks | v5_better | ties | ablation_better | p | var_part_change_median_pct |
|---|---|---|---|---|---|---|---|
| 52 | no CRR current | 30 | 22 | 4 | 4 | 0.000132 | 0.065 |
| 52 | no branch current | 30 | 11 | 10 | 9 | 0.575 | 0 |
| 52 | no CRR operator | 30 | 16 | 8 | 6 | 0.0309 | 0.001 |
| 52 | no operator credit | 30 | 8 | 9 | 13 | 0.339 | 0 |
| 52 | no structural coupling | 30 | 10 | 12 | 8 | 0.76 | 0 |
| 52 | no diversity survivor rule | 30 | 7 | 11 | 12 | 0.984 | 0 |
| 52 | no elite VND | 30 | 9 | 7 | 14 | 0.42 | 0 |
| 104 | no CRR current | 30 | 20 | 0 | 10 | 0.0277 | 0.119 |
| 104 | no branch current | 30 | 11 | 0 | 19 | 0.428 | -0.052 |
| 104 | no CRR operator | 30 | 21 | 0 | 9 | 0.164 | 0.087 |
| 104 | no operator credit | 30 | 16 | 0 | 14 | 0.887 | 0.019 |
| 104 | no structural coupling | 30 | 12 | 0 | 18 | 0.36 | -0.057 |
| 104 | no diversity survivor rule | 30 | 14 | 0 | 16 | 0.919 | -0.032 |
| 104 | no elite VND | 30 | 14 | 1 | 15 | 0.325 | -0 |
| 156 | no CRR current | 30 | 11 | 0 | 19 | 0.318 | -0.2 |
| 156 | no branch current | 30 | 17 | 0 | 13 | 0.184 | 0.253 |
| 156 | no CRR operator | 30 | 15 | 0 | 15 | 0.371 | -0.003 |
| 156 | no operator credit | 30 | 10 | 0 | 20 | 0.191 | -0.336 |
| 156 | no structural coupling | 30 | 18 | 0 | 12 | 0.309 | 0.122 |
| 156 | no diversity survivor rule | 30 | 20 | 0 | 10 | 0.00993 | 0.269 |
| 156 | no elite VND | 30 | 16 | 0 | 14 | 0.715 | 0.067 |

## S1, 10% budget (secondary; Holm over 7)

| removed component | blocks | v5_better | ties | ablation_better | p | rank_biserial | var_part_change_median_pct | energy_change_kJ_mean | p_holm | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| no CRR current | 90 | 58 | 0 | 32 | 0.00985 | 0.313 | 0.801 | 10.9 | 0.0591 | no detectable effect |
| no branch current | 90 | 47 | 0 | 43 | 0.219 | 0.149 | 0.471 | 31.8 | 0.876 | no detectable effect |
| no CRR operator | 90 | 82 | 0 | 8 | 2.39e-13 | 0.889 | 2.37 | 207 | 1.67e-12 | component helps |
| no operator credit | 90 | 40 | 0 | 50 | 0.242 | -0.142 | -0.113 | -37.5 | 0.876 | no detectable effect |
| no structural coupling | 90 | 49 | 0 | 41 | 0.611 | 0.062 | 0.27 | -5.1 | 1 | no detectable effect |
| no diversity survivor rule | 90 | 40 | 0 | 50 | 0.0847 | -0.209 | -0.379 | -34.1 | 0.423 | no detectable effect |
| no elite VND | 90 | 45 | 0 | 45 | 0.704 | -0.046 | -0 | -21.4 | 1 | no detectable effect |

### S1, 10% budget, by N (descriptive, uncorrected)

| N | removed component | blocks | v5_better | ties | ablation_better | p | var_part_change_median_pct |
|---|---|---|---|---|---|---|---|
| 52 | no CRR current | 30 | 25 | 0 | 5 | 1.22e-05 | 1.59 |
| 52 | no branch current | 30 | 18 | 0 | 12 | 0.1 | 0.827 |
| 52 | no CRR operator | 30 | 27 | 0 | 3 | 5.97e-06 | 2.04 |
| 52 | no operator credit | 30 | 14 | 0 | 16 | 0.824 | -0.081 |
| 52 | no structural coupling | 30 | 16 | 0 | 14 | 0.855 | 0.408 |
| 52 | no diversity survivor rule | 30 | 20 | 0 | 10 | 0.36 | 0.659 |
| 52 | no elite VND | 30 | 13 | 0 | 17 | 0.7 | -0.175 |
| 104 | no CRR current | 30 | 18 | 0 | 12 | 0.0767 | 0.553 |
| 104 | no branch current | 30 | 14 | 0 | 16 | 0.968 | -0.156 |
| 104 | no CRR operator | 30 | 29 | 0 | 1 | 1.86e-08 | 1.94 |
| 104 | no operator credit | 30 | 12 | 0 | 18 | 0.271 | -0.196 |
| 104 | no structural coupling | 30 | 19 | 0 | 11 | 0.146 | 0.684 |
| 104 | no diversity survivor rule | 30 | 11 | 0 | 19 | 0.109 | -1.2 |
| 104 | no elite VND | 30 | 16 | 0 | 14 | 0.887 | 0.05 |
| 156 | no CRR current | 30 | 15 | 0 | 15 | 0.516 | -0.041 |
| 156 | no branch current | 30 | 15 | 0 | 15 | 0.44 | 0.312 |
| 156 | no CRR operator | 30 | 26 | 0 | 4 | 1.99e-06 | 3.04 |
| 156 | no operator credit | 30 | 14 | 0 | 16 | 0.28 | -0.201 |
| 156 | no structural coupling | 30 | 14 | 0 | 16 | 0.503 | -0.156 |
| 156 | no diversity survivor rule | 30 | 9 | 0 | 21 | 0.135 | -0.824 |
| 156 | no elite VND | 30 | 16 | 0 | 14 | 0.477 | 0.181 |

## S6, 100% budget (secondary; Holm over 7)

| removed component | blocks | v5_better | ties | ablation_better | p | rank_biserial | var_part_change_median_pct | energy_change_kJ_mean | p_holm | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| no CRR current | 27 | 9 | 5 | 13 | 0.178 | -0.328 | 0 | -19.1 | 0.712 | no detectable effect |
| no branch current | 27 | 20 | 0 | 7 | 0.0214 | 0.503 | 1.49 | 42 | 0.107 | no detectable effect |
| no CRR operator | 27 | 9 | 6 | 12 | 0.741 | -0.082 | 0 | -20.3 | 1 | no detectable effect |
| no operator credit | 27 | 17 | 1 | 9 | 0.381 | 0.197 | 0.343 | 1.9 | 1 | no detectable effect |
| no structural coupling | 27 | 4 | 8 | 15 | 0.00427 | -0.747 | -0.156 | -18.8 | 0.0299 | component hurts |
| no diversity survivor rule | 27 | 18 | 1 | 8 | 0.0164 | 0.538 | 0.81 | 65.6 | 0.0983 | no detectable effect |
| no elite VND | 27 | 9 | 5 | 13 | 0.399 | -0.206 | 0 | -2.9 | 1 | no detectable effect |

### S6, 100% budget, by N (descriptive, uncorrected)

| N | removed component | blocks | v5_better | ties | ablation_better | p | var_part_change_median_pct |
|---|---|---|---|---|---|---|---|
| 96 | no CRR current | 9 | 4 | 0 | 5 | 0.359 | -0.991 |
| 96 | no branch current | 9 | 4 | 0 | 5 | 0.91 | -0.03 |
| 96 | no CRR operator | 9 | 5 | 1 | 3 | 0.844 | 0.969 |
| 96 | no operator credit | 9 | 4 | 1 | 4 | 0.383 | 0 |
| 96 | no structural coupling | 9 | 2 | 2 | 5 | 0.219 | -0.298 |
| 96 | no diversity survivor rule | 9 | 4 | 1 | 4 | 0.844 | 0 |
| 96 | no elite VND | 9 | 2 | 2 | 5 | 0.297 | -0.209 |
| 144 | no CRR current | 9 | 1 | 5 | 3 | 0.875 | 0 |
| 144 | no branch current | 9 | 8 | 0 | 1 | 0.0117 | 5.56 |
| 144 | no CRR operator | 9 | 1 | 5 | 3 | 0.875 | 0 |
| 144 | no operator credit | 9 | 7 | 0 | 2 | 0.25 | 0.369 |
| 144 | no structural coupling | 9 | 0 | 6 | 3 | 0.25 | 0 |
| 144 | no diversity survivor rule | 9 | 9 | 0 | 0 | 0.00391 | 7.45 |
| 144 | no elite VND | 9 | 3 | 3 | 3 | 0.781 | 0 |
| 192 | no CRR current | 9 | 4 | 0 | 5 | 0.426 | -0.009 |
| 192 | no branch current | 9 | 8 | 0 | 1 | 0.129 | 0.638 |
| 192 | no CRR operator | 9 | 3 | 0 | 6 | 0.301 | -0.35 |
| 192 | no operator credit | 9 | 6 | 0 | 3 | 0.25 | 0.363 |
| 192 | no structural coupling | 9 | 2 | 0 | 7 | 0.0195 | -0.31 |
| 192 | no diversity survivor rule | 9 | 5 | 0 | 4 | 0.301 | 0.512 |
| 192 | no elite VND | 9 | 4 | 0 | 5 | 0.57 | -0.093 |

## S6, 10% budget (secondary; Holm over 7)

| removed component | blocks | v5_better | ties | ablation_better | p | rank_biserial | var_part_change_median_pct | energy_change_kJ_mean | p_holm | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| no CRR current | 27 | 17 | 0 | 10 | 0.0521 | 0.429 | 0.819 | 82.3 | 0.312 | no detectable effect |
| no branch current | 27 | 20 | 0 | 7 | 0.0229 | 0.497 | 1.24 | 90.6 | 0.161 | no detectable effect |
| no CRR operator | 27 | 18 | 0 | 9 | 0.269 | 0.249 | 0.454 | 26.6 | 1 | no detectable effect |
| no operator credit | 27 | 11 | 0 | 16 | 0.972 | -0.011 | -0.267 | -14.6 | 1 | no detectable effect |
| no structural coupling | 27 | 9 | 0 | 18 | 0.0954 | -0.37 | -1.19 | -62.5 | 0.477 | no detectable effect |
| no diversity survivor rule | 27 | 12 | 0 | 15 | 0.546 | -0.138 | -1.39 | -29.9 | 1 | no detectable effect |
| no elite VND | 27 | 13 | 0 | 14 | 0.336 | -0.217 | -1.01 | -43.6 | 1 | no detectable effect |

### S6, 10% budget, by N (descriptive, uncorrected)

| N | removed component | blocks | v5_better | ties | ablation_better | p | var_part_change_median_pct |
|---|---|---|---|---|---|---|---|
| 96 | no CRR current | 9 | 8 | 0 | 1 | 0.0547 | 2.4 |
| 96 | no branch current | 9 | 4 | 0 | 5 | 1 | -0.268 |
| 96 | no CRR operator | 9 | 8 | 0 | 1 | 0.0742 | 2.62 |
| 96 | no operator credit | 9 | 3 | 0 | 6 | 0.496 | -1.51 |
| 96 | no structural coupling | 9 | 6 | 0 | 3 | 0.652 | 0.828 |
| 96 | no diversity survivor rule | 9 | 3 | 0 | 6 | 0.129 | -1.93 |
| 96 | no elite VND | 9 | 7 | 0 | 2 | 0.359 | 1.02 |
| 144 | no CRR current | 9 | 3 | 0 | 6 | 0.496 | -0.926 |
| 144 | no branch current | 9 | 9 | 0 | 0 | 0.00391 | 1.96 |
| 144 | no CRR operator | 9 | 4 | 0 | 5 | 0.57 | -0.463 |
| 144 | no operator credit | 9 | 5 | 0 | 4 | 0.203 | 3.29 |
| 144 | no structural coupling | 9 | 2 | 0 | 7 | 0.301 | -1.35 |
| 144 | no diversity survivor rule | 9 | 8 | 0 | 1 | 0.0273 | 3.27 |
| 144 | no elite VND | 9 | 5 | 0 | 4 | 0.734 | 0.013 |
| 192 | no CRR current | 9 | 6 | 0 | 3 | 0.426 | 0.717 |
| 192 | no branch current | 9 | 7 | 0 | 2 | 0.164 | 0.955 |
| 192 | no CRR operator | 9 | 6 | 0 | 3 | 0.734 | 0.454 |
| 192 | no operator credit | 9 | 3 | 0 | 6 | 0.359 | -1.94 |
| 192 | no structural coupling | 9 | 1 | 0 | 8 | 0.0547 | -1.74 |
| 192 | no diversity survivor rule | 9 | 1 | 0 | 8 | 0.00781 | -2.21 |
| 192 | no elite VND | 9 | 1 | 0 | 8 | 0.00781 | -1.72 |

## Median runtime (s)

| stage | budget_fraction | method | runtime_s |
|---|---|---|---|
| S1 | 10% | no CRR current | 5.28 |
| S1 | 10% | no CRR operator | 3.88 |
| S1 | 10% | no branch current | 4.59 |
| S1 | 10% | no diversity survivor rule | 4.32 |
| S1 | 10% | no elite VND | 3.42 |
| S1 | 10% | no operator credit | 4.92 |
| S1 | 10% | no structural coupling | 4.45 |
| S1 | 10% | v5 copy | 4.59 |
| S1 | 100% | no CRR current | 40.9 |
| S1 | 100% | no CRR operator | 26.2 |
| S1 | 100% | no branch current | 33.5 |
| S1 | 100% | no diversity survivor rule | 29.3 |
| S1 | 100% | no elite VND | 34.4 |
| S1 | 100% | no operator credit | 36.4 |
| S1 | 100% | no structural coupling | 31.8 |
| S1 | 100% | v5 copy | 33.3 |
| S6 | 10% | no CRR current | 11.5 |
| S6 | 10% | no CRR operator | 7.63 |
| S6 | 10% | no branch current | 9.09 |
| S6 | 10% | no diversity survivor rule | 8.26 |
| S6 | 10% | no elite VND | 6.15 |
| S6 | 10% | no operator credit | 9.82 |
| S6 | 10% | no structural coupling | 8.7 |
| S6 | 10% | v5 copy | 9.05 |
| S6 | 100% | no CRR current | 82.6 |
| S6 | 100% | no CRR operator | 46.9 |
| S6 | 100% | no branch current | 64 |
| S6 | 100% | no diversity survivor rule | 53.2 |
| S6 | 100% | no elite VND | 60.8 |
| S6 | 100% | no operator credit | 67.2 |
| S6 | 100% | no structural coupling | 56.9 |
| S6 | 100% | v5 copy | 59.9 |
