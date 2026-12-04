#!/usr/bin/env python3
"""Component ablation of ARC-MEO v5 under evaluator v3 (same variants, data, seeds, budgets and decision
rule as protocol/COMPONENT_ABLATION_PREREGISTRATION.md; only the cost libraries change).

    python python/run_component_ablation_v3.py --workers 8      (after Part 2: the integrity check needs
                                                                 results/revision_run_v3)
"""
from __future__ import annotations

import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import multiprocessing as mp
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parent

import evaluator_v3  # noqa: E402
evaluator_v3.install()
import run_component_ablation as A  # noqa: E402

OUT = Path(os.environ.get("ARC_V3_ABL_OUT", str(ROOT / "results" / "component_ablation_v3")))


def block_v3(task):
    return A.block(task)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    import revision_runner as R
    global OUT
    if args.quick:
        OUT = ROOT / "results" / "component_ablation_v3_quick"
    os.environ["ARC_V3_ABL_OUT"] = str(OUT)
    R.OUT = OUT
    (OUT / "logs").mkdir(parents=True, exist_ok=True)
    tasks = []
    for stage, specs, base in (("S1", A.LOCUST, 820_000), ("S6", A.DEV, 650_000)):
        (OUT / stage).mkdir(exist_ok=True)
        for n, v, r in (specs[:1] if args.quick else specs):
            path = OUT / stage / f"N{n}_l{v}_r{r:02d}.csv"
            if not path.exists():
                tasks.append((block_v3, (stage, (n, v, r), base + 100 * n + 20 * v + r, path)))
    tasks.sort(key=lambda t: -t[1][1][0])
    if tasks:
        R.run_pool(tasks, args.workers, "ablation v3")
    import analyze_component_ablation
    ref = ROOT / "results" / ("revision_run_v3_quick" if args.quick else "revision_run_v3")
    analyze_component_ablation.main(OUT, ref)
    print(f"finished; results in {OUT}", flush=True)


if __name__ == "__main__":
    mp.freeze_support()
    main()
