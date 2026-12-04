# Pre-registration: component ablation of ARC-MEO v5 and convergence traces

Written before any ablation or convergence run on the author's machine. Only a 1-block smoke test per stage was run
on an independent Linux machine to check the code (results not used). Motivation: reviewer 3 (comment 1) asks for the
individual contributions of the search components; reviewer 1 (comment 1) notes that operator credit and the
survivor rule were never tested on their own. The authoritative results of the revision run are known; this
registration fixes the components, data, budgets and decision rule before the ablation results exist.

## Algorithm and code
Frozen ARC-MEO v5 (python/arc_meo_v5.py, SHA-256 e53d14e8...; unchanged). python/arc_meo_v5_ablation.py is a
line-for-line copy of arc_meo_v5() with switches; with all switches at their defaults it reproduces arc_meo_v5()
exactly (verified: identical best objective, history and evaluation count on three instances).

## Variants (each removes exactly one component; everything else identical)
| name | switch | component removed (reviewer wording) |
|---|---|---|
| v5 copy | none | reference; must reproduce the authoritative ARC-MEO v5 result on the same machine |
| no CRR current | crr_current=False | current-guided choice of the tasks torn out by ruin-and-recreate |
| no branch current | branch_current=False | resource-aware (task-branch voltage) transfer in base_copy / cluster_copy |
| no CRR operator | w_crr=0 | the ruin-and-recreate operator itself |
| no operator credit | credit_on=False | adaptive operator selection |
| no structural coupling | structural_on=False | structural-similarity coupling of operators to donor differences |
| no diversity survivor rule | survivor_diversity=False | 70/30 quality-diversity survivor rule |
| no elite VND | vnd_on=False | counted elite variable neighbourhood descent |
Donor selection is uniform in v5 (the v3 current-guided donor law was removed in Phase 0 because it caused donor
collapse); it is therefore not ablated here, and the Phase-0 evidence is reported instead. Removing both current
uses at once is the registered "v5 without current" control of the revision run (already reported).

## Data, seeds, budget
S1 Locust Ridge N = 52/104/156, layouts 0-2, runs 1-10 (90 blocks) and S6 Bear Creek N = 96/144/192, layouts 0-2,
runs 1-3 (27 blocks), with the seeds of the authoritative run. P = 30. Budgets 100N and 10N complete evaluations.
Equal evaluations only, so the results do not depend on machine load.

## Analysis (python/analyze_component_ablation.py)
* Integrity: "v5 copy" must equal the authoritative ARC-MEO v5 and ARC-MEO v5 @10% results in all 234 block-budget
  pairs on the author's machine (v5 is deterministic on one machine but not bit-identical across operating systems;
  the Linux smoke test therefore does not count). Any mismatch is reported and the ablation is declared invalid.
* PRIMARY family: S1, 100 % budget: v5 copy vs each of the 7 ablations, two-sided Wilcoxon signed-rank test over the
  90 blocks, Holm correction over the 7 tests.
* Secondary families (each Holm over 7): S1 10 %, S6 100 %, S6 10 %. Descriptive: results by N, variable-part change
  (objective minus 7.85K), energy change, runtime.
* Verdict per component: "helps" if p_holm < 0.05 and v5 wins more blocks; "hurts" if p_holm < 0.05 and the ablation
  wins more; otherwise "no detectable effect". All variants and all results are reported, whatever the outcome.
  No component, parameter or variant is changed after this registration.

## Convergence traces (descriptive, for figures only)
python/run_convergence.py: ARC-MEO v5, v5 without current, standard ALNS (equal evaluations), ANS, Grounded Memetic
GA-VND, Memetic GA-VND and DGA on Locust Ridge N = 104 and 156 (layout 0, runs 1-10), Bear Creek N = 192 (layout 0,
runs 1-3) and north_sky_river__z5 with 8 views (layout 0, runs 1-3), seeds and budgets of the authoritative run.
Every evaluator call is counted; improvements of the best-so-far plan are recorded with evaluation index and
wall-clock time. Checks: each trace ends at the method's reported result, and final values equal the authoritative
run. No statistical test is made on these traces.

## Files
    python/arc_meo_v5_ablation.py          e6cf3c58b298b57acfa68f0d2c24a8e4eb91a80c37e513c692fd9fb37cd25047
    python/run_component_ablation.py       5dc996ae0553232725ed979bce61072c24d5605540d50ebdbe831f4c0e63d604
    python/analyze_component_ablation.py   ded48ebd5570698c03990fa926f93e212ab492425d1b2a765c7fd13c4c3046c0
    python/run_convergence.py              5c64d2af0a879d834c47a3ca76f79bbe5dd7c5c8fc73f070dfeb19d339965ff1
    python/plot_convergence.py             0acbd73e27d73a99972db1bcd84ffa656a1d8a575d7389af9882b23b70d1ee68
