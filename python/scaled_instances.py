"""Multi-site real-GIS-driven inspection instances for TII scale testing.

Physical turbine anchors, terrain and roads come from the frozen site
directories. Larger instances are explicitly semi-synthetic multi-view
inspection tasks anchored to those physical turbines.
"""

from __future__ import annotations

from dataclasses import replace
import math

import numpy as np

from communication_model import CommunicationLibrary, build_communication_library
import inspection_geometry as geometry
from windfarm_model import (
    ROOT,
    EnergyLibrary,
    JointMissionProblem,
    MissionParameters,
    Scene,
    UAVParameters,
    build_energy_library,
    load_scene,
)


SUPPORTED_TASK_COUNTS = (12, 24, 48, 52, 96, 104, 144, 156, 192)
FLEET_BY_TASK_COUNT = {
    12: 4,
    24: 4,
    48: 6,
    52: 4,
    96: 8,
    104: 8,
    144: 12,
    156: 12,
    192: 16,
}
BUDGET_BY_TASK_COUNT = {
    task_count: 100 * task_count
    for task_count in SUPPORTED_TASK_COUNTS
}


def _xy_to_lonlat(scene: Scene, xy: np.ndarray) -> np.ndarray:
    lon = scene.reference_lon + xy[:, 0] / (
        111_320.0 * math.cos(math.radians(scene.reference_lat))
    )
    lat = scene.reference_lat + xy[:, 1] / 110_540.0
    return np.column_stack((lon, lat))


def expand_viewpoint_scene(
    scene: Scene,
    task_count: int | None = None,
    layout_variant: int = 0,
    *,
    views_per_turbine: int | None = None,
    wind_from_deg: float = 270.0,
) -> tuple[Scene, np.ndarray, np.ndarray]:
    """Evaluator v2: expand turbines into SAFE inspection viewpoints.

    Viewpoints come from ``inspection_geometry`` (parked inverted-Y rotor,
    standoff from the rotor plane, >= 10 m clearance to blades, nacelle and
    tower).  ``layout_variant`` sets the parked rotor azimuth (17 deg steps).
    Returns the expanded scene, parent indices and 3-D offsets relative to the
    tower top (recorded turbine position at hub height).
    """
    physical_count = len(scene.turbine_ids)
    if views_per_turbine is None:
        if task_count is None or task_count % physical_count:
            raise ValueError("task_count must be a multiple of the physical turbines")
        views_per_turbine = task_count // physical_count
    phase = 17.0 * layout_variant
    identifiers, positions, ground, attributes, parents, offsets = [], [], [], [], [], []
    for parent in range(physical_count):
        item0 = scene.turbine_attributes[parent]
        hub = float(item0["t_hh"])
        radius = 0.5 * float(item0["t_rd"])
        for view, (offset, label, clear) in enumerate(
            geometry.viewpoints(views_per_turbine, radius, hub, wind_from_deg, phase)
        ):
            item = dict(item0)
            item["t_hh"] = f"{hub + offset[2]:.3f}"
            item["physical_turbine_id"] = scene.turbine_ids[parent]
            item["viewpoint_index"] = str(view + 1)
            item["viewpoint_label"] = label
            item["clearance_m"] = f"{clear:.2f}"
            item["rotor_radius_m"] = f"{radius:.2f}"
            item["provenance"] = "safe inspection viewpoint anchored to a real USWTDB turbine (evaluator v2)"
            identifiers.append(f"{scene.turbine_ids[parent]}-V{view + 1:02d}")
            positions.append(scene.turbine_xy[parent] + offset[:2])
            ground.append(float(scene.turbine_elevation_m[parent]))
            attributes.append(item)
            parents.append(parent)
            offsets.append(offset)
    turbine_xy = np.asarray(positions)
    expanded = replace(
        scene,
        turbine_ids=identifiers,
        turbine_lonlat=_xy_to_lonlat(scene, turbine_xy),
        turbine_xy=turbine_xy,
        turbine_elevation_m=np.asarray(ground),
        turbine_attributes=attributes,
    )
    return expanded, np.asarray(parents, dtype=int), np.asarray(offsets, dtype=float)


