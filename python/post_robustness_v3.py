#!/usr/bin/env python3
"""Out-of-sample robustness of saved plans to wind and to energy-model error (R3-5, R3-6, R2-3, R4-7, AE-iii).
No optimisation: the S1 plans of ARC-MEO v5 and Standard ALNS (equal FE), planned for the nominal wind
(5 m/s from 270 deg), are FLOWN in other conditions.

Turbines are parked and yaw-locked for inspection, so viewpoints, rotor obstacles and approach anchors keep
their nominal geometry; only the flight wind changes (evaluator_v3 flight_wind_from).

A. Steady wind grid: speeds {0, 3, 5, 8, 10, 12} m/s x directions {0, 45, ..., 315} deg (41 conditions).
   For every plan and condition: feasibility, maximum battery utilisation, total energy.
B. Time-varying wind + model error (Monte Carlo, 2000 draws per plan): every route draws its own condition
   uniformly from the grid points with speed in S (scenario 'moderate': S = {3, 5, 8}; 'strong':
   S = {5, 8, 10, 12}) and any direction, and its energy is multiplied by (1 + e), e ~ N(0, sigma) truncated
   at +-3 sigma (sigma = 0, 0.05, 0.10 by default; replace by the validation error of the energy model).
   Output: probability that the whole plan stays within battery and sortie limits.

    python python/post_robustness_v3.py --run results/revision_run_v3 --workers 6 [--sigma 0 0.05 0.10]
"""
from __future__ import annotations

import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import contextlib
import glob
import io
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parent
METHODS = ("ARC-MEO v5", "Standard ALNS (equal FE)")
SPEEDS = (0.0, 3.0, 5.0, 8.0, 10.0, 12.0)
DIRS = tuple(float(d) for d in range(0, 360, 45))
CONDITIONS = [(0.0, 270.0)] + [(s, d) for s in SPEEDS if s > 0 for d in DIRS]
SCENARIOS = {"moderate": (3.0, 5.0, 8.0), "strong": (5.0, 8.0, 10.0, 12.0)}
DRAWS = 2000


def evaluate_group(args):
    n, layout, plans, sigmas = args
    import evaluator_v3
    evaluator_v3.install()
    from discrete_meo import canonical_state, evaluate_state
    states = [canonical_state(json.loads(p["plan"])["r"], json.loads(p["plan"])["b"]) for p in plans]
    E = {}; T = {}; rows = []
    for s, d in CONDITIONS:
        with contextlib.redirect_stdout(io.StringIO()):
            prob = evaluator_v3.build_scaled_problem_v3(n, layout, site_key="locust_ridge", wind_speed=s,
                                                        wind_from=270.0, flight_wind_from=d)[3]
        emax, tmax = prob.uav.usable_energy_J, prob.mission.max_sortie_time_s
        for i, (p, st) in enumerate(zip(plans, states)):
            sol = evaluate_state(prob, st)
            E[(i, s, d)] = sol.route_energy_J.copy(); T[(i, s, d)] = sol.route_time_s.copy()
            rows.append({"task_count": n, "layout_variant": layout, "run": p["run"], "method": p["method"],
                         "wind_speed": s, "wind_from": d, "feasible": int(sol.feasible),
                         "max_battery_util": float(sol.route_energy_J.max() / emax),
                         "max_time_frac": float(sol.route_time_s.max() / tmax), "energy_kJ": sol.total_energy_J / 1000})
    mc = []
    rng = np.random.default_rng(20261123 + 1000 * n + layout)
    for i, p in enumerate(plans):
        K = len(E[(i, 5.0, 270.0)])
        for scen, speeds in SCENARIOS.items():
            pool = [(s, d) for s in speeds for d in DIRS]
            pick = rng.integers(0, len(pool), size=(DRAWS, K))
            e_draw = np.stack([[E[(i,) + pool[c]][k] for k, c in enumerate(row)] for row in pick])
            t_draw = np.stack([[T[(i,) + pool[c]][k] for k, c in enumerate(row)] for row in pick])
            z = np.clip(rng.standard_normal((DRAWS, K)), -3, 3)
            for sg in sigmas:
                ok = ((e_draw * (1 + sg * z) <= emax + 1e-6).all(axis=1) & (t_draw <= tmax + 1e-6).all(axis=1))
                mc.append({"task_count": n, "layout_variant": layout, "run": p["run"], "method": p["method"],
                           "scenario": scen, "sigma": sg, "p_plan_within_limits": float(ok.mean()),
                           "p95_max_battery_util": float(np.quantile((e_draw * (1 + sg * z)).max(axis=1) / emax, 0.95))})
    return rows, mc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(ROOT / "results" / "revision_run_v3"))
    ap.add_argument("--out", default=str(ROOT / "results" / "robustness_v3"))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--sigma", type=float, nargs="+", default=[0.0, 0.05, 0.10])
    args = ap.parse_args()
    run, out = Path(args.run), Path(args.out); out.mkdir(parents=True, exist_ok=True)
    d = pd.concat([pd.read_csv(f) for f in glob.glob(str(run / "S1" / "*.csv"))])
    d = d[d.method.isin(METHODS) & d.plan.notna() & (d.feasible == 1)]
    jobs = [(int(n), int(l), g[["run", "method", "plan"]].to_dict("records"), args.sigma)
            for (n, l), g in d.groupby(["task_count", "layout_variant"])]
    rows, mc = [], []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for i, (r, m) in enumerate(ex.map(evaluate_group, jobs), 1):
            rows += r; mc += m
            print(f"  robustness {i}/{len(jobs)}", flush=True)
    g = pd.DataFrame(rows); g.to_csv(out / "wind_grid_runs.csv", index=False)
    s = g.groupby(["task_count", "method", "wind_speed", "wind_from"]).agg(
        plans=("feasible", "size"), feasible_rate=("feasible", "mean"), mean_max_battery_util=("max_battery_util", "mean"),
        max_max_battery_util=("max_battery_util", "max"), mean_energy_kJ=("energy_kJ", "mean")).reset_index()
    s.to_csv(out / "wind_grid_summary.csv", index=False)
    env = []
    for (n, m, dd), x in s[s.wind_speed > 0].groupby(["task_count", "method", "wind_from"]):
        ok = x[x.feasible_rate == 1.0].wind_speed
        bad = x[x.feasible_rate < 1.0].wind_speed
        lim = ok[ok < (bad.min() if len(bad) else np.inf)].max() if len(ok) else 0.0
        env.append({"task_count": n, "method": m, "wind_from": dd, "max_speed_all_plans_feasible": lim})
    pd.DataFrame(env).to_csv(out / "wind_envelope.csv", index=False)
    mcd = pd.DataFrame(mc); mcd.to_csv(out / "monte_carlo_runs.csv", index=False)
    ms = mcd.groupby(["task_count", "method", "scenario", "sigma"]).agg(
        plans=("p_plan_within_limits", "size"), median_p=("p_plan_within_limits", "median"),
        min_p=("p_plan_within_limits", "min"), mean_p95_util=("p95_max_battery_util", "mean")).reset_index()
    ms.to_csv(out / "monte_carlo_summary.csv", index=False)
    print(ms.round(3).to_string(index=False))
    print(pd.DataFrame(env).pivot_table(index=["task_count", "method"], columns="wind_from",
                                        values="max_speed_all_plans_feasible").to_string())


if __name__ == "__main__":
    main()
