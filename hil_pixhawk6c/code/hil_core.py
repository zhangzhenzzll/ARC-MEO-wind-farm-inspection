"""Route representation, twin prediction and the replanning rule (shared by export and runner).

An *active plan* is a list of items  {x, y, z (local ENU, z AMSL), kind, task, hold}
with kind in {"takeoff", "path", "view", "land"}.  `task` is the position of the task in
the original route (0-based) for kind == "view", else None.

Replanning rule (fixed in HIL_PROTOCOL.md before any run):
  decision point = the viewpoint being inspected, or the next viewpoint if in transit
  (the leg to it is committed);
  options = keep the first k of the remaining tasks in their planned order (k = all .. 0)
            and land at any admissible support s;
  predicted energy/time = used so far + twin prediction of the committed leg, the
            remaining hold, the kept legs and inspections and the leg to s, under the
            latest wind estimate;
  feasible if energy <= (1 - margin) * E_usable (E_usable after a battery event, if any) and time <= (1 - margin) * T_max;
  choose the largest k, then the smallest predicted energy.  Dropped tasks are returned
  to the dispatcher (they are not silently discarded).
"""
from __future__ import annotations

import copy
import json
import math

import numpy as np

import hil_twin as T

MARGIN = 0.05
EXEC = True      # predictions respect the autopilot vertical speed limits (HIL_PROTOCOL.md 4)


def load_route(path):
    with open(path, encoding="utf-8") as f:
        route = json.load(f)
    T.UAV.update(route["uav"]); T.MISSION.update(route["mission"])
    return route


def items_xyz(items):
    return np.asarray([[it["x"], it["y"], it["z"]] for it in items], float)


def hover_power(z_amsl):
    rho = float(T.air_density(z_amsl))
    return (T.UAV["hover_power_sea_level_W"] * np.sqrt(1.225 / rho) + T.UAV["avionics_power_W"]) / T.UAV["propulsion_efficiency"]


def transit_cost(path, wind, kappa=1.0):
    """Twin cost of a transit polyline with the online time-calibration factor kappa (amendment A2):
    executed time = kappa * predicted time; the extra time is costed at hover power."""
    path = np.asarray(path, float)
    e, d, t = T.path_cost(path, wind, exec_limits=EXEC)
    if kappa > 1.0 and len(path) > 1:
        e += (kappa - 1.0) * t * hover_power(float(path[:, 2].mean()))
    return e, d, kappa * t


def predict(items, idx_next, pos, hold_left, wind, kappa=1.0):
    """Twin energy/time from the current position `pos` through items[idx_next:] (landing included).
    hold_left: remaining inspection seconds at the current viewpoint (0 if in transit)."""
    pts = np.vstack([np.asarray(pos, float)[None, :], items_xyz(items[idx_next:])])
    e, _, t = transit_cost(pts, wind, kappa)
    holds = sum(it["hold"] for it in items[idx_next:])
    e += (holds + hold_left) * T.MISSION["inspection_power_W"]
    t += holds + hold_left
    return float(e), float(t)


def _segments_by_task(route):
    """Planned route split at viewpoints: list of item lists, segs[i] ends at viewpoint of task i."""
    items = route["items"]
    view_idx = [i for i, it in enumerate(items) if it["kind"] == "view"]
    return items, view_idx


def build_options(route, items, idx_next, pos, hold_left, wind, E_used, T_used, supports=None, margin=MARGIN,
                  e_cap=None, kappa=1.0):
    """Enumerate replanning options from the current state. Returns (options, decision_task)."""
    E_max = T.UAV["usable_energy_J"] if e_cap is None else e_cap; T_max = T.MISSION["max_sortie_time_s"]
    # committed part: up to and including the next/current viewpoint
    j = idx_next
    if hold_left > 0:                 # holding at a viewpoint: it is items[idx_next - 1]
        decision = items[idx_next - 1]["task"]
        e_c, t_c = 0.0, 0.0
        e_c += hold_left * T.MISSION["inspection_power_W"]; t_c += hold_left
    else:
        while j < len(items) and items[j]["kind"] != "view":
            j += 1
        if j == len(items):           # already on the way home: nothing to replan except the support
            decision = None
        else:
            decision = items[j]["task"]
        seg = np.vstack([np.asarray(pos, float)[None, :], items_xyz(items[idx_next:j + 1])])
        e_c, _, t_c = transit_cost(seg, wind, kappa)
        if decision is not None:
            e_c += items[j]["hold"] * T.MISSION["inspection_power_W"]; t_c += items[j]["hold"]
        j += 1
    if decision is None:
        e, t = predict(items, idx_next, pos, hold_left, wind, kappa)
        return [dict(keep=[], support=items[-1].get("support"), E=E_used + e, T=T_used + t,
                     feasible=E_used + e <= (1 - margin) * E_max and T_used + t <= (1 - margin) * T_max)], None
    # remaining tasks after the decision task, in the active plan's order
    rest = [it["task"] for it in items[j:] if it["kind"] == "view"]
    legs = route["legs"]               # legs[str(a)][str(b)] -> polyline view a -> view b (planned order only)
    home = route["to_support"]         # to_support[str(task)][str(s)] -> polyline view task -> support s (incl. landing)
    sup = supports if supports is not None else [int(s) for s in route["available_supports"]]
    options = []
    for k in range(len(rest), -1, -1):
        chain = [decision] + rest[:k]
        e, t = e_c, t_c
        ok_chain = True
        for a, b in zip(chain, chain[1:]):
            key = legs.get(str(a), {}).get(str(b))
            if key is None:
                ok_chain = False; break
            ce, _, ct = transit_cost(key, wind, kappa)
            e += ce + T.MISSION["inspection_time_s"] * T.MISSION["inspection_power_W"]
            t += ct + T.MISSION["inspection_time_s"]
        if not ok_chain:
            continue
        last = chain[-1]
        for s in sup:
            poly = home[str(last)].get(str(s))
            if poly is None:
                continue
            ce, _, ct = transit_cost(poly, wind, kappa)
            E = E_used + e + ce; Tt = T_used + t + ct
            options.append(dict(keep=rest[:k], support=s, E=E, T=Tt,
                                feasible=bool(E <= (1 - margin) * E_max and Tt <= (1 - margin) * T_max)))
    return options, decision