def expand_energy_library(
    physical_scene: Scene,
    physical_library: EnergyLibrary,
    expanded_scene: Scene,
    parents: np.ndarray,
    offsets: np.ndarray,
    *,
    wind_from_deg: float = 270.0,
) -> EnergyLibrary:
    """Lift the terrain-energy graph to viewpoints with rotor-avoiding local moves.

    Same-turbine moves use the shortest path that does not cross the rotor disk.
    Moves between turbines (or bases) use the terrain path to the tower top plus
    the access path from the tower top to the viewpoint via a staging point beside
    the rotor.  Local moves are flown at 5 m/s and 720 W (prescribed).
    """
    n_bases = len(physical_scene.candidate_ids)
    n_tasks = len(expanded_scene.turbine_ids)
    n_nodes = n_bases + n_tasks
    radius = np.asarray([0.5 * float(physical_scene.turbine_attributes[p]["t_rd"]) for p in parents])
    access = np.asarray([geometry.access_length(offsets[t], radius[t], wind_from_deg) for t in range(n_tasks)])
    local_power_W, local_speed_mps = 720.0, 5.0
    parent_nodes = np.concatenate((np.arange(n_bases), n_bases + parents)).astype(int)
    access_all = np.concatenate((np.zeros(n_bases), access))
    pe, pd, pt = physical_library.energy_J, physical_library.distance_m, physical_library.time_s
    energy = np.zeros((n_nodes, n_nodes)); distance = np.zeros((n_nodes, n_nodes)); elapsed = np.zeros((n_nodes, n_nodes))
    for s_ in range(n_nodes):
        for t_ in range(n_nodes):
            if s_ == t_:
                continue
            if s_ >= n_bases and t_ >= n_bases and parents[s_ - n_bases] == parents[t_ - n_bases]:
                a, b = s_ - n_bases, t_ - n_bases
                local = geometry.safe_path_length(offsets[a], offsets[b], radius[a], wind_from_deg)
                be = bd = bt = 0.0
            else:
                local = access_all[s_] + access_all[t_]
                ps, pt_ = parent_nodes[s_], parent_nodes[t_]
                be, bd, bt = float(pe[ps, pt_]), float(pd[ps, pt_]), float(pt[ps, pt_])
            lt = local / local_speed_mps
            energy[s_, t_] = be + local_power_W * lt
            distance[s_, t_] = bd + local
            elapsed[s_, t_] = bt + lt
    hub_heights = np.asarray([float(item["t_hh"]) for item in expanded_scene.turbine_attributes])
    node_elevation = np.concatenate((expanded_scene.candidate_elevation_m, expanded_scene.turbine_elevation_m + hub_heights))
    return EnergyLibrary(
        energy_J=energy, distance_m=distance, time_s=elapsed, paths={},
        node_ids=expanded_scene.candidate_ids + expanded_scene.turbine_ids,
        node_xy=np.vstack((expanded_scene.candidate_xy, expanded_scene.turbine_xy)),
        node_elevation_m=node_elevation,
        wind_speed_mps=physical_library.wind_speed_mps,
        wind_from_deg=physical_library.wind_from_deg,
    )


def build_scaled_problem(
    task_count: int,
    layout_variant: int = 0,
    *,
    minimum_rate_Mbps: float = 5.0,
    site_key: str = "bear_creek",
) -> tuple[
    Scene,
    EnergyLibrary,
    CommunicationLibrary,
    JointMissionProblem,
    dict,
]:
    fleet = FLEET_BY_TASK_COUNT[task_count]
    candidate_count = max(10, fleet + 4)
    data_directory = ROOT / "data" / "sites" / site_key
    if not data_directory.exists():
        if site_key == "bear_creek":
            data_directory = ROOT / "data"
        else:
            raise FileNotFoundError(
                f"Unknown site {site_key!r}: {data_directory} does not exist"
            )
    uav = UAVParameters()
    physical_mission = MissionParameters(
        candidate_count=candidate_count,
        wind_speed_mps=5.0,
        wind_from_deg=270.0,
    )
    physical_scene = load_scene(
        physical_mission,
        data_directory=data_directory,
    )
    physical_library = build_energy_library(
        physical_scene,
        uav,
        physical_mission,
        wind_speed_mps=5.0,
        wind_from_deg=270.0,
        keep_paths=False,
        cache_tag=f"{site_key}_c{candidate_count}",
    )
    scene, parents, offsets = expand_viewpoint_scene(
        physical_scene,
        task_count,
        layout_variant,
    )
    library = expand_energy_library(
        physical_scene,
        physical_library,
        scene,
        parents,
        offsets,
    )
    communication = build_communication_library(scene)
    mission = MissionParameters(
        inspection_time_s=30.0,
        inspection_power_W=610.0,
        max_sortie_time_s=1_800.0,
        min_uavs=fleet,
        max_uavs=fleet,
        candidate_count=len(scene.candidate_ids),
        wind_speed_mps=5.0,
        wind_from_deg=270.0,
        max_tasks_per_uav=task_count // fleet,
        unique_base_per_uav=True,
        min_uplink_rate_Mbps=minimum_rate_Mbps,
        task_data_MB=20.0,
    )
    problem = JointMissionProblem(
        scene,
        library,
        uav,
        mission,
        communication_rate_Mbps=communication.task_rate_Mbps,
        base_link_available=communication.base_link_available,
    )
    metadata = {
        "task_count": task_count,
        "site_key": site_key,
        "physical_turbines": len(physical_scene.turbine_ids),
        "views_per_turbine": task_count // len(physical_scene.turbine_ids),
        "layout_variant": layout_variant,
        "fleet_size": fleet,
        "route_capacity": task_count // fleet,
        "objective_evaluation_budget": BUDGET_BY_TASK_COUNT[task_count],
        "task_provenance": (
            "Real USWTDB turbine anchors + deterministic semi-synthetic "
            "inspection viewpoints"
        ),
    }
    return scene, library, communication, problem, metadata
