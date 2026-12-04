#!/usr/bin/env python3
"""Post-hoc communication audit of saved plans (R3-3, R4-8).  No optimisation; plans from the v3 run.

Model assumptions audited (they are the planning assumptions of the paper):
  access : each UAV uploads to its OWN support point while hovering at a viewpoint (unique supports);
  relay  : supports buffer the data and relay it to a gateway over the selected support graph.
What is checked here, for every saved plan of ARC-MEO v5 and Standard ALNS (equal FE):
  1. Simultaneous uploads (co-channel interference).  All K UAVs may transmit at the same time.  With
     C in {1, 3} non-overlapping 2.4 GHz channels assigned to the selected supports by a deterministic
     greedy colouring, the SINR of each task link is computed with the same terrain-aware link model
     (communication_model._link) for (a) the WORST case (every co-channel UAV at the task of its route
     that is strongest at the receiver) and (b) RANDOM simultaneity (co-channel UAVs at uniformly random
     tasks of their routes, M = 200 draws per link).  Uplink violations, extra upload time beyond the 30 s
     dwell, and the resulting route energy/time are re-checked against the battery and sortie limits.
  2. Backhaul.  The gateway is the graph centre of the selected support graph; every support forwards its
     UAV's data (Q tasks x payload) along the minimum-airtime path; with ONE shared backhaul channel the
     total airtime T_bh = sum over hops of data x 8 / rate is the time needed to deliver all data.
Output: results/comm_audit_v3/comm_audit_runs.csv and comm_audit_summary.csv (+ .md).

    python python/post_comm_audit_v3.py --run results/revision_run_v3 --workers 8
"""
from __future__ import annotations

import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import contextlib
import glob
import heapq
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
METHODS = ("ARC-MEO v5", "Standard ALNS (equal FE)")
MC = 200


def _mw(dbm):
    return 10.0 ** (np.asarray(dbm) / 10.0)


def _colour(K, coupling, C):
    """Greedy colouring: supports in decreasing total coupling; each takes the channel with the least
    coupling to supports already on it (deterministic)."""
    order = sorted(range(K), key=lambda i: (-coupling[i].sum(), i))
    ch = [-1] * K
    for i in order:
        cost = [sum(coupling[i, j] + coupling[j, i] for j in range(K) if ch[j] == c) for c in range(C)]
        ch[i] = int(np.argmin(cost))
    return ch


