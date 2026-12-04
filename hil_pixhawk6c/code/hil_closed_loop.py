"""Closed-loop execution of an exported ARC-MEO route on a Pixhawk 6C running PX4 SIH.

    python hil_closed_loop.py --route route_LR156.json --connect serial://COM5:57600 --scenario N --run 1
    scenarios:  N = nominal wind (5 m/s from 270 deg)          -> no event
                W = wind event: SIH wind set to 12 m/s (worst direction) at the hold of task ceil(n/3);
                    the twin learns the new wind after the SCADA latency (10 s)
                B = battery-health event at the same point: usable energy -> 70 % of nominal
    --no-replan : monitor and log only (open loop)
    --setup     : only write the SIH/PX4 parameters for this route, then reboot the autopilot

Loop (5 Hz): telemetry -> digital-twin energy -> prediction of the remaining active plan under the
latest wind estimate -> if predicted energy > (1-margin)*E_usable or time > (1-margin)*T_max:
HOLD -> replan (hil_core.build_options/choose) -> upload new mission in flight -> resume.
Everything is written to runs/<scenario>_<run>/ (telemetry.csv, events.json, mission_*.json, ULog).
QGroundControl must be closed when MAVSDK uses the same USB port.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import time
from pathlib import Path

import numpy as np
from mavsdk import System
from mavsdk.mission_raw import MissionItem

import hil_core as C
import hil_twin as T

RATE_HZ = 5.0
# Amendment A5: re-calibrated battery event (scenario Bcal).  Most severe usable-energy factor in 0.05 steps
# (0.70 ... 0.95) for which the closed-loop rule, with the twin calibrated by the measured kappa = 1.37
# (N_02: 1.365, B_02: 1.376), predicts a feasible option at the event point (HIL_PROTOCOL.md, A5).
BCAL_CAP_FACTOR = 0.85


def params_for(route, args):
    w = route["nominal_sih_wind"]
    p_float = {
        "SIH_LOC_LAT0": route["home"]["lat"], "SIH_LOC_LON0": route["home"]["lon"], "SIH_LOC_H0": route["home"]["z"],
        "SIH_WIND_N": w["n"], "SIH_WIND_E": w["e"], "SIH_KDV": args.sih_kdv,
        "MPC_XY_CRUISE": route["uav"]["cruise_ground_speed_mps"], "MPC_XY_VEL_MAX": 12.0,
        "MPC_Z_VEL_MAX_UP": 3.0, "MPC_Z_VEL_MAX_DN": 2.0, "MPC_TKO_SPEED": 3.0,
        "MPC_Z_V_AUTO_UP": 3.0, "MPC_Z_V_AUTO_DN": 2.0,          # amendment A2: the limits used in auto/mission mode
        "EKF2_GPS_DELAY": 0.0, "MIS_DIST_1WP": 0.0, "MIS_DIST_WPS": 0.0,
    }
    p_int = {"COM_RC_IN_MODE": 4, "NAV_RCL_ACT": 0, "NAV_DLL_ACT": 0}
    return p_float, p_int


async def set_param_any(drone, name, value, log):
    """Set a parameter as float, or as int (PX4 <= 1.13 stores SIH_LOC_LAT0/LON0 as int32 in 1e-7 deg)."""
    try:
        await drone.param.set_param_float(name, float(value)); log(f"param {name} = {value}"); return True
    except Exception as e1:
        try:
            iv = int(round(value * 1e7)) if name in ("SIH_LOC_LAT0", "SIH_LOC_LON0") else int(round(value))
            await drone.param.set_param_int(name, iv); log(f"param {name} = {iv} (int)"); return True
        except Exception as e2:
            log(f"param {name} not set ({type(e1).__name__}: {e1}; {type(e2).__name__}: {e2})"); return False


async def get_param_any(drone, name):
    try:
        return await drone.param.get_param_float(name)
    except Exception:
        v = await drone.param.get_param_int(name)
        return v / 1e7 if name in ("SIH_LOC_LAT0", "SIH_LOC_LON0") else v


async def set_params(drone, route, args, log):
    pf, pi = params_for(route, args)
    for k, v in pf.items():
        await set_param_any(drone, k, v, log)        # parameters absent in this PX4 version are logged
    for k, v in pi.items():
        try:
            await drone.param.set_param_int(k, int(v)); log(f"param {k} = {v}")
        except Exception as e:
            log(f"param {k} not set ({type(e).__name__}: {e})")


def to_raw(items_dicts):
    return [MissionItem(m["seq"], m["frame"], m["command"], m["current"], m["autocontinue"], m["param1"], m["param2"],
                        m["param3"], m["param4"], m["x"], m["y"], m["z"], m["mission_type"]) for m in items_dicts]


def leg_transit_time(active, idx, pos, wind):
    """Execution-aware twin time (kappa = 1) from pos to the next viewpoint of the active plan (transit only)."""
    j = idx
    while j < len(active) and active[j]["kind"] != "view":
        j += 1
    j = min(j, len(active) - 1)
    pts = np.vstack([np.asarray(pos, float)[None, :], C.items_xyz(active[idx:j + 1])])
    return float(T.path_cost(pts, wind, exec_limits=True)[2])


class State:
    def __init__(self):
        self.lat = self.lon = None; self.rel = 0.0; self.vned = (0.0, 0.0, 0.0)
        self.in_air = False; self.armed = False; self.mode = ""; self.seq = 0; self.total = 0
        self.landed_state = ""


async def watch(drone, st: State):
    async def pos():
        async for p in drone.telemetry.position():
            st.lat, st.lon, st.rel = p.latitude_deg, p.longitude_deg, p.relative_altitude_m

    async def vel():
        async for v in drone.telemetry.velocity_ned():
            st.vned = (v.north_m_s, v.east_m_s, v.down_m_s)

    async def air():
        async for a in drone.telemetry.in_air():
            st.in_air = a

    async def arm():
        async for a in drone.telemetry.armed():
            st.armed = a

    async def mode():
        async for m in drone.telemetry.flight_mode():
            st.mode = str(m)

    async def prog():
        async for p in drone.mission_raw.mission_progress():
            st.seq, st.total = p.current, p.total

    async def landed():
        async for l in drone.telemetry.landed_state():
            st.landed_state = str(l)
    return [asyncio.create_task(f()) for f in (pos, vel, air, arm, mode, prog, landed)]


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--route", required=True)
    ap.add_argument("--connect", default="serial://COM5:57600")
    ap.add_argument("--scenario", choices=["N", "W", "B", "Bcal"], default="N")
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--no-replan", action="store_true")
    ap.add_argument("--setup", action="store_true")
    ap.add_argument("--sih-kdv", type=float, default=0.2)
    ap.add_argument("--no-log-download", action="store_true")
    ap.add_argument("--out", default="runs")
    a = ap.parse_args()
    route = C.load_route(a.route)
    tag = f"{a.scenario}{'-open' if a.no_replan else ''}_{a.run:02d}"
    out = Path(a.out) / tag
    out.mkdir(parents=True, exist_ok=True)
    events, t0 = [], time.time()
    logf = open(out / "console.log", "a", encoding="utf-8")

    def log(msg, **kw):
        t = time.time() - t0
        line = f"[{t:8.2f}] {msg}"
        print(line, flush=True); logf.write(line + "\n"); logf.flush()
        if kw:
            events.append(dict(t=t, event=msg, **kw))

    drone = System()
    log(f"connecting {a.connect}")
    await drone.connect(system_address=a.connect)
    async for s in drone.core.connection_state():
        if s.is_connected:
            break
    log("connected")
    if a.setup:
        await set_params(drone, route, a, log)
        log("parameters written; rebooting autopilot (wait ~20 s, then run without --setup)")
        try:
            await drone.action.reboot()
        except Exception as e:
            log(f"reboot command failed ({e}); power-cycle the board")
        return
    # nominal wind every run (the previous run may have left the event wind)
    w0 = route["nominal_sih_wind"]
    ok_n = await set_param_any(drone, "SIH_WIND_N", float(w0["n"]), log)
    ok_e = await set_param_any(drone, "SIH_WIND_E", float(w0["e"]), log)
    for name, v in (("MPC_Z_V_AUTO_UP", 3.0), ("MPC_Z_V_AUTO_DN", 2.0)):   # amendment A2 (also in --setup)
        await set_param_any(drone, name, v, log)
    if not (ok_n and ok_e):
        log("This PX4 version has no SIH_WIND_N/E (added after v1.13). Flash a current PX4 stable release "
            "(see README_HIL_CN.md); the wind scenarios need it.")
        return
    for name in ("SIH_LOC_LAT0", "SIH_LOC_LON0"):
        v = await get_param_any(drone, name)
        ref = route["home"]["lat" if name.endswith("LAT0") else "lon"]
        if abs(v - ref) > 1e-4:
            log(f"{name}={v} differs from route home {ref}: run with --setup first"); return
    st = State()
    tasks = await watch(drone, st)
    await drone.telemetry.set_rate_position(RATE_HZ)
    await drone.telemetry.set_rate_velocity_ned(RATE_HZ)
    log("waiting for global position / home")
    async for h in drone.telemetry.health():
        if h.is_global_position_ok and h.is_home_position_ok:
            break
    await asyncio.sleep(2.0)
    # Amendment A4: the run must start on the home support.  (The A1 reset by nudging SIH_LOC_H0 did not move the
    # vehicle reliably, run W_02.)  If the vehicle is elsewhere, stop and ask for a power cycle: SIH places the
    # vehicle at SIH_LOC_LAT0/LON0 when the autopilot boots.
    for _ in range(20):
        if st.lat is not None:
            break
        await asyncio.sleep(0.5)
    hx, hy = C.lonlat_to_local(route, st.lat, st.lon)
    dist = float(np.hypot(hx - route["home"]["x"], hy - route["home"]["y"]))
    if dist > 20.0 or st.rel > 2.0:
        log(f"ABORT: vehicle is {dist:.0f} m from the home support (rel. alt {st.rel:.1f} m). Unplug the Pixhawk USB, "
            f"wait 5 s, plug it in again, wait 30 s, then run this scenario again.", kind="abort_not_home", dist=dist)
        for tk in tasks:
            tk.cancel()
        return
    log(f"vehicle on the home support ({dist:.1f} m)", kind="home_ok", dist=dist)

    items = route["items"]
    speed = route["uav"]["cruise_ground_speed_mps"]
    mi, seq_of = C.mavlink_items(route, items, include_takeoff=True, speed=speed)
    (out / "mission_0.json").write_text(json.dumps(dict(items=items, mavlink=mi), indent=0))
    await drone.mission_raw.clear_mission()
    await drone.mission_raw.upload_mission(to_raw(mi))
    log("mission uploaded", n_items=len(mi))
    E_cap = route["uav"]["usable_energy_J"]; T_max = route["mission"]["max_sortie_time_s"]
    margin = route["margin"]
    nominal = route["nominal_wind"]
    wind_twin = T.wind_vector(nominal["speed"], nominal["from_deg"])
    ev = route["events"]; kd = ev["at_task_pos"]
    item_of_seq = {v: k for k, v in seq_of.items()}
    active = items
    # twin bookkeeping
    takeoff_done = False; landing_phase = False; finished = False
    E_used = 0.0; E_raw = 0.0; t_launch = None
    ground = np.r_[route["home"]["x"], route["home"]["y"], route["home"]["z"]]
    top = np.r_[items[0]["x"], items[0]["y"], items[0]["z"]]
    E_takeoff, _, T_takeoff = T.path_cost(np.vstack([ground, top]), wind_twin)
    arrived = {}            # task pos -> arrival time
    departed = {}
    event_fired = False; wind_update_at = None; pending_wind = None
    replans = 0; last_check = 0.0; last_replan = -1e9; hold_t0 = 0.0
    t_take = None; leg_start = None; leg_pred = None; legs = []; kappa = 1.0      # amendment A2
    hold_started_for = None
    fcsv = open(out / "telemetry.csv", "w", newline="", encoding="utf-8")
    wr = csv.writer(fcsv)
    wr.writerow(["t", "lat", "lon", "x", "y", "rel_alt", "z_real", "vn", "ve", "vd", "mode", "seq", "item", "kind",
                 "inspecting", "P_twin", "E_used", "E_raw", "wind_e", "wind_n", "E_cap", "pred_E", "pred_T", "replans", "kappa"])
    await drone.action.arm()
    log("armed")
    await drone.mission_raw.start_mission()
    t_start = time.time(); log("mission started", t_wall=t_start)
    dt = 1.0 / RATE_HZ
    pred_E = pred_T = float("nan")
    prev_tick = time.time()
    while True:
        tick = time.time()
        t = tick - t_start
        h = min(max(tick - prev_tick, 0.0), 1.0)      # measured integration step [s]
        prev_tick = tick
        if st.lat is None:
            await asyncio.sleep(dt); continue
        x, y = C.lonlat_to_local(route, st.lat, st.lon)
        z = C.z_from_rel(route, st.rel)
        pos = np.r_[x, y, z]
        vn, ve, vd = st.vned
        v_enu = np.r_[ve, vn, -vd]
        idx = item_of_seq.get(st.seq)
        if idx is None:      # DO_CHANGE_SPEED etc.: next nav item
            idx = min((k for k, s in seq_of.items() if s >= st.seq), default=len(active) - 1)
        it = active[idx]
        # inspection detection
        inspecting = False; hold_left = 0.0
        if it["kind"] == "view":
            d = np.linalg.norm(pos - np.r_[it["x"], it["y"], it["z"]])
            if d < 2.5 and np.linalg.norm(v_enu) < 1.0:
                key = (replans, idx)
                if hold_started_for != key:
                    hold_started_for = key
                    if it["task"] not in arrived:
                        arrived[it["task"]] = t
                    if leg_start is not None:
                        legs.append((t - leg_start, leg_pred)); leg_start = None
                        act_sum = sum(x[0] for x in legs); pred_sum = sum(x[1] for x in legs)
                        if pred_sum >= 30.0:
                            kappa = float(min(2.0, max(1.0, act_sum / pred_sum)))
                        log(f"leg done: executed {legs[-1][0]:.0f} s vs twin {legs[-1][1]:.0f} s; kappa = {kappa:.3f}",
                            kind="kappa", kappa=kappa, leg_exec=legs[-1][0], leg_twin=legs[-1][1])
                    log(f"arrived view task {it['task']}", task=it["task"], kind="arrive", replans=replans)
                    hold_t0 = t
                inspecting = True
                hold_left = max(0.0, it["hold"] - (t - hold_t0))
        if hold_started_for is not None and hold_started_for[1] != idx and hold_started_for[0] == replans:
            prev = active[hold_started_for[1]]
            if prev["kind"] == "view" and prev["task"] not in departed:
                departed[prev["task"]] = t
                log(f"departed view task {prev['task']}", task=prev["task"], kind="depart")
            if prev["kind"] == "view":
                leg_start = t; leg_pred = leg_transit_time(active, idx, pos, wind_twin)
            hold_started_for = (replans, -1)
        # twin energy
        P = T.instantaneous_power(v_enu, z, wind_twin, inspecting=inspecting)
        if st.armed and st.in_air:
            E_raw += P * h
            if t_launch is None:
                t_launch = t
        if not takeoff_done and st.in_air and pos[2] >= top[2] - 3.0:      # A4: altitude only
            takeoff_done = True; E_used = E_takeoff; t_take = t; log("takeoff point reached", kind="takeoff_done")
            leg_start = t; leg_pred = leg_transit_time(active, idx, pos, wind_twin)
        elif takeoff_done and not landing_phase:
            E_used += P * h
        if takeoff_done and not landing_phase and it["kind"] == "land":
            if np.linalg.norm(pos[:2] - np.r_[it["x"], it["y"]]) < 3.0 and abs(v_enu[0]) + abs(v_enu[1]) < 1.0:
                landing_phase = True
                e_land, _, t_land = T.path_cost(np.vstack([pos, np.r_[it["x"], it["y"], it["z"]]]), wind_twin)
                E_used += e_land
                log("final descent", kind="landing", E_used=E_used, t_land_planned=t_land)
        # events
        if not event_fired and a.scenario in ("W", "B", "Bcal") and kd in arrived and t - arrived[kd] >= 2.0:
            event_fired = True
            if a.scenario == "W":
                await drone.param.set_param_float("SIH_WIND_N", float(ev["wind"]["sih_wind_n"]))
                await drone.param.set_param_float("SIH_WIND_E", float(ev["wind"]["sih_wind_e"]))
                pending_wind = T.wind_vector(ev["wind"]["speed"], ev["wind"]["from_deg"])
                wind_update_at = t + ev["scada_latency_s"]
                log("wind event injected in SIH", kind="event", speed=ev["wind"]["speed"], from_deg=ev["wind"]["from_deg"])
            else:
                cf = BCAL_CAP_FACTOR if a.scenario == "Bcal" else ev["battery"]["cap_factor"]
                E_cap = cf * route["uav"]["usable_energy_J"]
                log("battery-health event (BMS): usable energy reduced", kind="event", E_cap=E_cap)
        if wind_update_at is not None and t >= wind_update_at:
            wind_twin = pending_wind; wind_update_at = None
            log("twin wind updated (SCADA)", kind="wind_update", wind=list(map(float, wind_twin)))
        # prediction and trigger (1 Hz)
        if takeoff_done and not landing_phase and t - last_check >= 1.0:
            last_check = t
            nxt = idx if not inspecting else idx + 1
            T_used = (t - t_take) + T_takeoff          # amendment A2: sortie time without the SIH altitude offset
            e_r, t_r = C.predict(active, nxt, pos, hold_left, wind_twin, kappa)
            pred_E, pred_T = E_used + e_r, T_used + t_r
            violated = pred_E > (1 - margin) * E_cap or pred_T > (1 - margin) * T_max
            if violated and not a.no_replan and replans < 3 and t - last_replan > 20.0:
                t_trig = time.time()
                log("trigger", kind="trigger", pred_E=pred_E, pred_T=pred_T, E_cap=E_cap, kappa=kappa)
                opts, decision = C.build_options(route, active, nxt, pos, hold_left, wind_twin, E_used, T_used,
                                                e_cap=E_cap, kappa=kappa)
                ch = C.choose(opts)
                t_dec = time.time()
                if decision is None:
                    # amendment A3: no viewpoint left in the active plan (final leg to the support): nothing to
                    # replan; the mission is not paused and continues (previously this raised KeyError 'None')
                    last_replan = time.time() - t_start
                    log("trigger on the final leg: no task left to drop, continuing to the support",
                        kind="trigger_final_leg", pred_E=pred_E, pred_T=pred_T)
                elif ch is None:
                    last_replan = time.time() - t_start
                    log("no replanning option; continuing the active mission", kind="no_option")
                else:
                    try:
                        new = C.new_items(route, active, nxt, pos, hold_left, ch, decision)
                        mi2, seq2 = C.mavlink_items(route, new, include_takeoff=False, speed=speed)
                        await drone.mission_raw.pause_mission()
                        replans += 1
                        (out / f"mission_{replans}.json").write_text(json.dumps(dict(items=new, mavlink=mi2, choice=ch,
                                                                                    options=opts), indent=0, default=float))
                        await drone.mission_raw.upload_mission(to_raw(mi2))
                        t_up = time.time()
                        await drone.mission_raw.set_current_mission_item(0)
                        await drone.mission_raw.start_mission()
                        t_res = time.time()
                        active, seq_of = new, seq2
                        last_replan = time.time() - t_start
                        item_of_seq = {v: k for k, v in seq_of.items()}
                        hold_started_for = None
                        log("replanned and resumed", kind="replan", keep=ch["keep"], support=ch["support"],
                            pred_E_new=ch["E"], pred_T_new=ch["T"], feasible=ch["feasible"],
                            dropped=[o for o in range(len(route["tasks"])) if o not in arrived and o not in ch["keep"]
                                     and o != decision],
                            latency_decision_s=t_dec - t_trig, latency_upload_s=t_up - t_dec,
                            latency_total_s=t_res - t_trig, n_options=len(opts))
                    except Exception as e:          # never lose the monitoring loop
                        last_replan = time.time() - t_start
                        log(f"replanning failed ({type(e).__name__}: {e}); resuming the active mission",
                            kind="replan_error")
                        try:
                            await drone.mission_raw.start_mission()
                        except Exception:
                            pass
            elif violated and a.no_replan and not any(e["event"] == "violation predicted (open loop)" for e in events):
                log("violation predicted (open loop)", kind="trigger_open", pred_E=pred_E, pred_T=pred_T, E_cap=E_cap,
                    kappa=kappa)
        wr.writerow([f"{t:.2f}", st.lat, st.lon, f"{x:.2f}", f"{y:.2f}", f"{st.rel:.2f}", f"{z:.2f}", f"{vn:.3f}",
                     f"{ve:.3f}", f"{vd:.3f}", st.mode, st.seq, idx, it["kind"], int(inspecting), f"{P:.1f}",
                     f"{E_used:.1f}", f"{E_raw:.1f}", f"{wind_twin[0]:.2f}", f"{wind_twin[1]:.2f}", f"{E_cap:.0f}",
                     f"{pred_E:.0f}", f"{pred_T:.1f}", replans, f"{kappa:.3f}"])
        if t_launch is not None and not st.armed and not st.in_air:
            finished = True
        if finished:
            break
        if t > 3600:
            log("timeout"); break
        await asyncio.sleep(max(0.0, dt - (time.time() - tick)))
    t_end = time.time() - t_start
    fcsv.close()
    landed_support = active[-1].get("support")
    summary = dict(scenario=a.scenario, run=a.run, replanning=not a.no_replan, t_mission_s=t_end,
                   E_twin_J=E_used, E_twin_raw_J=E_raw, E_cap_J=E_cap, energy_util=E_used / E_cap,
                   tasks_inspected=sorted(arrived), n_tasks=len(route["tasks"]), landed_support=landed_support,
                   replans=replans, planned=route["planned"], arrived=arrived, departed=departed,
                   alt_offset_m=route["alt_offset_m"], kappa_final=kappa, legs=legs, events=events)
    (out / "events.json").write_text(json.dumps(summary, indent=1, default=float), encoding="utf-8")
    log(f"done: {len(arrived)}/{len(route['tasks'])} tasks, twin energy {E_used / 1e3:.0f} kJ "
        f"({100 * E_used / E_cap:.1f} % of usable), {t_end:.0f} s")
    if not a.no_log_download:
        try:
            entries = await drone.log_files.get_entries()
            last = sorted(entries, key=lambda e: e.date)[-1]
            log(f"downloading ULog {last.date} ({last.size_bytes / 1e6:.1f} MB)")
            async for p in drone.log_files.download_log_file(last, str(out / "flight.ulg")):
                pass
            log("ULog saved")
        except Exception as e:
            log(f"ULog download failed ({e}); download it in QGC: Analyze Tools > Log Download")
    for tk in tasks:
        tk.cancel()


if __name__ == "__main__":
    asyncio.run(main())
