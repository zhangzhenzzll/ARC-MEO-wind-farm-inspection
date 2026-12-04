"""Overlay corrected math labels on the draw.io export of the architecture figure and crop the white margins.
Usage: python fix_arch_labels.py <in.pdf> <out.pdf>
The export rendered two labels wrongly (MathJax treated '\\(' literally): L(s)={E,T,R,A_S} and X={(pi_k,s_k):k in U}."""
import io
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import pypdf

src, dst = sys.argv[1], sys.argv[2]
W, H = 1350.0, 810.0
plt.rcParams.update({"mathtext.fontset": "cm", "pdf.fonttype": 42})
fig = plt.figure(figsize=(W / 72, H / 72))
fig.patch.set_alpha(0)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
labels = [
    # (x0, x1, y0, y1 in PDF points, background, text colour, mathtext)
    (653.5, 746.5, 311.5, 327.0, "#eaf3f8", "#214f6b", r"$\mathcal{L}(s)=\{\mathbf{E},\mathbf{T},\mathbf{R},\mathbf{A}_{S}\}$"),
    (786.5, 876.0, 349.5, 363.5, "#ffffff", "#173b55", r"$\mathcal{X}=\{(\pi_k,s_k):k\in\mathcal{U}\}$"),
]
r = fig.canvas.get_renderer()
for x0, x1, y0, y1, bg, fg, txt in labels:
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=bg, ec="none", zorder=1))
    t = ax.text(x0 + 1.0, (y0 + y1) / 2, txt, color=fg, fontsize=11, va="center", ha="left", zorder=2)
    bb = t.get_window_extent(renderer=r)
    width_pt = bb.width * 72 / fig.dpi
    t.set_fontsize(11 * (x1 - x0 - 2.0) / width_pt)
buf = io.BytesIO(); fig.savefig(buf, format="pdf", transparent=True); buf.seek(0)
base = pypdf.PdfReader(src).pages[0]
over = pypdf.PdfReader(buf).pages[0]
base.merge_page(over)
# crop to the drawing (ink bounds measured on the export: x 332-1005, y 60-660 in PDF points) with a small margin
for box in (base.mediabox, base.cropbox):
    box.lower_left = (326, 52); box.upper_right = (1011, 666)
w = pypdf.PdfWriter(); w.add_page(base)
with open(dst, "wb") as f:
    w.write(f)
print("ok")