def audit_block(args):
    stage, spec, rows = args
    import evaluator_v3
    evaluator_v3.install()
    from communication_model import RadioParameters, _link, build_communication_library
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
    radio = RadioParameters()
    sc = p.scene; m = p.mission; u = p.uav
    comm = build_communication_library(sc, radio)
    noise_dbm = -174.0 + 10.0 * math.log10(radio.bandwidth_MHz * 1e6) + radio.noise_figure_dB
    task_z = sc.turbine_elevation_m + np.asarray([float(a["t_hh"]) for a in sc.turbine_attributes])
    sup_z = sc.candidate_elevation_m + radio.base_antenna_height_m
    out = []
    rng = np.random.default_rng(12345)
    for r in rows:
        plan = json.loads(r["plan"])
        bases, routes = plan["b"], plan["r"]
        K = len(bases)
        sol = evaluate_state(p, canonical_state(routes, bases))
        tasks = sorted(t for rt in routes for t in rt)
        # received power (dBm) of a UAV at task t at selected support k
        rssi = np.full((p.n_tasks, K), -300.0)
        for k, b in enumerate(bases):
            for t in tasks:
                rssi[t, k] = _link(sc, sc.turbine_xy[t], float(task_z[t]), sc.candidate_xy[b], float(sup_z[b]), radio)[1]
        P = _mw(rssi); N0 = _mw(noise_dbm)
        coupling = np.zeros((K, K))
        for k in range(K):
            for j in range(K):
                if j != k:
                    coupling[k, j] = P[routes[j], k].max() / N0     # strongest interferer power of route j at k
        rec = {**{c: r[c] for c in ("stage", "method", "task_count", "layout_variant", "run", "seed") if c in r},
               "zone": spec[0] if stage == "S2" else spec[0], "K": K, "feasible_nominal": int(sol.feasible),
               "max_battery_util_nominal": float(sol.route_energy_J.max() / u.usable_energy_J)}
        for C in (1, 3):
            ch = _colour(K, coupling, C)
            for mode in ("worst", "random"):
                viol = 0; extra_up = 0.0
                route_E = sol.route_energy_J.copy(); route_T = sol.route_time_s.copy()
                for k, rt in enumerate(routes):
                    others = [j for j in range(K) if j != k and ch[j] == ch[k]]
                    for t in rt:
                        S = P[t, k]
                        if not others:
                            I = np.zeros(1)
                        elif mode == "worst":
                            I = np.asarray([sum(P[routes[j], k].max() for j in others)])
                        else:
                            I = np.zeros(MC)
                            for j in others:
                                I += P[np.asarray(routes[j])[rng.integers(0, len(routes[j]), MC)], k]
                        sinr = S / (N0 + I)
                        rate = radio.implementation_efficiency * radio.bandwidth_MHz * np.log2(1.0 + sinr)
                        nominal_rate = p.communication_rate_Mbps[bases[k], t]
                        viol += float(np.mean(rate + 1e-12 < m.min_uplink_rate_Mbps))
                        up = 8.0 * m.task_data_MB / np.maximum(rate, 1e-6)
                        up0 = 8.0 * m.task_data_MB / max(nominal_rate, 1e-6)
                        over = float(np.mean(np.maximum(up - m.inspection_time_s, 0.0)))
                        over0 = max(up0 - m.inspection_time_s, 0.0)
                        extra_up += float(np.mean(up)) - up0
                        route_T[k] += over - over0
                        route_E[k] += (over - over0) * m.inspection_power_W
                resources_ok = bool((route_E <= u.usable_energy_J + 1e-6).all() and (route_T <= m.max_sortie_time_s + 1e-6).all())
                tag = f"C{C}_{mode}"
                rec[f"{tag}_links_below_Rmin"] = viol          # worst: count; random: expected count
                rec[f"{tag}_uplink_ok"] = int(viol < 1e-12)
                rec[f"{tag}_resources_ok"] = int(resources_ok)
                feas = resources_ok and viol < 1e-12
                rec[f"{tag}_extra_upload_s"] = extra_up
                rec[f"{tag}_max_battery_util"] = float(route_E.max() / u.usable_energy_J)
                rec[f"{tag}_max_time_frac"] = float(route_T.max() / m.max_sortie_time_s)
                rec[f"{tag}_feasible"] = int(feas)
        # backhaul: minimum-airtime paths to the graph centre over available selected links
        L = comm.base_link_available; Rb = comm.base_rate_Mbps
        adj = {k: [(j, 8.0 / Rb[bases[k], bases[j]]) for j in range(K) if j != k and L[bases[k], bases[j]]] for k in range(K)}

        def dijkstra(src, w_unit=False):
            d = {src: 0.0}; prev = {}; h = [(0.0, src)]
            while h:
                dd, x = heapq.heappop(h)
                if dd > d.get(x, math.inf):
                    continue
                for y, w in adj[x]:
                    nd = dd + (1.0 if w_unit else w)
                    if nd < d.get(y, math.inf):
                        d[y] = nd; prev[y] = x; heapq.heappush(h, (nd, y))
            return d, prev
        hops = [dijkstra(k, True)[0] for k in range(K)]
        if all(len(h) == K for h in hops):
            gw = min(range(K), key=lambda k: (sum(hops[k].values()), k))
            d, prev = dijkstra(gw)
            data_MB = [len(rt) * m.task_data_MB for rt in routes]
            T_bh = sum(data_MB[k] * d[k] for k in range(K))           # s (8/rate per MB summed along the path)
            rec.update(backhaul_connected=1, backhaul_gateway_support=int(bases[gw]),
                       backhaul_max_hops=int(max(hops[gw].values())), backhaul_airtime_s=T_bh,
                       backhaul_airtime_over_makespan=T_bh / sol.makespan_s,
                       backhaul_min_link_rate_Mbps=float(min(Rb[bases[k], bases[prev[k]]] for k in prev)) if prev else np.nan)
        else:
            rec.update(backhaul_connected=0)
        rec["makespan_min"] = sol.makespan_s / 60
        out.append(rec)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(ROOT / "results" / "revision_run_v3"))
    ap.add_argument("--out", default=str(ROOT / "results" / "comm_audit_v3"))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--stages", default="S1,S2")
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
                jobs.append((st, (z, int(v), int(l)), g.to_dict("records")))
        else:
            site = "locust_ridge" if st == "S1" else "bear_creek"
            for (n, l), g in d.groupby(["task_count", "layout_variant"]):
                jobs.append((st, (site, int(n), int(l)), g.to_dict("records")))
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for i, res in enumerate(ex.map(audit_block, jobs), 1):
            rows += res
            print(f"  comm audit {i}/{len(jobs)}", flush=True)
    r = pd.DataFrame(rows); r.to_csv(out / "comm_audit_runs.csv", index=False)
    cols = [c for c in r.columns if c.startswith(("C1_", "C3_", "backhaul_air", "feasible_nominal"))]
    s = r.groupby(["stage", "method"])[cols].mean().reset_index()
    s.to_csv(out / "comm_audit_summary.csv", index=False)
    (out / "comm_audit_summary.md").write_text(s.round(4).to_string(index=False))
    print(s.round(3).T.to_string())


if __name__ == "__main__":
    main()
