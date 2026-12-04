"""Statistics for the evaluator-v3 revision run (S7).  Writes analysis/*.csv and RESULTS_SUMMARY_V3.md.

Pre-specified rules (protocol/REVISION_RUN_V3_PROTOCOL.md):
* paired unit = block; two-sided Wilcoxon signed-rank; Holm within each family;
* feasibility and quality are separated: quality is compared on blocks where both methods are feasible,
  feasibility by discordant pairs (exact McNemar);  variable part = objective - 7.85 K;
* primary family (S1 and S2 separately): ARC-MEO v5 vs the seven baselines (quality, Holm over 7);
  current family: v5 vs v5 without current at 100 % and 10 % budget (Holm over 2);
* trace-derived (secondary): time for Standard ALNS (equal FE) and for v5 without current to reach the
  final ARC-MEO v5 value, and their best-so-far value at the ARC-MEO v5 runtime (equal time).
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest, friedmanchisquare, rankdata, wilcoxon

REF = "ARC-MEO v5"
BASELINES = ["Standard ALNS (equal time)", "OR-Tools two-stage (equal time)", "Standard ALNS (equal FE)",
             "ANS (native operators)", "Grounded Memetic GA-VND", "Memetic GA-VND", "DGA"]
EQUAL_FE = ["ARC-MEO v5", "Standard ALNS (equal FE)", "ANS (native operators)", "Grounded Memetic GA-VND",
            "Memetic GA-VND", "DGA"]
KEYS = {"S1": ["task_count", "layout_variant", "run"], "S2": ["zone", "views", "layout_variant", "run"],
        "S6": ["task_count", "layout_variant", "run"]}
CONST = 7.85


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


def md(df, index=False):
    d = df.reset_index() if index else df
    f = lambda v: f"{v:.4g}" if isinstance(v, (float, np.floating)) else str(v)
    out = ["| " + " | ".join(map(str, d.columns)) + " |", "|" + "---|" * len(d.columns)]
    out += ["| " + " | ".join(f(v) for v in r) + " |" for r in d.itertuples(index=False)]
    return "\n".join(out)


def load(folder):
    fs = sorted(glob.glob(str(Path(folder) / "*.csv")))
    return pd.concat([pd.read_csv(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()


def compare(df, key, ref, others, family):
    df = df.assign(var=df.objective - CONST * df.uav_count)
    P = lambda c: df.pivot_table(index=key, columns="method", values=c)
    obj, fe, var, en, mk, up, cv = (P(c) for c in ("objective", "feasible", "var", "energy_kJ", "makespan_min",
                                                   "upload_s", "balance_cv"))
    rows = []
    for o in others:
        if o not in obj or ref not in obj:
            continue
        both = (fe[ref] == 1) & (fe[o] == 1)
        a, b = int(((fe[ref] == 1) & (fe[o] == 0)).sum()), int(((fe[ref] == 0) & (fe[o] == 1)).sum())
        x = (obj[o] - obj[ref])[both]
        w, l = int((x > 1e-9).sum()), int((x < -1e-9).sum())
        rel = ((var[o] - var[ref]) / var[o])[both]
        rows.append({"family": family, "comparator": o, "blocks": len(obj), "both_feasible": int(both.sum()),
                     "feasible_only_v5": a, "feasible_only_other": b,
                     "p_feasibility": binomtest(a, a + b).pvalue if a + b else 1.0,
                     "v5_better": w, "other_better": l, "ties": int(both.sum()) - w - l,
                     "p": wilcoxon(x).pvalue if w + l else 1.0, "rank_biserial": rank_biserial(x.values),
                     "var_part_impr_median_pct": 100 * rel.median(), "var_part_impr_mean_pct": 100 * rel.mean(),
                     "energy_saving_kJ": (en[o] - en[ref])[both].mean(), "makespan_saving_min": (mk[o] - mk[ref])[both].mean(),
                     "upload_saving_s": (up[o] - up[ref])[both].mean(), "balance_cv_reduction": (cv[o] - cv[ref])[both].mean()})
    r = pd.DataFrame(rows)
    if len(r):
        r["p_holm"] = holm(r.p.values)
    return r


def overview(df, key):
    piv = df.pivot_table(index=key, columns="method", values="objective")
    cols = [m for m in EQUAL_FE if m in piv]
    full = piv[cols].dropna()
    ranks = full.apply(lambda row: pd.Series(rankdata(np.round(row.values, 9)), index=row.index), axis=1)
    g = df.groupby("method").agg(blocks=("objective", "size"), feasible_rate=("feasible", "mean"),
                                 runtime_s=("runtime_s", "mean"), runtime_median_s=("runtime_s", "median"))
    feas = df[df.feasible == 1].assign(var=lambda d: d.objective - CONST * d.uav_count)
    g = g.join(feas.groupby("method").agg(var_part_feasible=("var", "mean"), energy_kJ=("energy_kJ", "mean"),
                                          makespan_min=("makespan_min", "mean"), balance_cv=("balance_cv", "mean"),
                                          upload_s=("upload_s", "mean"), max_battery_util=("max_battery_util", "mean")))
    g["mean_rank_equal_FE"] = ranks.mean()
    g.loc[cols, "strict_best_equal_FE"] = [int((full[c] < full.drop(columns=c).min(axis=1) - 1e-9).sum()) for c in cols]
    fr = friedmanchisquare(*[full[c] for c in cols]) if len(cols) > 2 and len(full) > 2 else None
    return g.sort_values("mean_rank_equal_FE"), fr


def trace_metrics(out, stage, key):
    """Time-to-target and equal-time values from the best-so-far traces (feasibility first)."""
    t = load(out / "traces" / stage)
    if t.empty:
        return pd.DataFrame(), pd.DataFrame()
    rows = []
    for blk, g in t.groupby(key):
        fin = g[g.get("final", pd.Series(np.nan, index=g.index)) == 1].set_index("method")
        if REF not in fin.index:
            continue
        tv, ov, fv = fin.loc[REF, "time_s"], fin.loc[REF, "best_objective"], fin.loc[REF, "best_feasible"]
        rec = dict(zip(key, blk if isinstance(blk, tuple) else (blk,)))
        rec.update(v5_time_s=tv, v5_objective=ov, v5_feasible=fv)
        for m, tag in (("Standard ALNS (equal FE)", "alns"), ("v5 without current", "nocur")):
            h = g[(g.method == m) & (g.get("final", 0) != 1)].sort_values("eval_call")
            if h.empty:
                continue
            hit = h[(h.best_feasible >= fv) & (h.best_objective <= ov + 1e-9)]
            rec[f"{tag}_time_to_v5_s"] = float(hit.time_s.iloc[0]) if len(hit) else np.nan
            rec[f"{tag}_final_time_s"] = float(fin.loc[m, "time_s"]) if m in fin.index else np.nan
            before = h[h.time_s <= tv]
            if len(before):
                last = before.iloc[-1]
                rec[f"{tag}_at_v5_time"] = float(last.best_objective); rec[f"{tag}_feasible_at_v5_time"] = int(last.best_feasible)
            else:
                rec[f"{tag}_at_v5_time"] = np.inf; rec[f"{tag}_feasible_at_v5_time"] = 0
        rows.append(rec)
    d = pd.DataFrame(rows)
    summ = []
    for tag, name in (("alns", "Standard ALNS (equal FE)"), ("nocur", "v5 without current")):
        if f"{tag}_at_v5_time" not in d:
            continue
        ok = (d.v5_feasible == 1) & (d[f"{tag}_feasible_at_v5_time"] == 1)
        x = (d[f"{tag}_at_v5_time"] - d.v5_objective)[ok]
        w, l = int((x > 1e-9).sum()), int((x < -1e-9).sum())
        ratio = (d[f"{tag}_time_to_v5_s"] / d.v5_time_s)
        summ.append({"comparator": name, "blocks": len(d), "both_feasible_at_v5_time": int(ok.sum()),
                     "v5_better_at_equal_time": w, "other_better_at_equal_time": l,
                     "p_equal_time": wilcoxon(x).pvalue if w + l else 1.0,
                     "reaches_v5_value_within_its_budget": int(np.isfinite(d[f"{tag}_time_to_v5_s"]).sum()),
                     "median_time_ratio_to_reach_v5": float(np.nanmedian(ratio)) if np.isfinite(ratio).any() else np.nan})
    return d, pd.DataFrame(summ)


def plan_sets(plan):
    try:
        p = json.loads(plan)
    except (TypeError, ValueError):
        return None, None
    bases = p["b"]
    owner = {t: bases[k] for k, r in enumerate(p["r"]) for t in r}
    return set(bases), owner


def main(out):
    out = Path(out); A = out / "analysis"; A.mkdir(parents=True, exist_ok=True)
    mdl = ["# Revision run under evaluator v3: results summary", "",
           "Quality compared on blocks where both methods are feasible; variable part = objective - 7.85 K; "
           "positive savings favour ARC-MEO v5.", ""]
    inst = out / "instances_v3.csv"
    if inst.exists():
        d = pd.read_csv(inst)
        d["status_class"] = d.status.str.split(":").str[0] + d.status.str.extract(r"(proven infeasible|rule R4)", expand=False).fillna("").radd(" ")
        mdl += ["## Instances (Part 1)", "", md(d.groupby(["stage", "status_class"]).size().rename("instances").reset_index()), ""]
        tcols = [c for c in ("viewpoint_s", "terrain_library_s", "radio_library_s", "total_library_s", "certificate_s") if c in d]
        mdl += ["Cost-library construction time per instance (s, cold in-memory cache):", "",
                md(d.groupby("stage")[tcols].agg(["median", "max"]).round(3), index=True), ""]
        d.to_csv(A / "instances_v3.csv", index=False)
    for st in ("S1", "S2", "S6"):
        df = load(out / st)
        if df.empty:
            continue
        key = KEYS[st]
        df.to_csv(A / f"{st}_all_runs.csv", index=False)
        ov, fr = overview(df, key)
        ov.to_csv(A / f"{st}_overview.csv")
        fe = df.pivot_table(index=key, columns="method", values="feasible")
        mdl += [f"## {st} ({len(fe)} blocks; blocks infeasible for every method: {int((fe.max(axis=1) == 0).sum())})", "",
                md(ov.round(4), index=True), ""]
        if fr is not None:
            mdl += [f"Friedman (equal evaluations, all blocks): chi2 = {fr.statistic:.2f}, p = {fr.pvalue:.3g}", ""]
        base = compare(df, key, REF, BASELINES, "primary: v5 vs baselines")
        cur = pd.concat([compare(df, key, REF, ["v5 without current"], "current 100%"),
                         compare(df, key, "ARC-MEO v5 @10%", ["v5 without current @10%"], "current 10%")])
        cur["p_holm"] = holm(cur.p.values)
        base.to_csv(A / f"{st}_vs_baselines.csv", index=False); cur.to_csv(A / f"{st}_current.csv", index=False)
        mdl += ["### ARC-MEO v5 vs baselines", "", md(base.round(5)), "", "### Current ablation", "", md(cur.round(5)), ""]
        by = ["task_count"] if st != "S2" else ["site", "views"]
        parts = []
        for col in by:
            for g, d in df.groupby(col):
                c = compare(d, key, REF, BASELINES + ["v5 without current"], f"{col}={g}"); parts.append(c)
        sub = pd.concat(parts)
        sub.to_csv(A / f"{st}_by_group.csv", index=False)
        keep = ["family", "comparator", "both_feasible", "feasible_only_v5", "feasible_only_other", "v5_better",
                "other_better", "ties", "p", "var_part_impr_median_pct", "energy_saving_kJ", "makespan_saving_min"]
        mdl += [f"### By {' / '.join(by)} (descriptive, uncorrected)", "", md(sub[keep].round(5)), ""]
        tm, ts = trace_metrics(out, st, key)
        if len(tm):
            tm.to_csv(A / f"{st}_trace_metrics.csv", index=False); ts.to_csv(A / f"{st}_trace_summary.csv", index=False)
            mdl += ["### Equal time and time-to-target (derived from best-so-far traces)", "", md(ts.round(5)), ""]
    s3 = out / "S3"
    for f, title in (("exact_summary.csv", "S3 exhaustive optimum (v3)"), ("cardinality_summary.csv", "S3b cost of equal route cardinality")):
        if (s3 / f).exists():
            mdl += [f"## {title}", "", md(pd.read_csv(s3 / f).round(6)), ""]
    df = load(out / "S4")
    if not df.empty:
        df.to_csv(A / "S4_all_runs.csv", index=False)
        df["viol_type"] = np.select([df.support_components > 1, df.uplink_violations > 0, df.violation_energy_J > 0,
                                     df.violation_time_s > 0], ["disconnected supports", "uplink", "battery", "sortie time"], "")
        t = df.groupby(["event_index", "event", "method"]).agg(feasible_rate=("feasible", "mean"), mean_objective=("objective", "mean"),
                                                               max_battery_util=("max_battery_util", "mean"),
                                                               runtime_s=("runtime_s", "mean")).reset_index()
        t.to_csv(A / "S4_events.csv", index=False)
        v = df[df.feasible == 0].groupby(["event", "method", "viol_type"]).size().rename("runs").reset_index()
        v.to_csv(A / "S4_violation_types.csv", index=False)
        rows = []
        for ev, d in df.groupby("event"):
            p = d.pivot_table(index="run", columns="method", values="objective")
            for a, b in (("ARC-MEO v5 (cold start)", "ARC-MEO v5 (warm start)"), ("Standard ALNS (equal FE)", "Standard ALNS (warm start)"),
                         ("Standard ALNS (warm start)", "ARC-MEO v5 (warm start)")):
                if a in p and b in p:
                    x = p[a] - p[b]; w, l = int((x > 1e-9).sum()), int((x < -1e-9).sum())
                    rows.append({"event": ev, "comparison": f"{b} vs {a}", "wins": w, "losses": l,
                                 "mean_gain": x.mean(), "p": wilcoxon(x).pvalue if w + l else 1.0})
        wc = pd.DataFrame(rows); wc.to_csv(A / "S4_warm_cold.csv", index=False)
        mdl += ["## S4 event-triggered replanning", "", md(t.round(4)), "", "Violation types of infeasible runs:", "",
                md(v) if len(v) else "none", "", md(wc.round(5)), ""]
    df = load(out / "S5")
    if not df.empty:
        df.to_csv(A / "S5_all_runs.csv", index=False)
        rows = []
        nom = df[(df.condition == "nominal") & (df.method == REF)].set_index("run")
        for cond, d in df.groupby("condition"):
            p = d.pivot_table(index="run", columns="method", values="objective")
            f = d.pivot_table(index="run", columns="method", values="feasible")
            rec = {"condition": cond, "runs": len(p), "all_methods_infeasible_runs": int((f.max(axis=1) == 0).sum())}
            for o in ("Standard ALNS (equal time)", "Standard ALNS (equal FE)", "Grounded Memetic GA-VND"):
                if o in p:
                    ok = (f[REF] == 1) & (f[o] == 1); x = (p[o] - p[REF])[ok]
                    rec[f"v5 wins/losses vs {o}"] = f"{int((x > 1e-9).sum())}/{int((x < -1e-9).sum())} of {int(ok.sum())}"
            v5 = d[d.method == REF].set_index("run")
            if cond != "nominal" and len(nom):
                jac, agree = [], []
                for r in v5.index.intersection(nom.index):
                    b1, o1 = plan_sets(v5.loc[r, "plan"]); b0, o0 = plan_sets(nom.loc[r, "plan"])
                    if b1 is None or b0 is None:
                        continue
                    jac.append(len(b1 & b0) / len(b1 | b0)); agree.append(np.mean([o1[t] == o0[t] for t in o1 if t in o0]))
                rec["support_set_jaccard_vs_nominal"] = float(np.mean(jac)) if jac else np.nan
                rec["task_support_agreement_vs_nominal"] = float(np.mean(agree)) if agree else np.nan
            rec["v5_feasible"] = float(v5.feasible.mean()); rec["v5_energy_kJ"] = float(v5.energy_kJ.mean())
            rec["v5_max_battery_util"] = float(v5.max_battery_util.mean())
            rows.append(rec)
        s5 = pd.DataFrame(rows); s5.to_csv(A / "S5_sensitivity.csv", index=False)
        mdl += ["## S5 sensitivity (Locust Ridge N = 104)", "", md(s5.round(4)), ""]
    df = load(out / "S8")
    if not df.empty:
        df.to_csv(A / "S8_all_runs.csv", index=False)
        df["var"] = df.objective - CONST * df.uav_count
        bk = df[df.feasible == 1].groupby(["task_count", "tightness", "run"])["var"].min().rename("best_known")
        df = df.join(bk, on=["task_count", "tightness", "run"])
        df["gap_to_best_known_pct"] = np.where(df.feasible == 1, 100 * (df["var"] - df.best_known) / df.best_known, np.nan)
        t = df.groupby(["task_count", "tightness", "method"]).agg(runs=("objective", "size"), feasible_rate=("feasible", "mean"),
                                                                   median_gap_pct=("gap_to_best_known_pct", "median"),
                                                                   max_gap_pct=("gap_to_best_known_pct", "max"),
                                                                   max_battery_util=("max_battery_util", "mean"),
                                                                   runtime_s=("runtime_s", "mean")).reset_index()
        cert = df.groupby(["task_count", "tightness"]).certificate.first().reset_index()
        t.to_csv(A / "S8_tightness.csv", index=False)
        mdl += ["## S8 constraint-tightness ladder (Locust Ridge, layout 0; best known = best feasible plan of any "
                "method incl. 10x-budget runs of the same seed)", "", md(cert), "", md(t.round(4)), ""]
    (out / "RESULTS_SUMMARY_V3.md").write_text("\n".join(mdl), encoding="utf-8")
    print(f"  wrote {out / 'RESULTS_SUMMARY_V3.md'}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
