"""Instances for new held-out sites (revision).

Tasks are the REAL turbines of a site (views_per_turbine = 1, one safe viewpoint
each) or several safe viewpoints per real turbine.  All rules below are fixed
before any run on the new sites:

* fleet size K >= 2: the divisor of N closest to N / 13 (13 tasks per UAV, as in the
  Locust Ridge N = 104 setting) within [N / 16, N / 8]; if no divisor exists, the
  turbine farthest from the farm centroid is removed until one does (reported);
* route capacity Q = N / K (equal cardinality, as in the paper);
* support candidates: max(10, K + 4) road-screened points (as in the paper);
* objective-evaluation budget: 100 N; population 30;
* nominal wind 5 m/s from 270 deg, 20 MB per task, minimum uplink 5 Mbit/s.
The cost-library construction time (terrain Dijkstra) is measured separately.
"""
from __future__ import annotations

import time
from dataclasses import replace

import numpy as np

from communication_model import build_communication_library
from scaled_instances import expand_energy_library, expand_viewpoint_scene
from windfarm_model import (ROOT, CACHE, JointMissionProblem, MissionParameters, UAVParameters,
                            build_energy_library, load_scene)

TASKS_PER_UAV = 13


def fleet_rule(n: int) -> int | None:
    divisors = [k for k in range(2, n + 1) if n % k == 0 and n / 16 <= k <= n / 8]
    if not divisors:
        return None
    return min(divisors, key=lambda k: (abs(n / k - TASKS_PER_UAV), k))


def _drop_turbines(scene, keep):
    keep = np.asarray(sorted(keep))
    return replace(scene, turbine_ids=[scene.turbine_ids[i] for i in keep], turbine_lonlat=scene.turbine_lonlat[keep],
                   turbine_xy=scene.turbine_xy[keep], turbine_elevation_m=scene.turbine_elevation_m[keep],
                   turbine_attributes=[scene.turbine_attributes[i] for i in keep])


def build_site_problem(site_key: str, views_per_turbine: int = 1, layout_variant: int = 0, *,
                       wind_speed_mps: float = 5.0, wind_from_deg: float = 270.0,
                       task_data_MB: float = 20.0, minimum_rate_Mbps: float = 5.0):
    data_directory = ROOT / "data" / "sites" / site_key
    probe = load_scene(MissionParameters(candidate_count=10), data_directory=data_directory)
    turbines = list(range(len(probe.turbine_ids)))
    dropped = []
    centroid = probe.turbine_xy.mean(axis=0)
    while fleet_rule(len(turbines) * views_per_turbine) is None:
        if len(turbines) * views_per_turbine < 16:
            raise ValueError("too few tasks for >= 2 UAVs at 8-16 tasks each; use more views per turbine")
        far = max(turbines, key=lambda i: float(np.linalg.norm(probe.turbine_xy[i] - centroid)))
        turbines.remove(far); dropped.append(probe.turbine_ids[far])
    n = len(turbines) * views_per_turbine
    k = fleet_rule(n)
    candidates = max(10, k + 4)
    mission_phys = MissionParameters(candidate_count=candidates, wind_speed_mps=wind_speed_mps, wind_from_deg=wind_from_deg)
    scene = load_scene(mission_phys, data_directory=data_directory)
    if dropped:
        scene = _drop_turbines(scene, turbines)
    uav = UAVParameters()
    tag = f"{site_key}_c{candidates}" + (f"_drop{len(dropped)}" if dropped else "")
    cache_file = CACHE / f"{tag}_energy_v2_w{wind_speed_mps:.1f}_d{wind_from_deg:.0f}_p0.npz"
    cached = cache_file.exists()
    t0 = time.perf_counter()
    physical_library = build_energy_library(scene, uav, mission_phys, wind_speed_mps=wind_speed_mps,
                                            wind_from_deg=wind_from_deg, keep_paths=False, cache_tag=tag)
    library_s = time.perf_counter() - t0
    t1 = time.perf_counter()
    expanded, parents, offsets = expand_viewpoint_scene(scene, views_per_turbine=views_per_turbine,
                                                        layout_variant=layout_variant, wind_from_deg=wind_from_deg)
    library = expand_energy_library(scene, physical_library, expanded, parents, offsets, wind_from_deg=wind_from_deg)
    communication = build_communication_library(expanded)
    expand_s = time.perf_counter() - t1
    mission = MissionParameters(inspection_time_s=30.0, inspection_power_W=610.0, max_sortie_time_s=1_800.0,
                                min_uavs=k, max_uavs=k, candidate_count=candidates, wind_speed_mps=wind_speed_mps,
                                wind_from_deg=wind_from_deg, max_tasks_per_uav=n // k, unique_base_per_uav=True,
                                min_uplink_rate_Mbps=minimum_rate_Mbps, task_data_MB=task_data_MB)
    problem = JointMissionProblem(expanded, library, uav, mission, communication_rate_Mbps=communication.task_rate_Mbps,
                                  base_link_available=communication.base_link_available)
    meta = {"site_key": site_key, "physical_turbines": len(turbines), "dropped_turbines": dropped,
            "views_per_turbine": views_per_turbine, "task_count": n, "fleet_size": k, "route_capacity": n // k,
            "support_candidates": candidates, "layout_variant": layout_variant, "objective_evaluation_budget": 100 * n,
            "terrain_library_s": round(library_s, 3), "terrain_library_from_cache": cached,
            "viewpoint_and_radio_library_s": round(expand_s, 3), "dem_shape": list(scene.dem_z.shape)}
    return problem, meta
