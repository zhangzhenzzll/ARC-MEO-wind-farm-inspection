"""Post-hoc diagnostic (R2-6, R3-7, R4-13, AE-v): why did the ORIGINAL algorithm lose feasibility
under the combined disturbance?  Runs the originally submitted ARC-MEO (discrete_meo.arc_meo_v3, unchanged)
on the combined events, ten seeds 930001-930010, budget 5200, (a) with the original (pre-audit)
libraries and (b) with the audited evaluator-v3 libraries, and records the violated constraints.
No other method and no tuning.  Usage: python diag_original_combined.py <project python dir> <out.csv>"""
import sys, csv, time, contextlib, io
sys.path.insert(0, sys.argv[1])
import numpy as np

def run(lib, events):
    import importlib
    import run_dynamic_replanning as D
    if lib == "v3":
        import evaluator_v3; evaluator_v3.install()
    from discrete_meo import arc_meo_v3
    rows = []
    for ev in events:
        with contextlib.redirect_stdout(io.StringIO()):
            p, _ = D.event_problem(ev)
        for run_ in range(1, 11):
            seed = 930_000 + run_
            t = time.perf_counter()
            with contextlib.redirect_stdout(io.StringIO()):
                r = arc_meo_v3(p, 30, 5200, seed, name="ARC-MEO (original)")
            s = r.best_solution
            rt = np.asarray(s.route_energy_J, float)
            rows.append(dict(library=lib, event=ev, run=run_, seed=seed, feasible=int(s.feasible),
                             objective=round(float(s.objective), 4), energy_kJ=round(float(s.total_energy_J) / 1e3, 1),
                             makespan_min=round(float(s.makespan_s) / 60, 2), max_battery_util=round(float(np.max(s.battery_utilization)), 3),
                             energy_violation_J=round(float(s.energy_violation_J), 1), time_violation_s=round(float(s.time_violation_s), 1),
                             uplink_violations=int(s.uplink_violation_count), support_components=int(s.communication_components),
                             upload_overrun_s=round(float(s.upload_overrun_s), 1), runtime_s=round(time.perf_counter() - t, 2)))
            print(lib, ev, run_, rows[-1]["feasible"], rows[-1]["max_battery_util"], rows[-1]["uplink_violations"], rows[-1]["support_components"], flush=True)
    return rows

if __name__ == "__main__":
    lib = sys.argv[3] if len(sys.argv) > 3 else "v3"
    evs = ["Combined Disturbance"] + (["Severe Combined"] if lib == "v3" else [])
    rows = run(lib, evs)
    with open(sys.argv[2], "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
