"""Instance validity check for registered new sites (no algorithm comparison).

For each site and view level: build the instance (timing the terrain library),
then check that the grounded constructive initialiser produces at least one
feasible mission.  No optimiser is run, so nothing about relative algorithm
performance is observed before the experiment protocol is registered.

usage: python site_validity_check.py <site_key> <views> [<views> ...]
"""
import json
import sys
import time

import numpy as np

from discrete_meo import evaluate_state, grounded_initial_population
from site_instances import build_site_problem

site = sys.argv[1]
for views in [int(v) for v in sys.argv[2:]]:
    t = time.perf_counter()
    problem, meta = build_site_problem(site, views)
    meta["build_total_s"] = round(time.perf_counter() - t, 2)
    pop = grounded_initial_population(problem, np.random.default_rng(12345), 30)
    sols = [evaluate_state(problem, s) for s in pop]
    feas = [s for s in sols if s.feasible]
    meta["initial_population_feasible"] = f"{len(feas)}/{len(sols)}"
    if feas:
        best = min(feas, key=lambda s: s.objective)
        meta["best_initial_max_battery"] = round(float(best.battery_utilization.max()), 3)
        meta["best_initial_makespan_min"] = round(best.makespan_s / 60, 1)
    clearances = [float(a["clearance_m"]) for a in problem.scene.turbine_attributes]
    meta["min_viewpoint_clearance_m"] = min(clearances)
    meta["admissible_task_links_pct"] = round(100 * float(np.mean(problem.communication_rate_Mbps >= 5.0)), 1)
    print(json.dumps(meta), flush=True)
