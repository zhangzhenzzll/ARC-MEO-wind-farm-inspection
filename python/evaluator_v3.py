"""Evaluator v3: geometry-audited safe cost libraries (revision; R4-5, R4-6, AE-vi).

Why v3 exists
-------------
The stage-1 geometry audit (v5_stage1/run_stage1.py) found that evaluator v2 lets every
UAV reach a viewpoint from the tower top (the nacelle position) and that some
same-turbine moves pass closer than 10 m to a parked blade.  Example: Locust Ridge
N = 104, layout 2: 104/104 access paths and 52/364 local moves violate the 10 m
clearance.  v3 replaces only the cost libraries; the optimisers (ARC-MEO v5 and every
baseline), the mission model, the objective, the constraints and all seeds are unchanged.

What v3 does (all rules fixed before any optimisation run with v3)
------------------------------------------------------------------
Terrain library : stage-1 candidate library (python/terrain_candidate.py, identical to
                  v5_stage1/terrain_candidate.py): 8-neighbour DEM grid at DEM + 35 m with
                  every grid edge closer than 10 m to any parked-turbine capsule removed,
                  a phase-independent SAFE ANCHOR outside each rotor envelope at hub height
                  as the turbine node, audited node-to-grid connectors, Dijkstra on the
                  original power law.  Obstacles are ALL turbines of the (parent) farm.
Viewpoints (R1) : the evaluator-v2 catalogue order is kept; an entry is used only if it
                  (a) is >= 20 m above the nominal turbine base and >= 10 m from the
                  turbine capsules (as in v2), (b) is >= 20 m above the DEM at its own
                  position, and (c) has a verified access path from the safe anchor
                  (all-turbine capsules >= 10 m, sampled DEM AGL >= 20 m, stage-1 floor
                  repair).  The first `views` admissible entries are used.
Local moves (R2): stage-1 local planner + world audit + floor repair; if a same-turbine
                  move still fails, it is flown through the safe anchor (both legs verified).
Supports (R3)   : a support candidate whose ground point or connector fails the audit
                  (e.g. within 10 m of a parked blade of the instance's rotor phase) is
                  marked unavailable for that instance.
Exclusion (R4)  : an instance is excluded (reported, never silently dropped) if a turbine
                  anchor has no verified connector, any terrain-library path between
                  available nodes is unsafe or unreachable, or a turbine has fewer than
                  `views` admissible viewpoints.
Local moves are still costed at 720 W and 5 m/s (144 J/m, 0.2 s/m), as in v2.

Use: ``import evaluator_v3; evaluator_v3.install()`` replaces the instance builders of
scaled_instances, site_instances, revision_methods, run_dynamic_replanning and
run_exact_small_validation in the running process (nothing on disk is modified).
"""
from __future__ import annotations

import contextlib
import dataclasses
import io
import json
import math
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import inspection_geometry as G  # noqa: E402
import safe_geometry as SG  # noqa: E402
import terrain_candidate as TC  # noqa: E402
import windfarm_model as W  # noqa: E402
from communication_model import RadioParameters, build_communication_library  # noqa: E402
from windfarm_model import (ROOT, EnergyLibrary, JointMissionProblem, MissionParameters,  # noqa: E402
                            UAVParameters, load_scene)

VERSION = "v3"
SAFE_CLEARANCE_M = 10.0
MIN_VIEW_AGL_M = 20.0
LOCAL_J_PER_M = 720.0 / 5.0
LOCAL_S_PER_M = 1.0 / 5.0
BIG = 1.0e9             # finite placeholder for rows/columns of unavailable supports (never used)
_INSTALLED = False


class InstanceExcluded(ValueError):
    """Instance violates rule R4; the reason is in the message."""


def _phase(layout: int) -> float:
    return 17.0 * layout


def _hub_radius(attr) -> tuple[float, float]:
    return float(attr["t_hh"]), 0.5 * float(attr["t_rd"])


def _audit(path_local, translation, obstacles, uav, layout, wind):
    rows, ok = TC.audit_polylines({"p": np.asarray(path_local) + translation}, obstacles, uav, layout=layout,
                                  geometrymodule=SG, wind_from_deg=wind)
    r = rows[0]
    agl = r.get("min_sampled_agl_m")
    ok = bool(ok and agl is not None and agl >= MIN_VIEW_AGL_M - 1e-6)
    return ok, r


