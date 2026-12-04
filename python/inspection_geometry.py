"""Evaluator v2: safe inspection viewpoints around a parked wind turbine.

Revision response to R4-5 / R4-6.  The previous generator placed viewpoints
16-22 m from the tower axis within +-27 m of hub height, i.e. inside the swept
disk of an 87 m rotor.  Here each turbine is modelled as

* tower: vertical capsule (radius 2.5 m) at the recorded turbine coordinate;
* nacelle: horizontal capsule (radius 2.0 m) from the rotor centre 10 m downwind;
* rotor: centre ``OVERHANG`` m upwind of the tower axis, yawed into the nominal
  wind, parked in an inverted-Y position (one blade pointing down, azimuth
  180 deg + layout phase), with rotor tilt and blade cone; every blade is a
  capsule of radius 1.5 m from the hub to the tip (radius = USWTDB t_rd / 2).

Viewpoints lie STANDOFF m upwind or downwind of the rotor plane facing a blade
at 35 %, 65 % or 95 % span, plus two tower viewpoints.  Every viewpoint must keep
at least SAFE_CLEARANCE m from all turbine surfaces (checked with tilt and cone).
Moves between viewpoints and to/from a turbine never cross the rotor disk: a
segment that would cross the disk (radius R + SAFE_CLEARANCE) is replaced by a
detour around the left, right or upper rotor edge, whichever is shortest.
Coordinates are local (east, north, up) metres relative to the tower top
(recorded turbine position at hub height).  All constants are prescribed
planning assumptions, not manufacturer data.
"""
from __future__ import annotations

import math
import numpy as np

STANDOFF = 20.0          # m, minimum distance of viewpoints from the rotor plane (see standoff())
SAFE_CLEARANCE = 10.0    # m, minimum clearance to any turbine surface
OVERHANG = 4.0           # m, rotor centre upwind of tower axis
TILT_DEG = 6.0           # rotor shaft tilt
CONE_DEG = 2.0           # blade cone (towards upwind)
BLADE_RADIUS = 1.5       # m, capsule radius of a blade (max half chord)
TOWER_RADIUS = 2.5       # m
NACELLE_LENGTH = 10.0    # m
NACELLE_RADIUS = 2.0     # m
SPANS = (0.65, 0.95, 0.35)
CATALOG_SIZE = 20


def standoff(rotor_radius: float) -> float:
    """Viewpoint distance from the rotor plane; grows with blade length so that
    tilt and cone never bring a blade closer than SAFE_CLEARANCE."""
    reach = rotor_radius * math.sin(math.radians(TILT_DEG + CONE_DEG))
    return max(STANDOFF, SAFE_CLEARANCE + BLADE_RADIUS + reach + 2.0)


def frame(wind_from_deg: float):
    """Unit vectors: n = horizontal upwind direction, l = lateral, z = up."""
    th = math.radians(wind_from_deg)
    n = np.array([math.sin(th), math.cos(th), 0.0])
    z = np.array([0.0, 0.0, 1.0])
    l = np.cross(z, n)
    return n, l, z


def _blade_azimuths(phase_deg: float):
    return [math.radians(180.0 + 120.0 * k + phase_deg) for k in range(3)]


def catalog(rotor_radius: float, wind_from_deg: float, phase_deg: float):
    """Ordered list of (offset xyz, label) for the 20 candidate viewpoints.

    Order gives balanced coverage for any prefix: mid-span of each blade
    upwind, then downwind, then tips, then roots, then the tower.
    """
    n, l, z = frame(wind_from_deg)
    c = OVERHANG * n
    out = []
    for span in SPANS:
        for side, sign in (("upwind", 1.0), ("downwind", -1.0)):
            for k, psi in enumerate(_blade_azimuths(phase_deg)):
                b = math.cos(psi) * z + math.sin(psi) * l
                p = c + span * rotor_radius * b + sign * standoff(rotor_radius) * n
                out.append((p, f"blade{k + 1}-{int(span * 100)}%-{side}"))
    for label, direction in (("tower-downwind", -n), ("tower-lateral", l)):
        # height is resolved in viewpoints() from the hub height
        out.append((direction * (TOWER_RADIUS + standoff(rotor_radius)), label))
    return out


def tower_viewpoint_height(hub_height: float) -> float:
    """Tower viewpoints at 55 % of hub height above ground (offset below the hub)."""
    return -0.45 * hub_height


