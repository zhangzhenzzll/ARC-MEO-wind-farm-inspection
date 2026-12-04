"""Real-data scene, energy-aware grid planning, and mission formulation."""

from __future__ import annotations

import csv
import heapq
import itertools
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CACHE = ROOT / "cache"


@dataclass(frozen=True)
class UAVParameters:
    mass_kg: float = 6.3
    gravity: float = 9.80665
    cruise_ground_speed_mps: float = 9.0
    battery_Wh: float = 500.0
    usable_fraction: float = 0.80
    hover_power_sea_level_W: float = 570.0
    avionics_power_W: float = 42.0
    drag_coefficient: float = 0.80
    frontal_area_m2: float = 0.18
    propulsion_efficiency: float = 0.72
    descent_recovery_ratio: float = 0.12
    minimum_power_W: float = 180.0
    terrain_clearance_m: float = 35.0

    @property
    def usable_energy_J(self) -> float:
        return self.battery_Wh * 3600.0 * self.usable_fraction


@dataclass(frozen=True)
class MissionParameters:
    inspection_time_s: float = 120.0
    inspection_power_W: float = 610.0
    max_sortie_time_s: float = 1_350.0
    min_uavs: int = 2
    max_uavs: int = 4
    candidate_count: int = 10
    wind_speed_mps: float = 5.0
    wind_from_deg: float = 270.0
    max_tasks_per_uav: int = 0
    unique_base_per_uav: bool = False
    min_uplink_rate_Mbps: float = 0.0
    task_data_MB: float = 0.0

    @property
    def inspection_energy_J(self) -> float:
        return self.inspection_time_s * self.inspection_power_W


@dataclass
class Scene:
    reference_lon: float
    reference_lat: float
    turbine_ids: list[str]
    turbine_lonlat: np.ndarray
    turbine_xy: np.ndarray
    turbine_elevation_m: np.ndarray
    turbine_attributes: list[dict]
    dem_lon: np.ndarray
    dem_lat: np.ndarray
    dem_x: np.ndarray
    dem_y: np.ndarray
    dem_z: np.ndarray
    slope_deg: np.ndarray
    roads: list[dict]
    candidate_ids: list[str]
    candidate_lonlat: np.ndarray
    candidate_xy: np.ndarray
    candidate_elevation_m: np.ndarray
    candidate_slope_deg: np.ndarray
    candidate_road_id: list[str]


@dataclass
class EnergyLibrary:
    energy_J: np.ndarray
    distance_m: np.ndarray
    time_s: np.ndarray
    paths: dict[tuple[int, int], np.ndarray]
    node_ids: list[str]
    node_xy: np.ndarray
    node_elevation_m: np.ndarray
    wind_speed_mps: float
    wind_from_deg: float


@dataclass
class MissionSolution:
    objective: float
    uav_count: int
    assignments: list[list[int]]
    bases: list[int]
    route_energy_J: np.ndarray
    flight_energy_J: np.ndarray
    inspection_energy_J: np.ndarray
    route_time_s: np.ndarray
    route_distance_m: np.ndarray
    battery_utilization: np.ndarray
    unique_bases: int
    balance_cv: float
    energy_violation_J: float
    time_violation_s: float
    capacity_violation: int
    duplicate_base_violation: int
    communication_components: int
    uplink_violation_count: int
    mean_uplink_rate_Mbps: float
    total_upload_time_s: float
    feasible: bool
    upload_overrun_s: float = 0.0          # evaluator v2: upload time beyond the dwell, summed over routes
    max_route_upload_overrun_s: float = 0.0

    @property
    def total_energy_J(self) -> float:
        return float(np.sum(self.route_energy_J))

    @property
    def makespan_s(self) -> float:
        return float(np.max(self.route_time_s, initial=0.0))


def _read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _local_xy(lonlat: np.ndarray, lon0: float, lat0: float) -> np.ndarray:
    x = (lonlat[:, 0] - lon0) * 111_320.0 * math.cos(math.radians(lat0))
    y = (lonlat[:, 1] - lat0) * 110_540.0
    return np.column_stack((x, y))


def _bilinear(
    lon: np.ndarray, lat: np.ndarray, z: np.ndarray, points: np.ndarray
) -> np.ndarray:
    x_index = np.interp(points[:, 0], lon, np.arange(len(lon)))
    y_index = np.interp(points[:, 1], lat, np.arange(len(lat)))
    x0 = np.clip(np.floor(x_index).astype(int), 0, len(lon) - 2)
    y0 = np.clip(np.floor(y_index).astype(int), 0, len(lat) - 2)
    fx, fy = x_index - x0, y_index - y0
    return (
        z[y0, x0] * (1 - fx) * (1 - fy)
        + z[y0, x0 + 1] * fx * (1 - fy)
        + z[y0 + 1, x0] * (1 - fx) * fy
        + z[y0 + 1, x0 + 1] * fx * fy
    )


