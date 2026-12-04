"""ARC-MEO v5 mechanism schematic. Usage: python make_mechanism_fig.py <out dir>"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": "DejaVu Sans", "mathtext.fontset": "dejavusans", "pdf.fonttype": 42})
NAVY, TEAL, CORAL = "#22476b", "#22a08a", "#e0704f"
NAVY_L, TEAL_L, CORAL_L = "#eef3f8", "#eaf6f3", "#fcefea"
INK, INK2 = "#1b1b1b", "#4d4c48"

fig = plt.figure(figsize=(7.16, 2.35))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 100); ax.set_ylim(0, 33); ax.axis("off")


def panel(x, w, title, col, light):
    ax.add_patch(FancyBboxPatch((x, 8.2), w, 23.3, boxstyle="round,pad=0,rounding_size=1.2", fc=light, ec=col, lw=1.0))
    ax.add_patch(FancyBboxPatch((x, 27.6), w, 3.9, boxstyle="round,pad=0,rounding_size=1.2", fc=col, ec=col, lw=1.0))
    ax.add_patch(Rectangle((x, 27.6), w, 1.5, fc=col, ec=col, lw=0))
    ax.text(x + w / 2, 29.55, title, ha="center", va="center", color="white", fontsize=8.2, fontweight="bold")


W = 30.5
xs = [1.0, 34.75, 68.5]
panel(xs[0], W, "1  CANONICAL MISSIONS", NAVY, NAVY_L)
panel(xs[1], W, "2  TASK-LEVEL CURRENT", TEAL, TEAL_L)
panel(xs[2], W, "3  EVOLVE AND AUDIT", CORAL, CORAL_L)
for x0 in (xs[0] + W, xs[1] + W):
    ax.add_patch(FancyArrowPatch((x0 + 0.5, 19.5), (x0 + 3.2, 19.5), arrowstyle="-|>", mutation_scale=9, color=INK2, lw=1.1))

# ---- panel 1: two routes from two supports
for k, (y, col) in enumerate(((23.3, NAVY), (18.6, TEAL))):
    pts = np.array([[5.2, y], [10, y + 1.3], [14, y - 0.6], [18, y + 1.0], [22, y - 0.4], [26.5, y + 0.6]])
    ax.plot(pts[:, 0], pts[:, 1], color=col, lw=1.6, zorder=2)
    ax.add_patch(FancyBboxPatch((3.2, y - 0.9), 2.2, 1.8, boxstyle="round,pad=0,rounding_size=0.3", fc=col, ec=col, zorder=3))
    ax.scatter(pts[1:, 0], pts[1:, 1], s=26, fc="white", ec=col, lw=1.2, zorder=4)
ax.text(16.25, 13.9, r"$\mathcal{X}_i=\{(\pi_k,s_k):k\in\mathcal{U}\}$", ha="center", va="center", fontsize=8.6, color=INK)
ax.text(16.25, 11.0, "supports, assignment, visit order;\n" r"$|\pi_k|=Q$, distinct connected $s_k$", ha="center",
        va="center", fontsize=6.6, color=INK2, linespacing=1.25)
ax.text(29.4, 26.4, "grounded $P$", ha="right", va="center", fontsize=6.4, color="#7a5b00",
        bbox=dict(boxstyle="round,pad=0.25", fc="#fbefc4", ec="none"))

# ---- panel 2: cost matrix and current
x0 = xs[1]
cm = np.array([[.2, .7, .5, .9], [.8, .3, .6, .4], [.5, .9, .2, .7], [.6, .4, .8, .3], [.3, .6, .4, .8]])
cell = 1.45
for r in range(cm.shape[0]):
    for c in range(cm.shape[1]):
        ax.add_patch(Rectangle((x0 + 2.0 + c * cell, 26.0 - (r + 1) * cell), cell, cell,
                               fc=plt.cm.Greens(0.15 + 0.7 * cm[r, c]), ec="white", lw=0.8))
ax.add_patch(Rectangle((x0 + 2.0 + 0 * cell, 26.0 - 3 * cell), cell, cell, fc="none", ec=NAVY, lw=1.4))
ax.add_patch(Rectangle((x0 + 2.0 + 2 * cell, 26.0 - 3 * cell), cell, cell, fc="none", ec=CORAL, lw=1.4))
ax.text(x0 + 2.0 + 2 * cell, 26.0 - 5 * cell - 0.4, r"$c_{st}$ (rows $t$, cols $s$)", ha="center", va="top", fontsize=5.8, color=INK2)
ax.text(x0 + 9.0, 23.6, r"$c_{st}=\frac{E_{st}+E_{ts}}{10^5}+\frac{0.8}{R_{st}}+12\,\mathbb{1}[R_{st}<R_{\min}]$", fontsize=6.2,
        color=INK, va="center")
ax.text(x0 + 9.0, 20.9, r"$w_i(t)=0.35+0.65\,u_{i,k(t)}/\max u$", fontsize=6.4, color=INK, va="center")
ax.text(x0 + W / 2, 15.9, r"$g_{ij}(t)=w_i(t)\,[c_{s_i(t)t}-c_{s_j(t)t}]_+\,\mathbb{1}[s_i(t)\neq s_j(t)]$",
        ha="center", va="center", fontsize=7.2, color="#0d6b5a")
ax.text(x0 + W / 2, 12.6, "resource saving if receiver $i$ adopts\ndonor $j$'s support for task $t$",
        ha="center", va="center", fontsize=6.6, color=INK2, linespacing=1.25)
ax.text(x0 + W / 2, 9.6, r"uniform donor $j$; $g$ updated every generation", ha="center", va="center",
        fontsize=6.4, color=INK2)

# ---- panel 3
x0 = xs[2]
lines = [
    (r"CRR: remove $q$ tasks $\propto g_{ij}(t)+\epsilon$, regret-2", 25.2, 6.6, INK),
    (r"support copy / cluster transfer: $t\propto g_{ij}(t)$", 23.1, 6.6, INK),
    (r"$p_o=(1-\lambda)\,p^{\mathrm{struct}}_o+\lambda\,\tilde\chi_o$,  $\lambda=0.25+0.55\tau$", 20.6, 6.6, INK),
]
for s, y, fs, c in lines:
    ax.text(x0 + 1.4, y, s, fontsize=fs, color=c, va="center")
ax.text(x0 + W / 2, 17.6, "CRR share 0.5 + five native operators", ha="center", va="center", fontsize=6.6, color="#8a3b20",
        bbox=dict(boxstyle="round,pad=0.35", fc="#f7d9cd", ec="none"))
ax.text(x0 + W / 2, 14.6, r"$\mathcal{Y}=o(\mathcal{X}_i,\mathcal{X}_j)\ \longrightarrow\ \mathrm{Eval}\ \longrightarrow\ (J,V)$",
        ha="center", va="center", fontsize=7.6, color=INK)
ax.text(x0 + W / 2, 11.9, r"$\mathcal{P}\leftarrow$ select 0.70 quality + 0.30 diversity", ha="center", va="center",
        fontsize=6.8, color="#0d6b5a")
ax.text(x0 + W / 2, 9.5, r"VND $\leq0.09F$;  stagnation 9 $\Rightarrow$ restart", ha="center", va="center",
        fontsize=6.3, color=INK2)

# ---- loop
ax.add_patch(FancyArrowPatch((xs[2] + W - 2, 8.2), (xs[2] + W - 2, 3.2), arrowstyle="-", color=NAVY, lw=1.1))
ax.add_patch(FancyArrowPatch((xs[2] + W - 2, 3.2), (xs[0] + 3, 3.2), arrowstyle="-", color=NAVY, lw=1.1))
ax.add_patch(FancyArrowPatch((xs[0] + 3, 3.2), (xs[0] + 3, 8.0), arrowstyle="-|>", mutation_scale=9, color=NAVY, lw=1.1))
ax.text(50, 3.2, r"every complete evaluation: $f\leftarrow f+1$, stop at $f=F$", ha="center", va="center", fontsize=7.0,
        color=INK, bbox=dict(boxstyle="round,pad=0.4,rounding_size=1.0", fc="white", ec=INK2, lw=0.7))
fig.savefig(OUT / "Fig00_ARC_MEO_mechanism_v5.pdf")
fig.savefig(OUT / "Fig00_ARC_MEO_mechanism_v5.png", dpi=220)
print("ok")