def verified_local_path(start, end, R, hub, wind, phase, translation, obstacles, uav, layout):
    """Stage-1 procedure: nominal plan (floor 20 m above the turbine base), world audit
    against every farm turbine and the sampled DEM; if it fails, raise the nominal floor
    (20 + needed, 30, 40, 55, 75 m).  Returns (path or None, attempts)."""
    needed = 5.0
    try:
        path = SG.plan_path(start, end, R, hub, wind, phase)
        ok, r = _audit(path, translation, obstacles, uav, layout, wind)
        if ok:
            return path, 0
        needed = max(5.0, 22.0 - float(r.get("min_sampled_agl_m") or 0.0))
    except SG.GeometryError:
        pass
    floors = sorted(set((20.0 + needed, 30.0, 40.0, 55.0, 75.0)))
    for k, floor in enumerate(floors, 1):
        try:
            path = SG.plan_path(start, end, R, hub, wind, phase, min_agl=floor)
        except SG.GeometryError:
            continue
        ok, _ = _audit(path, translation, obstacles, uav, layout, wind)
        if ok:
            return path, k
    return None, len(floors)


def select_viewpoints(scene, views, layout, wind, obstacles, uav):
    """Rule R1.  Returns per-turbine lists of dicts with offset, label, access path."""
    phase = _phase(layout)
    out, rejected = [], {"nominal_height": 0, "turbine_clearance": 0, "dem_agl": 0, "access_path": 0}
    for i, attr in enumerate(scene.turbine_attributes):
        hub, R = _hub_radius(attr)
        tr = np.r_[scene.turbine_xy[i], float(scene.turbine_elevation_m[i]) + hub]
        anchor = SG.safe_anchor(R, hub, wind, phase)
        chosen = []
        for ci, (p, label) in enumerate(G.catalog(R, wind, phase)):
            p = np.asarray(p, float).copy()
            if label.startswith("tower"):
                p[2] = G.tower_viewpoint_height(hub)
            if hub + p[2] < MIN_VIEW_AGL_M:
                rejected["nominal_height"] += 1; continue
            cl = G.clearance(p, R, hub, wind, phase)
            if cl < SAFE_CLEARANCE_M - 1e-9:
                rejected["turbine_clearance"] += 1; continue
            world = p + tr
            dem, outside = TC._dem_at(obstacles, world[None, :2])
            if bool(outside[0]) or world[2] - float(dem[0]) < MIN_VIEW_AGL_M:
                rejected["dem_agl"] += 1; continue
            path, att = verified_local_path(anchor, p, R, hub, wind, phase, tr, obstacles, uav, layout)
            if path is None:
                rejected["access_path"] += 1; continue
            chosen.append({"offset": p, "label": label, "catalog_index": ci, "clearance_m": cl,
                           "access_path": path, "access_m": SG.path_length(path), "access_repairs": att})
            if len(chosen) == views:
                break
        if len(chosen) < views:
            raise InstanceExcluded(f"turbine {scene.turbine_ids[i]}: only {len(chosen)} of {views} admissible viewpoints")
        out.append(chosen)
    return out, rejected


def _expanded_scene(scene, chosen):
    import scaled_instances as SC
    ids, xy, ground, attrs, parents, offsets = [], [], [], [], [], []
    for parent, items in enumerate(chosen):
        item0 = scene.turbine_attributes[parent]
        hub, R = _hub_radius(item0)
        for k, c in enumerate(items):
            a = dict(item0)
            a["t_hh"] = f"{hub + c['offset'][2]:.3f}"
            a["physical_turbine_id"] = scene.turbine_ids[parent]
            a["viewpoint_index"] = str(k + 1)
            a["viewpoint_label"] = c["label"]
            a["catalog_index"] = str(c["catalog_index"])
            a["clearance_m"] = f"{c['clearance_m']:.2f}"
            a["rotor_radius_m"] = f"{R:.2f}"
            a["provenance"] = "safe inspection viewpoint anchored to a real USWTDB turbine (evaluator v3)"
            ids.append(f"{scene.turbine_ids[parent]}-V{k + 1:02d}")
            xy.append(scene.turbine_xy[parent] + c["offset"][:2])
            ground.append(float(scene.turbine_elevation_m[parent]))
            attrs.append(a); parents.append(parent); offsets.append(c["offset"])
    xy = np.asarray(xy)
    ex = replace(scene, turbine_ids=ids, turbine_lonlat=SC._xy_to_lonlat(scene, xy), turbine_xy=xy,
                 turbine_elevation_m=np.asarray(ground), turbine_attributes=attrs)
    return ex, np.asarray(parents, int), np.asarray(offsets, float)


