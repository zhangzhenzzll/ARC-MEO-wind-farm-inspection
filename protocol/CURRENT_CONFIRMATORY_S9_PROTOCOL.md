# S9 — Confirmatory test of the task-level current at N ≥ 100 (evaluator v3)

Registered on 2026-11-24, before any optimisation run of S9. A smoke test at a 3 % budget may be run; it writes to a separate folder and is not analysed. The SHA-256 hashes of this file and of the two S9 scripts are stored in `config/current_confirmatory_s9_manifest.json`. All algorithm, evaluator and geometry files are checked against the manifests frozen for the evaluator-v3 revision run.

## 1 Motivation and status of the hypothesis

In the v3 revision run, the pre-registered current family (`analyze_v3.py`) gave a significant difference between ARC-MEO v5 and "v5 without current" on S1, S2 and S6 (Holm p = 0.017, 0.005 and 2e-4). The effect was small on S1 and S2: the mean improvement of the variable part was 0.2–0.4 %, and the median was about 0.

A **post-hoc, exploratory** split by task count (run on 2026-11-24, not pre-registered) suggests that the effect is concentrated at N ≥ 100 and at the 10 % budget:

| Data | N | Budget | v5 better / worse (blocks) |
|---|---|---|---|
| S2 | ≥ 100 | 100 % | 32 / 22 |
| S2 | ≥ 100 | 10 % | 40 / 14 |
| S2 | ≤ 60 | 100 % | 404 / 399 |
| S6 | ≥ 100 | 100 % | 17 / 1 |
| S6 | ≥ 100 | 10 % | 18 / 0 |
| S1 | ≥ 100 | 100 % | 33 / 27 |
| S1 | ≥ 100 | 10 % | 30 / 30 |

Because this pattern was found after looking at the data, it is tested here on **new instances and new seeds**. The test is reported whatever the outcome.

## 2 Hypotheses (primary family, Holm over 2, α = 0.05, two-sided)

- **H1:** at a 10 % budget, ARC-MEO v5 and v5 without current differ in solution quality on N ≥ 100 instances.
  - Direction expected: v5 is better.
  - Quality is compared on blocks where both are feasible.
- **H2:** the same comparison at the full budget (100 N evaluations).

A hypothesis is reported as **confirmed** only if both of these hold:

- Holm-adjusted p < 0.05;
- v5 is better in more blocks than it is worse.

A significant result in the other direction is reported as a contradiction.

## 3 Instances, blocks and seeds (fixed)

The algorithms, parameters, population (30), budgets (100 N; 10 % variants = budget // 10), objective, constraints and the evaluator (v3) are unchanged from the v3 revision run. Only the four methods `ARC-MEO v5`, `v5 without current`, `ARC-MEO v5 @10%` and `v5 without current @10%` are run (`revision_methods.run_method`).

All four methods in a block use the same seed: `1 310 000 + 1000·instance_id + run`. None of these seeds was used before.

**A. Held-out farms.** These are the zones of the three held-out sites with ≥ 9 turbines.

- Settings:
  - 12 viewpoints per turbine (S2 used 4 and 8);
  - unseen rotor phases: layout 3 (51°) and layout 4 (68°).
- Zones: beech_ridge z3, z5, z7; bingham z8; north_sky_river z2, z4, z5, z6, z7, z8, z9.
- That gives 11 × 2 = 22 instances (instance_id 0–21), with runs 1–3 each.
- Instance screening was done before registration with no optimiser, using rule R4 and the infeasibility certificate:
  - north_sky_river z5 and z6 are **proven infeasible** at both layouts. These 4 instances × 3 runs are listed and not optimised.
  - The other 18 instances have N = 108–204 and K = 9–17.

**B. Locust Ridge** (scaled instances, the S1 site).

- N = 104 and 156; unseen layouts 3, 4 and 5.
- That gives 6 instances (instance_id 22–27), with runs 1–6 each.

**Totals:**

- 102 registered blocks;
- 90 optimised blocks (54 held-out, 36 Locust Ridge);
- 12 listed as excluded.

Any further exclusion found at run time (rule R4 or proven infeasibility) is recorded in the block file and reported.

## 4 Execution

The run uses `python/run_current_confirmatory_v3.py` and is resume-safe: a finished block file is never recomputed. The number of worker processes does not affect any result, because every method runs single-threaded with an evaluation budget.

The run may be executed at the same time as other work on the machine, for example the SIH closed-loop test, because budgets are counted in evaluations, not time. Runtimes are recorded but are not used in H1 or H2.

## 5 Analysis

The analysis uses `python/analyze_current_confirmatory_v3.py` and the same statistic as the current family of `analyze_v3.py`:

- **Unit:** the paired unit is the block.
- **Primary statistic:** two-sided Wilcoxon signed-rank test on the objective difference (without − with current), on blocks where both are feasible.
- **Feasibility:** exact McNemar test on discordant pairs.
- **Effect sizes:** rank-biserial correlation, plus the median, mean and Hodges–Lehmann estimate of the improvement of the variable part J − 7.85 K in percent.
- **Sign test:** reported as a robustness check.

**Secondary (descriptive, no confirmation claim):**

- results by task-count band (100–130, 131–160, > 160);
- results by site;
- mean runtime and feasibility per method.

## 6 Reporting

The results go into the supplement as a new section and the response to the reviewers, whatever the outcome. The main text gets one sentence:

- **if confirmed:** "the current's contribution is confirmed on new instances at N ≥ 100 (…)";
- **otherwise:** "a pre-registered confirmatory test on new instances at N ≥ 100 did not confirm (…)".

The exploratory split of section 1 is labelled as post hoc wherever it is mentioned.

## 7 Amendments

(none)
