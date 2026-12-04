"""S3: exhaustive-optimum validation (evaluator v2) with the revision methods."""
from __future__ import annotations

import time
from pathlib import Path

import pandas as pd

from revision_methods import run_method
from run_exact_small_validation import feasible_exact_problem

METHODS = ["ARC-MEO v5", "v5 without current", "Standard ALNS (equal FE)", "ANS (native operators)",
           "Grounded Memetic GA-VND", "DGA"]


def main(out: Path, quick: bool = False):
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for site in ("bear_creek", "locust_ridge"):
        for inst in (range(1, 3) if quick else range(1, 11)):
            t = time.perf_counter()
            problem, _, opt, checked, attempt = feasible_exact_problem(site, inst)
            rows.append({"site": site, "instance": inst, "method": "Exact enumeration", "objective": opt.objective,
                         "gap_pct": 0.0, "feasible": int(opt.feasible), "runtime_s": time.perf_counter() - t,
                         "evaluations": checked, "instance_draw_attempt": attempt})
            for m in METHODS:
                r, dt = run_method(m, problem, 2000, 390_000 + inst, population=20)
                s = r.best_solution
                rows.append({"site": site, "instance": inst, "method": m, "objective": s.objective,
                             "gap_pct": 100 * (s.objective - opt.objective) / abs(opt.objective),
                             "feasible": int(s.feasible), "runtime_s": dt, "evaluations": r.evaluations,
                             "instance_draw_attempt": attempt})
            print(f"  S3 {site} #{inst}: J* = {opt.objective:.6f}", flush=True)
    d = pd.DataFrame(rows); d.to_csv(out / "exact_runs.csv", index=False)
    summ = d.groupby("method").agg(instances=("gap_pct", "size"), optimal_hits=("gap_pct", lambda x: int((x < 1e-9).sum())),
                                   mean_gap_pct=("gap_pct", "mean"), max_gap_pct=("gap_pct", "max"),
                                   feasible_rate=("feasible", "mean"), runtime_mean_s=("runtime_s", "mean")).reset_index()
    summ.to_csv(out / "exact_summary.csv", index=False)
    print(summ.to_string(index=False))
