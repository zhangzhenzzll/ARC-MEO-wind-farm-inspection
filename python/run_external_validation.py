#!/usr/bin/env python3
"""Paired cross-site validation on the Locust Ridge GIS site.

The script verifies the SHA-256 digest of the frozen algorithm source before
running.  All methods receive the same population size, objective-evaluation
budget, paired seeds, decoder, constraint rule, and hardware process.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from discrete_meo import (
    alns,
    arc_meo_v3,
    discrete_ga,
    memetic_ga_vnd,
)
from scaled_instances import BUDGET_BY_TASK_COUNT, build_scaled_problem
from experiment_paths import FREEZE_MANIFEST, OUTPUT_ROOT
from windfarm_model import ROOT


OUT = OUTPUT_ROOT / "external_validation"
ALGORITHM_FILE = ROOT / "python" / "discrete_meo.py"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_freeze() -> dict:
    manifest = json.loads(FREEZE_MANIFEST.read_text(encoding="utf-8"))
    observed = sha256(ALGORITHM_FILE)
    expected = manifest["discrete_meo_sha256"]
    if observed != expected:
        raise RuntimeError(
            "Frozen ARC-MEO source digest mismatch: "
            f"expected {expected}, observed {observed}"
        )
    return manifest


def methods():
    return {
        "DGA": lambda p, pop, budget, seed: discrete_ga(
            p, pop, budget, seed, name="DGA"
        ),
        "ALNS": lambda p, pop, budget, seed: alns(
            p, pop, budget, seed, name="ALNS"
        ),
        "Memetic-GA-VND": lambda p, pop, budget, seed: memetic_ga_vnd(
            p,
            pop,
            budget,
            seed,
            name="Memetic-GA-VND",
            grounded_initialization=False,
        ),
        "Grounded-Memetic-GA-VND": (
            lambda p, pop, budget, seed: memetic_ga_vnd(
                p,
                pop,
                budget,
                seed,
                name="Grounded-Memetic-GA-VND",
                grounded_initialization=True,
            )
        ),
        "ARC-MEO": lambda p, pop, budget, seed: arc_meo_v3(
            p, pop, budget, seed, name="ARC-MEO"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--task-counts", default="52,104,156")
    parser.add_argument("--variants", default="0,1,2")
    parser.add_argument("--population", type=int, default=30)
    arguments = parser.parse_args()

    freeze = verify_freeze()
    counts = [int(value) for value in arguments.task_counts.split(",")]
    variants = [int(value) for value in arguments.variants.split(",")]
    algorithms = methods()
    OUT.mkdir(parents=True, exist_ok=True)
    checkpoint = OUT / "external_validation_runs.csv"
    rows: list[dict] = []
    completed: set[tuple] = set()
    if checkpoint.exists():
        previous = pd.read_csv(checkpoint)
        rows = previous.to_dict("records")
        completed = {
            (
                int(row["task_count"]),
                int(row["layout_variant"]),
                int(row["run"]),
                str(row["algorithm"]),
            )
            for row in rows
        }

    for task_count in counts:
        for variant in variants:
            scene, _, _, problem, metadata = build_scaled_problem(
                task_count,
                variant,
                site_key="locust_ridge",
            )
            budget = BUDGET_BY_TASK_COUNT[task_count]
            for run in range(1, arguments.runs + 1):
                seed = 820_000 + task_count * 100 + variant * 20 + run
                for name, method in algorithms.items():
                    key = (task_count, variant, run, name)
                    if key in completed:
                        continue
                    start = time.perf_counter()
                    result = method(
                        problem,
                        arguments.population,
                        budget,
                        seed,
                    )
                    elapsed = time.perf_counter() - start
                    if result.evaluations != budget:
                        raise RuntimeError(
                            f"{name} used {result.evaluations}; expected {budget}"
                        )
                    solution = result.best_solution
                    rows.append(
                        {
                            "site": "locust_ridge",
                            "task_count": task_count,
                            "physical_turbines": metadata[
                                "physical_turbines"
                            ],
                            "layout_variant": variant,
                            "run": run,
                            "seed": seed,
                            "uav_count": solution.uav_count,
                            "candidate_bases": problem.n_bases,
                            "algorithm": name,
                            "objective": solution.objective,
                            "feasible": int(solution.feasible),
                            "energy_kJ": solution.total_energy_J / 1000.0,
                            "makespan_min": solution.makespan_s / 60.0,
                            "balance_cv": solution.balance_cv,
                            "mean_uplink_rate_Mbps": (
                                solution.mean_uplink_rate_Mbps
                            ),
                            "runtime_s": elapsed,
                            "evaluations": result.evaluations,
                            "vnd_evaluations": result.vnd_evaluations,
                            "algorithm_sha256": freeze[
                                "discrete_meo_sha256"
                            ],
                        }
                    )
                    pd.DataFrame(rows).to_csv(checkpoint, index=False)
                    print(
                        f"external N={task_count:3d} v={variant} "
                        f"r={run:02d} {name:24s} "
                        f"J={solution.objective:.6f} "
                        f"f={int(solution.feasible)} t={elapsed:.2f}s",
                        flush=True,
                    )

    frame = pd.DataFrame(rows)
    block = ["task_count", "layout_variant", "run"]
    frame["rank"] = frame.groupby(block)["objective"].transform(
        lambda values: rankdata(values, method="average")
    )
    frame.to_csv(checkpoint, index=False)
    summary = (
        frame.groupby(["task_count", "algorithm"])
        .agg(
            blocks=("objective", "size"),
            objective_mean=("objective", "mean"),
            objective_std=("objective", "std"),
            objective_median=("objective", "median"),
            mean_rank=("rank", "mean"),
            feasible_rate=("feasible", "mean"),
            energy_mean_kJ=("energy_kJ", "mean"),
            makespan_mean_min=("makespan_min", "mean"),
            runtime_mean_s=("runtime_s", "mean"),
            vnd_evaluations_mean=("vnd_evaluations", "mean"),
        )
        .reset_index()
    )
    overall = (
        frame.groupby("algorithm")
        .agg(
            blocks=("objective", "size"),
            mean_rank=("rank", "mean"),
            feasible_rate=("feasible", "mean"),
            runtime_mean_s=("runtime_s", "mean"),
        )
        .sort_values("mean_rank")
        .reset_index()
    )
    summary.to_csv(OUT / "external_validation_summary.csv", index=False)
    overall.to_csv(OUT / "external_validation_overall.csv", index=False)
    protocol = {
        "status": "completed_author_run_cross_site_validation",
        "site": "Locust Ridge, Pennsylvania",
        "site_role": (
            "cross-site evaluation; call it independent external validation "
            "only when the authors can document a prospective holdout"
        ),
        "task_counts": counts,
        "layout_variants": variants,
        "paired_runs_per_layout": arguments.runs,
        "paired_blocks_per_scale": arguments.runs * len(variants),
        "algorithms": list(algorithms),
        "population": arguments.population,
        "budget_rule": "100 * task_count objective evaluations",
        "freeze_manifest": freeze,
    }
    (OUT / "external_validation_protocol.json").write_text(
        json.dumps(protocol, indent=2),
        encoding="utf-8",
    )
    print(overall.to_string(index=False))


if __name__ == "__main__":
    main()
