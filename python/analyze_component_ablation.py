"""Analysis of the component ablation (registered in protocol/COMPONENT_ABLATION_PREREGISTRATION.md)."""
from __future__ import annotations

import glob
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata, wilcoxon

ABL = ["no CRR current", "no branch current", "no CRR operator", "no operator credit", "no structural coupling",
       "no diversity survivor rule", "no elite VND"]
KEY = ["task_count", "layout_variant", "run"]


def holm(p):
    p = np.asarray(p, float); m = len(p); o = np.argsort(p); adj = np.empty(m); run = 0.0
    for i, j in enumerate(o):
        run = max(run, (m - i) * p[j]); adj[j] = min(1.0, run)
    return adj


def rb(x):
    x = x[np.abs(x) > 1e-12]
    if not len(x):
        return 0.0
    r = rankdata(np.abs(x)); return float((r[x > 0].sum() - r[x < 0].sum()) / r.sum())


def family(d, ref="v5 copy"):
    w = d.pivot_table(index=KEY, columns="method", values="objective")
    v = d.assign(var=d.objective - 7.85 * d.uav_count).pivot_table(index=KEY, columns="method", values="var")
    e = d.pivot_table(index=KEY, columns="method", values="energy_kJ")
    rows = []
    for o in ABL:
        x = (w[o] - w[ref]).dropna()                     # > 0: removing the component makes the plan worse
        win, loss = int((x > 1e-9).sum()), int((x < -1e-9).sum())
        rows.append({"removed component": o, "blocks": len(x), "v5_better": win, "ties": len(x) - win - loss,
                     "ablation_better": loss, "p": wilcoxon(x).pvalue if win + loss else 1.0, "rank_biserial": round(rb(x.values), 3),
                     "var_part_change_median_pct": round(float(((v[o] - v[ref]) / v[o].abs()).median() * 100), 3),
                     "energy_change_kJ_mean": round(float((e[o] - e[ref]).mean()), 1)})
    r = pd.DataFrame(rows); r["p_holm"] = holm(r.p.values)
    r["verdict"] = np.where((r.p_holm < 0.05) & (r.v5_better > r.ablation_better), "component helps",
                   np.where((r.p_holm < 0.05) & (r.v5_better < r.ablation_better), "component hurts", "no detectable effect"))
    return r


def md(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, row in df.iterrows():
        out.append("| " + " | ".join(f"{x:.3g}" if isinstance(x, float) else str(x) for x in row.values) + " |")
    return "\n".join(out)


def main(out: Path, authoritative: Path | None = None):
    files = sorted(glob.glob(str(out / "S*" / "*.csv")))
    if not files:
        print("no ablation results"); return
    d = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    (out / "analysis").mkdir(exist_ok=True)
    d.to_csv(out / "analysis" / "all_runs.csv", index=False)
    lines = ["# Component ablation of ARC-MEO v5 (equal evaluations)", ""]
    # integrity: the copy must reproduce the authoritative ARC-MEO v5 results
    if authoritative is not None and authoritative.exists():
        ok = tot = 0
        for stage in ("S1", "S6"):
            fs = glob.glob(str(authoritative / stage / "*.csv"))
            if not fs:
                continue
            a = pd.concat([pd.read_csv(f) for f in fs])
            for frac, m in (("100%", "ARC-MEO v5"), ("10%", "ARC-MEO v5 @10%")):
                ref = a[a.method == m].set_index("seed").objective
                cp = d[(d.stage == stage) & (d.method == "v5 copy") & (d.budget_fraction == frac)].set_index("seed").objective
                j = pd.concat([ref, cp], axis=1, keys=["auth", "copy"]).dropna()
                ok += int(np.isclose(j["auth"], j["copy"], rtol=0, atol=1e-9).sum()); tot += len(j)
        lines += [f"Integrity: 'v5 copy' reproduces the authoritative ARC-MEO v5 result in {ok}/{tot} block-budget pairs.", ""]
        print(lines[-2], flush=True)
    for stage in ("S1", "S6"):
        for frac in ("100%", "10%"):
            dd = d[(d.stage == stage) & (d.budget_fraction == frac)]
            if dd.empty:
                continue
            r = family(dd)
            tag = "PRIMARY" if (stage, frac) == ("S1", "100%") else "secondary"
            lines += [f"## {stage}, {frac} budget ({tag}; Holm over 7)", "", md(r), ""]
            r.to_csv(out / "analysis" / f"{stage}_{frac.replace('%', 'pct')}.csv", index=False)
            rows = []
            for n, g in dd.groupby("task_count"):
                rr = family(g); rr.insert(0, "N", n); rows.append(rr)
            byn = pd.concat(rows)[["N", "removed component", "blocks", "v5_better", "ties", "ablation_better", "p", "var_part_change_median_pct"]]
            lines += [f"### {stage}, {frac} budget, by N (descriptive, uncorrected)", "", md(byn), ""]
    rt = d.groupby(["stage", "budget_fraction", "method"]).runtime_s.median().round(2).reset_index()
    lines += ["## Median runtime (s)", "", md(rt), ""]
    (out / "analysis" / "ABLATION_SUMMARY.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out / 'analysis' / 'ABLATION_SUMMARY.md'}", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
