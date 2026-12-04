#!/usr/bin/env python3
"""Analysis of S11 (protocol/ALNS_CONFIRMATORY_S11_PROTOCOL.md, section 5).

    python python/analyze_alns_confirmatory_v3.py [results/alns_confirmatory_v3]

Primary (single test): ARC-MEO v5 vs Standard ALNS (equal time), H1.  Secondary: vs Standard ALNS (equal FE), H2;
feasibility (exact McNemar); energy, makespan and peak battery utilisation at equal time (Wilcoxon, uncorrected);
results by site and by task count; runtime.  Paired unit = block; quality on blocks where both are feasible;
two-sided Wilcoxon signed-rank on the objective difference (comparator - ARC-MEO); effect on J - 7.85 K.
Writes S11_alns_primary.csv, S11_alns_secondary.csv, S11_blocks_status.csv and S11_SUMMARY.md.
"""
from __future__ import annotations

import glob
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest, rankdata, wilcoxon

CONST = 7.85
REF = "ARC-MEO v5"
PAIRS = {"H1 equal time (primary)": "Standard ALNS (equal time)", "H2 equal FE (secondary)": "Standard ALNS (equal FE)"}
KEY = ["instance_id", "run"]


def md(df, index=False):
    d = df.reset_index() if index else df
    f = lambda v: f"{v:.4g}" if isinstance(v, (float, np.floating)) else str(v)
    out = ["| " + " | ".join(map(str, d.columns)) + " |", "|" + "---|" * len(d.columns)]
    out += ["| " + " | ".join(f(v) for v in r) + " |" for r in d.itertuples(index=False)]
    return "\n".join(out)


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


def paired(df, oth):
    P = lambda c: df.pivot_table(index=KEY, columns="method", values=c)
    obj, fe, var = P("objective"), P("feasible"), P("var")
    if REF not in obj or oth not in obj:
        return None
    en, mk, pk = P("energy_kJ"), P("makespan_min"), P("max_battery_util")
    both = (fe[REF] == 1) & (fe[oth] == 1)
    a, b = int(((fe[REF] == 1) & (fe[oth] == 0)).sum()), int(((fe[REF] == 0) & (fe[oth] == 1)).sum())
    x = (obj[oth] - obj[REF])[both]                      # > 0: ARC-MEO better
    rel = 100 * ((var[oth] - var[REF]) / var[oth])[both]
    w, l = int((x > 1e-9).sum()), int((x < -1e-9).sum())
    out = dict(blocks=len(obj), both_feasible=int(both.sum()), feasible_only_arcmeo=a, feasible_only_alns=b,
               p_feasibility=binomtest(a, a + b).pvalue if a + b else 1.0,
               arcmeo_better=w, alns_better=l, ties=int(both.sum()) - w - l,
               p=wilcoxon(x).pvalue if w + l else 1.0, rank_biserial=rank_biserial(x.values),
               p_sign=binomtest(w, w + l).pvalue if w + l else 1.0,
               var_part_impr_median_pct=float(rel.median()), var_part_impr_mean_pct=float(rel.mean()),
               var_part_impr_HL_pct=hodges_lehmann(rel.values))
    for name, M in (("energy_kJ", en), ("makespan_min", mk), ("peak_battery_util", pk)):
        dlt = (M[oth] - M[REF])[both]                    # > 0: ARC-MEO lower
        nz = dlt[np.abs(dlt) > 1e-12]
        out[f"{name}_saving_mean"] = float(dlt.mean())
        out[f"{name}_arcmeo_lower"] = int((dlt > 1e-12).sum())
        out[f"{name}_arcmeo_higher"] = int((dlt < -1e-12).sum())
        out[f"{name}_p"] = wilcoxon(nz).pvalue if len(nz) else 1.0
    out["energy_saving_pct_mean"] = float(100 * ((en[oth] - en[REF]) / en[oth])[both].mean())
    return out


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "results/alns_confirmatory_v3")
    fs = sorted(glob.glob(str(folder / "blocks" / "*.csv")))
    if not fs:
        raise SystemExit(f"no block files in {folder / 'blocks'}")
    df = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
    status = df.groupby(KEY + ["site", "zone"], dropna=False).status.first().reset_index()
    status.to_csv(folder / "S11_blocks_status.csv", index=False)
    d = df[df.status == "included"].copy()
    d["var"] = d.objective - CONST * d.uav_count
    rows = []
    for h, oth in PAIRS.items():
        r = paired(d, oth)
        if r:
            rows.append({"hypothesis": h, "comparator": oth, **r})
    prim = pd.DataFrame(rows)
    prim["confirmed"] = [(h.startswith("H1") and p < 0.05 and w > l) for h, p, w, l in
                         zip(prim.hypothesis, prim.p, prim.arcmeo_better, prim.alns_better)]
    prim.to_csv(folder / "S11_alns_primary.csv", index=False)
    sec = []
    d["band"] = d.task_count.astype(int).astype(str)
    for h, oth in PAIRS.items():
        for col in ("band", "site"):
            for g, sub in d.groupby(col, observed=True):
                r = paired(sub, oth)
                if r and r["both_feasible"]:
                    sec.append({"hypothesis": h, "by": col, "group": str(g), **r})
    secd = pd.DataFrame(sec)
    secd.to_csv(folder / "S11_alns_secondary.csv", index=False)
    rt = d.groupby("method").agg(runtime_s=("runtime_s", "mean"), evaluations=("evaluations", "mean"),
                                 feasible_rate=("feasible", "mean"))
    cols = ["hypothesis", "both_feasible", "arcmeo_better", "alns_better", "ties", "p", "p_sign", "rank_biserial",
            "var_part_impr_median_pct", "var_part_impr_mean_pct", "var_part_impr_HL_pct", "feasible_only_arcmeo",
            "feasible_only_alns", "p_feasibility", "energy_kJ_saving_mean", "energy_saving_pct_mean", "energy_kJ_p",
            "makespan_min_saving_mean", "makespan_min_p", "peak_battery_util_saving_mean", "peak_battery_util_p",
            "confirmed"]
    with open(folder / "S11_SUMMARY.md", "w", encoding="utf-8") as fh:
        fh.write("# S11 confirmatory test of the advantage over standard ALNS (N >= 100)\n\n")
        fh.write(f"Specified blocks: {len(status)}; included: {int((status.status == 'included').sum())}; "
                 f"excluded: {int((status.status != 'included').sum())}\n\n")
        fh.write(md(prim[cols]) + "\n\n## Secondary (descriptive)\n\n")
        if len(secd):
            fh.write(md(secd[["hypothesis", "by", "group", "both_feasible", "arcmeo_better", "alns_better", "p",
                              "var_part_impr_median_pct", "var_part_impr_mean_pct", "energy_kJ_saving_mean"]]))
        fh.write("\n\n## Runtime and feasibility by method\n\n" + md(rt, index=True) + "\n")
    pd.set_option("display.width", 250)
    print(prim[cols].round(4).T.to_string())
    print(f"written: {folder / 'S11_SUMMARY.md'}")


if __name__ == "__main__":
    main()
