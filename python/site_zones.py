"""Inspection zones for large wind farms (revision).

A single mission over a farm spanning 10-19 km is physically infeasible under the
model (400 Wh battery, 1850 m support links, 5 Mbit/s uplinks): a feasibility
check of the registered new sites found no feasible initial plan and support
graphs without any link.  Large farms are therefore inspected zone by zone.

Rule (fixed before any algorithm comparison on the new sites):
  recursively split the turbines at the median of the longer coordinate axis
  until the bounding-box diagonal of every zone's turbines is <= 4.0 km.
Both original sites (diagonals 2.8 and 3.8 km) remain single zones, so the rule
is consistent with all earlier experiments.  Each zone becomes a derived site
directory ``data/sites/<site>__z<k>`` that contains the zone's turbine records,
the DEM cropped to the zone bounding box plus the usual 0.0055 deg margin, and
the OSM road vertices inside that box.  The derivation is deterministic and the
manifest records the parent registration hash.

usage: python python/site_zones.py <site_key> [<site_key> ...]
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SITES = ROOT / "data" / "sites"
MAX_DIAGONAL_M = 4000.0
MARGIN_DEG = 0.0055


def _xy(lon, lat):
    return ((lon - lon.mean()) * 111_320.0 * math.cos(math.radians(lat.mean())), (lat - lat.mean()) * 110_540.0)


def split(x, y, idx):
    if math.hypot(np.ptp(x[idx]), np.ptp(y[idx])) <= MAX_DIAGONAL_M or len(idx) < 2:
        return [idx]
    axis = x if np.ptp(x[idx]) >= np.ptp(y[idx]) else y
    order = idx[np.argsort(axis[idx], kind="stable")]
    half = len(order) // 2
    return split(x, y, order[:half]) + split(x, y, order[half:])


def make_zones(site: str) -> list[str]:
    src = SITES / site
    rows = list(csv.DictReader(open(src / "turbines_uswtdb.csv", encoding="utf-8")))
    lon = np.array([float(r["xlong"]) for r in rows]); lat = np.array([float(r["ylat"]) for r in rows])
    x, y = _xy(lon, lat)
    zones = split(x, y, np.arange(len(rows)))
    dem_lat = np.loadtxt(src / "dem_latitude.csv", delimiter=",")
    dem_lon = np.loadtxt(src / "dem_longitude.csv", delimiter=",")
    dem_z = np.loadtxt(src / "dem_elevation_m.csv", delimiter=",")
    roads = list(csv.DictReader(open(src / "roads_osm.csv", encoding="utf-8")))
    reg_path = ROOT / "config" / "new_sites_registration.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {}
    keys = []
    for k, idx in enumerate(sorted(zones, key=lambda a: (float(lon[a].mean()), float(lat[a].mean()))), 1):
        idx = np.sort(idx)
        b = {"west": float(lon[idx].min()) - MARGIN_DEG, "east": float(lon[idx].max()) + MARGIN_DEG,
             "south": float(lat[idx].min()) - MARGIN_DEG, "north": float(lat[idx].max()) + MARGIN_DEG}
        ci = np.where((dem_lon >= b["west"]) & (dem_lon <= b["east"]))[0]
        ri = np.where((dem_lat >= b["south"]) & (dem_lat <= b["north"]))[0]
        key = f"{site}__z{k}"
        d = SITES / key
        d.mkdir(parents=True, exist_ok=True)
        with open(d / "turbines_uswtdb.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader()
            for i in idx:
                w.writerow(rows[i])
        (d / "dem_elevation_m.csv").write_text(
            "\n".join(",".join(f"{v:.3f}" for v in row) for row in dem_z[np.ix_(ri, ci)]) + "\n", encoding="utf-8")
        (d / "dem_latitude.csv").write_text(",".join(f"{v:.8f}" for v in dem_lat[ri]) + "\n", encoding="utf-8")
        (d / "dem_longitude.csv").write_text(",".join(f"{v:.8f}" for v in dem_lon[ci]) + "\n", encoding="utf-8")
        with open(d / "roads_osm.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(roads[0]), lineterminator="\n"); w.writeheader()
            for r in roads:
                if b["west"] <= float(r["longitude"]) <= b["east"] and b["south"] <= float(r["latitude"]) <= b["north"]:
                    w.writerow(r)
        diag = math.hypot(np.ptp(x[idx]), np.ptp(y[idx]))
        manifest = {"derived_from": site, "zone": k, "zones_in_site": len(zones), "turbines": len(idx),
                    "turbine_ids": [rows[i]["turbine_id"] for i in idx], "turbine_diagonal_m": round(diag, 1),
                    "bbox_wgs84": b, "rule": f"median bisection until diagonal <= {MAX_DIAGONAL_M:.0f} m",
                    "parent_registration_sha256": reg.get("registration_sha256"),
                    "parent_turbines_sha256": hashlib.sha256((src / "turbines_uswtdb.csv").read_bytes()).hexdigest()}
        (d / "source_manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
        keys.append(key)
    return keys


if __name__ == "__main__":
    for s in sys.argv[1:]:
        print(s, make_zones(s))