def _candidate_sites(
    road_rows: list[dict],
    bbox: tuple[float, float, float, float],
    turbines_lonlat: np.ndarray,
    lon: np.ndarray,
    lat: np.ndarray,
    z: np.ndarray,
    slope: np.ndarray,
    count: int,
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    west, south, east, north = bbox
    eligible = []
    for row in road_rows:
        if row["highway"] not in {"service", "track", "unclassified", "tertiary"}:
            continue
        point = np.asarray([float(row["longitude"]), float(row["latitude"])])
        if not (west <= point[0] <= east and south <= point[1] <= north):
            continue
        elevation = float(_bilinear(lon, lat, z, point[None, :])[0])
        local_slope = float(_bilinear(lon, lat, slope, point[None, :])[0])
        # A support vehicle should be road-accessible and reasonably level.
        if local_slope <= 13.0:
            eligible.append((point, elevation, local_slope, row["road_id"]))
    if len(eligible) < count:
        raise RuntimeError("Not enough road-accessible candidate points after slope screening")

    points = np.asarray([item[0] for item in eligible])
    lon0, lat0 = turbines_lonlat.mean(axis=0)
    xy = _local_xy(points, lon0, lat0)
    turbine_xy = _local_xy(turbines_lonlat, lon0, lat0)
    distance_to_turbines = np.linalg.norm(
        xy[:, None, :] - turbine_xy[None, :, :], axis=2
    ).min(axis=1)
    valid = distance_to_turbines >= 110.0
    points, xy = points[valid], xy[valid]
    filtered = [item for item, keep in zip(eligible, valid) if keep]
    if len(points) < count:
        points = np.asarray([item[0] for item in eligible])
        xy = _local_xy(points, lon0, lat0)
        filtered = eligible

    # Start near the geometric centre, then use farthest-point sampling so the
    # candidate set spans the actual access-road network.
    centre = turbine_xy.mean(axis=0)
    selected = [int(np.argmin(np.linalg.norm(xy - centre, axis=1)))]
    while len(selected) < count:
        min_separation = np.linalg.norm(
            xy[:, None, :] - xy[np.asarray(selected)][None, :, :], axis=2
        ).min(axis=1)
        centre_penalty = 0.12 * np.linalg.norm(xy - centre, axis=1)
        score = min_separation - centre_penalty
        score[np.asarray(selected)] = -np.inf
        selected.append(int(np.argmax(score)))
    chosen = [filtered[index] for index in selected]
    return (
        np.asarray([item[0] for item in chosen]),
        np.asarray([[item[1], item[2]] for item in chosen]),
        [item[3] for item in chosen],
    )


def load_scene(
    mission: MissionParameters | None = None,
    data_directory: Path | str | None = None,
) -> Scene:
    mission = mission or MissionParameters()
    dataset = Path(data_directory) if data_directory is not None else DATA
    turbine_rows = _read_csv(dataset / "turbines_uswtdb.csv")
    turbine_lonlat = np.asarray(
        [[float(row["xlong"]), float(row["ylat"])] for row in turbine_rows]
    )
    reference_lon, reference_lat = turbine_lonlat.mean(axis=0)
    turbine_xy = _local_xy(turbine_lonlat, reference_lon, reference_lat)

    dem_lon = np.loadtxt(
        dataset / "dem_longitude.csv",
        delimiter=",",
        ndmin=1,
    )
    dem_lat = np.loadtxt(
        dataset / "dem_latitude.csv",
        delimiter=",",
        ndmin=1,
    )
    dem_z = np.loadtxt(dataset / "dem_elevation_m.csv", delimiter=",")
    dem_x = _local_xy(
        np.column_stack((dem_lon, np.full_like(dem_lon, reference_lat))),
        reference_lon,
        reference_lat,
    )[:, 0]
    dem_y = _local_xy(
        np.column_stack((np.full_like(dem_lat, reference_lon), dem_lat)),
        reference_lon,
        reference_lat,
    )[:, 1]
    dz_dy, dz_dx = np.gradient(dem_z, dem_y, dem_x)
    slope = np.degrees(np.arctan(np.hypot(dz_dx, dz_dy)))
    turbine_elevation = _bilinear(dem_lon, dem_lat, dem_z, turbine_lonlat)

    road_rows = _read_csv(dataset / "roads_osm.csv")
    bbox = (dem_lon.min(), dem_lat.min(), dem_lon.max(), dem_lat.max())
    candidate_lonlat, candidate_info, candidate_roads = _candidate_sites(
        road_rows,
        bbox,
        turbine_lonlat,
        dem_lon,
        dem_lat,
        dem_z,
        slope,
        mission.candidate_count,
    )
    candidate_xy = _local_xy(candidate_lonlat, reference_lon, reference_lat)
    candidate_ids = [f"B{index:02d}" for index in range(1, len(candidate_xy) + 1)]

    candidates = []
    for index, candidate_id in enumerate(candidate_ids):
        candidates.append(
            {
                "candidate_id": candidate_id,
                "longitude": f"{candidate_lonlat[index, 0]:.8f}",
                "latitude": f"{candidate_lonlat[index, 1]:.8f}",
                "x_m": f"{candidate_xy[index, 0]:.3f}",
                "y_m": f"{candidate_xy[index, 1]:.3f}",
                "elevation_m": f"{candidate_info[index, 0]:.3f}",
                "slope_deg": f"{candidate_info[index, 1]:.3f}",
                "road_id": candidate_roads[index],
                "derivation": "OSM road vertex + USGS DEM slope screen",
            }
        )
    # Candidate coordinates are derived artifacts, not immutable source data.
    # Write their audit copy to cache so an experiment never mutates the GIS
    # inputs shipped with the reproducibility package.
    audit_directory = CACHE / "derived_candidates" / dataset.name
    audit_directory.mkdir(parents=True, exist_ok=True)
    audit_path = audit_directory / (
        f"candidate_support_points_c{mission.candidate_count}.csv"
    )
    with audit_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(candidates[0]))
        writer.writeheader()
        writer.writerows(candidates)

    roads = []
    for row in road_rows:
        point = np.asarray([[float(row["longitude"]), float(row["latitude"])]])
        local = _local_xy(point, reference_lon, reference_lat)[0]
        item = dict(row)
        item["x_m"], item["y_m"] = float(local[0]), float(local[1])
        roads.append(item)

    return Scene(
        reference_lon=float(reference_lon),
        reference_lat=float(reference_lat),
        turbine_ids=[row["turbine_id"] for row in turbine_rows],
        turbine_lonlat=turbine_lonlat,
        turbine_xy=turbine_xy,
        turbine_elevation_m=turbine_elevation,
        turbine_attributes=turbine_rows,
        dem_lon=dem_lon,
        dem_lat=dem_lat,
        dem_x=dem_x,
        dem_y=dem_y,
        dem_z=dem_z,
        slope_deg=slope,
        roads=roads,
        candidate_ids=candidate_ids,
        candidate_lonlat=candidate_lonlat,
        candidate_xy=candidate_xy,
        candidate_elevation_m=candidate_info[:, 0],
        candidate_slope_deg=candidate_info[:, 1],
        candidate_road_id=candidate_roads,
    )


