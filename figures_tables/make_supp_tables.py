"""LaTeX tables for supplement Section XII from the evaluator-v3 run. Usage: python make_supp_tables.py <run dir> <out.tex>"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RUN, OUT = Path(sys.argv[1]), Path(sys.argv[2])
A = RUN / "analysis"
SH = {"Standard ALNS (equal time)": "Std.\\ ALNS, equal time", "Standard ALNS (equal FE)": "Std.\\ ALNS, equal FE",
      "OR-Tools two-stage (equal time)": "OR-Tools, equal time", "ANS (native operators)": "ANS",
      "Grounded Memetic GA-VND": "Grounded Memetic GA VND", "Memetic GA-VND": "Memetic GA VND", "DGA": "DGA",
      "v5 without current": "v5 without current", "ARC-MEO v5": "ARC-MEO", "Exact enumeration": "Exact enumeration",
      "ARC-MEO v5 @10\\%": "ARC-MEO, $0.1F$", "v5 without current @10\\%": "v5 without current, $0.1F$",
      "ARC-MEO v5 (warm start)": "ARC-MEO warm", "ARC-MEO v5 (cold start)": "ARC-MEO cold",
      "Standard ALNS (warm start)": "Std.\\ ALNS warm", "Standard ALNS (10x budget)": "Std.\\ ALNS, $10F$",
      "ARC-MEO v5 (10x budget)": "ARC-MEO, $10F$"}


def sh(m):
    return SH.get(m.replace("%", "\\%"), m)


def fp(p):
    if not np.isfinite(p):
        return "--"
    if p < 1e-4:
        return "$<10^{-4}$"
    return f"{p:.3g}" if p >= 0.001 else f"{p:.1e}".replace("e-0", "e-")


out = []
w = out.append

# --- runtime and evaluation accounting
w(r"""\begin{table}[H]
\caption{Mean Runtime (s) and Completed Evaluations per Method}
\label{tab:s_runtime}
\centering
\footnotesize
\setlength{\tabcolsep}{4pt}
\begin{tabular}{lrrrrrr}
\toprule
& \multicolumn{2}{c}{Held out (S2)} & \multicolumn{2}{c}{Locust Ridge (S1)} & \multicolumn{2}{c}{Bear Creek (S6)}\\
\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}
Method & Runtime & Eval./$F$ & Runtime & Eval./$F$ & Runtime & Eval./$F$\\
\midrule""")
runs = {st: pd.read_csv(A / f"{st}_all_runs.csv") for st in ("S2", "S1", "S6")}
order = ["ARC-MEO v5", "Standard ALNS (equal FE)", "Standard ALNS (equal time)", "OR-Tools two-stage (equal time)",
         "Grounded Memetic GA-VND", "ANS (native operators)", "Memetic GA-VND", "DGA", "v5 without current",
         "ARC-MEO v5 @10%", "v5 without current @10%"]
for m in order:
    cells = []
    for st in ("S2", "S1", "S6"):
        d = runs[st][runs[st].method == m]
        f = d.evaluations / (100 * d.task_count)
        ev = "--" if m.startswith("OR-Tools") else f"{f.median():.2f}"
        cells += [f"{d.runtime_s.mean():.1f}", ev]
    w(f"{sh(m)} & " + " & ".join(cells) + r"\\")
w(r"""\bottomrule
\end{tabular}

