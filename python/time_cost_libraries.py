"""Cost-library construction and update times from an EMPTY cache (reviewers R2-4, R4-10).

Nothing in cache/ is read or written: all libraries are rebuilt in a temporary folder.
No optimisation is run. Output: results/cost_library_timing/timing.csv and summary.md

Components timed per instance
  terrain_s   : terrain-aware energy/time/distance library (Dijkstra over the DEM from every support
                candidate and turbine); needed again whenever wind speed/direction or UAV parameters change
  expand_s    : safe-viewpoint expansion of the library (viewpoints, rotor-avoiding local moves)
  radio_s     : radio library (support-task rates, support-support links); needed again after an RF change
  total_s     : complete instance construction
The terrain library is shared by all view counts and layouts of the same site/zone, so it is built once
per site/zone (first instance) and its time is reported on that row.
"""
from __future__ import annotations

import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import contextlib
import csv
import io
import json
import platform
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parent
OUT = ROOT / "results" / "cost_library_timing"

import windfarm_model as W  # noqa: E402
import communication_model as C  # noqa: E402
import scaled_instances as SC  # noqa: E402
import site_instances as SI  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="arc_cost_timing_"))
W.CACHE = TMP
SI.CACHE = TMP
LOG = {"terrain": [], "radio": []}
_orig_lib = W.build_energy_library
_orig_radio = C.build_communication_library


def _timed_lib(*a, **k):
    t = time.perf_counter(); r = _orig_lib(*a, **k); LOG["terrain"].append(time.perf_counter() - t); return r


def _timed_radio(*a, **k):
    t = time.perf_counter(); r = _orig_radio(*a, **k); LOG["radio"].append(time.perf_counter() - t); return r


for mod in (W, SC, SI):
    if hasattr(mod, "build_energy_library"):
        mod.build_energy_library = _timed_lib
for mod in (C, SC, SI):
    if hasattr(mod, "build_communication_library"):
        mod.build_communication_library = _timed_radio


def measure(label, fn):
    LOG["terrain"].clear(); LOG["radio"].clear()
    t = time.perf_counter()
    with contextlib.redirect_stdout(io.StringIO()):
        p = fn()
    total = time.perf_counter() - t
    terrain = sum(LOG["terrain"]); radio = sum(LOG["radio"])
    built = any(x > 0.5 for x in LOG["terrain"])
    row = {"instance": label, "tasks": p.n_tasks, "support_candidates": p.n_bases, "fleet_K": p.mission.min_uavs,
           "terrain_built_here": int(built), "terrain_s": round(terrain, 2) if built else "",
           "expand_s": round(total - terrain - radio, 2), "radio_s": round(radio, 3), "total_s": round(total, 2)}
    print(f"  {label:38s} N={row['tasks']:4d}  terrain {row['terrain_s'] or '-':>8}  expand {row['expand_s']:7.2f}  "
          f"radio {row['radio_s']:6.3f}  total {row['total_s']:8.2f} s", flush=True)
    return row


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    print(f"empty temporary cache: {TMP}", flush=True)
    for site, ns in (("locust_ridge", (52, 104, 156)), ("bear_creek", (96, 144, 192))):
        for n in ns:
            rows.append(measure(f"{site} N={n}", lambda: SC.build_scaled_problem(n, 0, site_key=site)[3]))
    reg = json.loads((ROOT / "config" / "new_sites_registration.json").read_text())
    import site_zones
    for site in sorted(reg["sites"]):
        for z in site_zones.make_zones(site):
            for views in (4, 8):
                try:
                    rows.append(measure(f"{z} views={views}", lambda: SI.build_site_problem(z, views)[0]))
                except ValueError as e:
                    print(f"  {z} views={views}: not instantiated ({e})", flush=True)
    with open(OUT / "timing.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    built = [r for r in rows if r["terrain_built_here"]]
    tr = [r["terrain_s"] for r in built]
    lines = ["# Cost-library timing (empty cache)", "",
             f"machine: {platform.platform()}, {platform.processor()}, Python {platform.python_version()}, single thread", "",
             f"terrain library builds: {len(built)}; time min {min(tr):.1f} s, median {sorted(tr)[len(tr)//2]:.1f} s, max {max(tr):.1f} s",
             f"viewpoint expansion per instance: max {max(r['expand_s'] for r in rows):.2f} s",
             f"radio library per instance: max {max(r['radio_s'] for r in rows):.3f} s", "",
             "| instance | N | candidates | K | terrain_s | expand_s | radio_s | total_s |", "|---|---|---|---|---|---|---|---|"]
    lines += [f"| {r['instance']} | {r['tasks']} | {r['support_candidates']} | {r['fleet_K']} | {r['terrain_s']} | {r['expand_s']} | {r['radio_s']} | {r['total_s']} |" for r in rows]
    (OUT / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n" + "\n".join(lines[:7]), flush=True)
    print(f"\nwritten: {OUT / 'timing.csv'} and summary.md", flush=True)


if __name__ == "__main__":
    main()