def _wind_vector(speed: float, from_deg: float) -> np.ndarray:
    # Meteorological convention: direction is where wind comes from.
    to_rad = math.radians((from_deg + 180.0) % 360.0)
    return speed * np.asarray([math.sin(to_rad), math.cos(to_rad)])


def _air_density(elevation_m: float) -> float:
    rho0, lapse, t0 = 1.225, 0.0065, 288.15
    exponent = 5.25588 - 1.0
    return rho0 * max(0.25, (1.0 - lapse * elevation_m / t0) ** exponent)


def _step_energy(
    p0: tuple[int, int],
    p1: tuple[int, int],
    scene: Scene,
    uav: UAVParameters,
    wind: np.ndarray,
) -> tuple[float, float, float]:
    r0, c0 = p0
    r1, c1 = p1
    dx = scene.dem_x[c1] - scene.dem_x[c0]
    dy = scene.dem_y[r1] - scene.dem_y[r0]
    horizontal = math.hypot(dx, dy)
    dz = scene.dem_z[r1, c1] - scene.dem_z[r0, c0]
    if horizontal <= 1e-9:
        return 0.0, 0.0, 0.0
    dt = horizontal / uav.cruise_ground_speed_mps
    ground_velocity = np.asarray([dx, dy]) / dt
    airspeed = float(np.linalg.norm(ground_velocity - wind))
    vertical_speed = dz / dt
    elevation = (
        0.5 * (scene.dem_z[r0, c0] + scene.dem_z[r1, c1])
        + uav.terrain_clearance_m
    )
    rho = _air_density(elevation)
    hover = uav.hover_power_sea_level_W * math.sqrt(1.225 / rho)
    drag = (
        0.5
        * rho
        * uav.drag_coefficient
        * uav.frontal_area_m2
        * airspeed**3
    )
    if vertical_speed >= 0.0:
        vertical = uav.mass_kg * uav.gravity * vertical_speed
    else:
        vertical = (
            uav.descent_recovery_ratio
            * uav.mass_kg
            * uav.gravity
            * vertical_speed
        )
    power = (
        hover + drag + vertical + uav.avionics_power_W
    ) / uav.propulsion_efficiency
    power = max(power, uav.minimum_power_W)
    distance_3d = math.hypot(horizontal, dz)
    return power * dt, distance_3d, dt


def _vertical_manoeuvre(
    height_change_m: float,
    ground_elevation_m: float,
    uav: UAVParameters,
) -> tuple[float, float, float]:
    """Energy, distance and time for a vertical endpoint manoeuvre."""
    if abs(height_change_m) <= 1e-9:
        return 0.0, 0.0, 0.0
    climb = height_change_m > 0.0
    speed = 3.0 if climb else 2.0
    vertical_speed = speed if climb else -speed
    dt = abs(height_change_m) / speed
    rho = _air_density(ground_elevation_m + 0.5 * abs(height_change_m))
    hover = uav.hover_power_sea_level_W * math.sqrt(1.225 / rho)
    if climb:
        vertical = uav.mass_kg * uav.gravity * vertical_speed
    else:
        vertical = (
            uav.descent_recovery_ratio
            * uav.mass_kg
            * uav.gravity
            * vertical_speed
        )
    power = max(
        (hover + vertical + uav.avionics_power_W) / uav.propulsion_efficiency,
        uav.minimum_power_W,
    )
    return power * dt, abs(height_change_m), dt


def _grid_index(scene: Scene, xy: np.ndarray) -> tuple[int, int]:
    col = int(np.argmin(np.abs(scene.dem_x - xy[0])))
    row = int(np.argmin(np.abs(scene.dem_y - xy[1])))
    return row, col


