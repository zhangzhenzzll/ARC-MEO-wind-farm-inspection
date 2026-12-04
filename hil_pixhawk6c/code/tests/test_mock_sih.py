"""Offline test of hil_closed_loop.py without hardware.

A fake `mavsdk` package emulates the subset of MAVSDK used by the runner and a kinematic
multicopter that executes the uploaded MAVLink mission with PX4-like semantics
(takeoff, waypoints with acceptance radius and hold, land, pause/resume, in-flight upload).
Time is virtual (about 100x faster than real time).  This checks the software loop only;
it is not a substitute for the SIH runs.

    python tests/test_mock_sih.py --route route_LR156.json --scenario B
"""
from __future__ import annotations

import argparse
import asyncio
import heapq
import math
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

# ---------------------------------------------------------------- virtual clock
class VClock:
    def __init__(self):
        self.now = 1_000_000.0; self.q = []; self.n = 0

    def time(self):
        return self.now

    async def sleep(self, d):
        fut = asyncio.get_running_loop().create_future()
        self.n += 1
        heapq.heappush(self.q, (self.now + max(d, 0.0), self.n, fut))
        await fut

    async def driver(self):
        real_sleep = REAL_SLEEP
        while True:
            for _ in range(8):
                await real_sleep(0)
            if not self.q:
                continue
            wake, _, fut = heapq.heappop(self.q)
            self.now = max(self.now, wake)
            if not fut.done():
                fut.set_result(None)


REAL_SLEEP = asyncio.sleep
import hil_core as C  # noqa: E402
ROUTE = None
WP_PENALTY = 0.0      # extra seconds per pass-through waypoint (emulates PX4 corner slow-down)
CLOCK = VClock()


# ---------------------------------------------------------------- vehicle
class Vehicle:
    def __init__(self):
        self.lat0 = self.lon0 = None; self.x = self.y = self.z = 0.0   # local NE m relative to home, z rel alt
        self.v = (0.0, 0.0, 0.0); self.armed = False; self.in_air = False; self.mission = []; self.cur = 0
        self.mode = "HOLD"; self.hold_until = None; self.t = None; self.params = {}
        self.reached = False

    def ll(self):
        return C.local_to_lonlat(ROUTE, ROUTE["home"]["x"] + self.x, ROUTE["home"]["y"] + self.y)

    def target_xy(self, it):
        x, y = C.lonlat_to_local(ROUTE, it.x / 1e7, it.y / 1e7)
        return x - ROUTE["home"]["x"], y - ROUTE["home"]["y"]

    def step(self, now):
        if self.t is None:
            self.t = now
        while self.t < now:
            dt = min(0.05, now - self.t); self.t += dt
            self._step(dt)

    def _move(self, tx, ty, tz, dt, hspeed):
        dx, dy, dz = tx - self.x, ty - self.y, tz - self.z
        h = math.hypot(dx, dy)
        th = h / hspeed if h > 1e-6 else 0.0
        tv = abs(dz) / (3.0 if dz > 0 else 2.0) if abs(dz) > 1e-6 else 0.0
        tt = max(th, tv, 1e-9)
        f = min(1.0, dt / tt) if tt > 1e-9 else 1.0
        self.x += dx * f; self.y += dy * f; self.z += dz * f
        self.v = (dy * f / dt, dx * f / dt, -dz * f / dt)            # NED: north, east, down

    def _step(self, dt):
        if not self.armed:
            self.v = (0, 0, 0); return
        if self.mode != "MISSION" or self.cur >= len(self.mission):
            self.v = (0, 0, 0); return
        it = self.mission[self.cur]
        if it.command == 178:
            self.speed = it.param2; self.cur += 1; return
        if it.command == 22:
            self.in_air = True
            self._move(self.x, self.y, it.z, dt, 9.0)
            if abs(self.z - it.z) < 0.3:
                self.cur += 1
            return
        if it.command == 16:
            tx, ty = self.target_xy(it)
            if not self.reached:
                self._move(tx, ty, it.z, dt, getattr(self, "speed", 9.0))
                if math.dist((self.x, self.y, self.z), (tx, ty, it.z)) <= max(it.param2, 0.5):
                    self.reached = True; self.hold_until = self.t + it.param1 + (WP_PENALTY if it.param1 == 0 else 0.0)
            else:
                self.v = (0, 0, 0)
                if self.t >= self.hold_until:
                    self.reached = False; self.cur += 1
            return
        if it.command == 21:
            tx, ty = self.target_xy(it)
            if math.hypot(tx - self.x, ty - self.y) > 0.3:
                self._move(tx, ty, self.z, dt, getattr(self, "speed", 9.0))
            else:
                self._move(tx, ty, 0.0, dt, 9.0)
                if self.z <= 0.05:
                    self.in_air = False; self.armed = False; self.cur += 1


