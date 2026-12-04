#!/usr/bin/env python3
"""Component ablation of the frozen ARC-MEO v5 (protocol/COMPONENT_ABLATION_PREREGISTRATION.md).

    python python/run_component_ablation.py --workers 8          (resumes automatically)

Blocks: S1 Locust Ridge (90 blocks, authoritative-run seeds) and S6 Bear Creek (27 blocks, Phase-1 seeds).
Per block, sequentially: the ablation copy with all switches at their defaults ("v5 copy", must reproduce the
authoritative ARC-MEO v5 result) and the seven single-component ablations, each at 100 % and 10 % of the
100N evaluation budget.  Equal evaluations only, so results do not depend on machine load.
Output: results/component_ablation/<stage>/<block>.csv, then analysis in results/component_ablation/analysis.
"""
from __future__ import annotations

import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import multiprocessing as mp
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parent
OUT = ROOT / "results" / "component_ablation"

VARIANTS = {
    "v5 copy": {},
    "no CRR current": {"crr_current": False},
    "no branch current": {"branch_current": False},
    "no CRR operator": {"w_crr": 0.0},
    "no operator credit": {"credit_on": False},
    "no structural coupling": {"structural_on": False},
    "no diversity survivor rule": {"survivor_diversity": False},
    "no elite VND": {"vnd_on": False},
}
LOCUST = [(n, v, r) for n in (52, 104, 156) for v in (0, 1, 2) for r in range(1, 11)]
DEV = [(n, v, r) for n in (96, 144, 192) for v in (0, 1, 2) for r in range(1, 4)]


def block(task):
    stage, spec, seed, path = task
    import contextlib
    import io
    import revision_methods  # noqa: F401  (installs the amendment-4 initialiser guard)
    from arc_meo_v5_ablation import arc_meo_v5_ablation
    from revision_methods import row_from
    from revision_runner import _write
    from scaled_instances import build_scaled_problem
    n, layout, run = spec
    site = "locust_ridge" if stage == "S1" else "bear_creek"
    with contextlib.redirect_stdout(io.StringIO()):
        p = build_scaled_problem(n, layout, site_key=site)[3]
    full = max(31, 100 * p.n_tasks)
    rows = []
    for frac, budget in (("100%", full), ("10%", max(31, full // 10))):
        for name, kw in VARIANTS.items():
            t = time.perf_counter()
            r = arc_meo_v5_ablation(p, 30, budget, seed, name=name, **kw)
            rows.append(row_from(r, time.perf_counter() - t, stage=stage, site=site, task_count=n, layout_variant=layout,
                                 run=run, seed=seed, method=name, budget_fraction=frac, budget=budget))
    _write(path, rows)
    return path.name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    import revision_runner as R
    global OUT
    if args.quick:
        OUT = ROOT / "results" / "component_ablation_quick"
    R.OUT = OUT
    (OUT / "logs").mkdir(parents=True, exist_ok=True)
    tasks = []
    for stage, specs, base in (("S1", LOCUST, 820_000), ("S6", DEV, 650_000)):
        (OUT / stage).mkdir(exist_ok=True)
        sel = specs[:1] if args.quick else specs
        for n, v, r in sel:
            path = OUT / stage / f"N{n}_l{v}_r{r:02d}.csv"
            tasks.append((block, (stage, (n, v, r), base + 100 * n + 20 * v + r, path)))
    tasks.sort(key=lambda t: -t[1][1][0])          # largest instances first
    R.run_pool(tasks, args.workers, "ablation")
    import analyze_component_ablation
    analyze_component_ablation.main(OUT, ROOT / "results" / "revision_run")
    print(f"finished; results in {OUT}", flush=True)


if __name__ == "__main__":
    mp.freeze_support()
    main()