@contextlib.contextmanager
def _flight_wind(direction_from):
    """Energy uses wind FROM `direction_from` while the parked-turbine geometry keeps its own yaw
    (turbines are locked for inspection).  In-memory graph caches are cleared before and after."""
    if direction_from is None:
        yield
        return
    original = W._wind_vector
    W._wind_vector = lambda speed, _geometry_from: original(speed, direction_from)
    TC.clear_memory_caches()
    try:
        yield
    finally:
        W._wind_vector = original
        TC.clear_memory_caches()


def safe_instance(scene, views, layout, uav, *, wind_speed=5.0, wind_from=270.0, obstacles=None,
                  flight_wind_from=None):
    """Return (expanded scene, EnergyLibrary, parents, offsets, report) under rules R1-R4.
    ``flight_wind_from`` (robustness analysis only): wind direction used for flight energy, while
    viewpoints, obstacles and anchors keep the yaw of ``wind_from``."""
    t0 = time.perf_counter()
    obstacles = scene if obstacles is None else obstacles
    phase = _phase(layout)
    mission = MissionParameters(candidate_count=len(scene.candidate_ids), wind_speed_mps=wind_speed,
                                wind_from_deg=wind_from)
    chosen, rejected = select_viewpoints(scene, views, layout, wind_from, obstacles, uav)
    t_view = time.perf_counter()
    with _flight_wind(flight_wind_from):
        cand = TC.build(scene, uav, mission, layout=layout, geometrymodule=SG, require_safe=False,
                        obstacle_scene=obstacles)
    t_terrain = time.perf_counter()
    nb, npt = len(scene.candidate_ids), len(scene.turbine_ids)
    rep = cand.graph_audit
    missing = list(rep.get("missing_connector_nodes", []))
    bad_supports = sorted(int(i) for i in missing if i < nb)
    bad_turbines = sorted(int(i) - nb for i in missing if i >= nb)
    if bad_turbines:
        raise InstanceExcluded(f"turbine anchors without verified connector: {bad_turbines}")
    # TC.build appends a 'cost_consistency' row whenever a matrix contains inf; inf rows of
    # unavailable supports are expected, so consistency is re-checked on available nodes only.
    unsafe = [r["path_key"] for r in cand.audit if r.get("path_key") != "cost_consistency"
              and (r.get("unsafe_turbine") or r.get("unsafe_terrain_sample") or r.get("outside_dem") or r.get("error"))]
    if unsafe:
        raise InstanceExcluded(f"unsafe terrain-library paths: {unsafe[:5]}")
    if not float(cand.max_absolute_path_cost_error) <= 1e-5:
        raise InstanceExcluded(f"inconsistent path costs ({cand.max_absolute_path_cost_error})")
    bad = set(bad_supports)
    ok_nodes = np.asarray([i for i in range(nb + npt) if i not in bad])
    for name in ("energy_J", "distance_m", "time_s"):
        if not np.isfinite(getattr(cand.library, name)[np.ix_(ok_nodes, ok_nodes)]).all():
            raise InstanceExcluded(f"non-finite {name} between available nodes")
    stray = [pq for pq in rep.get("unreachable_pairs", []) if pq[0] not in bad and pq[1] not in bad]
    if stray:
        raise InstanceExcluded(f"unreachable terrain pairs between available nodes: {stray[:5]}")
    if nb - len(bad_supports) < 2:
        raise InstanceExcluded("fewer than two admissible support candidates")
    E = np.where(np.isfinite(cand.library.energy_J), cand.library.energy_J, BIG)
    D = np.where(np.isfinite(cand.library.distance_m), cand.library.distance_m, BIG)
    T = np.where(np.isfinite(cand.library.time_s), cand.library.time_s, BIG)
    ex, parents, offsets = _expanded_scene(scene, chosen)
    nt = len(ex.turbine_ids)
    access = np.asarray([c["access_m"] for items in chosen for c in items])
    local = {}
    fallbacks = repairs = 0
    flat = [(p, c) for p, items in enumerate(chosen) for c in items]
    for i in range(nt):
        for j in range(i + 1, nt):
            if parents[i] != parents[j]:
                continue
            p = parents[i]
            hub, R = _hub_radius(scene.turbine_attributes[p])
            tr = np.r_[scene.turbine_xy[p], float(scene.turbine_elevation_m[p]) + hub]
            path, att = verified_local_path(offsets[i], offsets[j], R, hub, wind_from, phase, tr, obstacles, uav, layout)
            if path is None:
                length = access[i] + access[j]; fallbacks += 1
            else:
                length = SG.path_length(path); repairs += int(att > 0)
            local[(i, j)] = local[(j, i)] = length
    pn = np.r_[np.arange(nb), nb + parents].astype(int)
    add = np.r_[np.zeros(nb), access]
    addon = add[:, None] + add[None, :]
    ne = E[np.ix_(pn, pn)] + LOCAL_J_PER_M * addon
    nd = D[np.ix_(pn, pn)] + addon
    nti = T[np.ix_(pn, pn)] + LOCAL_S_PER_M * addon
    for (i, j), length in local.items():
        ne[nb + i, nb + j] = LOCAL_J_PER_M * length
        nd[nb + i, nb + j] = length
        nti[nb + i, nb + j] = LOCAL_S_PER_M * length
    for a in (ne, nd, nti):
        np.fill_diagonal(a, 0.0)
        a[a >= BIG] = BIG
    hub_h = np.asarray([float(a["t_hh"]) for a in ex.turbine_attributes])
    lib = EnergyLibrary(energy_J=ne, distance_m=nd, time_s=nti, paths={},
                        node_ids=list(ex.candidate_ids) + list(ex.turbine_ids),
                        node_xy=np.vstack((ex.candidate_xy, ex.turbine_xy)),
                        node_elevation_m=np.concatenate((ex.candidate_elevation_m, ex.turbine_elevation_m + hub_h)),
                        wind_speed_mps=wind_speed, wind_from_deg=wind_from)
    report = {"evaluator": VERSION, "unavailable_supports": bad_supports, "viewpoints_rejected": rejected,
              "viewpoint_catalog_indices": [c["catalog_index"] for items in chosen for c in items],
              "access_paths_repaired": int(sum(c["access_repairs"] > 0 for items in chosen for c in items)),
              "local_moves": len(local) // 2, "local_moves_repaired": repairs, "local_moves_via_anchor": fallbacks,
              "terrain_graph_cache_hit": bool(cand.graph_cache_hit),
              "grid_edges_blocked_by_turbines": int(rep.get("undirected_edges_blocked_capsules", 0)),
              "max_path_cost_error": float(cand.max_absolute_path_cost_error),
              "viewpoint_s": round(t_view - t0, 3), "terrain_library_s": round(t_terrain - t_view, 3),
              "total_library_s": round(time.perf_counter() - t0, 3)}
    return ex, lib, parents, offsets, report


