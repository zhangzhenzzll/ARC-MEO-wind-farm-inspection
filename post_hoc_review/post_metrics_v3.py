"""Post-hoc tables from the saved evaluator-v3 runs (no optimisation):
 (1) per method and suite: feasible blocks, and on blocks feasible for ALL listed methods the mean energy (kJ),
     makespan (min), energy CV, total upload time (s) and max battery utilisation;
 (2) ARC-MEO at 0.1F versus ANS at F (time and quality) on jointly feasible blocks.
 (3) mission energy of ARC-MEO plans (for expressing savings as a share of mission energy).
Usage: python post_metrics_v3.py <revision_run_v3/analysis dir> <out dir>"""
import csv, sys, os, statistics as st
from collections import defaultdict
from scipy.stats import wilcoxon
A, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
METHODS = ["ARC-MEO v5", "Standard ALNS (equal time)", "Standard ALNS (equal FE)", "OR-Tools two-stage (equal time)",
           "Grounded Memetic GA-VND", "ANS (native operators)", "Memetic GA-VND", "DGA", "v5 without current"]
SUITES = [("Held-out farms (S2)", "S2_all_runs.csv"), ("Locust Ridge (S1)", "S1_all_runs.csv"), ("Bear Creek (S6)", "S6_all_runs.csv")]
def blocks(path):
    d = defaultdict(dict)
    for x in csv.DictReader(open(path)):
        d[(x["site"], x.get("zone", ""), x.get("views", ""), x["task_count"], x["layout_variant"], x["run"])][x["method"]] = x
    return d
rows1, rows2, rows3 = [], [], []
for suite, f in SUITES:
    d = blocks(os.path.join(A, f))
    common = [k for k, v in d.items() if all(m in v and v[m]["feasible"] == "1" for m in METHODS)]
    for m in METHODS:
        nfeas = sum(1 for v in d.values() if m in v and v[m]["feasible"] == "1")
        g = lambda c: st.mean(float(d[k][m][c]) for k in common)
        rows1.append(dict(suite=suite, method=m, blocks=len(d), feasible=nfeas, common_blocks=len(common),
                          energy_kJ=round(g("energy_kJ"), 1), makespan_min=round(g("makespan_min"), 2),
                          energy_cv=round(g("balance_cv"), 4), upload_s=round(g("upload_s"), 1),
                          max_battery_util=round(g("max_battery_util"), 3), runtime_s=round(g("runtime_s"), 1)))
    # (2) ARC-MEO at 0.1F vs ANS at F
    a, b = "ARC-MEO v5 @10%", "ANS (native operators)"
    jf = [k for k, v in d.items() if a in v and b in v and v[a]["feasible"] == "1" and v[b]["feasible"] == "1"]
    diff = [float(d[k][b]["objective"]) - float(d[k][a]["objective"]) for k in jf]
    rel = [100 * (float(d[k][b]["objective"]) - float(d[k][a]["objective"])) / (float(d[k][b]["objective"]) - 7.85 * float(d[k][b]["uav_count"])) for k in jf]
    only_a = sum(1 for v in d.values() if a in v and b in v and v[a]["feasible"] == "1" and v[b]["feasible"] != "1")
    only_b = sum(1 for v in d.values() if a in v and b in v and v[b]["feasible"] == "1" and v[a]["feasible"] != "1")
    rows2.append(dict(suite=suite, joint=len(jf), arc01_better=sum(x > 0 for x in diff), arc01_worse=sum(x < 0 for x in diff),
                      tie=sum(x == 0 for x in diff), p=wilcoxon(diff).pvalue if any(diff) else 1, mean_rel_pct=round(st.mean(rel), 2),
                      median_rel_pct=round(st.median(rel), 2), feas_only_arc01=only_a, feas_only_ans=only_b,
                      runtime_arc01_s=round(st.mean(float(d[k][a]["runtime_s"]) for k in jf), 1),
                      runtime_ans_s=round(st.mean(float(d[k][b]["runtime_s"]) for k in jf), 1)))
    ek = [float(v["ARC-MEO v5"]["energy_kJ"]) for v in d.values() if "ARC-MEO v5" in v and v["ARC-MEO v5"]["feasible"] == "1"]
    rows3.append(dict(suite=suite, arc_plans=len(ek), mission_energy_kJ_mean=round(st.mean(ek)), min=round(min(ek)), max=round(max(ek))))
for name, rows in [("per_method_metrics.csv", rows1), ("arc01_vs_ans.csv", rows2), ("arc_mission_energy.csv", rows3)]:
    with open(os.path.join(OUT, name), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for r in rows: print(r)