def _seg_point_distance(p, a, b):
    ab = b - a
    t = np.clip(np.dot(p - a, ab) / max(np.dot(ab, ab), 1e-12), 0.0, 1.0)
    return float(np.linalg.norm(p - (a + t * ab)))


def turbine_surfaces(rotor_radius, hub_height, wind_from_deg, phase_deg):
    """Capsules (a, b, radius) describing the parked turbine."""
    n, l, z = frame(wind_from_deg)
    c = OVERHANG * n
    tilt, cone = math.radians(TILT_DEG), math.radians(CONE_DEG)
    # rotor plane basis after tilt: shaft tilted up -> plane rotates about l
    n_t = math.cos(tilt) * n + math.sin(tilt) * z
    z_t = math.cos(tilt) * z - math.sin(tilt) * n
    caps = []
    for psi in _blade_azimuths(phase_deg):
        radial = math.cos(psi) * z_t + math.sin(psi) * l
        tip_dir = math.cos(cone) * radial + math.sin(cone) * n_t
        caps.append((c, c + rotor_radius * tip_dir, BLADE_RADIUS))
    caps.append((c, c - NACELLE_LENGTH * n, NACELLE_RADIUS))
    caps.append((np.array([0.0, 0.0, -hub_height]), np.array([0.0, 0.0, -2.0]), TOWER_RADIUS))
    return caps


def clearance(p, rotor_radius, hub_height, wind_from_deg, phase_deg):
    return min(_seg_point_distance(p, a, b) - r
               for a, b, r in turbine_surfaces(rotor_radius, hub_height, wind_from_deg, phase_deg))


def viewpoints(views, rotor_radius, hub_height, wind_from_deg, phase_deg):
    """First ``views`` catalogue entries with tower heights resolved; checks safety."""
    if views > CATALOG_SIZE:
        raise ValueError(f"at most {CATALOG_SIZE} safe viewpoints per turbine")
    items = catalog(rotor_radius, wind_from_deg, phase_deg)[:views]
    out = []
    for p, label in items:
        p = p.copy()
        if label.startswith("tower"):
            p[2] = tower_viewpoint_height(hub_height)
        if hub_height + p[2] < 20.0:
            raise ValueError(f"{label} is only {hub_height + p[2]:.1f} m above ground")
        cl = clearance(p, rotor_radius, hub_height, wind_from_deg, phase_deg)
        if cl < SAFE_CLEARANCE - 1e-9:
            raise ValueError(f"{label} clearance {cl:.2f} m < {SAFE_CLEARANCE} m")
        out.append((p, label, cl))
    return out


def _crosses_disk(p, q, rotor_radius, wind_from_deg):
    n, _, _ = frame(wind_from_deg)
    c = OVERHANG * n
    sp, sq = np.dot(p - c, n), np.dot(q - c, n)
    if sp * sq > 0:
        return False
    t = sp / (sp - sq) if abs(sp - sq) > 1e-12 else 0.0
    x = p + t * (q - p)
    radial = (x - c) - np.dot(x - c, n) * n
    return np.linalg.norm(radial) < rotor_radius + SAFE_CLEARANCE


def safe_path_length(p, q, rotor_radius, wind_from_deg):
    """Shortest of the direct segment (if it does not cross the rotor disk) and
    three edge detours (left, right, over the top) through the rotor plane."""
    if not _crosses_disk(p, q, rotor_radius, wind_from_deg):
        return float(np.linalg.norm(q - p))
    n, l, z = frame(wind_from_deg)
    c = OVERHANG * n
    rr = rotor_radius + SAFE_CLEARANCE
    best = math.inf
    for e in (c + rr * l, c - rr * l, c + rr * z):
        best = min(best, float(np.linalg.norm(e - p) + np.linalg.norm(q - e)))
    return best


def access_length(p, rotor_radius, wind_from_deg):
    """Length from the turbine node of the terrain graph (tower top) to viewpoint p.

    The terrain library ends at the tower top; the UAV first moves laterally to a
    staging point beside the rotor disk, then to the viewpoint without crossing
    the disk.  The shorter of the two lateral staging points is used.
    """
    n, l, _ = frame(wind_from_deg)
    c = OVERHANG * n
    rr = rotor_radius + SAFE_CLEARANCE
    best = math.inf
    for a in (c + rr * l, c - rr * l):
        best = min(best, float(np.linalg.norm(a) + safe_path_length(a, p, rotor_radius, wind_from_deg)))
    return best