\vspace{1mm}
\begin{minipage}{0.9\linewidth}\footnotesize
Eval./$F$: median number of complete objective evaluations divided by $F=100N$. OR-Tools does not call the common evaluator during its search; its final plan is scored once.
\end{minipage}
\end{table}
""")

# --- held-out by site and views
g = pd.read_csv(A / "S2_by_group.csv")
w(r"""\begin{table}[H]
\caption{Held-Out Farms by Site and Number of Viewpoints per Turbine (Descriptive, Uncorrected)}
\label{tab:s_s2}
\centering
\footnotesize
\setlength{\tabcolsep}{3.5pt}
\begin{tabular}{llrrrrr}
\toprule
Group & Comparator & Feas.\ only v5/other & Better/worse/tie & $p$ & Median $\Delta$ (\%) & $\Delta E$ (kJ)\\
\midrule""")
names = {"site=beech_ridge": "Beech Ridge", "site=bingham": "Bingham", "site=north_sky_river": "North Sky River",
         "views=4": "4 viewpoints", "views=8": "8 viewpoints"}
comps = ["Standard ALNS (equal time)", "Standard ALNS (equal FE)", "OR-Tools two-stage (equal time)",
         "Grounded Memetic GA-VND", "v5 without current"]
for k, (fam, lab) in enumerate(names.items()):
    if k:
        w(r"\midrule")
    for j, c in enumerate(comps):
        r = g[(g.family == fam) & (g.comparator == c)].iloc[0]
        w(f"{lab if j == 0 else ''} & {sh(c)} & {int(r.feasible_only_v5)}/{int(r.feasible_only_other)} & "
          f"{int(r.v5_better)}/{int(r.other_better)}/{int(r.ties)} & {fp(r.p)} & {r.var_part_impr_median_pct:.2f} & {r.energy_saving_kJ:.0f}\\\\")
w(r"""\bottomrule
\end{tabular}
\end{table}
""")

# --- S1 / S6 by N
w(r"""\begin{table}[H]
\caption{Locust Ridge and Bear Creek by Mission Size (Pre-Specified, Descriptive)}
\label{tab:s_scale}
\centering
\footnotesize
\setlength{\tabcolsep}{3.5pt}
\begin{tabular}{llrrrr}
\toprule
Suite, $N$ & Comparator & Better/worse/tie & $p$ & Median $\Delta$ (\%) & $\Delta E$ (kJ)\\
\midrule""")
for st, lab in (("S1", "Locust Ridge"), ("S6", "Bear Creek")):
    g = pd.read_csv(A / f"{st}_by_group.csv")
    for n in sorted(g.family.unique(), key=lambda x: int(x.split("=")[1])):
        for j, c in enumerate(["Standard ALNS (equal time)", "Standard ALNS (equal FE)", "OR-Tools two-stage (equal time)", "v5 without current"]):
            r = g[(g.family == n) & (g.comparator == c)].iloc[0]
            w(f"{lab + ', ' + n.split('=')[1] if j == 0 else ''} & {sh(c)} & {int(r.v5_better)}/{int(r.other_better)}/{int(r.ties)} & "
              f"{fp(r.p)} & {r.var_part_impr_median_pct:.2f} & {r.energy_saving_kJ:.0f}\\\\")
        w(r"\midrule")
out[-1] = r"\bottomrule"
w(r"""\end{tabular}
\end{table}
""")

# --- equal time from traces
w(r"""\begin{table}[H]
\caption{Equal-Time and Time-to-Target Comparisons Derived From the Best-So-Far Traces}
\label{tab:s_traces}
\centering
\footnotesize
\setlength{\tabcolsep}{3.5pt}
\begin{tabular}{llrrrr}
\toprule
Suite & Comparator & Better/worse at v5 time & $p$ & Reaches v5 value & Median time ratio\\
\midrule""")
for st, lab in (("S2", "Held out"), ("S1", "Locust Ridge"), ("S6", "Bear Creek")):
    t = pd.read_csv(A / f"{st}_trace_summary.csv")
    for j, (_, r) in enumerate(t.iterrows()):
        w(f"{lab if j == 0 else ''} & {sh(r.comparator)} & {int(r.v5_better_at_equal_time)}/{int(r.other_better_at_equal_time)} & {fp(r.p_equal_time)} & "
          f"{int(r.reaches_v5_value_within_its_budget)}/{int(r.blocks)} & {r.median_time_ratio_to_reach_v5:.2f}\\\\")
w(r"""\bottomrule
\end{tabular}

