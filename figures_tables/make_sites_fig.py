"""Five-site GIS overview. Usage: python make_sites_fig.py <data/sites dir> <instances_v3.csv> <out dir>"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LightSource
from scipy.spatial import ConvexHull

SITES, INST, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
BLUE, ORANGE, INK, INK2, GRAY = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e", "#8a8984"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7.6, "axes.titlesize": 8.2, "pdf.fonttype": 42,
                     "axes.edgecolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.linewidth": 0.5})
inst = pd.read_csv(INST)
import json
CAND = json.load(open(Path(__file__).with_name("candidates.json")))
KMAP = {"locust_ridge": 12, "bear_creek": 16}
inc_zones = set(inst[(inst.stage == "S2") & (inst.status == "included")].zone)
PANELS = [("bear_creek", "Bear Creek, PA", "development"), ("locust_ridge", "Locust Ridge, PA", "cross-site"),
          ("beech_ridge", "Beech Ridge, WV", "held out"), ("bingham", "Bingham, ME", "held out"),
          ("north_sky_river", "North Sky River, CA", "held out")]


def load(site):
    d = SITES / site
    z = np.loadtxt(d / "dem_elevation_m.csv", delimiter=",")
    la = np.loadtxt(d / "dem_latitude.csv", delimiter=",").ravel()
    lo = np.loadtxt(d / "dem_longitude.csv", delimiter=",").ravel()
    if la[0] > la[-1]:
        la, z = la[::-1], z[::-1]
    t = pd.read_csv(d / "turbines_uswtdb.csv")
    r = pd.read_csv(d / "roads_osm.csv")
    return z, la, lo, t, r


fig, axes = plt.subplots(1, 5, figsize=(7.16, 2.05), gridspec_kw=dict(wspace=0.16))
for ax, (site, name, role) in zip(axes, PANELS):
    z, la, lo, t, r = load(site)
    lat0, lon0 = la.mean(), lo.mean()
    kx, ky = 111.32 * np.cos(np.radians(lat0)), 110.57
    X = lambda lon: (np.asarray(lon) - lon0) * kx
    Y = lambda lat: (np.asarray(lat) - lat0) * ky
    ext = [X(lo.min()), X(lo.max()), Y(la.min()), Y(la.max())]
    dx = (lo[1] - lo[0]) * kx * 1000; dy = (la[1] - la[0]) * ky * 1000
    ls = LightSource(azdeg=315, altdeg=40)
    hs = ls.hillshade(np.nan_to_num(z, nan=np.nanmean(z)), vert_exag=2.0, dx=dx, dy=dy)
    ax.imshow(hs, origin="lower", extent=ext, cmap="Greys_r", vmin=-0.2, vmax=1.25, interpolation="bilinear")
    ax.contour(np.linspace(ext[0], ext[1], z.shape[1]), np.linspace(ext[2], ext[3], z.shape[0]), z,
               levels=8, colors="#6f6e69", linewidths=0.25, alpha=0.6)
    for _, g in r.groupby("road_id"):
        ax.plot(X(g.longitude), Y(g.latitude), color=ORANGE, lw=0.55, alpha=0.9)
    if role == "held out":
        excl = []
        for zd in sorted(SITES.glob(site + "__z*")):
            if zd.name not in inc_zones:
                excl += list(pd.read_csv(zd / "turbines_uswtdb.csv").turbine_id)
        m = t.turbine_id.isin(excl)
        ax.plot(X(t.xlong[~m]), Y(t.ylat[~m]), "o", ms=2.3, color=INK, mec="white", mew=0.3)
        ax.plot(X(t.xlong[m]), Y(t.ylat[m]), "o", ms=2.6, mfc="white", mec=INK, mew=0.6)
    else:
        ax.plot(X(t.xlong), Y(t.ylat), "o", ms=2.3, color=INK, mec="white", mew=0.3)
        c = np.array(CAND[site]["lonlat"])
        ax.plot(X(c[:, 0]), Y(c[:, 1]), "^", ms=4.2, color=BLUE, mec="white", mew=0.5, zorder=5)
    pad = 0.45
    xs, ys = X(t.xlong), Y(t.ylat)
    if site in CAND:
        c = np.array(CAND[site]["lonlat"]); xs = np.r_[xs, X(c[:, 0])]; ys = np.r_[ys, Y(c[:, 1])]
    cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
    half = max(xs.max() - xs.min(), ys.max() - ys.min()) / 2 + pad
    ax.set_xlim(cx - half, cx + half); ax.set_ylim(cy - half, cy + half)
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    sub = f"{role}\n{len(t)} turbines"
    if site in CAND:
        sub += f"\n{len(CAND[site]['lonlat'])} supports ($K={KMAP[site]}$)"
    ax.set_title(f"{name}\n{sub}", fontsize=6.9, pad=2.5, linespacing=1.15)
    # 1 km / 2 km scale bar
    sb = 1 if half < 4 else 2
    x0, y0 = ax.get_xlim()[0] + 0.07 * 2 * half, ax.get_ylim()[0] + 0.07 * 2 * half
    ax.plot([x0, x0 + sb], [y0, y0], color=INK, lw=1.6, solid_capstyle="butt")
    ax.text(x0 + sb / 2, y0 + 0.04 * 2 * half, f"{sb} km", ha="center", va="bottom", fontsize=6.6, color=INK,
            bbox=dict(boxstyle="square,pad=0.1", fc="white", ec="none", alpha=0.7))
h = [plt.Line2D([], [], marker="o", ls="", color=INK, ms=3, label="turbine (USWTDB), in tested instances"),
     plt.Line2D([], [], marker="o", ls="", mfc="white", mec=INK, ms=3, label="turbine in a zone proven infeasible"),
     plt.Line2D([], [], color=ORANGE, lw=1, label="road (OSM)"),
     plt.Line2D([], [], marker="^", ls="", color=BLUE, ms=4, label="support candidate (largest fleet)")]
fig.legend(handles=h, loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.5, -0.02), fontsize=7.2)
OUT.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT / "Fig01_five_sites_GIS.pdf", bbox_inches="tight")
fig.savefig(OUT / "Fig01_five_sites_GIS.png", dpi=220, bbox_inches="tight")
print("ok")
