"""S7: statistics for the revision run.  Writes CSV tables and RESULTS_SUMMARY.md.

Paired unit = block (same instance and seed).  Two-sided Wilcoxon signed-rank tests,
Holm correction within each pre-specified family, matched-pairs rank-biserial effect,
Friedman test over the methods compared at equal evaluations.  'Variable part' =
objective minus the constant terms 7.5 K + 0.35 K (unique support points).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import friedmanchisquare, rankdata, wilcoxon

REF = "ARC-MEO v5"
BASELINES = ["Standard ALNS (equal time)", "OR-Tools two-stage (equal time)", "Standard ALNS (equal FE)",
             "ANS (native operators)", "Grounded Memetic GA-VND", "Memetic GA-VND", "DGA"]
EQUAL_FE = ["ARC-MEO v5", "Standard ALNS (equal FE)", "ANS (native operators)", "Grounded Memetic GA-VND",
            "Memetic GA-VND", "DGA"]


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


def compare(df, key, ref, others, family):
    piv = df.pivot_table(index=key, columns="method", values="objective")
    var = df.assign(v=df.objective - 8.35 * df.uav_count).pivot_table(index=key, columns="method", values="v")
    eng = df.pivot_table(index=key, columns="method", values="energy_kJ")
    rows = []
    for o in others:
        if o not in piv or ref not in piv:
            continue
        s = piv[[ref, o]].dropna(); x = s[o] - s[ref]
        w, l = int((x > 1e-9).sum()), int((x < -1e-9).sum())
        p = wilcoxon(x).pvalue if w + l else 1.0
        vv = var.loc[s.index]; ee = eng.loc[s.index]
        rows.append({"family": family, "comparator": o, "blocks": len(x), "ref_wins": w, "ref_losses": l,
                     "ties": len(x) - w - l, "mean_diff_comparator_minus_ref": x.mean(),
                     "variable_part_improvement_pct": float(((vv[o] - vv[ref]) / vv[o].abs()).mean() * 100),
                     "energy_saving_kJ": float((ee[o] - ee[ref]).mean()), "rank_biserial": rank_biserial(x.values), "p": p})
    r = pd.DataFrame(rows)
    if len(r):
        r["p_holm"] = holm(r.p.values)
    return r


def overview(df, key):
    piv = df.pivot_table(index=key, columns="method", values="objective")
    cols = [m for m in EQUAL_FE if m in piv]
    full = piv[cols].dropna()
    ranks = full.apply(lambda row: pd.Series(rankdata(np.round(row.values, 9)), index=row.index), axis=1)
    g = df.groupby("method").agg(mean_objective=("objective", "mean"), feasible_rate=("feasible", "mean"),
                                 runtime_s=("runtime_s", "mean"), energy_kJ=("energy_kJ", "mean"),
                                 makespan_min=("makespan_min", "mean"))
    g["mean_rank_equal_FE"] = ranks.mean()
    strict = (full.values == full.min(axis=1).values[:, None]).sum(axis=0)
    g.loc[cols, "strict_best_equal_FE"] = [int(((full[c] < full.drop(columns=c).min(axis=1) - 1e-9)).sum()) for c in cols]
    fr = friedmanchisquare(*[full[c] for c in cols]) if len(cols) > 2 and len(full) > 2 else None
    return g.sort_values("mean_rank_equal_FE"), fr, len(full)


def md_table(df, index=True):
    """Markdown table without the optional 'tabulate' dependency."""
    d = df.reset_index() if index else df
    fmt = lambda v: f"{v:.4g}" if isinstance(v, (float, np.floating)) else str(v)
    lines = ["| " + " | ".join(map(str, d.columns)) + " |", "|" + "---|" * len(d.columns)]
    lines += ["| " + " | ".join(fmt(v) for v in row) + " |" for row in d.itertuples(index=False)]
    return "\n".join(lines)


def load(stage_dir):
    files = list(Path(stage_dir).glob("*.csv"))
    return pd.concat([pd.read_csv(f) for f in files], ignore_index=True) if files else pd.DataFrame()


def main(out: Path):
    out = Path(out); A = out / "analysis"; A.mkdir(parents=True, exist_ok=True)
    md = ["# Revision run: results summary", ""]
    for stage, title, key in (("S1", "S1 Locust Ridge cross-site", ["task_count", "layout_variant", "run"]),
                              ("S2", "S2 new sites (zones)", ["zone", "views", "layout_variant", "run"]),
                              ("S6", "S6 Bear Creek development replication", ["task_count", "layout_variant", "run"])):
        df = load(out / stage)
        if df.empty:
            continue
        df.to_csv(A / f"{stage}_all_runs.csv", index=False)
        ov, fr, nb = overview(df, key)
        ov.to_csv(A / f"{stage}_overview.csv")
        main_cmp = compare(df, key, REF, BASELINES, "baselines")
        abl = pd.concat([compare(df, key, REF, ["v5 without current"], "current ablation (100% budget)"),
                         compare(df, key, "ARC-MEO v5 @10%", ["v5 without current @10%"], "current ablation (10% budget)")])
        abl["p_holm"] = holm(abl.p.values) if len(abl) else []
        main_cmp.to_csv(A / f"{stage}_vs_baselines.csv", index=False); abl.to_csv(A / f"{stage}_current_ablation.csv", index=False)
        md += [f"## {title} ({nb} complete blocks)", "", md_table(ov.round(4)), ""]
        if fr is not None:
            md += [f"Friedman (equal evaluations): chi2 = {fr.statistic:.2f}, p = {fr.pvalue:.3g}", ""]
        md += ["ARC-MEO v5 versus baselines (positive mean diff = v5 better):", "", md_table(main_cmp.round(5), index=False), "",
               "Current ablation:", "", md_table(abl.round(5), index=False), ""]
        by = "site" if stage == "S2" else "task_count"
        sub = []
        for g, d in df.groupby(by):
            c = compare(d, key, REF, ["Standard ALNS (equal time)", "v5 without current"], f"{by}={g}")
            sub.append(c)
        if stage == "S2":
            for g, d in df.groupby("views"):
                sub.append(compare(d, key, REF, ["Standard ALNS (equal time)", "v5 without current"], f"views={g}"))
        if sub:
            sub = pd.concat(sub); sub.to_csv(A / f"{stage}_by_{by}.csv", index=False)
            md += [f"By {by}:", "", md_table(sub.round(5), index=False), ""]
    s3 = out / "S3" / "exact_summary.csv"
    if s3.exists():
        md += ["## S3 exact validation", "", md_table(pd.read_csv(s3).round(6), index=False), ""]
    df = load(out / "S4")
    if not df.empty:
        df.to_csv(A / "S4_all_runs.csv", index=False)
        t = df.groupby(["event_index", "event", "method"]).agg(mean_objective=("objective", "mean"), sd=("objective", "std"),
                                                              feasible_rate=("feasible", "mean"), runtime_s=("runtime_s", "mean")).reset_index()
        t.to_csv(A / "S4_events.csv", index=False)
        rows = []
        for ev, d in df.groupby("event"):
            p = d.pivot_table(index="run", columns="method", values="objective")
            if {"ARC-MEO v5 (warm start)", "ARC-MEO v5 (cold start)"} <= set(p):
                x = p["ARC-MEO v5 (cold start)"] - p["ARC-MEO v5 (warm start)"]
                w, l = int((x > 1e-9).sum()), int((x < -1e-9).sum())
                rows.append({"event": ev, "warm_wins": w, "warm_losses": l, "mean_gain": x.mean(),
                             "p": wilcoxon(x).pvalue if w + l else 1.0})
        wc = pd.DataFrame(rows); wc.to_csv(A / "S4_warm_vs_cold.csv", index=False)
        md += ["## S4 event-triggered replanning", "", md_table(t.round(4), index=False), "", "Warm vs cold start (ARC-MEO v5):", "",
               md_table(wc.round(5), index=False), ""]
    df = load(out / "S5")
    if not df.empty:
        df.to_csv(A / "S5_all_runs.csv", index=False)
        rows = []
        nom = df[(df.condition == "nominal") & (df.method == REF)].set_index("run")
        for cond, d in df.groupby("condition"):
            p = d.pivot_table(index="run", columns="method", values="objective")
            rec = {"condition": cond, "runs": len(p)}
            for o in ("Standard ALNS (equal time)", "Grounded Memetic GA-VND"):
                if o in p and REF in p:
                    x = p[o] - p[REF]; rec[f"v5 wins vs {o}"] = f"{int((x > 1e-9).sum())}/{int((x < -1e-9).sum())}"
                    rec[f"p vs {o}"] = wilcoxon(x).pvalue if (np.abs(x) > 1e-9).any() else 1.0
            v5 = d[d.method == REF].set_index("run")
            if len(nom) and cond != "nominal":
                agree, jac = [], []
                for r in v5.index.intersection(nom.index):
                    a = dict(tok.split(":") for tok in str(v5.loc[r, "assignment"]).split())
                    b = dict(tok.split(":") for tok in str(nom.loc[r, "assignment"]).split())
                    ba = [int(x) for x in str(v5.loc[r, "bases"]).split()]; bb = [int(x) for x in str(nom.loc[r, "bases"]).split()]
                    agree.append(np.mean([ba[int(a[t])] == bb[int(b[t])] for t in a if t in b]))
                    jac.append(len(set(ba) & set(bb)) / len(set(ba) | set(bb)))
                rec["v5 task-support agreement with nominal"] = float(np.mean(agree)); rec["v5 support-set Jaccard with nominal"] = float(np.mean(jac))
            rec["v5 mean energy kJ"] = float(v5.energy_kJ.mean()); rec["v5 feasible"] = float(v5.feasible.mean())
            rows.append(rec)
        s5 = pd.DataFrame(rows); s5.to_csv(A / "S5_sensitivity.csv", index=False)
        md += ["## S5 sensitivity (Locust Ridge N = 104)", "", md_table(s5.round(4), index=False), ""]
    inst = out / "new_site_instances.csv"
    if inst.exists():
        d = pd.read_csv(inst)
        cols = [c for c in ("zone", "views", "physical_turbines", "task_count", "fleet_size", "support_candidates",
                            "terrain_library_s", "terrain_library_from_cache", "build_s", "status") if c in d]
        md += ["## New-site instances and cost-library build times", "", md_table(d[cols], index=False), ""]
    (out / "RESULTS_SUMMARY.md").write_text("\n".join(md), encoding="utf-8")
    print(f"  S7 wrote {out / 'RESULTS_SUMMARY.md'}")
