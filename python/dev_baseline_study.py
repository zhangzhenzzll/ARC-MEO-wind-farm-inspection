"""Development-site study of baseline strength (Bear Creek only; no selection of ARC-MEO).

For each block: run ARC-MEO v4 (100N evaluations, timed), the paper's ALNS and the
standard ALNS at the same evaluation budget, and the standard ALNS again with a
wall-clock limit equal to the ARC-MEO runtime of the same block (equal time).
usage: python dev_baseline_study.py <out.csv> <scales> <layouts> <runs>
"""
import contextlib, csv, io, os, sys, time

from arc_meo_v4 import arc_meo_v4
from discrete_meo import alns
from scaled_instances import build_scaled_problem
from standard_alns import standard_alns

out, scales, layouts, runs = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
done = set()
if os.path.exists(out):
    with open(out) as f:
        done = {(r["task_count"], r["layout_variant"], r["run"], r["method"]) for r in csv.DictReader(f)}
f = open(out, "a", newline=""); w = csv.writer(f)
if not done:
    w.writerow(["task_count", "layout_variant", "run", "seed", "method", "objective", "feasible", "energy_kJ",
                "makespan_min", "runtime_s", "evaluations"]); f.flush()
for n in [int(x) for x in scales.split(",")]:
    for v in [int(x) for x in layouts.split(",")]:
        with contextlib.redirect_stdout(io.StringIO()):
            _, _, _, p, _ = build_scaled_problem(n, v, site_key="bear_creek")
        for run in range(1, runs + 1):
            seed = 640_000 + 100 * n + 20 * v + run
            B = 100 * n
            plan = [("ARC-MEO v4", lambda: arc_meo_v4(p, 30, B, seed)),
                    ("ALNS (paper)", lambda: alns(p, 30, B, seed)),
                    ("Standard ALNS (equal FE)", lambda: standard_alns(p, 30, B, seed))]
            t_v4 = None
            for name, fn in plan + [("Standard ALNS (equal time)", None)]:
                if (str(n), str(v), str(run), name) in done:
                    continue
                t = time.perf_counter()
                if fn is None:
                    if t_v4 is None:
                        continue
                    r = standard_alns(p, 30, 10 ** 9, seed, time_limit_s=t_v4)
                else:
                    r = fn()
                dt = time.perf_counter() - t
                if name == "ARC-MEO v4":
                    t_v4 = dt
                s = r.best_solution
                w.writerow([n, v, run, seed, name, s.objective, int(s.feasible), s.total_energy_J / 1000,
                            s.makespan_s / 60, dt, r.evaluations]); f.flush()