def _dijkstra_from(
    scene: Scene,
    start: tuple[int, int],
    targets: list[tuple[int, int]],
    uav: UAVParameters,
    wind: np.ndarray,
    keep_paths: bool,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[int, np.ndarray]]:
    rows, cols = scene.dem_z.shape
    count = rows * cols
    start_flat = start[0] * cols + start[1]
    target_lookup: dict[int, list[int]] = {}
    for index, (row, col) in enumerate(targets):
        target_lookup.setdefault(row * cols + col, []).append(index)
    remaining = set(target_lookup)

    energy = np.full(count, np.inf)
    distance = np.full(count, np.inf)
    elapsed = np.full(count, np.inf)
    predecessor = np.full(count, -1, dtype=np.int32)
    energy[start_flat] = distance[start_flat] = elapsed[start_flat] = 0.0
    queue = [(0.0, start_flat)]
    settled = np.zeros(count, dtype=bool)
    moves = [
        (-1, -1),
        (-1, 0),
        (-1, 1),
        (0, -1),
        (0, 1),
        (1, -1),
        (1, 0),
        (1, 1),
    ]

    while queue and remaining:
        current_energy, flat = heapq.heappop(queue)
        if settled[flat]:
            continue
        settled[flat] = True
        remaining.discard(flat)
        row, col = divmod(flat, cols)
        for dr, dc in moves:
            nr, nc = row + dr, col + dc
            if not (0 <= nr < rows and 0 <= nc < cols):
                continue
            neighbour = nr * cols + nc
            if settled[neighbour]:
                continue
            step_e, step_d, step_t = _step_energy(
                (row, col), (nr, nc), scene, uav, wind
            )
            trial = current_energy + step_e
            if trial < energy[neighbour]:
                energy[neighbour] = trial
                distance[neighbour] = distance[flat] + step_d
                elapsed[neighbour] = elapsed[flat] + step_t
                predecessor[neighbour] = flat
                heapq.heappush(queue, (trial, neighbour))

    target_energy = np.empty(len(targets))
    target_distance = np.empty(len(targets))
    target_time = np.empty(len(targets))
    paths: dict[int, np.ndarray] = {}
    for index, (row, col) in enumerate(targets):
        flat = row * cols + col
        target_energy[index] = energy[flat]
        target_distance[index] = distance[flat]
        target_time[index] = elapsed[flat]
        if keep_paths:
            chain = []
            cursor = flat
            while cursor >= 0:
                rr, cc = divmod(cursor, cols)
                chain.append((scene.dem_x[cc], scene.dem_y[rr], scene.dem_z[rr, cc]))
                if cursor == start_flat:
                    break
                cursor = int(predecessor[cursor])
            paths[index] = np.asarray(chain[::-1])
    return target_energy, target_distance, target_time, paths


def build_energy_library(
    scene: Scene,
    uav: UAVParameters | None = None,
    mission: MissionParameters | None = None,
    *,
    wind_speed_mps: float | None = None,
    wind_from_deg: float | None = None,
    keep_paths: bool = True,
    use_cache: bool = True,
    cache_tag: str | None = None,
) -> EnergyLibrary:
    uav = uav or UAVParameters()
    mission = mission or MissionParameters()
    speed = mission.wind_speed_mps if wind_speed_mps is None else wind_speed_mps
    direction = mission.wind_from_deg if wind_from_deg is None else wind_from_deg
    CACHE.mkdir(parents=True, exist_ok=True)
    prefix = ""
    if cache_tag:
        safe_tag = "".join(
            character
            for character in cache_tag.lower()
            if character.isalnum() or character in {"_", "-"}
        )
        prefix = f"{safe_tag}_"
    cache_name = (
        f"{prefix}energy_v2_w{speed:.1f}_d{direction:.0f}_"
        f"p{int(keep_paths)}.npz"
    )
    cache_path = CACHE / cache_name

    node_ids = scene.candidate_ids + scene.turbine_ids
    node_xy = np.vstack((scene.candidate_xy, scene.turbine_xy))
    hub_heights = np.asarray(
        [float(item["t_hh"]) for item in scene.turbine_attributes]
    )
    node_elevation = np.concatenate(
        (scene.candidate_elevation_m, scene.turbine_elevation_m + hub_heights)
    )
    if use_cache and cache_path.exists():
        payload = np.load(cache_path, allow_pickle=True)
        paths = payload["paths"].item() if keep_paths and "paths" in payload else {}
        return EnergyLibrary(
            payload["energy_J"],
            payload["distance_m"],
            payload["time_s"],
            paths,
            node_ids,
            node_xy,
            node_elevation,
            speed,
            direction,
        )

    grid_nodes = [_grid_index(scene, point) for point in node_xy]
    n = len(node_ids)
    energy = np.zeros((n, n))
    distance = np.zeros((n, n))
    elapsed = np.zeros((n, n))
    all_paths: dict[tuple[int, int], np.ndarray] = {}
    wind = _wind_vector(speed, direction)
    for source, grid_source in enumerate(grid_nodes):
        result = _dijkstra_from(
            scene, grid_source, grid_nodes, uav, wind, keep_paths
        )
        energy[source], distance[source], elapsed[source], source_paths = result
        if keep_paths:
            for target, path in source_paths.items():
                all_paths[(source, target)] = path
        print(f"  energy graph: source {source + 1:02d}/{n:02d}", flush=True)

    # Endpoint altitude correction. Dijkstra flies terrain-following at the
    # configured clearance. Bases start/end on the ground; turbine inspections
    # occur at the published 78 m hub height.
    node_offsets = np.concatenate(
        (np.zeros(len(scene.candidate_ids)), hub_heights)
    )
    ground_elevations = np.concatenate(
        (scene.candidate_elevation_m, scene.turbine_elevation_m)
    )
    for source in range(n):
        departure = uav.terrain_clearance_m - node_offsets[source]
        dep_e, dep_d, dep_t = _vertical_manoeuvre(
            departure, ground_elevations[source], uav
        )
        for target in range(n):
            if source == target:
                continue
            arrival = node_offsets[target] - uav.terrain_clearance_m
            arr_e, arr_d, arr_t = _vertical_manoeuvre(
                arrival, ground_elevations[target], uav
            )
            energy[source, target] += dep_e + arr_e
            distance[source, target] += dep_d + arr_d
            elapsed[source, target] += dep_t + arr_t
    save_items = {
        "energy_J": energy,
        "distance_m": distance,
        "time_s": elapsed,
    }
    if keep_paths:
        save_items["paths"] = np.asarray(all_paths, dtype=object)
    np.savez_compressed(cache_path, **save_items)
    return EnergyLibrary(
        energy,
        distance,
        elapsed,
        all_paths,
        node_ids,
        node_xy,
        node_elevation,
        speed,
        direction,
    )


