"""Supplement tables for the Part-4 audits. Usage: python make_part4_tables.py <robustness dir> <sigma016 dir> <comm dir> <out.tex>"""
import sys
from pathlib import Path

import pandas as pd

ROB, R16, COMM, OUT = map(Path, sys.argv[1:5])
SH = {"ARC-MEO v5": "ARC-MEO", "Standard ALNS (equal FE)": "Std.\\ ALNS"}
o = []
w = o.append

# --- wind grid
g = pd.read_csv(ROB / "wind_grid_summary.csv")
env = pd.read_csv(ROB / "wind_envelope.csv")
w(r"""\begin{table}[H]
\caption{Steady-Wind Re-Evaluation of the Locust Ridge Plans (Planned for 5~m/s From 270$^\circ$)}
\label{tab:s_wind}
\centering
\footnotesize
\setlength{\tabcolsep}{4pt}
\begin{tabular}{llrrrrr}
\toprule
$N$ & Plans of & Envelope (m/s) & Feasible at 8~m/s & 10~m/s & 12~m/s & Max.\ battery util.\ at 12~m/s\\
\midrule""")
for n in (52, 104, 156):
    for m in ("ARC-MEO v5", "Standard ALNS (equal FE)"):
        e = env[(env.task_count == n) & (env.method == m)].max_speed_all_plans_feasible
        d = g[(g.task_count == n) & (g.method == m)]
        f = {s: d[d.wind_speed == s].feasible_rate.min() for s in (8.0, 10.0, 12.0)}
        u = d[d.wind_speed == 12.0].max_max_battery_util.max()
        env_s = f"{e.min():.0f}" if e.min() == e.max() else f"{e.min():.0f}--{e.max():.0f}"
        w(f"{n if m.startswith('ARC') else ''} & {SH[m]} & {env_s} & {100*f[8.0]:.0f}\\% & {100*f[10.0]:.0f}\\% & {100*f[12.0]:.0f}\\% & {u:.2f}\\\\")
w(r"""\bottomrule
\end{tabular}

\vspace{1mm}
\begin{minipage}{0.92\linewidth}\footnotesize
41 conditions: 0~m/s and speeds 3, 5, 8, 10, 12~m/s from eight directions; 30 plans per $N$ and method (three layouts, ten seeds). Envelope: largest speed at which every plan is feasible, over the eight directions (minimum--maximum). Feasible: share of plans feasible in the worst direction. The results were reproduced exactly on a second machine (Linux).
\end{minipage}
\end{table}
""")

# --- Monte Carlo
mc = pd.concat([pd.read_csv(ROB / "monte_carlo_summary.csv"), pd.read_csv(R16 / "monte_carlo_summary.csv")])
sig = sorted(mc.sigma.unique())
w(r"""\begin{table}[H]
\caption{Probability That a Plan Stays Within the Battery and Sortie Limits Under Random Wind and Energy-Model Error (Median Over 30 Plans; Minimum in Parentheses)}
\label{tab:s_mc}
\centering
\footnotesize
\setlength{\tabcolsep}{3.5pt}
\begin{tabular}{lll""" + "r" * len(sig) + r"""}
\toprule
$N$ & Wind & Plans of & """ + " & ".join(f"$\\sigma={s:g}$" for s in sig) + r"""\\
\midrule""")
for n in (52, 104, 156):
    for sc in ("moderate", "strong"):
        for m in ("ARC-MEO v5", "Standard ALNS (equal FE)"):
            cells = []
            for s in sig:
                r = mc[(mc.task_count == n) & (mc.scenario == sc) & (mc.method == m) & (mc.sigma == s)].iloc[0]
                cells.append(f"{r.median_p:.2f} ({r.min_p:.2f})")
            first = f"{n}" if (sc == "moderate" and m.startswith("ARC")) else ""
            scl = ("3--8~m/s" if sc == "moderate" else "5--12~m/s") if m.startswith("ARC") else ""
            w(f"{first} & {scl} & {SH[m]} & " + " & ".join(cells) + r"\\")
    if n != 156:
        w(r"\midrule")
