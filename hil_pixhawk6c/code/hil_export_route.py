"""Export one ARC-MEO v5 route of a stored evaluator-v3 plan as a PX4 mission + replanning data.

Runs inside the project (needs python/evaluator_v3.py and the site data); the Windows side
only needs the produced route_*.json.

    python hil_export_route.py --plan-csv <revision_run_v3/S1/N156_l0_r01.csv> --task-count 156 \
        --layout 0 --site locust_ridge --out route_LR156.json

Geometry follows evaluator v3 exactly: terrain-library paths (support <-> safe anchor,
anchor <-> anchor), verified access paths (anchor -> viewpoint) and verified same-turbine
local moves.  Polylines are simplified with RDP (tolerance --rdp, default 2 m).
The script also (i) checks that hil_twin.path_cost equals terrain_candidate.path_cost,
(ii) reports planner (cost-matrix) and twin (geometry) energy/time per route, and
(iii) selects the route and wind disturbance with the pre-registered rule in HIL_PROTOCOL.md.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hil_core as C  # noqa: E402
import hil_twin as T  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="python")
    ap.add_argument("--plan-csv", required=True)
    ap.add_argument("--method", default="ARC-MEO v5")
    ap.add_argument("--task-count", type=int, default=156)
    ap.add_argument("--layout", type=int, default=0)
    ap.add_argument("--site", default="locust_ridge")
    ap.add_argument("--route", type=int, default=-1, help="route index; -1 = pre-registered selection rule")
    ap.add_argument("--rdp", type=float, default=2.0)
    ap.add_argument("--min-rel-alt", type=float, default=15.0)
    ap.add_argument("--dist-speeds", default="8,10,12")
    ap.add_argument("--wind-event-speed", type=float, default=12.0)
    ap.add_argument("--cap-factor", type=float, default=0.70)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    sys.path.insert(0, a.project)
    import evaluator_v3 as E
    E.install()
    import terrain_candidate as TC
    import safe_geometry as SG
    from windfarm_model import MissionParameters, load_scene

    df = pd.read_csv(a.plan_csv)
    row = df[df.method == a.method].iloc[0]
    plan = json.loads(row.plan)
    ex, lib, comm, prob, meta = E.build_scaled_problem_v3(a.task_count, a.layout, site_key=a.site)
    uav = prob.uav; mis = prob.mission
    wind_from = float(mis.wind_from_deg); wind_speed = float(mis.wind_speed_mps)
    T.UAV.update(dict(mass_kg=uav.mass_kg, gravity=uav.gravity, cruise_ground_speed_mps=uav.cruise_ground_speed_mps,
                      usable_energy_J=uav.usable_energy_J, hover_power_sea_level_W=uav.hover_power_sea_level_W,
                      avionics_power_W=uav.avionics_power_W, drag_coefficient=uav.drag_coefficient,
                      frontal_area_m2=uav.frontal_area_m2, propulsion_efficiency=uav.propulsion_efficiency,
                      descent_recovery_ratio=uav.descent_recovery_ratio, minimum_power_W=uav.minimum_power_W))
    T.MISSION.update(dict(inspection_time_s=mis.inspection_time_s, inspection_power_W=mis.inspection_power_W,
                          max_sortie_time_s=mis.max_sortie_time_s))
    nb = len(ex.candidate_ids)
    # ---- rebuild the geometry exactly as evaluator_v3.safe_instance does
    with contextlib.redirect_stdout(io.StringIO()):
        scene = load_scene(MissionParameters(candidate_count=nb, wind_speed_mps=wind_speed, wind_from_deg=wind_from),
                           data_directory=E._data_dir(a.site))
    views = a.task_count // len(scene.turbine_ids)
    chosen, _ = E.select_viewpoints(scene, views, a.layout, wind_from, scene, uav)
    mission = MissionParameters(candidate_count=nb, wind_speed_mps=wind_speed, wind_from_deg=wind_from)
    cand = TC.build(scene, uav, mission, layout=a.layout, geometrymodule=SG, require_safe=False, obstacle_scene=scene)
    paths = cand.library.paths
    flat = [(p, c) for p, items in enumerate(chosen) for c in items]
    assert len(flat) == a.task_count
    phase = E._phase(a.layout)
    wind = T.wind_vector(wind_speed, wind_from)

    def tr_of(p):
        hub, R = E._hub_radius(scene.turbine_attributes[p])
        return np.r_[scene.turbine_xy[p], float(scene.turbine_elevation_m[p]) + hub], hub, R

    def access(t):          # world polyline anchor -> viewpoint
        p, c = flat[t]
        return np.asarray(c["access_path"], float) + tr_of(p)[0]

    def view_xyz(t):
        p, c = flat[t]
        return tr_of(p)[0] + np.asarray(c["offset"], float)

    def leg(t1, t2):        # viewpoint t1 -> viewpoint t2
        p1, c1 = flat[t1]; p2, c2 = flat[t2]
        if p1 == p2:
            tr, hub, R = tr_of(p1)
            path, _ = E.verified_local_path(c1["offset"], c2["offset"], R, hub, wind_from, phase, tr, scene, uav, a.layout)
            if path is not None:
                return np.asarray(path, float) + tr
            return np.vstack([access(t1)[::-1], access(t2)[1:]])
        return np.vstack([access(t1)[::-1], np.asarray(paths[(nb + p1, nb + p2)], float)[1:], access(t2)[1:]])

    def out_leg(s, t):      # support -> first viewpoint
        return np.vstack([np.asarray(paths[(s, nb + flat[t][0])], float), access(t)[1:]])

    def home_leg(t, s):     # viewpoint -> support (ground)
        return np.vstack([access(t)[::-1], np.asarray(paths[(nb + flat[t][0], s)], float)[1:]])

    simp = lambda P: T.rdp(T.dedupe(P), a.rdp)
    # twin == planner power law check
    check = []
    for P in [out_leg(plan["b"][0], plan["r"][0][0]), leg(plan["r"][0][0], plan["r"][0][1])]:
        check.append(float(abs(T.path_cost(P, wind)[0] - TC.path_cost(P, uav, wind)[0])))

    available = [s for s in range(nb) if s not in set(meta["unavailable_supports"])]
    free = [s for s in available if s not in set(plan["b"])]

    def landing_supports(b):    # own support + supports that host no UAV in this plan
        return [int(b)] + [int(s) for s in free]

    def route_data(b, r):
        tasks = list(r)
        legs_full = [out_leg(b, tasks[0])] + [leg(x, y) for x, y in zip(tasks, tasks[1:])] + [home_leg(tasks[-1], b)]
        legs_s = [simp(P) for P in legs_full]
        seq = [b] + [nb + x for x in tasks] + [b]
        planner_E = sum(lib.energy_J[x, y] for x, y in zip(seq, seq[1:])) + len(tasks) * mis.inspection_energy_J
        planner_T = sum(lib.time_s[x, y] for x, y in zip(seq, seq[1:])) + len(tasks) * mis.inspection_time_s
        twin_full = sum(T.path_cost(P, wind)[0] for P in legs_full) + len(tasks) * mis.inspection_energy_J
        twin_E = sum(T.path_cost(P, wind)[0] for P in legs_s) + len(tasks) * mis.inspection_energy_J
        twin_T = sum(T.path_cost(P, wind)[2] for P in legs_s) + len(tasks) * mis.inspection_time_s
        twin_Ex = sum(T.path_cost(P, wind, exec_limits=True)[0] for P in legs_s) + len(tasks) * mis.inspection_energy_J
        twin_Tx = sum(T.path_cost(P, wind, exec_limits=True)[2] for P in legs_s) + len(tasks) * mis.inspection_time_s
        return dict(tasks=tasks, legs_full=legs_full, legs=legs_s, planner_E=planner_E, planner_T=planner_T,
                    twin_E_full=twin_full, twin_E=twin_E, twin_T=twin_T, twin_E_exec=twin_Ex, twin_T_exec=twin_Tx)

    def build_items(b, rd):
        items = []
        L0 = rd["legs"][0]
        # vertical climb from support ground is the first segment of the terrain path
        top = L0[1] if np.linalg.norm(L0[1, :2] - L0[0, :2]) < 1e-6 else L0[0] + np.r_[0, 0, uav.terrain_clearance_m]
        items.append(dict(x=L0[0, 0], y=L0[0, 1], z=float(top[2]), kind="takeoff", task=None, hold=0.0))
        start = 2 if np.linalg.norm(L0[1, :2] - L0[0, :2]) < 1e-6 else 1
        for k, Lg in enumerate(rd["legs"]):
            pts = Lg[start:] if k == 0 else Lg[1:]
            for q, p in enumerate(pts):
                last = q == len(pts) - 1
                if last and k < len(rd["tasks"]):
                    t = rd["tasks"][k]
                    tr = tr_of(flat[t][0])[0]
                    yaw = math.degrees(math.atan2(tr[0] - p[0], tr[1] - p[1])) % 360.0
                    items.append(dict(x=p[0], y=p[1], z=p[2], kind="view", task=k, hold=mis.inspection_time_s,
                                      yaw_deg=yaw))
                elif last:
                    items.append(dict(x=p[0], y=p[1], z=p[2], kind="land", task=None, hold=0.0, support=int(b)))
                else:
                    items.append(dict(x=p[0], y=p[1], z=p[2], kind="path", task=None, hold=0.0))
        return items

    all_routes = [route_data(b, r) for b, r in zip(plan["b"], plan["r"])]
    summary = [dict(route=i, support=int(b), tasks=len(rd["tasks"]), planner_util=rd["planner_E"] / uav.usable_energy_J,
                    planner_time_frac=rd["planner_T"] / mis.max_sortie_time_s, twin_util=rd["twin_E"] / uav.usable_energy_J,
                    twin_util_unsimplified=rd["twin_E_full"] / uav.usable_energy_J,
                    twin_time_frac=rd["twin_T"] / mis.max_sortie_time_s,
                    twin_exec_util=rd["twin_E_exec"] / uav.usable_energy_J,
                    twin_exec_time_frac=rd["twin_T_exec"] / mis.max_sortie_time_s)
               for i, (b, rd) in enumerate(zip(plan["b"], all_routes))]

    # ---- pre-registered disturbance/route selection (HIL_PROTOCOL.md, section 3)
    speeds = [float(s) for s in a.dist_speeds.split(",")]
    dirs = list(range(0, 360, 15))

    def scenario(b, rd, items, route_stub, speed, dfrom, cap_factor=1.0):
        kd = math.ceil(len(rd["tasks"]) / 3) - 1            # event at the hold of the ceil(n/3)-th task
        vidx = [i for i, it in enumerate(items) if it["kind"] == "view"][kd]
        ground = np.r_[rd["legs"][0][0]]
        upto = np.vstack([ground[None, :], C.items_xyz(items[:vidx + 1])])
        e_used, _, t_used = T.path_cost(upto, wind, exec_limits=C.EXEC)
        e_used += kd * mis.inspection_energy_J; t_used += kd * mis.inspection_time_s
        w2 = T.wind_vector(speed, dfrom)
        here = C.items_xyz([items[vidx]])[0]
        e_open, t_open = C.predict(items, vidx + 1, here, mis.inspection_time_s, w2)
        cap = cap_factor * uav.usable_energy_J
        opts, dec = C.build_options(route_stub, items, vidx + 1, here, mis.inspection_time_s, w2, e_used, t_used,
                                    e_cap=cap)
        ch = C.choose(opts)
        return dict(kd=kd, E_open=e_used + e_open, T_open=t_used + t_open, choice=ch, n_rest=len(rd["tasks"]) - kd - 1,
                    cap=cap, E_used=e_used, T_used=t_used)

    def stub(b, rd, items):
        tasks = rd["tasks"]
        legs = {str(k): {str(k + 1): rd["legs"][k + 1].tolist()} for k in range(len(tasks) - 1)}
        to_sup = {str(k): {str(s): simp(home_leg(tasks[k], s)).tolist() for s in landing_supports(b)}
                  for k in range(len(tasks))}
        return dict(legs=legs, to_support=to_sup, available_supports=landing_supports(b),
                    tasks=[dict(yaw_deg=it.get("yaw_deg")) for it in items if it["kind"] == "view"])

    def row_of(i, b, sc, kind, sp, d, capf):
        ch = sc["choice"]
        return dict(route=i, support=int(b), scenario=kind, speed=sp, from_deg=d, cap_factor=capf,
                    open_util_of_cap=sc["E_open"] / sc["cap"], open_time_frac=sc["T_open"] / mis.max_sortie_time_s,
                    closed_feasible=bool(ch and ch["feasible"]), closed_keep=len(ch["keep"]) if ch else None,
                    n_rest=sc["n_rest"], closed_support=ch["support"] if ch else None,
                    closed_util_of_cap=ch["E"] / sc["cap"] if ch else None)

    # Pre-registered selection (HIL_PROTOCOL.md section 3):
    #   route    = the binding route of the plan (highest nominal twin energy utilisation);
    #   W event  = wind 12 m/s (edge of the reported envelope) from the direction that maximises the
    #              predicted energy of that route, from the hold of task ceil(n/3);
    #   B event  = battery-health event at the same point: usable energy drops to 70 % of nominal.
    candidates = []
    for i, (b, rd) in enumerate(zip(plan["b"], all_routes)):
        items = build_items(b, rd); st = stub(b, rd, items)
        for sp in speeds:
            worst = max(((d, scenario(b, rd, items, st, sp, d)) for d in dirs), key=lambda z: z[1]["E_open"])
            candidates.append(row_of(i, b, worst[1], "W", sp, worst[0], 1.0))
        sc = scenario(b, rd, items, st, wind_speed, wind_from, a.cap_factor)
        candidates.append(row_of(i, b, sc, "B", wind_speed, wind_from, a.cap_factor))
        print(f"route {i}: twin util {summary[i]['twin_util']:.3f}, time {summary[i]['twin_time_frac']:.3f}", flush=True)
    cdf = pd.DataFrame(candidates)
    cdf.to_csv(Path(a.out).with_name("selection_table.csv"), index=False)
    ri = a.route if a.route >= 0 else int(np.argmax([s_["twin_util"] for s_ in summary]))
    w_row = cdf[(cdf.route == ri) & (cdf.scenario == "W") & (cdf.speed == a.wind_event_speed)].iloc[0]
    b_row = cdf[(cdf.route == ri) & (cdf.scenario == "B")].iloc[0]
    sel = w_row
    ri = int(sel.route); b = plan["b"][ri]; rd = all_routes[ri]
    items = build_items(b, rd)
    st = stub(b, rd, items)

    # ---- frame and altitude offset (SIH ground is flat at the home support's elevation)
    home_xyz = rd["legs"][0][0]
    rel = np.asarray([it["z"] - home_xyz[2] for it in items if it["kind"] in ("path", "view")])
    offset = float(max(0.0, a.min_rel_alt - rel.min()))
    import scaled_instances as SC
    lonlat_home = SC._xy_to_lonlat(scene, home_xyz[None, :2])[0]
    sup_xy = np.asarray(ex.candidate_xy); sup_ll = SC._xy_to_lonlat(scene, sup_xy)
    route = dict(
        source=dict(plan_csv=str(a.plan_csv), method=a.method, site=a.site, task_count=a.task_count, layout=a.layout,
                    run=int(row.run), seed=int(row.seed), evaluator="v3", route_index=ri,
                    plan_supports=[int(x) for x in plan["b"]]),
        uav=T.UAV, mission=T.MISSION, nominal_wind=dict(speed=wind_speed, from_deg=wind_from),
        frame=dict(ref_lat=float(scene.reference_lat), ref_lon=float(scene.reference_lon), note="local ENU m, z AMSL"),
        home=dict(support=int(b), x=float(home_xyz[0]), y=float(home_xyz[1]), z=float(home_xyz[2]),
                  lat=float(lonlat_home[1]), lon=float(lonlat_home[0])),
        alt_offset_m=offset,
        supports=[dict(index=int(s), x=float(sup_xy[s, 0]), y=float(sup_xy[s, 1]), z=float(ex.candidate_elevation_m[s]),
                       lat=float(sup_ll[s, 1]), lon=float(sup_ll[s, 0])) for s in range(nb)],
        available_supports=landing_supports(b), free_supports=free,
        tasks=[dict(pos=k, task=int(t), turbine=str(scene.turbine_ids[flat[t][0]]), view_label=flat[t][1]["label"],
                    yaw_deg=it["yaw_deg"], x=it["x"], y=it["y"], z=it["z"])
               for k, (t, it) in enumerate(zip(rd["tasks"], [it for it in items if it["kind"] == "view"]))],
        items=items, legs=st["legs"], to_support=st["to_support"],
        legs_planner=[dict(frm=k, to=k + 1, time_s=float(lib.time_s[nb + rd["tasks"][k], nb + rd["tasks"][k + 1]]),
                           energy_J=float(lib.energy_J[nb + rd["tasks"][k], nb + rd["tasks"][k + 1]]),
                           same_turbine=bool(flat[rd["tasks"][k]][0] == flat[rd["tasks"][k + 1]][0]))
                      for k in range(len(rd["tasks"]) - 1)],
        planned=dict(planner_energy_J=rd["planner_E"], planner_time_s=rd["planner_T"],
                     twin_energy_J=rd["twin_E"], twin_time_s=rd["twin_T"], twin_energy_unsimplified_J=rd["twin_E_full"],
                     twin_exec_energy_J=rd["twin_E_exec"], twin_exec_time_s=rd["twin_T_exec"],
                     note="planner = evaluator-v3 cost matrices (local moves at 144 J/m); twin = power law on the "
                          "exported (simplified) geometry; twin_exec = same law with the autopilot vertical speed limits; "
                          "climbs/descents of the SIH altitude offset are not included"),
        events=dict(
            at_task_pos=int(math.ceil(len(rd["tasks"]) / 3) - 1), scada_latency_s=10.0,
            wind=dict(speed=float(w_row.speed), from_deg=float(w_row.from_deg),
                      sih_wind_n=T.sih_wind_params(float(w_row.speed), float(w_row.from_deg))[0],
                      sih_wind_e=T.sih_wind_params(float(w_row.speed), float(w_row.from_deg))[1],
                      offline_open_util=float(w_row.open_util_of_cap), offline_needs_replan=bool(w_row.open_util_of_cap > 1 - C.MARGIN)),
            battery=dict(cap_factor=a.cap_factor, offline_open_util_of_cap=float(b_row.open_util_of_cap),
                         offline_closed_keep=int(b_row.closed_keep), offline_closed_support=int(b_row.closed_support),
                         offline_closed_util_of_cap=float(b_row.closed_util_of_cap), n_rest=int(b_row.n_rest))),
        nominal_sih_wind=dict(zip(("n", "e"), T.sih_wind_params(wind_speed, wind_from))),
        margin=C.MARGIN, rdp_tol_m=a.rdp, twin_vs_planner_powerlaw_abs_err_J=max(check),
        route_summary=summary, selection_table=candidates,
    )

    def tolist(o):
        if isinstance(o, dict):
            return {k: tolist(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [tolist(v) for v in o]
        if isinstance(o, np.ndarray):
            return tolist(o.tolist())
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        return o
    Path(a.out).write_text(json.dumps(tolist(route), indent=1), encoding="utf-8")
    mi, _ = C.mavlink_items(route, items, include_takeoff=True, speed=uav.cruise_ground_speed_mps)
    qgc = dict(fileType="Plan", version=1, groundStation="QGroundControl",
               geoFence=dict(circles=[], polygons=[], version=2), rallyPoints=dict(points=[], version=2),
               mission=dict(cruiseSpeed=uav.cruise_ground_speed_mps, hoverSpeed=uav.cruise_ground_speed_mps,
                            firmwareType=12, vehicleType=2, version=2,
                            plannedHomePosition=[route["home"]["lat"], route["home"]["lon"], 0],
                            items=[dict(type="SimpleItem", autoContinue=True, command=m["command"], doJumpId=m["seq"] + 1,
                                        frame=m["frame"], params=[m["param1"], m["param2"], m["param3"],
                                                                  None if math.isnan(m["param4"]) else m["param4"],
                                                                  m["x"] / 1e7, m["y"] / 1e7, m["z"]])
                                   for m in mi]))
    Path(a.out).with_suffix(".plan").write_text(json.dumps(qgc, indent=1), encoding="utf-8")
    print(json.dumps(dict(selected_W=w_row.to_dict(), selected_B=b_row.to_dict(), items=len(items), mavlink_items=len(mi), alt_offset=offset,
                          home=route["home"], planned=route["planned"],
                          powerlaw_err=max(check)), indent=1, default=float))


if __name__ == "__main__":
    main()