\vspace{1mm}
\begin{minipage}{0.9\linewidth}\footnotesize
Better/worse at v5 time: comparison of the best-so-far value of the comparator at the wall-clock time at which ARC-MEO finished with the final ARC-MEO value (feasibility first). Median time ratio: time the comparator needed to reach the final ARC-MEO value divided by the ARC-MEO runtime, over blocks where it was reached.
\end{minipage}
\end{table}
""")

# --- exact + cardinality
e = pd.read_csv(RUN / "S3" / "exact_summary.csv")
c = pd.read_csv(RUN / "S3" / "cardinality_summary.csv")
w(r"""\begin{table}[H]
\caption{Exhaustive Optimum on 20 Small Instances ($N=8$, $K=2$) and Relaxed Route Capacity}
\label{tab:s_exact}
\centering
\footnotesize
\begin{tabular}{lrrrr}
\toprule
Method & Optimal hits & Mean gap (\%) & Max gap (\%) & Runtime (s)\\
\midrule""")
for _, r in e.sort_values("optimal_hits", ascending=False).iterrows():
    w(f"{sh(r.method)} & {int(r.optimal_hits)}/20 & {r.mean_gap_pct:.4f} & {r.max_gap_pct:.4f} & {r.runtime_mean_s:.2f}\\\\")
w(r"""\midrule
Route capacity $Q'$ & Improved optima & Mean change (\%) & Largest change (\%) & Balance CV\\
\midrule""")
for _, r in c.iterrows():
    w(f"{int(r.Q)}{' (equal)' if r.Q == 4 else ''} & {20 - int(r.balanced_optima)}/20 & {r.mean_var_change_pct:.2f} & {r.min_var_change_pct:.2f} & {r.mean_balance_cv:.3f}\\\\")
w(r"""\bottomrule
\end{tabular}

\vspace{1mm}
\begin{minipage}{0.9\linewidth}\footnotesize
The exhaustive optimum enumerates all support pairs, all balanced assignments and all visit orders of each route with the complete objective. For $Q'>4$, routes may hold up to $Q'$ tasks; changes refer to the variable part of the optimum with $Q'=4$.
\end{minipage}
\end{table}
""")

# --- replanning per event
s4 = pd.read_csv(A / "S4_all_runs.csv")
s4["var"] = s4.objective - 7.85 * s4.uav_count
ev = s4.sort_values("event_index").event.unique()
ms = ["ARC-MEO v5 (warm start)", "ARC-MEO v5 (cold start)", "Standard ALNS (warm start)", "Standard ALNS (equal FE)",
      "Standard ALNS (equal time)", "ANS (native operators)", "Grounded Memetic GA-VND"]
w(r"""\begin{table}[H]
\caption{Event-Triggered Replanning: Feasible Runs out of Ten and Mean $J-7.85K$ of Feasible Runs}
\label{tab:s_dynamic}
\centering
\footnotesize
\setlength{\tabcolsep}{2.6pt}
\begin{tabular}{l""" + "r" * len(ms) + r"""}
\toprule
Event & """ + " & ".join(sh(m) for m in ms) + r"""\\
\midrule""")
for e_ in ev:
    cells = []
    for m in ms:
        d = s4[(s4.event == e_) & (s4.method == m)]
        f = d[d.feasible == 1]
        cells.append(f"{int(d.feasible.sum())}; {f['var'].mean():.3f}" if len(f) else f"{int(d.feasible.sum())}; --")
    w(f"{e_} & " + " & ".join(cells) + r"\\")
rt = [f"{s4[s4.method == m].runtime_s.mean():.1f}" for m in ms]
w(r"\midrule" + "\nMean runtime (s) & " + " & ".join(rt) + r"\\")
w(r"""\bottomrule
\end{tabular}

