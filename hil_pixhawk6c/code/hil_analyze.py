"""Summarise the SIH closed-loop runs:  python hil_analyze.py --route route_LR156.json --runs runs

Outputs (in --runs): hil_summary.csv, hil_legs.csv, hil_table.tex, Fig_HIL_track.pdf/.png, Fig_HIL_energy.pdf/.png
Metrics (HIL_PROTOCOL.md section 5):
  completion      inspected / planned tasks; dropped tasks; landing support
  energy          twin energy at touchdown / usable energy in force (E_cap); counterfactual for B:
                  nominal-run energy / reduced E_cap
  time            sortie time (takeoff point -> touchdown, excluding the SIH altitude offset climb),
                  planned twin time; per-leg executed vs planned transit time
  tracking        3-D cross-track error to the active polyline (transit samples only)
  loop latency    trigger -> decision, decision -> upload, trigger -> resumed
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import hil_core as C
import hil_twin as T


def seg_dist(P, A, B):
    """Distance of points P (n,3) to segments A->B (m,3); returns (n,) minimum."""
    AB = B - A; L2 = np.maximum((AB ** 2).sum(1), 1e-12)
    t = np.clip(((P[:, None, :] - A[None]) * AB[None]).sum(2) / L2[None], 0, 1)
    Q = A[None] + t[..., None] * AB[None]
    return np.sqrt(((P[:, None, :] - Q) ** 2).sum(2)).min(1)


def analyse_run(route, d: Path):
    ev = json.loads((d / "events.json").read_text(encoding="utf-8"))
    tel = pd.read_csv(d / "telemetry.csv")
    events = ev["events"]
    t_take = next((e["t"] for e in events if e.get("kind") == "takeoff_done"), np.nan)
    t_land = next((e["t"] for e in events if e.get("kind") == "landing"), np.nan)
    land_ev = next((e for e in events if e.get("kind") == "landing"), {})
    sortie = (t_land - t_take) + land_ev.get("t_land_planned", 0.0)   # offset-free sortie time
    T_takeoff = T.path_cost(np.vstack([[route["home"]["x"], route["home"]["y"], route["home"]["z"]],
                                       C.items_xyz(route["items"][:1])]), np.zeros(2))[2]
    sortie += T_takeoff
    # cross-track error against the active mission geometry
    missions = sorted(d.glob("mission_*.json"), key=lambda p: int(p.stem.split("_")[1]))
    switch = [e["t"] for e in events if e.get("kind") == "replan"]
    xte = []
    tr = tel[(tel.t >= t_take) & (tel.t <= (t_land if np.isfinite(t_land) else tel.t.max())) & (tel.inspecting == 0)]
    for k, mp in enumerate(missions):
        items = json.loads(mp.read_text())["items"]
        P = C.items_xyz(items)
        lo = -np.inf if k == 0 else switch[k - 1]
        hi = switch[k] if k < len(switch) else np.inf
        s = tr[(tr.t > lo + 2) & (tr.t < hi)]
        if len(s) and len(P) > 1:
            xte.append(seg_dist(s[["x", "y", "z_real"]].to_numpy(float), P[:-1], P[1:]))
    xte = np.concatenate(xte) if xte else np.array([np.nan])
    rep = next((e for e in events if e.get("kind") == "replan"), None)
    arr = {int(k): v for k, v in ev["arrived"].items()}; dep = {int(k): v for k, v in ev["departed"].items()}
    legs = []
    wind = T.wind_vector(route["nominal_wind"]["speed"], route["nominal_wind"]["from_deg"])
    for a_, b_ in zip(range(len(route["tasks"]) - 1), range(1, len(route["tasks"]))):
        if a_ in dep and b_ in arr and str(a_) in route["legs"] and str(b_) in route["legs"][str(a_)]:
            pl = T.path_cost(np.asarray(route["legs"][str(a_)][str(b_)]), wind, exec_limits=True)[2]
            lp = route["legs_planner"][a_]
            legs.append(dict(run=d.name, leg=f"{a_}->{b_}", same_turbine=lp["same_turbine"], planner_s=lp["time_s"],
                             twin_s=pl, executed_s=arr[b_] - dep[a_]))
    trig = next((e for e in events if e.get("kind") in ("trigger", "trigger_open")), None)
    row = dict(run=d.name, scenario=ev["scenario"], replanning=ev["replanning"],
               tasks_inspected=len(ev["tasks_inspected"]), n_tasks=ev["n_tasks"],
               dropped=ev["n_tasks"] - len(ev["tasks_inspected"]), landed_support=ev["landed_support"],
               E_twin_kJ=ev["E_twin_J"] / 1e3, E_cap_kJ=ev["E_cap_J"] / 1e3, energy_util=ev["energy_util"],
               sortie_s=sortie, planned_twin_s=route["planned"]["twin_time_s"],
               planned_matrix_s=route["planned"]["planner_time_s"], planned_twin_exec_s=route["planned"]["twin_exec_time_s"], replans=ev["replans"],
               t_trigger_after_event_s=(trig["t"] - next(e["t"] for e in events if e.get("kind") == "event"))
               if trig and any(e.get("kind") == "event" for e in events) else np.nan,
               latency_decision_s=rep["latency_decision_s"] if rep else np.nan,
               latency_upload_s=rep["latency_upload_s"] if rep else np.nan,
               latency_total_s=rep["latency_total_s"] if rep else np.nan,
               xte_rms_m=float(np.sqrt(np.nanmean(xte ** 2))), xte_p95_m=float(np.nanpercentile(xte, 95)),
               xte_max_m=float(np.nanmax(xte)), kappa_final=ev.get("kappa_final", np.nan),
               amendment="A2" if "kappa_final" in ev else "pre-A2")
    return row, legs, tel, missions, events


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--route", required=True)
    ap.add_argument("--runs", default="runs")
    a = ap.parse_args()
    route = C.load_route(a.route)
    runs = sorted(p for p in Path(a.runs).iterdir() if (p / "events.json").exists())
    rows, legs, store = [], [], {}
    for d in runs:
        r, l, tel, missions, events = analyse_run(route, d)
        rows.append(r); legs += l; store[d.name] = (tel, missions, events)
    S = pd.DataFrame(rows)
    nominal = S[S.scenario == "N"]
    if len(nominal):
        cap_b = route["events"]["battery"]["cap_factor"] * route["uav"]["usable_energy_J"] / 1e3
        S["counterfactual_open_util_under_B"] = np.where(S.scenario == "N", S.E_twin_kJ / cap_b, np.nan)
        cap_bcal = 0.85 * route["uav"]["usable_energy_J"] / 1e3          # amendment A5
        S["counterfactual_open_util_under_Bcal"] = np.where(S.scenario == "N", S.E_twin_kJ / cap_bcal, np.nan)
    S.to_csv(Path(a.runs) / "hil_summary.csv", index=False)
    L = pd.DataFrame(legs)
    if len(L):
        L["gap_vs_planner_pct"] = 100 * (L.executed_s - L.planner_s) / L.planner_s
        L["gap_vs_twin_pct"] = 100 * (L.executed_s - L.twin_s) / L.twin_s
        L.to_csv(Path(a.runs) / "hil_legs.csv", index=False)
    pd.set_option("display.width", 220)
    print(S.round(3).to_string(index=False))
    if len(L):
        print(L.groupby([L.run.str[0], "same_turbine"]).agg(
            legs=("leg", "size"), planner=("planner_s", "sum"), twin=("twin_s", "sum"), executed=("executed_s", "sum"),
            gap_planner_median_pct=("gap_vs_planner_pct", "median"), gap_twin_median_pct=("gap_vs_twin_pct", "median")).round(1))
    # LaTeX table (one row per scenario, mean [min, max] over runs)
    lines = [r"\begin{tabular}{lccccccc}", r"\toprule",
             r"Scenario & Runs & Tasks & Land & $E/E_{\mathrm{cap}}$ & Sortie [s] & XTE p95 [m] & Loop [s] \\", r"\midrule"]
    for sc, g in S.groupby(S.scenario + np.where(S.replanning, "", "-open")):
        f = lambda c, p=1: f"{g[c].mean():.{p}f}" if g[c].notna().any() else "--"
        lines.append(f"{sc} & {len(g)} & {g.tasks_inspected.mean():.1f}/{int(g.n_tasks.iloc[0])} & "
                     f"{'/'.join(map(str, sorted(set(g.landed_support))))} & {f('energy_util', 3)} & {f('sortie_s', 0)} & "
                     f"{f('xte_p95_m', 2)} & {f('latency_total_s', 2)} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (Path(a.runs) / "hil_table.tex").write_text("\n".join(lines), encoding="utf-8")
    # figures
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False})
    colors = {"N": "#2a6fbb", "W": "#d08a1b", "B": "#b8325a", "Bcal": "#6b4fa0"}
    fig, ax = plt.subplots(figsize=(3.5, 2.6))
    P0 = C.items_xyz(route["items"])
    ax.plot(P0[:, 0], P0[:, 1], color="#9aa0a6", lw=3, alpha=0.5, label="planned route", zorder=1)
    for t_ in route["tasks"]:
        ax.plot(t_["x"], t_["y"], "o", ms=3, mfc="white", mec="#333", mew=0.7, zorder=4)
    for s in route["supports"]:
        if s["index"] in route["available_supports"]:
            ax.plot(s["x"], s["y"], "s", ms=3.5, color="#333", zorder=4)
            if s["index"] == route["home"]["support"] or s["index"] in set(S.landed_support):
                ax.annotate(f"S{s['index']}", (s["x"], s["y"]), xytext=(3, -8), textcoords="offset points", fontsize=6)
    shown = set()
    for name, (tel, missions, events) in sorted(store.items(), key=lambda kv: ("open" in kv[0], kv[0])):
        sc = name.split("_")[0]
        if sc in shown or "open" in name:
            continue
        shown.add(sc)
        tt = tel[tel.rel_alt > 1]
        ax.plot(tt.x, tt.y, color=colors.get(sc, "k"), lw=0.9, label=f"executed, {sc}", zorder=3)
        for kind, mk in (("event", "*"), ("replan", "v")):
            e = next((e for e in events if e.get("kind") == kind), None)
            if e is not None:
                row = tel.iloc[(tel.t - e["t"]).abs().argmin()]
                ax.plot(row.x, row.y, mk, ms=8 if mk == "*" else 5, color=colors.get(sc, "k"), mec="white", mew=0.5,
                        zorder=5)
    ax.plot([], [], "s", color="#333", ms=3.5, label="support (free/own)")
    ax.plot([], [], "*", color="#555", ms=7, label="event"); ax.plot([], [], "v", color="#555", ms=5, label="replan")
    ax.set_aspect("equal", adjustable="datalim"); ax.set_xlabel("East [m]"); ax.set_ylabel("North [m]")
    ax.legend(frameon=False, fontsize=6, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    fig.tight_layout(); fig.savefig(Path(a.runs) / "Fig_HIL_track.pdf"); fig.savefig(Path(a.runs) / "Fig_HIL_track.png", dpi=200)
    fig, ax = plt.subplots(figsize=(3.5, 2.4))
    for name, (tel, missions, events) in store.items():
        sc = name.split("_")[0]
        ax.plot(tel.t / 60, tel.E_used / 3.6e3, color=colors.get(sc, "k"), lw=1,
                ls="-" if "open" not in name else "--", label=name)
    Eu = route["uav"]["usable_energy_J"] / 3.6e3
    ax.axhline(Eu, color="#333", lw=0.8); ax.text(0.5, Eu, " usable", va="bottom", fontsize=6)
    ax.axhline(route["events"]["battery"]["cap_factor"] * Eu, color="#b8325a", lw=0.8, ls=":")
    ax.text(0.5, route["events"]["battery"]["cap_factor"] * Eu, " usable after B event", va="bottom", fontsize=6)
    ax.set_xlabel("Time [min]"); ax.set_ylabel("Twin energy [Wh]")
    ax.legend(frameon=False, fontsize=6, ncol=2)
    fig.tight_layout(); fig.savefig(Path(a.runs) / "Fig_HIL_energy.pdf"); fig.savefig(Path(a.runs) / "Fig_HIL_energy.png", dpi=200)
    print("written:", *(p.name for p in Path(a.runs).glob("hil_*")), "Fig_HIL_track/energy")


if __name__ == "__main__":
    main()