def parent_obstacles(zone_scene, zone_key):
    """All turbines of the parent farm, projected into the zone's local frame (as stage 1)."""
    if "__" not in zone_key:
        return zone_scene
    parent = zone_key.split("__")[0]
    with contextlib.redirect_stdout(io.StringIO()):
        ps = load_scene(MissionParameters(candidate_count=10), data_directory=ROOT / "data" / "sites" / parent)
    xy = W._local_xy(ps.turbine_lonlat, zone_scene.reference_lon, zone_scene.reference_lat)
    return replace(zone_scene, turbine_ids=ps.turbine_ids, turbine_lonlat=ps.turbine_lonlat, turbine_xy=xy,
                   turbine_elevation_m=ps.turbine_elevation_m, turbine_attributes=ps.turbine_attributes)


def _data_dir(site_key):
    d = ROOT / "data" / "sites" / site_key
    if not d.exists() and site_key == "bear_creek":
        d = ROOT / "data"
    if not d.exists():
        raise FileNotFoundError(d)
    return d


def _mission(task_count, fleet, cand, wind_speed, wind_from, min_rate, payload):
    return MissionParameters(inspection_time_s=30.0, inspection_power_W=610.0, max_sortie_time_s=1800.0,
                             min_uavs=fleet, max_uavs=fleet, candidate_count=cand, wind_speed_mps=wind_speed,
                             wind_from_deg=wind_from, max_tasks_per_uav=task_count // fleet, unique_base_per_uav=True,
                             min_uplink_rate_Mbps=min_rate, task_data_MB=payload)


