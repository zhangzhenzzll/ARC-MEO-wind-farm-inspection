"""Convergence figures for the evaluator-v3 run, drawn from the best-so-far traces recorded in every
S1/S2/S6 block of the main run (no additional optimisation).

Instances (fixed in the v3 protocol): Locust Ridge N = 104 and N = 156 (layout 0, runs 1-10), Bear Creek
N = 192 (layout 0, runs 1-3) and ONE held-out S2 zone instance chosen by a rule that does not depend on
which method wins: among the S2 (zone, views) pairs whose three layout-0 blocks are feasible for EVERY
method, the one with the largest N (ties: lower zone index, then 8 views).  The evaluator-v2 figure used
north_sky_river__z5 (8 views), which is proven infeasible (instance_certificate.py) and is replaced.
"""
from __future__ import annotations

import glob
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def select_heldout(run: Path):
    s2 = pd.concat([pd.read_csv(f) for f in glob.glob(str(run / "S2" / "*.csv"))])
    s2 = s2[(s2.layout_variant == 0) & ~s2.method.str.startswith("OR-Tools")]
    ok = s2.groupby(["zone", "views", "task_count"]).feasible.min().reset_index()
    ok = ok[ok.feasible == 1]
    if ok.empty:
        return None
    zi = {z: i for i, z in enumerate(sorted(s2.zone.unique()))}
    ok["zi"] = ok.zone.map(zi)
    ok = ok.sort_values(["task_count", "zi", "views"], ascending=[False, True, False])
    r = ok.iloc[0]
    return str(r.zone), int(r.views), int(r.task_count)


def main(run: Path, out: Path):
    run, out = Path(run), Path(out)
    (out / "traces").mkdir(parents=True, exist_ok=True)
    sel = [("S1", "N104_l0_r{:02d}.csv", range(1, 11)), ("S1", "N156_l0_r{:02d}.csv", range(1, 11)),
           ("S6", "N192_l0_r{}.csv", range(1, 4))]
    held = select_heldout(run)
    if held:
        z, v, n = held
        sel.append(("S2", f"{z}_v{v}_l0_r{{}}.csv", range(1, 4)))
    (out / "SELECTED_HELDOUT_INSTANCE.txt").write_text(str(held))
    keep = ["ARC-MEO v5", "v5 without current", "Standard ALNS (equal FE)", "ANS (native operators)",
            "Grounded Memetic GA-VND", "Memetic GA-VND", "DGA"]
    for stage, pat, runs in sel:
        for r in runs:
            f = run / "traces" / stage / pat.format(r)
            res = run / stage / pat.format(r)
            if not f.exists() or not res.exists():
                continue
            t = pd.read_csv(f); t = t[t.method.isin(keep)].copy()
            fin = pd.read_csv(res).set_index("method").objective
            if stage == "S2":
                t["site"] = t["zone"]
            t["trace_matches_result"] = np.where(t.get("final", 0) == 1,
                                                 np.isclose(t.best_objective, t.method.map(fin), rtol=0, atol=1e-9).astype(int), np.nan)
            cols = ["site", "task_count", "run", "seed", "method", "eval_call", "time_s", "best_objective", "best_feasible",
                    "final", "trace_matches_result"]
            t[cols].to_csv(out / "traces" / f"{t.site.iloc[0]}_N{int(t.task_count.iloc[0])}_r{r:02d}.csv", index=False)
    import plot_convergence
    plot_convergence.main(out, run)
    print(f"convergence figures in {out / 'figures'}; held-out instance: {held}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
