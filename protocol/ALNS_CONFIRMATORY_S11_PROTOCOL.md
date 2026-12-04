# S11 — Confirmatory test of the advantage over standard ALNS at N ≥ 100 (evaluator v3)

Specified on 2026-12-03, before any optimisation run of S11. The SHA-256 hashes of this file and of the two S11
scripts are stored in `config/alns_confirmatory_s11_manifest.json` before the first run. All algorithm, evaluator
and geometry files are checked against the manifests of the evaluator-v3 revision run; ARC-MEO v5 and the standard
ALNS are the unchanged versions used in S1, S2 and S6. A timing check on one S2 instance (north_sky_river z7, 8
viewpoints per turbine, layout 0, seed 999001; not an S11 instance) was run before this file was written; it is
not analysed.

## 1 Motivation and status of the hypothesis

In the v3 revision run (S2, held-out farms), ARC-MEO v5 was better than standard ALNS at equal wall-clock time over
all 351 blocks (152/122, Holm p = 0.042). A grouping by task count that was **not pre-specified** showed the
advantage concentrated at N > 96 (33 of 36 blocks better); the pre-specified analysis by scale on Locust Ridge and
Bear Creek showed the same pattern, but these two farms were used in development or known before it. The
size-dependent advantage is therefore tested here on **new instances of the held-out farms with new seeds**. The
test is reported whatever the outcome.

## 2 Hypotheses

**Primary (single test, α = 0.05, two-sided).**

- **H1:** at equal wall-clock time, ARC-MEO v5 and standard ALNS differ in solution quality on instances with
  N ≥ 100. Expected direction: ARC-MEO is better. Quality is compared on blocks where both are feasible.

H1 is reported as **confirmed** only if p < 0.05 and ARC-MEO is better in more blocks than it is worse. A
significant result in the other direction is reported as a contradiction.

**Secondary (reported, no confirmation claim):**

- **H2:** the same comparison at equal evaluations (100 N for both methods).
- Feasibility (exact McNemar test on discordant blocks) for both comparisons.
- Operational indicators at equal time on jointly feasible blocks (two-sided Wilcoxon signed-rank, uncorrected):
  total energy, makespan and peak battery utilisation.
- Results by site and by task-count band (120–130, 140, 170); mean runtime per method.

## 3 Instances, blocks and seeds (fixed)

The algorithms, parameters, population (30), budget (100 N complete evaluations), objective, constraints and the
evaluator (v3) are unchanged from the v3 revision run. Three methods are run per block, in this order and in the
same worker process: `ARC-MEO v5` (budget 100 N); `Standard ALNS (equal time)` (wall-clock limit equal to the
ARC-MEO runtime of the same block); `Standard ALNS (equal FE)` (budget 100 N). All three use the same seed:
`1 510 000 + 1000·instance_id + run`. None of these seeds was used before.

**Held-out zones with ≥ 10 turbines**, at **10 viewpoints per turbine** (not used in any earlier run; S2 used 4 and
8, S9 and S10 used 12) and the rotor phases of layouts 0, 1 and 2 (0°, 17°, 34°):

- zones: beech_ridge z5; bingham z8; north_sky_river z2, z4, z5, z6, z7, z8, z9;
- 9 zones × 3 layouts = 27 instances (instance_id 0–26, in this order, layouts innermost), runs 1–3 each:
  **81 specified blocks**.

Instance screening was done before this file was written, with no optimiser, using rule R4 and the
algorithm-independent infeasibility certificate: north_sky_river z5 is **proven infeasible** at all three layouts
(9 blocks, listed and not optimised). The other 24 instances have N = 120–170 and K = 10–17 and are not proven
infeasible. **72 blocks are optimised.** Any further exclusion found at run time is recorded in the block file and
reported.

## 4 Execution

`python/run_alns_confirmatory_v3.py`, resume-safe (a finished block file is never recomputed). Because the equal-time
comparison depends on the load of the machine, all three methods of a block run sequentially in one worker process,
as in S1, S2 and S6. The machine, the number of workers and the software versions are recorded in
`RUN_METADATA.json`.

## 5 Analysis

`python/analyze_alns_confirmatory_v3.py`, with the same statistics as the primary family of `analyze_v3.py`:

- paired unit: the block;
- primary statistic: two-sided Wilcoxon signed-rank test on the objective difference (ALNS − ARC-MEO), on blocks
  where both are feasible;
- effect sizes: matched-pairs rank-biserial correlation; median, mean and Hodges–Lehmann estimate of the relative
  reduction of the variable part J − 7.85 K; mean energy saving per mission;
- sign test as a robustness check.

## 6 Reporting

The results go into a new supplement section, the response to the reviewers and, in one sentence, the main text,
whatever the outcome:

- if confirmed: "a pre-specified test on new held-out instances with N ≥ 100 confirmed the advantage over standard
  ALNS at equal time (…)";
- otherwise: "a pre-specified test on new held-out instances with N ≥ 100 did not confirm the advantage over
  standard ALNS at equal time (…)".

## 7 Amendments

(none)
