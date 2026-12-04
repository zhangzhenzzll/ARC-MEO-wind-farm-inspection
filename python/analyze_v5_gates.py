"""Evaluate the registered Phase-1 gates. usage: python analyze_v5_gates.py <results_dir>"""
import glob, sys
import numpy as np, pandas as pd
from scipy.stats import wilcoxon, rankdata

d = pd.concat([pd.read_csv(f) for f in glob.glob(sys.argv[1] + "/*.csv")])
key = ["task_count", "layout_variant", "run"]
p = d.pivot_table(index=key, columns="method", values="objective").dropna()
t = d.pivot_table(index=key, columns="method", values="runtime_s").loc[p.index]
fe = d.pivot_table(index=key, columns="method", values="feasible").loc[p.index]
print(f"complete blocks: {len(p)}")
r = p.apply(lambda row: pd.Series(rankdata(np.round(row.values, 9)), index=row.index), axis=1)
summary = pd.DataFrame({"mean_J": p.mean(), "mean_rank": r.mean(), "feasible": fe.mean(), "time_s": t.mean()})
print(summary.sort_values("mean_rank").round(4).to_string())
print("\nmean objective by scale:"); print(p.groupby(level=0).mean().round(3).T.to_string())


def cmp(a, b):
    x = p[b] - p[a]                     # > 0: a better
    w, l = int((x > 1e-9).sum()), int((x < -1e-9).sum())
    pv = wilcoxon(x).pvalue if w + l else 1.0
    by = {n: (int((x.loc[n] > 1e-9).sum()), int((x.loc[n] < -1e-9).sum())) for n in sorted(p.index.get_level_values(0).unique())}
    return w, l, pv, x.mean(), by


print()
res = {}
for a, b in [("ARC-MEO v5", "Standard ALNS (equal time)"), ("ARC-MEO v5", "Standard ALNS (equal FE)"),
             ("ARC-MEO v5", "v5 without current"), ("ARC-MEO v5", "ARC-MEO v4"), ("ARC-MEO v5", "ALNS (paper)")]:
    w, l, pv, m, by = cmp(a, b); res[b] = (w, l, pv, m)
    print(f"{a} vs {b:28s}: wins {w:2d} losses {l:2d}  mean({b}) - mean(v5) = {m:+.4f}  p = {pv:.3g}  by scale {by}")
w, l, pv, m = res["Standard ALNS (equal time)"]; w2, l2, pv2, m2 = res["Standard ALNS (equal FE)"]
g1 = (w > l) and (pv < 0.05) and (m > 0) and not ((l2 > w2) and (pv2 < 0.05))
w3, l3, pv3, m3 = res["v5 without current"]
g2 = (w3 > l3) and (pv3 < 0.05)
print(f"\nGATE 1 (beats standard ALNS at equal time, not worse at equal FE): {'PASS' if g1 else 'FAIL'}")
print(f"GATE 2 (beats v5 without current): {'PASS' if g2 else 'FAIL'}")
