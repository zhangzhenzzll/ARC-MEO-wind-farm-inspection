#!/usr/bin/env python3
"""New-site acquisition and registration for the ARC-MEO revision.

Run on a machine with internet access (the analysis sandbox cannot reach these
services).  Subcommands:

  list      candidate wind projects in given states, with turbine counts, rotor
            sizes and (optionally) terrain relief from a coarse DEM
  fetch     download USWTDB turbines, USGS 3DEP DEM and OSM roads for one project
            and convert them to the package format in data/sites/<key>/
  summary   load a converted site with the package model and print checks
  register  hash the selected sites BEFORE any optimisation run and write
            config/new_sites_registration.json

Examples (PowerShell, from the package root, with .venv active):
  python python\\site_tool.py list --states WV VT ME NY CA WY --min-turbines 20 --relief
  python python\\site_tool.py fetch --project "Mount Storm" --state WV --key mount_storm
  python python\\site_tool.py summary --key mount_storm
  python python\\site_tool.py register --keys mount_storm kibby lowell

Data sources: USWTDB API https://energy.usgs.gov/api/uswtdb/v1/turbines (fallback:
the ArcGIS feature service used for the original sites); USGS 3DEP ImageServer;
OpenStreetMap API (Overpass for large areas). OSM data (c) OpenStreetMap
contributors, ODbL.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SITES = ROOT / "data" / "sites"
USWTDB_API = "https://energy.usgs.gov/api/uswtdb/v1/turbines"
ARCGIS = ("https://services1.arcgis.com/CD5mKowwN6nIaqd8/arcgis/rest/services/"
          "project_renewable_us_wind_turbines_2026/FeatureServer/0/query")
DEM_SERVICE = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
OSM_MAP = "https://api.openstreetmap.org/api/0.6/map"
OVERPASS = "https://overpass-api.de/api/interpreter"
FIELDS = ["case_id", "p_name", "p_year", "p_tnum", "p_cap", "t_manu", "t_model", "t_cap",
          "t_hh", "t_rd", "t_ttlh", "t_conf_loc", "xlong", "ylat"]
MARGIN_DEG = 0.0055      # bbox margin around turbines, as for Bear Creek / Locust Ridge
DEM_CELL_M = 25.0        # target DEM cell size
UA = {"User-Agent": "ARC-MEO-revision-site-tool/1.0 (research reproducibility)"}


# ----------------------------------------------------------------- network
def _get(url: str, params: dict | None = None, data: bytes | None = None, tries: int = 4) -> bytes:
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params, safe=",.()'")
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=UA)
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read()
        except Exception as exc:  # noqa: BLE001 - report and retry
            last = exc
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"request failed after {tries} tries: {url}\n{last}")


def query_turbines(state: str | None = None, project: str | None = None) -> list[dict]:
    """USWTDB API first; ArcGIS feature service as fallback."""
    params = {"select": ",".join(FIELDS + ["t_state"])}
    if state:
        params["t_state"] = f"eq.{state}"
    if project:
        params["p_name"] = f"eq.{project}"
    try:
        rows = json.loads(_get(USWTDB_API, params))
        if isinstance(rows, list):
            return rows
    except Exception as exc:  # noqa: BLE001
        print(f"  USWTDB API unavailable ({exc.__class__.__name__}); trying ArcGIS service", file=sys.stderr)
    where = []
    if state:
        where.append(f"t_state='{state}'")
    if project:
        where.append(f"p_name='{project}'")
    out, offset = [], 0
    while True:
        payload = json.loads(_get(ARCGIS, {"where": " AND ".join(where) or "1=1",
                                           "outFields": ",".join(FIELDS + ["t_state"]),
                                           "returnGeometry": "false", "f": "pjson",
                                           "resultOffset": offset, "resultRecordCount": 2000}))
        feats = payload.get("features", [])
        out += [f["attributes"] for f in feats]
        if not payload.get("exceededTransferLimit") or not feats:
            return out
        offset += len(feats)


def bbox_of(rows: list[dict]) -> dict:
    lon = [float(r["xlong"]) for r in rows]; lat = [float(r["ylat"]) for r in rows]
    return {"west": round(min(lon) - MARGIN_DEG, 6), "south": round(min(lat) - MARGIN_DEG, 6),
            "east": round(max(lon) + MARGIN_DEG, 6), "north": round(max(lat) + MARGIN_DEG, 6)}


def dem_size(b: dict, cell: float = DEM_CELL_M) -> tuple[int, int]:
    lat0 = 0.5 * (b["south"] + b["north"])
    w = (b["east"] - b["west"]) * 111_320.0 * math.cos(math.radians(lat0))
    h = (b["north"] - b["south"]) * 110_540.0
    return max(8, round(w / cell) + 1), max(8, round(h / cell) + 1)


def dem_url(b: dict, cols: int, rows: int) -> str:
    q = {"bbox": f"{b['west']:.8f},{b['south']:.8f},{b['east']:.8f},{b['north']:.8f}",
         "bboxSR": 4326, "imageSR": 4326, "size": f"{cols},{rows}", "format": "tiff",
         "pixelType": "F32", "interpolation": "RSP_BilinearInterpolation", "f": "image"}
    return DEM_SERVICE + "?" + urllib.parse.urlencode(q)


def fetch_osm(b: dict) -> tuple[bytes, str]:
    area = (b["east"] - b["west"]) * (b["north"] - b["south"])
    if area < 0.2:
        q = {"bbox": f"{b['west']:.8f},{b['south']:.8f},{b['east']:.8f},{b['north']:.8f}"}
        try:
            return _get(OSM_MAP, q), OSM_MAP + "?" + urllib.parse.urlencode(q)
        except Exception as exc:  # noqa: BLE001
            print(f"  OSM API failed ({exc.__class__.__name__}); using Overpass", file=sys.stderr)
    ql = (f'[out:xml][timeout:180];way["highway"]({b["south"]},{b["west"]},{b["north"]},{b["east"]});'
          "(._;>;);out body;")
    return _get(OVERPASS, data=urllib.parse.urlencode({"data": ql}).encode()), OVERPASS + " (query: " + ql + ")"


# -------------------------------------------------------------- conversion
def turbines_to_csv(rows: list[dict]) -> str:
    rows = sorted(rows, key=lambda r: (float(r["xlong"]), float(r["ylat"])))
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n")
    w.writerow(["turbine_id"] + FIELDS)
    for i, r in enumerate(rows, 1):
        w.writerow([f"T{i:02d}" if len(rows) < 100 else f"T{i:03d}"] + [r.get(k, "") for k in FIELDS])
    return buf.getvalue()


def dem_to_csv(tif_bytes: bytes, b: dict) -> tuple[str, str, str, tuple[int, int]]:
    from PIL import Image
    z = np.flipud(np.array(Image.open(io.BytesIO(tif_bytes)), dtype=float))  # rows south -> north
    if not np.all(np.isfinite(z)) or z.min() < -500:
        raise RuntimeError("DEM contains no-data cells; enlarge or move the bbox")
    rows, cols = z.shape
    lat = np.linspace(b["south"], b["north"], rows)
    lon = np.linspace(b["west"], b["east"], cols)
    zc = "\n".join(",".join(f"{v:.3f}" for v in row) for row in z) + "\n"
    return (zc, ",".join(f"{v:.8f}" for v in lat) + "\n", ",".join(f"{v:.8f}" for v in lon) + "\n", z.shape)


def osm_to_roads_csv(xml_bytes: bytes) -> tuple[str, int]:
    root = ET.fromstring(xml_bytes)
    nodes = {n.get("id"): (float(n.get("lon")), float(n.get("lat"))) for n in root.findall("node")}
    ways = []
    for w in root.findall("way"):
        tags = {t.get("k"): t.get("v") for t in w.findall("tag")}
        if "highway" in tags:
            ways.append((int(w.get("id")), tags, [nd.get("ref") for nd in w.findall("nd")]))
    ways.sort(key=lambda x: x[0])
    buf = io.StringIO(); wr = csv.writer(buf, lineterminator="\n")
    wr.writerow(["road_id", "osm_way_id", "sequence", "longitude", "latitude", "highway", "name"])
    for i, (wid, tags, refs) in enumerate(ways, 1):
        seq = 0
        for ref in refs:
            if ref in nodes:
                lon, lat = nodes[ref]
                wr.writerow([f"R{i:03d}", wid, seq, f"{lon:.8f}", f"{lat:.8f}", tags["highway"], tags.get("name", "")])
                seq += 1
    return buf.getvalue(), len(ways)


def write_site(key: str, label: str, raw_turbines: list[dict], tif: bytes, osm: bytes, urls: dict, b: dict):
    d = SITES / key
    if d.exists() and any(d.iterdir()):
        raise SystemExit(f"{d} exists and is not empty; refusing to overwrite registered data")
    d.mkdir(parents=True, exist_ok=True)
    (d / "raw_uswtdb.json").write_text(json.dumps(raw_turbines, indent=1), encoding="utf-8")
    (d / "raw_usgs_3dep.tif").write_bytes(tif)
    (d / "raw_osm.xml").write_bytes(osm)
    (d / "turbines_uswtdb.csv").write_text(turbines_to_csv(raw_turbines), encoding="utf-8")
    zc, latc, lonc, shape = dem_to_csv(tif, b)
    (d / "dem_elevation_m.csv").write_text(zc, encoding="utf-8")
    (d / "dem_latitude.csv").write_text(latc, encoding="utf-8")
    (d / "dem_longitude.csv").write_text(lonc, encoding="utf-8")
    roads, n_ways = osm_to_roads_csv(osm)
    (d / "roads_osm.csv").write_text(roads, encoding="utf-8")
    manifest = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "site": label,
        "role": "new held-out site for the revision; selected and hashed before any optimisation run",
        "bbox_wgs84": b,
        "turbines": {"source": "USWTDB", "url": urls["turbines"], "count": len(raw_turbines),
                     "license": "USGS/DOE public data"},
        "dem": {"source": "USGS 3DEP Elevation ImageServer", "url": urls["dem"], "shape": list(shape),
                "resolution_target_m": DEM_CELL_M, "units": "metres above sea level", "license": "USGS public domain"},
        "roads": {"source": "OpenStreetMap", "url": urls["roads"], "way_count": n_ways,
                  "license": "Open Database License (ODbL)", "attribution": "(c) OpenStreetMap contributors"},
        "truth_boundary": ["Every turbine anchor is a real USWTDB record.",
                           "Inspection viewpoints are deterministic simulation tasks (evaluator v2).",
                           "Candidate support sites are derived from OSM vertices and DEM slope."],
    }
    (d / "source_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    write_checksums(key)
    return d


def write_checksums(key: str):
    d = SITES / key
    names = ["turbines_uswtdb.csv", "dem_elevation_m.csv", "dem_latitude.csv", "dem_longitude.csv",
             "roads_osm.csv", "source_manifest.json", "raw_uswtdb.json", "raw_usgs_3dep.tif", "raw_osm.xml"]
    lines = [f"{hashlib.sha256((d / n).read_bytes()).hexdigest()}  data/sites/{key}/{n}" for n in names if (d / n).exists()]
    (d / "source_checksums.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------- commands
def cmd_list(a):
    found = []
    for st in a.states:
        print(f"querying {st} ...", file=sys.stderr)
        rows = query_turbines(state=st)
        groups: dict[str, list] = {}
        for r in rows:
            groups.setdefault(r.get("p_name") or "?", []).append(r)
        for name, g in groups.items():
            if len(g) < a.min_turbines:
                continue
            b = bbox_of(g)
            hh = [float(r["t_hh"]) for r in g if r.get("t_hh") not in (None, "", -9999)]
            rd = [float(r["t_rd"]) for r in g if r.get("t_rd") not in (None, "", -9999)]
            span = ((b["east"] - b["west"]) * 111.32 * math.cos(math.radians(b["south"])), (b["north"] - b["south"]) * 110.54)
            item = {"state": st, "project": name, "turbines": len(g), "hub_m": f"{min(hh):.0f}-{max(hh):.0f}" if hh else "?",
                    "rotor_m": f"{min(rd):.0f}-{max(rd):.0f}" if rd else "?", "extent_km": f"{span[0]:.1f}x{span[1]:.1f}",
                    "missing_rotor": sum(1 for r in g if r.get("t_rd") in (None, "", -9999))}
            if a.relief:
                try:
                    from PIL import Image
                    z = np.array(Image.open(io.BytesIO(_get(dem_url(b, 40, 40)))), dtype=float)
                    item["relief_m"] = f"{np.percentile(z, 98) - np.percentile(z, 2):.0f}"
                except Exception as exc:  # noqa: BLE001
                    item["relief_m"] = f"? ({exc.__class__.__name__})"
            found.append(item)
    found.sort(key=lambda x: (-x["turbines"]))
    keys = ["state", "project", "turbines", "hub_m", "rotor_m", "extent_km", "missing_rotor"] + (["relief_m"] if a.relief else [])
    print("\t".join(keys))
    for f in found:
        print("\t".join(str(f.get(k, "")) for k in keys))


def cmd_fetch(a):
    rows = query_turbines(state=a.state, project=a.project)
    if not rows:
        raise SystemExit("no turbines found; check the exact p_name with `list`")
    bad = [r for r in rows if r.get("t_rd") in (None, "", -9999) or r.get("t_hh") in (None, "", -9999)]
    if bad:
        raise SystemExit(f"{len(bad)} turbines lack hub height or rotor diameter; choose another project")
    b = bbox_of(rows)
    cols, nrows = dem_size(b)
    print(f"{len(rows)} turbines; bbox {b}; DEM {cols}x{nrows}", file=sys.stderr)
    url_dem = dem_url(b, cols, nrows)
    tif = _get(url_dem)
    osm, url_osm = fetch_osm(b)
    urls = {"turbines": USWTDB_API + "?" + urllib.parse.urlencode({"p_name": f"eq.{a.project}", **({"t_state": f"eq.{a.state}"} if a.state else {})}),
            "dem": url_dem, "roads": url_osm}
    d = write_site(a.key, f"{a.project}, {a.state or ''}, USA", rows, tif, osm, urls, b)
    print(f"written {d}")


def cmd_summary(a):
    sys.path.insert(0, str(ROOT / "python"))
    from windfarm_model import MissionParameters, load_scene
    import inspection_geometry as G
    d = SITES / a.key
    scene = load_scene(MissionParameters(candidate_count=a.candidates), data_directory=d)
    t = len(scene.turbine_ids)
    hub = [float(x["t_hh"]) for x in scene.turbine_attributes]; rad = [0.5 * float(x["t_rd"]) for x in scene.turbine_attributes]
    relief = float(np.percentile(scene.dem_z, 98) - np.percentile(scene.dem_z, 2))
    worst = min(min(c for _, _, c in G.viewpoints(4, r, h, 270.0, 0.0)) for r, h in zip(rad, hub))
    print(json.dumps({"site": a.key, "turbines": t, "dem_shape": list(scene.dem_z.shape), "relief_m": round(relief, 1),
                      "slope_p90_deg": round(float(np.percentile(scene.slope_deg, 90)), 1),
                      "road_vertices": len(scene.roads), "support_candidates": len(scene.candidate_ids),
                      "hub_height_m": [min(hub), max(hub)], "rotor_radius_m": [min(rad), max(rad)],
                      "min_viewpoint_clearance_m": round(worst, 2)}, indent=1))


def cmd_register(a):
    entries = {}
    for key in a.keys:
        write_checksums(key)
        d = SITES / key
        entries[key] = {n.name: hashlib.sha256(n.read_bytes()).hexdigest() for n in sorted(d.iterdir()) if n.is_file()}
    blob = json.dumps(entries, sort_keys=True).encode()
    reg = {"registered_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "statement": "Sites selected and data frozen before any optimisation run on them. "
                        "ARC-MEO v4 and evaluator v2 hashes are in config/evaluator_v2_manifest.json.",
           "sites": entries, "registration_sha256": hashlib.sha256(blob).hexdigest()}
    out = ROOT / "config" / "new_sites_registration.json"
    if out.exists() and not a.force:
        raise SystemExit(f"{out} exists; registration is write-once (use --force only to fix a mistake, and report it)")
    out.write_text(json.dumps(reg, indent=1), encoding="utf-8")
    print(f"registration_sha256 = {reg['registration_sha256']}  ({out})")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("list"); s.add_argument("--states", nargs="+", required=True)
    s.add_argument("--min-turbines", type=int, default=20); s.add_argument("--relief", action="store_true")
    s.set_defaults(fn=cmd_list)
    s = sub.add_parser("fetch"); s.add_argument("--project", required=True); s.add_argument("--state")
    s.add_argument("--key", required=True); s.set_defaults(fn=cmd_fetch)
    s = sub.add_parser("summary"); s.add_argument("--key", required=True); s.add_argument("--candidates", type=int, default=12)
    s.set_defaults(fn=cmd_summary)
    s = sub.add_parser("register"); s.add_argument("--keys", nargs="+", required=True); s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_register)
    a = p.parse_args(); a.fn(a)


if __name__ == "__main__":
    main()