# ------------------------------------------------------------------ builders
def build_scaled_problem_v3(task_count, layout_variant=0, *, minimum_rate_Mbps=5.0, site_key="bear_creek",
                            wind_speed=5.0, wind_from=270.0, uav=None, radio=None, payload_MB=20.0,
                            flight_wind_from=None):
    import scaled_instances as SC
    fleet = SC.FLEET_BY_TASK_COUNT[task_count]
    cand = max(10, fleet + 4)
    uav = uav or UAVParameters()
    with contextlib.redirect_stdout(io.StringIO()):
        scene = load_scene(MissionParameters(candidate_count=cand, wind_speed_mps=wind_speed, wind_from_deg=wind_from),
                           data_directory=_data_dir(site_key))
    if task_count % len(scene.turbine_ids):
        raise ValueError("task_count must be a multiple of the physical turbines")
    views = task_count // len(scene.turbine_ids)
    ex, lib, parents, offsets, rep = safe_instance(scene, views, layout_variant, uav, wind_speed=wind_speed,
                                                   wind_from=wind_from, obstacles=scene,
                                                   flight_wind_from=flight_wind_from)
    t_radio = time.perf_counter()
    comm = build_communication_library(ex, radio)
    rep["radio_library_s"] = round(time.perf_counter() - t_radio, 3)
    mission = _mission(task_count, fleet, len(ex.candidate_ids), wind_speed, wind_from, minimum_rate_Mbps, payload_MB)
    problem = JointMissionProblem(ex, lib, uav, mission, unavailable_bases=rep["unavailable_supports"],
                                  communication_rate_Mbps=comm.task_rate_Mbps, base_link_available=comm.base_link_available)
    meta = {"task_count": task_count, "site_key": site_key, "physical_turbines": len(scene.turbine_ids),
            "views_per_turbine": views, "layout_variant": layout_variant, "fleet_size": fleet,
            "route_capacity": task_count // fleet, "objective_evaluation_budget": 100 * task_count,
            "support_candidates": cand, **rep}
    return ex, lib, comm, problem, meta


def build_site_problem_v3(site_key, views_per_turbine=1, layout_variant=0, *, wind_speed_mps=5.0,
                          wind_from_deg=270.0, task_data_MB=20.0, minimum_rate_Mbps=5.0):
    import site_instances as SI
    d = _data_dir(site_key)
    with contextlib.redirect_stdout(io.StringIO()):
        probe = load_scene(MissionParameters(candidate_count=10), data_directory=d)
    turbines = list(range(len(probe.turbine_ids))); dropped = []
    centroid = probe.turbine_xy.mean(axis=0)
    while SI.fleet_rule(len(turbines) * views_per_turbine) is None:
        if len(turbines) * views_per_turbine < 16:
            raise ValueError("too few tasks for >= 2 UAVs at 8-16 tasks each; use more views per turbine")
        far = max(turbines, key=lambda i: float(np.linalg.norm(probe.turbine_xy[i] - centroid)))
        turbines.remove(far); dropped.append(probe.turbine_ids[far])
    n = len(turbines) * views_per_turbine
    k = SI.fleet_rule(n)
    cand = max(10, k + 4)
    with contextlib.redirect_stdout(io.StringIO()):
        scene = load_scene(MissionParameters(candidate_count=cand, wind_speed_mps=wind_speed_mps,
                                             wind_from_deg=wind_from_deg), data_directory=d)
    obstacles = parent_obstacles(scene, site_key)          # dropped and neighbouring turbines remain obstacles
    if dropped:
        scene = SI._drop_turbines(scene, turbines)
    uav = UAVParameters()
    ex, lib, parents, offsets, rep = safe_instance(scene, views_per_turbine, layout_variant, uav,
                                                   wind_speed=wind_speed_mps, wind_from=wind_from_deg, obstacles=obstacles)
    t_radio = time.perf_counter()
    comm = build_communication_library(ex)
    rep["radio_library_s"] = round(time.perf_counter() - t_radio, 3)
    mission = _mission(n, k, cand, wind_speed_mps, wind_from_deg, minimum_rate_Mbps, task_data_MB)
    problem = JointMissionProblem(ex, lib, uav, mission, unavailable_bases=rep["unavailable_supports"],
                                  communication_rate_Mbps=comm.task_rate_Mbps, base_link_available=comm.base_link_available)
    meta = {"site_key": site_key, "physical_turbines": len(turbines), "dropped_turbines": dropped,
            "views_per_turbine": views_per_turbine, "task_count": n, "fleet_size": k, "route_capacity": n // k,
            "support_candidates": cand, "layout_variant": layout_variant, "objective_evaluation_budget": 100 * n,
            "terrain_library_from_cache": False, "obstacle_turbines": len(obstacles.turbine_ids),
            "dem_shape": list(scene.dem_z.shape), **rep}
    return problem, meta


