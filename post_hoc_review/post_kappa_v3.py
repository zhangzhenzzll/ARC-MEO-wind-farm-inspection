"""Post-hoc re-evaluation of the saved plans under the execution gap measured in the closed-loop test (R2-8,
R2-3, AE-iii).  No optimisation.  In the SIH test, executed transit took kappa = 1.32-1.40 times the planned
transit time.  Here every transit edge of the audited libraries (terrain paths, connectors and same-turbine
moves) is slowed by kappa; inspection dwell is unchanged.  Two energy assumptions:
  'time'   : transit energy unchanged (only the sortie-duration limit is affected),
  'energy' : transit energy also multiplied by kappa (power unchanged while the flight takes longer; conservative).
Every saved plan of ARC-MEO, standard ALNS (equal time / equal FE) and OR-Tools that is feasible nominally is
re-checked against the battery and sortie limits.
Usage: python post_kappa_v3.py <project python dir> <revision_run_v3/analysis dir> <out dir> [workers]"""
import sys, os, csv, json, io, contextlib
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
PROJ, A, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
WORKERS = int(sys.argv[4]) if len(sys.argv) > 4 else 4
sys.path.insert(0, PROJ)
METHODS = ("ARC-MEO v5", "Standard ALNS (equal time)", "Standard ALNS (equal FE)", "OR-Tools two-stage (equal time)")
KAPPAS = (1.0, 1.15, 1.25, 1.33, 1.40)

def job(args):
    stage, spec, rows = args
    sys.path.insert(0, PROJ)
    import numpy as np
    from dataclasses import replace
    import evaluator_v3
    evaluator_v3.install()
    from discrete_meo import canonical_state, evaluate_state
    with contextlib.redirect_stdout(io.StringIO()):
        if stage == "S2":
            from site_instances import build_site_problem
            p, _ = build_site_problem(*spec)
        else:
            from scaled_instances import build_scaled_problem
            site, n, layout = spec
            p = build_scaled_problem(n, layout, site_key=site)[3]
    lib0 = p.library
    out = []
    for kappa in KAPPAS:
        for mode in ("time", "energy"):
            p.library = replace(lib0, time_s=lib0.time_s * kappa,
                                energy_J=lib0.energy_J * (kappa if mode == "energy" else 1.0))
            for r in rows:
                plan = json.loads(r["plan"])
                sol = evaluate_state(p, canonical_state(plan["r"], plan["b"]))
                out.append(dict(stage=stage, spec="|".join(map(str, spec)), run=r["run"], method=r["method"],
                                task_count=r["task_count"], kappa=kappa, mode=mode, feasible=int(sol.feasible),
                                max_battery_util=round(float(sol.route_energy_J.max() / p.uav.usable_energy_J), 4),
                                max_time_frac=round(float(sol.route_time_s.max() / p.mission.max_sortie_time_s), 4)))
    p.library = lib0
    return out

def main():
    os.makedirs(OUT, exist_ok=True)
    groups = defaultdict(list)
    for stage, f in (("S1", "S1_all_runs.csv"), ("S6", "S6_all_runs.csv"), ("S2", "S2_all_runs.csv")):
        for r in csv.DictReader(open(os.path.join(A, f))):
            if r["method"] in METHODS and r["feasible"] == "1" and r.get("plan"):
                spec = (r["zone"], int(r["views"]), int(r["layout_variant"])) if stage == "S2" else \
                       (r["site"], int(r["task_count"]), int(r["layout_variant"]))
                groups[(stage, spec)].append(r)
    jobs = [(s, sp, rows) for (s, sp), rows in groups.items()]
    res = []
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        for i, o in enumerate(ex.map(job, jobs), 1):
            res += o
            if i % 20 == 0: print(f"  {i}/{len(jobs)}", flush=True)
    with open(os.path.join(OUT, "kappa_runs.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(res[0])); w.writeheader(); w.writerows(res)
    summ = defaultdict(lambda: [0, 0])
    for r in res:
        key = (r["stage"], r["method"], r["kappa"], r["mode"]); summ[key][0] += 1; summ[key][1] += r["feasible"]
    rows = [dict(stage=k[0], method=k[1], kappa=k[2], mode=k[3], plans=v[0], feasible=v[1], share=round(v[1] / v[0], 4))
            for k, v in sorted(summ.items())]
    with open(os.path.join(OUT, "kappa_summary.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for r in rows: print(r)

if __name__ == "__main__":
    main()
