#!/usr/bin/env python3
"""Validation of the planning power model against measured multirotor flight data (R2-3, R4-7, AE-iii).

The planner (windfarm_model._step_energy) uses the structure
    P = max{P_min, [P_h(rho) + 1/2 rho C_D A |v_g - v_w|^3 + P_z + P_av] / eta},
    P_z = m g v_z (climb),  P_z = r m g v_z (descent, partial recovery r).
Because 1/eta multiplies every term, the electrical power is LINEAR in five coefficients:
    P = c0 + c1 m^1.5 + c2 v_air^3 + c3 m g max(v_z, 0) + c4 m g min(v_z, 0)
(c0: avionics/eta, c1: induced hover power ~ m^1.5 at the site density, c2: rho C_D A / (2 eta),
 c3: 1/eta, c4: r/eta).  The coefficients are fitted on training flights by non-negative least squares and
tested on held-out flights (grouped 5-fold cross-validation by flight).  Reported: per-flight ENERGY error
(the quantity the planner constrains), instantaneous power R^2, and the same for a distance-proportional
baseline.  The standard deviation of the held-out per-flight energy error is the sigma to use in
post_robustness_v3.py.

Data
  --m100 <folder or flights.csv> : Rodrigues et al., Sci. Data 8, 155 (2021), DJI Matrice 100, 209 flights
                                   (download the data set from the article's Data Records / figshare).
  --ulog <folder of .ulg>        : PX4 logs (e.g. your Pixhawk 6C airframe; needs `pip install pyulog`),
                                   with --mass-kg.
  --synthetic                     : self-test with data generated from the model (no download needed).
Output: results/energy_model_validation/ (CSV, summary.md, figures).
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import nnls

ROOT = Path(__file__).resolve().parents[1]
G0 = 9.80665
ALIASES = {
    "flight": ["flight", "flight_id", "uid", "id"],
    "time": ["time", "timestamp", "t", "time_s"],
    "voltage": ["battery_voltage", "voltage", "V"],
    "current": ["battery_current", "current", "I"],
    "vx": ["velocity_x", "vx", "vel_x"], "vy": ["velocity_y", "vy", "vel_y"], "vz": ["velocity_z", "vz", "vel_z"],
    "z": ["position_z", "z", "altitude"],
    "wind_speed": ["wind_speed", "airspeed_wind"], "wind_angle": ["wind_angle", "wind_dir"],
    "payload": ["payload", "payload_g", "payload_mass"],
}


def _col(df, key, required=True):
    for c in ALIASES[key]:
        if c in df.columns:
            return c
    if required:
        raise SystemExit(f"column for '{key}' not found; columns are: {list(df.columns)[:40]}")
    return None


def load_m100(path: Path) -> pd.DataFrame:
    """Return one frame: flight, t, P (W), vx, vy, vz (m/s, vz up), mass (kg), wind_speed (m/s)."""
    files = [path] if path.is_file() else sorted(Path(path).rglob("*.csv"))
    files = [f for f in files if "parameter" not in f.name.lower()]
    frames = []
    for i, f in enumerate(files):
        d = pd.read_csv(f)
        if _col(d, "flight", False) is None:
            d["flight"] = i
        frames.append(d)
    d = pd.concat(frames, ignore_index=True)
    c = {k: _col(d, k, k not in ("wind_speed", "wind_angle", "payload", "z")) for k in ALIASES}
    out = pd.DataFrame({"flight": d[c["flight"]], "t": d[c["time"]].astype(float),
                        "P": d[c["voltage"]].astype(float) * d[c["current"]].astype(float),
                        "vx": d[c["vx"]].astype(float), "vy": d[c["vy"]].astype(float),
                        # the M100 data set uses a North-East-Down frame: positive velocity_z is DOWN
                        "vz": -d[c["vz"]].astype(float)})
    payload = d[c["payload"]].astype(float) if c["payload"] else 0.0
    payload_kg = np.where(np.asarray(payload) > 10, np.asarray(payload) / 1000.0, np.asarray(payload))  # g or kg
    out["mass"] = 3.680 + payload_kg
    out["wind_speed"] = d[c["wind_speed"]].astype(float) if c["wind_speed"] else np.nan
    return out


def load_ulog(folder: Path, mass_kg: float) -> pd.DataFrame:
    try:
        from pyulog import ULog
    except ImportError:
        raise SystemExit("pip install pyulog")
    frames = []
    for i, f in enumerate(sorted(Path(folder).glob("*.ulg"))):
        u = ULog(str(f), ["battery_status", "vehicle_local_position"])
        b = next(x for x in u.data_list if x.name == "battery_status").data
        v = next(x for x in u.data_list if x.name == "vehicle_local_position").data
        tb = b["timestamp"] / 1e6; tv = v["timestamp"] / 1e6
        P = b["voltage_v"] * b["current_a"]
        frames.append(pd.DataFrame({"flight": f.stem, "t": tv, "P": np.interp(tv, tb, P), "vx": v["vx"], "vy": v["vy"],
                                    "vz": -v["vz"], "mass": mass_kg, "wind_speed": np.nan}))
    return pd.concat(frames, ignore_index=True)


def synthetic(seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed); rows = []
    for f in range(60):
        m = 3.68 + rng.choice([0, 0.25, 0.5]); v = rng.choice([4, 6, 8, 10, 12]); t = np.arange(0, 400, 0.2)
        vz = np.where(t < 20, 2.5, np.where(t > 380, -2.0, 0.0)); vh = np.where((t >= 20) & (t <= 380), v, 0.0)
        w = rng.normal(0, 2, 2)
        vair = np.hypot(vh - w[0], w[1])
        P = (40 + 75 * m ** 1.5 + 0.12 * vair ** 3 + 1.25 * m * G0 * np.maximum(vz, 0) + 0.2 * m * G0 * np.minimum(vz, 0))
        P = P * (1 + rng.normal(0, 0.04)) + rng.normal(0, 15, len(t))
        rows.append(pd.DataFrame({"flight": f, "t": t, "P": P, "vx": vh, "vy": 0.0, "vz": vz, "mass": m, "wind_speed": np.nan}))
    return pd.concat(rows, ignore_index=True)


def features(d: pd.DataFrame, airspeed: str) -> np.ndarray:
    vg = np.hypot(d.vx, d.vy)
    vair = d.wind_speed.to_numpy() if airspeed == "anemometer" else vg.to_numpy()
    return np.column_stack((np.ones(len(d)), d.mass ** 1.5, vair ** 3, d.mass * G0 * np.maximum(d.vz, 0),
                            d.mass * G0 * np.minimum(d.vz, 0)))


def flight_energy(d, P):
    out = {}
    for f, g in d.assign(Pm=P).groupby("flight"):
        dt = np.diff(g.t.to_numpy(), prepend=g.t.iloc[0])
        dt = np.clip(dt, 0, 1.0)                     # ignore logging gaps > 1 s
        out[f] = float(np.sum(g.Pm.to_numpy() * dt))
    return pd.Series(out)


def run(d: pd.DataFrame, airspeed: str, folds: int = 5, seed: int = 7):
    d = d.replace([np.inf, -np.inf], np.nan).dropna(subset=["P", "vx", "vy", "vz", "mass"]
                                                     + (["wind_speed"] if airspeed == "anemometer" else []))
    d = d[(d.P > 0) & (d.P < 5000)]
    flights = np.array(sorted(d.flight.unique(), key=str))
    rng = np.random.default_rng(seed); rng.shuffle(flights)
    parts = np.array_split(flights, folds)
    rows, coefs = [], []
    for k, test in enumerate(parts):
        tr = d[~d.flight.isin(test)]; te = d[d.flight.isin(test)]
        c, _ = nnls(features(tr, airspeed), tr.P.to_numpy()); coefs.append(c)
        P_hat = features(te, airspeed) @ c
        # baseline: energy proportional to flight time and horizontal distance (fitted on training flights)
        Xb = lambda x: np.column_stack((np.ones(len(x)), np.hypot(x.vx, x.vy)))
        cb, _ = nnls(Xb(tr), tr.P.to_numpy()); Pb = Xb(te) @ cb
        Em, Eh, Eb = flight_energy(te, te.P.to_numpy()), flight_energy(te, P_hat), flight_energy(te, Pb)
        ss = float(np.sum((te.P - te.P.mean()) ** 2))
        r2 = 1 - float(np.sum((te.P - P_hat) ** 2)) / ss; r2b = 1 - float(np.sum((te.P - Pb) ** 2)) / ss
        for f in Em.index:
            rows.append({"fold": k, "flight": f, "measured_Wh": Em[f] / 3600, "model_Wh": Eh[f] / 3600, "baseline_Wh": Eb[f] / 3600,
                         "model_error_pct": 100 * (Eh[f] - Em[f]) / Em[f], "baseline_error_pct": 100 * (Eb[f] - Em[f]) / Em[f],
                         "fold_power_R2_model": r2, "fold_power_R2_baseline": r2b})
    return pd.DataFrame(rows), np.mean(coefs, axis=0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--m100"); ap.add_argument("--ulog"); ap.add_argument("--mass-kg", type=float, default=None)
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "results" / "energy_model_validation"))
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    if args.synthetic:
        d, src = synthetic(), "synthetic self-test"
    elif args.m100:
        d, src = load_m100(Path(args.m100)), "DJI Matrice 100 (Rodrigues et al., Sci. Data 2021)"
    elif args.ulog:
        if args.mass_kg is None:
            raise SystemExit("--mass-kg is required with --ulog")
        d, src = load_ulog(Path(args.ulog), args.mass_kg), "PX4 ULog flights"
    else:
        raise SystemExit("give --m100, --ulog or --synthetic")
    modes = ["ground"] + (["anemometer"] if d.wind_speed.notna().mean() > 0.5 else [])
    lines = [f"# Power-model validation: {src}", "", f"flights: {d.flight.nunique()}, samples: {len(d)}", ""]
    summary = {}
    for mode in modes:
        r, c = run(d, mode)
        r.to_csv(out / f"per_flight_{mode}.csv", index=False)
        s = {"flights": len(r), "model_MAPE_pct": float(r.model_error_pct.abs().mean()),
             "model_error_mean_pct": float(r.model_error_pct.mean()), "model_error_sd_pct": float(r.model_error_pct.std()),
             "model_error_p95_abs_pct": float(r.model_error_pct.abs().quantile(0.95)),
             "baseline_MAPE_pct": float(r.baseline_error_pct.abs().mean()),
             "power_R2_model": float(r.fold_power_R2_model.mean()), "power_R2_baseline": float(r.fold_power_R2_baseline.mean()),
             "coefficients_c0_c1_c2_c3_c4": [float(x) for x in c],
             "implied_efficiency_eta": float(1 / c[3]) if c[3] > 0 else None,
             "implied_descent_recovery": float(c[4] / c[3]) if c[3] > 0 else None}
        summary[mode] = s
        lines += [f"## airspeed from {mode}", "", "```", json.dumps(s, indent=1), "```", ""]
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(1, 2, figsize=(8, 3.4))
            ax[0].scatter(r.measured_Wh, r.model_Wh, s=10, color="#2a78d6", label="physics model")
            ax[0].scatter(r.measured_Wh, r.baseline_Wh, s=10, color="#eda100", marker="x", label="time+distance baseline")
            lim = [0, max(r.measured_Wh.max(), r.model_Wh.max()) * 1.05]
            ax[0].plot(lim, lim, color="#8a8984", lw=0.8); ax[0].set_xlabel("measured flight energy (Wh)")
            ax[0].set_ylabel("predicted (Wh)"); ax[0].legend(fontsize=7, frameon=False)
            ax[1].hist(r.model_error_pct, bins=25, color="#2a78d6"); ax[1].set_xlabel("held-out energy error (%)")
            fig.tight_layout(); fig.savefig(out / f"validation_{mode}.png", dpi=200); fig.savefig(out / f"validation_{mode}.pdf")
        except Exception as exc:  # noqa: BLE001 - figures are optional
            print("figure skipped:", exc)
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    (out / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    best = min(summary.values(), key=lambda s: s["model_MAPE_pct"])
    print(f"\nUse in post_robustness_v3.py:  --sigma 0 {best['model_error_sd_pct'] / 100:.3f} {2 * best['model_error_sd_pct'] / 100:.3f}")


if __name__ == "__main__":
    main()
