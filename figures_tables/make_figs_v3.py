"""Result figures of the evaluator-v3 run (Part 2). Usage: python make_figs_v3.py <revision_run_v3 dir> <out dir>"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

RUN, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
A = RUN / "analysis"

BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"
GRAY, INK, INK2 = "#9a9893", "#0b0b0b", "#52514e"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8.5, "axes.titlesize": 9, "axes.labelsize": 8.5,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 7.8,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
    "grid.color": "#e4e3df", "grid.linewidth": 0.6, "pdf.fonttype": 42,
})
REF = "ARC-MEO v5"
SHORT = {
    "Standard ALNS (equal FE)": "Std. ALNS (equal FE)", "Standard ALNS (equal time)": "Std. ALNS (equal time)",
    "OR-Tools two-stage (equal time)": "OR-Tools (equal time)", "ANS (native operators)": "ANS",
    "Grounded Memetic GA-VND": "Grounded Memetic", "Memetic GA-VND": "Memetic GA-VND", "DGA": "DGA",
    "v5 without current": "v5 w/o current", REF: "ARC-MEO",
}
BASELINES = ["Standard ALNS (equal time)", "Standard ALNS (equal FE)", "OR-Tools two-stage (equal time)",
             "Grounded Memetic GA-VND", "ANS (native operators)", "Memetic GA-VND", "DGA"]


def var(d):
    k = d["uav_count_K"] if "uav_count_K" in d else d["uav_count"]
    return d["objective"] - 7.85 * k


def paired(d, key, other):
    v = d[d.method == REF].set_index(key)
    o = d[d.method == other].set_index(key)
    cols = ["var", "feasible"] + (["task_count"] if "task_count" not in key else [])
    j = v[cols].join(o[["var", "feasible"]], rsuffix="_o", how="inner").reset_index()
    return j


def boot_ci(x, n=4000, seed=1):
    x = np.asarray(x, float)
    if len(x) == 0:
        return np.nan, np.nan, np.nan
    rng = np.random.default_rng(seed)
    m = rng.choice(x, (n, len(x))).mean(1)
    return x.mean(), np.percentile(m, 2.5), np.percentile(m, 97.5)


def save(fig, name):
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(OUT / f"{name}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


# ------------------------------------------------------------------ data
S2 = pd.read_csv(A / "S2_all_runs.csv"); S2["var"] = var(S2)
S1 = pd.read_csv(A / "S1_all_runs.csv"); S1["var"] = var(S1)
S6 = pd.read_csv(A / "S6_all_runs.csv"); S6["var"] = var(S6)
K2, K16 = ["zone", "views", "layout_variant", "run"], ["task_count", "layout_variant", "run"]

# ------------------------------------------------------------------ Fig R1: held-out sites
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.16, 2.55), gridspec_kw=dict(width_ratios=[1, 1.2], wspace=0.95))
order = [REF] + BASELINES
feas = [S2[S2.method == m].feasible.mean() * 100 for m in order]
y = np.arange(len(order))[::-1]
a1.barh(y, feas, height=0.62, color=[BLUE] + [GRAY] * len(BASELINES), edgecolor="white", linewidth=0.8)
for yy, f in zip(y, feas):
    a1.text(f + 0.6, yy, f"{f:.1f}", va="center", fontsize=7.6, color=INK)
a1.set_yticks(y, [SHORT[m] for m in order])
a1.set_xlim(70, 106); a1.set_xlabel("Feasible blocks (%)")
a1.set_title("(a) Feasibility, 351 blocks", loc="left")
a1.grid(axis="x"); a1.set_axisbelow(True)

y2 = np.arange(len(BASELINES))[::-1]
for yy, m in zip(y2, BASELINES):
    j = paired(S2, K2, m)
    b = j[(j.feasible == 1) & (j.feasible_o == 1)]
    imp = 100 * (b.var_o - b["var"]) / b.var_o
    q1, med, q3 = np.percentile(imp, [25, 50, 75])
    mean, lo, hi = boot_ci(imp)
    a2.plot([q1, q3], [yy, yy], color=BLUE, lw=2.2, solid_capstyle="round", alpha=0.45)
    a2.plot(med, yy, "o", ms=5.5, color=BLUE, mec="white", mew=0.8)
    a2.plot(mean, yy, "D", ms=4.2, color=INK, mec="white", mew=0.6)
    w, l = int((imp > 1e-7).sum()), int((imp < -1e-7).sum())
    a2.text(1.02, yy, f"{w}/{l}", transform=a2.get_yaxis_transform(), va="center", fontsize=7.4, color=INK2)
a2.axvline(0, color=INK2, lw=0.8)
a2.set_yticks(y2, [SHORT[m] for m in BASELINES])
a2.set_xlabel("Improvement of $J-7.85K$ by ARC-MEO (%)")
a2.set_title("(b) Paired quality, both feasible", loc="left")
a2.text(1.02, 1.0, "W/L", transform=a2.transAxes, fontsize=7.4, color=INK2, va="bottom")
a2.grid(axis="x"); a2.set_axisbelow(True)
a2.plot([], [], "o", color=BLUE, label="median"); a2.plot([], [], "D", color=INK, ms=4, label="mean")
a2.plot([], [], color=BLUE, lw=2.2, alpha=0.45, label="IQR")
a2.legend(loc="upper right", bbox_to_anchor=(0.97, 0.93), frameon=False, handletextpad=0.3)
save(fig, "FigR1_heldout_comparison")

# ------------------------------------------------------------------ Fig R2: effect of scale
fig, axes = plt.subplots(1, 2, figsize=(7.16, 2.6), sharey=False, gridspec_kw=dict(wspace=0.3))
bins = [(16, 40), (41, 64), (65, 96), (97, 136)]
for ax, other, title in ((axes[0], "Standard ALNS (equal time)", "(a) vs. standard ALNS, equal time"),
                         (axes[1], "v5 without current", "(b) vs. ARC-MEO without current")):
    for d, key, lab, col, mk, groups in (
        (S2, K2, "Held-out zones (S2)", BLUE, "^", "bins"),
        (S1, K16, "Locust Ridge (S1)", ORANGE, "o", "N"),
        (S6, K16, "Bear Creek (S6)", AQUA, "s", "N")):
        j = paired(d, key, other)
        b = j[(j.feasible == 1) & (j.feasible_o == 1)].copy()
        b["imp"] = 100 * (b.var_o - b["var"]) / b.var_o
        xs, ms, los, his = [], [], [], []
        if groups == "bins":
            for lo_, hi_ in bins:
                g = b[(b.task_count >= lo_) & (b.task_count <= hi_)]
                m, l, h = boot_ci(g.imp); xs.append(g.task_count.median()); ms.append(m); los.append(l); his.append(h)
        else:
            for n, g in b.groupby("task_count"):
                m, l, h = boot_ci(g.imp); xs.append(n); ms.append(m); los.append(l); his.append(h)
        xs, ms = np.array(xs), np.array(ms)
        ax.errorbar(xs, ms, yerr=[ms - np.array(los), np.array(his) - ms], fmt=mk + "-", color=col, ms=6,
                    mec="white", mew=0.8, lw=1.6, elinewidth=1.1, capsize=2.5, label=lab)
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_xlabel("Number of tasks $N$"); ax.set_title(title, loc="left")
    ax.grid(axis="y"); ax.set_axisbelow(True)
axes[0].set_ylabel("Mean improvement of $J-7.85K$ (%)")
axes[0].legend(loc="upper left", frameon=False)
save(fig, "FigR2_scale_effect")

# ------------------------------------------------------------------ Fig R3: replanning
S4 = pd.read_csv(A / "S4_all_runs.csv")
S4["var"] = S4.objective - 7.85 * S4.uav_count
ev = S4.sort_values("event_index").event.unique()
meths = [("ARC-MEO v5 (warm start)", "ARC-MEO (warm)", BLUE, "o"), ("Standard ALNS (warm start)", "Std. ALNS (warm)", ORANGE, "s"),
         ("ANS (native operators)", "ANS", AQUA, "^"), ("Grounded Memetic GA-VND", "Grounded Memetic", YELLOW, "D")]
fig, (a1, a2) = plt.subplots(2, 1, figsize=(3.5, 3.35), sharex=True, gridspec_kw=dict(hspace=0.15, height_ratios=[1, 1]))
x = np.arange(len(ev))
off = np.linspace(-0.24, 0.24, len(meths))
for (m, lab, col, mk), o in zip(meths, off):
    g = S4[S4.method == m].groupby("event").feasible.mean().reindex(ev) * 100
    a1.plot(x + o, g.values, mk, color=col, ms=5.5, mec="white", mew=0.7, label=lab)
a1.set_ylabel("Feasible runs (%)"); a1.set_ylim(-5, 108); a1.grid(axis="y"); a1.set_axisbelow(True)
a1.legend(ncol=2, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False, columnspacing=0.8, handletextpad=0.2)
ref = S4[S4.method == "ARC-MEO v5 (warm start)"].set_index(["event", "run"])["var"]
for (m, lab, col, mk), o in zip(meths[1:3], off[1:3]):
    s = S4[(S4.method == m)].set_index(["event", "run"])
    both = s.join(ref.rename("ref"), how="inner")
    both = both[both.feasible == 1]
    both = both.join(S4[S4.method == "ARC-MEO v5 (warm start)"].set_index(["event", "run"]).feasible.rename("fref"))
    both = both[both.fref == 1]
    gap = (100 * (both["var"] - both.ref) / both.ref).groupby(level=0)
    st = pd.DataFrame({e: boot_ci(gr.values) for e, gr in gap}).T.reindex(ev)
    a2.errorbar(x + o, st[0], yerr=[st[0] - st[1], st[2] - st[0]], fmt=mk, color=col, ms=5.5, mec="white", mew=0.7,
                elinewidth=1.0, capsize=2, label=lab)
a2.axhline(0, color=INK2, lw=0.8)
a2.set_ylabel("Excess $J-7.85K$ over\nARC-MEO (warm) (%)"); a2.grid(axis="y"); a2.set_axisbelow(True)
labels = [e.replace("Combined Disturbance", "Combined").replace("Three-Base Outage", "3-base out").replace("Two-Base Outage", "2-base out")
          .replace("Severe Combined", "Severe comb.") for e in ev]
a2.set_xticks(x, labels, rotation=35, ha="right")
save(fig, "FigR3_replanning")

# ------------------------------------------------------------------ Fig R4: tightness
S8 = pd.read_csv(A / "S8_all_runs.csv")
lev = ["L0 nominal", "L1 x0.80", "L2 x0.70", "L3 x0.65"]; fac = [1.0, 0.8, 0.7, 0.65]
ms8 = [("ARC-MEO v5", "ARC-MEO", BLUE, "o"), ("Standard ALNS (equal FE)", "Std. ALNS (equal FE)", ORANGE, "s"),
       ("Standard ALNS (equal time)", "Std. ALNS (equal time)", MAGENTA, "v"), ("Standard ALNS (10x budget)", "Std. ALNS (10x budget)", YELLOW, "D"),
       ("OR-Tools two-stage (equal time)", "OR-Tools (equal time)", AQUA, "^")]
fig, axes = plt.subplots(1, 2, figsize=(7.16, 2.35), sharey=True, gridspec_kw=dict(wspace=0.08))
for ax, n in zip(axes, (104, 156)):
    for k, (m, lab, col, mk) in enumerate(ms8):
        g = S8[(S8.task_count == n) & (S8.method == m)].groupby("tightness").feasible.mean().reindex(lev) * 100
        ax.plot(np.array(fac) + (k - 2) * 0.004, g.values, mk + "-", color=col, ms=5.5, mec="white", mew=0.7, lw=1.4, label=lab)
    ax.set_xticks(fac, ["1.00", "0.80", "0.70", "0.65"]); ax.invert_xaxis()
    ax.set_xlabel("Battery and sortie limit factor"); ax.set_title(f"({'ab'[n == 156]}) Locust Ridge, $N={n}$", loc="left")
    ax.grid(axis="y"); ax.set_axisbelow(True)
axes[0].set_ylabel("Feasible runs (%)"); axes[0].set_ylim(-5, 108)
axes[1].legend(loc="lower left", frameon=False)
save(fig, "FigR4_tightness")
print("figures written to", OUT)

# ------------------------------------------------------------------ Fig R2 (main text): panel (a) only, single column
fig, ax = plt.subplots(figsize=(3.5, 2.1))
for d, key, lab, col, mk, groups in (
        (S2, K2, "Held-out zones (S2)", BLUE, "^", "bins"),
        (S1, K16, "Locust Ridge (S1)", ORANGE, "o", "N"),
        (S6, K16, "Bear Creek (S6)", AQUA, "s", "N")):
    j = paired(d, key, "Standard ALNS (equal time)")
    b = j[(j.feasible == 1) & (j.feasible_o == 1)].copy()
    b["imp"] = 100 * (b.var_o - b["var"]) / b.var_o
    xs, ms, los, his = [], [], [], []
    grp = [(b[(b.task_count >= lo_) & (b.task_count <= hi_)]) for lo_, hi_ in bins] if groups == "bins" else [g for _, g in b.groupby("task_count")]
    for g in grp:
        m, l, h = boot_ci(g.imp); xs.append(g.task_count.median()); ms.append(m); los.append(l); his.append(h)
    ms = np.array(ms)
    ax.errorbar(xs, ms, yerr=[ms - np.array(los), np.array(his) - ms], fmt=mk + "-", color=col, ms=6, mec="white",
                mew=0.8, lw=1.6, elinewidth=1.1, capsize=2.5, label=lab)
ax.axhline(0, color=INK2, lw=0.8)
ax.set_xlabel("Number of tasks $N$"); ax.set_ylabel("Mean improvement over\nequal-time std. ALNS (%)")
ax.grid(axis="y"); ax.set_axisbelow(True); ax.legend(loc="upper left", frameon=False)
save(fig, "FigR2_scale_effect_main")
