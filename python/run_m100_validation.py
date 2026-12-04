#!/usr/bin/env python3
"""M100 loader following the data set README (Rodrigues et al., Sci. Data 8, 155, 2021), then the fitting and
cross-validation of energy_model_validation.py (that registered file is not modified).

README facts used:  time [s]; payload [g]; battery_voltage [V], battery_current [A] (sign checked; power = |V I|);
velocity_x/_y/_z = ground-speed components (vertical sign is DETECTED per data set from d(position_z)/dt, since
position_z is altitude above sea level, up positive); wind_speed = airspeed measured by the on-board anemometer
[m/s]; routes A1-A3 are ground tests without take-off (excluded); H = hover; R1-R7 = full flights.
Only airborne samples (altitude more than 1 m above the take-off altitude of the flight) are used, for measured
and predicted energy alike.  Base take-off mass 3.680 kg + payload (article, Table 2).

    python python/run_m100_validation.py data/m100/flights.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import energy_model_validation as EV  # noqa: E402

BASE_MASS_KG = 3.680


def load_m100_readme(path: Path) -> pd.DataFrame:
    path = Path(path)
    f = path if path.is_file() else path / "flights.csv"
    d = pd.read_csv(f)
    need = ["flight", "time", "battery_voltage", "battery_current", "velocity_x", "velocity_y", "velocity_z",
            "position_z", "payload", "route", "wind_speed"]
    miss = [c for c in need if c not in d.columns]
    if miss:
        raise SystemExit(f"missing columns {miss}; columns are {list(d.columns)}")
    n0 = d.flight.nunique()
    d = d[~d.route.astype(str).str.upper().str.startswith("A")].copy()
    d = d.sort_values(["flight", "time"])
    # vertical sign from the altitude derivative (pooled over all flights)
    dz = d.groupby("flight").position_z.diff(); dt = d.groupby("flight").time.diff()
    rate = (dz / dt).where(dt > 0)
    ok = rate.notna() & d.velocity_z.notna()
    corr = float(np.corrcoef(rate[ok], d.velocity_z[ok])[0, 1])
    vz_up = d.velocity_z if corr > 0 else -d.velocity_z
    cur = d.battery_current
    P = (d.battery_voltage * cur).abs()
    z0 = d.groupby("flight").position_z.transform(lambda z: z.iloc[:10].median())
    airborne = (d.position_z - z0) > 1.0
    out = pd.DataFrame({"flight": d.flight, "t": d.time.astype(float), "P": P, "vx": d.velocity_x, "vy": d.velocity_y,
                        "vz": vz_up, "mass": BASE_MASS_KG + d.payload.astype(float) / 1000.0,
                        "wind_speed": d.wind_speed.astype(float), "route": d.route})[airborne.to_numpy()]
    print(f"M100: {n0} flights in file, {out.flight.nunique()} used (ground tests A1-A3 excluded); "
          f"{len(out)} airborne samples; vertical velocity sign: {'up' if corr > 0 else 'down'}-positive "
          f"(corr with d altitude/dt = {corr:.3f}); median current {cur.median():.2f} A")
    return out


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else str(HERE.parent / "data" / "m100" / "flights.csv")
    EV.load_m100 = load_m100_readme
    sys.argv = [sys.argv[0], "--m100", src] + sys.argv[2:]
    EV.main()
