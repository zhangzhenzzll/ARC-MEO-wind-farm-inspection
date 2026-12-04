"""Cost of equal route cardinality (R4-4), exhaustive, evaluator v3.

The model writes |pi_k| <= Q; every reported instance uses Q = N/K, so coverage forces |pi_k| = Q and the
native operators lose nothing.  To measure what the equal-cardinality rule costs when capacity is slack,
the 20 exact instances of S3 (same draws, 8 tasks, 2 UAVs, 4 supports) are re-solved exhaustively with
Q = 4 (balanced, as in the paper), 5, 6 and 7 (any split with at least one task per route), scoring every
ordered support pair, every split allowed by Q and every visit order of both routes with the complete
objective (the decoder re-scores each optimum).  Output: S3/cardinality_runs.csv and cardinality_summary.csv.
"""
from __future__ import annotations

import dataclasses
import itertools
import math
from pathlib import Path

import numpy as np
import pandas as pd

from discrete_meo import canonical_state, evaluate_state
from windfarm_model import JointMissionProblem


def _with_capacity(problem, Q):
    m = dataclasses.replace(problem.mission, max_tasks_per_uav=Q)
    return JointMissionProblem(problem.scene, problem.library, problem.uav, m,
                               unavailable_bases=problem.unavailable_bases,
                               communication_rate_Mbps=problem.communication_rate_Mbps,
                               base_link_available=problem.base_link_available)


def solve_with_capacity(problem, Q):
    from run_exact_small_validation import _route_tables
    p = _with_capacity(problem, Q)
    uav, m = p.uav, p.mission
    N = p.n_tasks
    tasks = tuple(range(N))
    sizes = [s for s in range(1, N) if s <= Q and N - s <= Q]
    cache, best, checked = {}, (math.inf, None), 0
    for b1, b2 in itertools.permutations(range(p.n_bases), 2):
        if b1 in p.unavailable_bases or b2 in p.unavailable_bases:
            continue
        for s in sizes:
            for first in itertools.combinations(tasks, s):
                second = tuple(t for t in tasks if t not in set(first))
                o1, e1, t1 = cache.setdefault((b1, first), _route_tables(p, b1, first))
                o2, e2, t2 = cache.setdefault((b2, second), _route_tables(p, b2, second))
                ref = evaluate_state(p, canonical_state([list(o1[0]), list(o2[0])], [b1, b2]))
                E1, E2, T1, T2 = e1[:, None], e2[None, :], t1[:, None], t2[None, :]
                viol = ((np.maximum(E1 - uav.usable_energy_J, 0) + np.maximum(E2 - uav.usable_energy_J, 0)) / uav.usable_energy_J
                        + (np.maximum(T1 - m.max_sortie_time_s, 0) + np.maximum(T2 - m.max_sortie_time_s, 0)) / m.max_sortie_time_s
                        + ref.capacity_violation + ref.duplicate_base_violation
                        + max(0, ref.communication_components - 1) + ref.uplink_violation_count)
                cv = (np.abs(E1 - E2) / 2.0) / np.maximum((E1 + E2) / 2.0, 1e-9)
                score = (1000.0 * viol + 7.5 * 2 + 0.35 * 2 + (E1 + E2) / 1e6 + 0.55 * np.maximum(T1, T2) / 1800.0
                         + 0.65 * cv + 0.08 * ref.total_upload_time_s / 60.0)
                k = np.unravel_index(int(np.argmin(score)), score.shape)
                checked += score.size
                if score[k] < best[0] - 1e-12:
                    best = (float(score[k]), (b1, b2, o1[k[0]], o2[k[1]]))
    b1, b2, r1, r2 = best[1]
    sol = evaluate_state(p, canonical_state([list(r1), list(r2)], [b1, b2]))
    if abs(sol.objective - best[0]) > 1e-7:
        raise RuntimeError(f"vectorised score {best[0]} != decoder {sol.objective}")
    return sol, (len(r1), len(r2)), checked


def main(out: Path, quick: bool = False):
    from run_exact_small_validation import feasible_exact_problem   # patched to v3 by evaluator_v3.install()
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    rows = []
    for site in ("bear_creek", "locust_ridge"):
        for inst in (range(1, 2) if quick else range(1, 11)):
            problem, _, opt, _, attempt = feasible_exact_problem(site, inst)
            for Q in (4, 5, 6, 7):
                sol, split, checked = solve_with_capacity(problem, Q)
                if Q == 4 and abs(sol.objective - opt.objective) > 1e-7:
                    raise RuntimeError("Q = 4 optimum differs from the S3 exhaustive optimum")
                rows.append({"site": site, "instance": inst, "instance_draw_attempt": attempt, "Q": Q,
                             "objective": sol.objective, "variable_part": sol.objective - 7.85 * 2,
                             "feasible": int(sol.feasible), "route_sizes": f"{max(split)}+{min(split)}",
                             "balanced": int(split[0] == split[1]), "energy_kJ": sol.total_energy_J / 1000,
                             "makespan_min": sol.makespan_s / 60, "balance_cv": sol.balance_cv, "states_scored": checked})
            print(f"  cardinality {site} #{inst} done", flush=True)
    d = pd.DataFrame(rows)
    base = d[d.Q == 4].set_index(["site", "instance"]).variable_part
    d["var_part_change_vs_Q4_pct"] = [100 * (r.variable_part - base[(r.site, r.instance)]) / base[(r.site, r.instance)]
                                      for r in d.itertuples()]
    d.to_csv(out / "cardinality_runs.csv", index=False)
    s = d.groupby("Q").agg(instances=("objective", "size"), feasible=("feasible", "mean"), balanced_optima=("balanced", "sum"),
                           mean_var_change_pct=("var_part_change_vs_Q4_pct", "mean"),
                           min_var_change_pct=("var_part_change_vs_Q4_pct", "min"),
                           mean_makespan_min=("makespan_min", "mean"), mean_balance_cv=("balance_cv", "mean")).reset_index()
    s.to_csv(out / "cardinality_summary.csv", index=False)
    return s
