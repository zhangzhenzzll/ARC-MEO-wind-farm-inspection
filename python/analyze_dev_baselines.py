import glob, sys
import numpy as np, pandas as pd
from scipy.stats import wilcoxon
d = pd.concat([pd.read_csv(f) for f in glob.glob(sys.argv[1] + "/*.csv")])
key = ["task_count", "layout_variant", "run"]
p = d.pivot_table(index=key, columns="method", values="objective")
t = d.pivot_table(index=key, columns="method", values="runtime_s")
p = p.dropna(); t = t.loc[p.index]
print("blocks:", len(p))
print("mean objective / runtime by scale:")
print(pd.concat({"J": p.groupby(level=0).mean(), "time_s": t.groupby(level=0).mean()}, axis=1).round(3).T.to_string())
ref = "ARC-MEO v4"
for c in [m for m in p.columns if m != ref]:
    for scope, s in [("all", p)] + [(n, p.loc[n]) for n in sorted(p.index.get_level_values(0).unique())]:
        x = s[c] - s[ref]; w, l = int((x > 1e-9).sum()), int((x < -1e-9).sum())
        pv = wilcoxon(x).pvalue if w + l else 1.0
        print(f"v4 vs {c:28s} N={scope!s:4s} v4 wins {w:2d} losses {l:2d} mean(other-v4)={x.mean():+.4f} p={pv:.3g}")
