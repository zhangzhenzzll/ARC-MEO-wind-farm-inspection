# S10 — Single-component test of the two uses of the current at N ≥ 100 (evaluator v3)

Registered on 2026-11-25, before any optimisation run of S10 (a smoke test at a 3 % budget writes to a separate
folder and is not analysed). Hashes of this file, the two S10 scripts and the ablation copy are stored in
`config/component_confirmatory_s10_manifest.json`; algorithm, evaluator and geometry files are checked against the
manifests frozen for the evaluator-v3 revision run.

## 1 Motivation

The pre-registered seven-component ablation (supplement Table SXVII) found no significant single component at the full
budget on Locust Ridge (N = 52–156, mixed); at 0.1F, current-guided removal was close (58/32, Holm p = 0.059). The S9
confirmatory test showed that the current as a whole matters most at N ≥ 100 and at 0.1F (66/20). Whether each of its
two uses contributes on its own in that regime was not tested with adequate power. S10 tests this on new instances.

## 2 Hypotheses

Primary family (0.1F; Holm over 2; α = 0.05; two-sided Wilcoxon signed-rank on the objective difference over jointly
feasible blocks):
- **H1** current-guided removal (`crr_current`): the ablation copy with all components ("v5 copy") differs from the copy
  without current-guided removal ("no CRR current").
- **H2** current-guided transfer (`branch_current`): "v5 copy" differs from "no branch current".

Secondary family (F; Holm over 2): **H3**, **H4** — the same comparisons at the full budget.

A hypothesis counts as **confirmed** only if Holm p < 0.05 **and** the full copy is better in more blocks.
Reference (descriptive, no test claim): "v5 copy" versus "no current (both)" at both budgets.

## 3 Instances, blocks and seeds (fixed)

Algorithms, parameters, population (30), budgets (F = 100 N; 0.1F = F // 10), objective, constraints and evaluator v3
are unchanged. Variants are those of `python/arc_meo_v5_ablation.py` (the ablation copy reproduced ARC-MEO v5 in all
234 block–budget pairs of the component ablation). All variants of a block use the same seed
`1 410 000 + 1000·instance_id + run` (not used before).

- **A. Held-out zones** with ≥ 9 turbines, 12 viewpoints per turbine, rotor phases 85° and 102° (layouts 5 and 6, not
  used in any earlier run), runs 1–2: 11 zones × 2 layouts = 22 instances (instance_id 0–21).
- **B. Locust Ridge**, N = 104 and 156, layouts 6 and 7 (102° and 119°), runs 1–6: 4 instances (instance_id 22–25).

Registered blocks: 68. Instance screening before registration (no optimiser): north_sky_river zone 5 is **proven
infeasible** at both layouts (4 blocks listed, not optimised); all other instances are not proven infeasible
(N = 104–204, K = 8–17). Optimised blocks: **64**. Any further exclusion at run time is recorded and reported.

## 4 Execution

`python/run_component_confirmatory_v3.py` (resume-safe; equal evaluations, so machine load does not affect results;
may run at the same time as other work).

## 5 Analysis

`python/analyze_component_confirmatory_v3.py`: as in S9 (statistic, McNemar on feasibility, rank-biserial, median /
mean / Hodges–Lehmann reduction of J − 7.85K). Descriptive: by task-count band and by site.

## 6 Reporting

Reported in the supplement (component-ablation section) and in the responses to the comments on component
contributions, whatever the outcome; a non-confirmed hypothesis is reported as such.

## 7 Amendments

(none)
