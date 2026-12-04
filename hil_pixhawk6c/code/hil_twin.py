"""Digital-twin energy/time model used by the closed-loop SIH experiment.

Pure numpy, no project imports: it re-implements, term by term, the power law of the
planner (python/windfarm_model.py::_step_energy and python/terrain_candidate.py::path_cost):

    P = max( (P_hover*sqrt(1.225/rho) + 0.5*rho*C_D*A*|v_g,xy - w|^3 + m*g*v_z*k + P_av) / eta , P_min )
    k = 1 (climb) or descent_recovery_ratio (descent);
    planned horizontal legs at the cruise ground speed, pure vertical legs at +3 / -2 m/s;
    inspection hover at the mission's inspection power for the inspection dwell.

hil_export_route.py checks that `path_cost` here equals terrain_candidate.path_cost to
machine precision on every exported polyline (the check is written into route.json).
"""
from __future__ import annotations

import math

import numpy as np

# Parameters of the paper (UAVParameters / evaluator-v3 mission); overwritten from route.json.
UAV = dict(mass_kg=6.3, gravity=9.80665, cruise_ground_speed_mps=9.0, usable_energy_J=500 * 3600 * 0.8,
           hover_power_sea_level_W=570.0, avionics_power_W=42.0, drag_coefficient=0.8, frontal_area_m2=0.18,
           propulsion_efficiency=0.72, descent_recovery_ratio=0.12, minimum_power_W=180.0)
MISSION = dict(inspection_time_s=30.0, inspection_power_W=610.0, max_sortie_time_s=1800.0)


def wind_vector(speed: float, from_deg: float) -> np.ndarray:
    """Meteorological convention (direction the wind comes FROM), local ENU (x=east, y=north)."""
    to = math.radians((from_deg + 180.0) % 360.0)
    return speed * np.array([math.sin(to), math.cos(to)])


def sih_wind_params(speed: float, from_deg: float) -> tuple[float, float]:
    """PX4 SIH uses v_apparent = v + (SIH_WIND_N, SIH_WIND_E) (sih.cpp), i.e. the parameters are the
    velocity the wind comes FROM: N = s*cos(theta), E = s*sin(theta)."""
    th = math.radians(from_deg)
    return speed * math.cos(th), speed * math.sin(th)


def air_density(z_amsl):
    z = np.asarray(z_amsl, float)
    return 1.225 * np.maximum(0.25, (1.0 - 0.0065 * z / 288.15) ** (5.25588 - 1.0))


def segment_costs(p, q, wind, uav=UAV, exec_limits=False):
    """Energy [J], length [m], time [s] of straight segments p->q (local ENU, z AMSL).
    exec_limits=False: planner convention (horizontal legs at cruise ground speed whatever the climb).
    exec_limits=True : same power law, but a segment also respects the autopilot's vertical speed
                       limits (+3 / -2 m/s, = MPC_Z_VEL_MAX_UP/DN), i.e. dt = max(h/v_xy, |dz|/v_z)."""
    p = np.asarray(p, float); q = np.asarray(q, float); d = q - p
    hor = np.linalg.norm(d[:, :2], axis=1); length = np.linalg.norm(d, axis=1)
    moving = hor > 1e-9; vertical = (~moving) & (length > 1e-12)
    dt = np.zeros(len(p))
    dt[moving] = hor[moving] / uav["cruise_ground_speed_mps"]
    dt[vertical] = np.abs(d[vertical, 2]) / np.where(d[vertical, 2] > 0, 3.0, 2.0)
    if exec_limits:
        dt = np.maximum(dt, np.abs(d[:, 2]) / np.where(d[:, 2] > 0, 3.0, 2.0))
    vz = np.divide(d[:, 2], dt, out=np.zeros(len(p)), where=dt > 0)
    rho = air_density((p[:, 2] + q[:, 2]) / 2)
    hover = uav["hover_power_sea_level_W"] * np.sqrt(1.225 / rho)
    drag = np.zeros(len(p))
    air = d[moving, :2] / dt[moving, None] - wind

    drag[moving] = 0.5 * rho[moving] * uav["drag_coefficient"] * uav["frontal_area_m2"] * np.linalg.norm(air, axis=1) ** 3
    lift = uav["mass_kg"] * uav["gravity"] * vz * np.where(vz < 0, uav["descent_recovery_ratio"], 1.0)
    power = np.maximum((hover + drag + lift + uav["avionics_power_W"]) / uav["propulsion_efficiency"],
                       uav["minimum_power_W"])
    return np.column_stack((power * dt, length, dt))


def path_cost(path, wind, uav=UAV, exec_limits=False):
    path = np.asarray(path, float)
    if len(path) < 2:
        return np.zeros(3)
    return segment_costs(path[:-1], path[1:], wind, uav, exec_limits).sum(axis=0)


def instantaneous_power(v_enu, z_amsl, wind, inspecting=False, uav=UAV, mission=MISSION):
    """Power [W] of the twin for a measured velocity (east, north, up) at altitude z AMSL."""
    if inspecting:
        return mission["inspection_power_W"]
    v = np.asarray(v_enu, float)
    rho = float(air_density(z_amsl))
    hover = uav["hover_power_sea_level_W"] * math.sqrt(1.225 / rho)
    air = float(np.linalg.norm(v[:2] - wind))
    drag = 0.5 * rho * uav["drag_coefficient"] * uav["frontal_area_m2"] * air ** 3
    vz = float(v[2])
    lift = uav["mass_kg"] * uav["gravity"] * vz * (uav["descent_recovery_ratio"] if vz < 0 else 1.0)
    return max((hover + drag + lift + uav["avionics_power_W"]) / uav["propulsion_efficiency"], uav["minimum_power_W"])


def rdp(points, tol):
    """Ramer-Douglas-Peucker in 3-D; keeps the end points."""
    pts = np.asarray(points, float)
    if len(pts) < 3:
        return pts
    keep = np.zeros(len(pts), bool); keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        a, b = pts[i], pts[j]; ab = b - a; L = np.linalg.norm(ab)
        seg = pts[i + 1:j]
        if len(seg) == 0:
            continue
        if L < 1e-9:
            dist = np.linalg.norm(seg - a, axis=1)
        else:
            t = np.clip((seg - a) @ ab / L ** 2, 0, 1)
            dist = np.linalg.norm(seg - (a + t[:, None] * ab), axis=1)
        k = int(np.argmax(dist))
        if dist[k] > tol:
            m = i + 1 + k; keep[m] = True
            stack += [(i, m), (m, j)]
    return pts[keep]


def dedupe(points, eps=1e-6):
    pts = [np.asarray(points[0], float)]
    for p in points[1:]:
        if np.linalg.norm(np.asarray(p) - pts[-1]) > eps:
            pts.append(np.asarray(p, float))
    return np.asarray(pts)
