"""Phase-1 development study for ARC-MEO v5 (Bear Creek only). See protocol/PHASE1_V5_PREREGISTRATION.md.
usage: python dev_v5_study.py <out.csv> <scales> <layouts> <runs> <seed0>"""
import contextlib, csv, io, os, sys, time
from arc_meo_v4 import arc_meo_v4
from arc_meo_v5 import arc_meo_v5
from discrete_meo import alns
from scaled_instances import build_scaled_problem
from standard_alns import standard_alns

out, scales, layouts, runs, seed0 = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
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
            seed = seed0 + 100 * n + 20 * v + run
            B = 100 * n
            t_v5 = None
            plan = [("ARC-MEO v5", lambda: arc_meo_v5(p, 30, B, seed)),
                    ("v5 without current", lambda: arc_meo_v5(p, 30, B, seed, current=False)),
                    ("Standard ALNS (equal FE)", lambda: standard_alns(p, 30, B, seed)),
                    ("Standard ALNS (equal time)", "time"),
                    ("ARC-MEO v4", lambda: arc_meo_v4(p, 30, B, seed)),
                    ("ALNS (paper)", lambda: alns(p, 30, B, seed))]
            for name, fn in plan:
                if (str(n), str(v), str(run), name) in done:
                    continue
                t = time.perf_counter()
                if fn == "time":
                    if t_v5 is None:
                        continue
                    r = standard_alns(p, 30, 10 ** 9, seed, time_limit_s=t_v5)
                else:
                    r = fn()
                dt = time.perf_counter() - t
                if name == "ARC-MEO v5":
                    t_v5 = dt
                s = r.best_solution
                w.writerow([n, v, run, seed, name, s.objective, int(s.feasible), s.total_energy_J / 1000,
                            s.makespan_s / 60, dt, r.evaluations]); f.flush()
