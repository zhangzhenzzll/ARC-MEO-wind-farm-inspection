#!/usr/bin/env python3
"""Analysis of S9 (protocol/CURRENT_CONFIRMATORY_S9_PROTOCOL.md, section 5).

    python python/analyze_current_confirmatory_v3.py [results/current_confirmatory_v3]

Primary family (Holm over 2): ARC-MEO v5 vs v5 without current at 10 % budget (H1) and at 100 % budget (H2);
paired unit = block; quality on blocks where both are feasible; two-sided Wilcoxon signed-rank on the
objective difference (the same statistic as the current family of analyze_v3.py); direction from the
sign; feasibility by exact McNemar on discordant pairs.  Effect: variable part J - 7.85 K.
Secondary (descriptive, not tested for confirmation): by task-count band, by site, sign tests, Hodges-Lehmann.
Writes S9_current_primary.csv, S9_current_secondary.csv, S9_blocks_status.csv and S9_SUMMARY.md.
"""
from __future__ import annotations

import glob
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest, rankdata, wilcoxon

CONST = 7.85
PAIRS = {"H1 current @10%": ("ARC-MEO v5 @10%", "v5 without current @10%"),
         "H2 current @100%": ("ARC-MEO v5", "v5 without current")}
KEY = ["instance_id", "run"]


def md(df, index=False):
    d = df.reset_index() if index else df
    f = lambda v: f"{v:.4g}" if isinstance(v, (float, np.floating)) else str(v)
    out = ["| " + " | ".join(map(str, d.columns)) + " |", "|" + "---|" * len(d.columns)]
    out += ["| " + " | ".join(f(v) for v in r) + " |" for r in d.itertuples(index=False)]
    return "\n".join(out)


def holm(p):
    p = np.asarray(p, float); o = np.argsort(p); adj = np.empty_like(p); run = 0.0
    for j, i in enumerate(o):
        run = max(run, min(1.0, (len(p) - j) * p[i])); adj[i] = run
    return adj


def rank_biserial(x):
    x = x[np.abs(x) > 1e-12]
    if not len(x):
        return 0.0
    r = rankdata(np.abs(x))
    return float((r[x > 0].sum() - r[x < 0].sum()) / r.sum())


def hodges_lehmann(x):
    x = np.asarray(x, float)
    if len(x) == 0:
        return float("nan")
    w = (x[:, None] + x[None, :]) / 2
    return float(np.median(w[np.triu_indices(len(x))]))


def paired(df, ref, oth):
    P = lambda c: df.pivot_table(index=KEY, columns="method", values=c)
    obj, fe, var = P("objective"), P("feasible"), P("var")
    if ref not in obj or oth not in obj:
        return None
    both = (fe[ref] == 1) & (fe[oth] == 1)
    a, b = int(((fe[ref] == 1) & (fe[oth] == 0)).sum()), int(((fe[ref] == 0) & (fe[oth] == 1)).sum())
    x = (obj[oth] - obj[ref])[both]                      # > 0: the current helps
    rel = 100 * ((var[oth] - var[ref]) / var[oth])[both]
    w, l = int((x > 1e-9).sum()), int((x < -1e-9).sum())
    return dict(blocks=len(obj), both_feasible=int(both.sum()), feasible_only_current=a, feasible_only_without=b,
                p_feasibility=binomtest(a, a + b).pvalue if a + b else 1.0,
                current_better=w, without_better=l, ties=int(both.sum()) - w - l,
                p=wilcoxon(x).pvalue if w + l else 1.0, rank_biserial=rank_biserial(x.values),
                p_sign=binomtest(w, w + l).pvalue if w + l else 1.0,
                var_part_impr_median_pct=float(rel.median()), var_part_impr_mean_pct=float(rel.mean()),
                var_part_impr_HL_pct=hodges_lehmann(rel.values), objective_diff_mean=float(x.mean()))


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "results/current_confirmatory_v3")
    fs = sorted(glob.glob(str(folder / "blocks" / "*.csv")))
    if not fs:
        raise SystemExit(f"no block files in {folder / 'blocks'}")
    df = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
    status = df.groupby(KEY + ["site", "zone"], dropna=False).status.first().reset_index()
    status.to_csv(folder / "S9_blocks_status.csv", index=False)
    d = df[df.status == "included"].copy()
    d["var"] = d.objective - CONST * d.uav_count
    rows = []
    for h, (ref, oth) in PAIRS.items():
        r = paired(d, ref, oth)
        if r:
            rows.append({"hypothesis": h, "ref": ref, "comparator": oth, **r})
    prim = pd.DataFrame(rows)
    prim["p_holm"] = holm(prim.p.values)
    prim["confirmed"] = (prim.p_holm < 0.05) & (prim.current_better > prim.without_better)
    prim.to_csv(folder / "S9_current_primary.csv", index=False)
    sec = []
    d["band"] = pd.cut(d.task_count, [99, 130, 160, 1000], labels=["100-130", "131-160", ">160"])
    for h, (ref, oth) in PAIRS.items():
        for col in ("band", "site"):
            for g, sub in d.groupby(col, observed=True):
                r = paired(sub, ref, oth)
                if r and r["both_feasible"]:
                    sec.append({"hypothesis": h, "by": col, "group": str(g), **r})
    secd = pd.DataFrame(sec)
    secd.to_csv(folder / "S9_current_secondary.csv", index=False)
    rt = d.groupby("method").agg(runtime_s=("runtime_s", "mean"), feasible_rate=("feasible", "mean"))
    with open(folder / "S9_SUMMARY.md", "w", encoding="utf-8") as fh:
        fh.write("# S9 confirmatory test of the task-level current (N >= 100)\n\n")
        fh.write(f"Registered blocks: {len(status)}; included: {int((status.status == 'included').sum())}; "
                 f"excluded: {int((status.status != 'included').sum())}\n\n")
        cols = ["hypothesis", "both_feasible", "current_better", "without_better", "ties", "p", "p_holm", "p_sign",
                "rank_biserial", "var_part_impr_median_pct", "var_part_impr_mean_pct", "var_part_impr_HL_pct",
                "feasible_only_current", "feasible_only_without", "p_feasibility", "confirmed"]
        fh.write(md(prim[cols]) + "\n\n## Secondary (descriptive)\n\n")
        if len(secd):
            fh.write(md(secd[["hypothesis", "by", "group", "both_feasible", "current_better", "without_better", "p",
                              "var_part_impr_median_pct", "var_part_impr_mean_pct"]]))
        fh.write("\n\n## Runtime and feasibility by method\n\n" + md(rt, index=True) + "\n")
    pd.set_option("display.width", 220)
    print(prim[cols].round(4).to_string(index=False))
    print(f"written: {folder / 'S9_SUMMARY.md'}")


if __name__ == "__main__":
    main()