class JointMissionProblem:
    """Random-key task/order/base/UAV-count formulation."""

    def __init__(
        self,
        scene: Scene,
        library: EnergyLibrary,
        uav: UAVParameters | None = None,
        mission: MissionParameters | None = None,
        *,
        unavailable_bases: Iterable[int] = (),
        communication_rate_Mbps: np.ndarray | None = None,
        base_link_available: np.ndarray | None = None,
    ):
        self.scene = scene
        self.library = library
        self.uav = uav or UAVParameters()
        self.mission = mission or MissionParameters()
        self.n_bases = len(scene.candidate_ids)
        self.n_tasks = len(scene.turbine_ids)
        self.dim = 1 + 2 * self.n_tasks + self.mission.max_uavs
        self.unavailable_bases = set(unavailable_bases)
        self.communication_rate_Mbps = communication_rate_Mbps
        self.base_link_available = base_link_available
        if communication_rate_Mbps is not None:
            expected = (self.n_bases, self.n_tasks)
            if communication_rate_Mbps.shape != expected:
                raise ValueError(
                    f"communication_rate_Mbps must have shape {expected}"
                )
        if base_link_available is not None:
            expected = (self.n_bases, self.n_bases)
            if base_link_available.shape != expected:
                raise ValueError(f"base_link_available must have shape {expected}")

    def _communication_components(self, bases: list[int]) -> int:
        """Number of connected components in the selected support-site graph."""
        selected = sorted(set(bases))
        if not selected or self.base_link_available is None:
            return 1
        unseen = set(selected)
        components = 0
        while unseen:
            components += 1
            frontier = [unseen.pop()]
            while frontier:
                current = frontier.pop()
                neighbours = [
                    other
                    for other in list(unseen)
                    if self.base_link_available[current, other]
                ]
                for other in neighbours:
                    unseen.remove(other)
                    frontier.append(other)
        return components

    def decode(self, x: np.ndarray) -> MissionSolution:
        x = np.clip(np.asarray(x, dtype=float), 0.0, 1.0)
        levels = self.mission.max_uavs - self.mission.min_uavs + 1
        k = self.mission.min_uavs + min(int(x[0] * levels), levels - 1)
        assign_keys = x[1 : 1 + self.n_tasks]
        order_keys = x[1 + self.n_tasks : 1 + 2 * self.n_tasks]
        base_keys = x[1 + 2 * self.n_tasks :]
        assignment = np.minimum((assign_keys * k).astype(int), k - 1)

        # Deterministic non-empty-route repair.
        for route_index in range(k):
            if np.any(assignment == route_index):
                continue
            counts = np.bincount(assignment, minlength=k)
            donor = int(np.argmax(counts))
            donor_tasks = np.flatnonzero(assignment == donor)
            moved = donor_tasks[int(np.argmax(assign_keys[donor_tasks]))]
            assignment[moved] = route_index

        routes = [
            sorted(
                np.flatnonzero(assignment == route_index).tolist(),
                key=lambda task: order_keys[task],
            )
            for route_index in range(k)
        ]
        available = [b for b in range(self.n_bases) if b not in self.unavailable_bases]
        if not available:
            raise RuntimeError("All candidate depots are unavailable")
        bases = []
        for route_index in range(k):
            raw = min(int(base_keys[route_index] * len(available)), len(available) - 1)
            bases.append(available[raw])
        duplicate_base_violation = k - len(set(bases))
        if self.mission.unique_base_per_uav and duplicate_base_violation:
            repaired = []
            available_keys = {
                base: (rank + 0.5) / len(available)
                for rank, base in enumerate(available)
            }
            for route_index in range(k):
                candidates = [base for base in available if base not in repaired]
                if not candidates:
                    candidates = available
                repaired.append(
                    min(
                        candidates,
                        key=lambda base: abs(
                            available_keys[base] - base_keys[route_index]
                        ),
                    )
                )
            bases = repaired
            duplicate_base_violation = k - len(set(bases))

        flight_energy, inspection_energy = [], []
        route_time, route_distance = [], []
        for route, base in zip(routes, bases):
            sequence = [base] + [self.n_bases + task for task in route] + [base]
            flight_energy.append(
                sum(self.library.energy_J[a, b] for a, b in zip(sequence, sequence[1:]))
            )
            route_distance.append(
                sum(self.library.distance_m[a, b] for a, b in zip(sequence, sequence[1:]))
            )
            flight_time = sum(
                self.library.time_s[a, b] for a, b in zip(sequence, sequence[1:])
            )
            route_time.append(
                flight_time + len(route) * self.mission.inspection_time_s
            )
            inspection_energy.append(
                len(route) * self.mission.inspection_energy_J
            )
        # Evaluator v2 (revision): data are uploaded while hovering at the
        # viewpoint.  Upload time beyond the inspection dwell extends the hover,
        # so it is charged to the sortie duration and to the battery at the
        # viewpoint hover/inspection power.  Each support point serves exactly
        # one UAV (unique_base_per_uav), so task uplinks never share a channel.
        overrun = np.zeros(len(routes))
        if self.communication_rate_Mbps is not None and self.mission.task_data_MB > 0:
            for index, (route, base) in enumerate(zip(routes, bases)):
                if route:
                    upload = 8.0 * self.mission.task_data_MB / np.maximum(
                        self.communication_rate_Mbps[base, np.asarray(route, dtype=int)], 1e-6
                    )
                    overrun[index] = float(np.sum(np.maximum(upload - self.mission.inspection_time_s, 0.0)))
        route_time = [t + o for t, o in zip(route_time, overrun)]
        inspection_energy = [e + o * self.mission.inspection_power_W for e, o in zip(inspection_energy, overrun)]
        flight_energy = np.asarray(flight_energy)
        inspection_energy = np.asarray(inspection_energy)
        total = flight_energy + inspection_energy
        route_time = np.asarray(route_time)
        route_distance = np.asarray(route_distance)
        energy_violation = np.maximum(total - self.uav.usable_energy_J, 0.0)
        time_violation = np.maximum(
            route_time - self.mission.max_sortie_time_s, 0.0
        )
        balance = float(np.std(total) / max(np.mean(total), 1e-9))
        battery = total / self.uav.usable_energy_J
        capacity_violation = 0
        if self.mission.max_tasks_per_uav > 0:
            capacity_violation = int(
                sum(
                    max(0, len(route) - self.mission.max_tasks_per_uav)
                    for route in routes
                )
            )
        communication_components = self._communication_components(bases)
        rates = []
        if self.communication_rate_Mbps is not None:
            for route, base in zip(routes, bases):
                rates.extend(
                    float(self.communication_rate_Mbps[base, task])
                    for task in route
                )
        rates_array = np.asarray(rates, dtype=float)
        if rates_array.size:
            uplink_violation_count = int(
                np.sum(rates_array + 1e-12 < self.mission.min_uplink_rate_Mbps)
            )
            mean_uplink_rate = float(np.mean(rates_array))
            if self.mission.task_data_MB > 0:
                total_upload_time = float(
                    np.sum(
                        8.0
                        * self.mission.task_data_MB
                        / np.maximum(rates_array, 1e-6)
                    )
                )
            else:
                total_upload_time = 0.0
        else:
            uplink_violation_count = 0
            mean_uplink_rate = 0.0
            total_upload_time = 0.0

        # Strong feasibility penalty, then lexicographic-like resource cost,
        # then normalized energy/time/load terms.
        normalized_violation = (
            energy_violation.sum() / self.uav.usable_energy_J
            + time_violation.sum() / self.mission.max_sortie_time_s
            + capacity_violation
            + duplicate_base_violation
            + max(0, communication_components - 1)
            + uplink_violation_count
        )
        objective = (
            1_000.0 * normalized_violation
            + 7.5 * k
            + 0.35 * len(set(bases))
            + total.sum() / 1e6
            + 0.55 * route_time.max(initial=0.0) / 1_800.0
            + 0.65 * balance
            + 0.08 * total_upload_time / 60.0
        )
        return MissionSolution(
            objective=float(objective),
            uav_count=k,
            assignments=routes,
            bases=bases,
            route_energy_J=total,
            flight_energy_J=flight_energy,
            inspection_energy_J=inspection_energy,
            route_time_s=route_time,
            route_distance_m=route_distance,
            battery_utilization=battery,
            unique_bases=len(set(bases)),
            balance_cv=balance,
            energy_violation_J=float(energy_violation.sum()),
            time_violation_s=float(time_violation.sum()),
            capacity_violation=capacity_violation,
            duplicate_base_violation=duplicate_base_violation,
            communication_components=communication_components,
            uplink_violation_count=uplink_violation_count,
            mean_uplink_rate_Mbps=mean_uplink_rate,
            total_upload_time_s=total_upload_time,
            upload_overrun_s=float(overrun.sum()),
            max_route_upload_overrun_s=float(overrun.max(initial=0.0)),
            feasible=bool(
                energy_violation.sum() <= 1e-6
                and time_violation.sum() <= 1e-6
                and capacity_violation == 0
                and duplicate_base_violation == 0
                and communication_components <= 1
                and uplink_violation_count == 0
            ),
        )

    def objective(self, x: np.ndarray) -> float:
        return self.decode(x).objective

    def encode(self, routes: list[list[int]], bases: list[int]) -> np.ndarray:
        """Encode an explicit mission as random keys without information loss."""
        k = len(routes)
        if not (self.mission.min_uavs <= k <= self.mission.max_uavs):
            raise ValueError("Route count outside configured UAV range")
        x = np.full(self.dim, 0.5)
        levels = self.mission.max_uavs - self.mission.min_uavs + 1
        x[0] = (k - self.mission.min_uavs + 0.2) / levels
        available = [b for b in range(self.n_bases) if b not in self.unavailable_bases]
        for route_index, route in enumerate(routes):
            for rank, task in enumerate(route):
                x[1 + task] = (route_index + 0.2) / k
                x[1 + self.n_tasks + task] = (rank + 1) / (len(route) + 1)
            available_index = available.index(bases[route_index])
            x[1 + 2 * self.n_tasks + route_index] = (
                available_index + 0.2
            ) / len(available)
        return np.clip(x, 0.0, 1.0)

    def _best_base(self, route: list[int]) -> int:
        available = [b for b in range(self.n_bases) if b not in self.unavailable_bases]
        best_base, best_energy = available[0], np.inf
        for base in available:
            sequence = [base] + [self.n_bases + task for task in route] + [base]
            energy = sum(
                self.library.energy_J[a, b]
                for a, b in zip(sequence, sequence[1:])
            )
            if energy < best_energy:
                best_base, best_energy = base, energy
        return best_base

    def _improve_order(self, route: list[int], base: int) -> list[int]:
        if len(route) <= 2:
            return route.copy()
        remaining = set(route)
        ordered = []
        current = base
        while remaining:
            task = min(
                remaining,
                key=lambda t: self.library.energy_J[current, self.n_bases + t],
            )
            ordered.append(task)
            remaining.remove(task)
            current = self.n_bases + task
        improved = ordered
        # Directed 2-opt evaluated with a compact route-only energy function.
        def route_energy(order):
            sequence = [base] + [self.n_bases + t for t in order] + [base]
            return sum(
                self.library.energy_J[a, b]
                for a, b in zip(sequence, sequence[1:])
            )

        best_energy = route_energy(improved)
        changed = True
        while changed:
            changed = False
            for i in range(len(improved) - 1):
                for j in range(i + 2, len(improved) + 1):
                    candidate = improved[:i] + improved[i:j][::-1] + improved[j:]
                    energy = route_energy(candidate)
                    if energy + 1e-6 < best_energy:
                        improved, best_energy, changed = candidate, energy, True
        return improved

    def local_improve(
        self, x: np.ndarray, max_rounds: int = 4
    ) -> tuple[np.ndarray, MissionSolution, int]:
        """Energy-guided variable-neighbourhood repair for discrete missions.

        Neighbourhoods include base replacement, directed 2-opt, task
        relocation, cross-route swap, and route merging (UAV-count reduction).
        """
        current = self.decode(x)
        routes = [route.copy() for route in current.assignments]
        bases = current.bases.copy()
        evaluations = 0

        def normalize(candidate_routes):
            candidate_bases = []
            normalized_routes = []
            for route in candidate_routes:
                base = self._best_base(route)
                normalized_routes.append(self._improve_order(route, base))
                candidate_bases.append(base)
            return normalized_routes, candidate_bases

        routes, bases = normalize(routes)
        current_x = self.encode(routes, bases)
        current = self.decode(current_x)
        evaluations += 1

        # First attempt UAV-count reduction. Alongside direct route merging,
        # enumerate small candidate-base combinations and form balanced
        # energy-nearest clusters. This prevents a poor incumbent partition
        # from blocking a feasible lower-UAV solution.
        while len(routes) > self.mission.min_uavs:
            best_merge = None
            reduced_k = len(routes) - 1
            capacity = int(math.ceil(self.n_tasks / reduced_k))
            available = [
                b for b in range(self.n_bases) if b not in self.unavailable_bases
            ]
            for base_tuple in itertools.combinations(available, reduced_k):
                round_trip = np.asarray(
                    [
                        [
                            self.library.energy_J[base, self.n_bases + task]
                            + self.library.energy_J[self.n_bases + task, base]
                            for task in range(self.n_tasks)
                        ]
                        for base in base_tuple
                    ]
                )
                # Assign high-regret tasks first, respecting balanced capacity.
                sorted_energy = np.sort(round_trip, axis=0)
                regret = (
                    sorted_energy[1] - sorted_energy[0]
                    if reduced_k > 1
                    else np.zeros(self.n_tasks)
                )
                task_order = np.argsort(-regret)
                clustered = [[] for _ in range(reduced_k)]
                for task in task_order:
                    choices = np.argsort(round_trip[:, task])
                    chosen = next(
                        (
                            int(choice)
                            for choice in choices
                            if len(clustered[int(choice)]) < capacity
                        ),
                        int(choices[0]),
                    )
                    clustered[chosen].append(int(task))
                candidate_routes, candidate_bases = normalize(clustered)
                candidate_x = self.encode(candidate_routes, candidate_bases)
                candidate_solution = self.decode(candidate_x)
                evaluations += 1
                if best_merge is None or candidate_solution.objective < best_merge[2].objective:
                    best_merge = (
                        candidate_routes,
                        candidate_bases,
                        candidate_solution,
                        candidate_x,
                    )
            for a in range(len(routes)):
                for b in range(a + 1, len(routes)):
                    merged_routes = [
                        route.copy()
                        for index, route in enumerate(routes)
                        if index not in {a, b}
                    ]
                    merged_routes.append(routes[a] + routes[b])
                    candidate_routes, candidate_bases = normalize(merged_routes)
                    candidate_x = self.encode(candidate_routes, candidate_bases)
                    candidate_solution = self.decode(candidate_x)
                    evaluations += 1
                    if best_merge is None or candidate_solution.objective < best_merge[2].objective:
                        best_merge = (
                            candidate_routes,
                            candidate_bases,
                            candidate_solution,
                            candidate_x,
                        )
            if best_merge is not None and best_merge[2].objective < current.objective:
                routes, bases, current, current_x = best_merge
            else:
                break

        for _ in range(max_rounds):
            best_move = None

            # Relocate one task to a different route.
            for a in range(len(routes)):
                if len(routes[a]) <= 1:
                    continue
                for task in routes[a]:
                    for b in range(len(routes)):
                        if a == b:
                            continue
                        trial_routes = [route.copy() for route in routes]
                        trial_routes[a].remove(task)
                        trial_routes[b].append(task)
                        candidate_routes, candidate_bases = normalize(trial_routes)
                        candidate_x = self.encode(candidate_routes, candidate_bases)
                        candidate_solution = self.decode(candidate_x)
                        evaluations += 1
                        if (
                            candidate_solution.objective + 1e-9 < current.objective
                            and (
                                best_move is None
                                or candidate_solution.objective < best_move[2].objective
                            )
                        ):
                            best_move = (
                                candidate_routes,
                                candidate_bases,
                                candidate_solution,
                                candidate_x,
                            )

            # Swap one task between two routes.
            for a in range(len(routes)):
                for b in range(a + 1, len(routes)):
                    for task_a in routes[a]:
                        for task_b in routes[b]:
                            trial_routes = [route.copy() for route in routes]
                            ia = trial_routes[a].index(task_a)
                            ib = trial_routes[b].index(task_b)
                            trial_routes[a][ia], trial_routes[b][ib] = task_b, task_a
                            candidate_routes, candidate_bases = normalize(trial_routes)
                            candidate_x = self.encode(candidate_routes, candidate_bases)
                            candidate_solution = self.decode(candidate_x)
                            evaluations += 1
                            if (
                                candidate_solution.objective + 1e-9 < current.objective
                                and (
                                    best_move is None
                                    or candidate_solution.objective
                                    < best_move[2].objective
                                )
                            ):
                                best_move = (
                                    candidate_routes,
                                    candidate_bases,
                                    candidate_solution,
                                    candidate_x,
                                )
            if best_move is None:
                break
            routes, bases, current, current_x = best_move
        return current_x, current, evaluations

    def greedy_solution(self) -> MissionSolution:
        """Construct an energy-nearest balanced solution for comparison."""
        best: MissionSolution | None = None
        for k in range(self.mission.min_uavs, self.mission.max_uavs + 1):
            # Select k well-spread bases with lowest mean turbine energy.
            mean_energy = self.library.energy_J[
                : self.n_bases, self.n_bases :
            ].mean(axis=1)
            bases = [int(np.argmin(mean_energy))]
            while len(bases) < k:
                separation = np.linalg.norm(
                    self.scene.candidate_xy[:, None, :]
                    - self.scene.candidate_xy[np.asarray(bases)][None, :, :],
                    axis=2,
                ).min(axis=1)
                score = separation - mean_energy / max(mean_energy.max(), 1.0) * 300.0
                score[np.asarray(bases)] = -np.inf
                bases.append(int(np.argmax(score)))
            routes = [[] for _ in range(k)]
            unassigned = set(range(self.n_tasks))
            while unassigned:
                for route_index in range(k):
                    if not unassigned:
                        break
                    current = (
                        bases[route_index]
                        if not routes[route_index]
                        else self.n_bases + routes[route_index][-1]
                    )
                    task = min(
                        unassigned,
                        key=lambda t: self.library.energy_J[
                            current, self.n_bases + t
                        ],
                    )
                    routes[route_index].append(task)
                    unassigned.remove(task)

            # Encode the constructed routes exactly.
            x = np.zeros(self.dim)
            levels = self.mission.max_uavs - self.mission.min_uavs + 1
            x[0] = (k - self.mission.min_uavs + 0.1) / levels
            for route_index, route in enumerate(routes):
                for rank, task in enumerate(route):
                    x[1 + task] = (route_index + 0.25) / k
                    x[1 + self.n_tasks + task] = (rank + 1) / (len(route) + 1)
                x[1 + 2 * self.n_tasks + route_index] = (
                    bases[route_index] + 0.25
                ) / self.n_bases
            solution = self.decode(x)
            if best is None or solution.objective < best.objective:
                best = solution
        assert best is not None
        return best


