#!/usr/bin/env python3
"""Post-hoc upload scheduling of the saved plans (R3-3, R4-8).  No optimisation; plans from the v3 run.

The communication audit (post_comm_audit_v3.py) showed that simultaneous uploads violate the uplink rate for
larger fleets when co-channel UAVs transmit at the same time.  This script evaluates the simplest remedy that
keeps the planning model valid: on each of C non-overlapping 2.4 GHz channels (same greedy colouring as the
audit), uploads are served one at a time in first-come-first-served order (time-division access).  A UAV
uploads only while hovering at a viewpoint and finishes its upload before it leaves, so at any time each UAV
has at most one pending upload.  Hence, with FIFO service, the wait of an upload of UAV k is bounded by

    W_k = sum over co-channel UAVs j != k of max_t u_j(t),      u_j(t) = 8 * data_MB / R_nominal(s_j, t),

and every upload is served at the nominal (interference-free) planning rate, so the rate constraint holds by
construction.  The worst case charges W_k to every viewpoint of route k: the extra hover beyond the 30 s
dwell, max(u + W, 30) - max(u, 30), is added to the route time and, at the inspection power, to the route
energy, and the battery and sortie limits are re-checked.  This is an upper bound on the cost of scheduling.
Output: results/comm_schedule_v3/comm_schedule_runs.csv and comm_schedule_summary.csv (+ .md).

    python python/post_comm_schedule_v3.py --run results/revision_run_v3 --workers 8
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
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parent
from post_comm_audit_v3 import METHODS, _colour, _mw  # noqa: E402


def schedule_block(args):
    stage, spec, rows, payload = args
    import evaluator_v3
    evaluator_v3.install()
    from communication_model import RadioParameters, _link
    from discrete_meo import canonical_state, evaluate_state
    with contextlib.redirect_stdout(io.StringIO()):
        if stage == "S2":
            from site_instances import build_site_problem
            zone, views, layout = spec
            p, _ = build_site_problem(zone, views, layout)
        else:
            from scaled_instances import build_scaled_problem
            site, n, layout = spec
            p = build_scaled_problem(n, layout, site_key=site)[3]
    if payload is not None:                     # payload sensitivity: same plans, larger data volume per viewpoint
        from dataclasses import replace
        p.mission = replace(p.mission, task_data_MB=float(payload))
    radio = RadioParameters()
    sc = p.scene; m = p.mission; u = p.uav
    noise_dbm = -174.0 + 10.0 * math.log10(radio.bandwidth_MHz * 1e6) + radio.noise_figure_dB
    task_z = sc.turbine_elevation_m + np.asarray([float(a["t_hh"]) for a in sc.turbine_attributes])
    sup_z = sc.candidate_elevation_m + radio.base_antenna_height_m
    out = []
    for r in rows:
        plan = json.loads(r["plan"])
        bases, routes = plan["b"], plan["r"]
        K = len(bases)
        sol = evaluate_state(p, canonical_state(routes, bases))
        # same colouring input as the audit: strongest co-channel received power of route j at support k
        P = np.full((p.n_tasks, K), _mw(-300.0))
        for k, b in enumerate(bases):
            for rt in routes:
                for t in rt:
                    P[t, k] = _mw(_link(sc, sc.turbine_xy[t], float(task_z[t]), sc.candidate_xy[b], float(sup_z[b]), radio)[1])
        N0 = _mw(noise_dbm)
        coupling = np.zeros((K, K))
        for k in range(K):
            for j in range(K):
                if j != k:
                    coupling[k, j] = P[routes[j], k].max() / N0
        up = [np.asarray([8.0 * m.task_data_MB / max(float(p.communication_rate_Mbps[bases[k], t]), 1e-6)
                          for t in routes[k]]) for k in range(K)]
        rec = {**{c: r[c] for c in ("stage", "method", "task_count", "layout_variant", "run", "seed") if c in r},
               "zone": spec[0], "K": K, "payload_MB": float(m.task_data_MB), "feasible_nominal": int(sol.feasible),
               "max_battery_util_nominal": float(sol.route_energy_J.max() / u.usable_energy_J),
               "max_time_frac_nominal": float(sol.route_time_s.max() / m.max_sortie_time_s),
               "makespan_min_nominal": sol.makespan_s / 60, "energy_kJ_nominal": float(sol.route_energy_J.sum() / 1e3),
               "upload_s_median": float(np.median(np.concatenate(up))), "upload_s_max": float(np.concatenate(up).max())}
        for C in (1, 3):
            ch = _colour(K, coupling, C)
            route_E = sol.route_energy_J.copy(); route_T = sol.route_time_s.copy()
            waits = []
            for k in range(K):
                W = sum(float(up[j].max()) for j in range(K) if j != k and ch[j] == ch[k])
                waits.append(W)
                extra = np.maximum(up[k] + W, m.inspection_time_s) - np.maximum(up[k], m.inspection_time_s)
                route_T[k] += float(extra.sum())
                route_E[k] += float(extra.sum()) * m.inspection_power_W
            ok = bool((route_E <= u.usable_energy_J + 1e-6).all() and (route_T <= m.max_sortie_time_s + 1e-6).all())
            tag = f"C{C}_tdma"
            rec[f"{tag}_max_wait_s"] = float(max(waits))
            rec[f"{tag}_feasible"] = int(ok and sol.feasible)
            rec[f"{tag}_max_battery_util"] = float(route_E.max() / u.usable_energy_J)
            rec[f"{tag}_max_time_frac"] = float(route_T.max() / m.max_sortie_time_s)
            rec[f"{tag}_added_makespan_min"] = float(route_T.max() - sol.route_time_s.max()) / 60
            rec[f"{tag}_added_energy_kJ"] = float((route_E.sum() - sol.route_energy_J.sum()) / 1e3)
            rec[f"{tag}_added_energy_pct"] = float(100 * (route_E.sum() / sol.route_energy_J.sum() - 1))
        out.append(rec)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(ROOT / "results" / "revision_run_v3"))
    ap.add_argument("--out", default=str(ROOT / "results" / "comm_schedule_v3"))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--stages", default="S1,S2")
    ap.add_argument("--payload", type=float, default=None, help="MB per viewpoint (default: planning value, 20)")
    args = ap.parse_args()
    run, out = Path(args.run), Path(args.out); out.mkdir(parents=True, exist_ok=True)
    jobs = []
    for st in args.stages.split(","):
        fs = glob.glob(str(run / st / "*.csv"))
        if not fs:
            continue
        d = pd.concat([pd.read_csv(f) for f in fs])
        d = d[d.method.isin(METHODS) & d.plan.notna()]
        if st == "S2":
            for (z, v, l), g in d.groupby(["zone", "views", "layout_variant"]):
                jobs.append((st, (z, int(v), int(l)), g.to_dict("records"), args.payload))
        else:
            site = "locust_ridge" if st == "S1" else "bear_creek"
            for (n, l), g in d.groupby(["task_count", "layout_variant"]):
                jobs.append((st, (site, int(n), int(l)), g.to_dict("records"), args.payload))
    jobs.sort(key=lambda j: -len(j[2][0]["plan"]))
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for i, res in enumerate(ex.map(schedule_block, jobs), 1):
            rows += res
            if i % 10 == 0 or i == len(jobs):
                print(f"  schedule {i}/{len(jobs)}", flush=True)
    r = pd.DataFrame(rows); r.to_csv(out / "comm_schedule_runs.csv", index=False)
    cols = [c for c in r.columns if c.startswith(("C1_", "C3_", "feasible_nominal", "upload_s"))]
    s = r.groupby(["stage", "method"])[cols].mean().reset_index()
    s.to_csv(out / "comm_schedule_summary.csv", index=False)
    (out / "comm_schedule_summary.md").write_text(s.round(4).to_string(index=False))
    print(s.round(3).T.to_string())


if __name__ == "__main__":
    main()
