"""Convergence figures from results/convergence/traces (descriptive).

Fig. A  median best-so-far gap (%) to the best plan found by any method in the same run, versus evaluator
        calls / N, one panel per instance, all seven methods (IQR band for ARC-MEO v5 and standard ALNS).
Fig. B  the same versus wall-clock seconds for ARC-MEO v5, v5 without current and standard ALNS
        (anytime view behind the equal-time comparison).
Also checks that every trace ends at the method's reported result and that the final values equal the
authoritative revision run.
"""
from __future__ import annotations

import glob
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# fixed categorical order (validated reference palette, light mode); line styles as secondary encoding
STYLE = {
    "ARC-MEO v5": ("#2a78d6", "-", 2.0),
    "v5 without current": ("#eb6834", "--", 1.6),
    "Standard ALNS (equal FE)": ("#1baf7a", "-.", 1.6),
    "ANS (native operators)": ("#eda100", ":", 1.6),
    "Grounded Memetic GA-VND": ("#e87ba4", (0, (5, 1, 1, 1)), 1.4),
    "Memetic GA-VND": ("#008300", (0, (3, 1)), 1.4),
    "DGA": ("#6250d6", (0, (1, 2)), 1.4),
}
LABEL = {"Standard ALNS (equal FE)": "Standard ALNS"}
TITLE = {("locust_ridge", 104): "Locust Ridge, N = 104", ("locust_ridge", 156): "Locust Ridge, N = 156",
         ("bear_creek", 192): "Bear Creek, N = 192", ("north_sky_river__z5", 104): "North Sky River z5, N = 104"}


def step_values(tr, grid, col):
    x = tr[col].to_numpy(); y = tr["best_objective"].to_numpy()
    idx = np.searchsorted(x, grid, side="right") - 1
    out = np.where(idx >= 0, y[np.clip(idx, 0, None)], np.nan)
    return out


def main(out: Path, authoritative: Path | None = None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    files = sorted(glob.glob(str(out / "traces" / "*.csv")))
    if not files:
        print("no traces"); return
    d = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    fig_dir = out / "figures"; fig_dir.mkdir(exist_ok=True)
    fin = d[d.get("final", 0) == 1]
    report = [f"traces: {len(files)} runs; trace ends at reported result: {int(fin.trace_matches_result.sum())}/{len(fin)}"]
    if authoritative is not None and authoritative.exists():
        a = pd.concat([pd.read_csv(f) for st in ("S1", "S2", "S6") for f in glob.glob(str(authoritative / st / "*.csv"))])
        j = fin.merge(a[["seed", "method", "objective"]], on=["seed", "method"], how="inner")
        same = int(np.isclose(j.best_objective, j.objective, rtol=0, atol=1e-9).sum())
        report.append(f"final values equal to the authoritative run: {same}/{len(j)}")
    tr = d[d.get("final", 0) != 1].copy()
    best_run = fin.groupby("seed").best_objective.min()
    tr["gap"] = 0.0
    plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                         "grid.color": "#e6e5e1", "grid.linewidth": 0.6, "axes.edgecolor": "#8a8984",
                         "axes.labelcolor": "#2b2b2a", "xtick.color": "#52514e", "ytick.color": "#52514e"})
    groups = list(tr.groupby(["site", "task_count"]))
    for xcol, fname, methods, xlabel in (
            ("eval_call", "convergence_evaluations", list(STYLE), "evaluator calls / N"),
            ("time_s", "convergence_time", ["ARC-MEO v5", "v5 without current", "Standard ALNS (equal FE)"], "wall-clock time (s)")):
        fig, axes = plt.subplots(1, len(groups), figsize=(3.0 * len(groups), 2.6), squeeze=False)
        for ax, ((site, n), g) in zip(axes[0], groups):
            xmax = g[xcol].max() if xcol == "time_s" else g.eval_call.max()
            grid = np.linspace(0, xmax, 300)
            for m in methods:
                gm = g[g.method == m]
                if gm.empty:
                    continue
                curves = []
                for seed, t in gm.groupby("seed"):
                    v = step_values(t.sort_values(xcol), grid, xcol)
                    curves.append(100 * (v - best_run[seed]) / abs(best_run[seed]))
                c = np.vstack(curves)
                med = np.nanmedian(c, axis=0)
                col, ls, lw = STYLE[m]
                xs = grid / n if xcol == "eval_call" else grid
                ax.plot(xs, np.maximum(med, 1e-3), color=col, ls=ls, lw=lw, label=LABEL.get(m, m))
                if m in ("ARC-MEO v5", "Standard ALNS (equal FE)"):
                    lo, hi = np.nanpercentile(c, 25, axis=0), np.nanpercentile(c, 75, axis=0)
                    ax.fill_between(xs, np.maximum(lo, 1e-3), np.maximum(hi, 1e-3), color=col, alpha=0.12, lw=0)
            ax.set_yscale("log"); ax.set_title(TITLE.get((site, n), f"{site}, N = {n}"), fontsize=8.5, color="#0b0b0b")
            ax.set_xlabel(xlabel)
        axes[0][0].set_ylabel("gap to best found in run (%)")
        h, l = axes[0][0].get_legend_handles_labels()
        fig.legend(h, l, loc="lower center", ncol=min(7, len(l)), frameon=False, bbox_to_anchor=(0.5, -0.02), fontsize=7.5)
        fig.tight_layout(rect=(0, 0.1, 1, 1))
        for ext in ("pdf", "png"):
            fig.savefig(fig_dir / f"{fname}.{ext}", dpi=300, bbox_inches="tight")
        plt.close(fig)
    (out / "figures" / "CHECKS.txt").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report), flush=True)
    print(f"figures in {fig_dir}", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
