# Revision run protocol (registered before the full run)

Algorithm: ARC-MEO v5 (python/arc_meo_v5.py, frozen 2026-11-03T05:10:01Z, see PHASE1_V5_*).
Evaluator: v2 (config/evaluator_v2_manifest.json). New sites: config/new_sites_registration.json
(registration_sha256 0e78582c8d2ffd6dc07d55d3433887594e4918f26fdb6213431de73d08fe8f8d, 2026-11-03T03:40:25Z).
Before this protocol, nothing was run on the new sites except instance-validity checks that use
only the constructive initialiser (no optimiser, no comparison).

## Instance rules (fixed before any optimisation on the new sites)
* Zones: median bisection until the turbine bounding-box diagonal is <= 4.0 km (python/site_zones.py);
  both original sites remain single zones. Motivation: whole-farm missions (diagonals 11.6-18.9 km)
  violate battery, link-range and uplink limits for every initial plan.
* Views per turbine 4 and 8 (safe viewpoints, evaluator v2); fleet K = divisor of N closest to N/13
  within [N/16, N/8], K >= 2; Q = N/K; support candidates max(10, K + 4); budget 100N; P = 30.
* Not instantiated: N < 16 (bingham__z3 at 4 views). Excluded as structurally infeasible: any zone with
  a task that has no admissible support point (beech_ridge__z2, both view levels). 45 zone instances remain.

## Stages and seeds
S1 Locust Ridge N = 52/104/156, layouts 0-2, runs 1-10, seeds 820000 + 100N + 20 layout + run (as published).
S2 45 zone instances, layouts 0-2, runs 1-3, seeds 860000 + 1000 zone_index + 100 views + 20 layout + run.
S3 exhaustive optimum, 20 instances (Bear Creek, Locust Ridge), budget 2000, P = 20, seeds 390000 + instance.
S4 Locust Ridge N = 104 layout 2, six events, runs 1-10, budget 5200, seeds 930000 + run; warm start = previous
   event's ARC-MEO v5 plan, repaired for unavailable support points, inserted into the initial population.
S5 Locust Ridge N = 104 layout 0, runs 1-10, seeds 970000 + run; one-factor-at-a-time conditions listed in
   python/revision_runner.py (wind speed/direction, hover power and drag +-20 %, path-loss exponents +-10 %,
   NLOS penalty 10/18 dB, payload 80/200 MB, objective weights x0.5/x2).
S6 Bear Creek development replication, 27 blocks, Phase-1 seeds.

## Methods per S1/S2/S6 block (sequential in one process)
ARC-MEO v5; v5 without current; standard ALNS at equal evaluations; standard ALNS and OR-Tools two-stage
with wall-clock limit = ARC-MEO v5 runtime of the block; ANS (native operators) = the 'ALNS' of the
original submission, renamed; Grounded Memetic GA-VND; Memetic GA-VND; DGA; ARC-MEO v5 and v5 without
current at 10 % of the budget.

## Endpoints (S1 and S2 separately; S2 is the confirmatory held-out evaluation)
Primary family (Holm): ARC-MEO v5 vs each of the seven baselines, two-sided Wilcoxon over all blocks.
Current family (Holm): v5 vs v5 without current at 100 % and at 10 % budget.
Secondary: mean ranks and Friedman test at equal evaluations, feasibility rates, runtime, energy,
makespan, balance and upload time, variable-part improvement, results by site / scale / views,
cost-library build times. S3-S5 are reported descriptively with paired tests where defined.
All blocks and all methods are reported; no block or seed is removed after the run.
