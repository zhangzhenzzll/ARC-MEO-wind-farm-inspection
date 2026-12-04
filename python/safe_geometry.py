"""Deterministic local paths for the uploaded parked-turbine capsule model.

Coordinates are east, north and up relative to the tower at hub height.  The
five obstacle capsules, rotor tilt, blade cone and layout phase reproduce the
author's evaluator-v2 geometry.  Segment clearance is computed analytically
from segment-to-segment distances, not inferred from sampled points.

This module verifies one static turbine and a horizontal, nominal ground
plane only.  It does not certify DEM clearance, other turbines, moving blades,
aircraft dynamics, or multi-UAV separation.  Paths are feasible polylines in
a finite visibility graph; no globally shortest-path claim is made.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import heapq
import itertools
import math
from typing import Iterable

import numpy as np


SAFE_CLEARANCE = 10.0
OVERHANG = 4.0
TILT_DEG = 6.0
CONE_DEG = 2.0
BLADE_RADIUS = 1.5
TOWER_RADIUS = 2.5
NACELLE_LENGTH = 10.0
NACELLE_RADIUS = 2.0
ENVELOPE_MARGIN = 2.0
_TOL = 1e-9


class GeometryError(ValueError):
    """Invalid geometry, unsafe endpoints, or no verified local connection."""


@dataclass(frozen=True)
class Capsule:
    start: np.ndarray
    end: np.ndarray
    radius: float
    label: str


def _point(value: Iterable[float]) -> np.ndarray:
    point = np.asarray(value, dtype=float)
    if point.shape != (3,) or not np.all(np.isfinite(point)):
        raise GeometryError("a point must contain three finite coordinates")
    return point


def _key_point(value: Iterable[float]) -> tuple[float, float, float]:
    return tuple(float(x) for x in _point(value))


def _environment(R, hub, wind, phase):
    values = tuple(float(x) for x in (R, hub, wind, phase))
    if not all(math.isfinite(x) for x in values) or values[0] <= 0 or values[1] <= 2.0:
        raise GeometryError("radius must be positive and hub height must exceed 2 m")
    return values[0], values[1], values[2] % 360.0, values[3] % 360.0


def frame(wind_from_deg: float):
    """Columns n, lateral, up form an orthonormal east/north/up frame."""
    angle = math.radians(float(wind_from_deg))
    normal = np.array([math.sin(angle), math.cos(angle), 0.0])
    up = np.array([0.0, 0.0, 1.0])
    lateral = np.cross(up, normal)
    return normal, lateral, up


@lru_cache(maxsize=256)
def _capsules(R: float, hub: float, wind: float, phase: float):
    normal, lateral, up = frame(wind)
    centre = OVERHANG * normal
    tilt, cone = math.radians(TILT_DEG), math.radians(CONE_DEG)
    tilted_normal = math.cos(tilt) * normal + math.sin(tilt) * up
    tilted_up = math.cos(tilt) * up - math.sin(tilt) * normal
    capsules = []
    for blade in range(3):
        angle = math.radians(180.0 + 120.0 * blade + phase)
        radial = math.cos(angle) * tilted_up + math.sin(angle) * lateral
        direction = math.cos(cone) * radial + math.sin(cone) * tilted_normal
        capsules.append(Capsule(centre.copy(), centre + R * direction,
                                BLADE_RADIUS, f"blade_{blade + 1}"))
    capsules.append(Capsule(centre.copy(), centre - NACELLE_LENGTH * normal,
                            NACELLE_RADIUS, "nacelle"))
    capsules.append(Capsule(np.array([0.0, 0.0, -hub]),
                            np.array([0.0, 0.0, -2.0]), TOWER_RADIUS, "tower"))
    for capsule in capsules:
        capsule.start.setflags(write=False)
        capsule.end.setflags(write=False)
    return tuple(capsules)


def turbine_capsules(R, hub, wind, phase) -> tuple[Capsule, ...]:
    """Return independent copies of the actual tilted/coned obstacle capsules."""
    return tuple(Capsule(c.start.copy(), c.end.copy(), c.radius, c.label)
                 for c in _capsules(*_environment(R, hub, wind, phase)))


def segment_segment_distance(p1, q1, p2, q2) -> float:
    """Analytic minimum distance between two closed 3-D line segments.

    The unconstrained two-parameter quadratic is clamped to the segment box;
    parallel and degenerate segments are handled explicitly.  Ordinary
    floating-point rounding remains; this is not interval-arithmetic proof.
    """
    p1, q1, p2, q2 = map(_point, (p1, q1, p2, q2))
    d1, d2, relative = q1 - p1, q2 - p2, p1 - p2
    a, e = float(d1 @ d1), float(d2 @ d2)
    if a <= 1e-24 and e <= 1e-24:
        return float(np.linalg.norm(relative))
    f = float(d2 @ relative)
    if a <= 1e-24:
        s, t = 0.0, min(1.0, max(0.0, f / e))
    else:
        c = float(d1 @ relative)
        if e <= 1e-24:
            t, s = 0.0, min(1.0, max(0.0, -c / a))
        else:
            b = float(d1 @ d2)
            # The cross-product form avoids subtracting almost equal a*e and
            # b*b for nearly parallel segments, including crossing segments.
            cross = np.cross(d1, d2)
            denominator = float(cross @ cross)
            numerator = float(np.cross(d2, relative) @ cross)
            s = (min(1.0, max(0.0, numerator / denominator))
                 if denominator > 1e-30 * a * e else 0.0)
            t = (b * s + f) / e
            if t < 0.0:
                t, s = 0.0, min(1.0, max(0.0, -c / a))
            elif t > 1.0:
                t, s = 1.0, min(1.0, max(0.0, (b - c) / a))
    return float(np.linalg.norm(relative + s * d1 - t * d2))


@lru_cache(maxsize=131072)
def _edge_clearance_cached(p, q, R, hub, wind, phase):
    return min(segment_segment_distance(p, q, c.start, c.end) - c.radius
               for c in _capsules(R, hub, wind, phase))


def _edge_clearance(p, q, environment):
    a, b = _key_point(p), _key_point(q)
    if b < a:
        a, b = b, a
    return _edge_clearance_cached(a, b, *environment)


def _polyline(value):
    points = np.asarray(value, dtype=float)
    if points.ndim != 2 or points.shape[1] != 3 or len(points) == 0:
        raise GeometryError("a polyline must be a nonempty array of shape (n, 3)")
    if not np.all(np.isfinite(points)):
        raise GeometryError("polyline coordinates must be finite")
    return points


def path_length(polyline) -> float:
    points = _polyline(polyline)
    return float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum())


def min_clearance(polyline, R, hub, wind, phase) -> float:
    """Whole-polyline minimum distance to turbine surfaces, in metres."""
    points = _polyline(polyline)
    environment = _environment(R, hub, wind, phase)
    segments = zip(points, points[1:]) if len(points) > 1 else [(points[0], points[0])]
    return min(_edge_clearance(a, b, environment) for a, b in segments)


def clearance_details(polyline, R, hub, wind, phase) -> dict:
    """Identify the exact segment/capsule attaining the smallest clearance."""
    points = _polyline(polyline)
    capsules = _capsules(*_environment(R, hub, wind, phase))
    segments = list(zip(points, points[1:])) if len(points) > 1 else [(points[0], points[0])]
    records = [(segment_segment_distance(a, b, c.start, c.end) - c.radius, i, c.label)
               for i, (a, b) in enumerate(segments) for c in capsules]
    value, segment, label = min(records)
    return {"clearance_m": float(value), "segment_index": segment, "obstacle": label}


def safe_anchor(R, hub, wind, phase, *, clearance=SAFE_CLEARANCE) -> np.ndarray:
    """A phase-independent external upwind approach point at hub height.

    Its normal coordinate exceeds the worst blade orientation envelope, the
    nacelle and the tower by clearance + 2 m.  Therefore a vertical column
    through this x/y is clear of this turbine's capsules for every phase.
    A terrain path reaching that column still needs a separate audit.
    """
    R, hub, wind, phase = _environment(R, hub, wind, phase)
    clearance = float(clearance)
    if not math.isfinite(clearance) or clearance < 0:
        raise GeometryError("clearance must be a finite nonnegative number")
    projected_surface = max(
        OVERHANG + R * math.sin(math.radians(TILT_DEG + CONE_DEG)) + BLADE_RADIUS,
        OVERHANG + NACELLE_RADIUS,
        TOWER_RADIUS,
    )
    point = (projected_surface + clearance + ENVELOPE_MARGIN) * frame(wind)[0]
    if _edge_clearance(point, point, (R, hub, wind, phase)) < clearance - _TOL:
        raise GeometryError("internal error: conservative approach anchor is unsafe")
    return point


def _bounds(environment, clearance, min_agl):
    R, hub, wind, phase = environment
    basis = np.column_stack(frame(wind))
    lower, upper = np.full(3, np.inf), np.full(3, -np.inf)
    for capsule in _capsules(*environment):
        ends = np.array([capsule.start, capsule.end]) @ basis
        margin = capsule.radius + clearance + ENVELOPE_MARGIN
        lower = np.minimum(lower, ends.min(axis=0) - margin)
        upper = np.maximum(upper, ends.max(axis=0) + margin)
    lower[2] = max(lower[2], min_agl - hub)
    if upper[2] < lower[2]:
        upper[2] = lower[2] + ENVELOPE_MARGIN
    return basis, lower, upper


def _deduplicate(points):
    retained, seen = [], set()
    for point in points:
        key = tuple(round(float(x), 11) for x in point)
        if key not in seen:
            seen.add(key)
            retained.append(np.asarray(point, dtype=float))
    return retained


def _visible_graph(points, environment, clearance):
    adjacency = [[] for _ in points]
    for i, p in enumerate(points):
        for j in range(i):
            q = points[j]
            if _edge_clearance(p, q, environment) >= clearance - _TOL:
                length = float(np.linalg.norm(p - q))
                adjacency[i].append((j, length))
                adjacency[j].append((i, length))
    return tuple(tuple(sorted(neighbours)) for neighbours in adjacency)


@lru_cache(maxsize=256)
def _backbone(R, hub, wind, phase, clearance, min_agl):
    environment = (R, hub, wind, phase)
    basis, lower, upper = _bounds(environment, clearance, min_agl)
    local = [np.array(p) for p in itertools.product(*zip(lower, upper))]
    centre = (lower + upper) / 2.0
    for axis in range(3):
        for value in (lower[axis], upper[axis]):
            p = centre.copy()
            p[axis] = value
            local.append(p)
    # Mid-height side nodes avoid forcing every front/back move above the rotor.
    for axis in (0, 1):
        for value in (lower[axis], upper[axis]):
            p = np.zeros(3)
            p[axis], p[2] = value, max(0.0, min_agl - hub)
            local.append(p)
    world = [p @ basis.T for p in local]
    world.append(safe_anchor(R, hub, wind, phase, clearance=clearance))
    points = _deduplicate(world)
    points = [p for p in points if p[2] >= min_agl - hub - _TOL
              and _edge_clearance(p, p, environment) >= clearance - _TOL]
    adjacency = _visible_graph(points, environment, clearance)
    return tuple(_key_point(p) for p in points), adjacency


@lru_cache(maxsize=16384)
def _endpoint_connections(point, R, hub, wind, phase, clearance, min_agl):
    nodes, _ = _backbone(R, hub, wind, phase, clearance, min_agl)
    environment = (R, hub, wind, phase)
    p = np.asarray(point)
    return tuple((i, float(np.linalg.norm(p - q))) for i, q in enumerate(nodes)
                 if _edge_clearance(point, q, environment) >= clearance - _TOL)


def _shortest_indices(adjacency, start, target):
    distances = [math.inf] * len(adjacency)
    previous = [-1] * len(adjacency)
    distances[start] = 0.0
    queue = [(0.0, start)]
    while queue:
        distance, node = heapq.heappop(queue)
        if distance > distances[node]:
            continue
        if node == target:
            indices = []
            while node >= 0:
                indices.append(node)
                node = previous[node]
            return indices[::-1]
        for neighbour, weight in adjacency[node]:
            candidate = distance + weight
            if candidate < distances[neighbour] - 1e-12:
                distances[neighbour] = candidate
                previous[neighbour] = node
                heapq.heappush(queue, (candidate, neighbour))
    return None


def _fallback_path(p, q, environment, clearance, min_agl):
    """Add deterministic endpoint projections/rays if the small backbone fails."""
    R, hub, wind, phase = environment
    basis, lower, upper = _bounds(environment, clearance, min_agl)
    backbone, _ = _backbone(*environment, clearance, min_agl)
    candidates = [np.asarray(p), np.asarray(q)] + [np.asarray(x) for x in backbone]
    diameter = float(np.linalg.norm(upper - lower))
    for endpoint in (np.asarray(p), np.asarray(q)):
        local_endpoint = endpoint @ basis
        for axis in range(3):
            for value in (lower[axis], upper[axis]):
                node = local_endpoint.copy()
                node[axis] = value
                candidates.append(node @ basis.T)
        for direction in itertools.product((-1.0, 0.0, 1.0), repeat=3):
            vector = np.asarray(direction)
            length = float(np.linalg.norm(vector))
            if length == 0.0:
                continue
            distance = 2.0 * diameter + float(np.linalg.norm(local_endpoint))
            node = local_endpoint + distance * vector / length
            candidates.append(node @ basis.T)
    nodes = _deduplicate(candidates)
    nodes = [x for x in nodes if x[2] >= min_agl - hub - _TOL
             and _edge_clearance(x, x, environment) >= clearance - _TOL]
    # The already-validated original endpoints remain first and second.
    adjacency = _visible_graph(nodes, environment, clearance)
    indices = _shortest_indices(adjacency, 0, 1)
    if indices is None:
        raise GeometryError("no verified local connection in the deterministic visibility graph")
    return [nodes[i] for i in indices]


def _shortcut(points, environment, clearance):
    """Remove redundant bends only after checking the entire replacement segment."""
    retained, i = [points[0]], 0
    while i < len(points) - 1:
        for j in range(len(points) - 1, i, -1):
            if _edge_clearance(points[i], points[j], environment) >= clearance - _TOL:
                retained.append(points[j])
                i = j
                break
        else:
            raise GeometryError("internal error: a planned edge failed clearance verification")
    return retained


@lru_cache(maxsize=32768)
def _plan_cached(p, q, R, hub, wind, phase, clearance, min_agl):
    environment = (R, hub, wind, phase)
    for label, endpoint in (("start", p), ("end", q)):
        value = _edge_clearance(endpoint, endpoint, environment)
        if value < clearance - _TOL:
            raise GeometryError(f"{label} endpoint clearance {value:.9g} m is below {clearance:g} m")
        if endpoint[2] < min_agl - hub - _TOL:
            raise GeometryError(f"{label} endpoint is below the nominal {min_agl:g} m AGL floor")
    if p == q:
        return (p,)
    if _edge_clearance(p, q, environment) >= clearance - _TOL:
        return p, q
    nodes, immutable_adjacency = _backbone(*environment, clearance, min_agl)
    start, target = len(nodes), len(nodes) + 1
    points = [np.asarray(x) for x in nodes] + [np.asarray(p), np.asarray(q)]
    adjacency = [list(neighbours) for neighbours in immutable_adjacency] + [[], []]
    for endpoint_index, endpoint in ((start, p), (target, q)):
        for node, length in _endpoint_connections(endpoint, *environment, clearance, min_agl):
            adjacency[endpoint_index].append((node, length))
            adjacency[node].append((endpoint_index, length))
    indices = _shortest_indices(adjacency, start, target)
    result = ([points[i] for i in indices] if indices is not None
              else _fallback_path(p, q, environment, clearance, min_agl))
    result = _shortcut(result, environment, clearance)
    if min_clearance(result, *environment) < clearance - _TOL:
        raise GeometryError("internal error: returned path failed whole-segment verification")
    if min(float(x[2]) for x in result) < min_agl - hub - _TOL:
        raise GeometryError("internal error: returned path is below the nominal ground floor")
    return tuple(_key_point(x) for x in result)


def plan_path(p, q, R, hub, wind, phase, *, clearance=SAFE_CLEARANCE, min_agl=20.0) -> np.ndarray:
    """Return a deterministic, fully checked local polyline preserving p and q.

    Unsafe endpoints raise GeometryError.  Each edge is checked against every
    parked-turbine capsule.  Heights are relative to the tower's hub; min_agl
    is measured above that turbine's nominal ground elevation, not a DEM.
    The returned array is a fresh copy; cached paths cannot be mutated by callers.
    """
    environment = _environment(R, hub, wind, phase)
    clearance, min_agl = float(clearance), float(min_agl)
    if not math.isfinite(clearance) or clearance < 0 or not math.isfinite(min_agl):
        raise GeometryError("clearance must be nonnegative and height limits must be finite")
    return np.array(_plan_cached(_key_point(p), _key_point(q), *environment, clearance, min_agl),
                    dtype=float, copy=True)


def cache_info() -> dict:
    """Diagnostics for stage-1 reports; no source files or data are modified."""
    return {"capsules": _capsules.cache_info()._asdict(),
            "backbones": _backbone.cache_info()._asdict(),
            "connections": _endpoint_connections.cache_info()._asdict(),
            "paths": _plan_cached.cache_info()._asdict(),
            "edges": _edge_clearance_cached.cache_info()._asdict()}