\vspace{1mm}
\begin{minipage}{0.95\linewidth}\footnotesize
Locust Ridge, $N=104$, layout 2, budget 5200 evaluations, ten runs per event. RF shadow: uplink rates of the tasks in the eastern half $\times0.62$; two-base outage: supports 1 and 6 unavailable; data surge: 80~MB per task; combined disturbance: rates of the eastern tasks $\times0.68$, supports 1 and 6 unavailable, 60~MB; three-base outage: supports 1, 4 and 6; severe combined: rates $\times0.60$, supports 1, 4 and 6, 100~MB; recovery: nominal conditions. Infeasible runs: ANS 1 each in combined, three-base outage and severe combined (battery); Grounded Memetic GA VND 7, 8, 9 and 8 runs in two-base outage, combined, three-base outage and severe combined (battery; one also uplink).
\end{minipage}
\end{table}
""")

# --- sensitivity
s5 = pd.read_csv(A / "S5_sensitivity.csv")
w(r"""\begin{table}[H]
\caption{Sensitivity on Locust Ridge ($N=104$, Ten Seeds per Condition)}
\label{tab:s_sensitivity}
\centering
\footnotesize
\setlength{\tabcolsep}{3pt}
\begin{tabular}{lrrrrrrr}
\toprule
Condition & vs ALNS time & vs ALNS FE & vs GM & Jaccard & Agreement & Energy (kJ) & Max util.\\
\midrule""")
for _, r in s5.iterrows():
    f = lambda x: x.replace(" of ", "/").split("/")[0] + "/" + x.replace(" of ", "/").split("/")[1] if isinstance(x, str) else x
    cond = r.condition.replace("%", "\\%").replace("x0.5", "$\\times0.5$").replace("x2", "$\\times2$")
    if r.v5_feasible == 0:
        w(f"{cond} & \\multicolumn{{3}}{{c}}{{proven infeasible (no connected support set)}} & -- & -- & -- & --\\\\")
        continue
    jac = "--" if not np.isfinite(r.support_set_jaccard_vs_nominal) else f"{r.support_set_jaccard_vs_nominal:.2f}"
    agr = "--" if not np.isfinite(r.task_support_agreement_vs_nominal) else f"{r.task_support_agreement_vs_nominal:.2f}"
    a, b, gm = (str(r[k]).split(" of ")[0] for k in ("v5 wins/losses vs Standard ALNS (equal time)", "v5 wins/losses vs Standard ALNS (equal FE)", "v5 wins/losses vs Grounded Memetic GA-VND"))
    w(f"{cond} & {a} & {b} & {gm} & {jac} & {agr} & {r.v5_energy_kJ:.0f} & {r.v5_max_battery_util:.2f}\\\\")
w(r"""\bottomrule
\end{tabular}

\vspace{1mm}
\begin{minipage}{0.92\linewidth}\footnotesize
vs: ARC-MEO wins/losses on jointly feasible runs (GM: Grounded Memetic GA VND). Jaccard: mean similarity of the selected support set with the nominal plan of the same seed; Agreement: share of tasks served from the same support as in the nominal plan. Energy and maximum battery utilization of the ARC-MEO plan.
\end{minipage}
\end{table}
""")

# --- tightness
s8 = pd.read_csv(A / "S8_tightness.csv")
w(r"""\begin{table}[H]
\caption{Constraint Tightness (Locust Ridge, Layout 0): Feasible Runs and Median Gap to the Best-Known Plan}
\label{tab:s_tightness}
\centering
\footnotesize
\setlength{\tabcolsep}{3pt}
\begin{tabular}{l""" + "r" * 8 + r"""}
\toprule
& \multicolumn{4}{c}{$N=104$} & \multicolumn{4}{c}{$N=156$}\\
\cmidrule(lr){2-5}\cmidrule(lr){6-9}
Method & 1.00 & 0.80 & 0.70 & 0.65 & 1.00 & 0.80 & 0.70 & 0.65\\
\midrule""")
lev = ["L0 nominal", "L1 x0.80", "L2 x0.70", "L3 x0.65"]
for m in ["ARC-MEO v5", "ARC-MEO v5 (10x budget)", "Standard ALNS (equal FE)", "Standard ALNS (equal time)", "Standard ALNS (10x budget)",
          "OR-Tools two-stage (equal time)", "ANS (native operators)", "Grounded Memetic GA-VND"]:
    cells = []
    for n in (104, 156):
        for l in lev:
            r = s8[(s8.task_count == n) & (s8.tightness == l) & (s8.method == m)].iloc[0]
            k = int(round(r.feasible_rate * r.runs))
            cells.append(f"{k}/{int(r.runs)}" + (f"; {r.median_gap_pct:.1f}" if k else ""))
    w(f"{sh(m)} & " + " & ".join(cells) + r"\\")
w(r"""\bottomrule
\end{tabular}

\vspace{1mm}
\begin{minipage}{0.95\linewidth}\footnotesize
Columns: factor applied to the usable battery energy and the sortie limit. Cells: feasible runs; median gap (\%) of the variable part to the best feasible plan of any method of the same seed, including the $10F$ runs (seeds 1--3). The certificate did not prove infeasibility at any level.
\end{minipage}
\end{table}
""")
OUT.write_text("\n".join(out))
print("ok")