def solution_rows(
    solution: MissionSolution, scene: Scene
) -> tuple[list[dict], list[dict]]:
    summary_rows, task_rows = [], []
    for index, (tasks, base) in enumerate(
        zip(solution.assignments, solution.bases), start=1
    ):
        summary_rows.append(
            {
                "uav_id": f"UAV{index}",
                "base_id": scene.candidate_ids[base],
                "task_count": len(tasks),
                "task_sequence": "-".join(scene.turbine_ids[t] for t in tasks),
                "route_distance_m": solution.route_distance_m[index - 1],
                "flight_energy_kJ": solution.flight_energy_J[index - 1] / 1000.0,
                "inspection_energy_kJ": solution.inspection_energy_J[index - 1]
                / 1000.0,
                "total_energy_kJ": solution.route_energy_J[index - 1] / 1000.0,
                "route_time_min": solution.route_time_s[index - 1] / 60.0,
                "battery_utilization_pct": 100
                * solution.battery_utilization[index - 1],
            }
        )
        for sequence, task in enumerate(tasks, start=1):
            task_rows.append(
                {
                    "uav_id": f"UAV{index}",
                    "sequence": sequence,
                    "turbine_id": scene.turbine_ids[task],
                    "base_id": scene.candidate_ids[base],
                }
            )
    return summary_rows, task_rows


def write_parameters(
    path: Path, uav: UAVParameters, mission: MissionParameters
) -> None:
    path.write_text(
        json.dumps(
            {"uav": asdict(uav), "mission": asdict(mission)},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
