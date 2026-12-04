# Revision run under evaluator v3 (registered before any optimisation under v3)

## Why a new run
The stage-1 geometry audit (v5_stage1/run_stage1.py, 164 instances, no optimiser) found that evaluator v2
is not geometrically safe: in all 161 instantiable instances EVERY access path to a viewpoint starts at the
tower top (nacelle position) and violates the 10 m clearance (S1: 936/936, S6: 1296/1296, S2: 7980/7980),
and 12 % of same-turbine moves pass closer than 10 m to a parked blade (S1 468/3900, S6 972/7704,
S2 1745/22674).  Correcting the paths changes almost every cost entry (mean edge energy change -1.3 % to
-8.5 % per instance).  All evaluator-v2 results (results/revision_run, component_ablation, convergence) are
therefore superseded; they are reported in the supplement as a pilot under evaluator v2 with this reason.
In addition, the v2 summary used a wrong constant (objective - 8.35 K instead of - 7.85 K) for the
'variable part'; analyze_v3.py uses 7.85 K.

## What is unchanged
ARC-MEO v5 (python/arc_meo_v5.py, frozen 2026-11-03) and every baseline, their parameters, the population
size 30, budgets (100 N; 10 % variants; S4 5200), seeds, method lists, the mission model, objective,
constraints, feasibility rule, zones, sites and the equal-time rule (wall-clock limit = ARC-MEO v5 runtime of
the block).  Amendments 1-6 remain in force (OR-Tools seeding and isolation, initialiser guard, executor).

## Evaluator v3 (python/evaluator_v3.py; geometry modules identical to v5_stage1)
Terrain library: stage-1 candidate library (obstacle-filtered DEM grid at DEM + 35 m, safe anchors outside
every rotor envelope, audited connectors; all turbines of the parent farm are obstacles).
R1 viewpoints: v2 catalogue order; an entry is used only if >= 20 m above the turbine base, >= 10 m from the
turbine capsules, >= 20 m above the DEM at its position and reachable from the safe anchor by a verified
path (capsules >= 10 m, sampled AGL >= 20 m, stage-1 floor repair); the first `views` admissible entries.
R2 same-turbine moves: stage-1 planner + world audit + floor repair; otherwise through the safe anchor.
R3 support candidates failing the audit are unavailable in that instance.
R4 an instance is excluded (and reported) if a turbine anchor has no verified connector, a terrain path
between available nodes is unsafe/unreachable, or a turbine has fewer admissible viewpoints than required.
Local moves keep the v2 cost (720 W, 5 m/s).  Verified: on Locust Ridge N = 104 layout 2 the v3 library
equals the stage-1 candidate matrices exactly (max |difference| = 0).

## Part 1 (check, no optimiser)
Hashes; every S1/S6/S2 instance (all layouts) is built from a cold in-memory cache; rule R4 exclusions;
build times of the viewpoint, terrain and radio libraries (reported for R2-4, R4-10); the infeasibility
certificate (python/instance_certificate.py: no K-subset of available supports is connected AND admits an
uplink/capacity-feasible assignment AND satisfies arc-based energy/time lower bounds) is evaluated for every
instance.  S2 instances that are excluded by R4 or PROVEN infeasible are not optimised (reported).  S1/S6
instances are never excluded.

## Part 2 (optimisation; resume-safe)
S1 Locust Ridge 90 blocks, S2 included zone instances x 3 runs, S6 Bear Creek 27 blocks, all 11 methods as in
the v2 protocol.  Every block stores each method's final plan and the best-so-far trace of every in-process
method (evaluation index, wall-clock time).
S3 exhaustive optimum, 20 instances (v3 library, same draws and redraw rule; a draw that uses an unsafe support
or is excluded by R4 is redrawn with the next sub-seed).  S3b: the same 20 instances re-solved exhaustively
with capacity Q = 4 (equal cardinality), 5, 6, 7 (R4-4).
S4 Locust Ridge N = 104 layout 2, runs 1-10, eight events (the six v2 events + Three-Base Outage {1,4,6} and
Severe Combined: rates x0.60 on the eastern half, outage {1,4,6}, 100 MB); methods: v5 warm, v5 cold,
Standard ALNS warm (same repaired previous plan in its initial population), Standard ALNS equal FE,
Standard ALNS equal time, Grounded Memetic GA-VND, ANS.
S5 the 21 v2 conditions + path-loss exponents +5 %, payload 400 MB, wind 12 m/s; methods v5, Standard ALNS
(equal FE and equal time), Grounded Memetic GA-VND; seeds 970000 + run.
S8 constraint tightness (R4-12): Locust Ridge N = 104 and 156, layout 0, runs 1-5; usable battery energy and
sortie limit both scaled by 1.00, 0.80, 0.70, 0.65; methods v5, Standard ALNS (FE, time), ANS, Grounded
Memetic, OR-Tools (equal time, child process); for runs 1-3 also v5 and Standard ALNS with 10x budget
(seed + 500000) as best-known references; certificate per level.  Seeds 990000 + 100 N + 20 level + run.

## Analysis (python/analyze_v3.py)
Quality on blocks where both methods are feasible (Wilcoxon, Holm within family); feasibility by discordant
pairs (exact McNemar); variable part = objective - 7.85 K.  PRIMARY: S2 (held-out sites, confirmatory) and S1
separately, v5 vs the seven baselines (Holm over 7); current family v5 vs v5 without current at 100 % and
10 % budget (Holm over 2).  Secondary/descriptive: S6, by scale/site/views, operational indicators,
trace-derived equal-time values and time-to-target, S3-S5, S8.  All blocks and methods are reported.

## Component ablation (run_component_ablation_v3.py)
Same variants, data, seeds, budgets, families and decision rule as COMPONENT_ABLATION_PREREGISTRATION.md;
integrity check against results/revision_run_v3.

## Convergence figure (plot_convergence_v3.py, no extra run)
From the Part-2 traces: Locust Ridge N = 104 and 156 (layout 0, runs 1-10), Bear Creek N = 192 (runs 1-3) and
the held-out S2 instance with the largest N among those whose three layout-0 blocks are feasible for every
method (ties: lower zone index, then 8 views).

## Post-hoc audits on saved plans (descriptive, no optimisation)
post_comm_audit_v3.py: simultaneous uploads with 1 and 3 non-overlapping channels (worst case and random
simultaneity) and backhaul airtime to the support-graph centre.  post_robustness_v3.py: plans flown in a
steady-wind grid (0-12 m/s, 8 directions; parked-turbine geometry fixed) and Monte Carlo with route-wise wind
and energy-model error sigma taken from energy_model_validation.py.

## Decision rules
Every result is reported whatever it is.  No rerun except after a documented technical failure, in which
case only missing blocks are completed with --resume.  Hardware tests (PX4 SITL/HITL with Pixhawk 6C) are a
separate, later protocol.