w(r"""\bottomrule
\end{tabular}

\vspace{1mm}
\begin{minipage}{0.95\linewidth}\footnotesize
2000 draws per plan. In each draw every route flies in its own steady wind drawn uniformly from the grid points with the given speeds and any direction, and its energy is multiplied by $1+e$, $e\sim\mathcal N(0,\sigma^2)$ truncated at $\pm3\sigma$. $\sigma=0.08$ is the held-out per-flight error of the power model (Section~X); $\sigma=0.16$ is a stress case (computed from the same saved plans on the second machine).
\end{minipage}
\end{table}
""")

# --- communication
c = pd.read_csv(COMM / "comm_audit_runs.csv")
w(r"""\begin{table}[H]
\caption{Communication Audit of the Saved Plans: Share of Plans That Remain Feasible Under Simultaneous Uploads, and Backhaul Airtime}
\label{tab:s_comm}
\centering
\footnotesize
\setlength{\tabcolsep}{3.5pt}
\begin{tabular}{llrrrrrrr}
\toprule
& & & \multicolumn{2}{c}{1 channel} & \multicolumn{2}{c}{3 channels} & \multicolumn{2}{c}{Backhaul / makespan}\\
\cmidrule(lr){4-5}\cmidrule(lr){6-7}\cmidrule(lr){8-9}
Suite & Plans of & Nominal & worst & random & worst & random & median & share $>1$\\
\midrule""")
for st, lab in (("S1", "Locust Ridge"), ("S2", "Held out")):
    for m in ("ARC-MEO v5", "Standard ALNS (equal FE)"):
        d = c[(c.stage == st) & (c.method == m)]
        w(f"{lab if m.startswith('ARC') else ''} & {SH[m]} & {100*d.feasible_nominal.mean():.0f}\\% & {100*d.C1_worst_feasible.mean():.0f}\\% & {100*d.C1_random_feasible.mean():.0f}\\% & "
          f"{100*d.C3_worst_feasible.mean():.0f}\\% & {100*d.C3_random_feasible.mean():.0f}\\% & {d.backhaul_airtime_over_makespan.median():.2f} & {100*(d.backhaul_airtime_over_makespan > 1).mean():.0f}\\%\\\\")
w(r"\midrule")
w(r"\multicolumn{9}{l}{\emph{Three channels, worst case, ARC-MEO plans by fleet size $K$}}\\")
k = c[c.method == "ARC-MEO v5"].groupby("K").agg(n=("C3_worst_feasible", "size"), f=("C3_worst_feasible", "mean")).reset_index()
w(" & \\multicolumn{8}{l}{" + "; ".join(f"$K={int(r.K)}$: {100*r.f:.0f}\\% of {int(r.n)}" for _, r in k.iterrows()) + r"}\\")
w(r"""\bottomrule
\end{tabular}

\vspace{1mm}
\begin{minipage}{0.95\linewidth}\footnotesize
All $K$ UAVs upload at the same time on 1 or 3 non-overlapping 2.4~GHz channels assigned to the selected supports by greedy colouring; the SINR of every task link is computed with the planning link model, in the worst case (every co-channel UAV at its strongest task) and with random simultaneity (200 draws per link). A plan is feasible if all links keep $R_{\min}$ and the extra upload time keeps every route within the battery and sortie limits. Backhaul: airtime needed to forward all data of the mission to the gateway (graph centre of the selected supports) over one shared backhaul channel, divided by the makespan; values above one mean that delivery continues after the mission (no flight constraint is affected). The planning model assumes interference-free uplinks; with orthogonal channels for all selected supports the nominal results apply.
\end{minipage}
\end{table}
""")
OUT.write_text("\n".join(o))
print("ok")