def build_variant_problem_v3(task_count, layout_variant=0, site_key="locust_ridge", *, wind_speed=5.0, wind_from=270.0,
                             uav_overrides=None, radio_overrides=None, payload_MB=20.0, min_rate=5.0):
    uav = dataclasses.replace(UAVParameters(), **(uav_overrides or {}))
    radio = dataclasses.replace(RadioParameters(), **(radio_overrides or {}))
    return build_scaled_problem_v3(task_count, layout_variant, minimum_rate_Mbps=min_rate, site_key=site_key,
                                   wind_speed=wind_speed, wind_from=wind_from, uav=uav, radio=radio,
                                   payload_MB=payload_MB)[3]


# Events of S4.  The first six are those of the authoritative run; the last two (S4b) probe the
# limits of replanning and were added for R4-13 before any v3 run.
EVENTS_V3 = ["Nominal", "RF Shadow", "Two-Base Outage", "Data Surge", "Combined Disturbance", "Recovery",
             "Three-Base Outage", "Severe Combined"]


def event_problem_v3(event: str):
    scene, library, comm, nominal, meta = build_scaled_problem_v3(104, 2, site_key="locust_ridge")
    mission = nominal.mission
    rates = comm.task_rate_Mbps.copy()
    outage: tuple[int, ...] = ()
    affected = scene.turbine_xy[:, 0] > np.median(scene.turbine_xy[:, 0])
    if event == "RF Shadow":
        rates[:, affected] *= 0.62
    elif event == "Two-Base Outage":
        outage = (1, 6)
    elif event == "Data Surge":
        mission = replace(mission, task_data_MB=80.0)
    elif event == "Combined Disturbance":
        rates[:, affected] *= 0.68; outage = (1, 6); mission = replace(mission, task_data_MB=60.0)
    elif event == "Three-Base Outage":
        outage = (1, 4, 6)
    elif event == "Severe Combined":
        rates[:, affected] *= 0.60; outage = (1, 4, 6); mission = replace(mission, task_data_MB=100.0)
    elif event not in ("Nominal", "Recovery"):
        raise ValueError(event)
    unavailable = tuple(sorted(set(outage) | set(nominal.unavailable_bases)))
    problem = JointMissionProblem(scene, library, nominal.uav, mission, unavailable_bases=unavailable,
                                  communication_rate_Mbps=rates, base_link_available=comm.base_link_available)
    return problem, {**meta, "event": event, "unavailable_bases": list(unavailable),
                     "rf_affected_tasks": int(affected.sum()) if event in ("RF Shadow", "Combined Disturbance", "Severe Combined") else 0,
                     "task_data_MB": mission.task_data_MB}


def exact_problem_v3(site_key: str, instance: int, attempt: int = 0) -> JointMissionProblem:
    """Same random draw as run_exact_small_validation.exact_problem (8 turbines, 4 supports,
    one viewpoint each), with the v3 library; all farm turbines remain obstacles."""
    rng = np.random.default_rng(33_000 + instance + 1_000 * attempt)
    mission0 = MissionParameters(candidate_count=6)
    with contextlib.redirect_stdout(io.StringIO()):
        full = load_scene(mission0, data_directory=_data_dir(site_key))
    tasks = np.sort(rng.choice(len(full.turbine_ids), size=8, replace=False))
    bases = np.sort(rng.choice(len(full.candidate_ids), size=4, replace=False))
    scene = replace(full, turbine_ids=[full.turbine_ids[i] for i in tasks], turbine_lonlat=full.turbine_lonlat[tasks],
                    turbine_xy=full.turbine_xy[tasks], turbine_elevation_m=full.turbine_elevation_m[tasks],
                    turbine_attributes=[full.turbine_attributes[i] for i in tasks],
                    candidate_ids=[full.candidate_ids[i] for i in bases], candidate_lonlat=full.candidate_lonlat[bases],
                    candidate_xy=full.candidate_xy[bases], candidate_elevation_m=full.candidate_elevation_m[bases],
                    candidate_slope_deg=full.candidate_slope_deg[bases],
                    candidate_road_id=[full.candidate_road_id[i] for i in bases])
    uav = UAVParameters()
    ex, lib, parents, offsets, rep = safe_instance(scene, 1, 0, uav, obstacles=full)
    if rep["unavailable_supports"]:
        raise InstanceExcluded(f"exact draw uses unsafe supports {rep['unavailable_supports']}")
    comm = build_communication_library(ex)
    m = MissionParameters(inspection_time_s=30.0, inspection_power_W=610.0, max_sortie_time_s=1800.0, min_uavs=2,
                          max_uavs=2, candidate_count=4, wind_speed_mps=5.0, wind_from_deg=270.0, max_tasks_per_uav=4,
                          unique_base_per_uav=True, min_uplink_rate_Mbps=0.0, task_data_MB=20.0)
    return JointMissionProblem(ex, lib, uav, m, communication_rate_Mbps=comm.task_rate_Mbps,
                               base_link_available=np.ones((4, 4), dtype=bool))


