#!/usr/bin/env python3
"""Convergence traces for the paper figures (descriptive only, no hypothesis test).

    python python/run_convergence.py --workers 8

Every call of the common evaluator is counted; whenever the best-so-far plan improves (feasibility first,
then objective) the evaluation index, wall-clock time and objective are recorded.  Seeds and budgets are
those of the authoritative run, so the final values must equal the authoritative results (checked).
Instances: Locust Ridge N=104 and N=156 (layout 0, runs 1-10), Bear Creek N=192 (layout 0, runs 1-3),
north_sky_river__z5 with 8 views (layout 0, runs 1-3).
Output: results/convergence/traces/*.csv, then figures in results/convergence/figures.
"""
from __future__ import annotations

import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import multiprocessing as mp
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parent
OUT = ROOT / "results" / "convergence"
METHODS = ["ARC-MEO v5", "v5 without current", "Standard ALNS (equal FE)", "ANS (native operators)",
           "Grounded Memetic GA-VND", "Memetic GA-VND", "DGA"]


class Tracer:
    def __init__(self):
        import discrete_meo as F
        self.orig = F.evaluate_state
        self.reset(None)

    def reset(self, problem):
        self.problem = problem; self.n = 0; self.best = None; self.t0 = time.perf_counter(); self.points = []

    def __call__(self, problem, state, *a, **k):
        from discrete_meo import quality_key
        sol = self.orig(problem, state, *a, **k)
        self.n += 1
        q = quality_key(problem, sol)
        if self.best is None or q < self.best:
            self.best = q
            self.points.append((self.n, time.perf_counter() - self.t0, float(sol.objective), int(sol.feasible)))
        return sol

    def install(self):
        for mod in list(sys.modules.values()):
            if mod is not None and getattr(mod, "evaluate_state", None) is self.orig:
                setattr(mod, "evaluate_state", self)


def instances():
    import json
    import site_zones
    reg = json.loads((ROOT / "config" / "new_sites_registration.json").read_text())
    zones = []
    for s in sorted(reg["sites"]):
        zones += site_zones.make_zones(s)
    zi = zones.index("north_sky_river__z5")
    out = []
    for n, runs in ((104, range(1, 11)), (156, range(1, 11))):
        out += [("locust_ridge", n, 8, r, 820_000 + 100 * n + r) for r in runs]
    out += [("bear_creek", 192, 8, r, 650_000 + 100 * 192 + r) for r in range(1, 4)]
    out += [("north_sky_river__z5", 104, 8, r, 860_000 + 1000 * zi + 100 * 8 + r) for r in range(1, 4)]
    return out


def block(task):
    _, (site, n, views, run), seed, path = task
    import contextlib
    import io
    import csv
    import revision_methods  # noqa: F401  (initialiser guard)
    from revision_methods import run_method
    tr = Tracer(); tr.install()
    import revision_methods as RM
    with contextlib.redirect_stdout(io.StringIO()):
        if site in ("locust_ridge", "bear_creek"):
            from scaled_instances import build_scaled_problem
            p = build_scaled_problem(n, 0, site_key=site)[3]
        else:
            from site_instances import build_site_problem
            p = build_site_problem(site, views, 0)[0]
    budget = max(31, 100 * p.n_tasks)
    rows = []
    for m in METHODS:
        tr.reset(p)
        r, dt = run_method(m, p, budget, seed)
        tr.install()  # modules imported lazily by a method are patched for the next one
        final_ok = abs(tr.points[-1][2] - r.best_solution.objective) < 1e-9 if tr.points else False
        for (k, t, obj, feas) in tr.points:
            rows.append({"site": site, "task_count": p.n_tasks, "run": run, "seed": seed, "method": m, "eval_call": k,
                         "time_s": round(t, 4), "best_objective": obj, "best_feasible": feas})
        rows.append({"site": site, "task_count": p.n_tasks, "run": run, "seed": seed, "method": m, "eval_call": tr.n,
                     "time_s": round(dt, 4), "best_objective": r.best_solution.objective,
                     "best_feasible": int(r.best_solution.feasible), "final": 1, "trace_matches_result": int(final_ok)})
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", newline="") as f:
        keys = ["site", "task_count", "run", "seed", "method", "eval_call", "time_s", "best_objective", "best_feasible",
                "final", "trace_matches_result"]
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    tmp.replace(path)
    return path.name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    import revision_runner as R
    global OUT
    if args.quick:
        OUT = ROOT / "results" / "convergence_quick"
    R.OUT = OUT
    (OUT / "logs").mkdir(parents=True, exist_ok=True); (OUT / "traces").mkdir(exist_ok=True)
    sel = instances()
    if args.quick:
        sel = [sel[0]]
    tasks = []
    for site, n, views, run, seed in sel:
        path = OUT / "traces" / f"{site}_N{n}_r{run:02d}.csv"
        tasks.append((block, ("CONV", (site, n, views, run), seed, path)))
    tasks.sort(key=lambda t: -t[1][1][1])
    R.run_pool(tasks, args.workers, "convergence")
    import plot_convergence
    plot_convergence.main(OUT, ROOT / "results" / "revision_run")
    print(f"finished; results in {OUT}", flush=True)


if __name__ == "__main__":
    mp.freeze_support()
    main()