VEH = Vehicle()


# ---------------------------------------------------------------- fake mavsdk
def build_fake_mavsdk(route):
    global ROUTE
    ROUTE = route
    VEH.lat0, VEH.lon0 = route["home"]["lat"], route["home"]["lon"]
    VEH.params.update(SIH_LOC_LAT0=route["home"]["lat"], SIH_LOC_LON0=route["home"]["lon"])
    m = types.ModuleType("mavsdk"); mr = types.ModuleType("mavsdk.mission_raw")

    class MissionItem:
        def __init__(self, seq, frame, command, current, autocontinue, param1, param2, param3, param4, x, y, z, mt):
            self.__dict__.update(locals()); del self.__dict__["self"]
    mr.MissionItem = MissionItem

    def stream(fn, period=0.2):
        async def gen():
            while True:
                VEH.step(CLOCK.time()); yield fn(); await CLOCK.sleep(period)
        return gen

    class NS(types.SimpleNamespace):
        pass

    class System:
        def __init__(self, *a, **k):
            async def ok():
                return None

            async def connect(system_address=None):
                return None
            self.connect = connect
            self.core = NS(connection_state=stream(lambda: NS(is_connected=True)))

            async def set_param(name, v):
                VEH.params[name] = v

            async def get_param(name):
                return VEH.params.get(name, 0.0)
            self.param = NS(set_param_float=set_param, set_param_int=set_param, get_param_float=get_param)

            def pos():
                lat, lon = VEH.ll(); return NS(latitude_deg=lat, longitude_deg=lon, relative_altitude_m=VEH.z)
            self.telemetry = NS(
                position=stream(pos), velocity_ned=stream(lambda: NS(north_m_s=VEH.v[0], east_m_s=VEH.v[1], down_m_s=VEH.v[2])),
                in_air=stream(lambda: VEH.in_air), armed=stream(lambda: VEH.armed), flight_mode=stream(lambda: VEH.mode),
                landed_state=stream(lambda: "IN_AIR" if VEH.in_air else "ON_GROUND"),
                health=stream(lambda: NS(is_global_position_ok=True, is_home_position_ok=True)),
                set_rate_position=lambda r: ok(), set_rate_velocity_ned=lambda r: ok())

            async def upload(items):
                VEH.step(CLOCK.time()); await CLOCK.sleep(0.8); VEH.mission = list(items); VEH.cur = 0; VEH.reached = False

            async def clear():
                VEH.mission = []

            async def start():
                VEH.step(CLOCK.time()); VEH.mode = "MISSION"

            async def pause():
                VEH.step(CLOCK.time()); VEH.mode = "HOLD"

            async def setcur(i):
                VEH.cur = i; VEH.reached = False

            self.mission_raw = NS(upload_mission=upload, clear_mission=clear, start_mission=start, pause_mission=pause,
                                  set_current_mission_item=setcur,
                                  mission_progress=stream(lambda: NS(current=VEH.cur, total=len(VEH.mission))))

            async def arm():
                VEH.armed = True

            async def fail(*a):
                raise RuntimeError("not available in mock")
            self.action = NS(arm=arm, reboot=ok, return_to_launch=fail, hold=pause)
            self.log_files = NS(get_entries=fail)
    m.System = System; m.mission_raw = mr
    sys.modules["mavsdk"] = m; sys.modules["mavsdk.mission_raw"] = mr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--route", required=True)
    ap.add_argument("--scenario", default="B")
    ap.add_argument("--no-replan", action="store_true")
    ap.add_argument("--out", default="runs_mock")
    ap.add_argument("--wp-penalty", type=float, default=0.0)
    a = ap.parse_args()
    import hil_core as C
    route = C.load_route(a.route)
    global WP_PENALTY
    WP_PENALTY = a.wp_penalty
    build_fake_mavsdk(route)
    import hil_closed_loop as H
    H.time = types.SimpleNamespace(time=CLOCK.time)
    H.asyncio = types.SimpleNamespace(sleep=CLOCK.sleep, create_task=asyncio.create_task, run=asyncio.run)
    sys.argv = ["hil_closed_loop.py", "--route", a.route, "--scenario", a.scenario, "--run", "1",
                "--no-log-download", "--out", a.out] + (["--no-replan"] if a.no_replan else [])

    async def go():
        drv = asyncio.create_task(CLOCK.driver())
        await H.main()
        drv.cancel()
    asyncio.run(go())


if __name__ == "__main__":
    main()