def feasible_exact_problem_v3(site_key: str, instance: int, max_attempts: int = 20):
    """As the v2 rule (redraw with the next sub-seed if the exhaustive optimum is infeasible);
    a draw excluded by rule R4 or using an unsafe support is redrawn in the same way."""
    import run_exact_small_validation as X
    for attempt in range(max_attempts):
        try:
            problem = exact_problem_v3(site_key, instance, attempt)
        except InstanceExcluded:
            continue
        state, solution, checked = X.exact_solve(problem)
        if solution.feasible:
            return problem, state, solution, checked, attempt
    raise RuntimeError(f"no feasible instance for {site_key} #{instance}")


# ------------------------------------------------------- OR-Tools child process
def run_ortools_isolated_v3(stage, spec, seed, time_limit_s, problem):
    """Copy of ortools_isolated.run_ortools_isolated that starts the v3 child script."""
    import os
    import subprocess
    from discrete_meo import DiscreteResult, canonical_state, evaluate_state
    arg = json.dumps({"stage": stage, "spec": list(spec), "seed": seed, "limit": float(time_limit_s)})
    try:
        cp = subprocess.run([sys.executable, str(HERE / "ortools_isolated_v3.py"), arg], capture_output=True, text=True,
                            timeout=max(240.0, 4.0 * time_limit_s + 120.0), cwd=str(HERE.parent), env=dict(os.environ))
    except subprocess.TimeoutExpired:
        raise RuntimeError("OR-Tools child process timed out")
    lines = [ln for ln in cp.stdout.splitlines() if ln.startswith("{")]
    if cp.returncode != 0 or not lines:
        tail = (cp.stderr or "").strip().splitlines()[-1:] or [""]
        raise RuntimeError(f"OR-Tools child process failed (exit code {cp.returncode}): {tail[0][:200]}")
    out = json.loads(lines[-1])
    state = canonical_state(out["routes"], out["bases"])
    sol = evaluate_state(problem, state)
    res = DiscreteResult(name="OR-Tools two-stage", best_state=state, best_solution=sol,
                         history=np.asarray([sol.objective]), feasible_history=np.asarray([]), evaluations=1,
                         operator_attempts=out["path"], operator_successes={}, vnd_evaluations=0)
    res.init_fallback = int(out.get("init_fallback", 0))
    return res, float(out["runtime_s"])


def install():
    """Patch the instance builders in this process (idempotent)."""
    global _INSTALLED
    import ortools_isolated
    import revision_methods
    import run_dynamic_replanning
    import run_exact_small_validation
    import scaled_instances
    import site_instances
    scaled_instances.build_scaled_problem = build_scaled_problem_v3
    site_instances.build_site_problem = build_site_problem_v3
    revision_methods.build_variant_problem = build_variant_problem_v3
    run_dynamic_replanning.build_scaled_problem = build_scaled_problem_v3
    run_dynamic_replanning.event_problem = event_problem_v3
    run_exact_small_validation.exact_problem = exact_problem_v3
    run_exact_small_validation.feasible_exact_problem = feasible_exact_problem_v3
    ortools_isolated.run_ortools_isolated = run_ortools_isolated_v3
    if "run_exact_revision" in sys.modules:
        sys.modules["run_exact_revision"].feasible_exact_problem = feasible_exact_problem_v3
    _INSTALLED = True
    return True


def installed() -> bool:
    return _INSTALLED