def choose(options):
    feas = [o for o in options if o["feasible"]]
    if not feas:
        return min(options, key=lambda o: o["E"]) if options else None
    kmax = max(len(o["keep"]) for o in feas)
    return min((o for o in feas if len(o["keep"]) == kmax), key=lambda o: o["E"])


def new_items(route, items, idx_next, pos, hold_left, option, decision):
    """Active plan after a replan: committed leg (if in transit), kept legs, leg to the chosen support."""
    out = []
    if hold_left > 0:                 # finish the interrupted inspection first
        cur = items[idx_next - 1]
        out.append(dict(x=cur["x"], y=cur["y"], z=cur["z"], kind="view", task=cur["task"], hold=float(hold_left),
                        yaw_deg=cur.get("yaw_deg", float("nan"))))
    if hold_left <= 0 and decision is not None:
        j = idx_next
        while items[j]["kind"] != "view":
            out.append(copy.deepcopy(items[j])); j += 1
        out.append(copy.deepcopy(items[j]))
    chain = [decision] + list(option["keep"])
    for a, b in zip(chain, chain[1:]):
        poly = np.asarray(route["legs"][str(a)][str(b)])
        for p in poly[1:-1]:
            out.append(dict(x=p[0], y=p[1], z=p[2], kind="path", task=None, hold=0.0))
        p = poly[-1]
        out.append(dict(x=p[0], y=p[1], z=p[2], kind="view", task=b, hold=T.MISSION["inspection_time_s"],
                        yaw_deg=route["tasks"][b]["yaw_deg"]))
    poly = np.asarray(route["to_support"][str(chain[-1])][str(option["support"])])
    for p in poly[1:-1]:
        out.append(dict(x=p[0], y=p[1], z=p[2], kind="path", task=None, hold=0.0))
    p = poly[-1]
    out.append(dict(x=p[0], y=p[1], z=p[2], kind="land", task=None, hold=0.0, support=int(option["support"])))
    return out


# ---------------------------------------------------------------- geodesy / MAVLink items
def local_to_lonlat(route, x, y):
    lat0 = route["frame"]["ref_lat"]; lon0 = route["frame"]["ref_lon"]
    lon = lon0 + x / (111_320.0 * math.cos(math.radians(lat0)))
    lat = lat0 + y / 110_540.0
    return lat, lon


def lonlat_to_local(route, lat, lon):
    lat0 = route["frame"]["ref_lat"]; lon0 = route["frame"]["ref_lon"]
    return (lon - lon0) * 111_320.0 * math.cos(math.radians(lat0)), (lat - lat0) * 110_540.0


def rel_alt(route, z_amsl):
    return z_amsl - route["home"]["z"] + route["alt_offset_m"]


def z_from_rel(route, rel):
    return rel + route["home"]["z"] - route["alt_offset_m"]


def mavlink_items(route, items, *, include_takeoff, speed=None):
    """[(seq, frame, command, current, autocontinue, p1, p2, p3, p4, x_int, y_int, z, type)] and the
    map item-index -> mission seq.  Frame 3 = MAV_FRAME_GLOBAL_RELATIVE_ALT."""
    out, seq_of = [], {}
    nan = float("nan")

    def add(frame, cmd, p1, p2, p3, p4, lat, lon, alt):
        out.append(dict(seq=len(out), frame=frame, command=cmd, current=1 if not out else 0, autocontinue=1,
                        param1=p1, param2=p2, param3=p3, param4=p4,
                        x=int(round(lat * 1e7)), y=int(round(lon * 1e7)), z=float(alt), mission_type=0))
    for i, it in enumerate(items):
        lat, lon = local_to_lonlat(route, it["x"], it["y"])
        alt = rel_alt(route, it["z"])
        if it["kind"] == "takeoff":
            if include_takeoff:
                add(3, 22, 0.0, 0.0, 0.0, nan, lat, lon, alt)          # MAV_CMD_NAV_TAKEOFF
                seq_of[i] = out[-1]["seq"]
                if speed:
                    add(2, 178, 1.0, float(speed), -1.0, 0.0, 0.0, 0.0, 0.0)   # MAV_CMD_DO_CHANGE_SPEED (ground)
            continue
        if not out and speed:
            add(2, 178, 1.0, float(speed), -1.0, 0.0, 0.0, 0.0, 0.0)
        if it["kind"] == "land":
            add(3, 21, 0.0, 0.0, 0.0, nan, lat, lon, 0.0)              # MAV_CMD_NAV_LAND
        elif it["kind"] == "view":
            add(3, 16, float(it["hold"]), 1.5, 0.0, float(it.get("yaw_deg", nan)), lat, lon, alt)
        else:
            add(3, 16, 0.0, 3.0, 0.0, nan, lat, lon, alt)              # pass-through point
        seq_of[i] = out[-1]["seq"]
    return out, seq_of
